"""Parity and regression report (PR 38 §14-15): **zero automatic loss**.

Two comparisons:

1. dataset parity: every table of gold/transfermarkt_compat.duckdb against the bronze file it was rebuilt from
   (rows, columns, types, order-sensitive content hash); and the domain counts of the new Transfermarkt version
   against the approved ones (a domain may grow, never shrink);
2. output parity: packs, entities and manifest generated from gold against the **approved** baseline (by default the
   one committed on the default branch, `TRIVELA_APPROVED_REF`, so that a candidate can never approve itself) and,
   question by question, against the committed packs.

Nothing that the approved baseline holds may disappear: not one question id, entity id, field, family of public ids
or domain count. The only way to remove something is an explicit exception (data/baseline/exceptions.json) that
names every removed id with a reason and is bound to the approved baseline it applies to (`base_baseline_sha256`):
it reaches the default branch only through a reviewed and merged pull request, and it stops applying as soon as the
baseline changes. The candidate pipeline writes the proposal (exceptions-proposed.json) for the reviewer.

Classes, from mildest to worst:

- `identical`;
- `normalization` (only the manifest's volatile or counter fields changed);
- `additive` (new questions, entities or ids; nothing removed, nothing changed);
- `new_information` (existing questions whose content changed: reported with a sample, never silent);
- `approved_removal` (removals, all covered by a valid exception);
- `regression` (any removal without exception, lost field or id family, a dataset table that differs from bronze, a
  domain that shrank): blocks the candidate and the approved publication.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from .baseline import entity_ids, item_ids, snapshot_dataset, snapshot_outputs
from .paths import BASELINE, BASELINE_DIR

IDS_FILE = BASELINE_DIR / "ids.json.gz"
EXCEPTIONS = BASELINE_DIR / "exceptions.json"
ORDER = ["identical", "normalization", "additive", "new_information", "approved_removal", "regression"]


# ---- approved baseline ----------------------------------------------------------------------------------------------
def _git_show(ref: str, path: Path) -> bytes | None:
    repo = BASELINE_DIR.parent.parent
    rel = path.resolve().relative_to(repo.resolve())
    r = subprocess.run(["git", "show", f"{ref}:{rel.as_posix()}"], cwd=repo, capture_output=True, check=False)
    return r.stdout if r.returncode == 0 else None


def approved_ref() -> str | None:
    """Where the approved baseline is read from: a git ref (the default branch in CI) or the working tree (None)."""
    return os.environ.get("TRIVELA_APPROVED_REF") or None


def load_baseline(ref: str | None = None) -> tuple[dict, dict, str] | None:
    """(baseline, ids, sha256 of baseline.json) at a git ref, or in the working tree; None if there is none yet."""
    if ref:
        raw, ids_raw = _git_show(ref, BASELINE), _git_show(ref, IDS_FILE)
        if raw is None or ids_raw is None:
            return None
    else:
        if not BASELINE.exists() or not IDS_FILE.exists():
            return None
        raw, ids_raw = BASELINE.read_bytes(), IDS_FILE.read_bytes()
    return json.loads(raw), json.loads(gzip.decompress(ids_raw)), hashlib.sha256(raw).hexdigest()


def load_exceptions(base_sha: str, path: Path = EXCEPTIONS) -> dict:
    """Exceptions bound to the approved baseline `base_sha`; an exception written for another baseline is ignored."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if data.get("base_baseline_sha256") == base_sha else {}


PLACEHOLDER = "DA COMPILARE"
# motivations that say nothing about the specific loss (compared lower-case, without punctuation)
GENERIC_REASONS = {"ok", "si", "sì", "approvato", "approvata", "rimozione approvata", "rimozione", "tolta", "tolto",
                   "da confermare", "confermato", "confermata", "fatto cambiato", "dato cambiato", "aggiornamento",
                   "aggiornamento dei dati", "nuova versione", "nuova versione delle fonti", "non più verificabile",
                   "fatto cambiato o non più verificabile", "vedi pr", "come da revisione", "nessun problema"}
MIN_REASON_WORDS = 5


def valid_reason(text) -> bool:
    """A reason documents one intentional loss: written by the reviewer (never the proposed placeholder), at least
    MIN_REASON_WORDS words, and not one of the generic phrases above."""
    t = str(text or "").strip()
    if not t or PLACEHOLDER.lower() in t.lower() or "da confermare" in t.lower():
        return False
    norm = re.sub(r"[^\w\s]", "", t.lower()).strip()
    return norm not in GENERIC_REASONS and len(norm.split()) >= MIN_REASON_WORDS


def _excepted(exc: dict, kind: str, key: str, game: str | None = None) -> bool:
    bucket = exc.get(kind, {})
    if game is not None:
        bucket = bucket.get(game, {})
    return key in bucket and valid_reason(bucket[key])


# ---- dataset -----------------------------------------------------------------------------------------------------
def dataset_parity(bronze_db: Path, gold_db: Path) -> dict:
    a, b = snapshot_dataset(bronze_db), snapshot_dataset(gold_db)
    tables = {}
    for t in sorted(set(a["tables"]) | set(b["tables"])):
        x, y = a["tables"].get(t), b["tables"].get(t)
        tables[t] = "identical" if x == y else "additive" if x is None else "regression"
    status = "regression" if "regression" in tables.values() else "identical"
    return {"status": status, "tables": tables, "upstream_commit": [a["upstream_commit"], b["upstream_commit"]]}


