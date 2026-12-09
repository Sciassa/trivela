"""Persistent storage on GitHub Releases (PR 38 §9, hardened): free, outside the user's PC, outside git history.

Three kinds of release, never mixed:

- `candidate-<YYYYMMDD>-<run>`: built by a candidate run (or by the check of a pull request) for review. Always a
  *prerelease*, never "latest", never the base of anything: the approved state does not move because of it.
  Candidates older than KEEP_CANDIDATE_DAYS are deleted.
- `data-<data date>-<hash>`: the **approved** release, published only by the run that follows a merge on the default
  branch, after rebuilding the approved versions and checking that they give the committed app data byte for byte.
  Marked "latest". Never deleted: every approved version stays recoverable.
- `bronze-<source>-<version>`: the raw files of one version of an upstream repository whose every file is
  redistributable under one licence and inside the men-only perimeter (`licensing.BRONZE_PUBLIC`: openfootball world
  and leagues), uploaded once by the approve run. Never Transfermarkt, StatsBomb, Reep (its register also lists
  women's football) or the files of data/static (versioned by git, some of them mixing sources).

Every data release holds: the metadata tables (Parquet), the open-licence silver tables (Parquet), `trivela-open.duckdb`
(the same, ready to query: `duckdb trivela-open.duckdb` or DuckDB's httpfs on the asset URL), the coverage matrix, the
app data snapshot (`app-data.tar.gz`), the reports and `release-manifest.json` with the sha256 of every asset.

What a release may contain is declared in licensing.py and checked on every package (`package` refuses anything
undeclared, outside the men-only perimeter or with a non-redistributable column). Publication is resumable and
verified (ghrelease.py): a draft, the uploads, every asset downloaded back and checked, and only then public.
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

from ..paths import ROOT
from . import ghrelease, licensing, perimeter, registry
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
STATIC_AWARDS = ROOT / "static" / "awards.json"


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
    silver_sources: dict[str, list[str]] = {}
    for t in tables:
        present = [s for (s,) in con.execute(f"select distinct _source from silver.{t} where _source in ({in_list}) "
                                             "order by 1").fetchall()]
        undeclared = [s for s in present if t not in licensing.PUBLIC_SILVER.get(s, {})]
        if undeclared:
            # a new table or source in the public release needs its licence written down first (licensing.py)
            raise PackageRefused(f"silver.{t}: rows of {undeclared} are not declared in licensing.PUBLIC_SILVER")
        if not present:
            continue
        cols = [c for (c,) in con.execute("select column_name from information_schema.columns where table_schema = "
                                          "'silver' and table_name = ? order by ordinal_position", [t]).fetchall()]
        parts = [f"select {licensing.silver_select(s, t, cols)} from silver.{t} where _source = '{s}'" for s in present]
        con.execute(f"""copy ({' union all '.join(parts)} order by all)
                        to '{out / f'silver-open-{t}.parquet'}' (format parquet, compression zstd)""")
        silver_sources[t] = present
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
        "built_from_commit": build_target(),
        "assets": {f.name: {"sha256": sha256_file(f), "bytes": f.stat().st_size}
                   | licensing.asset_provenance(f.name, silver_sources.get(f.name.removeprefix("silver-open-")
                                                                           .removesuffix(".parquet")))
                   for f in sorted(out.iterdir()) if f.name != "release-manifest.json"},
    }
    write_json(out / "release-manifest.json", manifest)
    aw, rp = perimeter.bronze_inputs(con)
    problems = licensing.check_package(out, kind=kind, awards_file=aw or (STATIC_AWARDS if STATIC_AWARDS.exists() else None),
                                       reep_entities=rp)
    if problems:
        raise PackageRefused(f"package {out.name}: {problems}")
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
    """A directory with the raw files of one bronze version (plus its checksums), only for the sources whose every
    file is redistributable under one licence and inside the men-only perimeter (licensing.BRONZE_PUBLIC); None when
    the source has no public bronze. A bundle that fails licensing.check_package raises PackageRefused."""
    if source_id not in licensing.BRONZE_PUBLIC or not registry.SOURCES[source_id].mirror_public:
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
    lic = registry.SOURCES[source_id].licence
    assets = {f.name: {"sha256": sha256_file(f), "bytes": f.stat().st_size, "provenance": [source_id], "licence": lic}
              for f in sorted(target.iterdir())}
    write_json(target / "release-manifest.json", {"schema": 2, "kind": "bronze", "source_id": source_id,
                                                  "version": version, "licence": lic,
                                                  "assets": assets})   # no timestamp: same version, same bytes
    problems = licensing.check_package(target, kind="bronze")
    if problems:
        raise PackageRefused(f"bronze {source_id} {version}: {problems}")
    return target


# ---- GitHub (gh CLI, authenticated by GITHUB_TOKEN in Actions) -----------------------------------------------------
class PackageRefused(RuntimeError):
    """The package must not be published (licence, provenance or men-only perimeter): see licensing.check_package."""


def _api() -> ghrelease.GitHubAPI:
    return ghrelease.GitHubAPI()


class NotMerged(PackageRefused):
    """An approved release of a commit that is not on the default branch: only a merge approves (SPEC §0.14)."""


DEFAULT_BRANCH = "main"


def merged_into_default(sha: str | None, *, run=None) -> bool:
    """True when `sha` is on origin/<default branch> (the approve job checks out the whole history). A run dispatched
    by hand on another branch, a pull request or a missing git history all answer False."""
    if not sha:
        return False
    branch = os.environ.get("TRIVELA_DEFAULT_BRANCH", DEFAULT_BRANCH)
    r = (run or subprocess.run)(["git", "merge-base", "--is-ancestor", sha, f"origin/{branch}"], cwd=ROOT, capture_output=True)
    return r.returncode == 0


def build_target() -> str | None:
    """The commit a release is tagged on: the commit that was built (set by the workflow), never "whatever is newest"."""
    return os.environ.get("TRIVELA_RELEASE_SHA") or os.environ.get("GITHUB_SHA") or None


def check_inputs(path: Path) -> tuple[Path | None, Path | None]:
    """The classified awards file and Reep's entity list matching the package (for the perimeter check)."""
    from .perimeter import AWARD_KEYS  # noqa: F401 - documents what the awards file is checked for
    m = json.loads((path / "release-manifest.json").read_text(encoding="utf-8"))
    versions = {s["source_id"]: s["version"] for s in m.get("sources", [])}
    aw = BRONZE / "wikidata_static" / versions["wikidata_static"] / "awards.json" if "wikidata_static" in versions else None
    if aw is None or not aw.exists():
        aw = STATIC_AWARDS if STATIC_AWARDS.exists() else None
    rp = BRONZE / "reep" / versions["reep"] / "entities.parquet" if "reep" in versions else None
    return aw, (rp if rp and rp.exists() else None)


