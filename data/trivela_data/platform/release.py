"""Persistent storage on GitHub Releases (PR 38 §9, hardened): free, outside the user's PC, outside git history.

Three kinds of release, never mixed:

- `candidate-<YYYYMMDD>-<run>`: built by a candidate run (or by the check of a pull request) for review. Always a
  *prerelease*, never "latest", never the base of anything: the approved state does not move because of it.
  Candidates older than KEEP_CANDIDATE_DAYS are deleted.
- `data-<data date>-<hash>`: the **approved** release, published only by the run that follows a merge on the default
  branch, after rebuilding the approved versions and checking that they give the committed app data byte for byte.
  Marked "latest". Never deleted: every approved version stays recoverable.
- `bronze-<source>-<version>`: the raw files of one version of an open-licence source (`registry.mirror_public`),
  uploaded once by the approve run. Transfermarkt and StatsBomb are never uploaded (licence).

Every data release holds: the metadata tables (Parquet), the open-licence silver tables (Parquet), `trivela-open.duckdb`
(the same, ready to query: `duckdb trivela-open.duckdb` or DuckDB's httpfs on the asset URL), the coverage matrix, the
app data snapshot (`app-data.tar.gz`), the reports and `release-manifest.json` with the sha256 of every asset.

Publication is atomic: assets go to a prerelease, every asset is downloaded back and its checksum verified, and only
then is the release made what it is meant to be. A failed verification deletes the prerelease and fails the run.
"""

from __future__ import annotations

import datetime as dt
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

KEEP_CANDIDATE_DAYS = 30
META_TABLES = ("schema_version", "source_registry", "source_datasets", "source_releases", "source_ingestions",
               "source_watermarks", "entity_external_ids", "data_conflicts", "data_quality_results", "pipeline_runs",
               "coverage")
# crosswalk rows keyed by a Transfermarkt *name* (coaches, referees, venues): deterministic from the Transfermarkt
# file, so they are rebuilt on restore and not re-published
PRIVATE_CROSSWALK = "provider_id = 'transfermarkt' and entity_type in ('coach', 'referee', 'venue')"
KINDS = ("candidate", "approved", "bronze")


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


def _public_sources() -> list[str]:
    return [s.id for s in registry.SOURCES.values() if s.mirror_public]


def package(con, run_id: str, *, packs_dir: Path, reports: dict[str, str], out: Path | None = None,
            kind: str = "approved", state: dict | None = None) -> Path:
    assert kind in ("candidate", "approved")
    out = out or EXPORT / run_id
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for t in META_TABLES:
        where = f" where not ({PRIVATE_CROSSWALK})" if t == "entity_external_ids" else ""
        con.execute(f"copy (select * from meta.{t}{where} order by all) to '{out / f'meta-{t}.parquet'}' "
                    f"(format parquet, compression zstd)")
    con.execute(f"copy (select * from meta.coverage where run_id = '{run_id}' order by all) to '{out / 'coverage.csv'}' (header)")
    public = _public_sources()
    in_list = ", ".join(f"'{p}'" for p in public)
    tables = [t for (t,) in con.execute("""select distinct table_name from information_schema.columns
        where table_schema = 'silver' and column_name = '_source' order by 1""").fetchall()]
    for t in tables:
        if con.execute(f"select count(*) from silver.{t} where _source in ({in_list})").fetchone()[0]:
            con.execute(f"""copy (select * from silver.{t} where _source in ({in_list}) order by all)
                            to '{out / f'silver-open-{t}.parquet'}' (format parquet, compression zstd)""")
    build_open_duckdb(out)
    _tar_gz(packs_dir, out / "app-data.tar.gz")
    for name, text in reports.items():
        (out / name).write_text(text, encoding="utf-8")
    if state is not None:
        write_json(out / "approved-state.json", state)
    sources = con.execute("""select w.source_id, w.dataset_id, w.version, w.checksum_sha256, w.retrieved_at, w.data_as_of,
        r.upstream_ref, r.upstream_commit from meta.source_watermarks w left join meta.source_releases r
        using (source_id, dataset_id, version) order by 1, 2""").fetchall()
    manifest = {
        "schema": 2,
        "kind": kind,
        "run_id": run_id,
        "created_at": now(),
        "retrieved_at": max((s[4] for s in sources if s[4]), default=None),
        # the date of the latest fact in the game-ready layer (its sources); every source has its own in `sources`
        "data_as_of": max((s[5][:10] for s in sources if s[5] and registry.SOURCES[s[0]].gold_domains), default=None),
        "published_at": None,       # recorded in the release itself once verified (GitHub's published_at)
        "sources": [dict(zip(("source_id", "dataset_id", "version", "checksum", "retrieved_at", "data_as_of",
                              "upstream_ref", "upstream_commit"), s)) | {"mirrored": registry.SOURCES[s[0]].mirror_public}
                    for s in sources],
        "assets": {f.name: {"sha256": sha256_file(f), "bytes": f.stat().st_size}
                   for f in sorted(out.iterdir()) if f.name != "release-manifest.json"},
    }
    write_json(out / "release-manifest.json", manifest)
    return out


