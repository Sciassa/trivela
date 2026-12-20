"""Reep Register adapter (CC0 identity crosswalk, https://www.reep.football/data/).

Discovery reads `latest.json` (current stamp and the sha256 of its `release.json`); fetch downloads the release
manifest and the Parquet files it lists, verifying every sha256 the manifest declares. Nothing else of the site is
touched.

Silver: Reep is evidence about identity, never about facts. For each entity that already has a canonical id through its
Transfermarkt id (players, teams, competitions, matches), the adapter adds to the crosswalk:

- the Reep id itself (`bridged`, 0.99);
- the ids of the other providers Reep links to the same entity (`bridged`, 0.9; `corroborated`, 0.95, when a second
  independent link — the Wikidata overlay — agrees);
- provider and Wikidata aliases into `silver.entity_aliases` (not used by the matcher, SPEC §10.3).

Redirects are followed (a merged Reep id resolves to its survivor). A Reep id linked to two different canonical ids,
or a provider id already linked elsewhere, is never merged automatically: it becomes a row of `meta.data_conflicts`
and the mapping is stored as `ambiguous`.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..util import download, http_get, sha256_bytes
from .base import Adapter, Discovery, EmptySource, FetchResult

BASE = "https://data.reep.football/"
LATEST = BASE + "releases/latest.json"
FILES = ("bridges.parquet", "entities.parquet", "redirects.parquet", "provider_aliases.parquet",
         "overlay_links.parquet", "overlay_aliases.parquet", "LICENSE.txt", "schema.json")
# Reep entity type -> canonical entity type, for the types whose Transfermarkt ids the crosswalk already holds
TYPES = {"player": "player", "team": "team", "competition": "competition", "match": "match"}
P = "reep"


class Reep(Adapter):
    source_id = P
    dataset_id = "register"
    crosswalk_only = True

    def __init__(self, local_dir: Path | None = None):
        self.local_dir = local_dir     # an already downloaded release (tests, offline runs): still verified file by file

    def _latest(self) -> dict:
        if self.local_dir:
            return json.loads((self.local_dir / "latest.json").read_text(encoding="utf-8"))
        with http_get(LATEST, timeout=60) as r:
            return json.loads(r.read())

    def discover(self, pin: dict | None = None) -> Discovery:
        self.check_allowed()
        if pin and pin.get("stamp"):
            # the approved release: Reep keeps every release under its stamp; its manifest is checked against the
            # sha256 recorded when it was approved
            latest = {"stamp": pin["stamp"], "generated_at": pin.get("generated_at"),
                      "release": {"key": pin["release_key"], "sha256": pin["release_sha256"]}}
        else:
            latest = self._latest()
        return Discovery(version=latest["stamp"], upstream_ref=f"stamp:{latest['stamp']}",
                         upstream_published_at=latest.get("generated_at"), extra={"latest": latest})

    def pin(self, discovery: Discovery, fetched: FetchResult) -> dict:
        latest = discovery.extra["latest"]
        return {"stamp": latest["stamp"], "release_key": latest["release"]["key"],
                "release_sha256": latest["release"]["sha256"], "generated_at": latest.get("generated_at")}

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        self.check_allowed()
        latest = discovery.extra["latest"]
        rel_meta = latest["release"]
        tmp = staging / "reep.fetch"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        if self.local_dir:
            raw = (self.local_dir / "release.json").read_bytes()
        else:
            with http_get(BASE + rel_meta["key"], timeout=60) as r:
                raw = r.read()
        if sha256_bytes(raw) != rel_meta["sha256"]:
            raise ValueError("Reep release.json does not match the checksum announced by latest.json")
        (tmp / "release.json").write_bytes(raw)
        (tmp / "latest.json").write_text(json.dumps(latest, sort_keys=True), encoding="utf-8")
        release = json.loads(raw)
        files, total = {}, 0
        for name in FILES:
            meta = release["files"][name]
            target = tmp / name
            if self.local_dir:
                src = self.local_dir / name
                target.write_bytes(src.read_bytes())
                from ..util import sha256_file
                digest = sha256_file(target)
                if digest != meta["sha256"]:
                    raise ValueError(f"checksum mismatch for {name}")
                size = target.stat().st_size
            else:
                digest, size = download(BASE + meta["key"], target, staging=staging, expected_sha256=meta["sha256"])
            files[name] = digest
            total += size
        final = dest / discovery.version
        if final.exists():
            shutil.rmtree(tmp)
        else:
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(final)
        return FetchResult(version=discovery.version, files=files, bytes=total,
                           data_as_of=(release.get("source") or {}).get("as_of") or release.get("generated_at"),
                           upstream_ref=discovery.upstream_ref)

    # ---- silver ---------------------------------------------------------------------------------------------------
    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        pq = lambda n: f"read_parquet('{bronze / (n + '.parquet')}')"
        con.execute(f"delete from meta.entity_external_ids where evidence_source = '{P}'")
        con.execute(f"delete from meta.data_conflicts where conflict_id like '{P}:%'")
        con.execute(f"delete from silver.entity_aliases where _source = '{P}'")
        types = ", ".join(f"'{t}'" for t in TYPES)
        con.execute(f"create or replace temp table _rd as select from_id, to_id from {pq('redirects')}")
        # Reep id -> canonical id through the Transfermarkt anchors already in the crosswalk (redirects followed)
        con.execute(f"""create or replace temp table _link as
            select distinct coalesce(r.to_id, b.reep_id) reep_id, b.entity_type, x.canonical_entity_id cid
            from {pq('bridges')} b left join _rd r on r.from_id = b.reep_id
            join meta.entity_external_ids x on x.provider_id = 'transfermarkt' and x.mapping_status = 'anchor'
              and x.entity_type = b.entity_type and x.external_id = b.external_id
            where b.provider = 'transfermarkt' and b.entity_type in ({types})""")
        # men's football only (perimeter.py): the anchor is the men's Transfermarkt dataset, and an entity that Reep
        # itself marks as women's is never linked, whatever its Transfermarkt id says (nothing about it is kept)
        n_women = con.execute(f"""select count(*) from _link l join {pq('entities')} e on e.reep_id = l.reep_id
            where e.gender = 'women'""").fetchone()[0]
        con.execute(f"""delete from _link where reep_id in (select reep_id from {pq('entities')} where gender = 'women')""")
        con.execute("""create or replace temp table _amb as select reep_id, entity_type from _link
            group by all having count(distinct cid) > 1""")
        con.execute("""create or replace temp table _ok as select l.* from _link l
            anti join _amb a on a.reep_id = l.reep_id and a.entity_type = l.entity_type""")
        # only the bridges of linked entities (a few hundred thousand of the 11 million rows)
        con.execute(f"""create or replace temp table _br as
            select o.cid, b.entity_type, b.provider, b.namespace, b.external_id
            from {pq('bridges')} b left join _rd r on r.from_id = b.reep_id
            join _ok o on o.reep_id = coalesce(r.to_id, b.reep_id) and o.entity_type = b.entity_type
            where b.entity_type in ({types}) and b.provider <> 'transfermarkt'""")
        con.execute(f"""insert into meta.data_conflicts
            select '{P}:' || entity_type || ':' || reep_id, entity_type, min(cid), 'identity', '{P}', reep_id,
                   'transfermarkt', string_agg(distinct cid, ' ' order by cid), 'kept apart (ambiguous)', '{ts}'
            from _link where (reep_id, entity_type) in (select reep_id, entity_type from _amb) group by all""")
        # 1. the Reep id itself
        con.execute(f"""insert into meta.entity_external_ids
            select min(cid), entity_type, '{P}', reep_id, null, null,
                   case when count(distinct cid) > 1 then 0.5 else 0.99 end,
                   case when count(distinct cid) > 1 then 'ambiguous' else 'bridged' end, '{P}', '{ts}', '{ts}'
            from _link group by reep_id, entity_type order by entity_type, reep_id""")
        # 2. other providers' ids for the same entity (only unambiguous links; never over an existing mapping)
        con.execute("""create or replace temp table _other as
            select distinct cid, entity_type, provider || case when namespace is null or namespace = ''
                   then '' else ':' || namespace end provider_ns, external_id from _br""")
        con.execute(f"""insert into meta.data_conflicts
            select '{P}:' || o.entity_type || ':' || o.provider_ns || ':' || o.external_id, o.entity_type, o.cid, 'identity',
                   '{P}', o.external_id, x.evidence_source, x.canonical_entity_id, 'kept existing mapping', '{ts}'
            from _other o join meta.entity_external_ids x on x.entity_type = o.entity_type
              and x.provider_id = o.provider_ns and x.external_id = o.external_id and x.canonical_entity_id <> o.cid""")
        con.execute("""create or replace temp table _new as select o.* from _other o
            anti join (select entity_type, provider_ns, external_id from _other group by all having count(distinct cid) > 1) d
              on d.entity_type = o.entity_type and d.provider_ns = o.provider_ns and d.external_id = o.external_id
            anti join meta.entity_external_ids x
              on x.entity_type = o.entity_type and x.provider_id = o.provider_ns and x.external_id = o.external_id""")
        con.execute(f"""insert into meta.entity_external_ids
            select cid, entity_type, provider_ns, external_id, null, null, 0.9, 'bridged', '{P}', '{ts}', '{ts}'
            from _new order by entity_type, provider_ns, external_id""")
        # 3. Wikidata overlay: a second, independent link (the project's own Wikidata files may corroborate it later)
        con.execute(f"""create or replace temp table _wd as
            select distinct o2.cid, o2.entity_type, ol.qid from {pq('overlay_links')} ol left join _rd r on r.from_id = ol.reep_id
            join _ok o2 on o2.reep_id = coalesce(r.to_id, ol.reep_id) and o2.entity_type = ol.entity_type""")
        con.execute(f"""insert into meta.entity_external_ids
            select w.cid, w.entity_type, 'wikidata', w.qid, null, null, 0.9, 'bridged', '{P}', '{ts}', '{ts}' from _wd w
            anti join (select qid from _wd group by qid having count(distinct cid) > 1) d on d.qid = w.qid
            anti join meta.entity_external_ids x on x.entity_type = w.entity_type and x.provider_id = 'wikidata'
              and x.external_id = w.qid
            order by w.entity_type, w.qid""")
        # 4. aliases (evidence only)
        con.execute(f"""insert into silver.entity_aliases
            select distinct l.cid, a.alias, a.alias_kind, null, '{P}', '{version}' from {pq('provider_aliases')} a
            join _ok l on l.reep_id = a.reep_id where a.alias is not null order by all""")
        con.execute(f"""insert into silver.entity_aliases
            select distinct l.cid, a.alias, 'wikidata', a.language, '{P}', '{version}' from {pq('overlay_aliases')} a
            join _ok l on l.reep_id = a.reep_id where a.alias is not null order by all""")
        n_links = con.execute("select count(*) from _link").fetchone()[0]
        if n_links == 0:
            raise EmptySource("Reep: no Transfermarkt id linked (empty or unreadable bridges)")
        counts = {
            "crosswalk": con.execute(f"select count(*) from meta.entity_external_ids where evidence_source = '{P}'").fetchone()[0],
            "aliases": con.execute(f"select count(*) from silver.entity_aliases where _source = '{P}'").fetchone()[0],
            "_conflicts": con.execute(f"select count(*) from meta.data_conflicts where conflict_id like '{P}:%'").fetchone()[0],
            "_excluded_not_men": n_women,
        }
        for t in ("_rd", "_br", "_link", "_amb", "_ok", "_other", "_new", "_wd"):
            con.execute(f"drop table if exists {t}")
        return counts
