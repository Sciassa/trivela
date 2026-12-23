"""The results grid of every season of the five great leagues, from the season articles of the English Wikipedia.

The grid (Module:Sports results, or the older `Fb r` rows and plain tables) gives the score of every ordered pair of clubs, no dates.
A season is read only from an article whose clubs number what the format says; a cell that is not «n–n» is no score, and is counted.
The clubs of a grid carry the link of their article, so their identity is the item of that article, not a likeness of names.
"""

from __future__ import annotations

import re

from .. import clubs, comps
from ..store import Batch, Register
from ..wiki import Items, Pages

SOURCE = "wikipedia_en_grids"


def titles(comp: str, y: int) -> list[str]:
    s = f"{y}–{y + 1}" if y % 100 == 99 else f"{y}–{(y + 1) % 100:02d}"
    out = {"ITA.A": [f"{s} Serie A"], "ESP.L": [f"{s} La Liga" if y != 1928 else "1929 La Liga"], "GER.BL": [f"{s} Bundesliga"], "FRA.L1": [f"{s} Ligue 1"],
           "FRA.D1": [f"{s} French Division 1"], "ENG.D1": [f"{s} Football League"], "ENG.PL": [f"{s} FA Premier League" if y < 2007 else f"{s} Premier League"]}[comp]
    return out


def wanted() -> dict[tuple[str, int], list[str]]:
    return {(c, y): titles(c, y) for c in ("ITA.A", "ESP.L", "GER.BL", "FRA.D1", "FRA.L1", "ENG.D1", "ENG.PL") for y in sorted(comps.SIZE[c])}


def params(text: str, size: int | None = None, nth: int = 0) -> dict[str, str]:
    """The parameters of a results module of an article: cut at the `|` outside links and templates, up to its closing braces.
    An article can have one grid for each division, the first division first: the grid taken is the first with `size` clubs,
    the largest when none has them (the caller then refuses it)."""
    out: dict[str, str] = {}
    for m in re.finditer(r"#invoke:\s*sports results", text, re.IGNORECASE):
        depth, i, start, parts = 2, m.end(), m.end(), []
        while i < len(text) and depth > 0:
            two = text[i:i + 2]
            if two in ("{{", "[["):
                depth, i = depth + 2, i + 2
                continue
            if two in ("}}", "]]"):
                depth, i = depth - 2, i + 2
                continue
            if text[i] == "|" and depth == 2:
                parts.append(text[start:i])
                start = i + 1
            i += 1
        parts.append(text[start:max(start, i - 2)])
        got = {k.strip(): v.strip() for k, _, v in (re.sub(r"<!--.*?-->", "", p, flags=re.DOTALL).partition("=") for p in parts) if _}
        if size and sum(k.startswith("name_") for k in got) == size and sum(k.startswith("match_") for k in got) > size * (size - 1) // 2:
            if not nth:
                return got
            nth -= 1
        if sum(k.startswith("match_") for k in got) > sum(k.startswith("match_") for k in out):
            out = got
    return out


def first_division(text: str) -> str:
    """The section of the first division, when the article covers the whole Football League. In some seasons its grid is kept in another
    article: the section then has none, and nothing is read rather than the grid of the division below."""
    m = re.search(r"^==\s*(?:Football League )?(?:First Division|Division One)\s*==\s*$(.*?)(?=^==[^=]|\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(1) if m else text


def grid(text: str, size: int | None = None, nth: int = 0) -> tuple[dict[str, tuple[str | None, str]], dict[tuple[str, str], tuple[int, int] | None]]:
    """({code: (article, shown name)}, {(home, away): score, None when the cell is no score})."""
    p = params(text, size, nth)
    names = {}
    for k, v in p.items():
        if k.startswith("name_"):
            m = re.search(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]", v)
            shown = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'{2,}", "", (m.group(2) or m.group(1)) if m else v).strip()
            names[k[5:]] = (m.group(1).strip() if m else None, shown)
    cells = {}
    for k, v in p.items():
        for h in names:
            if k.startswith(f"match_{h}_") and k[len(h) + 7:] in names:
                bare = re.sub(r"\{\{[^{}]*\}\}|<ref[^>]*/>|<ref.*?</ref>|<[^>]*>", "", re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", v), flags=re.DOTALL)
                m = re.match(r"\s*(?:\[\S+\s+)?'*(\d{1,2})\s*[-–—−:]\s*(\d{1,2})(?!\d)", bare)
                if v:
                    cells[h, k[len(h) + 7:]] = (int(m.group(1)), int(m.group(2))) if m else None
    return names, cells


def pin(log=print) -> list[str]:
    p = Pages("league_seasons", "en")
    missing = p.pin([t for ts in wanted().values() for t in ts], log)
    links = {a for (c, y), ts in wanted().items() if ts[0] in p.refs for a, _ in grid(p.text(ts[0]), comps.SIZE[c][y])[0].values() if a}
    missing += Items("en").add(sorted(links), log)
    return missing


def load(con, reg: Register) -> dict:
    p, items = Pages("league_seasons", "en"), Items("en")
    b = Batch(SOURCE)
    b.docs = {d["doc"]: d for d in p.documents(SOURCE)}
    skipped = {}
    country = {"ITA": "Italy", "ESP": "Spain", "GER": "Germany", "FRA": "France", "ENG": "United Kingdom"}
    for (comp, y), (t,) in wanted().items():
        if t not in p.refs:
            continue
        size = comps.SIZE[comp][y]
        text = first_division(p.text(t)) if comp == "ENG.D1" else p.text(t)
        names, cells = grid(text, size if (comp, y) != ("FRA.D1", 1932) else 10)
        if (comp, y) == ("FRA.D1", 1932):              # the one season in two groups: one grid each
            for part in grid(p.text(t), 10, 1):
                (names if len(part) == 10 else cells).update(part)
        if not cells or (len(names) != size and (comp, y) not in comps.SPECIAL):
            skipped[comp, y] = (len(names), size, len(cells))
            continue
        ids = {}
        for code, (article, shown) in names.items():
            q = clubs.linked(items.get(article) if article else None, shown, country[comp[:3]], y, SOURCE)
            ids[code] = reg.team(name=shown, qid=q, tm=clubs.load().get(q or "", {}).get("tm"), key=f"{SOURCE}:{article or shown}", country=country[comp[:3]])
        for (h, a), sc in sorted(cells.items()):
            if sc is not None:
                b.add("match", key=f"{comp}|{y}|{h}|{a}", doc=f"en:{t}", comp=comp, season=comps.label(comp, y), home_id=ids[h], away_id=ids[a], home_name=names[h][1], away_name=names[a][1],
                      neutral=False, hs=sc[0], a_s=sc[1], goals_told="complete" if sc == (0, 0) else "none", lineup_told="none")
    out = b.write(con)
    if skipped:
        out["skipped"] = {f"{c} {y}": v for (c, y), v in skipped.items()}
    return out