def domain_parity(new: dict, approved: dict, exc: dict | None = None) -> dict:
    """A domain count of the source may grow, never shrink (unless an exception says why)."""
    exc = exc or {}
    rows, status = {}, "identical"
    for k in sorted(set(approved) | set(new)):
        before, after = approved.get(k), new.get(k)
        if after is None or (before is not None and after < before):
            s = "approved_removal" if _excepted(exc, "domains", k) else "regression"
        elif before is None or after > before:
            s = "additive"
        else:
            s = "identical"
        rows[k] = {"status": s, "approved": before, "new": after}
        if ORDER.index(s) > ORDER.index(status):
            status = s
    return {"status": status, "domains": rows}


# ---- outputs ------------------------------------------------------------------------------------------------------
def _items_by_id(packs_dir: Path) -> dict[str, dict[str, str]]:
    out = {}
    for f in sorted((packs_dir / "games").glob("*.json")):
        out[f.stem] = {it["id"]: json.dumps(it, sort_keys=True, ensure_ascii=False) for it in json.loads(f.read_text("utf-8"))}
    return out


def output_parity(packs_dir: Path, *, reference_dir: Path | None = None, ref: str | None = None,
                  approved: tuple[dict, dict, str] | None = None, exceptions_path: Path = EXCEPTIONS) -> dict:
    approved = approved or load_baseline(ref if ref is not None else approved_ref())
    if approved is None:
        raise FileNotFoundError("no approved baseline: create it with `python -m trivela_data.platform baseline`")
    base, base_ids, base_sha = approved
    exc = load_exceptions(base_sha, exceptions_path)
    cur = snapshot_outputs(packs_dir)
    ref_items = _items_by_id(reference_dir) if reference_dir else None
    new_items = _items_by_id(packs_dir) if reference_dir else None
    now_items = item_ids(packs_dir)
    games, worst = {}, "identical"
    removed_unapproved: dict[str, list[str]] = {}

    def bump(level: str) -> None:
        nonlocal worst
        if ORDER.index(level) > ORDER.index(worst):
            worst = level

    for g, b in sorted(base["outputs"]["games"].items()):
        c = cur["games"].get(g)
        if c is None:
            games[g] = {"status": "regression", "why": "pack missing", "items": [b["items"], 0]}
            removed_unapproved[g] = sorted(base_ids["items"].get(g, []))
            bump("regression")
            continue
        before, after = set(base_ids["items"].get(g, [])), now_items.get(g, set())
        removed, added = sorted(before - after), sorted(after - before)
        unapproved = [i for i in removed if not _excepted(exc, "items", i, g)]
        lost_fields = sorted(set(b["fields"]) - set(c["fields"]))
        changed, changed_sample = None, []
        if ref_items is not None and new_items is not None:
            common = sorted(set(ref_items.get(g, {})) & set(new_items.get(g, {})))
            diff = [i for i in common if ref_items[g][i] != new_items[g][i]]
            changed, changed_sample = len(diff), diff[:10]
        if c["sha256"] == b["sha256"]:
            status = "identical"
        elif lost_fields or unapproved:
            status = "regression"
        elif removed:
            status = "approved_removal"
        elif changed:
            status = "new_information"
        elif added:
            status = "additive"
        else:
            status = "new_information"      # same ids and no reference to compare with: something changed
        if unapproved:
            removed_unapproved[g] = unapproved
        bump(status)
        games[g] = {"status": status, "items": [b["items"], c["items"]], "removed": len(removed),
                    "removed_unapproved": len(unapproved), "added": len(added), "changed": changed,
                    "lost_fields": lost_fields, "removed_sample": removed[:10], "changed_sample": changed_sample}
    for g in sorted(set(cur["games"]) - set(base["outputs"]["games"])):
        games[g] = {"status": "additive", "items": [0, cur["games"][g]["items"]]}
        bump("additive")

    ents_before, ents_after = set(base_ids["entities"]), entity_ids(packs_dir)
    lost_e = sorted(ents_before - ents_after)
    lost_e_unapproved = [e for e in lost_e if not _excepted(exc, "entities", e)]
    be, ce = base["outputs"]["entities"], cur["entities"]
    lost_prefixes = sorted(set(be["id_prefixes"]) - set(ce["id_prefixes"]))
    lost_ent_fields = sorted(set(be["fields"]) - set(ce["fields"]))
    if ce["sha256"] == be["sha256"]:
        e_status = "identical"
    elif lost_prefixes or lost_ent_fields or lost_e_unapproved:
        e_status = "regression"
    elif lost_e:
        e_status = "approved_removal"
    elif ents_after - ents_before:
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
        "approved_baseline_sha256": base_sha,
        "approved_ref": ref if ref is not None else approved_ref(),
        "exceptions_applied": bool(exc),
        "games": games,
        "removed_unapproved": removed_unapproved,
        "entities": {"status": e_status, "count": [be["count"], ce["count"]], "removed": len(lost_e),
                     "removed_unapproved": lost_e_unapproved, "added": len(ents_after - ents_before),
                     "removed_sample": lost_e[:10], "lost_id_prefixes": lost_prefixes, "lost_fields": lost_ent_fields},
        "public_ids": {"lost_prefixes": lost_public_prefixes, "distinct": [base["outputs"]["public_ids"]["distinct"],
                                                                         cur["public_ids"]["distinct"]]},
        "manifest": {"status": m_status, "counts": [bm["counts"], cm["counts"]],
                     "snapshot": [bm.get("snapshot"), cm.get("snapshot")]},
        "questions_total": [base["outputs"]["questions_total"], cur["questions_total"]],
    }


