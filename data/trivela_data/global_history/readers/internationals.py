"""National teams: qualifiers, Nations League and the final tournaments from 2010, from `martj42/international_results` (CC0, men's full
internationals only by its own statement), with the scorers it knows. The scorers have a name and a team, no identifier: they stay people
of this source until a rule with evidence links them."""

from __future__ import annotations

import csv
from collections import defaultdict

from .. import comps, pins
from ..store import Batch, Register

SOURCE = "international_results_q"
COMP = {"FIFA World Cup qualification": "NAT.WCQ", "UEFA Euro qualification": "NAT.ECQ", "UEFA Nations League": "NAT.NL"}
FINALS = {"FIFA World Cup": "NAT.WC", "UEFA Euro": "NAT.EC"}      # from 2010: a second witness, and the only one of the last rounds of 2026


def _season(comp: str, day: str) -> str:
    y = int(day[:4])
    if comp == "NAT.NL":                              # from June or September of an even year to the next year; its play-offs until March after
        y0 = y if y % 2 == 0 and int(day[5:7]) >= 6 else y - 1 if y % 2 else y - 2
        return comps.label(comp, y0)
    if comp in ("NAT.EC", "NAT.ECQ") and y == 2021:               # Euro 2020 was played in 2021
        return "2020"
    return str(y if comp in FINALS.values() else comps.edition_of(comp, y))


def load(con, reg: Register) -> dict:
    b = Batch(SOURCE)
    b.docs = {d["doc"]: d for d in pins.documents(SOURCE)}
    read = lambda f: csv.DictReader(pins.path(SOURCE, f).open(encoding="utf-8"))
    goals, pens = defaultdict(list), {}
    for g in read("goalscorers.csv"):
        goals[g["date"], g["home_team"], g["away_team"]].append(g)
    for s in read("shootouts.csv"):
        pens[s["date"], s["home_team"], s["away_team"]] = s["winner"]
    for r in read("results.csv"):
        comp = COMP.get(r["tournament"]) or (FINALS.get(r["tournament"]) if r["date"] >= "2010" else None)
        if not comp or not r["home_score"].isdigit():
            continue
        k = (r["date"], r["home_team"], r["away_team"])
        gs, sc = goals.get(k, []), (int(r["home_score"]), int(r["away_score"]))
        side = [0 if g["team"] == r["home_team"] else 1 for g in gs]
        n = [side.count(0), side.count(1)]
        b.add("match", key="|".join(k), doc="results.csv", comp=comp, season=_season(comp, r["date"]), date=r["date"], home_id=reg.team(name=r["home_team"], kind="national"),
              away_id=reg.team(name=r["away_team"], kind="national"), home_name=r["home_team"], away_name=r["away_team"], neutral=r["neutral"] == "TRUE", hs=sc[0], a_s=sc[1],
              aet=True if k in pens else None, status="played", city=r["city"], goals_told="complete" if n == list(sc) else "incomplete" if gs else "none", lineup_told="none")
        for i, (g, s) in enumerate(zip(gs, side, strict=True), 1):
            mm = g["minute"].split(".")[0]
            own = g["own_goal"] == "TRUE"
            nation = g["team"] if not own else r["away_team"] if s == 0 else r["home_team"]
            who = reg.person(name=g["scorer"], key=(SOURCE, f"{g['scorer']}|{nation}")) if g["scorer"] not in ("", "NA") else None
            b.add("goal", key="|".join(k), n=i, side=s, person_id=who, name=g["scorer"] if who else None, minute=int(mm) if mm.isdigit() else None,
                  kind="o" if own else "p" if g["penalty"] == "TRUE" else "")
    return b.write(con)
