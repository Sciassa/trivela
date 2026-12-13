"""Command line of the data platform: `uv run python -m trivela_data.platform <command>` (from data/).

Automatic lifecycle (docs/data-pipeline/operations.md), run by .github/workflows/data-platform.yml (candidate, approve,
pr-checks) and data-verify.yml (verify):
  candidate  newest upstream versions (+ monthly refresh of data/static) -> gates -> if something changed: app data,
             baseline, approved-state proposal and exceptions proposal in the working tree (for the pull request)
             and a candidate prerelease package (--prepare-release)
  approve    after a merge: rebuild exactly the approved versions, require the committed app data byte for byte,
             package the approved release and the public bronze (--prepare-release)
  verify     check of a pull request: like approve, plus zero-loss parity against the default branch;
             --prepare-candidate packages a candidate prerelease of the pull request
  publish    after the tests: publish the packages of the plan (resumable, verified), round trip and pruning

Nothing is published by candidate/approve/verify themselves: the workflow runs `publish` only when every earlier step,
the tests included, has passed.

Single steps (local use, debugging):
  discover · ingest · build · quality · coverage · generate · parity · baseline · apply · release · restore · run
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ..paths import PACKS_OUT
from . import (
    coverage,
    ghrelease,
    licensing,
    parity,
    perimeter,
    pipeline,
    quality,
    registry,
    release,
    state,
    static_refresh,
)
from .baseline import domain_counts, outputs_fingerprint, write_baseline
from .paths import BASELINE, BASELINE_DIR, BRONZE, DB, EXPORT, GOLD_TM, LEGACY_TM_DB, REPORTS, STAGING, WAREHOUSE

STAGED = EXPORT / "app-data"


class Blocked(Exception):
    """A gate refused the run: nothing is applied or published."""


# ---- helpers -----------------------------------------------------------------------------------------------------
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
    return {"tm_file": Path(a.tm_file) if getattr(a, "tm_file", None) else None,
            "reep_dir": Path(a.reep_dir) if getattr(a, "reep_dir", None) else None,
            "of_dirs": {k: Path(v) for k, v in (("openfootball_world", getattr(a, "of_world_dir", None)),
                                                ("openfootball_leagues", getattr(a, "of_leagues_dir", None))) if v},
            "evaluation": getattr(a, "evaluation", False)}


def _output(**kv) -> None:
    """GitHub Actions step outputs (and a copy on stdout)."""
    path = os.environ.get("GITHUB_OUTPUT")
    for k, v in kv.items():
        print(f"::{k}={v}")
        if path:
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{k}={str(v).lower() if isinstance(v, bool) else v}\n")


def _step_summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def _baseline_sha() -> str | None:
    return hashlib.sha256(BASELINE.read_bytes()).hexdigest() if BASELINE.exists() else None


@dataclass
class Ctx:
    con: object
    run_id: str
    outcomes: dict
    release_dir: Path | None
    static_reports: list = field(default_factory=list)
    quality: list = field(default_factory=list)
    dataset: dict | None = None
    reports: Path | None = None


def _restore_latest(con) -> Path | None:
    """Metadata of the last approved release (crosswalk, history) and the directory to reuse sources from."""
    try:
        path = release.download(None, EXPORT / "restore")
    except Exception as e:  # noqa: BLE001 - first run, no network to GitHub, or no gh: start from the sources only
        print(f"[restore] no approved release used: {type(e).__name__}: {e}", file=sys.stderr)
        return None
    release.restore_meta(con, path)
    return path


def _pipeline(a, *, mode: str, approved: dict | None, refresh_static: bool) -> Ctx:
    con = pipeline.connect()
    run_id = pipeline.start_run(con)
    a.run_id = run_id
    rel = _restore_latest(con) if a.use_releases else None
    outcomes = pipeline.ingest_all(con, run_id, approved=approved, mode=mode, release_dir=rel, force=a.force,
                                   **_adapter_kwargs(a))
    ctx = Ctx(con, run_id, outcomes, rel, reports=_reports_dir(run_id))
    blockers = pipeline.blocking_failures(outcomes, approved)
    if blockers:
        raise Blocked("sources not available: " + "; ".join(blockers))
    pipeline.build_gold(con)
    if refresh_static:
        ctx.static_reports = static_refresh.refresh_due(tm_db=GOLD_TM, staging=STAGING, force=a.refresh_static_now)
        (ctx.reports / "static.md").write_text(static_refresh.to_markdown(ctx.static_reports), encoding="utf-8")
        if any(r["status"] == "changed" for r in ctx.static_reports):
            # every source registered on a file of data/static (intl_lineups.json belongs to two of them)
            static_ids = {s.id for s in registry.SOURCES.values() if s.kind == "repo_static"}
            # and the sources that depend on one (none today: kept for a source pinned by a static file)
            static_ids = sorted(static_ids | {s.id for s in registry.SOURCES.values() if set(s.depends_on) & static_ids})
            outcomes.update(pipeline.ingest_all(con, run_id, approved=approved, mode="latest", only=static_ids,
                                                **_adapter_kwargs(a)))
    bronze = _latest_tm_bronze(con)
    ctx.dataset = parity.dataset_parity(bronze, GOLD_TM)
    ctx.quality = quality.run(con, run_id, dataset_parity=ctx.dataset)
    (ctx.reports / "quality.md").write_text(quality.to_markdown(ctx.quality), encoding="utf-8")
    (ctx.reports / "quality.json").write_text(quality.to_json(ctx.quality), encoding="utf-8")
    coverage.build(con, run_id)
    (ctx.reports / "coverage.md").write_text(coverage.to_markdown(con, run_id), encoding="utf-8")
    aw, rp = perimeter.bronze_inputs(con := ctx.con)
    (ctx.reports / "perimeter.md").write_text(
        perimeter.to_markdown(outcomes, aw, perimeter.check_warehouse(con, awards_file=aw, reep_entities=rp)),
        encoding="utf-8")
    bad = quality.blocking(ctx.quality)
    if bad:
        raise Blocked("quality: " + "; ".join(f"{r.check_id} ({r.metric})" for r in bad))
    con.execute("checkpoint")
    pipeline.generate(STAGED)
    ok, detail = pipeline.check_snapshot(STAGED, con)
    if not ok:
        raise Blocked(f"the date declared by the questions does not match the data: {detail}")
    return ctx


def _sources_md(ctx: Ctx, approved: dict | None) -> str:
    lines = ["| fonte | esito | versione approvata | versione di questa run | dati al | note |", "|---|---|---|---|---|---|"]
    rows = dict(ctx.con.execute("select source_id, data_as_of from meta.source_watermarks").fetchall())
    for sid, o in sorted(ctx.outcomes.items()):
        lines.append(f"| {sid} | {o.status} | {state.version_of(approved, sid) or '—'} | {o.version or '—'} | "
                     f"{(rows.get(sid) or '')[:10]} | {'; '.join(o.notes + ([o.error] if o.error else []))[:200].replace('|', '/')} |")
    return "\n".join(lines) + "\n"


def _apply_staged() -> None:
    tmp = PACKS_OUT.with_name("data.apply")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(STAGED, tmp)
    old = PACKS_OUT.with_name("data.old")
    shutil.rmtree(old, ignore_errors=True)
    PACKS_OUT.rename(old)
    tmp.rename(PACKS_OUT)
    shutil.rmtree(old)


def _finish(ctx: Ctx | None, status: str, steps: dict) -> None:
    if ctx is None:
        return
    pipeline.finish_run(ctx.con, ctx.run_id, status, steps)
    ctx.con.close()


# ---- lifecycle commands ------------------------------------------------------------------------------------------
def cmd_candidate(a) -> int:
    ref = os.environ.get("TRIVELA_APPROVED_REF") or None
    approved = state.load(ref)
    ctx = None
    try:
        ctx = _pipeline(a, mode="latest", approved=approved, refresh_static=a.refresh_static)
        changes = {sid: (state.version_of(approved, sid), o.version) for sid, o in ctx.outcomes.items()
                   if o.status not in ("skipped", "failed") and o.version and o.version != state.version_of(approved, sid)}
        static_changed = [r for r in ctx.static_reports if r["status"] == "changed"]
        if not changes and not static_changed and not a.force:
            print("no source changed since the approved state: nothing to propose")
            _output(changed=False, app_changed=False, needs_approval=False)
            _finish(ctx, "unchanged", {"changes": {}})
            return 0
        base = parity.load_baseline(ref)
        bronze = _latest_tm_bronze(ctx.con)
        rep = parity.output_parity(STAGED, reference_dir=PACKS_OUT, approved=base) if base else None
        domains = parity.domain_parity(domain_counts(bronze), base[0]["domains"],
                                       parity.load_exceptions(base[2])) if base else None
        if rep is not None:
            rep["dataset"], rep["domains"] = ctx.dataset, domains
            (ctx.reports / "parity.md").write_text(parity.to_markdown(rep), encoding="utf-8")
            (ctx.reports / "parity.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
            structural = (ctx.dataset["status"] == "regression" or rep["public_ids"]["lost_prefixes"]
                          or rep["manifest"]["status"] == "regression" or rep["entities"]["lost_fields"]
                          or any(g.get("lost_fields") or g.get("why") for g in rep["games"].values())
                          or any(g.get("why") for g in rep["content"]["games"].values()))
            if structural:
                raise Blocked("structural regression (missing pack, field or id family, or gold differs from bronze)")
        tag = f"candidate-{dt.date.today():%Y%m%d}-{ctx.run_id[-6:]}"
        proposal = parity.propose_exceptions(rep, candidate=tag, domains=domains) if rep else None
        app_changed = outputs_fingerprint(STAGED) != outputs_fingerprint(PACKS_OUT)
        if a.dry_run:
            print(json.dumps({"changes": changes, "app_changed": app_changed, "needs_approval": bool(proposal)}, indent=1))
            _finish(ctx, "dry_run", {"changes": changes})
            return 0
        if app_changed:
            _apply_staged()
        if app_changed or "transfermarkt" in changes or base is None:
            write_baseline(bronze, PACKS_OUT, note=f"Candidate {tag}")
        if proposal:
            (BASELINE_DIR / "exceptions.json").write_text(json.dumps(proposal, ensure_ascii=False, indent=1) + "\n",
                                                          encoding="utf-8")
        new_state = state.from_warehouse(ctx.con, candidate=tag, baseline_sha256=_baseline_sha(),
                                         app_data_sha256=outputs_fingerprint(PACKS_OUT))
        state.write(new_state)
        summary = _summary(ctx, approved, tag, changes, rep, proposal, app_changed)
        (ctx.reports / "summary.md").write_text(summary, encoding="utf-8")
        pr_body = PR_BODY_DIR / f"{ctx.run_id}.md"            # for the pull request only: never inside a release
        pr_body.parent.mkdir(parents=True, exist_ok=True)
        pr_body.write_text(_pr_body(ctx, summary), encoding="utf-8")
        _step_summary(summary)
        if a.prepare_release:
            # packaged and checked now, published by `publish` only after the tests of the workflow have passed
            out = release.package(ctx.con, ctx.run_id, packs_dir=PACKS_OUT, reports=_report_files(ctx), kind="candidate",
                                  state=new_state, out=EXPORT / "releases" / tag)
            _write_plan([_entry(out, tag, "candidate", f"Candidate {tag}", summary)])
        _output(changed=True, app_changed=app_changed, needs_approval=bool(proposal), tag=tag,
                pr_body=str(pr_body))
        _finish(ctx, "candidate", {"changes": changes, "app_changed": app_changed, "needs_approval": bool(proposal)})
        return 0
    except (Blocked, release.PackageRefused) as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        _step_summary(f"## Candidate bloccata\n\n{e}\n")
        _output(changed=False, blocked=True)
        _finish(ctx, "blocked", {"blocked": str(e)})
        return 1


def _rebuild_approved(a, *, label: str) -> tuple[Ctx, dict]:
    approved = state.load()
    if approved is None:
        raise Blocked("no approved state (data/state/approved.json)")
    ctx = _pipeline(a, mode="pinned", approved=approved, refresh_static=False)
    static_ids = {s.id for s in registry.SOURCES.values() if s.kind == "repo_static"}
    mism = {sid: (state.version_of(approved, sid), o.version) for sid, o in ctx.outcomes.items()
            if sid not in static_ids and o.status not in ("skipped",) and state.version_of(approved, sid)
            and o.version != state.version_of(approved, sid)}
    if mism:
        raise Blocked(f"{label}: these sources could not be rebuilt at their approved version: {mism}")
    if outputs_fingerprint(STAGED) != outputs_fingerprint(PACKS_OUT):
        rep = parity.output_parity(STAGED, reference_dir=PACKS_OUT, ref=None)
        (ctx.reports / "parity.md").write_text(parity.to_markdown(rep), encoding="utf-8")
        raise Blocked(f"{label}: the approved sources do not give the committed app data (see parity.md: {rep['status']})")
    return ctx, approved


def cmd_approve(a) -> int:
    ctx = None
    try:
        ctx, approved = _rebuild_approved(a, label="approve")
        fp = outputs_fingerprint(PACKS_OUT)
        h = hashlib.sha256((state.sha256(approved) + fp).encode()).hexdigest()[:10]
        tag = f"data-{(approved.get('data_as_of') or 'nodate').replace('-', '')}-{h}"
        summary = _summary(ctx, approved, tag, {}, None, None, False, approved_release=True)
        (ctx.reports / "summary.md").write_text(summary, encoding="utf-8")
        out = release.package(ctx.con, ctx.run_id, packs_dir=PACKS_OUT, reports=_report_files(ctx), kind="approved",
                              state=approved, out=EXPORT / "releases" / tag)
        bad = release.verify_dir(out)
        if bad:
            raise Blocked(f"package corrupted: {bad}")
        _step_summary(summary)
        if a.prepare_release:
            entries = []
            for sid, version in ctx.con.execute("select source_id, version from meta.source_watermarks order by 1").fetchall():
                b = release.bronze_bundle(sid, version, EXPORT / "bronze")     # None: no public bronze for this source
                if b is not None:
                    entries.append(_entry(b, f"bronze-{sid}-{version}", "bronze", f"Bronze {sid} {version}",
                                          f"Copia immutabile di {sid} versione {version} "
                                          f"(licenza: {registry.SOURCES[sid].licence})."))
            entries.append(_entry(out, tag, "approved", f"Dati approvati {approved.get('data_as_of')}", summary))
            _write_plan(entries, prune=True)
        _output(prepared=bool(a.prepare_release), tag=tag)
        _finish(ctx, "prepared", {"tag": tag})      # approved and public only once `publish` has verified it
        return 0
    except (Blocked, release.PackageRefused) as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        _step_summary(f"## Pubblicazione approvata bloccata\n\n{e}\n")
        _finish(ctx, "blocked", {"blocked": str(e)})
        return 1


def cmd_verify(a) -> int:
    ctx = None
    try:
        ctx, approved = _rebuild_approved(a, label="verify")
        ref = os.environ.get("TRIVELA_APPROVED_REF") or None
        base = parity.load_baseline(ref) if ref else None
        lines = [f"# Verifica della pull request {ctx.run_id}", "",
                 ("Le fonti alle versioni dello stato proposto (`data/state/approved.json`) ricostruiscono i dati "
                 "dell'app committati **byte per byte**."), "", _sources_md(ctx, approved)]
        if base is None and ref:
            # no baseline on the default branch yet (the pull request that creates it): its committed packs are the
            # approved content, compared question by question and fact by fact
            rep = parity.content_report(PACKS_OUT, ref)
            (ctx.reports / "parity.md").write_text("# Rapporto di parità\n" + "\n".join(parity.content_markdown(rep)) + "\n",
                                                   encoding="utf-8")
            lines.append(f"Nessuna baseline approvata su `{ref}`: questa PR crea la prima. Contenuto contro i pacchetti "
                         f"di `{ref}`, domanda per domanda e fatto per fatto: **{rep['status']}**.")
            if rep["status"] == "regression":
                raise Blocked(f"content parity against the packs of {ref}: regression (see parity.md)")
        elif base is None:
            lines.append("Nessuna baseline approvata: questa PR crea la prima.")
        else:
            rep = parity.output_parity(PACKS_OUT, approved=base)
            (ctx.reports / "parity.md").write_text(parity.to_markdown(rep), encoding="utf-8")
            lines.append(f"Parità contro la baseline approvata di `{ref}`: **{rep['status']}**.")
            if parity.blocking(rep):
                raise Blocked(f"zero-loss parity against {ref}: {rep['status']} (see parity.md)")
        if a.prepare_candidate:
            tag = f"candidate-{dt.date.today():%Y%m%d}-{ctx.run_id[-6:]}"
            out = release.package(ctx.con, ctx.run_id, packs_dir=PACKS_OUT, reports=_report_files(ctx), kind="candidate",
                                  state=approved, out=EXPORT / "releases" / tag)
            lines.append(f"Candidate `{tag}` pronta: viene pubblicata e riscaricata solo dopo i test.")
            _write_plan([_entry(out, tag, "candidate", f"Candidate {tag} (verifica PR)", "\n".join(lines))],
                        roundtrip=True)
        text = "\n".join(lines) + "\n"
        (ctx.reports / "summary.md").write_text(text, encoding="utf-8")
        _step_summary(text)
        _finish(ctx, "verified", {})
        return 0
    except (Blocked, release.PackageRefused) as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        _step_summary(f"## Verifica bloccata\n\n{e}\n")
        _finish(ctx, "blocked", {"blocked": str(e)})
        return 1


PLAN = EXPORT / "publish-plan.json"
PR_BODY_DIR = EXPORT / "pr-body"


def _entry(path: Path, tag: str, kind: str, title: str, notes: str) -> dict:
    notes_file = path.parent / f"{tag}.notes.md"
    notes_file.write_text(notes, encoding="utf-8")
    return {"dir": str(path), "tag": tag, "kind": kind, "title": title, "notes_file": str(notes_file)}


def _write_plan(entries: list[dict], *, roundtrip: bool = False, prune: bool = False) -> None:
    """What `publish` will do once the tests have passed (the packages are already built and checked)."""
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps({"releases": entries, "roundtrip": roundtrip, "prune": prune,
                                "target": release.build_target()}, indent=1), encoding="utf-8")
    _output(publish_plan=str(PLAN))


def cmd_publish(a) -> int:
    """Publish the releases of a plan written by candidate/approve/verify, in order, each one resumably and verified
    (ghrelease.publish). Any refusal (licence, perimeter) or mismatch stops at once; what is already public stays."""
    plan = json.loads(Path(a.plan or PLAN).read_text(encoding="utf-8"))
    lines = ["## Pubblicazione", ""]
    try:
        for e in plan["releases"]:
            path = Path(e["dir"])
            o = release.publish(path, e["tag"], kind=e["kind"], title=e["title"],
                                notes=Path(e["notes_file"]).read_text(encoding="utf-8"), target=plan.get("target"))
            lines.append(f"- `{e['tag']}` ({e['kind']}): {o.status}" + (f" — {'; '.join(o.notes)}" if o.notes else ""))
            print(f"{e['tag']}: {o.status} {o.notes}")
            if plan.get("roundtrip") and e["kind"] == "candidate":
                rt = release.roundtrip(release.download(e["tag"], EXPORT / "roundtrip", kind="candidate"), path)
                lines.append(f"  - riscaricata: checksum {'ok' if rt['checksums_ok'] else 'ERRATI'}, "
                             f"{rt['meta_tables']} tabelle di metadati ripristinate "
                             f"{'identiche' if not rt['meta_mismatch'] else 'DIVERSE: ' + str(rt['meta_mismatch'])}, "
                             f"{rt['app_files']} file dell'app")
                if not rt["ok"]:
                    raise Blocked(f"round trip of {e['tag']} failed: {rt}")
        if plan.get("prune"):
            removed = release.prune_candidates()
            lines.append(f"- candidate più vecchie di {release.KEEP_CANDIDATE_DAYS} giorni tolte: {len(removed)}")
    except (Blocked, release.PackageRefused, ghrelease.ReleaseMismatch) as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        _step_summary("\n".join(lines) + f"\n\n**Pubblicazione bloccata**: {e}\n")
        return 1
    _step_summary("\n".join(lines) + "\n")
    return 0


def _report_files(ctx: Ctx) -> dict[str, str]:
    """The reports a release carries: only the ones licensing.REPORTS declares (a working file left in the reports
    directory, like a pull request body, would make the whole package unpublishable)."""
    return {f.name: f.read_text(encoding="utf-8") for f in sorted(ctx.reports.glob("*")) if f.name in licensing.REPORTS}


def _summary(ctx: Ctx, approved: dict | None, tag: str, changes: dict, rep: dict | None, proposal: dict | None,
             app_changed: bool, *, approved_release: bool = False) -> str:
    as_of = pipeline.tm_data_as_of(ctx.con)
    head = "Release approvata" if approved_release else "Candidate"
    lines = [f"# {head} {tag}", "",
             f"- Data dei dati (ultima partita Transfermarkt): **{as_of}**",
             f"- Run: `{ctx.run_id}` · domande: {'cambiate' if app_changed else 'invariate'}"]
    if changes:
        lines.append("- Fonti cambiate: " + ", ".join(f"{k} {v[0] or '—'} → {v[1]}" for k, v in sorted(changes.items())))
    if rep is not None:
        lines.append(f"- Parità contro la baseline approvata: **{rep['status']}** "
                     f"(domande {rep['questions_total'][0]} → {rep['questions_total'][1]})")
    if proposal:
        n_items = sum(len(v) for v in proposal["items"].values())
        lines.append(f"- **RICHIEDE APPROVAZIONE ESPLICITA**: {n_items} domande, {len(proposal['entities'])} entità e "
                     f"{len(proposal['domains'])} conteggi di dominio tolti dalle fonti. Sono elencati in "
                     "`data/baseline/exceptions.json`: il merge li approva, la chiusura li rifiuta.")
    lines += ["", "## Fonti", "", _sources_md(ctx, approved)]
    return "\n".join(lines) + "\n"


def _pr_body(ctx: Ctx, summary: str) -> str:
    parts = [summary]
    for name in ("parity.md", "static.md", "perimeter.md", "quality.md", "coverage.md"):
        f = ctx.reports / name
        if f.exists():
            parts.append(f.read_text(encoding="utf-8"))
    parts.append("Questa PR è stata aperta dalla piattaforma dati. Unirla approva lo stato proposto "
                 "(`data/state/approved.json`): subito dopo il merge GitHub Actions ricostruisce le versioni approvate "
                 "e pubblica la release. Chiuderla non fa avanzare nulla: la prossima esecuzione riproporrà le novità.")
    return "\n\n".join(parts)[:60000]


# ---- single steps ----------------------------------------------------------------------------------------------------
def cmd_discover(a) -> int:
    from .adapters import ADAPTERS
    approved = state.load(os.environ.get("TRIVELA_APPROVED_REF") or None)
    found = {}
    for ad in ADAPTERS(**_adapter_kwargs(a)):
        try:
            d = ad.discover()
        except Exception as e:  # noqa: BLE001
            print(f"{ad.source_id:24} {'-':12} {type(e).__name__}: {e}")
            continue
        found[ad.source_id] = d.upstream_ref
    ch = state.changed(approved, found)
    for sid, ref in sorted(found.items()):
        print(f"{sid:24} {'CHANGED' if sid in ch else 'unchanged':12} {ref}")
    return 0 if ch or not a.exit_code else 3


def cmd_ingest(a) -> int:
    con = pipeline.connect()
    run_id = a.run_id or pipeline.start_run(con)
    res = pipeline.ingest_all(con, run_id, approved=state.load(), mode="latest", only=a.source or None, force=a.force,
                              **_adapter_kwargs(a))
    print(json.dumps({k: v.__dict__ for k, v in res.items()}, indent=1, default=str))
    status = "failed" if any(o.status == "failed" for o in res.values()) else "ok"
    pipeline.finish_run(con, run_id, status, {"ingest": {k: v.status for k, v in res.items()}})
    con.close()
    return 1 if a.strict and status == "failed" else 0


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
    rep = parity.output_parity(packs, reference_dir=PACKS_OUT, ref=a.baseline_ref)
    print(parity.to_markdown(rep))
    return 1 if parity.blocking(rep) else 0


def cmd_baseline(a) -> int:
    tm = Path(a.tm_db) if a.tm_db else None
    if tm is None and DB.exists():
        con = pipeline.connect()
        tm = _latest_tm_bronze(con)
        con.close()
    tm = tm or LEGACY_TM_DB
    packs = Path(a.packs) if a.packs else PACKS_OUT
    if BASELINE.exists() and not a.accept:
        print("a baseline already exists: pass --accept to replace it after reviewing the parity report", file=sys.stderr)
        return 1
    data = write_baseline(tm, packs, note=a.note or "")
    print(f"baseline: {data['outputs']['pack_count']} packs, {data['outputs']['questions_total']} questions, "
          f"{data['outputs']['entities']['count']} entities -> {BASELINE_DIR}")
    return 0


def cmd_apply(a) -> int:
    _apply_staged()
    print(f"applied {STAGED} -> {PACKS_OUT}")
    return 0


def cmd_release(a) -> int:
    """Local packaging and checksum verification (publication happens only in the approve/candidate runs)."""
    con = pipeline.connect()
    run_id = a.run_id or con.execute("select max(run_id) from meta.pipeline_runs").fetchone()[0]
    d = REPORTS / run_id
    reports = {f.name: f.read_text(encoding="utf-8") for f in sorted(d.glob("*")) if f.suffix in (".md", ".json")} if d.exists() else {}
    out = release.package(con, run_id, packs_dir=PACKS_OUT, reports=reports, kind="candidate", state=state.load())
    bad = release.verify_dir(out)       # package() has already run the licence and perimeter checks
    rt = release.roundtrip(out, out)
    con.close()
    print(json.dumps({"package": str(out), "bad": bad, "roundtrip": rt}, indent=1))
    return 1 if bad or not rt["ok"] else 0


def cmd_restore(a) -> int:
    dest = EXPORT / "restore"
    path = release.download(a.tag, dest)
    if a.app_data:
        release.restore_app_data(path, PACKS_OUT)
        print(f"app data restored from {a.tag or 'the latest approved release'} into {PACKS_OUT}")
    if a.meta or not a.app_data:
        con = pipeline.connect()
        print(json.dumps(release.restore_meta(con, path), indent=1))
        con.close()
    return 0


def cmd_pr_checks(a) -> int:
    """The required checks of main on the candidate's pull request (prchecks.py): they must start and finish."""
    from . import prchecks
    return prchecks.main(a.sha, a.pr, allow_failed=a.allow_failed)


