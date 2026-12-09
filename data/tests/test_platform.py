"""Tests of the data platform (PR 38): registry policies, adapters that must refuse, canonical ids, the
openfootball parser, gold rebuilt exactly from silver, parity classification, release packaging, baseline."""

from __future__ import annotations

import gzip
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from trivela_data.paths import PACKS_OUT
from trivela_data.platform import baseline, ids, parity, pipeline, registry, release
from trivela_data.platform.adapters import ADAPTERS
from trivela_data.platform.adapters.base import SourceNotAllowed
from trivela_data.platform.adapters.commercial import ApiFootball, OpenMatchday, Sportmonks
from trivela_data.platform.adapters.openfootball import parse_leagues, parse_matches
from trivela_data.platform.adapters.transfermarkt import Transfermarkt
from trivela_data.platform.gold import build_tm_compat
from trivela_data.platform.paths import BASELINE, BASELINE_DIR, DB, GOLD_TM

BASE = json.loads(BASELINE.read_text(encoding="utf-8"))


# ---- registry -------------------------------------------------------------------------------------------------------
def test_scraping_targets_are_prohibited_and_have_no_adapter():
    for sid in ("sofascore", "flashscore", "diretta", "onefootball"):
        assert registry.SOURCES[sid].status == "prohibited"
        assert registry.may_run(sid)[0] is False
    adapter_ids = {a.source_id for a in ADAPTERS(evaluation=True)}
    assert not adapter_ids & {"sofascore", "flashscore", "diretta", "onefootball"}
    assert adapter_ids <= set(registry.SOURCES)


def test_commercial_and_non_commercial_sources_refuse_to_run():
    for sid in ("api_football", "sportmonks"):
        s = registry.SOURCES[sid]
        assert s.status == "disabled" and s.requires_agreement and not s.agreement_ref
        assert registry.may_run(sid)[0] is False
    for adapter in (ApiFootball(), Sportmonks(), OpenMatchday()):
        with pytest.raises(SourceNotAllowed):
            adapter.discover()


def test_restricted_sources_are_never_mirrored_and_gold_is_transfermarkt_only():
    for s in registry.SOURCES.values():
        if s.redistribution in ("restricted", "unverified", "prohibited"):
            assert not s.mirror_public, s.id
        if s.gold_domains:
            assert s.status == "production", s.id
    assert not registry.SOURCES["transfermarkt"].mirror_public
    for domain in registry.TM_GOLD:
        assert registry.gold_source(domain) == "transfermarkt"
    assert registry.SOURCES["statsbomb_open"].status == "evaluation"
    assert registry.SOURCES["open_matchday"].status == "evaluation"


# ---- canonical ids -------------------------------------------------------------------------------------------------
def test_canonical_ids_are_deterministic_and_equal_in_python_and_sql():
    a = ids.canonical_id("player", "transfermarkt", "28003")
    assert a == ids.canonical_id("player", "transfermarkt", "28003")
    assert a.startswith("trv:player:") and len(a.split(":")[2]) == 16
    assert a != ids.canonical_id("team", "transfermarkt", "28003")
    sql = duckdb.sql(f"select {ids.sql_canonical('player', 'transfermarkt', chr(39) + '28003' + chr(39))}").fetchall()[0][0]
    assert sql == a


def test_register_is_idempotent_and_keeps_existing_ids(tmp_path):
    con = pipeline.connect(tmp_path / "w.duckdb")
    con.execute("create temp table v as select * from (values ('1'), ('2')) t(ext)")
    assert ids.register(con, "player", "transfermarkt", "select ext from v", evidence="t", ts="x") == 2
    assert ids.register(con, "player", "transfermarkt", "select ext from v", evidence="t", ts="y") == 0
    # an id already linked to another canonical entity keeps it (mappings are never rewritten by registration)
    con.execute("""insert into meta.entity_external_ids values ('trv:player:00000000000000aa', 'player', 'transfermarkt',
                   '3', null, null, 1.0, 'anchor', 't', 'x', 'x')""")
    con.execute("insert into v values ('3')")
    ids.register(con, "player", "transfermarkt", "select ext from v", evidence="t", ts="z")
    assert con.execute("select cid from idm_transfermarkt_player where ext = '3'").fetchone()[0] == "trv:player:00000000000000aa"
    assert con.execute("select count(*) from meta.entity_external_ids").fetchone()[0] == 3


