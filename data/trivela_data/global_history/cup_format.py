"""How many matches the edition of a cup should have. A league says it with its number of clubs; a knock-out does not (replays, byes), so three
things that do not come from our matches are used, in this order:

1. a super cup is one tie of two clubs, in one match or two;
2. the number of matches the article of the edition declares in its own box, when the languages that declare it agree;
3. the number of clubs entered, declared in the box: N clubs are N-1 ties; when all of them are here and each has a winner, nothing is missing.

`cup_edition` keeps what was found, with the ties that a bracket shows to be missing. A bracket without holes is not a proof by itself: a club
beaten in the first round and wholly unknown leaves no hole. Such an edition keeps no expected number.
"""

from __future__ import annotations

import re
from collections import defaultdict

from . import comps
from .store import bulk
from .wiki import Pages

BOX = re.compile(r"^\s*\|\s*(num_teams|teams|participantes|participants|mannschaften|matches|num_matches|partidos|spiele)\s*=\s*([^\n]*)", re.MULTILINE | re.IGNORECASE)
CLUBS = {"num_teams", "teams", "participantes", "participants", "mannschaften"}
CUPS = tuple(c.code for c in comps.COMPS if c.cls in ("cup", "supercup", "europe", "world"))


def number(text: str) -> int | None:
    """The number a box declares, when it is one: «64», «{{formatnum:6375}}», «48 équipes»; not «48+8», «36 (82 with the qualifiers)», «108 (110 planned)»."""
    t = re.sub(r"<ref[^>]*/>|<ref.*?(?:</ref>|$)|<small>\s*\(?(?:ida|andata|hin|home)[^<]*</small>|\{\{\s*formatnum:\s*(\d+)\s*\}\}", lambda m: m[1] or "", text, flags=re.IGNORECASE)
    t = re.sub(r"\[\[[^\]|]*\||\]\]|\[\[|'{2,}|<[^>]*>", " ", t)
    ns = re.findall(r"\d+", t)
    return int(ns[0]) if len(ns) == 1 and int(ns[0]) > 0 else None


def declared() -> dict[tuple[str, int], dict[str, dict[str, int]]]:
    """(competition, first year) -> {clubs | matches: {language: number}} from the boxes of the pinned articles of the editions."""
    from .readers import cup_articles, german_articles, romance_cups

    out: dict[tuple[str, int], dict[str, dict[str, int]]] = defaultdict(lambda: {"clubs": {}, "matches": {}})
    for name, lang, edition in (("cups_en", "en", cup_articles.edition), ("cups_fr", "fr", lambda t: romance_cups.edition("fr", t)), ("cups_es", "es", lambda t: romance_cups.edition("es", t)),
                                ("finals_de", "de", german_articles.edition)):
        p = Pages(name, lang)
        for t in sorted(p.refs):
            e = edition(p.refs[t][0]) if not re.search(r"final|qualif|round|phase|runde", p.refs[t][0], re.IGNORECASE) else None
            if e and e[0] in CUPS:
                for k, v in BOX.findall(p.text(t)[:8000]):
                    if n := number(v):
                        out[e]["clubs" if k.lower() in CLUBS else "matches"].setdefault(lang, n)
    return out


