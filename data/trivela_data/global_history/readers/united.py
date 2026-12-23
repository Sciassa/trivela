"""Manchester United match by match since 1886: the one open archive found so far with a line-up for every match of a club before 2012.

`mufc_dataset` (jgib645/MUFC-Historical-Dataset, CC BY 4.0): facts taken from MUFCInfo. Its author reports a written permission of the site
(docs/SOURCES_PERMISSIONS.md, credit required); the letter itself is not published, so the verdict here is `verify_only` until the owner
of the project decides. Only the rows whose page is on mufcinfo.com are read: the ones the author took from other sites are left out.

One side only: eleven starters and the substitutes used of United, never of the opponent (`lineup_told = 'partial'`); red cards are
known for United alone and are not read. In the lists of
scorers `*` marks a man with a past or a future at the club (not kept), `(o.g.)` an own goal under the side that gains it.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict

from .. import clubs, comps, people, pins
from ..store import Batch, Register
from .england import identify, team

SOURCE = "mufc_dataset"
UNITED = "Q18656"
COMP = {"FIRST_DIV": "ENG.D1", "PREMIER_LEAGUE": "ENG.PL", "SECOND_DIV": "ENX.2", "FA_CUP": "ENG.FAC", "LEAGUE_CUP": "ENG.LC", "CHARITY_SHIELD": "ENG.CS", "EUROPEAN_CUP": "EC", "UEFA_CUP": "UEL",
        "CUP_WINNERS_CUP": "EUR.CWC", "FAIRS_CUP": "EUR.FC", "CLUB_WORLD_CUP": "WOR.CWC", "UEFA_SUPER_CUP": "EUR.SC", "INTERCONTINENTAL_CUP": "WOR.IC"}
RE_PART = re.compile(r"""^\*{0,2}\s*(?P<name>[^\d(?*]*?)\s*(?P<min>\d{1,3}|\?\?)?'?(?:\+(?P<added>\d{1,2}))?'?\s*(?:\((?P<mark>[^)]*)\))?\s*(?P<late>\d{1,3})?'?$""")


def competition(code: str, y: int) -> str | None:
    c = COMP.get(code)
    return {"EC": "EUR.EC" if y < 1992 else "EUR.UCL", "UEL": "EUR.UC" if y < 2009 else "EUR.UEL"}.get(c, c)


def goals(told: str) -> list[tuple[str, int | None, int | None, str]] | None:
    """[(name, minute, added, kind)] of one side; None when something in the list cannot be read: then the whole side is not told.
    A minute without a name belongs to the name before it, and «(2)» counts goals without minutes."""
    out: list[tuple[str, int | None, int | None, str]] = []
    name = ""
    for part in re.split(r",\s*|(?<=\))\s+(?=[*A-ZÀ-Ý])", told.strip()):
        m = RE_PART.match(part.strip())
        if not part.strip() or not m:
            return None if part.strip() else out
        name = m["name"].strip(" .") or name
        if not name:
            return None
        mark = (m["mark"] or "").strip(" .").lower()
        kind = "o" if mark in ("o.g", "og") else "p" if mark == "pen" else ""
        minute = m["min"] if m["min"] and m["min"] != "??" else m["late"]
        one = (name, int(minute) if minute else None, int(m["added"]) if m["added"] else None, kind)
        out += [one] * (int(mark) if mark.isdigit() else 1)
    return out


