"""asromaultras.org: the two elevens, the changes, coaches, referee and scorers of the official matches of AS Roma. `verify_only` (see ..asromaultras).

Rules
- A page is used only when another source has a match of Roma on that day with that score: it adds the men on the pitch, it never adds a match,
  a competition or a result. Friendlies are not read. A page that agrees with no match is counted, not guessed.
- In a league two clubs meet once on each ground, so there the same season, ground, opponent and score are enough when the other source has no day or
  another one: the Italian articles have typing errors in the days (a league match on a Friday), and both days stay on record.
- Men are written by surname: they stay people of this source until their goals say who they are (reconcile.by_goals).
- A side counts with exactly eleven starters; the goals only when every scorer is a man of one side alone and the sum is the score.
- Italian Wikipedia cites this site: the two are not independent witnesses."""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from datetime import date

from .. import asromaultras as site
from .. import comps
from ..clubs import norm
from ..store import Batch, Register

SOURCE = "asromaultras"
ROMA = "12"                                            # its Transfermarkt id
MONTHS = {m: i for i, m in enumerate(("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"), 1)}
DAY = re.compile(r"(\d{1,2})\s*°?\s*(" + "|".join(MONTHS) + r")\s*,?\s*(\d{4})", re.IGNORECASE)
WEEK = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")
BROKEN = re.compile(r"(luned|marted|mercoled|gioved|venerd|sabato|domenica)(?:[iì]'?)?,?(\d{1,2})(" + "|".join(MONTHS) + r")(\d{4})(?!\d)", re.IGNORECASE)
COACH = re.compile(r"\b(?:A[lk][lk]enatore|Allenatori|All)\s*[.:]+\s*:?\s*", re.IGNORECASE)
BENCH = re.compile(r"\b(?:A\s+disp(?:osizione|\.)?|In\s+panchina|Panchina|Non\s+entrati)\s*[.:]+|(?<=[.)])\s*\((?=[^()\d']+,)", re.IGNORECASE)
END = re.compile(r"\b(?:FOTO|VIDEO|GIORNALI|Pagina iniziale|Normal 0|Spettatori|Angoli|Note|Ammoni|Espuls)\w*", re.IGNORECASE)
AT = re.compile(r"(?:dal(?:l['’])?\s*)?(\d{1,3})\s*(?:\+\s*\d+\s*)?['’′°`]*\s*(?:(?:del\s+)?([ps])\.?\s?t\b\.?)?\s*", re.IGNORECASE)


def flat(page: str) -> str:
    t = re.sub(r"<!--.*?-->|<(script|style|title)\b.*?</\1>", " ", page, flags=re.DOTALL | re.IGNORECASE)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xad", "").split())


def split(s: str) -> list[str]:
    out, d, i = [], 0, 0
    for k, c in enumerate(s):
        d += (c == "(") - (c == ")")
        if c in ",;" and d <= 0:
            out.append(s[i:k])
            i = k + 1
    return [x.strip() for x in [*out, s[i:]] if x.strip(" .")]


def minute(m: re.Match) -> int:
    n = int(m[1])
    return n + 45 if (m[2] or "").lower() == "s" and n <= 45 else n


def team(s: str) -> list[dict]:
    """The men of «Ginulfi, Morini, Orazi (71' Rosati), …»."""
    out: list[dict] = []
    s = BENCH.split(s)[0]
    for x in split(s):
        head, _, tail = x.partition("(")
        name = " ".join(re.sub(r"^\d+\s+|\s*\b[Cc]ap\.?$", "", head).split()).strip(" .-–")
        if not re.search(r"[^\W\d_]{2}", name):
            continue
        p = {"name": name, "on": None, "off": None}
        out.append(p)
        for y in split(tail.strip(" .)")):
            m = AT.match(y)
            who = " ".join(y[m.end():].split()).strip(" .()") if m else ""
            if who and re.fullmatch(r"[^\d:]{2,40}", who):
                p["off"] = minute(m)
                p = {"name": who, "on": minute(m), "off": None}
                out.append(p)
    return out


