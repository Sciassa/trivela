"""The men's European Championships 1960–2004 (M04): perimeter, goals and scores, names of the day, identities, the
platform entries and the candidate questions (gen_europei: not part of the published packs yet)."""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from trivela_data import euro_history as eh
from trivela_data import gen_europei, generate, wc_history
from trivela_data.gen_lists import ASTA_RANGE, DECINA_RANGE
from trivela_data.platform import ids, licensing, pipeline, registry
from trivela_data.platform.adapters.static import StaticFiles, static_adapters

ONLY_1968 = {1968: eh.EDITIONS[1968]}
RESULTS = """date,home_team,away_team,home_score,away_score,tournament,city,country,neutral
1967-10-07,Italy,Switzerland,1,0,UEFA Euro qualification,Cagliari,Italy,FALSE
1968-06-01,Italy,Austria,0,0,Friendly,Rome,Italy,FALSE
1968-06-05,England,Yugoslavia,0,1,UEFA Euro,Florence,Italy,TRUE
1968-06-05,Italy,Russia,0,0,UEFA Euro,Naples,Italy,FALSE
1968-06-08,England,Russia,2,0,UEFA Euro,Rome,Italy,TRUE
1968-06-08,Italy,Yugoslavia,1,1,UEFA Euro,Rome,Italy,FALSE
1968-06-10,Italy,Yugoslavia,2,0,UEFA Euro,Rome,Italy,FALSE
"""
GOALS = """date,home_team,away_team,team,scorer,minute,own_goal,penalty,assist
1967-10-07,Italy,Switzerland,Italy,Mario Rossi,10,FALSE,FALSE,NA
1968-06-05,England,Yugoslavia,Yugoslavia,Dragan Džajić,86,FALSE,FALSE,NA
1968-06-08,England,Russia,England,Bobby Charlton,39,FALSE,FALSE,NA
1968-06-08,England,Russia,England,Geoff Hurst,63,FALSE,FALSE,NA
1968-06-08,Italy,Yugoslavia,Yugoslavia,Dragan Džajić,39,FALSE,FALSE,NA
1968-06-08,Italy,Yugoslavia,Italy,Angelo Domenghini,80,FALSE,FALSE,NA
1968-06-10,Italy,Yugoslavia,Italy,Gigi Riva,12,FALSE,FALSE,NA
1968-06-10,Italy,Yugoslavia,Italy,Pietro Anastasi,31,FALSE,FALSE,NA
"""
OPENFOOTBALL = """= Euro 1968

▪ Semi-finals
June 5
  18:00      Italy   v Soviet Union   0-0 a.e.t.   @ Naples
             # Italy won on coin toss
  21:15     Yugoslavia   v England   1-0       @ Florence
                    (Džajić 86')

▪ Third place play-off
June 8
  15:00   England    v Soviet Union  2-0     @ Rome
                   (B. Charlton 39' Hurst 63')

▪ Final
June 8
  21:15    Italy   v Yugoslavia   1-1 a.e.t.   @ Rome
                   (Domenghini 80'; Džajić 39')
▪ Final, Replay
June 10
  21:15   Italy   v Yugoslavia   2-0      @ Rome
                   (Riva 12' Anastasi 31')
"""


def texts(**change) -> dict:
    """The 1968 edition as the two sources give it; `change` replaces one input."""
    t = {"results": RESULTS, "goals": GOALS, "of": OPENFOOTBALL, "readme": f"{eh.MEN} and so on", "licence": "CC0 1.0 Universal"} | change
    return {"ir": {"results.csv": t["results"], "goalscorers.csv": t["goals"], "shootouts.csv": "date,home_team,away_team,winner,first_shooter\n",
                   "former_names.csv": "current,former,start_date,end_date\nRussia,Soviet Union,1924-11-16,1991-11-13\n",
                   "README.md": t["readme"], "LICENSE": t["licence"]}, "of": {1968: t["of"]}}


def build(known: dict | None = None, **change) -> dict:
    return eh.build(texts(**change), known or {}, ONLY_1968)


