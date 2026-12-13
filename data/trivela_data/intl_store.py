"""Where the line-ups of the World Cups and the Euros live (SPEC §0.10, licences settled in PR 38).

One public, versioned file, `data/static/intl_lineups.json`, CC BY-SA 4.0, built by intl.py from two sources with the
same licence, each recorded in `about` with the exact version read:

- World Cups 2006–2022: the Fjelstul World Cup Database (© 2023 Joshua C. Fjelstul, Ph.D.), pinned commit and the
  sha256 of every file read;
- Euros 2008–2024: the English Wikipedia (articles of the groups, knockout stage, final and squads), pinned revision
  and sha256 of every page read (wp_euro.py).

Every match and every named scorer carries its source (`src`: "wc" or "euro").

The Transfermarkt layer (tm_core) reads this file too (names of old scorers, nationalities from the national team),
so the file is always rebuilt from a Transfermarkt layer that sees only its World Cup part (SCOPE_ENV="wc"): the same
inputs give the same file on every runner.

This module has no heavy imports: tm_core reads the line-ups through it (intl.py imports tm_core).
"""

from __future__ import annotations

import json
import os

from .paths import ROOT

PUBLIC = ROOT / "static" / "intl_lineups.json"
SCOPE_ENV = "TRIVELA_INTL_SCOPE"       # "wc" while the file itself is being rebuilt
EMPTY = {"tm_names": {}, "about": {}, "matches": [], "people": {}}


def scope() -> str | None:
    return os.environ.get(SCOPE_ENV) or None


def load() -> dict:
    """The line-ups (all of them, or only the World Cups while the file is being rebuilt)."""
    if not PUBLIC.exists():
        return dict(EMPTY)
    data = json.loads(PUBLIC.read_text(encoding="utf-8"))
    if scope() == "wc":
        wc_ids = {p["id"] for m in data["matches"] if m["src"] == "wc" for lu in m["lineups"].values() for p in lu}
        return {"tm_names": {k: v for k, v in data["tm_names"].items() if v.get("src", "wc") == "wc"},
                "about": data.get("about", {}),
                "matches": [m for m in data["matches"] if m["src"] == "wc"],
                "people": {k: v for k, v in data["people"].items() if k in wc_ids}}
    return {k: data.get(k, EMPTY[k]) for k in ("tm_names", "about", "matches", "people")}
