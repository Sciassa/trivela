"""bokamosho98/EURO-1960-2024: the Euro line-ups (SPEC §0.10, decision of the user; no licence declared upstream).

Not redistributable, so never a file of the repository nor of a release (licensing.py): the platform keeps a private
bronze copy of the exact files read, at the commit that the public data/static/intl_lineups.json records
(`about.euro.commit`, every file checked against `about.euro.files`). The line-ups themselves are rebuilt from the
same files by intl.ensure_private (data/cache/intl/euro_lineups.json, never versioned).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ...intl_store import PUBLIC
from ..util import download
from .base import Adapter, Discovery, FetchResult, PinUnavailable

BASE = "https://raw.githubusercontent.com/bokamosho98/EURO-1960-2024/{commit}/"


def _files() -> dict[str, str]:
    from ...intl import EURO_FILES
    return EURO_FILES


class BokamoshoEuro(Adapter):
    source_id = "uefa_euro_bokamosho98"
    dataset_id = "EURO-1960-2024"
    loads_silver = False

    def _about(self) -> dict:
        return json.loads(PUBLIC.read_text(encoding="utf-8"))["about"]["euro"]

    def discover(self, pin: dict | None = None) -> Discovery:
        self.check_allowed()
        about = self._about()
        commit = about["commit"]
        if pin and pin.get("commit") and pin["commit"] != commit:
            raise PinUnavailable(f"approved commit {pin['commit'][:12]} is not the one the public line-ups record "
                                 f"({commit[:12]})")
        if not about.get("files"):
            raise PinUnavailable("the public line-ups record no sha256 for the Euro files")
        return Discovery(version=commit[:12], upstream_ref=f"commit:{commit}", extra={"commit": commit, "files": about["files"]})

    def pin(self, discovery: Discovery, fetched: FetchResult) -> dict:
        return {"commit": discovery.extra["commit"], "files_sha256": dict(sorted(fetched.files.items()))}

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        self.check_allowed()
        commit, want = discovery.extra["commit"], discovery.extra["files"]
        final = dest / discovery.version
        if not final.exists():
            tmp = staging / f"{self.source_id}.fetch"
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            for name, rel in sorted(_files().items()):
                download(BASE.format(commit=commit) + rel, tmp / name, staging=staging, expected_sha256=want[name], timeout=300)
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(final)
        from ..util import sha256_file
        files = {n: sha256_file(final / n) for n in sorted(_files())}
        if files != want:
            raise PinUnavailable(f"bronze copy of {commit[:12]} differs from the recorded sha256")
        return FetchResult(version=discovery.version, files=files, bytes=sum((final / n).stat().st_size for n in files),
                           upstream_ref=discovery.upstream_ref, upstream_commit=commit)

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        return {}            # registered for provenance only: the line-ups are rebuilt by intl.ensure_private
