"""Persistent storage on GitHub Releases (PR 38 §9): free, outside the user's PC, outside git history.

Two kinds of release on the repository:

- `data-<YYYYMMDD>-<run>` (one per pipeline run that changed something): metadata tables (crosswalk, registry,
  ingestions, watermarks, conflicts, quality, coverage, runs) as Parquet, the reports, a snapshot of the app data
  (apps/web/public/data, already public on GitHub Pages) and `release-manifest.json` with the sha256 of every asset,
  the source versions and the three times (retrieved_at, data_as_of, published_at);
- `bronze-<source>-<version>` (once per upstream version, only for sources whose licence allows redistribution,
  `registry.mirror_public`): the raw files, so that the warehouse can be rebuilt even if an open upstream disappears.

Transfermarkt (and StatsBomb) are never uploaded: their primary copy is the upstream publication; the workflow keeps
the last download in the Actions cache only to save time (the cache is never the only copy of anything we own).

Publication is atomic: assets go to a *prerelease*, every asset is downloaded back and its checksum verified, and
only then the release is marked as published. A failed verification deletes the prerelease and fails the run.
Retention: the last `KEEP_DATA` data releases and `KEEP_BRONZE` bronze versions per source.
"""

from __future__ import annotations

import gzip
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from . import registry
from .paths import BRONZE, EXPORT
from .util import now, sha256_file, write_json

KEEP_DATA = 30
KEEP_BRONZE = 3
META_TABLES = ("schema_version", "source_registry", "source_datasets", "source_releases", "source_ingestions",
               "source_watermarks", "entity_external_ids", "data_conflicts", "data_quality_results", "pipeline_runs",
               "coverage")
# crosswalk rows keyed by a Transfermarkt *name* (coaches, referees, venues): deterministic from the Transfermarkt
# file, so they are rebuilt on restore and not re-published
PRIVATE_CROSSWALK = "provider_id = 'transfermarkt' and entity_type in ('coach', 'referee', 'venue')"


