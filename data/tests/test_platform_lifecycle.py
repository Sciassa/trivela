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


def _restored_from_a_release(con, sid="openfootball_world", version="v1"):
    """What a new runner holds after `restore_meta`: the watermark and the crosswalk of the last approved release, and
    no row of the source in silver (a source that is not in the public release, like Transfermarkt, comes back so)."""
    con.execute("insert or replace into meta.source_watermarks values (?, 'world', ?, 'c', 't', null, null)", [sid, version])
    con.execute("""insert into meta.entity_external_ids values ('trv:match:1', 'match', 'transfermarkt', '1', null, null,
                   1.0, 'anchor', ?, 't', 't')""", [sid])


def test_links_restored_from_a_release_are_not_rows_of_the_source(wh):
    """M00: every daily run after the first approved release was blocked by gold.equals_bronze (12). The crosswalk
    restored from the release made the same version of Transfermarkt look «already loaded»: its silver stayed empty
    and so did the twelve tables of the gold."""
    _restored_from_a_release(wh)
    o = pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1")
    assert o.status == "ok" and _rows(wh) == 3, "the same version on an empty silver must be loaded, not skipped"
    # and only then the next run of the same version has nothing to do
    assert pipeline.ingest_one(wh, FakeSource(latest="v1"), "r2").status == "unchanged"
    assert _rows(wh) == 3


def test_a_source_of_links_only_is_unchanged_when_its_links_are_there(wh):
    """Reep writes the crosswalk, not silver tables: for it (and only for it) the links are its rows."""
    class Links(FakeSource):
        crosswalk_only = True

        def load_silver(self, con, bronze, version, ts):
            raise AssertionError("must not be loaded again")

    _restored_from_a_release(wh)
    (pipeline.BRONZE / "openfootball_world" / "v1").mkdir(parents=True)
    assert pipeline.ingest_one(wh, Links(latest="v1"), "r1").status == "unchanged"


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
    wh.execute("""insert into meta.entity_external_ids values ('trv:match:9', 'match', 'x', '9', null, null, 0.9,
                  'bridged', 'openfootball_world', 't', 't')""")
    packs = tmp_path / "packs"
    (packs / "games").mkdir(parents=True)
    (packs / "manifest.json").write_text("{}")
    pkg = release.package(wh, "r1", packs_dir=packs, reports={}, out=tmp_path / "rel", kind="approved")
    fresh = pipeline.connect(tmp_path / "w2.duckdb")
    release.restore_meta(fresh, pkg)
    o = pipeline.reuse_from_release(fresh, "r2", FakeSource(), pkg, "v1")
    assert o.status == "reused" and _rows(fresh) == 3
    # M00: the record count of a reused version is the one of its load, links not added: the approved state built from
    # this warehouse must not ask the next version for more records than the source ever had
    assert o.records == 3
    assert state.from_warehouse(fresh, candidate=None, baseline_sha256=None, app_data_sha256=None)["sources"]["openfootball_world"]["records"] == 3
    assert pipeline.reuse_from_release(fresh, "r3", FakeSource(), pkg, "v2").status == "failed"   # other version
    fresh.close()


