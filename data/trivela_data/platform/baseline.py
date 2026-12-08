"""Objective baseline of the data and of the published outputs (PR 38, step B).

`snapshot_dataset(db_path)` fingerprints every table of a Transfermarkt-compatible DuckDB file: row count, columns
with their types, and an order-sensitive content hash (`sum(hash(rowid, row))`), so two files are equal only if every
row, value, type and position is equal. `snapshot_outputs()` fingerprints what the app loads: every pack (bytes,
items, ids, fields, generators), entities.json (ids, kinds, fields) and the manifest (minus its clock).

The committed baseline (data/baseline/baseline.json) is what the parity checks compare against; it changes only
through `python -m trivela_data.platform baseline --accept`, after a reviewed parity report.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import duckdb

from .paths import PACKS_OUT

TM_TABLES = ("appearances", "club_games", "clubs", "competitions", "countries", "game_events", "game_lineups", "games",
             "national_teams", "player_valuations", "players", "transfers", "version")
VOLATILE_MANIFEST_KEYS = ("generatedAt",)


def _h(values) -> str:
    h = hashlib.sha256()
    for v in values:
        h.update(str(v).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def snapshot_dataset(db_path: Path) -> dict:
    con = duckdb.connect(str(db_path), read_only=True)
    con.execute("set threads = 1")
    tables = {}
    for (t,) in con.execute("select table_name from information_schema.tables where table_schema = 'main' order by 1").fetchall():
        cols = con.execute(f"select column_name, data_type from information_schema.columns where table_schema = 'main' "
                           f"and table_name = '{t}' order by ordinal_position").fetchall()
        n, content = con.execute(f'select count(*), coalesce(sum(hash(rowid, t)), 0) from "{t}" t').fetchone()
        tables[t] = {"rows": int(n), "columns": [[c, ty] for c, ty in cols], "content_hash": str(content)}
    version = con.execute("select commit_hash from version").fetchone()[0] if "version" in tables else None
    con.close()
    return {"tables": tables, "upstream_commit": version}


def domain_counts(db_path: Path) -> dict:
    """The domains of PR 38 §10, counted on the Transfermarkt-compatible tables."""
    con = duckdb.connect(str(db_path), read_only=True)
    q = lambda s: con.execute(s).fetchone()[0]
    teams = q("""select count(distinct id) from (
        select try_cast(club_id as bigint) id from clubs union select try_cast(national_team_id as bigint) from national_teams
        union select home_club_id from games union select away_club_id from games)""")
    out = {
        "players": q("select count(*) from players"),
        "teams_referenced": teams,
        "clubs": q("select count(*) from clubs"),
        "national_teams": q("select count(*) from national_teams"),
        "matches": q("select count(*) from games"),
        "competitions": q("select count(*) from competitions"),
        "seasons": q("select count(distinct season) from games"),
        "competition_seasons": q("select count(distinct (competition_id, season)) from games"),
        "appearances": q("select count(*) from appearances"),
        "goals": q("select count(*) from game_events where type = 'Goals'"),
        "cards": q("select count(*) from game_events where type = 'Cards'"),
        "substitutions": q("select count(*) from game_events where type = 'Substitutions'"),
        "match_events": q("select count(*) from game_events"),
        "lineup_rows": q("select count(*) from game_lineups"),
        "matches_with_lineups": q("select count(distinct game_id) from game_lineups"),
        "valuations": q("select count(*) from player_valuations"),
        "transfers_career_records": q("select count(*) from transfers"),
        "club_match_rows": q("select count(*) from club_games"),
        "coaches_named": q("""select count(distinct n) from (select home_club_manager_name n from games union
                              select away_club_manager_name from games union select coach_name from clubs
                              union select coach_name from national_teams) where n is not null"""),
        "referees_named": q("select count(distinct referee) from games where referee is not null"),
        "venues_named": q("select count(distinct stadium) from games where stadium is not null"),
        "countries": q("select count(*) from countries"),
    }
    con.close()
    return {k: int(v) for k, v in out.items()}


def _ids_of(obj, out: Counter) -> None:
    """Every public identifier ("tm:p:123", "x:p:…", "tm:c:5", "comp:IT1"…) anywhere in a pack."""
    if isinstance(obj, str):
        if len(obj) < 64 and obj.count(":") >= 1 and obj.split(":", 1)[0] in ("tm", "x", "comp", "nat", "club", "coach", "flag", "wd"):
            out[obj] += 1
    elif isinstance(obj, dict):
        for v in obj.values():
            _ids_of(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _ids_of(v, out)


def _family(public_id: str) -> str:
    """'tm:p:123' -> 'tm:p', 'x:p:…' -> 'x:p', 'comp:IT1' -> 'comp', 'club:1003' -> 'club'."""
    parts = public_id.split(":")
    return ":".join(parts[:2]) if parts[0] in ("tm", "x") else parts[0]


def snapshot_outputs(packs_dir: Path = PACKS_OUT) -> dict:
    games = {}
    public_ids: Counter = Counter()
    for f in sorted((packs_dir / "games").glob("*.json")):
        raw = f.read_bytes()
        items = json.loads(raw)
        keys = Counter()
        gens = Counter()
        for it in items:
            keys.update(it.keys())
            gens[it.get("generator", "?")] += 1
            _ids_of(it, public_ids)
        games[f.stem] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "items": len(items),
            "item_ids_sha256": _h(sorted(it.get("id", "") for it in items)),
            "fields": dict(sorted(keys.items())),
            "generators": dict(sorted(gens.items())),
        }
    ent_raw = (packs_dir / "entities.json").read_bytes()
    ents = json.loads(ent_raw)
    ent_ids = sorted(e["id"] for e in ents)
    prefixes = Counter(_family(i) for i in ent_ids)
    ent_fields = Counter(k for e in ents for k in e)
    manifest = json.loads((packs_dir / "manifest.json").read_text(encoding="utf-8"))
    stable = {k: v for k, v in manifest.items() if k not in VOLATILE_MANIFEST_KEYS}
    id_prefixes = Counter(_family(i) for i in public_ids)
    return {
        "games": games,
        "pack_count": len(games),
        "questions_total": sum(g["items"] for g in games.values()),
        "entities": {"sha256": hashlib.sha256(ent_raw).hexdigest(), "count": len(ents), "ids_sha256": _h(ent_ids),
                     "id_prefixes": dict(sorted(prefixes.items())), "fields": dict(sorted(ent_fields.items()))},
        "manifest": {"version": manifest.get("version"), "snapshot": manifest.get("snapshot"),
                     "stable_sha256": hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                     "keys": sorted(manifest.keys()), "counts": manifest.get("counts")},
        "public_ids": {"distinct": len(public_ids), "sha256": _h(sorted(public_ids)),
                       "prefixes": dict(sorted(id_prefixes.items()))},
    }


def entity_ids(packs_dir: Path = PACKS_OUT) -> set[str]:
    return {e["id"] for e in json.loads((packs_dir / "entities.json").read_text(encoding="utf-8"))}


def item_ids(packs_dir: Path = PACKS_OUT) -> dict[str, set[str]]:
    return {f.stem: {it["id"] for it in json.loads(f.read_text(encoding="utf-8"))} for f in sorted((packs_dir / "games").glob("*.json"))}


def static_inputs() -> dict:
    """The versioned inputs the generators read besides Transfermarkt (data/static), by checksum."""
    from ..paths import ROOT
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT / "static").glob("*.json"))}


def write_baseline(tm_db: Path, packs_dir: Path = PACKS_OUT, *, out_dir: Path | None = None, note: str = "") -> dict:
    """Write baseline.json and ids.json.gz (deterministic gzip) into data/baseline/."""
    import gzip

    from .paths import BASELINE_DIR
    from .util import now, write_json
    out_dir = out_dir or BASELINE_DIR
    data = {
        "schema": 1,
        "created_at": now(),
        "note": note,
        "dataset": snapshot_dataset(tm_db),
        "domains": domain_counts(tm_db),
        "static_inputs": static_inputs(),
        "outputs": snapshot_outputs(packs_dir),
    }
    current = out_dir / "baseline.json"
    if current.exists():
        prev = json.loads(current.read_text(encoding="utf-8"))
        same = {k: v for k, v in prev.items() if k not in ("created_at", "note")} == \
               {k: v for k, v in json.loads(json.dumps(data, default=str)).items() if k not in ("created_at", "note")}
        if same:
            return prev                      # identical facts: the approved baseline file is left untouched
    write_json(current, data)
    ids = {"entities": sorted(entity_ids(packs_dir)), "items": {k: sorted(v) for k, v in item_ids(packs_dir).items()}}
    raw = json.dumps(ids, separators=(",", ":"), sort_keys=True).encode("utf-8")
    (out_dir / "ids.json.gz").write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    return data


def outputs_fingerprint(packs_dir: Path = PACKS_OUT) -> str:
    """One hash of what the app loads: every pack, entities.json and the manifest without its clock."""
    o = snapshot_outputs(packs_dir)
    key = {"games": {g: v["sha256"] for g, v in o["games"].items()}, "entities": o["entities"]["sha256"],
           "manifest": o["manifest"]["stable_sha256"]}
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()