def cmd_run(a) -> int:
    """Local end-to-end check: newest versions, all gates, nothing written outside the warehouse."""
    a.dry_run = True
    return cmd_candidate(a)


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
        sp.add_argument("--no-releases", dest="use_releases", action="store_false",
                        help="do not read the last approved release (offline runs)")
        sp.add_argument("--packs")
        sp.add_argument("--out")
        return sp

    common(sub.add_parser("discover")).add_argument("--exit-code", action="store_true")
    sp = common(sub.add_parser("ingest"))
    sp.add_argument("--source", action="append")
    sp.add_argument("--strict", action="store_true")
    for name in ("build", "quality", "coverage", "generate", "apply", "release"):
        common(sub.add_parser(name))
    sp = common(sub.add_parser("parity"))
    sp.add_argument("--baseline-ref", default=None, help="git ref of the approved baseline (default: working tree)")
    sp = common(sub.add_parser("baseline"))
    sp.add_argument("--tm-db")
    sp.add_argument("--accept", action="store_true")
    sp.add_argument("--note")
    sp = sub.add_parser("restore")
    sp.add_argument("--tag")
    sp.add_argument("--meta", action="store_true")
    sp.add_argument("--app-data", action="store_true")
    for name in ("candidate", "run"):
        sp = common(sub.add_parser(name))
        sp.add_argument("--prepare-release", action="store_true",
                        help="package the candidate prerelease and write the plan for `publish`")
        sp.add_argument("--refresh-static", action="store_true", help="refresh the due files of data/static")
        sp.add_argument("--refresh-static-now", action="store_true", help="refresh every file of data/static now")
        sp.add_argument("--dry-run", action="store_true")
    sp = common(sub.add_parser("approve"))
    sp.add_argument("--prepare-release", action="store_true",
                    help="package the approved release (and the public bronze) and write the plan for `publish`")
    sp = common(sub.add_parser("verify"))
    sp.add_argument("--prepare-candidate", action="store_true",
                    help="package a candidate prerelease of the pull request and write the plan for `publish`")
    sp = sub.add_parser("publish")
    sp.add_argument("--plan", help="the plan written by candidate/approve/verify (default: the warehouse's)")
    sp = sub.add_parser("pr-checks", help="wait for the required checks of main on a pull request's head commit")
    sp.add_argument("--sha", required=True)
    sp.add_argument("--pr", type=int)
    sp.add_argument("--allow-failed", action="store_true", help="report failed checks without failing")
    a = p.parse_args(argv)
    if getattr(a, "refresh_static_now", False):
        a.refresh_static = True
    WAREHOUSE.mkdir(parents=True, exist_ok=True)
    return {"discover": cmd_discover, "publish": cmd_publish, "ingest": cmd_ingest, "build": cmd_build, "quality": cmd_quality,
            "coverage": cmd_coverage, "generate": cmd_generate, "parity": cmd_parity, "baseline": cmd_baseline,
            "apply": cmd_apply, "release": cmd_release, "restore": cmd_restore, "run": cmd_run,
            "candidate": cmd_candidate, "approve": cmd_approve, "verify": cmd_verify, "pr-checks": cmd_pr_checks}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
