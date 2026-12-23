"""The warehouse of data/static/club_history.json as DuckDB tables and views: every ranking is a query on single goals.

`goal.sure`: the scorer is told by one complete account, by two that agree, or by the one of two that the season table confirms. A goal two accounts give to different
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


def goals(m: dict) -> list[tuple[list, bool, int]]:
    """(goal, sure, account) of one match: a goal is sure when a complete account tells it and no other contradicts it."""
    if m["gs"] != "x":
        ok = m.get("ok") or [m["gs"] in ("1", "2", "t")] * 2
        return [(g, bool(ok[g[0]]), 0) for g in m["g"]]
    key = lambda g: (g[0], g[1], g[4] == "o")  # noqa: E731
    both = Counter(map(key, m["g"])) & Counter(map(key, m["g2"]))
    out = []
    for alt, side in ((1, m["g"]), (2, m["g2"])):
        left = Counter(both)
        for g in side:
            if left[key(g)] > 0:
                left[key(g)] -= 1
                if alt == 1:
                    out.append((g, True, 0))
            else:
                out.append((g, False, alt))
    return out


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
        gs += [(m["id"], g[0], sides[g[0]], sides[1 - g[0]], g[1], g[2], g[3], g[4], sure, alt) for g, sure, alt in goals(m)]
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


class Totals:
    """How many goals each player scored for a club in one season of a competition, as an interval [lo, hi]: one number when
    it is certain (history/audit.py), two when something is open. A ranking is settled when no open interval touches it."""

    def __init__(self, data: dict | None = None):
        d = self.d = data or load()
        self.rows: dict[tuple, dict[str, tuple[int, int]]] = {}         # (club, season year, comp) -> {person: (lo, hi)}
        self.nameless: dict[tuple, list[tuple[str, int]]] = {}           # goals nobody is named for: [(date, how many)]
        self.days: dict[tuple, dict[str, list[str]]] = {}                # (person, year) -> {club: [first, last date with a goal]}
        holes: dict[tuple, list] = {}
        self._span: dict[str, tuple[int, int]] = {}
        self.played: Counter = Counter()                                 # matches of a club in a season and competition
        self.matches: Counter = Counter()
        sure: dict[tuple, Counter] = {}
        for m in d["matches"]:
            y = int(m["s"][:4])
            self.matches[(y, m["c"])] += 1
            for side in (m["hk"], m["ak"]):
                self.played[(side, y, m["c"])] += 1
                sure.setdefault((side, y, m["c"]), Counter())
            if m["gs"] == "a":
                continue
            named = [0, 0]
            for g, ok, _ in goals(m):
                named[g[0]] += ok
                if ok and g[4] != "o":
                    club = (m["hk"], m["ak"])[g[0]]
                    sure[(club, y, m["c"])][g[1]] += 1
                    if m["d"]:
                        e = self.days.setdefault((g[1], y), {}).setdefault(club, [m["d"], m["d"]])
                        e[0], e[1] = min(e[0], m["d"]), max(e[1], m["d"])
            if m["gs"] == "i":
                for i, side in enumerate((m["hk"], m["ak"])):
                    if m["sc"][i] > named[i]:
                        holes.setdefault((side, y, m["c"]), []).append((m["d"] or "", m["sc"][i] - named[i]))
        for (club, y, comp), c in sure.items():
            row = {p: (n, n) for p, n in c.items()}
            for p, n, t, more in d["open"].get(club, {}).get(f"{y}-{y + 1}", {}).get(comp, []):
                if p == "*":
                    self.nameless[(club, y, comp)] = holes[(club, y, comp)]
                else:
                    row[p] = (n if t is None else min(n, t), max(n + more, t or 0))
            self.rows[(club, y, comp)] = row

    def complete(self, comp: str, y0: int, y1: int, club: str | None = None) -> bool:
        """Every match the format of the championship asks for is there (only the Serie A has a denominator of its own)."""
        if comp != "IT1":
            return False
        for y in range(y0, y1 + 1):
            n = SERIE_A_SIZE.get(y)
            if n is None:
                if self.matches[(y, comp)]:
                    return False
            elif club is None and self.matches[(y, comp)] != n * (n - 1):
                return False
            elif club is not None and self.played[(club, y, comp)] not in (0, 2 * (n - 1)):
                return False
        return True

    def at_work(self, y: int) -> list[str]:
        """Who scored in any competition both by the year after and from the year before."""
        if not self._span:
            for (_, yy, _), row in self.rows.items():
                for p in row:
                    a, b = self._span.get(p, (yy, yy))
                    self._span[p] = (min(a, yy), max(b, yy))
        return [p for p, (a, b) in self._span.items() if a - 1 <= y <= b + 1]

    def elsewhere(self, p: str, y: int, club: str, day: str) -> bool:
        """He scored for another club both before and after that day of the same season: he was not there."""
        return any(k != club and a < day < b for k, (a, b) in self.days.get((p, y), {}).items())

    def years(self, club: str, comp: str = "IT1") -> list[int]:
        return sorted(y for (k, y, c) in self.rows if k == club and c == comp)

    def total(self, comp: str, y0: int, y1: int, clubs: tuple[str, ...] | None = None) -> dict[str, tuple[int, int]]:
        out: dict[str, list[int]] = {}
        for (club, y, c), row in self.rows.items():
            if c != comp or not y0 <= y <= y1 or (clubs and club not in clubs):
                continue
            for day, n in self.nameless.get((club, y, c), []):
                for p in self.at_work(y):
                    if not self.elsewhere(p, y, club, day):
                        out.setdefault(p, [0, 0])[1] += n
            for p, (lo, hi) in row.items():
                e = out.setdefault(p, [0, 0])
                e[0] += lo
                e[1] += hi
        return {p: (lo, hi) for p, (lo, hi) in out.items()}

    @staticmethod
    def settled(tot: dict[str, tuple[int, int]], floor: int) -> dict[str, int] | None:
        """The exact goals of everyone with at least `floor`, or None if an interval that reaches it is open."""
        out = {}
        for p, (lo, hi) in tot.items():
            if hi >= floor:
                if lo != hi:
                    return None
                out[p] = lo
        return out


__all__ = ["CLUBS", "DERBIES", "FILE", "SERIE_A_SIZE", "Totals", "con", "goals", "goals_of", "load", "scorers"]