def test_a_source_that_is_gone_upstream_keeps_its_approved_version_from_the_release(tmp_path, wh, monkeypatch):
    """M00 (Reep, December 2026: the newest release and the pinned one both answer 404). On a new runner the optional
    source comes back from the last approved release, at exactly the approved version and marked as a fallback: it is
    never loaded empty and never reported as updated. With no release to take it from, the run is blocked."""
    class Gone(FakeSource):
        def fetch(self, discovery, dest, staging):
            raise ConnectionError("HTTP Error 404: Not Found")

    pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1")
    packs = tmp_path / "packs"
    (packs / "games").mkdir(parents=True)
    (packs / "manifest.json").write_text("{}")
    pkg = release.package(wh, "r1", packs_dir=packs, reports={}, out=tmp_path / "rel", kind="approved")
    approved = {"sources": {"openfootball_world": {"version": "v1", "upstream_ref": "ref:v1", "pin": {"v": "v1"}}}}
    monkeypatch.setattr(pipeline, "ADAPTERS", lambda **kw: [Gone(latest="v2")])

    fresh = pipeline.connect(tmp_path / "w2.duckdb")
    release.restore_meta(fresh, pkg)
    out = pipeline.ingest_all(fresh, "r2", approved=approved, mode="latest", release_dir=pkg)
    o = out["openfootball_world"]
    assert o.status == "fallback" and o.version == "v1" and "404" in o.notes[0]
    assert _rows(fresh) == 3 and _wm(fresh) == "v1"
    assert pipeline.blocking_failures(out, approved) == []
    assert state.version_of(approved, "openfootball_world") == o.version      # nothing to propose for this source
    fresh.close()

    alone = pipeline.connect(tmp_path / "w3.duckdb")
    out = pipeline.ingest_all(alone, "r3", approved=approved, mode="latest", release_dir=None)
    assert out["openfootball_world"].status == "failed" and _rows(alone) == 0
    assert pipeline.blocking_failures(out, approved), "nothing to fall back on: the run must stop, not go on without it"
    alone.close()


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
class FakeGitHub:
    """GitHub Releases in memory, with the failures of real life: a call that dies half-way (the run is interrupted),
    an upload that arrives corrupted or incomplete, drafts invisible to the public, tags created on publication."""

    def __init__(self):
        self.rels: dict[int, dict] = {}
        self.files: dict[int, dict[str, dict]] = {}
        self.tags: dict[str, str] = {}
        self.next = 1
        self.fail: dict[str, int] = {}          # call name -> how many more calls succeed before it raises
        self.corrupt: set[str] = set()          # asset names uploaded with wrong bytes
        self.partial: set[str] = set()          # asset names left half-uploaded (state "starter")
        self.calls: list[str] = []

    def _tick(self, name):
        self.calls.append(name)
        if name in self.fail:
            if self.fail[name] == 0:
                del self.fail[name]
                raise ConnectionError(f"interrupted during {name}")
            self.fail[name] -= 1

    def releases(self):
        self._tick("releases")
        return [dict(r) for r in self.rels.values()]

    def create_release(self, **b):
        self._tick("create")
        rid, self.next = self.next, self.next + 1
        self.rels[rid] = {"id": rid, "tag_name": b["tag_name"], "draft": b["draft"], "prerelease": b["prerelease"],
                          "target_commitish": b.get("target_commitish", "main"), "published_at": None,
                          "created_at": "2026-12-08T00:00:00Z", "latest": False}
        self.files[rid] = {}
        return dict(self.rels[rid])

    def update_release(self, rid, **b):
        self._tick("update")
        r = self.rels[rid]
        for k in ("draft", "prerelease", "target_commitish", "tag_name"):
            if k in b:
                r[k] = b[k]
        if b.get("draft") is False and r["tag_name"] not in self.tags:
            self.tags[r["tag_name"]] = r["target_commitish"]
            r["published_at"] = "2026-12-08T00:00:00Z"
        if b.get("make_latest") == "true":
            for x in self.rels.values():
                x["latest"] = False
            r["latest"] = True
        return dict(r)

    def delete_release(self, rid):
        self._tick("delete_release")
        self.rels.pop(rid)
        self.files.pop(rid)

    def assets(self, rid):
        self._tick("assets")
        return [dict(a) for a in self.files[rid].values()]

    def upload_asset(self, rid, path):
        self._tick("upload")
        aid, self.next = self.next, self.next + 1
        data = b"corrupted" if path.name in self.corrupt else path.read_bytes()
        state_ = "starter" if path.name in self.partial else "uploaded"
        self.files[rid][path.name] = {"id": aid, "name": path.name, "state": state_, "data": data}
        if state_ == "starter":
            self.partial.discard(path.name)
            raise ConnectionError("upload cut")
        return {"id": aid, "name": path.name}

    def delete_asset(self, aid):
        self._tick("delete_asset")
        for files in self.files.values():
            for n, a in list(files.items()):
                if a["id"] == aid:
                    del files[n]

    def download_asset(self, aid, dest):
        self._tick("download")
        for files in self.files.values():
            for a in files.values():
                if a["id"] == aid:
                    dest.write_bytes(a["data"])

    def tag_commit(self, tag):
        return self.tags.get(tag)

    def delete_tag(self, tag):
        self.tags.pop(tag, None)

    def by_tag(self, tag):
        return [r for r in self.rels.values() if r["tag_name"] == tag]


