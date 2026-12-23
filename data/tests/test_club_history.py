"""The Italian clubs match by match (M03, SPEC §0.17): what a goal is, whose it is, when a total may be asked."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from trivela_data import gen_storia, generate
from trivela_data.history import audit, build, clubs, comps, facts, parse, silver, store, wiki
from trivela_data.paths import ROOT
from trivela_data.platform import licensing, registry


def side(field: str):
    goals, issues = parse.scorers(field)
    return [(g["text"], g["m"], g.get("x"), "p" if g.get("pen") else "o" if g.get("og") else "") for g in goals], issues


# ---- reading a score sheet -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("field, want", [
    ("[[Rodolfo Volk|Volk]] {{Goal|12||80|rig.}}", [("Volk", 12, None, ""), ("Volk", 80, None, "p")]),
    ("{{Goal|45'+1|rig.}} [[Alessio Cerci|Cerci]]", [("Cerci", 45, 1, "p")]),
    ("[[Careca]] {{Goal|44, 90}}", [("Careca", 44, None, ""), ("Careca", 90, None, "")]),
    ("[[Aldo Bini|Bini]] {{Goal|69 rig.}}", [("Bini", 69, None, "p")]),
    ("[[Aldo Bini|Bini]] {{Goal|9}} [[Carlo Doni|Doni]] {{Goal|53}}", [("Bini", 9, None, ""), ("Doni", 53, None, "")]),
    ("{{Goal|30||64}} [[Aldo Bini|Bini]] {{Goal|69}} [[Carlo Doni|Doni]]", [("Bini", 30, None, ""), ("Bini", 64, None, ""), ("Doni", 69, None, "")]),
    ("[[Aldo Bini|Bini]] {{Goal|10}} (rig.)", [("Bini", 10, None, "p")]),
    ("[[Aldo Bini|Bini]] ([[autogol|aut.]]) {{Goal|54}}", [("Bini", 54, None, "o")]),
    ("{{Goal|52}} [[Aldo Bini|Bini]] (rig.)", [("Bini", 52, None, "p")]),
    ("{{Goal|57}}\n[[Aldo Bini|Bini]]", [("Bini", 57, None, "")]),
    ("[[Aldo Bini|Bini]] {{Goal}}", [("Bini", None, None, "")]),
    ("[[Aldo Bini|Bini]]", [("Bini", None, None, "")]),
    ("5' e 62' Vialli, 18' rig. Pari", [("Vialli", 5, None, ""), ("Vialli", 62, None, ""), ("Pari", 18, None, "p")]),
    ("{{Goal|6}} [[Aldo Bini|Bini]]{{efn|Per altre fonti di [[C D]] {{cita|x}}}}", [("Bini", 6, None, "")]),
    ("<s>{{Goal|19}} [[Aldo Bini|Bini]]</s>", []),
])
def test_goals_are_read_one_by_one(field, want):
    assert side(field) == (want, [])


@pytest.mark.parametrize("field", ["{{Goal|85}}", "{{Goal|65|Fava}}", "{{Goal|4}} [[Aldo Bini|Bini]] {{Goal|89}}", "Vittoria 2-0 a tavolino"])
def test_a_line_that_leaves_a_doubt_is_reported_never_guessed(field):
    assert side(field)[1]


def test_an_awarded_match_is_known_even_when_the_note_is_a_template():
    text = "{{Incontro di club|Squadra 1=A|Squadra 2=B|Punteggio 1=3|Punteggio 2=0|Giornomese=19 settembre|Anno=2020|Note={{tavolino}}}}"
    m = parse.matches(text)[0]
    assert m["awarded"] and build.told(m) == "awarded"


# ---- one match, two accounts -----------------------------------------------------------------------------------------
KNOWN = {"Mario Rossi": {"q": "Q1", "dob": "1950-01-01"}, "Luca Bianchi": {"q": "Q2", "dob": "1950-01-01"},
         "Paolo Verdi (attore)": {"q": "Q9", "dob": "1890-01-01"}}


def rec(club, goals, score=(1, 0), **kw):
    r = {"season": "1970-1971", "comp": "IT1", "round": "1ª giornata", "date": "1970-10-01", "home": "Roma", "away": "Lazio", "hk": "roma", "ak": "lazio",
         "score": list(score), "issues": [], "side_issues": [0, 0], "club": club, "page": f"{club}:1970-1971", "n": 0}
    side = lambda i: [{"who": w, "text": (w or t).split()[-1], "m": m, "k": f"{('roma', 'lazio')[i]}:1970-1971"} for j, w, t, m in goals if j == i]  # noqa: E731
    return r | {"goals": [side(0), side(1)]} | kw


def test_two_articles_are_one_match_and_a_disagreement_stays_written():
    people = build.People(KNOWN)
    same = build.merge([rec("lazio", [(0, "Mario Rossi", "", 10)]), rec("roma", [(0, "Mario Rossi", "", 11)])], people)
    assert (same["st"], same["gs"], len(same["g"])) == ("2", "2", 1)
    clash = build.merge([rec("lazio", [(0, "Mario Rossi", "", 10)]), rec("roma", [(0, "Luca Bianchi", "", 10)])], people)
    assert clash["gs"] == "x" and clash["g"][0][1] == "Q1" and clash["g2"][0][1] == "Q2"
    assert not any(ok for _, ok, _ in facts.goals(clash))


def test_two_goals_in_one_minute_are_two_goals():
    m = build.merge([rec("roma", [(0, "Mario Rossi", "", 10), (0, "Mario Rossi", "", 10)], (2, 0))], build.People(KNOWN))
    assert m["gs"] == "1" and len(m["g"]) == 2


def test_the_goals_of_an_awarded_match_never_count():
    m = build.merge([rec("roma", [(0, "Mario Rossi", "", 10)], (0, 2), awarded=1)], build.People(KNOWN))
    assert m["gs"] == "a"


def test_a_link_to_a_man_of_another_age_is_only_a_name():
    assert build.People(KNOWN).pid({"who": "Paolo Verdi (attore)", "text": "Verdi", "k": "roma:1970-1971"}, "") == "n:roma:1970-1971:verdi"


def test_a_bare_name_joins_the_squad_only_when_one_man_fits(monkeypatch):
    monkeypatch.setattr(wiki, "text", lambda ref: "")
    recs = [rec("roma", [(0, "Mario Rossi", "", 10), (0, None, "Rossi", 20), (0, None, "Neri", 30)], (3, 0))]
    p = build.People(KNOWN)
    p.enroll(recs, {})
    assert p.same == {"n:roma:1970-1971:rossi": "Q1"}
    two = build.People(KNOWN | {"Aldo Rossi": {"q": "Q3", "dob": "1949-01-01"}})
    two.enroll([rec("roma", [(0, "Mario Rossi", "", 10), (0, "Aldo Rossi", "", 15), (0, None, "Rossi", 20)], (3, 0))], {})
    assert two.same == {}


# ---- the file --------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def data():
    return facts.load()


@pytest.fixture(scope="module")
def totals(data):
    return facts.Totals(data)


def test_every_serie_a_season_has_exactly_the_matches_of_its_format(data, totals):
    for y in range(1929, 2026):
        n = facts.SERIE_A_SIZE.get(y)
        assert totals.matches[(y, "IT1")] == (n * (n - 1) if n else 0), y
    met = Counter((m["s"], m["hk"], m["ak"]) for m in data["matches"] if m["c"] == "IT1")
    assert max(met.values()) == 1                                       # each side at home once against each other
    assert len({m["id"] for m in data["matches"]}) == len(data["matches"])


def test_goals_add_up_to_the_score_wherever_the_match_is_complete(data):
    for m in data["matches"]:
        if m["gs"] in "12t":
            assert [sum(g[0] == i for g in m["g"]) for i in (0, 1)] == m["sc"], m["id"]


def test_men_only_known_clubs_and_licence(data):
    silver.check_men(data)
    assert set(data["pages"]) <= set(clubs.BY_KEY)
    assert data["about"]["licence"].startswith("CC BY-SA 4.0") and data["about"]["attribution"]
    assert licensing.REPO_STATIC["club_history.json"]["licence"] == "CC BY-SA 4.0"
    assert registry.SOURCES["wikipedia_it_clubs"].mirror_public and not registry.SOURCES["wikipedia_it_clubs"].gold_domains
    wrong = data | {"links": data["links"] | {"X": {"q": "Q7", "no": "not a man"}}, "people": data["people"] | {"Q7": {"n": "X"}}}
    with pytest.raises(ValueError):
        silver.check_men(wrong)


def test_totti_and_the_scorers_of_roma_counted_goal_by_goal(data, totals):
    """The club's own totals (asroma.com, 21 April 2023; players who had finished) are only what the count is compared with."""
    who = {v["n"]: p for p, v in data["people"].items() if p.startswith("Q")}
    got = Counter()
    for m in data["matches"]:
        if comps.official(m["c"]):
            for g, ok, _ in facts.goals(m):
                if ok and g[4] != "o" and (m["hk"], m["ak"])[g[0]] == "roma":
                    got[g[1]] += 1
    count = {n: got[who[n]] for n in ("Francesco Totti", "Roberto Pruzzo", "Edin Džeko", "Abel Balbo", "Marco Delvecchio", "Dino da Costa")}
    assert count == {"Francesco Totti": 307, "Roberto Pruzzo": 138, "Edin Džeko": 119, "Abel Balbo": 87, "Marco Delvecchio": 83, "Dino da Costa": 79}
    assert totals.total("IT1", 1929, 2025, ("roma",))[who["Francesco Totti"]] == (250, 250)


