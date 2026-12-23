"""data/static/club_history.json: the pinned pages, the people and the matches (one per line, so a diff reads as facts).

`pin()` needs the network: the list of season articles (Wikidata), their current revisions, the people their scorers
link to. What it learns is kept in data/cache/history/{pins,people}.json until `write()` makes the file; the file
itself holds everything needed to make it again from the same revisions (`rebuild`), byte for byte.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from urllib.parse import quote

from ..paths import ROOT
from . import audit, build, comps, facts, people, wiki
from .clubs import BY_KEY, BY_QID, CLUBS, club_of

PINS = ROOT / "cache" / "history" / "pins.json"
PEOPLE = ROOT / "cache" / "history" / "people.json"
FIRST_SEASON, LAST_SEASON = 1927, 2025                      # concluded seasons only
SEASON = re.compile(r" (\d{4})-(\d{4})$")


def season_titles() -> dict[str, dict[str, str]]:
    """{club: {season: article}} of the followed clubs: the items Wikidata calls a season of that club (P5138)."""
    vals = " ".join(f"wd:{c.qid}" for c in CLUBS)
    rows = people._rows(f"""select ?c ?t where {{ values ?c {{ {vals} }} ?s wdt:P5138 ?c. ?a schema:about ?s;
        schema:isPartOf <https://it.wikipedia.org/>; schema:name ?t }}""")
    out: dict[str, dict[str, str]] = defaultdict(dict)
    for r in sorted(rows, key=lambda r: r["t"]):
        m = SEASON.search(r["t"])
        if not m or int(m.group(2)) != int(m.group(1)) + 1 or re.search(r"femminile|primavera", r["t"], re.I) \
                or not FIRST_SEASON <= int(m.group(1)) <= LAST_SEASON:
            continue
        season = f"{m.group(1)}-{m.group(2)}"
        if season in out[BY_QID[r["c"]].key]:
            raise ValueError(f"two season articles for {r['c']} {season}")
        out[BY_QID[r["c"]].key][season] = r["t"]
    return dict(out)


def _load(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _pin_all(want: dict[str, dict[str, str]], pins: dict) -> dict:
    todo = [(k, s, t) for k, v in sorted(want.items()) for s, t in sorted(v.items()) if s not in pins.get(k, {})]
    for i in range(0, len(todo), wiki.BATCH):
        part = todo[i:i + wiki.BATCH]
        got = wiki.pin([t for _, _, t in part])
        for k, s, t in part:
            if t in got:
                pins.setdefault(k, {})[s] = got[t]
        wiki.save_json(PINS, pins)
        print(f"  pages {i + len(part)}/{len(todo)}", flush=True)
    return pins


def serie_a_members(pins: dict) -> dict[str, set[str]]:
    """{club: seasons}: the clubs the articles of the followed clubs meet in the top division."""
    recs, _ = build.records({c.key: pins.get(c.key, {}) for c in CLUBS if c.first})
    out: dict[str, set[str]] = defaultdict(set)
    for r in recs:
        if r["comp"] in ("IT1", "DN", "DN46"):
            for lab in (r["home"], r["away"]):
                if club_of(lab):
                    out[club_of(lab)].add(r["season"])
    return out


def pin() -> None:
    titles = season_titles()
    pins = _load(PINS)
    first = {c.key: {s: t for s, t in titles.get(c.key, {}).items()} for c in CLUBS if c.first}
    pins = _pin_all(first, pins)
    members = serie_a_members(pins)
    other = {c.key: {s: t for s, t in titles.get(c.key, {}).items() if s in members[c.key]} for c in CLUBS if not c.first}
    pins = _pin_all(other, pins)
    known = people.resolve(list(build.names(pins)), _load(PEOPLE), save=lambda o: wiki.save_json(PEOPLE, o))
    people.labels(known, save=lambda o: wiki.save_json(PEOPLE, o))
    wiki.save_json(PEOPLE, known)


def base_name(title: str) -> str:
    return re.sub(r"\s*\([^)]*\)$", "", title)


def make(pins: dict, known: dict) -> dict:
    """The whole file from pinned pages and resolved links. Deterministic."""
    pins = {k: {s: {x: pins[k][s][x] for x in ("title", "revid", "sha256")} for s in sorted(pins[k])
                if FIRST_SEASON <= int(s[:4]) <= LAST_SEASON} for k in sorted(pins) if k in BY_KEY}
    used = build.names(pins)
    known = {t: known[t] for t in sorted(used) if t in known}
    r = build.build(pins, known)
    recs, _ = build.records(pins)
    who = build.People(known)
    who.same = r["same"]
    texts: dict[str, Counter] = defaultdict(Counter)
    titles: dict[str, Counter] = defaultdict(Counter)
    for rec in recs:
        for side in rec["goals"]:
            for g in side:
                p = who.pid(g, rec["page"])
                texts[p][g["text"]] += 1
                if g["who"]:
                    titles[p][(known.get(g["who"]) or {}).get("to") or g["who"]] += 1
    facts_of = {v["q"]: v for v in known.values() if v.get("q")}
    ppl = {}
    for p in sorted({g[1] for m in r["matches"] for g in [*m["g"], *m.get("g2", [])]}):
        # an existing article gives the name; otherwise the title of the missing article, or the bare name of the page
        if titles[p]:
            name = base_name(min(titles[p], key=lambda t: (-titles[p][t], t)))
        else:
            name = min(texts[p], key=lambda t: (-texts[p][t], t)) if texts[p] else p.split(":")[-1]
        e = {"n": name}
        f = facts_of.get(p, {})
        for k in ("tm", "dob"):
            if f.get(k):
                e[k] = f[k]
        if f.get("en") and build.norm(f["en"]) != build.norm(name):
            e["en"] = f["en"]
        al = sorted(t for t, n in texts[p].items() if build.norm(t) != build.norm(name))
        if al:
            e["al"] = al
            short = Counter()                               # the name the match reports use, without initials or numerals
            for t, n in texts[p].items():
                short[re.sub(r"^(?:[^\W\d_]{1,2}\.\s*)+|\s+[IVX]+$", "", t).strip()] += n
            e["s"] = min(short, key=lambda t: (-short[t], t))
        ppl[p] = e
    open_ = audit.make(r["matches"], pins, who, lambda p: ppl[p]["n"] if p in ppl else base_name(p.split(":")[-1]))
    art: dict[str, str] = {}
    for t in sorted(known, reverse=True):
        if known[t].get("q"):
            art[known[t]["q"]] = t
    for p in sorted({row[0] for v in open_.values() for s in v.values() for rows in s.values() for row in rows} - {"*"} - set(ppl)):
        # a player only a summary table gives a goal to: he has no goal here, but his interval is open
        ppl[p] = {"n": base_name(art.get(p, p.split(":")[-1])), "table": 1} | {k: facts_of[p][k] for k in ("tm", "dob") if facts_of.get(p, {}).get(k)}
    ppl = dict(sorted(ppl.items()))
    # a man no goal is given to (his link was wrong) is not in `people`: his date of birth stays with the link
    links = {t: ({"q": v["q"], **{k: v[k] for k in ("to", *(() if v["q"] in ppl else ("dob",))) if v.get(k)}} if v.get("q") and not v.get("no") else
                 {k: v[k] for k in ("no", "dis", "q", "to") if k in v}) for t, v in known.items()}
    return {"about": {
                "source": "Wikipedia in italiano, voci di stagione dei club («Associazione Sportiva Roma 1927-1928»…), alle revisioni in `pages`",
                "api": wiki.API, "licence": wiki.LICENCE, "attribution": wiki.ATTRIBUTION,
                "changes": "tabellini letti dal template {{Incontro di club}}, riconciliati fra le voci delle due squadre e collegati a Wikidata (CC0)",
                "perimeter": "prime squadre maschili dei club elencati per elemento Wikidata in history/clubs.py",
                "seasons": [FIRST_SEASON, LAST_SEASON],
                "legend": {"st": "1 una voce, 2 due voci concordi, x risultato in conflitto (sc2), t conflitto sul risultato risolto dai marcatori (sc2 l'altro)",
                           "gs": "1 una voce completa, 2 due voci concordi, x marcatori in conflitto (g2), t conflitto risolto dalla tabella di stagione del club (g2 l'altra lettura), i incompleti, a gara a tavolino",
                           "open": "totali non certi (history/audit.py): club, stagione, competizione, [persona, gol delle partite, gol della tabella]",
                           "g": "[lato 0 casa/1 trasferta per cui vale il gol, persona, minuto, recupero, '' | p rigore | o autogol]"}},
            "competitions": {k: {"name": v[0], "class": v[1]} for k, v in comps.COMPS.items()},
            "pages": pins, "links": links, "people": ppl, "same": r["same"], "left": r["left"],
            "open": open_, "matches": r["matches"]}


def dumps(d: dict) -> str:
    """Compact, one entry per line in the long sections."""
    one = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    out = ["{"]
    keys = list(d)
    for i, k in enumerate(keys):
        end = "," if i < len(keys) - 1 else ""
        v = d[k]
        if k in ("matches", "left"):
            out.append(f"{one(k)}:[")
            out += [one(x) + ("," if j < len(v) - 1 else "") for j, x in enumerate(v)]
            out.append("]" + end)
        elif k in ("people", "links", "same", "pages", "open"):
            out.append(f"{one(k)}:{{")
            items = sorted(v.items())
            out += [f"{one(a)}:{one(b)}" + ("," if j < len(items) - 1 else "") for j, (a, b) in enumerate(items)]
            out.append("}" + end)
        else:
            out.append(f"{one(k)}:{one(v)}" + end)
    out.append("}")
    return "\n".join(out) + "\n"


def write() -> dict:
    d = make(_load(PINS), _load(PEOPLE))
    facts.FILE.write_text(dumps(d), encoding="utf-8")
    facts.load.cache_clear()
    return d


def rebuild(d: dict) -> dict:
    """The file again, from its own pins and links (the pages come from the cache or, once, from Wikipedia)."""
    known = {}
    for t, v in d["links"].items():
        e = dict(v)
        p = d["people"].get(v.get("q", ""), {})
        for k in ("tm", "dob", "en"):
            if p.get(k) and not v.get("no"):
                e[k] = p[k]
        known[t] = e
    wiki.fetch_revisions([p["revid"] for v in d["pages"].values() for p in v.values()])
    return make(d["pages"], known)


def stats(d: dict) -> dict:
    ms = d["matches"]
    a = [m for m in ms if m["c"] == "IT1"]
    return {"pages": sum(len(v) for v in d["pages"].values()), "clubs": len(d["pages"]), "matches": len(ms),
            "goals": sum(len(m["g"]) for m in ms), "people": len(d["people"]),
            "people_wikidata": sum(p.startswith("Q") for p in d["people"]), "people_transfermarkt": sum("tm" in p for p in d["people"].values()),
            "score": dict(Counter(m["st"] for m in ms)), "scorers": dict(Counter(m["gs"] for m in ms)),
            "serie_a": {"matches": len(a), "score": dict(Counter(m["st"] for m in a)), "scorers": dict(Counter(m["gs"] for m in a))},
            "by_competition": dict(Counter(m["c"] for m in ms).most_common()), "left": dict(Counter(x["why"] for x in d["left"]))}
