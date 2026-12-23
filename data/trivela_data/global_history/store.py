"""The experimental warehouse: tables, bulk loading and the one register of clubs and people every reader goes through.

Identity (SPEC §0.19). An id is asked for with the evidence at hand, strongest first: Transfermarkt id, Wikidata item, then
the source's own key. Two sources meet on the same person only through an id they share, directly or in the crosswalk of
the platform; a name never joins two people. What has only a name stays a person of that source (`anchor` = `name`),
ready to be linked later by a rule with its evidence, and is never counted together with a homonym.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import duckdb

from ..paths import ROOT
from ..platform.ids import canonical_id
from . import comps

HERE = Path(__file__).parent
WAREHOUSE = ROOT / "warehouse"
DB = WAREHOUSE / "history.duckdb"
PLATFORM = WAREHOUSE / "trivela.duckdb"
CACHE = ROOT / "cache" / "global_history"                  # downloads, never committed
OUT = ROOT / "history"                                     # pins, names, matrix: committed
NOT_MEN = OUT / "not_men.json"                             # linked as players, but not men (people.verify)


def bulk(con, table: str, rows: list[dict]) -> int:
    """Insert dictionaries; a key that is not a column is an error, a missing one is NULL."""
    if not rows:
        return 0
    types = {r[0]: r[1] for r in con.execute(f"describe {table}").fetchall()}
    extra = {k for r in rows for k in r} - set(types)
    if extra:
        raise KeyError(f"{table}: unknown columns {sorted(extra)}")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    spec = "{" + ", ".join(f"{k}: '{v}'" for k, v in types.items()) + "}"
    try:
        con.execute(f"insert into {table} select {', '.join(types)} from read_json('{f.name}', format = 'newline_delimited', columns = {spec})")
    finally:
        os.unlink(f.name)
    return len(rows)


class Register:
    """Clubs, national teams and people: one id each, from the strongest identifier known."""

    def __init__(self, con, platform: Path | None = None):
        self.con = con
        self.teams: dict[str, dict] = {}
        self.people: dict[str, dict] = {}
        self.links: dict[tuple[str, str], tuple[str, str, str]] = {}         # (provider, external id) -> (person, status, evidence)
        self.not_men: set[str] = set(json.loads(NOT_MEN.read_text(encoding="utf-8"))["not_men"]) if NOT_MEN.exists() else set()
        self.q2tm: dict[str, str] = {}
        self.tq2tm: dict[str, str] = {}
        if platform and platform.exists():
            con.execute(f"attach '{platform}' as pf (read_only)")
            # an item bridged to two Transfermarkt profiles is ambiguous and links nobody
            for kind, out in (("player", self.q2tm), ("team", self.tq2tm)):
                rows = con.execute("""select w.external_id, min(t.external_id), count(distinct t.external_id) from pf.meta.entity_external_ids w
                    join pf.meta.entity_external_ids t on t.canonical_entity_id = w.canonical_entity_id and t.entity_type = w.entity_type
                    where w.entity_type = ? and w.provider_id = 'wikidata' and t.provider_id = 'transfermarkt'
                      and w.mapping_status in ('anchor', 'bridged', 'corroborated') and t.mapping_status = 'anchor' group by 1""", [kind]).fetchall()
                out.update({q: tm for q, tm, n in rows if n == 1})

    def person(self, *, name: str | None = None, tm: str | None = None, qid: str | None = None, key: tuple[str, str] | None = None,
               dob: str | None = None, evidence: str = "") -> str:
        """The id of a person. `key` = (provider, its own id) is used when nothing stronger is known, and linked otherwise."""
        qid = None if qid in self.not_men and key else qid
        if not tm:                                     # met before under this item, or under this key of the source
            for k in (("wikidata", qid) if qid else None, key if not qid else None):
                if k in self.links:
                    pid = self.links[k][0]
                    if key and key not in self.links:
                        self.links[key] = (pid, "bridged", evidence or "wikidata")
                    return pid
        basis = "tm" if tm else "wikidata" if qid else "source"
        if not tm and qid in self.q2tm:
            tm, basis = self.q2tm[qid], "wikidata>tm"
        if tm:
            pid = canonical_id("player", "transfermarkt", str(tm))
        elif qid:
            pid = canonical_id("player", "wikidata", qid)
        elif key:
            pid = canonical_id("player", *key)
        else:
            raise ValueError("a person needs an identifier")
        p = self.people.setdefault(pid, {"person_id": pid, "name": name, "dob": dob, "qid": qid, "tm": tm, "basis": basis,
                                         "anchor": "transfermarkt" if tm else "wikidata" if qid else key[0]})
        for k, v in (("name", name), ("dob", dob), ("qid", qid), ("tm", tm)):
            if v and not p[k]:
                p[k] = v
        for prov, ext in (("transfermarkt", tm), ("wikidata", qid), key or ("", None)):
            if ext and (prov, str(ext)) not in self.links:
                self.links[prov, str(ext)] = (pid, "anchor" if prov == p["anchor"] else "bridged", evidence or basis)
        return pid

    def team(self, *, name: str, kind: str = "club", tm: str | None = None, qid: str | None = None, key: str | None = None, country: str | None = None) -> str:
        from .clubs import same

        if qid in same():
            qid, known = same()[qid]
            tm = tm or known
        if not tm and qid in self.tq2tm:
            tm = self.tq2tm[qid]
        if kind == "national":
            tid, anchor = canonical_id("team", "national", name), "national"
        elif tm:
            tid, anchor = canonical_id("team", "transfermarkt", str(tm)), "transfermarkt"
        elif qid:
            tid, anchor = canonical_id("team", "wikidata", qid), "wikidata"
        else:
            tid, anchor = canonical_id("team", "name", key or name), "name"
        t = self.teams.setdefault(tid, {"team_id": tid, "kind": kind, "name": name, "country": country, "qid": qid, "tm": tm, "anchor": anchor})
        for k, v in (("country", country), ("qid", qid), ("tm", tm)):
            if v and not t[k]:
                t[k] = v
        return tid

    def write(self) -> None:
        bulk(self.con, "team", list(self.teams.values()))
        bulk(self.con, "person", list(self.people.values()))
        bulk(self.con, "person_link", [{"person_id": p, "provider": a, "external_id": b, "status": s, "evidence": e}
                                       for (a, b), (p, s, e) in sorted(self.links.items())])


class Batch:
    """What one reader found, table by table; written at once so that a reader that fails leaves nothing behind."""

    def __init__(self, source_id: str):
        self.source_id = source_id
        self.rows: dict[str, list[dict]] = {t: [] for t in ("match", "goal", "lineup", "card", "kick", "stat", "season_player")}
        self.docs: dict[str, dict] = {}

    def add(self, table: str, **row) -> None:
        self.rows[table].append({"source_id": self.source_id, **row})

    def doc(self, doc: str, title: str, ref: str | int, sha256: str | None) -> str:
        self.docs[doc] = {"source_id": self.source_id, "doc": doc, "title": title, "ref": str(ref), "sha256": sha256}
        return doc

    def write(self, con) -> dict[str, int]:
        keys = [r["key"] for r in self.rows["match"]]
        if len(keys) != len(set(keys)):
            dup = sorted({k for k in keys if keys.count(k) > 1})[:5] if len(keys) < 5000 else "…"
            raise ValueError(f"{self.source_id}: two matches with the same key {dup}")
        bulk(con, "document", list(self.docs.values()))
        return {t: bulk(con, f"claim.{t}", r) for t, r in self.rows.items() if r}


def create(path: Path | None = None):
    path = path or DB
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    con = duckdb.connect(str(path))
    con.execute("set threads = 4")
    con.execute("set preserve_insertion_order = true")
    con.execute((HERE / "schema.sql").read_text(encoding="utf-8"))
    bulk(con, "competition", [{"comp": c.code, "name": c.name, "family": c.family, "country": c.country, "class": c.cls,
                               "first_season": comps.label(c.code, c.y0), "last_season": comps.label(c.code, c.y1) if c.y1 is not None else None,
                               "note": c.note or None} for c in comps.COMPS])
    con.executemany("insert into edition values (?, ?, ?, ?, ?, ?, ?, ?)", comps.editions())
    return con
