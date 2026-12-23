"""The men's World Cups 1930–2002 (M02, SPEC §0.16): perimeter, identities, the meaning of every fact, the questions."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from trivela_data import gen_mondiali, generate, wc_history
from trivela_data.platform import licensing, registry
from trivela_data.platform.adapters.static import static_adapters

H = {
    "tournaments.csv": "tournament_id,tournament_name,year,host_country,winner,count_teams",
    "matches.csv": ("tournament_id,match_id,stage_name,group_name,replay,match_date,home_team_name,away_team_name,home_team_score,"
                    "away_team_score,extra_time,penalty_shootout,home_team_score_penalties,away_team_score_penalties,result"),
    "goals.csv": "tournament_id,match_id,team_name,player_id,player_team_name,minute_regulation,minute_stoppage,own_goal,penalty",
    "penalty_kicks.csv": "tournament_id,match_id,team_name,player_id,converted",
    "squads.csv": "tournament_id,team_name,player_id,shirt_number,position_code",
    "player_appearances.csv": "tournament_id,match_id,team_name,player_id,shirt_number,position_code,starter",
    "players.csv": "player_id,family_name,given_name,birth_date,female",
    "manager_appointments.csv": "tournament_id,team_name,family_name,given_name",
    "award_winners.csv": "tournament_id,award_name,shared,player_id,team_name",
    "tournament_standings.csv": "tournament_id,position,team_name",
}


def source(*, womens_name_for: str | None = None, female: bool = False) -> dict[str, str]:
    """A tiny source: every listed men's tournament with one final, and the 1991 women's World Cup, which shares the id
    scheme and must never get in."""
    rows = {k: [] for k in H}
    for tid in (*wc_history.TOURNAMENTS, "WC-1991"):
        y = tid[3:]
        women = tid == "WC-1991" or tid == womens_name_for
        rows["tournaments.csv"].append(f"{tid},{y} FIFA {'Women' if women else 'Men'}'s World Cup,{y},Italy,Italy,16")
        rows["matches.csv"].append(f"{tid},M-{y}-01,final,not applicable,0,{y}-07-01,Italy,Brazil,1,1,1,1,3,2,home team win")
        for pos, team in ((1, "Italy"), (2, "Brazil")):
            rows["tournament_standings.csv"].append(f"{tid},{pos},{team}")
        # P1 scores, P2 scores an own goal (credited to Italy), P3 only takes a kick in the shoot-out, P4 never plays
        rows["goals.csv"] += [f"{tid},M-{y}-01,Italy,P-{y}-1,Italy,10,0,0,0", f"{tid},M-{y}-01,Brazil,P-{y}-1b,Italy,20,0,1,0"]
        rows["penalty_kicks.csv"].append(f"{tid},M-{y}-01,Italy,P-{y}-3,1")
        for k, shirt in (("1", "9"), ("1b", "0"), ("3", "10"), ("4", "0")):
            rows["squads.csv"].append(f"{tid},Italy,P-{y}-{k},{shirt},FW")
            rows["players.csv"].append(f"P-{y}-{k},Rossi{k}x{y},Mario,{y}-01-0{len(k)},{'1' if female and tid == 'WC-1982' else '0'}")
        if int(y) >= 1970:
            rows["player_appearances.csv"] += [f"{tid},M-{y}-01,Italy,P-{y}-1,9,FW,1", f"{tid},M-{y}-01,Italy,P-{y}-3,10,FW,0"]
        rows["manager_appointments.csv"].append(f"{tid},Italy,Bearzot,Enzo")
    return {k: "\n".join([H[k], *v]) + "\n" for k, v in rows.items()}


# ---- perimeter -------------------------------------------------------------------------------------------------------
def test_only_the_listed_mens_tournaments_get_in():
    d = wc_history.build(None, source(), known={})
    assert [t["id"] for t in d["tournaments"]] == sorted(wc_history.TOURNAMENTS)
    text = json.dumps(d)
    assert "WC-1991" not in text and "M-1991" not in text and "P-1991" not in text and "Women" not in text


def test_the_list_is_explicit_ids_never_a_range_of_years():
    years = {int(t[3:]) for t in wc_history.TOURNAMENTS}
    assert len(wc_history.TOURNAMENTS) == 17 and max(years) == 2002
    assert not years & {1991, 1995, 1999, 2003}, "the women's World Cups share the id scheme of the source"


def test_a_listed_tournament_the_source_calls_womens_stops_the_build():
    with pytest.raises(wc_history.OutOfPerimeter):
        wc_history.build(None, source(womens_name_for="WC-1982"), known={})


def test_a_female_player_in_a_listed_tournament_stops_the_build():
    with pytest.raises(wc_history.OutOfPerimeter):
        wc_history.build(None, source(female=True), known={})


# ---- what each fact means --------------------------------------------------------------------------------------------
def test_squad_appearance_goal_own_goal_and_shootout_are_kept_apart():
    d = wc_history.build(None, source(), known={})
    g = gen_mondiali.Mondiali(None, d)
    pid = {p["fid"]: k for k, p in d["people"].items()}
    scorer, own, kicker, bench = (pid[f"P-1982-{k}"] for k in ("1", "1b", "3", "4"))
    assert g.scored[("WC-1982", "Italy", scorer)] == 1
    assert not any(k[2] == own for k in g.scored), "an own goal is never a goal of its scorer"
    assert not any(k[2] == kicker for k in g.scored), "a kick of the shoot-out is never a goal"
    assert [k["p"] for k in d["shootout"] if k["m"] == "M-1982-01"] == [kicker]
    assert g.played[("WC-1982", "Italy", scorer)] == 1 and g.played[("WC-1982", "Italy", kicker)] == 1
    assert ("WC-1982", "Italy", bench) not in g.played, "in the squad is not on the pitch"
    assert bench in {e["p"] for e in d["squads"]["WC-1982"]["Italy"]}
    starters = [p["p"] for p in d["appearances"]["M-1982-01"]["Italy"] if p["start"]]
    assert starters == [scorer], "who came on is not a starter"


def test_no_appearance_before_1970_and_no_shirt_number_that_is_not_one():
    d = wc_history.build(None, source(), known={})
    assert not any(m.startswith(("M-1930", "M-1966")) for m in d["appearances"])
    nums = [e["num"] for t in d["squads"].values() for sq in t.values() for e in sq]
    assert 0 not in nums and None in nums and 9 in nums, "the source's 0 is «no number», never a number"


def test_people_keep_the_sources_identity_and_ambiguous_ones_are_marked():
    texts = source()
    # two different players with one name, and one without a date of birth
    texts["players.csv"] = texts["players.csv"].replace("P-1982-4,Rossi4x1982,Mario,1982-01-01,0", "P-1982-4,Rossi1x1982,Mario,1960-05-05,0")
    texts["players.csv"] = texts["players.csv"].replace("P-1986-4,Rossi4x1986,Mario,1986-01-01,0", "P-1986-4,Rossi4x1986,Mario,not available,0")
    d = wc_history.build(None, texts, known={})
    by = {p["fid"]: (k, p) for k, p in d["people"].items()}
    assert len(by) == len(d["people"]), "one public id per player of the source: nobody merged, nobody split"
    assert by["P-1982-1"][0] != by["P-1982-4"][0] and "homonym" in by["P-1982-1"][1]["amb"] and "homonym" in by["P-1982-4"][1]["amb"]
    assert "no_dob" in by["P-1986-4"][1]["amb"]
    g = gen_mondiali.Mondiali(None, d)
    assert not g.sure([by["P-1982-1"][0]]) and g.sure([by["P-1990-1"][0]])


def test_a_player_is_tied_to_transfermarkt_only_by_name_and_date_of_birth_with_one_candidate():
    tm = {7: {"name": "Mario Rossi1x2002", "dob": "2002-01-01"}, 8: {"name": "Mario Rossi1x1998", "dob": "1998-01-01"},
          9: {"name": "Mario Rossi1x1998", "dob": "1998-01-01"}, 10: {"name": "Mario Rossi3x1994", "dob": "1994-12-31"}}
    d = wc_history.build(tm, source(), known={})
    by = {p["fid"]: k for k, p in d["people"].items()}
    assert by["P-2002-1"] == "tm:p:7"
    assert by["P-1998-1"].startswith("x:p:"), "two Transfermarkt candidates: nobody is chosen"
    assert by["P-1994-3"].startswith("x:p:"), "the same name with another date of birth is another person"


# ---- the committed file ----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def data():
    return wc_history.load()


def test_the_committed_file_has_the_counts_of_the_source(data):
    c = wc_history.counts(data)
    assert (c["tournaments"], c["matches"], c["goals"], c["squad_entries"], c["appearances"], c["elevens"]) == (17, 644, 1916, 7198, 11515, 888)
    assert data["about"]["tournaments"] == list(wc_history.TOURNAMENTS) and data["about"]["commit"] == wc_history.COMMIT
    assert "CC BY-SA 4.0" in data["licence"] and "Fjelstul" in data["licence"]
    assert all("Men's" in t["name"] for t in data["tournaments"])


def test_no_match_and_no_player_twice(data):
    assert len({m["id"] for m in data["matches"]}) == 644
    assert len({(m["date"], m["home"], m["away"]) for m in data["matches"]}) == 644
    assert len({p["fid"] for p in data["people"].values()}) == len(data["people"])
    for sides in data["appearances"].values():
        for lu in sides.values():
            assert len({p["p"] for p in lu}) == len(lu)
            assert sum(p["start"] for p in lu) == 11


def test_goals_agree_with_the_scores_where_there_is_no_shootout(data):
    by = Counter()
    for g in data["goals"]:
        by[(g["m"], g["team"])] += 1
    for m in data["matches"]:
        assert by[(m["id"], m["home"])] == m["hs"] and by[(m["id"], m["away"])] == m["as"], m["id"]


def test_the_file_is_registered_with_its_licence():
    assert "wc_history.json" in licensing.REPO_STATIC and licensing.REPO_STATIC["wc_history.json"]["licence"] == "CC BY-SA 4.0"
    src = registry.SOURCES["fjelstul_worldcup"]
    assert "data/static/wc_history.json" in src.datasets and src.redistribution == "attribution" and "CC0" not in src.licence
    fj = next(a for a in static_adapters() if a.source_id == "fjelstul_worldcup")
    assert set(fj.files) == {"intl_lineups.json", "wc_history.json"}, "one source, one adapter: no second pipeline"
    assert "fjelstul_worldcup" in licensing.PUBLIC_SILVER


# ---- the questions ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def out(data):
    g = gen_mondiali.Mondiali(None, data)
    return g, g.run()


def test_the_same_input_gives_the_same_questions(data, out):
    again = gen_mondiali.Mondiali(None, data).run()
    assert json.dumps(again, sort_keys=True) == json.dumps(out[1], sort_keys=True)


def test_every_question_is_a_world_cup_before_2006_with_a_wc_generator(out):
    for game, items in out[1].items():
        assert game in generate.HIST_CAPS
        for it in items:
            assert it["generator"].startswith("wc_") and generate.is_history(it) and "comp:FIWC" in it["entities"] and 1930 <= it["yearMin"] <= it["yearMax"] <= 2002
            assert it["sources"] and it["sources"][0]["family"] == "fjelstul"


def test_no_ambiguous_person_is_ever_an_answer(data, out):
    amb = {k for k, p in data["people"].items() if p.get("amb")}
    unsure = {k for k, p in data["people"].items() if set(p.get("amb", ())) - {"homonym"}}
    assert amb and unsure
    for game, items in out[1].items():
        for it in items:
            ids = {m["id"] for m in it.get("members", [])} | {r["id"] for r in it.get("ranking", [])} | {c["id"] for c in it.get("chain", [])}
            assert not ids & amb, (game, it["id"])
            # in a line-up the place names the player: a namesake with his own id and date of birth may be there, a
            # person without a date of birth or with a shared id never
            lineup = {p["id"] for t in it.get("teams", []) for p in t["players"]}
            assert not lineup & unsure, (game, it["id"])
            if game == "tiro_secco":
                assert not {e for e in it["entities"] if e.startswith(("x:p:", "tm:p:"))} & amb, it["id"]


def test_one_fact_is_one_question(out):
    """Review of M02: the Golden Boot is the top scorer (one question), two titles never share one answer set, two
    spans of years never give one ranking twice."""
    _, packs = out
    assert not [it for it in packs["tiro_secco"] if "Scarpa d'oro" in it["question"]]
    for game, field in (("asta", "members"), ("decina", "members"), ("dischetto", "ranking")):
        keys = [tuple(sorted((m["id"], m.get("value")) for m in it[field])) for it in packs[game]]
        assert len(keys) == len(set(keys)), game
    stems = Counter((it["question"], it["options"][it["correct"]]) for it in packs["tiro_secco"])
    assert max(stems.values()) == 1


def test_the_lineups_of_the_group_rounds_are_games_between_great_teams_that_decided_the_semi_finals(data, out):
    g, packs = out
    groups = [it for it in packs["formazione"] if not it["competition"].endswith(("ottavi di finale", "quarti di finale", "semifinale", "finale",
                                                                                   "finale per il terzo posto"))]
    assert groups, "Italia-Brasile 1982 and the other deciding group games"
    for it in groups:
        m = next(m for m in data["matches"] if g.score(m) == it["title"] and g.ctx(m) == it["competition"])
        assert m["stage"] in gen_mondiali.DECIDING_GROUPS and {m["home"], m["away"]} <= gen_mondiali.BIG, it["title"]
    assert any(it["title"] == "Italia-Brasile 3-2" for it in groups)


def test_a_lineup_is_eleven_starters_of_one_match_and_states_no_system_of_play(data, out):
    g, packs = out
    assert packs["formazione"]
    for it in packs["formazione"]:
        m = next(m for m in data["matches"] if g.score(m) == it["title"] and g.ctx(m) == it["competition"])
        assert int(m["date"][:4]) >= 1970
        for team in it["teams"]:
            assert len(team["players"]) == 11 and len({p["id"] for p in team["players"]}) == 11
            assert team["formation"] == "", "the source gives a generic role, not a system of play"
        starters = {p["p"] for lu in data["appearances"][m["id"]].values() for p in lu if p["start"]}
        assert {p["id"] for t in it["teams"] for p in t["players"]} <= starters


def test_the_starters_of_a_final_never_list_a_substitute(data, out):
    g, packs = out
    finals = [it for it in packs["asta"] if it["generator"] == "wc_set_titolari"]
    assert finals
    subs = {(mid, p["p"]) for mid, sides in data["appearances"].items() for lu in sides.values() for p in lu if not p["start"]}
    for it in finals:
        mid = next(m["id"] for m in data["matches"] if g.score(m) in it["description"] and g.ctx(m) in it["description"])
        assert len(it["members"]) == 11 and not any((mid, m["id"]) in subs for m in it["members"])


def test_the_squad_of_the_champions_is_the_squad_not_who_played(data, out):
    it = next(x for x in out[1]["asta"] if x["generator"] == "wc_set_rosa_campioni" and x["yearMin"] == 1982)
    squad = {e["p"] for e in data["squads"]["WC-1982"]["Italy"]}
    assert {m["id"] for m in it["members"]} == squad and "anche chi non è mai sceso in campo" in it["description"]
    played = {p["p"] for mid, sides in data["appearances"].items() if mid.startswith("M-1982") for p in sides.get("Italy", [])}
    assert squad - played, "Italy 1982 had players who never came on: they are champions in the squad, not on the pitch"


def test_shirt_numbers_are_the_documented_ones_of_that_edition(data, out):
    assert out[1]["maglia"]
    for it in out[1]["maglia"]:
        y = it["yearMin"]
        assert y >= 1954 and it["answer"]["value"] > 0
        nums = {e["num"] for sq in data["squads"][f"WC-{y}"].values() for e in sq if e["p"] in it["entities"]}
        assert it["answer"]["value"] in nums


def test_goal_rankings_exclude_own_goals_and_shootouts(data, out):
    it = next(x for x in out[1]["dischetto"] if x["generator"] == "wc_dis_marcatori" and (x["yearMin"], x["yearMax"]) == (1930, 2002))
    real = Counter(g["p"] for g in data["goals"] if not g["own"])
    for r in it["ranking"]:
        assert r["value"] == real[r["id"]]
    assert "autogol e rigori della serie finale esclusi" in it["definition"]
    final_1994 = next(m for m in data["matches"] if m["t"] == "WC-1994" and m["stage"] == "final")
    assert final_1994["pens"] and not any(g["m"] == final_1994["id"] for g in data["goals"])
    assert not any(x["generator"] == "wc_finale_gol" and x["yearMin"] == 1994 for x in out[1]["tiro_secco"])


def test_the_history_has_its_own_allowance_and_takes_no_approved_place():
    packs = {g: json.loads((generate.PACKS_OUT / "games" / f"{g}.json").read_text(encoding="utf-8")) for g in generate.HIST_CAPS}
    for g, items in packs.items():
        clubs = [it for it in items if generate.is_club_history(it)]            # M03: an allowance of their own
        hist = [it for it in items if it["generator"].startswith("wc_")]
        euros = [it for it in items if it["generator"].startswith("eu_")]       # M04: likewise
        assert 0 < len(hist) <= generate.HIST_CAPS[g], g
        assert len(clubs) <= generate.CLUB_HIST_CAPS.get(g, 0), g
        assert len(euros) <= generate.EURO_CAPS.get(g, 0), g
        assert len(items) - len(hist) - len(clubs) - len(euros) <= generate.CAPS[g] + sum(v for k, v in generate.CAPS.items() if k.startswith(f"{g}_")), g


def test_a_newcomer_of_the_old_world_cups_never_takes_a_name_away():
    """M02 review: the judge reads one global index. A person that only the World Cups 1930–2002 bring is in the index
    only when none of his keys (full name, surname, aliases) is a key of another entity: «Maldini», «Coutinho», «Pelé»
    typed alone name the same person as before (the others are judged on their full name)."""
    ents = json.loads((generate.PACKS_OUT / "entities.json").read_text(encoding="utf-8"))
    used, old = {}, {}
    for f in sorted((generate.PACKS_OUT / "games").glob("*.json")):
        # M03, M04: the families that came later give way to these too (test_club_history.py)
        items = [it for it in json.loads(f.read_text(encoding="utf-8")) if generate.later(it) <= 1]
        generate.collect_ids(items, used)
        generate.collect_ids([it for it in items if not generate.is_history(it)], old)
    newcomers = {i for i in used if i not in old}
    assert newcomers
    taken = Counter(k for e in ents if e["id"] not in newcomers for k in set(generate.index_keys(e)))
    inside = [e for e in ents if e["id"] in newcomers]
    assert inside, "the newcomers without a namesake are in the index"
    for e in inside:
        assert not generate.index_keys(e) & set(taken), e["name"]
    names = {e["name"] for e in ents}
    assert "Daniel Maldini" in names and "Philippe Coutinho" in names
    assert generate.index_norm("Hoeneß Ø'Neill-Çelik") == "hoeness oneill celik"
