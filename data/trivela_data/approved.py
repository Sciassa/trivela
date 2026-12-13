"""The question ids of the approved baseline (data/baseline/ids.json.gz), for the zero-loss choices of generation.

Where generation must choose among questions (the caps of a pack, one question per fact), an approved question comes
before a new one: new data never pushes an approved question out (SPEC §0.14, v29). The baseline is rewritten from the
packs it produced (`platform baseline --accept`), so a rebuild at the approved versions keeps the very same questions."""
from __future__ import annotations

import gzip
import json
from functools import lru_cache

from .paths import ROOT

IDS = ROOT / "baseline" / "ids.json.gz"


@lru_cache(maxsize=1)
def ids() -> frozenset[str]:
    if not IDS.exists():
        return frozenset()
    items = json.loads(gzip.decompress(IDS.read_bytes()))["items"]
    return frozenset(i for game in items.values() for i in game)