def _pkg(tmp_path, kind="candidate", payload=b"data", report=b"report"):
    from trivela_data.platform.util import sha256_file, write_json
    d = tmp_path / f"pkg-{kind}-{payload.decode()}-{report.decode()}"
    i = 0
    while d.exists():
        i += 1
        d = tmp_path / f"pkg-{kind}-{payload.decode()}-{report.decode()}-{i}"
    d.mkdir(parents=True)
    (d / "app-data.tar.gz").write_bytes(payload)
    (d / "summary.md").write_bytes(report)                      # run-specific: may differ between two attempts
    if kind == "approved":
        (d / "approved-state.json").write_text("{}")
    write_json(d / "release-manifest.json", {"kind": kind, "assets": {
        f.name: {"sha256": sha256_file(f), "licence": "x"} for f in sorted(d.iterdir()) if f.name != "release-manifest.json"}})
    return d


def _pub(gh, path, tag, kind, tmp_path, target="c0ffee"):
    from trivela_data.platform import ghrelease
    return ghrelease.publish(gh, path, tag, kind=kind, title="t", notes="n", target=target, work=tmp_path / "work")


def test_candidates_stay_prereleases_and_approved_releases_become_latest(tmp_path):
    gh = FakeGitHub()
    o = _pub(gh, _pkg(tmp_path), "candidate-20261208-aaaaaa", "candidate", tmp_path)
    r = gh.rels[o.release_id]
    assert o.status == "created" and r["prerelease"] and not r["draft"] and not r["latest"]
    assert gh.tags["candidate-20261208-aaaaaa"] == "c0ffee"               # tagged on the built commit
    o = _pub(gh, _pkg(tmp_path, "approved"), "data-20260706-bbbbbbbbbb", "approved", tmp_path)
    r = gh.rels[o.release_id]
    assert not r["prerelease"] and not r["draft"] and r["latest"]


def test_a_release_kind_cannot_be_confused_with_another(tmp_path):
    from trivela_data.platform import ghrelease
    gh = FakeGitHub()
    with pytest.raises(ValueError):          # an approved package under a candidate tag, or the reverse
        _pub(gh, _pkg(tmp_path, "approved"), "candidate-20261208-aaaaaa", "approved", tmp_path)
    with pytest.raises(ValueError):
        _pub(gh, _pkg(tmp_path), "data-20260706-bbbbbbbbbb", "approved", tmp_path)
    assert not gh.rels
    assert ghrelease.PREFIX == {"candidate": "candidate-", "approved": "data-", "bronze": "bronze-"}


@pytest.mark.parametrize("step", ["create", "upload", "download", "update"])
def test_an_interrupted_publication_resumes_without_duplicates(tmp_path, step):
    gh = FakeGitHub()
    pkg = _pkg(tmp_path, "approved")
    gh.fail[step] = 1 if step in ("upload", "download") else 0       # dies at the second upload/download, or at once
    with pytest.raises(ConnectionError):
        _pub(gh, pkg, "data-20260706-cccccccccc", "approved", tmp_path)
    # nothing is public or latest yet (unless the crash came after the final update, which is not this case)
    assert all(r["draft"] for r in gh.rels.values())
    assert not any(r["latest"] for r in gh.rels.values())
    # the retry (a new run: its own reports, same content) resumes the same draft
    retry = _pkg(tmp_path, "approved", report=b"report of the second run")
    o = _pub(gh, retry, "data-20260706-cccccccccc", "approved", tmp_path)
    assert len(gh.by_tag("data-20260706-cccccccccc")) == 1
    r = gh.rels[o.release_id]
    assert not r["draft"] and r["latest"] and o.status in ("created", "resumed")
    assert {n: a["data"] for n, a in gh.files[o.release_id].items()} == {f.name: f.read_bytes() for f in retry.iterdir()}
    # and once more: nothing to do
    assert _pub(gh, retry, "data-20260706-cccccccccc", "approved", tmp_path).status == "already_published"


def test_a_half_uploaded_asset_is_replaced_on_retry(tmp_path):
    gh = FakeGitHub()
    pkg = _pkg(tmp_path)
    gh.partial.add("app-data.tar.gz")
    with pytest.raises(ConnectionError):
        _pub(gh, pkg, "candidate-20261208-dddddd", "candidate", tmp_path)
    o = _pub(gh, pkg, "candidate-20261208-dddddd", "candidate", tmp_path)
    assert o.status == "resumed" and gh.files[o.release_id]["app-data.tar.gz"]["state"] == "uploaded"