def _tar_gz(src: Path, dest: Path) -> None:
    """Deterministic tar.gz (sorted names, zeroed times and owners) so that equal content gives equal checksums."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for f in sorted(p for p in src.rglob("*") if p.is_file()):
            info = tar.gettarinfo(str(f), arcname=str(f.relative_to(src)))
            info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
            with open(f, "rb") as fh:
                tar.addfile(info, fh)
    dest.write_bytes(gzip.compress(buf.getvalue(), compresslevel=9, mtime=0))


def package(con, run_id: str, *, packs_dir: Path, reports: dict[str, str], out: Path | None = None) -> Path:
    out = out or EXPORT / run_id
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for t in META_TABLES:
        where = f" where not ({PRIVATE_CROSSWALK})" if t == "entity_external_ids" else ""
        con.execute(f"copy (select * from meta.{t}{where} order by all) to '{out / f'meta-{t}.parquet'}' "
                    f"(format parquet, compression zstd)")
    con.execute(f"copy (select * from meta.coverage where run_id = '{run_id}' order by all) to '{out / 'coverage.csv'}' (header)")
    # open-licence silver rows (never Transfermarkt or evaluation sources)
    public = [s.id for s in registry.SOURCES.values() if s.mirror_public]
    for (t,) in con.execute("""select distinct table_name from information_schema.columns where table_schema = 'silver'
                               and column_name = '_source' order by 1""").fetchall():
        n = con.execute(f"select count(*) from silver.{t} where _source in ({', '.join('?' * len(public))})", public).fetchone()[0]
        if n:
            con.execute(f"""copy (select * from silver.{t} where _source in ({', '.join(f"'{p}'" for p in public)}) order by all)
                            to '{out / f'silver-open-{t}.parquet'}' (format parquet, compression zstd)""")
    _tar_gz(packs_dir, out / "app-data.tar.gz")
    for name, text in reports.items():
        (out / name).write_text(text, encoding="utf-8")
    sources = con.execute("""select w.source_id, w.dataset_id, w.version, w.checksum_sha256, w.retrieved_at, w.data_as_of,
        r.upstream_ref, r.upstream_commit from meta.source_watermarks w left join meta.source_releases r
        using (source_id, dataset_id, version) order by 1, 2""").fetchall()
    manifest = {
        "schema": 1,
        "run_id": run_id,
        "created_at": now(),
        "retrieved_at": max((s[4] for s in sources if s[4]), default=None),
        # the date of the latest fact in the game-ready layer (its sources); every source has its own in `sources`
        "data_as_of": max((s[5][:10] for s in sources if s[5] and registry.SOURCES[s[0]].gold_domains), default=None),
        "published_at": None,       # set by publish() once the assets are verified online
        "sources": [dict(zip(("source_id", "dataset_id", "version", "checksum", "retrieved_at", "data_as_of",
                              "upstream_ref", "upstream_commit"), s)) | {"mirrored": registry.SOURCES[s[0]].mirror_public}
                    for s in sources],
        "assets": {f.name: {"sha256": sha256_file(f), "bytes": f.stat().st_size}
                   for f in sorted(out.iterdir()) if f.name != "release-manifest.json"},
    }
    write_json(out / "release-manifest.json", manifest)
    return out


def verify_dir(path: Path) -> list[str]:
    """Names of the assets whose checksum differs from the manifest (empty list: all good)."""
    m = json.loads((path / "release-manifest.json").read_text(encoding="utf-8"))
    bad = []
    for name, meta in m["assets"].items():
        f = path / name
        if not f.exists() or sha256_file(f) != meta["sha256"]:
            bad.append(name)
    return bad


def bronze_bundle(source_id: str, version: str, out_dir: Path) -> Path | None:
    """A deterministic archive of one bronze version, only for sources that may be mirrored publicly."""
    if not registry.SOURCES[source_id].mirror_public:
        return None
    src = BRONZE / source_id / version
    if not src.exists():
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"bronze-{source_id}-{version}.tar.gz"
    if source_id == "reep":   # Parquet files are already compressed: keep them as separate assets (each < 2 GiB)
        target = out_dir / f"bronze-{source_id}-{version}"
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(src, target)
        return target
    _tar_gz(src, dest)
    return dest


# ---- GitHub (gh CLI, authenticated by GITHUB_TOKEN in Actions) -----------------------------------------------------
def _gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], check=check, capture_output=True, text=True, timeout=3600)


def _repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY") or "Sciassa/trivela"


def release_exists(tag: str) -> bool:
    return _gh("api", f"repos/{_repo()}/releases/tags/{tag}", check=False).returncode == 0


def publish(path: Path, tag: str, *, title: str, notes: str) -> None:
    files = [str(f) for f in sorted(path.iterdir()) if f.is_file()]
    _gh("release", "create", tag, "--repo", _repo(), "--prerelease", "--title", title, "--notes", notes, *files)
    with tempfile.TemporaryDirectory() as tmp:
        _gh("release", "download", tag, "--repo", _repo(), "--dir", tmp)
        if (path / "release-manifest.json").exists():
            bad = verify_dir(Path(tmp))
        else:
            bad = [f.name for f in path.iterdir() if f.is_file() and sha256_file(f) != sha256_file(Path(tmp) / f.name)]
    if bad:
        _gh("release", "delete", tag, "--repo", _repo(), "--yes", "--cleanup-tag", check=False)
        raise RuntimeError(f"release {tag}: checksum mismatch after upload for {bad}; prerelease deleted")
    _gh("release", "edit", tag, "--repo", _repo(), "--prerelease=false", "--latest=" + ("true" if tag.startswith("data-") else "false"))


def list_releases(prefix: str) -> list[str]:
    out = _gh("api", f"repos/{_repo()}/releases?per_page=100", "--paginate", "--jq", ".[].tag_name").stdout.split()
    return sorted((t for t in out if t.startswith(prefix)), reverse=True)


def prune() -> list[str]:
    removed = []
    for tag in list_releases("data-")[KEEP_DATA:]:
        _gh("release", "delete", tag, "--repo", _repo(), "--yes", "--cleanup-tag")
        removed.append(tag)
    by_source: dict[str, list[str]] = {}
    for tag in list_releases("bronze-"):
        by_source.setdefault(tag.split("-")[1], []).append(tag)
    for tags in by_source.values():
        for tag in tags[KEEP_BRONZE:]:
            _gh("release", "delete", tag, "--repo", _repo(), "--yes", "--cleanup-tag")
            removed.append(tag)
    return removed


def download(tag: str | None, dest: Path, *, pattern: str | None = None) -> Path:
    """Download a data release (the latest when tag is None) and verify every checksum."""
    tag = tag or (list_releases("data-") or [None])[0]
    if tag is None:
        raise FileNotFoundError("no data release published yet")
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    _gh("release", "download", tag, "--repo", _repo(), "--dir", str(dest), *(["--pattern", pattern] if pattern else []))
    if not pattern:
        bad = verify_dir(dest)
        if bad:
            raise RuntimeError(f"release {tag}: corrupted assets {bad}")
    return dest


def restore_meta(con, path: Path) -> dict[str, int]:
    """Load the crosswalk and the history tables of a downloaded data release into the warehouse (before ingestion),
    so canonical ids, watermarks and history carry over between runs."""
    counts = {}
    for t in META_TABLES:
        f = path / f"meta-{t}.parquet"
        if not f.exists() or t == "source_registry":
            continue
        con.execute(f"delete from meta.{t}")
        con.execute(f"insert into meta.{t} select * from read_parquet('{f}')")
        counts[t] = con.execute(f"select count(*) from meta.{t}").fetchone()[0]
    return counts


def restore_app_data(path: Path, packs_dir: Path) -> None:
    """Rollback of the app data to a published snapshot (docs/data-pipeline/rollback.md)."""
    bad = verify_dir(path)
    if bad:
        raise RuntimeError(f"corrupted assets {bad}")
    tmp = packs_dir.with_name(packs_dir.name + ".restore")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    with tarfile.open(path / "app-data.tar.gz") as tar:
        tar.extractall(tmp, filter="data")
    old = packs_dir.with_name(packs_dir.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if packs_dir.exists():
        packs_dir.rename(old)
    tmp.rename(packs_dir)
    shutil.rmtree(old, ignore_errors=True)
