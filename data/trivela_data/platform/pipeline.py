"""Orchestration: ingestion, silver, gold, generation (PR 38 §11, hardened).

Ingestion of one source (`ingest_one`): `discover()` (the latest version, or exactly the approved one when a `pin` is
given) → `fetch()` into a new bronze directory (staging, checksum, rename) → `load_silver()` inside a transaction →
watermark of *this warehouse*. Any error rolls the transaction back: the rows already in silver stay as they were.

What a run does when a source cannot be obtained (`ingest_all`):

- essential sources (registry `essential`: Transfermarkt and the versioned files the generators read) → the run
  fails: no candidate, no release, nothing applied;
- optional sources → their approved version is fetched again (`fallback`), or their rows are taken back from the last
  approved release (`reused`); if neither is possible the run fails as well, because a release without them would
  silently lose data that the previous one had;
- a source that returns no records, fewer records than its approved version, or a file that does not parse is a
  failure, never "a source without data".

The watermark that decides what is new is the approved state (state.py), not this warehouse: it advances only when
the pull request that proposes it is merged.

Three times are kept apart: `retrieved_at` (download), `data_as_of` (latest fact in the data), `published_at`
(release). The date the questions declare comes from the data itself (tm_core.data_dates), never from the clock.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from . import SCHEMA_VERSION, registry, state
from .adapters import ADAPTERS
from .adapters.base import Adapter, EmptySource, SourceNotAllowed
from .paths import BRONZE, DB, GOLD_TM, SQL, STAGING, WAREHOUSE
from .util import now

KEEP_BRONZE_VERSIONS = 2


class SchemaOutdated(RuntimeError):
    pass


def connect(path: Path | None = None) -> duckdb.DuckDBPyConnection:
    path = path or DB
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute("set threads = 1")
    con.execute("set preserve_insertion_order = true")
    for f in ("meta_schema.sql", "silver_schema.sql"):
        con.execute((SQL / f).read_text(encoding="utf-8"))
    # evaluation sources (registry status `evaluation`) load into a sandbox with the same tables: never gold, never public
    con.execute((SQL / "silver_schema.sql").read_text(encoding="utf-8").replace("silver", "sandbox"))
    has = {c for (c,) in con.execute("select column_name from information_schema.columns where table_schema = 'silver' "
                                     "and table_name = 'matches'").fetchall()}
    if "record_status" not in has:
        con.close()
        raise SchemaOutdated(f"{path}: silver was built by an older schema; silver is always rebuilt from bronze: delete "
                             "the warehouse directory and run again")
    if not con.execute("select count(*) from meta.schema_version where version = ?", [SCHEMA_VERSION]).fetchone()[0]:
        con.execute("insert into meta.schema_version values (?, ?)", [SCHEMA_VERSION, now()])
    # a run that died (killed runner, ctrl-c) never stays `running`
    con.execute("update meta.pipeline_runs set status = 'aborted', finished_at = coalesce(finished_at, ?) "
                "where status = 'running'", [now()])
    sync_registry(con)
    return con


def sync_registry(con) -> None:
    con.execute("delete from meta.source_registry")
    con.execute("delete from meta.source_datasets")
    for s in registry.SOURCES.values():
        r = s.row()
        con.execute(f"insert into meta.source_registry ({', '.join(r)}) values ({', '.join('?' * len(r))})",
                    list(r.values()))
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


@dataclass
class Outcome:
    status: str                         # ok | unchanged | reused | fallback | failed | skipped
    version: str | None = None
    upstream_ref: str | None = None
    records: int | None = None
    error: str | None = None
    notes: list[str] = field(default_factory=list)
    excluded_not_men: int | None = None    # records left out by the men-only perimeter (perimeter.py), when loaded


def ingest_one(con, adapter: Adapter, run_id: str, *, pin: dict | None = None, force: bool = False,
               min_records: int | None = None) -> Outcome:
    """One acquisition. `pin`: obtain exactly that version. `min_records`: the approved record count (fewer is refused)."""
    ts = now()
    try:
        adapter.check_allowed()
    except SourceNotAllowed as e:
        _record_ingestion(con, run_id, adapter, "skipped", ts=ts, error=str(e))
        return Outcome("skipped", error=str(e))
    wm = watermark(con, adapter.source_id, adapter.dataset_id)
    try:
        disc = adapter.discover(pin=pin)
        bronze_root = BRONZE / adapter.source_id
        if (not force and wm and disc.upstream_ref and disc.upstream_ref == wm["upstream_ref"]
                and (bronze_root / wm["version"]).exists() and _has_rows(con, adapter)):
            _record_ingestion(con, run_id, adapter, "unchanged", version=wm["version"], ts=ts)
            return Outcome("unchanged", wm["version"], disc.upstream_ref)
        fetched = adapter.fetch(disc, bronze_root, STAGING)
        bronze = bronze_root / fetched.version
        checksum = ",".join(f"{k}:{v}" for k, v in sorted(fetched.files.items()))
        con.execute("""insert or ignore into meta.source_releases values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", [
            adapter.source_id, adapter.dataset_id, fetched.version, fetched.upstream_ref or disc.upstream_ref,
            fetched.upstream_commit, fetched.data_as_of, disc.upstream_published_at, checksum, fetched.bytes, ts,
            json.dumps(adapter.pin(disc, fetched), sort_keys=True)])
        # a new ETag for the same content: remember it, so the next run is `unchanged` without downloading
        con.execute("update meta.source_releases set upstream_ref = ? where source_id = ? and dataset_id = ? and version = ?",
                    [disc.upstream_ref, adapter.source_id, adapter.dataset_id, fetched.version])
        if not force and wm and wm["version"] == fetched.version and _has_rows(con, adapter):
            _record_ingestion(con, run_id, adapter, "unchanged", version=fetched.version, fetched=fetched, ts=ts, bronze=bronze)
            return Outcome("unchanged", fetched.version, disc.upstream_ref)
        adapter.open_bronze(con, bronze)          # ATTACH cannot run inside the transaction
        con.execute("begin transaction")
        try:
            counts = adapter.load_silver(con, bronze, fetched.version, ts)
            records = sum(v for k, v in counts.items() if isinstance(v, int) and not k.startswith("_"))
            if getattr(adapter, "loads_silver", True) and records == 0:
                raise EmptySource(f"{adapter.source_id}: no record loaded")
            if min_records and records < min_records:
                raise EmptySource(f"{adapter.source_id}: {records} records, fewer than the {min_records} of the approved "
                                  "version: not accepted automatically")
            as_of = fetched.data_as_of or adapter.loaded_as_of(con)
            if as_of and not fetched.data_as_of:
                con.execute("update meta.source_releases set data_as_of = ? where source_id = ? and dataset_id = ? "
                            "and version = ?", [as_of, adapter.source_id, adapter.dataset_id, fetched.version])
            con.execute("""insert or replace into meta.source_watermarks values (?, ?, ?, ?, ?, ?, null)""", [
                adapter.source_id, adapter.dataset_id, fetched.version, checksum, ts, as_of])
            con.execute("commit")
        except BaseException:
            con.execute("rollback")
            raise
        finally:
            adapter.close_bronze(con)
        _record_ingestion(con, run_id, adapter, "ok", version=fetched.version, fetched=fetched, ts=ts, bronze=bronze,
                          records=records)
        _prune_bronze(bronze_root, keep=fetched.version)
        excluded = counts.get("_excluded_not_men")
        if getattr(adapter, "fetch_excluded", None) is not None:
            excluded = (excluded or 0) + adapter.fetch_excluded
        return Outcome("ok", fetched.version, disc.upstream_ref, records, excluded_not_men=excluded)
    except Exception as e:  # noqa: BLE001 - every failure is recorded, the previous state stays in place
        _record_ingestion(con, run_id, adapter, "failed", ts=ts, error=f"{type(e).__name__}: {e}")
        print(f"[ingest] {adapter.source_id}/{adapter.dataset_id} failed: {type(e).__name__}: {e}", file=sys.stderr)
        return Outcome("failed", error=f"{type(e).__name__}: {e}")