def publish(path: Path, tag: str, *, title: str, notes: str, kind: str, target: str | None = None,
            api: ghrelease.GitHubAPI | None = None) -> ghrelease.Outcome:
    """Check the package (licences, provenance, men-only perimeter), then publish it resumably (ghrelease.publish)."""
    assert kind in KINDS
    target = target if target is not None else build_target()
    if kind == "approved" and not merged_into_default(target):
        raise NotMerged(f"{tag}: commit {target} is not on origin/{os.environ.get('TRIVELA_DEFAULT_BRANCH', DEFAULT_BRANCH)}: "
                        "an approved release is published only after the merge")
    aw, rp = check_inputs(path) if kind != "bronze" else (None, None)
    problems = licensing.check_package(path, kind=kind, awards_file=aw, reep_entities=rp)
    if problems:
        raise PackageRefused(f"{tag}: not publishable: {problems}")
    return ghrelease.publish(api or _api(), path, tag, kind=kind, title=title, notes=notes,
                             target=target, work=EXPORT / "publish")


def release_state(tag: str, api: ghrelease.GitHubAPI | None = None) -> str:
    """absent | draft | public (a public release may still need to be verified: publish() does it)."""
    same = [r for r in (api or _api()).releases() if r["tag_name"] == tag]
    return "absent" if not same else ("draft" if all(r["draft"] for r in same) else "public")


