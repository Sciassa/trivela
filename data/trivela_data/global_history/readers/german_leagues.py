"""The regional championships that were the highest level of German football before the Bundesliga (Gauligen 1933–45, Oberligen 1945–63 and
the championships of the regional associations before them), from the grids of results of the German Wikipedia.

The articles are those the census already pins. A grid («Kreuztabelle») gives the score of every ordered pair of clubs, no dates.

Rules
- A grid counts only when it is square, with an empty diagonal, and the final table of the same article proves it: goals for and against of at
  least half of its clubs are exactly those of the table. The columns have crests, not names: the table is what proves that they come in the order of the rows.
- A score is loaded only when the goals of at least one of its two clubs add up. The others are counted, never guessed.
- «+0:0» and «-0:0» are matches given to one side without a score: `awarded`, and nobody's goals.
- A club that withdrew has no matches in the table: its results were annulled (`void`), and the goals of the others are proved without them.
- Promotion and relegation rounds are not the league.
"""

from __future__ import annotations

import re
from collections import Counter

from .. import census, comps
from ..store import Batch, Register
from . import club_articles as club

SOURCE, COMP = "wikipedia_de_leagues", census.REGIONAL
TITLE = re.compile(rf"(Fußball-Oberliga|(?:{'|'.join(census.REGIONS)}).*?) (\d{{4}})/\d\d$")
SCORE = re.compile(r"^([+−–-])?\s*(\d{1,2})\s*:\s*(\d{1,2})(?!\d)")
NOT_THE_LEAGUE = re.compile(r"Aufstieg|Relegation|Qualifikation|Abstieg|Ausscheidung", re.IGNORECASE)
FINAL = re.compile(r"Endrunde|Finalrunde|Endspiel|um die .*meisterschaft", re.IGNORECASE)


def plain(cell: str) -> str:
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<[^>]*>|\{\{[^{}]*\}\}|'{2,}", "", cell, flags=re.DOTALL)
    return re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", s).strip(" \n|")


def who(cell: str) -> tuple[str | None, str]:
    """(article, shown name) of a club."""
    a = census.LINK.search(census.FILE_LINK.sub("", cell))
    a = a if a and a[1].strip() != census.WAR_TEAM else None
    name = re.sub(r"\s*\((?:[MNPA](?:, ?)?)+\)$", "", plain((a[2] or a[1]) if a else census.FILE_LINK.sub("", cell)))
    return a[1].strip() if a else None, name


def tables(text: str) -> list[list[tuple[str | None, str, list[int]]]]:
    """The final tables: (article, name, [won, drawn, lost, goals for, goals against]) of each club."""
    out = []
    for m in re.finditer(r"\{\{\s*Fußballtabelle/Kopf", text):
        rows = []
        for z in census.ZEILE.finditer(text[m.start():text.find("\n|}", m.start())]):
            f = {k.strip(): v.strip() for k, _, v in (x.partition("=") for x in re.split(r"\|(?![^\[]*\]\])", z[1])) if _}
            rows.append((*who(f.get("Verein", "")), [census._number(f.get(k) or "0") or 0 for k in ("S", "U", "N", "ET", "GT")]))
        out.append(rows)
    return out


def played() -> dict[int, int]:
    """First year of the season -> matches the clubs of the regional championships played, by the final tables of the articles: what is there to find."""
    p, out = census._pages("de"), Counter()
    for t in p.refs:
        if m := TITLE.match(t):
            text = p.text(t)
            hs = club.headings(text)
            for k in re.finditer(r"\{\{\s*Fußballtabelle/Kopf", text):
                if not any(NOT_THE_LEAGUE.search(h) for h in club.path_at(hs, k.start())):
                    out[int(m[2])] += sum(sum(v[:3]) for rows in tables(text[k.start():text.find("\n|}", k.start()) + 3])[:1] for *_, v in rows) // 2
    return dict(out)


