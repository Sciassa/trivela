"""Polite downloads: a generic label, one request at a time for each site, a pinned checksum, nothing personal."""

from __future__ import annotations

import hashlib
import time
import urllib.request
from pathlib import Path

UA = "football-history-research/1.0 (non-commercial, low volume)"


def fetch(url: str, path: Path, sha256: str | None = None, pause: float = 1.0) -> str:
    """Download once; the checksum of a pinned file must match, or the file is not used. Returns the checksum."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        path.write_bytes(data)
        time.sleep(pause)
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if sha256 and got != sha256:
        path.unlink()
        raise ValueError(f"{url}: checksum {got} is not the pinned {sha256}")
    return got
