"""Versioned inputs that already live in the repository (data/static): registered as sources with checksum and
provenance, so that every fact the generators read has a recorded origin (PR 38 §7).

They are refreshed automatically by static_refresh.py (first Monday of the month, in the candidate run, with the
previous file kept on any failure); this adapter snapshots them into bronze by checksum and, where the canonical model
has a place for them, loads them into silver:

- Wikidata: awards (silver.awards, players by Transfermarkt id), coach birth dates (silver.coaches: the file holds
  Wikidata labels, matched to the Transfermarkt coach names of the crosswalk as the generators do), club spells (silver.player_team_spells: soft evidence, SPEC §0.13); the Transfermarkt id ↔ Wikidata
  QID pairs of the awards corroborate Reep's overlay after ingestion (crosswalk.corroborate);
- the other files (World Cup and Euro line-ups, World Cup 2026 knockouts, asset manifests) are registered only;
  intl_lineups.json is registered twice, once per source (fjelstul_worldcup, wikipedia_euro), both CC BY-SA 4.0;
  euro_history.json too (international_results, openfootball_euro), both CC0 1.0: the first one loads it into silver.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ...paths import ROOT
from .. import ids, perimeter
from ..paths import STAGING
from ..util import sha256_bytes, sha256_file, temp_table
from .base import Adapter, Discovery, FetchResult

STATIC = ROOT / "static"


class StaticFiles(Adapter):
    def __init__(self, source_id: str, files: tuple[str, ...]):
        self.source_id = source_id
        self.dataset_id = "data/static"
        self.files = files
        # Wikidata, the historical World Cups, Euros and club matches go to silver; the others are registered for provenance only
        self.loads_silver = source_id in ("wikidata_static", "international_results") or bool({"wc_history.json", "club_history.json"} & set(files))

    def discover(self, pin: dict | None = None) -> Discovery:   # pinned by the repository commit itself
        self.check_allowed()
        digest = sha256_bytes("".join(f"{f}:{sha256_file(STATIC / f)};" for f in self.files).encode())
        return Discovery(version=digest[:16], upstream_ref=f"sha256:{digest}")

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        final = dest / discovery.version
        files, total = {}, 0
        if not final.exists():
            tmp = staging / f"{self.source_id}.fetch"
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            for f in self.files:
                shutil.copyfile(STATIC / f, tmp / f)
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(final)
        for f in self.files:
            files[f] = sha256_file(final / f)
            total += (final / f).stat().st_size
        as_of = None
        if "wd_careers.json" in self.files:
            as_of = json.loads((final / "wd_careers.json").read_text(encoding="utf-8")).get("fetched")
        return FetchResult(version=discovery.version, files=files, bytes=total, data_as_of=as_of,
                           upstream_ref=discovery.upstream_ref)

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        self.delete_source_rows(con, self.source_id)
        if "wc_history.json" in self.files:
            return self._load_wc_history(con, bronze, version, ts)
        if self.source_id == "international_results":
            return self._load_euro_history(con, bronze, version, ts)
        if "club_history.json" in self.files:
            from ... import wc_history
            from ...history import silver
            return silver.load(con, silver.read(bronze / "club_history.json"), version, ts, wc_history.load())
        if self.source_id != "wikidata_static":
            return {}
        return self._load_wikidata(con, bronze, version, ts)

    def _load_wc_history(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        """The men's World Cups 1930–2002 of wc_history.json (M02) in the canonical tables, every row with the key of
        the source record (`_src_key`). The competition is the World Cup the Transfermarkt rows already have (same
        canonical id); a player tied to Transfermarkt by name and date of birth is that canonical player (the link is
        recorded as `candidate`: evidence, never an anchor); everybody else is a new canonical player of provider
        `fjelstul`. The file holds men's tournaments only (wc_history.TOURNAMENTS): checked again here."""
        from ... import wc_history
        sid, prov = self.source_id, "fjelstul"
        d = json.loads((bronze / "wc_history.json").read_text(encoding="utf-8"))
        if d["about"]["tournaments"] != list(wc_history.TOURNAMENTS) or any("Men's" not in t["name"] for t in d["tournaments"]):
            raise ValueError("wc_history.json: tournaments outside the men's allowlist")
        con.execute(f"delete from meta.entity_external_ids where evidence_source = '{sid}'")
        comp = ids.canonical_id("competition", "transfermarkt", "FIWC")
        season = {t["id"]: ids.canonical_id("season", prov, t["id"]) for t in d["tournaments"]}
        year = {t["id"]: t["year"] for t in d["tournaments"]}
        teams = sorted({m[k] for m in d["matches"] for k in ("home", "away")} | {n for t in d["squads"].values() for n in t})
        team = {n: ids.canonical_id("team", prov, n) for n in teams}
        tm_player = lambda pid: ids.canonical_id("player", "transfermarkt", pid.split(":")[2])
        player = {pid: tm_player(pid) if pid.startswith("tm:p:") else ids.canonical_id("player", prov, p["fid"])
                  for pid, p in d["people"].items()}
        match = {m["id"]: ids.canonical_id("match", prov, m["id"]) for m in d["matches"]}
        # crosswalk: the source's own ids. Anchors for the new entities, `candidate` links for the players tied to
        # Transfermarkt (same name and date of birth: evidence to review, not an identity asserted by a register)
        xw = [(season[t], "season", t, 1.0, "anchor") for t in season] + [(team[n], "team", n, 1.0, "anchor") for n in teams]
        xw += [(match[m], "match", m, 1.0, "anchor") for m in match]
        xw += [(player[pid], "player", p["fid"], 0.9 if pid.startswith("tm:p:") else 1.0,
                "candidate" if pid.startswith("tm:p:") else "anchor") for pid, p in d["people"].items()]
        temp_table(con, "_xw", "cid varchar, et varchar, ext varchar, conf double, st varchar", xw, STAGING)
        con.execute(f"""insert into meta.entity_external_ids select cid, et, '{prov}', ext, null, null, conf, st, '{sid}',
                        '{ts}', '{ts}' from _xw order by et, ext""")
        con.execute(f"""insert into silver.competitions (competition_id, code, name, type, _source, _version, _src_row)
                        values ('{comp}', 'FIWC', 'FIFA World Cup', 'national_team_competition', '{sid}', '{version}', 0)""")
        temp_table(con, "_se", "sid varchar, label varchar, y integer, n bigint",
                   [(season[t], f"World Cup {year[t]}", year[t], i) for i, t in enumerate(sorted(season))], STAGING)
        con.execute(f"insert into silver.seasons select sid, label, y, y, '{sid}', '{version}', n from _se order by n")
        temp_table(con, "_te", "tid varchar, name varchar, n bigint", [(team[n], n, i) for i, n in enumerate(teams)], STAGING)
        con.execute(f"insert into silver.teams select tid, 'national_team', name, name, '{sid}', '{version}', n from _te order by n")
        new_people = [(player[pid], p["name"], p["dob"], i) for i, (pid, p) in enumerate(sorted(d["people"].items()))
                      if not pid.startswith("tm:p:")]
        temp_table(con, "_pl", "pid varchar, name varchar, dob varchar, n bigint", new_people, STAGING)
        con.execute(f"""insert into silver.players (player_id, name, date_of_birth, _source, _version, _src_row)
                        select pid, name, try_cast(dob as timestamp), '{sid}', '{version}', n from _pl order by n""")
        ms = [(match[m["id"]], season[m["t"]], m["stage"], m["date"], team[m["home"]], team[m["away"]], m["hs"], m["as"], m["home"],
               m["away"], ("pens " + "-".join(map(str, m["pens"]))) if m["pens"] else ("aet" if m["et"] else None), i)
              for i, m in enumerate(d["matches"])]
        temp_table(con, "_ma", """mid varchar, sid varchar, round varchar, date date, h varchar, a varchar, hs integer, as_ integer,
                   hn varchar, an varchar, note varchar, n bigint""", ms, STAGING)
        con.execute(f"""insert into silver.matches (match_id, competition_id, season_id, round, date, home_team_id, away_team_id,
                        home_score, away_score, home_team_name, away_team_name, competition_type, result_note, record_status,
                        _source, _version, _src_row)
                        select mid, '{comp}', sid, round, date, h, a, hs, as_, hn, an, 'national_team_competition', note, 'complete',
                        '{sid}', '{version}', n from _ma order by n""")
        con.execute(f"""insert into silver.competition_seasons select '{comp}', sid, count(*), min(date), max(date), '{sid}',
                        '{version}' from _ma group by sid order by sid""")
        date_of = {m["id"]: m["date"] for m in d["matches"]}
        ev = [(f"{g['m']}:g{i}", date_of[g["m"]], match[g["m"]], g["min"], "Goals", team[g["team"]], g["team"], player[g["p"]],
               "own goal" if g["own"] else ("penalty" if g["pen"] else None), f"goal:{g['m']}:{i}", i) for i, g in enumerate(d["goals"])]
        ev += [(f"{k['m']}:s{i}", date_of[k["m"]], match[k["m"]], None, "Shootout", team[k["team"]], k["team"], player[k["p"]],
                "scored" if k["ok"] else "missed", f"shootout:{k['m']}:{i}", len(d["goals"]) + i) for i, k in enumerate(d["shootout"])]
        temp_table(con, "_ev", """eid varchar, date date, mid varchar, minute integer, type varchar, tid varchar, tname varchar,
                   pid varchar, descr varchar, k varchar, n bigint""", ev, STAGING)
        con.execute(f"""insert into silver.match_events select '{prov}:' || eid, date, mid, minute, type, tid, tname, pid, descr,
                        null, null, '{sid}', '{version}', n, k from _ev order by n""")
        lu = [(f"{mid}:{tn}:{p['p']}", date_of[mid], match[mid], player[p["p"]], team[tn], d["people"][p["p"]]["name"],
               "starting_lineup" if p["start"] else "substitutes", p["pos"] or None, str(p["num"]) if p["num"] else None)
              for mid, sides in d["appearances"].items() for tn, lst in sides.items() for p in lst]
        temp_table(con, "_lu", """k varchar, date date, mid varchar, pid varchar, tid varchar, name varchar, type varchar,
                   pos varchar, num varchar, n bigint""", [(*r, i) for i, r in enumerate(lu)], STAGING)
        con.execute(f"""insert into silver.lineups select '{prov}:' || k, date, mid, pid, tid, name, type, pos, num, null, '{sid}',
                        '{version}', n, k from _lu order by n""")
        tr = [(f"{prov}:{t['id']}:{st}", season[t["id"]], team[t["standings"][k]], st, i * 2 + k)
              for i, t in enumerate(d["tournaments"]) for k, st in ((0, "winner"), (1, "runner_up")) if len(t["standings"]) > k]
        temp_table(con, "_tr", "tid varchar, sid varchar, team varchar, stage varchar, n bigint", tr, STAGING)
        con.execute(f"insert into silver.trophies select tid, '{comp}', sid, team, stage, '{sid}', '{version}', n from _tr order by n")
        for t in ("_xw", "_se", "_te", "_pl", "_ma", "_ev", "_lu", "_tr"):
            con.execute(f"drop table {t}")
        return {"matches": len(ms), "match_events": len(ev), "lineups": len(lu), "players": len(new_people), "teams": len(teams),
                "seasons": len(season), "trophies": len(tr), "_excluded_not_men": 0}

    def _load_euro_history(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        """The final tournaments of the men's Euros 1960–2004 of euro_history.json (M04) in the canonical tables. The
        competition is the one of the Transfermarkt rows. A national team with the same name of its day as in the World
        Cup file is that canonical team; the Federal Republic of Yugoslavia stays a team of its own. A scorer tied to a
        person of the World Cups (`link_basis`) is that canonical player, recorded as `candidate`: evidence, never an
        anchor. Everybody else is a new canonical player of provider `international_results`. No line-ups: the source has
        none. The file holds the listed men's editions only: checked again here."""
        from ... import euro_history, wc_history
        sid = prov = self.source_id
        d = json.loads((bronze / "euro_history.json").read_text(encoding="utf-8"))
        if {e["year"] for e in d["editions"]} != set(euro_history.EDITIONS) or any(
                m["year"] not in euro_history.EDITIONS or not euro_history.EDITIONS[m["year"]]["days"][0] <= m["date"]
                <= euro_history.EDITIONS[m["year"]]["days"][1] for m in d["matches"]):
            raise ValueError("euro_history.json: matches outside the men's editions listed")
        con.execute(f"delete from meta.entity_external_ids where evidence_source = '{sid}'")
        wc = wc_history.load()
        wc_teams = {m[k] for m in wc["matches"] for k in ("home", "away")} | {n for t in wc["squads"].values() for n in t}
        comp = ids.canonical_id("competition", "transfermarkt", "EURO")
        season = {e["year"]: ids.canonical_id("season", prov, f"EURO-{e['year']}") for e in d["editions"]}
        teams = sorted({n for e in d["editions"] for n in e["teams"]})
        team = {n: ids.canonical_id("team", "fjelstul" if n in wc_teams else prov, n) for n in teams}
        scorers = sorted({g["p"] for g in d["goals"]})      # `people` also holds scorers of the qualifiers: no fact here

        def canonical(pid: str) -> tuple[str, str]:
            if pid.startswith("tm:p:"):
                return ids.canonical_id("player", "transfermarkt", pid.split(":")[2]), "candidate"
            if pid in wc["people"]:
                return ids.canonical_id("player", "fjelstul", wc["people"][pid]["fid"]), "candidate"
            return ids.canonical_id("player", prov, pid), "anchor"

        player = {pid: canonical(pid) for pid in scorers}
        match = {m["id"]: ids.canonical_id("match", prov, m["id"]) for m in d["matches"]}
        xw = [(season[y], "season", f"EURO-{y}", 1.0, "anchor") for y in season]
        xw += [(team[n], "team", n, *((0.9, "candidate") if n in wc_teams else (1.0, "anchor"))) for n in teams]
        xw += [(match[m], "match", m, 1.0, "anchor") for m in match]
        xw += [(cid, "player", pid, 0.8 if st == "candidate" else 1.0, st) for pid, (cid, st) in player.items()]
        temp_table(con, "_xw", "cid varchar, et varchar, ext varchar, conf double, st varchar", xw, STAGING)
        con.execute(f"""insert into meta.entity_external_ids select cid, et, '{prov}', ext, null, null, conf, st, '{sid}',
                        '{ts}', '{ts}' from _xw order by et, ext""")
        con.execute(f"""insert into silver.competitions (competition_id, code, name, type, _source, _version, _src_row)
                        values ('{comp}', 'EURO', 'UEFA European Championship', 'national_team_competition', '{sid}', '{version}', 0)""")
        temp_table(con, "_se", "sid varchar, label varchar, y integer, n bigint",
                   [(season[y], f"Euro {y}", y, i) for i, y in enumerate(sorted(season))], STAGING)
        con.execute(f"insert into silver.seasons select sid, label, y, y, '{sid}', '{version}', n from _se order by n")
        temp_table(con, "_te", "tid varchar, name varchar, n bigint", [(team[n], n, i) for i, n in enumerate(teams)], STAGING)
        con.execute(f"insert into silver.teams select tid, 'national_team', name, name, '{sid}', '{version}', n from _te order by n")
        new_people = [(cid, d["people"][pid]["name"], i) for i, (pid, (cid, st)) in enumerate(player.items()) if st == "anchor"]
        temp_table(con, "_pl", "pid varchar, name varchar, n bigint", new_people, STAGING)
        con.execute(f"""insert into silver.players (player_id, name, _source, _version, _src_row)
                        select pid, name, '{sid}', '{version}', n from _pl order by n""")

        def note(m: dict) -> str | None:
            if m["pens"]:
                return "pens " + "-".join(map(str, m["pens"]))
            return "aet, drawing of lots" if m["toss"] else "aet" if m["et"] else None

        # the scorers of the two controls disagree: the match is there, but it may not feed a question
        ms = [(match[m["id"]], season[m["year"]], m["stage"], m["date"], team[m["home"]], team[m["away"]], m["hs"], m["as"], m["home"],
               m["away"], note(m), "incomplete" if m["check"]["goals"] == "conflict" else "complete", i) for i, m in enumerate(d["matches"])]
        temp_table(con, "_ma", """mid varchar, sid varchar, round varchar, date date, h varchar, a varchar, hs integer, as_ integer,
                   hn varchar, an varchar, note varchar, st varchar, n bigint""", ms, STAGING)
        con.execute(f"""insert into silver.matches (match_id, competition_id, season_id, round, date, home_team_id, away_team_id,
                        home_score, away_score, home_team_name, away_team_name, competition_type, result_note, record_status,
                        _source, _version, _src_row)
                        select mid, '{comp}', sid, round, date, h, a, hs, as_, hn, an, 'national_team_competition', note, st,
                        '{sid}', '{version}', n from _ma order by n""")
        con.execute(f"""insert into silver.competition_seasons select '{comp}', sid, count(*), min(date), max(date), '{sid}',
                        '{version}' from _ma group by sid order by sid""")
        date_of = {m["id"]: m["date"] for m in d["matches"]}
        ev = [(f"{g['m']}:g{i}", date_of[g["m"]], match[g["m"]], g["min"], team[g["team"]], g["team"], player[g["p"]][0],
               "own goal" if g["own"] else ("penalty" if g["pen"] else None), f"goal:{g['m']}:{i}", i) for i, g in enumerate(d["goals"])]
        temp_table(con, "_ev", """eid varchar, date date, mid varchar, minute integer, tid varchar, tname varchar, pid varchar,
                   descr varchar, k varchar, n bigint""", ev, STAGING)
        con.execute(f"""insert into silver.match_events select '{prov}:' || eid, date, mid, minute, 'Goals', tid, tname, pid, descr,
                        null, null, '{sid}', '{version}', n, k from _ev order by n""")
        tr = [(f"{prov}:EURO-{e['year']}:{st}", season[e["year"]], team[e[st]], st, i * 2 + k)
              for i, e in enumerate(d["editions"]) for k, st in ((0, "winner"), (1, "runner_up"))]
        temp_table(con, "_tr", "tid varchar, sid varchar, team varchar, stage varchar, n bigint", tr, STAGING)
        con.execute(f"insert into silver.trophies select tid, '{comp}', sid, team, stage, '{sid}', '{version}', n from _tr order by n")
        for t in ("_xw", "_se", "_te", "_pl", "_ma", "_ev", "_tr"):
            con.execute(f"drop table {t}")
        return {"matches": len(ms), "match_events": len(ev), "players": len(new_people), "teams": len(teams),
                "seasons": len(season), "trophies": len(tr), "_excluded_not_men": 0}

    def _load_wikidata(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        sid = self.source_id
        con.execute(f"delete from meta.entity_external_ids where evidence_source = '{sid}'")   # rows of older versions
        awards = json.loads((bronze / "awards.json").read_text(encoding="utf-8"))
        # men's football only (perimeter.py): a row without an explicit male classification never enters silver
        men = perimeter.award_rows(awards)
        excluded = sum(len(awards.get(k, [])) for k in perimeter.AWARD_KEYS) - len(men)
        rows = [(award, r.get("year"), str(r["tm"]) if r.get("tm") is not None else None, r.get("label"), r.get("qid"), i)
                for i, (award, r) in enumerate(men)]
        temp_table(con, "_aw", "award varchar, year integer, tm varchar, label varchar, qid varchar, n bigint", rows, STAGING)
        con.execute(f"""insert into silver.awards select a.award, a.year, x.canonical_entity_id, a.label, a.qid, '{sid}',
            '{version}', a.n from _aw a left join meta.entity_external_ids x on x.entity_type = 'player'
            and x.provider_id = 'transfermarkt' and x.mapping_status = 'anchor' and x.external_id = a.tm order by a.award, a.n""")
        # managers.json holds Wikidata only (QID, date of birth, normalised labels): the Transfermarkt coach names of
        # the crosswalk are matched to the labels here, with the rule of managers.from_file
        from ...managers import from_file
        tm_names = [n for (n,) in con.execute("""select distinct external_id from meta.entity_external_ids
            where entity_type = 'coach' and provider_id = 'transfermarkt' order by 1""").fetchall()]
        managers = from_file(json.loads((bronze / "managers.json").read_text(encoding="utf-8")), tm_names)
        temp_table(con, "_mg", "name varchar, qid varchar, dob date, n bigint",
                   [(k, v.get("qid"), v.get("dob"), i) for i, (k, v) in enumerate(sorted(managers.items()))], STAGING)
        con.execute(f"""insert into silver.coaches select x.canonical_entity_id, m.name, m.dob, '{sid}', '{version}', m.n
            from _mg m join meta.entity_external_ids x on x.entity_type = 'coach' and x.provider_id = 'transfermarkt'
            and x.external_id = m.name order by m.n""")
        spells = json.loads((bronze / "wd_careers.json").read_text(encoding="utf-8"))["spells"]
        temp_table(con, "_sp", "pid varchar, team varchar, s integer, e integer, apps integer, n bigint",
                   [(str(p), str(t), s, e, a, i) for i, (p, t, s, e, a) in enumerate(spells)], STAGING)
        con.execute(f"""insert into silver.player_team_spells select p.canonical_entity_id, t.canonical_entity_id, s.s, s.e,
            s.apps, '{sid}', '{version}', s.n from _sp s
            left join meta.entity_external_ids p on p.entity_type = 'player' and p.provider_id = 'transfermarkt'
              and p.mapping_status = 'anchor' and p.external_id = s.pid
            left join meta.entity_external_ids t on t.entity_type = 'team' and t.provider_id = 'transfermarkt'
              and t.mapping_status = 'anchor' and t.external_id = s.team order by s.n""")
        for t in ("_aw", "_mg", "_sp"):
            con.execute(f"drop table {t}")
        counts = {t: con.execute(f"select count(*) from silver.{t} where _source = '{sid}'").fetchone()[0]
                  for t in ("awards", "coaches", "player_team_spells")}
        return counts | {"_excluded_not_men": excluded}


def static_adapters() -> list[StaticFiles]:
    return [
        StaticFiles("wikidata_static", ("awards.json", "managers.json", "wd_careers.json")),
        # the World Cups of intl_lineups.json (2006–2022) and the men's World Cups 1930–2002 (M02)
        StaticFiles("fjelstul_worldcup", ("intl_lineups.json", "wc_history.json")),
        StaticFiles("wikipedia_euro", ("intl_lineups.json",)),         # the Euros of intl_lineups.json
        # the men's European Championships 1960–2004 (M04): one file, two sources
        StaticFiles("international_results", ("euro_history.json",)),
        StaticFiles("openfootball_euro", ("euro_history.json",)),
        # the matches and scorers of the Italian clubs since 1927 (M03); after Fjelstul, whose players it may meet
        StaticFiles("wikipedia_it_clubs", ("club_history.json",)),
        StaticFiles("openfootball_worldcup", ("openfootball_wc2026.json",)),
        StaticFiles("wikimedia_assets", ("crests.json", "photos.json", "assets_sources.json")),
        StaticFiles("football_logos", ("logos_map.json",)),
    ]
