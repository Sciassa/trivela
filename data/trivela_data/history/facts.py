"""The warehouse of data/static/club_history.json as DuckDB tables and views: every ranking is a query on single goals.

`goal.sure`: the scorer is told by one complete account or by two that agree. A goal two accounts give to different
players is in `goal` once per account with `sure` false and `alt` 1/2: it counts for nobody and it is the margin of
doubt of both. Goals of awarded matches (`gs = 'a'`) and own goals are never a player's goals.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache

from ..paths import ROOT
from . import comps
from .clubs import CLUBS, DERBIES

FILE = ROOT / "static" / "club_history.json"

# clubs of every Serie A since the single table (1929/30): a double round robin of n clubs is n·(n−1) matches, 2·(n−1)
# for each club. The expected matches come from the format of the championship, not from the matches we have.
SERIE_A_SIZE = {**{y: 18 for y in range(1929, 1934)}, **{y: 16 for y in range(1934, 1943)}, 1946: 20, 1947: 21,
                **{y: 20 for y in range(1948, 1952)}, **{y: 18 for y in range(1952, 1967)}, **{y: 16 for y in range(1967, 1988)},
                **{y: 18 for y in range(1988, 2004)}, **{y: 20 for y in range(2004, 2026)}}

SCHEMA = """
create table season_team(club varchar, season varchar, page varchar, revid bigint);
create table person(pid varchar, name varchar, tm varchar, dob date, linked boolean);
create table match(id varchar, season varchar, y integer, comp varchar, class varchar, round varchar, date date, date2 date,
    home varchar, away varchar, home_name varchar, away_name varchar, hs integer, a_s integer, st varchar, gs varchar, aet boolean,
    pens varchar, n_src integer, home_pens integer, away_pens integer);
create table goal(match varchar, side integer, team varchar, opp varchar, pid varchar, minute integer, added integer, kind varchar,
    sure boolean, alt integer);
create view team_match as
    select id, season, y, comp, class, date, home as club, away as opp, away_name as opp_name, true as at_home, hs as gf, a_s as ga, gs, st, n_src from match
    union all select id, season, y, comp, class, date, away, home, home_name, false, a_s, hs, gs, st, n_src from match;
-- one row per goal that counts for a player (never own goals, never awarded matches)
create view scored as
    select g.*, m.season, m.y, m.comp, m.class, m.date, m.home, m.away from goal g join match m on m.id = g.match
    where g.kind <> 'o' and m.gs <> 'a';
create view scorers_by_season as
    select team as club, season, y, comp, class, pid, count(*) filter (where sure) as goals, count(*) filter (where sure and kind = 'p') as pens,
           count(*) filter (where not sure) as doubt from scored group by all;