def load(con, reg: Register) -> dict:
    b = Batch(SOURCE)
    for d in pins.documents(SOURCE):
        b.docs[d["doc"]] = d
    names: dict = {}
    home = clubs.load()[UNITED]
    united = reg.team(name="Manchester United", qid=UNITED, tm=home.get("tm"), key=f"{SOURCE}:United", country="United Kingdom")
    said: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
    side_of: dict[str, int] = {}
    years: dict[str, int] = {}
    items = {"Manchester United": UNITED}
    unread = 0
    with pins.path(SOURCE, "data/published/mufc_matches.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            y = int(r["season_id"][:4])
            comp = competition(r["competition_code"], y)
            if not comp or r["match_status"] != "played" or "mufcinfo.com" not in r["source_url"] or not r["mufc_goals"]:
                continue
            k, other = r["match_id"], r["opponent_name"]
            side = 1 if r["venue_type"] == "away" else 0
            side_of[k], years[k] = side, y
            them = team(reg, names, SOURCE, other, y, not comp.startswith(("EUR", "WOR")))
            items[other] = reg.teams[them]["qid"]
            score = (int(r["mufc_goals"]), int(r["opponent_goals"]))
            told = [goals(r[c]) for c in ("mufc_scorers", "opponent_scorers")]
            unread += sum(t is None for t in told)
            full = all(t is not None and len(t) == s for t, s in zip(told, score, strict=True))
            pick = lambda xs, side=side: xs if side == 0 else xs[::-1]
            pens = pick((r["shootout_mufc"], r["shootout_opponent"]))
            hs, a_s = pick(score)
            ids, shown = pick((united, them)), pick((r["club_name_at_time"], other))
            b.add("match", key=k, doc="data/published/mufc_matches.csv", comp=comp, season=r["match_date"][:4] if comp in comps.YEARLY else comps.label(comp, y), round=r["raw_round_name"] or None,
                  date=r["match_date"], home_id=ids[0], away_id=ids[1], home_name=shown[0], away_name=shown[1], neutral=r["venue_type"] == "neutral", hs=hs, a_s=a_s,
                  aet=True if r["decided_by"] == "extra_time" else None, pen_h=int(pens[0]) if pens[0] else None, pen_a=int(pens[1]) if pens[1] else None, status="played",
                  venue=r["ground_name"] or None, attendance=int(r["attendance"]) if r["attendance_status"] == "observed" and r["attendance"] else None,
                  goals_told="complete" if full else "incomplete" if any(told) else "none", lineup_told="none")
            n = 0
            for mine, xs in enumerate(told):                                       # 0: the goals of United
                for nm, minute, added, kind in xs or []:
                    n += 1
                    said[nm, "Manchester United" if (mine == 0) != (kind == "o") else other].append((y, len(b.rows["goal"])))
                    b.add("goal", key=k, n=n, side=side if mine == 0 else 1 - side, name=nm, minute=minute, added=added, kind=kind)
    squads = people.Squads()
    with pins.path(SOURCE, "data/published/mufc_players.csv").open(encoding="utf-8-sig") as f:
        player = {r["canonical_player_id"]: r for r in csv.DictReader(f)}
    apps = defaultdict(list)
    with pins.path(SOURCE, "data/published/mufc_match_appearances.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["match_id"] in side_of:
                apps[r["canonical_player_id"]].append(r)
    pid = {}
    for p, xs in sorted(apps.items()):
        v, ys = player[p], [years[x["match_id"]] for x in xs]
        q, why = squads.find(UNITED, v["display_name"], (min(ys), max(ys)))
        pid[p] = reg.person(name=v["display_name"], qid=q, key=(SOURCE, p), dob=v["date_of_birth"] if v["date_of_birth_status"] == "observed" else None, evidence=f"corroborated: {why}" if q else why)
    # the scorers of United are the men of its line-up: the same shown name on the same day
    starters: dict[str, int] = defaultdict(int)
    on_day: dict[tuple[str, str], set[str]] = defaultdict(set)
    for p, xs in sorted(apps.items()):
        for x in xs:
            start = x["role"] == "starter"
            starters[x["match_id"]] += start
            on_day[x["match_id"], player[p]["display_name"]].add(pid[p])
            b.add("lineup", key=x["match_id"], side=side_of[x["match_id"]], person_id=pid[p], name=player[p]["display_name"], role="start" if start else "bench", number=int(x["shirt_number"]) if x["shirt_number"].isdigit() else None,
                  on_min=int(x["sub_on_minute"]) if x["sub_on_minute"].isdigit() else None, used=True)
    identify(b, reg, SOURCE, said, lambda club, _y: items.get(club))
    for g in b.rows["goal"]:
        who = on_day.get((g["key"], g["name"]), set())
        if len(who) == 1 and (g["side"] == side_of[g["key"]]) != (g["kind"] == "o"):
            g["person_id"] = next(iter(who))
    for m in b.rows["match"]:
        m["lineup_told"] = "partial" if starters[m["key"]] == 11 else "none"
    return {**b.write(con), "sides not read": unread}