def ties(con) -> dict[tuple[str, int], dict[str, int]]:
    """`open` ties are level on goals, on goals away and without penalties: a replay is missing, or a coin decided. (competition, year) -> clubs, ties, ties without a winner, matches; the qualifying rounds that belong to an edition are in it."""
    rows = con.execute("""with m as (select comp, y, stage, match_id, date, home_id < away_id hf, least(home_id, away_id) a, greatest(home_id, away_id) b, hs, a_s, pen_h, pen_a, aet from match where comp in (select unnest(?)) and status is distinct from 'void'),
        t as (select comp, y, a, b, count(*) n, sum(case when hf then hs - a_s else a_s - hs end) agg, bool_or(pen_h is not null) pens, sum(case when hf then -a_s else a_s end) away from m group by all),
        c as (select comp, y, count(distinct x) clubs, count(*) / 2 matches, count(*) filter (where stage = 'qualifying') / 2 early from (select comp, y, stage, unnest([a, b]) x from m) group by all)
        select comp, y, any_value(clubs), count(*), count(*) filter (where not coalesce(pens, false) and coalesce(agg, 0) = 0 and coalesce(away, 0) = 0), any_value(matches), any_value(early) from t join c using (comp, y) group by 1, 2""", [list(CUPS)]).fetchall()
    return {(c, y): {"clubs": n, "ties": k, "open": o, "matches": int(m), "early": int(e)} for c, y, n, k, o, m, e in rows}


def decide(comp: str, got: dict | None, said: dict) -> tuple[int | None, int | None, str]:
    """(clubs, matches, why) of an edition."""
    ms, cs = set(said["matches"].values()), set(said["clubs"].values())
    clubs = next(iter(cs)) if len(cs) == 1 else None
    who = ", ".join(sorted(said["matches"]))
    if (comps.BY_CODE[comp].cls == "supercup" or comp in ("EUR.SC", "WOR.IC")) and got and got["clubs"] == 2 and got["ties"] == 1 and not got["open"]:
        return 2, got["matches"], "formato: una sfida fra due club"
    if len(ms) == 1:
        n = next(iter(ms))
        if not got or got["matches"] <= n:
            return clubs, n, f"partite dichiarate dalla voce dell'edizione ({who})"
        if got["early"] and got["matches"] - got["early"] <= n:
            return clubs, None, f"dal tabellone principale {got['matches'] - got['early']} partite su {n} dichiarate dalla voce ({who}); i turni preliminari non hanno un numero dichiarato"
        return clubs, None, f"la voce ({who}) dichiara {n} partite, qui {got['matches']}: perimetro da chiarire"
    if len(ms) > 1:
        return clubs, None, "le voci dichiarano numeri diversi: " + ", ".join(f"{k} {v}" for k, v in sorted(said["matches"].items()))
    if clubs and got and got["clubs"] == clubs and got["ties"] == clubs - 1 and not got["open"]:
        return clubs, got["matches"], f"tabellone chiuso: {clubs} iscritte, {clubs - 1} sfide, tutte decise"
    return clubs, None, ""


def run(con) -> dict[str, int]:
    said, got = declared(), ties(con)
    con.execute("""create or replace table cup_edition(comp varchar, y integer, clubs_declared integer, clubs integer, ties integer, ties_missing integer, ties_open integer, matches integer, matches_expected integer, basis varchar)""")
    out, up = [], []
    for c, y in con.execute("select comp, y from edition where comp in (select unnest(?)) and matches_expected is null order by 1, 2", [list(CUPS)]).fetchall():
        g, s = got.get((c, y)), said.get((c, y), {"clubs": {}, "matches": {}})
        n, m, why = decide(c, g, s)
        out.append({"comp": c, "y": y, "clubs_declared": n, "clubs": g and g["clubs"], "ties": g and g["ties"], "ties_missing": g and max(g["clubs"] - 1 - g["ties"], 0), "ties_open": g and g["open"], "matches": g and g["matches"],
                    "matches_expected": m, "basis": why})
        if m or n:
            up.append({"comp": c, "y": y, "n": n, "m": m, "why": why})
    bulk(con, "cup_edition", out)
    con.execute("create or replace temp table _ce(comp varchar, y integer, n integer, m integer, why varchar)")
    bulk(con, "_ce", up)
    con.execute("update edition e set teams = coalesce(e.teams, c.n), matches_expected = c.m, basis = nullif(c.why, '') from _ce c where e.comp = c.comp and e.y = c.y")
    return {"editions": len(out), "with an expected number": sum(r["matches_expected"] is not None for r in out)}
