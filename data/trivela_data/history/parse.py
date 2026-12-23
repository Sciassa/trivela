"""One season article of a club -> its matches, goal by goal (`{{Incontro di club}}` of the Italian Wikipedia).

Only what the template states is read: date, round, sides, score, extra time, shoot-out, city, ground, referee,
attendance and the scorers with minute, penalty and own goal. A goal is attributed to a player only when the row says
so without interpretation; anything else is kept as an `issue` of the match, never guessed.
"""

from __future__ import annotations

import re

from ..wp_euro import _templates

MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
_BR = re.compile(r"<\s*[/\\]?\s*br\s*[/\\]?\s*/?\s*>|\n", re.I)
_GOAL = re.compile(r"\{\{\s*(?:goal|gol)\s*(\|[^{}]*)?\}\}", re.I)
_LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]*))?\]\]")
_REF = re.compile(r"<ref[^>/]*/>|<ref.*?</ref>", re.S | re.I)


def fields(body: str) -> dict[str, str]:
    """The named fields of a template body, splitting only on the pipes of its own level."""
    out, depth, buf, i = [], 0, "", 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["):
            depth, buf, i = depth + 1, buf + two, i + 2
        elif two in ("}}", "]]"):
            depth, buf, i = depth - 1, buf + two, i + 2
        elif body[i] == "|" and depth == 0:
            out.append(buf)
            buf, i = "", i + 1
        else:
            buf, i = buf + body[i], i + 1
    named = {}
    for f in [*out, buf][1:]:
        k, eq, v = f.partition("=")
        if eq:
            named[" ".join(k.split()).lower()] = v.strip()
    return named


def plain(s: str) -> str:
    """Wikitext -> visible text."""
    s = _REF.sub("", s or "")
    s = _LINK.sub(lambda m: m.group(2) if m.group(2) else m.group(1), s)
    s = re.sub(r"\{\{\s*formatnum:\s*([^{}]*)\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{\s*Calcio ([^{}|]+)(?:\|[^{}]*)?\}\}", r"\1", s)      # {{Calcio Fiorentina|BD|2001}}: a club by template
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"<[^>]+>", " ", s).replace("&nbsp;", " ").replace("'''", "").replace("''", "")
    return " ".join(s.split())


def target(s: str) -> str | None:
    """The article a field links to (first letter upper, underscores as spaces)."""
    m = _LINK.search(_REF.sub("", s or ""))
    if not m or m.group(1).startswith((":", "File:", "Immagine:")):
        return None
    t = " ".join(m.group(1).split("#")[0].replace("_", " ").split())
    return t[:1].upper() + t[1:] if t else None


def iso_date(day_month: str, year: str) -> str | None:
    m = re.match(r"(\d{1,2})\s*(?:º|°|o)?\s+([a-zà]+)", plain(day_month).lower())
    y = re.search(r"\d{4}", year or "") or re.search(r"\d{4}", day_month or "")
    if not m or not y or m.group(2) not in MONTHS:
        return None
    return f"{y.group(0)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"


def _minutes(args: str) -> tuple[list[dict], bool]:
    """The goals of one `{{Goal|minute|type|minute|type}}`; False when the arguments leave a doubt."""
    parts = [p.strip() for p in (args or "").lstrip("|").split("|")]
    goals, sure, i = [], True, 0
    while i < len(parts):
        minute, kind = parts[i], (parts[i + 1] if i + 1 < len(parts) else "").lower().strip(" .()")
        i += 2
        if not minute and not kind:
            continue
        m = re.match(r"^(\d{1,3})(?:\s*\+\s*(\d{1,2}))?\s*['’′]?$", minute)
        g = {"m": int(m.group(1)) if m else None}
        if m and m.group(2):
            g["x"] = int(m.group(2))
        if minute and not m and minute not in ("?", "-", "–", "..", "..."):
            sure = False
        if kind in ("rig", "pen", "r", "rigore"):
            g["pen"] = 1
        elif kind in ("aut", "ag", "a", "autogol", "autorete"):
            g["og"] = 1
        elif kind:
            sure = False
        goals.append(g)
    return goals, sure


