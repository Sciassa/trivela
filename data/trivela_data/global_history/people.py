"""Who a scorer written only by name is: club, season and name together, never the name alone.

`data/cache/global_history/squads.json` holds, for every club of the warehouse with a Wikidata item, the men Wikidata says played for it
(P54, sex male), with their years and every name and alias. A name in a source becomes that person when

- the name as written (accents and case apart) is a name or an alias of exactly **one** of the men of that club whose years
  there include the season, one season of tolerance on each side, and
- no other man of that club in those years shares it.

A spell without years counts too, when the man was between 15 and 45 years old in those seasons (`born`) and nobody else of that name, with or
without years, was ever at that club.

Two more spellings are accepted, only when one man alone of that club in those years fits: the whole Portuguese or Arabic name that contains the
known one («Roberto Firmino Barbosa de Oliveira»), and an English first name in its short form with the same family name («Matthew» is «Matt»).

The squads are a download and are not in the repository; what was decided with them is (`data/history/squad_names.csv`, written by `record`
at the end of a build that has them). Without the squads the reader takes the decisions from there, so the build is the same everywhere.

The evidence is written in `person_link` (`corroborated: name + club + season`). A name with two candidates stays apart
(`ambiguous`), and one without candidates keeps the identity of its source: it is counted as «without a verified identity»
by the coverage, and it is never joined to a homonym.
"""

from __future__ import annotations

import csv
import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from .clubs import norm
from .net import UA
from .store import CACHE, NOT_MEN, OUT

FILE = CACHE / "squads.json"
DECIDED = OUT / "squad_names.csv"
LONG = OUT / "born.csv"
SHORT = [set(x.split()) for x in (
    "matthew matt", "joseph joe joey", "william bill billy will willie", "robert bob bobby rob robbie", "richard dick dickie rich richie ricky rick", "james jim jimmy jimmie jamie", "john jack johnny jackie",
    "thomas tom tommy", "charles charlie charley", "edward ted teddy ed eddie ned", "albert bert bertie", "herbert bert bertie herbie", "alfred alf alfie fred", "frederick fred freddie freddy", "george georgie",
    "henry harry", "harold harry", "francis frank frankie", "michael mike mick mickey micky", "anthony tony", "antony tony", "stephen steve", "steven steve", "david dave davie", "daniel dan danny",
    "kenneth ken kenny", "ronald ron ronnie", "raymond ray", "leonard len lennie", "leslie les", "stanley stan", "sidney sid", "sydney syd sid", "samuel sam sammy", "benjamin ben benny", "andrew andy", "alexander alex alec sandy",
    "peter pete", "philip phil", "phillip phil", "patrick pat paddy", "terence terry", "gerald gerry", "gerard gerry", "geoffrey geoff", "jeffrey jeff", "gregory greg", "christopher chris", "nicholas nick nicky", "jonathan jon jonny",
    "donald don donny", "douglas doug dougie", "walter wally walt", "wilfred wilf", "arthur archie", "archibald archie", "ernest ernie", "percival percy", "reginald reg reggie", "cyril cy", "victor vic", "vincent vince", "norman norm",
    "laurence laurie larry", "lawrence laurie larry", "trevor trev", "derek del", "colin col", "graham gray", "bernard bernie", "clifford cliff", "malcolm mal", "allan alan allen", "allen alan", "timothy tim", "edwin eddie", "hugh hughie",
    "nathaniel nathan nat", "zachary zach zak", "joshua josh", "samir sam", "bradley brad", "gary garry", "stuart stewart", "neil neal", "kevin kev", "duncan dunc", "martin marty", "raymond ray", "roderick rod", "rodney rod", "dennis denis")]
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


