from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
CACHE = ROOT / "cache"
OF_DIR = CACHE / "openfootball"
BUILD = ROOT / "build"
# PR 38: the data platform generates into a staging copy (TRIVELA_PACKS_OUT) and publishes only after its checks
PACKS_OUT = Path(os.environ["TRIVELA_PACKS_OUT"]) if os.environ.get("TRIVELA_PACKS_OUT") else REPO / "apps" / "web" / "public" / "data"
SB_RAW = "https://raw.githubusercontent.com/statsbomb/open-data/master"

# FIFA World Cup final tournaments (men).
WC_YEARS = [1930, 1934, 1938] + list(range(1950, 2027, 4))
