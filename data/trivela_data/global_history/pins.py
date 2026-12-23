"""The files the warehouse is built from: data/history/pins.json = {source: {version, files: {name: {url, sha256}}}}.

A pin is a commit or a dated file and its checksum: the build of today and the one of next year read the same bytes. A pin
moves only with `python -m trivela_data.global_history pin <source> <version>`, and the difference is a change to review.
"""

from __future__ import annotations

import json
from pathlib import Path

from .net import fetch
from .store import CACHE, OUT

FILE = OUT / "pins.json"


def load() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def save(p: dict) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def github(source: str, repo: str, commit: str, files: list[str]) -> None:
    """Pin files of a public repository at a commit (downloads them once to read their checksum)."""
    p = load()
    out = {}
    for f in files:
        url = f"https://raw.githubusercontent.com/{repo}/{commit}/{f.replace(' ', '%20')}"
        out[f] = {"url": url, "sha256": fetch(url, CACHE / source / commit[:12] / f, pause=0.2)}
    p[source] = {"version": commit, "files": out}
    save(p)


def path(source: str, file: str) -> Path:
    """The pinned file, downloaded when missing and always checked."""
    s = load()[source]
    f = s["files"][file]
    p = CACHE / source / s["version"][:12] / file
    fetch(f["url"], p, f["sha256"])
    return p


def documents(source: str) -> list[dict]:
    s = load()[source]
    return [{"source_id": source, "doc": n, "title": n, "ref": s["version"], "sha256": f["sha256"]} for n, f in sorted(s["files"].items())]
