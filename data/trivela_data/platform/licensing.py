"""What a public release may contain, file by file and column by column (PR 38, B2).

A release is public (GitHub Releases of a public repository), so everything in it must be redistributable under the
licence it declares. The rule is an explicit allowlist, not a filter on what looks safe:

- **silver tables**: only the (source, table) pairs in PUBLIC_SILVER, from sources with `mirror_public`; a column whose
  content comes from a non-redistributable source is blanked (`REDACT`). A pair that is not declared stops the
  package: a new table is published only after someone has written down its licence here.
- **metadata tables**: the platform's own records (ids, versions, checks); the crosswalk rows keyed by a Transfermarkt
  *name* are never published (`release.PRIVATE_CROSSWALK`).
- **bronze copies** (`bronze-<source>-<version>`): only for upstream repositories whose every file carries one licence
  and is inside the men's-football perimeter (BRONZE_PUBLIC). Never for files of data/static: they are already
  versioned by git, and some of them mix sources (`intl_lineups.json` holds Fjelstul's World Cups under CC BY-SA 4.0,
  the EURO line-ups of bokamosho98, whose licence is not declared, and names and dates of birth from Transfermarkt;
  `managers.json` is keyed by Transfermarkt names; `openfootball_wc2026.json` is checked on Transfermarkt), so no
  single licence applies to them. Never for Reep: its register also lists women's football.
- **files**: every asset has a name from ASSETS and a licence/provenance line in `release-manifest.json`.

`check_package` verifies a release directory against all of this (and against the men-only perimeter) and is run
before any upload and again on the downloaded copy.
"""

from __future__ import annotations

import json
import re
import tarfile
from pathlib import Path

from . import perimeter, registry

# source -> silver table -> columns blanked in the public copy (with the reason)
PUBLIC_SILVER: dict[str, dict[str, tuple[str, ...]]] = {
    # Wikidata (CC0); coaches are keyed by their Transfermarkt name in managers.json: the name is not published
    "wikidata_static": {"awards": (), "coaches": ("name",), "player_team_spells": ()},
    "openfootball_world": {"competitions": (), "seasons": (), "teams": (), "matches": (), "competition_seasons": ()},
    "openfootball_leagues": {"competitions": ()},
    # Reep (CC0): aliases of entities linked through the men's Transfermarkt dataset only
    "reep": {"entity_aliases": ()},
}
REDACT_REASON = {("wikidata_static", "coaches", "name"): "nome di Transfermarkt (chiave di managers.json)"}

BRONZE_PUBLIC = {"openfootball_world", "openfootball_leagues"}
BRONZE_EXCLUDED = {
    "transfermarkt": "licenza: mai ripubblicato",
    "reep": "il registro grezzo elenca anche il calcio femminile",
    "statsbomb_open": "licenza non aperta (valutazione)",
    "wikidata_static": "file di data/static: versionati da git; managers.json usa i nomi di Transfermarkt",
    "fjelstul_worldcup": "intl_lineups.json mescola Fjelstul (CC BY-SA), bokamosho98 (licenza non dichiarata) e Transfermarkt",
    "uefa_euro_bokamosho98": "licenza non dichiarata",
    "openfootball_worldcup": "file di data/static controllato su Transfermarkt",
    "wikimedia_assets": "file di data/static: versionati da git",
    "football_logos": "licenza non dichiarata",
}

APP_DATA_LICENCE = "dati dell'app Trivela, gli stessi pubblicati dal sito (fonti in manifest.json)"
OWN = "metadati della piattaforma Trivela"
REPORTS = {"summary.md", "quality.md", "quality.json", "coverage.md", "parity.md", "parity.json", "static.md",
           "perimeter.md", "roundtrip.json"}


def licence_of(source_id: str) -> str:
    return registry.SOURCES[source_id].licence


def asset_provenance(name: str, sources: list[str] | None = None) -> dict:
    """The licence line of one asset of a data release."""
    if name.startswith("silver-open-"):
        srcs = sorted(sources or [])
        return {"provenance": srcs, "licence": "; ".join(f"{s}: {licence_of(s)}" for s in srcs)}
    if name == "trivela-open.duckdb":
        srcs = sorted(PUBLIC_SILVER)
        return {"provenance": ["trivela", *srcs], "licence": OWN + "; " + "; ".join(f"{s}: {licence_of(s)}" for s in srcs)}
    if name == "app-data.tar.gz":
        return {"provenance": ["trivela_app"], "licence": APP_DATA_LICENCE}
    return {"provenance": ["trivela"], "licence": OWN}


def allowed_asset(name: str, kind: str) -> bool:
    from .release import META_TABLES
    if name == "release-manifest.json":
        return True
    if kind == "bronze":
        return bool(re.fullmatch(r"[a-z0-9_]+-[A-Za-z0-9._-]+\.tar\.gz", name))
    if name in REPORTS or name in {"trivela-open.duckdb", "app-data.tar.gz", "coverage.csv", "approved-state.json"}:
        return True
    m = re.fullmatch(r"meta-([a-z_]+)\.parquet", name)
    if m:
        return m.group(1) in META_TABLES
    m = re.fullmatch(r"silver-open-([a-z_]+)\.parquet", name)
    return bool(m) and any(m.group(1) in tables for tables in PUBLIC_SILVER.values())


