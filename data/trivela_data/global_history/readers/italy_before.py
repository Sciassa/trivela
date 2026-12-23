"""The Italian championship before the single round robin (1898–1928/29), from the pinned articles of the Italian Wikipedia.

The article of each championship is the authority on **which matches were played**: the calendars of its groups (first and return leg on
one line, «22 ott.||1-2||Esperia-Rivarolese||0-2||18 feb.») and the boxes of its finals. The season articles of the clubs only add the
scorers, the referee and the ground of a match that is in that list, with the same two clubs and the same score: under their headings
friendlies, reserves and lower divisions are not told apart safely.

Rules
- The return leg is written from the side of the first club. The table of results of the same group proves it (`check`): a pair that the
  table contradicts is left out, never turned round by guess.
- A result given by the authorities («a tavolino», «forfait», in a note of the line) is `awarded`: it counts for nobody's goals.
- The year of a day comes from the season: from August on it is the first year, except in the final rounds, played as late as September.
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache

from .. import clubs
from ..store import OUT, Batch, Register
from ..wiki import Items, Pages
from . import club_articles as club
from . import cup_articles as cup
from .finals import ATTR

SOURCE, NAME = "wikipedia_it_before", "italy_before_1929"
TOP = re.compile(r"^(Campionato Italiano di Football|Prima Categoria|Campionato (Italiano|Federale) di Prima Categoria|Prima Divisione 192[1-5]|Divisione Nazionale)")
PARALLEL = {"Prima Divisione 1921-1922": "CCI", "Prima Categoria 1921-1922": "FIGC", "Campionato Italiano di Prima Categoria 1908": "Italiano", "Campionato Federale di Prima Categoria 1908": "Federale",
            "Campionato Italiano di Prima Categoria 1909": "Italiano", "Campionato Federale di Prima Categoria 1909": "Federale"}      # two championships in one season
MONTHS = {m: i for i, m in enumerate(("gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"), 1)}
DAY = re.compile(r"^(\d{1,2})\s*[º°]?\s*(gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic)[a-z]*\.?\s*(\d{4})?$", re.IGNORECASE)
SCORE = re.compile(r"^(\d{1,2})\s*[-–]\s*(\d{1,2})\s*[*†]*$")
PAIR = re.compile(r"[^\W\d_].*[^\W_][.'’)]?\s*[-–]\s*['’(]?[^\W_]*[^\W\d_]")
AWARDED = re.compile(r"tavolino|a tav|forfai?t|rinunc|ritir|non disputat", re.IGNORECASE)
BEFORE = re.compile(r"pre-?campionato", re.IGNORECASE)      # play-offs for a place in the championship: not matches of the edition
LATE = re.compile(r"final|spareggi|qualificazion", re.IGNORECASE)
OUT_OF_TITLE = re.compile(r"promozion|riserve|seconda categoria|amichevol|qualificazioni? (alla|per la) (seconda|prima)|coppa", re.IGNORECASE)


def first_year(title: str) -> tuple[str, int]:
    """(season as the warehouse writes it, first year): a championship of one calendar year is the season that ends in it."""
    a = [int(x) for x in re.findall(r"\d{4}", title)]
    y = a[0] if len(a) > 1 else a[0] - 1
    return f"{y}/{(y + 1) % 100:02d}", y


def cells(line: str) -> list[tuple[int, str]]:
    """(rowspan, text) of the cells of «|a||b», with the attributes before the bar taken off."""
    out = []
    for raw in re.split(r"\|\|", line[1:]):
        m = ATTR.match(raw)
        span = re.search(r"rowspan\s*=\s*\"?(\d+)", m.group()) if m else None
        out.append((int(span.group(1)) if span else 1, raw[m.end():] if m else raw))
    return out


def clean(s: str) -> str:
    s = re.sub(r"\{\{\s*TA\s*\|([^{}|]*)[^{}]*\}\}", r"\1", cup.REF.sub(" ", s))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cup.plain(s).replace("\xa0", " ").replace("&nbsp;", " "))).strip(" *†|")


def day_of(text: str, y: int, late: bool) -> date | None:
    m = DAY.match(clean(text))
    if not m:
        return None
    mon = MONTHS[m.group(2).lower()]
    year = int(m.group(3)) if m.group(3) else y if mon >= (10 if late else 8) else y + 1
    try:
        return date(year, mon, int(m.group(1)))
    except ValueError:
        return None


def calendars(text: str, y: int) -> list[dict]:
    """Every line of the calendars: {heads, home, away, score, date, leg, awarded}; the return leg already with its own home side."""
    t = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    hs = club.headings(t)
    awarded = {n for n, b in re.findall(r"<ref\s+name\s*=\s*\"?([^\">/]+?)\"?\s*>(.*?)</ref>", t, re.DOTALL) if AWARDED.search(b)}
    out, pos, day, left = [], 0, {0: None, 1: None}, {0: 0, 1: 0}
    for line in t.splitlines(keepends=True):
        at, pos = pos, pos + len(line)
        s = line.strip()
        if s.startswith(("{|", "!")) or "giornata'''" in s:
            day, left = {0: None, 1: None}, {0: 0, 1: 0}
        if not s.startswith("|") or s.startswith(("|-", "|}", "|+")):
            continue
        cs = cells(s)
        k = next((i for i, (_n, c) in enumerate(cs) if i and SCORE.match(clean(cs[i - 1][1])) and PAIR.search(clean(c))), None)
        if k is None:
            continue
        heads = club.path_at(hs, at)
        late = bool(LATE.search(" ".join(heads[-2:])))
        for side, part in ((0, cs[:k - 1]), (1, cs[k + 2:])):
            left[side] -= 1
            for n, c in part:
                if d := day_of(c, y, late):
                    day[side], left[side] = d, n
            if left[side] <= 0:
                day[side] = None
        noted = any(re.search(rf"<ref\s+name\s*=\s*\"?{re.escape(n)}\"?\s*/?>", s) for n in awarded) or any(AWARDED.search(b) for b in re.findall(r"<ref[^>/]*>(.*?)</ref>", s))
        pair = clean(cs[k][1])
        for leg, c in ((1, cs[k - 1][1]), (2, cs[k + 1][1] if len(cs) > k + 1 else "")):
            if m := SCORE.match(clean(c)):
                a, b = int(m.group(1)), int(m.group(2))
                out.append({"heads": heads, "pair": pair, "leg": leg, "score": (a, b), "date": day[leg - 1], "awarded": noted})
    return out


FULL_DAY = re.compile(r"(\d{1,2})\s*[º°]?\s+([a-z]+)\s+(\d{4})", re.IGNORECASE)


def ties(text: str) -> list[dict]:
    """The lines of the finals: «Bologna || 2-2 || Juventus || [[Bologna]], 11 luglio [[1926]]», the home side first and the day in full."""
    t = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    hs, out = club.headings(t), []
    for m in re.finditer(r"^\|(?![-}+]).*\|\|.*$", t, re.MULTILINE):
        cs = [clean(c) for _n, c in cells(m.group().strip())]
        if len(cs) == 4 and (sc := SCORE.match(cs[1])) and re.search(r"[^\W\d_]{2}", cs[0]) and re.search(r"[^\W\d_]{2}", cs[2]) and (d := FULL_DAY.search(cs[3])) and d.group(2)[:3].lower() in MONTHS:
            out.append({"heads": club.path_at(hs, m.start()), "home": cs[0], "away": cs[2], "score": (int(sc.group(1)), int(sc.group(2))), "date": date(int(d.group(3)), MONTHS[d.group(2)[:3].lower()], int(d.group(1))),
                        "leg": None, "awarded": bool(AWARDED.search(m.group())), "proved": None})
    return out


def grids(text: str) -> list[dict[tuple[str, str], tuple[int, int]]]:
    """The tables of results: {(home, away): score}, the clubs in the order of the rows, which is the order of the columns."""
    out = []
    for body in re.split(r"\n\{\|", re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)):
        rows = []
        for r in re.split(r"\n\|-[^\n]*", body.split("\n|}")[0]):
            line = "".join(x.strip() if i == 0 or not x.startswith("|") else "||" + x[1:].strip() for i, x in enumerate(r.strip().splitlines()) if x.startswith("|"))
            cs = [clean(re.sub(r"\{\{\s*Sfondo[^{}]*\}\}\s*\|?", "", c)) for _n, c in cells(line)] if line else []
            if len(cs) > 3 and re.search(r"[^\W\d_]{2}", cs[0]) and all(SCORE.match(c) or not re.search(r"[^\W\d_]{2}", c) for c in cs[1:]) and sum(bool(SCORE.match(c)) for c in cs[1:]) >= 2:
                rows.append(cs)
        n = len(rows)
        if n >= 3 and all(len(r) == n + 1 for r in rows) and not any(SCORE.match(rows[i][i + 1]) for i in range(n)):
            out.append({(rows[i][0], rows[j][0]): tuple(map(int, m.groups())) for i in range(n) for j in range(n) if i != j and (m := SCORE.match(rows[i][j + 1]))})
    return out


def split(pair: str, known: set[str]) -> tuple[str, str] | None:
    """«Andrea Doria-Genoa» -> two clubs; with more than one dash only when one cut gives two clubs of the page."""
    cuts = [(pair[:m.start()].strip(" *"), pair[m.end():].strip(" *")) for m in re.finditer(r"\s*[-–]\s*", pair)]
    cuts = [c for c in cuts if all(c)]
    if len(cuts) == 1:
        return cuts[0]
    good = [c for c in cuts if c[0] in known and c[1] in known]
    return good[0] if len(good) == 1 else None


def check(rows: list[dict], tables: list[dict]) -> Counter:
    """Every line against the table of results that has the pair: `proved` True, False (the two disagree) or None (no table)."""
    n: Counter = Counter()
    for r in rows:
        told = [g[r["home"], r["away"]] for g in tables if (r["home"], r["away"]) in g]
        r["proved"] = None if not told else r["score"] in told
        n[r["leg"], r["proved"]] += 1
    return n


def championship(title: str, text: str) -> tuple[list[dict], Counter]:
    """The matches of one championship: the calendars, then the boxes the calendars do not have."""
    _season, y = first_year(title)
    tables, rows = grids(text), []
    known = {x for g in tables for k in g for x in k}
    raw = calendars(text, y)
    known |= {x for r in raw if len(re.findall(r"[-–]", r["pair"])) == 1 for x in (z.strip(" *") for z in re.split(r"[-–]", r["pair"]))}
    for r in raw:
        if any(OUT_OF_TITLE.search(h) for h in r["heads"]):
            continue
        p = split(r["pair"], known)
        if p:
            h, a = p if r["leg"] == 1 else p[::-1]
            rows.append({**r, "home": h, "away": a, "score": r["score"] if r["leg"] == 1 else r["score"][::-1]})
    n = check(rows, tables)
    for r in ties(text):
        if not any(OUT_OF_TITLE.search(h) for h in r["heads"]) and not any({r["home"], r["away"]} == {x["home"], x["away"]} and x["date"] == r["date"] for x in rows):
            rows.append(r)
            n["finals"] += 1
    return rows, n


@lru_cache(maxsize=1)
def names() -> list[dict]:
    """data/history/italy_before_names.csv: the names that say which club only together with the group they play in."""
    with (OUT / "italy_before_names.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def full(name: str, where: str) -> str:
    """The name a club without an item goes by: «Gerbi» is «Gerbi Pisa» (a line of the table that starts with «=»)."""
    return next((r["qid"][1:] for r in names() if r["qid"].startswith("=") and clubs.norm(r["name"]) == clubs.norm(name) and re.search(r["where"], where, re.IGNORECASE)), name)


def item(name: str, where: str, y: int) -> str | None:
    """The club of a name in a group («Juventus» of the Lazio section is Juventus Roma); None when nobody says which one it is."""
    listed = [r for r in names() if clubs.norm(r["name"]) == clubs.norm(name)]
    for r in listed:
        if not r["where"] or re.search(r["where"], where, re.IGNORECASE):
            return r["qid"] if r["qid"].startswith("Q") else None
    if listed and any(r["qid"].startswith("Q") for r in listed) and clubs.norm(name) != "juventus" and clubs.norm(name) != "internazionale":
        return None                                    # a listed name in a group the table does not have
    return clubs.resolve(name, "Italy", y, SOURCE)[0]


def day_gap(a: date | None, b: date | None) -> int:
    return abs((a - b).days) if a and b else 0


def season_of(title: str) -> str | None:
    """The season of a club article («Lazio 1912-1913», «Genoa … 1898»)."""
    m = re.search(r"(\d{4})(?:-(\d{4}))?$", title)
    return first_year(m.group())[0] if m else None


def gather(texts: dict[str, str]) -> tuple[list[dict], Counter]:
    """The matches of every championship, each with the richest box a club article (or the championship itself) has of it."""
    stats: Counter = Counter()
    by: dict[tuple, list[dict]] = defaultdict(list)    # (season, home, away) in plain names -> matches of the lists
    out: list[dict] = []

    def keep(m: dict) -> None:
        m["boxes"] = []
        out.append(m)
        for h in {clubs.norm(m["home"]), m["h"]} - {None}:
            for a in {clubs.norm(m["away"]), m["a"]} - {None}:
                by[m["season"], h, a].append(m)

    found: list[tuple[str, dict]] = []
    for title, text in texts.items():
        for b in club.incontri(text):
            if b["score"]:
                for side in ("home_name", "away_name"):    # «Modena A tavolino per delibera della Lega Nord»: the note is not the name
                    b[side] = re.sub(r"\s+a tavolino\b.*", "", b[side], flags=re.IGNORECASE)
                found.append((title, b))
    for title, text in texts.items():
        if not TOP.match(title):
            continue
        season, y = first_year(title)
        stage = PARALLEL.get(title)
        rows, _n = championship(title, text)
        tables = grids(text)
        done = set()
        for r in rows:
            where = f"{title} > {' > '.join(r['heads'])}"
            k = (r["home"], r["away"], r["score"], r["date"])
            if k in done:
                stats["listed twice"] += 1
                continue
            done.add(k)
            other = {g[r["home"], r["away"]] for g in tables if (r["home"], r["away"]) in g} if r["proved"] is False else set()
            keep({**r, "season": season, "y": y, "stage": stage, "doc": title, "where": where, "h": item(r["home"], where, y), "a": item(r["away"], where, y), "other": other})
        for t, b in found:                             # finals and play-offs: only in a box
            if t != title or any(OUT_OF_TITLE.search(h) for h in b["heads"]):
                continue
            where = f"{title} > {' > '.join(b['heads'])}"
            h, a = item(b["home_name"], where, y), item(b["away_name"], where, y)
            if not any(m["score"] == b["score"] and day_gap(m["date"], b["date"]) <= 10 for x in {clubs.norm(b["home_name"]), h} - {None} for z in {clubs.norm(b["away_name"]), a} - {None} for m in by[season, x, z]):
                keep({"heads": b["heads"], "home": b["home_name"], "away": b["away_name"], "score": b["score"], "date": b["date"], "leg": None, "awarded": bool(AWARDED.search(b["note"] or "")), "void": bool(re.search(r"annullat", b["note"] or "", re.IGNORECASE)), "proved": None, "season": season, "y": y,
                      "stage": stage, "doc": title, "where": where, "h": h, "a": a, "other": set()})
                stats["only in a box"] += 1
    for title, b in found:
        season = first_year(title)[0] if TOP.match(title) else season_of(title)
        if not season:
            continue
        y = int(season[:4])
        h, a = item(b["home_name"], title, y), item(b["away_name"], title, y)
        cand = {id(m): m for x in {clubs.norm(b["home_name"]), h} - {None} for z in {clubs.norm(b["away_name"]), a} - {None} for m in by.get((season, x, z), [])}
        good = [m for m in cand.values() if b["score"] == m["score"] or b["score"] in m["other"]]
        near = [m for m in good if day_gap(m["date"], b["date"]) <= 10] or good
        if len(near) == 1:
            near[0]["boxes"].append((title, b))
            stats["boxes used"] += 1
        else:
            stats["boxes of matches not in the lists" if not cand else "boxes with another score" if not good else "boxes of two matches"] += 1
    final = []
    for m in out:
        if m["proved"] is False:                       # calendar and table differ: the boxes decide when they all agree
            told = {b["score"] for _t, b in m["boxes"]}
            if len(told) != 1:
                stats["left out: calendar and table differ"] += 1
                continue
            m["score"] = told.pop()
        final.append(m)
    return final, stats


def rank(tb: tuple[str, dict]) -> tuple:
    t, b = tb
    full = b["clean"] and [len(g) for g in b["goals"]] == list(b["score"])
    return (full, sum(bool(g["link"]) for s in b["goals"] for g in s), sum(g["minute"] is not None for s in b["goals"] for g in s), b["referee"] is not None, t)


def read_all() -> tuple[list[dict], Counter]:
    p = Pages(NAME, "it")
    return gather({t: p.text(t) for t in sorted(p.refs)})


def load(con, reg: Register) -> dict:
    p, items, b = Pages(NAME, "it"), Items("it"), Batch(SOURCE)
    if not p.refs:
        return {}
    b.docs = {d["doc"]: d for d in p.documents(SOURCE)}
    found, stats = read_all()

    def team(name: str, qid: str | None) -> str:
        x = clubs.known(qid)
        return reg.team(name=name, qid=qid, tm=x.get("tm"), key=f"it-before:{clubs.norm(name)}", country="Italy")

    used: Counter = Counter()
    for m in found:
        best = max(m["boxes"], key=rank) if m["boxes"] else None
        box = best[1] if best else None
        h, a = team(full(m["home"], m["where"]), m["h"]), team(full(m["away"], m["where"]), m["a"])
        key = f"{m['season']}|{m['date'] or ''}|{m['home']}|{m['away']}|{m['score'][0]}-{m['score'][1]}"
        used[key] += 1
        key += f"#{used[key]}" if used[key] > 1 else ""
        goals = box["goals"] if box and not m["awarded"] else [[], []]
        ok = bool(box) and not m["awarded"] and box["clean"] and [len(g) for g in goals] == list(m["score"])
        b.add("match", key=key, doc=f"it:{m['doc']}", comp="ITA.CH.q" if any(BEFORE.search(h) for h in m["heads"]) else "ITA.CH", season=m["season"], stage=m["stage"], round=(m["heads"] or [None])[-1], date=m["date"] or (box and box["date"]), home_id=h, away_id=a, home_name=m["home"],
              away_name=m["away"], hs=m["score"][0], a_s=m["score"][1], status="void" if m.get("void") else "awarded" if m["awarded"] else "played", venue=box and box["venue"], referee=box and box["referee"], attendance=box and box["attendance"],
              aet=box and box["aet"], goals_told="complete" if ok else "incomplete" if any(goals) else "none", lineup_told="none")
        i = 0
        for s, side in enumerate(goals):
            for g in side:
                i += 1
                whose = a if (s == 0) == (g["kind"] == "o") else h
                who = reg.person(name=re.sub(r"\s*\([^)]*\)$", "", g["link"]) if g["link"] else g["name"], qid=items.get(g["link"]) if g["link"] else None, key=("itwiki", g["link"] or f"{whose}|{m['season']}|{g['name']}"), evidence="it.wikipedia link")
                b.add("goal", key=key, n=i, side=s, person_id=who, name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])
    return {**b.write(con), **stats}


def wanted() -> list[str]:
    """The articles the scorers link to: what items_it.json must know."""
    return sorted({g["link"] for m in read_all()[0] for _t, b in m["boxes"] for s in b["goals"] for g in s if g["link"]})
