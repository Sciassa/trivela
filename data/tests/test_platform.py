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
    # the approved content is read at the same ref as the baseline (M02: without it a change of the packs could never
    # find the approved packs in the working tree, and this test failed on every pull request that adds questions)
    rep = parity.output_parity(PACKS_OUT, approved=approved, ref=ref)
    assert not parity.blocking(rep), (rep["removed_unapproved"], rep["entities"]["removed_unapproved"])


def _mutate(kind, packs):
    """One change to a copy of the committed packs (M02 review: counter-proofs of the parity with an explicit ref)."""
    games, ents = packs / "games", packs / "entities.json"
    if kind == "new_question":
        items = json.loads((games / "asta.json").read_text(encoding="utf-8"))
        extra = dict(items[-1], id="m02counterproof")
        _write(games / "asta.json", items + [extra])
    elif kind == "removed_question":
        items = json.loads((games / "tiro_secco.json").read_text(encoding="utf-8"))
        _write(games / "tiro_secco.json", items[1:])
    elif kind == "changed_answer":
        items = json.loads((games / "tiro_secco.json").read_text(encoding="utf-8"))
        it = items[0]
        it["options"][it["correct"]] = it["options"][it["correct"]] + " (altro)"
        _write(games / "tiro_secco.json", items)
    elif kind == "removed_association":
        items = json.loads((games / "incrocio.json").read_text(encoding="utf-8"))
        next(p for p in items[0]["players"] if len(p[4]) > 1)[4].pop()
        _write(games / "incrocio.json", items)
    elif kind == "changed_entity":
        e = json.loads(ents.read_text(encoding="utf-8"))
        x = next(x for x in e if x["kind"] == "person")
        x["name"] = x["name"] + " Junior"
        _write(ents, e)


def _write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


@pytest.mark.parametrize("kind", ["new_question", "removed_question", "changed_answer", "removed_alias", "removed_association",
                                  "changed_entity"])
def test_the_ref_of_the_approved_baseline_still_blocks_every_loss(tmp_path, kind):
    """M02 review: the parity test reads the approved packs at the same ref as the approved baseline. On a temporary
    copy of the committed packs, measured against that ref, a new question passes and every loss blocks."""
    import os
    ref = os.environ.get("TRIVELA_APPROVED_REF", "origin/main")
    approved = parity.load_baseline(ref)
    if approved is None:
        pytest.skip(f"no approved baseline on {ref}")
    packs = _packs_copy(tmp_path)
    assert not parity.blocking(parity.output_parity(packs, approved=approved, ref=ref, exceptions_path=tmp_path / "none.json"))
    if kind == "removed_alias":
        # no entity of the approved packs has an alias today: the approved entities read at the ref get one, the copy
        # of the committed packs does not have it
        old = json.loads(parity.approved_entities(approved[0], ref))
        pid = next(x["id"] for x in old if x["kind"] == "person")
        next(x for x in old if x["id"] == pid)["aliases"] = ["Alias Di Prova"]
        rep = parity.entity_content(packs, json.dumps(old, ensure_ascii=False).encode(), {})
        assert rep["status"] == "regression" and rep["lost_unapproved"] == [f"{pid} aliases[]=Alias Di Prova"]
        return
    _mutate(kind, packs)
    rep = parity.output_parity(packs, approved=approved, ref=ref, exceptions_path=tmp_path / "none.json")
    assert parity.blocking(rep) is (kind != "new_question"), (kind, rep["status"], rep["content"]["status"])


# ---- content parity: facts inside the questions --------------------------------------------------------------------
def _edit_pack(packs, game, fn):
    f = packs / "games" / f"{game}.json"
    items = json.loads(f.read_text(encoding="utf-8"))
    fn(items)
    f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return items


def _content(packs, tmp_path, exc=None):
    return parity.output_parity(packs, approved=LOCAL, exceptions_path=exc or tmp_path / "none.json")


