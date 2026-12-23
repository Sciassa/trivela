"""The rules of the global history (docs/history): formats, identity, one row per real match, honest states of coverage."""

from __future__ import annotations

from datetime import date

import pytest

from trivela_data.global_history import comps, coverage, people, reconcile
from trivela_data.global_history.clubs import core, norm
from trivela_data.global_history.readers import england, league_grids


def claim(source, key, home, away, hs, a_s, day=None, **kw):
    return {"source_id": source, "key": key, "home_id": home, "away_id": away, "hs": hs, "a_s": a_s, "date": date.fromisoformat(day) if day else None,
            "ht_h": None, "ht_a": None, "pen_h": None, "pen_a": None, **kw}


# ---- competitions ------------------------------------------------------------------------------------------------------
def test_historical_competitions_keep_their_own_identity():
    pairs = [("ENG.D1", "ENG.PL"), ("EUR.EC", "EUR.UCL"), ("EUR.FC", "EUR.UC"), ("EUR.UC", "EUR.UEL"), ("WOR.IC", "WOR.CWC"), ("GER.CH", "GER.BL"), ("FRA.D1", "FRA.L1")]
    assert all(a in comps.BY_CODE and b in comps.BY_CODE and a != b for a, b in pairs)
    assert comps.BY_CODE["ENG.D1"].y1 + 1 == comps.BY_CODE["ENG.PL"].y0
    assert len({c.code for c in comps.COMPS}) == len(comps.COMPS)


@pytest.mark.parametrize("comp, y, n", [("ITA.A", 1929, 306), ("ITA.A", 1946, 380), ("ITA.A", 1947, 420), ("ENG.D1", 1888, 132), ("ENG.PL", 1992, 462), ("ENG.PL", 1995, 380),
                                        ("ESP.L", 1986, 396), ("ESP.L", 1995, 462), ("GER.BL", 1991, 380), ("FRA.D1", 1932, 181), ("FRA.L1", 2019, 279), ("NAT.WC", 1938, 18)])
def test_the_expected_matches_come_from_the_format(comp, y, n):
    assert comps.expected(comp, y)[1] == n


def test_a_cup_without_a_list_of_its_rounds_has_no_expected_number():
    assert comps.expected("ENG.FAC", 1950) == (None, None, "")


def test_season_labels():
    assert comps.label("ITA.A", 1999) == "1999/00" and comps.label("NAT.WC", 1938) == "1938" and comps.label("EUR.SC", 1994) == "1994"


# ---- one row per match -------------------------------------------------------------------------------------------------
def test_two_sources_of_one_match_are_one_match_even_without_a_date():
    ms = reconcile.groups_split([claim("a", "1", "X", "Y", 2, 1, "1950-01-01"), claim("b", "1", "X", "Y", 2, 1)])
    assert len(ms) == 1 and len(ms[0]) == 2


def test_the_two_legs_are_two_matches():
    ms = reconcile.groups_split([claim("a", "1", "X", "Y", 2, 1, "1950-01-01"), claim("b", "1", "Y", "X", 1, 2, "1950-05-01")])
    assert len(ms) == 2


def test_a_replay_is_another_match():
    cs = [claim(s, f"{d}", "X", "Y", 1, g, d) for s in ("a", "b") for d, g in (("1970-04-11", 1), ("1970-04-29", 0))]
    ms = reconcile.groups_split(cs)
    assert len(ms) == 2 and all(len(m) == 2 for m in ms)
    assert all(len({c["date"] for c, _ in m}) == 1 for m in ms)


def test_a_neutral_ground_can_be_written_in_either_order():
    ms = reconcile.groups_split([claim("a", "1", "X", "Y", 3, 1, "1961-05-31"), claim("b", "1", "Y", "X", 1, 3, "1961-05-31")])
    assert len(ms) == 1
    views = [reconcile._view(c, s) for c, s in ms[0]]
    assert {(v["home_id"], v["hs"], v["a_s"]) for v in views} == {(views[0]["home_id"], views[0]["hs"], views[0]["a_s"])}


def test_the_same_pair_far_apart_is_not_one_match():
    ms = reconcile.groups_split([claim("a", "1", "X", "Y", 2, 1, "1950-01-01"), claim("b", "1", "X", "Y", 0, 0, "1950-06-01")])
    assert len(ms) == 2


