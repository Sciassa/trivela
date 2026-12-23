"""The completeness matrix seen from each club: country > competition > season > club > domain.

The rows come from the participations of the census, never from the matches we hold, so a club with nothing has its rows full of zeros. What the
format does not tell (how many matches a club played in a championship by groups, how far it went in a cup) has no expected number and is
counted apart: unknown is not zero.

Tables of the warehouse: `club_match` (one row per club and match), `club_season` (club, competition, season), `club_total` (club, league system).
"""

from __future__ import annotations

from . import census, comps
from .store import bulk

# what is counted for a club: (column, SQL on `fact` f seen from the club's side, SQL of "may be published")
FIELDS = (
    ("result", "f.result", "f.p_result"), ("date", "f.date", "f.p_date"), ("half_time", "f.half_time", "f.p_ht"),
    ("scorers_both", "f.scorers", "f.pub_g"), ("scorers_own", "f.scorers or coalesce(g.own, false)", "f.pub_g"), ("scorers_opp", "f.scorers or coalesce(g.opp, false)", "f.pub_g"),
    ("scorer_identity", "f.scorer_identity", "f.pub_g"), ("goal_minutes", "f.goal_minutes", "f.pub_g"), ("assists", "f.assists", "f.pub_g"),
    ("xi_both", "f.lineups", "f.pub_l"), ("xi_own", "f.lineup_one_side and own_xi", "f.pub_l"), ("xi_opp", "f.lineup_one_side and opp_xi", "f.pub_l"), ("lineup_identity", "f.lineup_identity", "f.pub_l"),
    ("bench", "f.bench", "f.pub_l"), ("substitutions", "f.substitutions", "f.pub_l"), ("numbers", "f.numbers", "f.pub_l"), ("positions", "f.positions", "f.pub_l"), ("captains", "f.captains", "f.pub_l"),
    ("formation", "f.formation", "f.p_form"), ("coaches", "f.coaches", "f.p_coach"), ("cards", "f.cards", "f.p_cards"), ("referee", "f.referee", "f.p_referee"),
    ("venue", "f.venue", "f.p_venue"), ("attendance", "f.attendance", "f.p_attendance"), ("advanced", "f.advanced", "f.p_stats"),
)
NAMES = tuple(f for f, _, _ in FIELDS)
KEY = ("result", "scorers_both", "xi_both")                          # the three every other statistic starts from
BANDS = (("zero", "p <= 0"), ("lt25", "p < 25"), ("lt50", "p < 50"), ("lt75", "p < 75"), ("lt90", "p < 90"), ("whole", "p >= 100"))


