"""Canonical identifiers (PR 38 §6).

A canonical id is `trv:<entity_type>:<16 hex>`: the first 64 bits of sha256("<entity_type>|<provider>|<external id>")
of the identifier that first introduced the entity (its *anchor*). It is deterministic, so rebuilding the warehouse
from scratch gives the same ids, and it is persisted in `meta.entity_external_ids`, so an entity keeps its id even when
later evidence (a Reep bridge, a second provider) attaches more external ids to it.

Resolution order for an external id: an existing row of the crosswalk (any status but rejected) → a new anchor row.
Bridged ids (another provider's id for the same entity, asserted by a crosswalk source such as Reep) are added by
`bridge()`; they never create a second canonical id for an entity that already has one.

Records that are not entities (events, line-up rows, appearances) get a canonical record id from the same formula
but are not registered in the crosswalk: their provider key stays in the row provenance (`_src_key`).
"""

from __future__ import annotations

import hashlib

ENTITY_TYPES = ("player", "team", "competition", "country", "season", "match", "coach", "referee", "venue")


def canonical_id(entity_type: str, provider: str, external_id: str) -> str:
    h = hashlib.sha256(f"{entity_type}|{provider}|{external_id}".encode()).hexdigest()[:16]
    return f"trv:{entity_type}:{h}"


def sql_canonical(entity_type: str, provider: str, expr: str) -> str:
    """The same formula as canonical_id(), as a DuckDB expression over `expr` (a varchar)."""
    return (f"('trv:{entity_type}:' || substr(sha256('{entity_type}|{provider}|' || ({expr})), 1, 16))")


def register(con, entity_type: str, provider: str, values_sql: str, *, evidence: str, ts: str,
             status: str = "anchor", confidence: float = 1.0) -> int:
    """Register the external ids returned by `values_sql` (one varchar column `ext`) and build the lookup table
    `idm_<provider>_<entity_type>(ext, cid)` for them. Returns the number of new crosswalk rows."""
    assert entity_type in ENTITY_TYPES, entity_type
    lk = f"idm_{provider}_{entity_type}"
    con.execute(f"create or replace temp table _new_ext as select distinct cast(ext as varchar) ext from ({values_sql}) "
                f"where ext is not null")
    before = con.execute("select count(*) from meta.entity_external_ids").fetchone()[0]
    con.execute(f"""
        insert into meta.entity_external_ids
        select {sql_canonical(entity_type, provider, 'n.ext')}, '{entity_type}', '{provider}', n.ext, null, null,
               {confidence}, '{status}', '{evidence}', '{ts}', '{ts}'
        from _new_ext n
        where not exists (select 1 from meta.entity_external_ids x
                          where x.entity_type = '{entity_type}' and x.provider_id = '{provider}' and x.external_id = n.ext)
        order by n.ext""")
    added = con.execute("select count(*) from meta.entity_external_ids").fetchone()[0] - before
    con.execute(f"""create or replace temp table {lk} as
        select external_id ext, canonical_entity_id cid from meta.entity_external_ids
        where entity_type = '{entity_type}' and provider_id = '{provider}' and mapping_status <> 'rejected'""")
    con.execute("drop table _new_ext")
    return added


def lookup(con, entity_type: str, provider: str) -> str:
    """Name of a lookup table (ext, cid) for every non-rejected id of a provider (built on demand)."""
    lk = f"idm_{provider}_{entity_type}"
    con.execute(f"""create or replace temp table {lk} as
        select external_id ext, canonical_entity_id cid from meta.entity_external_ids
        where entity_type = '{entity_type}' and provider_id = '{provider}' and mapping_status <> 'rejected'""")
    return lk