def grids(text: str) -> list[dict]:
    """The square grids of the league: {path, clubs: [(article, name)], cells: {(home, away): (mark, goals, goals)}}."""
    hs, out = club.headings(text), []
    for m in re.finditer(r"^\{\|.*?^\|\}", text, re.MULTILINE | re.DOTALL):
        path = club.path_at(hs, m.start())
        if any(NOT_THE_LEAGUE.search(h) for h in path):
            continue
        rows = [census.cells(r.split("\n", 1)[1]) for r in re.split(r"^\|-", m[0][:-2], flags=re.MULTILINE)[1:] if "\n" in r]
        rows = [r for r in rows if len(r) > 3 and re.search(r"[^\W\d_]{2}", who(r[0])[1])]
        while rows and any(SCORE.match(plain(c)) for r in rows for c in r[1:]) and not any(SCORE.match(plain(c)) for c in rows[0][1:]) and len(rows) >= len(rows[0]):
            rows = rows[1:]                            # the line of the abbreviations
        n = len(rows)
        if n < 3 or any(len(r) != n + 1 for r in rows) or any(SCORE.match(plain(rows[i][i + 1])) for i in range(n)):
            continue
        cells = {(i, j): (s[1], int(s[2]), int(s[3])) for i in range(n) for j in range(n) if i != j and (s := SCORE.match(plain(rows[i][j + 1])))}
        if cells:
            out.append({"path": path, "clubs": [who(r[0]) for r in rows], "cells": cells})
    return out


def proof(g: dict, tabs: list) -> tuple[set[int], set[int]]:
    """(clubs of a grid whose goals are those of a final table of the article, clubs that withdrew); both empty when the first are not at least half.
    A club that withdrew is in the table without a match, or not at all: its results were annulled and the others' goals leave them out."""
    best: tuple[set[int], set[int]] = (set(), set())
    for t in tabs:
        told = {k: v for art, name, v in t for k in (("a", art), ("n", name)) if k[1]}
        rows = {i: told.get(("a", art)) or told.get(("n", name)) for i, (art, name) in enumerate(g["clubs"])}
        out = {i for i, v in rows.items() if not v or not any(v)}
        for gone in (set(), out) if 0 < len(out) <= 2 else (set(),):
            goals = {i: [0, 0] for i in rows}
            for (i, j), (_mark, a, b) in g["cells"].items():
                if not gone & {i, j}:
                    for k, f, s in ((i, a, b), (j, b, a)):
                        goals[k][0] += f
                        goals[k][1] += s
            best = max(best, ({i for i, v in rows.items() if i not in gone and v and v[3:] == goals[i]}, gone), key=lambda x: len(x[0]))
    return best if 2 * len(best[0]) >= len(g["clubs"]) else (set(), set())


def load(con, reg: Register) -> dict:
    p, b, count = census._pages("de"), Batch(SOURCE), Counter()
    docs = {d["doc"]: d for d in p.documents(SOURCE)}
    for t in sorted(p.refs):
        m = TITLE.match(t)
        if not m:
            continue
        y, text = int(m[2]), p.text(t)
        tabs = tables(text)
        for n, g in enumerate(grids(text)):
            ok, gone = proof(g, tabs)
            count["grids" if ok else "grids that no table proves"] += 1
            if not ok:
                count["results left out with them"] += len(g["cells"])
                continue
            region = f"Oberliga {g['path'][0]}" if m[1].startswith("Fuß") and g["path"] else m[1]
            part = " > ".join(h for h in g["path"][m[1].startswith("Fuß"):] if h != "Kreuztabelle")
            ids = {}
            for i, (art, name) in enumerate(g["clubs"]):
                q = census.identity("de", art, name, COMP, y)
                q = None if q.startswith("name:") else q
                ids[i] = reg.team(name=name, qid=q, tm=census.clubs.known(q).get("tm"), key=f"{SOURCE}:{art if q else name}", country="Germany")
            for (i, j), (mark, a, c) in sorted(g["cells"].items()):
                if not ok & {i, j}:
                    count["results of two clubs that do not add up"] += 1
                    continue
                if ids[i] == ids[j]:
                    count["one club twice"] += 1
                    continue
                b.docs[f"de:{t}"] = docs[f"de:{t}"]
                count["awarded"] += bool(mark)
                count["annulled"] += bool(gone & {i, j})
                b.add("match", key=f"{t}|{n}|{i}|{j}", doc=f"de:{t}", comp=COMP, season=comps.label(COMP, y), stage="final" if FINAL.search(part) else None, grp=f"{region} > {part}" if part else region, home_id=ids[i], away_id=ids[j],
                      home_name=g["clubs"][i][1], away_name=g["clubs"][j][1], neutral=False, hs=None if mark else a, a_s=None if mark else c, status="void" if gone & {i, j} else "awarded" if mark else "played",
                      goals_told="none" if mark or a + c else "complete", lineup_told="none")
    return {**b.write(con), **count}
