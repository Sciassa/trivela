"""Clubs season by season, from their articles in the English, Italian and French Wikipedia: date, sides, score and scorers of each match.

Where the season articles of the leagues give only the grid of results, these are the only open source of the scorers. Three templates:
`{{football box collapsible}}` (en), `{{Incontro di club}}` (it, read by `history/parse.py`) and `{{Feuille de match}}` (fr).

Rules
- Articles are pinned (data/history/wiki_club_seasons_<lang>.json); clubs and players are found by the article they link to.
- **A league match must be in the grid of that season with the same score**: the grid says which division it is, so «Matches» under «League»
  needs no guess. A match that is not there is left out and counted; an article with `REJECT` or more wrong league scores is left out whole
  (unfinished pages keep 0–0 as a placeholder).
- A cup is read from the heading or from the round; friendlies, regional and reserve matches are not read.
- The article of each club tells the same match: one row, the fuller account; when both are full and name different players, the second account
  goes to a source of its own with the same origin, so that the disagreement is kept and is never a second witness.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from ...history import parse as itparse
from ...wp_euro import _templates
from .. import clubs, comps, people
from ..store import OUT as DATA
from ..store import Batch, Register
from ..wiki import Items, Pages
from . import cup_articles as cup
from . import french_lineups, spanish
from .french_lineups import eleven

LANGS = ("en", "it", "fr", "ca", "es")
SOURCES = {"en": "wikipedia_en_clubs", "it": "wikipedia_it_clubs_abroad", "fr": "wikipedia_fr_clubs", "ca": "wikipedia_ca_clubs", "es": "wikipedia_es_clubs"}
REJECT = 3
GRIDS = {"ENG.D1", "ENG.PL", "ENX.2", "ENX.3", "ENX.4", "ESP.L", "FRA.D1", "FRA.L1", "GER.BL", "ITA.A"}
LEAGUE_OF = {"Monaco": "France", "Andorra": "Spain"}      # clubs that play in the league of another country

OUT = re.compile(r"welsh|friendl|pre-?season|preseason|amical|amichevol|préparation|preparation|précampionato|precampionato|tourn[ée]e|\btour\b|testimonial|reserve|réserve|youth|academy|under-|\bU-?\d\d"
                 r"|jeunes|gambardella|women|ladies|fémin|femminil|équipe de france|catalunya|catalu[nñ]a|catalogne|regional|régional|mancomunado|ligapokal|premier league cup|premier league asia|emirates cup|audi cup"
                 r"|amistos|pretemporada|filial|juvenil|femenin|\bgira\b|copa catalu|mancomunad|trofeo|trophy(?! final)|trophée (?!des champions)|copa de la liga|hat-trick|tripl|debut|first goal|appearances", re.IGNORECASE)
CUP: tuple[tuple[str, str], ...] = (
    (r"conference league|ligue (europa )?conférence|liga (europa )?conferencia", "EUR.UECL"), (r"europa league|ligue europa|c3 europa|liga europa", "EUR.UEL"), (r"intertoto", "EUR.IT"),
    (r"(uefa|european) super ?cup|supercoppa (uefa|europea|d'europa)|supercoupe (de l'uefa|d'europe|de l'union)|supercopa de (europa|la uefa)", "EUR.SC"),
    (r"champions league|ligue des champions|european cup(?! winners)|coppa dei campioni|coupe des (clubs )?champions|coupe d'europe des clubs champions|liga de campeones|copa de (europa|campeones)", "EUR.UCL"),
    (r"cup winners|coppa delle coppe|coupe des (vainqueurs de )?coupes|coupe d'europe des vainqueurs|recopa", "EUR.CWC"), (r"fairs cup|coppa delle fiere|villes de foires|copa de ferias|ciudades en feria", "EUR.FC"),
    (r"uefa cup|coppa uefa|coupe (de l')?uefa|coupe de l'union|copa de la uefa", "EUR.UC"), (r"intercontinental", "WOR.IC"), (r"club world (cup|championship)|mondiale? per club|coupe du monde des clubs|mondial des clubs|mundial de clubes", "WOR.CWC"),
    (r"supercopa de españa|supercopa|supercoppa di spagna|supercoupe d'espagne", "ESP.SC"), (r"copa del rey|copa del general[ií]simo|coppa del re\b|coppa del general|coppa di spagna|coupe du roi|coupe d'espagne|copa del presidente|copa de españa|copa de s\. ?m", "ESP.CUP"),
    (r"troph[ée]e des champions|challenge des champions|supercoppa di francia", "FRA.SC"), (r"coupe de la ligue|coppa di lega|coppa della lega", "FRA.LC"), (r"coupe de france|coppa di francia", "FRA.CUP"),
    (r"\bfa cup\b", "ENG.FAC"), (r"league cup|efl cup|milk cup|littlewoods|rumbelows|coca[- ]cola cup|worthington cup|carling cup|capital one cup|carabao cup", "ENG.LC"),
    (r"(charity|community) shield", "ENG.CS"), (r"dfb[- ]?pokal|german cup|coppa di germania|coupe d'allemagne", "GER.CUP"), (r"(dfl|dfb|german|beckenbauer)[- ]super ?cup", "GER.SC"),
    (r"coppa italia|coupe d'italie", "ITA.CUP"), (r"supercoppa italiana", "ITA.SC"),
)
LEAGUE = re.compile(r"liga|ligue 1|ligue 2|division|championnat|primera|segunda|premier league|bundesliga|championship|\bleague\b|campionato|girone d|girone di (andata|ritorno)|serie a"
                    r"|matchs? (aller|retour)|matches (aller|retour)|journée|matchday|jornada|\bround \d|\bj\d", re.IGNORECASE)
TITLE = {"en": re.compile(r"^(\d{4})(?:[–-]\d{2,4})?(?: in)? (.+?) season$"), "fr": re.compile(r"^Saison (\d{4})(?:-\d{2,4})? (?:du |de la |de l'|de l’|des |de |d')(.+)$"),
         "it": re.compile(r"^(.+?) (\d{4})(?:-\d{2,4})?$"), "ca": re.compile(r"^Temporada (\d{4})(?:-\d{2,4})? (?:del |de la |de l'|de )(.+)$"),
         "es": re.compile(r"^(?:Anexo:)?Temporada (\d{4})(?:[-–/]\d{2,4})? (?:del |de la |de los |de )(.+)$")}
# Catalan headings, closest first. A heading that names nothing here («Resultats», «Fase final») leaves the question open: the match counts only
# when another source has it with the same clubs and the same score.
CA: tuple[tuple[str, str | None], ...] = (
    (r"supercopa d'europa", "EUR.SC"), (r"recopa", "EUR.CWC"), (r"lliga europa", "EUR.UEL"), (r"copa de la uefa", "EUR.UC"), (r"copa de (les )?fires", "EUR.FC"),
    (r"lliga de campions|^champions|copa d'europa", "EUR.UCL"), (r"mundial de clubs", "WOR.CWC"), (r"intercontinental", "WOR.IC"), (r"supercopa (d'espanya|espanyola)|^supercopa$", "ESP.SC"),
    (r"^copa( del rei)?$|campionat d'espanya", "ESP.CUP"), (r"catal|mediterr|amistos|gamper|trofeu|torneig|concurs|medalla|exposici|supercopa|copa|reserv|gira\b|pretemporada", None), (r"^(la )?lliga$|resultats a la liga", "league"),
)
CA_MONTHS = {"gener": "January", "febrer": "February", "març": "March", "abril": "April", "maig": "May", "juny": "June", "juliol": "July", "agost": "August", "setembre": "September", "octubre": "October",
             "novembre": "November", "desembre": "December"}


def subject(lang: str, title: str) -> tuple[str, int] | None:
    """(club as the title names it, first year); None for an article of another kind."""
    if re.search(r"women|feme|fémin|femminile|ladies|lyonnes|marseillaises|rugby|basket|reserves|\bB season| B$|\bunder\b|\byouth", title, re.IGNORECASE):
        return None
    m = TITLE[lang].match(title)
    if not m:
        return None
    return (m.group(1), int(m.group(2))) if lang == "it" else (m.group(2), int(m.group(1)))


def classify(heads: list[str], round_: str | None) -> str | None:
    """A cup code, «league» or None, from the closest heading that names a competition, then from the round."""
    texts = [*reversed(heads), round_ or ""]
    if any(OUT.search(t) for t in texts):
        return None
    for t in texts:
        for rx, code in CUP:
            if re.search(rx, t, re.IGNORECASE):
                return code
        if LEAGUE.search(t):
            return "league"
    return "?"


def catalan(text: str) -> str:
    """The boxes of a Catalan article written as the English ones: names of the fields, dates, «gol» with a = own goal and p = penalty."""
    t = re.sub(r"\{\{\s*futbol ?box (?:plegable|collapsible)", "{{football box collapsible", text, flags=re.IGNORECASE)
    t = re.sub(r"\[\[\s*(?:fitxer|imatge|file|image)\s*:[^\[\]]*\]\]\|?", "", t, flags=re.IGNORECASE)
    t = re.sub(r"(\|\s*)gols([12])(\s*=)", r"\1goals\2\3", t)
    t = re.sub(r"\{\{\s*data inici\s*\|", "{{start date|", t, flags=re.IGNORECASE)
    t = re.sub(r"(\|\s*date\s*=\s*\d{1,2})\s+(?:de |d')?([a-zç]+)(?: de(?:l)?)?\s+(\d{4})", lambda m: f"{m[1]} {CA_MONTHS.get(m[2].lower(), m[2])} {m[3]}", t, flags=re.IGNORECASE)
    t = re.sub(r"\(?\s*\[\[\s*autogol[^\]]*(?:\]\]|(?=\)))\s*\)?", " (og) ", t, flags=re.IGNORECASE)

    def gol(m: re.Match) -> str:
        z = [("o.g." if re.fullmatch(r"a|p\.?p\.?|\(og\)", x.strip()) else "pen." if re.fullmatch(r"p|pen\.?", x.strip(), re.IGNORECASE) else x) for x in (m[1] or "").split("|")[1:]]
        return "{{goal" + "".join("|" + x for x in z) + "}}"

    t = re.sub(r"\{\{\s*gol\s*((?:\|[^{}|]*)*)\}\}", gol, t, flags=re.IGNORECASE)
    # «{{goal|73}} [[Martínez]]»: the only man of the line is written after his goals
    return re.sub(r"(?<=[=>\n])(\s*)((?:\{\{goal[^{}]*\}\}\s*(?:\(og\)\s*)?)+)(\[\[[^\[\]]+\]\]|[^\[\]{}<>|\n(]+)(?=\s*(?:\(og\)\s*)?(?:<br|\n|$))", r"\1\3 \2", t)


def settle(data: list[tuple[tuple, list[dict]]]) -> Counter:
    """Until 1957 the Catalan articles write «pp» (own goal) beside men who score for their own side, Samitier or Zarra: a penalty written wrong.
    Who scores for that side elsewhere in these articles scored this one too, how is not said; for the others the goal is left out and the
    match is incomplete."""
    did: set[tuple] = set()
    side = lambda m, s: m[("home", "away")[s]] or m[("home_name", "away_name")[s]]
    for _a, ms in data:
        did |= {(g["link"] or g["name"], side(m, s)) for m in ms for s in (0, 1) for g in m["goals"][s] if g["kind"] != "o"}
    out: Counter = Counter()
    for a, ms in data:
        for m in ms if a[3] <= 1957 else ():
            for s in (0, 1):
                for g in [g for g in m["goals"][s] if g["kind"] == "o"]:
                    if (g["link"] or g["name"], side(m, s)) in did:
                        g["kind"] = ""
                        out["own goals that are not"] += 1
                    else:
                        m["goals"][s].remove(g)
                        m["ok"] = False
                        out["own goals left out"] += 1
    return out


def classify_ca(heads: list[str], round_: str | None) -> str | None:
    for h in [round_ or "", *reversed(heads)]:
        for rx, code in CA:
            if re.search(rx, h.strip(), re.IGNORECASE):
                return code
    return "?"


def dated(code: str, y: int) -> str:
    """The competition of that season: one name in the articles may be two competitions in time."""
    if code == "EUR.UCL" and y < 1992:
        return "EUR.EC"
    return "EUR.UC" if code == "EUR.UEL" and y < 2009 else code


def headings(text: str) -> list[tuple[int, int, str]]:
    return [(m.start(), len(m.group(1)), cup.plain(m.group(2))) for m in re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", text, re.MULTILINE)]


def path_at(heads: list[tuple[int, int, str]], pos: int) -> list[str]:
    out: dict[int, str] = {}
    for at, lvl, name in heads:
        if at > pos:
            break
        out = {k: v for k, v in out.items() if k < lvl} | {lvl: name}
    return [out[k] for k in sorted(out)]


FR_MONTHS = {m: i for i, m in enumerate(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"], 1)}


def fr_day(s: str, y0: int):
    from datetime import date
    p = cup.plain(re.sub(r"\{\{\s*date-?\s*\|([^{}]*)\}\}", lambda m: " ".join(x for x in m.group(1).split("|") if "=" not in x), s or "", flags=re.IGNORECASE)).lower()
    m = re.search(r"(\d{1,2})(?:er)?\s+([a-zéû]+)\.?\s*(\d{4})?", p)
    if m and m.group(2) in FR_MONTHS:
        mo = FR_MONTHS[m.group(2)]
        y = int(m.group(3)) if m.group(3) else y0 if mo >= 7 else y0 + 1
    elif m := re.search(r"\b(\d{1,2})[/ ](\d{1,2})[/ ](\d{4})\b", p):
        mo, y = int(m.group(2)), int(m.group(3))
    else:
        return None
    try:
        return date(y, mo, int(m.group(1)))
    except ValueError:
        return None


def wrong_day(a, b, score) -> bool:
    """«19 juillet» for the semi-final of 19 August, 15 March for 13 April: two articles give the same match two days. The same day of the month
    before or after, or of another year, is a slip; so is any day within a month when somebody won (only a draw is played again on the same ground)."""
    return a.day == b.day and abs((a.year - b.year) * 12 + a.month - b.month) in (1, 12) or score[0] != score[1] and abs((a - b).days) <= 31


def goals_first(field: str) -> str:
    """«{{but|52}} [[Lefebvre]]»: the only man of a line is written after his goals; here he is put before them."""
    s = re.sub(r"\{\{\s*lien\s*\|([^{}]*)\}\}", lambda m: next((x.split("=", 1)[1] for k in ("texte", "trad", "fr") for x in m[1].split("|") if x.strip().startswith(k + "=")), m[1].split("|")[0]), field or "", flags=re.IGNORECASE)
    s = re.sub(r"(\{\{\s*(?:but|goal)\b[^{}]*)", lambda m: re.sub(r"\|\s*\d\s*=\s*", "|", m[1]), s, flags=re.IGNORECASE)
    s = re.sub(r"\{\{\s*csc\s*(?=[|}])", "{{ogoal", s, flags=re.IGNORECASE)
    s = re.sub(r"(\{\{\s*(?:but|goal)\b[^{}]*\|)\s*p\.?\s*(?=[|}])", r"\1pen", s, flags=re.IGNORECASE)
    out = []
    for line in re.split(r"<br\s*/?\s*>|\{\{\s*clr\s*\}\}|\n", s, flags=re.IGNORECASE):
        m = re.fullmatch(r"\s*\*?\s*((?:\{\{\s*(?:but|goal|ogoal)\b[^{}]*\}\}[\s,]*(?:et\s)?)+)(\[\[[^\[\]]+\]\]|[^\[\]{}<>|(]+)((?:\s*\([^()]*\))*(?:\s*\{\{[^{}]*\}\})*\s*)", line, re.IGNORECASE)
        out.append(f"{m[2].strip()} {m[1]}{m[3]}" if m and re.search(r"[^\W\d_]{2}", m[2]) else line)
    return "<br>".join(out)


def feuilles(text: str, y0: int) -> list[dict]:
    """The `{{Feuille de match}}` of a French article, in the shape of `cup_articles.parse`."""
    t, out = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL), []
    for a, b in _templates(t, "{{Feuille de match"):
        tn, f = cup.fields(t[a + 2:b - 2])
        if tn != "feuille de match" or not (f.get("équipe 1") and f.get("équipe 2")):
            continue
        g1, c1 = cup.scorers(goals_first(f.get("buts 1", "")))
        g2, c2 = cup.scorers(goals_first(f.get("buts 2", "")))
        out.append({"pos": a, "sides": french_lineups.sides(f), "date": fr_day(f.get("date", ""), y0), "home": cup.link(f["équipe 1"]), "away": cup.link(f["équipe 2"]), "home_name": cup.plain(f["équipe 1"]), "away_name": cup.plain(f["équipe 2"]),
                    "score": cup.score(re.sub(r"\{\{\s*(?:rouge|vert|orange|gagné|score)\s*\|([^{}]*)\}\}", r"\1", f.get("score", ""))), "goals": [g1, g2], "clean": c1 and c2,
                    "aet": bool(re.search(r"a\.?\s?p\.?|prolong", cup.plain(f.get("score", "")), re.IGNORECASE)) or None, "pens": cup.score(f.get("score tab", "") or f.get("tirs au but", "")),
                    "referee": cup.plain(f.get("arbitre", "")).split(" (")[0].removeprefix("Mr. ").removeprefix("M. ") or None, "attendance": cup.number(f.get("affluence", "")),
                    "venue": cup.plain(f.get("stade", "")).split(",")[0] or None, "round": cup.plain(f.get("titre", "")) or None, "note": cup.plain(f.get("score", ""))})
    return out


def incontri(text: str) -> list[dict]:
    """The matches of an Italian article, in the same shape."""
    from datetime import date
    out = []
    for m in itparse.matches(text):
        goals = [[{"link": cup.title(g["who"]) if g["who"] else None, "name": g["text"], "minute": g["m"], "added": g.get("x"), "kind": "o" if g.get("og") else "p" if g.get("pen") else ""} for g in side] for side in m["goals"]]
        out.append({"heads": m["heads"], "date": date.fromisoformat(m["date"]) if m["date"] else None, "home": None, "away": None, "home_name": m["home"], "away_name": m["away"], "score": tuple(m["score"]) if m["score"] else None,
                    "goals": goals, "clean": not m["issues"], "aet": bool(m.get("aet")) or None, "pens": m.get("pens"), "referee": m.get("referee"), "attendance": m.get("att"), "venue": m.get("ground"),
                    "round": m["round"] or None, "note": m.get("note", "")})
    return out


def names(text: str) -> dict[str, str]:
    """Visible name -> article, when the page uses it for one article only: «Messi» without a link is the Messi linked elsewhere in the page."""
    by: dict[str, set[str]] = defaultdict(set)
    for m in cup.LINK.finditer(text):
        if ":" not in m.group(1):
            by[(m.group(2) or m.group(1)).strip()].add(cup.title(m.group(1)))
    return {k: next(iter(v)) for k, v in by.items() if len(v) == 1}


def read(job: tuple[str, str, int, str]) -> list[dict]:
    """The matches of one article that belong to a competition of the programme (or may be of the league)."""
    lang, _asked, y0, text = job
    if lang == "it":
        found = incontri(text)
    else:
        text = catalan(text) if lang == "ca" else spanish.english(text) if lang == "es" else text
        found = feuilles(text, y0) if lang == "fr" else cup.parse(text)[0]
        hs = headings(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL))
        for m in found:
            m["heads"] = path_at(hs, m.pop("pos"))
    known = names(text)
    out = []
    for m in found:
        code = (classify_ca if lang == "ca" else classify)(m["heads"], m["round"])
        if code is None or not m["score"]:
            continue
        for g in (*(g for side in m["goals"] for g in side), *(p for s in m.get("sides", ()) for p in (*s["start"], *s["bench"]))):
            if not g["link"] and g["name"] in known:
                g["link"] = known[g["name"]]
        m["comp"] = code
        m["ok"] = m["clean"] and [len(g) for g in m["goals"]] == list(m["score"])
        out.append(m)
    return out


def articles(lang: str) -> list[tuple[str, str, str, int]]:
    """(title asked, final title, club, first year) of the pinned articles that are seasons of a men's first team."""
    out, seen = [], set()
    for asked, (final, revid, _sha) in sorted(Pages(f"club_seasons_{lang}", lang).refs.items()):
        s = subject(lang, final)
        if s and revid not in seen:
            seen.add(revid)
            out.append((asked, final, *s))
    return out


