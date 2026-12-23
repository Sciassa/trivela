"""England since 1888: two compilations with an open licence.

- `elvidge_england` (Sean Elvidge, CC BY 4.0): every league match of the four divisions with its date, the scorers and the
  attendance where known, and the cup matches of the league clubs; updated every night, so it also has the season in course.
- `fjelstul_england` (Joshua C. Fjelstul, CC BY-SA 4.0, coded from Wikipedia): every league match without a date, checked by its author
  against the final tables. It is the second witness of the scores.

Scores include extra time and never the shoot-out. A side with a blank among its scorers is told incompletely: the match keeps the
names that are there and `goals_told` says «incomplete». The kind of a goal is known only when the source writes OG or pen:
Elvidge does not mark penalties, so a goal without a mark is `kind = NULL` («not told»), not «from open play».
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict

from .. import clubs, comps, people, pins
from ..store import Batch, Register

TIER = {1: None, 2: "ENX.2", 3: "ENX.3", 4: "ENX.4"}
CUP = {"FA Cup": "ENG.FAC", "Football League Cup": "ENG.LC", "FA Community Shield": "ENG.CS", "UEFA Champions League": "EC", "UEFA Europa League": "UEL",
       "European Cup Winners’ Cup": "EUR.CWC", "Inter-Cities Fairs Cup": "EUR.FC", "UEFA Super Cup": "EUR.SC", "UEFA Conference League": "EUR.UECL",
       "Intertoto Cup": "EUR.IT", "FIFA Club World Cup": "WOR.CWC", "Intercontinental Cup": "WOR.IC"}
EUROPEAN = {"EC", "UEL", "EUR.CWC", "EUR.FC", "EUR.SC", "EUR.UECL", "EUR.IT", "WOR.CWC", "WOR.IC"}
GAP = 6
ROUND = {"f": "Final", "s": "Semi-finals", "q": "Quarter-finals"}
RE_MARK = re.compile(r"\s*\(?\b(OG|o\.g\.|own goal|pen\.?|p)\)?\s*$", re.IGNORECASE)


def division(tier: int, y: int) -> str:
    return TIER[tier] or ("ENG.D1" if y < 1992 else "ENG.PL")


def cup(name: str, y: int) -> str:
    c = CUP.get(name) or "ENX." + re.sub(r"[^A-Z]", "", "".join(w[0] for w in name.split()).upper())
    return {"EC": "EUR.EC" if y < 1992 else "EUR.UCL", "UEL": "EUR.UC" if y < 2009 else "EUR.UEL"}.get(c, c)


def team(reg: Register, names: dict, source: str, name: str, y: int, english: bool = True) -> str:
    if (name, english, y) not in names:
        land = "United Kingdom" if english else None
        q, _why = clubs.resolve(name, land, None, source)
        if not q and english:                                       # Chester until 2010 and the club founded that year share the name
            q, _why = clubs.resolve(name, land, y, source)
        c = clubs.load().get(q or "", {})
        names[name, english, y] = reg.team(name=name, qid=q, tm=c.get("tm"), key=f"{source}:{name}", country=c.get("country"))
    return names[name, english, y]


def mark(raw: str) -> tuple[str, str | None]:
    """(name, kind) of a scorer as written: OG and pen. are kinds, anything else belongs to the name."""
    m = RE_MARK.search(raw)
    if not m:
        return raw.strip(), None
    return raw[: m.start()].strip(), "o" if m.group(1).lower().startswith("o") else "p"


def identify(b: Batch, reg: Register, src: str, said: dict, item) -> None:
    """Give a person to every goal: name, club and seasons together (people.py). The same name at the same club after more than
    `GAP` seasons without a goal is somebody else until proved otherwise. `item(club, year)` is the Wikidata item of a club."""
    squads = people.Squads()
    for (nm, club), xs in sorted(said.items()):
        xs.sort()
        runs: list[list[tuple[int, int]]] = [[xs[0]]]
        for x in xs[1:]:
            if x[0] - runs[-1][-1][0] > GAP:
                runs.append([])
            runs[-1].append(x)
        for run in runs:
            years = (run[0][0], run[-1][0])
            q, why = squads.find(item(club, years[1]), nm, years)
            pid = reg.person(name=nm, qid=q, key=(src, f"{nm}|{club}|{years[0]}"), evidence=f"corroborated: {why}" if q else why)
            for _y, i in run:
                b.rows["goal"][i]["person_id"] = pid


def elvidge(con, reg: Register) -> dict:
    src = "elvidge_england"
    b = Batch(src)
    for d in pins.documents(src):
        b.docs[d["doc"]] = d
    names: dict = {}
    seen: dict[str, int] = {}

    def key(*parts) -> str:
        k = "|".join(map(str, parts))
        seen[k] = seen.get(k, 0) + 1
        return k if seen[k] == 1 else f"{k}#{seen[k]}"

    english = set()
    said: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)      # (name, club) -> (season, goal row)
    with pins.path(src, "League_Results_Additional.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            y = int(r["Season"][:4])
            english |= {r["HomeTeam"], r["AwayTeam"]}
            comp = division(int(r["Tier"]), y)
            k = key(comp, r["Date"], r["HomeTeam"], r["AwayTeam"])
            sc = (int(r["hGoal"]), int(r["aGoal"]))
            told, any_ = True, False
            n = 0
            for side, (s, m) in enumerate((("hScorer", "hScorerMins"), ("aScorer", "aScorerMins"))):
                if not sc[side]:
                    continue
                who = [x.strip() for x in r[s].split(";")]
                mins = [x.strip() for x in r[m].split(";")]
                if len(who) != sc[side] or not all(who):
                    told = False
                if len(mins) != len(who):
                    mins = [""] * len(who)
                for w, t in zip(who, mins, strict=True):
                    if not w or w == "-":
                        continue
                    nm, kind = mark(w)
                    mm = re.fullmatch(r"(\d{1,3})(?:\+(\d{1,2}))?", t)
                    n += 1
                    any_ = True
                    # an own goal belongs to a man of the other side
                    club = r[("HomeTeam", "AwayTeam")[side if kind != "o" else 1 - side]]
                    said[nm, club].append((y, len(b.rows["goal"])))
                    b.add("goal", key=k, n=n, side=side, name=nm, minute=int(mm.group(1)) if mm else None, added=int(mm.group(2)) if mm and mm.group(2) else None, kind=kind)
            b.add("match", key=k, doc="League_Results_Additional.csv", comp=comp, season=comps.label(comp, y), date=r["Date"], home_id=team(reg, names, src, r["HomeTeam"], y),
                  away_id=team(reg, names, src, r["AwayTeam"], y), home_name=r["HomeTeam"], away_name=r["AwayTeam"], neutral=False, hs=sc[0], a_s=sc[1],
                  status="void" if r["Expunged"] == "1" else "played", attendance=int(r["Attendance"]) if r["Attendance"].isdigit() and int(r["Attendance"]) else None,
                  goals_told="complete" if told else "incomplete" if any_ else "none", lineup_told="none")
    identify(b, reg, src, said, lambda club, y: reg.teams[names[club, True, y]]["qid"])
    with pins.path(src, "Cup_Results.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            y = int(r["Season"][:4])
            comp = cup(r["Competition"], y)
            european = CUP.get(r["Competition"]) in EUROPEAN
            season = (r["Date"][:4] or str(y)) if comp in comps.YEARLY else comps.label(comp, y)
            if r["hGoal"] == "" or r["aGoal"] == "":
                continue
            ids = [team(reg, names, src, r[t], y, r[t] in english or not european) for t in ("HomeTeam", "AwayTeam")]
            pens = (int(r["hPen"]), int(r["aPen"])) if r["hPen"] and r["aPen"] else (None, None)
            b.add("match", key=key(comp, r["Date"], r["HomeTeam"], r["AwayTeam"]), doc="Cup_Results.csv", comp=comp, season=season, stage="qualifying" if re.search("qualif|prelim", r["Round"], re.IGNORECASE) else None,
                  round=ROUND.get(r["Round"], r["Round"]) or None, grp=r["Stage"] or None, leg=int(r["Leg"]) if r["Leg"].isdigit() else None, date=r["Date"] or None, home_id=ids[0], away_id=ids[1],
                  home_name=r["HomeTeam"], away_name=r["AwayTeam"], neutral=True if r["Round"] in ("f", "Final", "final") and european else None, hs=int(r["hGoal"]), a_s=int(r["aGoal"]),
                  aet=True if r["ExtraTime"] else None, pen_h=pens[0], pen_a=pens[1], status="played", goals_told="complete" if r["Score"] == "0-0" else "none", lineup_told="none")
    return b.write(con)


def fjelstul(con, reg: Register) -> dict:
    src = "fjelstul_england"
    b = Batch(src)
    for d in pins.documents(src):
        b.docs[d["doc"]] = d
    names: dict = {}
    with pins.path(src, "data-csv/matches.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            y, t = int(r["season"]), int(r["tier"])
            comp = division(t, y)
            for side in ("home_team_name", "away_team_name"):
                if r[side] == "Wimbledon" and y >= 2004:            # one name for the club of 1889-2004 and for the one founded in 2002
                    r[side] = "AFC Wimbledon"
            b.add("match", key=r["match_id"], doc="data-csv/matches.csv", comp=comp, season=comps.label(comp, y), home_id=team(reg, names, src, r["home_team_name"], y),
                  away_id=team(reg, names, src, r["away_team_name"], y), home_name=r["home_team_name"], away_name=r["away_team_name"], neutral=False,
                  hs=int(r["home_team_score"]), a_s=int(r["away_team_score"]), status="played",
                  goals_told="complete" if r["score"] == "0-0" else "none", lineup_told="none")
    return b.write(con)


def load(con, reg: Register) -> dict:
    return {"elvidge_england": elvidge(con, reg), "fjelstul_england": fjelstul(con, reg)}