def scorers(s: str) -> list[dict]:
    """[{name, minute, kind}] of «5' Arveladze, 51' e 89' Del Vecchio; nel st 43' Cassano (rig.)»."""
    out: list[dict] = []
    half, wait = "", []
    for x in re.split(r"[,;]|\se\s", s):
        if m := re.search(r"\bnel(?:la)?\s*([ps])\.?\s?t|\bnel\s+(primo|secondo)", x, re.IGNORECASE):
            half = (m[1] or m[2])[0].lower()
        m = re.search(r"(\d{1,3})\s*['’′°`]*\s*(?:([ps])\.?\s?t\b\.?)?", x, re.IGNORECASE)
        if not m:
            continue
        n = int(m[1])
        wait.append((n, (m[2] or "").lower()))
        rest = re.sub(r"\([^)]*\)?", " ", x[m.end():])
        rest = re.sub(r"\b(?:su\s+)?(?:rig(?:ore)?|aut(?:orete|ogol)?|r)\b\.?", " ", rest, flags=re.IGNORECASE)
        name = " ".join(rest.split()).strip(" .:-–")
        if re.search(r"[^\W\d_]{2}", name):
            kind = "o" if re.search(r"\baut", x, re.IGNORECASE) else "p" if re.search(r"\brig", x, re.IGNORECASE) else ""
            last = wait[-1][1]
            out += [{"name": name, "minute": a + 45 if (h or last or half) == "s" and a <= 45 else a, "kind": kind} for a, h in wait]
            wait = []
    return out


def day_of(head: str) -> tuple[date, str] | None:
    """The day of the match and what is written before it. The site's fonts break words («24 marzo 199 1»): the day is then read without
    the blanks, and holds only if it falls on the weekday written next to it. A day that does not exist («31 aprile») is not corrected."""
    d = DAY.search(head)
    if d:
        at, parts, week = d.start(), d.groups(), None
    else:
        where = [i for i, c in enumerate(head) if not c.isspace()]
        d = BROKEN.search("".join(head[i] for i in where))
        if not d:
            return None
        at, parts, week = where[d.start()], d.groups()[1:], WEEK.index(d[1].lower()[:3])
    try:
        day = date(int(parts[2]), MONTHS[parts[1].lower()], int(parts[0]))
    except ValueError:
        return None
    return (day, head[:at]) if week in (None, day.weekday()) else None


def read(page: str, text: str) -> dict | None:
    """What a page tells, None for a friendly and for a page without a day or a sheet. `sides`: the home side first."""
    i = re.search(r"Tabellino", text)
    if not i or re.search(r"Amichevole", page + text[:i.start()][:200], re.IGNORECASE):
        return None
    head, body = text[:i.start()], re.sub(r"^Tabellino(?:\s+partita)?\s*:?\s*", "", text[i.start():])
    when = day_of(head)
    names = re.match(r"\d{4}(.*?)\.html?$", page)[1]
    if not when or "roma" not in names.lower():
        return None
    day, head = when
    sc = re.search(r"(?<![\d.:])(\d{1,2})\s*-\s*(\d{1,2})(?![\d.:])", head)
    if not sc:
        return None
    # the heading says who was at home («RO MA - NAPOLI 2-2»): one page has the clubs of its name the other way round
    sides = ["roma" in re.sub(r"\s", "", x).lower() for x in re.split(r"\s*[-–/]\s*", head[:sc.start()].strip())[-2:]]
    home = sides[0] if len(sides) == 2 and sum(sides) == 1 else names.lower().startswith("roma")
    ref = re.search(r"\bArbitro\s*:\s*", body)
    line = END.split(body[:ref.start()] if ref else body)[0]
    after = body[ref.end():] if ref else ""
    goals = re.search(r"\b(?:RET[EI]|Ret[ei]|MARCATOR[EI]|Marcator[ei]|GOL)\s*:\s*", after)
    out = {"date": day, "score": (int(sc[1]), int(sc[2])), "home": home, "sides": [[], []], "coach": [None, None], "referee": None, "goals": []}
    if ref:
        r = re.split(r"\s+d[ia]\s|\s*\(|\.\s|\bRET|\bRet|\bMarc|\bSpett", END.split(after)[0])[0].strip(" .:")
        out["referee"] = r if 2 < len(r) < 40 and not re.search(r"\d", r) else None
    if goals:
        out["goals"] = scorers(END.split(after[goals.end():])[0])
    # the two sides: «ROMA (4-3-3): …. Allenatore: Capello. AJAX: …»; Roma's name is always written, and says which one it is
    at = [m for m in re.finditer(r"(?:^|(?<=[\s.]))R\s?[Oo]\s?[Mm]\s?[Aa]\s*(?:\([\d\s–-]+\)\s*:?|:)\s*", line)]
    if len(at) != 1:
        return out
    a = at[0]
    if a.start() < 3:                                  # Roma first: the other begins after her coach
        mine = line[a.end():]
        c = COACH.search(mine)
        rest = mine[c.end():] if c else ""
        o = re.search(r"([^,;:()]+?)\s*(?:\([\d\s–-]+\)\s*:?|:)\s*", rest)
        if not c or not o:
            return out
        roma, other, tail = mine[:c.start()], rest[o.end():], o[1]
    else:
        o = re.match(r"([^,;:()]+?)\s*(?:\([\d\s–-]+\)\s*:?|:)\s*", line)
        if not o:
            return out
        other, roma, tail = line[o.end():a.start()], line[a.end():], None
    for k, s, extra in ((0 if home else 1, roma, tail), (1 if home else 0, other, None)):
        c = COACH.search(s)
        out["sides"][k] = team(s[:c.start()] if c else s)
        coach = s[c.end():] if c else extra or ""
        w = re.match(r"\s*((?:[A-Z]\.\s*)?(?:(?:D[aei]l?|La|Lo|Van|Dos)\s+)?[^\W\d_][\w'’.-]*[^\W_.])", coach)
        out["coach"][k] = w[1] if w else None
    return out