@lru_cache(maxsize=1)
def _owners() -> dict[tuple[str, str], str]:
    f = DATA / "census_season_pages.json"                             # item -> wiki -> first year -> title: Wikidata says whose season it is
    return {(w, t): q for q, ws in json.loads(f.read_text(encoding="utf-8")).items() for w, ys in ws.items() for t in ys.values()} if f.exists() else {}


def owner(lang: str, club: str, items: Items, *titles: str) -> str | None:
    """The item of the club of a season article. The name in the title is often no article («Olympique Gymnaste Club de Nice», «Atlético Aviación»)."""
    return items.get(club) or next((q for t in titles if (q := _owners().get((lang, t)))), None)


def read_all(lang: str, workers: int = 4) -> list[tuple[tuple[str, str, str, int], list[dict]]]:
    pages, todo = Pages(f"club_seasons_{lang}", lang), articles(lang)
    with ProcessPoolExecutor(workers) as ex:
        return list(zip(todo, ex.map(read, ((lang, a[0], a[3], pages.text(a[0])) for a in todo), chunksize=40), strict=True))


def load(con, reg: Register) -> dict:
    grid: dict[tuple, set[tuple[str, int, int]]] = defaultdict(set)      # a play-off can repeat a pair in the lower English divisions
    for comp, season, h, a, hs, as_ in con.execute("select comp, season, home_id, away_id, hs, a_s from claim.match where source_id in ('wikipedia_en_grids', 'elvidge_england') and hs is not null").fetchall():
        if comp in GRIDS:
            grid[season, h, a].add((comp, hs, as_))
    cups: dict[tuple, set[tuple[str, int, int]]] = defaultdict(set)      # the cup matches others tell, for the articles that do not name the competition
    for comp, season, h, a, hs, as_ in con.execute("select comp, season, home_id, away_id, hs, a_s from claim.match where hs is not null and source_id not like 'wikipedia_ca%' and (comp like 'ESP.%' or comp like 'EUR.%') and comp <> 'ESP.L'").fetchall():
        cups[season, h, a].add((comp, hs, as_))
    return {lang: load_lang(con, reg, lang, grid, cups if lang == "ca" else {}) for lang in LANGS if Pages(f"club_seasons_{lang}", lang).refs}