def silver_select(source: str, table: str, columns: list[str]) -> str:
    """The select list of the public copy of one silver table for one source (redacted columns as NULL)."""
    red = set(PUBLIC_SILVER[source][table])
    return ", ".join(f"null::varchar as {c}" if c in red else c for c in columns)


# ---- checks ---------------------------------------------------------------------------------------------------------
def _check_silver(con, label: str, table: str, name: str) -> list[str]:
    """`table`: where the rows are (a view or silver.<name>); `name`: the silver table they are a copy of."""
    bad = []
    srcs = [s for (s,) in con.execute(f"select distinct _source from {table}").fetchall()]
    for s in srcs:
        if s not in PUBLIC_SILVER or name not in PUBLIC_SILVER[s]:
            bad.append(f"{label}: rows of {s} not declared publishable")
            continue
        if not registry.SOURCES[s].mirror_public:
            bad.append(f"{label}: {s} is not redistributable")
        for c in PUBLIC_SILVER[s][name]:
            n = con.execute(f"select count(*) from {table} where _source = ? and {c} is not null", [s]).fetchone()[0]
            if n:
                bad.append(f"{label}: column {c} of {s} must be blank ({n} values)")
    return bad


def check_package(path: Path, *, kind: str, awards_file: Path | None = None, reep_entities: Path | None = None) -> list[str]:
    """Everything that would make this directory unfit for a public release (empty list: fit)."""
    import duckdb
    bad: list[str] = []
    mf = path / "release-manifest.json"
    if not mf.exists():
        return ["release-manifest.json missing"]
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    if manifest.get("kind") != kind:
        bad.append(f"manifest kind {manifest.get('kind')!r} is not {kind!r}")
    files = {f.name for f in path.iterdir() if f.is_file()}
    declared = set(manifest.get("assets", {}))
    for n in sorted(files - declared - {"release-manifest.json"}):
        bad.append(f"{n}: not in the manifest")
    for n in sorted(declared - files):
        bad.append(f"{n}: in the manifest but missing")
    for n in sorted(files):
        if not allowed_asset(n, kind):
            bad.append(f"{n}: not an asset a public release may hold")
        elif n != "release-manifest.json" and not manifest["assets"].get(n, {}).get("licence"):
            bad.append(f"{n}: no licence declared")
    if kind == "bronze":
        sid = manifest.get("source_id")
        if sid not in BRONZE_PUBLIC or not registry.SOURCES[sid].mirror_public:
            bad.append(f"bronze of {sid}: not publishable ({BRONZE_EXCLUDED.get(sid, 'non dichiarato')})")
        for n in files:
            if n.endswith(".tar.gz"):
                with tarfile.open(path / n) as tar:
                    names = [m.name for m in tar.getmembers() if m.isfile()]
                bad += bronze_members_check(sid, names, path / n)
        return bad
    con = duckdb.connect()
    try:
        for f in sorted(path.glob("silver-open-*.parquet")):
            con.execute(f"create view v as select * from read_parquet('{f}')")
            bad += _check_silver(con, f.name, "v", f.stem.removeprefix("silver-open-"))
            con.execute("drop view v")
    finally:
        con.close()
    db = path / "trivela-open.duckdb"
    if db.exists():
        con = duckdb.connect(str(db), read_only=True)
        try:
            for (t,) in con.execute("select table_name from information_schema.tables where table_schema = 'silver'").fetchall():
                bad += _check_silver(con, f"trivela-open.duckdb silver.{t}", f"silver.{t}", t)
        finally:
            con.close()
    if any(n == "meta-entity_external_ids.parquet" for n in files):
        from .release import PRIVATE_CROSSWALK
        con = duckdb.connect()
        try:
            n = con.execute(f"select count(*) from read_parquet('{path / 'meta-entity_external_ids.parquet'}') "
                            f"where {PRIVATE_CROSSWALK}").fetchone()[0]
        finally:
            con.close()
        if n:
            bad.append(f"meta-entity_external_ids.parquet: {n} rows keyed by a Transfermarkt name")
    bad += [f"perimeter: {b}" for b in perimeter.check_bundle(path, awards_file=awards_file, reep_entities=reep_entities)]
    return bad


def bronze_members_check(source_id: str, names: list[str], archive: Path | None = None) -> list[str]:
    """Every file of a bronze copy: only text match files of reviewed men's competitions, leagues.txt files whose every
    definition is reviewed, and the licence."""
    from .adapters.openfootball import WORLD_FILE, parse_leagues
    bad = []
    for n in names:
        p = Path(n)
        if p.name.startswith("LICENSE"):
            continue
        if source_id == "openfootball_world":
            m = WORLD_FILE.fullmatch(p.stem)
            if p.suffix != ".txt" or not m or not perimeter.openfootball_world_ok(m.group(2), None):
                bad.append(f"{n}: not a reviewed men's competition file")
        elif source_id == "openfootball_leagues":
            if p.name != "leagues.txt":
                bad.append(f"{n}: unexpected file")
            elif archive is not None:
                with tarfile.open(archive) as tar:
                    text = tar.extractfile(n).read().decode("utf-8")
                region = "/".join(p.parts[:-1]) or "international"
                outside = [r["key"] for r in parse_leagues(text, region)
                           if not perimeter.openfootball_league_ok(r["key"], r["name"], r["aliases"])]
                if outside:
                    bad.append(f"{n}: {len(outside)} definitions outside the reviewed men's list")
        else:
            bad.append(f"{n}: source {source_id} has no public bronze")
    return bad