# ---- the build -------------------------------------------------------------------------------------------------------
def test_an_edition_is_read_with_its_replay_and_the_names_of_its_day():
    d = build()
    assert eh.counts(d)["matches"] == 5 and eh.counts(d)["goals"] == 7
    semi = next(m for m in d["matches"] if m["city"] == "Naples")
    assert (semi["home"], semi["away"], semi["toss"], semi["winner"], semi["pens"]) == ("Italy", "Soviet Union", "Italy", "Italy", None)
    finals = [m for m in d["matches"] if m["stage"] == "final"]
    assert [(m["replay"], m["winner"]) for m in finals] == [(False, None), (True, "Italy")]
    assert d["editions"][0]["winner"] == "Italy" and d["editions"][0]["runner_up"] == "Yugoslavia"
    assert {m["check"]["goals"] for m in d["matches"]} == {"ok"}


def test_the_build_is_reproducible():
    assert json.dumps(build()) == json.dumps(build())


def test_only_the_listed_editions_enter():
    friendly = build()
    assert not any(m["date"] in ("1968-06-01", "1967-10-07") for m in friendly["matches"])
    with pytest.raises(eh.OutOfPerimeter):                      # one match more than the format of that edition
        build(results=RESULTS + "1968-06-09,Italy,England,1,0,UEFA Euro,Rome,Italy,FALSE\n")
    with pytest.raises(eh.OutOfPerimeter):                      # a team that did not take part
        build(results=RESULTS.replace("1968-06-08,England,Russia", "1968-06-08,Wales,Russia"))
    with pytest.raises(eh.OutOfPerimeter):                      # a match between two listed editions (whole build)
        eh.build(texts(results=RESULTS + "1970-06-09,Italy,England,1,0,UEFA Euro,Rome,Italy,FALSE\n"), {})


def test_men_only_and_the_licence_are_read_from_the_source():
    with pytest.raises(eh.OutOfPerimeter):
        build(readme="International football results")
    with pytest.raises(eh.SourceError):
        build(licence="All rights reserved")


def test_goals_that_do_not_add_up_stop_the_build():
    with pytest.raises(eh.SourceError, match="do not add up"):
        build(goals=GOALS.replace("1968-06-10,Italy,Yugoslavia,Italy,Pietro Anastasi,31,FALSE,FALSE,NA\n", ""))


def test_a_score_the_other_source_does_not_have_stops_the_build():
    with pytest.raises(eh.SourceError):
        build(of=OPENFOOTBALL.replace("Yugoslavia   2-0", "Yugoslavia   3-0"))


def test_another_scorer_in_the_other_source_is_a_conflict_and_a_minute_a_detail():
    d = build(of=OPENFOOTBALL.replace("Hurst 63'", "Greaves 63'"))
    m = next(m for m in d["matches"] if m["stage"] == "third-place match")
    assert m["check"]["goals"] == "conflict"
    d = build(of=OPENFOOTBALL.replace("Hurst 63'", "Hurst 68'"))
    m = next(m for m in d["matches"] if m["stage"] == "third-place match")
    assert m["check"]["goals"] == "detail"


def test_a_conflict_feeds_no_question_on_the_scorers():
    d = build(of=OPENFOOTBALL.replace("Hurst 63'", "Greaves 63'"))
    out = gen_europei.Europei(None, d).run()
    assert not any("Hurst" in json.dumps(it, ensure_ascii=False) for it in out["tiro_secco"])
    assert out["asta"] == [] and out["dischetto"] == []


@pytest.mark.parametrize(("team", "date", "name"), [
    ("Russia", "1988-06-25", "Soviet Union"), ("Russia", "1992-06-12", "CIS"), ("Russia", "1996-06-11", "Russia"),
    ("Germany", "1988-06-10", "West Germany"), ("Germany", "1992-06-12", "Germany"),
    ("Serbia", "2000-06-13", "FR Yugoslavia")])
def test_a_team_has_the_name_of_its_day(team, date, name):
    former = [{"current": "Russia", "former": "Soviet Union", "start_date": "1924-11-16", "end_date": "1991-11-13"},
              {"current": "Russia", "former": "CIS", "start_date": "1992-01-25", "end_date": "1992-06-18"},
              {"current": "Serbia", "former": "FR Yugoslavia", "start_date": "1994-12-23", "end_date": "2003-02-03"}]
    assert eh.day_name(team, date, former) == name


