"""Cups match by match from the season articles of the English Wikipedia: `{{football box}}` gives date, sides, score, scorers with minutes,
penalties and own goals, ground, referee and crowd; `{{TwoLegResult}}` and `{{OneLegResult}}` give only the score.

Articles are pinned (data/history/wiki_cups_en.json). Clubs and players are found by the **article they link to** and its Wikidata item
(data/history/items_en.json), never by their name; a player without a link stays a person of this source, of that club and season.
The scorers of a match count as told only when, side by side, they add up to its score.
A match told by two articles (season and final, or group stage) is read once: the box that tells more.
"""

from __future__ import annotations

import html
import re
from datetime import date

from ...wp_euro import _templates
from .. import clubs, comps
from ..store import Batch, Register
from ..wiki import Items, Pages

SOURCE = "wikipedia_en_cups"
# title -> competition; the first that matches. Only these men's competitions are read
TITLES: tuple[tuple[str, str], ...] = (
    (r"UEFA (Europa )?Conference League", "EUR.UECL"), (r"UEFA Europa League", "EUR.UEL"), (r"UEFA Champions League", "EUR.UCL"),
    (r"(European|UEFA) Cup Winners' Cup", "EUR.CWC"), (r"(European|UEFA) Super Cup", "EUR.SC"), (r"UEFA Cup", "EUR.UC"), (r"Inter-Cities Fairs Cup", "EUR.FC"),
    (r"UEFA Intertoto Cup", "EUR.IT"), (r"European Cup", "EUR.EC"), (r"FIFA Club World (Cup|Championship)", "WOR.CWC"), (r"Intercontinental Cup(?! \()", "WOR.IC"),
    (r"DFB-Pokal|Tschammerpokal", "GER.CUP"), (r"DFL-Supercup|DFB-Supercup|Franz Beckenbauer Supercup", "GER.SC"), (r"German football championship", "GER.CH"),
    (r"FA Cup", "ENG.FAC"), (r"(Football League|EFL|League) Cup", "ENG.LC"), (r"(FA Charity|FA Community) Shield", "ENG.CS"),
    (r"Coppa Italia", "ITA.CUP"), (r"Supercoppa Italiana", "ITA.SC"), (r"Copa del (Rey|Generalísimo)|Copa de España|Copa del Presidente", "ESP.CUP"),
    (r"Supercopa de España", "ESP.SC"), (r"Coupe de France", "FRA.CUP"), (r"Coupe de la Ligue", "FRA.LC"), (r"Troph[ée]e des Champions", "FRA.SC"),
)
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]*))?\]\]")
REF = re.compile(r"<ref[^>/]*/>|<ref.*?</ref>", re.DOTALL | re.IGNORECASE)
GOAL = re.compile(r"\{\{\s*(goal|pengoal|pen goal|ogoal|soccer goal|but|buts|gol)\s*(\|[^{}]*)?\}\}", re.IGNORECASE)
MINUTE = re.compile(r"(\d{1,3})\s*(?:\+\s*(\d{1,2}))?\s*['’′]\s*(?:\+\s*(\d{1,2}))?\s*(\([^()]*\))?")
BOXES = {"football box", "footballbox", "football box collapsible", "footballbox collapsible"}
OWN = re.compile(r"\bo\.?\s?g\b|own goal|\bc\.?\s?s\.?\s?c\b|contre son camp", re.IGNORECASE)
PEN = re.compile(r"\bpen|\bpén|\bs\.?\s?p\b", re.IGNORECASE)


def edition(title: str) -> tuple[str, int] | None:
    """(competition, first year) of an article, None when it is none of the men's competitions above."""
    if re.search(r"wom[ea]n|youth|ladies|under-\d|\bU-?\d\d|futsal|beach|reserve", title, re.IGNORECASE):
        return None
    comp = next((c for rx, c in TITLES if re.search(rx, title)), None)
    m = re.search(r"\b(1[89]\d\d|20\d\d)(?:[–-](\d{2,4}))?\b", title)
    if not comp or not m:
        return None
    y = int(m.group(1))
    if "final" in title.lower() and not m.group(2) and comp not in comps.YEARLY and comps.BY_CODE[comp].cls not in ("supercup",) and comp != "GER.CH":
        y -= 0 if "tschammer" in title.lower() else 1  # «1956 European Cup Final» closes 1955/56; the Tschammerpokal ran from summer to winter
    if comp == "GER.CH" and not m.group(2):
        y -= 1                                         # «1903 German football championship» was played in the spring that closes 1902/03
    if comp == "ESP.CUP" and not m.group(2) and "final" not in title.lower():
        y -= 1                                         # «1930 Copa del Rey»: a cup of the spring, after the league
    if comp == "ESP.SC" and y >= 2020 and not m.group(2):
        y -= 1                                         # since 2020 the Spanish Super Cup is played in January
    if comp == "EUR.EC" and y >= 1992:
        return None
    return comp, y


