"""`python -m trivela_data.global_history build`: the whole experimental warehouse from the pinned sources, in one go."""

from __future__ import annotations

import csv
import importlib
import time

from . import census, club_coverage, clubs, coverage, cup_format, people, reconcile
from .store import DB, HERE, PLATFORM, Register, bulk, create

READERS = ("existing", "early_world_cups", "england", "united", "league_grids", "openfootball", "internationals", "cup_articles", "finals", "german_articles", "german_leagues", "club_world_cup", "italy_before", "club_articles", "romance_cups", "itwiki_seasons", "asroma")  # modules of readers/, in order: the anchors of identity first


def catalogue() -> list[dict]:
    with (HERE / "sources.csv").open(encoding="utf-8") as f:
        rows = [{k: v or None for k, v in r.items()} for r in csv.DictReader(f)]
    kept_apart = [r["source_id"] for r in rows if "ODBL" in (r["licence"] or "").upper()]
    if kept_apart:
        raise ValueError(f"ODbL sources live in an archive of their own (openligadb.py), never here: {kept_apart}")
    return rows


def nameless(con) -> int:
    """Drop the matches of an article that leaves the opponent blank (a round not drawn yet, a line half written): who played is not known.
    Transfermarkt also has blank names, but it tells the club by its number."""
    where = "from claim.match where source_id like 'wikipedia%' and (coalesce(trim(home_name), '') = '' or coalesce(trim(away_name), '') = '')"
    n = con.execute(f"select count(*) {where}").fetchone()[0]
    for t in ("goal", "lineup", "card", "kick", "stat"):
        con.execute(f"delete from claim.{t} where (source_id, key) in (select (source_id, key) {where})")
    con.execute(f"delete {where}")
    return n


def build(path=None, readers=READERS, log=print):
    t0 = time.time()
    con = create(path or DB)
    bulk(con, "source", catalogue())
    reg = Register(con, PLATFORM)
    for name in readers:
        got = importlib.import_module(f".readers.{name}", __package__).load(con, reg)
        log(f"{name}: {got} ({time.time() - t0:.0f} s)")
    log(f"matches without an opponent, dropped: {nameless(con)}")
    unknown = con.execute("select distinct source_id from claim.match where source_id not in (select source_id from source)").fetchall()
    if unknown:
        raise ValueError(f"claims of sources without a line in sources.csv: {unknown}")
    women = [r for r in con.execute("select distinct source_id, doc, home_name, away_name from claim.match").fetchall() if clubs.WOMEN.search(r[2] or "") or clubs.WOMEN.search(r[3] or "")]
    if women:
        raise ValueError(f"women's football in a men's warehouse: {women[:5]}")
    log(f"names decided with the squads of Wikidata: {people.record()}")
    reg.write()
    con.execute("""insert into team_name select source_id, nm, null, id, min(y), max(y), null from (
        select source_id, home_name nm, home_id id, cast(season[1:4] as integer) y from claim.match union all
        select source_id, away_name, away_id, cast(season[1:4] as integer) from claim.match) where nm is not null group by 1, 2, 4""")
    log(f"names resolved by fixtures: {reconcile.by_fixtures(con, reg)}")
    log(f"clubs joined by their matches: {[reconcile.by_opponent(con) for _ in range(3)]}; one match, two clubs: {reconcile.by_day(con)} claims; clubs joined by their whole name: {reconcile.by_name(con)}")
    log(f"claims given back to the club of their season: {reconcile.spells(con, reg)}; participations: {census.load(con, reg)}")
    log(f"clubs that had only a number and now have a name: {reconcile.named(con)}")
    log(f"reconciled: {reconcile.run(con)} ({time.time() - t0:.0f} s)")
    log(f"cups: {cup_format.run(con)}")
    log(f"coverage rows: {coverage.run(con)} ({time.time() - t0:.0f} s)")
    log(f"club seasons: {club_coverage.run(con)} ({time.time() - t0:.0f} s)")
    con.execute("checkpoint")
    return con