def build_open_duckdb(out: Path) -> Path:
    """trivela-open.duckdb: the metadata and open-licence silver tables of the package, as one queryable file."""
    import duckdb
    db = out / "trivela-open.duckdb"
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    con.execute("create schema meta; create schema silver")
    for f in sorted(out.glob("meta-*.parquet")):
        con.execute(f"create table meta.{f.stem.removeprefix('meta-')} as select * from read_parquet('{f}')")
    for f in sorted(out.glob("silver-open-*.parquet")):
        con.execute(f"create table silver.{f.stem.removeprefix('silver-open-')} as select * from read_parquet('{f}')")
    con.execute("checkpoint")
    con.close()
    return db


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
    """A directory with the raw files of one bronze version (plus its checksums), only for open-licence sources."""
    if not registry.SOURCES[source_id].mirror_public:
        return None
    src = BRONZE / source_id / version
    if not src.exists():
        return None
    target = out_dir / f"bronze-{source_id}-{version}"
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    if source_id == "reep":     # Parquet files are already compressed: separate assets (each < 2 GiB)
        for f in sorted(p for p in src.iterdir() if p.is_file()):
            shutil.copyfile(f, target / f.name)
    else:
        _tar_gz(src, target / f"{source_id}-{version}.tar.gz")
    assets = {f.name: {"sha256": sha256_file(f), "bytes": f.stat().st_size} for f in sorted(target.iterdir())}
    write_json(target / "release-manifest.json", {"schema": 2, "kind": "bronze", "source_id": source_id,
                                                  "version": version, "licence": registry.SOURCES[source_id].licence,
                                                  "created_at": now(), "assets": assets})
    return target


# ---- GitHub (gh CLI, authenticated by GITHUB_TOKEN in Actions) -----------------------------------------------------
def _gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], check=check, capture_output=True, text=True, timeout=3600)


def _repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY") or "Sciassa/trivela"


def release_exists(tag: str) -> bool:
    return _gh("api", f"repos/{_repo()}/releases/tags/{tag}", check=False).returncode == 0


def publish(path: Path, tag: str, *, title: str, notes: str, kind: str) -> None:
    """Create `tag` as a prerelease, download every asset back and verify it against the manifest, then make it what
    `kind` says: a candidate stays a prerelease (never latest); an approved release becomes the latest release; a
    bronze release becomes a normal release, not latest."""
    assert kind in KINDS
    files = [str(f) for f in sorted(path.iterdir()) if f.is_file()]
    notes_file = path.parent / f"{tag}.notes.md"
    notes_file.write_text(notes[:120000], encoding="utf-8")
    _gh("release", "create", tag, "--repo", _repo(), "--prerelease", "--latest=false", "--title", title,
        "--notes-file", str(notes_file), *files)
    with tempfile.TemporaryDirectory() as tmp:
        _gh("release", "download", tag, "--repo", _repo(), "--dir", tmp)
        bad = verify_dir(Path(tmp))
    if bad:
        _gh("release", "delete", tag, "--repo", _repo(), "--yes", "--cleanup-tag", check=False)
        raise RuntimeError(f"release {tag}: checksum mismatch after upload for {bad}; prerelease deleted")
    if kind == "approved":
        _gh("release", "edit", tag, "--repo", _repo(), "--prerelease=false", "--latest")
    elif kind == "bronze":
        _gh("release", "edit", tag, "--repo", _repo(), "--prerelease=false", "--latest=false")