def fields(body: str) -> tuple[str, dict]:
    """(template name, its fields): named ones lower case, positional ones by number."""
    parts, d, i = [], 0, 0
    for m in re.finditer(r"\{\{|\}\}|\[\[|\]\]|\|", body):
        g = m.group()
        if g in ("{{", "[["):
            d += 1
        elif g in ("}}", "]]"):
            d -= 1
        elif d == 0:
            parts.append(body[i:m.start()])
            i = m.end()
    parts.append(body[i:])
    out, k = {}, 0
    for x in parts[1:]:
        a, e, b = x.partition("=")
        if e and len(a) < 40 and not re.search(r"[\[{<]", a):
            q = " ".join(a.split()).lower()
            out[int(q) if q.isdigit() else q] = b.strip()
        else:
            k += 1
            out[k] = x.strip()
    return " ".join(parts[0].replace("_", " ").split()).lower(), out


def plain(s: str) -> str:
    s = LINK.sub(lambda m: m.group(2) or m.group(1), REF.sub("", s or ""))
    s = re.sub(r"\{\{\s*(?:nowrap|small|nobr|nihongo)\s*\|([^{}]*)\}\}", r"\1", s, flags=re.IGNORECASE)
    s = re.sub(r"\{\{\s*score link\s*\|[^{}|]*\|([^{}]*)\}\}", r"\1", s, flags=re.IGNORECASE)
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("'''", "").replace("''", "").split())


def title(s: str) -> str:
    t = " ".join(html.unescape(s).split("#")[0].replace("_", " ").split())
    return t[:1].upper() + t[1:]


def link(s: str) -> str | None:
    """The first article a field links to, flags and files aside."""
    for m in LINK.finditer(REF.sub("", s or "")):
        if not re.match(r":|file:|image:|category:|[a-z]{2,3}:", m.group(1).strip(), re.IGNORECASE):
            return title(m.group(1)) or None
    return None


def day(s: str) -> date | None:
    if m := re.search(r"\{\{\s*(?:start date|dts)[^{}|]*\|((?:\s*(?:df|mf)\s*=\s*\w+\s*\|)*)\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})", s, re.IGNORECASE):
        y, mo, d = int(m.group(2)), int(m.group(3)), int(m.group(4))
    else:
        p = plain(s)
        if m := re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})", p):
            y, mo, d = int(m.group(3)), MONTHS.get(m.group(2).lower(), 0), int(m.group(1))
        elif m := re.search(r"([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", p):
            y, mo, d = int(m.group(3)), MONTHS.get(m.group(1).lower(), 0), int(m.group(2))
        elif m := re.search(r"(\d{4})-(\d\d)-(\d\d)", p):
            y, mo, d = map(int, m.groups())
        else:
            return None
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def score(s: str) -> tuple[int, int] | None:
    m = re.match(r"\s*(\d{1,2})\s*[–—:−-]\s*(\d{1,2})(?!\d)", plain(s))
    return (int(m.group(1)), int(m.group(2))) if m else None