def test_top_scorers_of_the_season_match_the_roll_of_honour(data, totals):
    """The official top scorers of the league, a list the count never saw."""
    roll = {1949: ("Gunnar Nordahl", 35), 1958: ("Antonio Angelillo", 33), 1969: ("Gigi Riva", 21), 1985: ("Roberto Pruzzo", 19),
            1987: ("Diego Armando Maradona", 15), 1994: ("Gabriel Batistuta", 26), 2005: ("Luca Toni", 31), 2006: ("Francesco Totti", 26),
            2015: ("Gonzalo Higuaín", 36)}
    for y, (name, n) in roll.items():
        p, (lo, hi) = max(totals.total("IT1", y, y).items(), key=lambda kv: kv[1])
        assert (data["people"][p]["n"], lo, hi) == (name, n, n), y


def test_an_open_total_is_an_interval_and_stops_the_ranking():
    settled = facts.Totals.settled
    assert settled({"a": (10, 10), "b": (8, 8), "c": (3, 5)}, 6) == {"a": 10, "b": 8}
    assert settled({"a": (10, 10), "b": (8, 9), "c": (3, 5)}, 6) is None
    assert settled({"a": (10, 10), "c": (3, 7)}, 6) is None


def test_the_table_confirms_or_denies_and_never_gives_a_number(monkeypatch):
    ms = [{"s": "1970-1971", "c": "IT1", "hk": "roma", "ak": "lazio", "gs": "2", "st": "2", "sc": [2, 0], "g": [[0, "Q1", 1, 0, ""], [0, "Q2", 5, 0, ""]]}]
    run = lambda t: audit.make(ms, {"roma": {"1970-1971": {}}}, None, lambda p: p)  # noqa: E731
    for tab, bad in (({"Q1": 1, "Q2": 1}, []), ({"Q1": 2, "Q2": 1}, [["Q1", 1, 2, 0]]), ({"Q1": 0, "Q2": 2}, [["Q1", 1, 0, 0], ["Q2", 1, 2, 0]]),
                     ({"Q1": 0, "Q2": 1}, [])):                         # the last: a table left behind, two accounts agree
        monkeypatch.setattr(audit, "table", lambda *a, t=tab: {"IT1": Counter(t)})
        assert run(tab).get("roma", {}).get("1970-1971", {}).get("IT1", []) == bad, tab


