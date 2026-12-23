"""The completeness matrix: club × competition × season × domain (SPEC §0.17), and the list of what is missing.

Expected matches come from outside the list of matches: in Serie A from the format of the championship (facts.SERIE_A_SIZE),
elsewhere from the summary table of the season article (declared.py), a second statement by the same source, marked as such.
States: completo · parziale · assente · non applicabile · non verificabile · in conflitto.
"""

from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict

from . import build, comps, declared, facts, wiki
from .clubs import BY_KEY

DOMAINS = ("matches", "result", "scorers")
# what no usable source tells match by match before 2012/13 (docs/data-pipeline/reports/m03-fonti.md)
ABSENT = ("line-ups", "bench", "substitutions", "appearances", "cards", "assists", "formation")
MODERN = 2012


def state(got: int, expected: int | None, conflicts: int = 0) -> str:
    if expected is None:
        return "non verificabile"
    if expected == 0:
        return "non applicabile"
    if conflicts:
        return "in conflitto"
    return "completo" if got == expected else "assente" if got == 0 else "parziale"


def expected(club: str, season: str, pages: dict, known: dict) -> tuple[dict[str, dict], dict]:
    """What the season article declares: matches and goals per competition, goals per player."""
    ref = pages[club][season]
    text = wiki.text(ref)
    team: dict[str, dict] = defaultdict(lambda: {"played": 0, "gf": 0, "ga": 0})
    for e in declared.team(text, season):
        for k in ("played", "gf", "ga"):
            team[e["comp"]][k] += e[k]
    return dict(team), declared.players(text, season)


def matrix(data: dict, club: str, with_pages: bool = True) -> list[dict]:
    """One row per season and competition of a club. `with_pages`: read the declared tables (needs the cached pages)."""
    by: dict[tuple, list[dict]] = defaultdict(list)
    for m in data["matches"]:
        if club in (m["hk"], m["ak"]):
            by[(m["s"], m["c"])].append(m)
    rows = []
    for season in sorted(data["pages"].get(club, {})):
        dec = expected(club, season, data["pages"], data["people"])[0] if with_pages else {}
        y = int(season[:4])
        for comp in sorted({c for s, c in by if s == season} | set(dec), key=lambda c: (list(comps.COMPS).index(c))):
            ms = by.get((season, comp), [])
            d = dec.get(comp)
            exp, basis = (d["played"], "tabella della voce") if d else (None, "")
            if comp == "IT1" and y in facts.SERIE_A_SIZE:
                extra = sum(1 for m in ms if "spareggio" in (m["r"] or "").lower())
                exp, basis = 2 * (facts.SERIE_A_SIZE[y] - 1) + extra, "formula del campionato" + (" + spareggio" if extra else "")
            gf = sum(m["sc"][m["ak"] == club] for m in ms)
            ga = sum(m["sc"][m["hk"] == club] for m in ms)
            full = sum(m["gs"] in ("1", "2", "t") for m in ms)
            aw = sum(m["gs"] == "a" for m in ms)
            clash = sum(m["st"] == "x" for m in ms)
            disputed = sum(m["gs"] == "x" for m in ms)
            goals_ok = None if not d else (d["played"], d["gf"], d["ga"]) == (len(ms), gf, ga)
            rows.append({"club": club, "season": season, "comp": comp, "name": comps.label(comp), "class": comps.COMPS[comp][1],
                         "expected": exp, "basis": basis, "matches": len(ms), "with_result": len(ms), "scorers_complete": full,
                         "awarded": aw, "scorers_disputed": disputed, "scorers_incomplete": sum(m["gs"] == "i" for m in ms),
                         "two_accounts": sum(len({s[0].split(":")[0] for s in m["src"]}) == 2 for m in ms), "gf": gf, "ga": ga,
                         "declared": f"{d['played']}/{d['gf']}/{d['ga']}" if d else "", "table_agrees": goals_ok,
                         "matches_state": state(len(ms), exp, clash),
                         "scorers_state": "in conflitto" if disputed else state(full + aw, len(ms) if exp is None else exp),
                         "lineups_state": "completo (Transfermarkt)" if y >= MODERN and comp in ("IT1", "CIT", "CL", "EL", "ECL", "SCI") else "assente"})
    return rows


