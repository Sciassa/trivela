"""PR 38, the Euros from Wikipedia without losses: approved questions first under the caps of a pack (approved.py),
the fall-backs that tie a source player to Transfermarkt (only one candidate of the same country), the stoppage-time
rule of the named scorers and the two shapes of the Wikipedia pages that the parser must read."""

from __future__ import annotations

from trivela_data import generate, intl, wp_euro


# ---- approved questions first in the caps (generate.cap) ------------------------------------------------------------
def items(gen: str, n: int, fame0: int = 100) -> list[dict]:
    return [{"id": f"{gen}{k:02d}", "generator": gen, "fame": fame0 - k} for k in range(n)]


def test_cap_keeps_approved_questions_before_more_famous_new_ones(monkeypatch):
    pool = items("a", 6) + items("b", 6)
    monkeypatch.setattr(generate, "APPROVED", frozenset({"a05", "b04"}))       # the least famous, but approved
    kept = {it["id"] for it in generate.cap(pool, 4)}
    assert {"a05", "b04"} <= kept and len(kept) == 4


def test_cap_output_order_does_not_depend_on_what_is_approved(monkeypatch):
    pool = items("a", 6) + items("b", 6)
    monkeypatch.setattr(generate, "APPROVED", frozenset({"a05", "b04"}))
    first = generate.cap(pool, 4)
    monkeypatch.setattr(generate, "APPROVED", frozenset(it["id"] for it in first))  # after «baseline --accept»
    again = generate.cap(pool, 4)
    assert [it["id"] for it in again] == [it["id"] for it in first]                   # gen(B') = P'
    monkeypatch.setattr(generate, "APPROVED", frozenset())
    assert [it["id"] for it in generate.cap(first, 4)] == [it["id"] for it in first]   # plain round-robin order


def test_cap_with_a_share_keeps_the_approved_ones_of_a_kind(monkeypatch):
    pool = items("a", 10) + items("b", 10)
    monkeypatch.setattr(generate, "APPROVED", frozenset({"a09"}))
    kept = {it["id"] for it in generate.cap(pool, 10, share=0.3)}
    assert "a09" in kept and sum(i.startswith("a") for i in kept) <= 3


def test_cap_without_approved_questions_is_the_old_cap(monkeypatch):
    monkeypatch.setattr(generate, "APPROVED", frozenset())
    pool = items("a", 5) + items("b", 2)
    assert [it["id"] for it in generate.cap(pool, 5)] == ["a00", "b00", "a01", "b01", "a02"]


# ---- tying a source player to Transfermarkt (intl.build) ------------------------------------------------------------
class FakeTM:
    def __init__(self, players: dict[int, dict], goals=()):
        self.players, self._goals, self.intl_named = players, list(goals), set()

    def games(self, where):
        return [{"date": "2016-06-10", "gid": 7, "home": 1, "away": 2, "hname": "Switzerland", "aname": "Albania"}]

    def club(self, cid, name):
        return name

    def pid(self, pid):
        return f"tm:p:{pid}"

    def known(self, pid):
        return int(pid) in self.players

    def q(self, sql, gid):
        return self._goals


def _build(monkeypatch, tm: FakeTM, home: list[tuple[str, str]], src_goals=None):
    lu = [{"name": n, "dob": d, "num": k + 1, "pos": "", "start": k < 11} for k, (n, d) in enumerate(home)]
    other = [{"name": f"Other {k}", "dob": "1990-01-01", "num": k + 1, "pos": "", "start": True} for k in range(11)]
    match = {"src": "euro", "comp": "EURO", "year": 2016, "date": "2016-06-10", "stage": "group",
             "home": "Switzerland", "away": "Albania", "lineups": {"home": lu, "away": other}}
    monkeypatch.setattr(intl, "load_sources", lambda: [match])
    monkeypatch.setattr(intl, "source_goals", lambda: src_goals or {})
    monkeypatch.setattr(intl, "file_hashes", dict)
    monkeypatch.setattr(intl, "euro_pages", dict)
    d = intl.build(tm)
    return [p["id"] for p in d["matches"][0]["lineups"]["home"]], d


FILL = [(f"Filler {k}", "1991-02-02") for k in range(10)]


def test_a_birth_date_off_by_days_ties_only_the_one_player_of_that_country_with_that_surname(monkeypatch):
    tm = FakeTM({1: {"name": "Yann Sommer", "dob": "1988-12-17", "nat": "Switzerland"},
                 2: {"name": "Other Sommer", "dob": "1988-12-20", "nat": "Germany"}})
    ids, _ = _build(monkeypatch, tm, [("Yann Sommer", "1988-12-07")] + FILL)
    assert ids[0] == "tm:p:1"