def fetch_born(log=print, file=None) -> None:
    """The year of birth of the men with a spell without years: the only thing that says whether the season can be theirs."""
    file = file or FILE
    d = load(file)
    born = d.setdefault("born", {})
    todo = sorted({p for xs in d["spells"].values() for p, a, b, *_ in xs if not a and not b} - set(born))
    parts = [todo[i:i + 500] for i in range(0, len(todo), 500)]
    with ThreadPoolExecutor(2) as ex:
        for part, got in zip(parts, ex.map(lambda q: ask("select ?p (year(?d) as ?y) where { values ?p { " + " ".join("wd:" + x for x in q) + " } ?p wdt:P569 ?d }"), parts), strict=True):
            years: dict[str, set[int]] = defaultdict(set)
            for x in got:
                if x.get("y", "").isdigit():
                    years[x["p"]].add(int(x["y"]))
            born |= {p: min(years[p]) if p in years and max(years[p]) - min(years[p]) < 3 else None for p in part}
    file.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    log(f"years of birth: {sum(v is not None for v in born.values())} of {len(born)}")


def fetch_long(con, log=print, span: int = 20) -> None:
    """Years of birth (Wikidata, CC0) of the men whose goals cover more than `span` years: a link of an article to a namesake shows up here."""
    known = {r["qid"]: r["born"] for r in long_careers()}
    qids = [q for (q,) in con.execute("""select p.qid from claim.goal g join claim.match m using (source_id, key) join person p using (person_id) where p.qid is not null
        group by p.person_id, p.qid having max(cast(m.season[1:4] as integer)) - min(cast(m.season[1:4] as integer)) > ? order by 1""", [span]).fetchall()]
    todo = [q for q in qids if q not in known]
    for i in range(0, len(todo), 500):
        got: dict[str, set[str]] = defaultdict(set)
        for x in ask("select ?p (year(?d) as ?y) where { values ?p { " + " ".join("wd:" + q for q in todo[i:i + 500]) + " } ?p wdt:P569 ?d }"):
            got[x["p"]].add(x.get("y", ""))
        known |= {q: next(iter(ys)) for q, ys in got.items() if len(ys) == 1 and next(iter(ys)).isdigit()}
    with LONG.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("qid", "born"))
        w.writerows(sorted(known.items()))
    log(f"long careers: {len(qids)}, with a year of birth {len(known)}")


def long_careers() -> list[dict]:
    if not LONG.exists():
        return []
    with LONG.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def variants(name: str) -> set[str]:
    """The name itself and, for three words or more, first + last word («Bruno Miguel Borges Fernandes» is not «Bruno Fernandes»: kept
    apart in `find`, which accepts the short form only when nobody else of the club has it)."""
    w = norm(name).split()
    return {" ".join(w)} | ({f"{w[0]} {w[-1]}"} if len(w) > 2 else set())


def inside(short: list[str], long: list[str]) -> bool:
    """Every word of `short` is in `long`, in the same order."""
    it = iter(long)
    return all(x in it for x in short)


def two_men(short: list[str], long: list[str], idx: dict) -> bool:
    """«Colin Walsh Ian Bowyer»: what is left of the name is another man of the club, so the source has stuck two scorers together."""
    rest = " ".join(long[len(short):]) if long[:len(short)] == short else ""
    return " " in rest and rest in idx


def same_first(a: str, b: str) -> bool:
    return a != b and any(a in x and b in x for x in SHORT)


ASKED: dict[tuple, tuple[str, str]] = {}


def record() -> int:
    """Write what was decided with the squads; without them the file stays as it is."""
    if FILE.exists() and ASKED:
        with DECIDED.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(("club", "name", "from", "to", "qid", "how"))
            w.writerows((*k, *v) for k, v in sorted(ASKED.items()))
    return len(ASKED)