# ---- identities ------------------------------------------------------------------------------------------------------
def person(years, dob="1944-11-07", amb=(), src="wc_history") -> dict:
    return {"years": set(years), "dob": dob, "amb": list(amb), "src": src}


def test_a_link_needs_the_same_name_the_same_national_team_and_a_possible_age():
    known = {("gigi riva", "Italy"): {"x:p:riva": person([1970, 1974])}}
    r = eh.link("Gigi Riva", "Italy", [1968], known)
    assert r["id"] == "x:p:riva" and r["link_basis"] == "same_name_same_national_team:wc_history" and r["link_years"] == [1970, 1974]
    for name, team, year, kn in (
            ("Gigi Riva", "Switzerland", 1968, known),                                                       # another national team
            ("Luigi Riva", "Italy", 1968, known),                                                            # another name
            ("Gigi Riva", "Italy", 1996, known),                                                             # too far in time
            ("Gigi Riva", "Italy", 1968, {("gigi riva", "Italy"): {"x:p:r": person([1970], "1954-11-07")}}),  # thirteen years old
            ("Gigi Riva", "Italy", 1968, {("gigi riva", "Italy"): {"x:p:r": person([1970], None)}})):         # no date of birth
        r = eh.link(name, team, [year], kn)
        assert r["link_basis"] == "new" and r["id"].startswith("x:p:") and r["id"] not in ("x:p:riva", "x:p:r")


def test_two_candidates_are_ambiguous_and_one_word_is_not_a_full_name():
    two = {("mario rossi", "Italy"): {"x:p:a": person([1970]), "x:p:b": person([1966], "1940-01-01")}}
    assert eh.link("Mario Rossi", "Italy", [1968], two)["amb"] == ["homonym_same_team"]
    one = {("maniche", "Portugal"): {"tm:p:1": person([2006], "1977-11-11")}}
    r = eh.link("Maniche", "Portugal", [2004], one)
    assert r["link_basis"] == "new" and r["link_candidates"] == ["tm:p:1"]
    both = {("pauleta", "Portugal"): {"tm:p:1": person([2002, 2006], "1973-04-28")}}
    assert eh.link("Pauleta", "Portugal", [2004], both)["id"] == "tm:p:1"


# ---- the committed file ----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def data():
    return eh.load()


def test_the_committed_file_has_the_counts_of_the_source(data):
    c = eh.counts(data)
    assert (c["editions"], c["matches"], c["goals"], c["own_goals"], c["shootouts"]) == (12, 173, 426, 5, 11)
    assert Counter(m["year"] for m in data["matches"]) == {1960: 4, 1964: 4, 1968: 5, 1972: 4, 1976: 4, 1980: 14, 1984: 15, 1988: 15,
                                                           1992: 15, 1996: 31, 2000: 31, 2004: 31}
    assert data["about"]["commit"] == eh.COMMIT and data["about"]["rounds_and_control"]["commit"] == eh.OF_COMMIT
    assert data["licence"].startswith("CC0 1.0") and data["about"]["men_only"] == eh.MEN
    assert all(re.fullmatch(r"[0-9a-f]{64}", x) for x in data["about"]["files"].values())


def test_every_match_is_in_a_listed_edition_and_none_is_there_twice(data):
    assert len({m["id"] for m in data["matches"]}) == len({(m["date"], m["home"], m["away"]) for m in data["matches"]}) == 173
    for m in data["matches"]:
        e = eh.EDITIONS[m["year"]]
        assert e["days"][0] <= m["date"] <= e["days"][1] and {m["home"], m["away"]} <= set(e["teams"]) and m["country"] in e["hosts"]
    for y, rounds in eh.ROUNDS.items():
        assert Counter(m["stage"] for m in data["matches"] if m["year"] == y) == rounds


def test_goals_add_up_to_the_score_and_a_shootout_is_apart(data):
    by = Counter((g["m"], g["team"]) for g in data["goals"])
    for m in data["matches"]:
        assert (by[(m["id"], m["home"])], by[(m["id"], m["away"])]) == (m["hs"], m["as"]), m["id"]
        if m["pens"]:
            assert m["hs"] == m["as"] and m["winner"] == (m["home"] if m["pens"][0] > m["pens"][1] else m["away"])
        assert m["check"]["score"] == "ok" and m["check"]["goals"] in ("ok", "detail", "tally")
    assert not any(p["disagreements"] for p in data["about"]["scorers_control"]["pages"].values())


