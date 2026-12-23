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
    "scorers": "m.goal_state = 'complete'",
    "goal_minutes": "m.goal_state = 'complete' and coalesce(g.nominute, 0) = 0",
    "assists": "coalesce(g.assists, 0) > 0 or (m.hs + m.a_s = 0 and g2.has)",
    "lineups": "m.lineup_source is not null and coalesce(l.starts, 0) = 22",
    "lineup_one_side": "m.lineup_source is not null and coalesce(l.one, false)",
    "substitutions": "coalesce(l.subs, false)",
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

# a fact may be published when the source it comes from may: the claim chosen for the goals and for the line-up, any source for the rest
PUB = {"scorers": "pub_g", "goal_minutes": "pub_g", "lineups": "pub_l", "lineup_one_side": "pub_l", "substitutions": "pub_l"}

SCHEMA = """
create or replace table coverage(comp varchar, name varchar, family varchar, season varchar, y integer, domain varchar, expected integer, basis varchar, acquired integer,
    complete integer, incomplete integer, conflicting integer, unidentified integer, pct double, state varchar, sources varchar, publishable integer, note varchar);
"""


def run(con) -> int:
    con.execute(SCHEMA)
    con.execute("""create or replace temp table _g as select source_id || '|' || key k, count(*) filter (where minute is null) nominute, count(assist_id) + count(assist_name) assists,
        count(*) filter (where p.anchor is null or p.anchor not in ('transfermarkt', 'wikidata', 'manita')) unid from claim.goal g left join person p using (person_id) group by 1""")
    con.execute("create or replace temp table _as as select distinct source_id s, true as has from claim.goal where assist_id is not null or assist_name is not null")
    con.execute("""create or replace temp table _l as select source_id || '|' || key k, count(*) filter (where role = 'start') starts, count(*) filter (where role = 'start' and side = 0) = 11 or count(*) filter (where role = 'start' and side = 1) = 11 one, bool_or(role = 'bench' and used) or bool_or(off_min is not null) subs,
        count(*) filter (where p.anchor is null or p.anchor not in ('transfermarkt', 'wikidata', 'manita')) unid from claim.lineup l left join person p using (person_id) group by 1""")
    con.execute("""create or replace temp table _x as select match_id, bool_or(coach_h is not null and coach_a is not null) coach, bool_or(s.k is not null) stats, string_agg(distinct source_id, ' ' order by source_id) srcs
        from claim.match m left join (select distinct source_id || '|' || key k from claim.stat) s on s.k = m.source_id || '|' || m.key group by 1""")
    con.execute("""create or replace temp table _c as select match_id, bool_or(field = 'score' and decision = 'open') score, bool_or(field = 'date') as date from conflict group by 1""")
    flags = ", ".join(f"coalesce({sql}, false) as {d}" for d, sql in DOMAINS.items())
    con.execute(f"""create or replace temp table _f as select m.comp, m.season, m.match_id, m.publishable, split_part(m.goal_source, '|', 1) in (select source_id from source where verdict = 'publishable') pub_g,
        split_part(m.lineup_source, '|', 1) in (select source_id from source where verdict = 'publishable') pub_l, x.srcs, coalesce(c.score, false) c_score, coalesce(c.date, false) c_date,
        coalesce(g.unid, 0) u_g, coalesce(l.unid, 0) u_l, m.goal_state = 'incomplete' part_g, {flags}
        from match m left join _g g on g.k = m.goal_source left join _l l on l.k = m.lineup_source left join _x x using (match_id) left join _c c using (match_id)
        left join _as g2 on g2.s = split_part(m.goal_source, '|', 1) where m.status is distinct from 'void'""")
    ed = {(c, s): (y, n, e, b, st) for c, s, y, n, e, b, st in con.execute("select comp, season, y, teams, matches_expected, basis, status from edition").fetchall()}
    rows = []
    for d in DOMAINS:
        conf = {"result": "c_score", "date": "c_date"}.get(d, "false")
        unid = {"scorers": "u_g", "goal_minutes": "u_g", "lineups": "u_l", "lineup_one_side": "u_l"}.get(d, "0")
        got = {(r[0], r[1]): r[2:] for r in con.execute(f"""select comp, season, count(*), count(*) filter (where {d}), count(*) filter (where {conf}), sum({unid}),
            count(*) filter (where {d} and {PUB.get(d, 'publishable')}), list_sort(list_distinct(flatten(list(string_split(srcs, ' '))))), {'count(*) filter (where part_g)' if d == 'scorers' else '0'}
            from _f group by 1, 2""").fetchall()}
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