# ---- openfootball parser ---------------------------------------------------------------------------------------------
MATCHES = """= Testland | Premier League 2023/24

▪ Matchday 1
  Fri Aug 18 2023
    16:00  Alpha FC (TST)          v Beta SC (TST)            1-2 (0-1)
           Gamma FC                v Delta FC                 2-1 a.e.t. (1-1, 0-0)
  Sat Aug 19
           Eps FC                  v Zeta FC                  3-2 pen. (1-1, 0-0)
           Eta FC                  v Theta FC                 4-5 pen. 2-2 a.e.t. (1-1, 0-1)
           Iota FC                 v Kappa FC                 0-3    [awarded]
           Lambda FC               v Mu FC                    [cancelled]
           Nu FC                abd.   Xi FC                  [abandoned at 0-0 in 68']
  Sat Jan 6
           Alpha FC                v Gamma FC                 0-0
  14.03.
           Beta SC                 v Delta FC                 1-1
"""


def test_openfootball_parser_reads_scores_notes_and_dates_without_guessing():
    header, rows, unparsed = parse_matches(MATCHES)
    assert header == {"name": "Testland Premier League", "season": "2023/24"} and unparsed == 0
    by = {(r["home"], r["away"]): r for r in rows}
    a = by[("Alpha FC", "Beta SC")]
    assert (a["hs"], a["as"], a["ht"], a["note"], a["home_cc"], str(a["date"])) == (1, 2, (0, 1), None, "TST", "2023-08-18")
    assert (by[("Gamma FC", "Delta FC")]["hs"], by[("Gamma FC", "Delta FC")]["note"]) == (2, "aet")
    assert by[("Gamma FC", "Delta FC")]["ht"] is None                       # ambiguous after extra time: not guessed
    assert (by[("Eps FC", "Zeta FC")]["hs"], by[("Eps FC", "Zeta FC")]["as"], by[("Eps FC", "Zeta FC")]["note"]) == (1, 1, "pen")
    assert (by[("Eta FC", "Theta FC")]["hs"], by[("Eta FC", "Theta FC")]["as"]) == (2, 2)
    assert by[("Iota FC", "Kappa FC")]["note"] == "awarded"
    assert by[("Lambda FC", "Mu FC")]["note"] == "cancelled" and by[("Lambda FC", "Mu FC")]["hs"] is None
    assert by[("Nu FC", "Xi FC")]["note"] == "abandoned" and by[("Nu FC", "Xi FC")]["hs"] is None
    assert str(by[("Alpha FC", "Gamma FC")]["date"]) == "2024-01-06"      # split season: January is the next year
    assert str(by[("Beta SC", "Delta FC")]["date"]) == "2024-03-14"       # numeric dates


def test_openfootball_parser_never_attaches_matches_to_an_unknown_date():
    _, rows, unparsed = parse_matches("= X League 2020\n  Someday 31\n    A FC v B FC 1-0\n")
    assert rows == [] and unparsed == 2


def test_openfootball_leagues_parser():
    rows = parse_leagues("""= International =
uefa.cl   1992/93-   UEFA Champions League   ## note
                       | Champions League
                       | uefa.champ | uefa.champs
""", "europe")
    assert rows == [{"code": "uefa.cl", "years": "1992/93-", "name": "UEFA Champions League",
                     "aliases": ["Champions League", "uefa.champ", "uefa.champs"], "region": "europe",
                     "section": "International", "key": "uefa.cl"}]
    # "1" is the top division of every country: the key qualifies it by section, and a reused code by its period
    rows = parse_leagues("""= Peru =
1   Primera Division
= Mexico =
2   2020/21-   Liga de Expansión MX
2   -2019/20   Ascenso MX
""", "south-america")
    assert [r["key"] for r in rows] == ["south-america/Peru/1", "south-america/Mexico/2",
                                        "south-america/Mexico/2@-2019/20"]


