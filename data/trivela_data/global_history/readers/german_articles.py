"""Season articles of the German Wikipedia: the German championship 1903–1963, the cup, the European and world club cups. The results of every
round, and for the finals a box with both elevens, changes, scorers, cards, coaches and referee.

Rules
- Scores are always told from the side of the first club; the return leg too, checked against the aggregate (cup_articles.parse).
- «4:3 i. E.» is a shoot-out, never the score. A match that was not played has no score and is left out.
- A side is read only when it has exactly eleven starters. The running score says who scored; a list with a hole is `incomplete`.
- A scorer is written with his surname: he is the man of his own side with that name, when there is only one.
- A result without a day adds a match only in the German competitions, and only when nobody else tells of those two clubs in that season; otherwise it
  can confirm a match, never add one: the European lists often link the club of today (Spora is not Racing Union), and some rows are aggregates.
- On neutral ground the order of the clubs means nothing: a match told in the other order, with the same score, is written as the others write it.
- A day without its year is completed only in the championship, always played in the spring that closes the season; elsewhere it stays unknown.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date

from ...wp_euro import _templates
from .. import clubs, comps
from ..store import Batch, Register
from ..wiki import Items, Pages
from . import cup_articles as cup

SOURCE = "wikipedia_de"
TITLES = ((r"^Deutsche Fußballmeisterschaft ", "GER.CH"), (r"^Tschammerpokal ", "GER.CUP"), (r"^DFB-Pokal(?:-Finale)? ", "GER.CUP"), (r"^(?:Finale des )?Europapokals? der Landesmeister ", "EUR.EC"),
          (r"^UEFA[ -]Champions[ -]League(?:-Finale)? ", "EUR.UCL"), (r"^Europapokal der Pokalsieger ", "EUR.CWC"), (r"^UEFA-Pokal ", "EUR.UC"), (r"^UEFA Europa League ", "EUR.UEL"),
          (r"^UEFA (?:Europa )?Conference League ", "EUR.UECL"), (r"^Messestädte-Pokal ", "EUR.FC"), (r"^UEFA Super Cup ", "EUR.SC"), (r"^FIFA-Klub-Weltmeisterschaft ", "WOR.CWC"))
MONTHS = {m: i for i, m in enumerate(("januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"), 1)}
SHOOT = r"\s*(?:i\.?|n\.?|nach|im)\s*E(?:\b|lf)"
OWN = re.compile(r"Eigentor|\bET\b", re.IGNORECASE)
PEN = re.compile(r"elfmeter|Strafsto|\b[FH]E\b|\b11\s?m\b", re.IGNORECASE)
CAPTAIN = re.compile("©")
AT = re.compile(r"(\d{1,3})\s*\.?\s*(?:\+\s*(\d{1,2}))?\s*['’]?\.?")


def edition(title: str) -> tuple[str, int] | None:
    comp = next((c for rx, c in TITLES if re.search(rx, title)), None)
    m = re.search(r"\b(\d{4})(/\d\d)?", title)
    if not comp or not m or re.search(r"Frauen|Junior|\bU\d\d", title):
        return None
    y = int(m.group(1))
    # «Finale 2012» closes 2011/12; the Tschammerpokal of a year was played from the summer to the winter: it is the season that starts there
    return comp, y - (not m.group(2) and comp not in comps.YEARLY and not title.startswith("Tschammerpokal"))


def day(s: str, y: int | None = None) -> date | None:
    """`y`: the year to use when the text has none."""
    p = cup.plain(re.sub(r"\{\{0\}\}", "", s or ""))
    if m := re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})?", p):
        d, mo, yy = int(m.group(1)), int(m.group(2)), m.group(3)
    elif m := re.search(r"(\d{1,2})\.\s*([A-Za-zä]+)\s*(\d{4})?", p):
        d, mo, yy = int(m.group(1)), MONTHS.get(m.group(2).lower(), 0), m.group(3)
    else:
        return None
    try:
        return date(int(yy or y or 0), mo, d)
    except ValueError:
        return None


def result(s: str) -> dict | None:
    """{score, pens, aet, ht, status} of «1:1 n. V. (1:1, 0:0) (2:4 i. E.)», None when there is no score."""
    p = cup.plain(s)
    kicks = re.search(r"(\d{1,2})\s*:\s*(\d{1,2})" + SHOOT, p)
    rest = p[:kicks.start()] + " " + p[kicks.end():] if kicks else p
    found = re.search(r"(?<![\d:])(\d{1,2})\s*:\s*(\d{1,2})(?![\d:])", rest)
    if not found:
        return None
    inside = re.search(r"\(([\d:,; ]+)\)", rest[found.end():])
    ht = cup.score(re.split(r"[,;]", inside.group(1))[-1]) if inside else None
    status = "awarded" if re.search(r"Wertung|gewertet|kampflos|w\.\s?o\.|am grünen Tisch", p, re.IGNORECASE) else "abandoned" if re.search(r"abgebr|Abbruch", p, re.IGNORECASE) else "void" if re.search(r"annull", p, re.IGNORECASE) else "played"
    sc = (int(found.group(1)), int(found.group(2)))
    return {"score": sc, "pens": (int(kicks.group(1)), int(kicks.group(2))) if kicks and sc[0] == sc[1] else None, "aet": bool(kicks or re.search(r"n\.\s?V|Verl", p)) or None,
            "ht": ht if ht and ht[0] <= sc[0] and ht[1] <= sc[1] else None, "status": status}


def split(s: str) -> list[str]:
    """The items of a list, cut at commas, semicolons and spaced dashes outside links, templates and brackets."""
    out, d, i, k = [], 0, 0, 0
    while k < len(s):
        two = s[k:k + 2]
        if two in ("[[", "{{"):
            d, k = d + 1, k + 2
            continue
        if two in ("]]", "}}"):
            d, k = d - 1, k + 2
            continue
        c = s[k]
        d += (c == "(") - (c == ")")
        if d == 0 and (c in ",;" or (c in "–—−-" and s[k + 1:k + 2] in (" ", "[") and s[k - 1:k] in (" ", "]", ")", "}"))):
            out.append(s[i:k])
            i = k + 1
        elif d == 0 and c == ")" and re.match(r"\s*\[\[", s[k + 1:]):      # «(62. [[B]]) [[C]]»: a comma is missing
            out.append(s[i:k + 1])
            i = k + 1
        k += 1
    return [x.strip() for x in [*out, s[i:]] if x.strip()]


def _who(s: str) -> dict | None:
    bare = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    ln = cup.LINK.search(bare)
    name = " ".join(re.sub(r"[*†©]|\d+$", "", cup.plain(ln.group() if ln else bare)).split()).strip(" .,;:")
    return {"name": name, "link": cup.title(ln.group(1)) if ln else None, "captain": bool(CAPTAIN.search(s)) or None, "on": None, "off": None, "came_on": False} if len(re.sub(r"[\W\d_]", "", name)) > 1 else None


def _brackets(s: str) -> tuple[str, list[str]]:
    """(text outside round brackets, what each outer pair holds); the brackets of a link do not count."""
    out, inner, d, deep, start = "", [], 0, 0, 0
    k = 0
    while k < len(s):
        two = s[k:k + 2]
        if two in ("[[", "{{", "]]", "}}"):
            deep += 1 if two in ("[[", "{{") else -1
            out += two if d == 0 else ""
            k += 2
            continue
        c = s[k]
        if c == "(" and not deep:
            d += 1
            start = k + 1 if d == 1 else start
        elif c == ")" and not deep and d:
            d -= 1
            if d == 0:
                inner.append(s[start:k])
        elif d == 0:
            out += c
        k += 1
    return out, inner


def side(s: str) -> dict:
    """{start, bench}: «[[A]] (67. [[B]] (80. [[C]])), …»; the men who came on are the only bench these boxes tell."""
    start, bench = [], []

    def enter(text: str, before: dict) -> None:
        for x in split(text):
            head, deeper = _brackets(x)
            bare = re.sub(r"\{\{\s*(?:Einwechslung|Auswechslung)[^{}|]*\|?\s*(\d*)[^{}]*\}\}", r"\1", head).strip()
            m = re.match(r"(?:ab\s+)?" + AT.pattern + r"\s*(?=[^\s\d+'’.])", bare)
            p = _who(bare[m.end():]) if m else None
            if not p:
                continue
            p["on"], p["came_on"] = int(m.group(1)), True
            before["off"] = p["on"]
            bench.append(p)
            for y in deeper:
                enter(y, p)
            before = p

    s = re.sub(r"\{\{\s*Kapitän[^{}]*\}\}", "©", re.sub(r"<!--.*?-->|<br\s*/?>", " ", cup.REF.sub("", s or ""), flags=re.DOTALL).replace("&nbsp;", " "), flags=re.IGNORECASE)
    for x in split(re.sub(r"\{\{\s*nowrap\s*\|([^{}]*)\}\}", r"\1", s, flags=re.IGNORECASE)):
        head, inner = _brackets(x)
        p = _who(head)
        if p:
            start.append(p)
            for y in inner:
                enter(y, p)
    return {"start": start, "bench": bench}


def find(shown: str, men: list[dict]) -> dict | None:
    """The only man of a side whose name, or last words of the name, is the one shown."""
    n = clubs.norm(shown)
    for same in (lambda a: a == n, lambda a: a.endswith(" " + n), lambda a: a.split()[-1:] == n.split()[-1:] and a[:1] == n[:1]):
        got = [p for p in men if n and any(same(clubs.norm(re.sub(r"\s*\([^)]*\)$", "", a))) for a in (p["name"], p["link"] or p["name"]))]
        if len(got) == 1:
            return got[0]
        if got:
            return None
    return None


def goals(f: dict, sc: tuple[int, int], sides: list[dict]) -> tuple[list[list[dict]], bool]:
    out, at, clean, got = [[], []], (0, 0), True, []
    for line in re.split(r"<br\s*/?\s*>|\n|,\s*(?=\d{1,2}:\d{1,2}\s+[^\W\d_])", "<br>".join(cup.REF.sub("", f.get(k, "")) for k in ("heim tore", "gast tore", "tore"))):
        text = cup.plain(line)
        m = re.search(r"(\d{1,2})\s*:\s*(\d{1,2})\s*(.*)", text)
        if m:
            got.append(((int(m.group(1)), int(m.group(2))), m.group(3)))
        elif re.search(r"[^\W\d_]{3}", text):
            clean = False
    for now, text in sorted(got, key=lambda x: sum(x[0])):
        s = 0 if now == (at[0] + 1, at[1]) else 1 if now == (at[0], at[1] + 1) else None
        name = re.split(r"\(|\d", text)[0].strip(" ,.–-")
        if s is None or len(name) < 2:
            clean = False
            if s is None:
                continue
        at = now
        t = re.search(r"\(\D{0,12}?" + AT.pattern, text)
        kind = "o" if OWN.search(text) else "p" if PEN.search(text) else ""
        own = sides[s if kind != "o" else 1 - s]
        p = find(name, [*own["start"], *own["bench"]])
        if name:
            out[s].append({"link": p["link"] if p else None, "name": p["name"] if p else name, "minute": int(t.group(1)) if t else None, "added": int(t.group(2)) if t and t.group(2) else None, "kind": kind})
    return out, clean and at == sc


def cards(f: dict, sides: list[dict]) -> list[tuple[int, dict, str, int | None]]:
    out = []
    for s, who in enumerate(("heim", "gast")):
        for k, field in (("Y", "gelbe karten"), ("Y2", "gelb-rote karten"), ("R", "rote karten")):
            for x in split(f.get(f"{who} {field}", "")):
                head, inner = _brackets(cup.plain(x))
                p = find(head, [*sides[s]["start"], *sides[s]["bench"]])
                m = AT.search(inner[0]) if inner else None
                if p:
                    out.append((s, p, k, int(m.group(1)) if m else None))
    return out


def parse(text: str, comp: str, y: int) -> tuple[list[dict], list[dict]]:
    """(boxes, results) of an article, each with the title of its section."""
    t = re.sub(r"<!--.*?-->", lambda m: " " * len(m.group()), text, flags=re.DOTALL)
    heads = [(m.start(), len(m.group(1)), cup.plain(m.group(2))) for m in re.finditer(r"^(=+)\s*(.*?)\s*=+\s*$", t, re.MULTILINE)]

    def where(pos: int) -> tuple[str | None, bool]:
        path: list[tuple[int, str]] = []
        for p, n, name in heads:
            if p > pos:
                break
            path = [x for x in path if x[0] < n] + [(n, name)]
        return path[-1][1] if path else None, any(re.search(r"Qualifikation|Play-?off", n, re.IGNORECASE) for _, n in path)

    box, only = [], []
    for name in ("{{Fußball Gruppenspiel", "{{Fußballspiel national"):
        for a, b in _templates(t, name):
            f = cup.fields(t[a + 2:b - 2])[1]
            r = result(f.get("ergebnis", ""))
            if not r or not f.get("heim name") or not f.get("gast name"):
                continue
            sides = [side(f.get("heim spieler", "")), side(f.get("gast spieler", ""))]
            g, clean = goals(f, r["score"], sides)
            rnd, q = where(a)
            box.append({**r, "pos": a, "round": rnd, "q": q, "date": day(f.get("datum", "")), "home": cup.link(f["heim name"]), "away": cup.link(f["gast name"]), "home_name": cup.plain(f["heim name"]), "away_name": cup.plain(f["gast name"]),
                        "goals": g, "clean": clean, "sides": sides, "full": all(len(s["start"]) == 11 for s in sides), "cards": cards(f, sides), "referee": cup.plain(re.sub(r"\{\{[^{}]*\}\}", "", f.get("schiedsrichter", ""))).split(" (")[0] or None,
                        "attendance": cup.number(f.get("zuschauer", "")), "venue": cup.plain(f.get("ort", "") or f.get("stadion", "")) or None, "coach": [cup.link(f.get(k, "")) for k in ("heim trainer", "gast trainer")]})
    for a, b in _templates(t, "{{OneLegResult"):
        f = cup.fields(t[a + 2:b - 2])[1]
        r = result(str(f.get(3, "")))
        if r and f.get(1) and f.get(4):
            rnd, q = where(a)
            only.append({**r, "pos": a, "round": rnd, "q": q, "date": day(str(f.get(6, "")), y + 1 if comp == "GER.CH" else None), "leg": None, "venue": cup.plain(str(f.get(9, ""))) or None,
                         "home": cup.link(str(f[1])), "away": cup.link(str(f[4])), "home_name": cup.plain(str(f[1])), "away_name": cup.plain(str(f[4]))})
    for m in cup.parse(t)[1]:
        if m["leg"]:
            rnd, q = where(m["pos"])
            only.append({**m, "round": rnd, "q": q, "date": None, "venue": None, "pens": None, "aet": None, "ht": None, "status": "played"})
    return box, only


def reserve(article: str | None, name: str) -> str | None:
    """The name of the second team when the lists link it to the article of the club: «[[VfB Stuttgart]] (A)». «(II)» is a division, not a team."""
    if not re.search(r"\((?:A|Am\.?|Amateure)\)$|\b(?:Amateure|Am(?:at)?\.|II)$", name) or re.search(r"\bII\b|Amateure", article or ""):
        return None
    return re.sub(r"\s*\([^)]*\)$", "", article or re.sub(r"\s*(?:\((?:A|Am\.?|Amateure)\)|Amateure|Am(?:at)?\.|II)$", "", name)) + " II"


def place(m: tuple, day: date | None, known: list[tuple], german: bool) -> str:
    """What to do with (home, away, score) given the matches already told of these two clubs in that season, as (home, away, score, day):
    «keep», «turn» (the same match in the other order) or «drop»."""
    h, a, sc = m
    same = [k for k in known if k[:3] == (h, a, sc)]
    turned = [k for k in known if k[:3] == (a, h, sc[::-1])]
    if day:
        return "turn" if not same and any(k[3] in (None, day) for k in turned) else "keep"
    return "keep" if same else "turn" if turned else "keep" if german and not known else "drop"


def articles() -> list[tuple[str, str, str, int, list[dict], list[dict]]]:
    out, seen = [], set()
    p = Pages("finals_de", "de")
    for asked, (final, revid, _sha) in sorted(p.refs.items()):
        e = edition(final)
        if e and revid not in seen:
            seen.add(revid)
            out.append((asked, final, *e, *parse(p.text(asked), *e)))
    return out


def load(con, reg: Register) -> dict:
    items, b, stats = Items("de"), Batch(SOURCE), Counter()
    b.docs = {d["doc"]: d for d in Pages("finals_de", "de").documents(SOURCE)}
    all_ = articles()
    labels: dict[str, set[str]] = {}
    for *_, box, only in all_:
        for m in (*box, *only):
            for a, n in ((m["home"], m["home_name"]), (m["away"], m["away_name"])):
                if a and items.get(a) and not reserve(a, n):
                    labels.setdefault(n, set()).add(items.get(a))
    teams: dict[tuple, str] = {}

    def team(article: str | None, name: str, comp: str) -> str:
        land = "Germany" if comp.startswith("GER") else None
        if second := reserve(article, name):
            article, name = None, second
        if (article or name, land) not in teams:
            q = items.get(article) if article else next(iter(labels[name])) if len(labels.get(name, ())) == 1 else None
            q = clubs.linked(q, name, land, None, SOURCE)
            x = clubs.known(q)
            teams[article or name, land] = reg.team(name=name or article, qid=q, tm=x.get("tm"), key=f"de:{article or name}", country=x.get("country") or land)
        return teams[article or name, land]

    def person(link: str | None, name: str, whose: str, season: str) -> str:
        return reg.person(name=re.sub(r"\s*\([^)]*\)$", "", link) if link else name, qid=items.get(link) if link else None, key=("dewiki", link or f"{whose}|{season}|{name}"), evidence="de.wikipedia link")

    keys: Counter = Counter()
    boxed: set[tuple] = set()
    known: dict[tuple, list[tuple]] = defaultdict(list)
    for comp, season, h, a, hs, as_, d in con.execute("select comp, season, home_id, away_id, hs, a_s, date from claim.match where hs is not null and (comp like 'GER.%' or comp like 'EUR.%' or comp like 'WOR.%') order by all").fetchall():
        known[comp, season, frozenset((h, a))].append((h, a, (hs, as_), d))
    # first the boxes of every article (the lists tell the same finals again), then the results with a day, then the others
    for turn in ("box", "turned box", "dated", "undated"):
        boxes = turn.endswith("box")
        for asked, _final, comp, y, box, only in all_:
            season = str(y) if comp in comps.YEARLY else comps.label(comp, y)
            for m in box if boxes else [x for x in only if bool(x["date"]) == (turn == "dated")]:
                h, a = team(m["home"], m["home_name"], comp), team(m["away"], m["away_name"], comp)
                if boxes and (turn == "turned box") != (place((h, a, m["score"]), m["date"], known[comp, season, frozenset((h, a))], True) == "turn"):
                    continue
                same = {(comp, y, h, a, m["score"], m["date"]), (comp, y, h, a, m["score"], None)}
                if h == a or same & boxed:
                    stats["told twice" if h != a else "one club"] += 1
                    continue
                if boxes:
                    boxed |= same | ({(comp, y, a, h, m["score"][::-1], m["date"])} if m["date"] else set())
                else:
                    pair = known[comp, season, frozenset((h, a))]
                    do = place((h, a, m["score"]), m["date"], pair, comp.startswith("GER"))
                    stats[f"{turn}: {do}"] += 1
                    if do == "drop":
                        continue
                    if do == "turn":
                        h, a = a, h
                        m = {**m, "home": m["away"], "away": m["home"], "home_name": m["away_name"], "away_name": m["home_name"], **{k: m[k][::-1] if m[k] else None for k in ("score", "pens", "ht")}}
                    pair.append((h, a, m["score"], m["date"]))
                key = f"{comp}|{season}|{m['date'] or ''}|{m['home_name']}|{m['away_name']}|{m['score'][0]}-{m['score'][1]}"
                keys[key] += 1
                key += f"#{keys[key]}" if keys[key] > 1 else ""
                n = sum(map(len, m["goals"])) if boxes else 0
                stats["box"] += boxes
                stats["box without eleven a side"] += boxes and not m["full"]
                b.add("match", key=key, doc=f"de:{asked}", comp=comp, season=season, stage="qualifying" if m["q"] and comp.startswith("EUR") else None, round=m["round"], leg=m.get("leg"), date=m["date"], home_id=h, away_id=a,
                      home_name=reserve(m["home"], m["home_name"]) or m["home"] or m["home_name"], away_name=reserve(m["away"], m["away_name"]) or m["away"] or m["away_name"], hs=m["score"][0], a_s=m["score"][1], ht_h=m["ht"][0] if m["ht"] else None, ht_a=m["ht"][1] if m["ht"] else None, aet=m["aet"],
                      pen_h=m["pens"][0] if m["pens"] else None, pen_a=m["pens"][1] if m["pens"] else None, status=m["status"], venue=m["venue"], referee=m.get("referee"), attendance=m.get("attendance"),
                      coach_h=m["coach"][0] if boxes else None, coach_a=m["coach"][1] if boxes else None, goals_told="complete" if sum(m["score"]) == 0 or (boxes and m["clean"]) else "incomplete" if n else "none",
                      lineup_told="complete" if boxes and m["full"] else "none")
                if not boxes:
                    continue
                i = 0
                for s, gs in enumerate(m["goals"]):
                    for g in gs:
                        i += 1
                        b.add("goal", key=key, n=i, side=s, person_id=person(g["link"], g["name"], a if (s == 0) == (g["kind"] == "o") else h, season), name=g["name"], minute=g["minute"], added=g["added"], kind=g["kind"])
                if not m["full"]:
                    continue
                for s, men in enumerate(m["sides"]):
                    for role in ("start", "bench"):
                        for p in men[role]:
                            b.add("lineup", key=key, side=s, person_id=person(p["link"], p["name"], (h, a)[s], season), name=p["name"], role=role, captain=p["captain"], on_min=p["on"], off_min=p["off"], used=True)
                for s, p, kind, at in m["cards"]:
                    b.add("card", key=key, side=s, person_id=person(p["link"], p["name"], (h, a)[s], season), name=p["name"], kind=kind, minute=at)
    return {**b.write(con), **stats}


def wanted() -> list[str]:
    """Every article these matches link to: what items_de.json must know."""
    out: set[str] = set()
    for *_, box, only in articles():
        for m in (*box, *only):
            out |= {x for x in (m["home"], m["away"]) if x}
            for s in m.get("sides", ()):
                out |= {p["link"] for p in (*s["start"], *s["bench"]) if p["link"]}
    return sorted(out)
