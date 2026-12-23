"""Who a scorer written only by name is: club, season and name together, never the name alone.

`data/cache/global_history/squads.json` holds, for every club of the warehouse with a Wikidata item, the men Wikidata says played for it
(P54, sex male), with their years and every name and alias. A name in a source becomes that person when

- the name as written (accents and case apart) is a name or an alias of exactly **one** of the men of that club whose years
  there include the season, one season of tolerance on each side, and
- no other man of that club in those years shares it.

The evidence is written in `person_link` (`corroborated: name + club + season`). A name with two candidates stays apart
(`ambiguous`), and one without candidates keeps the identity of its source: it is counted as «without a verified identity»
by the coverage, and it is never joined to a homonym.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from .clubs import norm
from .net import UA
from .store import CACHE, NOT_MEN

FILE = CACHE / "squads.json"
LANGS = "'en','it','es','fr','de','pt'"


def ask(q: str) -> list[dict]:
    req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": q, "format": "json"}).encode(),
                                 headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for wait in (10, 30, 60, None):
        try:
            with urllib.request.urlopen(req, timeout=100) as r:
                return [{k: v["value"].rsplit("/entity/", 1)[-1] for k, v in b.items()} for b in json.load(r)["results"]["bindings"]]
        except Exception:
            if wait is None:
                raise
            time.sleep(wait)
    return []


def verify(qids: list[str], log=print) -> int:
    """Items linked as players that are not a man (a page about a town, a namesake disambiguation, a woman) go to data/history/not_men.json:
    the register ignores them and the player stays a name of his source. Returns how many are known."""
    d = json.loads(NOT_MEN.read_text(encoding="utf-8")) if NOT_MEN.exists() else {"checked": 0, "not_men": []}
    seen_file = CACHE / "men.json"
    men = set(json.loads(seen_file.read_text(encoding="utf-8"))) if seen_file.exists() else set()
    bad = set(d["not_men"])
    todo = sorted(set(qids) - men - bad)
    parts = [todo[i:i + 900] for i in range(0, len(todo), 900)]
    query = lambda p: {r["c"] for r in ask("select ?c where { values ?c { " + " ".join("wd:" + q for q in p) + " } ?c wdt:P31 wd:Q5; wdt:P21 wd:Q6581097 }")}
    with ThreadPoolExecutor(3) as ex:
        for part, ok in zip(parts, ex.map(query, parts), strict=True):
            men |= ok
            bad |= set(part) - ok
    seen_file.parent.mkdir(parents=True, exist_ok=True)
    seen_file.write_text(json.dumps(sorted(men)), encoding="utf-8")
    NOT_MEN.write_text(json.dumps({"checked": len(men) + len(bad), "not_men": sorted(bad)}, indent=0) + "\n", encoding="utf-8")
    log(f"checked {len(todo)}: {len(bad)} are not men")
    return len(bad)


def load(file=None) -> dict:
    file = file or FILE
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"spells": {}, "names": {}}


def fetch(clubs: list[str], log=print, file=None) -> None:
    """Add the squads of clubs not read yet, a few clubs for each request."""
    file = file or FILE
    d = load(file)
    todo = [q for q in dict.fromkeys(clubs) if q not in d["spells"]]
    parts = [todo[i:i + 6] for i in range(0, len(todo), 6)]

    def one(qs: list[str]) -> tuple[list[str], list[dict], list[dict]]:
        v = "values ?c { " + " ".join("wd:" + q for q in qs) + " }"
        body = f"{v} ?p p:P54 ?s. ?s ps:P54 ?c. ?p wdt:P21 wd:Q6581097."
        spells = ask(f"select ?c ?p (year(?a) as ?y0) (year(?b) as ?y1) ?n ?g where {{ {body} optional {{ ?s pq:P580 ?a }} optional {{ ?s pq:P582 ?b }} "
                     f"optional {{ ?s pq:P1350 ?n }} optional {{ ?s pq:P1351 ?g }} }}")
        names = ask(f"select distinct ?p ?l where {{ {body} ?p rdfs:label|skos:altLabel ?l. filter(lang(?l) in ({LANGS})) }}")
        return qs, spells, names

    with ThreadPoolExecutor(2) as ex:
        for n, (qs, spells, names) in enumerate(ex.map(one, parts), 1):
            for q in qs:
                d["spells"][q] = []
            for r in spells:
                num = lambda k, r=r: int(float(r[k])) if r.get(k, "").replace(".", "").isdigit() else None
                d["spells"][r["c"]].append([r["p"], num("y0"), num("y1"), num("n"), num("g")])
            for r in names:
                x = d["names"].setdefault(r["p"], [])
                if r["l"] not in x:
                    x.append(r["l"])
            if n % 10 == 0 or n == len(parts):
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                log(f"squads {n}/{len(parts)}: {len(d['names'])} people")


def variants(name: str) -> set[str]:
    """The name itself and, for three words or more, first + last word («Bruno Miguel Borges Fernandes» is not «Bruno Fernandes»: kept
    apart in `find`, which accepts the short form only when nobody else of the club has it)."""
    w = norm(name).split()
    return {" ".join(w)} | ({f"{w[0]} {w[-1]}"} if len(w) > 2 else set())


class Squads:
    def __init__(self, file=None):
        d = load(file)
        self.names = d["names"]
        self.of: dict[str, dict[str, list]] = {}
        for c, xs in d["spells"].items():
            idx: dict[str, list] = defaultdict(list)
            for p, a, b, *_ in xs:
                for n in {norm(x) for x in self.names.get(p, [])} - {""}:
                    idx[n].append((p, a, b))
            self.of[c] = idx

    def find(self, club: str | None, name: str, years: tuple[int, int]) -> tuple[str | None, str]:
        """(item, evidence) of `name` at a club in the seasons years[0]…years[1] (first calendar years)."""
        idx = self.of.get(club or "")
        if not idx:
            return None, "no squad"
        short = [v for v in variants(name) if v != norm(name)]
        for how, forms in (("name + club + season", [norm(name)]), ("first and last name + club + season", short)):
            hits = {p for v in forms for p, a, b in idx.get(v, []) if (a is None or a <= years[1] + 1) and (b is None or b >= years[0]) and (a or b)}
            if len(hits) == 1:
                return hits.pop(), how
            if hits:
                return None, f"ambiguous: {len(hits)}"
        return None, "unknown"
