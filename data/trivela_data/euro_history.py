"""The men's European Championships 1960–2004, final tournaments only (M04): matches, goals and shoot-outs of
`martj42/international_results` (CC0 1.0) at a pinned commit. One public file, `data/static/euro_history.json`.

Perimeter (men's football only): an explicit list of editions (`EDITIONS`), each with its dates, its number of matches
and its teams, never a filter by year. The source declares «The matches are strictly men's full internationals» in its
README, which the build reads and checks; every row the source labels «UEFA Euro» between 1960 and 2004 must belong to
a listed edition, and an edition whose matches or teams are not the listed ones stops the build.

What each source gives, and nothing more is derived:
- international_results: date, teams, score (extra time included, shoot-outs excluded), city and country, scorers with
  minute, own goals and penalties, winner of a shoot-out. No squads, no line-ups, no dates of birth, no round.
- openfootball/euro (CC0 1.0, pinned commit): the round of every match, extra time, the count of a shoot-out and the
  name of a team in its day; it is also the control: every score must be the same, and every scorer it lists is
  compared (`check` of each match).
- English Wikipedia (three pinned revisions): only a control of the scorers of 1984, 1992 and 1996, which openfootball
  leaves out for most matches. Nothing is copied: the file records the outcome.

The build stops if the goals of a match do not add up to its score. A team has the name it had that day: the source
uses today's names (Russia, Germany, Serbia), `former_names.csv` gives the former ones (Soviet Union, CIS, FR
Yugoslavia); West Germany is not in that table, the rule is the date of the reunification, and openfootball confirms
the name of both teams of all the 173 matches. A former state is never merged with its successor.

Identity. The source has names only: a name alone is not evidence. A scorer takes a public id already in use only when
a person with the same full name was, for the SAME national team, at a World Cup (squads of wc_history.json) or in a
line-up of intl_lineups.json, he is the only one, at most LINK_YEARS years away, and his age is that of a player
(`link_basis`). A one-word name (Raúl) needs that person both before and after the Euro. Otherwise he gets a new
stable id of the same scheme, `x:p:<hash of the name and of the national team in the source>`. Whoever cannot be told
from another person is marked (`amb`) and is never the answer of a question (gen_europei.py).

    uv run python -m trivela_data.euro_history     # reads the pinned files (cache) and rewrites the static file
"""

from __future__ import annotations

import csv
import difflib
import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

from . import intl, intl_store, wc_history
from .paths import ROOT
from .tm_core import norm

