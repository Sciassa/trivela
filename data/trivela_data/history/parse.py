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


_MINUTE = re.compile(r"^(\d{1,3})\s*['’′]?\s*(?:\+\s*(\d{1,2})?)?\s*['’′]?\s*[!(]*\s*([a-z]*)\W*$")
_PEN, _OWN = ("rig", "pen", "r", "rigore"), ("aut", "ag", "a", "autogol", "autorete")
_NOISE = ("goal", "dts", "gg", "")                          # the template's own name typed again, extra time, golden goal


def _minutes(args: str) -> tuple[list[dict], bool]:
    """The goals of one `{{Goal|minute|type|minute|type}}`; False when the arguments leave a doubt. The arguments are read
    one by one, because articles often drop a separator (`|44|90`, `|44, 90`, `|69 rig.`, `|90'+2`): the number of goals
    is then checked against the score like any other (build.told)."""
    goals: list[dict] = []
    sure = True
    parts = [q.strip().lower() for p in plain(args or "").split("|") for q in (p.split(",") if re.fullmatch(r"[\d\s,]+", p) else [p])]
    for part in parts:
        m = _MINUTE.match(part)
        if m:
            g = {"m": int(m.group(1))}
            if m.group(2):
                g["x"] = int(m.group(2))
            goals.append(g)
            kind = m.group(3)
        elif part in ("?", "-", "–", "..", "..."):
            goals.append({"m": None})
            continue
        else:
            kind = part.strip(" .,:;()'")
        if kind in _NOISE:
            continue
        if kind in _PEN or kind in _OWN:
            if not goals:
                goals.append({"m": None})
            goals[-1]["pen" if kind in _PEN else "og"] = 1
        else:
            sure = False
    return goals or [{"m": None}], sure


def _drop(text: str, start: str) -> str:
    """The text without the templates that open with `start` (footnotes, braces inside included)."""
    out, pos = [], 0
    for a, b in _templates(text, start):
        if a >= pos:
            out.append(text[pos:a])
            pos = b
    return "".join([*out, text[pos:]])


_KIND_LINK = re.compile(r"\[\[\s*(calcio di rigore|autogol|autorete)[^\[\]]*\]\]", re.I)
_AFTER = re.compile(r"(?:<small>|\(|\s)*\b(rig|aut)\b\.?(?:\)|</small>|\s)*", re.I)
_NAME = re.compile(r"[^\W\d_][^\d_|{}\[\]:]{2,40}")


def _segments(field: str) -> list[str]:
    """One text per line of scorers. A line break typed between a goal and its name does not separate them."""
    f = _REF.sub("", field or "")
    for t in ("{{efn", "{{Efn", "{{#tag:ref", "{{#tag:Ref"):
        f = _drop(f, t)
    f = re.sub(r"<s>.*?</s>", "", f, flags=re.S | re.I)
    f = re.sub(r"\[\[\s*goal\s*\|([^\[\]]*)\]\]", lambda m: "{{Goal|" + m.group(1).replace("-", ",") + "}}", f, flags=re.I)
    f = _KIND_LINK.sub(lambda m: " rig. " if m.group(1).lower().startswith("calcio") else " aut. ", f)
    f = re.sub(r"(\}\})\s*\n\s*(\[\[)", lambda m: m.group(1) + " " + m.group(2), f) if re.match(r"\s*\{\{", f) else f
    return _BR.split(f)


def scorers(field: str) -> tuple[list[dict], list[str]]:
    """The goals of one side: [{who, text, m, x?, pen?, og?}] and what could not be read for sure."""
    out: list[dict] = []
    issues: list[str] = []
    for seg in _segments(field):
        if not _GOAL.search(seg) and re.match(r"\s*\d{1,3}\s*['’]", seg):      # «5' e 62' Vialli, 18' rig. Pari»
            seg = re.sub(r"(\d{1,3})\s*['’]\s*(?:(rig|aut)\.)?", lambda m: f"{{{{Goal|{m.group(1)}|{m.group(2) or ''}}}}}", seg)
        toks: list[tuple[str, object]] = []
        pos, loose = 0, False

        def words(t: str) -> None:
            nonlocal loose
            k = _AFTER.search(t)
            if k:                                           # «{{Goal|69}} (rig.)»: of the one goal beside it
                kind, before = k.group(1).lower(), plain(t[:k.start()]).strip(" ,;.-–:()'")
                last = toks[-1] if toks else ("", None)
                # after its goal, or after the name when the goal comes first («{{Goal|52}} Pizarro (rig.)»)
                beside = last[0] == "g" and len(last[1][0]) == 1 and (not before or [x for x, _ in toks].count("g") == 1 or toks[-2][0] == "p")
                if before:
                    words(t[:k.start()])
                if beside:
                    last[1][0][0]["pen" if kind == "rig" else "og"] = 1
                else:
                    toks.append(("k", kind))
                return words(t[k.end():])
            if plain(t).strip(" ,;.-–:()'") not in ("", "e"):
                toks.append(("p", t))
                loose = loose or len(_LINK.findall(t)) > 1

        for m in _GOAL.finditer(seg):
            words(seg[pos:m.start()])
            toks.append(("g", _minutes(m.group(1) or "")))
            if len(toks) > 1 and toks[-2][0] == "k":
                if len(toks[-1][1][0]) == 1:
                    toks[-1][1][0][0]["pen" if toks[-2][1] == "rig" else "og"] = 1
                    del toks[-2]
                else:
                    loose = True
            pos = m.end()
        words(re.sub(r"(?i)\bgoal\s*$", "", seg[pos:]))
        loose = loose or any(k == "k" for k, _ in toks)     # a «rig.» no single goal takes
        toks = [t for t in toks if t[0] != "k"]
        if not toks:
            continue
        shape = "".join(k for k, _ in toks)
        if shape == "p" and _NAME.fullmatch(plain(toks[0][1]).strip(" ,;")) and "tavolino" not in seg.lower():
            toks.append(("g", ([{"m": None}], True)))       # a name with no minute: one goal, if the score agrees
            shape = "pg"
        if loose or not (re.fullmatch(r"(pg+)+", shape) or re.fullmatch(r"(g+p)+", shape)):
            issues.append(f"riga non leggibile: {plain(seg) or seg.strip()[:60]}")
            continue
        who, held = None, []
        for k, t in toks:
            if k == "p":
                who = (target(t), plain(t).strip(" ,;.-–:()"))
            if shape[0] == "p" and k == "g":
                held.append((who, t))
            elif shape[0] == "g":
                if k == "g":
                    held.append((None, t))
                else:
                    held = [(w or who, g) for w, g in held]
        for (link, text), (gs, sure) in held:
            if not sure:
                issues.append(f"minuto o tipo non chiaro: {text}")
            out += [{"who": link, "text": text, **g} for g in gs]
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
        if "tavolino" in f"{f.get('note', '')} {f.get('punteggio 1', '')} {f.get('punteggio 2', '')}".lower():
            m["awarded"] = 1                                # often a template ({{tavolino}}), which plain() drops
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
