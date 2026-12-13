"""Euro line-ups from Wikipedia (PR 38): the parser on a small page, its refusals, the pinned revisions, the public
file and the end of bokamosho98 as a source; the required checks of main on the candidate's pull request."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trivela_data import intl_store, wp_euro
from trivela_data.platform import licensing, prchecks, registry

STATIC = Path(__file__).resolve().parents[1] / "static"

LINEUP = """|GK ||'''1''' ||[[Iker Casillas]] ([[Captain (association football)|c]])
|-
""" + "\n".join(f"|DF ||'''{n}''' ||[[Player {n}]]" for n in range(2, 12)) + """
|-
|colspan=3|'''Substitutions:'''
|-
|FW ||'''12'''||[[Player 12]] || || {{subon|60}}
|-
|GK ||'''13'''||[[Player 13]]
|-
|colspan=3|'''Manager:'''
|-
|colspan=3|[[Coach]]
|}"""


def box(team1="ESP", team2="GER", goals1="*[[Player 9|Nine]] {{goal|45+2|pen.|80}}", goals2="*[[Player 3|Three]] {{goal|10|o.g.}}"):
    return f"""<section begin=final />{{{{Football box
|date={{{{Start date|2008|6|29|df=y}}}}
|team1={{{{fb-rt|{team1}}}}}
|score=1–0
|team2={{{{fb|{team2}}}}}
|goals1=
{goals1}
|goals2=
{goals2}
|stadium=[[Ernst-Happel-Stadion]]
}}}}<section end=final />
{{| width="100%"
{LINEUP}
{LINEUP}
"""


def squad(team: str, names: list[int]) -> str:
    rows = "\n".join(
        f"{{{{nat fs g player|no={n}|pos={'GK' if n in (1, 13) else 'DF'}|name=[[{'Iker Casillas' if n == 1 else f'Player {n}'}]]"
        f"|age={{{{birth date and age2|df=y|2008|6|7|1980|1|{n}}}}}|caps=1|club=[[X]]}}}}" for n in names)
    return f"==Group==\n==={team}===\n{{{{nat fs g start}}}}\n{rows}\n{{{{nat fs end}}}}\n"


def test_a_match_page_gives_starters_used_substitutes_and_goals_without_own_goals():
    (m,) = wp_euro.parse_matches(box())
    assert m["date"] == "2008-06-29" and m["codes"] == ("ESP", "GER")
    home = m["sides"][0]
    assert len(home["starters"]) == 11 and home["starters"][0]["link"] == "Iker Casillas"
    assert [(p["link"], p["on"]) for p in home["subs"]] == [("Player 12", True), ("Player 13", False)]
    assert m["goals"][0] == [("Player 9", 47, False), ("Player 9", 80, False)]       # 45+2 -> 47
    assert m["goals"][1] == [("Player 3", 10, True)]                                 # own goal, flagged


def _pages(monkeypatch, texts: dict[str, str]):
    pages = {t: {"revid": k, "sha256": wp_euro.digest(v)} for k, (t, v) in enumerate(texts.items())}
    by_rev = {pages[t]["revid"]: v for t, v in texts.items()}
    monkeypatch.setattr(wp_euro, "page", lambda revid, sha256=None: by_rev[revid])
    monkeypatch.setattr(wp_euro, "titles", lambda y: list(texts))
    return pages


def test_a_tournament_takes_number_position_and_birth_date_from_the_squads_never_unused_substitutes(monkeypatch):
    sq = squad("Spain", list(range(1, 14))) + squad("Germany", list(range(1, 14)))
    pages = _pages(monkeypatch, {"UEFA Euro 2008 final": box(), "UEFA Euro 2008 squads": sq})
    (m,), goals = wp_euro.tournament(2008, pages)
    assert m["stage"] == "final" and (m["home"], m["away"]) == ("Spain", "Germany")
    home = m["lineups"]["home"]
    assert sum(p["start"] for p in home) == 11 and len(home) == 12                   # the unused no. 13 is left out
    assert home[0] == {"name": "Iker Casillas", "dob": "1980-01-01", "num": 1, "pos": "Goalkeeper", "start": True}
    assert goals[("EURO", "2008-06-29", "Spain", "Germany")] == [(47, "Spain", "Player 9", "1980-01-09"),
                                                                (80, "Spain", "Player 9", "1980-01-09")]


@pytest.mark.parametrize("change, why", [
    (lambda s: s.replace("[[Player 12]] || || {{subon|60}}", "[[Somebody Else]] || || {{subon|60}}"), "non è nella rosa"),
    (lambda s: s.replace("|DF ||'''5''' ||[[Player 5]]", "|DF ||'''55''' ||[[Player 5]]"), "numero 55"),
    (lambda s: s.replace("|DF ||'''11''' ||[[Player 11]]", ""), "10 titolari"),
])
def test_a_page_that_does_not_add_up_is_refused(monkeypatch, change, why):
    sq = squad("Spain", list(range(1, 14))) + squad("Germany", list(range(1, 14)))
    pages = _pages(monkeypatch, {"UEFA Euro 2008 final": change(box()), "UEFA Euro 2008 squads": sq})
    with pytest.raises(wp_euro.SourceError, match=why):
        wp_euro.tournament(2008, pages)


def test_a_revision_whose_text_changed_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(wp_euro, "CACHE", tmp_path)
    (tmp_path / "7.txt").write_text("text", encoding="utf-8")
    assert wp_euro.page(7, wp_euro.digest("text")) == "text"
    with pytest.raises(RuntimeError, match="not the recorded one"):
        wp_euro.page(7, wp_euro.digest("other text"))


# ---- the public file ------------------------------------------------------------------------------------------------
def test_the_line_ups_file_holds_world_cups_and_euros_with_their_licence_and_pinned_versions():
    d = json.loads((STATIC / "intl_lineups.json").read_text(encoding="utf-8"))
    assert {m["src"] for m in d["matches"]} == {"wc", "euro"}
    assert "CC BY-SA 4.0" in d["licence"] and "Fjelstul" in d["licence"] and "Wikipedia" in d["licence"]
    assert len(d["about"]["wc"]["files"]) == 4 and d["about"]["wc"]["commit"]
    pages = d["about"]["euro"]["pages"]
    assert set(pages) == {t for y in wp_euro.YEARS for t in wp_euro.titles(y)}
    assert all(isinstance(v["revid"], int) and len(v["sha256"]) == 64 for v in pages.values())
    euros = [m for m in d["matches"] if m["src"] == "euro"]
    assert len(euros) == 215 and all(m["gid"] for m in euros)                         # every Euro game, tied to Transfermarkt
    assert all(sum(p["start"] for p in lu) == 11 for m in euros for lu in m["lineups"].values())
    assert all(v.get("src") in ("wc", "euro") for v in d["tm_names"].values())


def test_bokamosho98_is_no_longer_a_source_anywhere():
    assert "uefa_euro_bokamosho98" not in registry.SOURCES
    src = registry.SOURCES["wikipedia_euro"]
    assert src.licence == "CC BY-SA 4.0" and src.kind == "repo_static" and src.mirror_public
    assert "bokamosho" not in (STATIC / "intl_lineups.json").read_text(encoding="utf-8").lower()
    games = Path(__file__).resolve().parents[2] / "apps" / "web" / "public" / "data"
    assert not [p.name for p in games.rglob("*.json") if "bokamosho" in p.read_text(encoding="utf-8").lower()]
    assert "Wikipedia" in licensing.REPO_STATIC["intl_lineups.json"]["provenance"]


def test_the_transfermarkt_layer_rebuilding_the_file_sees_only_its_world_cups(tmp_path, monkeypatch):
    f = tmp_path / "l.json"
    f.write_text(json.dumps({"tm_names": {"1": {"name": "A", "src": "wc"}, "2": {"name": "B", "src": "euro"}},
                             "about": {}, "people": {"x:p:a": {}, "x:p:b": {}},
                             "matches": [{"src": "wc", "lineups": {"home": [{"id": "x:p:a"}]}},
                                         {"src": "euro", "lineups": {"home": [{"id": "x:p:b"}]}}]}))
    monkeypatch.setattr(intl_store, "PUBLIC", f)
    assert len(intl_store.load()["matches"]) == 2
    monkeypatch.setenv(intl_store.SCOPE_ENV, "wc")
    d = intl_store.load()
    assert [m["src"] for m in d["matches"]] == ["wc"] and list(d["tm_names"]) == ["1"] and list(d["people"]) == ["x:p:a"]


# ---- the required checks of main on the candidate's pull request (prchecks.py) ------------------------------------
class FakeGitHub:
    """Check runs that appear over time on one commit, and the rules of main."""

    def __init__(self, timeline: list[list[dict]], rules=None):
        self.timeline, self.calls, self.rules = timeline, 0, rules

    def _json(self, method, path, body=None):
        if path.startswith("rules/branches/"):
            return self.rules if self.rules is not None else []
        if path.startswith("commits/"):
            runs = self.timeline[min(self.calls, len(self.timeline) - 1)]
            self.calls += 1
            return {"check_runs": runs}
        raise AssertionError(path)


def run(name, status="completed", conclusion="success", app=15368, rid=1, sha="sha"):
    return {"id": rid, "head_sha": sha, "name": name, "status": status, "conclusion": conclusion if status == "completed" else None,
            "app": {"id": app}, "html_url": f"https://x/{name}"}


RULES = [{"type": "required_status_checks", "parameters": {"required_status_checks": [
    {"context": "web", "integration_id": 15368}, {"context": "data", "integration_id": 15368},
    {"context": "verify", "integration_id": 15368}]}}]


def _wait(api, **kw):
    t = [0.0]
    return prchecks.wait(api, "sha", poll_s=30, sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0], **kw)


def test_the_dispatched_checks_satisfy_the_rules_of_main_once_they_finish():
    api = FakeGitHub([[], [run("web", "in_progress")],
                      [run("web"), run("data"), run("verify", "in_progress")],
                      [run("web"), run("data"), run("verify"), run("candidate", conclusion="skipped")]], RULES)
    res = _wait(api)
    assert res["missing"] == [] and res["pending"] == [] and res["conclusions"] == {"data": "success", "verify": "success", "web": "success"}
    assert prchecks.verdict(res, allow_failed=False)[0] == 0


def test_a_required_check_that_never_starts_fails_the_candidate_job():
    api = FakeGitHub([[run("web"), run("data")]], RULES)          # verify never dispatched
    res = _wait(api, appear_s=600)
    code, text = prchecks.verdict(res, allow_failed=True)
    assert res["missing"] == ["verify"] and code == 1 and "NON PARTITO" in text


def test_a_check_from_another_app_does_not_count():
    api = FakeGitHub([[run("web"), run("data"), run("verify", app=999)]], RULES)
    assert _wait(api, appear_s=60)["missing"] == ["verify"]


def test_a_failed_check_is_reported_and_tolerated_only_when_the_candidate_asks_for_motivations():
    api = FakeGitHub([[run("web"), run("data", conclusion="failure"), run("verify")]], RULES)
    res = _wait(api)
    assert prchecks.verdict(res, allow_failed=False)[0] == 1
    assert prchecks.verdict(res, allow_failed=True)[0] == 0


def test_without_readable_rules_the_three_checks_of_main_are_required():
    assert [n for n, _ in prchecks.required_checks(FakeGitHub([[]], None))] == ["web", "data", "verify"]


def test_a_skipped_or_neutral_required_check_verified_nothing_and_fails_even_when_failures_are_allowed():
    for c in ("skipped", "neutral", "cancelled", "timed_out", "action_required"):
        api = FakeGitHub([[run("web"), run("data"), run("verify", conclusion=c)]], RULES)
        res = _wait(api)
        code, text = prchecks.verdict(res, allow_failed=True)
        assert code == 1 and "senza verificare nulla" in text, c


def test_a_check_run_of_another_commit_is_not_read_as_the_verdict_of_the_head():
    api = FakeGitHub([[run("web"), run("data"), run("verify", sha="older")]], RULES)
    assert _wait(api, appear_s=60)["missing"] == ["verify"]


def test_checks_of_a_superseded_head_are_not_the_verdict_of_the_pull_request():
    res = {"required": ["web"], "missing": [], "pending": [], "conclusions": {"web": "success"}, "urls": {},
           "head_moved": "newer"}
    assert prchecks.verdict(res, allow_failed=True)[0] == 1
