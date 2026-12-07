"""Command line of the data platform: `uv run python -m trivela_data.platform <command>` (from data/).

Commands (docs/data-pipeline/operations.md):
  discover   ask every upstream for its version, compare with the watermarks (no download)
  ingest     download what changed into bronze and load silver (idempotent)
  build      rebuild gold/transfermarkt_compat.duckdb from silver
  quality    data-quality checks (+ gold against bronze) -> reports
  coverage   coverage matrix -> reports
  generate   run the existing generators on gold into a staging copy of the app data
  parity     compare the staged app data with the committed baseline -> reports
  baseline   write data/baseline/ from a Transfermarkt file and an app-data directory
  apply      copy the staged app data into apps/web/public/data (only if the gates passed)
  release    package the run (meta, reports, app data, checksums) and publish it on GitHub Releases
  restore    download a release: metadata into the warehouse (--meta) or the app data (--app-data)
  run        everything above in order, stopping at the first blocking failure
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from ..paths import PACKS_OUT
from . import coverage, parity, pipeline, quality, release
from .paths import BASELINE_DIR, BRONZE, DB, EXPORT, GOLD_TM, LEGACY_TM_DB, REPORTS, WAREHOUSE

STAGED = EXPORT / "app-data"


def _reports_dir(run_id: str) -> Path:
    d = REPORTS / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _latest_tm_bronze(con) -> Path | None:
    row = con.execute("select version from meta.source_watermarks where source_id = 'transfermarkt'").fetchone()
    if not row:
        return None
    p = BRONZE / "transfermarkt" / row[0] / "transfermarkt-datasets.duckdb"
    return p if p.exists() else None


def _adapter_kwargs(a) -> dict:
    return {"tm_file": Path(a.tm_file) if a.tm_file else None, "reep_dir": Path(a.reep_dir) if a.reep_dir else None,
            "of_dirs": {k: Path(v) for k, v in (("openfootball_world", a.of_world_dir),
                                                ("openfootball_leagues", a.of_leagues_dir)) if v},
            "evaluation": a.evaluation}


def cmd_discover(a) -> int:
    from .adapters import ADAPTERS
    con = pipeline.connect()
    changed = False
    for ad in ADAPTERS(**_adapter_kwargs(a)):
        try:
            d = ad.discover()
        except Exception as e:  # noqa: BLE001
            print(f"{ad.source_id:24} {'-':12} {type(e).__name__}: {e}")
            continue
        wm = pipeline.watermark(con, ad.source_id, ad.dataset_id)
        same = bool(wm and d.upstream_ref and d.upstream_ref == wm["upstream_ref"])
        changed |= not same
        print(f"{ad.source_id:24} {'unchanged' if same else 'CHANGED':12} {d.upstream_ref}")
    con.close()
    if a.exit_code:
        return 0 if changed else 3          # 3: nothing to do (used by the workflow)
    return 0


def cmd_ingest(a) -> int:
    con = pipeline.connect()
    run_id = a.run_id or pipeline.start_run(con)
    res = pipeline.ingest(con, run_id, a.source or None, force=a.force, **_adapter_kwargs(a))
    print(json.dumps(res, indent=1))
    con.close()
    return 1 if a.strict and "failed" in res.values() else 0


def cmd_build(a) -> int:
    con = pipeline.connect()
    print(json.dumps(pipeline.build_gold(con), indent=1))
    con.close()
    return 0


def cmd_quality(a) -> int:
    con = pipeline.connect()
    run_id = a.run_id or con.execute("select max(run_id) from meta.pipeline_runs").fetchone()[0]
    bronze = _latest_tm_bronze(con)
    dp = parity.dataset_parity(bronze, GOLD_TM) if bronze and GOLD_TM.exists() else None
    res = quality.run(con, run_id, dataset_parity=dp)
    d = _reports_dir(run_id)
    (d / "quality.md").write_text(quality.to_markdown(res), encoding="utf-8")
    (d / "quality.json").write_text(quality.to_json(res), encoding="utf-8")
    if dp:
        (d / "dataset-parity.json").write_text(json.dumps(dp, indent=1), encoding="utf-8")
    con.close()
    bad = quality.blocking(res)
    for r in bad:
        print(f"BLOCKING {r.check_id}: {r.metric} {r.details}", file=sys.stderr)
    print(f"quality: {len(res)} checks, {len(bad)} blocking -> {d / 'quality.md'}")
    return 1 if bad else 0


def cmd_coverage(a) -> int:
    con = pipeline.connect()
    run_id = a.run_id or con.execute("select max(run_id) from meta.pipeline_runs").fetchone()[0]
    n = coverage.build(con, run_id)
    (_reports_dir(run_id) / "coverage.md").write_text(coverage.to_markdown(con, run_id), encoding="utf-8")
    print(f"coverage: {n} rows")
    con.close()
    return 0


def cmd_generate(a) -> int:
    if not GOLD_TM.exists():
        print("gold missing: run `build` first", file=sys.stderr)
        return 1
    pipeline.generate(Path(a.out) if a.out else STAGED)
    return 0


def cmd_parity(a) -> int:
    packs = Path(a.packs) if a.packs else STAGED
    rep = parity.output_parity(packs, reference_dir=PACKS_OUT)
    con = pipeline.connect()
    run_id = a.run_id or con.execute("select max(run_id) from meta.pipeline_runs").fetchone()[0] or "manual"
    con.close()
    d = _reports_dir(run_id)
    dp = d / "dataset-parity.json"
    if dp.exists():
        rep["dataset"] = json.loads(dp.read_text(encoding="utf-8"))
    (d / "parity.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    (d / "parity.md").write_text(parity.to_markdown(rep), encoding="utf-8")
    print(f"parity: {rep['status']} -> {d / 'parity.md'}")
    return 1 if parity.blocking(rep) else 0


def cmd_baseline(a) -> int:
    from .baseline import write_baseline
    tm = Path(a.tm_db) if a.tm_db else None
    if tm is None and DB.exists():
        con = pipeline.connect()
        tm = _latest_tm_bronze(con)          # the Transfermarkt version the warehouse was built from
        con.close()
    tm = tm or LEGACY_TM_DB
    packs = Path(a.packs) if a.packs else PACKS_OUT
    if BASELINE_DIR.joinpath("baseline.json").exists() and not a.accept:
        print("a baseline already exists: pass --accept to replace it after reviewing the parity report", file=sys.stderr)
        return 1
    data = write_baseline(tm, packs, note=a.note or "")
    print(f"baseline: {data['outputs']['pack_count']} packs, {data['outputs']['questions_total']} questions, "
          f"{data['outputs']['entities']['count']} entities -> {BASELINE_DIR}")
    return 0


def cmd_apply(a) -> int:
    src = Path(a.packs) if a.packs else STAGED
    run_id = a.run_id
    if run_id:
        rep = json.loads((REPORTS / run_id / "parity.json").read_text(encoding="utf-8"))
        q = json.loads((REPORTS / run_id / "quality.json").read_text(encoding="utf-8"))
        if parity.blocking(rep) or any(r["status"] == "fail" for r in q):
            print("gates failed: app data not applied", file=sys.stderr)
            return 1
        if rep["status"] in ("identical", "normalization"):
            print("app data unchanged (only the manifest clock would differ): nothing applied")
            return 0
    tmp = PACKS_OUT.with_name("data.apply")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(src, tmp)
    old = PACKS_OUT.with_name("data.old")
    shutil.rmtree(old, ignore_errors=True)
    PACKS_OUT.rename(old)
    tmp.rename(PACKS_OUT)
    shutil.rmtree(old)
    print(f"applied {src} -> {PACKS_OUT}")
    return 0


def cmd_release(a) -> int:
    con = pipeline.connect()
    run_id = a.run_id or con.execute("select max(run_id) from meta.pipeline_runs").fetchone()[0]
    d = REPORTS / run_id
    reports = {f.name: f.read_text(encoding="utf-8") for f in sorted(d.glob("*")) if f.suffix in (".md", ".json")} if d.exists() else {}
    tag = a.tag or f"data-{run_id[:8]}-{run_id[-6:]}"
    con.execute("update meta.pipeline_runs set release_tag = ? where run_id = ?", [tag, run_id])
    out = release.package(con, run_id, packs_dir=Path(a.packs) if a.packs else PACKS_OUT, reports=reports)
    bad = release.verify_dir(out)
    if bad:
        print(f"package corrupted: {bad}", file=sys.stderr)
        return 1
    bronze = con.execute("select source_id, version from meta.source_watermarks order by 1").fetchall()
    con.close()
    print(f"packaged {out} ({len(list(out.iterdir()))} files, checksums verified)")
    if a.dry_run:
        return 0
    for sid, version in bronze:
        btag = f"bronze-{sid}-{version}"
        if release.release_exists(btag):
            continue
        b = release.bronze_bundle(sid, version, EXPORT / "bronze")
        if b is None:
            continue
        bdir = b if b.is_dir() else b.parent / f"_{btag}"
        if not b.is_dir():
            shutil.rmtree(bdir, ignore_errors=True)
            bdir.mkdir(parents=True)
            shutil.move(str(b), bdir / b.name)
        release.publish(bdir, btag, title=f"Bronze {sid} {version}",
                        notes=f"Copia immutabile della fonte {sid} versione {version} (licenza: {release.registry.SOURCES[sid].licence}).")
    release.publish(out, tag, title=f"Dati {run_id}", notes=(d / "summary.md").read_text(encoding="utf-8")
                    if (d / "summary.md").exists() else f"Run {run_id}")
    con = pipeline.connect()
    con.execute("update meta.pipeline_runs set published_at = ? where run_id = ?", [release.now(), run_id])
    con.close()
    if not a.no_prune:
        print("pruned:", release.prune())
    print(f"published {tag}")
    return 0


def cmd_restore(a) -> int:
    dest = EXPORT / "restore"
    path = release.download(a.tag, dest)
    if a.app_data:
        release.restore_app_data(path, PACKS_OUT)
        print(f"app data restored from {a.tag or 'latest'} into {PACKS_OUT}")
    if a.meta or not a.app_data:
        con = pipeline.connect()
        print(json.dumps(release.restore_meta(con, path), indent=1))
        con.close()
    return 0


def cmd_run(a) -> int:
    """The daily job (also runnable locally)."""
    steps = {}
    if a.restore:
        try:
            path = release.download(None, EXPORT / "restore")
            con = pipeline.connect()
            steps["restore"] = release.restore_meta(con, path)
            con.close()
        except FileNotFoundError:
            steps["restore"] = "no previous release"
    con = pipeline.connect()
    run_id = pipeline.start_run(con)
    a.run_id = run_id
    steps["ingest"] = pipeline.ingest(con, run_id, force=a.force, **_adapter_kwargs(a))
    con.close()
    print(json.dumps(steps, indent=1, default=str))
    if steps["ingest"].get("transfermarkt/transfermarkt-datasets.duckdb") == "failed":
        print("Transfermarkt ingestion failed: nothing rebuilt, previous data stays in place", file=sys.stderr)
        _finish(run_id, "failed", steps)
        return 1
    for name, fn in (("build", cmd_build), ("quality", cmd_quality), ("coverage", cmd_coverage),
                     ("generate", cmd_generate), ("parity", cmd_parity)):
        code = fn(a)
        steps[name] = code
        if code:
            _finish(run_id, "blocked", steps)
            print(f"stopped at {name}", file=sys.stderr)
            return code
    _summary(run_id, steps)
    if a.apply:
        steps["apply"] = cmd_apply(a)
    _finish(run_id, "ok", steps)
    if a.release:
        return cmd_release(a)
    return 0


def _finish(run_id: str, status: str, steps: dict) -> None:
    con = pipeline.connect()
    pipeline.finish_run(con, run_id, status, steps)
    con.close()


def _summary(run_id: str, steps: dict) -> None:
    d = REPORTS / run_id
    rep = json.loads((d / "parity.json").read_text(encoding="utf-8"))
    con = pipeline.connect()
    src = con.execute("""select source_id, version, data_as_of, retrieved_at from meta.source_watermarks order by 1""").fetchall()
    con.close()
    lines = [f"# Aggiornamento dati {run_id}", "", (f"Parità dei pacchetti: **{rep['status']}** · domande "
             f"{rep['questions_total'][0]} → {rep['questions_total'][1]}"), "", "| fonte | versione | dati al | scaricata |",
             "|---|---|---|---|"]
    lines += [f"| {s} | {v} | {(d_ or '')[:10]} | {(r or '')[:19]} |" for s, v, d_, r in src]
    lines += ["", "Esito dei passi: `" + json.dumps(steps, default=str) + "`", "",
              "Rapporti completi: parity.md, quality.md, coverage.md (asset della release)."]
    (d / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m trivela_data.platform", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--run-id")
        sp.add_argument("--tm-file", help="use a local copy of the Transfermarkt DuckDB file (checksummed like a download)")
        sp.add_argument("--reep-dir", help="use a local copy of a Reep release (verified against its release.json)")
        sp.add_argument("--of-world-dir", help="use a local clone of openfootball/world")
        sp.add_argument("--of-leagues-dir", help="use a local clone of openfootball/leagues")
        sp.add_argument("--evaluation", action="store_true", help="also run evaluation sources (sandbox only)")
        sp.add_argument("--force", action="store_true")
        sp.add_argument("--packs")
        sp.add_argument("--out")
        return sp

    common(sub.add_parser("discover")).add_argument("--exit-code", action="store_true")
    sp = common(sub.add_parser("ingest"))
    sp.add_argument("--source", action="append")
    sp.add_argument("--strict", action="store_true")
    for name in ("build", "quality", "coverage", "generate", "parity", "apply"):
        common(sub.add_parser(name))
    sp = common(sub.add_parser("baseline"))
    sp.add_argument("--tm-db")
    sp.add_argument("--accept", action="store_true")
    sp.add_argument("--note")
    sp = common(sub.add_parser("release"))
    sp.add_argument("--tag")
    sp.add_argument("--dry-run", action="store_true")
    sp.add_argument("--no-prune", action="store_true")
    sp = sub.add_parser("restore")
    sp.add_argument("--tag")
    sp.add_argument("--meta", action="store_true")
    sp.add_argument("--app-data", action="store_true")
    sp = common(sub.add_parser("run"))
    sp.add_argument("--restore", action="store_true", help="first load the metadata of the latest data release")
    sp.add_argument("--apply", action="store_true", help="copy the staged app data into apps/web/public/data")
    sp.add_argument("--release", action="store_true", help="publish the run on GitHub Releases")
    sp.add_argument("--tag")
    sp.add_argument("--dry-run", action="store_true")
    sp.add_argument("--no-prune", action="store_true")
    a = p.parse_args(argv)
    WAREHOUSE.mkdir(parents=True, exist_ok=True)
    return {"discover": cmd_discover, "ingest": cmd_ingest, "build": cmd_build, "quality": cmd_quality,
            "coverage": cmd_coverage, "generate": cmd_generate, "parity": cmd_parity, "baseline": cmd_baseline,
            "apply": cmd_apply, "release": cmd_release, "restore": cmd_restore, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
