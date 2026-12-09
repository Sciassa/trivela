"""Men's football only and licences of what is published (PR 38, B1 and B2): men, women and unknown records for every
source, the silver checks, the checks of release assets, and the licence/provenance gate of public bundles."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import duckdb
import pytest

from trivela_data import awards
from trivela_data.platform import licensing, perimeter, pipeline, release
from trivela_data.platform.adapters.openfootball import OpenFootball
from trivela_data.platform.adapters.static import StaticFiles
from trivela_data.platform.adapters.statsbomb import StatsBomb

STATIC = Path(__file__).resolve().parents[1] / "static"
MALE, FEMALE = "Q6581097", "Q6581072"


@pytest.fixture
def wh(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "BRONZE", tmp_path / "bronze")
    monkeypatch.setattr(pipeline, "STAGING", tmp_path / "staging")
    con = pipeline.connect(tmp_path / "w.duckdb")
    yield con
    con.close()


# ---- awards: Wikidata P21, never a Transfermarkt id ------------------------------------------------------------------
def test_awards_keep_men_only_and_never_guess_from_missing_information():
    rows = {"pallone": [{"qid": "Qm", "year": 2024, "tm": 1, "label": "A man"},
                        {"qid": "Qw", "year": 2024, "tm": 2, "label": "A woman with a Transfermarkt id"},
                        {"qid": "Qu", "year": 2023, "tm": 3, "label": "Nobody says"},
                        {"qid": "Qx", "year": 2022, "tm": 4, "label": "Two values"}],
            "scarpa": [{"qid": "Qm", "year": 2020, "tm": 1, "label": "A man"}]}
    sexes = {"Qm": {MALE}, "Qw": {FEMALE}, "Qu": set(), "Qx": {MALE, "Q48270"}}
    out = awards.classify(rows, sexes, {"pallone": set(), "scarpa": {"Q31930761"}})
    assert [r["qid"] for r in out["pallone"]] == ["Qm"] and all(r["sex"] == "male" for r in out["pallone"])
    assert out["perimeter"]["excluded"]["pallone"] == {"female": 1, "unknown": 2, "womens_award": 0}
    assert "Qw" not in json.dumps(out) and "woman" not in json.dumps(out)       # who was left out is not kept
    # an award classed as women's football is left out whole, whatever the winners say
    out = awards.classify(rows, sexes, {"pallone": {awards.WOMENS_FOOTBALL}, "scarpa": set()})
    assert out["pallone"] == [] and out["perimeter"]["excluded"]["pallone"]["womens_award"] == 4


def test_award_rows_without_an_explicit_male_classification_are_never_used():
    data = {"pallone": [{"qid": "Q1", "sex": "male"}, {"qid": "Q2"}, {"qid": "Q3", "sex": "female"}],
            "perimeter": {"excluded": {}}}
    assert [r["qid"] for _, r in perimeter.award_rows(data)] == ["Q1"]
    assert [r["qid"] for r in awards.men_rows(data, "pallone")] == ["Q1"]


def test_the_committed_awards_file_holds_men_only():
    data = json.loads((STATIC / "awards.json").read_text(encoding="utf-8"))
    rows = [r for k in perimeter.AWARD_KEYS for r in data[k]]
    assert rows and all(r["sex"] == "male" for r in rows)
    assert sum(v for ex in data["perimeter"]["excluded"].values() for v in ex.values()) >= 2   # the two women of 2026


def test_silver_awards_load_only_men(tmp_path, wh, monkeypatch):
    static = tmp_path / "static"
    static.mkdir()
    (static / "awards.json").write_text(json.dumps({
        "pallone": [{"qid": "Q1", "year": 2020, "tm": None, "label": "M", "sex": "male"},
                    {"qid": "Q2", "year": 2021, "tm": None, "label": "W"}],
        "scarpa": [], "perimeter": {}}), encoding="utf-8")
    (static / "managers.json").write_text("{}", encoding="utf-8")
    (static / "wd_careers.json").write_text(json.dumps({"fetched": "2026-12-01", "spells": []}), encoding="utf-8")
    import trivela_data.platform.adapters.static as st
    monkeypatch.setattr(st, "STATIC", static)
    o = pipeline.ingest_one(wh, StaticFiles("wikidata_static", ("awards.json", "managers.json", "wd_careers.json")), "r1")
    assert o.status == "ok", o.error
    assert wh.execute("select wikidata_qid from silver.awards").fetchall() == [("Q1",)]


# ---- openfootball: the reviewed list, unknown competitions stay out ------------------------------------------------
def _repo(tmp_path, files: dict[str, str]) -> Path:
    repo = tmp_path / "of"
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"]):
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *cmd], cwd=repo, check=True)
    return repo


MATCHES = """= {name} 2024/25
  Sat Aug 17 2024
    Club A  v Club B  1-0
