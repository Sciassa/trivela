"""What the warehouse can tell of any club, the same questions for all: `python -m trivela_data.global_history club "Halifax Town"`.

Every answer carries its perimeter, its window, how complete it is and what is missing: `state` is CLOSED when no match of the window can change
it, AT_LEAST when some fact is still missing, UNKNOWN when all we hold is known but the format of some edition (a cup, a championship by groups)
does not say how many matches to expect. A ranking that is AT_LEAST is a
working view, never a record to publish. A company is never added to its heir: `family=True` adds the seasons of the clubs that
data/history/club_spells.csv ties to it, and says so.
"""

from __future__ import annotations

from . import clubs, comps, stats


def find(con, name: str) -> list[tuple]:
    """(team_id, name, country, item, matches) of the clubs whose name is, or contains, the one asked; the closest and the most played first."""
    return con.execute("""with n as (select team_id, name from team where kind = 'club' union select team_id, name from team_name)
        select t.team_id, t.name, t.country, t.qid, (select count(*) from match m where t.team_id in (m.home_id, m.away_id)) k from team t join (select team_id, max(lower(name) = lower(?)) same from n where contains(lower(name), lower(?)) group by 1) x using (team_id)
        where t.kind = 'club' order by same desc, k desc limit 10""", [name, name]).fetchall()


def family(con, team: str) -> list[str]:
    q = con.execute("select qid from team where team_id = ?", [team]).fetchone()[0]
    items = {q} | {r["club"] for r in clubs.spells().get(q, ()) if r["relation"] != "error"} | {i for i, rs in clubs.spells().items() if any(r["club"] == q and r["relation"] != "error" for r in rs)}
    return [t for (t,) in con.execute("select team_id from team where kind = 'club' and (team_id = ? or qid in (select unnest(?))) order by team_id", [team, sorted(x for x in items if x)]).fetchall()]


def club(con, team: str, comp: list[str] | None = None, top: int = 10, with_family: bool = False) -> dict:
    """The record of a club in the given competitions (all those of the programme when none is given)."""
    stats.install(con)
    ids = family(con, team) if with_family else [team]
    cs = comp or sorted(comps.BY_CODE)
    a = [ids, cs]
    q = lambda sql, *more: con.execute(sql, [*a, *more]).fetchall()
    own = "from club_match c join match m using (match_id) where c.team_id in (select unnest(?)) and c.comp in (select unnest(?)) and m.status = 'played'"
    played, res, sc, xi, y0, y1 = q(f"select count(*), count(*) filter (where result), count(*) filter (where scorers_own), count(*) filter (where xi_own), min(c.y), max(c.y) {own}")[0]
    exp, missing = q(f"select sum(expected), sum(missing) from club_season where team_id in (select unnest(?)) and comp in (select unnest(?)) and y <= {comps.LAST}")[0]
    nexp = q(f"""select count(*) from (select distinct c.team_id, c.comp, c.y {own}) p left join (select team_id, comp, y, max(expected) e from club_season group by all) s using (team_id, comp, y) where s.e is null""")[0][0]
    state = lambda have: "AT_LEAST" if have < played or missing else "UNKNOWN" if nexp or not played else "CLOSED"
    goals = "case when c.home then m.hs else m.a_s end f, case when c.home then m.a_s else m.hs end a"
    return {
        "club": con.execute("select name from team where team_id = ?", [team]).fetchone()[0], "companies": len(ids), "competitions": cs if comp else "tutte quelle del programma", "window": (y0, y1),
        "matches": {"held": played, "expected": exp and int(exp), "editions_without_an_expected_number": nexp, "missing": int(missing or 0)},
        "record": {"state": state(res), "by_competition": q(f"select comp, count(*), count(*) filter (where f > a), count(*) filter (where f = a), count(*) filter (where f < a), sum(f), sum(a) from (select c.comp, {goals} {own} and c.result) group by 1 order by 2 desc")},
        "biggest_wins": {"state": state(res), "rows": q(f"select f - a d, f, a, date, season, comp, o.name from (select {goals}, m.date, m.season, c.comp, c.opp_id {own} and c.result) x join team o on o.team_id = x.opp_id where f > a order by d desc, f desc, season limit ?", top)},
        "opponents": {"state": state(played), "rows": q(f"select o.name, count(*) n from (select c.opp_id {own}) x join team o on o.team_id = x.opp_id group by o.team_id, o.name order by n desc, o.name limit ?", top)},
        "scorers": {"state": state(sc), "matches_with_every_scorer": sc, "rows": q("""select p.name, sum(goals) g, min(season), max(season), rank() over (order by sum(goals) desc) r from v_scored v join person p using (person_id)
            where team_id in (select unnest(?)) and comp in (select unnest(?)) group by v.person_id, p.name order by g desc, p.name limit ?""", top)},
        "appearances": {"state": state(xi), "matches_with_the_eleven": xi, "rows": q("""select p.name, count(distinct match_id) n, min(season), max(season) from v_app v join person p using (person_id)
            where team_id in (select unnest(?)) and comp in (select unnest(?)) group by v.person_id, p.name order by n desc, p.name limit ?""", top)},
        "coaches": q(f"""select coach, count(*) n, min(season), max(season) from (select coalesce(any_value(case when x.home_id = c.team_id then x.coach_h else x.coach_a end), '') coach, any_value(m.season) season
            {own.replace('where', 'join claim.match x on x.match_id = m.match_id where', 1)} group by c.match_id) where coach <> '' group by 1 order by n desc, 1 limit ?""", top),
        "sources": q(f"select s, count(*) n from (select unnest(string_split(f.srcs, ' ')) s {own.replace('where', 'join fact f using (match_id) where', 1)}) group by 1 order by n desc"),
    }


def show(con, name: str, comp: list[str] | None = None, with_family: bool = False) -> None:
    hits = find(con, name)
    if not hits:
        print("nessun club con questo nome")
        return
    for t in hits[:5]:
        print(" · ".join(str(x) for x in t[1:]))
    print()
    for k, v in club(con, hits[0][0], comp, with_family=with_family).items():
        if isinstance(v, dict) and ("rows" in v or "by_competition" in v):
            rows = v.pop("rows", None) or v.pop("by_competition", None) or []
            print(f"{k}: {v}")
            for r in rows:
                print("   ", *("–" if x is None else x for x in r))
        else:
            print(f"{k}: {v}")
