"""The completeness matrix: competition × edition × domain × field, with numbers and a state, never one global percentage.

States (docs/history/HISTORICAL_DATA_MODEL.md):

- COMPLETE            every expected match has the field, from a publishable source; the expected number is known from the format;
- PARTIAL             some matches have it;
- MISSING             none has it, and no reason is known for it not to exist: it is work to do;
- CONFLICTING         every expected match has it but sources disagree on some without a majority;
- UNVERIFIED          the matches we hold all have it, but how many there should be is not known: complete only for what we have;
- NOT_RECORDED        the thing was not recorded at the time: only from `NOT_RECORDED`, each entry with its evidence;
- NOT_APPLICABLE      the thing could not exist (a card before 1970, a substitution before the rule, a play-off edition not held);
- SOURCE_UNAVAILABLE  a known source has it and cannot be reached from here (`UNREACHABLE`: source, evidence);
- LICENSE_RESTRICTED  the warehouse has it only from sources that may be used for checks and not published.
"""

from __future__ import annotations

from . import comps
from .store import bulk

DOMAINS = {
    "result": "m.hs is not null and m.score_state <> 'conflict'",
    "date": "m.date is not null",
    "half_time": "m.ht_h is not null and m.ht_a is not null",
    "scorers": "m.goal_state = 'complete'",
    "scorer_identity": "m.goal_state = 'complete' and coalesce(g.unid, 0) = 0",             # who they are, not only how they are called
    "goal_minutes": "m.goal_state = 'complete' and coalesce(g.nominute, 0) = 0",
    # one assist told does not mean that all are: complete only when every goal that can have one has it (a solo goal stays open for ever)
    "assists": "m.goal_state = 'complete' and case when m.hs + m.a_s = 0 then coalesce(g2.has, false) else coalesce(g.assists, 0) > 0 and coalesce(g.noassist, 0) = 0 end",
    "assists_some": "coalesce(g.assists, 0) > 0",
    "lineups": "coalesce(l.ok0 and l.ok1 and l.shared = 0, false)",                         # eleven different men a side, nobody on both
    "lineup_one_side": "coalesce((l.ok0 or l.ok1) and l.shared = 0, false)",
    "lineup_identity": "coalesce(l.ok0 and l.ok1 and l.shared = 0 and l.unid = 0, false)",
    "bench": "coalesce(l.bench, false)",
    "substitutions": "coalesce(l.subs, false)",
    "numbers": "coalesce(l.numbers, false)",
    "positions": "coalesce(l.positions, false)",
    "captains": "coalesce(l.captains, false)",
    "formation": "coalesce(x.form, false)",
    "cards": "m.card_source is not null",
    "referee": "m.referee is not null",
    "venue": "m.venue is not null",
    "attendance": "m.attendance is not null",
    "coaches": "coalesce(x.coach, false)",
    "advanced": "coalesce(x.stats, false)",
}
# first season in which the thing existed: yellow and red cards since the 1970 World Cup (league seasons 1970/71 and later adopt them
# at different times: only what is certainly impossible is marked); substitutions in competitive matches since 1965/66 (England first)
FIRST = {"cards": 1970, "substitutions": 1965}
NOT_RECORDED: dict[tuple[str, str, int, int], str] = {}
UNREACHABLE: dict[tuple[str, str, int, int], str] = {}

# A fact may be published when a source that may be published says it, fact by fact: a match told by an open source and by one kept for
# checks has an open result and, if only the second names the referee, a referee that stays inside.
PUB = {**dict.fromkeys(("scorers", "scorer_identity", "goal_minutes", "assists", "assists_some"), "pub_g"),
       **dict.fromkeys(("lineups", "lineup_one_side", "lineup_identity", "bench", "substitutions", "numbers", "positions", "captains"), "pub_l"),
       "result": "p_result", "date": "p_date", "half_time": "p_ht", "referee": "p_referee", "venue": "p_venue", "attendance": "p_attendance", "coaches": "p_coach", "formation": "p_form", "cards": "p_cards", "advanced": "p_stats"}

