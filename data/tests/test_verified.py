"""Rules found by the independent verification of every question (SPEC §0.15, v28). Each test pins a real error that
reached the packs once; none of them may be weakened."""

import json
import re
from pathlib import Path

import pytest

from trivela_data.tm_core import TM_DB

DATA = Path(__file__).resolve().parents[2] / "apps" / "web" / "public" / "data" / "games"
packs = pytest.mark.skipif(not (DATA / "tiro_secco.json").exists(), reason="packs not generated")
needs_db = pytest.mark.skipif(not TM_DB.exists(), reason="Transfermarkt dataset not downloaded")


def load(game):
    return json.loads((DATA / f"{game}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def tm():
    from trivela_data.tm_core import TM
    return TM()


# ---------------------------------------------------------------- facts layer

@needs_db
def test_a_second_leg_won_on_penalties_keeps_its_scorers(tm):
    """Atlético-Leverkusen 2014/15: 1-0, 3-2 on penalties, recorded 4-2. Goals plus the kicks scored give the recorded
    score; the old rule «the goals must be level» threw the game (and Mandžukić's goal) away."""
    assert tm.q("select count(*) from g_goal_ok where gid = 2517522")[0][0] == 1


@needs_db
def test_complete_seasons(tm):
    """No window may hold a season with games missing: the 2025/26 Champions League has no final in the dataset; the
    Ligue 1 2019/20, stopped by the pandemic, is complete with its 279 games."""
    assert not tm.season_full("CL", 2025)
    assert tm.season_full("CL", 2024) and tm.season_full("CL", 2019)
    assert tm.season_full("FR1", 2019) and tm.season_full("IT1", 2023)
    assert not tm.valid_seasons("CL", None, "goal").get(2025)


@needs_db
def test_season_numbers_come_from_the_reports_and_unsure_assists_are_kept_out(tm):
    """Sterling, Premier League 2017/18: 11 assists in the goal events, 15 in the appearance rows. No certain number:
    never a card, an option or a top on assists that season."""
    from trivela_data.gen_seasons import Seasons
    s = Seasons(tm)
    assert not s.sure("GB1", 2017, 134425)
    games, goals, assists = s.apx[("GB1", 2017)][134425][281]
    assert (games, goals) == (33, 18)


# ---------------------------------------------------------------- Tiro Secco

CL_AGGREGATE = ("ts_compleanno", "ts_tripletta", "ts_rimonta", "ts_allenatore_compleanno", "ts_primo_gol", "ts_mai_gol")


@packs
def test_champions_league_claims_exclude_the_qualifiers():
    """The dataset has no Champions League qualifiers: every claim on the whole competition says so."""
    for it in load("tiro_secco"):
        g = it["generator"].split("@")[0]
        if "comp:CL" in it["entities"] and (g in CL_AGGREGATE or g.startswith("an_")):
            assert "qualificazioni escluse" in it["question"], it["question"]
    for game, key in (("decina", "description"), ("asta", "description"), ("dischetto", "definition")):
        for it in load(game):
            if "comp:CL" in it["entities"]:
                assert "qualificazioni escluse" in it[key].lower(), it["title"]
    u = load("incrocio")[0]
    cl = next(c for c in u["criteria"] if c["id"] == "flag:cl_goal")
    assert "qualificazioni escluse" in cl["label"] and "2025/26" not in cl["label"]


@packs
def test_rare_records_state_a_window_with_line_ups_when_they_need_them():
    """Substitutes and red cards need line-ups: 2012/13 has none, so those records start in 2013/14."""
    for it in load("tiro_secco"):
        g = it["generator"].split("@")[0]
        if g.startswith(("an_gol_lampo", "an_subentrato", "an_espulso_presto", "an_panchina", "an_andata")):
            m = re.search(r"stagioni (\d{4})/\d{2}–", it["question"])
            assert m and int(m.group(1)) >= 2013, it["question"]


@packs
def test_rooney_is_never_a_wrong_option_of_own_goal_and_goal():
    """He did it in 2012/13 (no line-ups that season): «never» is proven on every game he may have played."""
    for it in load("tiro_secco"):
        if it["generator"].startswith("an_autogol_e_gol") and "comp:GB1" in it["entities"] and "Wayne Rooney" in it["options"]:
            assert it["options"][it["correct"]] == "Wayne Rooney"


@packs
def test_no_wrong_surname_is_shared_by_two_opponents_too():
    """Valencia-Villarreal 2019/20: Torres was the answer, but Gómez was on both teams as well."""
    seen = 0
    for it in load("tiro_secco"):
        if it["generator"].startswith("ts_omonimi") and "Valencia-Villarreal 2-1" in it["question"]:
            wrong = {x for i, x in enumerate(it["options"]) if i != it["correct"]}
            assert not wrong & {"Torres", "Gómez"}, it["options"]
            seen += 1
    assert seen


@needs_db
@packs
def test_no_option_is_a_name_two_players_of_the_competition_share(tm):
    """«Danilo» in the Premier League is two players (a defender and a midfielder): never an option."""
    for it in load("tiro_secco"):
        comps = [e[5:] for e in it["entities"] if e.startswith("comp:")]
        g = it["generator"].split("@")[0]
        if len(comps) != 1 or not (g.startswith("an_") or g in ("ts_compleanno", "ts_festa", "ts_mai_gol", "ts_due_maglie")):
            continue
        same = tm.homonyms(comps[0])
        assert not set(it["options"]) & same, (it["question"], set(it["options"]) & same)


@packs
def test_yellow_card_comparisons_have_no_second_yellows():
    """Roque Mesa, Liga 2022/23: 10 yellows and a second yellow. 10 or 11 depends on who counts: never an option."""
    for it in load("tiro_secco"):
        if it["generator"].startswith("ts_confronto_gialli") and "Liga 2022/23" in it["question"]:
            assert "Roque Mesa" not in it["options"]


@packs
def test_squad_value_counts_players_without_a_valuation_as_zero():
    for it in load("tiro_secco"):
        if it.get("tag") == "valore":
            assert "senza valutazione = 0" in it["question"] and "conta zero" in it["script"]


# ---------------------------------------------------------------- Figurina

@needs_db
@packs
def test_figurina_clues_point_at_one_man(tm):
    """Boateng and Hummels, Bayern 2017/18: centre-backs, German, born in 1988. Such a card is never played."""
    from trivela_data.gen_figurina import twin
    from trivela_data.gen_seasons import Seasons
    s = Seasons(tm)
    comp_of = {"Serie A": "IT1", "Premier League": "GB1", "Liga": "ES1", "Bundesliga": "L1", "Ligue 1": "FR1"}
    for it in load("figurina"):
        c = it["card"]
        pid, comp, season = int(c["id"][5:]), comp_of[c["competition"]], int(c["season"][:4])
        club = next(iter(s.apx[(comp, season)][pid]))
        rec = {"comp": comp, "season": season, "club": club}
        assert not twin(tm, s, pid, rec, c, tm.players[pid]["dob"].year), c["name"]
        assert not (c["name"] == "Jérôme Boateng" and c["season"] == "2017/18")


@needs_db
@packs
def test_figurina_numbers_match_the_reports(tm):
    from trivela_data.gen_seasons import Seasons
    s = Seasons(tm)
    comp_of = {"Serie A": "IT1", "Premier League": "GB1", "Liga": "ES1", "Bundesliga": "L1", "Ligue 1": "FR1"}
    for it in load("figurina")[:150]:
        c = it["card"]
        pid = int(c["id"][5:])
        comp, season = comp_of[c["competition"]], int(c["season"][:4])
        (n, g, a), = s.apx[(comp, season)][pid].values()
        assert {"presenze": n, "gol": g, "assist": a} == c["stats"], c
        assert s.sure(comp, season, pid)


# ---------------------------------------------------------------- L'Incrocio

@packs
def test_incrocio_accepts_who_played_only_without_line_ups():
    """Players of 2012/13 (no line-ups) were refused for clubs they played 30 games for: now soft answers."""
    u = load("incrocio")[0]
    soft = sum(1 for p in u["players"] if len(p) > 5)
    assert soft > 1000
    napoli = next(i for i, c in enumerate(u["criteria"]) if c["id"] == "club:6195")
    campagnaro = next((p for p in u["players"] if p[0] == "tm:p:21782"), None)
    assert campagnaro and (napoli in campagnaro[4] or napoli in (campagnaro[5] if len(campagnaro) > 5 else []))
