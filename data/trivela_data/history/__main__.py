"""python -m trivela_data.history pin | build | report --club roma | scorers --club roma [--comp IT1] [--from 1990] [--to 2025]

`pin` lists the season articles of every followed club (Wikidata) and reads their current revisions, `build` writes
data/static/club_history.json from the pinned pages (deterministic: same pages, same file).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter

from ..paths import ROOT
from . import comps, coverage, facts, store


def main() -> None:
    ap = argparse.ArgumentParser(prog="trivela_data.history")
    ap.add_argument("cmd", choices=("pin", "build", "report", "scorers", "stats"))
    ap.add_argument("--club")
    ap.add_argument("--comp")
    ap.add_argument("--from", dest="y0", type=int)
    ap.add_argument("--to", dest="y1", type=int)
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "pin":
        store.pin()
    elif a.cmd == "build":
        d = store.write()
        print(json.dumps(store.stats(d), ensure_ascii=False, indent=1))
    elif a.cmd == "stats":
        print(json.dumps(store.stats(facts.load()), ensure_ascii=False, indent=1))
    elif a.cmd == "scorers":
        c = facts.con()
        for r in facts.scorers(c, a.top, club=a.club, comp=a.comp, classes=None if a.comp else comps.OFFICIAL, y0=a.y0, y1=a.y1):
            print(f"{r['place']:>3}. {r['name']:<32} {r['goals']:>4}  rig. {r['pens']:<3} {'dubbi ' + str(r['doubt']) if r['doubt'] else '':<9} {r['from']}→{r['to']}")
        if a.comp:
            print("complete by the format:", facts.Totals().complete(a.comp, a.y0 or 1929, a.y1 or 2025, a.club))
    else:
        out = (ROOT / "review" if not a.out else ROOT / a.out)
        out.mkdir(parents=True, exist_ok=True)
        d = facts.load()
        for club in [a.club] if a.club else sorted(d["pages"]):
            rows = coverage.matrix(d, club)
            (out / f"history-{club}.csv").write_text(coverage.to_csv(rows), encoding="utf-8")
            print(club, Counter(r["matches_state"] for r in rows), Counter(r["scorers_state"] for r in rows))


if __name__ == "__main__":
    main()
