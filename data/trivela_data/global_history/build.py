"""`python -m trivela_data.global_history build`: the whole experimental warehouse from the pinned sources, in one go."""

from __future__ import annotations

import csv
import importlib
import time

from . import coverage, reconcile
from .store import DB, HERE, PLATFORM, Register, bulk, create

READERS = ("existing", "early_world_cups", "england", "united", "league_grids", "openfootball", "internationals", "cup_articles", "finals", "italy_before", "club_articles", "itwiki_seasons")  # modules of readers/, in order: the anchors of identity first


def catalogue() -> list[dict]:
    with (HERE / "sources.csv").open(encoding="utf-8") as f:
        return [{k: v or None for k, v in r.items()} for r in csv.DictReader(f)]


def build(path=None, readers=READERS, log=print):
    t0 = time.time()
    con = create(path or DB)
    bulk(con, "source", catalogue())
    reg = Register(con, PLATFORM)
    for name in readers:
        got = importlib.import_module(f".readers.{name}", __package__).load(con, reg)
        log(f"{name}: {got} ({time.time() - t0:.0f} s)")
    unknown = con.execute("select distinct source_id from claim.match where source_id not in (select source_id from source)").fetchall()
    if unknown:
        raise ValueError(f"claims of sources without a line in sources.csv: {unknown}")
    reg.write()
    con.execute("""insert into team_name select source_id, nm, null, id, min(y), max(y), null from (
        select source_id, home_name nm, home_id id, cast(season[1:4] as integer) y from claim.match union all
        select source_id, away_name, away_id, cast(season[1:4] as integer) from claim.match) where nm is not null group by 1, 2, 4""")
    log(f"names resolved by fixtures: {reconcile.by_fixtures(con, reg)}")
    log(f"clubs joined by their matches: {[reconcile.by_opponent(con) for _ in range(3)]}")
    log(f"reconciled: {reconcile.run(con)} ({time.time() - t0:.0f} s)")
    log(f"coverage rows: {coverage.run(con)} ({time.time() - t0:.0f} s)")
    con.execute("checkpoint")
    return con