def list_releases(prefix: str) -> list[dict]:
    out = _gh("api", f"repos/{_repo()}/releases?per_page=100", "--paginate", "--jq",
              ".[] | {tag: .tag_name, prerelease: .prerelease, created_at: (.published_at // .created_at)}").stdout.split("\n")
    rows = [json.loads(x) for x in out if x.strip()]
    return sorted((r for r in rows if r["tag"].startswith(prefix)), key=lambda r: r["created_at"], reverse=True)


def latest_approved() -> str | None:
    rows = [r for r in list_releases("data-") if not r["prerelease"]]
    return rows[0]["tag"] if rows else None


def prune_candidates(today: dt.date | None = None) -> list[str]:
    """Delete candidate prereleases older than KEEP_CANDIDATE_DAYS. Approved and bronze releases are never deleted."""
    today = today or dt.date.today()
    removed = []
    for r in list_releases("candidate-"):
        age = (today - dt.date.fromisoformat(r["created_at"][:10])).days
        if r["prerelease"] and age > KEEP_CANDIDATE_DAYS:
            _gh("release", "delete", r["tag"], "--repo", _repo(), "--yes", "--cleanup-tag", check=False)
            removed.append(r["tag"])
    return removed


def download(tag: str | None, dest: Path) -> Path:
    """Download a data release (the latest approved one when tag is None) and verify every checksum."""
    tag = tag or latest_approved()
    if tag is None:
        raise FileNotFoundError("no approved data release published yet")
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    _gh("release", "download", tag, "--repo", _repo(), "--dir", str(dest))
    bad = verify_dir(dest)
    if bad:
        raise RuntimeError(f"release {tag}: corrupted assets {bad}")
    return dest


def restore_meta(con, path: Path) -> dict[str, int]:
    """Load the crosswalk and the history tables of a downloaded data release into the warehouse (before ingestion),
    so canonical ids and history carry over between runs. Columns are matched by name (older releases)."""
    counts = {}
    for t in META_TABLES:
        f = path / f"meta-{t}.parquet"
        if not f.exists() or t in ("source_registry", "source_datasets", "schema_version"):
            continue
        con.execute(f"delete from meta.{t}")
        con.execute(f"insert into meta.{t} by name select * from read_parquet('{f}')")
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


def roundtrip(path: Path, con) -> dict:
    """Check a downloaded release against the warehouse that produced it: checksums, then every metadata table
    restored into an empty warehouse has the same row count, and the app data unpacks to the same files."""
    from . import pipeline
    bad = verify_dir(path)
    with tempfile.TemporaryDirectory() as tmp:
        c2 = pipeline.connect(Path(tmp) / "w.duckdb")
        counts = restore_meta(c2, path)
        c2.close()
        expected = {t: con.execute(f"select count(*) from meta.{t}" + (f" where not ({PRIVATE_CROSSWALK})"
                                                                       if t == "entity_external_ids" else "")).fetchone()[0]
                    for t in counts}
        app = Path(tmp) / "app"
        restore_app_data(path, app)
        files = sum(1 for p in app.rglob("*") if p.is_file())
    mismatch = {t: (counts[t], expected[t]) for t in counts if counts[t] != expected[t]}
    return {"checksums_ok": not bad, "bad_assets": bad, "meta_tables": len(counts), "meta_mismatch": mismatch,
            "app_files": files, "ok": not bad and not mismatch and files > 0}
