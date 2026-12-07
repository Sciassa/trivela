"""Orchestration: ingestion with watermarks, silver build, gold, generation (PR 38 §11).

Every step is idempotent and records what it did in `meta`:

- ingestion: `discover()` → compare with the watermark → `fetch()` into a new bronze directory (staging, checksum,
  rename) → `load_silver()` → watermark. A version already loaded is skipped (`unchanged`); a failure is recorded
  (`failed`) and leaves the previous silver, gold and watermark untouched;
- gold and generation run only when silver changed (or when forced), and generation always goes through a staging
  copy of the packs, published by `release` only after the quality and parity gates.

Three times are kept apart (PR 38 §11): `retrieved_at` (when we downloaded), `data_as_of` (the latest fact in the
data, e.g. the last match date) and `published_at` (when a release made it public).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import duckdb

from . import SCHEMA_VERSION, registry
from .adapters import ADAPTERS
from .adapters.base import Adapter, SourceNotAllowed
from .paths import BRONZE, DB, GOLD_TM, SQL, STAGING, WAREHOUSE
from .util import now

KEEP_BRONZE_VERSIONS = 2


def connect(path: Path = DB) -> duckdb.DuckDBPyConnection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute("set threads = 1")
    con.execute("set preserve_insertion_order = true")
    for f in ("meta_schema.sql", "silver_schema.sql"):
        con.execute((SQL / f).read_text(encoding="utf-8"))
    # evaluation sources (registry status `evaluation`) load into a sandbox with the same tables: never gold, never public
    con.execute((SQL / "silver_schema.sql").read_text(encoding="utf-8").replace("silver", "sandbox"))
    if not con.execute("select count(*) from meta.schema_version where version = ?", [SCHEMA_VERSION]).fetchone()[0]:
        con.execute("insert into meta.schema_version values (?, ?)", [SCHEMA_VERSION, now()])
    sync_registry(con)
    return con


def sync_registry(con) -> None:
    con.execute("delete from meta.source_registry")
    con.execute("delete from meta.source_datasets")
    for s in registry.SOURCES.values():
        r = s.row()
        con.execute(f"insert into meta.source_registry ({', '.join(r)}) values ({', '.join('?' * len(r))})", list(r.values()))
        for d in s.datasets:
            con.execute("insert into meta.source_datasets values (?, ?, ?, ?)", [s.id, d, s.name, ",".join(s.domains)])


def watermark(con, source_id: str, dataset_id: str) -> dict | None:
    row = con.execute("""select w.version, w.checksum_sha256, w.retrieved_at, w.data_as_of, r.upstream_ref
        from meta.source_watermarks w left join meta.source_releases r using (source_id, dataset_id, version)
        where w.source_id = ? and w.dataset_id = ?""", [source_id, dataset_id]).fetchone()
    if not row:
        return None
    return dict(zip(("version", "checksum", "retrieved_at", "data_as_of", "upstream_ref"), row))


def _record_ingestion(con, run_id, adapter: Adapter, status, *, version=None, fetched=None, ts, error=None,
                      bronze=None, records=None):
    con.execute("insert into meta.source_ingestions values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        uuid.uuid4().hex, run_id, adapter.source_id, adapter.dataset_id, version, status, ts,
        fetched.data_as_of if fetched else None,
        ",".join(f"{k}:{v}" for k, v in sorted(fetched.files.items())) if fetched else None,
        fetched.bytes if fetched else None, records, str(bronze) if bronze else None, adapter.source.licence,
        (error or "")[:2000] or None])


def ingest_one(con, adapter: Adapter, run_id: str, *, force: bool = False) -> str:
    """Returns ok | unchanged | failed | skipped."""
    ts = now()
    try:
        adapter.check_allowed()
    except SourceNotAllowed as e:
        _record_ingestion(con, run_id, adapter, "skipped", ts=ts, error=str(e))
        return "skipped"
    wm = watermark(con, adapter.source_id, adapter.dataset_id)
    try:
        disc = adapter.discover()
        bronze_root = BRONZE / adapter.source_id
        if (not force and wm and disc.upstream_ref and disc.upstream_ref == wm["upstream_ref"]
                and (bronze_root / wm["version"]).exists() and _has_rows(con, adapter)):
            _record_ingestion(con, run_id, adapter, "unchanged", version=wm["version"], ts=ts)
            return "unchanged"
        fetched = adapter.fetch(disc, bronze_root, STAGING)
        bronze = bronze_root / fetched.version
        checksum = ",".join(f"{k}:{v}" for k, v in sorted(fetched.files.items()))
        con.execute("""insert or ignore into meta.source_releases values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", [
            adapter.source_id, adapter.dataset_id, fetched.version, fetched.upstream_ref or disc.upstream_ref,
            fetched.upstream_commit, fetched.data_as_of, disc.upstream_published_at, checksum, fetched.bytes, ts])
        # a new ETag for the same content: remember it, so the next run is `unchanged` without downloading
        con.execute("update meta.source_releases set upstream_ref = ? where source_id = ? and dataset_id = ? and version = ?",
                    [disc.upstream_ref, adapter.source_id, adapter.dataset_id, fetched.version])
        if not force and wm and wm["version"] == fetched.version and _has_rows(con, adapter):
            _record_ingestion(con, run_id, adapter, "unchanged", version=fetched.version, fetched=fetched, ts=ts, bronze=bronze)
            return "unchanged"
        adapter.open_bronze(con, bronze)          # ATTACH cannot run inside the transaction
        con.execute("begin transaction")
        try:
            counts = adapter.load_silver(con, bronze, fetched.version, ts)
            con.execute("""insert or replace into meta.source_watermarks values (?, ?, ?, ?, ?, ?, null)""", [
                adapter.source_id, adapter.dataset_id, fetched.version, checksum, ts, fetched.data_as_of])
            con.execute("commit")
        except BaseException:
            con.execute("rollback")
            raise
        finally:
            adapter.close_bronze(con)
        _record_ingestion(con, run_id, adapter, "ok", version=fetched.version, fetched=fetched, ts=ts, bronze=bronze,
                          records=sum(counts.values()))
        _prune_bronze(bronze_root, keep=fetched.version)
        return "ok"
    except Exception as e:  # noqa: BLE001 - every failure is recorded, the previous state stays in place
        _record_ingestion(con, run_id, adapter, "failed", ts=ts, error=f"{type(e).__name__}: {e}")
        print(f"[ingest] {adapter.source_id}/{adapter.dataset_id} failed: {e}", file=sys.stderr)
        return "failed"


