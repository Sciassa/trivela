"""Finals with their two elevens, from the articles on single finals and super cups of the English and Italian Wikipedia (and the season articles
of the Coppa Italia): a match box, then one table for each side with position, number, player, cards and changes.

Rules
- A side is read only when its table has **exactly eleven starters**; the match has a line-up when both sides do.
- The tables follow the order of the box. The scorers check it: when every scorer stands in the table of the other side the two are swapped,
  when some do and some do not the line-ups of that match are left out.
- Players and coaches are known by the article they link to; without a link they stay people of this source.
- A number is what the table says (before the fixed numbers it is the one of the place on the field), an absent one stays unknown.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from ...wp_euro import _templates
from .. import clubs, comps
from ..store import Batch, Register
from ..wiki import Items, Pages
from . import club_articles as club
from . import cup_articles as cup

COLLECTIONS = {"en": ("cups_en", "finals_en"), "it": ("finals_it",)}
SOURCES = {"en": "wikipedia_en_finals", "it": "wikipedia_it_finals"}
TITLES_IT: tuple[tuple[str, str], ...] = (
    (r"^Coppa Italia", "ITA.CUP"), (r"^Supercoppa italiana", "ITA.SC"), (r"^Supercoppa UEFA", "EUR.SC"), (r"^Finale della Coppa dei Campioni", "EUR.EC"), (r"^Finale della UEFA Champions League", "EUR.UCL"),
    (r"^Finale della Coppa UEFA", "EUR.UC"), (r"^Finale della UEFA Europa League", "EUR.UEL"), (r"^Finale della UEFA (Europa )?Conference League", "EUR.UECL"), (r"^Finale della Coppa delle Coppe", "EUR.CWC"),
    (r"^Finale della Coppa delle Fiere", "EUR.FC"), (r"^Supercoppa di Germania", "GER.SC"), (r"^Coppa Intercontinentale", "WOR.IC"), (r"^Finale della Coppa del mondo per club", "WOR.CWC"),
)
TITLES_EN = ((r"FIFA Intercontinental Cup", "WOR.IC"), (r"Copa de la Coronación", "ESP.CUP"), (r"Trophée de France", "FRA.CUP"))
ATTR = re.compile(r"^\s*(?:(?:align|style|valign|width|colspan|rowspan|bgcolor|class)\s*=\s*(?:\"[^\"]*\"|\S+)\s*)+\|(?!\|)")
POSITION = re.compile(r"^[^\W\d_]{1,4}(?:[/-][^\W\d_]{1,4})?\.?$")
NUMBER = re.compile(r"^\(?(\d{1,2})\)?\.?$")
BLANK = re.compile(r"^[\s?–—.-]*$")
BENCH = re.compile(r"substitut|a disposizione|panchina|sostitu[tzi]|sostituit|riserve|\bbench\b|\bsubs\b|reserves", re.IGNORECASE)
COACH = re.compile(r"manager|allenator|head coach|\bcoach\b|trainer|commissione tecnica|direttore tecnico|secretary", re.IGNORECASE)
CAPTAIN = re.compile(r"\[\[(?:Captain|Capitano)[^\]]*\]\]|\(\s*c(?:apt(?:ain)?|ap)?\.?\s*\)|\{\{\s*(?:captain|capitano)|Captain sports", re.IGNORECASE)
MARK = {"on": r"sub\s?on|sostin|entrato", "off": r"sub\s?off|sostout|uscito", "Y": r"yel|yellow card|booked|cartellinogiallo|ammonizione", "R": r"sent\s?off|red card|cartellinorosso|espulsione|doppiogiallo"}


def edition(lang: str, title: str) -> tuple[str, int] | None:
    if lang == "en":
        for rx, code in TITLES_EN:
            if re.search(rx, title):
                return code, int(re.search(r"\d{4}", title).group()) - (code != "WOR.IC")
        return cup.edition(title)
    code = next((c for rx, c in TITLES_IT if re.search(rx, title)), None)
    m = re.search(r"\d{4}", title)
    return (code, int(m.group())) if code and m else None


def _marks(rest: str, kind: str) -> list[tuple[int | None, str]]:
    """The minutes of a sign («{{suboff|73}}»), None when the sign has none; with the raw arguments."""
    out = []
    for m in re.finditer(rf"\{{\{{\s*(?:{MARK[kind]})\s*(\|[^{{}}]*)?\}}\}}", rest, re.IGNORECASE):
        args = [x.strip() for x in (m.group(1) or "").strip("|").split("|")]
        if kind == "R" and len(args) > 1 and args[0] in ("0", "1", "2"):
            args = [args[1]]                           # {{sent off|2|88}}: how many yellows, then the minute
        n = [int(x) for a in args for x in re.findall(r"^\d{1,3}", a)]
        out += [(x, m.group()) for x in (n if kind == "Y" else n[:1])] or [(None, m.group())]
    return out


def cells(line: str) -> list[str]:
    """The cells of «|a||b||c», never cut inside a template or a link."""
    out, d, i = [], 0, 1
    for m in re.finditer(r"\{\{|\}\}|\[\[|\]\]|\|\|", line[1:]):
        g = m.group()
        if g == "||" and d <= 0:
            out.append(line[i:m.start() + 1])
            i = m.end() + 1
        elif g != "||":
            d += 1 if g in ("{{", "[[") else -1
    return [ATTR.sub("", x) for x in [*out, line[i:]]]


def player(line: str) -> dict | None:
    """A row of a line-up: the cells before the name are the position and the number, in any order, one of them at least or both blank."""
    if not line.startswith("|") or line.startswith(("|-", "|}", "|+")):
        return None
    cs = cells(re.sub(r"\{\{\s*ill\s*\|\s*([^{}|]+)[^{}]*\}\}", r"\1", cup.REF.sub("", line), flags=re.IGNORECASE))
    pos = number = None
    k = 0
    for c in cs[:-1]:
        t = cup.plain(re.sub(r"\{\{\s*nbsp\s*\}\}|&nbsp;", " ", c)).strip()
        if POSITION.match(t) and pos is None and not re.search(r"\{\{\s*(?:flag|bandiera|fb)", c, re.IGNORECASE):
            pos = t.rstrip(".")
        elif (n := NUMBER.match(t)) and number is None:
            number = int(n.group(1)) or None
        elif not BLANK.match(t) or re.search(r"\{\{\s*(?!nbsp)|\[\[", c):
            break
        k += 1
    if not k or k > 3:
        return None
    rest = "||".join(cs[k:])
    first = re.sub(r"\{\{[^{}]*\}\}", "", re.sub(r"\{\{[^{}]*\}\}", "", cs[k]))      # flags and signs, also one inside the other
    first = re.sub(r"\[\[(?:File|Image|Immagine|Captain|Capitano)[^\]]*\]\]", "", first, flags=re.IGNORECASE)
    ln = cup.LINK.search(first)
    name = re.sub(r"\s*\((?:c|cap|capt|captain|gk)\.?\)?\s*$|\(\s*\)|[*†‡]", "", cup.plain(ln.group() if ln else first), flags=re.IGNORECASE).strip(" ,;")
    if len(re.sub(r"[\W\d_]", "", name)) < 2 or not (pos or number or ln):
        return None
    on, off = _marks(rest, "on"), _marks(rest, "off")
    reds = [(at, "Y2" if re.search(r"\|\s*2\s*\||doppiogiallo", raw, re.IGNORECASE) else "R") for at, raw in _marks(rest, "R")]
    return {"pos": pos, "number": number, "link": cup.title(ln.group(1)) if ln and not ln.group(1).startswith(":") else None, "name": name, "captain": bool(CAPTAIN.search(rest)) or None,
            "on": on[0][0] if on else None, "came_on": bool(on), "off": off[0][0] if off else None, "went_off": bool(off), "cards": [(at, "Y") for at, _ in _marks(rest, "Y")] + reds}


def tables(text: str) -> list[dict]:
    """[{start, bench, coach}] of a stretch of wikitext, one for each innermost table with players."""
    out, cur = [], None
    for raw in re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).splitlines():
        line = raw.strip()
        if line.startswith(("{|", "|}")) or re.match(r"^=+.*=+$", line):
            if cur and cur["start"]:
                out.append(cur)
            cur = {"start": [], "bench": [], "coach": None, "part": "start"}
            continue
        if cur is None:
            continue
        if cur["part"] != "coach" and (p := player(line)):
            cur["bench" if cur["part"] == "bench" else "start"].append(p)
            continue
        head = cup.REF.sub("", line)
        if COACH.search(re.sub(r"\([^)]*\)", "", head)) and not re.search(r"assistant", head, re.IGNORECASE) and cur["start"]:
            cur["part"] = "coach"
            head = re.sub(r"\[\[[^\]|]*(?:manager|allenatore|coach)[^\]]*\]\]", "", head, flags=re.IGNORECASE)
        elif BENCH.search(head) and cur["start"]:
            cur["part"] = "bench"
            continue
        k = cup.LINK.search(re.sub(r"\{\{[^{}]*\}\}", "", head)) if cur["part"] == "coach" and cur["coach"] is None else None
        if k and not re.match(r"(File|Image|Immagine|Man of|Assistant|Fourth)", k.group(1)):
            cur["coach"] = cup.title(k.group(1))
    if cur and cur["start"]:
        out.append(cur)
    return out


def orient(goals: list[list[dict]], sides: list[dict]) -> str:
    """`same`, `swapped`, `mixed` or `unknown`: where the scorers stand compared with the order of the box."""
    last = lambda name: (clubs.norm(name or "").split() or [None])[-1]
    links = [{p["link"] for p in [*s["start"], *s["bench"]] if p["link"]} for s in sides]
    names = [{last(p["name"]) for p in [*s["start"], *s["bench"]]} for s in sides]
    same = other = 0
    for s, side in enumerate(goals):
        for g in side:
            own = s if g["kind"] != "o" else 1 - s
            by = links if any(g["link"] in x for x in links) else names            # the article first: two namesakes can face each other
            who = g["link"] if by is links else last(g["name"])
            same += who in by[own] and who not in by[1 - own]
            other += who in by[1 - own] and who not in by[own]
    return "unknown" if same == other == 0 else "same" if not other else "swapped" if not same else "mixed"


def boxes(lang: str, text: str) -> list[dict]:
    """The matches of an article in order, each with the stretch of text that follows its box."""
    t = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    if lang == "en":
        found = [m for m in cup.parse(t)[0]]
    else:
        found = []
        for a, b in _templates(t, "{{Incontro di club"):
            for m in club.incontri(t[a:b]):
                found.append({**m, "pos": a})
    found.sort(key=lambda m: m["pos"])
    for m, nxt in zip(found, [*(x["pos"] for x in found), len(t)][1:], strict=True):
        m["after"] = t[m["pos"]:nxt]
    return found


def read(lang: str, text: str) -> list[dict]:
    """The matches with two full sides, told in the order of the box."""
    out = []
    for m in boxes(lang, text):
        full = [s for s in tables(m.pop("after")) if len(s["start"]) == 11]
        if len(full) < 2 or not m["score"]:
            continue
        way = orient(m["goals"], full[:2])
        out.append({**m, "way": way, "sides": full[1::-1] if way == "swapped" else full[:2]})
    return out


def articles(lang: str) -> list[tuple[str, str, str, int, str]]:
    """(title asked, final title, competition, first year, text)"""
    out, seen = [], set()
    for name in COLLECTIONS[lang]:
        p = Pages(name, lang)
        for asked, (final, revid, _sha) in sorted(p.refs.items()):
            e = edition(lang, final)
            if e and revid not in seen:
                seen.add(revid)
                out.append((asked, final, *e, p.text(asked)))
    return out


def load(con, reg: Register) -> dict:
    return {lang: load_lang(con, reg, lang) for lang in COLLECTIONS}


def load_lang(con, reg: Register, lang: str) -> dict:
    src, items, stats = SOURCES[lang], Items(lang), Counter()
    b = Batch(src)
    for name in COLLECTIONS[lang]:
        b.docs |= {d["doc"]: d for d in Pages(name, lang).documents(src)}
    seen: dict[tuple, bool] = {}
    where = {c.code: c.country for c in comps.COMPS}
    where = {k: {"England": "United Kingdom"}.get(v, v) for k, v in where.items() if v not in ("Europe", "World")}

    def team(article: str | None, name: str, comp: str) -> str:
        q = items.get(article) if article else None
        q = q if q in clubs.load() or q in clubs.same() else None
        q = q or (clubs.linked(None, name, where[comp], None, src) if comp in where else None) or clubs.linked(None, name, None, None, src)
        x = clubs.load().get(q or "", {})
        return reg.team(name=name or article, qid=q, tm=x.get("tm"), key=f"{lang}:{article or name}", country=x.get("country"))

    def person(link: str | None, name: str, whose: str, season: str) -> str:
        return reg.person(name=re.sub(r"\s*\([^)]*\)$", "", link) if link else name, qid=items.get(link) if link else None, key=(f"{lang}wiki", link or f"{whose}|{season}|{name}"), evidence=f"{lang}.wikipedia link")

    for asked, _final, comp, y, text in articles(lang):
        for m in read(lang, text):
            stats[m["way"]] += 1
            if m["way"] == "mixed" or not isinstance(m["date"], date):
                stats["left out"] += 1
                continue
            h, a = team(m["home"], m["home_name"], comp), team(m["away"], m["away_name"], comp)
            y0 = y - (m["date"] < date(y, 6, 15))       # «2022 Supercopa de España» was played in January: the season is 2021/22
            season = str(m["date"].year) if comp in comps.YEARLY else comps.label(comp, y0)
            key = f"{comp}|{m['date']}|{m['home_name']}|{m['away_name']}"
            if key in seen:
                stats["told twice"] += 1
                continue
            seen[key] = True
            ok = m["clean"] and [len(g) for g in m["goals"]] == list(m["score"])
            b.add("match", key=key, doc=f"{lang}:{asked}", comp=comp, season=season, round=m["round"], date=m["date"], home_id=h, away_id=a, home_name=m["home"] or m["home_name"], away_name=m["away"] or m["away_name"],
                  hs=m["score"][0], a_s=m["score"][1], aet=m["aet"], pen_h=m["pens"][0] if m["pens"] else None, pen_a=m["pens"][1] if m["pens"] else None, status="played", venue=m["venue"], referee=m["referee"],
                  attendance=m["attendance"], coach_h=m["sides"][0]["coach"], coach_a=m["sides"][1]["coach"], goals_told="complete" if ok else "incomplete" if sum(map(len, m["goals"])) else "none", lineup_told="complete")
            i = 0
            for s, side in enumerate(m["goals"]):
                for g in side:
                    i += 1
                    b.add("goal", key=key, n=i, side=s, person_id=person(g["link"], g["name"], a if (s == 0) == (g["kind"] == "o") else h, season), name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])
            for s, side in enumerate(m["sides"]):
                told = any(p["came_on"] or p["went_off"] for p in [*side["start"], *side["bench"]])
                for role in ("start", "bench"):
                    for p in side[role]:
                        pid = person(p["link"], p["name"], (h, a)[s], season)
                        b.add("lineup", key=key, side=s, person_id=pid, name=p["name"], role=role, number=p["number"], position=p["pos"], captain=p["captain"], on_min=p["on"], off_min=p["off"],
                              used=True if role == "start" or p["came_on"] else False if told else None)
                        for at, kind in p["cards"]:
                            b.add("card", key=key, side=s, person_id=pid, name=p["name"], kind=kind, minute=at)
    return {**b.write(con), **stats}


def wanted(lang: str) -> list[str]:
    """Every article a match with line-ups links to: what items_<lang>.json must know."""
    out: set[str] = set()
    for _asked, _final, _comp, _y, text in articles(lang):
        for m in read(lang, text):
            out |= {x for x in (m["home"], m["away"]) if x} | {g["link"] for side in m["goals"] for g in side if g["link"]} | {p["link"] for s in m["sides"] for p in [*s["start"], *s["bench"]] if p["link"]}
    return sorted(out)
