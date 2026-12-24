"""Who should be in the warehouse: every club that played in the top division of the five countries, season by season.

The list never comes from the matches we hold: a club that is wholly missing must show. Each participation is read from the article of the
season (its table or its list of clubs), and the all-time tables of other editions are a second reading, club by club:

- both tell it: `confirmed`;  only one: `single`, kept and shown, never dropped;
- a club is the Wikidata item of the article that is linked. A name that links no article is a club of its own, with no item.

Levels: `top` is the national top division; `regional` is the highest level Germany had before the Bundesliga (Gauligen, Oberligen), when only the
final rounds were national. The totals of the all-time tables (matches, wins, goals) are references for checks (`references`), never data.

`python -m trivela_data.global_history census-pin` (network) and `census` (offline).
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from functools import cache, lru_cache
from urllib.parse import unquote

from . import clubs, comps
from .readers import club_articles as club
from .readers import italy_before, league_grids
from .store import OUT
from .wiki import Items, Pages

COUNTRY = {"ITA": "Italy", "ENG": "United Kingdom", "ESP": "Spain", "GER": "Germany", "FRA": "France"}
SYSTEM = {"ITA": "Italia", "ENG": "Inghilterra", "ESP": "Spagna", "GER": "Germania", "FRA": "Francia"}
GRIDS = ("ITA.A", "ESP.L", "GER.BL", "FRA.D1", "FRA.L1", "ENG.D1", "ENG.PL")
REGIONAL = "GER.REG"                                                 # Gauligen 1933–45 and Oberligen 1945–63, and the championships of the regions before them
FACTS = OUT / "census_clubs.json"                                    # Wikidata (CC0): years, city, relations of the clubs of the census
# the articles of the season without a grid: the division has an article of its own
EXTRA = {("ENG.D1", y): t for y, t in ((1960, "1960–61 Football League First Division"), (1966, "1966–67 Football League First Division"), (1968, "1968–69 Football League First Division"),
                                       (1975, "1975–76 Football League First Division"), (1976, "1976–77 Football League First Division"), (1989, "1989–90 Football League First Division"),
                                       (1990, "1990–91 Football League First Division"), (1991, "1991–92 Football League First Division"))}
WAR = "Divisione Nazionale 1945-1946"                                 # the only championship in groups after 1929
ALLTIME = (("de", "Ewige Tabelle der Serie A", ("ITA.A",)), ("de", "Ewige Tabelle der Primera División", ("ESP.L",)), ("de", "Ewige Tabelle der Ligue 1", ("FRA.D1", "FRA.L1")),
           ("de", "Ewige Tabelle der Premier League", ("ENG.PL",)), ("de", "Liste der Vereine der Fußball-Bundesliga", ("GER.BL",)))
# all-time tables that give the record of a club and the number of its seasons, not which ones
COUNTS = (("it", "Classifica perpetua della Serie A dal 1929", ("ITA.A",)), ("it", "Classifica perpetua del campionato italiano di calcio dal 1898 al 1929", ("ITA.CH",)),
          ("it", "Classifica perpetua della prima divisione inglese di calcio", ("ENG.D1", "ENG.PL")), ("en", "List of La Liga clubs", ("ESP.L",)),
          ("en", "All-time Bundesliga table", ("GER.BL",)), ("en", "List of Ligue 1 clubs", ("FRA.D1", "FRA.L1")))
FILE_LINK = re.compile(r"\[\[(?:Datei|File|Image|Bild|Fichier|Archivo|Immagine)\s*:(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]", re.IGNORECASE)
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")
TEMPLATE = re.compile(r"\{\{\s*(Calcio [^{}|]+?)\s*(?:\|[^{}]*)?\}\}")
ZEILE = re.compile(r"\{\{\s*Fußballtabelle/Zeile\s*((?:[^{}]|\{\{[^{}]*\}\})*)\}\}([^\n]*)")
NOT_THE_LEAGUE = re.compile(r"Aufstieg|Relegation|Qualifikation|Entscheidung|Abstieg|Ausscheidung|Gruppenspiele|Endrunde", re.IGNORECASE)


@cache
def _items(lang: str) -> Items:
    return Items(lang)


@cache
def _pages(lang: str) -> Pages:
    return Pages(f"census_{lang}", lang)


# ---- reading ----

def spans(text: str, last: int = comps.CURRENT) -> list[int]:
    """First years of the seasons in «1928–1930, 1934–2000, 1981/82, seit 2002»: a dash joins calendar years, a slash is one season."""
    out: set[int] = set()
    t = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<[^>]*>|'{2,}|\{\{[^{}]*\}\}", "", text, flags=re.DOTALL)
    for since, a, slash, dash, b in re.findall(r"(seit\s+)?(\d{4})\s*(?:(/)\s*\d{2,4}|([–—-])\s*(\d{4})?)?", t):
        out |= {int(a)} if slash or not (dash or since) else set(range(int(a), int(b) if b else last + 1))
    return sorted(out)


def cells(row: str) -> list[str]:
    """The cells of a row without their attributes; links and templates keep their own bars."""
    hold: list[str] = []
    s = re.sub(r"\[\[[^\[\]]*\]\]|\{\{[^{}]*\}\}", lambda m: hold.append(m[0]) or f"\x00{len(hold) - 1}\x01", FILE_LINK.sub("", row))
    parts = re.split(r"\|\||!!|\n\s*[|!](?![}+])", "\n" + s.strip())[1:]
    parts = [re.sub(r"^\s*(?:[\w-]+\s*=\s*(?:\"[^\"]*\"|[^\s|]+)\s*)+\|", "", c) for c in parts]
    return [re.sub("\x00(\\d+)\x01", lambda m: hold[int(m[1])], c).strip() for c in parts]


def rows(text: str) -> list[list[str]]:
    out = []
    for table in re.findall(r"^\{\|.*?^\|\}", text, re.MULTILINE | re.DOTALL):
        out += [cells(r.split("\n", 1)[1] if "\n" in r else "") for r in re.split(r"^\|-", table, flags=re.MULTILINE)[1:]]
    return [r for r in out if r]


def _number(c: str) -> int | None:
    c = re.sub(r"\{\{Zahlenformat:\s*|<ref[^>]*/>|<ref.*?</ref>|\}\}|'|[.,](?=\d{3})|\s|\+|&nbsp;", "", c)
    return int(c) if re.fullmatch(r"\d+", c) else None


def alltime(text: str) -> list[dict]:
    """One line for each club of an all-time table: article (or template), name, its seasons when told, the numbers of its record."""
    out: list[dict] = []

    def keep(art: str, name: str, years: list[int], nums: list[int]) -> None:
        old = next((r for r in out if (r["article"], r["name"]) == (art, name)), None)
        if old:                                                      # two lines with one name: two spells of the club
            old["years"] = sorted({*old["years"], *years})
        else:
            out.append({"article": art, "name": name, "years": years, "nums": nums})

    for m in ZEILE.finditer(text):
        f = {k.strip(): v.strip() for k, _, v in (x.partition("=") for x in re.split(r"\|(?![^\[]*\]\])", m[1])) if _}
        if a := LINK.search(f.get("Verein", "")):
            n = [_number(f.get(k, "0")) or 0 for k in ("J", "S", "U", "N", "ET", "GT")]
            keep(a[1].strip(), a[2] or a[1], spans(m[2].rsplit("||", 1)[-1]), [n[0], sum(n[1:4]), *n[1:]])
    for r in rows(text):
        k = next((i for i, c in enumerate(r[:4]) if TEMPLATE.search(c) or ((x := LINK.search(c)) and ":" not in x[1])), None)
        if k is None:
            continue
        t, a = TEMPLATE.search(r[k]), LINK.search(r[k])
        art, name = (f"Template:{t[1]}", t[1][7:]) if t else (a[1].strip(), (a[2] or a[1]).strip())
        years = next((spans(c) for c in ([r[k + 2]] if len(r) > k + 2 and len(r) < 9 else reversed(r[k + 1:])) if re.search(r"\d{4}\s*(?:/\d\d|[–—-])|seit \d{4}", c)), [])
        nums = [n for c in r[k + 1:] if (n := _number(c)) is not None]
        if years or len(nums) > 5:
            keep(art, name, years, nums)
            if g := re.fullmatch(r"\|\s*(\d+)", r[k + 1]):          # a cell on a line of its own keeps its bar: the seasons played
                out[-1]["seasons"] = int(g[1])
    return out


def reading(lang: str, title: str) -> list[dict]:
    """An all-time table with its seasons: only the sections of the top division, and no season after the last one the table knows."""
    text = Pages(f"census_{lang}", lang).text(title)
    if title.startswith("Liste"):
        text = "\n".join(x for t in ("Aktuelle Vereine der Bundesliga", r"Aktuelle Vereine der 2\. Bundesliga", "Ehemalige Mitglieder der Bundesliga") for x in hs_sections(text, t))
    known = max(int(a or b) for a, b in re.findall(r"(\d{4})\s*[–—-]\s*(?=\n|$|<)|seit (\d{4})", text, re.MULTILINE))
    return [{**r, "years": [y for y in r["years"] if y <= known]} for r in alltime(text)]


def grid_clubs(comp: str, y: int, p: Pages, q: Pages) -> tuple[str, list[tuple[str | None, str]]]:
    """(article read, [(article of the club, name)]) for a season of a single table."""
    size = comps.SIZE[comp][y] if (comp, y) != ("FRA.D1", 1932) else 10
    for pages, t in ((q, EXTRA.get((comp, y))), (p, league_grids.titles(comp, y)[0])):
        if not t or t not in pages.refs:
            continue
        text = pages.text(t)
        names, _ = league_grids.grid(league_grids.first_division(text) if comp == "ENG.D1" and pages is p else text, size)
        if (comp, y) == ("FRA.D1", 1932):
            names.update(league_grids.grid(text, 10, 1)[0])
        if len(names) != comps.SIZE[comp][y]:
            names = standings(text, size) or listed(text, size)
        if len(names) == comps.SIZE[comp][y]:
            return t, list(names.values())
    return "", []


def standings(text: str, size: int) -> dict[str, tuple[str | None, str]]:
    """The clubs of the first table of a division (Module:Sports table), for a season whose results have no grid."""
    for m in re.finditer(r"#invoke:\s*sports table", text, re.IGNORECASE):
        part = text[m.start():m.start() + 40000]
        names = {k: v for k, v in re.findall(r"\|\s*name_(\w+)\s*=\s*([^\n]*?)(?=\s*(?:\n|\|\s*(?:win|name|match|hth|note)_))", part.split("}}\n\n")[0])}
        got = {k: (a[1].strip(), a[2] or a[1]) for k, v in names.items() if (a := LINK.search(v))}
        if len(got) == size:
            return got
    return {}


def listed(text: str, size: int) -> dict[str, tuple[str | None, str]]:
    """The table of the clubs and their grounds, for a season that has no standings yet: one line for each club, no club twice."""
    for h in hs_sections(text, r"Teams|Stadi|Clubs"):
        for table in re.findall(r"^\{\|.*?^\|\}", h, re.MULTILINE | re.DOTALL):
            got = [a for r in rows(table) if (a := LINK.search(r[0]))]
            if len(got) == size == len({a[1] for a in got}):
                return {str(i): (a[1].strip(), a[2] or a[1]) for i, a in enumerate(got)}
    return {}


def italian(text: str) -> list[tuple[str, str, str, bool]]:
    """(template, group, city, is in a table) of the clubs listed or classified in a championship before the single table; play-offs to get in are not it."""
    hs, out = club.headings(text), {}
    for m in re.finditer(r"^\{\|.*?^\|\}", text, re.MULTILINE | re.DOTALL):
        path = club.path_at(hs, m.start())
        if any(italy_before.OUT_OF_TITLE.search(h) or italy_before.BEFORE.search(h) for h in path) or not re.search(r"partecipant|classific|squadre", " ".join(path[-3:]), re.IGNORECASE):
            continue
        for r in re.split(r"^\|-", m[0], flags=re.MULTILINE)[1:]:
            t = TEMPLATE.search(r)
            if t:
                city = next((x[1] for x in LINK.finditer(r[t.end():]) if not re.search(r"\d{4}|campo|stadio|velodromo|arena|campi", x[1], re.IGNORECASE)), "")
                group = " > ".join(h for h in path if not re.search(r"partecipant|classific|squadre|stagione|statistic", h, re.IGNORECASE))
                old = out.get(t[1], (group, "", False))
                out[t[1]] = (old[0], old[1] or city, old[2] or bool(re.search("classific", path[-1], re.IGNORECASE)))
    return [(k, *v) for k, v in out.items()]


def german_finals(text: str) -> list[tuple[str, str]]:
    """The clubs that reached the final rounds of the German championship: the section of the participants and the tables of the groups."""
    hs, out = club.headings(text), {}
    for m in re.finditer(r"^[*#].*$", text, re.MULTILINE):
        if any(re.search(r"Teilnehmer|Qualifizierte|Teilnehmende", h) for h in club.path_at(hs, m.start())) and (a := LINK.search(FILE_LINK.sub("", m[0]))):
            out.setdefault(a[1].strip(), a[2] or a[1])
    for h in hs_sections(text, r"Teilnehmer|Qualifizierte|Teilnehmende"):
        for r in re.split(r"^\|-", h, flags=re.MULTILINE):
            c = cells(r.split("\n", 1)[1] if "\n" in r else "")
            a = next((x for v in c[:3] for x in LINK.finditer(v) if x[1].strip() != "Kriegsspielgemeinschaft"), None)
            if a and not re.search(r"\d{4}/\d\d|meisterschaft|Gauliga |Oberliga ", a[1], re.IGNORECASE):
                out.setdefault(a[1].strip(), a[2] or a[1])
    for m in ZEILE.finditer(text):
        path = " ".join(club.path_at(hs, m.start()))
        if (a := LINK.search(m[1])) and not re.search(r"Qualifikation|Ausscheidung|Vorrunde der|Gauliga|Oberliga", path):
            out.setdefault(a[1].strip(), a[2] or a[1])
    return list(out.items())


def hs_sections(text: str, title: str) -> list[str]:
    return [m[2] for m in re.finditer(r"^(=+)[^=\n]*(?:" + title + r")[^=\n]*=+\s*$(.*?)(?=^=|\Z)", text, re.MULTILINE | re.DOTALL)]


WAR_TEAM = "Kriegsspielgemeinschaft"                                  # «KSG A/B»: a team of two clubs for a season; the link is to the notion


def in_table(row: str) -> tuple[str, str]:
    """(article, name) of the club of a line of a German table; no article for a team of two clubs."""
    cell = next((v for k, _, v in (x.partition("=") for x in re.split(r"\|(?![^\[]*\]\])", row)) if k.strip() == "Verein"), "")
    a = LINK.search(cell)
    if a and a[1].strip() != WAR_TEAM:
        return a[1].strip(), a[2] or a[1]
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<[^>]*>|\{\{[^{}]*(?:\}\}|$)", "", cell))
    return "", re.sub(r"\s+", " ", re.sub(r"[\[\]']|\([MNPA, ]*\)", "", s)).strip()


@lru_cache(maxsize=1)
def heirs() -> dict[str, set[str]]:
    """article -> the names of different clubs that link it: two lines of one table are two clubs, and the article is that of the club they became
    («1. SSV Ulm» and «Ulmer FV 1894» both link SSV Ulm 1846)."""
    p, out = _pages("de"), defaultdict(set)
    for t in p.refs:
        if re.match(rf"(?:Fußball-Oberliga|{'|'.join(REGIONS)}).* \d{{4}}/\d\d$", t):
            for table in re.split(r"\{\{\s*Fußballtabelle/Kopf", p.text(t))[1:]:
                names = defaultdict(set)
                for z in ZEILE.finditer(table.split("\n|}")[0]):
                    art, name = in_table(z[1])
                    names[art].add(name)
                for art, ns in names.items():
                    if art and len(ns) > 1:
                        out[art] |= ns
    return dict(out)


def german_regional(text: str) -> list[tuple[str, str, str]]:
    """(article, name, region) of the clubs of the tables of a Gauliga or of the Oberligen; promotion and relegation rounds are not the league."""
    hs, out = club.headings(text), {}
    for m in ZEILE.finditer(text):
        path = club.path_at(hs, m.start())
        if any(NOT_THE_LEAGUE.search(h) for h in path):
            continue
        art, name = in_table(m[1])
        if name:
            out.setdefault((art, name), (name, path[0] if path else ""))
    return [(k[0], *v) for k, v in out.items()]


# ---- the network ----

REGIONS = ("Gauliga", "Süddeutsche Fußballmeisterschaft", "Westdeutsche Fußballmeisterschaft", "Norddeutsche Fußballmeisterschaft", "Mitteldeutsche Fußballmeisterschaft", "Südostdeutsche Fußballmeisterschaft",
           "Baltische Fußballmeisterschaft", "Berliner Fußballmeisterschaft")


def regional_titles() -> list[str]:
    from .wiki import api

    out = []
    for r in REGIONS:
        got = api("de", action="query", list="allpages", apprefix=f"{r} ", apfilterredir="nonredirects", aplimit=500)["query"]["allpages"]
        out += [x["title"] for x in got if re.search(r"\d{4}/\d\d$", x["title"])]
    return out


def pin(log=print) -> None:
    """Pin the articles of the census and the items of the clubs they link."""
    missing = Pages("census_it", "it").pin([t for lang, t, _ in COUNTS if lang == "it"] + [WAR], log) + Pages("census_en", "en").pin([t for lang, t, _ in COUNTS if lang == "en"] + list(EXTRA.values()), log)
    missing += Pages("census_de", "de").pin([t for _, t, _ in ALLTIME] + [f"Fußball-Oberliga {y}/{(y + 1) % 100:02d}" for y in range(1945, 1963)] + regional_titles(), log)
    it, before = Pages("census_it", "it"), Pages(italy_before.NAME, "it")
    names = {f"Template:{t}" for p in (it, before) for k in p.refs if (p is it and not k.startswith('Template:')) or italy_before.TOP.match(k) for t in TEMPLATE.findall(p.text(k))}
    missing += it.pin(sorted(names), log)
    links: dict[str, set[str]] = defaultdict(set)
    for r in _raw():
        if r["article"]:
            links[r["lang"]].add(r["article"])
    for lang, title, _ in (*ALLTIME, *COUNTS):
        links[lang] |= {a for r in alltime(Pages(f"census_{lang}", lang).text(title)) if (a := article(lang, r["article"]))}
    for lang, xs in links.items():
        Items(lang).add(sorted(xs), log)
    log(f"missing: {missing}")


# ---- the census ----

@cache
def _template(name: str) -> str | None:
    """The article a template of the Italian Wikipedia links: {{Calcio Piemonte (1910-1915)}} is one club and no other."""
    p = _pages("it")
    if name not in p.refs:
        return None
    m = re.search(r"\|\s*(?:voce|link)\s*=\s*([^\n|{}]+)", p.text(name))
    return m[1].split("#")[0].strip() if m else None


def article(lang: str, name: str) -> str | None:
    return _template(name) if lang == "it" and name.startswith("Template:") else name


def _raw() -> list[dict]:
    """Every participation as its source writes it: {comp, y, stage, level, lang, article, name, group, doc}."""
    out: list[dict] = []
    grids, extra = Pages("league_seasons", "en"), _pages("en")
    for c in GRIDS:
        for y in sorted(comps.SIZE[c]):
            doc, xs = grid_clubs(c, y, grids, extra)
            out += [{"comp": c, "y": y, "level": "top", "lang": "en", "article": a, "name": n, "group": "", "stage": "", "doc": f"en:{doc}"} for a, n in xs]
    before = Pages(italy_before.NAME, "it")
    for t in [*sorted(before.refs), WAR]:
        if t == WAR and WAR in _pages("it").refs:
            before = _pages("it")
        if italy_before.TOP.match(t) and t in before.refs:
            y = italy_before.first_year(t)[1]
            out += [{"comp": "ITA.CH", "y": y, "level": "top", "lang": "it", "article": _template(f"Template:{n}"), "name": n[7:], "group": g, "city": city, "ranked": ranked, "stage": italy_before.PARALLEL.get(t, ""), "doc": f"it:{t}"}
                    for n, g, city, ranked in italian(before.text(t))]
    finals = Pages("finals_de", "de")
    for t in sorted(finals.refs):
        if m := re.match(r"Deutsche Fußballmeisterschaft (\d{4})/\d\d$", t):
            out += [{"comp": "GER.CH", "y": int(m[1]), "level": "top", "lang": "de", "article": a, "name": n, "group": "", "stage": "", "doc": f"de:{t}"} for a, n in german_finals(finals.text(t))]
    de = _pages("de")
    for t in sorted(de.refs):
        if m := re.match(rf"(Fußball-Oberliga|(?:{'|'.join(REGIONS)}).*?) (\d{{4}})/\d\d$", t):
            out += [{"comp": REGIONAL, "y": int(m[2]), "level": "regional", "lang": "de", "article": a or None, "name": n, "group": f"Oberliga {g}" if m[1].startswith("Fuß") else m[1], "stage": "", "doc": f"de:{t}"}
                    for a, n, g in german_regional(de.text(t))]
    return out


def identity(lang: str, art: str | None, name: str, comp: str, y: int, group: str = "") -> str:
    """The item of the club; `name:…` when the source links no article with an item (a club of the census all the same)."""
    if comp == REGIONAL and (art == WAR_TEAM or (name in heirs().get(art or "", ()) and clubs.core(name) != clubs.core(art))):
        return f"name:{comp[:3]}:{clubs.norm(name)}"
    q = _items(lang).get(art) if art else None
    if comp == "ITA.CH":
        q = q or italy_before.item(name, group, y)
    elif comp != REGIONAL and comp != "GER.CH":                     # a link to a season or to a city is not a club: then the name says it
        q = clubs.linked(q, name, COUNTRY[comp[:3]], y or None, "wikipedia_en_grids" if lang == "en" else "census") or q
    if q:
        q = _same().get(q, (q,))[0]
        return clubs.spell(q, y, comp, name) if y else q
    return q or f"name:{comp[:3]}:{clubs.norm(name)}"


@lru_cache(maxsize=1)
def _same() -> dict:
    return clubs.same()


@lru_cache(maxsize=1)
def references() -> dict[str, dict[str, dict]]:
    """country -> club -> the record of an all-time table that names no season: {matches, table}. For checks only."""
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for lang, title, cs in COUNTS:
        for r in alltime(_pages(lang).text(title)):
            n = r["nums"]
            i = next((i for i in range(len(n) - 3) if n[i] > 5 and abs(n[i] - sum(n[i + 1:i + 4])) <= 1), None)
            if i is None and len(n) > 4:                             # wins, draws and losses that do not add up in the table itself: the matches come first, after the seasons
                i = int(10 * n[0] < n[1] < 50 * n[0])
            if i is not None:
                out[cs[0]].setdefault(clubs.spell(identity(lang, article(lang, r["article"]), r["name"], cs[0], 0), 0, cs[0]), {"matches": n[i], "record": n[i + 1:i + 6], "seasons": r.get("seasons", n[0]), "table": f"{lang}:{title}", "name": r["name"]})
    return out


PLAYED = {("FRA.D1", 1932): 18, ("ESP.L", 1986): 44, ("FRA.L1", 2019): 28}      # matches of a club where the season was no plain double round robin


def schedule(comp: str, y: int) -> int:
    return PLAYED.get((comp, y)) or 2 * (comps.SIZE[comp][y] - 1)


@lru_cache(maxsize=1)
def participations() -> list[dict]:
    """One line for each club, competition, season and championship: who tells it (`witness`) and how sure it is (`status`).

    witness: `seasons` a table of another edition names that very season of the club; `matches` the matches of the club in an all-time table
    are exactly those of the seasons the census gives it; empty when only one reading tells it."""
    second: dict[tuple[str, str], set[int]] = defaultdict(set)
    for lang, title, cs in ALLTIME:
        for r in reading(lang, title):
            q = identity(lang, r["article"], r["name"], cs[0], 0)
            for c, y in ((c, y) for c in cs for y in r["years"] if y in comps.SIZE[c]):
                second[c, clubs.spell(q, y, c, r["name"])].add(y)
    out: dict[tuple, dict] = {}
    for r in _raw():
        q = identity(r["lang"], r["article"], r["name"], r["comp"], r["y"], r["group"])
        k = (r["comp"], r["y"], r["stage"], q)
        if k in out:
            continue
        out[k] = {**r, "club": q, "season": comps.label(r["comp"], r["y"]), "witness": "seasons" if r["y"] in second[r["comp"], q] else ""}
    for (c, q), ys in second.items():
        for y in ys:
            if (c, y, "", q) not in out:
                out[c, y, "", q] = {"comp": c, "y": y, "level": "top", "lang": "de", "article": None, "name": q, "group": "", "stage": "", "doc": "alltime", "club": q, "season": comps.label(c, y), "witness": "alltime"}
    _settle(out)
    _by_matches(out)
    _by_seasons(out)
    for r in out.values():
        r["status"] = "disputed" if r["witness"] == "alltime" else "confirmed" if r["witness"] else "single" if r.get("ranked", True) or r["y"] < 1910 else "listed_only"
    return [out[k] for k in sorted(out, key=str)]


PAIRS: list[dict] = []                                               # one place of one season, two items: the club of the time and its heir


def _alive(q: str, y: int) -> bool:
    f = facts().get(q) or {}
    return (f.get("from") or 0) <= y + 1 and (f.get("to") or 9999) >= y


def _settle(out: dict[tuple, dict]) -> None:
    """In a season where each reading has one club the other lacks, the two are one participation: the club that existed then plays it."""
    PAIRS.clear()
    left: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
    for k, r in out.items():
        if r["witness"] != "seasons" and k[0] in {c for _, _, cs in ALLTIME for c in cs}:
            left[k[0], k[1]][r["witness"] == "alltime"].append(k)
    for (c, y), (a, b) in sorted(left.items()):
        rel = [(x, z) for x in a for z in b if related(x[3], z[3])]
        for x, z in rel:
            if sum(p[0] == x for p in rel) == 1 == sum(p[1] == z for p in rel):
                keep = x[3] if _alive(x[3], y) or not _alive(z[3], y) else z[3]
                PAIRS.append({"comp": c, "y": y, "season_item": x[3], "alltime_item": z[3], "kept": keep})
                row = out.pop(x)
                out.pop(z)
                out[c, y, "", keep] = {**row, "club": keep, "witness": "seasons"}


def related(a: str, b: str) -> bool:
    """Two items that Wikidata ties (replaced by, follows, merged into), or whose names say the same club."""
    x, z = facts().get(a) or {}, facts().get(b) or {}
    if b in x.get("rel", {}) or a in z.get("rel", {}):
        return True
    words = [{w for n in f.get("names", []) for w in clubs.core(n).split() if len(w) > 3} for f in (x, z)]
    return bool(words[0] & words[1])


def _by_matches(out: dict[tuple, dict]) -> None:
    """England's only second witness, and one more for the others: the matches of an all-time table must be those of the seasons the census
    gives the club, up to the last concluded season the table knows. What the tables add openly is allowed for: the three matches of the
    1939 season that was stopped, the test matches of 1893–98 (at most four each), and the matches of the season under way."""
    for cs in sorted({c for _, _, c in COUNTS if c[0] != "ITA.CH"}):
        ys: dict[str, list[tuple]] = defaultdict(list)
        for k in out:
            if k[0] in cs and out[k]["witness"] != "alltime":
                ys[k[3]].append(k)
        told = references().get(cs[0], {})

        def fits(q: str, last: int, told=told, ys=ys) -> bool:
            n = told[q]["matches"] - sum(schedule(k[0], k[1]) for k in ys[q] if k[1] <= last)
            now = any(k[1] == last + 1 for k in ys[q])
            old = [k[1] for k in ys[q] if k[0] == "ENG.D1"]
            extra = 3 if 1938 in old or 1946 in old else 0
            return 0 <= n <= (38 if now else 0) + extra + (12 if any(1892 <= y <= 1898 for y in old) else 0) and (now or n in (0, extra) or n - extra <= 12)

        both = [q for q in ys if q in told]
        best = max(range(2005, comps.CURRENT + 1), key=lambda last, both=both, fits=fits: (sum(fits(q, last) for q in both), last))
        for q in both:
            told[q] |= {"expected": sum(schedule(k[0], k[1]) for k in ys[q] if k[1] <= best), "until": best, "fits": fits(q, best)}
            for k in ys[q] if told[q]["fits"] else ():
                if k[1] <= best and not out[k]["witness"]:
                    out[k]["witness"] = "matches"
            mine = next((m for last in range(best, comps.CURRENT + 1) if len(m := [k for k in ys[q] if k[1] <= last]) == told[q]["seasons"]), [])
            if not told[q]["fits"]:                                  # a slip in its matches, or a line newer than the others, but the same number of championships
                for k in mine:
                    out[k]["witness"] = out[k]["witness"] or "count"


def _by_seasons(out: dict[tuple, dict]) -> None:
    """Italy before 1929: the all-time table tells how many championships each club played; the same number is the second witness."""
    told = references().get("ITA.CH", {})
    ys: dict[str, set[int]] = defaultdict(set)
    for k in out:
        if k[0] == "ITA.CH" and k[1] <= 1928:
            ys[k[3]].add(k[1])
    for q, xs in ys.items():
        if q in told:
            told[q] |= {"expected": len(xs), "fits": len(xs) == told[q]["seasons"]}
            if told[q]["fits"]:
                for k, r in out.items():
                    if k[0] == "ITA.CH" and k[3] == q and k[1] <= 1928:
                        r["witness"] = "count"


@lru_cache(maxsize=1)
def facts() -> dict[str, dict]:
    return json.loads(FACTS.read_text(encoding="utf-8")) if FACTS.exists() else {}


def load_csv(name: str) -> list[dict]:
    with (OUT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---- the warehouse ----

SCHEMA = """
create or replace table participation(comp varchar, season varchar, y integer, stage varchar, level varchar, grp varchar, team_id varchar, item varchar, name varchar, city varchar,
    status varchar, witness varchar, doc varchar, joined varchar);
