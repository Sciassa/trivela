"""`python -m trivela_data.global_history <command>`: see docs/history/GLOBAL_HISTORY_MASTER_PLAN.md.

build      rebuild data/warehouse/history.duckdb from the pinned sources
report     rewrite the committed reports (matrix, conflicts, benchmarks) from the warehouse
query      run one SQL statement on the warehouse, read only
clubs      refresh the names of clubs from Wikidata            (network)
pin-grids  record the revisions of the league season articles  (network)
"""

from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="trivela_data.global_history", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "report", "query", "clubs", "pin-grids"])
    ap.add_argument("sql", nargs="?")
    a = ap.parse_args()
    if a.command == "build":
        from .build import build

        build().close()
    elif a.command == "report":
        from .report import write

        write()
    elif a.command == "query":
        import duckdb

        from .store import DB

        print(duckdb.connect(str(DB), read_only=True).sql(a.sql))
    elif a.command == "clubs":
        from .clubs import fetch

        print(fetch())
    else:
        from .readers.league_grids import pin

        print("missing:", pin())


if __name__ == "__main__":
    main()