@pytest.mark.skipif(not (ROOT / "cache/history/wp").exists(), reason="needs the cached revisions")
def test_the_file_is_what_its_pinned_revisions_give(data):
    assert store.dumps(store.rebuild(data)) == facts.FILE.read_text(encoding="utf-8")


# ---- the questions ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def asked():
    out = {}
    for f in (ROOT.parent / "apps/web/public/data/games").glob("*.json"):
        out[f.stem] = [it for it in json.loads(f.read_text(encoding="utf-8")) if generate.is_club_history(it)]
    return out


def test_club_history_questions_keep_to_their_allowance_and_say_their_seasons(asked):
    assert {g: len(v) for g, v in asked.items() if v}.keys() == generate.CLUB_HIST_CAPS.keys()
    for g, items in asked.items():
        assert len(items) <= generate.CLUB_HIST_CAPS.get(g, 0)
        for it in items:
            assert "comp:IT1" in it["entities"] and not any(e in ("comp:FIWC", "comp:EURO") for e in it["entities"])
            assert it["sources"] == [gen_storia.SRC] and 1929 <= it["yearMin"] <= it["yearMax"] <= 2025
            text = " ".join(str(it.get(k, "")) for k in ("title", "definition", "description", "question"))
            assert gen_storia.season_it(it["yearMin"]) in text and "Serie A" in text, it["id"]
            assert not any(w in text.lower() for w in ("della storia", "di sempre", "all-time", "tutte le competizioni")), text