def _has_rows(con, adapter: Adapter) -> bool:
    """Is this source's data in the warehouse? Its rows in silver (or sandbox); the crosswalk counts only for a source
    that writes nothing else (`crosswalk_only`, Reep). M00: the links of a source restored with the metadata of the
    last approved release are not its data: counting them made Transfermarkt `unchanged` on an empty silver, and the
    gold was built with twelve empty tables."""
    if not getattr(adapter, "loads_silver", True):
        return True
    schema = "sandbox" if adapter.source.status == "evaluation" else "silver"
    for (t,) in con.execute("select table_name from information_schema.columns where table_schema = ? and "
                            "column_name = '_source'", [schema]).fetchall():
        if con.execute(f'select count(*) from {schema}."{t}" where _source = ?', [adapter.source_id]).fetchone()[0]:
            return True
    if not getattr(adapter, "crosswalk_only", False):
        return False
    return con.execute("select count(*) from meta.entity_external_ids where evidence_source = ?",
                       [adapter.source_id]).fetchone()[0] > 0


def _prune_bronze(root: Path, keep: str) -> None:
    versions = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in versions[KEEP_BRONZE_VERSIONS:]:
        if p.name != keep:
            shutil.rmtree(p, ignore_errors=True)


# ---- reuse of the last approved release ------------------------------------------------------------------------------
def reuse_from_release(con, run_id: str, adapter: Adapter, release_dir: Path | None, version: str | None) -> Outcome:
    """Take a source's rows back from the last approved release (only open-licence sources are in it), instead of
    downloading it again. Allowed only for the exact version recorded there."""
    ts = now()
    if release_dir is None or version is None:
        return Outcome("failed", error="no approved release to reuse")
    wm = con.execute("select version, data_as_of from meta.source_watermarks where source_id = ?",
                     [adapter.source_id]).fetchone()
    if not wm or wm[0] != version:
        return Outcome("failed", error=f"the last approved release holds {wm[0] if wm else 'nothing'} for this source")
    if not registry.SOURCES[adapter.source_id].mirror_public:
        return Outcome("failed", error="licence: this source is not in the public release")
    loaded = 0
    con.execute("begin transaction")
    try:
        adapter.delete_source_rows(con, adapter.source_id)
        for f in sorted(release_dir.glob("silver-open-*.parquet")):
            table = f.stem.removeprefix("silver-open-")
            con.execute(f"insert into silver.{table} by name select * from read_parquet('{f}') where _source = ?",
                        [adapter.source_id])
            loaded += con.execute(f"select count(*) from silver.{table} where _source = ?", [adapter.source_id]).fetchone()[0]
        links = con.execute("select count(*) from meta.entity_external_ids where evidence_source = ?",
                            [adapter.source_id]).fetchone()[0]
        if loaded + links == 0:
            raise EmptySource("nothing of this source in the release")
        con.execute("commit")
    except Exception as e:  # noqa: BLE001 - the transaction is rolled back and the failure reported
        con.execute("rollback")
        _record_ingestion(con, run_id, adapter, "failed", version=version, ts=ts, error=f"reuse: {e}")
        return Outcome("failed", error=f"reuse: {e}")
    # the count of a reused version is the one of when it was loaded (the history comes back with the release): rows
    # plus links would be another measure, and the approved state would then refuse the next real version as «fewer
    # records than the approved one» (M00: openfootball_leagues, 403 loaded, 803 counted on reuse)
    known = con.execute("""select max(record_count) from meta.source_ingestions where source_id = ? and version = ?
                           and status = 'ok'""", [adapter.source_id, version]).fetchone()[0]
    records = known if known is not None else loaded + links
    _record_ingestion(con, run_id, adapter, "reused", version=version, ts=ts, records=records)
    return Outcome("reused", version, records=records)


