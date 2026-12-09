"""Where the line-ups of the World Cups and the Euros live (SPEC §0.10, licences fixed in PR 38).

The two sources have different licences, so they are stored apart:

- `data/static/intl_lineups.json` (**public, versioned**): the World Cups of the Fjelstul World Cup Database, CC BY-SA
  4.0, © 2023 Joshua C. Fjelstul, adapted by Trivela (Transfermarkt ids, positions on Transfermarkt's names). Only
  records whose every field comes from Fjelstul (or is an identifier of the matching): the World Cup matches, the
  people who appear in them, and the names of Transfermarkt scorers given by Fjelstul's goals.
- `data/cache/intl/euro_lineups.json` (**private, never versioned or published**): the Euros of
  `bokamosho98/EURO-1960-2024`, which declares no licence: used by decision of the user, never redistributed. It is
  rebuilt by `intl.ensure_private` from the commit pinned in the public file (`about.euro.commit`, files checked by
  sha256) and the Transfermarkt data in use; the rebuild is deterministic, so every runner gets the same records.

This module has no heavy imports: tm_core reads the line-ups through it (intl.py imports tm_core).
"""

from __future__ import annotations

import hashlib
import json
import os

from .paths import ROOT

PUBLIC = ROOT / "static" / "intl_lineups.json"
PRIVATE = ROOT / "cache" / "intl" / "euro_lineups.json"
PUBLIC_ONLY_ENV = "TRIVELA_INTL_PUBLIC_ONLY"      # set while the private part itself is being rebuilt


class PrivateMissing(RuntimeError):
    """The Euro line-ups are missing or were built from other inputs: rebuild them (intl.ensure_private)."""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def public_only() -> bool:
    return os.environ.get(PUBLIC_ONLY_ENV) == "1"


def merge(public: dict, private: dict | None) -> dict:
    """The full line-ups, as one dict with the same layout as before the split (matches: World Cups, then Euros)."""
    if not private:
        return {"tm_names": public.get("tm_names", {}), "about": public.get("about", {}),
                "matches": list(public.get("matches", [])), "people": public.get("people", {})}
    return {"tm_names": dict(sorted({**public.get("tm_names", {}), **private.get("tm_names", {})}.items())),
            "about": public.get("about", {}),
            "matches": list(public.get("matches", [])) + list(private.get("matches", [])),
            "people": dict(sorted({**public.get("people", {}), **private.get("people", {})}.items()))}


def private_key(public_bytes: bytes, tm_db_sha256: str | None) -> dict:
    about = json.loads(public_bytes).get("about", {}).get("euro", {})
    return {"public_sha256": sha256_bytes(public_bytes), "euro_commit": about.get("commit"),
            "euro_files": about.get("files"), "tm_db_sha256": tm_db_sha256}


def load(tm_db_sha256: str | None = None, *, require_private: bool = True) -> dict:
    """The full line-ups. The private part must have been built from this public file and this Transfermarkt file
    (`tm_db_sha256`, when given): a stale or missing Euro part is an error, never a silent loss of the Euros."""
    if not PUBLIC.exists():
        return {"tm_names": {}, "about": {}, "matches": [], "people": {}}
    raw = PUBLIC.read_bytes()
    public = json.loads(raw)
    if public_only():
        return merge(public, None)
    if not PRIVATE.exists():
        if require_private:
            raise PrivateMissing(f"{PRIVATE} missing: run `uv run python -m trivela_data.intl --private`")
        return merge(public, None)
    private = json.loads(PRIVATE.read_text(encoding="utf-8"))
    want = private_key(raw, tm_db_sha256)
    got = private.get("built_from", {})
    stale = [k for k in want if (k != "tm_db_sha256" or tm_db_sha256) and got.get(k) != want[k]]
    if stale:
        if require_private:
            raise PrivateMissing(f"{PRIVATE} was built from other inputs ({', '.join(stale)})")
        return merge(public, None)
    return merge(public, private)
