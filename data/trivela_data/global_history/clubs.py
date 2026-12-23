"""The clubs of the programme: who a name in a source is.

`data/history/clubs.json` is built from Wikidata (CC0) by `python -m trivela_data.global_history clubs`: item, Transfermarkt id, country, years,
names and aliases in seven languages, men's senior sides only. The structured type of the item decides, never a word in its
name: an item typed as women's, youth or reserve team, or that competes in a women's class, is left out.

A name of a source becomes a club in one of three ways, tried in this order and written in `team_name.evidence`:

1. `table`    a line of data/history/club_names.csv, checked by hand (source or `*`, country, name, item, reason);
2. `wikidata` the normalised name is a label or an alias of exactly one club of that country alive in that season;
3. `fixtures` (reconcile.py) its results of a season are those of exactly one club of another source.

Anything else stays a club of its source with no item: it is never joined to another by likeness.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from functools import lru_cache

from .store import CACHE, OUT

LANGS = ("it", "en", "es", "fr", "de", "pt", "nl")
FILE = OUT / "clubs.json"
TABLE = OUT / "club_names.csv"
SAME = OUT / "club_same.csv"                          # two items of Wikidata for one club, checked by hand: item, the item kept, its Transfermarkt id, why
SPELLS = OUT / "club_spells.csv"                          # one item, several clubs in time: which one was playing
LINKED = OUT / "clubs_linked.csv"                      # what articles link as a side that played and clubs.json leaves out: reserve sides, items nobody dated
CLASSES = ("Q476028", "Q94579592", "Q15944511", "Q103229495", "Q103231176", "Q847017", "Q13580678")
# never a men's senior club: women's, reserve and youth sides, national teams, other sports (labels read on Wikidata, not remembered)
EXCLUDED = ("Q28140340", "Q51481377", "Q606060", "Q2412834", "Q131453774", "Q1711289", "Q44417630", "Q135408445", "Q14645593", "Q2887217", "Q20892731", "Q20900739",
            "Q33107434", "Q59489077")
COUNTRIES = {"Q38": "Italy", "Q145": "United Kingdom", "Q21": "United Kingdom", "Q25": "United Kingdom", "Q22": "United Kingdom", "Q26": "United Kingdom", "Q27": "Ireland", "Q29": "Spain",
             "Q142": "France", "Q235": "Monaco", "Q183": "Germany", "Q16957": "Germany", "Q713750": "Germany", "Q7318": "Germany", "Q43287": "Germany",
             "Q40": "Austria", "Q39": "Switzerland", "Q347": "Liechtenstein", "Q55": "Netherlands", "Q31": "Belgium", "Q32": "Luxembourg", "Q45": "Portugal",
             "Q35": "Denmark", "Q34": "Sweden", "Q20": "Norway", "Q33": "Finland", "Q189": "Iceland", "Q4628": "Faroe Islands", "Q36": "Poland",
             "Q213": "Czechia", "Q214": "Slovakia", "Q28": "Hungary", "Q218": "Romania", "Q219": "Bulgaria", "Q403": "Serbia", "Q224": "Croatia",
             "Q215": "Slovenia", "Q225": "Bosnia and Herzegovina", "Q236": "Montenegro", "Q221": "North Macedonia", "Q222": "Albania", "Q1246": "Kosovo",
             "Q41": "Greece", "Q229": "Cyprus", "Q43": "Turkey", "Q801": "Israel", "Q159": "Russia", "Q212": "Ukraine", "Q184": "Belarus", "Q217": "Moldova",
             "Q37": "Lithuania", "Q211": "Latvia", "Q191": "Estonia", "Q230": "Georgia", "Q399": "Armenia", "Q227": "Azerbaijan", "Q232": "Kazakhstan",
             "Q233": "Malta", "Q238": "San Marino", "Q228": "Andorra", "Q1410": "Gibraltar",
             "Q414": "Argentina", "Q155": "Brazil", "Q77": "Uruguay", "Q733": "Paraguay", "Q298": "Chile", "Q739": "Colombia", "Q736": "Ecuador", "Q419": "Peru",
             "Q96": "Mexico", "Q30": "United States", "Q17": "Japan", "Q884": "South Korea", "Q148": "China", "Q851": "Saudi Arabia", "Q878": "United Arab Emirates",
             "Q79": "Egypt", "Q1028": "Morocco", "Q948": "Tunisia", "Q262": "Algeria", "Q974": "DR Congo", "Q408": "Australia", "Q664": "New Zealand",
             "Q258": "South Africa", "Q794": "Iran", "Q783": "Honduras", "Q800": "Costa Rica", "Q846": "Qatar"}
# the names of women's sides, for the articles that link one and for the check at the end of a build: this warehouse is men's football only
WOMEN = re.compile(r"\(women\)|\(w\)|\bw\.?f\.?c\b|\bwomen\b|\bladies\b|f[ée]min|femen|femmin|frauen|damen\b|OL Lyonnes|Les Marseillaises", re.IGNORECASE)
# words that say «football club» and nothing about which one
GENERIC = {"fc", "ac", "as", "us", "cf", "sc", "ssc", "afc", "cfc", "ssd", "asd", "acf", "bc", "fbc", "calcio", "football", "club", "futbol", "fussball", "fußball", "ud", "cd", "sd",
           "rcd", "rc", "sv", "tsv", "vfb", "vfl", "vfr", "tsg", "spvgg", "spvg", "ss", "uc", "usd", "polisportiva", "associazione", "societa", "sportiva", "de", "the", "f", "c", "a", "s"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("ß", "ss").replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L").replace("đ", "d").replace("æ", "ae"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"[.'’]", "", s)).strip()


def core(s: str) -> str:
    """The name without the generic words and the year of foundation; empty when nothing else is left."""
    return " ".join(w for w in norm(re.sub(r"\([^)]*\)", " ", s)).split() if w not in GENERIC and not re.fullmatch(r"(18|19|20)?\d\d|1", w))


@lru_cache(maxsize=1)
def load() -> dict[str, dict]:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


@lru_cache(maxsize=1)
def table() -> dict[tuple[str, str, str], str]:
    if not TABLE.exists():
        return {}
    with TABLE.open(encoding="utf-8") as f:
        return {(r["source"], r["country"], norm(r["name"])): r["qid"] for r in csv.DictReader(f)}


@lru_cache(maxsize=1)
def same() -> dict[str, tuple[str, str | None]]:
    """item -> (the item kept, its Transfermarkt id)."""
    if not SAME.exists():
        return {}
    with SAME.open(encoding="utf-8") as f:
        return {r["qid"]: (r["keep"], r["tm"] or None) for r in csv.DictReader(f)}


@lru_cache(maxsize=1)
def more() -> dict[str, dict]:
    """Sides known only through a link. They have an identity of their own and never answer to a name (`resolve` does not see them)."""
    if not LINKED.exists():
        return {}
    with LINKED.open(encoding="utf-8") as f:
        return {r["qid"]: {"names": [r["name"]], "country": r["country"] or None, "tm": r["tm"] or None} for r in csv.DictReader(f)}


@lru_cache(maxsize=1)
def spells() -> dict[str, list[dict]]:
    """data/history/club_spells.csv: the item sources write (or their matches lead to) -> the club that was playing in those seasons."""
    out: dict[str, list[dict]] = {}
    with SPELLS.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["item"], []).append({**r, "y0": int(r["y0"] or 0), "y1": int(r["y1"] or 9999)})
    return out


def spell(qid: str, y: int, comp: str = "", name: str = "") -> str:
    """The club behind an item in a season: «Málaga CF» in 1950 is CD Málaga."""
    seen = {qid}
    while r := next((r for r in spells().get(qid, ()) if r["y0"] <= y <= r["y1"] and r["comp"] in ("", comp) and re.search(r["name"], name or "")), None):
        qid = r["club"]
        if qid in seen:
            break
        seen.add(qid)
    return qid


def known(qid: str | None) -> dict:
    """Country and Transfermarkt id of an item, {} when it is not a club of ours."""
    return load().get(qid or "") or more().get(qid or "") or {}


@lru_cache(maxsize=1)
def index() -> dict[str, dict[tuple[str, str], list[str]]]:
    """full / core -> {(country, name) -> items}."""
    out: dict[str, dict[tuple[str, str], list[str]]] = {"full": {}, "core": {}}
    for q, c in load().items():
        for kind, f in (("full", norm), ("core", core)):
            for n in {f(x) for x in c["names"]} - {""}:
                out[kind].setdefault((c["country"], n), []).append(q)
    return out


def resolve(name: str, country: str | None, y: int | None = None, source: str = "*") -> tuple[str | None, str]:
    """(item, evidence) of a club name; (None, why) when it is unknown or could be more than one."""
    for src in (source, "*"):
        q = table().get((src, country or "", norm(name)))
        if q:
            return (q if q != "-" else None), "table"
    seen: set[str] = set()
    countries = [country] if country else sorted(set(COUNTRIES.values()))
    for kind, f in (("full", norm), ("core", core)):
        found = {q for c in countries for q in index()[kind].get((c, f(name)), [])}
        alive = {q for q in found if y is None or ((load()[q].get("from") or 0) <= y + 1 and (load()[q].get("to") or 9999) >= y)}
        if len(alive) == 1:
            return next(iter(alive)), f"wikidata:{kind}"
        # one of them with an id the others lack is the club; the others are namesakes nobody wrote about
        strong = {q for q in alive if load()[q].get("tm")}
        if len(strong) == 1 and kind == "full":
            return next(iter(strong)), "wikidata:full+tm"
        seen |= alive
    return None, f"ambiguous:{len(seen)}" if seen else "unknown"


def second(article: str | None, name: str) -> bool:
    """«FC St. Pauli II», «Bayern München Amat.» linked to the article of the club: the name is the second team's, the article is not."""
    return bool(re.search(r"\S\s+(?:II|III|Amateure|Amat\.|Am\.)$", name or "") and not re.search(r"\bIII?\b|Amateur", article or "II"))


