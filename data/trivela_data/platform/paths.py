"""Where the warehouse lives. Everything here is rebuilt by the pipeline; nothing is committed to git."""

from __future__ import annotations

import os
from pathlib import Path

from ..paths import CACHE, PACKS_OUT, REPO, ROOT

WAREHOUSE = Path(os.environ.get("TRIVELA_WAREHOUSE") or ROOT / "warehouse")
BRONZE = WAREHOUSE / "bronze"          # <source>/<dataset>/<version>/<files as published>
STAGING = WAREHOUSE / "_staging"       # downloads in progress (moved into bronze only once verified)
DB = WAREHOUSE / "trivela.duckdb"      # meta + silver (the canonical warehouse)
GOLD_DIR = WAREHOUSE / "gold"
GOLD_TM = GOLD_DIR / "transfermarkt_compat.duckdb"
EXPORT = WAREHOUSE / "export"          # parquet exports and release bundles
REPORTS = WAREHOUSE / "reports"        # quality, coverage and parity reports of the last run

SQL = Path(__file__).parent / "sql"
BASELINE_DIR = ROOT / "baseline"       # committed: the objective baseline of data and outputs (PR 38)
BASELINE = BASELINE_DIR / "baseline.json"

LEGACY_TM_DB = CACHE / "tm" / "transfermarkt-datasets.duckdb"

__all__ = ["BASELINE", "BASELINE_DIR", "BRONZE", "CACHE", "DB", "EXPORT", "GOLD_DIR", "GOLD_TM", "LEGACY_TM_DB",
           "PACKS_OUT", "REPO", "REPORTS", "ROOT", "SQL", "STAGING", "WAREHOUSE"]
