"""The rules of the global history (docs/history): formats, identity, one row per real match, honest states of coverage."""

from __future__ import annotations

from datetime import date

import pytest

from trivela_data.global_history import build, clubs, comps, coverage, openligadb, people, reconcile, stats, store
from trivela_data.global_history.clubs import core, norm
from trivela_data.global_history.readers import (
    asroma,
    club_articles,
    club_world_cup,
    cup_articles,
    england,
    finals,
    french_lineups,
    german_articles,
    german_leagues,
    italy_before,
    itwiki_seasons,
    league_grids,
    openfootball,
    romance_cups,
    spanish,
)


def claim(source, key, home, away, hs, a_s, day=None, **kw):
    return {"source_id": source, "key": key, "home_id": home, "away_id": away, "hs": hs, "a_s": a_s, "date": date.fromisoformat(day) if day else None,
            "ht_h": None, "ht_a": None, "pen_h": None, "pen_a": None, **kw}


# ---- competitions ------------------------------------------------------------------------------------------------------
def test_historical_competitions_keep_their_own_identity():
    pairs = [("ENG.D1", "ENG.PL"), ("EUR.EC", "EUR.UCL"), ("EUR.FC", "EUR.UC"), ("EUR.UC", "EUR.UEL"), ("WOR.IC", "WOR.CWC"), ("GER.CH", "GER.BL"), ("FRA.D1", "FRA.L1")]
    assert all(a in comps.BY_CODE and b in comps.BY_CODE and a != b for a, b in pairs)
    assert comps.BY_CODE["ENG.D1"].y1 + 1 == comps.BY_CODE["ENG.PL"].y0
    assert len({c.code for c in comps.COMPS}) == len(comps.COMPS)


@pytest.mark.parametrize("comp, y, n", [("ITA.CH", 1897, 3), ("ITA.CH", 1927, 276), ("ITA.A", 1929, 306), ("ITA.A", 1946, 380), ("ITA.A", 1947, 420), ("ENG.D1", 1888, 132), ("ENG.PL", 1992, 462), ("ENG.PL", 1995, 380),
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


# ---- articles of cups and clubs ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("title, out", [("1956 European Cup final", ("EUR.EC", 1955)), ("1971–72 UEFA Cup", ("EUR.UC", 1971)), ("2014–15 UEFA Champions League knockout phase", ("EUR.UCL", 2014)),
                                        ("2021–22 UEFA Europa Conference League", ("EUR.UECL", 2021)), ("2009–10 UEFA Women's Champions League", None), ("2016 UEFA European Under-21 Championship", None)])
def test_an_article_is_one_edition_of_a_mens_competition(title, out):
    assert cup_articles.edition(title) == out


@pytest.mark.parametrize("field, out", [
    ("[[Lionel Messi|Messi]] {{goal|15||70|pen.}}", [("Lionel Messi", 15, ""), ("Lionel Messi", 70, "p")]),
    ("[[Pepe (footballer, born 1983)|Pepe]] {{goal|30|o.g.}}<br />[[Raúl (footballer)|Raúl]] {{goal|45+2}}", [("Pepe (footballer, born 1983)", 30, "o"), ("Raúl (footballer)", 45, "")]),
    ("Grumellon {{but|37}}, Novotarski {{but|87|sp}}", [("Grumellon", 37, ""), ("Novotarski", 87, "p")]),
    ("Di Stéfano 27', 73' (pen.)", [("Di Stéfano", 27, ""), ("Di Stéfano", 73, "p")]),
])
def test_scorers_with_minutes_penalties_and_own_goals(field, out):
    got, clean = cup_articles.scorers(field)
    assert clean and [(g["link"] or g["name"], g["minute"], g["kind"]) for g in got] == out


@pytest.mark.parametrize("lang, title, out", [("en", "2008–09 FC Barcelona season", ("FC Barcelona", 2008)), ("it", "Futbol Club Barcelona 1995-1996", ("Futbol Club Barcelona", 1995)),
                                              ("fr", "Saison 1974-1975 de l'AS Saint-Étienne", ("AS Saint-Étienne", 1974)), ("en", "2015–16 Arsenal W.F.C. Women season", None), ("en", "FC Barcelona", None)])
def test_the_club_and_the_season_of_an_article(lang, title, out):
    assert club_articles.subject(lang, title) == out


@pytest.mark.parametrize("heads, round_, code", [
    (["Competitions", "La Liga", "Matches"], None, "league"), (["Competitions", "UEFA Champions League", "Group stage"], "1", "EUR.UCL"), (["Competitions", "Copa del Rey"], "Round of 16", "ESP.CUP"),
    (["Pre-season and friendlies"], "Friendly", None), (["Matches", "FA Cup"], "3", "ENG.FAC"), (["Coupe de la Ligue"], None, "FRA.LC"), (["Bundesliga", "Girone di andata"], "", "league"),
    (["Coppa di Germania"], "", "GER.CUP"), (["Results"], "", "?"), (["Équipe réserve", "Division 2"], "", None)])
def test_the_competition_comes_from_the_nearest_heading(heads, round_, code):
    assert club_articles.classify(heads, round_) == code


def test_a_box_is_read_once_however_its_name_is_written():
    box = "{{%s\n|date=1 May 2001\n|team1=[[A]]\n|score=0–0\n|team2=[[B]]\n}}\n"
    text = "".join(box % n for n in ("football box", "Football box", "footballbox", "Footballbox collapsible", "football box collapsible"))
    assert len(cup_articles.parse(text)[0]) == 5


def test_one_name_is_two_competitions_in_time():
    assert club_articles.dated("EUR.UCL", 1991) == "EUR.EC" and club_articles.dated("EUR.UCL", 1992) == "EUR.UCL"
    assert club_articles.dated("EUR.UEL", 2008) == "EUR.UC" and club_articles.dated("EUR.UEL", 2009) == "EUR.UEL"


def test_a_name_without_a_link_is_the_article_the_page_uses_for_it():
    text = "== La Liga ==\n{{football box collapsible\n|round=1\n|date=1 September 2001\n|team1=[[Real Madrid CF|Real Madrid]]\n|score=2–0\n|team2=[[Valencia CF|Valencia]]\n|goals1=[[Raúl (footballer)|Raúl]] {{goal|10}}<br>Raúl {{goal|80}}\n}}"
    (m,) = club_articles.read(("en", "x", 2001, text))
    assert m["ok"] and [g["link"] for g in m["goals"][0]] == ["Raúl (footballer)"] * 2 and m["comp"] == "league"


def test_a_french_sheet():
    text = "=== Championnat ===\n{{Feuille de match\n|titre=Journée 1\n|date= Dimanche [[22 août]] 1954\n| équipe 1 = [[AS Saint-Étienne]]\n|score = 4 - 2\n| équipe 2 = [[Nîmes Olympique]]\n" \
           "| buts 1 = Grattarola {{but|27}}, Collados {{but|49}} {{but|57}}, Nyers {{but|78}}\n| buts 2 = Rahis {{but|5}}, Boulle {{but|89}}\n|affluence = 7 690\n|arbitre = Mr. Le Men\n}}"
    (m,) = club_articles.read(("fr", "x", 1954, text))
    assert m["ok"] and m["date"] == date(1954, 8, 22) and m["score"] == (4, 2) and m["attendance"] == 7690 and m["referee"] == "Le Men"


def test_season_tables_never_turn_a_blank_into_zero():
    assert itwiki_seasons.number("") is None and itwiki_seasons.number("-") in (None, 0) and itwiki_seasons.number("12") == 12
    assert itwiki_seasons.number("30+2") in (32, None)


def test_the_old_openfootball_line_is_turned_round():
    assert "2-1" in openfootball.modern("  Arsenal FC  2-1 (1-0)  Chelsea FC")


def test_the_first_division_is_not_the_table_of_the_second():
    text = "==First Division==\n{{main|x}}\nA\n==Second Division==\nB"
    assert "B" not in league_grids.first_division(text)


# ---- one register, one row ---------------------------------------------------------------------------------------------
@pytest.fixture
def con():
    import duckdb
    c = duckdb.connect()
    c.execute((store.HERE / "schema.sql").read_text(encoding="utf-8"))
    return c


def test_a_person_met_under_an_item_keeps_the_same_id(con):
    reg = store.Register(con)
    a = reg.person(name="Francesco Totti", tm="5958", qid="Q20110")
    assert reg.person(name="Totti", qid="Q20110", key=("enwiki", "Francesco Totti")) == a == reg.person(name="Totti", key=("enwiki", "Francesco Totti"))
    assert reg.person(name="Totti", key=("enwiki", "altro")) != a


def test_an_item_that_is_not_a_man_identifies_nobody(con):
    reg = store.Register(con)
    reg.not_men = {"Q1"}
    assert reg.person(name="X", qid="Q1", key=("enwiki", "a")) != reg.person(name="X", qid="Q1", key=("enwiki", "b"))


def test_the_same_club_under_two_items_is_one():
    assert all(clubs.same().get(keep, (keep,))[0] == keep for keep, _tm in clubs.same().values())


def fill(con, *rows):
    """rows: (source, key, home, away, hs, a_s, day, goals told, [(side, person, kind)])"""
    store.bulk(con, "source", [{"source_id": s, "origin": s.removesuffix("_2"), "verdict": "publishable"} for s in sorted({r[0] for r in rows})])
    for s, k, h, a, hs, a_s, d, told, goals in rows:
        store.bulk(con, "claim.match", [{"source_id": s, "key": k, "comp": "ITA.A", "season": "1970/71", "date": d, "home_id": h, "away_id": a, "hs": hs, "a_s": a_s, "status": "played", "goals_told": told, "lineup_told": "none"}])
        store.bulk(con, "claim.goal", [{"source_id": s, "key": k, "n": n, "side": side, "person_id": p, "name": p, "kind": kind} for n, (side, p, kind) in enumerate(goals, 1)])


def test_a_goal_told_by_two_sources_counts_once_and_an_own_goal_never(con):
    fill(con, ("transfermarkt", "1", "h", "a", 2, 1, "1970-10-01", "complete", [(0, "rossi", ""), (0, "bianchi", "o"), (1, "verdi", "p")]),
         ("elvidge_england", "9", "h", "a", 2, 1, "1970-10-01", "complete", [(0, "rossi", ""), (0, "bianchi", "o"), (1, "verdi", "p")]))
    out = reconcile.run(con)
    stats.install(con)
    assert out["matches"] == 1 and out["disputed scorers"] == 0
    assert stats.total(con, "rossi")["goals"] == 1 and stats.total(con, "bianchi")["goals"] == 0 and stats.total(con, "verdi")["sure"] == 1


def test_two_full_lists_that_differ_leave_the_match_disputed(con):
    fill(con, ("wikipedia_it_clubs", "1", "h", "a", 1, 0, "1970-10-01", "complete", [(0, "volk", "")]), ("wikipedia_it_clubs_2", "1", "h", "a", 1, 0, "1970-10-01", "complete", [(0, "fasanelli", "")]))
    assert reconcile.run(con)["disputed scorers"] == 1
    stats.install(con)
    t = stats.total(con, "volk")
    assert (t["goals"], t["sure"]) == (1, 0)