def list_releases(prefix: str, api: ghrelease.GitHubAPI | None = None) -> list[dict]:
    rows = [{"tag": r["tag_name"], "id": r["id"], "prerelease": r["prerelease"], "draft": r["draft"],
             "created_at": r.get("published_at") or r.get("created_at")} for r in (api or _api()).releases()]
    return sorted((r for r in rows if r["tag"].startswith(prefix)), key=lambda r: r["created_at"] or "", reverse=True)


def latest_approved(api: ghrelease.GitHubAPI | None = None) -> str | None:
    rows = [r for r in list_releases("data-", api) if not r["prerelease"] and not r["draft"]]
    return rows[0]["tag"] if rows else None


def prune_candidates(today: dt.date | None = None, api: ghrelease.GitHubAPI | None = None) -> list[str]:
    """Delete candidate releases (and drafts left by interrupted candidate runs) older than KEEP_CANDIDATE_DAYS.
    Approved and bronze releases are never deleted."""
    api = api or _api()
    today = today or dt.date.today()
    removed = []
    for r in list_releases("candidate-", api):
        age = (today - dt.date.fromisoformat((r["created_at"] or today.isoformat())[:10])).days
        if (r["prerelease"] or r["draft"]) and age > KEEP_CANDIDATE_DAYS:
            api.delete_release(r["id"])
            if not r["draft"]:
                api.delete_tag(r["tag"])
            removed.append(r["tag"])
    return removed


def download(tag: str | None, dest: Path, *, kind: str | None = None, api: ghrelease.GitHubAPI | None = None) -> Path:
    """Download a public data release (the latest approved one when tag is None) and verify every checksum; with
    `kind` (always "approved" for tag None) the manifest must say that kind: a candidate is never restored as approved."""
    api = api or _api()
    if tag is None:
        tag, kind = latest_approved(api), "approved"
    if tag is None:
        raise FileNotFoundError("no approved data release published yet")
    rel = [r for r in api.releases() if r["tag_name"] == tag and not r["draft"]]
    if len(rel) != 1:
        raise FileNotFoundError(f"release {tag}: {len(rel)} public releases carry this tag")
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for a in api.assets(rel[0]["id"]):
        api.download_asset(a["id"], dest / a["name"])
    bad = verify_dir(dest)
    if bad:
        raise RuntimeError(f"release {tag}: corrupted assets {bad}")
    got = json.loads((dest / "release-manifest.json").read_text(encoding="utf-8")).get("kind")
    if kind and got != kind:
        raise RuntimeError(f"release {tag} is a {got!r} release, not {kind!r}")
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


def roundtrip(path: Path, reference: Path) -> dict:
    """Check a downloaded release against the package it was published from: same assets byte for byte, every
    metadata table restores into an empty warehouse with the row count of the package's own Parquet file, and the app
    data unpacks."""
    import duckdb

    from . import pipeline
    bad = verify_dir(path)
    ref = {f.name: sha256_file(f) for f in reference.iterdir() if f.is_file()}
    got = {f.name: sha256_file(f) for f in path.iterdir() if f.is_file()}
    differs = sorted(n for n in set(ref) | set(got) if ref.get(n) != got.get(n))
    with tempfile.TemporaryDirectory() as tmp:
        c2 = pipeline.connect(Path(tmp) / "w.duckdb")
        counts = restore_meta(c2, path)
        c2.close()
        mem = duckdb.connect()
        expected = {t: mem.execute(f"select count(*) from read_parquet('{reference / f'meta-{t}.parquet'}')").fetchone()[0]
                    for t in counts}
        mem.close()
        app = Path(tmp) / "app"
        files = 0
        if not bad:
            restore_app_data(path, app)
            files = sum(1 for p in app.rglob("*") if p.is_file())
    mismatch = {t: (counts[t], expected[t]) for t in counts if counts[t] != expected[t]}
    return {"checksums_ok": not bad and not differs, "bad_assets": bad + differs, "meta_tables": len(counts),
            "meta_mismatch": mismatch, "app_files": files, "ok": not bad and not differs and not mismatch and files > 0}