def test_every_published_number_is_the_certain_count(asked, totals):
    ids = {}
    s = gen_storia.Storia(None)
    for p, i in s.ids.items():
        ids.setdefault(i, p)
        for alt in s.alts[p]:
            ids.setdefault(alt, p)
    seen = 0
    for it in asked["dischetto"]:
        c = [e for e in it["entities"] if e.startswith(("tm:c:", "x:c:"))]
        if it["generator"] != "st_dis_club" or not c[0].startswith("tm:c:"):
            continue
        club = next(k.key for k in clubs.CLUBS if k.tm == c[0].split(":")[2])
        tot = totals.total("IT1", it["yearMin"], it["yearMax"], (club,))
        for r in it["ranking"]:
            if ids.get(r["id"]):
                assert tot[ids.get(r["id"])] == (r["value"], r["value"]), (it["title"], r)
                seen += 1
        tenth = it["ranking"][-1]["value"]
        assert sum(hi >= tenth for _, hi in tot.values()) == len(it["ranking"]), it["title"]    # no pari merito left out
    assert seen > 100


def test_new_people_never_take_a_name_from_the_index(asked):
    """Whoever only the club history brings gives way to everybody already there; and a man of the index is asked by the
    id he has there (Montella, a manager in the index: his surname alone must be right)."""
    ents = json.loads((ROOT.parent / "apps/web/public/data/entities.json").read_text(encoding="utf-8"))
    mine: dict[str, str] = {}
    other: dict[str, str] = {}
    generate.collect_ids(asked, mine)
    for f in (ROOT.parent / "apps/web/public/data/games").glob("*.json"):
        generate.collect_ids([it for it in json.loads(f.read_text(encoding="utf-8")) if not generate.is_club_history(it)], other)
    new = [e for e in ents if e["id"] in mine and e["id"] not in other and e["id"].startswith("x:p:")]
    ids = {e["id"] for e in new}
    others = set().union(*(generate.index_keys(e) for e in ents if e["id"] in other))
    assert ids and not any(generate.index_keys(e) & others for e in new)
    named = {generate.index_norm(e["name"]): e["id"] for e in ents if e["id"].startswith("tm:m:")}
    lost = {n for i, n in mine.items() if i.startswith("x:p:") and i not in {e["id"] for e in ents} and n in ("Vincenzo Montella", "Roberto Mancini", "Filippo Inzaghi")}
    assert not lost, named
