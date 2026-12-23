"""Men's football only (PR 38, B1): one rule set for every source and every layer.

Trivela is about men's football, without exception. Absence of information is never evidence: a record enters the
canonical model (silver) and any public asset only when something structured says it is men's football.

| source | evidence of men's football | what is left out |
|---|---|---|
| transfermarkt | the dataset is the men's Transfermarkt (competitions checked by name below) | — |
| wikidata_static (awards) | the winner has exactly one P21, male (Q6581097); the award is not P2094 = women's football | female, unknown, women's award |
| openfootball_* | the competition is in the reviewed list `openfootball_men.json` (and its name has no women's marker) | any other competition, new ones included, until reviewed |
| wikipedia_it_clubs | the club is in the reviewed list `history/clubs.py` (men's first teams, by Wikidata item) and every linked scorer has P21 = male | articles of women's or youth teams, people of another or two sexes |
| statsbomb_open | `competition_gender == "male"` | female and missing gender |
| reep | the entity is anchored to the men's Transfermarkt dataset and Reep does not say `women` | entities Reep marks `women`; the raw register is never mirrored |

`check_warehouse` and `check_bundle` look for anything outside this perimeter in silver and in every published asset;
a violation blocks the quality gate (`perimeter.men_only`) and the publication of a release.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

MALE = "male"
AWARD_KEYS = ("pallone", "scarpa")
# words that name a women's competition or team in the languages of the sources (whole words, any case)
WOMEN_MARKERS = re.compile(
    r"(?i)(?<![\w])(women|womens|women's|woman|ladies|femenil|femenin[oa]s?|f[eé]minin[e]?s?|femminile|frauen|damen|"
    r"dames|vrouwen|kvinn(?:or|er|e)|naiset|kobiet|female|girls|nwsl|wsl|liga f|w-league|feminino|feminina)(?![\w])")
LIST = Path(__file__).with_name("openfootball_men.json")


@cache
def openfootball_men() -> dict:
    return json.loads(LIST.read_text(encoding="utf-8"))


def looks_womens(text: str | None) -> bool:
    return bool(text) and bool(WOMEN_MARKERS.search(text))


# ---- per-source rules -----------------------------------------------------------------------------------------------
def award_is_men(row: dict) -> bool:
    """A row of data/static/awards.json: only an explicit `sex: male` (set by awards.classify from Wikidata P21)."""
    return row.get("sex") == MALE      # never a name check on people: "Damen" is also a men's player's surname


def award_rows(data: dict) -> list[tuple[str, dict]]:
    """(award, row) for the men's rows only; the file's other keys (perimeter counts) are not awards."""
    return [(k, r) for k in AWARD_KEYS for r in data.get(k, []) if award_is_men(r)]


def openfootball_world_ok(code: str, name: str | None) -> bool:
    return code in openfootball_men()["world"] and not looks_womens(name)


def openfootball_league_ok(key: str, name: str | None, aliases: list[str] | tuple = ()) -> bool:
    return key in openfootball_men()["leagues"] and not any(looks_womens(x) for x in (name, *aliases))


def statsbomb_ok(competition: dict) -> bool:
    return competition.get("competition_gender") == MALE and not looks_womens(competition.get("competition_name"))


# ---- checks ---------------------------------------------------------------------------------------------------------
# names of competitions and teams only: people's names say nothing (male players are called "Damen" or "Dames")
NAME_COLUMNS = {"competitions": ("name",), "teams": ("name",)}


def _women_reep_ids(con, reep_entities: Path | None) -> int:
    """Crosswalk rows that point at an entity Reep marks as women's (needs the Reep bronze file)."""
    if reep_entities is None or not reep_entities.exists():
        return 0
    return con.execute(f"""select count(*) from meta.entity_external_ids x join read_parquet('{reep_entities}') e
        on x.provider_id = 'reep' and x.external_id = e.reep_id where e.gender = 'women'""").fetchone()[0]


def check_tables(con, *, schema_silver: str = "silver", awards_file: Path | None = None,
                 reep_entities: Path | None = None) -> list[str]:
    """Violations of the men-only perimeter in a database that has silver/meta tables (the warehouse or a release)."""
    bad: list[str] = []
    tables = {t for (t,) in con.execute("select table_name from information_schema.tables where table_schema = ?",
                                        [schema_silver]).fetchall()}
    for t, cols in NAME_COLUMNS.items():
        if t not in tables:
            continue
        for c in cols:
            rows = con.execute(f"select distinct {c} from {schema_silver}.{t} where {c} is not null").fetchall()
            hits = sorted(v for (v,) in rows if looks_womens(v))
            if hits:
                bad.append(f"{schema_silver}.{t}.{c}: {len(hits)} women's names")
    if "awards" in tables:
        n_aw = con.execute(f"select count(*) from {schema_silver}.awards where _source = 'wikidata_static'").fetchone()[0]
        if n_aw and awards_file is None:
            bad.append(f"{schema_silver}.awards: {n_aw} rows that cannot be checked (classified awards file missing)")
        if awards_file is not None:
            men = {r.get("qid") for _, r in award_rows(json.loads(awards_file.read_text(encoding="utf-8")))}
            rows = con.execute(f"select wikidata_qid from {schema_silver}.awards where _source = 'wikidata_static'").fetchall()
            n = sum(1 for (q,) in rows if q not in men)
            if n:
                bad.append(f"{schema_silver}.awards: {n} rows not classified as men's football")
    if "competitions" in tables:
        lists = openfootball_men()
        known = set(lists["world"]) | set(lists["leagues"])
        n = con.execute(f"""select count(*) from {schema_silver}.competitions c where c._source like 'openfootball%'
            and (c.code is null or c.code not in (select unnest(?::varchar[])))""", [sorted(known)]).fetchone()[0]
        if n:
            bad.append(f"{schema_silver}.competitions: {n} openfootball competitions outside the reviewed list")
    if reep_entities is not None:
        n = _women_reep_ids(con, reep_entities)
        if n:
            bad.append(f"meta.entity_external_ids: {n} Reep entities marked women")
    return bad