def test_the_winners(data):
    assert [e["winner"] for e in data["editions"]] == ["Soviet Union", "Spain", "Italy", "West Germany", "Czechoslovakia", "West Germany",
                                                       "France", "Netherlands", "Denmark", "Germany", "France", "Greece"]


def test_the_links_of_the_committed_file_are_backed_by_the_same_national_team(data):
    known = eh.known_people()
    for pid, p in data["people"].items():
        if p["link_basis"] == "new":
            assert not pid.startswith("tm:p:"), pid
            continue
        teams = eh.SAME_TEAM.get(p["nat"], (p["nat"],))
        assert any(pid in known.get((eh.norm(p["name"]), t), {}) for t in teams), (pid, p)


# ---- registry, licences, silver --------------------------------------------------------------------------------------
def test_the_file_is_registered_with_its_licence():
    assert licensing.REPO_STATIC["euro_history.json"]["licence"] == "CC0 1.0"
    for sid in ("international_results", "openfootball_euro"):
        s = registry.SOURCES[sid]
        assert s.licence == "CC0 1.0" and s.redistribution == "open" and s.mirror_public and s.status == "production"
        assert s.datasets == ("data/static/euro_history.json",) and not s.gold_domains
        assert sid in licensing.BRONZE_EXCLUDED
        assert [a.files for a in static_adapters() if a.source_id == sid] == [("euro_history.json",)]
    assert {a.source_id for a in static_adapters() if a.loads_silver} == {"wikidata_static", "fjelstul_worldcup", "wikipedia_it_clubs",
                                                                              "international_results"}


@pytest.fixture(scope="module")
def silver(tmp_path_factory):
    con = pipeline.connect(tmp_path_factory.mktemp("wh") / "w.duckdb")
    ad = StaticFiles("international_results", ("euro_history.json",))
    counts = [ad.load_silver(con, eh.PUBLIC.parent, "v1", "t") for _ in range(2)][-1]        # loading twice changes nothing
    yield con, counts
    con.close()


def test_the_matches_and_the_goals_enter_silver_once(silver, data):
    con, counts = silver
    assert counts["matches"] == 173 and counts["match_events"] == 426 and counts["trophies"] == 24

    def q(sql: str) -> int:
        return con.execute(sql).fetchone()[0]

    assert q("select count(*) from silver.matches where record_status = 'complete'") == 173
    assert q("select count(distinct match_id) from silver.matches") == 173 and q("select count(*) from silver.match_events") == 426
    assert q("select count(*) from silver.match_events where description = 'own goal'") == 5
    assert q("select count(*) from silver.lineups") == 0, "the source has no line-ups"
    comp = ids.canonical_id("competition", "transfermarkt", "EURO")
    assert q(f"select count(*) from silver.matches where competition_id <> '{comp}'") == 0
    assert q("select count(*) from silver.matches where result_note like 'pens %'") == 11
    assert not con.execute("""select canonical_entity_id from meta.entity_external_ids where mapping_status = 'anchor'
                              group by all having count(*) > 1""").fetchall()


def test_teams_and_players_reuse_the_canonical_ids_only_with_evidence(silver, data):
    con, _ = silver
    link = {e: (c, s) for e, c, s in con.execute("""select external_id, canonical_entity_id, mapping_status
        from meta.entity_external_ids where entity_type in ('team', 'player')""").fetchall()}
    assert link["West Germany"] == (ids.canonical_id("team", "fjelstul", "West Germany"), "candidate")
    assert link["FR Yugoslavia"] == (ids.canonical_id("team", "international_results", "FR Yugoslavia"), "anchor")
    assert len({link[n][0] for n in ("Germany", "West Germany", "Soviet Union", "CIS", "Russia", "Yugoslavia", "FR Yugoslavia")}) == 7
    wc = wc_history.load()["people"]
    for pid in {g["p"] for g in data["goals"]}:
        cid, st = link[pid]
        if pid.startswith("tm:p:"):
            assert (cid, st) == (ids.canonical_id("player", "transfermarkt", pid[5:]), "candidate")
        elif pid in wc:
            assert (cid, st) == (ids.canonical_id("player", "fjelstul", wc[pid]["fid"]), "candidate")
        else:
            assert st == "anchor"