class Squads:
    shared, decided, born = False, {}, {}

    def __init__(self, file=None):
        d = load(file)
        self.shared = file is None
        self.decided = {}
        if self.shared and not FILE.exists() and DECIDED.exists():
            with DECIDED.open(encoding="utf-8") as f:
                self.decided = {(r["club"], r["name"], int(r["from"]), int(r["to"])): (r["qid"], r["how"]) for r in csv.DictReader(f)}
        self.names, self.born = d["names"], d.get("born", {})
        self.of: dict[str, dict[str, list]] = {}
        for c, xs in d["spells"].items():
            idx: dict[str, list] = defaultdict(list)
            for p, a, b, *_ in xs:
                for n in {norm(x) for x in self.names.get(p, [])} - {""}:
                    idx[n].append((p, a, b))
            self.of[c] = idx

    def find(self, club: str | None, name: str, years: tuple[int, int]) -> tuple[str | None, str]:
        """(item, evidence) of `name` at a club in the seasons years[0]…years[1] (first calendar years)."""
        key = (club or "", norm(name), *years)
        if self.decided:
            return self.decided.get(key, (None, "unknown"))
        q, how = self.look(club, name, years)
        if q and self.shared:
            ASKED[key] = (q, how)
        return q, how

    def look(self, club: str | None, name: str, years: tuple[int, int]) -> tuple[str | None, str]:
        idx = self.of.get(club or "")
        if not idx:
            return None, "no squad"

        def there(forms) -> set[str]:
            return {p for v in forms for p, a, b in idx.get(v, []) if (a is None or a <= years[1] + 1) and (b is None or b >= years[0]) and (a or b)}

        def ever(forms) -> set[str]:
            hits = {p for v in forms for p, *_ in idx.get(v, [])}
            y = self.born.get(next(iter(hits))) if len(hits) == 1 else None
            return hits if y and y + 15 <= years[0] and years[1] <= y + 45 else set()

        w = norm(name).split()
        steps = [("name + club + season", lambda: [" ".join(w)]), ("first and last name + club + season", lambda: [v for v in variants(name) if v != norm(name)])]
        if len(w) > 2:
            steps.append(("longer name + club + season", lambda: [n for n in idx if " " in n and n.split()[0] == w[0] and inside(n.split(), w) and not two_men(n.split(), w, idx)]))
        if len(w) > 1:
            steps.append(("short first name + club + season", lambda: [n for n in idx if (x := n.split())[1:] == w[1:] and same_first(x[0], w[0])]))
        for how, forms in steps:
            hits = there(forms())
            if not hits and (hits := ever(forms())):
                how = how.replace("season", "age")
            if len(hits) == 1:
                return hits.pop(), how
            if hits:
                return None, f"ambiguous: {len(hits)}"
        return None, "unknown"

    def short(self, club: str | None, name: str, year: int) -> tuple[str | None, str]:
        """«J. Janot», «Revelli H», «Curkovic»: a surname, with or without initials, of a man who was at the club that season. Only when no
        other man of the club could be the one written, those whose years are not known included."""
        q, how = self.find(club, name, (year, year))
        if q or how.startswith("ambiguous"):
            return q, how
        words = re.findall(r"[^\W\d_](?:[^\W\d_]|['’])*\.?", name)
        first = [w.rstrip(".") for w in words if w.endswith(".") or len(w) == 1]
        last = norm(" ".join(w for w in words if not (w.endswith(".") or len(w) == 1))).split()
        if not last or len(" ".join(last)) < 3 or len(first) > 2:
            return None, "unknown"
        key = (club or "", f"~{' '.join(norm(x) for x in first)}~{' '.join(last)}", year, year)      # what was read: «P-E Aubameyang» has initials, «PE Aubameyang» has not
        if self.decided:
            return self.decided.get(key, (None, "unknown"))
        men, unsure = set(), set()
        for n, xs in self.of.get(club or "", {}).items():
            w = n.split()
            if len(w) <= len(last) and first or w[-len(last):] != last or (first and w[0][:1] != norm(first[0])[:1]):
                continue
            for p, a, b in xs:
                if not a and not b:
                    unsure.add(p)
                elif (a is None or a <= year + 1) and (b is None or b >= year):
                    men.add(p)
        if len(men) != 1 or unsure - men:
            return None, "unknown" if not men else "ambiguous"
        q, how = next(iter(men)), "surname + initial + club + season" if first else "surname + club + season"
        if self.shared:
            ASKED[key] = (q, how)
        return q, how