# ---- all sources ---------------------------------------------------------------------------------------------------
def ingest_all(con, run_id: str, *, approved: dict | None, mode: str, release_dir: Path | None = None,
               only: list[str] | None = None, force: bool = False, **adapter_options) -> dict[str, Outcome]:
    """mode `latest` (candidate: newest upstream versions) or `pinned` (approve/verify: exactly the approved ones)."""
    assert mode in ("latest", "pinned")
    out: dict[str, Outcome] = {}
    adapters = [a for a in ADAPTERS(**adapter_options) if not only or a.source_id in only]
    for adapter in adapters:
        sid = adapter.source_id
        src = registry.SOURCES[sid]
        pin = state.pin_of(approved, sid)
        approved_version = state.version_of(approved, sid)
        min_records = (approved or {}).get("sources", {}).get(sid, {}).get("records")
        deps_changed = any(out.get(d) and out[d].version != state.version_of(approved, d) for d in src.depends_on)
        if mode == "pinned":
            o = ingest_one(con, adapter, run_id, pin=pin, force=force)
            if o.status == "failed" and not src.essential:
                r = reuse_from_release(con, run_id, adapter, release_dir, approved_version)
                if r.status == "reused":
                    r.notes.append(f"approved version not downloadable: {o.error}")
                    o = r
        else:
            o = None
            if (not force and release_dir is not None and approved_version and not deps_changed
                    and not src.essential and src.mirror_public):
                try:
                    disc = adapter.discover()
                    same = disc.upstream_ref and disc.upstream_ref == (approved or {})["sources"][sid].get("upstream_ref")
                except Exception:  # noqa: BLE001 - discovery problems are handled by the normal path below
                    same = False
                if same:
                    r = reuse_from_release(con, run_id, adapter, release_dir, approved_version)
                    if r.status == "reused":
                        o = r
            if o is None:
                o = ingest_one(con, adapter, run_id, force=force, min_records=min_records if not src.essential else None)
            if o.status == "failed" and not src.essential and approved is not None:
                first_error = o.error
                o = ingest_one(con, adapter, run_id, pin=pin, force=True)          # the approved version again
                if o.status in ("ok", "unchanged"):
                    o.status = "fallback"
                else:
                    o = reuse_from_release(con, run_id, adapter, release_dir, approved_version)
                    if o.status == "reused":
                        o.status = "fallback"
                o.notes.append(f"latest version not accepted: {first_error}")
        out[sid] = o
    from .crosswalk import corroborate
    corroborate(con, now())
    return out