def test_another_edition_in_the_file_is_refused(tmp_path, data):
    bad = json.loads(json.dumps(data))
    bad["matches"][0]["year"] = 2008
    (tmp_path / "euro_history.json").write_text(json.dumps(bad), encoding="utf-8")
    con = pipeline.connect(tmp_path / "w.duckdb")
    with pytest.raises(ValueError, match="outside the men's editions"):
        StaticFiles("international_results", ("euro_history.json",)).load_silver(con, tmp_path, "v1", "t")
    con.close()


# ---- the candidate questions -----------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def out(data):
    g = gen_europei.Europei(None, data)
    return g, g.run()


def test_the_same_input_gives_the_same_questions(data, out):
    assert json.dumps(gen_europei.Europei(None, data).run(), sort_keys=True) == json.dumps(out[1], sort_keys=True)


def test_every_question_is_an_eu_question_on_the_listed_editions(out):
    seen = set()
    for game, items in out[1].items():
        assert items, game
        for it in items:
            assert it["generator"].startswith("eu_") and "comp:EURO" in it["entities"]
            assert 1960 <= it["yearMin"] <= it["yearMax"] <= 2004
            assert [s["family"] for s in it["sources"]] == ["international_results", "openfootball"]
            assert it["id"] not in seen
            seen.add(it["id"])


def test_one_fact_is_one_question(out):
    packs = out[1]
    for game, field in (("asta", "members"), ("decina", "members"), ("dischetto", "ranking")):
        keys = [tuple(sorted((m["id"], m.get("value")) for m in it[field])) for it in packs[game]]
        assert len(keys) == len(set(keys)), game
        assert len({it["title"] for it in packs[game]}) == len(packs[game]), "one title, one set of answers"
    assert max(Counter((it["question"], it["options"][it["correct"]]) for it in packs["tiro_secco"]).values()) == 1

    def who(it: dict) -> str:
        return next(e for e in it["entities"] if e.startswith(("x:p:", "tm:p:")))

    asked = {(who(it), it["script"].split(":")[0]) for it in packs["tiro_secco"] if it["generator"].startswith(("eu_marcatore", "eu_finale_gol"))}
    for it in packs["tiro_secco"]:
        if it["generator"] == "eu_vittima":                     # the same goal is not asked twice from two sides
            assert (who(it), it["script"].split(": ")[1].rstrip(".")) not in asked


def test_the_questions_are_not_in_the_published_packs(out):
    published = {it["id"] for g in out[1] for it in json.loads((generate.PACKS_OUT / "games" / f"{g}.json").read_text(encoding="utf-8"))
                 if not it["generator"].startswith("eu_")}
    assert not published & {it["id"] for items in out[1].values() for it in items}


def test_the_options_are_four_and_no_wrong_one_is_right(data, out):
    g, packs = out
    goals = {(m["id"], g.name(x["p"])) for m in data["matches"] for x in g.goals[m["id"]]}
    byid = {(gen_europei.it_name(m["home"]) + "-" + gen_europei.it_name(m["away"]), m["year"], m["replay"]): m for m in data["matches"]}
    n = 0
    for it in packs["tiro_secco"]:
        assert len(it["options"]) == len(set(it["options"])) == 4, it["question"]
        if not it["generator"].startswith(("eu_marcatore", "eu_finale_gol")):
            continue
        title = next(t for (t, y, _) in byid if y == it["yearMin"] and re.search(rf"(in|, ) ?{re.escape(t)}[,?]", it["question"]))
        ms = [m for (t, y, rep), m in byid.items() if t == title and y == it["yearMin"]
              and (len({r for (tt, yy, r) in byid if (tt, yy) == (t, y)}) == 1 or rep == ("ripetizione" in it["question"]))]
        assert ms, it["question"]
        for i, o in enumerate(it["options"]):
            scored = any((m["id"], o) in goals for m in ms)
            assert scored == (i == it["correct"]), (it["question"], o)
        n += 1
    assert n > 50


