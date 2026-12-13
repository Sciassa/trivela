"""Small shared helpers: hashing, safe downloads, timestamps."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

USER_AGENT = "TrivelaDataPlatform/1.0 (non-commercial football quiz; +https://github.com/Sciassa/trivela)"


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data) -> None:
    """Atomic: write next to the target, then rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def http_get(url: str, *, timeout: int = 120, retries: int = 4, method: str = "GET", headers: dict | None = None):
    """urlopen with retries and exponential backoff on network errors and 5xx/429; returns the response object."""
    last: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, **(headers or {})})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(2 ** attempt)
    raise RuntimeError(f"GET {url} failed after {retries} attempts: {last}")


def download(url: str, dest: Path, *, staging: Path, expected_sha256: str | None = None, timeout: int = 900) -> tuple[str, int]:
    """Download to a temporary file in `staging`, verify, then move atomically to `dest`.
    The destination is never touched until the new file is complete and verified."""
    staging.mkdir(parents=True, exist_ok=True)
    tmp = staging / (dest.name + ".part")
    size = 0
    with http_get(url, timeout=timeout) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
            size += len(chunk)
    digest = sha256_file(tmp)
    if expected_sha256 and digest != expected_sha256:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"checksum mismatch for {url}: {digest} != {expected_sha256}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(tmp, dest)
    return digest, size


def copy_verified(src: Path, dest: Path, *, staging: Path) -> tuple[str, int]:
    staging.mkdir(parents=True, exist_ok=True)
    tmp = staging / (dest.name + ".part")
    shutil.copyfile(src, tmp)
    digest = sha256_file(tmp)
    if digest != sha256_file(src):
        tmp.unlink(missing_ok=True)
        raise ValueError(f"copy of {src} is corrupted")
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(tmp, dest)
    return digest, dest.stat().st_size


def temp_table(con, name: str, columns: str, rows, staging: Path) -> None:
    """Create a temporary table from Python rows through a CSV file (much faster than executemany).
    `columns`: DuckDB column definitions, e.g. "a varchar, b integer"."""
    import csv
    staging.mkdir(parents=True, exist_ok=True)
    path = staging / f"{name}.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC, lineterminator="\n")
        for r in rows:
            w.writerow(["" if v is None else v for v in r])
    cols = [c.strip().split()[0] for c in columns.split(",")]
    types = {c.strip().split()[0]: " ".join(c.strip().split()[1:]) for c in columns.split(",")}
    spec = ", ".join(f"'{c}': '{types[c]}'" for c in cols)
    con.execute(f"create or replace temp table {name} ({columns})")
    con.execute(f"""insert into {name} select * from read_csv('{path}', header = false, columns = {{{spec}}},
                    quote = '"', escape = '"', nullstr = '', auto_detect = false)""")
    path.unlink()