COMMIT = "ca84241bb3eed854a1956a2fab442fe4daad40dd"
URL = f"https://raw.githubusercontent.com/martj42/international_results/{COMMIT}/"
FILES = ("results.csv", "goalscorers.csv", "shootouts.csv", "former_names.csv", "README.md", "LICENSE")
OF_COMMIT = "88d150a6c8db43925ea327b87e990f653c999b11"
OF_URL = f"https://raw.githubusercontent.com/openfootball/euro/{OF_COMMIT}/"
CACHE = ROOT / "cache" / "euro_history"
PUBLIC = ROOT / "static" / "euro_history.json"
AGENT = "football-history-build/1.0 (non-commercial, low volume)"      # generic on purpose: nothing about who runs it
LABEL = "UEFA Euro"
MEN = "The matches are strictly men's full internationals"             # README of the source, at the pinned commit
# the final tournaments, one by one: first and last day, matches, hosts, teams (names of their day), openfootball folder
EDITIONS: dict[int, dict] = {
    1960: {"days": ("1960-07-06", "1960-07-10"), "matches": 4, "hosts": ("France",), "of": "1960--france",
           "teams": ("Czechoslovakia", "France", "Soviet Union", "Yugoslavia")},
    1964: {"days": ("1964-06-17", "1964-06-21"), "matches": 4, "hosts": ("Spain",), "of": "1964--spain",
           "teams": ("Denmark", "Hungary", "Soviet Union", "Spain")},
    # five: the final was drawn after extra time and played again two days later
    1968: {"days": ("1968-06-05", "1968-06-10"), "matches": 5, "hosts": ("Italy",), "of": "1968--italy",
           "teams": ("England", "Italy", "Soviet Union", "Yugoslavia")},
    1972: {"days": ("1972-06-14", "1972-06-18"), "matches": 4, "hosts": ("Belgium",), "of": "1972--belgium",
           "teams": ("Belgium", "Hungary", "Soviet Union", "West Germany")},
    1976: {"days": ("1976-06-16", "1976-06-20"), "matches": 4, "hosts": ("Yugoslavia",), "of": "1976--yugoslavia",
           "teams": ("Czechoslovakia", "Netherlands", "West Germany", "Yugoslavia")},
    # two groups of four, a match for the third place and the final: no semi-finals
    1980: {"days": ("1980-06-11", "1980-06-22"), "matches": 14, "hosts": ("Italy",), "of": "1980--italy",
           "teams": ("Belgium", "Czechoslovakia", "England", "Greece", "Italy", "Netherlands", "Spain", "West Germany")},
    1984: {"days": ("1984-06-12", "1984-06-27"), "matches": 15, "hosts": ("France",), "of": "1984--france",
           "teams": ("Belgium", "Denmark", "France", "Portugal", "Romania", "Spain", "West Germany", "Yugoslavia")},
    1988: {"days": ("1988-06-10", "1988-06-25"), "matches": 15, "hosts": ("West Germany",), "of": "1988--west-germany",
           "teams": ("Denmark", "England", "Italy", "Netherlands", "Republic of Ireland", "Soviet Union", "Spain", "West Germany")},
    1992: {"days": ("1992-06-10", "1992-06-26"), "matches": 15, "hosts": ("Sweden",), "of": "1992--sweden",
           "teams": ("CIS", "Denmark", "England", "France", "Germany", "Netherlands", "Scotland", "Sweden")},
    1996: {"days": ("1996-06-08", "1996-06-30"), "matches": 31, "hosts": ("England",), "of": "1996--england",
           "teams": ("Bulgaria", "Croatia", "Czech Republic", "Denmark", "England", "France", "Germany", "Italy", "Netherlands",
                     "Portugal", "Romania", "Russia", "Scotland", "Spain", "Switzerland", "Turkey")},
    2000: {"days": ("2000-06-10", "2000-07-02"), "matches": 31, "hosts": ("Belgium", "Netherlands"), "of": "2000--belgium-netherlands",
           "teams": ("Belgium", "Czech Republic", "Denmark", "England", "FR Yugoslavia", "France", "Germany", "Italy", "Netherlands",
                     "Norway", "Portugal", "Romania", "Slovenia", "Spain", "Sweden", "Turkey")},
    2004: {"days": ("2004-06-12", "2004-07-04"), "matches": 31, "hosts": ("Portugal",), "of": "2004--portugal",
           "teams": ("Bulgaria", "Croatia", "Czech Republic", "Denmark", "England", "France", "Germany", "Greece", "Italy", "Latvia",
                     "Netherlands", "Portugal", "Russia", "Spain", "Sweden", "Switzerland")},
}
# matches of each round, by format: the control on the rounds read from openfootball
ROUNDS = {**{y: {"semi-finals": 2, "third-place match": 1, "final": 1} for y in (1960, 1964, 1972, 1976)},
          1968: {"semi-finals": 2, "third-place match": 1, "final": 2},
          1980: {"group stage": 12, "third-place match": 1, "final": 1},
          **{y: {"group stage": 12, "semi-finals": 2, "final": 1} for y in (1984, 1988, 1992)},
          **{y: {"group stage": 24, "quarter-finals": 4, "semi-finals": 2, "final": 1} for y in (1996, 2000, 2004)}}
# control of the scorers openfootball leaves out: (page, revision, sha256 of the text); title -> edition
WIKI = {1984: ("UEFA Euro 1984", 1388580307, "fcffa86571214b8126b105741b923d231aae31a547862b48f1bbb105ad6b0e2e"),
        1992: ("UEFA Euro 1992 statistics", 1347331564, "545afdadd39d125de471a0c355be70926b4b0e07130c88d818efff0b6d825cbf"),
        1996: ("UEFA Euro 1996 statistics", 1333887561, "30e030fa567a277d4e38dd8746007725fead2284bb63118b88aaaf4053e68e15")}
REUNIFICATION = "1990-10-03"
LINK_YEARS = 10
# the national team of the source (today's name) -> the names of the same team in the World Cup files
SAME_TEAM = {"Russia": ("Soviet Union", "Russia"), "Germany": ("West Germany", "Germany"),
             "Serbia": ("Yugoslavia", "Serbia and Montenegro", "Serbia"), "Czech Republic": ("Czech Republic", "Czechia"),
             "Turkey": ("Turkey", "Türkiye")}