def blocking_failures(outcomes: dict[str, Outcome], approved: dict | None) -> list[str]:
    """Sources whose failure must stop the run: every essential one, and an optional one with nothing to fall back on
    (only if an approved version exists: a new optional source may be missing without hiding anything)."""
    bad = []
    for sid, o in outcomes.items():
        if o.status != "failed":
            continue
        if registry.SOURCES[sid].essential or state.version_of(approved, sid):
            bad.append(f"{sid}: {o.error}")
    return bad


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
    env.pop("TRIVELA_SNAPSHOT", None)        # the date always comes from the data
    cmd = [sys.executable, "-m", "trivela_data.generate"] + (["--only", only] if only else [])
    subprocess.run(cmd, check=True, env=env, cwd=Path(__file__).resolve().parents[2])


def tm_data_as_of(con) -> str | None:
    row = con.execute("select data_as_of from meta.source_watermarks where source_id = 'transfermarkt'").fetchone()
    return (row[0] or "")[:10] if row else None


def check_snapshot(packs_dir: Path, con) -> tuple[bool, str]:
    """The date the packs declare must be the date of the latest match of the data they were generated from."""
    declared = json.loads((packs_dir / "manifest.json").read_text(encoding="utf-8")).get("snapshot")
    data = tm_data_as_of(con)
    ok = bool(declared) and declared == data
    return ok, f"declared {declared}, data as of {data}"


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
