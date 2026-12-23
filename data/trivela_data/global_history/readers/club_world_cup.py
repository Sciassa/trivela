"""FIFA Club World Cup 2000–2011 from the «full» files of openfootball/club-worldcup (CC0): the two elevens, the changes, the cards, the scorers,
the referee. From 2012 Transfermarkt has the matches.

A name becomes a person inside the squad of that club in that tournament (the squad files, with the day of birth). He is the player
Transfermarkt knows only when the day of birth is the same, the name agrees and nobody else fits; anybody else stays a person of this source."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, datetime

from .. import clubs, pins
from ..store import Batch, Register
from .early_world_cups import fold, in_squad

SOURCE = "openfootball_club_worldcup"
COMMIT = "673cb88e24e687f57a2e658b64cc4c1a222ad9fc"
YEARS = (2000, *range(2005, 2012))
DAY = re.compile(r"^\w{3} (\w{3} \d{1,2})\b.*?@ (.+)$")
MATCH = re.compile(r"^\s{2}(\S.*?) \([A-Z]{3}\) v (\S.*?) \([A-Z]{3}\)\s{2,}(\d+)-(\d+)( a\.e\.t\.)?(?:, (\d+)-(\d+) pen\.)?\s*$")
AT = r"(\d{1,3})(?:\+(\d{1,2}))?'"
CARD = re.compile(rf"\[(Y/R|Y|R) {AT}\]")
KIND = {"Y": "Y", "R": "R", "Y/R": "Y2"}


def pin() -> None:
    pins.github(SOURCE, "openfootball/club-worldcup", COMMIT, [f"more/{y}_clubworldcup-{k}.txt" for y in YEARS for k in ("full", "squads")])


def pieces(s: str, cut: str) -> list[str]:
    """`s` cut at `cut` outside brackets."""
    out, d, i = [], 0, 0
    for m in re.finditer(rf"[(\[]|[)\]]|{cut}", s):
        if m.group() in "([":
            d += 1
        elif m.group() in ")]":
            d -= 1
        elif d == 0:
            out.append(s[i:m.start()])
            i = m.end()
    return [x.strip() for x in [*out, s[i:]] if x.strip()]


def men(body: str) -> list[dict]:
    """The players of «A [Y 22'] - B (64' C (84' D)), E [c]»: starters first, each man who came on after the one he replaced."""
    out: list[dict] = []

    def one(x: str, on: int | None) -> dict:
        head, _, tail = x.partition("(")
        p = {"name": " ".join(re.sub(r"\[[^\]]*\]", "", head).split()), "captain": "[c]" in head or None, "on": on, "off": None, "cards": [(KIND[c[0]], int(c[1])) for c in CARD.findall(head)]}
        out.append(p)
        if m := re.match(rf"{AT} (.+)\)[^)]*$", tail):
            p["off"] = int(m[1])
            one(m[3], int(m[1]))
        return p

    for x in pieces(re.sub(r"\s+-\s*$", "", body), r",\s+|\s+-\s+"):
        one(x, None)
    return out


def goals(text: str, score: tuple[int, int]) -> list[list[dict]]:
    """The scorers of the two sides: «(A 2', 4', B 47'; C 74'(og))», an own goal on the side that got it."""
    halves = text.split(";") if ";" in text else [text, ""] if score[1] == 0 else ["", text]
    out: list[list[dict]] = [[], []]
    for s, half in enumerate(halves[:2]):
        who = None
        for x in pieces(half, r",\s+"):
            m = re.fullmatch(rf"(.*?)\s*{AT}\s*(\((?:p|og)\))?", x)
            if m and (who := m[1] or who):
                out[s].append({"name": who, "minute": int(m[2]), "added": int(m[3]) if m[3] else None, "kind": {"(p)": "p", "(og)": "o"}.get(m[4] or "", "")})
    return out


def parse(text: str, year: int) -> list[dict]:
    out: list[dict] = []
    day = venue = rnd = None
    for block in re.split(r"\n(?=\S)|\n(?=\s{2}\S.* v \S)", text):
        flat = " ".join(block.split())
        if m := re.match(r"▪+ (.+)$", flat):
            rnd = m[1]
        elif m := DAY.match(flat):
            day, venue = datetime.strptime(f"{m[1]} {year}", "%b %d %Y").date(), m[2]
        elif m := MATCH.match(block.split("\n")[0]):
            sc = (int(m[3]), int(m[4]))
            tail = " ".join(" ".join(block.split("\n")[1:]).split())
            out.append({"date": day, "venue": venue, "round": rnd, "home": m[1], "away": m[2], "score": sc, "aet": bool(m[5]) or None, "pens": (int(m[6]), int(m[7])) if m[6] else None, "referee": None, "sides": [[], []],
                        "goals": goals(tail[1:-1], sc) if tail.startswith("(") else [[], []]})
        elif out and flat.startswith("Refs: "):
            out[-1]["referee"] = re.sub(r"\s*\([A-Z]{3}\)$", "", flat[6:].split(", ")[0]).title()
        elif out and ": " in flat:
            who, body = flat.split(": ", 1)
            if who in (out[-1]["home"], out[-1]["away"]):
                out[-1]["sides"][who == out[-1]["away"]] = men(body)
    return out


def squads(text: str) -> dict[str, dict[str, tuple[str, str | None]]]:
    """{club: {key: (name, day of birth)}}"""
    out: dict[str, dict] = {}
    now: dict = {}
    for x in text.splitlines():
        if m := re.match(r"== (.+?) \([A-Z]{3}\)", x):
            now = out.setdefault(m[1], {})
        elif m := re.match(r"\s+(\d+|-),\s+(.+?)(?: \([A-Z]{3}\))?,\s+(?:GK|DF|MF|FW),\s+b\. (\d{4})/(\d\d)/(\d\d)", x):
            now[f"{m[2]}|{m[3]}-{m[4]}-{m[5]}"] = (m[2], f"{m[3]}-{m[4]}-{m[5]}")
    return out


def fits(shown: str, known: str) -> bool:
    """Two names of men born on the same day: a word of the family name in common, or one name inside the other."""
    a, b = fold(shown), fold(known)
    family = {w for w in fold(" ".join(w for w in shown.split() if re.search("[A-ZÀ-Ý]{2}", w)) or shown).split() if len(w) > 2 or len(a.split()) == 1}
    return bool(family & set(b.split())) or a.replace(" ", "") == b.replace(" ", "")


def load(con, reg: Register) -> dict:
    b, count = Batch(SOURCE), Counter()
    b.docs = {x["doc"]: x for x in pins.documents(SOURCE)}
    born: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for p in reg.people.values():
        if p["dob"] and p["tm"]:
            born[str(p["dob"])[:10]].append((str(p["tm"]), p["name"] or ""))
    for y in YEARS:
        doc = f"more/{y}_clubworldcup-full.txt"
        squad = squads(pins.path(SOURCE, f"more/{y}_clubworldcup-squads.txt").read_text(encoding="utf-8"))

        def person(club: str, name: str, squad=squad, y=y) -> str:
            mine = squad.get(club, {})
            k = in_squad(name, {k: v[0] for k, v in mine.items()})
            if not k:
                count["men not in the squad"] += 1
                return reg.person(name=name.title(), key=(SOURCE, f"{club}|{y}|{name}"), evidence="not in the squad")
            shown, dob = mine[k]
            same = [tm for tm, n in born[dob] if fits(shown, n)]
            tm = same[0] if len(same) == 1 else None
            count["men known by birth and name" if tm else "men of this source"] += 1
            return reg.person(name=None if tm else shown.title(), dob=dob, tm=tm, key=(SOURCE, f"{club}|{k}"), evidence="day of birth and name" if tm else "squad of the tournament")

        for n, m in enumerate(parse(pins.path(SOURCE, doc).read_text(encoding="utf-8"), y), 1):
            assert isinstance(m["date"], date)
            key = f"{y}:{n}"
            q = [clubs.resolve(t, None, y, SOURCE)[0] for t in (m["home"], m["away"])]
            ids = [reg.team(name=t, qid=x, tm=clubs.load().get(x or "", {}).get("tm"), key=f"{SOURCE}:{t}", country=clubs.load().get(x or "", {}).get("country")) for t, x in zip((m["home"], m["away"]), q, strict=True)]
            full = all(sum(p["on"] is None for p in s) == 11 for s in m["sides"])
            told = [len(g) for g in m["goals"]] == list(m["score"])
            count["matches"] += 1
            count["both elevens"] += full
            count["every scorer"] += told
            b.add("match", key=key, doc=doc, comp="WOR.CWC", season=str(y), round=m["round"], date=m["date"], home_id=ids[0], away_id=ids[1], home_name=m["home"], away_name=m["away"], hs=m["score"][0], a_s=m["score"][1],
                  aet=m["aet"], pen_h=m["pens"][0] if m["pens"] else None, pen_a=m["pens"][1] if m["pens"] else None, status="played", venue=m["venue"], referee=m["referee"],
                  goals_told="complete" if told else "incomplete", lineup_told="complete" if full else "partial" if any(m["sides"]) else "none")
            both = (m["home"], m["away"])
            for s in (0, 1):
                for p in m["sides"][s]:
                    who = person(both[s], p["name"])
                    b.add("lineup", key=key, side=s, person_id=who, name=p["name"], role="start" if p["on"] is None else "bench", captain=p["captain"], on_min=p["on"], off_min=p["off"], used=True)
                    for kind, at in p["cards"]:
                        b.add("card", key=key, side=s, person_id=who, name=p["name"], kind=kind, minute=at)
            i = 0
            for s in (0, 1):
                for g in m["goals"][s]:
                    i += 1
                    b.add("goal", key=key, n=i, side=s, person_id=person(both[1 - s if g["kind"] == "o" else s], g["name"]), name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])
    return {**b.write(con), **count}