# ---- gold rebuilt from silver, value for value ----------------------------------------------------------------------
def _sample_value(ty: str, i: int, col: str):
    if i == 2:
        return None                                   # every column also holds a NULL
    if col in ("player_current_club_id",) and i == 1:
        return "-1"                                   # the dataset's "unknown club"
    if ty.startswith("DECIMAL"):
        return f"{1000 * (i + 1)}.500"
    return {"VARCHAR": f"{col}-{i}" if not col.endswith("_id") else str(10 + i), "INTEGER": 10 + i,
            "FLOAT": 1.25 + i, "DATE": f"2024-0{i + 1}-15", "TIMESTAMP": f"2001-0{i + 1}-02 00:00:00"}[ty]


def _tiny_tm(path: Path) -> None:
    """A Transfermarkt-shaped file with the committed baseline's exact schema and a few rows with edge values."""
    con = duckdb.connect(str(path))
    for t, meta in BASE["dataset"]["tables"].items():
        cols = ", ".join(f'"{c}" {ty}' for c, ty in meta["columns"])
        con.execute(f'create table "{t}" ({cols})')
        n = 1 if t == "version" else 3
        for i in range(n):
            vals = [_sample_value(ty, i, c) if t != "version" else "abc123" for c, ty in meta["columns"]]
            if t != "version":       # keys are never NULL upstream (a NULL key fails the silver load on purpose)
                c0, ty0 = meta["columns"][0]
                vals[0] = _sample_value(ty0, i, c0) if i != 2 else _sample_value(ty0, 0, c0).replace("10", "12") \
                    if isinstance(_sample_value(ty0, 0, c0), str) else 12
            con.execute(f'insert into "{t}" values ({", ".join("?" * len(vals))})', vals)
    con.close()


def test_gold_rebuilds_the_transfermarkt_tables_exactly(tmp_path):
    bronze = tmp_path / "bronze"
    bronze.mkdir()
    tm = bronze / "transfermarkt-datasets.duckdb"
    _tiny_tm(tm)
    con = pipeline.connect(tmp_path / "w.duckdb")
    ad = Transfermarkt(local_file=tm)
    ad.open_bronze(con, bronze)
    ad.load_silver(con, bronze, "v1", "t")
    ad.close_bronze(con)
    con.execute("insert into meta.source_releases values ('transfermarkt', 'transfermarkt-datasets.duckdb', 'v1', null, "
                "'abc123', null, null, null, null, 't', null)")
    con.execute("insert into meta.source_watermarks values ('transfermarkt', 'transfermarkt-datasets.duckdb', 'v1', null, "
                "null, null, null)")
    out = tmp_path / "gold.duckdb"
    build_tm_compat(con, out=out, staging=tmp_path / "staging")
    con.close()
    rep = parity.dataset_parity(tm, out)
    assert rep["status"] == "identical", rep


@pytest.mark.skipif(not (DB.exists() and GOLD_TM.exists()), reason="local warehouse not built (python -m trivela_data.platform run)")
def test_built_warehouse_gold_matches_the_baseline_dataset():
    snap = baseline.snapshot_dataset(GOLD_TM)
    con = duckdb.connect(str(DB), read_only=True)
    commit = con.execute("select upstream_commit from meta.source_releases r join meta.source_watermarks w "
                         "using (source_id, dataset_id, version) where source_id = 'transfermarkt'").fetchone()[0]
    con.close()
    if commit != BASE["dataset"]["upstream_commit"]:
        pytest.skip("the warehouse holds a newer Transfermarkt version than the baseline")
    assert snap["tables"] == BASE["dataset"]["tables"]