def test_two_candidates_within_the_month_tie_nobody(monkeypatch):
    tm = FakeTM({1: {"name": "Yann Sommer", "dob": "1988-12-17", "nat": "Switzerland"},
                 2: {"name": "Luca Sommer", "dob": "1988-12-20", "nat": "Switzerland"}})
    ids, d = _build(monkeypatch, tm, [("Yann Sommer", "1988-12-07")] + FILL)
    assert ids[0].startswith("x:p:") and ids[0] in d["people"]


def test_a_transliterated_surname_ties_on_the_same_day_and_country_only(monkeypatch):
    tm = FakeTM({1: {"name": "Artem Gusev", "dob": "1993-01-01", "nat": "Switzerland"},
                 2: {"name": "Artem Gusev", "dob": "1993-01-01", "nat": "Ukraine"}})
    ids, _ = _build(monkeypatch, tm, [("Artem Husiev", "1993-01-01")] + FILL)
    assert ids[0] == "tm:p:1"
    tm = FakeTM({1: {"name": "Marco Rossi", "dob": "1993-01-01", "nat": "Switzerland"}})
    ids, _ = _build(monkeypatch, tm, [("Artem Husiev", "1993-01-01")] + FILL)
    assert ids[0].startswith("x:p:")                       # a different surname is never the same person


def test_a_stoppage_time_goal_names_the_scorer_only_when_the_minute_does_not_match(monkeypatch):
    key = ("EURO", "2016-06-10", "Switzerland", "Albania")
    tm = FakeTM({}, goals=[(90, 1, 99)])                   # Transfermarkt files a 90+3 goal at 90
    _, d = _build(monkeypatch, tm, FILL + [("Nobody", "1990-01-01")],
                  {key: [(93, "Switzerland", "Ivan Vastic", "1969-09-29")]})
    assert d["tm_names"]["99"]["name"] == "Ivan Vastic"
    tm = FakeTM({}, goals=[(90, 1, 99)])
    _, d = _build(monkeypatch, tm, FILL + [("Nobody", "1990-01-01")],
                  {key: [(90, "Switzerland", "A Exact", "1980-01-01"), (93, "Switzerland", "B Late", "1980-01-02")]})
    assert d["tm_names"]["99"]["name"] == "A Exact"        # the exact minute wins, the stoppage rule is a fall-back
    tm = FakeTM({}, goals=[(60, 1, 99)])
    _, d = _build(monkeypatch, tm, FILL + [("Nobody", "1990-01-01")], {key: [(70, "Switzerland", "Far", "1980-01-01")]})
    assert "99" not in d["tm_names"]                       # not a stoppage minute: no guess


# ---- the shapes of the pages ---------------------------------------------------------------------------------------
def test_managers_closes_a_side_like_manager():
    rows = "\n".join(f"|DF ||'''{n}''' ||[[P{n}]]" for n in range(1, 12))
    block = f"{rows}\n|colspan=3|'''Managers:'''\n|-\n|colspan=3|[[A]]<br>[[B]]\n{rows}\n|colspan=3|'''Manager:'''\n"
    sides = wp_euro.parse_lineups(block)
    assert len(sides) == 2 and all(len(s["starters"]) == 11 for s in sides)


def test_sortname_with_a_disambiguation_links_the_right_article():
    sq = ("===Romania===\n{{nat fs g start}}\n"
          "{{nat fs g player|no=10|pos=MF|name={{sortname|Nicolae|Stanciu|dab=footballer}}|age={{birth date and age2|df=y|2016|6|10|1993|5|7}}}}\n"
          "{{nat fs g player|no=9|pos=FW|name={{sortname|Denis|Alibec|Denis Alibec (footballer)}}|age={{birth date and age2|df=y|2016|6|10|1991|1|5}}}}\n"
          "{{nat fs g player|no=8|pos=MF|name={{sortname|Mihai|Pintilii}}|age={{birth date and age2|df=y|2016|6|10|1984|11|9}}}}\n"
          "{{nat fs end}}\n")
    got = {p["num"]: (p["link"], p["dob"], p["pos"]) for p in wp_euro.parse_squads(sq)["Romania"]}
    assert got[10] == ("Nicolae Stanciu (footballer)", "1993-05-07", "MF")
    assert got[9][0] == "Denis Alibec (footballer)" and got[8][0] == "Mihai Pintilii"
