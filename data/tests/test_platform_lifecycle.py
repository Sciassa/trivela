"""Lifecycle of the data platform (hardening of PR 38): approved state vs candidates, watermarks that never advance on
failure, fallbacks of optional sources, reuse of approved releases, release kinds, automatic data dates, automatic
refresh of data/static, incomplete records."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

import pytest

from trivela_data.platform import pipeline, release, state, static_refresh
from trivela_data.platform.adapters.base import Adapter, Discovery, EmptySource, FetchResult
from trivela_data.platform.adapters.openfootball import OpenFootball


# ---- a controllable adapter --------------------------------------------------------------------------------------
class FakeSource(Adapter):
    """Pretends to be openfootball_world (optional, open licence): versions are strings, rows go to silver.matches."""
    source_id = "openfootball_world"
    dataset_id = "world"

    def __init__(self, *, latest="v2", rows=3, fail_latest=False, fail_load_after_insert=False):
        self.latest, self.rows, self.fail_latest, self.fail_load = latest, rows, fail_latest, fail_load_after_insert

    def discover(self, pin=None):
        v = (pin or {}).get("v") or self.latest
        return Discovery(version=v, upstream_ref=f"ref:{v}", extra={"v": v, "pinned": pin is not None})

    def pin(self, discovery, fetched):
        return {"v": discovery.extra["v"]}

    def fetch(self, discovery, dest, staging):
        if self.fail_latest and not discovery.extra["pinned"]:
            raise ConnectionError("upstream down")
        (dest / discovery.version).mkdir(parents=True, exist_ok=True)
        (dest / discovery.version / "f.txt").write_text(discovery.version)
        return FetchResult(version=discovery.version, files={"f.txt": discovery.version}, bytes=1)

    def load_silver(self, con, bronze, version, ts):
        self.delete_source_rows(con, self.source_id)
        n = self.rows if version != "v1" else 3
        for i in range(n):
            con.execute("insert into silver.matches (match_id, record_status, _source, _version, _src_row) "
                        "values (?, 'complete', ?, ?, ?)", [f"m{i}", self.source_id, version, i])
        if self.fail_load:
            raise RuntimeError("parse error after a partial insert")
        return {"matches": n}


@pytest.fixture
def wh(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "BRONZE", tmp_path / "bronze")
    monkeypatch.setattr(pipeline, "STAGING", tmp_path / "staging")
    con = pipeline.connect(tmp_path / "w.duckdb")
    yield con
    con.close()


def _rows(con, sid="openfootball_world"):
    return con.execute("select count(*) from silver.matches where _source = ?", [sid]).fetchone()[0]


def _wm(con, sid="openfootball_world"):
    r = con.execute("select version from meta.source_watermarks where source_id = ?", [sid]).fetchone()
    return r[0] if r else None


# ---- watermarks and failures -----------------------------------------------------------------------------------------
def test_a_failed_load_keeps_previous_rows_and_watermark(wh):
    assert pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1").status == "ok"
    assert (_rows(wh), _wm(wh)) == (3, "v1")
    o = pipeline.ingest_one(wh, FakeSource(latest="v2", fail_load_after_insert=True), "r2")
    assert o.status == "failed"
    assert (_rows(wh), _wm(wh)) == (3, "v1")                 # rolled back: nothing lost, watermark not advanced


def test_an_empty_source_is_a_failure_not_a_source_without_data(wh):
    pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1")
    o = pipeline.ingest_one(wh, FakeSource(latest="v2", rows=0), "r2")
    assert o.status == "failed" and "no record" in o.error
    assert (_rows(wh), _wm(wh)) == (3, "v1")


def test_fewer_records_than_the_approved_version_are_refused(wh):
    o = pipeline.ingest_one(wh, FakeSource(latest="v2", rows=2), "r1", min_records=3)
    assert o.status == "failed" and "fewer" in o.error and _rows(wh) == 0


def test_idempotent_ingestion(wh):
    assert pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1").status == "ok"
    assert pipeline.ingest_one(wh, FakeSource(latest="v1"), "r2").status == "unchanged"
    assert _rows(wh) == 3


def test_optional_source_falls_back_to_its_approved_version(wh, monkeypatch):
    approved = {"sources": {"openfootball_world": {"version": "v1", "upstream_ref": "ref:v1", "pin": {"v": "v1"}}}}
    monkeypatch.setattr(pipeline, "ADAPTERS", lambda **kw: [FakeSource(latest="v2", fail_latest=True)])
    out = pipeline.ingest_all(wh, "r1", approved=approved, mode="latest")
    o = out["openfootball_world"]
    assert o.status == "fallback" and o.version == "v1" and "upstream down" in o.notes[0]
    assert pipeline.blocking_failures(out, approved) == []
    assert _rows(wh) == 3


def test_pinned_mode_obtains_exactly_the_approved_version(wh, monkeypatch):
    approved = {"sources": {"openfootball_world": {"version": "v1", "upstream_ref": "ref:v1", "pin": {"v": "v1"}}}}
    monkeypatch.setattr(pipeline, "ADAPTERS", lambda **kw: [FakeSource(latest="v9")])
    out = pipeline.ingest_all(wh, "r1", approved=approved, mode="pinned")
    assert out["openfootball_world"].version == "v1"


def test_essential_failures_and_unrecoverable_optional_ones_block():
    o = pipeline.Outcome("failed", error="down")
    assert pipeline.blocking_failures({"transfermarkt": o}, None)
    approved = {"sources": {"openfootball_world": {"version": "v1"}}}
    assert pipeline.blocking_failures({"openfootball_world": o}, approved)      # it had data: losing it would be silent
    assert not pipeline.blocking_failures({"openfootball_world": o}, None)     # never approved: nothing to lose


def test_reuse_from_the_last_approved_release(tmp_path, wh, monkeypatch):
    pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1")
    packs = tmp_path / "packs"
    (packs / "games").mkdir(parents=True)
    (packs / "manifest.json").write_text("{}")
    pkg = release.package(wh, "r1", packs_dir=packs, reports={}, out=tmp_path / "rel", kind="approved")
    fresh = pipeline.connect(tmp_path / "w2.duckdb")
    release.restore_meta(fresh, pkg)
    o = pipeline.reuse_from_release(fresh, "r2", FakeSource(), pkg, "v1")
    assert o.status == "reused" and _rows(fresh) == 3
    assert pipeline.reuse_from_release(fresh, "r3", FakeSource(), pkg, "v2").status == "failed"   # other version
    fresh.close()


def test_running_runs_never_stay_running(tmp_path):
    con = pipeline.connect(tmp_path / "w.duckdb")
    pipeline.start_run(con)
    con.close()
    con = pipeline.connect(tmp_path / "w.duckdb")
    assert con.execute("select status from meta.pipeline_runs").fetchall() == [("aborted",)]
    con.close()


# ---- approved state ------------------------------------------------------------------------------------------------
def test_changed_sources_are_measured_against_the_approved_state():
    approved = {"sources": {"transfermarkt": {"upstream_ref": "etag:a"}, "reep": {"upstream_ref": "stamp:1"}}}
    assert state.changed(approved, {"transfermarkt": "etag:a", "reep": "stamp:2"}) == {"reep": ("stamp:1", "stamp:2")}
    assert state.changed(None, {"reep": "stamp:2"}) == {"reep": (None, "stamp:2")}


def test_the_approved_state_is_read_from_git_and_a_candidate_does_not_touch_it(tmp_path):
    repo_state = state.load()
    assert repo_state is not None and repo_state["sources"]["transfermarkt"]["pin"]["sha256"]
    # a candidate writes its proposal into the working tree; the default branch keeps the approved one until merge
    proposed = tmp_path / "approved.json"
    state.write({**repo_state, "candidate": "candidate-x"}, proposed)
    assert state.load(path=proposed)["candidate"] == "candidate-x"
    assert state.load()["candidate"] == repo_state["candidate"]


def test_committed_state_pins_every_source_it_records():
    s = state.load()
    for sid, v in s["sources"].items():
        assert v["version"], sid
        if sid in ("transfermarkt", "reep", "openfootball_world", "openfootball_leagues"):
            assert v["pin"], sid
    assert s["data_as_of"] == json.loads((Path(__file__).parents[2] / "apps/web/public/data/manifest.json")
                                         .read_text(encoding="utf-8"))["snapshot"]


# ---- releases -------------------------------------------------------------------------------------------------------
class FakeGH:
    def __init__(self, corrupt=False):
        self.calls, self.corrupt, self.store = [], corrupt, {}

    def __call__(self, *args, check=True):
        self.calls.append(args)
        if args[:2] == ("release", "create"):
            tag = args[2]
            self.store[tag] = [Path(a) for a in args if isinstance(a, str) and Path(a).is_file() and not a.endswith(".notes.md")]
        if args[:2] == ("release", "download"):
            tag, dest = args[2], Path(args[args.index("--dir") + 1])
            for f in self.store[tag]:
                (dest / f.name).write_bytes(b"x" if self.corrupt and f.name != "release-manifest.json" else f.read_bytes())
        return subprocess.CompletedProcess(args, 0, "", "")


def _pkg(tmp_path):
    d = tmp_path / "pkg"
    d.mkdir(parents=True)
    (d / "a.bin").write_bytes(b"data")
    from trivela_data.platform.util import sha256_file, write_json
    write_json(d / "release-manifest.json", {"assets": {"a.bin": {"sha256": sha256_file(d / "a.bin")}}})
    return d


def test_candidates_stay_prereleases_and_approved_releases_become_latest(tmp_path, monkeypatch):
    gh = FakeGH()
    monkeypatch.setattr(release, "_gh", gh)
    release.publish(_pkg(tmp_path), "candidate-20261208-aaaaaa", title="c", notes="n", kind="candidate")
    create = next(c for c in gh.calls if c[:2] == ("release", "create"))
    assert "--prerelease" in create and "--latest=false" in create
    assert not any(c[:2] == ("release", "edit") for c in gh.calls)            # never promoted, never latest
    gh.calls.clear()
    release.publish(_pkg(tmp_path / "x"), "data-20260706-bbbbbbbbbb", title="d", notes="n", kind="approved")
    edit = next(c for c in gh.calls if c[:2] == ("release", "edit"))
    assert "--prerelease=false" in edit and "--latest" in edit


def test_a_corrupted_upload_is_deleted_and_fails(tmp_path, monkeypatch):
    gh = FakeGH(corrupt=True)
    monkeypatch.setattr(release, "_gh", gh)
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        release.publish(_pkg(tmp_path), "data-20260706-cccccccccc", title="d", notes="n", kind="approved")
    assert any(c[:2] == ("release", "delete") for c in gh.calls)
    assert not any(c[:2] == ("release", "edit") for c in gh.calls)


def test_only_old_candidates_are_pruned(monkeypatch):
    rows = [{"tag": "candidate-old", "prerelease": True, "created_at": "2026-10-01T00:00:00Z"},
            {"tag": "candidate-new", "prerelease": True, "created_at": "2026-12-01T00:00:00Z"}]
    deleted = []
    monkeypatch.setattr(release, "list_releases", lambda prefix: rows if prefix == "candidate-" else [])
    monkeypatch.setattr(release, "_gh", lambda *a, check=True: deleted.append(a[2]) or subprocess.CompletedProcess(a, 0))
    assert release.prune_candidates(dt.date(2026, 12, 8)) == ["candidate-old"] and deleted == ["candidate-old"]


def test_package_roundtrip_and_open_database(tmp_path, wh):
    pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1")
    packs = tmp_path / "packs"
    (packs / "games").mkdir(parents=True)
    (packs / "games" / "a.json").write_text("[]")
    (packs / "manifest.json").write_text("{}")
    pkg = release.package(wh, "r1", packs_dir=packs, reports={"summary.md": "ok"}, out=tmp_path / "rel")
    assert (pkg / "trivela-open.duckdb").exists() and release.verify_dir(pkg) == []
    rt = release.roundtrip(pkg, wh)
    assert rt["ok"], rt
    import duckdb
    c = duckdb.connect(str(pkg / "trivela-open.duckdb"), read_only=True)
    assert c.execute("select count(*) from silver.matches").fetchone()[0] == 3
    c.close()


# ---- dates from the data --------------------------------------------------------------------------------------------
def test_data_dates_come_from_the_data_not_the_clock():
    from trivela_data import tm_core
    assert tm_core.SNAPSHOT == json.loads((Path(__file__).parents[2] / "apps/web/public/data/manifest.json")
                                          .read_text(encoding="utf-8"))["snapshot"]
    assert tm_core.SNAPSHOT_IT == tm_core.date_it(dt.date.fromisoformat(tm_core.SNAPSHOT))
    assert tm_core.SEASONS_IT.endswith(tm_core.season_label(tm_core.LAST_SEASON))
    assert tm_core.SNAPSHOT in tm_core.SRC_DATASET["label"] or tm_core.SNAPSHOT_IT in tm_core.SRC_DATASET["label"]


def test_the_declared_date_must_match_the_data(tmp_path, wh):
    (tmp_path / "manifest.json").write_text(json.dumps({"snapshot": "2026-07-06"}))
    wh.execute("insert into meta.source_watermarks values ('transfermarkt', 'f', 'v', null, null, '2026-08-01', null)")
    ok, detail = pipeline.check_snapshot(tmp_path, wh)
    assert not ok and "2026-08-01" in detail
    wh.execute("update meta.source_watermarks set data_as_of = '2026-07-06'")
    assert pipeline.check_snapshot(tmp_path, wh)[0]


# ---- data/static refreshed automatically ------------------------------------------------------------------------------
def test_refresh_cadence():
    monthly = static_refresh.Refresher("x", "x.json", "monthly", "wikidata_static", 1)
    weekly = static_refresh.Refresher("y", "y.json", "weekly", "wikidata_static", 1)
    assert static_refresh.is_due(monthly, dt.date(2026, 12, 7))          # first Monday
    assert not static_refresh.is_due(monthly, dt.date(2026, 12, 14))
    assert static_refresh.is_due(weekly, dt.date(2026, 12, 14))
    assert not static_refresh.is_due(weekly, dt.date(2026, 12, 15))


def _fake_static(tmp_path, monkeypatch, new_content):
    static = tmp_path / "static"
    static.mkdir()
    old = {"A": {"qid": "Q1", "dob": "1970-01-02"}, "B": {"qid": "Q2", "dob": "1971-01-02"}}
    (static / "managers.json").write_text(json.dumps(old, indent=0))
    monkeypatch.setattr(static_refresh, "STATIC", static)

    def fake_run(cmd, **kw):
        if isinstance(new_content, Exception):
            raise new_content
        (static / "managers.json").write_text(new_content)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(static_refresh.subprocess, "run", fake_run)
    return static / "managers.json", json.dumps(old, indent=0)


def test_a_failed_refresh_keeps_the_previous_file(tmp_path, monkeypatch):
    path, before = _fake_static(tmp_path, monkeypatch, subprocess.TimeoutExpired("x", 1))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert r["status"] == "failed" and path.read_text() == before


def test_a_partial_refresh_is_refused(tmp_path, monkeypatch):
    path, before = _fake_static(tmp_path, monkeypatch, json.dumps({"A": {"qid": "Q1", "dob": "1970-01-02"}}))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert r["status"] == "failed" and "keeps 1 of 2" in r["error"] and path.read_text() == before


def test_a_refresh_with_new_facts_is_kept_and_reported(tmp_path, monkeypatch):
    new = {"A": {"qid": "Q1", "dob": "1970-01-02"}, "B": {"qid": "Q2", "dob": "1971-01-03"}, "C": {"qid": "Q3", "dob": "1990-05-05"}}
    path, _before = _fake_static(tmp_path, monkeypatch, json.dumps(new, indent=0))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert (r["status"], r["added"], r["changed"], r["removed"]) == ("changed", 1, 1, 0)
    assert json.loads(path.read_text()) == new


def test_a_refresh_without_new_facts_leaves_the_file_byte_identical(tmp_path, monkeypatch):
    path, before = _fake_static(tmp_path, monkeypatch, json.dumps(json.loads(
        '{"B": {"qid": "Q2", "dob": "1971-01-02"}, "A": {"qid": "Q1", "dob": "1970-01-02"}}')))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert r["status"] == "unchanged" and path.read_text() == before


# ---- incomplete records are marked, never guessed --------------------------------------------------------------------
def test_openfootball_marks_incomplete_records(tmp_path, wh):
    repo = tmp_path / "of"
    (repo / "x").mkdir(parents=True)
    (repo / "x" / "2014-15_mx2.txt").write_text("""= Mexico | Ascenso 2014/15
▪ Final
  Sat May 16 2015
    20:00  Club A            v Club B              1-1
  Wed May 23 2012
    20:00  Club B            v Club A              0-2
  Sun May 24 2015
           Club C            v Club D
           Club E            v Club F              [cancelled]
""", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], cwd=repo, check=True)
    o = pipeline.ingest_one(wh, OpenFootball("openfootball_world", local_dir=repo), "r1")
    assert o.status == "ok", o.error
    got = dict(wh.execute("select record_status, count(*) from silver.matches group by 1").fetchall())
    assert got == {"complete": 1, "date_inconsistent": 1, "no_result": 1, "not_played": 1}
    # the source's date is kept as written, never corrected
    assert wh.execute("select count(*) from silver.matches where date = '2012-05-23'").fetchone()[0] == 1


def test_empty_source_exception_exists():
    assert issubclass(EmptySource, RuntimeError)