"""


def load(con, reg) -> dict[str, int]:
    """The participations with the team of the warehouse. A club without matches gets its team too, and stays visible with nothing. `joined`:
    item (the item is the team's), name (only the name in that season's matches says which team), new (no team of the warehouse has it),
    matches (the matches of a championship without a list show a club that the article does not list)."""
    from .store import bulk

    con.execute(SCHEMA)
    held = {q: t for t, q in con.execute("select team_id, qid from team where kind = 'club' and qid is not null order by anchor, team_id").fetchall()}
    free = {t for (t,) in con.execute("select team_id from team where kind = 'club' and qid is null").fetchall()}
    names = dict(con.execute("select team_id, name from team").fetchall())
    there: dict[tuple[str, int], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for c, y, t, n in con.execute("""select distinct comp, cast(season[1:4] as integer), unnest([home_id, away_id]), unnest([home_name, away_name]) from claim.match where comp in (select unnest(?))""", [[*GRIDS, "ITA.CH", "GER.CH"]]).fetchall():
        there[c, y][t].add(clubs.norm(n or ""))
    rows = [r for r in participations() if r["status"] != "disputed"]
    by_tm = {str(x["tm"]): t for t, x in reg.teams.items() if x["tm"] and x["kind"] == "club"}
    for q in {r["club"] for r in rows} - set(held):                  # known to the warehouse by its number, under another item
        if t := by_tm.get(str(clubs.same().get(q, (q, None))[1] or reg.tq2tm.get(q) or "")):
            held[q] = t
    clubs_of: dict[tuple[str, int], set[str]] = defaultdict(set)
    for r in rows:
        clubs_of[r["comp"], r["y"]].add(held.get(r["club"], r["club"]))
    ties: dict[tuple[str, int, str], set[str]] = defaultdict(set)     # (competition, year, club of the census) -> teams its matches are under
    for r in rows:
        k, q = (r["comp"], r["y"]), r["club"]
        at = there.get(k, {})
        if held.get(q) not in at:                                    # the matches of the season know the club by another identity
            twins = [x for x, ns in at.items() if clubs.norm(r["name"]) in ns and x not in clubs_of[k]]
            if len(twins) == 1:
                ties[(*k, q)].add(twins[0])
                clubs_of[k].add(twins[0])
    rivals = {(c, y, *p) for c, y, a, b in con.execute("select distinct comp, cast(season[1:4] as integer), home_id, away_id from claim.match where comp in ('GER.CH', 'ITA.CH')").fetchall() for p in ((a, b), (b, a))}
    for k, ts in _meet(rows, held, there, clubs_of, ties, names, rivals).items():
        ties[k] |= set(ts)
    whose: dict[str, set[str]] = defaultdict(set)
    for (_c, _y, q), ts in ties.items():
        for t in ts:
            whose[t].add(q)
    for q in sorted({k[2] for k in ties} - set(held)):               # a team known only by name, always the same club of the census: it is that club
        ts = sorted((t for k, x in ties.items() if k[2] == q for t in x if t in free and whose[t] == {q}))
        if ts:
            t = held[q] = max(sorted(set(ts)), key=ts.count)
            free.discard(t)
            if q[0] == "Q":
                reg.teams[t]["qid"] = q
                con.execute("update team set qid = ? where team_id = ?", [q, t])
    before, out, taken = set(reg.teams), [], defaultdict(set)
    for r in rows:
        k, q = (r["comp"], r["y"]), r["club"]
        how = "name" if (*k, q) in ties else "item"
        if q not in held:
            x = clubs.known(q)
            held[q] = reg.team(name=r["name"], qid=q if q[0] == "Q" else None, tm=x.get("tm"), key=f"census:{q}", country=x.get("country") or COUNTRY[r["comp"][:3]])
        if how == "item" and held[q] not in there.get(k, {}):
            how = "none"
        taken[k] |= {held[q], *ties.get((*k, q), ())}
        out.append({x: r.get(x) for x in ("comp", "season", "y", "stage", "level", "name", "city", "status", "witness", "doc")} | {"grp": r["group"], "team_id": held[q], "item": q if q[0] == "Q" else None, "joined": how})
    moved = 0
    for (c, y, q), ts in sorted(ties.items()):                       # the matches of that season go to the club of the list
        for col in ("home_id", "away_id"):
            moved += con.execute(f"update claim.match set {col} = ? where comp = ? and cast(season[1:4] as integer) = ? and {col} in (select unnest(?)) and {col} <> ?", [held[q], c, y, sorted(ts), held[q]]).fetchall()[0][0]
    for (c, y), at in sorted(there.items()):
        if c in GRIDS and y not in comps.SIZE[c]:                    # the season of 1939 was annulled after three matches
            continue
        for t in sorted(set(at) - taken[c, y]):
            out.append({"comp": c, "season": comps.label(c, y), "y": y, "stage": "", "level": "top", "grp": "", "team_id": t, "item": None, "name": names.get(t), "city": None, "status": "matches_only", "witness": "",
                        "doc": "", "joined": "matches"})
    bulk(con, "team", [reg.teams[t] for t in sorted(set(reg.teams) - before)])
    bulk(con, "participation", out)
    n: dict[str, int] = defaultdict(int)
    for r in out:
        n[r["joined"]] += 1
    return {**n, "claims given to the club of the list": moved}


COMMON = {"fussball", "football", "calcio", "sport", "sports", "sportverein", "verein", "club", "sportfreunde", "spielvereinigung", "sportclub", "union", "unione", "sportiva", "germania", "viktoria", "vittoria", "borussia", "preussen", "wacker",
          "fortuna", "eintracht", "internazionale", "libertas", "vorwarts", "juventus", "audace", "virtus", "racing", "associazione", "polizei", "rasensport", "ginnastica",
          "berlin", "berliner", "milano", "torino", "napoli", "roma"}


def _meet(rows: list[dict], held: dict[str, str], there: dict, clubs_of: dict, ties: dict, names: dict[str, str], rivals: set[tuple]) -> dict[tuple[str, int, str], list[str]]:
    """In a season of a championship by groups, a club of the list and clubs of the matches that no list has: the same club under two identities,
    when the words of its name (their first six letters, numbers included) are more like it than like any other club of the season, one of them
    is not a word that many clubs have, and the two never met. The lists of the German finals are complete, so there the club of the list may
    already have some matches; elsewhere it has none."""
    common = {w[:6] for w in COMMON}
    words = lambda *ns: {w[:6] for n in ns if n for w in clubs.norm(re.sub(r"[(]in .*", "", n)).split() if len(w) > 2 or w.isdigit()}
    res: dict[tuple[str, int, str], list[str]] = defaultdict(list)
    lists: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for r in rows:
        if r["level"] == "top" and r["comp"] not in GRIDS:
            lists[r["comp"], r["y"]].append(r)
    for (c, y), mine in sorted(lists.items()):
        at = there.get((c, y), {})
        idle = {r["club"] for r in mine if held.get(r["club"]) not in at and (c, y, r["club"]) not in ties}
        for t in sorted(set(at) - clubs_of[c, y]):
            w, score = words(names.get(t), *at[t]), []
            for r in mine:
                q, x = r["club"], words(r["name"])
                both, free = {z for z in w & x if len(z) > 3}, q in idle
                if (free or c == "GER.CH") and (both - common or free and both and c == "GER.CH" or w and w == x) and (c, y, t, held.get(q)) not in rivals:
                    score.append((len(w & x) + 2 * (free and c == "GER.CH" and bool(both)), -len(w ^ x), q))
            score.sort(reverse=True)
            if score and (len(score) == 1 or score[0][:2] > score[1][:2]):
                res[c, y, score[0][2]].append(t)
    return dict(res)


@cache
def _season(comp: str, y: int) -> tuple[dict, ...]:
    return tuple(r for r in participations() if r["comp"] == comp and r["y"] == y)


def count() -> dict[str, dict[str, int]]:
    """Clubs and participations by country: those of the top division, and with the regional championships of Germany before the Bundesliga."""
    out = {}
    for c in ("ITA", "ENG", "ESP", "GER", "FRA"):
        rows = [r for r in participations() if r["comp"][:3] == c and r["status"] != "disputed"]
        top = [r for r in rows if r["level"] == "top"]
        out[c] = {"clubs": len({r["club"] for r in top}), "participations": len({(r["club"], r["comp"], r["y"]) for r in top}), "clubs with the regional level": len({r["club"] for r in rows}), "rows with the regional level": len(rows),
                  "clubs without an item": len({r["club"] for r in top if r["club"][0] != "Q"})}
    return out


RELATIONS = {"P1365": "replaces", "P1366": "replaced_by", "P155": "follows", "P156": "followed_by", "P7888": "merged_into", "P807": "separated_from"}


def fetch_facts(items: list[str], log=print) -> None:
    """Years, city, site and relations of the clubs of the census (Wikidata, CC0), and of the clubs they are tied to."""
    have = dict(facts())
    todo = sorted(set(items) - set(have))
    for i in range(0, len(todo), 200):
        part = todo[i:i + 200]
        v = "values ?c { " + " ".join("wd:" + q for q in part) + " }"
        got: dict[str, dict] = {q: {"names": [], "rel": {}} for q in part}
        q1 = f"select ?c (min(year(?f)) as ?a) (max(year(?e)) as ?b) (sample(?s) as ?site) (min(?t) as ?tm) (max(?n) as ?links) where {{ {v} ?c wikibase:sitelinks ?n. optional {{ ?c wdt:P571 ?f }} optional {{ ?c wdt:P576 ?e }} optional {{ ?c wdt:P856 ?s }} optional {{ ?c wdt:P7223 ?t }} }} group by ?c"
        for r in clubs.ask(q1):
            got[clubs.qid(r["c"])] |= {k: (int(r[x]) if x != "site" and x != "tm" else r[x]) for k, x in (("from", "a"), ("to", "b"), ("site", "site"), ("tm", "tm"), ("links", "links")) if r.get(x)}
        for r in clubs.ask(f"select distinct ?c ?p ?x where {{ {v} values ?p {{ {' '.join('wdt:' + p for p in RELATIONS)} }} ?c ?p ?x }}"):
            got[clubs.qid(r["c"])]["rel"][clubs.qid(r["x"])] = RELATIONS[r["p"].rsplit("/", 1)[1]]
        for r in clubs.ask(f"select ?c (sample(?l) as ?city) where {{ {v} ?c wdt:P159 ?x. ?x rdfs:label ?l. filter(lang(?l) = 'it') }} group by ?c"):
            got[clubs.qid(r["c"])]["city"] = r["city"]
        for r in clubs.ask(f"select ?c ?l where {{ {v} ?c rdfs:label ?l. filter(lang(?l) in ('it', 'en', 'de', 'es', 'fr')) }}"):
            got[clubs.qid(r["c"])]["names"].append(r["l"])
        for q, f in got.items():
            f["names"] = sorted(set(f["names"]))
            f["rel"] = dict(sorted(f["rel"].items()))
            have[q] = f
        log(f"facts: {min(i + 200, len(todo))}/{len(todo)}")
        FACTS.write_text("{\n" + ",\n".join(f"{json.dumps(q)}: {json.dumps(f, ensure_ascii=False)}" for q, f in sorted(have.items(), key=lambda x: int(x[0][1:]))) + "\n}\n", encoding="utf-8")
    facts.cache_clear()


SEASON_PAGES = OUT / "census_season_pages.json"                      # club -> wiki -> first year -> title of the article of that season (Wikidata, CC0)


def season_pages() -> dict[str, dict[str, dict[int, str]]]:
    if not SEASON_PAGES.exists():
        return {}
    return {q: {w: {int(y): t for y, t in ys.items()} for w, ys in ws.items()} for q, ws in json.loads(SEASON_PAGES.read_text(encoding="utf-8")).items()}


def fetch_season_pages(items: list[str], log=print) -> None:
    """Which seasons of which clubs have an article, in the five Wikipedias and the Catalan one: a map of what can be read, not yet of what it holds."""
    out: dict[str, dict[str, dict[int, str]]] = {}
    todo = sorted({q for q in items if q[0] == "Q"})
    for i in range(0, len(todo), 100):
        v = "values ?c { " + " ".join("wd:" + q for q in todo[i:i + 100]) + " }"
        got: dict[str, dict[str, dict[int, str]]] = defaultdict(lambda: defaultdict(dict))
        for r in clubs.ask(f"select ?c ?a where {{ {v} ?s wdt:P5138 ?c. ?a schema:about ?s }}"):
            m, y = re.match(r"https://(it|en|de|es|fr|ca)\.wikipedia\.org/wiki/(.*)", r["a"]), re.search(r"(1[89]\d\d|20[012]\d)", r["a"].rsplit("/", 1)[1])
            if m and y:
                at, title = got[clubs.qid(r["c"])][m[1]], unquote(m[2]).replace("_", " ")
                at[int(y[1])] = min(title, at.get(int(y[1]), title))
        out |= {q: {w: dict(sorted(ys.items())) for w, ys in sorted(ws.items())} for q, ws in got.items()}
        log(f"season pages: {min(i + 100, len(todo))}/{len(todo)}, clubs with some {len(out)}")
    SEASON_PAGES.write_text("{\n" + ",\n".join(f"{json.dumps(q)}: {json.dumps(ws, ensure_ascii=False)}" for q, ws in sorted(out.items(), key=lambda x: int(x[0][1:]))) + "\n}\n", encoding="utf-8")
