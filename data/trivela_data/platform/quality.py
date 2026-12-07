"""Data-quality checks (PR 38 §14). Every check writes one row of `meta.data_quality_results`; a failed check of
severity `error` blocks gold publication and the release (`blocking()`), a `warning` is reported in the pull request.

Thresholds are deliberately explicit: when upstream data is incomplete (e.g. goal events missing for some matches),
the check measures it and compares it with the value of the baseline instead of pretending it is zero.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass

from . import registry
from .util import now


@dataclass
class Result:
    check_id: str
    domain: str
    severity: str        # error | warning | info
    passed: bool
    metric: float | None = None
    threshold: float | None = None
    details: str = ""

    @property
    def status(self) -> str:
        return "pass" if self.passed else ("fail" if self.severity == "error" else "warn")


def _q(con, sql: str, params=None):
    return con.execute(sql, params or []).fetchone()[0]


def run(con, run_id: str, *, dataset_parity: dict | None = None) -> list[Result]:
    out: list[Result] = []
    add = out.append
    TM = "transfermarkt"

    # --- identities -------------------------------------------------------------------------------------------------
    bad = _q(con, r"""select count(*) from meta.entity_external_ids
                      where not regexp_full_match(canonical_entity_id, 'trv:[a-z_]+:[0-9a-f]{16}')""")
    add(Result("ids.canonical_format", "identity", "error", bad == 0, bad, 0))
    coll = _q(con, """select count(*) from (select canonical_entity_id from meta.entity_external_ids
                      where mapping_status = 'anchor' group by all having count(*) > 1)""")
    add(Result("ids.anchor_unique", "identity", "error", coll == 0, coll, 0,
               "a canonical id has two anchors (hash collision or duplicated registration)"))
    multi = _q(con, f"""select count(*) from (select canonical_entity_id, entity_type from meta.entity_external_ids
                       where provider_id = '{TM}' and mapping_status <> 'rejected' group by all having count(*) > 1)""")
    add(Result("ids.one_transfermarkt_id_per_entity", "identity", "error", multi == 0, multi, 0,
               "the game-ready layer needs exactly one Transfermarkt id per canonical entity"))
    bad_tm = _q(con, f"""select count(*) from meta.entity_external_ids where provider_id = '{TM}'
                        and entity_type in ('player', 'team', 'match') and not regexp_full_match(external_id, '-?[0-9]+')""")
    add(Result("ids.transfermarkt_numeric", "identity", "error", bad_tm == 0, bad_tm, 0))
    bad_wd = _q(con, """select count(*) from meta.entity_external_ids where provider_id = 'wikidata'
                        and not regexp_full_match(external_id, 'Q[0-9]+')""")
    add(Result("ids.wikidata_qid", "identity", "error", bad_wd == 0, bad_wd, 0))
    amb = _q(con, "select count(*) from meta.entity_external_ids where mapping_status = 'ambiguous'")
    add(Result("ids.ambiguous", "identity", "warning", True, amb, None, "ambiguous links are stored, never merged"))
    conflicts = _q(con, "select count(*) from meta.data_conflicts")
    add(Result("conflicts.open", "identity", "warning", True, conflicts, None, "see meta.data_conflicts"))

    # --- registry policy ---------------------------------------------------------------------------------------------
    leaks = [s.id for s in registry.SOURCES.values() if s.mirror_public and s.redistribution in ("restricted", "unverified", "prohibited")]
    add(Result("policy.no_public_mirror_of_restricted", "policy", "error", not leaks, len(leaks), 0, ",".join(leaks)))
    gold_bad = [s.id for s in registry.SOURCES.values() if s.gold_domains and s.status != "production"]
    add(Result("policy.gold_only_from_production", "policy", "error", not gold_bad, len(gold_bad), 0, ",".join(gold_bad)))
    eval_in_silver = _q(con, """select count(*) from silver.matches where _source in
                               (select id from meta.source_registry where status <> 'production')""")
    add(Result("policy.evaluation_not_in_silver", "policy", "error", eval_in_silver == 0, eval_in_silver, 0))

    # --- gold against bronze ------------------------------------------------------------------------------------------
    if dataset_parity is not None:
        diff = [t for t, s in dataset_parity["tables"].items() if s != "identical"]
        add(Result("gold.equals_bronze", "gold", "error", not diff, len(diff), 0, ",".join(diff)))

    # --- matches -----------------------------------------------------------------------------------------------------
    for src in [r[0] for r in con.execute("select distinct _source from silver.matches order by 1").fetchall()]:
        n = _q(con, "select count(*) from silver.matches where _source = ?", [src])
        dup = _q(con, """select coalesce(sum(c - 1), 0) from (select count(*) c from silver.matches where _source = ?
                         group by date, home_team_id, away_team_id having count(*) > 1)""", [src])
        add(Result(f"matches.duplicates.{src}", "matches", "warning", dup == 0, dup, 0))
        orphan = _q(con, """select count(*) from silver.matches m where _source = ? and (m.home_team_id is null or
                            m.away_team_id is null or m.competition_id is null or m.date is null)""", [src])
        add(Result(f"matches.unresolved_refs.{src}", "matches", "error" if src == TM else "warning", orphan == 0, orphan, 0))
        neg = _q(con, "select count(*) from silver.matches where _source = ? and (home_score < 0 or away_score < 0)", [src])
        add(Result(f"matches.negative_score.{src}", "matches", "error", neg == 0, neg, 0))
        same = _q(con, "select count(*) from silver.matches where _source = ? and home_team_id = away_team_id", [src])
        add(Result(f"matches.same_team.{src}", "matches", "warning", same == 0, same, 0))
        out_season = _q(con, """select count(*) from silver.matches m join silver.seasons s on s.season_id = m.season_id
                                where m._source = ? and (year(m.date) < s.start_year - 1 or year(m.date) > s.end_year + 1)""", [src])
        add(Result(f"matches.date_in_season.{src}", "matches", "warning", out_season <= 0.001 * max(n, 1), out_season,
                   0.001 * n))
        future = _q(con, f"""select count(*) from silver.matches where _source = ? and home_score is not null
                             and date > date '{dt.date.today().isoformat()}'""", [src])
        add(Result(f"matches.result_in_future.{src}", "matches", "error", future == 0, future, 0))

    # --- events and line-ups against the score (Transfermarkt) ---------------------------------------------------------
    mism = con.execute(f"""with g as (select match_id, team_id, count(*) n from silver.match_events
                                      where _source = '{TM}' and type = 'Goals' group by all),
        m as (select x.match_id, x.goals, coalesce(g.n, 0) n from silver.match_teams x
              left join g on g.match_id = x.match_id and g.team_id = x.team_id where x._source = '{TM}')
        select count(*) filter (where goals <> n), count(*) from m""").fetchone()
    share = mism[0] / mism[1] if mism[1] else 0
    add(Result("events.goals_match_score", "match_events", "info", True, share, None,
               f"{mism[0]} of {mism[1]} team-matches have goal events that do not add up to the score: the generators "
               "already discard those matches (CLAUDE.md, invariant 1)"))
    lu = con.execute(f"""select count(*) filter (where s >= 11), count(*) from (select match_id, team_id,
                         count(*) filter (where type = 'starting_lineup') s from silver.lineups where _source = '{TM}'
                         group by all)""").fetchone()
    add(Result("lineups.eleven_starters", "lineups", "info", True, lu[0] / lu[1] if lu[1] else 0, None,
               f"{lu[0]} of {lu[1]} team line-ups list at least 11 starters"))

    # --- the date the questions declare (tm_core.SNAPSHOT, "dati al …") must cover the data they are built from ------
    # (SPEC §0.5 v11.1: a newer dataset with the old date would make a "never scored" false after a later goal). This
    # gate does not stop the run (reports and release still happen): it only refuses to *apply* the new app data
    # until someone moves SNAPSHOT and the dated texts together and reviews the packs.
    from ..tm_core import SNAPSHOT
    tm_as_of = con.execute("select data_as_of from meta.source_watermarks where source_id = ?", [TM]).fetchone()
    tm_as_of = (tm_as_of[0] or "")[:10] if tm_as_of else ""
    add(Result("apply.snapshot_covers_data", "publication", "error", not tm_as_of or tm_as_of <= SNAPSHOT, None, None,
               f"Transfermarkt data as of {tm_as_of or '?'}; the questions declare data as of {SNAPSHOT} (tm_core.SNAPSHOT)"))

    # --- freshness ---------------------------------------------------------------------------------------------------
    for sid, as_of in con.execute("select source_id, data_as_of from meta.source_watermarks order by 1").fetchall():
        if not as_of:
            continue
        try:
            age = (dt.date.today() - dt.date.fromisoformat(as_of[:10])).days
        except ValueError:
            continue
        limit = 60 if sid == TM else 400
        add(Result(f"freshness.{sid}", "freshness", "warning", age <= limit, age, limit, f"data as of {as_of[:10]}"))
    failed = con.execute("""select source_id, error from meta.source_ingestions where run_id = ? and status = 'failed'""",
                         [run_id]).fetchall()
    add(Result("ingestion.failures", "ingestion", "warning", not failed, len(failed), 0,
               "; ".join(f"{s}: {e}" for s, e in failed)[:1000]))

    ts = now()
    con.execute("delete from meta.data_quality_results where run_id = ?", [run_id])
    for r in out:
        con.execute("insert into meta.data_quality_results values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [run_id, r.check_id, r.domain, r.severity, r.status, r.metric, r.threshold, r.details, ts])
    return out


def blocking(results: list[Result], *, for_apply: bool = False) -> list[Result]:
    """Failed errors. `apply.*` checks block only the publication of new app data, not the run."""
    return [r for r in results if r.status == "fail" and (for_apply or not r.check_id.startswith("apply."))]


def to_markdown(results: list[Result]) -> str:
    lines = ["# Controlli di qualità", "", "| controllo | gravità | esito | valore | soglia | dettagli |", "|---|---|---|---|---|---|"]
    for r in results:
        m = "" if r.metric is None else (f"{r.metric:.4f}" if isinstance(r.metric, float) and r.metric < 1 else f"{r.metric:g}")
        t = "" if r.threshold is None else f"{r.threshold:g}"
        lines.append(f"| {r.check_id} | {r.severity} | {r.status} | {m} | {t} | {r.details.replace('|', '/')[:160]} |")
    return "\n".join(lines) + "\n"


def to_json(results: list[Result]) -> str:
    return json.dumps([r.__dict__ | {"status": r.status} for r in results], ensure_ascii=False, indent=1)
