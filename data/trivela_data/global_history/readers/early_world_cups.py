"""World Cups 1930–1966: the two elevens of every match, from the «full» files of openfootball/worldcup (CC0). The Fjelstul database, our source
for those tournaments, has line-ups only from 1970; checked on the years both have, the starters agree for 16,138 of 16,170 (docs/history).

A name becomes a person only inside the squad of that team in that tournament (22 men, from Fjelstul): the whole name, or the family name
when one man of the squad has it. Anybody else stays a person of this source. Goals are not read: Fjelstul has them all."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime

from .. import pins
from ..clubs import norm
from ..store import Batch, Register
from .existing import STATIC

SOURCE = "openfootball_worldcup"
YEARS = (1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966)
RE_DAY = re.compile(r"^\w{3} (\w{3} \d{1,2})\b.*?@ (.+)$")
RE_MATCH = re.compile(r"^\s{2,}(\S.*?) v (\S.*?)\s{2,}(\d+)-(\d+)")
RE_TEAM = re.compile(r"^([A-Z][A-Za-z ]+): (.+)$")
NATION = {"USA": "United States"}


def parse(text: str, year: int) -> list[dict]:
    """[{date, venue, home, away, score, referee, line: {team: [(name, captain)]}}]"""
    out: list[dict] = []
    day = venue = None
    lines = iter(text.splitlines() + [""])
    for x in lines:
        if m := RE_DAY.match(x):
            day, venue = datetime.strptime(f"{m[1]} {year}", "%b %d %Y").date(), m[2].strip()
        elif m := RE_MATCH.match(x):
            out.append({"date": day, "venue": venue, "home": NATION.get(m[1], m[1]), "away": NATION.get(m[2], m[2]), "score": (int(m[3]), int(m[4])), "referee": None, "line": {}})
        elif out and (m := RE_TEAM.match(x)):
            body = m[2]
            for y in lines:
                if not y.startswith("      "):
                    if n := RE_TEAM.match(y):                                 # the other team follows at once
                        _store(out[-1], m[1], body)
                        m, body = n, n[2]
                        continue
                    break
                body += " " + y.strip()
            _store(out[-1], m[1], body)
    return out


def _store(match: dict, who: str, body: str) -> None:
    if who == "Refs":
        match["referee"] = re.sub(r"\s*\([A-Z]{3}\)$", "", body.split(", ")[0]).strip().title()
        return
    who = NATION.get(who, who)
    if who in (match["home"], match["away"]):
        names = [n.strip() for n in re.split(r",\s+|\s+-\s+|\s+-$", body) if n.strip()]
        match["line"][who] = [(re.sub(r"\s*\[[^\]]*\]", "", n).strip(), "[c]" in n) for n in names]


def fold(s: str) -> str:
    """One spelling for the ways of writing an umlaut without the sign («Loertscher», «Lörtscher»)."""
    return re.sub(r"([aou])e", r"\1", norm(s))


def in_squad(name: str, squad: dict[str, str]) -> str | None:
    """The person of the squad ({id: name}) that `name` («Andre ABEGGLEN») can only be."""
    mine = fold(name)
    family = fold(" ".join(w for w in name.split() if re.search("[A-ZÀ-Ý]{2}", w))).replace(" ", "") or mine
    ends = lambda n: {"".join(n[i:]) for i in range(len(n))} | {n[0]}           # «DE CLERCQ» and «Declercq»; Korean names begin with the family
    whole = [p for p, n in squad.items() if sorted(fold(n).split()) == sorted(mine.split())]
    if len(whole) == 1:
        return whole[0]
    last = [p for p, n in squad.items() if family in ends(fold(n).split())]
    if len(last) > 1:                                                         # two of one family: the first name decides
        last = [p for p in last if fold(squad[p]).split()[0][:3] == mine.split()[0][:3]]
    return last[0] if len(last) == 1 else None


def load(con, reg: Register) -> dict:
    d = json.loads((STATIC / "wc_history.json").read_text(encoding="utf-8"))
    b = Batch(SOURCE)
    b.docs = {x["doc"]: x for x in pins.documents(SOURCE)}
    known = {(m["date"], frozenset((m["home"], m["away"]))): m for m in d["matches"]}
    count = Counter()
    for y in YEARS:
        doc = f"more/{y}_full.txt"
        squads = {t: {x["p"]: d["people"][x["p"]]["name"] for x in xs} for t, xs in d["squads"][f"WC-{y}"].items()}
        for n, m in enumerate(parse(pins.path(SOURCE, doc).read_text(encoding="utf-8"), y), 1):
            assert isinstance(m["date"], date)
            count["matches"] += 1
            count["not in Fjelstul on that day"] += (m["date"].isoformat(), frozenset((m["home"], m["away"]))) not in known
            full = [len(m["line"].get(t, [])) == 11 for t in (m["home"], m["away"])]
            key = f"{y}:{n}"
            b.add("match", key=key, doc=doc, comp="NAT.WC", season=str(y), date=m["date"], home_id=reg.team(name=m["home"], kind="national"), away_id=reg.team(name=m["away"], kind="national"),
                  home_name=m["home"], away_name=m["away"], hs=m["score"][0], a_s=m["score"][1], status="played", venue=m["venue"], referee=m["referee"], goals_told="none",
                  lineup_told="complete" if all(full) else "partial" if any(full) else "none")
            for side, t in enumerate((m["home"], m["away"])):
                for name, captain in m["line"].get(t, []):
                    p = in_squad(name, squads.get(t, {}))
                    v = d["people"].get(p or "", {})
                    count["men"] += 1
                    count["men not in the squad"] += p is None
                    pid = reg.person(name=v["name"], dob=v.get("dob"), tm=p[5:] if p.startswith("tm:p:") else None, key=("manita", p), evidence="squad of the tournament") if p else reg.person(
                        name=name.title(), key=(SOURCE, f"{t}|{name}|{y}"), evidence="not in the squad")
                    b.add("lineup", key=key, side=side, person_id=pid, name=name, role="start", captain=captain or None, used=True)
    return {**b.write(con), **count}