def load_lang(con, reg: Register, lang: str, grid: dict, known_cups: dict) -> dict:
    items, src = Items(lang), SOURCES[lang]
    squads = people.Squads() if lang in ("fr", "es") else None
    b, second = Batch(src), Batch(src + "_2")
    for d in Pages(f"club_seasons_{lang}", lang).documents(src):
        b.docs[d["doc"]] = d
    data = read_all(lang)
    stats: Counter = settle(data) if lang == "ca" else Counter()
    labels: dict[str, Counter] = defaultdict(Counter)
    for _a, ms in data:
        for m in ms:
            for art, n in ((m["home"], m["home_name"]), (m["away"], m["away_name"])):
                if art and clubs.known(items.get(art)) and not clubs.second(art, n):
                    labels[n][items.get(art)] += 1
    ids: dict[tuple, str] = {}

    def team(article: str | None, name: str, country: str | None) -> str:
        article = None if clubs.second(article, name) else article
        k = (article, name, country)
        if k not in ids:
            q = items.get(article) if article else None
            q = q if clubs.known(q) or q in clubs.same() else None
            if not q and country:
                q = clubs.linked(None, name, country, None, src)
            if not q and (c := labels.get(name)):
                best, n = c.most_common(1)[0]
                q = best if n >= 0.95 * c.total() else None
            q = q or clubs.linked(None, name, None, None, src)
            x = clubs.known(q)
            ids[k] = reg.team(name=name or article, qid=q, tm=x.get("tm"), key=f"{lang}:{article or name}", country=x.get("country"))
        return ids[k]

    seen: dict[tuple, list[dict]] = defaultdict(list)
    for (asked, final, club, y), ms in data:
        q = clubs.linked(owner(lang, club, items, asked, final), club, None, None, src)
        country = clubs.known(q).get("country")
        country = LEAGUE_OF.get(country, country)
        season = f"{y}/{(y + 1) % 100:02d}"
        league, cups, wrong = [], [], 0
        for m in ms:
            stats["read"] += 1
            if m["comp"] in ("league", "?"):
                h, a = team(m["home"], m["home_name"], country), team(m["away"], m["away_name"], country)
                known = grid.get((season, h, a))
                if m["comp"] == "?" and not any(x[1:] == tuple(m["score"]) for x in known or ()):
                    told = {x[0] for x in known_cups.get((season, h, a), ()) if x[1:] == tuple(m["score"])}
                    if len(told) == 1:
                        cups.append({**m, "comp": next(iter(told)), "h": h, "a": a})
                        stats["named by another source"] += 1
                        continue
                if not known:
                    stats["not in a grid"] += 1
                    continue
                g = next((x for x in sorted(known) if x[1:] == tuple(m["score"])), None)
                if g is None:
                    wrong += m["comp"] == "league"
                    stats["league score differs"] += 1
                    continue
                league.append({**m, "comp": g[0], "h": h, "a": a})
            else:
                domestic = m["comp"].split(".")[0] not in ("EUR", "WOR")
                h, a = team(m["home"], m["home_name"], country if domestic else None), team(m["away"], m["away_name"], country if domestic else None)
                cups.append({**m, "comp": dated(m["comp"], y), "h": h, "a": a})
        if wrong >= REJECT:
            stats["articles rejected"] += 1
            continue
        for m in [*league, *cups]:
            if not comps.in_season(m["date"], y) and not (m["comp"] in comps.YEARLY and m["date"].year in (y, y + 1)):
                stats["date outside the season"] += 1
                m["date"] = None
            s = str(m["date"].year) if m["comp"] in comps.YEARLY and m["date"] else season
            if not m["date"] and m["comp"] in comps.YEARLY:
                stats["no date"] += 1
                continue
            m.update(doc=f"{lang}:{asked}", season=s, club=club)
            seen[m["comp"], s, m["h"], m["a"], tuple(m["score"])].append(m)

    keys: Counter = Counter()

    def person(p: dict, club: str, season: str) -> str:
        q, why = items.get(p["link"]) if p["link"] else None, f"{lang}.wikipedia link"
        if not q and squads:
            q, why = squads.short(reg.teams[club]["qid"], p["name"], int(season[:4]))
        return reg.person(name=re.sub(r"\s*\([^)]*\)$", "", p["link"]) if p["link"] else p["name"], qid=q, key=(f"{lang}wiki", p["link"] or f"{club}|{season}|{p['name']}"), evidence=why)

    def write(out: Batch, m: dict) -> None:
        key = f"{m['comp']}|{m['season']}|{m['date'] or ''}|{m['home_name']}|{m['away_name']}|{m['score'][0]}-{m['score'][1]}"
        keys[out.source_id, key] += 1
        key += f"#{keys[out.source_id, key]}" if keys[out.source_id, key] > 1 else ""
        n = sum(map(len, m["goals"]))
        out.add("match", key=key, doc=m["doc"], comp=m["comp"], season=m["season"], round=m["round"], date=m["date"], home_id=m["h"], away_id=m["a"], home_name=m["home"] or m["home_name"], away_name=m["away"] or m["away_name"],
                hs=m["score"][0], a_s=m["score"][1], aet=m["aet"], pen_h=m["pens"][0] if m["pens"] else None, pen_a=m["pens"][1] if m["pens"] else None, status="played", venue=m["venue"], referee=m["referee"],
                attendance=m["attendance"], goals_told="complete" if m["ok"] else "incomplete" if n else "none", lineup_told=("none", "partial", "complete")[sum(bool(s["start"]) for s in m.get("sides", ()))])
        i = 0
        for s, side in enumerate(m["goals"]):
            for g in side:
                i += 1
                whose = m["a"] if (s == 0) == (g["kind"] == "o") else m["h"]
                out.add("goal", key=key, n=i, side=s, person_id=person(g, whose, m["season"]), name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])

        eleven(out, key, m.get("sides", []), lambda p, s: person(p, (m["h"], m["a"])[s], m["season"]))

    rank = lambda m: (m["ok"], sum(bool(g["link"]) for side in m["goals"] for g in side), m["date"] is not None, m["referee"] is not None, m["attendance"] is not None, m["doc"])
    for _k, ms in sorted(seen.items(), key=lambda x: tuple(map(str, x[0]))):
        days: list[list[dict]] = []                    # the same score twice in a season (a replay on another ground) are two matches
        for m in sorted(ms, key=rank, reverse=True):
            near = next((d for d in days if not m["date"] or not d[0]["date"] or abs((m["date"] - d[0]["date"]).days) <= 10 or wrong_day(m["date"], d[0]["date"], m["score"])), None)
            near.append(m) if near else days.append([m])
        for d in days:
            if any(m.get("sides") for m in d):         # one article tells the scorers best, another the men
                d[0]["sides"] = [max((m["sides"][s] for m in d), key=lambda x: (len(x["start"]), sum(bool(p["link"]) for p in x["start"]), len(x["bench"]))) for s in (0, 1)]
            write(b, d[0])
            stats["told twice"] += len(d) - 1
            who = lambda m: Counter((s, items.get(g["link"]) or g["name"]) for s, side in enumerate(m["goals"]) for g in side)
            other = next((m for m in d[1:] if m["ok"] and d[0]["ok"] and m["club"] != d[0]["club"] and all(g["link"] for side in m["goals"] for g in side) and who(m) != who(d[0])), None)
            if other and sum(map(len, other["goals"])):
                write(second, other)
                stats["second accounts"] += 1
    out = b.write(con)
    if second.rows.get("match"):
        second.write(con)
    return {**out, **stats}


def wanted(lang: str) -> list[str]:
    """Every club and scorer the pinned articles link to: what items_<lang>.json must know."""
    out: set[str] = set()
    for (_asked, _final, club, _y), ms in read_all(lang):
        out.add(club)
        for m in ms:
            out |= {x for x in (m["home"], m["away"]) if x} | {g["link"] for side in m["goals"] for g in side if g["link"]}
            out |= {p["link"] for s in m.get("sides", ()) for p in (*s["start"], *s["bench"]) if p["link"]}
    return sorted(out)
