"""From what each source says to one row per real match.

**Same match.** Two claims of different sources are the same match when competition, season and both clubs are the same and
the pairing is unambiguous: the only one of that pair at that ground in both sources, or the closest date within
`NEAR` days. Neutral grounds: the pair may be written in the other order; the claim is then read swapped. A replay, a
repeated match or a second leg is another match: a source that has two claims for a pair has two matches.

**Values.** Nothing is averaged and nothing is lost: a value is chosen by the order of `PRIORITY`, the others stay in
`claim.*`, and every disagreement on date, score or shoot-out is a row of `conflict` with the decision and its reason. When
two or more independent origins agree against one, they win; two origins that disagree one against one leave
`score_state = 'conflict'`, and the match counts for no statistic that needs the score.

**Independence.** `source.origin`: two files copied from the same place are one witness (n_origins, not n_sources).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from difflib import SequenceMatcher

from ..platform.ids import canonical_id
from . import comps, people
from .clubs import norm
from .store import Register, bulk

NEAR = 40                                     # days between two dates of one match (a postponement kept under the old date)
# who is asked first when sources differ one against one on something other than the score
PRIORITY = ("transfermarkt", "fjelstul_worldcup", "international_results", "wikipedia_it_clubs", "wikipedia_en_cups", "wikipedia_en_finals", "wikipedia_it_finals", "wikipedia_de", "wikipedia_it_before", "wikipedia_fr_cups", "wikipedia_es_cups", "wikipedia_en_clubs", "openfootball_worldcup", "openfootball_club_worldcup",
            "wikipedia_it_clubs_abroad", "wikipedia_fr_clubs", "wikipedia_ca_clubs", "wikipedia_es_clubs", "wikipedia_en_grids", "wikipedia_de_leagues", "fjelstul_england", "openfootball", "elvidge_england", "mufc_dataset", "asromaultras",      # names without an identity last
            "wikipedia_it_clubs_2", "wikipedia_en_clubs_2", "wikipedia_it_clubs_abroad_2", "wikipedia_fr_clubs_2", "wikipedia_ca_clubs_2", "wikipedia_es_clubs_2")


def _rank(s: str) -> tuple[int, str]:
    return (PRIORITY.index(s) if s in PRIORITY else len(PRIORITY), s)


def by_fixtures(con, reg: Register, minimum: int = 12, share: float = 0.9) -> int:
    """Name the clubs that only their results identify: in a league season, a club of source A without an item is the club
    of source B with an item when at least `share` of its matches (never fewer than `minimum`) have the same date, side and
    score there, and no other club of B comes near. Returns the number of names resolved."""
    rows = con.execute("""with t as (
        select source_id s, comp, season, home_id id, home_name nm, date d, 0 side, hs f, a_s a from claim.match where hs is not null and date is not null
        union all select source_id, comp, season, away_id, away_name, date, 1, a_s, hs from claim.match where hs is not null and date is not null),
        k as (select t.*, team.anchor from t join team on team.team_id = t.id join competition c on c.comp = t.comp where c.class = 'league'),
        n as (select s, comp, season, id, count(*) n from k group by all),
        p as (select a.s, a.id, a.nm, a.comp, a.season, b.id bid, count(distinct (a.d, a.side)) hit from k a join k b
              on a.comp = b.comp and a.season = b.season and a.d = b.d and a.side = b.side and a.f = b.f and a.a = b.a and a.s <> b.s
              where a.anchor = 'name' and b.anchor <> 'name' group by all)
        select p.s, p.id, min(p.nm), p.bid, count(distinct p.season), min(p.hit / n.n) from p join n on n.s = p.s and n.id = p.id and n.comp = p.comp and n.season = p.season
        where p.hit >= ? and p.hit >= ? * n.n group by 1, 2, 4""", [minimum, share]).fetchall()
    found: dict[tuple[str, str], list] = defaultdict(list)
    for s, i, nm, b, seasons, worst in rows:
        found[s, i].append((b, nm, seasons, worst))
    done = 0
    for (s, i), xs in sorted(found.items()):
        if len({x[0] for x in xs}) != 1:
            continue                          # two candidates: nobody decides
        b, nm, seasons, worst = xs[0]
        for col in ("home_id", "away_id"):
            con.execute(f"update claim.match set {col} = ? where source_id = ? and {col} = ?", [b, s, i])
        con.execute("update team_name set team_id = ?, evidence = ? where source_id = ? and team_id = ?", [b, f"fixtures:{seasons} seasons, worst {worst:.2f}", s, i])
        done += 1
    return done


ANCHORS = {"name": 0, "wikidata": 1, "transfermarkt": 2}
HITS = {"name": 1, "wikidata": 3}             # matches needed to say that a club known by that anchor is another one


def by_opponent(con, share: float = 0.9) -> int:
    """Clubs that are the same because they play the same matches: same competition, edition, day, side and score against the same known
    opponent. A club plays one match a day, so one match is enough for a mere name; two clubs that both have an identifier need three, and no source that has both on one day.
    The weaker identifier becomes the stronger one, in every source; a club whose candidates play different
    matches is left alone (candidates that play the same ones are one club under several names). Returns the clubs joined."""
    rows = con.execute("""with s as (
        select source_id s, comp, season, date d, 0 side, home_id id, away_id opp, hs f, a_s a from claim.match where hs is not null and date is not null
        union all select source_id, comp, season, date, 1, away_id, home_id, a_s, hs from claim.match where hs is not null and date is not null),
        c as (select s.*, t.anchor from s join team t on t.team_id = s.id where t.kind = 'club')
        select a.id, a.anchor, b.id, b.anchor, list(distinct a.d || a.opp) from c a join c b on a.comp = b.comp and a.season = b.season and a.d = b.d and a.side = b.side and a.opp = b.opp and a.s <> b.s
            and a.f = b.f and a.a = b.a and a.id <> b.id group by 1, 2, 3, 4""").fetchall()
    # a club plays one match a day: two items that one source has on the same day in two matches, or one against the other, are two clubs, even when
    # another source mistakes one for the other (Andorra CF of Teruel and FC Andorra). Two items in one edition are not enough: PSG has two.
    apart = set(con.execute("""with s as (select source_id, date, home_id id, away_id opp from claim.match where date is not null union select source_id, date, away_id, home_id from claim.match where date is not null),
        c as (select s.* from s join team t on t.team_id = s.id where t.kind = 'club' and t.anchor <> 'name')
        select distinct a.id, b.id from c a join c b using (source_id, date) where a.id <> b.id and a.opp <> b.opp""").fetchall()) if rows else set()
    found: dict[str, list] = defaultdict(list)
    for i, ia, b, ba, played in rows:
        if (i, b) in apart:
            continue
        if ANCHORS[ia] < ANCHORS[ba] or (ia == ba == "name" and i > b):
            found[i].append((set(played), b, ia, ANCHORS[ba]))
    join: dict[str, tuple[str, int]] = {}
    for i, xs in sorted(found.items()):
        xs.sort(key=lambda x: (-len(x[0]), -x[3], x[1]))
        n = len(xs[0][0])
        if n >= HITS[xs[0][2]] and n >= share * len(set().union(*(x[0] for x in xs))):
            join[i] = (xs[0][1], n)
    if not join:
        return 0
    last = {}
    for i in join:
        b, hops = join[i][0], 0
        while b in join and hops < 9:
            b, hops = join[b][0], hops + 1
        last[i] = b
    con.execute("create or replace temp table _join(a varchar, b varchar, n integer)")
    bulk(con, "_join", [{"a": i, "b": b, "n": join[i][1]} for i, b in sorted(last.items()) if i != b])
    for table, col in (("claim.match", "home_id"), ("claim.match", "away_id"), ("claim.season_player", "team_id")):
        con.execute(f"update {table} x set {col} = j.b from _join j where x.{col} = j.a")
    con.execute("update team_name x set team_id = j.b, evidence = 'same matches:' || j.n from _join j where x.team_id = j.a")
    return con.execute("select count(*) from _join").fetchall()[0][0]


LANDS = {"ITA": "Italy", "ITX": "Italy", "ENG": "United Kingdom", "ENX": "United Kingdom", "ESP": "Spain", "GER": "Germany", "FRA": "France"}


def named(con) -> int:
    """A club known only by a number («tm:7048», «Q1755918») takes the name its sources write most often."""
    return con.execute("""update team t set name = x.n from (select id, mode(n order by n) n from (select home_id id, home_name n from claim.match union all select away_id, away_name from claim.match)
            where not regexp_full_match(coalesce(n, ''), '(tm:|Q)?\\d*') group by 1) x where x.id = t.team_id and regexp_full_match(t.name, '(tm:|Q)\\d+')""").fetchall()[0][0]


def by_name(con) -> int:
    """A club without any identifier whose whole name is that of exactly one identified club of the country whose competitions it plays («Real Madrid»
    of a list without links). Never when the two have a match each on the same day or fifteen years between them (a refounded club), never by a part of a name, and not for the Italian
    championship before 1929, where one name was three clubs (`italy_before.item` decides there). Returns the clubs joined."""
    from .clubs import norm

    teams = con.execute("select team_id, name, country, qid, tm from team where kind = 'club'").fetchall()
    known: dict[tuple[str, str], set[str]] = defaultdict(set)
    for t, n, land, q, tm in teams:
        if (q or tm) and n and land:
            known[norm(n), land].add(t)
    plays: dict[str, set[str]] = defaultdict(set)
    for t, c in con.execute("select distinct * from (select home_id, comp from claim.match union all select away_id, comp from claim.match)").fetchall():
        plays[t].add(c)
    days: dict[str, dict] = defaultdict(lambda: defaultdict(set))
    for t, d, o in con.execute("select distinct * from (select home_id, date, away_id from claim.match union all select away_id, date, home_id from claim.match) where date is not null").fetchall():
        days[t][d].add(o)
    out = []
    for t, n, land, q, tm in sorted(teams):
        if q or tm or not n or not plays[t] or "ITA.CH" in plays[t]:
            continue
        lands = {LANDS[c[:3]] for c in plays[t] if c[:3] in LANDS} or ({land} if land else set(LANDS.values()))
        who = {x for x_land in lands for x in known.get((norm(n), x_land), ())}
        near = lambda a, b: min((d.year for d in days[a]), default=0) <= max((d.year for d in days[b]), default=0) + 15 and min((d.year for d in days[b]), default=0) <= max((d.year for d in days[a]), default=9999) + 15
        if len(who) == 1 and (b := next(iter(who))) and near(t, b) and not any(d in days[b] and not o & days[b][d] for d, o in days[t].items()):
            out.append({"a": t, "b": b, "n": 0})
    if out:
        con.execute("create or replace temp table _join(a varchar, b varchar, n integer)")
        bulk(con, "_join", out)
        for table, col in (("claim.match", "home_id"), ("claim.match", "away_id"), ("claim.season_player", "team_id")):
            con.execute(f"update {table} x set {col} = j.b from _join j where x.{col} = j.a")
        con.execute("update team_name x set team_id = j.b, evidence = 'same whole name, same country' from _join j where x.team_id = j.a")
    return len(out)


def spells(con, reg) -> int:
    """data/history/club_spells.csv: matches lead a club to its heir (Halifax Town AFC to FC Halifax Town) because sources that know one number
    for both agree on them. Here every season goes back to the club that was playing; when the row has a name, only the seasons in which some
    source writes that name. No match is added, lost or joined: only whose it is. Returns the claims moved."""
    from . import clubs

    held = {q: t for t, q in con.execute("select team_id, qid from team where kind = 'club' and qid is not null").fetchall()}
    moved, touched = 0, set()
    for item, rows in sorted(clubs.spells().items()):
        t = held.get(clubs.same().get(item, (item,))[0])
        if not t:
            continue
        for r in rows:
            seasons = con.execute("""select season, mode(n) from (select season, comp, home_id t, home_name n from claim.match union all select season, comp, away_id, away_name from claim.match)
                where t = ? and cast(season[1:4] as integer) between ? and ? and (? = '' or comp = ?) and regexp_matches(coalesce(n, ''), ?) group by 1 order by 1""", [t, r["y0"], r["y1"], r["comp"], r["comp"], r["name"]]).fetchall()
            if not seasons:
                continue
            q = r["club"]
            to = held.get(q)
            if not to:
                x = clubs.known(q)
                here, name = set(reg.teams), (x.get("names") or [seasons[0][1] or q])[0]
                to = reg.team(name=name, qid=q, tm=x.get("tm"), country=x.get("country"))
                if to == t:                                          # the two items share one number of Transfermarkt: the heir keeps it
                    to = reg.team(name=name, country=x.get("country"), key=f"spell:{q}")
                    reg.teams[to]["qid"] = q
                if to not in here:
                    bulk(con, "team", [reg.teams[to]])
                held[q] = to
            ys = [s for s, _ in seasons]
            for table, col in (("claim.match", "home_id"), ("claim.match", "away_id"), ("claim.season_player", "team_id")):
                moved += con.execute(f"update {table} set {col} = ? where {col} = ? and season in (select unnest(?)) and (? = '' or comp = ?)", [to, t, ys, r["comp"], r["comp"]]).fetchall()[0][0]
            touched |= {t, to}
    con.execute("create or replace temp table _t as select unnest(?) as id", [sorted(touched)])
    con.execute("create or replace temp table _old as select * from team_name where team_id in (select id from _t)")
    con.execute("delete from team_name where team_id in (select id from _t)")
    con.execute("""insert into team_name select n.source_id, n.nm, null, n.id, min(y), max(y), any_value(o.evidence) from (
        select source_id, home_name nm, home_id id, cast(season[1:4] as integer) y from claim.match union all
        select source_id, away_name, away_id, cast(season[1:4] as integer) from claim.match) n left join _old o on o.source_id = n.source_id and o.name = n.nm
        where n.nm is not null and n.id in (select id from _t) group by 1, 2, 4""")
    return moved


def phases(con) -> int:
    """The cups of UEFA with a group or league phase have their qualifying rounds in summer: the date says which is which better than the heading of a
    source («Gruppe F» under a page of qualifiers, the play-offs of February). In 2020 the qualifiers ended on the first of October."""
    return con.execute("""update match set stage = case when date < case when y = 2020 then date '2020-10-05' else make_date(y, 9, 5) end then 'qualifying' end
        where comp in ('EUR.UCL', 'EUR.UEL', 'EUR.UECL') and y >= 1992 and date is not null
            and (date < case when y = 2020 then date '2020-10-05' else make_date(y, 9, 5) end) <> (coalesce(stage, '') = 'qualifying')
            and not (month(date) = 9 and coalesce(round, '') ilike '%qualif%')""").fetchall()[0][0]


def one_place(con) -> int:
    """A man has one place in a match. The same person twice in one line-up is two men with one surname (López of Saint-Étienne and López of Nancy, the
    Van de Kerkhof twins) that a source writes alike: on two sides the name stays his where he usually plays, on one side it is nobody's until
    a source tells them apart. Returns the places left with a name and no identity."""
    con.execute("""create or replace temp table _twice as select source_id, key, person_id, count(distinct side) sides from claim.lineup where person_id is not null
        group by all having count(*) > 1 and (count(distinct side) > 1 or count(*) filter (where role = 'start') > 1)""")
    con.execute("""create or replace temp table _home as with x as (select l.source_id, l.key, l.side, l.person_id, case when l.side = 0 then c.home_id else c.away_id end t from claim.lineup l join claim.match c using (source_id, key)
            where l.person_id in (select person_id from _twice)), n as (select person_id, t, count(*) n from x group by all)
        select x.source_id, x.key, x.side, x.person_id, row_number() over (partition by x.source_id, x.key, x.person_id order by n.n desc, x.side) r from (select distinct * from x) x join n using (person_id, t) join _twice using (source_id, key, person_id)""")
    return con.execute("""update claim.lineup l set person_id = null from _twice t join _home h using (source_id, key, person_id)
        where l.source_id = t.source_id and l.key = t.key and l.person_id = t.person_id and l.side = h.side and (h.r > 1 or t.sides = 1)""").fetchall()[0][0]


def by_day(con) -> int:
    """What by_opponent leaves apart: two sources give the same club, in the same competition, on the same day and side, with the same score,
    against two different clubs. It is one match all the same, so for that match the club is the one of the most trusted source that identifies it, or the
    second team when a source says so (the others link the club); the clubs stay
    two everywhere else (a second team linked to the first, a refounded club). An article that writes its own club on both sides never decides. A claim of that match without a day, or with another one, follows.
    Where one source has that opponent against both clubs in the season, they are two matches and one of the days is wrong. Returns the claims changed."""
    con.execute("create or replace temp table _rank(s varchar, r integer)")
    bulk(con, "_rank", [{"s": s, "r": _rank(s)[0]} for (s,) in con.execute("select distinct source_id from claim.match").fetchall()])
    n = 0
    for col, opp in (("home_id", "away_id"), ("away_id", "home_id"), ("home_id", "away_id")):
        con.execute(f"""create or replace temp table _day as with c as (select m.*, m.{col} x, m.{opp} y, r, t.anchor, regexp_matches(t.name, '( II|[(]A[)]|Amateure)$') is_ii from claim.match m join _rank on _rank.s = m.source_id join team t on t.team_id = m.{col}
                where hs is not null and date is not null and t.kind = 'club'),
            g as (select comp, season, date, y, hs, a_s, arg_min(x, (x = y, not is_ii, anchor = 'name', r, source_id, x)) best from c group by all having count(distinct x) > 1),
            twice as (select distinct comp, season, date, y, hs, a_s from c group by comp, season, date, y, hs, a_s, source_id having count(distinct x) > 1)
            , moved as (select c.comp, c.season, y, hs, a_s, c.x, arg_min(g.best, (c.date, g.best)) best from g join c using (comp, season, date, y, hs, a_s) anti join twice using (comp, season, date, y, hs, a_s)
                where c.x <> g.best and not exists (select 1 from c p join c q using (source_id, comp, season, y) where p.comp = c.comp and p.season = c.season and p.y = c.y and p.x = c.x and q.x = g.best) group by all)
            select m.source_id, m.key, moved.best from claim.match m join moved on moved.comp = m.comp and moved.season = m.season and moved.y = m.{opp} and moved.x = m.{col} and moved.hs = m.hs and moved.a_s = m.a_s""")
        n += con.execute("select count(*) from _day").fetchall()[0][0]
        con.execute(f"update claim.match m set {col} = d.best from _day d where m.source_id = d.source_id and m.key = d.key")
    return n


def groups(claims: list[dict]) -> list[list[tuple[dict, bool]]]:
    """The claims of one pair of clubs in one edition, as matches: [[(claim, swapped), …], …]."""
    matches: list[list[tuple[dict, bool]]] = []
    by_source: dict[str, list[dict]] = defaultdict(list)
    for c in claims:
        by_source[c["source_id"]].append(c)
    order = sorted(by_source, key=lambda s: (-len(by_source[s]), _rank(s)))
    for s in order:
        mine, again = [], []
        for c in sorted(by_source[s], key=lambda c: (c["date"] or date.max, -FULL[c.get("goals_told")], c["key"])):
            # two clubs meet once a day: the same source tells the match again (the article of the edition and the one of the final)
            # or tells it once more without a day: the dated line comes first in the order
            twin = next((o for o in mine if o["date"] == (c["date"] or o["date"]) and c["hs"] is not None and o["home_id"] == c["home_id"] and (o["hs"], o["a_s"]) == (c["hs"], c["a_s"])), None)
            again.append((c, twin)) if twin else mine.append(c)
        free = list(range(len(matches)))
        pairs = []
        for n, c in enumerate(mine):
            for k in free:
                o, _ = matches[k][0]
                swap = o["home_id"] != c["home_id"]
                same_score = (o["hs"], o["a_s"]) == ((c["a_s"], c["hs"]) if swap else (c["hs"], c["a_s"])) and c["hs"] is not None
                gap = abs((o["date"] - c["date"]).days) if o["date"] and c["date"] else None
                if gap is not None and gap > NEAR and not (len(mine) == 1 and len(free) == 1 and not swap and same_score):
                    continue
                if swap and (gap is None or gap > 1):
                    continue                  # the other order is the return match, unless the day is the same
                pairs.append((swap, gap if gap is not None else 999, not same_score, k, n))
        used_k, used_n = set(), set()
        for swap, _gap, _score, k, n in sorted(pairs):
            if k not in used_k and n not in used_n:
                matches[k].append((mine[n], swap))
                used_k.add(k), used_n.add(n)
        matches += [[(c, False)] for n, c in enumerate(mine) if n not in used_n]
        for c, twin in again:
            m = next(m for m in matches if any(x is twin for x, _ in m))
            m.append((c, next(sw for x, sw in m if x is twin)))
    return matches


def turned(matches: list[list[tuple[dict, bool]]]) -> list[list[tuple[dict, bool]]]:
    """A tie of a cup that one source writes the other way round and without a day («Lille-Lorient 1-0» for «Lorient-Lille 0-1»): the same score
    mirrored, told by sources that never have both, is one match. A league and a tie of two legs have both in the same source."""
    out: list[list[tuple[dict, bool]]] = []
    for m in matches:
        c, told = m[0][0], {x["source_id"] for x, _ in m}
        for o in out:
            p = o[0][0]
            days = [x["date"] for x, _ in o + m if x["date"]]
            near = not c["date"] or not p["date"] or max(days) - min(days) <= timedelta(10)
            if c["hs"] is not None and c["home_id"] == p["away_id"] and (c["hs"], c["a_s"]) == (p["a_s"], p["hs"]) and near and not told & {x["source_id"] for x, _ in o}:
                o += [(x, not sw) for x, sw in m]
                break
        else:
            out.append(m)
    return out


def _view(c: dict, swap: bool) -> dict:
    if not swap:
        return c
    c = dict(c)
    for a, b in (("home_id", "away_id"), ("hs", "a_s"), ("ht_h", "ht_a"), ("pen_h", "pen_a")):
        c[a], c[b] = c[b], c[a]
    return c


def decide(vals: list[tuple[str, str, object]]) -> tuple[object, str, str]:
    """(value, source, state) from (source, origin, value) without nulls; state: agreed | single | majority | conflict."""
    if not vals:
        return None, "", "none"
    origins: dict[object, set[str]] = defaultdict(set)
    for _, o, v in vals:
        origins[v].add(o)
    first = min(vals, key=lambda x: _rank(x[0]))
    if len(origins) == 1:
        return first[2], first[0], "agreed" if len(origins[first[2]]) > 1 else "single"
    top = sorted(origins.items(), key=lambda x: (-len(x[1]), str(x[0])))
    if len(top[0][1]) > len(top[1][1]):
        v = top[0][0]
        return v, min((x for x in vals if x[2] == v), key=lambda x: _rank(x[0]))[0], "majority"
    return first[2], first[0], "conflict"


FULL = {"complete": 2, "incomplete": 1, "partial": 1, "none": 0, None: 0}


OWN_ARTICLE = {"wikipedia_en_cups", "wikipedia_en_grids", "wikipedia_de_leagues", "wikipedia_en_finals", "wikipedia_it_finals", "wikipedia_it_before", "wikipedia_de", "wikipedia_fr_cups", "wikipedia_es_cups"}      # these read the article of the edition itself


def one_day(con) -> int:
    """A club plays one match a day: claims of the same two clubs on the same day with the same score are one match, whatever competition
    or edition each source writes (a Super Cup of 1996 played in 1997, a League Cup labelled with the season before, a Super Cup under
    the heading of the cup). The article of the edition decides, then the number of independent origins, then the order of `PRIORITY`.
    Returns the claims moved to another competition or edition."""
    origin = dict(con.execute("select source_id, coalesce(origin, source_id) from source").fetchall())
    rows = con.execute("""with x as (select source_id, key, comp, season, date, least(home_id, away_id) a, greatest(home_id, away_id) b,
            case when home_id < away_id then hs else a_s end f, case when home_id < away_id then a_s else hs end g from claim.match where date is not null and hs is not null)
        select * from x where (date, a, b, f, g) in (select (date, a, b, f, g) from x group by all having count(distinct comp || '|' || season) > 1) order by all""").fetchall()
    same: dict[tuple, list] = defaultdict(list)
    for s, k, comp, season, *match in rows:
        same[tuple(match)].append((s, k, (comp, season)))
    moved = []
    for claims in same.values():
        by: dict[tuple, set] = defaultdict(set)
        for s, _k, e in claims:
            by[e].add(s)
        best = min(by, key=lambda e: (not by[e] & OWN_ARTICLE, -len({origin.get(s, s) for s in by[e]}), min(_rank(s) for s in by[e]), e))
        moved += [{"source_id": s, "key": k, "comp": best[0], "season": best[1]} for s, k, e in claims if e != best]
    con.execute("create or replace temp table _day(source_id varchar, key varchar, comp varchar, season varchar)")
    bulk(con, "_day", moved)
    con.execute("update claim.match m set comp = d.comp, season = d.season from _day d where d.source_id = m.source_id and d.key = m.key")
    return len(moved)


def run(con) -> dict[str, int]:
    moved, apart = one_day(con), by_age(con)
    origin = dict(con.execute("select source_id, coalesce(origin, source_id) from source").fetchall())
    verdict = dict(con.execute("select source_id, verdict from source").fetchall())
    cards = {tuple(r) for r in con.execute("select distinct source_id, key from claim.card").fetchall()}
    cur = con.execute("select * from claim.match order by comp, season, source_id, key")
    cols = [d[0] for d in cur.description]
    pairs: dict[tuple, list[dict]] = defaultdict(list)
    for r in cur.fetchall():
        c = dict(zip(cols, r, strict=True))
        pairs[c["comp"], c["season"], *sorted((c["home_id"], c["away_id"]))].append(c)
    out, conflicts, link = [], [], []
    for key in sorted(pairs):
        ms = groups_split(pairs[key])
        ms.sort(key=lambda m: (m[0][0]["date"] or date.max, m[0][0]["key"]))
        seq: Counter = Counter()
        for m in ms:
            vs = [_view(c, s) for c, s in m]
            shoot = {(c["pen_h"], c["pen_a"]): (c["hs"], c["a_s"]) for c in vs if c["pen_h"] is not None and c["hs"] is not None and c["hs"] == c["a_s"]}
            for c in vs:                                         # a source that writes the shoot-out as the score (Tranmere-Forest 1-4 for 0-0, 1-4 on penalties)
                if c["hs"] is not None and c["hs"] != c["a_s"] and (c["hs"], c["a_s"]) in shoot:
                    (c["hs"], c["a_s"]), c["goals_told"] = shoot[c["hs"], c["a_s"]], "none"
            lead = min(vs, key=lambda c: _rank(c["source_id"]))
            pair = (lead["home_id"], lead["away_id"])
            seq[pair] += 1
            mid = canonical_id("match", "history", "|".join((lead["comp"], lead["season"], *pair, str(seq[pair]))))
            told = lambda f, vs=vs: [(c["source_id"], origin.get(c["source_id"], c["source_id"]), f(c)) for c in vs if f(c) is not None]
            score, s_src, s_state = decide(told(lambda c: (c["hs"], c["a_s"]) if c["hs"] is not None else None))
            day, d_src, d_state = decide(told(lambda c: c["date"]))
            pens, _, p_state = decide(told(lambda c: (c["pen_h"], c["pen_a"]) if c["pen_h"] is not None else None))
            for field, (v, src, state), f in (("score", (score, s_src, s_state), lambda c: (c["hs"], c["a_s"]) if c["hs"] is not None else None),
                                              ("date", (day, d_src, d_state), lambda c: c["date"]),
                                              ("shoot-out", (pens, _, p_state), lambda c: (c["pen_h"], c["pen_a"]) if c["pen_h"] is not None else None)):
                if state in ("majority", "conflict"):
                    for s, _o, other in told(f):
                        if other != v:
                            conflicts.append({"match_id": mid, "field": field, "source_a": src, "value_a": _show(v), "source_b": s, "value_b": _show(other),
                                              "decision": "open" if state == "conflict" and field != "date" else src,
                                              "reason": "one origin against one" if state == "conflict" else "more independent origins"})
            agree = [c for c in vs if c["hs"] is None or (c["hs"], c["a_s"]) == score]
            g = max(agree, key=lambda c: (FULL[c["goals_told"]], tuple(-x if isinstance(x, int) else 0 for x in _rank(c["source_id"])[:1])))
            ln = max(vs, key=lambda c: (FULL[c["lineup_told"]], -_rank(c["source_id"])[0]))
            first = lambda f, vs=vs: next((c[f] for c in sorted(vs, key=lambda c: _rank(c["source_id"])) if c[f] is not None), None)
            srcs = {c["source_id"] for c in vs}
            out.append({"match_id": mid, "comp": lead["comp"], "season": lead["season"], "y": int(lead["season"][:4]), "date": day, "home_id": pair[0], "away_id": pair[1],
                        "hs": score[0] if score else None, "a_s": score[1] if score else None, "pen_h": pens[0] if pens else None, "pen_a": pens[1] if pens else None,
                        **{f: first(f) for f in ("stage", "round", "grp", "leg", "neutral", "ht_h", "ht_a", "aet", "status", "venue", "city", "referee", "attendance")},
                        "n_sources": len(srcs), "n_origins": len({origin.get(s, s) for s in srcs}), "score_state": s_state, "score_source": s_src or None,
                        "goal_source": g["source_id"] + "|" + g["key"] if FULL[g["goals_told"]] else None, "goal_state": g["goals_told"] or "none",
                        "lineup_source": ln["source_id"] + "|" + ln["key"] if FULL[ln["lineup_told"]] else None,
                        "card_source": next((c["source_id"] + "|" + c["key"] for c in vs if (c["source_id"], c["key"]) in cards), None),
                        "publishable": any(verdict.get(s) == "publishable" for s in srcs)})
            link += [{"source_id": c["source_id"], "key": c["key"], "match_id": mid} for c, _ in m]
    bulk(con, "match", out)
    bulk(con, "conflict", conflicts)
    con.execute("create temp table _link(source_id varchar, key varchar, match_id varchar)")
    bulk(con, "_link", link)
    con.execute("update claim.match m set match_id = l.match_id from _link l where l.source_id = m.source_id and l.key = m.key")
    return {"claims": len(link), "in another edition": moved, "namesakes by age": apart, "matches": len(out), "conflicts": len(conflicts), "people joined by their goals": sum(by_goals(con) for _ in range(3)) + by_same_goal(con), "one man under two identifiers": by_bridge(con), "by their national team": by_nation(con), "disputed scorers": scorers(con), "names of two men": one_place(con), "phase by date": phases(con)}


def _same_name(xs: set[str], ys: set[str]) -> str | None:
    """`full` when a whole name agrees (two words or more; first and last word are enough), `surname` when the last word agrees and nothing
    speaks against it, `initial` when the first name is only its initial («B. Charlton»)."""
    got = None
    for x in xs:
        for y in ys:
            a, b = x.split(), y.split()
            if not a or not b or a[-1] != b[-1]:
                continue
            if len(a) > 1 and len(b) > 1 and a[0] == b[0]:
                return "full"
            if len(a) == 1 or len(b) == 1:
                got = got or "surname"
            elif min(len(a[0]), len(b[0])) == 1 and a[0][0] == b[0][0]:
                got = "initial"
    return got


def by_age(con, young: int = 14, old: int = 52) -> int:
    """A goal, a sheet or a card of a man who was a child, or not born, that year is of a namesake: the article links the wrong one. The claim
    stays, with the name the source gives, under a person of that source alone. Returns the people set apart."""
    con.execute("create or replace temp table born (qid varchar, born integer)")
    rows = [(r["qid"], int(r["born"])) for r in people.long_careers()]
    if rows:
        con.executemany("insert into born values (?, ?)", rows)
    con.execute("create or replace temp table birth as select p.person_id, p.name, coalesce(year(p.dob), b.born) y from person p left join born b on b.qid = p.qid where coalesce(year(p.dob), b.born) is not null")
    origin = dict(con.execute("select source_id, coalesce(origin, source_id) from source").fetchall())     # the articles and the season tables of one Wikipedia share their links
    off = lambda y: f"(cast({y}[1:4] as integer) + 1 - b.y < {young} or cast({y}[1:4] as integer) - b.y > {old})"
    seen: dict[tuple[str, str], str] = {}

    def namesake(source: str, p: str, name: str) -> str:
        k = (origin.get(source, source), p)
        if k not in seen:
            seen[k] = canonical_id("person", "history", f"{k[0]}|{p}|namesake")
            con.execute("insert into person (person_id, name, anchor, basis) values (?, ?, ?, 'namesake: not of that age')", [seen[k], name, source])
        return seen[k]

    for table in ("goal", "lineup", "card", "kick"):
        for s, key, p, name in con.execute(f"""select distinct x.source_id, x.key, x.person_id, coalesce(x.name, b.name) from claim.{table} x join claim.match m using (source_id, key) join birth b on b.person_id = x.person_id
                where {off("m.season")} order by all""").fetchall():
            con.execute(f"update claim.{table} set person_id = ? where source_id = ? and key = ? and person_id = ?", [namesake(s, p, name), s, key, p])
    for s, season, p, name in con.execute(f"select distinct x.source_id, x.season, x.person_id, coalesce(x.name, b.name) from claim.season_player x join birth b on b.person_id = x.person_id where {off('x.season')} order by all").fetchall():
        con.execute("update claim.season_player set person_id = ? where source_id = ? and season = ? and person_id = ?", [namesake(s, p, name), s, season, p])
    return len(seen)


def by_goals(con, share: float = 0.9) -> int:
    """People that a source knows only by name, joined to an identified person by what they did: a goal for the same side of the same match.
    One goal with the whole name is enough, or with the initial and the surname at the same minute; a bare surname needs two
    goals at the same minute; whoever has two candidates stays apart. Returns the people joined: a second pass finds those whose witness was
    himself only a name in the first."""
    rows = con.execute("""with g as (select m.match_id, case when c.home_id = m.home_id then g.side else 1 - g.side end side, g.source_id, g.person_id, g.name, g.minute,
            p.name full_name, p.qid is null and p.tm is null weak from claim.goal g join claim.match c on c.source_id = g.source_id and c.key = g.key join match m on m.match_id = c.match_id
            join person p on p.person_id = g.person_id where g.kind is distinct from 'o')
        select a.person_id, a.name, a.full_name, b.person_id, b.name, b.full_name, a.match_id, bool_or(a.minute = b.minute) from g a join g b on a.match_id = b.match_id and a.side = b.side and a.source_id <> b.source_id
        where a.weak and not b.weak group by all""").fetchall()
    forms: dict[tuple, set[str]] = {}

    def names(shown, full):
        if (shown, full) not in forms:
            forms[shown, full] = {norm(re.sub(r"\s*\([^)]*\)$", "", x)) for x in (shown, full) if x}
        return forms[shown, full]

    votes: dict[str, dict[str, dict[str, set]]] = defaultdict(lambda: defaultdict(lambda: {"full": set(), "surname": set()}))
    for a, an, af, b, bn, bf, mid, same_minute in rows:
        how = _same_name(names(an, af), names(bn, bf))
        if how == "full" or (how and same_minute):
            votes[a][b]["surname" if how == "surname" else "full"].add(mid)
    join = []
    for a, by in sorted(votes.items()):
        n = {b: len(v["full"] | v["surname"]) for b, v in by.items()}
        b = max(sorted(n), key=n.get)
        if n[b] >= share * sum(n.values()) and (by[b]["full"] or len(by[b]["surname"]) >= 2):
            join.append({"a": a, "b": b, "n": n[b]})
    return _join_people(con, join, "same goals")


def by_same_goal(con) -> int:
    """Two people that no source identifies, with the same whole name (two words at least), who scored for the same side of the same match at
    the same minute: one man, and so along the chain of three or more sources. Returns the people joined."""
    rows = con.execute("""with g as (select m.match_id, case when c.home_id = m.home_id then g.side else 1 - g.side end side, g.source_id, g.person_id, g.minute, p.name
            from claim.goal g join claim.match c on c.source_id = g.source_id and c.key = g.key join match m on m.match_id = c.match_id
            join person p on p.person_id = g.person_id where g.kind is distinct from 'o' and g.minute is not null and p.qid is null and p.tm is null)
        select a.person_id, a.name, b.person_id, b.name, count(distinct a.match_id) from g a join g b on a.match_id = b.match_id and a.side = b.side and a.minute = b.minute
            and a.source_id <> b.source_id and a.person_id > b.person_id group by all order by all""").fetchall()
    name = lambda x: norm(re.sub(r"\s*\([^)]*\)$", "", x or ""))
    up: dict[str, str] = {}

    def first(x: str) -> str:
        while x in up:
            x = up[x]
        return x

    seen: dict[str, int] = {}
    for a, an, b, bn, n in rows:
        if name(an) == name(bn) and " " in name(an):
            seen[a], seen[b] = max(n, seen.get(a, 0)), max(n, seen.get(b, 0))
            x, y = sorted((first(a), first(b)))
            if x != y:
                up[y] = x
    return _join_people(con, [{"a": a, "b": first(a), "n": seen[a]} for a in sorted(up)], "same goals")


def by_bridge(con, minimum: int = 2) -> int:
    """One man under two identifiers that nobody links: the item of an article and a Transfermarkt profile with the same name, who scored the
    same goals (match, side, minute) at least `minimum` times, and neither with anybody else of that name. Returns the people joined."""
    rows = con.execute("""with g as (select m.match_id, case when c.home_id = m.home_id then g.side else 1 - g.side end side, g.minute, g.person_id, p.name, p.qid, p.tm
            from claim.goal g join claim.match c on c.source_id = g.source_id and c.key = g.key join match m on m.match_id = c.match_id
            join person p on p.person_id = g.person_id where g.kind is distinct from 'o' and g.minute is not null)
        select a.person_id, a.qid, a.name, b.person_id, b.name, count(distinct a.match_id || a.minute) n from g a join g b on a.match_id = b.match_id and a.side = b.side and a.minute = b.minute
        where a.qid is not null and a.tm is null and b.tm is not null and b.qid is null group by all having n >= ? order by all""", [minimum]).fetchall()
    name = lambda x: norm(re.sub(r"\s*\([^)]*\)$", "", x or ""))
    same = [r for r in rows if name(r[2]) == name(r[4])]
    a, b = Counter(r[0] for r in same), Counter(r[3] for r in same)
    join = [r for r in same if a[r[0]] == b[r[3]] == 1]
    con.executemany("update person set qid = ? where person_id = ?", [(r[1], r[3]) for r in join]) if join else None
    return _join_people(con, [{"a": r[0], "b": r[3], "n": r[5]} for r in join], "same goals")


def by_nation(con, years: int = 6) -> int:
    """People that a source knows only by name, joined to the only identified person with the same whole name who played or scored for the
    same national team within `years` years (qualifiers name the scorers of a team whose finals we know). Returns the people joined."""
    rows = con.execute("""with x as (select g.person_id, case when g.side = 0 then c.home_id else c.away_id end team, cast(c.season[1:4] as integer) y
            from claim.goal g join claim.match c using (source_id, key) where g.kind is distinct from 'o'
            union select l.person_id, case when l.side = 0 then c.home_id else c.away_id end, cast(c.season[1:4] as integer) from claim.lineup l join claim.match c using (source_id, key)),
        n as (select x.person_id, x.team, min(y) a, max(y) b, any_value(p.name) nm, any_value(p.qid is null and p.tm is null) weak from x join team t on t.team_id = x.team and t.kind = 'national'
              join person p on p.person_id = x.person_id group by 1, 2)
        select * from n""").fetchall()
    strong: dict[tuple, list] = defaultdict(list)
    for pid, team, a, b, nm, weak in rows:
        if not weak:
            strong[team, norm(nm or "")].append((pid, a, b))
    found: dict[str, set] = defaultdict(set)
    for pid, team, a, b, nm, weak in rows:
        if weak and len(norm(nm or "").split()) > 1:
            found[pid] |= {s for s, x, y in strong[team, norm(nm)] if x - years <= b and a <= y + years}
    return _join_people(con, [{"a": a, "b": next(iter(bs)), "n": 1} for a, bs in sorted(found.items()) if len(bs) == 1], "same name and national team")


def _join_people(con, join: list[dict], why: str) -> int:
    con.execute("create or replace temp table _who(a varchar, b varchar, n integer)")
    bulk(con, "_who", join)
    for table, col in (("claim.goal", "person_id"), ("claim.goal", "assist_id"), ("claim.lineup", "person_id"), ("claim.card", "person_id"), ("claim.kick", "person_id"), ("claim.season_player", "person_id")):
        con.execute(f"update {table} x set {col} = j.b from _who j where x.{col} = j.a")
    con.execute("update person_link x set person_id = j.b, status = 'corroborated', evidence = ? || ':' || j.n from _who j where x.person_id = j.a", [why])
    con.execute("delete from person where person_id in (select a from _who)")
    return len(join)


def scorers(con) -> int:
    """Matches whose scorers two sources tell in full and differently: a row of `conflict` for each source that names somebody else. A name
    is «somebody else» only when neither the identity nor any word of the name agrees (two spellings of one player are no conflict)."""
    rows = con.execute("""with c as (select match_id, source_id, key from claim.match where goals_told = 'complete' and hs + a_s > 0),
        k as (select match_id from c group by 1 having count(*) > 1)
        select m.match_id, m.goal_source, c.source_id || '|' || c.key, case when x.home_id = m.home_id then g.side else 1 - g.side end, g.person_id, coalesce(p.name, ''), coalesce(g.name, ''), coalesce(g.kind, '')
        from match m join k using (match_id) join c using (match_id) join claim.match x on x.source_id = c.source_id and x.key = c.key
        join claim.goal g on g.source_id = c.source_id and g.key = c.key left join person p on p.person_id = g.person_id where m.score_state <> 'conflict'
        order by 1, 3, 4, g.n, 5, 6, 7, 8""").fetchall()
    told: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    lead = {}
    for mid, gs, src, side, pid, a, b, kind in rows:
        lead[mid] = gs
        words = {w for w in norm(f"{a} {b}").split() if len(w) > 2}
        told[mid][src].append((side, pid, words, kind == "o", b or a))
    out, doubt = [], []
    for mid, by in sorted(told.items()):
        ref = by.get(lead[mid])
        if not ref:
            continue
        for src, gs in sorted(by.items()):
            if src == lead[mid] or len(gs) != len(ref):
                continue
            left, extra = list(ref), []
            for g in sorted(gs, key=lambda g: g[1] or ""):
                hit = next((r for r in left if r[0] == g[0] and r[1] == g[1]), None) or next((r for r in left if r[0] == g[0] and _alike(r[2], g[2])), None)
                left.remove(hit) if hit else extra.append(g)
            if extra:
                for counted, xs in ((True, left), (False, extra)):
                    doubt += [{"match_id": mid, "person_id": p, "source_id": src.split("|")[0], "counted": counted, "goals": n} for p, n in sorted(Counter(x[1] for x in xs if x[1] and not x[3]).items())]
                out.append({"match_id": mid, "field": "scorers", "source_a": lead[mid].split("|")[0], "value_a": ", ".join(sorted(x[4] for x in left)), "source_b": src.split("|")[0],
                            "value_b": ", ".join(sorted(x[4] for x in extra)), "decision": "open", "reason": "two full lists of scorers differ"})
    bulk(con, "conflict", out)
    bulk(con, "contested", doubt)
    return len(out)


def _alike(xs: set[str], ys: set[str]) -> bool:
    """Two shown names of one goal: a word in common, or one letter or two away («Nordhal», «Nordahl»). Only to say that two lists agree:
    never used to join people."""
    return bool(xs & ys) or any(len(x) > 4 and len(y) > 4 and SequenceMatcher(None, x, y).ratio() >= 0.84 for x in xs for y in ys)


CALENDAR = "wikipedia_it_before"                # the full calendar of a championship played in groups


def listed(matches: list[list[tuple[dict, bool]]]) -> list[list[tuple[dict, bool]]]:
    """Where the calendar lists every match, a line it does not have, with the score of one it has and a day near to it, is that match with
    another day (two club articles that disagree), not one more. A line with another score stays a match of its own, to be looked at."""
    known = [m for m in matches if any(c["source_id"] == CALENDAR for c, _ in m)]
    out = list(known)
    for m in (m for m in matches if m not in known):
        c = m[0][0]
        near = [(abs((o["date"] - c["date"]).days), n) for n, k in enumerate(known) for o in (k[0][0],) if o["date"] and c["date"] and (o["hs"], o["a_s"]) == (c["hs"], c["a_s"])]
        if near and min(near)[0] <= NEAR:
            known[min(near)[1]] += m
        else:
            out.append(m)
    return out


def groups_split(claims: list[dict]) -> list[list[tuple[dict, bool]]]:
    """Home and away legs apart (the usual case), then what is left together: a neutral ground can be written either way."""
    a = min(c["home_id"] for c in claims)
    if comps.round_robin(claims[0].get("comp"), claims[0].get("season")):
        # a double round-robin has one match for each pair and ground: another date is a wrong date, never another match
        sides = [[(c, False) for c in claims if (c["home_id"] == a) == s] for s in (True, False)]
        return [m for m in sides if m]
    if claims[0].get("comp") == "ITA.CH" and any(c["source_id"] == CALENDAR for c in claims):
        return [m for s in (True, False) for m in listed(groups([c for c in claims if (c["home_id"] == a) == s]))]
    if all(c["home_id"] == a for c in claims):
        return groups(claims)
    sides = [[c for c in claims if (c["home_id"] == a) == s] for s in (True, False)]
    out = groups(sides[0]) + groups(sides[1])
    # one-source matches of the two orders on the same day are one match on neutral ground
    merged: list[list[tuple[dict, bool]]] = []
    for m in sorted(out, key=lambda m: (min(_rank(c["source_id"]) for c, _ in m), str(m[0][0]["date"]))):
        c = m[0][0]
        for o in merged:
            p = o[0][0]
            days = [next((x["date"] for x, _ in g if x["date"]), None) for g in (o, m)]
            if (p["home_id"] != c["home_id"] and all(days) and abs((days[0] - days[1]).days) <= 1
                    and not ({x["source_id"] for x, _ in o} & {x["source_id"] for x, _ in m})):
                o += [(x, not s) for x, s in m]
                break
        else:
            merged.append(list(m))
    return turned(merged)


def _show(v) -> str:
    return "–".join(map(str, v)) if isinstance(v, tuple) else str(v)