def test_a_lost_player_criterion_link_inside_the_incrocio_universe_blocks(tmp_path):
    """One association player-criterion of L'Incrocio's universe (a single question) disappears: same item ids, same
    counts, but a fact is gone."""
    packs = _packs_copy(tmp_path)
    holder = {}

    def drop(items):
        u = items[0]
        p = next(p for p in u["players"] if len(p[4]) > 1)
        holder["fact"] = f"{u['id']} players[{p[0]}].crit[]=\"{u['criteria'][p[4][-1]]['id']}\""
        p[4] = p[4][:-1]
    _edit_pack(packs, "incrocio", drop)
    rep = _content(packs, tmp_path)
    inc = rep["content"]["games"]["incrocio"]
    assert rep["games"]["incrocio"]["removed_unapproved"] == 0           # the id-level parity cannot see it
    assert inc["status"] == "regression" and parity.blocking(rep)
    assert rep["content"]["facts_unapproved"] == {"incrocio": [holder["fact"]]}


def test_a_player_lost_from_the_incrocio_universe_blocks_as_one_fact(tmp_path):
    packs = _packs_copy(tmp_path)
    gone = {}
    _edit_pack(packs, "incrocio", lambda items: gone.setdefault("p", items[0]["players"].pop()))
    rep = _content(packs, tmp_path)
    assert rep["content"]["facts_unapproved"] == {"incrocio": [f"incrocio-universo players[{gone['p'][0]}]"]}


def test_reordering_the_incrocio_criteria_is_not_a_change_of_content(tmp_path):
    packs = _packs_copy(tmp_path)

    def shuffle(items):
        u = items[0]
        n = len(u["criteria"])
        perm = list(reversed(range(n)))                      # new position of old index i: n-1-i
        u["criteria"] = [u["criteria"][perm[j]] for j in range(n)]
        for p in u["players"]:
            p[4] = sorted(n - 1 - i for i in p[4])
            if len(p) > 5:
                p[5] = sorted(n - 1 - i for i in p[5])
    _edit_pack(packs, "incrocio", shuffle)
    inc = _content(packs, tmp_path)["content"]["games"]["incrocio"]
    assert inc["status"] == "normalization" and inc["lost_facts"] == 0 and inc["gained_facts"] == 0


def test_a_lost_member_of_a_list_or_a_changed_right_answer_blocks(tmp_path):
    packs = _packs_copy(tmp_path)
    _edit_pack(packs, "decina", lambda items: items[0]["members"].pop())
    rep = _content(packs, tmp_path)
    assert rep["content"]["games"]["decina"]["status"] == "regression" and parity.blocking(rep)

    packs = _packs_copy(tmp_path / "b")

    def other_answer(items):
        it = next(i for i in items if isinstance(i.get("correct"), int) and len(i.get("options", [])) > 1)
        it["correct"] = (it["correct"] + 1) % len(it["options"])
    _edit_pack(packs, "tiro_secco", other_answer)
    rep = _content(packs, tmp_path)
    assert rep["content"]["games"]["tiro_secco"]["status"] == "regression" and parity.blocking(rep)


def test_a_new_wrong_option_or_an_accent_is_reported_but_not_a_loss(tmp_path):
    packs = _packs_copy(tmp_path)

    def wrong_option(items):
        it = next(i for i in items if isinstance(i.get("correct"), int) and len(i.get("options", [])) > 1)
        w = (it["correct"] + 1) % len(it["options"])
        it["options"][w] = it["options"][w] + " Bis"
    _edit_pack(packs, "tiro_secco", wrong_option)
    rep = _content(packs, tmp_path)
    ts = rep["content"]["games"]["tiro_secco"]
    assert ts["lost_facts"] == 0 and ts["changed_items"] == 1 and not parity.blocking(rep)

    packs = _packs_copy(tmp_path / "b")

    def accent(items):
        m = items[0]["members"][0]
        m["name"] = m["name"].replace("a", "á", 1) if "a" in m["name"] else m["name"] + "é"
    _edit_pack(packs, "decina", accent)
    rep = _content(packs, tmp_path)
    assert rep["content"]["games"]["decina"]["lost_facts"] == 0 and not parity.blocking(rep)