def test_a_corrupted_upload_never_becomes_public_and_is_redone(tmp_path):
    from trivela_data.platform import ghrelease
    gh = FakeGitHub()
    pkg = _pkg(tmp_path, "approved")
    gh.corrupt.add("app-data.tar.gz")
    with pytest.raises(ghrelease.ReleaseMismatch, match="checksum differs"):
        _pub(gh, pkg, "data-20260706-eeeeeeeeee", "approved", tmp_path)
    (rel,) = gh.by_tag("data-20260706-eeeeeeeeee")
    assert rel["draft"] and not rel["latest"] and "app-data.tar.gz" not in gh.files[rel["id"]]   # ours: removed
    gh.corrupt.clear()
    assert not gh.rels[_pub(gh, pkg, "data-20260706-eeeeeeeeee", "approved", tmp_path).release_id]["draft"]


def test_a_release_with_other_content_blocks_and_is_not_touched(tmp_path):
    from trivela_data.platform import ghrelease
    gh = FakeGitHub()
    _pub(gh, _pkg(tmp_path, "approved", payload=b"v1"), "data-20260706-ffffffffff", "approved", tmp_path)
    before = json.dumps(gh.rels, sort_keys=True), {k: dict(v) for k, v in gh.files.items()}
    with pytest.raises(ghrelease.ReleaseMismatch, match="already public"):
        _pub(gh, _pkg(tmp_path, "approved", payload=b"v2"), "data-20260706-ffffffffff", "approved", tmp_path)
    assert (json.dumps(gh.rels, sort_keys=True), {k: dict(v) for k, v in gh.files.items()}) == before
    # a draft of an interrupted attempt that holds other content, or an asset the package does not know
    gh2 = FakeGitHub()
    gh2.fail["update"] = 0
    with pytest.raises(ConnectionError):
        _pub(gh2, _pkg(tmp_path, "approved", payload=b"v1"), "data-20260706-gggggggggg", "approved", tmp_path)
    with pytest.raises(ghrelease.ReleaseMismatch, match="other content"):
        _pub(gh2, _pkg(tmp_path, "approved", payload=b"v3"), "data-20260706-gggggggggg", "approved", tmp_path)
    (rel,) = gh2.by_tag("data-20260706-gggggggggg")
    assert rel["draft"] and not rel["latest"]


def test_two_releases_with_one_tag_stop_everything(tmp_path):
    from trivela_data.platform import ghrelease
    gh = FakeGitHub()
    for _ in range(2):
        gh.create_release(tag_name="data-20260706-hhhhhhhhhh", draft=True, prerelease=False)
    with pytest.raises(ghrelease.ReleaseMismatch, match="2 releases"):
        _pub(gh, _pkg(tmp_path, "approved"), "data-20260706-hhhhhhhhhh", "approved", tmp_path)


def test_a_public_release_left_unpromoted_is_verified_then_promoted(tmp_path):
    gh = FakeGitHub()
    pkg = _pkg(tmp_path, "approved")
    gh.fail["update"] = 0
    with pytest.raises(ConnectionError):
        _pub(gh, pkg, "data-20260706-iiiiiiiiii", "approved", tmp_path)
    (rel,) = gh.by_tag("data-20260706-iiiiiiiiii")
    gh.rels[rel["id"]].update(draft=False, prerelease=True)          # what the old pipeline could leave behind
    gh.tags["data-20260706-iiiiiiiiii"] = "c0ffee"
    o = _pub(gh, pkg, "data-20260706-iiiiiiiiii", "approved", tmp_path)
    assert o.status == "promoted" and gh.rels[rel["id"]]["latest"] and not gh.rels[rel["id"]]["prerelease"]


def test_a_tag_that_points_elsewhere_blocks_publication(tmp_path):
    from trivela_data.platform import ghrelease
    gh = FakeGitHub()
    gh.tags["candidate-20261208-jjjjjj"] = "deadbeef"
    with pytest.raises(ghrelease.ReleaseMismatch, match="already points"):
        _pub(gh, _pkg(tmp_path), "candidate-20261208-jjjjjj", "candidate", tmp_path)
    assert all(r["draft"] for r in gh.rels.values())