SCHEMA = """
create or replace table coverage(comp varchar, name varchar, family varchar, season varchar, y integer, domain varchar, expected integer, basis varchar, acquired integer,
    complete integer, incomplete integer, conflicting integer, unidentified integer, pct double, state varchar, sources varchar, publishable integer, note varchar);
"""


def run(con) -> int:
    con.execute(SCHEMA)
    known = "p.anchor in ('transfermarkt', 'wikidata', 'manita')"
    con.execute(f"""create or replace temp table _g as select source_id || '|' || key k, count(*) filter (where minute is null) nominute, count(assist_id) + count(assist_name) filter (where assist_id is null) assists,
        count(*) filter (where assist_id is null and assist_name is null and coalesce(kind, '') not in ('o', 'p')) noassist,
        count(*) filter (where not coalesce({known}, false)) unid from claim.goal g left join person p using (person_id) group by 1""")
    con.execute("create or replace temp table _as as select distinct source_id s, true as has from claim.goal where assist_id is not null or assist_name is not null")
    start = "l.role = 'start'"
    con.execute(f"""create or replace table lineup_check as with l as (select source_id || '|' || key k, l.*, coalesce(person_id, 'name:' || l.name) who from claim.lineup l),
        both_sides as (select k, count(*) shared from (select k, who from l group by 1, 2 having count(distinct side) > 1) group by 1)
        select l.k, count(*) filter (where {start} and side = 0) n0, count(*) filter (where {start} and side = 1) n1, count(distinct who) filter (where {start} and side = 0) d0, count(distinct who) filter (where {start} and side = 1) d1,
            n0 = 11 and d0 = 11 as ok0, n1 = 11 and d1 = 11 as ok1, coalesce(any_value(shared), 0) shared, count(*) filter (where on_min > off_min) backwards,
            bool_or(l.role = 'bench') and bool_or(l.role = 'bench' and side = 0) and bool_or(l.role = 'bench' and side = 1) bench, bool_or(on_min is not null) subs,
            count(*) filter (where {start} and number is not null) = 22 numbers, count(*) filter (where {start} and l.position is not null) = 22 as positions,
            count(distinct side) filter (where captain) = 2 captains, count(*) filter (where not coalesce({known}, false)) unid
        from l left join person p using (person_id) left join both_sides using (k) group by 1""")
    con.execute("""create or replace temp table _x as with c as (select c.*, s.verdict = 'publishable' pub, c.home_id = m.home_id same, m.hs mh, m.a_s ma, m.date md, m.referee mr, m.venue mv, m.attendance mt, m.ht_h mhh, m.ht_a mha, st.k is not null st
            from claim.match c join match m using (match_id) join source s using (source_id) left join (select distinct source_id || '|' || key k from claim.stat) st on st.k = c.source_id || '|' || c.key)
        select match_id, bool_or(coach_h is not null and coach_a is not null) coach, bool_or(form_h is not null and form_a is not null) form, bool_or(st) stats, string_agg(distinct source_id, ' ' order by source_id) srcs,
            bool_or(pub and case when same then hs = mh and a_s = ma else hs = ma and a_s = mh end) p_result, bool_or(pub and date = md) p_date, bool_or(pub and case when same then ht_h = mhh and ht_a = mha else ht_h = mha and ht_a = mhh end) p_ht,
            bool_or(pub and referee = mr) p_referee, bool_or(pub and venue = mv) p_venue, bool_or(pub and attendance = mt) p_attendance, bool_or(pub and coach_h is not null and coach_a is not null) p_coach,
            bool_or(pub and form_h is not null and form_a is not null) p_form, bool_or(pub and st) p_stats from c group by 1""")
    con.execute("""create or replace temp table _c as select match_id, bool_or(field = 'score' and decision = 'open') score, bool_or(field = 'date') as date from conflict group by 1""")
    flags = ", ".join(f"coalesce({sql}, false) as {d}" for d, sql in DOMAINS.items())
    open_ = "in (select source_id from source where verdict = 'publishable')"
    pubs = ", ".join(f"coalesce(x.{p}, false) {p}" for p in ("p_result", "p_date", "p_ht", "p_referee", "p_venue", "p_attendance", "p_coach", "p_form", "p_stats"))
    con.execute(f"""create or replace table fact as select m.comp, m.season, m.match_id, m.home_id, m.away_id, split_part(m.goal_source, '|', 1) {open_} pub_g,
        split_part(m.lineup_source, '|', 1) {open_} pub_l, split_part(m.card_source, '|', 1) {open_} p_cards, {pubs}, x.srcs, coalesce(c.score, false) c_score, coalesce(c.date, false) c_date,
        coalesce(g.unid, 0) u_g, coalesce(l.unid, 0) u_l, m.goal_state = 'incomplete' part_g, m.status, coalesce(l.ok0, false) xi0, coalesce(l.ok1, false) xi1, x2.same as src_same, m.stage is distinct from 'qualifying' as main, {flags}
        from match m left join _g g on g.k = m.goal_source left join lineup_check l on l.k = m.lineup_source left join _x x using (match_id) left join _c c using (match_id)
        left join (select source_id || '|' || c.key k, c.home_id = m.home_id same from claim.match c join match m using (match_id)) x2 on x2.k = m.lineup_source
        left join _as g2 on g2.s = split_part(m.goal_source, '|', 1)""")
    ed = {(c, s): (y, n, e, b, st) for c, s, y, n, e, b, st in con.execute("select comp, season, y, teams, matches_expected, basis, status from edition").fetchall()}
    rows = []
    for d in DOMAINS:
        conf = {"result": "c_score", "date": "c_date"}.get(d, "false")
        unid = {"scorers": "u_g", "goal_minutes": "u_g", "scorer_identity": "u_g", "lineups": "u_l", "lineup_one_side": "u_l", "lineup_identity": "u_l"}.get(d, "0")
        got = {(r[0], r[1]): r[2:] for r in con.execute(f"""select comp, season, count(*), count(*) filter (where {d}), count(*) filter (where {conf}), sum({unid}),
            count(*) filter (where {d} and coalesce({PUB[d]}, false)), list_sort(list_distinct(flatten(list(string_split(srcs, ' '))))), {'count(*) filter (where part_g)' if d == 'scorers' else '0'}
            from fact where status is distinct from 'void' and (main or (comp, season) not in (select (comp, season) from edition where basis like 'regolamento:%')) group by 1, 2""").fetchall()}
        for c, s in sorted(set(ed) | set(got)):
            if c not in comps.BY_CODE:
                continue
            k = comps.BY_CODE[c]
            y, _n, exp, basis, status = ed.get((c, s), (int(s[:4]), None, None, None, "concluded"))
            have, ok, bad, un, pub, srcs, part = got.get((c, s), (0, 0, 0, 0, 0, [], 0))
            state, note = _state(d, c, y, exp, have, ok, bad, pub)
            rows.append((c, k.name, k.family, s, y, d, exp, basis, have, ok, part or 0, bad, int(un or 0), round(100 * ok / exp, 1) if exp else None, state, " ".join(srcs), pub, note or (status if status == "current" else None)))
    cols = [x[0] for x in con.execute("describe coverage").fetchall()]
    bulk(con, "coverage", [dict(zip(cols, r, strict=True)) for r in rows])
    return len(rows)


def _state(d: str, comp: str, y: int, exp: int | None, have: int, ok: int, bad: int, pub: int) -> tuple[str, str | None]:
    if y < FIRST.get(d, 0) and not ok:
        return "NOT_APPLICABLE", f"prima del {FIRST[d]}"
    for table, state in ((NOT_RECORDED, "NOT_RECORDED"), (UNREACHABLE, "SOURCE_UNAVAILABLE")):
        for (dom, c, a, b), why in table.items():
            if not ok and dom == d and c == comp and a <= y <= b:
                return state, why
    if not ok:
        return ("CONFLICTING", None) if bad else ("MISSING", None)
    if not pub:
        return "LICENSE_RESTRICTED", None
    if exp is None:
        return ("UNVERIFIED", "partite attese non ancora note") if ok == have else ("PARTIAL", None)
    if ok >= exp:
        return ("COMPLETE", None if ok == exp else f"{ok - exp} partite oltre il formato") if pub >= exp else ("LICENSE_RESTRICTED", "in parte")
    return ("CONFLICTING", None) if bad and ok + bad >= exp else ("PARTIAL", None)
