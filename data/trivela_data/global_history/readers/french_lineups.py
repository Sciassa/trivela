"""The two sides a French match box writes: «Rousset, Lucas, Croci ({{suboff}}{{subon|75}} Sauzée), …», «J.Janot, K.Mirallas (D.Payet, {{70e}})»,
«A. Gorius – A. Casy, P. Garonnaire – L. Croccignani, …» or one man per line with his number and flag.

Only a list of exactly eleven men is a line-up: ten or twelve names are a slip of the page, and which name is wrong is not known.
Names are mostly surnames: who they are is decided by the squads (`people.Squads.short`), never here."""

from __future__ import annotations

import re

from ..store import Batch
from . import cup_articles as cup
from .german_articles import _brackets

ON = re.compile(r"\{\{\s*(?:subon|entrée|entrée de jeu|remplacement)\s*\|\s*(\d{1,3})", re.IGNORECASE)
OFF = re.compile(r"\{\{\s*(?:suboff|sortie)\s*\|\s*(\d{1,3})", re.IGNORECASE)
AT = re.compile(r"\{\{\s*(\d{1,3})\s*(?:e|re|de)?\s*(?:\|[^{}]*)?\}\}|\b(\d{1,3})\s*(?:e\b|['’′]|min)")
CAPTAIN = re.compile(r"\{\{\s*(?:cap|capitaine|c)\s*[|}]|\(\s*c(?:ap)?\.?\s*\)", re.IGNORECASE)
HALVES = re.compile(r"mi-temps|période", re.IGNORECASE)              # a friendly with two teams, one a half


PLAYER = re.compile(r"\{\{\s*joueur feuille de match\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", re.IGNORECASE)


def _man(m: re.Match) -> str:
    """`{{Joueur feuille de match| {{FRA-d}} [[Daniel Bravo]] | numéro = 7 | sortie = 66 }}` as a line of its own."""
    f = cup.fields("x|" + m.group(1))[1]
    out = str(f.get(1, "")) if not (f.get("prénom") or f.get("nom")) else f"{f.get('prénom', '')} {f.get('nom', '')}"
    for k, t in (("sortie", "suboff"), ("entrée", "subon")):
        if x := re.match(r"\d+", str(f.get(k, ""))):
            out += "{{" + t + "|" + x.group() + "}}"
    return out + "\n"


def _name(s: str) -> dict | None:
    bare = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    ln = next((m for m in cup.LINK.finditer(bare) if not re.match(r":|fichier:|file:|image:", m.group(1).strip(), re.IGNORECASE)), None)
    name = " ".join(re.sub(r"(?<![^\W\d_])\d+(?![^\W\d_])|[*†©'’\"]{2,}|[:;]", " ", cup.plain(ln.group() if ln else bare)).split()).strip(" .,;:-–*'’")
    if len(re.sub(r"[\W\d_]", "", name)) < 2:
        return None
    return {"name": re.sub(r"\.(?=[^\W\d_]{2})", ". ", name), "link": cup.title(ln.group(1)) if ln else None, "captain": bool(CAPTAIN.search(s)) or None, "on": None, "off": None}


def split(s: str) -> list[str]:
    """At commas, semicolons, line breaks and dashes between spaces, outside links, templates and brackets."""
    out, d, i, k = [], 0, 0, 0
    while k < len(s):
        two = s[k:k + 2]
        if two in ("[[", "{{", "]]", "}}"):
            d += 1 if two in ("[[", "{{") else -1
            k += 2
            continue
        c = s[k]
        d += (c == "(") - (c == ")")
        if d <= 0 and (c in ",;\n•" or (c in "-–—" and s[k - 1:k].isspace() and s[k + 1:k + 2].isspace())):
            out.append(s[i:k])
            i = k + 1
        k += 1
    return [x.strip() for x in [*out, s[i:]] if x.strip()]


def side(field: str, bench: str = "") -> dict:
    """{start, bench}; `bench` holds only the men who came on (and, from a list of substitutes, those who stayed there: `on` is None)."""
    s = re.sub(r"<!--.*?-->", "", cup.REF.sub("", field or ""), flags=re.DOTALL).replace("&nbsp;", " ")
    if HALVES.search(s):
        return {"start": [], "bench": []}
    s = re.sub(r"\{\{\s*(?:nowrap|nobr|small|petit)\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", r"\1", s, flags=re.IGNORECASE)
    s, bench = PLAYER.sub(_man, s), PLAYER.sub(_man, bench or "")
    start, came = [], []

    def enter(text: str, before: dict) -> None:
        head, deeper = _brackets(text)
        m = ON.search(head) or AT.search(head)
        at = int(next(g for g in m.groups() if g)) if m else None
        p = next((x for x in map(_name, split(AT.sub(" ", head))) if x), None)
        before["off"] = before["off"] or at
        if p:
            came.append({**p, "on": at})
            for y in deeper:
                enter(y, came[-1])

    for x in split(re.sub(r"<br\s*/?\s*>", "\n", s, flags=re.IGNORECASE)):
        head, inner = _brackets(x)
        p = _name(head)
        if not p:
            continue
        p["off"] = int(m.group(1)) if (m := OFF.search(head)) else None
        start.append(p)
        for y in inner:
            enter(y, p)
    for x in split(re.sub(r"<br\s*/?\s*>", "\n", bench or "", flags=re.IGNORECASE)):
        p = _name(_brackets(x)[0])
        if p and p["name"] not in {q["name"] for q in came}:
            came.append({**p, "on": int(m.group(1)) if (m := ON.search(x)) else None})
    return {"start": start, "bench": came}


def sides(f: dict) -> list[dict]:
    """Both sides of a `{{Feuille de match}}`; a side without exactly eleven different men is empty."""
    out = []
    for n in (1, 2):
        x = side(f.get(f"effectif {n}", "") or f.get(f"joueurs {n}", ""), f.get(f"remplaçants {n}", ""))
        out.append(x if len(x["start"]) == 11 == len({(p["link"], p["name"]) for p in x["start"]}) else {"start": [], "bench": []})
    return out


def eleven(b: Batch, key: str, sides: list[dict], who) -> None:
    """The line-ups of a match, as `sides` gives them."""
    for s, men in enumerate(sides):
        for role in ("start", "bench"):
            for p in men[role]:
                b.add("lineup", key=key, side=s, person_id=who(p, s), name=p["name"], role=role, captain=p["captain"], on_min=p["on"], off_min=p["off"], used=True if role == "start" or p["on"] else None)
