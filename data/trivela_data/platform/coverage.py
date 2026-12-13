"""Coverage matrix (PR 38 §12): for every source, competition and season, how many matches the warehouse holds and
how many of them have a score, goal events, any event, line-ups, appearances; plus valuations and transfers.

It describes the data, it does not change what the generators use: the five-league filters of the generators and the
game-ready layer are untouched (gold still comes from Transfermarkt only).
"""

from __future__ import annotations

SQL = """
with m as (
    select m._source, m.competition_id, m.season_id, m.match_id, m.home_score from silver.matches m
),
ev as (select distinct match_id, type from silver.match_events),
lu as (select distinct match_id from silver.lineups),
ap as (select match_id, count(*) n from silver.appearances group by all),
names as (select competition_id, any_value(name) name, any_value(coalesce(country_name, region)) country
          from silver.competitions group by all)
select ?, m._source, m.competition_id, n.name, n.country, s.label,
       count(*) matches,
       count(*) filter (where m.home_score is not null) with_score,
       count(*) filter (where m.match_id in (select match_id from ev where type = 'Goals')) with_goal_events,
       count(*) filter (where m.match_id in (select match_id from ev)) with_any_event,
       count(*) filter (where m.match_id in (select match_id from lu)) with_lineups,
       coalesce(sum(ap.n), 0) appearances, null, null
from m left join names n on n.competition_id = m.competition_id
left join (select season_id, any_value(label) label from silver.seasons group by all) s on s.season_id = m.season_id
left join ap on ap.match_id = m.match_id
group by all order by 2, 4, 6
"""


def build(con, run_id: str) -> int:
    con.execute("delete from meta.coverage where run_id = ?", [run_id])
    con.execute("insert into meta.coverage " + SQL, [run_id])
    # valuations and transfers are not tied to a match: one row per source with the totals
    con.execute("""insert into meta.coverage select ?, _source, null, '(valutazioni e trasferimenti)', null, null, null,
        null, null, null, null, null, (select count(*) from silver.player_valuations v where v._source = t._source),
        count(*) from silver.player_transfers t group by _source""", [run_id])
    return con.execute("select count(*) from meta.coverage where run_id = ?", [run_id]).fetchone()[0]


def summary(con, run_id: str) -> list[tuple]:
    return con.execute("""select source_id, count(distinct competition_id) competitions, count(*) comp_seasons,
        sum(matches), sum(with_score), sum(with_goal_events), sum(with_lineups) from meta.coverage
        where run_id = ? and competition_id is not null group by 1 order by 1""", [run_id]).fetchall()


def to_markdown(con, run_id: str) -> str:
    lines = ["# Matrice di copertura", "", ("| fonte | competizioni | competizione-stagioni | partite | con risultato | "
             "con eventi gol | con formazioni |"), "|---|---|---|---|---|---|---|"]
    for row in summary(con, run_id):
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    lines += ["", "Dettaglio per competizione e stagione: `meta.coverage` (asset `coverage.csv` della release)."]
    return "\n".join(lines) + "\n"