def bronze_inputs(con) -> tuple[Path | None, Path | None]:
    """The classified awards file and Reep's entity list of the versions the warehouse holds (None if absent)."""
    from .paths import BRONZE
    wm = dict(con.execute("select source_id, version from meta.source_watermarks").fetchall())
    aw = BRONZE / "wikidata_static" / wm["wikidata_static"] / "awards.json" if wm.get("wikidata_static") else None
    rp = BRONZE / "reep" / wm["reep"] / "entities.parquet" if wm.get("reep") else None
    return (aw if aw and aw.exists() else None), (rp if rp and rp.exists() else None)


def check_warehouse(con, *, awards_file: Path | None = None, reep_entities: Path | None = None) -> list[str]:
    bad = check_tables(con, awards_file=awards_file, reep_entities=reep_entities)
    # the sandbox is never published, but it must not hold women's data either
    names = [v for (v,) in con.execute("select name from sandbox.competitions where _source = 'statsbomb_open'").fetchall()]
    if any(looks_womens(v) for v in names):
        bad.append("sandbox.competitions: StatsBomb women's competitions")
    return bad


def check_bundle(path: Path, *, awards_file: Path | None = None, reep_entities: Path | None = None) -> list[str]:
    """Every queryable asset of a release directory: the Parquet tables and trivela-open.duckdb."""
    import duckdb
    bad: list[str] = []
    con = duckdb.connect()
    try:
        con.execute("create schema silver; create schema meta")
        for f in sorted(path.glob("silver-open-*.parquet")):
            con.execute(f"create view silver.{f.stem.removeprefix('silver-open-')} as select * from read_parquet('{f}')")
        for f in sorted(path.glob("meta-*.parquet")):
            con.execute(f"create view meta.{f.stem.removeprefix('meta-')} as select * from read_parquet('{f}')")
        has_meta = (path / "meta-entity_external_ids.parquet").exists()
        bad += [f"parquet {b}" for b in check_tables(con, awards_file=awards_file,
                                                     reep_entities=reep_entities if has_meta else None)]
    finally:
        con.close()
    db = path / "trivela-open.duckdb"
    if db.exists():
        con = duckdb.connect(str(db), read_only=True)
        try:
            has_meta = bool(con.execute("select count(*) from information_schema.tables where table_schema = 'meta' "
                                        "and table_name = 'entity_external_ids'").fetchone()[0])
            bad += [f"trivela-open.duckdb {b}" for b in check_tables(con, awards_file=awards_file,
                                                                    reep_entities=reep_entities if has_meta else None)]
        finally:
            con.close()
    return bad


def to_markdown(outcomes: dict, awards_file: Path | None, violations: list[str]) -> str:
    """The run's report: the rule of every source and how many records it left out in this run."""
    lines = ["# Perimetro: solo calcio maschile", "",
             f"Controllo `perimeter.men_only`: **{'superato' if not violations else 'FALLITO'}**", ""]
    lines += [f"- {v}" for v in violations] + ([""] if violations else [])
    lines += ["| fonte | regola | esclusi in questa run |", "|---|---|---|"]
    rules = {"wikidata_static": "premi: P21 = maschio come unico valore",
             "openfootball_world": "competizioni dell'elenco rivisto",
             "openfootball_leagues": "definizioni dell'elenco rivisto",
             "reep": "mai entità marcate `women`; registro grezzo mai pubblicato",
             "statsbomb_open": "`competition_gender == male` (solo sandbox)",
             "transfermarkt": "dataset maschile (nomi delle competizioni controllati)"}
    for sid, o in sorted(outcomes.items()):
        if sid not in rules:
            continue
        n = getattr(o, "excluded_not_men", None)
        lines.append(f"| {sid} | {rules[sid]} | {n if n is not None else '— (versione già caricata)'} |")
    if awards_file is not None and awards_file.exists():
        ex = json.loads(awards_file.read_text(encoding="utf-8")).get("perimeter", {}).get("excluded", {})
        lines += ["", "Premi esclusi da `data/static/awards.json` (solo conteggi): " +
                  ", ".join(f"{k}: {v}" for k, v in sorted(ex.items()))]
    return "\n".join(lines) + "\n"
