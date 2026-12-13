"""Ballon d'Or and European Golden Shoe winners from Wikidata (CC0), matched by Transfermarkt player ID (SPEC §0.9, v17).

Decision of the user (v17): Wikidata is the source of these two rolls of honour, which the Transfermarkt dataset does not
have. Wikidata is incomplete and sometimes wrong on them (in Nov 2026 the Golden Shoe lists the World Cup top scorers
Klose 2006 and Müller 2010, misses several years and the shared awards; the Ballon d'Or misses the FIFA years
2010-2017), so a year is used only when it can be trusted:

- Ballon d'Or: exactly one winner with a Transfermarkt ID that the dataset knows (men only), a ceremony before the
  dataset snapshot (no year after 2025);
- Golden Shoe: the winner must be, in the season that ends in that year, the clear top scorer of the five leagues in
  the dataset (complete goal records, nobody level with him): a shared award or a wrong entry cannot pass.

Men's football only (PR 38, B1): a winner is kept only when Wikidata states exactly one sex or gender, male (P21 =
Q6581097), and the award itself is not classed as women's football (P2094); a missing, multiple or other value is not
evidence of men's football and the row is left out. A Transfermarkt id is never taken as evidence: women players have
Transfermarkt ids too. Only the number of rows left out is kept, never who they are (no women's data in the file).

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
MALE = "Q6581097"                       # Wikidata P21 value "male"
WOMENS_FOOTBALL = "Q606060"             # Wikidata P2094 (competition class) "women's association football"
# ceremonies up to the year before the data snapshot (6 July 2026 -> 2025: the 2026 ceremony is not in its window)
LAST_YEAR = int(SNAPSHOT[:4]) - 1


def sex_of(values: set[str]) -> str:
    """'male' only for exactly one stated value, male; 'female' if female is stated; otherwise 'unknown'."""
    if values == {MALE}:
        return "male"
    return "female" if "Q6581072" in values else "unknown"


def classify(rows: dict[str, list[dict]], sexes: dict[str, set[str]], award_classes: dict[str, set[str]]) -> dict:
    """The file content: the rows of men only, plus how many were left out and why (counts only)."""
    out: dict = {}
    excluded: dict[str, dict[str, int]] = {}
    for key in AWARDS:
        womens_award = WOMENS_FOOTBALL in award_classes.get(key, set())
        kept, ex = [], {"female": 0, "unknown": 0, "womens_award": 0}
        for r in rows.get(key, []):
            sex = sex_of(sexes.get(r["qid"], set()))
            if womens_award:
                ex["womens_award"] += 1
            elif sex != "male":
                ex[sex] += 1
            else:
                kept.append({k: v for k, v in r.items() if k != "sex"} | {"sex": "male"})
        out[key] = kept
        excluded[key] = ex
    out["perimeter"] = {
        "rule": "uomini soli: P21 = Q6581097 (male) come unico valore e premio non classificato P2094 = Q606060",
        "award_classes": {k: sorted(award_classes.get(k, set())) for k in AWARDS},
        "excluded": excluded,
    }
    return out


def _fetch_sexes(qid: str) -> dict[str, set[str]]:
    rows = sparql(f"""SELECT ?p (GROUP_CONCAT(DISTINCT STR(?g); separator=" ") AS ?gs) WHERE {{
                      ?p p:P166/ps:P166 wd:{qid} . OPTIONAL {{ ?p wdt:P21 ?g }} }} GROUP BY ?p""")
    return {r["p"].rsplit("/", 1)[-1]: {g.rsplit("/", 1)[-1] for g in r.get("gs", "").split()} for r in rows}


def _fetch_classes(qid: str) -> set[str]:
    return {r["c"].rsplit("/", 1)[-1] for r in sparql(f"SELECT ?c WHERE {{ wd:{qid} wdt:P2094 ?c }}")}


def refresh() -> dict:
    raw: dict[str, list[dict]] = {}
    sexes: dict[str, set[str]] = {}
    classes: dict[str, set[str]] = {}
    for key, qid in AWARDS.items():
        rows = sparql(f"""SELECT ?p ?t ?tm ?l WHERE {{ ?p p:P166 ?st . ?st ps:P166 wd:{qid} . OPTIONAL {{ ?st pq:P585 ?t }}
                          OPTIONAL {{ ?p wdt:P2446 ?tm }} OPTIONAL {{ ?p rdfs:label ?l FILTER(lang(?l) = "en") }} }}""")
        raw[key] = sorted(({"qid": r["p"].rsplit("/", 1)[-1], "year": int(r["t"][:4]) if r.get("t") else None,
                            "tm": int(r["tm"]) if r.get("tm", "").isdigit() else None, "label": r.get("l", "")} for r in rows),
                          key=lambda x: (x["year"] or 0, x["qid"]))
        sexes |= _fetch_sexes(qid)
        classes[key] = _fetch_classes(qid)
    return classify(raw, sexes, classes)


def men_rows(raw: dict, key: str) -> list[dict]:
    """The rows of one award that are classified as men's football (the only ones any consumer may use)."""
    return [r for r in raw.get(key, []) if r.get("sex") == "male"]


def load_raw() -> dict[str, list[dict]]:
    return json.loads(STATIC.read_text(encoding="utf-8")) if STATIC.exists() else {}


def trusted(t) -> dict[str, dict[int, int]]:
    """award -> year -> Transfermarkt player id, only for the years that pass the checks above."""
    raw = load_raw()
    by = {k: defaultdict(set) for k in AWARDS}
    for k in AWARDS:
        for r in men_rows(raw, k):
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
