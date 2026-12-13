"""The approved state of the data platform: data/state/approved.json, versioned in git.

It is the only watermark that counts. For every source it records the exact version the app data on the default
branch was built from, and how to obtain that version again (`pin`: a git commit, a Reep stamp with the sha256 of its
manifest, a Transfermarkt ETag with the sha256 of the file).

- A candidate run compares the latest upstream versions with this file and, when something changed, *proposes* a
  new approved.json inside its pull request. The file on the default branch changes only when that pull request is
  merged: a candidate that is closed without merge advances nothing, and the next run finds the same news again.
- The approve run (after a merge) rebuilds exactly the pinned versions, checks that they produce the committed app
  data byte for byte, and only then publishes the stable release.

`data_as_of` is the date of the latest fact of the game-ready source (Transfermarkt's last match), never the date of
the run; `approved_at` is when the candidate was built; `published_at` lives in the release.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from ..paths import ROOT
from . import registry
from .util import now, write_json

STATE_DIR = ROOT / "state"
APPROVED = STATE_DIR / "approved.json"


def _git_show(ref: str, path: Path) -> bytes | None:
    repo = ROOT.parent
    rel = path.resolve().relative_to(repo.resolve()).as_posix()
    r = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=repo, capture_output=True, check=False)
    return r.stdout if r.returncode == 0 else None


def load(ref: str | None = None, path: Path = APPROVED) -> dict | None:
    """The approved state at a git ref (the default branch) or in the working tree; None before the first one."""
    raw = _git_show(ref, path) if ref else (path.read_bytes() if path.exists() else None)
    return json.loads(raw) if raw else None


def sha256(state: dict) -> str:
    return hashlib.sha256(json.dumps(state, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def pin_of(state: dict | None, source_id: str) -> dict | None:
    if not state:
        return None
    s = state.get("sources", {}).get(source_id)
    return (s or {}).get("pin")


def version_of(state: dict | None, source_id: str) -> str | None:
    if not state:
        return None
    return (state.get("sources", {}).get(source_id) or {}).get("version")


def changed(state: dict | None, discovered: dict[str, str | None]) -> dict[str, tuple[str | None, str | None]]:
    """Sources whose upstream reference differs from the approved one: {source: (approved, discovered)}."""
    out = {}
    for sid, ref in sorted(discovered.items()):
        approved = (state or {}).get("sources", {}).get(sid, {}).get("upstream_ref")
        if ref is not None and ref != approved:
            out[sid] = (approved, ref)
    return out


def from_warehouse(con, *, candidate: str | None, baseline_sha256: str | None, app_data_sha256: str | None) -> dict:
    """The state of what this warehouse holds (proposed as the new approved state by a candidate)."""
    rows = con.execute("""select w.source_id, w.dataset_id, w.version, w.checksum_sha256, w.data_as_of, r.upstream_ref,
        r.upstream_commit, r.pin_json, (select max(record_count) from meta.source_ingestions i
            where i.source_id = w.source_id and i.version = w.version and i.status in ('ok', 'reused'))
        from meta.source_watermarks w left join meta.source_releases r using (source_id, dataset_id, version)
        order by 1""").fetchall()
    sources = {}
    for sid, ds, ver, checksum, as_of, ref, commit, pin, records in rows:
        sources[sid] = {"dataset_id": ds, "version": ver, "upstream_ref": ref, "upstream_commit": commit,
                        "checksum": checksum, "data_as_of": as_of, "records": records,
                        "pin": json.loads(pin) if pin else None}
    gold = [s.id for s in registry.SOURCES.values() if s.gold_domains]
    as_of = max((v["data_as_of"][:10] for k, v in sources.items() if k in gold and v["data_as_of"]), default=None)
    return {"schema": 1, "approved_at": now(), "candidate": candidate, "data_as_of": as_of,
            "baseline_sha256": baseline_sha256, "app_data_sha256": app_data_sha256, "sources": sources}


def write(state: dict, path: Path = APPROVED) -> None:
    write_json(path, state)