LICENCE = ("CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/). Europei maschili 1960-2004, fasi finali: dati di "
           "martj42/international_results (CC0 1.0), selezionati; turni, supplementari e conteggio dei rigori da openfootball/euro "
           "(CC0 1.0). Identificativi delle persone assegnati da questo progetto.")


class SourceError(ValueError):
    """The source is not what this build expects: nothing is written."""


class OutOfPerimeter(SourceError):
    """A match outside the listed men's final tournaments, or a listed edition with other matches or teams."""


# ---- reading ---------------------------------------------------------------------------------------------------------
def _get(url: str, path) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=120) as r:
            path.write_bytes(r.read())
    return path.read_text(encoding="utf-8")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sources() -> dict[str, dict]:
    """Every pinned input as text: {"ir": {file: text}, "of": {year: text}, "wiki": {year: text}}."""
    ir = {n: _get(URL + n, CACHE / "ir" / COMMIT[:12] / n) for n in FILES}
    of = {y: _get(OF_URL + urllib.parse.quote(e["of"]) + "/euro.txt", CACHE / "of" / OF_COMMIT[:12] / f"{y}.txt") for y, e in EDITIONS.items()}
    wiki = {}
    for y, (_, revid, sha) in WIKI.items():
        path = CACHE / "wiki" / f"{revid}.txt"
        if not path.exists():
            from .assets import polite_get
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(polite_get(f"https://en.wikipedia.org/w/index.php?oldid={revid}&action=raw", binary=True, agent=AGENT))
        wiki[y] = path.read_text(encoding="utf-8")
        if digest(wiki[y]) != sha:
            raise SourceError(f"Wikipedia revision {revid} is not the recorded one (sha256)")
    return {"ir": ir, "of": of, "wiki": wiki}


def _rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def day_name(team: str, date: str, former: list[dict]) -> str:
    """The name the team had that day (the source writes today's names)."""
    for f in former:
        if f["current"] == team and f["start_date"] <= date <= f["end_date"]:
            return f["former"]
    return "West Germany" if team == "Germany" and date < REUNIFICATION else team


# ---- openfootball/euro -----------------------------------------------------------------------------------------------
OF_TEAM = {"Ireland": "Republic of Ireland"}
OF_STAGE = {"semi-finals": "semi-finals", "third place play-off": "third-place match", "final": "final", "final, replay": "final",
            "quarter-finals": "quarter-finals"}
RE_SCORE = re.compile(r"(\d+)-(\d+)(?:\s+(a\.e\.t\.))?(?:,\s*(\d+)-(\d+)\s*pen\.)?")
RE_TAIL = re.compile(r"\(([^)]*)\)")
RE_GOAL = re.compile(r"([^\d,;()']+?)\s+((?:\d+(?:\+\d+)?'?\s*(?:\(pen\.?\)|pen|og)?\s*,?\s*)+)")
RE_MIN = re.compile(r"(\d+)(?:\+(\d+))?'?\s*(\(pen\.?\)|pen|og)?")


def _of_goals(block: str) -> list[dict]:
    out = []
    for name, mins in RE_GOAL.findall(block):
        for a, plus, kind in RE_MIN.findall(mins):
            out.append({"name": " ".join(name.split()), "min": int(a), "plus": int(plus or 0), "own": kind == "og", "pen": "pen" in (kind or "")})
    return out