def test_an_own_goal_and_a_shootout_are_never_a_goal_of_a_player(data, out):
    _, packs = out
    real = Counter(x["p"] for x in data["goals"] if not x["own"])
    rk = next(it for it in packs["dischetto"] if (it["yearMin"], it["yearMax"]) == (1960, 1988))
    span = Counter(x["p"] for x in data["goals"] if not x["own"] and int(x["m"][:4]) <= 1988)
    assert all(r["value"] == span[r["id"]] <= real[r["id"]] for r in rk["ranking"])
    only_own = {x["p"] for x in data["goals"] if x["own"]} - set(real)
    assert only_own
    for it in packs["asta"]:
        assert not only_own & {m["id"] for m in it["members"]}
        assert "autogol e rigori della serie finale esclusi" in it["description"]


def test_a_ranking_keeps_the_ties_and_declares_its_window(out):
    for it in out[1]["dischetto"]:
        assert f"{it['yearMin']}–{it['yearMax']}" in it["title"] and f"{it['yearMin']}–{it['yearMax']}" in it["definition"]
        v = [r["value"] for r in it["ranking"]]
        assert v == sorted(v, reverse=True) and len(v) >= 10
        for a, b in zip(it["ranking"], it["ranking"][1:]):
            assert (a["rank"] == b["rank"]) == (a["value"] == b["value"])


def test_lists_fit_their_games_and_declare_the_window(out):
    for game, (lo, hi) in (("asta", ASTA_RANGE), ("decina", DECINA_RANGE)):
        for it in out[1][game]:
            assert lo <= len(it["members"]) <= hi and str(it["yearMin"]) in it["description"] and str(it["yearMax"]) in it["description"]
            assert not {m["name"] for m in it["members"]} & gen_europei.OTHER_NAME


def test_no_question_joins_two_states(data, out):
    """West Germany and Germany, the Soviet Union and Russia, the two Yugoslavias: a list counts one team only."""
    _, packs = out
    for it in packs["asta"]:
        m = re.match(r"Marcatori (?:della Germania Ovest|della Germania|dell'Unione Sovietica|della Russia|della Jugoslavia):", it["title"])
        if m:
            years = {"della Germania Ovest": (1972, 1988), "della Germania": (1992, 2004), "dell'Unione Sovietica": (1960, 1988),
                     "della Russia": (1996, 2004), "della Jugoslavia": (1960, 1984)}[m.group(0)[10:-1]]
            assert years[0] <= it["yearMin"] and it["yearMax"] <= years[1], it["title"]


def test_nobody_ambiguous_is_an_answer(data):
    d = json.loads(json.dumps(data))
    top = next(p for p, x in d["people"].items() if x["name"] == "Michel Platini")
    d["people"][top]["amb"] = ["homonym"]
    for items in gen_europei.Europei(None, d).run().values():
        for it in items:
            assert top not in {m["id"] for m in it.get("members", [])} | {r["id"] for r in it.get("ranking", [])}
            assert it.get("options", [""])[it.get("correct", 0)] != "Michel Platini"


def test_every_family_gives_way_to_those_that_came_before_it():
    """The index of names: a man only the Euros bring never takes a key of anybody already there, whoever brought him."""
    ents = json.loads((generate.PACKS_OUT / "entities.json").read_text(encoding="utf-8"))
    came: dict[str, int] = {}
    for f in sorted((generate.PACKS_OUT / "games").glob("*.json")):
        items = json.loads(f.read_text(encoding="utf-8"))
        for n in range(len(generate.LATER) + 1):
            who: dict[str, str] = {}
            generate.collect_ids([it for it in items if generate.later(it) == n], who)
            for i in who:
                came[i] = min(n, came.get(i, n))
    last = len(generate.LATER)
    new = [e for e in ents if came.get(e["id"], 0) == last]
    taken = {k for e in ents if came.get(e["id"], 0) != last for k in generate.index_keys(e)}
    assert new and not any(generate.index_keys(e) & taken for e in new if e["id"].startswith("x:p:"))