"""


@lru_cache(maxsize=1)
def load() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def con(data: dict | None = None):
    import duckdb

    d = data or load()
    c = duckdb.connect()
    c.execute("set threads = 1")
    c.execute(SCHEMA)
    c.executemany("insert into season_team values (?, ?, ?, ?)", [(k, s, p["title"], p["revid"]) for k, v in sorted(d["pages"].items()) for s, p in sorted(v.items())])
    c.executemany("insert into person values (?, ?, ?, ?, ?)", [(p, v["n"], v.get("tm"), v.get("dob"), p.startswith("Q")) for p, v in sorted(d["people"].items())])
    ms, gs = [], []
    for m in d["matches"]:
        pens = m.get("pens")
        ms.append((m["id"], m["s"], int(m["s"][:4]), m["c"], comps.COMPS[m["c"]][1], m["r"], m["d"], m.get("d2"), m["hk"], m["ak"], m["h"], m["a"],
                   m["sc"][0], m["sc"][1], m["st"], m["gs"], bool(m.get("aet")), "-".join(map(str, pens)) if pens else None, len({x[0].split(":")[0] for x in m["src"]}),
                   pens[0] if pens else None, pens[1] if pens else None))
        sides = (m["hk"], m["ak"])
        row = lambda g, sure, alt: (m["id"], g[0], sides[g[0]], sides[1 - g[0]], g[1], g[2], g[3], g[4], sure, alt)  # noqa: E731, B023
        if m["gs"] == "x":
            a, b = [Counter((g[0], g[1], g[4] == "o") for g in x) for x in (m["g"], m["g2"])]
            both = a & b
            for alt, side in ((1, m["g"]), (2, m["g2"])):
                left = Counter(both)
                for g in side:
                    k = (g[0], g[1], g[4] == "o")
                    if left[k] > 0:
                        left[k] -= 1
                        if alt == 1:
                            gs.append(row(g, True, 0))
                    else:
                        gs.append(row(g, False, alt))
        else:
            ok = m.get("ok") or [m["gs"] in ("1", "2")] * 2
            gs += [row(g, bool(ok[g[0]]), 0) for g in m["g"]]
    for table, rows in (("match", ms), ("goal", gs)):
        _bulk(c, table, rows)
    return c


def _bulk(c, table: str, rows: list[tuple]) -> None:
    import os
    import tempfile

    cols = [x[0] for x in c.execute(f"describe {table}").fetchall()]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(dict(zip(cols, r, strict=True)), ensure_ascii=False) + "\n")
    types = {x[0]: x[1] for x in c.execute(f"describe {table}").fetchall()}
    spec = "{" + ", ".join(f"{k}: '{v}'" for k, v in types.items()) + "}"
    try:
        c.execute(f"insert into {table} select {', '.join(cols)} from read_json('{f.name}', format = 'newline_delimited', columns = {spec})")
    finally:
        os.unlink(f.name)


# ---- metrics ----------------------------------------------------------------------------------------------------------
def _where(club=None, comp=None, classes=None, y0=None, y1=None, opp=None, home=None) -> tuple[str, list]:
    w, a = ["true"], []
    if club:
        w.append("team = ?"), a.append(club)
    if comp:
        w.append("list_contains(?, comp)"), a.append([comp] if isinstance(comp, str) else list(comp))
    if classes:
        w.append("list_contains(?, class)"), a.append(list(classes))
    if y0 is not None:
        w.append("y >= ?"), a.append(y0)
    if y1 is not None:
        w.append("y <= ?"), a.append(y1)
    if opp:
        w.append("opp = ?"), a.append(opp)
    if home is not None:
        w.append("side = ?"), a.append(0 if home else 1)
    return " and ".join(w), a


def scorers(c, top: int | None = 10, **where) -> list[dict]:
    """Scorers in order, ties sharing their place (competition ranking) and never cut: the players at the last place kept
    are all there. `doubt`: goals two accounts dispute, that might be his."""
    w, a = _where(**where)
    q = f"""with t as (select pid, count(*) filter (where sure) as goals, count(*) filter (where sure and kind = 'p') as pens,
              count(*) filter (where not sure) as doubt, min(season) as s0, max(season) as s1 from scored where {w} group by pid)
            select t.pid, coalesce(p.name, t.pid), goals, pens, doubt, s0, s1, rank() over (order by goals desc) as place, p.tm, p.linked
            from t left join person p using (pid) where goals > 0 {f'qualify place <= {int(top)}' if top else ''} order by place, 2, 1"""
    keys = ("pid", "name", "goals", "pens", "doubt", "from", "to", "place", "tm", "linked")
    return [dict(zip(keys, r, strict=True)) for r in c.execute(q, a).fetchall()]


def goals_of(c, pid: str, **where) -> dict[str, int]:
    w, a = _where(**where)
    return dict(c.execute(f"select comp, count(*) from scored where sure and {w} and pid = ? group by 1 order by 1", [*a, pid]).fetchall())


def gate(c, club: str | None, comp: str, y0: int, y1: int) -> dict:
    """May «the top scorers of `club` in `comp` from y0 to y1» be asked? Every expected match is there, with a score nobody
    disputes; what is not certain about the scorers (`loose` goals) is counted, and settled() decides if it can matter."""
    exp = 0
    if comp == "IT1":
        for y in range(y0, y1 + 1):
            n = SERIE_A_SIZE.get(y)
            if n and (club is None or c.execute("select count(*) from season_team where club = ? and season = ?", [club, f'{y}-{y + 1}']).fetchone()[0]):
                played = c.execute("select count(*) from team_match where y = ? and comp = 'IT1' and club = ?", [y, club]).fetchone()[0] if club else 1
                exp += (2 * (n - 1) if club else n * (n - 1)) if played else 0
    if club:
        got, bad = c.execute("select count(*), count(*) filter (where st = 'x') from team_match where club = ? and comp = ? and y between ? and ?",
                             [club, comp, y0, y1]).fetchone()
        loose = c.execute("""select coalesce(sum(greatest(gf - (select count(*) from goal g where g.match = t.id and g.team = t.club and g.sure), 0)), 0)
                             from team_match t where club = ? and comp = ? and y between ? and ? and gs <> 'a'""", [club, comp, y0, y1]).fetchone()[0]
    else:
        got, bad = c.execute("select count(*), count(*) filter (where st = 'x') from match where comp = ? and y between ? and ?", [comp, y0, y1]).fetchone()
        loose = c.execute("""select coalesce(sum(greatest(hs + a_s - (select count(*) from goal g where g.match = m.id and g.sure), 0)), 0)
                             from match m where comp = ? and y between ? and ? and gs <> 'a'""", [comp, y0, y1]).fetchone()[0]
    return {"expected": exp, "got": got, "score_conflicts": bad, "loose": int(loose)}


__all__ = ["CLUBS", "DERBIES", "FILE", "SERIE_A_SIZE", "con", "gate", "goals_of", "load", "scorers"]
