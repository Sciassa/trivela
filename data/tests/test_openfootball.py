"""openfootball (SPEC §0.12, v26): the knockout stage of the 2026 World Cup, checked against Transfermarkt before it
is used, and the cross-check of the league results."""

import json
from collections import Counter

import pytest

from trivela_data import openfootball as OF
from trivela_data.tm_core import TM_DB

DATA = OF.ROOT.parent / "apps" / "web" / "public" / "data" / "games"
needs_db = pytest.mark.skipif(not TM_DB.exists(), reason="Transfermarkt dataset not downloaded")


def test_static_copy_is_the_whole_tournament():
    """The versioned copy holds 104 games (72 group, 32 knockout), 48 squads and the 32 official knockout numbers;
    every knockout score adds up with its goals and every shoot-out with its kicks."""
    raw = OF.load()
    assert raw["commit"] and raw["commit_date"]
    games = raw["games"]
    assert len(games) == 104
    ko = [g for g in games if not g["round"].startswith("First Stage")]
    assert len(ko) == 32 and Counter(g["round"] for g in ko) == Counter(
        {"Round of 32": 16, "Round of 16": 8, "Quarter-final": 4, "Semi-final": 2, "Bronze final": 1, "Final": 1})
    assert len(raw["squads"]) == 48
    assert sorted(f["n"] for f in raw["finals"]) == list(range(73, 105))
    for g in games:
        assert len(g["goals"][0]) + len(g["goals"][1]) == g["hg"] + g["ag"], (g["home"], g["away"])
        assert set(g["lineups"]) == {g["home"], g["away"]}
        assert all(sum(p["on"] is None for p in ps) == 11 for ps in g["lineups"].values()), (g["home"], g["away"])
        if g["pens"]:
            assert sum(k["scored"] for k in g["shootout"]) == sum(g["pens"]), (g["home"], g["away"])
            assert g["hg"] == g["ag"]


def test_parser_reads_nested_substitutions_and_cards():
    p = OF._player("Lamine YAMAL [Y 23'] (64' NICO WILLIAMS (87' Ferran TORRES))")
    assert [x["name"] for x in p] == ["Lamine YAMAL", "NICO WILLIAMS", "Ferran TORRES"]
    assert [(k["kind"], tuple(k["min"])) for k in p[0]["cards"]] == [("Y", (23, 0))] and p[0]["on"] is None
    assert p[1]["on"] == (64, 0) and p[1]["for"] == "Lamine YAMAL"
    assert p[2]["on"] == (87, 0) and p[2]["for"] == "NICO WILLIAMS"
    assert OF.minute("90", "3") == (90, 3)


@pytest.fixture(scope="module")
def wc():
    import duckdb
    db = duckdb.connect(str(TM_DB), read_only=True)
    yield OF.WC2026(db)
    db.close()


@needs_db
def test_wc2026_agrees_with_transfermarkt(wc):
    """Before using the knockout stage, the group stage of openfootball must match Transfermarkt: every score, every
    scorer, every sending-off and every starter; minutes, yellows and substitutions almost always."""
    assert wc.ok, wc.problems
    g = wc.report["group"]
    assert g["games"] == g["score"] == 72
    assert g["goals_ok"] == g["goals"] and g["starters_ok"] == g["starters"] == 72 * 22
    assert g["red_games_bad"] == 0
    assert g["minutes_ok"] >= 0.98 * g["goals"]
    assert g["yellows_ok"] >= 0.98 * g["yellows"] and g["subs_ok"] >= 0.98 * g["subs"]
    assert sorted(x["no"] for x in wc.ko) == list(range(73, 105))
    assert len(wc.disputed) <= 2


@needs_db
def test_injected_rows_never_invent_details(wc):
    """The knockout rows carry no header, no foot, no shirt number and no position: openfootball does not say them."""
    rows = wc.rows()
    assert {int(r[0]) for r in rows["games"]} == {OF.GID_BASE + n for n in range(73, 105)}
    kinds = Counter(r[4] for r in rows["game_events"])
    assert set(kinds) == {"Goals", "Cards", "Substitutions", "Shootout"}
    for r in rows["game_events"]:
        descr = r[8]
        assert "Header" not in descr and "footed" not in descr
        assert "openfootball" in descr or r[4] == "Shootout"
    assert all(r[7] is None and r[8] is None for r in rows["game_lineups"])  # no shirt number, no position
    assert kinds["Goals"] == sum(g["hg"] + g["ag"] for g in wc.ko)


@needs_db
@pytest.mark.skipif(not (OF.OF_DIR / "football.json").exists(), reason="football.json not cloned")
def test_league_results_agree_with_openfootball():
    """The five leagues of the game: every result of football.json found in Transfermarkt is the same."""
    import duckdb
    db = duckdb.connect(str(TM_DB), read_only=True)
    r = OF.crosscheck(db)
    assert r["games"] > 20000 and r["diffs"] == [] and r["same"] == r["games"]


def _load(g):
    p = DATA / f"{g}.json"
    if not p.exists():
        pytest.skip("packs not generated")
    d = json.loads(p.read_text(encoding="utf-8"))
    return d if isinstance(d, list) else d["items"]


def test_no_assists_or_headers_with_the_2026_knockouts():
    """openfootball has no assists and no kind of goal: no ranking or set of them in a window with 2026."""
    for g in ("dischetto", "decina", "asta"):
        for it in _load(g):
            if any(k in it["generator"] for k in ("assist", "testa")) and "comp:FIWC" in it["entities"]:
                assert it["yearMax"] < 2026, (g, it["id"])


def test_formazione_and_maglia_never_use_openfootball():
    """La Formazione and La Maglia need shirt numbers and positions: never on the knockout games of openfootball."""
    for g in ("formazione", "maglia"):
        for it in _load(g):
            assert all(s["family"] != "openfootball" for s in it["sources"]), (g, it["id"])


def test_goals_are_told_in_the_order_they_were_scored():
    """Two goals at the 90th minute for Transfermarkt: Haaland's (90') comes before Neymar's (90+10'), although the
    source lists the home side's goals first."""
    scripts = [it["script"] for it in _load("tiro_secco") if "Brasile-Norvegia 1-2:" in it["script"]]
    assert scripts
    for s in scripts:
        assert s.index("Neymar") > s.rindex("Erling Haaland")
