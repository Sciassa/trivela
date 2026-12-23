"""What a season article declares in its own summary tables: a control, never a source of facts (SPEC §0.17).

- `{{Statistiche squadra}}`: matches won, drawn, lost, goals for and against, per competition: the matches we expect;
- `{{Statistiche dei giocatori}}` with `{{Sommastat}}`: appearances and goals of every player, per competition.

They are aggregates. No ranking and no question reads them; coverage.py compares them with what the matches add up to.
"""

from __future__ import annotations

import re

from ..wp_euro import _templates
from . import comps
from .parse import fields, plain, target


def _num(s: str | None) -> int | None:
    s = plain(s or "").replace("−", "-").strip()
    if s in ("-", "–", "", "—"):
        return 0
    m = re.match(r"^[+-]?(\d+)", s)
    return int(m.group(1)) if m else None


def _code(name: str, season: str) -> str:
    return comps.classify([plain(name)], target(name), season)


def team(text: str, season: str) -> list[dict]:
    """[{comp, name, played, gf, ga}] of every competition the club table lists."""
    out = []
    for a, b in [*_templates(text, "{{Statistiche_squadra"), *_templates(text, "{{Statistiche squadra"), *_templates(text, "{{Statistiche di squadra")]:
        f = fields(text[a + 2:b - 2])
        for i in range(1, 12):
            if not f.get(f"comp{i}"):
                continue
            v = {k: _num(f.get(f"{k}{i}")) for k in ("cv", "cn", "cp", "cgf", "cgs", "tv", "tn", "tp", "tgf", "tgs", "nv", "nn", "np", "ngf", "ngs")}
            if any(v[k] is None for k in v):
                continue
            tot = lambda ks: sum(v[k] for k in ks)  # noqa: E731
            played = tot(("cv", "cn", "cp", "tv", "tn", "tp", "nv", "nn", "np"))
            if played:
                out.append({"comp": _code(f[f"comp{i}"], season), "name": plain(f[f"comp{i}"]), "played": played,
                            "gf": tot(("cgf", "tgf", "ngf")), "ga": tot(("cgs", "tgs", "ngs"))})
        break
    return out


def players(text: str, season: str) -> dict[str, dict[str, tuple[int, int]]]:
    """{player (his article, or the name shown): {comp: (appearances, goals)}}; a goalkeeper's conceded goals are not goals."""
    out: dict[str, dict[str, tuple[int, int]]] = {}
    for a, b in _templates(text, "{{Statistiche dei giocatori"):
        body = text[a:b]
        names = {int(i): _code(n, season) for i, n in re.findall(r"\|\s*Competizione\s*(\d+)\s*=\s*([^\n]*)", body)}
        for m in re.finditer(r"\{\{\s*Sortname\s*\|([^{}]*)\}\}(.*?)\{\{\s*Sommastat\s*\|([^{}]*)\}\}", body, re.S):
            parts = [p.strip() for p in m.group(1).split("|") if "=" not in p]
            first, last = (parts + ["", ""])[:2]
            who = parts[2] if len(parts) > 2 and parts[2] else " ".join(x for x in (first, last) if x)
            vals = [v.strip() for v in m.group(3).split("|") if "=" not in v]
            row: dict[str, tuple[int, int]] = {}
            for i in range(0, len(vals) - 1, 4):
                comp = names.get(i // 4 + 1)
                app, raw = _num(vals[i]), plain(vals[i + 1]).replace("−", "-")
                goals = 0 if re.match(r"^-\d", raw) else _num(raw)
                if comp is None or app is None or goals is None:
                    continue
                old = row.get(comp, (0, 0))
                row[comp] = (old[0] + app, old[1] + goals)
            out[who] = row
    return out