def scorers(field: str) -> tuple[list[dict], list[str]]:
    """The goals of one side: [{who, text, m, x?, pen?, og?}] and what could not be read for sure."""
    out: list[dict] = []
    issues: list[str] = []
    for seg in _BR.split(_REF.sub("", field or "")):
        toks: list[tuple[str, object]] = []
        pos = 0
        for m in _GOAL.finditer(seg):
            toks += [("p", seg[pos:m.start()]), ("g", _minutes(m.group(1) or ""))]
            pos = m.end()
        toks.append(("p", seg[pos:]))
        people = [(target(t), plain(t).strip(" ,;.-–:()")) for k, t in toks if k == "p" and plain(t).strip(" ,;.-–:()'")]
        goals = [t for k, t in toks if k == "g"]
        if not people and not goals:
            continue
        if len(people) != 1 or not goals or len(_LINK.findall(seg)) > 1:
            issues.append(f"riga non leggibile: {plain(seg) or seg.strip()[:60]}")
            continue
        who, text = people[0]
        for gs, sure in goals:
            if not sure:
                issues.append(f"minuto o tipo non chiaro: {text}")
            out += [{"who": who, "text": text, **g} for g in gs]
    return out, issues


def _int(s: str) -> int | None:
    m = re.match(r"^\s*(\d{1,2})\b", plain(s))
    return int(m.group(1)) if m else None


def matches(text: str) -> list[dict]:
    """Every match of an article, in its order, with the headings it stands under."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    heads = [(m.start(), len(m.group(1)), plain(m.group(2))) for m in re.finditer(r"^(=+)\s*(.*?)\s*\1\s*$", text, re.M)]
    see = [(m.start(), m.group(1).strip()) for m in re.finditer(r"\{\{\s*(?:vedi anche|torna a)\s*\|([^|{}]+)", text, re.I)]
    out = []
    for a, b in _templates(text, "{{Incontro di club"):
        path: dict[int, str] = {}
        start: dict[int, int] = {}
        for at, lvl, name in heads:
            if at > a:
                break
            path = {k: v for k, v in path.items() if k < lvl} | {lvl: name}
            start = {k: v for k, v in start.items() if k < lvl} | {lvl: at}
        section = min((v for k, v in start.items() if k > 2), default=start.get(2, 0))    # the competition's own section
        points = [t for at, t in see if section < at < a]
        f = fields(text[a + 2:b - 2])
        if f.get("sport", "calcio").lower() != "calcio" or not plain(f.get("squadra 1", "")):
            continue                                        # an empty template (a rest day of a three-team group)
        g1, i1 = scorers(f.get("marcatori 1", ""))
        g2, i2 = scorers(f.get("marcatori 2", ""))
        issues = i1 + i2
        s1, s2 = _int(f.get("punteggio 1", "")), _int(f.get("punteggio 2", ""))
        raw = f"{plain(f.get('punteggio 1', ''))}|{plain(f.get('punteggio 2', ''))}"
        m = {"heads": [path[k] for k in sorted(path) if k > 1 and path[k] not in ("Risultati", "Stagione")], "date": iso_date(f.get("giornomese", ""), f.get("anno", "")),
             "round": plain(f.get("turno", "")), "home": plain(f["squadra 1"]), "away": plain(f.get("squadra 2", "")),
             "score": [s1, s2] if s1 is not None and s2 is not None else None, "goals": [g1, g2], "issues": issues, "side_issues": [len(i1), len(i2)],
             "see": points[-1] if points else None}
        if not re.fullmatch(r"\d+\|\d+", raw):
            m["raw_score"] = raw
        if plain(f.get("supplementari", "")).lower() not in ("", "no"):
            m["aet"] = 1
        p1, p2 = _int(f.get("puntitiriextra 1", "")), _int(f.get("puntitiriextra 2", ""))
        if p1 is not None and p2 is not None:
            m["pens"] = [p1, p2]
        for key, name in (("città", "city"), ("stadio", "ground"), ("arbitro", "referee"), ("note", "note")):
            if plain(f.get(key, "")):
                m[name] = plain(f[key])
        if target(f.get("arbitro", "")):
            m["referee_link"] = target(f["arbitro"])
        att = re.sub(r"\D", "", plain(f.get("spettatori", "")).split("(")[0])
        if att:
            m["att"] = int(att)
        out.append(m)
    return out


def league(text: str) -> list[str]:
    """The championship the infobox of the article names («[[Serie B 1934-1935|Serie B]]»): [article, label]."""
    m = re.search(r"\n\s*\|\s*campionato\s*1?\s*=\s*([^\n]*)", text, re.I)
    return [x for x in (target(m.group(1)), plain(m.group(1))) if x] if m else []
