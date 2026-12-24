"""Every club of the five countries, whatever its fame (docs/history/HISTORICAL_CLUB_CENSUS.md)."""

from __future__ import annotations

import csv
from collections import defaultdict

import pytest

from trivela_data.global_history import acquisition, census, club_coverage, clubs, comps, cup_format
from trivela_data.global_history.report import DOCS


@pytest.fixture(scope="module")
def rows():
    """The committed census: the file is written from the pages (`report`), so the tests need no network and no warehouse."""
    with (DOCS / "HISTORICAL_CLUB_PARTICIPATIONS.csv").open(encoding="utf-8") as f:
        return [{**r, "y": int(r["y"])} for r in csv.DictReader(f)]


def test_every_single_table_season_has_all_its_clubs_and_two_witnesses(rows):
    got = defaultdict(set)
    for r in rows:
        if r["comp"] in census.GRIDS:
            got[r["comp"], r["y"]].add(r["team_id"])
            assert r["status"] == "confirmed" or r["y"] >= comps.LAST, r
    for c in census.GRIDS:
        for y, n in comps.SIZE[c].items():
            if y <= comps.LAST:
                assert len(got[c, y]) == n, (c, y)


def test_the_number_of_clubs_of_each_country_is_the_one_declared(rows):
    top = defaultdict(set)
    for r in rows:
        if r["status"] != "matches_only":
            top[r["comp"][:3]].add(r["team_id"])
    assert {k: len(v) for k, v in top.items()} == {"ITA": 179, "ENG": 65, "ESP": 63, "GER": 199, "FRA": 78}


def test_a_club_of_one_season_a_century_ago_is_there(rows):
    seasons = defaultdict(set)
    for r in rows:
        seasons[r["team_id"]].add((r["comp"], r["y"]))
    assert sum(len(v) == 1 and min(v)[1] < 1926 for v in seasons.values()) > 30


def test_different_companies_are_never_one_club():
    assert clubs.spell("Q8857", 1950) == "Q124518"            # Málaga CF took the place of CD Málaga in 1992
    assert clubs.spell("Q8857", 2010) == "Q8857"
    assert clubs.spell("Q124518", 1964, "ESP.L") == "Q11979"  # a slip of one article: it is Las Palmas
    assert clubs.spell("Q124518", 1965, "ESP.L") == "Q124518"
    for item, spells in clubs.spells().items():
        for r in spells:
            assert r["club"] != item and r["y0"] <= r["y1"] and r["relation"] in ("successor", "same", "error") and r["reason"], r


def test_numbers_declared_by_an_article():
    n = cup_format.number
    assert [n("64"), n("'''64'''"), n("{{formatnum:6375}}<ref>x 12</ref>"), n("48 équipes"), n("2 <small>(Ida y vuelta)</small>")] == [64, 64, 6375, 48, 2]
    assert [n("48''+8'' (competition proper)"), n("108 (110 previstos)"), n("36 <small>(82 mit Qualifikationsrunden)</small>"), n("")] == [None] * 4


def test_the_expected_matches_of_a_cup_never_come_from_our_matches_alone():
    none = {"clubs": {}, "matches": {}}
    full = {"clubs": 8, "ties": 7, "open": 0, "matches": 9, "early": 0}
    assert cup_format.decide("ENG.FAC", full, none)[1] is None                                     # a bracket without holes proves nothing by itself
    assert cup_format.decide("ENG.FAC", full, {"clubs": {"en": 8}, "matches": {}})[1] == 9         # all the clubs entered, all the ties decided
    assert cup_format.decide("ENG.FAC", full, {"clubs": {"en": 9}, "matches": {}})[1] is None
    assert cup_format.decide("ENG.FAC", {**full, "open": 1}, {"clubs": {"en": 8}, "matches": {}})[1] is None
    assert cup_format.decide("ENG.FAC", full, {"clubs": {}, "matches": {"en": 12}})[1] == 12
    assert cup_format.decide("ENG.FAC", full, {"clubs": {}, "matches": {"en": 12, "de": 13}})[1] is None
    assert cup_format.decide("ENG.FAC", full, {"clubs": {}, "matches": {"en": 8}})[1] is None      # more matches than declared: something else is inside
    assert cup_format.decide("ENG.CS", {"clubs": 2, "ties": 1, "open": 0, "matches": 1, "early": 0}, none)[1] == 1


def test_a_cup_run_is_closed_only_when_we_see_how_the_club_left():
    ties = [("a", "b", 1, None, 1), ("c", "d", 0, -1, 1), ("a", "d", 2, None, 2), ("e", "f", 3, None, 1), ("g", "h", 0, None, 1)]
    state = lambda club: club_coverage.path(ties, club, ("a",))
    assert [state(x) for x in "abcdefgz"] == ["closed", "closed", "closed", "closed", "open", "closed", "level", "absent"]
    assert club_coverage.path([*ties, ("b", "e", -1, None, 2)], "b", ("a",)) == "groups"           # beaten twice: this was no plain knock-out
    assert club_coverage.path([*ties, ("g", "i", -1, None, 2)], "h", ("a",)) == "closed"            # level with g, who went on


def test_the_regulation_gives_the_main_tournament_of_the_european_cups():
    r = cup_format.regulation
    assert [r("EUR.UCL", y) for y in (1993, 1995, 1998, 2001, 2010, 2019, 2024)] == [None, 61, 85, 157, 125, 119, 189]
    assert [r("EUR.UEL", y) for y in (2015, 2019, 2022, 2025)] == [205, 197, 141, 189] and [r("EUR.UECL", y) for y in (2022, 2024)] == [141, 153]


def test_a_title_that_leads_to_no_season_is_not_work_to_do(monkeypatch):
    monkeypatch.setattr(acquisition, "gone", lambda: {"en": {"1950–51 FC Barcelona season": "FC Barcelona"}})
    assert acquisition.nothing_there("en", "1950–51 FC Barcelona season") and not acquisition.nothing_there("en", "1962–63 FC Barcelona season")
    assert acquisition.nothing_there("fr", "Saison 2012-2013 de l'En avant de Guingamp (féminines)")


def test_two_lines_of_a_german_table_are_two_clubs():
    row = "|Rang=1|Verein=%s|S=1"
    assert census.in_table(row % "[[SSV Ulm 1846|Ulmer FV 1894]] (M)") == ("SSV Ulm 1846", "Ulmer FV 1894")
    assert census.in_table(row % "[[Kriegsspielgemeinschaft|KSG]] [[Verein A|Aa]]/[[Verein B|Be]] (N){{FN|1") == ("", "KSG Aa/Be")
    assert census.heirs()["1. FC Köln"] == {"Kölner BC 01", "SpVgg Sülz 07"}
    one, other = (census.identity("de", "1. FC Köln", n, census.REGIONAL, 1930) for n in ("Kölner BC 01", "SpVgg Sülz 07"))
    assert one != other and one.startswith("name:GER:") and census.identity("de", "1. FC Köln", "1. FC Köln", census.REGIONAL, 1950) == "Q104770"