"""


def test_openfootball_takes_only_reviewed_mens_competitions(tmp_path, wh):
    repo = _repo(tmp_path, {
        "africa/ghana/2024-25_gh1.txt": MATCHES.format(name="Ghana | Premier League"),      # reviewed, men's
        "europe/england/2024-25_eng.w1.txt": MATCHES.format(name="Women's Super League"),   # women's
        "europe/x/2024-25_xx9.txt": MATCHES.format(name="Some League"),                     # unknown: not reviewed
        "LICENSE.md": "CC0"})
    o = pipeline.ingest_one(wh, OpenFootball("openfootball_world", local_dir=repo), "r1")
    assert o.status == "ok", o.error
    assert wh.execute("select distinct code from silver.competitions where _source = 'openfootball_world'").fetchall() == [("gh1",)]
    assert wh.execute("select count(*) from silver.matches where _source = 'openfootball_world'").fetchone()[0] == 1
    bronze = next((pipeline.BRONZE / "openfootball_world").iterdir())
    assert sorted(p.name for p in bronze.rglob("*") if p.is_file()) == ["2024-25_gh1.txt", "LICENSE.md"]
    # a reviewed code whose file now names a women's competition is refused as well
    assert not perimeter.openfootball_world_ok("gh1", "Ghana Women's Premier League")


def test_openfootball_league_definitions_outside_the_list_are_left_out(tmp_path, wh):
    repo = _repo(tmp_path, {"africa/leagues.txt": """= International =
caf.cl     CAF Champions League
caf.wcl    CAF Women's Champions League

