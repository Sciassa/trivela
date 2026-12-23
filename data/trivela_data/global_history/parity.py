"""Nothing may leave the warehouse unnoticed: every build is compared with the last accepted one, `data/history/warehouse_baseline.json.gz`.

Compared edition by edition, never as one total: what each source tells (matches, goals, line-up rows, cards), what the warehouse knows (matches,
known scores, every scorer, two elevens) and the goals of the benchmark players. A drop is a loss until `data/history/parity_exceptions.csv` explains
it (kind, comp, season, source, up_to, reason): the exception allows that many facts in that edition and no more.

`python -m trivela_data.global_history parity` lists the losses, `parity --accept` writes the new baseline: only when nothing is unexplained.
"""

from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[2] / "history"
BASELINE, EXCEPTIONS = HERE / "warehouse_baseline.json.gz", HERE / "parity_exceptions.csv"


def measure(con) -> dict[str, int]:
    """«kind|competition|season|source» -> how many."""
    out: dict[str, int] = {}
    for kind, sql in (
        ("told: matches", "select comp, season, source_id, count(*) from claim.match group by all"),
        ("told: goals", "select comp, season, source_id, count(*) from claim.goal join claim.match using (source_id, key) group by all"),
        ("told: line-ups", "select comp, season, source_id, count(*) from claim.lineup join claim.match using (source_id, key) group by all"),
        ("told: cards", "select comp, season, source_id, count(*) from claim.card join claim.match using (source_id, key) group by all"),
        ("known: matches", "select comp, season, '', count(*) from fact group by all"),
        ("known: scores", "select comp, season, '', count(*) filter (where result) from fact group by all"),
        ("known: scorers", "select comp, season, '', count(*) filter (where scorers) from fact group by all"),
        ("known: line-ups", "select comp, season, '', count(*) filter (where lineups) from fact group by all"),
    ):
        out |= {f"{kind}|{c}|{s}|{src}": n for c, s, src, n in con.execute(sql).fetchall() if n}
    from . import stats
    from .report import benchmarks

    stats.install(con)
    out |= {f"benchmark|{b['comps']}|{b['measure']}|{b['qid']} {b['team_tm']}": b["counted"] for b in benchmarks(con) if b["counted"]}
    return out


def allowed() -> dict[str, tuple[int, str]]:
    if not EXCEPTIONS.exists():
        return {}
    with EXCEPTIONS.open(encoding="utf-8") as f:
        return {f"{r['kind']}|{r['comp']}|{r['season']}|{r['source']}": (int(r["up_to"]), r["reason"]) for r in csv.DictReader(f)}


def losses(old: dict[str, int], new: dict[str, int], excused: dict[str, tuple[int, str]]) -> list[tuple[str, int, int]]:
    """(what, before, now) of every drop that no exception covers."""
    return [(k, n, new.get(k, 0)) for k, n in sorted(old.items()) if n - new.get(k, 0) > excused.get(k, (0, ""))[0]]


def baseline() -> dict[str, int]:
    return json.loads(gzip.decompress(BASELINE.read_bytes())) if BASELINE.exists() else {}


def accept(new: dict[str, int]) -> None:
    BASELINE.write_bytes(gzip.compress(json.dumps(new, ensure_ascii=False, sort_keys=True, indent=0).encode(), mtime=0))


def check(con, take: bool = False, log=print) -> list[tuple[str, int, int]]:
    old, new = baseline(), measure(con)
    bad = losses(old, new, allowed())
    log(f"facts before {sum(n for k, n in old.items() if k.startswith('told')):,}, now {sum(n for k, n in new.items() if k.startswith('told')):,}; unexplained losses: {len(bad)}")
    for k, a, b in bad[:60]:
        log(f"  {k}: {a} -> {b}")
    if take and not bad:
        accept(new)
        log("baseline written")
    return bad