def blocking(report: dict) -> bool:
    return any(report.get(k, {}).get("status") == "regression" for k in ("dataset", "domains")) \
        or report.get("status") == "regression"


def propose_exceptions(report: dict, *, candidate: str, domains: dict | None = None) -> dict | None:
    """The exceptions file the reviewer must approve (by merging it) for the removals of this candidate; None if no
    removal needs one. Every entry says what disappeared; the reason is to be confirmed by the reviewer."""
    # placeholders only: the check refuses them until the reviewer writes why each loss is intended (valid_reason)
    items = {g: {i: f"{PLACEHOLDER}: perché questa domanda sparisce nella candidate {candidate}?" for i in ids}
             for g, ids in report.get("removed_unapproved", {}).items() if ids}
    ents = {e: f"{PLACEHOLDER}: perché questa entità sparisce nella candidate {candidate}?"
            for e in report.get("entities", {}).get("removed_unapproved", [])}
    doms = {k: f"{PLACEHOLDER}: perché il conteggio scende da {v['approved']} a {v['new']} nella candidate {candidate}?"
            for k, v in (domains or {}).get("domains", {}).items() if v["status"] == "regression"}
    if not (items or ents or doms):
        return None
    return {"base_baseline_sha256": report["approved_baseline_sha256"], "candidate": candidate,
            "note": ("Ogni voce va motivata a mano al posto di «DA COMPILARE» (almeno cinque parole che spiegano "
                     "la perdita): finché resta il segnaposto la verifica della PR fallisce. Valgono solo per la "
                     "baseline indicata."), "items": items, "entities": ents, "domains": doms}


def to_markdown(report: dict) -> str:
    lines = ["# Rapporto di parità", "", (f"Esito complessivo: **{report['status']}** · baseline approvata "
             f"`{report.get('approved_baseline_sha256', '')[:12]}` ({report.get('approved_ref') or 'albero di lavoro'})"), ""]
    if "dataset" in report:
        d = report["dataset"]
        lines += [f"## Dataset (gold contro bronze): {d['status']}", "", "| tabella | esito |", "|---|---|"]
        lines += [f"| {t} | {s} |" for t, s in d["tables"].items()] + [""]
    if "domains" in report:
        d = report["domains"]
        lines += [f"## Domini della fonte contro la baseline approvata: {d['status']}", "",
                  "| dominio | approvato | nuovo | esito |", "|---|---|---|---|"]
        lines += [f"| {k} | {v['approved']} | {v['new']} | {v['status']} |" for k, v in d["domains"].items()] + [""]
    lines += ["## Pacchetti", "", "| gioco | esito | domande (prima → dopo) | tolte (non approvate) | nuove | cambiate |",
              "|---|---|---|---|---|---|"]
    for g, x in report["games"].items():
        items = x.get("items", ["?", "?"])
        lines.append(f"| {g} | {x['status']} | {items[0]} → {items[1]} | {x.get('removed', 0)} "
                     f"({x.get('removed_unapproved', 0)}) | {x.get('added', 0)} | "
                     f"{'' if x.get('changed') is None else x['changed']} |")
    e = report["entities"]
    lines += ["", (f"## Entità: {e['status']} ({e['count'][0]} → {e['count'][1]}, tolte {e['removed']}, "
              f"non approvate {len(e['removed_unapproved'])}, nuove {e['added']})"), "",
              (f"Manifest: {report['manifest']['status']} · data dei dati {report['manifest']['snapshot'][0]} → "
              f"{report['manifest']['snapshot'][1]} · domande totali {report['questions_total'][0]} → {report['questions_total'][1]}")]
    if report["public_ids"]["lost_prefixes"]:
        lines.append(f"Famiglie di id pubblici scomparse: {report['public_ids']['lost_prefixes']}")
    changed = {g: x.get("changed_sample") for g, x in report["games"].items() if x.get("changed_sample")}
    if changed:
        lines += ["", "## Domande esistenti con contenuto cambiato (campione)", ""]
        lines += [f"- {g}: {', '.join(ids)}" for g, ids in changed.items()]
    if report.get("removed_unapproved"):
        lines += ["", "## Rimozioni che richiedono approvazione esplicita", "",
                  "Sono elencate in `exceptions-proposed.json`: la candidate non può essere approvata senza di esse."]
    return "\n".join(lines) + "\n"
