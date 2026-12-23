"""Season articles -> one list of matches, each once, with its goals and the evidence behind them (SPEC §0.17).

A league match between two followed clubs is told by two articles, written season by season by different hands: they are
two readings to compare, never two matches and never a vote. What the two say is kept in the status of the match:

- `st` (score): `2` the two articles agree · `1` only one article tells the match · `x` they disagree (`sc2` keeps the other) ·
  `t` they did, and the scorers tell which one is right (`sc2` keeps the other);
- `gs` (scorers): `2` agree on every scorer · `1` one complete account · `x` two complete accounts that differ (`g2` keeps the
  other) · `t` they differed and the season table of the scoring club confirms the one kept (settle) · `i` the goals told do not add up to the score · `a` they do not because the match was awarded (0-2, 0-3 by decision).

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
                # each goal knows the club its scorer plays for that season: a bare name means one of its players
                m["goals"] = [[g | {"k": f"{m[('hk', 'ak')[i ^ bool(g.get('og'))]]}:{season}"} for g in side] for i, side in enumerate(m["goals"])]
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
    parent, size = list(range(len(recs))), [1] * len(recs)

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(i: int, j: int) -> None:
        a, b = sorted((find(i), find(j)))
        if a != b:
            parent[b] = a
            size[a] += size[b]

    day: dict[tuple, list[int]] = defaultdict(list)
    for i, r in enumerate(recs):
        if r["date"]:
            day[(r["date"], *sorted((r["hk"], r["ak"])))].append(i)
    for ids in day.values():
        homes = {recs[i]["hk"] for i in ids}
        # one article with both grounds on one day has a wrong date (Juventus-Torino and Torino-Juventus, 1950/51): two matches
        both = len(homes) > 1 and any(len({recs[i]["hk"] for i in ids if recs[i]["club"] == c}) > 1 for c in {recs[i]["club"] for i in ids})
        for h in sorted(homes) if both else [None]:
            same = [i for i in ids if h is None or recs[i]["hk"] == h]
            for j in same[1:]:
                join(same[0], j)
    groups: dict[tuple, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for i, r in enumerate(recs):
        groups[(r["season"], r["comp"], r["hk"], r["ak"])][r["club"]].append(i)
    for key in sorted(groups):
        by = groups[key]
        if len(by) != 2:
            continue
        la, lb = [sorted(by[c], key=lambda i: (recs[i]["date"] or "", i)) for c in sorted(by)]
        alone = lambda i: size[find(i)] == 1  # noqa: E731 - already the match of another article: not free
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
    if r.get("awarded") or "tav" in note or "giudice" in note or (sorted(r["score"]) in ([0, 2], [0, 3]) and n != r["score"] and sum(n) > 0
                                              and (n[r["score"].index(0)] > 0 or sum(n) > sum(r["score"]))):
        return "awarded"
    return "incomplete"


class People:
    """Links of the articles -> people. `known` is people.json: {title: {"q": item, …}} for the articles that exist."""

    def __init__(self, known: dict[str, dict]):
        self.known = known
        self.same: dict[str, str] = {}                      # unlinked or article-less name -> person, from a shared goal

    def pid(self, g: dict, page: str) -> str:
        """`Q…` a Wikidata item · `it:Title` a link to an article that does not exist · `n:club:season:name` a bare name.
        A link to a man who was a child or long retired that season (Mauro Di Francesco, an actor, for Eusebio) is a wrong
        link: what is left is the name shown."""
        k = g.get("k") or page
        if g["who"]:
            e = self.known.get(g["who"])
            if e and e.get("q") and not e.get("dis") and not e.get("no"):
                year = int(k.split(":")[1][:4])
                if not e.get("dob") or 14 <= year - int(e["dob"][:4]) <= 45:
                    return e["q"]
                raw = f"n:{k}:{norm(g['text'])}"
            else:
                raw = f"it:{g['who']}" if not (e and (e.get("dis") or e.get("no"))) else f"n:{k}:{norm(g['text'])}"
        else:
            raw = f"n:{k}:{norm(g['text'])}"
        return self.same.get(raw, raw)

    def enroll(self, recs: list[dict], pages: dict) -> int:
        """A bare name is the one man of that club and season whose name ends with it (the squad: who the summary table
        of the club's own article lists, and who the articles link as a scorer for it). Exact surname in a closed list of
        some thirty names; two men with that surname, and it stays a bare name."""
        from . import declared

        squad: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
        bare: dict[str, set] = defaultdict(set)
        for r in recs:
            for side in r["goals"]:
                for g in side:
                    p = self.pid(g, r["page"])
                    if p.startswith("n:"):
                        bare[g["k"]].add(p)
                    elif g["who"]:
                        squad[g["k"]][p] |= {norm(g["who"]), norm((self.known.get(g["who"]) or {}).get("to") or g["who"])}
        n = 0
        for k, ps in sorted(bare.items()):
            club, season = k.split(":")
            if season in pages.get(club, {}):
                for who in declared.players(wiki.text(pages[club][season]), season):
                    p = self.pid({"who": who, "text": who}, k)
                    if not p.startswith("n:"):
                        squad[k][p] |= {norm(who), norm((self.known.get(who) or {}).get("to") or who)}
            for raw in sorted(ps):
                words = raw.split(":")[3].split()
                last = [w for w in words if len(w) > 1]
                first = [w for w in words if len(w) == 1]
                fit = {p for p, names in squad[k].items() for x in names
                       if last and x.split()[-len(last):] == last and all(x.startswith(i) for i in first[:1])}
                if len(fit) == 1:
                    self.same[raw] = next(iter(fit))
                    n += 1
        return n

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
        if kinds[1] == "ok" != kinds[0] and "awarded" not in kinds:     # the score its own goals add up to
            rs, kinds, goals = rs[::-1], kinds[::-1], goals[::-1]
            m["sc"] = rs[0]["score"]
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
    elif m["st"] == "x" and kinds[0] == "ok" != kinds[1] and _who(goals[0]) == _who(goals[1]):
        m["gs"], m["st"], best = "2", "t", 0                # one score mistyped: both name the same scorers
    elif m["st"] == "x" and kinds == ["ok", "ok"]:
        m["gs"], best, m["g2"] = "x", 0, goals[1]           # two whole accounts of two scores: settle() may tell which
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


def settle(matches: list[dict], pages: dict[str, dict[str, dict]], people: People) -> int:
    """A third reading for the goals two accounts give to different players: the summary table of the scoring club's own
    article says how many goals each of them has in that competition. If for every player in the dispute the table fits
    one account and not the other, the match takes that account (`gs` = `t`, the other stays in `g2`). The table never
    adds a goal: both goals were told by an article, and one of the two is confirmed; when the two also differ on the score, the score goes with them. Repeated until nothing moves."""
    from . import declared

    tables: dict[tuple, dict[tuple, int]] = {}

    def table(club: str, season: str) -> dict[tuple, int]:
        k = (club, season)
        if k not in tables:
            out: Counter = Counter()
            seen: dict[str, set] = defaultdict(set)
            for who, row in declared.players(wiki.text(pages[club][season]), season).items():
                p = people.pid({"who": who, "text": who}, f"{club}:{season}")
                seen[p].add(who)
                for comp, (_, g) in row.items():
                    out[(p, comp)] += g
            tables[k] = {x: n for x, n in out.items() if len(seen[x[0]]) == 1}
            tables[k] |= {("*", comp): 1 for _, comp in out}            # the competitions the table tells
        return tables[k]

    by: dict[tuple, list[dict]] = defaultdict(list)         # club, season, competition -> its matches
    for m in matches:
        for side in (m["hk"], m["ak"]):
            by[(side, m["s"], m["c"])].append(m)

    def count(p: str, club: str, m: dict) -> int | None:
        """His goals in the other matches of that season, None if one of them is itself in dispute about him."""
        n = 0
        for x in by[(club, m["s"], m["c"])]:
            if x is m or x["gs"] == "a":
                continue
            i = int(x["ak"] == club)
            a = sum(g[0] == i and g[1] == p and g[4] != "o" for g in x["g"])
            if x["gs"] == "x" and a != sum(g[0] == i and g[1] == p and g[4] != "o" for g in x["g2"]):
                return None
            if x["gs"] == "i":
                return None
            n += a
        return n

    done, moved = 0, True
    while moved:
        moved = False
        for m in matches:
            if m["gs"] != "x":
                continue
            fits = [True, True]
            asked = 0
            for i, club in enumerate((m["hk"], m["ak"])):
                a, b = [Counter(g[1] for g in gs if g[0] == i and g[4] != "o") for gs in (m["g"], m["g2"])]
                for p in sorted(p for p in a | b if a[p] != b[p]):
                    if m["s"] not in pages.get(club, {}):
                        asked = -99
                        continue
                    t = table(club, m["s"])
                    want, rest = t.get((p, m["c"])), count(p, club, m)
                    if want is None and ("*", m["c"]) in t and not p.startswith("n:"):
                        want = 0                            # a table that tells everybody else's goals: he has none
                    elif want is not None:
                        asked += 1
                    if want is None or rest is None:
                        asked = -99
                        continue
                    fits = [f and rest + n[p] == want for f, n in zip(fits, (a, b))]
            if asked > 0 and fits[0] != fits[1]:
                if fits[1]:
                    m["g"], m["g2"] = m["g2"], m["g"]
                    if m["st"] == "x":
                        m["sc"], m["sc2"] = m["sc2"], m["sc"]
                if m["st"] == "x":
                    m["st"] = "t"
                m["gs"] = "t"
                done += 1
                moved = True
    return done


PLAYOFF = re.compile(r"(?i)spareggi|^andata|^ritorno|gara unica|finale|qualificazione")


def playoffs(matches: list[dict]) -> None:
    """A round robin has each side at home once against each other: what the articles put under «Serie A» beyond that is a
    play-off (Bologna-Inter 1964, Roma-Fiorentina 1989). It becomes a competition of its own, `IT1P`: official, but never a
    match of the championship table, as the league counts it. A match played again on its own round («Recupero») voids the
    first attempt. facts.SERIE_A_SIZE then has to give exactly the matches left (test_club_history)."""
    met: dict[tuple, list[dict]] = defaultdict(list)
    for m in matches:
        if m["c"] == "IT1":
            met[(m["s"], m["hk"], m["ak"])].append(m)
    number = lambda m: (re.match(r"\s*(\d+)", m["r"] or "") or [None, None])[1]  # noqa: E731
    for ms in met.values():
        for m in ms:
            if PLAYOFF.search(m["r"] or ""):
                m["c"] = "IT1P"
        rest = sorted((m for m in ms if m["c"] == "IT1"), key=lambda m: m["d"] or "")
        for a, b in zip(rest, rest[1:]):
            if number(a) == number(b) and re.search(r"(?i)recupero|ripetizione", b["r"] or "") and not re.search(r"(?i)recupero", a["r"] or ""):
                a["c"] = "VOID"
            else:
                b["c"] = "IT1P"


def build(pages: dict[str, dict[str, dict]], known: dict[str, dict]) -> dict:
    recs, left = records(pages)
    groups = cluster(recs)
    people = People(known)
    pairs = [(g[0], r) for g in groups for r in g[1:] if r["club"] != g[0]["club"] and g[0]["score"] == r["score"]]
    people.enroll(recs, pages)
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
    playoffs(out)
    settle(out, pages, people)
    return {"matches": out, "left": left, "same": dict(sorted(people.same.items()))}


def names(pages: dict[str, dict[str, dict]]) -> Counter:
    """Every article a scorer links to, with how many goals: the titles people.json must resolve."""
    recs, _ = records(pages)
    return Counter(g["who"] for r in recs for side in r["goals"] for g in side if g["who"])


def known_club(key: str) -> bool:
    return key in BY_KEY