# ---- baseline and parity ---------------------------------------------------------------------------------------------
def test_committed_app_data_matches_the_baseline():
    """apps/web/public/data changes only together with data/baseline (python -m trivela_data.platform baseline --accept)."""
    out = baseline.snapshot_outputs(PACKS_OUT)
    for g, b in BASE["outputs"]["games"].items():
        assert out["games"][g]["sha256"] == b["sha256"], g
    assert out["entities"]["sha256"] == BASE["outputs"]["entities"]["sha256"]
    ids_ = json.loads(gzip.decompress((BASELINE_DIR / "ids.json.gz").read_bytes()))
    assert len(ids_["entities"]) == BASE["outputs"]["entities"]["count"]
    assert BASE["outputs"]["public_ids"]["prefixes"].keys() >= {"tm:p", "x:p", "comp"}   # legacy ids preserved


# these tests compare with the working-tree baseline explicitly (CI jobs may point TRIVELA_APPROVED_REF elsewhere)
LOCAL = parity.load_baseline(None)


def _packs_copy(tmp_path):
    packs = tmp_path / "data"
    shutil.copytree(PACKS_OUT, packs)
    return packs


def test_parity_blocks_the_loss_of_a_single_question(tmp_path):
    packs = _packs_copy(tmp_path)
    assert parity.output_parity(packs, approved=LOCAL)["status"] == "identical"
    f = packs / "games" / "asta.json"
    items = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps(items[1:], ensure_ascii=False), encoding="utf-8")       # one question less
    rep = parity.output_parity(packs, approved=LOCAL, exceptions_path=tmp_path / "none.json")
    assert rep["games"]["asta"]["status"] == "regression" and parity.blocking(rep)
    assert rep["removed_unapproved"] == {"asta": [items[0]["id"]]}
    f.unlink()                                                                       # a whole pack
    assert parity.blocking(parity.output_parity(packs, approved=LOCAL, exceptions_path=tmp_path / "none.json"))


def test_parity_blocks_the_loss_of_a_single_entity(tmp_path):
    packs = _packs_copy(tmp_path)
    f = packs / "entities.json"
    ents = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps(ents[1:], ensure_ascii=False), encoding="utf-8")
    rep = parity.output_parity(packs, approved=LOCAL, exceptions_path=tmp_path / "none.json")
    assert rep["entities"]["removed_unapproved"] == [ents[0]["id"]] and parity.blocking(rep)


def test_removal_passes_only_with_an_exception_bound_to_the_approved_baseline(tmp_path):
    packs = _packs_copy(tmp_path)
    f = packs / "games" / "asta.json"
    items = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps(items[1:], ensure_ascii=False), encoding="utf-8")
    rep = parity.output_parity(packs, approved=LOCAL, exceptions_path=tmp_path / "none.json")
    proposal = parity.propose_exceptions(rep, candidate="candidate-test")
    assert proposal["items"] == {"asta": {items[0]["id"]: proposal["items"]["asta"][items[0]["id"]]}}
    exc = tmp_path / "exceptions.json"
    exc.write_text(json.dumps(proposal), encoding="utf-8")
    # the proposal is only a placeholder: merging it as it is approves nothing
    assert parity.blocking(parity.output_parity(packs, approved=LOCAL, exceptions_path=exc))
    reviewed = dict(proposal, items={"asta": {items[0]["id"]: "Transfermarkt ha corretto il prezzo d'asta di questa "
                                                               "domanda, che non è più vero nella nuova versione"}})
    exc.write_text(json.dumps(reviewed), encoding="utf-8")
    ok = parity.output_parity(packs, approved=LOCAL, exceptions_path=exc)
    assert ok["games"]["asta"]["status"] == "approved_removal" and not parity.blocking(ok)
    stale = dict(reviewed, base_baseline_sha256="0" * 64)                          # written for another baseline
    exc.write_text(json.dumps(stale), encoding="utf-8")
    assert parity.blocking(parity.output_parity(packs, approved=LOCAL, exceptions_path=exc))
    for reason in (" ", "ok", "fatto cambiato o non più verificabile", "Rimozione approvata.", "tolta perché sì",
                   "DA COMPILARE: Transfermarkt ha corretto il prezzo d'asta della domanda"):
        exc.write_text(json.dumps(dict(reviewed, items={"asta": {items[0]["id"]: reason}})), encoding="utf-8")
        assert parity.blocking(parity.output_parity(packs, approved=LOCAL, exceptions_path=exc)), reason