def test_publish_refuses_a_package_that_fails_the_licence_checks(tmp_path, monkeypatch):
    gh = FakeGitHub()
    pkg = _pkg(tmp_path)
    (pkg / "intl_lineups.json").write_text("{}")                    # an undeclared file in a public release
    with pytest.raises(release.PackageRefused):
        release.publish(pkg, "candidate-20261208-kkkkkk", title="t", notes="n", kind="candidate", api=gh)
    assert not gh.rels


def test_an_approved_release_is_published_only_for_a_commit_of_the_default_branch(tmp_path, monkeypatch):
    """A candidate never becomes approved before the merge: approve dispatched by hand on another branch, or a plan
    whose target is not on origin/main, is refused before anything reaches GitHub."""
    gh = FakeGitHub()
    pkg = _pkg(tmp_path, kind="approved")
    calls = []

    def fake_git(args, **kw):
        calls.append(args)
        return type("R", (), {"returncode": 0 if args[3] == "on-main" else 1})()

    monkeypatch.setattr(release.subprocess, "run", fake_git)
    monkeypatch.delenv("TRIVELA_RELEASE_SHA", raising=False)      # in Actions GITHUB_SHA would stand in for None
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    for target in ("feature-branch", None):
        with pytest.raises(release.NotMerged, match="only after the merge"):
            release.publish(pkg, "data-20261208-mmmmmm", title="t", notes="n", kind="approved", target=target, api=gh)
    assert not gh.rels and calls == [["git", "merge-base", "--is-ancestor", "feature-branch", "origin/main"]]
    monkeypatch.setattr(release, "check_inputs", lambda p: (None, None))
    monkeypatch.setattr(release.licensing, "check_package", lambda *a, **k: [])
    monkeypatch.setattr(release.ghrelease, "publish", lambda *a, **k: "published")
    assert release.publish(pkg, "data-20261208-mmmmmm", title="t", notes="n", kind="approved", target="on-main",
                           api=gh) == "published"                                      # the merged commit goes ahead


def test_merged_into_default_asks_git_about_origin_main(monkeypatch):
    seen = []
    ok = type("R", (), {"returncode": 0})()
    assert release.merged_into_default("abc", run=lambda a, **k: seen.append(a) or ok)
    assert seen == [["git", "merge-base", "--is-ancestor", "abc", "origin/main"]]
    assert not release.merged_into_default(None, run=lambda a, **k: ok)                   # no commit, no approval
    monkeypatch.setenv("TRIVELA_DEFAULT_BRANCH", "trunk")
    assert release.merged_into_default("abc", run=lambda a, **k: seen.append(a) or ok) and seen[-1][-1] == "origin/trunk"


def test_the_real_history_of_this_repository_answers(monkeypatch):
    head = subprocess.run(["git", "rev-parse", "origin/main"], capture_output=True, text=True, check=False)
    if head.returncode:
        pytest.skip("no origin/main in this checkout")
    assert release.merged_into_default(head.stdout.strip())
    assert not release.merged_into_default("0" * 40)


def test_only_old_candidates_are_pruned():
    gh = FakeGitHub()
    old = gh.create_release(tag_name="candidate-old", draft=False, prerelease=True)
    gh.rels[old["id"]]["published_at"] = "2026-10-01T00:00:00Z"
    new = gh.create_release(tag_name="candidate-new", draft=False, prerelease=True)
    gh.rels[new["id"]]["published_at"] = "2026-12-01T00:00:00Z"
    stale_draft = gh.create_release(tag_name="candidate-stale", draft=True, prerelease=True)
    gh.rels[stale_draft["id"]]["created_at"] = "2026-10-01T00:00:00Z"
    appr = gh.create_release(tag_name="data-old", draft=False, prerelease=False)
    gh.rels[appr["id"]]["published_at"] = "2025-01-01T00:00:00Z"
    removed = release.prune_candidates(dt.date(2026, 12, 8), api=gh)
    assert sorted(removed) == ["candidate-old", "candidate-stale"]
    assert sorted(r["tag_name"] for r in gh.rels.values()) == ["candidate-new", "data-old"]