def test_a_missing_scorer_is_a_gap_not_a_zero(con):
    fill(con, ("wikipedia_it_clubs", "1", "h", "a", 2, 0, "1970-10-01", "incomplete", [(0, "riva", "")]))
    reconcile.run(con)
    stats.install(con)
    t = stats.total(con, "riva")
    assert (t["goals"], t["open_matches"], t["nameless"]) == (1, 1, 1)


def test_a_club_known_by_name_is_the_club_that_plays_the_same_matches(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": i, "anchor": a} for i, a in (("roma", "transfermarkt"), ("as roma", "name"), ("lazio", "transfermarkt"))])
    fill(con, ("transfermarkt", "1", "roma", "lazio", 1, 0, "1970-10-01", "none", []), ("openfootball", "1", "as roma", "lazio", 1, 0, "1970-10-01", "none", []))
    assert reconcile.by_opponent(con) == 1 and reconcile.run(con)["matches"] == 1


def test_in_a_round_robin_a_wrong_date_is_not_another_match(con):
    fill(con, ("transfermarkt", "1", "h", "a", 2, 0, "1970-10-01", "none", []), ("wikipedia_en_clubs", "1", "h", "a", 2, 0, "1971-04-01", "none", []))
    assert reconcile.run(con)["matches"] == 1


def test_a_date_outside_the_season_is_no_date():
    assert comps.in_season(date(1946, 3, 10), 1945) and not comps.in_season(date(1942, 3, 10), 1945) and comps.in_season(None, 1945) and comps.in_season(date(2020, 8, 2), 2019)


def persons(con, *rows):
    store.bulk(con, "person", [{"person_id": i, "name": n, "qid": q, "anchor": "wikidata" if q else "x", "basis": "x"} for i, n, q in rows])


def test_a_name_becomes_the_person_who_scored_that_goal(con):
    goal = [(0, "x", ""), (0, "y", "")]
    fill(con, ("elvidge_england", "1", "h", "a", 2, 0, "1970-10-01", "complete", goal), ("wikipedia_en_clubs", "1", "h", "a", 2, 0, "1970-10-01", "complete", [(0, "Q1", ""), (0, "Q2", "")]))
    persons(con, ("x", "Wayne Rooney", None), ("y", "John Smith", None), ("Q1", "Wayne Rooney", "Q1"), ("Q2", "Alan Smith (footballer, born 1980)", "Q2"))
    con.execute("update claim.goal set name = null")
    assert reconcile.run(con)["people joined by their goals"] == 1
    assert {r[0] for r in con.execute("select person_id from claim.goal where source_id = 'elvidge_england'").fetchall()} == {"Q1", "y"}


def test_a_surname_alone_needs_two_goals_at_the_same_minute():
    same = reconcile._same_name
    assert same({"wayne rooney"}, {"rooney", "wayne rooney"}) == "full" and same({"rooney"}, {"wayne rooney"}) == "surname" and same({"w rooney"}, {"wayne rooney"}) == "initial"
    assert same({"john smith"}, {"alan smith"}) is None and same({"smith"}, {"smithson"}) is None


def test_the_return_leg_is_written_from_the_side_of_the_first_club():
    row = "{{TwoLegResult|[[A.S. Roma|Roma]]|ITA|4–1|[[Union SG]]|BEL|0–0|4–1}}\n{{TwoLegResult|[[A]]||3–3|[[B]]||2–1|1–2}}\n{{TwoLegResult|[[C]]||9–9|[[D]]||2–1|1–2}}"
    got = [(m["home"], m["away"], m["score"], m["leg"]) for m in cup_articles.parse(row)[1]]
    assert got == [("A.S. Roma", "Union SG", (0, 0), 1), ("Union SG", "A.S. Roma", (1, 4), 2), ("A", "B", (2, 1), 1), ("B", "A", (2, 1), 2)]


def test_a_source_that_tells_a_match_twice_has_one_match(con):
    fill(con, ("wikipedia_en_cups", "1", "h", "a", 2, 2, "1970-10-01", "none", []), ("wikipedia_en_cups", "2", "h", "a", 2, 2, "1970-10-01", "complete", [(0, "x", ""), (0, "x", ""), (1, "y", ""), (1, "y", "")]))
    con.execute("update claim.match set comp = 'EUR.FC'")
    assert reconcile.run(con)["matches"] == 1
    assert con.execute("select goal_state from match").fetchall() == [("complete",)]


def test_a_scorer_of_the_qualifiers_is_the_only_namesake_of_that_national_team(con):
    fill(con, ("wikipedia_en_euro", "1", "ita", "x", 1, 0, "1970-10-01", "complete", [(0, "Q1", "")]), ("international_results_q", "2", "ita", "y", 1, 1, "1970-11-01", "complete", [(0, "t", ""), (1, "u", "")]))
    store.bulk(con, "team", [{"team_id": i, "kind": "national", "name": i, "anchor": "national"} for i in ("ita", "x", "y")])
    persons(con, ("Q1", "Francesco Totti", "Q1"), ("t", "Francesco Totti", None), ("u", "Francesco Totti", None))
    assert reconcile.run(con)["by their national team"] == 1
    assert con.execute("select person_id from claim.goal where source_id = 'international_results_q' order by side").fetchall() == [("Q1",), ("u",)]


def test_only_the_contested_goal_is_uncertain_and_the_other_version_is_counted_apart(con):
    fill(con, ("wikipedia_it_clubs", "1", "h", "a", 2, 0, "1970-10-01", "complete", [(0, "nordahl", ""), (0, "liedholm", "")]), ("wikipedia_it_clubs_2", "1", "h", "a", 2, 0, "1970-10-01", "complete", [(0, "nordahl", ""), (0, "schiaffino", "")]))
    reconcile.run(con)
    stats.install(con)
    assert [(stats.total(con, p)["goals"], stats.total(con, p)["sure"], stats.total(con, p)["elsewhere"]) for p in ("nordahl", "liedholm", "schiaffino")] == [(1, 1, 0), (1, 0, 0), (0, 0, 1)]


def test_a_misspelt_name_is_no_disagreement():
    assert reconcile._alike({"nordhal"}, {"nordahl"}) and not reconcile._alike({"volk"}, {"fasanelli"}) and not reconcile._alike({"rossi"}, {"bossi"})


def test_the_same_two_clubs_on_the_same_day_are_one_match_and_the_article_of_the_edition_names_it(con):
    fill(con, ("wikipedia_en_cups", "1", "h", "a", 1, 6, "1997-01-15", "none", []), ("wikipedia_it_clubs", "1", "h", "a", 1, 6, "1997-01-15", "none", []), ("transfermarkt", "9", "h", "a", 0, 0, "1997-01-15", "none", []))
    con.execute("update claim.match set comp = 'EUR.SC', season = case source_id when 'wikipedia_en_cups' then '1996' else '1997' end")
    out = reconcile.run(con)
    assert (out["in another edition"], out["matches"]) == (1, 2)          # another score is not silently moved
    assert con.execute("select season from claim.match where source_id = 'wikipedia_it_clubs'").fetchall() == [("1996",)]


def test_a_line_without_a_day_is_the_dated_match_told_again_but_another_day_is_a_replay(con):
    fill(con, ("elvidge_england", "1", "h", "a", 1, 1, "1997-01-25", "none", []), ("elvidge_england", "2", "h", "a", 1, 1, None, "none", []), ("elvidge_england", "3", "h", "a", 1, 1, "1997-02-04", "none", []))
    con.execute("update claim.match set comp = 'ENG.FAC', season = '1996/97'")
    assert reconcile.run(con)["matches"] == 2


def test_the_scorers_of_the_united_archive_are_read_as_written():
    from trivela_data.global_history.readers.united import goals

    assert goals("Rasmus Hojlund 49', Casemiro 88', 90'+5") == [("Rasmus Hojlund", 49, None, ""), ("Casemiro", 88, None, ""), ("Casemiro", 90, 5, "")]
    assert goals("*Christian Eriksen 1', Phil Jones 28' (o.g.)") == [("Christian Eriksen", 1, None, ""), ("Phil Jones", 28, None, "o")]
    assert goals("Eddie Shimwell 70' (pen) William McIntosh 74', Harry Johnson ??'") == [("Eddie Shimwell", 70, None, "p"), ("William McIntosh", 74, None, ""), ("Harry Johnson", None, None, "")]
    assert goals("Jack Rowley (4), Jack Smith (2), John O'Shea 61'") == [("Jack Rowley", None, None, "")] * 4 + [("Jack Smith", None, None, "")] * 2 + [("John O'Shea", 61, None, "")]
    assert goals("") == [] and goals("56', Smith 60'") is None


def test_a_line_up_of_one_side_counts_for_its_players_and_never_as_the_line_ups_of_the_match(con):
    fill(con, ("mufc_dataset", "1", "h", "a", 0, 0, "1970-10-01", "complete", []))
    con.execute("update claim.match set lineup_told = 'partial'")
    con.execute("insert into claim.lineup(source_id, key, side, person_id, name, role, used) select 'mufc_dataset', '1', 0, 'p' || i, 'x', 'start', true from range(11) t(i)")
    reconcile.run(con)
    stats.install(con)
    assert con.execute("select count(*) from v_app").fetchone() == (11,)
    con.execute("delete from claim.lineup where person_id = 'p3'")
    assert con.execute("select count(*) from v_app").fetchone() == (0,)


def test_the_elevens_of_an_early_world_cup_are_read_and_named_only_inside_the_squad():
    from trivela_data.global_history.readers.early_world_cups import in_squad, parse

    text = """Sat Jun 4 17:00 UTC+2 @ Parc des Princes, Paris
  Switzerland v USA  1-1 a.e.t.
     (Andre ABEGGLEN 43'; Josef GAUCHEL 29')

Switzerland: Willy HUBER - August LEHMANN, Severino MINELLI [c] - Ernst LOERTSCHER,
      Hermann SPRINGER [R 96']
USA: Rudolf RAFTL -
      Paul JANES

Refs: Jean LANGENUS (BEL), Paul MARENCO (FRA)
"""
    (m,) = parse(text, 1938)
    assert (m["score"], m["referee"], m["venue"], str(m["date"])) == ((1, 1), "Jean Langenus", "Parc des Princes, Paris", "1938-06-04")
    assert m["line"] == {"Switzerland": [("Willy HUBER", False), ("August LEHMANN", False), ("Severino MINELLI", True), ("Ernst LOERTSCHER", False), ("Hermann SPRINGER", False)], "United States": [("Rudolf RAFTL", False), ("Paul JANES", False)]}
    squad = {"a": "Ernst Lörtscher", "b": "Fritz Walter", "c": "Ottmar Walter", "d": "Jan Van den Bosch"}
    assert [in_squad(n, squad) for n in ("Ernst LOERTSCHER", "Fritz WALTER", "K. WALTER", "Poly VAN DEN BOSCH", "Hans MAI")] == ["a", "b", None, "d", None]


def test_an_initial_and_the_same_minute_are_enough_and_a_bare_surname_is_not():
    assert [reconcile._same_name({a}, {b}) for a, b in (("b charlton", "bobby charlton"), ("j charlton", "bobby charlton"), ("charlton", "bobby charlton"), ("bobby charlton", "bobby charlton"))] == ["initial", None, "surname", "full"]


def test_three_spellings_of_one_club_become_one_and_a_side_written_the_other_way_round_is_found_past_a_missing_day(con):
    fill(con, ("elvidge_england", "1", "united", "vor1", 3, 1, "1965-12-01", "none", []), ("wikipedia_en_cups", "1", "united", "vor2", 3, 1, "1965-12-01", "none", []), ("mufc_dataset", "1", "united", "vor3", 3, 1, "1965-12-01", "none", []))
    con.execute("insert into team(team_id, name, kind, anchor) values ('united', 'United', 'club', 'transfermarkt'), ('vor1', 'A', 'club', 'name'), ('vor2', 'B', 'club', 'wikidata'), ('vor3', 'C', 'club', 'name')")
    reconcile.by_opponent(con)
    assert {r[0] for r in con.execute("select away_id from claim.match").fetchall()} == {"vor2"}
    a = {"source_id": "wikipedia_en_clubs", "key": "1", "home_id": "l", "away_id": "m", "date": None, "hs": 1, "a_s": 1, "goals_told": "none"}
    b = a | {"source_id": "elvidge_england", "date": date(1990, 8, 18)}
    c = a | {"source_id": "mufc_dataset", "home_id": "m", "away_id": "l", "date": date(1990, 8, 18)}
    assert len(reconcile.groups_split([a, b, c])) == 1


def test_a_source_whose_terms_await_a_decision_is_never_publishable():
    """docs/history/HISTORICAL_LICENSING.md: these stay in the warehouse and out of the games until the owner decides."""
    import csv

    with (build.HERE / "sources.csv").open(encoding="utf-8") as f:
        verdict = {r["source_id"]: r["verdict"] for r in csv.DictReader(f)}
    assert verdict["elvidge_england"] == verdict["mufc_dataset"] == "verify_only"


# ---- finals with two elevens ---------------------------------------------------------------------------------------------


def _eleven(prefix, n=11, bench=1, row="|{pos} ||'''{i}''' ||{{{{flagicon|ENG}}}} [[{p} {i}]]{end}"):
    rows = [row.format(pos="GK" if i == 1 else "DF", i=i, p=prefix, end=" ([[Captain (association football)|c]]) || {{yel|30}} || {{suboff|60}}" if i == 2 else "") for i in range(1, n + 1)]
    subs = [f"|DF ||'''{20 + i}''' ||{{{{flagicon|ENG}}}} [[{prefix} {20 + i}]] || || {{{{subon|60}}}}" for i in range(bench)]
    return "\n|-\n".join(["{| style=\"font-size: 90%\"", *rows, "|colspan=3|'''Substitutes:'''", *subs, "|colspan=3|'''Manager:'''", f"|colspan=4|{{{{flagicon|ENG}}}} [[{prefix} Boss]]", "|}"])


def _final(goals1="", goals2="", score="1–0", sides=("Ann", "Bob"), **kw):
    return f"{{{{Football box\n|date=1 May 1990\n|team1=[[A]]\n|score={score}\n|team2=[[B]]\n|goals1={goals1}\n|goals2={goals2}\n}}}}\n" + "\n".join(_eleven(p, **kw) for p in sides)


def test_a_final_gives_two_elevens_with_captain_changes_cards_and_coaches():
    (m,) = finals.read("en", _final("[[Ann 9]] {{goal|10}}"))
    assert m["way"] == "same" and [len(s["start"]) for s in m["sides"]] == [11, 11] and [s["coach"] for s in m["sides"]] == ["Ann Boss", "Bob Boss"]
    second = m["sides"][0]["start"][1]
    assert (second["number"], second["pos"], second["captain"], second["off"], second["cards"]) == (2, "DF", True, 60, [(30, "Y")])
    assert [(p["link"], p["on"]) for p in m["sides"][1]["bench"]] == [("Bob 20", 60)]


def test_the_scorers_say_whose_table_it_is():
    assert finals.read("en", _final("[[Bob 9]] {{goal|10}}"))[0]["sides"][0]["start"][0]["link"] == "Bob 1"      # the tables stand the other way round
    assert finals.read("en", _final("[[Bob 9]] {{goal|10|o.g.}}"))[0]["way"] == "same"                            # an own goal is of the other side
    assert finals.read("en", _final("[[Ann 9]] {{goal|10}}<br>[[Bob 9]] {{goal|11}}", score="2–0"))[0]["way"] == "mixed"
    assert finals.read("en", _final(score="0–0"))[0]["way"] == "unknown"


def test_ten_men_are_no_eleven():
    assert finals.read("en", _final("[[Ann 9]] {{goal|10}}", n=10)) == []


def test_the_rows_of_a_line_up_in_the_ways_they_are_written():
    p = finals.player("| ||'''[[Goalkeeper (association football)|GK]]''' ||{{flagicon|ENG}} [[Herby Arthur]]")
    assert (p["pos"], p["number"], p["link"]) == ("GK", None, "Herby Arthur")
    p = finals.player("|'''4''' ||{{flagicon|England}} [[Roy Lambert (footballer)|Roy Lambert]] (c)")
    assert (p["pos"], p["number"], p["link"], p["captain"]) == (None, 4, "Roy Lambert (footballer)", True)
    p = finals.player("|DF ||'''3'''||{{flagicon|ESP|1945}} {{ill|Alberto Callejo|es}}")
    assert (p["number"], p["link"], p["name"]) == (3, None, "Alberto Callejo")
    p = finals.player("|P ||'''0''' ||{{Bandiera|ITA}} [[Dida]] || {{sostout|73}}")
    assert (p["number"], p["off"]) == (None, 73)                                                                  # zero is no number
    assert finals.player("|-") is None and finals.player("|colspan=3|'''Manager:'''") is None


def test_the_module_of_a_box_is_read_like_the_template():
    text = "{{#invoke:Football box|main\n|date=1 May 2022\n|team1=[[A]]\n|score=1–0\n|team2=[[B]]\n|goals1=[[X]] {{goal|32}}\n}}"
    assert [m["score"] for m in cup_articles.parse(text)[0]] == [(1, 0)] and len(cup_articles.one_box(text)) == len(text)


# ---- Italy before the single round robin -----------------------------------------------------------------------------------


CALENDAR = """== Girone A ==
{| border=0
| colspan=2 |'''andata (1ª)'''
| '''Prima giornata'''
|-
| bgcolor=#E0F0FF rowspan=2 |22 ott.||1-2||Esperia-Rivarolese||0-2|| rowspan=1 bgcolor=#E0F0FF |18 feb.
|- bgcolor=#F5F5F5
|2-0|| <ref>Vinta a tavolino.</ref> Genoa-Bologna||2-1|| bgcolor=#F0FFFF |4 mar.
|-
| 5 nov. ||3-0||Genova 1893-Milan||1-1
|}
"""


def test_a_line_of_the_calendar_is_two_matches_and_the_return_is_turned_round():
    rows, _ = italy_before.championship("Prima Divisione 1922-1923", CALENDAR)
    got = {(r["home"], r["away"]): (r["score"], str(r["date"]), r["awarded"]) for r in rows}
    assert got["Esperia", "Rivarolese"] == ((1, 2), "1922-10-22", False) and got["Rivarolese", "Esperia"] == ((2, 0), "1923-02-18", False)
    assert got["Genoa", "Bologna"] == ((2, 0), "1922-10-22", True) and got["Bologna", "Genoa"][:2] == ((1, 2), "1923-03-04")
    assert got["Milan", "Genova 1893"] == ((1, 1), "None", False)                       # no day told, none invented


def test_the_table_of_results_checks_the_calendar():
    table = """
{| class=wikitable
|-
| Como
|{{Sfondo|cc}}|–||1-5||2-0
|-
| Inter
| 5-1 ||{{Sfondo|cc}}|–||6-1
|-
| Milan
| 6-1 || 4-0 ||{{Sfondo|cc}}|–
|}"""
    (g,) = italy_before.grids(table)
    assert g["Como", "Inter"] == (1, 5) and g["Inter", "Como"] == (5, 1) and len(g) == 6
    rows = [{"home": "Como", "away": "Inter", "score": (1, 5), "leg": 1}, {"home": "Inter", "away": "Como", "score": (1, 5), "leg": 2}, {"home": "Inter", "away": "Roma", "score": (1, 0), "leg": 1}]
    italy_before.check(rows, [g])
    assert [r["proved"] for r in rows] == [True, False, None]


def test_a_final_is_read_with_its_full_date():
    (r,) = italy_before.ties("== Finalissima ==\n{|\n| [[Juventus]] || 7-1 || Alba Roma || [[Torino]], 8 agosto [[1926]]\n|}")
    assert (r["home"], r["away"], r["score"], str(r["date"]), r["heads"]) == ("Juventus", "Alba Roma", (7, 1), "1926-08-08", ["Finalissima"])


def test_the_same_name_is_another_club_in_another_group():
    juve, roma = italy_before.item("Juventus", "Prima Categoria 1914-1915 > Gironi di qualificazione", 1914), italy_before.item("Juventus", "Prima Categoria 1914-1915 > Sezione laziale", 1914)
    assert (juve, roma) == ("Q1422", "Q2929903")
    assert italy_before.item("Libertas", "Sezione toscana", 1919) != italy_before.item("Libertas", "Sezione lombarda", 1919)
    assert italy_before.item("Libertas", "Sezione sconosciuta", 1919) is None            # nobody is guessed
    assert italy_before.item("Gerbi", "Sezione toscana", 1919) is None and italy_before.full("Gerbi", "Sezione toscana") == "Gerbi Pisa"


def test_the_first_championships_are_seasons_that_end_in_their_year():
    assert italy_before.first_year("Campionato Italiano di Football 1898") == ("1897/98", 1897) and italy_before.first_year("Prima Categoria 1909-1910") == ("1909/10", 1909)
    assert italy_before.day_of("29&nbsp;ago.", 1922, False).year == 1922 and italy_before.day_of("7 set.", 1923, True).year == 1924      # a final played in September


def test_a_day_two_club_articles_disagree_on_is_one_match_of_the_calendar_but_the_final_group_is_another(con):
    fill(con, ("wikipedia_it_before", "1", "h", "a", 0, 2, "1928-01-08", "none", []), ("wikipedia_it_before", "2", "h", "a", 0, 2, "1928-07-01", "none", []),
         ("wikipedia_it_clubs", "1", "h", "a", 0, 2, "1928-01-01", "none", []), ("wikipedia_it_clubs", "2", "h", "a", 0, 2, "1928-01-08", "none", []), ("wikipedia_it_clubs", "3", "h", "a", 0, 2, "1928-07-01", "none", []))
    con.execute("update claim.match set comp = 'ITA.CH', season = '1927/28'")
    assert reconcile.run(con)["matches"] == 2


def _liga(goals, half=(0, 0), ninety=(0, 0), extra=None, pens=None, **kw):
    kinds = [("HalfTime", half), ("After90Minutes", ninety), ("AfterExtraTime", extra), ("AfterPenalties", pens)]
    return {"matchID": 1, "matchIsFinished": True, "leagueShortcut": "bl1", "leagueSeason": 2026, "leagueName": "1. Fußball-Bundesliga 2026/2027", "team1": {"teamId": 10}, "team2": {"teamId": 20},
            "matchResults": [{"resultTypeKind": k, "pointsTeam1": v[0], "pointsTeam2": v[1]} for k, v in kinds if v],
            "goals": [{"goalID": n, "scoreTeam1": a, "scoreTeam2": b, "matchMinute": m, "goalGetterID": n, "goalGetterName": who, "scoringTeamId": t, "isPenalty": False, "isOwnGoal": own}
                      for n, (a, b, m, who, t, own) in enumerate(goals)], **kw}


def test_openligadb_added_time_is_told_by_the_half_the_goal_belongs_to():
    assert openligadb.when(47, 1, 1, 2) == (45, 2) and openligadb.when(47, 2, 1, 2) == (47, None) and openligadb.when(103, 2, 1, 2) == (90, 13)
    assert openligadb.when(92, 2, 0, 2) == (90, 2) and openligadb.when(92, 3, 0, 2) == (92, None) and openligadb.when(122, 3, 0, 2) == (120, 2)
    assert openligadb.when(30, 2, 1, 2) == (None, None) and openligadb.when(None, 1, 1, 1) == (None, None)          # does not fit its half; not told


def test_openligadb_shoot_out_kicks_are_not_goals_and_its_points_include_the_match():
    r = openligadb.read(_liga([(2, 3, None, "K. One", 20, False), (0, 1, 69, "A. Two", 20, False), (1, 1, 92, "B. Three", 10, False)], ninety=(1, 1), extra=(1, 1), pens=(3, 5)))
    assert (r["hs"], r["as"], r["aet"], r["pens"], r["told"]) == (1, 1, True, (2, 4), "complete")
    assert [(g["name"], g["side"], g["minute"], g["added"]) for g in r["goals"]] == [("A. Two", 1, 69, None), ("B. Three", 0, 90, 2)]
    with pytest.raises(ValueError):
        openligadb.read(_liga([], ninety=(1, 1), extra=(1, 1), pens=(0, 3)))


def test_openligadb_a_running_score_with_a_hole_is_not_a_full_list():
    r = openligadb.read(_liga([(1, 0, 10, " Poulsen, Yussuf", 10, False), (3, 0, 50, "C. Four", 20, True)], half=(1, 0), ninety=(3, 0)))
    assert r["told"] == "incomplete" and r["goals"][0]["name"] == "Yussuf Poulsen"


def test_openligadb_only_the_two_mens_competitions_are_taken():
    ok = _liga([])
    assert openligadb.check([ok], "bl1", 2026) and set(openligadb.LEAGUES) == {"bl1", "dfb"}
    for bad in ({"leagueShortcut": "bl1f"}, {"leagueName": "1. Fußball-Bundesliga Frauen 2026/2027"}, {"leagueName": "Google Pixel Frauen-Bundesliga"}, {"leagueSeason": 2025}):
        with pytest.raises(ValueError):
            openligadb.check([{**ok, **bad}], "bl1", 2026)


def test_a_scorer_is_linked_only_when_one_man_of_his_club_fits(con):
    reg = store.Register(con)
    men = openligadb.Men.__new__(openligadb.Men)
    men.reg, men.y = reg, 2026
    men.squads = {"Q1": {"josha vagnoman": [("Q9", 2025, None)], "adam bah": [("Q7", 2024, None)], "amir bah": [("Q8", 2025, None)], "carl old": [("Q6", 2010, 2014)]}}
    men.tm = {"5": [("77", "josha vagnoman"), ("78", "dan solo")]}
    assert men.find("Q1", "5", "J. Vagnoman") == ({"qid": "Q9", "tm": "77"}, "two squads")
    assert men.find("Q1", "5", "Dan Solo")[0] == {"qid": None, "tm": "78"}
    assert men.find("Q1", "5", "A. Bah") == ({}, "ambiguous") and men.find("Q1", "5", "C. Old") == ({}, "unknown") and men.find("Q1", "5", "Vagnoman") == ({}, "unknown")
    reg.q2tm["Q9"] = "99"                                                  # the crosswalk says he is somebody else
    assert men.find("Q1", "5", "J. Vagnoman") == ({}, "ambiguous")


def test_an_odbl_source_never_enters_the_warehouse(tmp_path, monkeypatch):
    main, apart = build.catalogue(), openligadb.catalogue()
    assert not {r["source_id"] for r in main} & {r["source_id"] for r in apart} and all(r["licence"].startswith("ODbL") and "ODbL" in r["attribution"] for r in apart)
    assert "openligadb" not in build.READERS and openligadb.ARCHIVE != store.DB
    (tmp_path / "sources.csv").write_text((store.HERE / "sources_odbl.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(build, "HERE", tmp_path)
    with pytest.raises(ValueError, match="ODbL"):
        build.catalogue()


def test_a_match_without_an_opponent_is_dropped(con):
    fill(con, ("wikipedia_en_clubs", "1", "h", "a", 0, 5, "2026-08-24", "none", []), ("wikipedia_en_clubs", "2", "h", "b", 1, 0, "2026-09-24", "none", []), ("transfermarkt", "3", "h", "a", 0, 5, "2026-08-24", "none", []))
    con.execute("update claim.match set home_name = 'H', away_name = case when key = '2' then 'B' else ' ' end")
    assert build.nameless(con) == 1 and con.execute("select count(*) from claim.match").fetchone()[0] == 2


def test_a_german_result_keeps_the_shoot_out_apart_from_the_score():
    r = german_articles.result("'''1:1 n.&nbsp;V.''' (1:1, 0:1), 4:3 i. E.")
    assert (r["score"], r["pens"], r["aet"], r["ht"], r["status"]) == ((1, 1), (4, 3), True, (0, 1), "played")
    assert german_articles.result("8:1 (3:0)")["ht"] == (3, 0) and german_articles.result("''ausgefallen''") is None
    assert german_articles.result("0:3 Wertung")["status"] == "awarded"


def test_the_seasons_of_german_articles():
    e = german_articles.edition
    assert e("Deutsche Fußballmeisterschaft 1902/03") == ("GER.CH", 1902) and e("Tschammerpokal 1937") == ("GER.CUP", 1937) and e("DFB-Pokal 1952/53") == ("GER.CUP", 1952)
    assert e("UEFA-Champions-League-Finale 2025") == ("EUR.UCL", 2024) and e("FIFA-Klub-Weltmeisterschaft 2005") == ("WOR.CWC", 2005)
    assert e("DFB-Pokal 2010/11 (Frauen)") is None
    assert cup_articles.edition("1903 German football championship") == ("GER.CH", 1902)          # the spring that closes the season
    assert cup_articles.edition("1938 Tschammerpokal Final") == ("GER.CUP", 1938)
    assert german_articles.day("Sa, 26.04.", 1958) == date(1958, 4, 26) and german_articles.day("26.04.") is None


def test_a_german_eleven_with_its_changes_and_a_missing_comma():
    s = german_articles.side("[[A Eins]] {{Kapitän}} − [[B Zwei]], [[C Drei]] (34. [[D Vier]] (80. [[E Fünf]]))- {{nowrap|[[F Sechs]] {{Kapitän}},}} [[G Sieben]] (62. [[H Acht]]) [[I Neun]]")
    assert [p["name"] for p in s["start"]] == ["A Eins", "B Zwei", "C Drei", "F Sechs", "G Sieben", "I Neun"]
    assert [(p["name"], p["on"], p["off"]) for p in s["bench"]] == [("D Vier", 34, 80), ("E Fünf", 80, None), ("H Acht", 62, None)]
    assert s["start"][0]["captain"] and s["start"][2]["off"] == 34


def test_german_goals_follow_the_running_score():
    sides = [{"start": [{"name": "Hans Meyer", "link": "Hans Meyer"}], "bench": []}, {"start": [{"name": "Karl Kuh", "link": "Karl Kuh"}, {"name": "Emil Kuh", "link": "Emil Kuh"}], "bench": []}]
    g, clean = german_articles.goals({"tore": "1:0 Meyer (9.), 1:1 Kuh (23., Foulelfmeter), 1:2 Meyer (76., Eigentor)"}, (1, 2), sides)
    assert clean and [[(x["link"], x["minute"], x["kind"]) for x in s] for s in g] == [[("Hans Meyer", 9, "")], [(None, 23, "p"), ("Hans Meyer", 76, "o")]]      # two men called Kuh: nobody is chosen
    assert not german_articles.goals({"tore": "1:0 Meyer (9.), 1:2 Kuh (23.)"}, (1, 2), sides)[1]


def test_the_club_world_cup_file():
    text = """▪ Final
Sun Dec 11 19:20 UTC+9 @ Olympic Stadium, Tokyo
  Alpha FC (KSA) v Beta (EGY)  1-1 a.e.t., 2-4 pen.
     (Mohammed NOOR 78';
      Hadi AGHILY 45+1'(og))

Alpha FC: Mabrouk ZAID - Hadi AGHILY [Y 22'] [Y/R 80'], NOOR (64' Ali GARNI (84' Osama HOSNY [R 90+2'])) -
      TCHECO [c]
Beta: ESSAM

Refs: Graham POLL (ENG), Glenn TURNER (ENG)
"""
    m, = club_world_cup.parse(text, 2005)
    assert (m["date"], m["score"], m["aet"], m["pens"], m["referee"], m["round"]) == (date(2005, 12, 11), (1, 1), True, (2, 4), "Graham Poll", "Final")
    assert [(p["name"], p["on"], p["off"], p["cards"]) for p in m["sides"][0]] == [("Mabrouk ZAID", None, None, []), ("Hadi AGHILY", None, None, [("Y", 22), ("Y2", 80)]), ("NOOR", None, 64, []),
                                                                                  ("Ali GARNI", 64, 84, []), ("Osama HOSNY", 84, None, [("R", 90)]), ("TCHECO", None, None, [])]
    assert [[(g["name"], g["minute"], g["added"], g["kind"]) for g in s] for s in m["goals"]] == [[("Mohammed NOOR", 78, None, "")], [("Hadi AGHILY", 45, 1, "o")]]
    assert club_world_cup.goals("Christian BOLANOS 47'", (0, 1))[1][0]["name"] == "Christian BOLANOS"
    assert club_world_cup.fits("Mohammed NOOR", "Mohammed Noor") and not club_world_cup.fits("Mohammed NOOR", "Mohammed Salah")
    assert club_world_cup.squads("== Sydney (AUS)     # 22\n      15, Terry McFLYNN (NIR),   MF,  b. 1981/03/27\n") == {"Sydney": {"Terry McFLYNN|1981-03-27": ("Terry McFLYNN", "1981-03-27")}}


SHEET = "{} RO MA - NAPOLI 2-1 Roma, Stadio Olimpico domenica 29 ottobre 1972 ore: 14:30 Tabellino partita: ROMA: {} (71' Undici). Allenatore: De Rossi. NAPOLI: {}. Allenatore: Chiappella. Arbitro: Lo Bello di Siracusa. RETI: 35' pt Uno, 50' e 60' Ka (aut.) Spettatori: 70.000"


def test_a_match_sheet_of_roma():
    ours, theirs = "Uno, Due, Tre, Quattro, Cinque, Sei, Sette, Otto, Nove, Dieci, Orazi", "Aa, Ba, Ca, Da, Ea, Fa, Ga, Ha, Ia, La, Ka"
    m = asroma.read("7273RomaNapoli.html", SHEET.format("IV Giornata", ours, theirs))
    assert (m["date"], m["score"], m["home"], m["coach"], m["referee"]) == (date(1972, 10, 29), (2, 1), True, ["De Rossi", "Chiappella"], "Lo Bello")
    assert [sum(p["on"] is None for p in s) for s in m["sides"]] == [11, 11] and m["sides"][0][-1] == {"name": "Undici", "on": 71, "off": None}
    assert asroma.told(m) is None                                          # three goals of Roma's side are not a 2-1
    assert asroma.read("7273RomaNapoli.html", SHEET.format("Amichevole", ours, theirs)) is None
    assert asroma.read("7273RomaNapoli.html", SHEET.format("", ours, theirs).replace("29 ottobre", "31 novembre")) is None      # a day that does not exist
    broken = SHEET.format("", ours, theirs).replace("29 ottobre 1972", "29 ott obre 197 2")
    assert asroma.read("7273RomaNapoli.html", broken) == asroma.read("7273RomaNapoli.html", SHEET.format("", ours, theirs))
    assert asroma.read("7273RomaNapoli.html", broken.replace("domenica", "lunedì")) is None                                                      # the 29th was a Sunday
    assert [(g["name"], g["minute"]) for g in asroma.scorers("nel pt 5' Volk; nel st 43' Chini, 51' e 89' Losi")] == [("Volk", 5), ("Chini", 88), ("Losi", 51), ("Losi", 89)]


def test_the_sheets_of_roma_never_leave_the_warehouse():
    row = next(r for r in build.catalogue() if r["source_id"] == "asromaultras")
    assert row["verdict"] == "verify_only" and row["origin"] == "wikipedia_it"


def test_a_catalan_box_reads_like_an_english_one():
    text = """== Resultats ==
=== Lliga de Campions ===
==== Fase final ====
{{Futbol box plegable
|round= 2a jornada
|date= {{Data inici|1980|09|13}}
|team1= [[Futbol Club Barcelona|Barça]] [[Fitxer:FC Barcelona.svg|22px]]
|score= 3-2
|team2= [[Espanyol]]
|gols1= [[Simonsen]] {{gol|2||88|p}}<br />{{gol|45+1|a}} [[Molinos]]
|gols2= {{gol|73}} [[Roberto Martínez]]<br />{{gol|80}} [[Maranyón]]
}}
"""
    m, = club_articles.read(("ca", "x", 1980, text))
    assert (m["comp"], m["date"], m["home"], m["home_name"], m["score"], m["ok"]) == ("EUR.UCL", date(1980, 9, 13), "Futbol Club Barcelona", "Barça", (3, 2), True)
    assert [[(g["link"], g["minute"], g["added"], g["kind"]) for g in s] for s in m["goals"]] == [[("Simonsen", 2, None, ""), ("Simonsen", 88, None, "p"), ("Molinos", 45, 1, "o")], [("Roberto Martínez", 73, None, ""), ("Maranyón", 80, None, "")]]
    old = "== Resultats ==\n{{futbol box plegable\n|date = 9 d'octubre de 1910\n|team1 = '''[[A]]'''\n|score = 1 - 0\n|team2 = '''[[B]]'''\n| gols1 = [[Samitier]] {{gol}} ([[autogol|pp]])\n}}"
    m, = club_articles.read(("ca", "x", 1910, old))
    assert (m["comp"], m["date"], m["goals"][0][0]["kind"]) == ("?", date(1910, 10, 9), "o")


def test_catalan_headings():
    c = club_articles.classify_ca
    assert [c(["Resultats", h], "") for h in ("Lliga", "Copa", "Copa del Rei", "Campionat d'Espanya", "Supercopa d'Europa", "Recopa", "Copa de la UEFA", "Copa d'Europa")] == ["league", "ESP.CUP", "ESP.CUP", "ESP.CUP", "EUR.SC", "EUR.CWC", "EUR.UC", "EUR.UCL"]
    assert all(c(["Partits", h], "") is None for h in ("Amistosos", "Campionat de Catalunya", "Copa Macaya", "Copa de la Lliga", "Supercopa de Catalunya", "Campionat de Lliga (Lliga Mediterrània)", "Gamper"))
    assert c(["Resultats"], "Final") == "?" and club_articles.subject("ca", "Temporada 2015-2016 del FC Barcelona (femení)") is None
    assert club_articles.subject("ca", "Temporada 1910-1911 del FC Barcelona") == ("FC Barcelona", 1910)


def test_an_old_catalan_own_goal_belongs_to_the_man_of_the_side():
    g = lambda n, k="": {"link": n, "name": n, "kind": k}
    m = lambda *home: {"home": "A", "away": "B", "home_name": "A", "away_name": "B", "ok": True, "goals": [list(home), []]}
    data = [(("x", "x", "A", 1926), [m(g("Samitier")), m(g("Samitier", "o")), m(g("Egusquiza", "o"))]), (("y", "y", "A", 1980), [m(g("Hogg", "o"))])]
    assert dict(club_articles.settle(data)) == {"own goals that are not": 1, "own goals left out": 1}
    _a, b, c = data[0][1]
    assert b["goals"][0][0]["kind"] == "" and b["ok"] and c["goals"][0] == [] and not c["ok"] and data[1][1][0]["goals"][0][0]["kind"] == "o"


def test_where_a_german_result_goes():
    p, d = german_articles.place, date(1912, 5, 19)
    assert p(("a", "b", (1, 2)), d, [("b", "a", (2, 1), None)], True) == "turn"                      # neutral ground, the other order
    assert p(("a", "b", (1, 2)), d, [("a", "b", (1, 2), None)], True) == "keep"
    assert p(("a", "b", (1, 2)), d, [("b", "a", (2, 1), date(1912, 5, 1))], True) == "keep"          # another day: the return match
    assert p(("a", "b", (7, 4)), None, [("a", "b", (4, 1), d)], True) == "drop"                      # an aggregate
    assert p(("a", "b", (1, 2)), None, [], True) == "keep" and p(("a", "b", (1, 2)), None, [], False) == "drop"
    assert p(("a", "b", (0, 6)), None, [("b", "a", (6, 0), d)], False) == "turn"


def test_the_second_team_is_not_the_club_its_link_leads_to():
    r = german_articles.reserve
    assert r("VfB Stuttgart", "VfB Stuttgart (A)") == "VfB Stuttgart II" and r("Hamburger SV", "Hamburger SV Am.") == "Hamburger SV II" and r(None, "SC Freiburg Amateure") == "SC Freiburg II"
    assert r("Arminia Bielefeld", "Arminia Bielefeld (II)") is None and r("VfB Stuttgart II", "VfB Stuttgart II") is None and r("Hertha BSC", "Hertha BSC") is None


def test_one_match_told_with_two_clubs_is_one_match_and_the_clubs_stay_two(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": i, "anchor": "transfermarkt"} for i in ("first", "second", "opp")])
    fill(con, ("transfermarkt", "1", "second", "opp", 1, 3, "1987-10-23", "none", []), ("wikipedia_de", "1", "first", "opp", 1, 3, "1987-10-23", "none", []), ("wikipedia_de", "2", "first", "opp", 2, 0, "1987-11-23", "none", []),
         ("openfootball", "1", "first", "opp", 1, 3, None, "none", []))
    assert reconcile.by_opponent(con) == 0 and reconcile.by_day(con) == 2 and reconcile.by_day(con) == 0
    assert con.execute("select key, home_id from claim.match where source_id = 'wikipedia_de' order by key").fetchall() == [("1", "second"), ("2", "first")]


def test_a_club_that_nobody_identifies_never_takes_the_place_of_one_with_an_identifier(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": i, "anchor": a} for i, a in (("lok", "transfermarkt"), ("vfb", "name"), ("other", "transfermarkt"))])
    fill(con, ("wikipedia_en_cups", "1", "vfb", "other", 1, 3, "1987-10-23", "none", []), ("elvidge_england", "1", "lok", "other", 1, 3, "1987-10-23", "none", []))
    reconcile.by_day(con)
    assert {r[0] for r in con.execute("select home_id from claim.match").fetchall()} == {"lok"}


def test_an_article_that_writes_its_club_on_both_sides_does_not_choose_the_opponent(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": i, "anchor": "transfermarkt"} for i in ("spurs", "notts")])
    fill(con, ("wikipedia_en_clubs", "1", "spurs", "spurs", 2, 1, "1988-10-11", "none", []), ("elvidge_england", "1", "spurs", "notts", 2, 1, "1988-10-11", "none", []))
    reconcile.by_day(con)
    assert con.execute("select distinct home_id, away_id from claim.match").fetchall() == [("spurs", "notts")]


def test_two_clubs_that_one_source_lists_against_the_same_opponent_played_two_matches(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": i, "anchor": "transfermarkt"} for i in ("a", "b", "opp")])
    fill(con, ("transfermarkt", "1", "a", "opp", 1, 0, "1987-10-23", "none", []), ("transfermarkt", "2", "b", "opp", 1, 0, "1987-10-30", "none", []), ("wikipedia_de", "1", "b", "opp", 1, 0, "1987-10-23", "none", []))
    assert reconcile.by_day(con) == 0


def test_a_page_of_roma_with_a_wrong_name_or_another_day_is_still_the_league_match(con, monkeypatch, tmp_path):
    ours, theirs = ", ".join(f"Uno{c}" for c in "abcdefghilm"), ", ".join(f"Due{c}" for c in "abcdefghilm")
    import json
    text = SHEET.format("VI Giornata", ours, theirs)
    assert asroma.read("2930NapoliRoma.html", text)["home"] and asroma.read("2930RomaNapoli.html", text)["home"]
    page = "7273RomaNapoli.html"
    m = asroma.read(page, text)
    monkeypatch.setattr(asroma.site, "FILE", tmp_path / "pins.json"), monkeypatch.setattr(asroma.site, "path", lambda p: tmp_path / p), monkeypatch.setattr(asroma.site, "text", lambda p: text)
    (tmp_path / "pins.json").write_text(json.dumps({page: "x"})), (tmp_path / page).write_text("")
    monkeypatch.setattr(asroma, "flat", lambda x: x)
    reg = store.Register(con)
    roma, napoli = reg.team(name="AS Roma", tm="12"), reg.team(name="Napoli", tm="6195")
    day = m["date"].replace(day=20 if m["date"].day != 20 else 21)
    con.execute("insert into claim.match(source_id, key, comp, season, date, home_id, away_id, home_name, away_name, hs, a_s) values ('wikipedia_it_clubs', '1', 'ITA.A', '1972/73', ?, ?, ?, 'Roma', 'Napoli', ?, ?)", [day, roma, napoli, *m["score"]])
    out = asroma.load(con, reg)
    assert out["league match with another day"] == 1 and "no such match" not in out


def test_two_names_without_an_identifier_are_one_man_when_they_scored_the_same_goal(con):
    persons(con, ("x", "Gerhard Drews", None), ("y", "Gerhard Drews (calciatore)", None), ("z", "Gerhard Drews", None), ("s", "Alt", None), ("t", "Alt", None))
    fill(con, ("wikipedia_en_cups", "1", "h", "a", 2, 0, "1984-09-02", "complete", [(0, "x", ""), (0, "s", "")]), ("wikipedia_it_clubs", "1", "h", "a", 2, 0, "1984-09-02", "complete", [(0, "y", ""), (0, "t", "")]),
         ("openfootball", "1", "h", "b", 1, 0, "1984-10-02", "complete", [(0, "z", "")]))
    con.execute("update claim.goal set name = null, minute = 18")
    assert reconcile.run(con)["people joined by their goals"] == 1                              # a surname alone, or another match, joins nobody
    assert con.execute("select count(distinct person_id) from claim.goal").fetchall() == [(4,)]


def _squads(monkeypatch, tmp_path, spells, names, born=None):
    import json

    f = tmp_path / "squads.json"
    f.write_text(json.dumps({"spells": {"C": spells}, "names": names, "born": born or {}}))
    return people.Squads(f)


def test_a_scorer_is_a_man_of_that_club_under_a_longer_or_a_shorter_name(monkeypatch, tmp_path):
    s = _squads(monkeypatch, tmp_path, [["R", 2015, 2023], ["M", 1986, 2002], ["W", 1980, 1984], ["B", 1981, 1987]], {"R": ["Roberto Firmino"], "M": ["Matt Le Tissier"], "W": ["Colin Walsh"], "B": ["Ian Bowyer"]})
    assert s.find("C", "Roberto Firmino Barbosa de Oliveira", (2015, 2022))[0] == "R" and s.find("C", "Matthew Le Tissier", (1992, 1999))[0] == "M"
    assert s.find("C", "Colin Walsh Ian Bowyer", (1982, 1982))[0] is None                       # two scorers stuck together
    assert s.find("C", "Mark Le Tissier", (1992, 1999))[0] is None and s.find("C", "Matthew Le Tissier", (1950, 1951))[0] is None


def test_a_spell_without_years_needs_an_age_and_no_namesake(monkeypatch, tmp_path):
    names = {"A": ["Harry Rowley"], "X": ["Tom Smith"], "Y": ["Tom Smith"], "Z": ["Joe Unborn"]}
    s = _squads(monkeypatch, tmp_path, [[p, None, None] for p in names], names, {"A": 1904, "X": 1900, "Y": 1905, "Z": None})
    assert s.find("C", "Harry Rowley", (1928, 1936)) == ("A", "name + club + age")
    assert s.find("C", "Harry Rowley", (1960, 1961))[0] is None and s.find("C", "Tom Smith", (1925, 1926))[0] is None and s.find("C", "Joe Unborn", (1925, 1926))[0] is None


def test_the_decisions_are_the_same_without_the_squads(monkeypatch, tmp_path):
    monkeypatch.setattr(people, "FILE", tmp_path / "squads.json"), monkeypatch.setattr(people, "DECIDED", tmp_path / "names.csv"), monkeypatch.setattr(people, "ASKED", {})
    _squads(monkeypatch, tmp_path, [["A", 1920, 1930]], {"A": ["Joe Spence"]})
    ask = ("P.E. Spence", "J-L Spence", "JL Spence", "J. Spence", "JSpence", "J.Spence")
    s = people.Squads()
    before = [s.short("C", n, 1921) for n in ask]
    assert s.find("C", "Joe  Spence", (1920, 1922)) == ("A", "name + club + season") and [q for q, _ in before] == [None, "A", None, "A", None, "A"] and people.record() == 3
    people.FILE.unlink()
    s = people.Squads()
    assert [s.short("C", n, 1921)[0] for n in ask] == [q for q, _ in before]
    assert s.find("C", "Joe Spence", (1920, 1922)) == ("A", "name + club + season") and s.find("C", "Joe Spence", (1920, 1923))[0] is None


def test_a_goal_scored_before_the_man_was_born_is_of_a_namesake(con, monkeypatch):
    monkeypatch.setattr(people, "long_careers", lambda: [{"qid": "Q1", "born": "1996"}])
    fill(con, ("wikipedia_en_clubs", "1", "h", "a", 1, 0, "1991-10-01", "complete", [(0, "Q1", "")]), ("wikipedia_en_clubs", "2", "h", "a", 1, 0, "2017-10-01", "complete", [(0, "Q1", "")]))
    persons(con, ("Q1", "Mikel Merino", "Q1"))
    con.execute("update claim.goal set name = 'Merino'")
    con.execute("update claim.match set season = case when key = '1' then '1991/92' else '2017/18' end")
    assert reconcile.by_age(con) == 1
    got = dict(con.execute("select key, person_id from claim.goal").fetchall())
    assert got["2"] == "Q1" and got["1"] != "Q1" and con.execute("select name, qid from person where person_id = ?", [got["1"]]).fetchone() == ("Merino", None)


def test_the_english_table_has_one_club_for_a_name_that_changed():
    for name, qid in (("Ardwick", "Q50602"), ("Clapton Orient", "Q19595"), ("Swansea Town", "Q18659"), ("Chesterfield Town", "Q48935"), ("South Shields", "Q22098386")):
        assert clubs.resolve(name, "United Kingdom", None, "fjelstul_england")[0] == qid


def test_a_surname_is_a_man_of_the_squad_only_when_nobody_else_can_be_meant(monkeypatch, tmp_path):
    names = {"H": ["Hervé Revelli"], "P": ["Patrick Revelli"], "J": ["Jérémie Janot"], "C": ["Ivan Ćurković"], "X": ["Alain Merle"], "Y": ["Paul Merle"]}
    s = _squads(monkeypatch, tmp_path, [["H", 1964, 1978], ["P", 1969, 1978], ["J", 1996, 2012], ["C", 1972, 1981], ["X", 1970, 1975], ["Y", None, None]], names)
    assert s.short("C", "Revelli H", 1973) == ("H", "surname + initial + club + season") and s.short("C", "P. Revelli", 1973)[0] == "P"
    assert s.short("C", "Revelli", 1973)[0] is None and s.short("C", "Revelli", 1965) == ("H", "surname + club + season")
    assert s.short("C", "J.Janot", 2009)[0] == "J" and s.short("C", "K. Janot", 2009)[0] is None and s.short("C", "J. Janot", 1980)[0] is None
    assert s.short("C", "Curkovic", 1975)[0] == "C"
    assert s.short("C", "Merle", 1972)[0] is None and s.short("C", "A. Merle", 1972)[0] == "X"      # Paul Merle was there too, when is not known


def test_the_two_sides_of_a_french_box():
    s = french_lineups.side("Castaneda, Primard, Françoise {{yel|51}}, Mermet-Maréchal ({{suboff}}{{subon|65}} Clavelloux G.), [[Hervé Revelli|Revelli H]], K.Mirallas (D.Payet, {{70e}} (M.Rivière, {{84e}}))")
    assert [p["name"] for p in s["start"]] == ["Castaneda", "Primard", "Françoise", "Mermet-Maréchal", "Revelli H", "K. Mirallas"] and s["start"][4]["link"] == "Hervé Revelli"
    assert [(p["name"], p["on"], p["off"]) for p in s["bench"]] == [("Clavelloux G", 65, None), ("D. Payet", 70, 84), ("M. Rivière", 84, None)] and s["start"][3]["off"] == 65
    lines = "A.Gorius – A. Casy, P. Garonnaire – L. Croccignani, J. Snella, N. Hibst – M. Mielkarek, I. Tax, A. Richier, J. Lauer, C. Roure"
    assert len(french_lineups.side(lines)["start"]) == 11
    men = "".join("{{Joueur feuille de match| {{FRA-d}} [[Homme " + c + "]] | numéro = 7 | sortie = 66 }} " for c in "ABCDEFGHIJK")
    got = french_lineups.sides({"joueurs 1": men, "effectif 2": lines + ", D. Douze"})
    assert len(got[0]["start"]) == 11 and got[0]["start"][0]["off"] == 66 and not got[1]["start"]             # twelve names: no line-up
    assert not french_lineups.side("'''{{1re|mi-temps}} :''' Maisonnial, Dabo")["start"]


def test_goals_written_before_the_man():
    f = lambda x: [(g["name"], g["minute"], g["kind"]) for g in cup_articles.scorers(club_articles.goals_first(x))[0]]
    assert f("{{but|15}} Diarrassouba<br>{{but|33}} {{but|65}} [[Wissam Ben Yedder|Ben Yedder]]") == [("Diarrassouba", 15, ""), ("Ben Yedder", 33, ""), ("Ben Yedder", 65, "")]
    assert f("{{csc|9}} Daniokho <br> {{but|90+2|p}} Archimbaud") == [("Daniokho", 9, "o"), ("Archimbaud", 90, "p")]
    assert f("[[Jean Baratte|Baratte]] {{But|52|3 = 86}}") == [("Baratte", 52, ""), ("Baratte", 86, "")]
    assert not cup_articles.scorers(club_articles.goals_first("Thioune {{but|10}} <br /> {{but|24}}"))[1]        # the second goal has nobody


def test_a_spanish_box_reads_like_an_english_one():
    t = """{{Partidos
|competición = Vuelta
|fecha = {{fecha|12|10|1975}}
|local = [[Real Club Deportivo Espanyol|R. C. D. Espanyol]]
|resultado = 2:3''' (0:1)
|visita = [[Club Atlético de Madrid|C. Atlético de Madrid]]
|goleslocal = * {{gol|57}} [[Dani del Pozo]]
* <small>({{asistencia}} [[Celso Borges]])</small> [[Emre Çolak|Çolak]] {{gol|63}}
|golesvisita = [[Sergio Agüero|Agüero]] {{gol|24, 79|[[Tiros desde el punto penal|p.]]}}<br>[[Álvaro Arbeloa|Arbeloa]] {{gol|22|a.g.}}
|refe = {{bandera|España}} [[Miguel Pérez Lasa]]
}}"""
    (m,), _ = cup_articles.parse(spanish.english(t))
    assert (m["date"], m["score"], m["clean"], m["home"], m["referee"]) == (date(1975, 10, 12), (2, 3), True, "Real Club Deportivo Espanyol", "Miguel Pérez Lasa")
    assert [[(g["name"], g["minute"], g["kind"]) for g in s] for s in m["goals"]] == [[("Dani del Pozo", 57, ""), ("Çolak", 63, "")], [("Agüero", 24, ""), ("Agüero", 79, "p"), ("Arbeloa", 22, "o")]]
    assert spanish.english("|fecha = 6 de enero de 2011, 20:00") == "|date = 6 January 2011, 20:00"


def test_the_editions_of_the_french_and_spanish_cups():
    e = romance_cups.edition
    assert e("fr", "Coupe de France de football 1957-1958") == ("FRA.CUP", 1957) and e("fr", "Finale de la Coupe de France de football 1957") == ("FRA.CUP", 1956)
    assert e("fr", "Trophée des champions 1997") == ("FRA.SC", 1997) and e("fr", "Challenge des champions 1955") is None and e("fr", "Coupe de France féminine 2010-2011") is None
    assert e("es", "Copa del Generalísimo de fútbol 1943") == ("ESP.CUP", 1942) and e("es", "Copa del Rey de fútbol 1986-87") == ("ESP.CUP", 1986) and e("es", "Copa de la Reina 2010") is None


def test_a_second_team_is_not_the_club_and_a_division_is_not_a_name():
    assert romance_cups.second("Olympique lyonnais", "Olympique lyonnais (b)") == "Olympique lyonnais B" and romance_cups.second("Athletic Club", "Athletic Club") is None
    assert romance_cups.second("Real Madrid B", "Real Madrid B") is None
    assert cup_articles.tidy("Lille OSC (D1)") == "Lille OSC" and cup_articles.tidy("Girondins de Bordeaux (Ligue 1)") == "Girondins de Bordeaux" and cup_articles.tidy("Red Star (Paris)") == "Red Star (Paris)"


def test_a_french_table_of_results():
    f = lambda x: [(m["home_name"], m["away_name"], m["score"], m["aet"], m["pens"]) for m in romance_cups.rows(x)]
    assert f("""|-
|[[Championnat de France de football 1946-1947|Division 1]] (D1)
|align="center" bgcolor={{fc|c3 qualifié}}|'''[[Le Havre Athletic Club (football)|Le Havre AC]]'''
|1 - 0
|[[Football Club de Rouen 1899|FC Rouen]]
|[[Championnat de France de football 1946-1947|Division 1]] (D1)
|-
| [[Clermont Foot Auvergne 63|Clermont Foot]] (Nat.) || 0 - 0 {{ap}}, 5-4 {{tab}} || '''[[RC Strasbourg]]''' (D1)
|}""") == [("Le Havre AC", "FC Rouen", (1, 0), None, None), ("Clermont Foot (Nat.)", "RC Strasbourg (D1)", (0, 0), True, (5, 4))]
    two = "|[[Division 1]] (D1)\n|bgcolor={{fc|c3}}|[[Toulouse Football Club|'''Toulouse FC''']]\n| 2 - 0 || '''5 - 3''' || 3 - 3 ||[[FC Sochaux]]\n|[[Division 1]] (D1)"
    assert f(two) == [("Toulouse FC", "FC Sochaux", (2, 0), None, None), ("FC Sochaux", "Toulouse FC", (3, 3), None, None)]
    assert f(two.replace("5 - 3", "5 - 2")) == [] and f("|Total\n|2 - 1\n|3") == []


def test_an_item_and_a_profile_are_one_man_when_they_scored_the_same_goals(con):
    persons(con, ("Q1", "Cédric Barbosa", "Q1"), ("t1", "Cédric Barbosa", None), ("Q2", "Rod Fanni", "Q2"), ("t2", "Rod Fanni", None), ("Q3", "Alan Smith", "Q3"), ("t3", "John Smith", None))
    con.execute("update person set tm = substr(person_id, 2), qid = null where person_id like 't%'")
    goals = lambda who: [[(0, who[0], ""), (0, who[2], "")], [(0, who[0], ""), (0, who[1], ""), (0, who[2], "")]]
    for s, who in (("transfermarkt", ("t1", "t2", "t3")), ("wikipedia_fr_clubs", ("Q1", "Q2", "Q3"))):
        x, y = goals(who)
        fill(con, (s, "1", "h", "a", 2, 0, "2001-09-02", "complete", x), (s, "2", "h", "b", 3, 0, "2001-10-02", "complete", y))
    con.execute("update claim.goal set name = null, minute = case person_id when 't1' then 18 when 'Q1' then 18 when 't2' then 40 when 'Q2' then 40 else 70 end")
    assert reconcile.run(con)["one man under two identifiers"] == 1                             # one goal in common, or another first name, is not enough
    assert con.execute("select qid from person where person_id = 't1'").fetchall() == [("Q1",)]
    assert {r[0] for r in con.execute("select distinct person_id from claim.goal").fetchall()} == {"t1", "Q2", "t2", "Q3", "t3"}


def test_a_month_written_wrong_is_the_same_match():
    slip = club_articles.wrong_day
    assert slip(date(2020, 7, 19), date(2020, 8, 19), (0, 0)) and slip(date(2020, 12, 5), date(2021, 1, 5), (1, 1)) and slip(date(2016, 3, 15), date(2016, 4, 13), (2, 0))
    assert not slip(date(2020, 7, 19), date(2020, 8, 3), (1, 1)) and not slip(date(2020, 7, 19), date(2020, 9, 19), (2, 0))


def test_a_tie_written_the_other_way_round_is_one_match():
    c = lambda s, h, a, hs, a_s, d: {"source_id": s, "key": f"{s}{h}{hs}{d}", "home_id": h, "away_id": a, "hs": hs, "a_s": a_s, "date": d, "goals_told": "none"}
    day = date(2006, 2, 1)
    (m,) = reconcile.groups_split([c("wikipedia_en_clubs", "lorient", "lille", 0, 1, day), c("wikipedia_en_cups", "lille", "lorient", 1, 0, None)])
    assert {x["source_id"]: sw for x, sw in m} == {"wikipedia_en_clubs": False, "wikipedia_en_cups": True} or {x["source_id"]: sw for x, sw in m} == {"wikipedia_en_clubs": True, "wikipedia_en_cups": False}
    two = [c("wikipedia_en_cups", "a", "b", 1, 0, None), c("wikipedia_en_cups", "b", "a", 0, 1, None)]
    assert len(reconcile.groups_split(two)) == 2 and len(reconcile.groups_split([*two, c("wikipedia_en_clubs", "a", "b", 1, 0, day)])) == 2          # two legs
    assert len(reconcile.groups_split([c("wikipedia_en_clubs", "a", "b", 1, 0, day), c("wikipedia_en_cups", "b", "a", 0, 2, None)])) == 2


def test_a_reserve_side_known_by_a_link_never_answers_to_a_name():
    assert clubs.known("Q12217")["tm"] == "6767" and "Q12217" not in clubs.load() and clubs.known(None) == {}
    assert clubs.resolve("Real Madrid Castilla", "Spain", 1980)[0] != "Q12217"


def test_a_second_team_linked_to_the_article_of_the_club_is_not_the_club():
    assert clubs.second("FC St. Pauli", "FC St. Pauli II") and clubs.second("FC Bayern München", "Bayern München Amat.")
    assert not any(clubs.second(a, n) for a, n in (("VfB Stuttgart II", "VfB Stuttgart II"), (None, "VfB Stuttgart II"), ("Willem II (club)", "Willem II"), ("FC St. Pauli", "St. Pauli")))
    assert german_articles.reserve("FC Bayern München", "Bayern München Amat.") == "FC Bayern München II"


def test_the_names_of_a_womens_side_are_told_from_those_of_men():
    assert all(clubs.WOMEN.search(x) for x in ("Arsenal W.F.C.", "OL Lyonnes", "VfL Wolfsburg (women)", "FC Barcelona Femení", "Football Club Féminin Juvisy Essonne"))
    assert not any(clubs.WOMEN.search(x) for x in ("Wolverhampton Wanderers F.C.", "Olympique lyonnais", "Olympique de Marseille", "AFC Wimbledon", "W Connection F.C."))


def test_two_clubs_that_play_on_the_same_day_are_never_joined(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": i, "anchor": a} for i, a in (("fc andorra", "transfermarkt"), ("andorra cf", "wikidata"), *((x, "transfermarkt") for x in "abcd"))])
    right = [("wikipedia_es_cups", str(n), "andorra cf", x, 1, n, f"1990-10-0{n}", "none", []) for n, x in enumerate("abc", 1)]
    wrong = [("wikipedia_en_cups", str(n), "fc andorra", x, 1, n, f"1990-10-0{n}", "none", []) for n, x in enumerate("abc", 1)]
    fill(con, *right, *wrong)
    con.execute("begin")
    assert reconcile.by_opponent(con) == 1                                                      # nobody has both: one club under two items
    con.execute("rollback")
    con.execute("begin")
    con.execute("insert into claim.match by name select * replace ('9' as key, 'fc andorra' as home_id, 'd' as away_id, date '1990-10-09' as date) from claim.match where source_id = 'wikipedia_es_cups' and key = '1'")
    assert reconcile.by_opponent(con) == 1                                                      # two links for one club in one article
    con.execute("rollback")
    con.execute("insert into claim.match by name select * replace ('9' as key, 'fc andorra' as home_id, 'd' as away_id) from claim.match where source_id = 'wikipedia_es_cups' and key = '1'")
    assert reconcile.by_opponent(con) == 0


def test_a_small_namesake_does_not_take_the_matches_of_the_known_club():
    assert clubs.resolve("RCD Español", "Spain")[0] == clubs.resolve("Espanol", None)[0] == "Q8780" and clubs.resolve("Oviedo", "Spain", 1950)[0] == "Q271574"
    assert clubs.resolve("Astur CF", "Spain")[0] == "Q2292703"


def test_the_spanish_super_cup_of_january_closes_the_season():
    e = cup_articles.edition
    assert e("2022 Supercopa de España") == ("ESP.SC", 2021) and e("2018 Supercopa de España") == ("ESP.SC", 2018) and romance_cups.edition("es", "Supercopa de España 2020") == ("ESP.SC", 2019)
    assert club_articles.OUT.search("Supercopa de Cataluña") and not club_articles.OUT.search("Supercopa de España")


def test_a_match_of_the_second_team_is_not_given_to_the_club(con):
    store.bulk(con, "team", [{"team_id": i, "kind": "club", "name": n, "anchor": a} for i, n, a in (("jena", "Carl Zeiss Jena", "transfermarkt"), ("jena ii", "Carl Zeiss Jena II", "name"), ("bayern", "Bayern", "transfermarkt"))])
    fill(con, ("wikipedia_en_clubs", "1", "jena", "bayern", 0, 2, "1993-08-25", "none", []), ("wikipedia_de", "1", "jena ii", "bayern", 0, 2, "1993-08-25", "none", []))
    reconcile.by_day(con)
    assert {r[0] for r in con.execute("select home_id from claim.match").fetchall()} == {"jena ii"}


# ---- honest completeness (directive of the owner, §14) ------------------------------------------------------------------
def eleven(con, source, key, side, names):
    con.executemany("insert into claim.lineup(source_id, key, side, person_id, name, role, used) values (?, ?, ?, ?, ?, 'start', true)", [(source, key, side, p, p) for p in names])


def flags(con, *domains):
    coverage.run(con)
    return con.execute(f"select {', '.join(domains)} from fact").fetchone()


def test_one_assist_does_not_make_the_assists_complete(con):
    fill(con, ("transfermarkt", "1", "h", "a", 2, 0, "1970-10-01", "complete", [(0, "a", ""), (0, "b", "")]))
    con.execute("update claim.goal set assist_id = 'c' where n = 1")
    reconcile.run(con)
    assert flags(con, "assists", "assists_some") == (False, True)
    con.execute("update claim.goal set assist_id = 'd' where n = 2")
    assert flags(con, "assists", "assists_some") == (True, True)


def test_line_ups_are_eleven_different_men_a_side_and_nobody_on_both(con):
    fill(con, ("transfermarkt", "1", "h", "a", 0, 0, "1970-10-01", "complete", []))
    con.execute("update claim.match set lineup_told = 'complete'")
    eleven(con, "transfermarkt", "1", 0, [f"h{i}" for i in range(12)])
    eleven(con, "transfermarkt", "1", 1, [f"a{i}" for i in range(10)])
    reconcile.run(con)
    assert flags(con, "lineups", "lineup_one_side") == (False, False)                                  # 22 rows, but 12 and 10
    con.execute("update claim.lineup set side = 1 where person_id = 'h11'")
    assert flags(con, "lineups", "lineup_one_side") == (True, True)
    con.execute("update claim.lineup set person_id = 'h1' where person_id = 'h11'")                    # the same man on both sides
    assert flags(con, "lineups", "lineup_one_side") == (False, False)
    assert reconcile.one_place(con) == 1 and flags(con, "lineups", "lineup_identity") == (True, False)   # two men with one name: the elevens are whole, one identity is open


def test_a_fact_is_publishable_only_when_an_open_source_says_it(con):
    fill(con, ("transfermarkt", "1", "h", "a", 1, 0, "1970-10-01", "complete", [(0, "x", "")]), ("mufc_dataset", "1", "h", "a", 1, 0, "1970-10-01", "complete", [(0, "x", "")]))
    con.execute("update source set verdict = 'verify_only' where source_id = 'mufc_dataset'")
    con.execute("update claim.match set referee = 'Bianchi', attendance = 1000 where source_id = 'mufc_dataset'")
    reconcile.run(con)
    assert flags(con, "p_result", "p_date", "referee", "p_referee", "attendance", "p_attendance", "scorers", "pub_g") == (True, True, True, False, True, False, True, True)


def test_a_scorer_known_only_by_name_is_complete_but_not_identified(con):
    store.bulk(con, "person", [{"person_id": "x", "name": "Rossi", "anchor": "name"}, {"person_id": "y", "name": "Riva", "anchor": "wikidata"}])
    fill(con, ("transfermarkt", "1", "h", "a", 2, 0, "1970-10-01", "complete", [(0, "x", ""), (0, "y", "")]))
    reconcile.run(con)
    assert flags(con, "scorers", "scorer_identity") == (True, False)


def test_a_club_plays_only_its_own_seasons(con, monkeypatch):
    store.bulk(con, "team", [{"team_id": "heir", "kind": "club", "name": "Heir", "qid": "Q1", "anchor": "wikidata"}, {"team_id": "o", "kind": "club", "name": "Other", "anchor": "name"}])
    fill(con, ("transfermarkt", "1", "heir", "o", 1, 0, "1970-10-01", "none", []))
    monkeypatch.setattr(clubs, "spells", lambda: {"Q1": [{"item": "Q1", "comp": "", "y0": 1900, "y1": 1980, "name": "", "club": "Q2", "relation": "successor", "reason": "x"}]})
    assert reconcile.spells(con, store.Register(con)) == 1
    old = con.execute("select home_id from claim.match").fetchone()[0]
    assert old != "heir" and con.execute("select qid from team where team_id = ?", [old]).fetchone() == ("Q2",) and con.execute("select count(*) from claim.match").fetchone() == (1,)


def test_a_loss_is_seen_edition_by_edition_and_an_exception_covers_only_what_it_says():
    from trivela_data.global_history import parity

    old = {"told: goals|ITA.A|1970/71|x": 10, "told: goals|ITA.A|1971/72|x": 5}
    new = {"told: goals|ITA.A|1970/71|x": 8, "told: goals|ITA.A|1971/72|x": 50}
    assert parity.losses(old, new, {}) == [("told: goals|ITA.A|1970/71|x", 10, 8)]                 # the total grew, the edition did not
    assert parity.losses(old, new, {"told: goals|ITA.A|1970/71|x": (1, "why")}) and not parity.losses(old, new, {"told: goals|ITA.A|1970/71|x": (2, "why")})


def test_the_view_of_a_club_never_calls_closed_what_nobody_counted(con):
    from trivela_data.global_history import club_coverage, club_view

    store.bulk(con, "team", [{"team_id": t, "kind": "club", "name": t, "anchor": "name"} for t in ("h", "a")])
    con.execute("create table participation(comp varchar, season varchar, y integer, level varchar, team_id varchar, name varchar, status varchar)")
    fill(con, ("transfermarkt", "1", "h", "a", 3, 1, "1970-10-01", "complete", [(0, "x", "")] * 3 + [(1, "z", "")]))
    reconcile.run(con)
    coverage.run(con)
    club_coverage.run(con)
    v = club_view.club(con, "h")
    assert v["matches"]["held"] == 1 and v["record"]["state"] == "UNKNOWN" and v["appearances"]["state"] == "AT_LEAST"
    con.execute("insert into participation values ('ITA.A', '1970/71', 1970, 'top', 'h', 'h', 'confirmed')")
    club_coverage.run(con)
    assert club_view.club(con, "h")["record"]["state"] == "AT_LEAST" and club_view.club(con, "h")["matches"]["missing"] == 29


def test_a_page_that_never_answers_is_not_asked_for_ever(monkeypatch, tmp_path):
    from trivela_data.global_history import asromaultras as site

    asked = []
    monkeypatch.setattr(site, "DIR", tmp_path)
    monkeypatch.setattr(site, "TRIED", tmp_path / "tried.json")
    monkeypatch.setattr(site, "FILE", tmp_path / "pins.json")
    monkeypatch.setattr(site.time, "sleep", lambda _s: None)

    def drop(req, timeout):
        asked.append(req.full_url)
        raise OSError("dropped")

    monkeypatch.setattr(site.urllib.request, "urlopen", drop)
    for _ in range(site.ENOUGH + 3):
        site.Reader(log=lambda *_: None).get("7273RomaNapoli.html")
    assert len(asked) == site.ENOUGH


def test_every_reader_of_season_articles_has_both_its_sources_in_the_register():
    import csv

    from trivela_data.global_history.readers.club_articles import SOURCES

    with (store.HERE / "sources.csv").open(encoding="utf-8") as f:
        have = {r["source_id"] for r in csv.DictReader(f)}
    assert {s + x for s in SOURCES.values() for x in ("", "_2")} <= have


def test_a_shoot_out_written_as_the_score_is_not_a_disagreement(con):
    fill(con, ("transfermarkt", "1", "h", "a", 0, 0, "2003-09-23", "complete", []), ("wikipedia_it_clubs_abroad", "1", "h", "a", 1, 4, "2003-09-23", "complete", [(0, "x", "")] + [(1, "y", "")] * 4))
    con.execute("update claim.match set pen_h = 1, pen_a = 4")
    reconcile.run(con)
    assert con.execute("select hs, a_s, score_state from match").fetchone()[:2] == (0, 0) and con.execute("select count(*) from conflict where field = 'score'").fetchone() == (0,)
    stats.install(con)
    assert con.execute("select count(*) from v_goal").fetchone() == (0,)


def test_the_article_of_a_season_belongs_to_the_club_that_wikidata_says():
    from trivela_data.global_history.readers import club_articles

    title = "Olympique Gymnaste Club de Nice 1991-1992"
    assert club_articles.owner("it", "Olympique Gymnaste Club de Nice", {}, title) == "Q185163"
    assert club_articles.owner("it", "Nessuno", {}, "Nessuno 1991-1992") is None


def test_a_welsh_cup_is_not_the_english_league_cup():
    from trivela_data.global_history.readers.club_articles import classify

    assert classify(["Welsh League Cup"], None) is None and classify(["EFL Cup"], None) == "ENG.LC"


def test_a_nameless_twin_joins_the_one_club_of_its_name_and_country(con):
    store.bulk(con, "team", [{"team_id": "real", "kind": "club", "name": "Real Madrid", "country": "Spain", "qid": "Q8682", "anchor": "wikidata"}, {"team_id": "twin", "kind": "club", "name": "Real Madrid", "anchor": "name"},
                             {"team_id": "o", "kind": "club", "name": "Other", "anchor": "name"}, {"team_id": "z", "kind": "club", "name": "Zeta", "anchor": "name"}])
    fill(con, ("transfermarkt", "1", "real", "o", 1, 0, "1970-10-01", "none", []), ("transfermarkt", "2", "twin", "o", 2, 0, "1970-10-08", "none", []))
    con.execute("update claim.match set comp = 'ESP.CUP'")
    assert reconcile.by_name(con) == 1 and con.execute("select count(distinct home_id) from claim.match").fetchone() == (1,)
    con.execute("update claim.match set home_id = 'twin', away_id = 'z', date = '1970-10-01' where key = '2'")      # two matches on one day: two clubs
    assert reconcile.by_name(con) == 0
    con.execute("update claim.match set comp = 'FRA.CUP', date = '1970-10-08' where key = '2'")                    # another country
    assert reconcile.by_name(con) == 0


def test_a_club_with_only_a_number_takes_the_commonest_name_and_a_tie_is_always_broken_the_same_way(con):
    store.bulk(con, "team", [{"team_id": "h", "kind": "club", "name": "tm:46337", "anchor": "transfermarkt"}, {"team_id": "a", "kind": "club", "name": "Known", "anchor": "transfermarkt"}])
    fill(con, ("transfermarkt", "1", "h", "a", 1, 0, "1970-10-01", "none", []), ("transfermarkt", "2", "h", "a", 1, 0, "1970-10-08", "none", []))
    con.execute("update claim.match set home_name = case key when '1' then 'Pineto Calcio' else 'ASD Pineto Calcio' end")
    assert reconcile.named(con) == 1 and con.execute("select name from team order by team_id").fetchall() == [("Known",), ("ASD Pineto Calcio",)]


KREUZ = """== Gruppe Nord ==
{{Fußballtabelle/Kopf}}
{{Fußballtabelle/Zeile|Rang=1|Verein=[[Verein A|Aa]] (M)|S=3|U=0|N=0|ET=5|GT=1|Siegpunkte=2}}
{{Fußballtabelle/Zeile|Rang=2|Verein=[[Verein B|Be]]|S=1|U=1|N=2|ET=3|GT=4|Siegpunkte=2}}
{{Fußballtabelle/Zeile|Rang=3|Verein=[[Verein C|Ce]]|S=0|U=1|N=2|ET=%s|GT=4|Siegpunkte=2}}
%s
|}
%s
{| class="wikitable"
! 1940 !! x !! y !! z
|-
| [[Datei:a.png]] [[Verein A|Aa]] || || 2:1 || +0:0
|-
| [[Verein B|Be]] || 0:1 || || 2:1
|-
| [[Verein C|Ce]] || 0:2 || 0:0 ||
|}
"""


def test_a_grid_of_a_regional_championship_is_proved_by_its_table():
    text = KREUZ % (1, "", "=== Kreuztabelle ===")
    (g,), t = german_leagues.grids(text), german_leagues.tables(text)
    assert g["clubs"] == [("Verein A", "Aa"), ("Verein B", "Be"), ("Verein C", "Ce")] and len(g["cells"]) == 6
    assert g["cells"][0, 2] == ("+", 0, 0) and g["cells"][1, 0] == (None, 0, 1)                      # a win given without a score keeps its mark
    assert german_leagues.proof(g, t) == ({0, 1, 2}, set())
    assert german_leagues.proof(g, german_leagues.tables(KREUZ % (9, "", ""))) == ({0, 1}, set())       # two of three add up: the grid holds, the third club is not proved
    assert german_leagues.proof(g, [[(a, n, [*v[:3], v[3] + 1, v[4]]) for a, n, v in t[0]]]) == (set(), set())
    assert not german_leagues.grids(KREUZ % (1, "", "=== Aufstiegsrunde ==="))                        # promotion is not the league


def test_the_results_of_a_club_that_withdrew_are_annulled():
    (g,) = german_leagues.grids(KREUZ % (1, "", "=== Kreuztabelle ==="))
    table = [("Verein A", "Aa", [2, 0, 0, 3, 1]), ("Verein B", "Be", [0, 0, 2, 1, 3]), ("Verein C", "Ce", [0, 0, 0, 0, 0])]
    assert german_leagues.proof(g, [table]) == ({0, 1}, {2})
