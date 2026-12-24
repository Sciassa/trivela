"""`python -m trivela_data.global_history <command>`: see docs/history/GLOBAL_HISTORY_MASTER_PLAN.md.

fetch      download what is pinned and not yet here, checked by checksum: articles and files (network)
build      rebuild data/warehouse/history.duckdb from the pinned sources
report     rewrite the committed reports (matrix, conflicts, benchmarks) from the warehouse
parity     what the warehouse lost since the last accepted build (`--accept` writes the new baseline when nothing is unexplained)
club       what is known of a club, the same questions for all: `club "Halifax Town" [competition …]`, `--family` adds the companies before and after
query      run one SQL statement on the warehouse, read only
clubs      refresh the names of clubs from Wikidata            (network)
men        check that every item linked as a player is a man          (network)
fetch-openligadb  a new reading of OpenLigaDB, 2026/27                (network)
openligadb        rebuild its separate archive and its report (ODbL: openligadb.py)
census-pin        lists and all-time tables of the census, facts of its clubs, their season articles (network)
census            how many clubs each country has, from the pinned lists
queue-check       find the titles of the queue that are no season article  (network)
queue-pin         read the first articles of the acquisition queue             (network)
pin-grids  record the revisions of the league season articles  (network)
"""

from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="trivela_data.global_history", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["fetch", "build", "report", "query", "club", "parity", "clubs", "men", "fetch-openligadb", "openligadb", "census-pin", "census", "queue-check", "queue-pin", "pin-grids"])
    ap.add_argument("sql", nargs="?")
    ap.add_argument("more", nargs="*")
    ap.add_argument("--family", action="store_true")
    ap.add_argument("--accept", action="store_true")
    a = ap.parse_args()
    if a.command == "fetch":
        from . import pins, wiki

        for source, s in sorted(pins.load().items()):
            for f in s["files"]:
                pins.path(source, f)
            print(source, len(s["files"]), "files", flush=True)
        for name, lang in wiki.COLLECTIONS.items():
            p = wiki.Pages(name, lang)
            print(name, len(p.refs), "articles,", p.restore(), "downloaded", flush=True)
    elif a.command == "build":
        from .build import build

        build().close()
    elif a.command == "report":
        from .report import write

        write()
    elif a.command == "query":
        import duckdb

        from .store import DB

        print(duckdb.connect(str(DB), read_only=True).sql(a.sql))
    elif a.command == "parity":
        import duckdb

        from . import parity
        from .store import DB

        raise SystemExit(bool(parity.check(duckdb.connect(str(DB)), a.accept)))
    elif a.command == "club":
        import duckdb

        from .club_view import show
        from .store import DB

        show(duckdb.connect(str(DB)), a.sql, a.more or None, a.family)
    elif a.command == "clubs":
        from .clubs import fetch

        print(fetch())
    elif a.command == "men":
        import duckdb

        from .people import verify
        from .store import DB

        verify([q for (q,) in duckdb.connect(str(DB), read_only=True).execute("select distinct external_id from person_link where provider = 'wikidata'").fetchall()])
    elif a.command == "census-pin":
        from . import census

        census.pin()
        items = sorted({p["club"] for p in census.participations() if p["club"][0] == "Q"})
        census.fetch_facts(items)
        census.fetch_season_pages(items)
    elif a.command == "queue-check":
        from . import acquisition

        print(acquisition.check())
    elif a.command == "queue-pin":
        from . import acquisition

        print(acquisition.pin())
    elif a.command == "census":
        from . import census

        print(census.count())
    elif a.command == "fetch-openligadb":
        from .openligadb import fetch

        fetch()
    elif a.command == "openligadb":
        from .openligadb import build, report

        build().close()
        report()
    else:
        from .readers.league_grids import pin

        print("missing:", pin())


if __name__ == "__main__":
    main()
