"""Parity and regression report (PR 38 §14-15).

Two comparisons:

1. dataset parity: every table of gold/transfermarkt_compat.duckdb against the bronze file it was rebuilt from
   (rows, columns, types, order-sensitive content hash). Any difference is a regression of the platform itself;
2. output parity: packs, entities and manifest generated from gold against the committed baseline
   (data/baseline/baseline.json + ids.json.gz) and, item by item, against a reference packs directory.

Every difference is classified:

- `identical`;
- `additive` (new questions, entities or public ids; nothing removed);
- `new_information` (same ids, different content: a newer upstream version changed facts or rankings);
- `normalization` (only the manifest's volatile or counter fields changed);
- `suspect` (removals within tolerance: reviewed in the pull request, never automatic);
- `regression` (a pack, a field or a public id family disappeared, or removals beyond tolerance, or a dataset
  table differs): publication is blocked.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from .baseline import entity_ids, item_ids, snapshot_dataset, snapshot_outputs
from .paths import BASELINE, BASELINE_DIR

IDS_FILE = BASELINE_DIR / "ids.json.gz"
MAX_REMOVED_ITEMS = 0.05        # share of a game's questions that may disappear in one update before it is a regression
MAX_REMOVED_ENTITIES = 0.02


def load_baseline() -> tuple[dict, dict]:
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    ids = json.loads(gzip.decompress(IDS_FILE.read_bytes()))
    return base, ids


def dataset_parity(bronze_db: Path, gold_db: Path) -> dict:
    a, b = snapshot_dataset(bronze_db), snapshot_dataset(gold_db)
    tables = {}
    for t in sorted(set(a["tables"]) | set(b["tables"])):
        x, y = a["tables"].get(t), b["tables"].get(t)
        if x == y:
            tables[t] = "identical"
        elif x is None:
            tables[t] = "additive"
        else:
            tables[t] = "regression"
    status = "regression" if "regression" in tables.values() else "identical"
    return {"status": status, "tables": tables, "upstream_commit": [a["upstream_commit"], b["upstream_commit"]]}


def _items_by_id(packs_dir: Path) -> dict[str, dict[str, str]]:
    out = {}
    for f in sorted((packs_dir / "games").glob("*.json")):
        out[f.stem] = {it["id"]: json.dumps(it, sort_keys=True, ensure_ascii=False) for it in json.loads(f.read_text("utf-8"))}
    return out


def output_parity(packs_dir: Path, *, reference_dir: Path | None = None) -> dict:
    base, base_ids = load_baseline()
    cur = snapshot_outputs(packs_dir)
    ref_items = _items_by_id(reference_dir) if reference_dir else None
    new_items = _items_by_id(packs_dir) if reference_dir else None
    now_items = item_ids(packs_dir)
    games, worst = {}, "identical"
    order = ["identical", "normalization", "additive", "new_information", "suspect", "regression"]

    def bump(level: str) -> None:
        nonlocal worst
        if order.index(level) > order.index(worst):
            worst = level

    for g, b in sorted(base["outputs"]["games"].items()):
        c = cur["games"].get(g)
        if c is None:
            games[g] = {"status": "regression", "why": "pack missing"}
            bump("regression")
            continue
        before, after = set(base_ids["items"].get(g, [])), now_items.get(g, set())
        removed, added = sorted(before - after), sorted(after - before)
        lost_fields = sorted(set(b["fields"]) - set(c["fields"]))
        changed = None
        if ref_items is not None and new_items is not None:
            common = set(ref_items.get(g, {})) & set(new_items.get(g, {}))
            changed = sum(ref_items[g][i] != new_items[g][i] for i in common)
        if c["sha256"] == b["sha256"]:
            status = "identical"
        elif lost_fields or (before and len(removed) / len(before) > MAX_REMOVED_ITEMS):
            status = "regression"
        elif removed:
            status = "suspect"
        elif added and not changed and c["item_ids_sha256"] != b["item_ids_sha256"]:
            status = "additive"
        else:
            status = "new_information"
        bump(status)
        games[g] = {"status": status, "items": [b["items"], c["items"]], "removed": len(removed), "added": len(added),
                    "changed": changed, "lost_fields": lost_fields, "removed_sample": removed[:10]}
    for g in sorted(set(cur["games"]) - set(base["outputs"]["games"])):
        games[g] = {"status": "additive", "items": [0, cur["games"][g]["items"]]}
        bump("additive")

    ents_before, ents_after = set(base_ids["entities"]), entity_ids(packs_dir)
    lost_e = sorted(ents_before - ents_after)
    be, ce = base["outputs"]["entities"], cur["entities"]
    lost_prefixes = sorted(set(be["id_prefixes"]) - set(ce["id_prefixes"]))
    lost_ent_fields = sorted(set(be["fields"]) - set(ce["fields"]))
    if ce["sha256"] == be["sha256"]:
        e_status = "identical"
    elif lost_prefixes or lost_ent_fields or (ents_before and len(lost_e) / len(ents_before) > MAX_REMOVED_ENTITIES):
        e_status = "regression"
    elif lost_e:
        e_status = "suspect"
    elif ents_after - ents_before and ce["ids_sha256"] != be["ids_sha256"]:
        e_status = "additive"
    else:
        e_status = "new_information"
    bump(e_status)
    lost_public_prefixes = sorted(set(base["outputs"]["public_ids"]["prefixes"]) - set(cur["public_ids"]["prefixes"]))
    if lost_public_prefixes:
        bump("regression")
    bm, cm = base["outputs"]["manifest"], cur["manifest"]
    m_status = ("identical" if bm["stable_sha256"] == cm["stable_sha256"] else
                "regression" if set(bm["keys"]) - set(cm["keys"]) else "normalization")
    bump(m_status)
    return {
        "status": worst,
        "games": games,
        "entities": {"status": e_status, "count": [be["count"], ce["count"]], "removed": len(lost_e),
                     "added": len(ents_after - ents_before), "removed_sample": lost_e[:10],
                     "lost_id_prefixes": lost_prefixes, "lost_fields": lost_ent_fields},
        "public_ids": {"lost_prefixes": lost_public_prefixes, "distinct": [base["outputs"]["public_ids"]["distinct"],
                                                                         cur["public_ids"]["distinct"]]},
        "manifest": {"status": m_status, "counts": [bm["counts"], cm["counts"]]},
        "questions_total": [base["outputs"]["questions_total"], cur["questions_total"]],
    }


def blocking(report: dict) -> bool:
    return report.get("status") == "regression" or report.get("dataset", {}).get("status") == "regression"


def to_markdown(report: dict) -> str:
    lines = ["# Rapporto di parità", "", f"Esito complessivo: **{report['status']}**", ""]
    if "dataset" in report:
        d = report["dataset"]
        lines += [f"## Dataset (gold contro bronze): {d['status']}", "", "| tabella | esito |", "|---|---|"]
        lines += [f"| {t} | {s} |" for t, s in d["tables"].items()] + [""]
    lines += ["## Pacchetti", "", "| gioco | esito | domande (prima → dopo) | tolte | nuove | cambiate |", "|---|---|---|---|---|---|"]
    for g, x in report["games"].items():
        items = x.get("items", ["?", "?"])
        lines.append(f"| {g} | {x['status']} | {items[0]} → {items[1]} | {x.get('removed', 0)} | {x.get('added', 0)} | "
                     f"{'' if x.get('changed') is None else x['changed']} |")
    e = report["entities"]
    lines += ["", f"## Entità: {e['status']} ({e['count'][0]} → {e['count'][1]}, tolte {e['removed']}, nuove {e['added']})",
              "", (f"Manifest: {report['manifest']['status']} · domande totali {report['questions_total'][0]} → "
              f"{report['questions_total'][1]}")]
    if report["public_ids"]["lost_prefixes"]:
        lines.append(f"Famiglie di id pubblici scomparse: {report['public_ids']['lost_prefixes']}")
    return "\n".join(lines) + "\n"
