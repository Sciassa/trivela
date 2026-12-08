"""Trivela Data Platform (PR 38): provider-independent football data on DuckDB + Parquet.

Three layers, all inside one warehouse directory (`paths.WAREHOUSE`, never committed):

- **bronze**: the files exactly as each provider published them, with version, checksum, licence and timestamps
  (`meta.source_ingestions`); never modified;
- **silver**: the canonical model (`sql/silver_schema.sql`): Trivela ids (`trv:<type>:<hash>`), one table per domain,
  provenance columns on every row (`_source`, `_version`, `_src_row`) and the crosswalk `meta.entity_external_ids`;
- **gold**: game-ready data. `gold/transfermarkt_compat.duckdb` rebuilds, from silver, the exact tables and row order
  the question generators have always read, so the generators run unchanged (`TRIVELA_TM_DB`).

See docs/architecture/data-platform.md. Entry point: `python -m trivela_data.platform --help`.
"""

SCHEMA_VERSION = 2   # 2: silver.matches.record_status, registry essential/depends_on/auth, source_releases.pin_json