def scorers(field: str) -> tuple[list[dict], bool]:
    """([{link, name, minute, added, kind}], clean): the goals of one side in order; `clean` is False when a goal has nobody before it."""
    s = re.sub(r"<!--.*?-->", "", REF.sub("", field or ""), flags=re.DOTALL)
    s = re.sub(r"\{\{\s*(?:sortname|sort name)\s*\|([^{}|]*)\|([^{}|]*)[^{}]*\}\}", r"[[\1 \2]]", s, flags=re.IGNORECASE)
    s = re.sub(r"\{\{\s*(?:ill|interlanguage link)\s*\|([^{}|]*)[^{}]*\}\}", r"[[\1]]", s, flags=re.IGNORECASE)
    for _ in range(2):
        s = re.sub(r"\{\{\s*(?:nowrap|nobr|small|plainlist|ubl|unbulleted list|plain list)\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", lambda m: re.sub(r"\|(?=\s*\[\[)", "\n", m.group(1)), s, flags=re.IGNORECASE)
    out, who, clean = [], None, True
    for line in re.split(r"<br\s*/?\s*>|\n|\*|</?li>", s, flags=re.IGNORECASE):
        who, p = None, 0
        toks = sorted([*((m.start(), m.end(), "g", m) for m in GOAL.finditer(line)), *((m.start(), m.end(), "n", m) for m in LINK.finditer(line))], key=lambda t: t[0])
        bare = not any(t[2] == "g" for t in toks)      # «Smith 12', 34' (pen.)» without templates
        for a, b, k, m in [*toks, (len(line), len(line), "end", None)]:
            text = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>", " ", line[p:a]).replace("'''", "").replace("''", "")
            if bare:
                last = 0
                for t in MINUTE.finditer(text):
                    nm = _name(text[last:t.start()])
                    who = (None, nm) if nm else who
                    if who is None:
                        clean = False
                    else:
                        note = t.group(4) or ""
                        out.append({"link": who[0], "name": who[1], "minute": int(t.group(1)), "added": int(t.group(2) or t.group(3) or 0) or None, "kind": "o" if OWN.search(note) else "p" if PEN.search(note) else ""})
                    last = t.end()
                if out and last and OWN.search(text[last:]):
                    out[-1]["kind"] = "o"
                elif nm := _name(text[last:]):
                    who = (None, nm)
            else:
                nm = _name(re.sub(r"\([^()]*\)", " ", text))
                if nm:
                    who = (None, nm)
                if out and OWN.search(text):
                    out[-1]["kind"] = "o"
                elif out and re.search(r"\(\s*pen", text, re.IGNORECASE):
                    out[-1]["kind"] = "p"
            p = b
            if k == "n":
                if not re.search(r"penalty|own goal|extra time|coup de pied de réparation|but contre son camp", m.group(1), re.IGNORECASE):
                    who = (title(m.group(1)), html.unescape(m.group(2) or m.group(1)))
                elif out and "own" in m.group(1).lower():
                    out[-1]["kind"] = "o"
            elif k == "g":
                if who is None:
                    clean = False
                    continue
                base = {"ogoal": "o", "pengoal": "p", "pen goal": "p"}.get(m.group(1).lower(), "")
                got: list[dict] = []
                for z in [x.strip() for x in (m.group(2) or "").split("|")[1:]]:
                    if re.fullmatch(r"[\d\s,+'’]+", z) and re.search(r"\d", z):
                        got += [{"minute": int(t.group(1)), "added": int(t.group(2) or 0) or None, "kind": base} for t in re.finditer(r"(\d{1,3})\s*['’]?\s*(?:\+\s*(\d{1,2}))?", z)]
                    elif t := re.match(r"(\d{1,3})(?:\+(\d{1,2}))?\W+(\D+)$", z):
                        got.append({"minute": int(t.group(1)), "added": int(t.group(2) or 0) or None, "kind": "o" if OWN.search(z) else "p" if PEN.search(z) else base})
                    elif z and got:
                        got[-1]["kind"] = "o" if OWN.search(z) else "p" if PEN.search(z) else got[-1]["kind"]
                    elif z:
                        got.append({"minute": None, "added": None, "kind": "o" if OWN.search(z) else "p" if PEN.search(z) else base})
                out += [{"link": who[0], "name": who[1], **g} for g in got or [{"minute": None, "added": None, "kind": base}]]
    return out, clean


def _name(t: str) -> str | None:
    t = " ".join(re.sub(r"\([^()]*\)|[\d'’′+;:*]", " ", t).strip(" ,.;–-()").split())
    return t if re.search(r"[^\W\d_]{2,}", t) and not re.fullmatch(r"(?:pen|og|o\.g|aet|and|min)\.?", t, re.IGNORECASE) else None


DIVISION = re.compile(r"\s*(?:\((?:[DLRN]\s?\d|DH[^()]*|DHR|CFA\s?2?|Ligue \d|N|Nat\w*[^()]*|\d|\d(?:th|e)\b[^()]{0,14}|am\.?|PH[R]?|PL)\)|20px\|\S+)$")


def tidy(name: str) -> str:
    """«Lille OSC (D1)», «US Fougères (5)»: the division is not part of the name."""
    return DIVISION.sub("", name)


def number(s: str) -> int | None:
    m = re.search(r"\d[\d.,\s]*", plain(s).split("(")[0])
    n = int(re.sub(r"\D", "", m.group())) if m else 0
    return n if 0 < n < 250_000 else None


MODULE = re.compile(r"\{\{\s*#invoke:\s*football[ _]?box\s*\|\s*\w+", re.IGNORECASE)


def one_box(text: str) -> str:
    """The module («{{#invoke:football box|main») and the underscore written as the plain template, at the same length: positions still hold."""
    t = MODULE.sub(lambda m: "{{football box".ljust(len(m.group())), text)
    return re.sub(r"(\{\{\s*football)([ _]?)box_collapsible", r"\1\2box collapsible", t, flags=re.IGNORECASE)


def parse(text: str) -> tuple[list[dict], list[dict]]:
    """(boxes, results without details) of one article."""
    t, box, only = one_box(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)), [], []
    for a, b in _templates(t, "{{football box"):      # any case, with or without the space, collapsible or not
        tn, f = fields(t[a + 2:b - 2])
        if tn not in BOXES or not (f.get("team1") and f.get("team2")):
            continue
        sc = score(f.get("score", "")) or score(f"{f.get('score1', '')}–{f.get('score2', '')}")
        g1, c1 = scorers(f.get("goals1", ""))
        g2, c2 = scorers(f.get("goals2", ""))
        pens = score(f.get("penaltyscore", ""))
        box.append({"pos": a, "date": day(f.get("date", "")), "home": link(f["team1"]), "away": link(f["team2"]), "home_name": tidy(plain(f["team1"])), "away_name": tidy(plain(f["team2"])), "score": sc,
                    "goals": [g1, g2], "clean": c1 and c2, "aet": f.get("aet", "").strip().lower() in ("y", "yes", "aet", "true", "1") or bool(re.search(r"a\.?e\.?t", plain(f.get("score", "")))) or None,
                    "pens": pens, "referee": plain(f.get("referee", "")).split(" (")[0] or None, "attendance": number(f.get("attendance", "")), "venue": plain(f.get("stadium", "")) or None,
                    "round": plain(f.get("round", "")) or None, "note": plain(f.get("score", ""))})
    for name in ("TwoLegResult", "OneLegResult"):
        if name.lower() in t.lower():
            for a, b in _templates(t, "{{" + name):
                tn, f = fields(t[a + 2:b - 2])
                if tn != name.lower():
                    continue
                two = tn == "twolegresult"
                x, y = str(f.get(1, "")), str(f.get(4, ""))
                both = [score(str(f.get(i, ""))) for i in (3, 6, 7)]
                mirror = True                          # every score of the row is written «first club–second club», the return leg too
                if two and all(both) and (both[1][0] + both[2][0], both[1][1] + both[2][1]) != both[0]:
                    if (both[1][0] + both[2][1], both[1][1] + both[2][0]) != both[0]:
                        continue                       # the aggregate says that one of the numbers is wrong: which one is unknown
                    mirror = False
                for n, v in enumerate((f.get(6, ""), f.get(7, "")) if two else (f.get(3, ""),)):
                    if (sc := score(str(v))) and x and y:
                        h, w = (x, y) if n == 0 else (y, x)
                        sc = sc[::-1] if n and mirror else sc
                        only.append({"pos": a, "home": link(h), "away": link(w), "home_name": tidy(plain(h)), "away_name": tidy(plain(w)), "score": sc, "leg": n + 1 if two else None})
    return box, only


def load(con, reg: Register) -> dict:
    pages, items, b = Pages("cups_en", "en"), Items("en"), Batch(SOURCE)
    b.docs = {d["doc"]: d for d in pages.documents(SOURCE)}
    teams: dict[tuple, str] = {}

    labels: dict[str, set[str]] = {}                   # what a name without a link is linked to elsewhere in these articles

    def team(article: str | None, name: str) -> str:
        article = None if clubs.second(article, name) else article
        k = article or name
        if k not in teams:
            q = items.get(article) if article else None
            if not article and len(labels.get(name, ())) == 1:
                q = next(iter(labels[name]))
            q = clubs.linked(q, name, None, None, SOURCE)
            teams[k] = reg.team(name=name or article, qid=q, tm=clubs.known(q).get("tm"), key=f"en:{k}", country=clubs.known(q).get("country"))
        return teams[k]

    seen: dict[tuple, dict] = {}
    rest: dict[tuple, tuple] = {}
    stats = {"boxes": 0, "told twice": 0, "no score": 0}
    read: set[int] = set()
    articles = []
    for asked, (final, revid, _sha) in sorted(pages.refs.items()):
        e = edition(final)
        if not e or revid in read:
            continue
        read.add(revid)
        box, only = parse(pages.text(asked))
        for m in [*box, *only]:
            for a, n in ((m["home"], m["home_name"]), (m["away"], m["away_name"])):
                if a and items.get(a) and not clubs.second(a, n):
                    labels.setdefault(n, set()).add(items.get(a))
        articles.append((asked, final, *e, box, only))
    # the clubs are named after every article is read: «AS Roma» and «A.S. Roma» are one club when the same match is told twice
    for asked, final, comp, y, box, only in articles:
        stage = "qualifying" if re.search(r"qualifying|preliminary|play-off round", final) else None
        for m in box:
            stats["boxes"] += 1
            if not m["score"] or not m["date"]:
                stats["no score"] += 1
                continue
            ok = m["clean"] and [len(g) for g in m["goals"]] == list(m["score"])
            k = (comp, y, m["date"], *sorted((team(m["home"], m["home_name"]), team(m["away"], m["away_name"]))))
            rank = (ok, sum(map(len, m["goals"])), m["referee"] is not None, m["attendance"] is not None)
            if k in seen:
                stats["told twice"] += 1
                if rank <= seen[k]["rank"]:
                    continue
            seen[k] = {**m, "ok": ok, "rank": rank, "doc": f"en:{asked}", "stage": stage}
        for m in only:
            rest.setdefault((comp, y, team(m["home"], m["home_name"]), team(m["away"], m["away_name"]), m["score"]), (m, f"en:{asked}", stage))
    boxed = set()
    for (comp, y, d, *_), m in sorted(seen.items(), key=lambda x: tuple(map(str, x[0]))):
        season = comps.label(comp, y)
        h, a = team(m["home"], m["home_name"]), team(m["away"], m["away_name"])
        key = f"{comp}|{d}|{m['home'] or m['home_name']}|{m['away'] or m['away_name']}"
        boxed.add((comp, y, h, a, m["score"]))
        void = bool(re.search(r"void|annul", m["note"], re.IGNORECASE))
        n = sum(map(len, m["goals"]))
        b.add("match", key=key, doc=m["doc"], comp=comp, season=season, stage=m["stage"], round=m["round"], date=d, home_id=h, away_id=a, home_name=m["home"] or m["home_name"], away_name=m["away"] or m["away_name"],
              hs=m["score"][0], a_s=m["score"][1], aet=m["aet"], pen_h=m["pens"][0] if m["pens"] else None, pen_a=m["pens"][1] if m["pens"] else None,
              status="void" if void else "awarded" if re.search(r"w\.?/?o|award|walkover", m["note"], re.IGNORECASE) else "played", venue=m["venue"], referee=m["referee"], attendance=m["attendance"],
              goals_told="complete" if m["ok"] else "incomplete" if n else "none", lineup_told="none")
        i = 0
        for s, side in enumerate(m["goals"]):
            for g in side:
                i += 1
                q = items.get(g["link"]) if g["link"] else None
                who = reg.person(name=re.sub(r"\s*\([^)]*\)$", "", g["link"]) if g["link"] else g["name"], qid=q,
                                 key=("enwiki", g["link"] or f"{comp}|{season}|{m['away'] if (s == 0) == (g['kind'] == 'o') else m['home']}|{g['name']}"), evidence="en.wikipedia link")
                b.add("goal", key=key, n=i, side=s, person_id=who, name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])
    for (comp, y, h, a, sc), (m, doc, stage) in sorted(rest.items(), key=lambda x: tuple(map(str, x[0]))):
        if (comp, y, h, a, sc) in boxed:
            continue
        hn, an = m["home"] or m["home_name"], m["away"] or m["away_name"]
        b.add("match", key=f"{comp}|{y}|{hn}|{an}|{sc[0]}-{sc[1]}", doc=doc, comp=comp, season=comps.label(comp, y), stage=stage, leg=m["leg"], home_id=h, away_id=a, home_name=hn, away_name=an,
              hs=sc[0], a_s=sc[1], status="played", goals_told="complete" if sum(sc) == 0 else "none", lineup_told="none")
    out = b.write(con)
    return {**out, **stats}


def wanted(pages: Pages) -> list[str]:
    """Every article linked by the pinned pages where a club or a scorer is expected: what items_en.json must know."""
    out: set[str] = set()
    for asked in pages.refs:
        box, only = parse(pages.text(asked)) if edition(pages.refs[asked][0]) else ([], [])
        for m in [*box, *only]:
            out |= {x for x in (m["home"], m["away"]) if x}
        out |= {g["link"] for m in box for side in m["goals"] for g in side if g["link"]}
    return sorted(out)
