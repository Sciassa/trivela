"""Season articles -> one list of matches, each once, with its goals and the evidence behind them (SPEC §0.17).

A league match between two followed clubs is told by two articles, written season by season by different hands: they are
two readings to compare, never two matches and never a vote. What the two say is kept in the status of the match:

- `st` (score): `2` the two articles agree · `1` only one article tells the match · `x` they disagree (`sc2` keeps the other);
- `gs` (scorers): `2` agree on every scorer · `1` one complete account · `x` two complete accounts that differ (`g2` keeps the
  other) · `i` the goals told do not add up to the score · `a` they do not because the match was awarded (0-2, 0-3 by decision).

The identity of a scorer is the article his name links to, resolved to its Wikidata item (people.json); a name without
an article is tied to a player only when the other article names, for the same goal of the same match (side, minute),
a linked player with the same surname. Never by resemblance alone.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

from . import comps, parse, wiki
from .clubs import BY_KEY, club_of


def norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", s.lower().replace("ø", "o").replace("ł", "l").replace("đ", "d").replace("ß", "ss"))
                if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", re.sub(r"\s*\([^)]*\)", "", s)).split())


def side_key(label: str) -> str:
    return club_of(label) or "~" + norm(label)


def _day(d: str | None) -> int | None:
    return dt.date.fromisoformat(d).toordinal() if d else None


@lru_cache(maxsize=4096)
def _parsed(revid: int, sha256: str) -> tuple[list[dict], list[str]]:
    text = wiki.text({"revid": revid, "sha256": sha256})
    return parse.matches(text), parse.league(text)


def records(pages: dict[str, dict[str, dict]]) -> tuple[list[dict], list[dict]]:
    """Every match told by every article: pages = {club key: {season: {title, revid, sha256}}}; and what was left out."""
    out, left = [], []
    for key in sorted(pages):
        for season in sorted(pages[key]):
            ref = pages[key][season]
            told_here, league = _parsed(ref["revid"], ref["sha256"])
            for n, m in enumerate(told_here):
                m = m | {"season": season, "club": key, "page": f"{key}:{season}", "n": n, "hk": side_key(m["home"]), "ak": side_key(m["away"]),
                      "comp": comps.classify(m["heads"], m["see"], season)}
                if m["comp"] == "?" and m["heads"] and re.match(r"(?i)girone di (andata|ritorno)$|campionato$", m["heads"][0]):
                    m["comp"] = comps.classify(league, None, season)     # rounds under no name: the league of the infobox
                if key not in (m["hk"], m["ak"]):
                    left.append({"page": m["page"], "n": n, "why": "the club of the article does not play", "home": m["home"], "away": m["away"]})
                elif m["score"] is not None:
                    out.append(m)                           # without a score: not played yet, or not told
                else:
                    left.append({"page": m["page"], "n": n, "why": "no score", "home": m["home"], "away": m["away"], "date": m["date"]})
    return out, left


def _flip(r: dict) -> dict:
    """The same record with the sides exchanged (two articles that name a neutral-ground game in opposite order)."""
    out = r | {"home": r["away"], "away": r["home"], "hk": r["ak"], "ak": r["hk"], "score": r["score"][::-1], "goals": r["goals"][::-1],
               "side_issues": r["side_issues"][::-1]}
    return out | ({"pens": r["pens"][::-1]} if r.get("pens") else {})


def cluster(recs: list[dict]) -> list[list[dict]]:
    """The records of one and the same match. Two sides meet once a day: same two sides and same date is one match,
    whatever season, competition or order the articles put it under. Two articles also tell one match when season,
    competition and sides (home and away) agree and the dates are within three days, or, in a league, when it is the only
    meeting on that ground each of them has. A pair that fits two matches equally stays apart."""
    parent = list(range(len(recs)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(i: int, j: int) -> None:
        a, b = sorted((find(i), find(j)))
        parent[b] = a

    day: dict[tuple, list[int]] = defaultdict(list)
    for i, r in enumerate(recs):
        if r["date"]:
            day[(r["date"], *sorted((r["hk"], r["ak"])))].append(i)
    for ids in day.values():
        for j in ids[1:]:
            join(ids[0], j)
    groups: dict[tuple, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for i, r in enumerate(recs):
        groups[(r["season"], r["comp"], r["hk"], r["ak"])][r["club"]].append(i)
    for key in sorted(groups):
        by = groups[key]
        if len(by) != 2:
            continue
        la, lb = [sorted(by[c], key=lambda i: (recs[i]["date"] or "", i)) for c in sorted(by)]
        alone = lambda i: sum(1 for x in (*la, *lb) if find(x) == find(i)) == 1  # noqa: E731, B023
        la, lb = [i for i in la if alone(i)], [i for i in lb if alone(i)]
        for i in la:
            near = sorted((abs(_day(recs[i]["date"]) - _day(recs[j]["date"])), j) for j in lb
                          if find(j) != find(i) and alone(j) and recs[i]["date"] and recs[j]["date"]
                          and abs(_day(recs[i]["date"]) - _day(recs[j]["date"])) <= 3)
            if near and (len(near) == 1 or near[0][0] < near[1][0]):
                join(i, near[0][1])
            elif len(la) == len(lb) == 1 and comps.COMPS[key[1]][1] == "league":
                join(i, lb[0])                              # one meeting each: the date is what they disagree on
    out: dict[int, list[dict]] = defaultdict(list)
    for i, r in enumerate(recs):
        out[find(i)].append(r)
    res = []
    for rs in out.values():
        rs = sorted(rs, key=lambda r: (r["comp"] == "?", r["season"], r["club"], r["n"]))
        res.append([rs[0], *(_flip(r) if (r["hk"], r["ak"]) != (rs[0]["hk"], rs[0]["ak"]) else r for r in rs[1:])])
    return res


def told(r: dict) -> str:
    """How complete one account of the goals is: ok | awarded | incomplete."""
    n = [len(g) for g in r["goals"]]
    if n == r["score"] and not r["issues"]:
        return "ok"
    note = f"{r.get('note', '')} {r.get('raw_score', '')}".lower()
    if "tav" in note or "giudice" in note or (sorted(r["score"]) in ([0, 2], [0, 3]) and n != r["score"] and sum(n) > 0
                                              and (n[r["score"].index(0)] > 0 or sum(n) > sum(r["score"]))):
        return "awarded"
    return "incomplete"


class People:
    """Links of the articles -> people. `known` is people.json: {title: {"q": item, …}} for the articles that exist."""

    def __init__(self, known: dict[str, dict]):
        self.known = known
        self.same: dict[str, str] = {}                      # unlinked or article-less name -> person, from a shared goal

    def pid(self, g: dict, page: str) -> str:
        """`Q…` a Wikidata item · `it:Title` a link to an article that does not exist · `n:page:name` a bare name."""
        if g["who"]:
            k = self.known.get(g["who"])
            if k and k.get("q") and not k.get("dis") and not k.get("no"):
                return k["q"]
            raw = f"it:{g['who']}"
        else:
            raw = f"n:{page}:{norm(g['text'])}"
        return self.same.get(raw, raw)

    def learn(self, pairs: list[tuple[dict, dict]]) -> int:
        """Tie the names without an item to the player the other article links for the same goal (same surname, side,
        minute). A name two different players answer to is tied to nobody."""
        votes: dict[str, Counter] = defaultdict(Counter)
        for a, b in pairs:
            for i in (0, 1):
                ga, gb = [[g for g in r["goals"][i]] for r in (a, b)]
                for g in ga:
                    twins = [h for h in gb if h["m"] == g["m"] and bool(h.get("og")) == bool(g.get("og")) and g["m"] is not None]
                    if len(twins) != 1 or sum(1 for h in ga if h["m"] == g["m"]) != 1:
                        continue
                    h = twins[0]
                    pa, pb = self.pid(g, a["page"]), self.pid(h, b["page"])
                    if pa == pb:
                        continue
                    if not (set(norm(g["text"]).split()) & set(norm(h["text"]).split()) - {"de", "di", "da", "la", "van", "del"}):
                        continue
                    for x, y in ((pa, pb), (pb, pa)):
                        if not x.startswith("Q") and (y.startswith("Q") or (y.startswith("it:") and (x.startswith("n:") or y < x))):
                            votes[x][y] += 1
        n = 0
        for x, c in votes.items():
            if len(c) == 1:
                self.same[x] = next(iter(c))
                n += 1
        for x in list(self.same):                           # follow chains (n: -> it: -> Q)
            y, seen = self.same[x], {x}
            while y in self.same and y not in seen:
                seen.add(y)
                y = self.same[y]
            self.same[x] = y
        return n


def _goals(r: dict, people: People) -> list[list]:
    """[side, person, minute, added, kind] in the order told; side: the team the goal counts for; kind '' | p | o."""
    out = []
    for i in (0, 1):
        for g in r["goals"][i]:
            out.append([i, people.pid(g, r["page"]), g["m"], g.get("x", 0), "o" if g.get("og") else "p" if g.get("pen") else ""])
    return sorted(out, key=lambda g: (g[2] is None, g[2] or 0, g[3], g[0], g[1]))


def _who(gs: list[list]) -> Counter:
    return Counter((g[0], g[1], g[4] == "o") for g in gs)


def match_id(r: dict, twin: int) -> str:
    key = "|".join([r["season"], r["comp"], r["hk"], r["ak"], str(twin)])
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def merge(rs: list[dict], people: People) -> dict:
    """One match from its one or two accounts. Nothing is chosen by preference: a disagreement is kept as such."""
    first, every = rs[0], rs
    # an article that lists the same match twice (a cup across two seasons) is one account: its fuller telling
    seen: dict[str, dict] = {}
    for r in rs:
        old = seen.get(r["club"])
        if old is None or (told(old) != "ok" and told(r) == "ok"):
            seen[r["club"]] = r
    rs = [seen[c] for c in dict.fromkeys(r["club"] for r in rs)]
    m = {"s": first["season"], "c": first["comp"], "r": first["round"], "d": first["date"], "h": first["home"], "a": first["away"],
         "hk": first["hk"], "ak": first["ak"], "sc": first["score"], "src": [[r["page"], r["n"]] for r in every]}
    for k in ("aet", "pens", "ground", "referee"):
        v = next((r[k] for r in rs if r.get(k) is not None), None)
        if v is not None:
            m[k] = v
    other = sorted({r["comp"] for r in every} - {m["c"], "?"})
    if other:
        m["c2"] = other[0]                                  # the articles put it under two competitions
    dates = sorted({r["date"] for r in rs if r["date"]})
    m["d"] = dates[0] if dates else None
    if len(dates) > 1:
        m["d2"] = dates[1]
    kinds = [told(r) for r in rs]
    goals = [_goals(r, people) for r in rs]
    m["st"] = "1" if len(rs) == 1 else "2" if rs[0]["score"] == rs[1]["score"] else "x"
    if m["st"] == "x":
        m["sc2"] = rs[1]["score"]
    if "awarded" in kinds:
        m["gs"], best = "a", kinds.index("awarded")
    elif len(rs) == 2 and kinds == ["ok", "ok"] and m["st"] == "2":
        best = 0
        m["gs"] = "2" if _who(goals[0]) == _who(goals[1]) else "x"
        if m["gs"] == "x":
            m["g2"] = goals[1]
        elif [g[2] for g in goals[0]] != [g[2] for g in goals[1]]:
            m["min2"] = 1                                   # same scorers, some minute differs
    elif "ok" in kinds and m["st"] != "x":
        m["gs"], best = "1", kinds.index("ok")
    else:
        m["gs"], best = "i", max(range(len(rs)), key=lambda k: (kinds[k] == "ok", sum(map(len, rs[k]["goals"])), -k))
    m["g"] = goals[best]
    if m["gs"] == "i" and m["st"] != "x":
        # one side may still be told in full: its goals are as many as it scored, and every line of it could be read
        r = rs[best]
        m["ok"] = [int(len(r["goals"][i]) == r["score"][i] and not r["side_issues"][i]) for i in (0, 1)]
    return m


def build(pages: dict[str, dict[str, dict]], known: dict[str, dict]) -> dict:
    recs, left = records(pages)
    groups = cluster(recs)
    people = People(known)
    pairs = [(g[0], r) for g in groups for r in g[1:] if r["club"] != g[0]["club"] and g[0]["score"] == r["score"]]
    people.learn(pairs)
    people.learn(pairs)
    out, twins = [], Counter()
    for rs in sorted(groups, key=lambda g: (g[0]["season"], min(r["date"] or "9" for r in g), g[0]["hk"], g[0]["ak"], g[0]["comp"])):
        m = merge(rs, people)
        k = (m["s"], m["c"], m["hk"], m["ak"])
        m["id"] = match_id(rs[0], twins[k])
        twins[k] += 1
        out.append(m)
    if len({m["id"] for m in out}) != len(out):
        raise ValueError("two matches with one id")
    return {"matches": out, "left": left, "same": dict(sorted(people.same.items()))}


def names(pages: dict[str, dict[str, dict]]) -> Counter:
    """Every article a scorer links to, with how many goals: the titles people.json must resolve."""
    recs, _ = records(pages)
    return Counter(g["who"] for r in recs for side in r["goals"] for g in side if g["who"])


def known_club(key: str) -> bool:
    return key in BY_KEY
