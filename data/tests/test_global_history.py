"""The rules of the global history (docs/history): formats, identity, one row per real match, honest states of coverage."""

from __future__ import annotations

from datetime import date

import pytest

from trivela_data.global_history import build, clubs, comps, coverage, openligadb, people, reconcile, stats, store
from trivela_data.global_history.clubs import core, norm
from trivela_data.global_history.readers import (
    club_articles,
    cup_articles,
    england,
    finals,
    italy_before,
    itwiki_seasons,
    league_grids,
    openfootball,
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