def _has_rows(con, adapter: Adapter) -> bool:
    if not getattr(adapter, "loads_silver", True):
        return True
    schema = "sandbox" if adapter.source.status == "evaluation" else "silver"
    for (t,) in con.execute("select table_name from information_schema.columns where table_schema = ? and "
                            "column_name = '_source'", [schema]).fetchall():
        if con.execute(f'select count(*) from {schema}."{t}" where _source = ?', [adapter.source_id]).fetchone()[0]:
            return True
    return con.execute("select count(*) from meta.entity_external_ids where evidence_source = ?",
                       [adapter.source_id]).fetchone()[0] > 0


def _prune_bronze(root: Path, keep: str) -> None:
    versions = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in versions[KEEP_BRONZE_VERSIONS:]:
        if p.name != keep:
            shutil.rmtree(p, ignore_errors=True)


def ingest(con, run_id: str, sources: list[str] | None = None, *, force: bool = False, **adapter_options) -> dict:
    out = {}
    for adapter in ADAPTERS(**adapter_options):
        if sources and adapter.source_id not in sources:
            continue
        out[f"{adapter.source_id}/{adapter.dataset_id}"] = ingest_one(con, adapter, run_id, force=force)
    from .crosswalk import corroborate
    out["crosswalk"] = corroborate(con, now())
    return out


def build_gold(con) -> dict:
    from .gold import build_tm_compat
    return build_tm_compat(con)


def generate(packs_out: Path, *, only: str | None = None) -> None:
    """Run the existing generators on gold, writing into `packs_out` (a staging copy of apps/web/public/data)."""
    from ..paths import PACKS_OUT
    if packs_out != PACKS_OUT:
        shutil.rmtree(packs_out, ignore_errors=True)
        shutil.copytree(PACKS_OUT, packs_out)
    env = {**os.environ, "TRIVELA_TM_DB": str(GOLD_TM), "PYTHONHASHSEED": "0", "TRIVELA_PACKS_OUT": str(packs_out)}
    cmd = [sys.executable, "-m", "trivela_data.generate"] + (["--only", only] if only else [])
    subprocess.run(cmd, check=True, env=env, cwd=Path(__file__).resolve().parents[2])


def start_run(con) -> str:
    run_id = now().replace(":", "").replace("-", "").replace("+0000", "Z") + "-" + uuid.uuid4().hex[:6]
    sha = subprocess.run(["git", "rev-parse", "HEAD"], check=False, capture_output=True, text=True,
                         cwd=WAREHOUSE.parent).stdout.strip() or None
    con.execute("insert into meta.pipeline_runs values (?, ?, null, 'running', ?, null, null, null, null, null)",
                [run_id, now(), sha])
    return run_id


def finish_run(con, run_id: str, status: str, steps: dict) -> None:
    gold = [s.id for s in registry.SOURCES.values() if s.gold_domains]
    dao = con.execute(f"select max(left(data_as_of, 10)) from meta.source_watermarks where source_id in "
                      f"({', '.join('?' * len(gold))})", gold).fetchone()[0]
    ret = con.execute("select max(retrieved_at) from meta.source_ingestions where run_id = ?", [run_id]).fetchone()[0]
    con.execute("update meta.pipeline_runs set finished_at = ?, status = ?, steps = ?, retrieved_at = ?, data_as_of = ? "
                "where run_id = ?", [now(), status, json.dumps(steps, sort_keys=True, default=str), ret, dao, run_id])