= Egypt =
1   Premiership
9   Brand new league
"""})
    o = pipeline.ingest_one(wh, OpenFootball("openfootball_leagues", local_dir=repo), "r1")
    assert o.status == "ok", o.error
    got = {c for (c,) in wh.execute("select code from silver.competitions where _source = 'openfootball_leagues'").fetchall()}
    assert got == {"caf.cl", "africa/Egypt/1"}
    assert not perimeter.check_warehouse(wh)


def test_the_reviewed_openfootball_list_has_no_womens_competition():
    lists = perimeter.openfootball_men()
    assert len(lists["world"]) >= 31 and len(lists["leagues"]) >= 400
    assert not [k for k, v in lists["leagues"].items() if perimeter.looks_womens(v)]
    assert not [k for k, v in lists["world"].items() if perimeter.looks_womens(v["name"])]


# ---- StatsBomb: competition_gender == "male" only --------------------------------------------------------------------
def test_statsbomb_sandbox_takes_male_competitions_only(tmp_path, wh):
    bronze = tmp_path / "sb"
    bronze.mkdir()
    (bronze / "competitions.json").write_text(json.dumps([
        {"competition_id": 1, "season_id": 1, "competition_name": "Serie A", "country_name": "Italy",
         "season_name": "2015/2016", "competition_gender": "male"},
        {"competition_id": 2, "season_id": 2, "competition_name": "FA Women's Super League", "country_name": "England",
         "season_name": "2019/2020", "competition_gender": "female"},
        {"competition_id": 3, "season_id": 3, "competition_name": "Mystery Cup", "country_name": "X",
         "season_name": "2020"}]), encoding="utf-8")
    counts = StatsBomb().load_silver(wh, bronze, "v1", "2026-12-08")
    assert counts["competition_seasons"] == 1 and counts["_excluded_not_men"] == 2
    assert wh.execute("select name from sandbox.competitions").fetchall() == [("Serie A",)]


# ---- checks on silver and on release assets --------------------------------------------------------------------------
def test_the_warehouse_check_finds_womens_records(tmp_path, wh):
    wh.execute("""insert into silver.competitions (competition_id, code, name, _source) values
                  ('trv:competition:1', 'XX', 'Frauen-Bundesliga', 'transfermarkt')""")
    awards_file = tmp_path / "awards.json"
    awards_file.write_text(json.dumps({"pallone": [{"qid": "Q1", "sex": "male"}], "scarpa": []}), encoding="utf-8")
    wh.execute("insert into silver.awards (award, wikidata_qid, _source) values ('pallone', 'Q1', 'wikidata_static'), "
               "('pallone', 'Q2', 'wikidata_static')")
    bad = perimeter.check_warehouse(wh, awards_file=awards_file)
    assert any("Frauen" in b or "women's names" in b for b in bad) and any("not classified" in b for b in bad)
    # without the classified file the awards cannot be vouched for: that is a violation too
    assert any("cannot be checked" in b for b in perimeter.check_warehouse(wh))


def test_reep_entities_marked_women_are_never_linked(tmp_path, wh):
    ents = tmp_path / "entities.parquet"
    duckdb.sql("select * from (values ('r1', 'player', 'A', 'men', 'IT'), ('r2', 'player', 'B', 'women', 'IT')) "
               "t(reep_id, entity_type, canonical_name, gender, country)").write_parquet(str(ents))
    wh.execute("""insert into meta.entity_external_ids values ('trv:player:1', 'player', 'reep', 'r2', null, null, 0.99,
                  'bridged', 'reep', '2026-12-08', '2026-12-08')""")
    assert perimeter.check_warehouse(wh, reep_entities=ents) == ["meta.entity_external_ids: 1 Reep entities marked women"]


def test_people_named_like_a_womens_marker_are_not_flagged():
    # male players called "Damen" or "Dames" exist: names of people are never checked by words
    assert perimeter.looks_womens("Frauen-Bundesliga") and perimeter.looks_womens("Women's Super League")
    assert perimeter.looks_womens("Liga F") and not perimeter.looks_womens("Ligue 1")
    assert "label" not in perimeter.NAME_COLUMNS.get("awards", ())


def _bundle(tmp_path, wh, monkeypatch, *, extra_award=None):
    """A real package of a tiny warehouse: wikidata_static awards (+ one coach), openfootball competitions."""
    static = tmp_path / "static"
    static.mkdir(exist_ok=True)
    rows = [{"qid": "Q1", "year": 2020, "tm": None, "label": "M", "sex": "male"}]
    (static / "awards.json").write_text(json.dumps({"pallone": rows, "scarpa": [], "perimeter": {}}), encoding="utf-8")
    (static / "managers.json").write_text("{}", encoding="utf-8")
    (static / "wd_careers.json").write_text(json.dumps({"fetched": "2026-12-01", "spells": []}), encoding="utf-8")
    import trivela_data.platform.adapters.static as st
    monkeypatch.setattr(st, "STATIC", static)
    monkeypatch.setattr(perimeter, "bronze_inputs", lambda con: (static / "awards.json", None))
    pipeline.ingest_one(wh, StaticFiles("wikidata_static", ("awards.json", "managers.json", "wd_careers.json")), "r1")
    wh.execute("""insert into silver.coaches values ('trv:coach:1', 'Name From Transfermarkt', '1970-01-01',
                  'wikidata_static', 'v', 0)""")
    if extra_award:
        wh.execute(f"insert into silver.awards (award, wikidata_qid, label, _source) values ('pallone', '{extra_award}', "
                   "'X', 'wikidata_static')")
    packs = tmp_path / "packs"
    (packs / "games").mkdir(parents=True, exist_ok=True)
    (packs / "manifest.json").write_text("{}")
    return packs, static / "awards.json"


def test_a_release_package_blanks_transfermarkt_names_and_passes_every_check(tmp_path, wh, monkeypatch):
    packs, aw = _bundle(tmp_path, wh, monkeypatch)
    pkg = release.package(wh, "r1", packs_dir=packs, reports={"summary.md": "ok"}, out=tmp_path / "rel")
    names = duckdb.sql(f"select name from read_parquet('{pkg / 'silver-open-coaches.parquet'}')").fetchall()
    assert names == [(None,)]                                   # the Transfermarkt name never leaves the warehouse
    assert licensing.check_package(pkg, kind="approved", awards_file=aw) == []
    m = json.loads((pkg / "release-manifest.json").read_text(encoding="utf-8"))
    assert m["assets"]["silver-open-awards.parquet"]["provenance"] == ["wikidata_static"]


def test_a_release_package_with_a_womens_award_is_refused(tmp_path, wh, monkeypatch):
    packs, _ = _bundle(tmp_path, wh, monkeypatch, extra_award="Q999")
    with pytest.raises(release.PackageRefused, match="not classified as men's football"):
        release.package(wh, "r1", packs_dir=packs, reports={}, out=tmp_path / "rel")


def test_an_undeclared_public_table_is_refused(tmp_path, wh, monkeypatch):
    packs, _ = _bundle(tmp_path, wh, monkeypatch)
    wh.execute("insert into silver.teams (team_id, kind, name, _source) values ('trv:team:1', 'club', 'X', 'wikidata_static')")
    with pytest.raises(release.PackageRefused, match="not declared"):
        release.package(wh, "r1", packs_dir=packs, reports={}, out=tmp_path / "rel")


def test_check_package_reads_the_downloaded_assets_themselves(tmp_path, wh, monkeypatch):
    packs, aw = _bundle(tmp_path, wh, monkeypatch)
    pkg = release.package(wh, "r1", packs_dir=packs, reports={}, out=tmp_path / "rel")
    # tamper with a published asset: a women's competition name inside trivela-open.duckdb
    c = duckdb.connect(str(pkg / "trivela-open.duckdb"))
    c.execute("create table silver.competitions (competition_id varchar, code varchar, name varchar, _source varchar)")
    c.execute("insert into silver.competitions values ('x', 'gh1', 'NWSL', 'openfootball_world')")
    c.close()
    bad = licensing.check_package(pkg, kind="approved", awards_file=aw)
    assert any("trivela-open.duckdb" in b and "women's names" in b for b in bad)


# ---- bronze: one licence per file, men only ----------------------------------------------------------------------
def test_no_bronze_for_mixed_or_restricted_sources(tmp_path):
    for sid in ("fjelstul_worldcup", "uefa_euro_bokamosho98", "wikidata_static", "reep", "transfermarkt",
                "openfootball_worldcup", "wikimedia_assets", "football_logos", "statsbomb_open"):
        assert sid not in licensing.BRONZE_PUBLIC, sid
        assert release.bronze_bundle(sid, "x", tmp_path) is None, sid
    # the reason is recorded for every source with no public bronze
    assert set(licensing.BRONZE_EXCLUDED) >= {"fjelstul_worldcup", "reep", "wikidata_static"}


def test_the_public_lineups_hold_the_world_cups_of_fjelstul_only():
    d = json.loads((STATIC / "intl_lineups.json").read_text(encoding="utf-8"))
    assert {m["src"] for m in d["matches"]} == {"wc"} and {m["comp"] for m in d["matches"]} == {"FIWC"}
    assert "CC BY-SA 4.0" in d["licence"] and "Fjelstul" in d["licence"]
    assert d["about"]["euro"]["commit"] and len(d["about"]["euro"]["files"]) == 6        # pins the private rebuild
    wc_ids = {p["id"] for m in d["matches"] for lu in m["lineups"].values() for p in lu}
    assert set(d["people"]) <= wc_ids                       # nobody known only from the Euros
    assert "intl_lineups.json" not in {n for n in ("intl_lineups.json",) if licensing.allowed_asset(n, "candidate")}


def test_the_euros_are_never_in_the_repository_nor_in_a_release():
    from trivela_data.platform import registry
    src = registry.SOURCES["uefa_euro_bokamosho98"]
    assert not src.mirror_public and src.kind != "repo_static" and "uefa_euro_bokamosho98" not in licensing.BRONZE_PUBLIC
    from trivela_data import intl_store
    assert intl_store.PRIVATE.is_relative_to(Path(__file__).resolve().parents[1] / "cache")      # git-ignored
    ignored = subprocess.run(["git", "check-ignore", "-q", str(intl_store.PRIVATE)], cwd=STATIC, check=False).returncode == 0
    assert ignored


def test_intl_store_merges_and_never_uses_a_stale_private_part(tmp_path, monkeypatch):
    from trivela_data import intl_store
    pub, priv = tmp_path / "pub.json", tmp_path / "priv.json"
    monkeypatch.setattr(intl_store, "PUBLIC", pub)
    monkeypatch.setattr(intl_store, "PRIVATE", priv)
    pub.write_text(json.dumps({"about": {"euro": {"commit": "c1", "files": {"a.csv": "h"}}},
                               "tm_names": {"2": {"name": "B", "dob": ""}}, "people": {"x:p:2": {"name": "B"}},
                               "matches": [{"src": "wc", "id": 1}]}))
    with pytest.raises(intl_store.PrivateMissing):                     # no Euros: an error, never a silent loss
        intl_store.load("tm1")
    body = {"tm_names": {"1": {"name": "A", "dob": ""}}, "people": {"x:p:1": {"name": "A"}}, "matches": [{"src": "euro", "id": 2}]}
    priv.write_text(json.dumps({"built_from": intl_store.private_key(pub.read_bytes(), "tm1"), **body}))
    full = intl_store.load("tm1")
    assert [m["id"] for m in full["matches"]] == [1, 2] and list(full["tm_names"]) == ["1", "2"]
    with pytest.raises(intl_store.PrivateMissing, match="tm_db_sha256"):     # built from another Transfermarkt file
        intl_store.load("tm2")
    pub.write_text(pub.read_text().replace("c1", "c2"))                       # another pinned commit
    with pytest.raises(intl_store.PrivateMissing, match="euro_commit"):
        intl_store.load("tm1")


def test_managers_file_is_wikidata_only_and_matches_as_before():
    from trivela_data import managers
    d = json.loads((STATIC / "managers.json").read_text(encoding="utf-8"))
    assert set(d) == {"source", "people"} and all(q.startswith("Q") for q in d["people"])
    assert all(set(v) == {"dob", "labels"} and all(lb == managers.norm(lb) for lb in v["labels"]) for v in d["people"].values())
    matched = {"José Mourinho": {"qid": "Q1", "dob": "1963-01-26"}, "Jose Mourinho": {"qid": "Q1", "dob": "1963-01-26"},
               "Carlo Ancelotti": {"qid": "Q2", "dob": "1959-06-10"}}
    f = managers.to_file(matched)
    assert "Mourinho" not in json.dumps(f) or "mourinho" in json.dumps(f)            # only normalised Wikidata labels
    assert managers.from_file(f, ["José Mourinho", "Jose Mourinho", "Carlo Ancelotti", "Unknown"]) == matched
    # a label shared by two people identifies nobody (the rule of managers.match)
    f["people"]["Q3"] = {"dob": "1980-01-01", "labels": ["carlo ancelotti"]}
    assert "Carlo Ancelotti" not in managers.from_file(f, ["Carlo Ancelotti"])


def test_every_static_file_has_a_declared_licence():
    files = sorted(p.name for p in STATIC.iterdir() if p.is_file())
    assert files == sorted(licensing.REPO_STATIC), set(files) ^ set(licensing.REPO_STATIC)
    for name, v in licensing.REPO_STATIC.items():
        assert v["provenance"] and v["licence"] and v["basis"], name


def test_a_bronze_bundle_with_a_file_outside_the_perimeter_is_refused(tmp_path, monkeypatch):
    bronze = tmp_path / "bronze"
    v = bronze / "openfootball_world" / "abc"
    (v / "africa").mkdir(parents=True)
    (v / "africa" / "2024-25_gh1.txt").write_text(MATCHES.format(name="Ghana | Premier League"), encoding="utf-8")
    monkeypatch.setattr(release, "BRONZE", bronze)
    b = release.bronze_bundle("openfootball_world", "abc", tmp_path / "out")
    assert b is not None and licensing.check_package(b, kind="bronze") == []
    (v / "africa" / "2024-25_xw1.txt").write_text(MATCHES.format(name="Unknown"), encoding="utf-8")
    with pytest.raises(release.PackageRefused, match="not a reviewed men's competition"):
        release.bronze_bundle("openfootball_world", "abc", tmp_path / "out")


def test_every_asset_of_a_release_needs_a_known_name_and_a_licence(tmp_path):
    d = tmp_path / "rel"
    d.mkdir()
    (d / "app-data.tar.gz").write_bytes(b"x")
    (d / "awards.json").write_text("{}")
    from trivela_data.platform.util import sha256_file
    (d / "release-manifest.json").write_text(json.dumps({"kind": "candidate", "assets": {
        "app-data.tar.gz": {"sha256": sha256_file(d / "app-data.tar.gz")},
        "awards.json": {"sha256": sha256_file(d / "awards.json"), "licence": "CC0"}}}))
    bad = licensing.check_package(d, kind="candidate")
    assert "app-data.tar.gz: no licence declared" in bad
    assert "awards.json: not an asset a public release may hold" in bad


# ---- Reep: an entity Reep marks women's is never linked, men's links are all kept ---------------------------------
def test_reep_links_men_and_unknown_anchored_entities_never_women(tmp_path, wh):
    from trivela_data.platform import ids
    from trivela_data.platform.adapters.reep import Reep
    ts = "2026-12-08"
    ids.register(wh, "player", "transfermarkt", "select * from (values ('10'), ('20'), ('30')) t(ext)",
                 evidence="transfermarkt", ts=ts)
    b = tmp_path / "reep"
    b.mkdir()

    def pq(name, sql):
        duckdb.sql(sql).write_parquet(str(b / f"{name}.parquet"))

    pq("bridges", """select * from (values ('rm', 'transfermarkt', null, '10', 'player'), ('rm', 'fbref', null, 'f1', 'player'),
        ('rw', 'transfermarkt', null, '20', 'player'), ('rw', 'fbref', null, 'f2', 'player'),
        ('ru', 'transfermarkt', null, '30', 'player')) t(reep_id, provider, namespace, external_id, entity_type)""")
    pq("entities", """select * from (values ('rm', 'player', 'M', 'men', 'IT'), ('rw', 'player', 'W', 'women', 'IT'),
        ('ru', 'player', 'U', null, 'IT')) t(reep_id, entity_type, canonical_name, gender, country)""")
    pq("redirects", "select * from (values ('x', 'y')) t(from_id, to_id) where false")
    pq("provider_aliases", "select * from (values ('rm', 'Mr M', 'name'), ('rw', 'Ms W', 'name')) t(reep_id, alias, alias_kind)")
    pq("overlay_links", "select * from (values ('rw', 'Q2', 'player')) t(reep_id, qid, entity_type)")
    pq("overlay_aliases", "select * from (values ('rw', 'Q2', 'W', 'en')) t(reep_id, qid, alias, language)")
    counts = Reep().load_silver(wh, b, "v1", ts)
    linked = {r for (r,) in wh.execute("select external_id from meta.entity_external_ids where provider_id = 'reep'").fetchall()}
    assert linked == {"rm", "ru"} and counts["_excluded_not_men"] == 1
    others = {r for (r,) in wh.execute("select external_id from meta.entity_external_ids where provider_id like 'fbref%' "
                                       "or provider_id = 'wikidata'").fetchall()}
    assert others == {"f1"}
    assert [a for (a,) in wh.execute("select alias from silver.entity_aliases").fetchall()] == ["Mr M"]
    assert perimeter.check_warehouse(wh, reep_entities=b / "entities.parquet") == []


def test_the_private_euros_are_never_rebuilt_from_files_other_than_the_recorded_ones(tmp_path, monkeypatch):
    from trivela_data import intl, intl_store
    pub = tmp_path / "pub.json"
    pub.write_text(json.dumps({"about": {"wc": {"commit": "w", "files": {"a.csv": "1"}},
                                         "euro": {"commit": "e", "files": {"b.csv": "2"}}}}))
    monkeypatch.setattr(intl_store, "PUBLIC", pub)
    monkeypatch.setattr(intl_store, "PRIVATE", tmp_path / "priv.json")
    monkeypatch.setattr(intl, "STATIC", pub)
    monkeypatch.setattr(intl, "file_hashes", lambda: {"wc": {"a.csv": "1"}, "euro": {"b.csv": "tampered"}})
    monkeypatch.setattr(intl, "build", lambda t: pytest.fail("must not build from unverified files"))
    with pytest.raises(RuntimeError, match="euro source files .* are not the recorded ones"):
        intl.ensure_private("tm")
    assert not (tmp_path / "priv.json").exists()