def linked(article_item: str | None, name: str, country: str | None, y: int | None, source: str) -> str | None:
    """The item of a club that a source links to an article: the table first (a link may lead to the successor club), then the item when it is
    a club (a link to a season or to a city is not), then the name."""
    for src in (source, "*"):
        if q := table().get((src, country or "", norm(name))):
            return None if q == "-" else q
    if article_item and (article_item in load() or article_item in same() or article_item in more()):
        return article_item
    return resolve(name, country, y, source)[0]


def ask(q: str) -> list[dict]:
    """Rows of a query to the Wikidata query service, waiting when it asks to."""
    import time
    import urllib.parse
    import urllib.request

    from .net import UA

    req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": q, "format": "json"}).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for wait in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(req, timeout=100) as r:
                return [{k: v["value"] for k, v in b.items()} for b in json.load(r)["results"]["bindings"]]
        except Exception:
            if wait is None:
                raise
            time.sleep(wait)
    return []


def qid(uri: str) -> str:
    return uri.rsplit("/", 1)[1]


def fetch() -> int:
    """Rebuild clubs.json from the Wikidata query service, one country at a time, with a pause between requests."""
    from concurrent.futures import ThreadPoolExecutor

    classes = " ".join("wd:" + t for t in CLASSES)
    items: dict[str, str] = {}
    done = CACHE / "clubs"                             # one file per answer: an interrupted run resumes where it stopped
    done.mkdir(parents=True, exist_ok=True)

    def kept(name: str, make):
        f = done / f"{name}.json"
        if not f.exists():
            f.write_text(json.dumps(make()), encoding="utf-8")
        return json.loads(f.read_text(encoding="utf-8"))

    for cq, country in COUNTRIES.items():
        found = kept(cq, lambda cq=cq: sorted({qid(r["c"]) for r in ask(f"select distinct ?c where {{ values ?t {{ {classes} }} ?c wdt:P17 wd:{cq}; wdt:P31 ?t. {{ ?c wdt:P7223 [] }} union {{ ?c wdt:P641 wd:Q2736 }} }}")}))
        for q in found:
            items.setdefault(q, country)
        print(country, len(found), flush=True)
    blocks = [sorted(items)[i:i + 400] for i in range(0, len(items), 400)]
    langs = ", ".join(f"'{x}'" for x in LANGS)

    def block(qs: list[str]) -> dict[str, dict]:
        v = "values ?c { " + " ".join("wd:" + q for q in qs) + " }"
        got = {q: {"country": items[q], "names": set(), "tm": set(), "types": set(), "from": None, "to": None, "links": 0} for q in qs}
        for r in ask(f"select ?c ?p ?x where {{ {v} {{ ?c wdt:P7223 ?x bind('tm' as ?p) }} union {{ ?c wdt:P31 ?x bind('types' as ?p) }} union {{ ?c wdt:P2094 ?x bind('types' as ?p) }} }}"):
            got[qid(r["c"])][r["p"]].add(r["x"].rsplit("/", 1)[-1])
        for r in ask(f"select ?c (min(year(?f)) as ?a) (max(year(?e)) as ?b) (max(?n) as ?l) where {{ {v} ?c wikibase:sitelinks ?n. optional {{ ?c wdt:P571 ?f }} optional {{ ?c wdt:P576 ?e }} }} group by ?c"):
            got[qid(r["c"])].update({k: int(r[x]) for k, x in (("from", "a"), ("to", "b"), ("links", "l")) if x in r})
        for r in ask(f"select distinct ?c ?l where {{ {v} ?c rdfs:label|skos:altLabel ?l. filter(lang(?l) in ({langs})) }}"):
            got[qid(r["c"])]["names"].add(r["l"])
        return {q: {k: sorted(v) if isinstance(v, set) else v for k, v in c.items()} for q, c in got.items()}

    out: dict[str, dict] = {}
    with ThreadPoolExecutor(3) as ex:                    # the service allows five requests at a time
        for got in ex.map(lambda b: kept(f"{b[0]}-{b[-1]}-{len(b)}", lambda: block(b)), blocks):
            for q, c in got.items():
                if c["links"] and not set(c.pop("types")) & set(EXCLUDED):
                    c["tm"] = min(c["tm"]) if len(c["tm"]) == 1 else None
                    out[q] = c
    for c in out.values():
        c["names"] = sorted(c["names"])
    FILE.parent.mkdir(parents=True, exist_ok=True)
    rows = ",\n".join(f"{json.dumps(q)}: {json.dumps({k: v for k, v in c.items() if v is not None}, ensure_ascii=False)}" for q, c in sorted(out.items(), key=lambda x: int(x[0][1:])) if c["names"])
    FILE.write_text("{\n" + rows + "\n}\n", encoding="utf-8")
    return len(out)