def test_a_lost_fact_passes_only_with_a_specific_reason_bound_to_the_approved_packs(tmp_path):
    packs = _packs_copy(tmp_path)
    _edit_pack(packs, "decina", lambda items: items[0]["members"].pop())
    rep = _content(packs, tmp_path)
    proposal = parity.propose_exceptions(rep, candidate="candidate-test")
    (fact,) = proposal["facts"]["decina"]
    exc = tmp_path / "exceptions.json"
    exc.write_text(json.dumps(proposal), encoding="utf-8")
    assert parity.blocking(_content(packs, tmp_path, exc))                  # the placeholder approves nothing
    why = "Transfermarkt ha corretto le presenze di questo giocatore, che scende sotto la soglia della lista"
    reviewed = dict(proposal, facts={"decina": {fact: why}})
    exc.write_text(json.dumps(reviewed), encoding="utf-8")
    ok = _content(packs, tmp_path, exc)
    assert ok["content"]["games"]["decina"]["status"] == "approved_removal" and not parity.blocking(ok)
    for reason in ("ok", "fatto cambiato", "DA COMPILARE: " + why):
        exc.write_text(json.dumps(dict(reviewed, facts={"decina": {fact: reason}})), encoding="utf-8")
        assert parity.blocking(_content(packs, tmp_path, exc)), reason
    other = dict(reviewed, base_baseline_sha256="0" * 64)                   # written for another baseline
    exc.write_text(json.dumps(other), encoding="utf-8")
    assert parity.blocking(_content(packs, tmp_path, exc))


def test_exceptions_bind_to_the_packs_only_where_the_default_branch_has_no_baseline(tmp_path):
    exc = tmp_path / "exceptions.json"
    exc.write_text(json.dumps({"base_baseline_sha256": "b" * 64, "base_packs_sha256": "p" * 64, "facts": {}}), encoding="utf-8")
    assert parity.load_exceptions("b" * 64, exc, "x" * 64)              # the baseline it names
    assert not parity.load_exceptions("c" * 64, exc, "p" * 64)          # a baseline exists: the packs do not suffice
    assert parity.load_exceptions(None, exc, "p" * 64)                  # first pull request: the packs of main
    assert not parity.load_exceptions(None, exc, "q" * 64)
    assert not parity.load_exceptions(None, exc, None)


def test_a_lost_alias_of_an_entity_is_a_lost_alternative_answer(tmp_path):
    (tmp_path / "entities.json").write_text(json.dumps(
        [{"id": "tm:p:1", "kind": "person", "name": "Ivica Vastić", "aliases": ["Vastic"]}]), encoding="utf-8")
    approved = json.dumps([{"id": "tm:p:1", "kind": "person", "name": "Ivica Vastic",
                            "aliases": ["Vastic", "Vasti", "Ivo Vastic"]}]).encode()
    rep = parity.entity_content(tmp_path, approved, {})
    assert rep["status"] == "regression" and rep["lost_unapproved"] == ["tm:p:1 aliases[]=Vasti", "tm:p:1 aliases[]=Ivo Vastic"]
    why = {"facts": {"entities": {k: "la fonte ha tolto questo alias, che non era il nome di nessun giocatore"
                                  for k in rep["lost_unapproved"]}}}
    assert parity.entity_content(tmp_path, approved, why)["status"] == "approved_removal"
    same = json.dumps([{"id": "tm:p:1", "kind": "person", "name": "Ivica Vastic", "aliases": ["Vastic"]}]).encode()
    assert parity.entity_content(tmp_path, same, {})["status"] == "new_information"      # only a new spelling


def test_no_fact_lost_against_the_packs_of_the_default_branch_without_an_approved_exception():
    """The first pull request of the platform: the default branch has packs but no baseline. Every question and every
    fact inside them is compared, and each loss needs a reasoned entry of data/baseline/exceptions.json."""
    import os
    import subprocess
    ref = os.environ.get("TRIVELA_APPROVED_REF", "origin/main")
    if parity.load_baseline(ref) is not None:
        pytest.skip(f"{ref} has an approved baseline: test_no_question_lost_against_the_approved_baseline covers it")
    if subprocess.run(["git", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"], cwd=BASELINE_DIR.parent.parent,
                      capture_output=True, check=False).returncode != 0:
        pytest.skip(f"{ref} is not fetched")
    rep = parity.content_report(PACKS_OUT, ref)
    assert rep["status"] != "regression", (rep.get("why"), rep["facts_unapproved"], rep["removed_unapproved"])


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
