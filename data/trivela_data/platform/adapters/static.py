"""Versioned inputs that already live in the repository (data/static): registered as sources with checksum and
provenance, so that every fact the generators read has a recorded origin (PR 38 §7).

They are refreshed automatically by static_refresh.py (first Monday of the month, in the candidate run, with the
previous file kept on any failure); this adapter snapshots them into bronze by checksum and, where the canonical model
has a place for them, loads them into silver:

- Wikidata: awards (silver.awards, players by Transfermarkt id), coach birth dates (silver.coaches: the file holds
  Wikidata labels, matched to the Transfermarkt coach names of the crosswalk as the generators do), club spells (silver.player_team_spells: soft evidence, SPEC §0.13); the Transfermarkt id ↔ Wikidata
  QID pairs of the awards corroborate Reep's overlay after ingestion (crosswalk.corroborate);
- the other files (World Cup and Euro line-ups, World Cup 2026 knockouts, asset manifests) are registered only;
  intl_lineups.json is registered twice, once per source (fjelstul_worldcup, wikipedia_euro), both CC BY-SA 4.0.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ...paths import ROOT
from .. import perimeter
from ..paths import STAGING
from ..util import sha256_bytes, sha256_file, temp_table
from .base import Adapter, Discovery, FetchResult

STATIC = ROOT / "static"


class StaticFiles(Adapter):
    def __init__(self, source_id: str, files: tuple[str, ...]):
        self.source_id = source_id
        self.dataset_id = "data/static"
        self.files = files
        self.loads_silver = source_id == "wikidata_static"   # the others are registered for provenance only

    def discover(self, pin: dict | None = None) -> Discovery:   # pinned by the repository commit itself
        self.check_allowed()
        digest = sha256_bytes("".join(f"{f}:{sha256_file(STATIC / f)};" for f in self.files).encode())
        return Discovery(version=digest[:16], upstream_ref=f"sha256:{digest}")

    def fetch(self, discovery: Discovery, dest: Path, staging: Path) -> FetchResult:
        final = dest / discovery.version
        files, total = {}, 0
        if not final.exists():
            tmp = staging / f"{self.source_id}.fetch"
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            for f in self.files:
                shutil.copyfile(STATIC / f, tmp / f)
            final.parent.mkdir(parents=True, exist_ok=True)
            tmp.replace(final)
        for f in self.files:
            files[f] = sha256_file(final / f)
            total += (final / f).stat().st_size
        as_of = None
        if "wd_careers.json" in self.files:
            as_of = json.loads((final / "wd_careers.json").read_text(encoding="utf-8")).get("fetched")
        return FetchResult(version=discovery.version, files=files, bytes=total, data_as_of=as_of,
                           upstream_ref=discovery.upstream_ref)

    def load_silver(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        self.delete_source_rows(con, self.source_id)
        if self.source_id != "wikidata_static":
            return {}
        return self._load_wikidata(con, bronze, version, ts)

    def _load_wikidata(self, con, bronze: Path, version: str, ts: str) -> dict[str, int]:
        sid = self.source_id
        con.execute(f"delete from meta.entity_external_ids where evidence_source = '{sid}'")   # rows of older versions
        awards = json.loads((bronze / "awards.json").read_text(encoding="utf-8"))
        # men's football only (perimeter.py): a row without an explicit male classification never enters silver
        men = perimeter.award_rows(awards)
        excluded = sum(len(awards.get(k, [])) for k in perimeter.AWARD_KEYS) - len(men)
        rows = [(award, r.get("year"), str(r["tm"]) if r.get("tm") is not None else None, r.get("label"), r.get("qid"), i)
                for i, (award, r) in enumerate(men)]
        temp_table(con, "_aw", "award varchar, year integer, tm varchar, label varchar, qid varchar, n bigint", rows, STAGING)
        con.execute(f"""insert into silver.awards select a.award, a.year, x.canonical_entity_id, a.label, a.qid, '{sid}',
            '{version}', a.n from _aw a left join meta.entity_external_ids x on x.entity_type = 'player'
            and x.provider_id = 'transfermarkt' and x.mapping_status = 'anchor' and x.external_id = a.tm order by a.award, a.n""")
        # managers.json holds Wikidata only (QID, date of birth, normalised labels): the Transfermarkt coach names of
        # the crosswalk are matched to the labels here, with the rule of managers.from_file
        from ...managers import from_file
        tm_names = [n for (n,) in con.execute("""select distinct external_id from meta.entity_external_ids
            where entity_type = 'coach' and provider_id = 'transfermarkt' order by 1""").fetchall()]
        managers = from_file(json.loads((bronze / "managers.json").read_text(encoding="utf-8")), tm_names)
        temp_table(con, "_mg", "name varchar, qid varchar, dob date, n bigint",
                   [(k, v.get("qid"), v.get("dob"), i) for i, (k, v) in enumerate(sorted(managers.items()))], STAGING)
        con.execute(f"""insert into silver.coaches select x.canonical_entity_id, m.name, m.dob, '{sid}', '{version}', m.n
            from _mg m join meta.entity_external_ids x on x.entity_type = 'coach' and x.provider_id = 'transfermarkt'
            and x.external_id = m.name order by m.n""")
        spells = json.loads((bronze / "wd_careers.json").read_text(encoding="utf-8"))["spells"]
        temp_table(con, "_sp", "pid varchar, team varchar, s integer, e integer, apps integer, n bigint",
                   [(str(p), str(t), s, e, a, i) for i, (p, t, s, e, a) in enumerate(spells)], STAGING)
        con.execute(f"""insert into silver.player_team_spells select p.canonical_entity_id, t.canonical_entity_id, s.s, s.e,
            s.apps, '{sid}', '{version}', s.n from _sp s
            left join meta.entity_external_ids p on p.entity_type = 'player' and p.provider_id = 'transfermarkt'
              and p.mapping_status = 'anchor' and p.external_id = s.pid
            left join meta.entity_external_ids t on t.entity_type = 'team' and t.provider_id = 'transfermarkt'
              and t.mapping_status = 'anchor' and t.external_id = s.team order by s.n""")
        for t in ("_aw", "_mg", "_sp"):
            con.execute(f"drop table {t}")
        counts = {t: con.execute(f"select count(*) from silver.{t} where _source = '{sid}'").fetchone()[0]
                  for t in ("awards", "coaches", "player_team_spells")}
        return counts | {"_excluded_not_men": excluded}


def static_adapters() -> list[StaticFiles]:
    return [
        StaticFiles("wikidata_static", ("awards.json", "managers.json", "wd_careers.json")),
        StaticFiles("fjelstul_worldcup", ("intl_lineups.json",)),      # the World Cups of intl_lineups.json
        StaticFiles("wikipedia_euro", ("intl_lineups.json",)),         # the Euros of intl_lineups.json
        StaticFiles("openfootball_worldcup", ("openfootball_wc2026.json",)),
        StaticFiles("wikimedia_assets", ("crests.json", "photos.json", "assets_sources.json")),
        StaticFiles("football_logos", ("logos_map.json",)),
    ]