def parse_openfootball(year: int, text: str) -> list[dict]:
    """The matches of one edition: teams, score, round, extra time, shoot-out, scorers and kickers where it lists them."""
    names = sorted({*EDITIONS[year]["teams"], "Ireland", "Yugoslavia"}, key=len, reverse=True)
    team = "|".join(re.escape(n) for n in names)
    line_v = re.compile(rf"({team})\s+v\s+({team})\s+(\d+-\d+.*)$")
    line_s = re.compile(rf"({team})\s+(\d+-\d+(?:\s+a\.e\.t\.)?(?:,\s*\d+-\d+\s*pen\.)?)\s+({team})(.*)$")
    lines = text.splitlines()
    out, stage, group, replay = [], None, None, False
    k = 0
    while k < len(lines):
        raw = lines[k]
        k += 1
        ln = raw.split("#")[0].rstrip()
        if ln.lstrip().startswith("▪"):
            head = ln.lstrip(" ▪").strip()
            low = head.lower()
            group = head.split()[-1] if low.startswith("group") else None
            replay = low == "final, replay"
            stage = "group stage" if group else OF_STAGE.get(low)
            if stage is None:
                raise SourceError(f"openfootball {year}: unknown round {head!r}")
            continue
        mv, ms = line_v.search(ln), line_s.search(ln)
        if stage and "coin toss" in raw and out:
            m = re.search(rf"({team})\s+won on coin toss", raw)
            if m:
                out[-1]["toss"] = m.group(1)
        if not stage or not (mv or ms) or ln.lstrip().startswith("("):
            if ln.strip().startswith("Penalties:") and out:
                block = [ln.split(":", 1)[1]]
                while k < len(lines) and ":" not in lines[k] and lines[k].strip():
                    block.append(lines[k])
                    k += 1
                txt = re.sub(r"\([^)]*\)|\d+-\d+", " ", " ".join(block))
                out[-1]["kickers"] = [x.strip() for x in txt.split(",") if x.strip()]
            continue
        home, away, rest = (mv.group(1), mv.group(2), mv.group(3)) if mv else (ms.group(1), ms.group(3), ms.group(2))
        tail = "" if mv else " ".join(RE_TAIL.findall(ms.group(4)))
        s = RE_SCORE.match(rest)
        pens = [int(s.group(4)), int(s.group(5))] if s.group(4) else None
        p = re.search(r"(\d+)-(\d+)\s*pen", tail)
        if p:
            pens = [int(p.group(1)), int(p.group(2))]
        rec = {"home": home, "away": away, "hs": int(s.group(1)), "as": int(s.group(2)), "stage": stage, "group": group,
               "replay": replay, "et": bool(s.group(3)) or "aet" in tail, "golden": "gg" in tail, "silver": "sg" in tail, "pens": pens}
        # the scorers: a bracket that opens on the next line, home side first, then «;» and the away side
        while k < len(lines) and not lines[k].split("#")[0].strip() and not lines[k].lstrip().startswith("▪"):
            if lines[k].strip().startswith("#") and "coin toss" in lines[k]:
                break
            k += 1
        if k < len(lines) and lines[k].lstrip().startswith("("):
            block = ""
            while k < len(lines):
                block += " " + lines[k].split("#")[0].strip()
                k += 1
                if block.count("(") == block.count(")"):
                    break
            sides = block.strip()[1:-1].split(";")
            if len(sides) == 1:
                sides = [sides[0], ""] if rec["as"] == 0 else ["", sides[0]]
            rec["goals"] = [_of_goals(x) for x in sides]
        out.append(rec)
    for r in out:
        for key in ("home", "away", "toss"):
            if r.get(key):
                n = OF_TEAM.get(r[key], r[key])
                r[key] = "FR Yugoslavia" if n == "Yugoslavia" and year == 2000 else n
    return out


def _same_name(ours: str, theirs: str) -> bool:
    """Is this the scorer openfootball means (it writes a surname, often without accents)? Only a control between two
    lists of the same goals: it never links two identities."""
    a, b = norm(ours).split(), norm(theirs).split()

    def near(x: str, y: str) -> bool:
        return x == y or (len(x) > 2 and len(y) > 2 and difflib.SequenceMatcher(None, x, y).ratio() >= 0.75)

    return bool(a and b) and (any(near(x, b[-1]) for x in a) or any(near(a[-1], y) for y in b))


def compare_goals(ours: list[dict], theirs: list[dict]) -> tuple[str, list[str]]:
    """The goals of one side of one match in the two sources: `ok`, `detail` (same scorers, but a minute differs by
    more than one, or only one source marks the penalty) or `conflict` (another scorer, own goal or number of goals)."""
    if len(ours) != len(theirs):
        return "conflict", [f"{len(ours)} gol qui, {len(theirs)} in openfootball"]
    left, notes, state = list(theirs), [], "ok"
    for g in ours:
        c = [x for x in left if _same_name(g["name"], x["name"]) and x["own"] == g["own"]]
        if not c:
            return "conflict", notes + [f"{g['name']} {g['min']}' non è tra i marcatori di openfootball"]
        x = min(c, key=lambda x: abs(x["min"] - g["min"]))
        left.remove(x)
        if x["pen"] != g["pen"]:
            notes.append(f"{g['name']} {g['min']}': rigore solo in una fonte")
            state = "detail"
        if abs(x["min"] - g["min"]) > 1:
            notes.append(f"{g['name']}: {g['min']}' qui, {x['min']}' in openfootball")
            state = "detail"
    return state, notes