def test_changed_questions_are_reported_not_silent(tmp_path):
    packs = _packs_copy(tmp_path)
    f = packs / "games" / "asta.json"
    items = json.loads(f.read_text(encoding="utf-8"))
    items[0]["script"] = items[0]["script"] + " (cambiato)"
    f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    rep = parity.output_parity(packs, approved=LOCAL, reference_dir=PACKS_OUT, exceptions_path=tmp_path / "none.json")
    assert rep["games"]["asta"]["status"] == "new_information" and rep["games"]["asta"]["changed"] == 1
    assert rep["games"]["asta"]["changed_sample"] == [items[0]["id"]] and not parity.blocking(rep)


def test_a_new_question_is_additive(tmp_path):
    packs = _packs_copy(tmp_path)
    f = packs / "games" / "asta.json"
    items = json.loads(f.read_text(encoding="utf-8"))
    items.append(dict(items[0], id="nuova-domanda"))
    f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    rep = parity.output_parity(packs, approved=LOCAL, reference_dir=PACKS_OUT, exceptions_path=tmp_path / "none.json")
    assert rep["games"]["asta"]["status"] == "additive" and not parity.blocking(rep)


def test_a_shrinking_domain_blocks_unless_approved():
    approved = {"players": 10, "matches": 5}
    assert parity.domain_parity({"players": 11, "matches": 5}, approved)["status"] == "additive"
    assert parity.domain_parity({"players": 9, "matches": 5}, approved)["status"] == "regression"
    assert parity.domain_parity({"matches": 5}, approved)["status"] == "regression"
    exc = {"domains": {"players": "un giocatore duplicato è stato fuso a monte da Transfermarkt"}}
    assert parity.domain_parity({"players": 9, "matches": 5}, approved, exc)["status"] == "approved_removal"


def test_no_question_lost_against_the_approved_baseline_of_the_default_branch():
    """The committed app data against the baseline approved on the default branch (CI fetches it): any loss must be
    listed in data/baseline/exceptions.json, i.e. approved by merging the pull request that removes it."""
    import os
    ref = os.environ.get("TRIVELA_APPROVED_REF", "origin/main")
    approved = parity.load_baseline(ref)
    if approved is None:
        pytest.skip(f"no approved baseline on {ref} yet: this change creates the first one")
    rep = parity.output_parity(PACKS_OUT, approved=approved)
    assert not parity.blocking(rep), (rep["removed_unapproved"], rep["entities"]["removed_unapproved"])


# ---- release packaging ---------------------------------------------------------------------------------------------
def test_release_archives_are_deterministic_and_verified(tmp_path):
    src = tmp_path / "src"
    (src / "games").mkdir(parents=True)
    (src / "games" / "a.json").write_text("[1]", encoding="utf-8")
    (src / "manifest.json").write_text("{}", encoding="utf-8")
    release._tar_gz(src, tmp_path / "a.tar.gz")
    release._tar_gz(src, tmp_path / "b.tar.gz")
    assert (tmp_path / "a.tar.gz").read_bytes() == (tmp_path / "b.tar.gz").read_bytes()
    out = tmp_path / "rel"
    out.mkdir()
    shutil.copy(tmp_path / "a.tar.gz", out / "app-data.tar.gz")
    from trivela_data.platform.util import sha256_file, write_json
    write_json(out / "release-manifest.json", {"assets": {"app-data.tar.gz": {"sha256": sha256_file(out / "app-data.tar.gz")}}})
    assert release.verify_dir(out) == []
    (out / "app-data.tar.gz").write_bytes(b"corrupted")
    assert release.verify_dir(out) == ["app-data.tar.gz"]
    assert release.bronze_bundle("transfermarkt", "x", tmp_path) is None    # never mirrored


def test_private_crosswalk_rows_stay_out_of_the_public_release():
    assert "transfermarkt" in release.PRIVATE_CROSSWALK and "coach" in release.PRIVATE_CROSSWALK