def test_a_candidate_is_never_restored_as_approved(tmp_path):
    gh = FakeGitHub()
    pkg = _pkg(tmp_path)
    _pub(gh, pkg, "candidate-20261208-llllll", "candidate", tmp_path)
    assert release.latest_approved(api=gh) is None
    with pytest.raises(RuntimeError, match="not 'approved'"):
        release.download("candidate-20261208-llllll", tmp_path / "dl", kind="approved", api=gh)


def test_package_roundtrip_and_open_database(tmp_path, wh):
    pipeline.ingest_one(wh, FakeSource(latest="v1"), "r1")
    packs = tmp_path / "packs"
    (packs / "games").mkdir(parents=True)
    (packs / "games" / "a.json").write_text("[]")
    (packs / "manifest.json").write_text("{}")
    pkg = release.package(wh, "r1", packs_dir=packs, reports={"summary.md": "ok"}, out=tmp_path / "rel")
    assert (pkg / "trivela-open.duckdb").exists() and release.verify_dir(pkg) == []
    m = json.loads((pkg / "release-manifest.json").read_text(encoding="utf-8"))
    assert all(a.get("licence") for a in m["assets"].values())                 # every asset says its licence
    assert m["assets"]["silver-open-matches.parquet"]["provenance"] == ["openfootball_world"]
    import shutil
    copy = tmp_path / "downloaded"
    shutil.copytree(pkg, copy)
    rt = release.roundtrip(copy, pkg)
    assert rt["ok"], rt
    (copy / "summary.md").write_text("changed")
    assert not release.roundtrip(copy, pkg)["ok"]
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


def _mg(people: dict[str, str]) -> dict:
    """A managers.json (Wikidata only): QID -> date of birth and the normalised labels."""
    return {"source": "Wikidata", "people": {q: {"dob": d, "labels": [q.lower()]} for q, d in people.items()}}


def _fake_static(tmp_path, monkeypatch, new_content):
    static = tmp_path / "static"
    static.mkdir()
    old = _mg({"Q1": "1970-01-02", "Q2": "1971-01-02"})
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
    path, before = _fake_static(tmp_path, monkeypatch, json.dumps(_mg({"Q1": "1970-01-02"})))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert r["status"] == "failed" and "keeps 1 of 2" in r["error"] and path.read_text() == before


def test_a_refresh_with_new_facts_is_kept_and_reported(tmp_path, monkeypatch):
    new = _mg({"Q1": "1970-01-02", "Q2": "1971-01-03", "Q3": "1990-05-05"})
    path, _before = _fake_static(tmp_path, monkeypatch, json.dumps(new, indent=0))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert (r["status"], r["added"], r["changed"], r["removed"]) == ("changed", 1, 1, 0)
    assert json.loads(path.read_text()) == new


def test_a_refresh_without_new_facts_leaves_the_file_byte_identical(tmp_path, monkeypatch):
    reordered = _mg({"Q1": "1970-01-02", "Q2": "1971-01-02"})
    reordered["people"] = dict(reversed(list(reordered["people"].items())))
    path, before = _fake_static(tmp_path, monkeypatch, json.dumps(reordered))
    r = static_refresh.refresh("managers", tm_db=tmp_path / "gold.duckdb", staging=tmp_path / "s")
    assert r["status"] == "unchanged" and path.read_text() == before


# ---- incomplete records are marked, never guessed --------------------------------------------------------------------
def test_openfootball_marks_incomplete_records(tmp_path, wh):
    repo = tmp_path / "of"
    (repo / "x").mkdir(parents=True)
    (repo / "x" / "2014-15_mx2ascenso.txt").write_text("""= Mexico | Ascenso 2014/15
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


def test_a_release_carries_only_the_declared_reports_and_never_the_pull_request_body(tmp_path):
    """Found by the first real candidate run on GitHub: the pull request body was written among the reports, packaged,
    and the licence gate (rightly) refused the whole candidate."""
    from types import SimpleNamespace

    from trivela_data.platform import cli, licensing
    rep = tmp_path / "reports"
    rep.mkdir()
    for name in ("summary.md", "parity.json", "pr-body.md", "notes.txt", "scratch.json"):
        (rep / name).write_text("x", encoding="utf-8")
    got = cli._report_files(SimpleNamespace(reports=rep))
    assert set(got) == {"summary.md", "parity.json"} and set(got) <= licensing.REPORTS
    assert cli.PR_BODY_DIR.parent == cli.EXPORT and "reports" not in cli.PR_BODY_DIR.parts