# ---- control of the scorers on Wikipedia -----------------------------------------------------------------------------
def wiki_tally(text: str) -> tuple[Counter, Counter]:
    """(goals, own goals) by name in the «Goalscorers» template of a page."""
    t = text[text.index("{{Goalscorers"):]
    goals, own, n, is_own = Counter(), Counter(), 0, False
    for ln in t.splitlines():
        h = re.match(r"\|(\d+) (own )?goals?=", ln)
        if h:
            n, is_own = int(h.group(1)), bool(h.group(2))
        elif ln.startswith("}}"):
            break
        elif ln.startswith("*") and n:
            m = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", ln)
            (own if is_own else goals)[re.sub(r"\s*\(.*\)$", "", m.group(1))] += n
    return goals, own


def check_tally(ours: Counter, theirs: Counter) -> list[str]:
    """What the two tallies of one edition do not agree on (names compared as in _same_name, one to one)."""
    left, bad = dict(theirs), []
    for name, n in sorted(ours.items()):
        m = next((x for x in left if norm(x) == norm(name)), None) or next(
            (x for x in left if _same_name(name, x) and left[x] == n and not any(norm(x) == norm(o) for o in ours)), None)
        if m is None or left.pop(m) != n:
            bad.append(name)
    return bad + sorted(left)


# ---- identities ------------------------------------------------------------------------------------------------------
def known_people(wc: dict | None = None, lineups: dict | None = None) -> dict[tuple[str, str], dict[str, dict]]:
    """(full name, national team) -> public id -> {years, dob, amb, src} of everybody in the World Cup squads
    (wc_history.json) and in the line-ups of the World Cups and Euros from 2006 (intl_lineups.json)."""
    wc = wc_history.load() if wc is None else wc
    lineups = intl_store.load() if lineups is None else lineups
    out: dict = defaultdict(dict)

    def add(name, team, pid, year, dob, amb, src):
        r = out[(norm(name), team)].setdefault(pid, {"years": set(), "dob": dob, "amb": amb, "src": src})
        r["years"].add(year)

    for tid, teams in wc["squads"].items():
        for team, sq in teams.items():
            for e in sq:
                p = wc["people"][e["p"]]
                add(p["name"], team, e["p"], int(tid[3:]), p["dob"], list(p.get("amb", ())), "wc_history")
    for m in lineups["matches"]:
        for side, lu in m["lineups"].items():
            for p in lu:
                add(p["name"], m[side], p["id"], int(m["date"][:4]), p.get("dob"), [], "intl_lineups")
    return out


def link(name: str, team: str, years: list[int], known: dict) -> dict:
    """The public id of a scorer and why (see the module's docstring). Never a likeness of names."""
    cands: dict[str, dict] = {}
    for t in SAME_TEAM.get(team, (team,)):
        for pid, r in known.get((norm(name), t), {}).items():
            c = cands.setdefault(pid, {"years": set(), "dob": r["dob"], "amb": r["amb"], "src": r["src"]})
            c["years"] |= r["years"]
    good = {}
    for pid, r in cands.items():
        if not r["dob"] or min(abs(a - b) for a in r["years"] for b in years) > LINK_YEARS:
            continue
        if all(16 <= y - int(r["dob"][:4]) <= 41 for y in years):
            good[pid] = r
    own = {"id": intl.person_id(name, f"international_results:{team}"), "link_basis": "new"}
    if len(good) > 1:
        return own | {"amb": ["homonym_same_team"]}
    if len(good) == 1:
        pid, r = next(iter(good.items()))
        near = [y for y in r["years"] if y < min(years)], [y for y in r["years"] if y > max(years)]
        if " " in norm(name) or all(near):
            out = {"id": pid, "link_basis": f"same_name_same_national_team:{r['src']}", "link_years": sorted(r["years"])}
            return out | ({"amb": ["linked_person_ambiguous"]} if set(r["amb"]) - {"homonym"} else {})
    return own | ({"link_candidates": sorted(cands)} if cands else {})