def told(m: dict) -> list[tuple[int, str, dict]] | None:
    """[(side that got the goal, name of the man in the line-up, goal)], None when one scorer is not a man of one side alone."""
    out = []
    for g in m["goals"]:
        n = norm(g["name"])
        hit = [(s, p["name"]) for s in (0, 1) for p in m["sides"][s] if n and (norm(p["name"]) == n or norm(p["name"]).split()[-1:] == n.split()[-1:])]
        if len(hit) != 1:
            return None
        s, name = hit[0]
        out.append((1 - s if g["kind"] == "o" else s, name, g))
    return out if [sum(x[0] == s for x in out) for s in (0, 1)] == list(m["score"]) else None


def load(con, reg: Register) -> dict:
    b, count = Batch(SOURCE), Counter()
    if not site.FILE.exists():
        return {}
    pins = json.loads(site.FILE.read_text(encoding="utf-8"))
    roma = reg.team(name="AS Roma", tm=ROMA)
    known: dict[date, set[tuple]] = {}
    league: dict[tuple, set[tuple]] = {}
    for comp, season, h, a, hs, as_, hn, an in con.execute("select comp, season, home_id, away_id, hs, a_s, home_name, away_name from claim.match where (home_id = ? or away_id = ?) and hs is not null and comp like 'ITA.%'", [roma, roma]).fetchall():
        if comps.round_robin(comp, season):
            league.setdefault((season, h == roma, norm((an if h == roma else hn) or "")), set()).add((comp, season, h, a, hs, as_))
    for d, comp, season, h, a, hs, as_ in con.execute("select date, comp, season, home_id, away_id, hs, a_s from claim.match where (home_id = ? or away_id = ?) and date is not null and hs is not null", [roma, roma]).fetchall():
        known.setdefault(d, set()).add((comp, season, h, a, hs, as_))
    for page, sha in sorted(pins.items()):
        if not site.RE_MATCH.match(page) or not site.path(page).exists():
            continue
        count["match pages"] += 1
        m = read(page, flat(site.text(page)))
        if not m:
            count["friendlies or without a sheet"] += 1
            continue
        fit = {x for x in known.get(m["date"], ()) if x[4:] == m["score"] and (x[2] == roma) == m["home"]}
        other = re.sub(r"^\d{4}|\.html?$|roma", "", page, flags=re.IGNORECASE)
        if not fit:
            y = m["date"].year - (m["date"].month < 8)
            fit = {x for x in league.get((comps.label("ITA.A", y), m["home"], norm(other)), ()) if x[4:] == m["score"]}
            count["league match with another day"] += bool(fit)
        if len({x[:2] for x in fit}) != 1:
            count["no such match"] += 1
            continue
        comp, season, h, a, *_ = min(fit)
        b.docs[page] = {"source_id": SOURCE, "doc": page, "title": page, "ref": site.SITE + page, "sha256": sha}
        full = [sum(p["on"] is None for p in s) == 11 for s in m["sides"]]
        goals = told(m) if all(full) else None
        count["both elevens"] += all(full)
        count["every scorer"] += goals is not None
        b.add("match", key=page, doc=page, comp=comp, season=season, date=m["date"], home_id=h, away_id=a, home_name="Roma" if m["home"] else other, away_name=other if m["home"] else "Roma", hs=m["score"][0], a_s=m["score"][1],
              status="played", referee=m["referee"], coach_h=m["coach"][0], coach_a=m["coach"][1], goals_told="complete" if goals is not None else "none", lineup_told="complete" if all(full) else "partial" if any(full) else "none")

        def person(side: int, name: str, ids=(h, a), season=season) -> str:
            return reg.person(name=name, key=(SOURCE, f"{ids[side]}|{season}|{norm(name)}"), evidence="surname in the match sheet")

        for s in (0, 1):
            for p in m["sides"][s] if full[s] else ():
                b.add("lineup", key=page, side=s, person_id=person(s, p["name"]), name=p["name"], role="start" if p["on"] is None else "bench", on_min=p["on"], off_min=p["off"], used=True)
        for i, (s, name, g) in enumerate(goals or (), 1):
            b.add("goal", key=page, n=i, side=s, person_id=person(1 - s if g["kind"] == "o" else s, name), name=name, minute=g["minute"], kind=g["kind"])
    return {**b.write(con), **count}
