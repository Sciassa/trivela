"""French and Spanish cups edition by edition, from their articles in the French and the Spanish Wikipedia: early rounds, days, scorers and, in the
French articles of 1917–1923 and of the finals, the two line-ups.

- A box with a day is a match of its own; one without a day follows `german_articles.place`: it confirms, and it adds a match only in a national
  cup, when nobody tells a match of those two clubs in that edition. The European editions are read the same way.
- A second team linked to the article of its club is not the club (`second`).
- Scorers and players without a link are named by the squad of the club in that season (`people.Squads.short`), or stay names of this source.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from .. import clubs, comps, people
from ..store import Batch, Register
from ..wiki import Items, Pages
from . import club_articles, spanish
from . import cup_articles as cup
from .french_lineups import eleven
from .german_articles import place

SOURCES = {"fr": ("cups_fr", "wikipedia_fr_cups"), "es": ("cups_es", "wikipedia_es_cups")}
FR: tuple[tuple[str, str], ...] = (
    (r"Coupe de France", "FRA.CUP"), (r"Coupe de la Ligue", "FRA.LC"), (r"Trophée des champions", "FRA.SC"), (r"Coupe UEFA", "EUR.UC"), (r"villes de foires", "EUR.FC"),
    (r"clubs champions européens", "EUR.EC"), (r"Coupe Intertoto", "EUR.IT"),
)
STAGE = re.compile(r"final|ronda|eliminatoria|\btour\b|cuartos|octavos|dieciseis|treintaidos|grupo|groupe|fase|clasific|jornada|playoff|barrage|manche", re.IGNORECASE)
LAND = {"FRA": "France", "ESP": "Spain"}


def edition(lang: str, title: str) -> tuple[str, int] | None:
    if re.search(r"f[ée]min|femen|gambardella|juvenil|futsal|beach|plage|outre-mer|amateur", title, re.IGNORECASE):
        return None
    if lang == "es":
        return cup.edition(title)
    comp = next((c for rx, c in FR if re.search(rx, title)), None)
    m = re.search(r"\b(1[89]\d\d|20\d\d)(?:-(\d{2,4}))?\b", title)
    if not comp or not m:
        return None
    y = int(m.group(1))
    return comp, y - (comp in ("FRA.CUP", "FRA.LC") and not m.group(2))      # «Finale de la Coupe de France 1957» closes 1956/57


def second(article: str | None, name: str) -> str | None:
    """The name of a second team linked to the article of the first."""
    if not re.search(r"\((?:[bB]|II|[rR]éserve)\)$|\s(?:B|II)$|\bréserve\b", name) or re.search(r"\b(?:B|II)$|réserve|Atl[eè]tic", article or ""):
        return None
    return re.sub(r"\s*\([^)]*\)$", "", article or re.sub(r"\s*(?:\((?:[bB]|II|[rR]éserve)\)|\b(?:B|II)|réserve)$", "", name)) + " B"


def _cells(row: str) -> list[str]:
    """The cells of a table row, without their attributes."""
    hold: list[str] = []
    s = re.sub(r"\[\[[^\[\]]*\]\]|\{\{[^{}]*\}\}", lambda m: hold.append(m[0]) or f"\x00{len(hold) - 1}\x01", row)
    out = [re.sub(r"^\s*(?:[a-z]+\s*=\s*(?:\"[^\"]*\"|\S+)\s*)+\|", "", c, flags=re.IGNORECASE) for c in re.split(r"\|\||\n\s*\||\|(?=\|)", re.sub(r"^\s*\|", "", s))]
    return [re.sub("\x00(\\d+)\x01", lambda m: hold[int(m[1])], c).strip() for c in out]


def rows(text: str) -> list[dict]:
    """The results of a French article in tables, «club | 2 - 1 | club» or «club | first leg | aggregate | return | club», without a day.
    The legs count only when they add up to the aggregate."""
    t, out = re.sub(r"<!--.*?-->", lambda m: " " * len(m[0]), text, flags=re.DOTALL), []
    for m in re.finditer(r"^\|(?![-}+])[^\n]*(?:\n\s*\|(?![-}+])[^\n]*)*", t, re.MULTILINE):
        cells = _cells(m.group())
        at = [i for i, c in enumerate(cells) if re.fullmatch(r"\d{1,2} ?[-–] ?\d{1,2}(?:[ ,(].*)?", cup.plain(c))]
        if not at or at[0] == 0 or at[-1] + 1 >= len(cells) or at != list(range(at[0], at[-1] + 1)) or len(at) not in (1, 3):
            continue
        h, a = cells[at[0] - 1], cells[at[-1] + 1]
        got = [cup.score(cells[i]) for i in at]
        if any(not re.search(r"[^\W\d_]{3}", cup.plain(x)) or re.match(r"(?:Championnat|Ligue|District|Division)\b", cup.link(x) or "") for x in (h, a)) or None in got:
            continue
        base = {"pos": m.start(), "date": None, "goals": [[], []], "clean": True, "referee": None, "attendance": None, "venue": None, "round": None, "note": ""}
        one, two = ({"home": cup.link(x), "home_name": cup.plain(x)} for x in (h, a))
        away = lambda d: {"away": d["home"], "away_name": d["home_name"]}
        if len(at) == 1:
            c = cells[at[0]]
            pens = re.search(r"(\d{1,2})\s*[-–]\s*(\d{1,2})\s*(?:\{\{\s*tab|t\.?\s?a\.?\s?b)", c)
            out.append({**base, **one, **away(two), "score": got[0], "aet": True if re.search(r"\{\{\s*ap\s*\}\}|a\.?\s?p\.", c) else None, "pens": (int(pens[1]), int(pens[2])) if pens else None})
        elif (got[0][0] + got[2][0], got[0][1] + got[2][1]) == got[1]:
            out += [{**base, **one, **away(two), "score": got[0], "aet": None, "pens": None}, {**base, **two, **away(one), "score": got[2][::-1], "aet": None, "pens": None}]
    return out


def boxes(lang: str, text: str, y: int) -> list[dict]:
    if lang == "fr":
        out = [*club_articles.feuilles(text, y), *rows(text)]
    else:
        text = spanish.english(text)
        out, only = cup.parse(text)
        out += [{**m, "date": None, "goals": [[], []], "clean": True, "aet": None, "pens": None, "referee": None, "attendance": None, "venue": None, "round": None, "note": ""} for m in only]
    hs = club_articles.headings(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL))
    for m in out:
        path = club_articles.path_at(hs, m.pop("pos"))
        m["heads"] = path
        m["round"] = next((h for h in reversed(path) if STAGE.search(h)), None) or m["round"]
        m.setdefault("sides", [{"start": [], "bench": []}] * 2)
        m["home_name"], m["away_name"] = cup.tidy(m["home_name"]), cup.tidy(m["away_name"])
        for k in ("home", "away"):                     # a cup of 1946 whose «VGA Saint-Maur» links the women's side of today
            m[k] = None if m[k] and clubs.WOMEN.search(m[k]) else m[k]
    return out


def articles(lang: str) -> list[tuple[str, str, int, list[dict]]]:
    out, seen = [], set()
    p = Pages(SOURCES[lang][0], lang)
    for asked, (final, revid, _sha) in sorted(p.refs.items()):
        e = edition(lang, final)
        if e and revid not in seen:
            seen.add(revid)
            out.append((asked, *e, boxes(lang, p.text(asked), e[1])))
    return out


def load(con, reg: Register) -> dict:
    return {lang: load_lang(con, reg, lang) for lang in SOURCES if Pages(SOURCES[lang][0], lang).refs}


def load_lang(con, reg: Register, lang: str) -> dict:
    coll, src = SOURCES[lang]
    items, b, stats, squads = Items(lang), Batch(src), Counter(), people.Squads()
    b.docs = {d["doc"]: d for d in Pages(coll, lang).documents(src)}
    all_ = articles(lang)
    labels: dict[str, set[str]] = defaultdict(set)
    for _t, _c, _y, ms in all_:
        for m in ms:
            for a, n in ((m["home"], m["home_name"]), (m["away"], m["away_name"])):
                if a and items.get(a) and not second(a, n):
                    labels[n].add(items.get(a))
    teams: dict[tuple, str] = {}

    def team(article: str | None, name: str, comp: str) -> str:
        land = LAND.get(comp.split(".")[0])
        if x := second(article, name):
            article, name = None, x
        if (article or name, land) not in teams:
            q = items.get(article) if article else next(iter(labels[name])) if len(labels.get(name, ())) == 1 else None
            q = clubs.linked(q, name, land, None, src)
            x = clubs.known(q)
            teams[article or name, land] = reg.team(name=name or article, qid=q, tm=x.get("tm"), key=f"{lang}:{article or name}", country=x.get("country") or land)
        return teams[article or name, land]

    def person(link: str | None, name: str, club: str, y: int) -> str:
        q = items.get(link) if link else None
        why = f"{lang}.wikipedia link"
        if not q:
            q, why = squads.short(reg.teams[club]["qid"], name, y)
        return reg.person(name=re.sub(r"\s*\([^)]*\)$", "", link) if link else name, qid=q, key=(f"{lang}wiki", link or f"{club}|{y}|{name}"), evidence=why)

    known: dict[tuple, list[tuple]] = defaultdict(list)
    for comp, season, h, a, hs, as_, d in con.execute("select comp, season, home_id, away_id, hs, a_s, date from claim.match where hs is not null and regexp_matches(comp, '^(FRA|ESP|EUR)') order by all").fetchall():
        known[comp, season, frozenset((h, a))].append((h, a, (hs, as_), d))
    keys: Counter = Counter()
    told: set[tuple] = set()
    for turn in ("dated", "undated"):
        for asked, comp, y, ms in all_:
            season = str(y) if comp in comps.YEARLY else comps.label(comp, y)
            for m in ms:
                if m["date"] and not comps.in_season(m["date"], y) and not (comp in comps.YEARLY and m["date"].year == y):
                    stats["date outside the season"] += 1
                    m["date"] = None
                if not m["score"] or bool(m["date"]) != (turn == "dated"):
                    stats["no score"] += not m["score"] and turn == "dated"
                    continue
                h, a = team(m["home"], m["home_name"], comp), team(m["away"], m["away_name"], comp)
                if h == a or not m["home_name"] or not m["away_name"]:
                    stats["one club"] += 1
                    continue
                pair = known[comp, season, frozenset((h, a))]
                do = place((h, a, m["score"]), m["date"], pair, comp.split(".")[0] in LAND)
                stats[f"{turn}: {do}"] += 1
                if do == "drop":
                    continue
                if do == "turn":
                    h, a = a, h
                    m = {**m, "home": m["away"], "away": m["home"], "home_name": m["away_name"], "away_name": m["home_name"], "score": m["score"][::-1], "pens": m["pens"][::-1] if m["pens"] else None, "goals": m["goals"][::-1], "sides": m["sides"][::-1]}
                same = (comp, y, h, a, m["score"])
                if (*same, m["date"]) in told or (not m["date"] and same in told):
                    stats["told twice"] += 1
                    continue
                told |= {same, (*same, m["date"])}
                if m["date"]:
                    pair.append((h, a, m["score"], m["date"]))
                key = f"{comp}|{season}|{m['date'] or ''}|{m['home_name']}|{m['away_name']}|{m['score'][0]}-{m['score'][1]}"
                keys[key] += 1
                key += f"#{keys[key]}" if keys[key] > 1 else ""
                n, full = sum(map(len, m["goals"])), [len(s["start"]) == 11 for s in m["sides"]]
                ok = m["clean"] and [len(g) for g in m["goals"]] == list(m["score"])
                b.add("match", key=key, doc=f"{lang}:{asked}", comp=comp, season=season, stage="qualifying" if comp.startswith("EUR") and any(re.search(r"préliminaire|qualification|previa", x, re.IGNORECASE) for x in m["heads"]) else None, round=m["round"], date=m["date"],
                      home_id=h, away_id=a, home_name=second(m["home"], m["home_name"]) or m["home"] or m["home_name"], away_name=second(m["away"], m["away_name"]) or m["away"] or m["away_name"], hs=m["score"][0], a_s=m["score"][1], aet=m["aet"],
                      pen_h=m["pens"][0] if m["pens"] else None, pen_a=m["pens"][1] if m["pens"] else None, status="played", venue=m["venue"], referee=m["referee"], attendance=m["attendance"],
                      goals_told="complete" if ok else "incomplete" if n else "none", lineup_told="complete" if all(full) else "partial" if any(full) else "none")
                i = 0
                for s, side in enumerate(m["goals"]):
                    for g in side:
                        i += 1
                        b.add("goal", key=key, n=i, side=s, person_id=person(g["link"], g["name"], a if (s == 0) == (g["kind"] == "o") else h, y), name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])
                eleven(b, key, m["sides"], lambda p, s, h=h, a=a, y=y: person(p["link"], p["name"], (h, a)[s], y))
    return {**b.write(con), **stats}


def wanted(lang: str) -> list[str]:
    """Every article these matches link to: what items_<lang>.json must know."""
    out: set[str] = set()
    for _t, _c, _y, ms in articles(lang):
        for m in ms:
            out |= {x for x in (m["home"], m["away"]) if x} | {g["link"] for side in m["goals"] for g in side if g["link"]}
            out |= {p["link"] for s in m["sides"] for p in (*s["start"], *s["bench"]) if p["link"]}
    return sorted(out)