def run(con) -> int:
    con.execute("""create or replace temp table _gs as select g.source_id || '|' || g.key k, count(*) filter (where side = 0) = any_value(c.hs) s0, count(*) filter (where side = 1) = any_value(c.a_s) s1
        from claim.goal g join claim.match c using (source_id, key) group by 1""")
    con.execute("""create or replace temp table _side as select m.match_id, coalesce(c.home_id = m.home_id, true) same from match m left join claim.match c on c.source_id || '|' || c.key = m.goal_source""")
    con.execute(f"""create or replace table club_match as with s as (
            select f.*, x.home, case when x.home then f.home_id else f.away_id end team_id, case when x.home then f.away_id else f.home_id end opp_id,
                case when x.home = coalesce(src_same, true) then xi0 else xi1 end own_xi, case when x.home = coalesce(src_same, true) then xi1 else xi0 end opp_xi from fact f, (values (true), (false)) x(home)
            where f.status is distinct from 'void')
        select f.team_id, f.opp_id, f.match_id, f.comp, f.season, cast(f.season[1:4] as integer) y, f.home, f.c_score, {', '.join(f'coalesce({sql}, false) as {n}, coalesce(({sql}) and {pub}, false) as p_{n}' for n, sql, pub in FIELDS)}
        from s f left join _side d using (match_id) left join match m using (match_id)
        left join (select gs.k, x.home, case when x.home then s0 else s1 end own, case when x.home then s1 else s0 end opp from _gs gs, (values (true), (false)) x(home)) g on g.k = m.goal_source and g.home = (f.home = d.same)""")
    sums = ", ".join(f"count(*) filter (where {n}) {n}, count(*) filter (where p_{n}) p_{n}" for n in NAMES)
    con.execute(f"create or replace temp table _got as select team_id, comp, y, count(*) acquired, count(*) filter (where c_score) conflicting, {sums} from club_match group by 1, 2, 3")
    con.execute("create or replace temp table _exp(comp varchar, y integer, n integer)")
    bulk(con, "_exp", [{"comp": c, "y": y, "n": census.schedule(c, y)} for c in census.GRIDS for y in comps.SIZE[c]])
    zero = ", ".join(f"coalesce(g.{n}, 0) {n}, coalesce(g.p_{n}, 0) p_{n}" for n in NAMES)
    con.execute(f"""create or replace table club_season as with p as (select comp, season, y, team_id, any_value(name) as name, any_value(status) status, max(level) as level from participation group by 1, 2, 3, 4)
        select p.team_id, p.comp, p.season, p.y, p.name, p.level, p.status, e.n expected, coalesce(g.acquired, 0) acquired, case when e.n is not null then greatest(e.n - coalesce(g.acquired, 0), 0) end missing,
            greatest(coalesce(g.acquired, 0) - e.n, 0) excess, coalesce(g.conflicting, 0) conflicting, {zero} from p left join _exp e using (comp, y) left join _got g using (team_id, comp, y)
        union all
        select g.team_id, g.comp, any_value(m.season), g.y, any_value(t.name), 'other', 'matches', null, any_value(g.acquired), null, null, any_value(g.conflicting), {', '.join(f'any_value(g.{n}), any_value(g.p_{n})' for n in NAMES)}
            from _got g join team t using (team_id) join (select distinct comp, y, season from match) m using (comp, y)
            where g.team_id in (select team_id from participation) and g.comp not in (select comp from participation) and g.comp not like 'ENX%' and g.comp not like 'ITX%' group by 1, 2, 4""")
    tot = ", ".join(f"sum({n}) filter (where y <= {comps.LAST}) {n}, sum(p_{n}) filter (where y <= {comps.LAST}) p_{n}" for n in NAMES)
    con.execute(f"""create or replace table club_total as select team_id, comp[1:3] country, arg_max(name, y) as name, count(distinct (comp, y)) seasons, min(y) y0, max(y) y1, sum(expected) filter (where y <= {comps.LAST}) expected,
            sum(acquired) filter (where y <= {comps.LAST}) acquired, sum(acquired) filter (where y <= {comps.LAST} and expected is not null) acquired_of_expected,
            count(*) filter (where acquired = 0 and y <= {comps.LAST}) empty_seasons, sum(missing) filter (where y <= {comps.LAST}) missing, {tot}
        from club_season where level = 'top' group by 1, 2""")
    return con.execute("select count(*) from club_season").fetchone()[0]


def equity(con, by: str = "comp") -> list[dict]:
    """How evenly the clubs of a competition (or `country`, or competition and decade) are covered, field by field: the weighted share and what
    it hides. Only seasons whose matches are known; `unknown` counts the club-seasons left out."""
    group = {"comp": "comp", "country": "comp[1:3]", "decade": "comp || ' ' || (y // 10 * 10)"}[by]
    out = []
    for n in NAMES:
        for pub in ("", "p_"):
            rows = con.execute(f"""with c as (select {group} g, team_id, any_value(name) as name, sum(least({pub}{n}, expected)) k, sum(expected) e from club_season where level = 'top' and y <= {comps.LAST} and expected is not null group by 1, 2),
                    p as (select *, 100.0 * k / e p from c)
                select g, count(*) clubs, sum(k) complete, sum(e) expected, round(100.0 * sum(k) / sum(e), 2) weighted, round(avg(p), 2) mean, round(median(p), 2) median, round(quantile_cont(p, 0.1), 2) p10, round(min(p), 2) lowest,
                    {', '.join(f'count(*) filter (where {sql}) {b}' for b, sql in BANDS)}, string_agg(name, '; ' order by p, name) filter (where p < 100) worst from p group by 1 order by 1""")
            cols = [d[0] for d in rows.description]
            for r in rows.fetchall():
                d = dict(zip(cols, r, strict=True))
                d["worst"] = "; ".join((d["worst"] or "").split("; ")[:10])
                out.append({"group": d.pop("g"), "field": n, "measure": "publishable" if pub else "acquired", **d})
    return out
