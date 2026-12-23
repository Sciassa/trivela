"""Statistics computed from the facts: definitions, never copied totals (docs/history/HISTORICAL_DATA_MODEL.md, «Viste»).

Every view reads the claim chosen for its match (`goal_source`, `lineup_source`), so a goal is counted once however many sources tell it.

- v_goal       goals of played matches whose score is not disputed. `sure` is true when the scorers of the match add up to its score and no
               other source gives that player's goal to somebody else; the goals of an incomplete match are real goals, but the match may hide others.
- v_scored     goals of a player for a team in an edition: own goals and shoot-outs excluded, awarded matches excluded.
- v_gap        matches of a team in an edition whose scorers are not all known, with the goals that have no name: a total of that
               team and edition is «at least», until the gap is 0.
- v_app        a player on the pitch, from complete line-ups only (starter, or substitute who came on).
- v_control    goals counted here against the season table of the club article (an aggregate of the source, used only as a check).

Ties keep the same rank. A ranking may be published only when its window has no gap that could change it: that is what `total()` tells.
"""

from __future__ import annotations

from .comps import BY_CODE

LOWER = ("ITX.IT2", "ITX.IT3")                             # lower divisions played by the clubs of the programme

VIEWS = """
create or replace view v_goal as
    select m.match_id, m.comp, m.season, m.y, m.date, g.n, case when g.side = 0 then c.home_id else c.away_id end team_id, g.person_id, g.name, g.minute, g.kind, m.goal_state = 'complete' and not exists (select 1 from contested x where x.match_id = m.match_id and x.person_id = g.person_id and x.counted) sure
    from match m join claim.goal g on g.source_id || '|' || g.key = m.goal_source join claim.match c on c.source_id = g.source_id and c.key = g.key
    where m.status = 'played' and m.score_state <> 'conflict';
create or replace view v_scored as
    select person_id, team_id, comp, season, y, count(*) goals, count(*) filter (where kind = 'p') pens, count(*) filter (where sure) sure_goals
    from v_goal where person_id is not null and kind is distinct from 'o' group by all;
create or replace view v_gap as
    with t as (select match_id, comp, season, y, goal_state, home_id team_id, hs f from match where status = 'played'
               union all select match_id, comp, season, y, goal_state, away_id, a_s from match where status = 'played'),
         k as (select match_id, team_id, count(person_id) n from v_goal group by all)
    select team_id, comp, season, y, count(*) matches, count(*) filter (where f is null or f > coalesce(k.n, 0)) open_matches, sum(greatest(coalesce(f, 0) - coalesce(k.n, 0), 0)) nameless
    from t left join k using (match_id, team_id) group by all;
create or replace view v_app as
    with full_side as (select source_id, key, side from claim.lineup where role = 'start' group by all having count(*) = 11)
    select m.match_id, m.comp, m.season, m.y, case when l.side = 0 then c.home_id else c.away_id end team_id, l.person_id, l.role
    from match m join claim.lineup l on l.source_id || '|' || l.key = m.lineup_source join claim.match c on c.source_id = l.source_id and c.key = l.key
         join full_side f on f.source_id = l.source_id and f.key = l.key and f.side = l.side
    where m.status = 'played' and (l.role = 'start' or l.used);
create or replace view v_control as
    select s.comp, s.season, s.team_id, s.person_id, s.name, s.goals told, coalesce(g.goals, 0) counted, coalesce(p.open_matches, 0) open_matches, s.apps
    from claim.season_player s left join v_scored g using (comp, season, team_id, person_id) left join v_gap p using (comp, season, team_id) where s.goals is not null;
"""


def install(con) -> None:
    con.execute(VIEWS)


def total(con, person: str, comps: list[str] | None = None, team: str | None = None) -> dict:
    """{goals, sure, elsewhere (goals that another full list gives him and ours does not), open_matches, nameless, from, to, editions}: the goals counted and what could still be missing: the open matches of the
    clubs and editions where the player scored or is known to have been (season table or line-up)."""
    where, args = "", []
    comps = comps or [*sorted(BY_CODE), *LOWER]                   # the competitions of the programme: no friendlies, war or minor tournaments
    if comps:
        where += f" and comp in ({','.join('?' * len(comps))})"
        args += comps
    if team:
        where += " and team_id = ?"
        args.append(team)
    goals, a, b, sure = con.execute(f"select coalesce(sum(goals), 0), min(season), max(season), coalesce(sum(sure_goals), 0) from v_scored where person_id = ? {where}", [person, *args]).fetchall()[0]
    gap = con.execute(f"""with e as (select distinct team_id, comp, season from (select team_id, comp, season, person_id from v_scored union all select team_id, comp, season, person_id from claim.season_player
        where apps > 0 union all select team_id, comp, season, person_id from v_app) where person_id = ? {where})
        select coalesce(sum(open_matches), 0), coalesce(sum(nameless), 0), count(*) from v_gap join e using (team_id, comp, season)""", [person, *args]).fetchall()[0]
    more = con.execute(f"""select coalesce(sum(n), 0) from (select match_id, max(goals) n from contested where person_id = ? and not counted group by 1) join match m using (match_id)
        where m.status = 'played'{where.replace(' and team_id = ?', ' and ? in (m.home_id, m.away_id)')}""", [person, *args]).fetchall()[0][0]
    return {"elsewhere": int(more), "goals": int(goals), "sure": int(sure), "open_matches": int(gap[0]), "nameless": int(gap[1]), "from": a, "to": b, "editions": gap[2]}


def appearances(con, person: str, comps: list[str] | None = None, team: str | None = None) -> dict:
    """{lineups, tables}: from the line-ups (only sides with their eleven starters) and from the season tables: two different measures, never added."""
    where, args = "", []
    comps = comps or [*sorted(BY_CODE), *LOWER]                   # the competitions of the programme: no friendlies, war or minor tournaments
    if comps:
        where += f" and comp in ({','.join('?' * len(comps))})"
        args += comps
    if team:
        where += " and team_id = ?"
        args.append(team)
    one = lambda q: con.execute(q, [person, *args]).fetchall()[0]
    return {"lineups": one(f"select count(distinct match_id) from v_app where person_id = ? {where}")[0],
            "tables": int(one(f"select coalesce(sum(apps), 0) from claim.season_player where person_id = ? {where}")[0]),
            "seasons": one(f"select count(distinct season) from claim.season_player where person_id = ? {where}")[0]}