def test_independent_origins_decide_and_a_tie_stays_open():
    assert reconcile.decide([("a", "o1", 1), ("b", "o2", 1), ("c", "o3", 2)])[0::2] == (1, "majority")
    assert reconcile.decide([("a", "o1", 1), ("b", "o2", 2)])[2] == "conflict"
    # two files of the same origin are one witness
    assert reconcile.decide([("a", "o1", 1), ("b", "o1", 1)])[2] == "single"
    assert reconcile.decide([("a", "o1", 1), ("b", "o1", 1), ("c", "o2", 2)])[2] == "conflict"
    assert reconcile.decide([]) == (None, "", "none")


# ---- identity ----------------------------------------------------------------------------------------------------------
def test_club_names_are_compared_without_generic_words_only():
    assert norm("1. FC Köln") == "1 fc koln" and core("1. FC Köln") == "koln"
    assert core("Málaga CF") == "malaga" and core("CD Málaga") == "malaga"        # two clubs: `resolve` must then find two items and refuse
    assert core("FC") == ""


def squads(names, spells):
    s = people.Squads.__new__(people.Squads)
    s.names, s.of = names, {}
    for c, xs in spells.items():
        s.of[c] = {}
        for p, a, b in xs:
            for n in {norm(x) for x in names[p]}:
                s.of[c].setdefault(n, []).append((p, a, b))
    return s


def test_a_name_is_a_person_only_with_club_and_season():
    s = squads({"Q1": ["John Smith"], "Q2": ["John Smith"], "Q3": ["Wayne Rooney"]}, {"C": [("Q1", 1920, 1925), ("Q2", 1950, 1955), ("Q3", 2004, 2017)]})
    assert s.find("C", "John Smith", (1922, 1924))[0] == "Q1"
    assert s.find("C", "John Smith", (1951, 1951))[0] == "Q2"
    assert s.find("C", "John Smith", (1935, 1936))[0] is None                      # neither: nobody is invented
    assert s.find("D", "Wayne Rooney", (2004, 2005)) == (None, "no squad")


def test_two_namesakes_together_are_nobody():
    s = squads({"Q1": ["John Smith"], "Q2": ["John Smith"]}, {"C": [("Q1", 1920, 1925), ("Q2", 1923, 1930)]})
    q, why = s.find("C", "John Smith", (1924, 1924))
    assert q is None and why.startswith("ambiguous")


def test_spells_without_years_prove_nothing():
    assert squads({"Q1": ["John Smith"]}, {"C": [("Q1", None, None)]}).find("C", "John Smith", (1924, 1924))[0] is None


# ---- readers -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw, name, kind", [("Alan Shearer", "Alan Shearer", None), ("Steve Bould OG", "Steve Bould", "o"), ("Matt Spence", "Matt Spence", None),
                                             ("James Prior pen.", "James Prior", "p"), ("Spencer Prior", "Spencer Prior", None)])
def test_marks_of_the_english_scorers(raw, name, kind):
    assert england.mark(raw) == (name, kind)


GRID = """{{#invoke:sports results|main|source=x
|name_AAA=[[A.C. Alpha|Alpha]]|name_BBB=[[Beta F.C.]]
|match_AAA_BBB=[[Derby|2–1]]|match_BBB_AAA=–}}"""


def test_a_grid_gives_links_and_only_real_scores():
    names, cells = league_grids.grid(GRID)
    assert names == {"AAA": ("A.C. Alpha", "Alpha"), "BBB": ("Beta F.C.", "Beta F.C.")}
    assert cells == {("AAA", "BBB"): (2, 1), ("BBB", "AAA"): None}


# ---- coverage ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("args, state", [
    (("scorers", "ITA.A", 1950, 380, 380, 380, 0, 380), "COMPLETE"),
    (("scorers", "ITA.A", 1950, 380, 380, 379, 0, 379), "PARTIAL"),                # one match missing is not complete
    (("scorers", "ITA.A", 1950, 380, 0, 0, 0, 0), "MISSING"),
    (("scorers", "ENG.FAC", 1950, None, 300, 300, 0, 300), "UNVERIFIED"),          # we do not know how many there were
    (("scorers", "ITA.A", 1950, 380, 380, 380, 0, 0), "LICENSE_RESTRICTED"),
    (("result", "ITA.A", 1950, 380, 380, 378, 2, 378), "CONFLICTING"),
    (("cards", "ITA.A", 1950, 380, 380, 0, 0, 0), "NOT_APPLICABLE")])
def test_states_of_coverage(args, state):
    assert coverage._state(*args)[0] == state


def test_every_edition_is_in_the_plan_and_none_twice():
    eds = [(c, s) for c, s, *_ in comps.editions()]
    assert len(eds) == len(set(eds)) and {c for c, _ in eds} == set(comps.BY_CODE)
