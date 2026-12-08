"""Ballon d'Or and European Golden Shoe winners from Wikidata (CC0), matched by Transfermarkt player ID (SPEC §0.9, v17).

Decision of the user (v17): Wikidata is the source of these two rolls of honour, which the Transfermarkt dataset does not
have. Wikidata is incomplete and sometimes wrong on them (in Nov 2026 the Golden Shoe lists the World Cup top scorers
Klose 2006 and Müller 2010, misses several years and the shared awards; the Ballon d'Or misses the FIFA years
2010-2017), so a year is used only when it can be trusted:

- Ballon d'Or: exactly one winner with a Transfermarkt ID that the dataset knows (men only), a ceremony before the
  dataset snapshot (no year after 2025);
- Golden Shoe: the winner must be, in the season that ends in that year, the clear top scorer of the five leagues in
  the dataset (complete goal records, nobody level with him): a shared award or a wrong entry cannot pass.

The raw query result is versioned in data/static/awards.json so that generation is offline and reproducible.
Refresh with:  uv run python -m trivela_data.awards
"""

from __future__ import annotations

import json
from collections import defaultdict

from .managers import sparql
from .paths import ROOT
from .tm_core import SNAPSHOT

STATIC = ROOT / "static" / "awards.json"
AWARDS = {"pallone": "Q166177", "scarpa": "Q233454"}
# ceremonies up to the year before the data snapshot (6 July 2026 -> 2025: the 2026 ceremony is not in its window)
LAST_YEAR = int(SNAPSHOT[:4]) - 1


def refresh() -> dict:
    out: dict[str, list[dict]] = {}
    for key, qid in AWARDS.items():
        rows = sparql(f"""SELECT ?p ?t ?tm ?l WHERE {{ ?p p:P166 ?st . ?st ps:P166 wd:{qid} . OPTIONAL {{ ?st pq:P585 ?t }}
                          OPTIONAL {{ ?p wdt:P2446 ?tm }} OPTIONAL {{ ?p rdfs:label ?l FILTER(lang(?l) = "en") }} }}""")
        out[key] = sorted(({"qid": r["p"].rsplit("/", 1)[-1], "year": int(r["t"][:4]) if r.get("t") else None,
                            "tm": int(r["tm"]) if r.get("tm", "").isdigit() else None, "label": r.get("l", "")} for r in rows),
                          key=lambda x: (x["year"] or 0, x["qid"]))
    return out


def load_raw() -> dict[str, list[dict]]:
    return json.loads(STATIC.read_text(encoding="utf-8")) if STATIC.exists() else {}


def trusted(t) -> dict[str, dict[int, int]]:
    """award -> year -> Transfermarkt player id, only for the years that pass the checks above."""
    raw = load_raw()
    by = {k: defaultdict(set) for k in AWARDS}
    for k, rows in raw.items():
        for r in rows:
            if r["year"]:
                by[k][r["year"]].add(r["tm"])
    out: dict[str, dict[int, int]] = {"pallone": {}, "scarpa": {}}
    for y, ids in by["pallone"].items():
        men = {i for i in ids if i and i in t.players}
        if y <= LAST_YEAR and len(men) == 1 and len(ids - {None}) == 1:
            out["pallone"][y] = next(iter(men))
    # Golden Shoe: verified on the goals of the five leagues, season (y-1)/y
    for y, ids in by["scarpa"].items():
        if len(ids) != 1 or None in ids:
            continue
        pid = next(iter(ids))
        season = y - 1
        if pid not in t.players or not all(t.valid_seasons(c, None, "goal").get(season) for c in ("IT1", "GB1", "ES1", "L1", "FR1")):
            continue
        goals = {int(p): int(n) for p, n in t.q(f"""select pg.pid, sum(pg.goals) from pg join gm using(gid)
                    where gm.comp in ('IT1','GB1','ES1','L1','FR1') and gm.season = {season} group by 1""")}
        best = max(goals.values(), default=0)
        if goals.get(pid) == best and sum(1 for v in goals.values() if v == best) == 1:
            out["scarpa"][y] = pid
    return out


if __name__ == "__main__":
    STATIC.write_text(json.dumps(refresh(), ensure_ascii=False, indent=1), encoding="utf-8")
    print(STATIC)