# ---- the file --------------------------------------------------------------------------------------------------------
def build(texts: dict[str, dict] | None = None, known: dict | None = None, editions: dict[int, dict] | None = None) -> dict:
    """The file. `texts`: the inputs as sources() gives them; `known`: known_people(); `editions`: a subset of EDITIONS (tests)."""
    texts = sources() if texts is None else texts
    known = known_people() if known is None else known
    eds = EDITIONS if editions is None else editions
    ir = texts["ir"]
    if MEN not in ir["README.md"]:
        raise OutOfPerimeter("the README of the source no longer says that it holds men's internationals only")
    if "CC0 1.0 Universal" not in ir["LICENSE"]:
        raise SourceError("the licence of the source is not CC0 1.0")
    former = _rows(ir["former_names.csv"])
    results = _rows(ir["results.csv"])

    def key(r: dict) -> tuple[str, str, str]:
        return r["date"], r["home_team"], r["away_team"]

    # ---- the matches of the listed editions, and no other ------------------------------------------------------------
    lo, hi = min(e["days"][0] for e in eds.values()), max(e["days"][1] for e in eds.values())
    ed_of = {}
    for r in results:
        if r["tournament"] != LABEL or not lo <= r["date"] <= hi:
            continue
        y = next((y for y, e in eds.items() if e["days"][0] <= r["date"] <= e["days"][1]), None)
        if y is None:
            if editions is None:
                raise OutOfPerimeter(f"a «{LABEL}» match outside the listed editions: {key(r)}")
            continue
        if key(r) in ed_of:
            raise SourceError(f"the same match twice: {key(r)}")
        ed_of[key(r)] = y
    raw = sorted((r for r in results if key(r) in ed_of and r["tournament"] == LABEL), key=key)
    goals_of, shoot = defaultdict(list), {key(s): s for s in _rows(ir["shootouts.csv"]) if key(s) in ed_of}
    for g in _rows(ir["goalscorers.csv"]):
        if key(g) in ed_of:
            goals_of[key(g)].append(g)

    matches, goals, gname = [], [], {}
    for y, e in sorted(eds.items()):
        ms = [r for r in raw if ed_of[key(r)] == y]
        teams = {day_name(r[t], r["date"], former) for r in ms for t in ("home_team", "away_team")}
        if len(ms) != e["matches"] or teams != set(e["teams"]):
            raise OutOfPerimeter(f"{y}: {len(ms)} matches, teams {sorted(teams ^ set(e['teams']))} not as listed")
        if {day_name(r["country"], r["date"], former) for r in ms} != set(e["hosts"]):
            raise SourceError(f"{y}: played in {sorted({r['country'] for r in ms})}, listed hosts {e['hosts']}")
        ofm = parse_openfootball(y, texts["of"][y])
        if len(ofm) != len(ms) or Counter(m["stage"] for m in ofm) != Counter(ROUNDS[y]):
            raise SourceError(f"{y}: openfootball has {len(ofm)} matches, rounds {dict(Counter(m['stage'] for m in ofm))}")
        for r in ms:
            home, away = (day_name(r[t], r["date"], former) for t in ("home_team", "away_team"))
            hs, as_ = int(r["home_score"]), int(r["away_score"])
            c = [m for m in ofm if (m["home"], m["away"], m["hs"], m["as"]) in ((home, away, hs, as_), (away, home, as_, hs))]
            if len(c) != 1:
                raise SourceError(f"{y} {home}-{away} {hs}-{as_}: {len(c)} matches in openfootball with these teams and this score")
            o = c[0]
            flip = o["home"] != home
            so = shoot.get(key(r))
            pens = (o["pens"][::-1] if flip else o["pens"]) if o["pens"] else None
            if bool(so) != bool(pens):
                raise SourceError(f"{y} {home}-{away}: a shoot-out in one source only")
            win = day_name(so["winner"], r["date"], former) if so else None
            if so and (hs != as_ or win != (home if pens[0] > pens[1] else away)):
                raise SourceError(f"{y} {home}-{away}: the two sources disagree on the shoot-out")
            mid = f"{r['date']}:{r['home_team']}:{r['away_team']}"
            gs = []
            for g in goals_of[key(r)]:
                own = g["own_goal"] == "TRUE"
                benef = "home" if g["team"] == r["home_team"] else "away" if g["team"] == r["away_team"] else None
                if benef is None or not g["minute"].isdigit() or g["scorer"] in ("", "NA"):
                    raise SourceError(f"{mid}: a goal without a team of the match, a minute or a scorer")
                side = benef if not own else ("away" if benef == "home" else "home")
                gs.append({"m": mid, "team": home if benef == "home" else away, "name": g["scorer"], "pteam": home if side == "home" else away,
                           "nat": r[f"{side}_team"], "min": int(g["minute"]), "own": own, "pen": g["penalty"] == "TRUE"})
            n = Counter(g["team"] for g in gs)
            if (n[home], n[away]) != (hs, as_):
                raise SourceError(f"{mid}: the goals ({n[home]}-{n[away]}) do not add up to the score ({hs}-{as_})")
            check = {"score": "ok", "goals": "not_given", "notes": []}
            if hs + as_ == 0:
                check["goals"] = "ok"
            elif "goals" in o:
                st = []
                for side, team in enumerate((o["home"], o["away"])):
                    s, notes = compare_goals([g for g in gs if g["team"] == team], o["goals"][side])
                    st.append(s)
                    check["notes"] += notes
                check["goals"] = "conflict" if "conflict" in st else "detail" if "detail" in st else "ok"
            matches.append({"id": mid, "year": y, "date": r["date"], "stage": o["stage"], "group": o["group"], "replay": o["replay"],
                            "home": home, "away": away, "hs": hs, "as": as_, "et": o["et"], "golden": o["golden"], "silver": o["silver"],
                            "pens": pens, "toss": o.get("toss"), "winner": win or (home if hs > as_ else away if as_ > hs else o.get("toss")),
                            "kickers": o.get("kickers"), "city": r["city"], "country": day_name(r["country"], r["date"], former), "check": check})
            goals += gs
    # ---- the scorers openfootball leaves out, against the tallies of Wikipedia ----------------------------------------
    tally = {}
    for y, text in sorted(texts.get("wiki", {}).items()):
        if y not in eds:
            continue
        ids = {m["id"] for m in matches if m["year"] == y}
        g, o = wiki_tally(text)
        bad = check_tally(Counter(x["name"] for x in goals if x["m"] in ids and not x["own"]), g)
        bad += check_tally(Counter(x["name"] for x in goals if x["m"] in ids and x["own"]), o)
        tally[str(y)] = {"page": WIKI[y][0], "revision": WIKI[y][1], "sha256": digest(text), "disagreements": bad}
        for m in matches:
            if m["year"] == y and m["check"]["goals"] == "not_given":
                m["check"]["goals"] = "conflict" if any(x["name"] in bad for x in goals if x["m"] == m["id"]) else "tally"

    # ---- who scored for the two finalists on the way to the tournament (names for the wrong options, nothing else) ---
    rivals_raw = defaultdict(Counter)
    qual = {key(r) for r in results if r["tournament"] == LABEL + " qualification"}
    ys = sorted(EDITIONS)
    final = {m["year"]: m for m in matches if m["stage"] == "final"}
    for g in _rows(ir["goalscorers.csv"]):
        if key(g) not in qual or g["own_goal"] == "TRUE" or g["scorer"] in ("", "NA"):
            continue
        for y in eds:
            prev = EDITIONS[ys[ys.index(y) - 1]]["days"][1] if y != ys[0] else "1958-01-01"
            if prev < g["date"] < eds[y]["days"][0]:
                f = final[y]
                team = day_name(g["team"], g["date"], former)
                if team in (f["home"], f["away"]):
                    rivals_raw[(y, team, g["team"])][g["scorer"]] += 1

    # ---- people ------------------------------------------------------------------------------------------------------
    seen: dict[tuple[str, str], set[int]] = defaultdict(set)
    year = {m["id"]: m["year"] for m in matches}
    for g in goals:
        seen[(g["name"], g["nat"])].add(year[g["m"]])
    for (y, _, nat), c in rivals_raw.items():
        for n in c:
            seen[(n, nat)].add(y)
    people: dict[str, dict] = {}
    twice = Counter(norm(n) for n, _ in {(norm(n), t) for n, t in seen})
    for (name, nat), yy in sorted(seen.items()):
        r = link(name, nat, sorted(yy), known)
        pid = r.pop("id")
        gname[(name, nat)] = pid
        amb = r.pop("amb", [])
        if twice[norm(name)] > 1:
            amb = amb + ["homonym"]                        # one name in two national teams of this file
        if pid in people:                                  # two spellings of the source on one person: he cannot be told
            people[pid].setdefault("amb", []).append("two_spellings")
            continue
        people[pid] = {"name": name, "nat": nat, **r} | ({"amb": amb} if amb else {})
    out_goals = [{"m": g["m"], "team": g["team"], "p": gname[(g["name"], g["nat"])], "pteam": g["pteam"], "min": g["min"], "own": g["own"],
                  "pen": g["pen"]} for g in sorted(goals, key=lambda g: (g["m"], g["min"], g["team"], g["name"]))]

    # ---- the editions ------------------------------------------------------------------------------------------------
    editions_out = []
    for y, e in sorted(eds.items()):
        fs = sorted((m for m in matches if m["year"] == y and m["stage"] == "final"), key=lambda m: m["date"])
        f = fs[-1]                                         # 1968: the replay
        if not f["winner"] or any(m["winner"] for m in fs[:-1]):
            raise SourceError(f"{y}: the final has no winner")
        loser = f["away"] if f["winner"] == f["home"] else f["home"]
        t = next((m for m in matches if m["year"] == y and m["stage"] == "third-place match"), None)
        third = t["winner"] if t else None
        if t and {t["home"], t["away"]} & {f["home"], f["away"]}:
            raise SourceError(f"{y}: a finalist in the match for the third place")
        semi = sorted({x for m in matches if m["year"] == y and m["stage"] == "semi-finals" for x in (m["home"], m["away"])})
        if semi and not {f["home"], f["away"]} <= {m["winner"] for m in matches if m["year"] == y and m["stage"] == "semi-finals"}:
            raise SourceError(f"{y}: the finalists are not the winners of the semi-finals")
        editions_out.append({"year": y, "name": f"UEFA Euro {y}", "hosts": list(e["hosts"]), "teams": sorted(e["teams"]), "winner": f["winner"],
                             "runner_up": loser, "third": third, "fourth": (t["away"] if third == t["home"] else t["home"]) if t else None,
                             "semi_finalists": semi})
    rivals = {}
    for (y, team, nat), c in sorted(rivals_raw.items()):
        rivals.setdefault(str(y), {})[team] = sorted({gname[(n, nat)] for n in c})
    return {"licence": LICENCE,
            "about": {"source": "martj42/international_results", "url": "https://github.com/martj42/international_results", "commit": COMMIT,
                      "licence": "CC0 1.0", "men_only": MEN, "files": {n: digest(ir[n]) for n in FILES},
                      "editions": sorted(eds), "rounds_and_control": {"source": "openfootball/euro", "url": "https://github.com/openfootball/euro",
                                                                      "commit": OF_COMMIT, "licence": "CC0 1.0",
                                                                      "files": {eds[y]["of"] + "/euro.txt": digest(texts["of"][y]) for y in sorted(eds)}},
                      "scorers_control": {"source": "en.wikipedia.org (solo controllo, nessun contenuto copiato)", "pages": tally},
                      "notes": ("Punteggio con i supplementari, senza i rigori della serie finale; un autogol è nella lista con la squadra che ne "
                                "beneficia (`team`) e quella del giocatore (`pteam`). La fonte non ha rose, formazioni né date di nascita. "
                                "`rivals`: marcatori delle due finaliste nelle qualificazioni, solo per le opzioni sbagliate.")},
            "editions": editions_out, "matches": matches, "goals": out_goals, "rivals": rivals, "people": dict(sorted(people.items()))}


def load() -> dict:
    return json.loads(PUBLIC.read_text(encoding="utf-8"))


def counts(d: dict) -> dict:
    scorers = {g["p"] for g in d["goals"]}
    basis = Counter(d["people"][p]["link_basis"].split(":")[0] for p in scorers)
    return {"editions": len(d["editions"]), "matches": len(d["matches"]), "goals": len(d["goals"]), "own_goals": sum(g["own"] for g in d["goals"]),
            "penalty_goals": sum(g["pen"] for g in d["goals"]), "shootouts": sum(1 for m in d["matches"] if m["pens"]),
            "goals_check": dict(sorted(Counter(m["check"]["goals"] for m in d["matches"]).items())), "scorers": len(scorers),
            "scorers_linked": basis["same_name_same_national_team"], "scorers_tm": sum(p.startswith("tm:p:") for p in scorers),
            "scorers_new": basis["new"], "scorers_ambiguous": sum(1 for p in scorers if d["people"][p].get("amb")), "people": len(d["people"])}


def main() -> None:
    data = build()
    PUBLIC.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(counts(data)), PUBLIC.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
