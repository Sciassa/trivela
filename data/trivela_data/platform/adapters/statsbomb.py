"""StatsBomb Open Data adapter (evaluation only).

StatsBomb publishes its open data under its own user agreement, not an open licence: the registry keeps it in
`evaluation` (sandbox schema, never gold, never in the public release) until the redistribution terms are reviewed.
By default only `competitions.json` is ingested (competitions and seasons available); match lists are opt-in
(TRIVELA_STATSBOMB_MATCHES=1) and events are not ingested at all. Men's football only: a competition enters the
sandbox only when StatsBomb says `competition_gender: male` (a missing value is not enough).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from .. import perimeter
from ..paths import STAGING
from ..util import download, sha256_file, temp_table
from .base import Adapter, Discovery, FetchResult

REPO = "https://github.com/statsbomb/open-data"
RAW = "https://raw.githubusercontent.com/statsbomb/open-data/{ref}/data/"
P = "statsbomb"


class StatsBomb(Adapter):
    source_id = "statsbomb_open"
    dataset_id = "open-data"

    def discover(self, pin: dict | None = None) -> Discovery:
        self.check_allowed()
        out = subprocess.run(["git", "ls-remote", REPO, "HEAD"], check=True, capture_output=True, text=True, timeout=120)
        commit = out.stdout.split()[0]
        return Discovery(version=commit[:12], upstream_ref=f"commit:{commit}", extra={"commit": commit})

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        self.check_allowed()
        commit = discovery.extra["commit"]
        final = dest / discovery.version
        if not final.exists():
            tmp = staging / "statsbomb.fetch"
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            base = RAW.format(ref=commit)
            download(base + "competitions.json", tmp / "competitions.json", staging=staging, timeout=120)
            if os.environ.get("TRIVELA_STATSBOMB_MATCHES") == "1":
                comps = json.loads((tmp / "competitions.json").read_text(encoding="utf-8"))
                for c in (c for c in comps if perimeter.statsbomb_ok(c)):     # never a women's match list
                    rel = f"matches/{c['competition_id']}/{c['season_id']}.json"
                    (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                    download(base + rel, tmp / rel, staging=staging, timeout=300)
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(final)
        files = {str(f.relative_to(final)): sha256_file(f) for f in sorted(final.rglob("*.json"))}
        return FetchResult(version=discovery.version, files=files, bytes=sum((final / k).stat().st_size for k in files),
                           upstream_ref=discovery.upstream_ref, upstream_commit=commit)

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        sid = self.source_id
        self.delete_source_rows(con, sid, schema="sandbox")
        every = json.loads((bronze / "competitions.json").read_text(encoding="utf-8"))
        comps = [c for c in every if perimeter.statsbomb_ok(c)]       # competition_gender == "male", nothing else
        temp_table(con, "_sb", "cid varchar, cname varchar, country varchar, sid varchar, sname varchar, n bigint", [
            (str(c["competition_id"]), c.get("competition_name"), c.get("country_name"), str(c["season_id"]),
             c.get("season_name"), i) for i, c in enumerate(comps)], STAGING)
        # evaluation data never enters the public crosswalk: sandbox rows keep provider-prefixed ids
        con.execute(f"""insert into sandbox.competitions select '{P}:' || s.cid, s.cid, any_value(s.cname), null, null,
            null, any_value(s.country), null, null, null, null, null, null, '{sid}', '{version}', min(s.n)
            from _sb s group by s.cid order by min(s.n)""")
        con.execute(f"""insert into sandbox.seasons select distinct '{P}:' || s.sid, s.sname, null, null, '{sid}', '{version}', null
            from _sb s order by 1""")
        n = 0
        allowed = {f"{c['competition_id']}/{c['season_id']}" for c in comps}
        for f in sorted((bronze / "matches").rglob("*.json")) if (bronze / "matches").exists() else []:
            if f"{f.parent.name}/{f.stem}" in allowed:
                n += len(json.loads(f.read_text(encoding="utf-8")))
        con.execute("drop table _sb")
        return {"competition_seasons": len(comps), "matches_listed": n, "_excluded_not_men": len(every) - len(comps)}
