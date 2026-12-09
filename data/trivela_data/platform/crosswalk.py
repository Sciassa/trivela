"""Cross-source identity checks that need every source loaded (run after ingestion, PR 38 §6).

`corroborate()`: a Reep link to a Wikidata QID becomes `corroborated` (confidence 0.95) when an independent source of
the project asserts the same pair (today the awards query of data/static/awards.json, keyed by Transfermarkt id).
A disagreement is recorded in `meta.data_conflicts` and nothing is changed.
"""

from __future__ import annotations


def corroborate(con, ts: str) -> dict[str, int]:
    con.execute("delete from meta.data_conflicts where conflict_id like 'corroborate:%'")
    con.execute(f"""update meta.entity_external_ids x set mapping_status = 'corroborated', match_confidence = 0.95,
        updated_at = '{ts}' where x.provider_id = 'wikidata' and x.mapping_status = 'bridged'
        and exists (select 1 from silver.awards a where a.player_id = x.canonical_entity_id and a.wikidata_qid = x.external_id)""")
    con.execute(f"""insert into meta.data_conflicts
        select distinct 'corroborate:player:' || a.wikidata_qid, 'player', a.player_id, 'wikidata_qid', a._source,
               a.wikidata_qid, x.evidence_source, x.canonical_entity_id, 'kept existing mapping', '{ts}'
        from silver.awards a join meta.entity_external_ids x on x.provider_id = 'wikidata' and x.entity_type = 'player'
          and x.external_id = a.wikidata_qid and x.canonical_entity_id <> a.player_id
        where a.player_id is not null""")
    return {
        "corroborated": con.execute("select count(*) from meta.entity_external_ids where mapping_status = 'corroborated'").fetchone()[0],
        "conflicts": con.execute("select count(*) from meta.data_conflicts where conflict_id like 'corroborate:%'").fetchone()[0],
    }