def player_check(data: dict, club: str) -> list[dict]:
    """Season by season, the goals the matches give a player against the goals his row of the table declares."""
    people = data["people"]
    title_of = {p: v["n"] for p, v in people.items()}
    c = facts.con(data)
    got: dict[tuple, int] = {}
    for s, comp, pid, n in c.execute("""select season, comp, pid, sum(goals)::int from scorers_by_season where club = ?
                                        group by all having sum(goals) > 0""", [club]).fetchall():
        got[(s, comp, pid)] = n
    known = {t: v for t, v in data["titles"].items()} if "titles" in data else {}
    out = []
    for season in sorted(data["pages"].get(club, {})):
        table = expected(club, season, data["pages"], people)[1]
        if not table:
            continue
        # a row is tied to a scorer by the article, or by the name among this season's scorers of the club, when one only fits
        here = {pid for (s, _, pid) in got if s == season}
        names = defaultdict(set)
        for pid in here:
            for n in {title_of.get(pid, pid), *people.get(pid, {}).get("al", [])}:
                names[build.norm(n)].add(pid)
                names[build.norm(n).split(" ")[-1]].add(pid)
        dec: Counter = Counter()
        for who, row in table.items():
            pid = known.get(who)
            if pid not in here:
                fit = names.get(build.norm(who)) or names.get(build.norm(who).split(" ")[-1]) or set()
                pid = next(iter(fit)) if len(fit) == 1 else f"?{who}"
            for comp, (_, g) in row.items():
                if g:
                    dec[(comp, pid)] += g
        comps_told = {comp for row in table.values() for comp in row}
        mine = {(comp, pid): n for (s, comp, pid), n in got.items() if s == season and comp in comps_told}
        for k in sorted(set(mine) | set(dec), key=str):
            if mine.get(k, 0) != dec.get(k, 0):
                out.append({"club": club, "season": season, "comp": k[0], "player": title_of.get(k[1], k[1]), "matches": mine.get(k, 0),
                            "table": dec.get(k, 0)})
    return out


def missing(data: dict, club: str | None = None) -> list[dict]:
    """Match by match, what keeps the record from being complete."""
    why = {"i": "marcatori incompleti", "x": "marcatori in conflitto fra le due voci", "a": "gara decisa a tavolino: i gol non contano"}
    out = []
    for m in data["matches"]:
        if club and club not in (m["hk"], m["ak"]):
            continue
        if m["gs"] in why or m["st"] == "x":
            out.append({"id": m["id"], "season": m["s"], "comp": m["c"], "date": m["d"], "match": f"{m['h']}-{m['a']} {m['sc'][0]}-{m['sc'][1]}",
                        "why": "risultato in conflitto" if m["st"] == "x" else why[m["gs"]], "sources": [s[0] for s in m["src"]]})
    return out


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def summary(rows: list[dict]) -> str:
    by = defaultdict(list)
    for r in rows:
        by[(r["class"], r["name"])].append(r)
    out = ["| Competizione | Stagioni | Partite attese | Acquisite | Marcatori completi | A tavolino | In conflitto | Incomplete |", "|---|---|---|---|---|---|---|---|"]
    for (_, name), rs in sorted(by.items(), key=lambda kv: -sum(r["matches"] for r in kv[1])):
        s = lambda k: sum(r[k] or 0 for r in rs)  # noqa: E731, B023
        unk = sum(r["matches"] for r in rs if r["expected"] is None)
        out.append(f"| {name} | {len(rs)} | {s('expected')}{f' + {unk} non verificabili' if unk else ''} | {s('matches')} | {s('scorers_complete')} | "
                   f"{s('awarded')} | {s('scorers_disputed')} | {s('scorers_incomplete')} |")
    return "\n".join(out)


def club_name(key: str) -> str:
    return BY_KEY[key].name if key in BY_KEY else key
