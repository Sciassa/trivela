"""Parity and regression report (PR 38 §14-15): **zero automatic loss**.

Two comparisons:

1. dataset parity: every table of gold/transfermarkt_compat.duckdb against the bronze file it was rebuilt from
   (rows, columns, types, order-sensitive content hash); and the domain counts of the new Transfermarkt version
   against the approved ones (a domain may grow, never shrink);
2. output parity: packs, entities and manifest generated from gold against the **approved** baseline (by default the
   one committed on the default branch, `TRIVELA_APPROVED_REF`, so that a candidate can never approve itself) and,
   question by question, against the committed packs.

Nothing that the approved baseline holds may disappear: not one question id, entity id, field, family of public ids
or domain count, and not one fact inside an approved question (`content_parity`): an answer, an accepted alternative,
a member of a list, a player of a line-up, a player, criterion or player-criterion link of the L'Incrocio universe. The only way to remove something is an explicit exception (data/baseline/exceptions.json) that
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
import unicodedata
from pathlib import Path

from .baseline import entity_ids, item_ids, snapshot_dataset, snapshot_outputs
from .paths import BASELINE, BASELINE_DIR, PACKS_OUT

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


def load_exceptions(base_sha: str | None, path: Path = EXCEPTIONS, packs_sha: str | None = None) -> dict:
    """Exceptions bound to the approved state: its baseline (`base_baseline_sha256`) or, only where the default branch
    has no baseline yet, the content of its approved packs (`base_packs_sha256`, `packs_fingerprint`). An exception
    written for another state is ignored, so once merged it is used up."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if base_sha:                       # an approved baseline exists: the exceptions must name it
        return data if data.get("base_baseline_sha256") == base_sha else {}
    return data if packs_sha and data.get("base_packs_sha256") == packs_sha else {}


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
    """`kind` is items, entities, domains or facts (the last two levels: game, then id or fact key)."""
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


# ---- content of the approved questions -------------------------------------------------------------------------------
# Keys that carry provenance, presentation or technical metadata, not football facts: a change there is reported as
# text, never as a loss. Sources are checked by the licence gate, entities by the entity parity above.
# Keys that are choices of the question, not football facts: the options of a multiple-choice question (the wrong ones
# may change; the right one is a fact, by its text: `correct`, resolved by _canonical) and which players of a line-up
# are to be found (`hidden`). A change there is reported, never counted as a loss.
CHOICE_KEYS = frozenset({"options", "hidden"})
TECHNICAL_KEYS = frozenset({"sources", "script", "snapshot", "difficulty", "fame", "entities", "x", "y", "frames",
                            "image", "original", "credit"})


def _canonical(game: str, item: dict) -> dict:
    """The item with its positional references resolved: the right option by its text (`correct`), the criteria of
    every L'Incrocio player by their ids (the universe stores indices into `criteria`), so that reordering is not a
    change and a lost link is."""
    it = dict(item)
    if isinstance(it.get("correct"), int) and isinstance(it.get("options"), list) and 0 <= it["correct"] < len(it["options"]):
        it["correct"] = it["options"][it["correct"]]
    if game == "incrocio" and isinstance(it.get("criteria"), list) and isinstance(it.get("players"), list):
        crit = [c["id"] for c in it["criteria"]]
        it["players"] = [{"id": p[0], "name": p[1], "leagues": p[2], "known": p[3],
                          "crit": sorted(crit[i] for i in p[4]), "soft": sorted(crit[i] for i in p[5]) if len(p) > 5 else []}
                         for p in it["players"]]
    return it


def _facts(value, path: str, out: dict[str, bool], core: bool) -> None:
    """Every fact of a value as `path=value` (lists are sets: order is not information). An element with an `id`
    keeps its own path (`members[tm:p:1]`), so a value stays bound to its player; the bare element path is also a fact,
    so a whole element that disappears is one fact, not one per field. `core` facts (inside a list, the answer, the
    right option) are the ones whose loss blocks; the others are text (titles, wording) and are only reported."""
    if isinstance(value, dict):
        for k, v in value.items():
            if k in TECHNICAL_KEYS:
                continue
            _facts(v, f"{path}.{k}" if path else k, out, (core or k in ("answer", "correct")) and k not in CHOICE_KEYS)
    elif isinstance(value, list):
        for v in value:
            if isinstance(v, dict) and "id" in v:
                el = f"{path}[{v['id']}]"
                out[el] = True
                _facts({k: x for k, x in v.items() if k != "id"}, el, out, True)
            else:
                enc = json.dumps(v, sort_keys=True, ensure_ascii=False) if isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False)
                out[f"{path}[]={enc}"] = path.rsplit(".", 1)[-1] not in CHOICE_KEYS
    else:
        out[f"{path}={json.dumps(value, ensure_ascii=False)}"] = core


def item_facts(game: str, item: dict) -> dict[str, bool]:
    """{fact: is core} of one question."""
    out: dict[str, bool] = {}
    _facts(_canonical(game, item), "", out, False)
    return out


def _fold(fact: str) -> str:
    """A fact without accents and case: «Vastic» and «Vastić» are one name (the speller folds them the same way)."""
    return unicodedata.normalize("NFKD", fact).encode("ascii", "ignore").decode().lower()


def _covered(fact: str, lost_elements: set[str]) -> bool:
    """A fact of an element that disappeared as a whole (reported once, as the element)."""
    for i in range(len(fact)):
        if fact[i] in ".[" and fact[:i] in lost_elements and i:
            return True
    return False


def packs_fingerprint(raw_by_game: dict[str, bytes]) -> str:
    """sha256 of the packs' content (one sha256 per game): the state the exceptions of a default branch without a
    baseline are bound to."""
    return hashlib.sha256(json.dumps({g: hashlib.sha256(r).hexdigest() for g, r in sorted(raw_by_game.items())},
                                     sort_keys=True).encode()).hexdigest()


def approved_packs(base: dict | None, ref: str | None) -> dict[str, bytes]:
    """The approved questions, game by game, as bytes: the committed packs (at `ref` or in the working tree) whose
    sha256 is the one the approved baseline records; with no baseline, the packs committed at `ref`."""
    out: dict[str, bytes] = {}
    games = (sorted(base["outputs"]["games"]) if base else
             [p.split("/")[-1][:-5] for p in subprocess.run(
                 ["git", "ls-tree", "--name-only", f"{ref}:{(PACKS_OUT / 'games').resolve().relative_to(BASELINE_DIR.parent.parent.resolve()).as_posix()}"],
                 cwd=BASELINE_DIR.parent.parent, capture_output=True, text=True, check=False).stdout.split() if p.endswith(".json")]
             if ref else [])
    for g in games:
        f = PACKS_OUT / "games" / f"{g}.json"
        for raw in ((_git_show(ref, f) if ref else None), (f.read_bytes() if f.exists() else None)):
            if raw is not None and (base is None or hashlib.sha256(raw).hexdigest() == base["outputs"]["games"][g]["sha256"]):
                out[g] = raw
                break
    return out


def content_parity(packs_dir: Path, approved: dict[str, bytes], exc: dict, *, expected: list[str] | None = None) -> dict:
    """Fact by fact, every approved question that is still there, and the questions that are gone (when no baseline
    lists their ids). A lost core fact without an exception (`facts`: game -> fact key -> reason) is a regression; a
    lost text fact is `new_information`; an approved pack whose content cannot be found is a regression."""
    games, worst, unapproved = {}, "identical", {}
    for g in sorted(set(expected or []) - set(approved)):
        games[g] = {"status": "regression", "why": "approved content not found"}
        worst = "regression"
    for g, raw in sorted(approved.items()):
        f = packs_dir / "games" / f"{g}.json"
        if not f.exists():
            games[g] = {"status": "regression", "why": "pack missing"}
            worst = "regression"
            continue
        new_raw = f.read_bytes()
        if new_raw == raw:
            games[g] = {"status": "identical"}
            continue
        old_items = {it["id"]: it for it in json.loads(raw)}
        new_items = {it["id"]: it for it in json.loads(new_raw)}
        removed = sorted(set(old_items) - set(new_items))
        removed_unapproved = [i for i in removed if not _excepted(exc, "items", i, g)]
        lost_core, lost_text, gained, changed_items = [], 0, 0, 0
        for i in sorted(set(old_items) & set(new_items)):
            if old_items[i] == new_items[i]:
                continue
            a, b = item_facts(g, old_items[i]), item_facts(g, new_items[i])
            folded = {_fold(k) for k in b}
            lost = {k: c and _fold(k) not in folded for k, c in a.items() if k not in b}   # spelling: text, not loss
            gone = {k for k in lost if "=" not in k}            # whole elements (members[..], players[..])
            lost = {k: c for k, c in lost.items() if not _covered(k, gone)}
            gained += sum(1 for k in b if k not in a)
            if lost or any(k not in a for k in b):
                changed_items += 1
            for k, c in sorted(lost.items()):
                if c or "=" not in k:
                    lost_core.append(f"{i} {k}")
                else:
                    lost_text += 1
        unexcepted = [k for k in lost_core if not _excepted(exc, "facts", k, g)]
        status = ("regression" if unexcepted or removed_unapproved else
                  "approved_removal" if lost_core or removed else
                  "new_information" if lost_text else
                  "additive" if gained or set(new_items) - set(old_items) else "normalization")
        if unexcepted:
            unapproved[g] = unexcepted
        games[g] = {"status": status, "changed_items": changed_items, "lost_facts": len(lost_core),
                    "lost_facts_unapproved": len(unexcepted), "lost_text": lost_text, "gained_facts": gained,
                    "removed": len(removed), "removed_unapproved": removed_unapproved,
                    "lost_sample": lost_core[:10], "lost_unapproved_sample": unexcepted[:10]}
        if ORDER.index(status) > ORDER.index(worst):
            worst = status
    return {"status": worst, "games": games, "facts_unapproved": unapproved,
            "approved_packs_sha256": packs_fingerprint(approved) if approved else None}


def approved_entities(base: dict | None, ref: str | None) -> bytes | None:
    """The approved entities.json (at `ref` or in the working tree, matching the baseline's sha256 when there is one)."""
    f = PACKS_OUT / "entities.json"
    for raw in ((_git_show(ref, f) if ref else None), (f.read_bytes() if f.exists() else None)):
        if raw is not None and (base is None or hashlib.sha256(raw).hexdigest() == base["outputs"]["entities"]["sha256"]):
            return raw
    return None


def entity_content(packs_dir: Path, approved: bytes | None, exc: dict) -> dict:
    """The names a spelled answer is accepted by: the name and every alias of an approved entity must still be a name
    or alias of it (accents and case aside); a lost one is a lost alternative answer, a regression unless excepted
    (`facts.entities`, keys `<id> aliases[]=<alias>`, `<id> name=<name>`, `<id> kind=<kind>`). A new spelling of the
    name that keeps it (accents, case) is reported, not blocked."""
    f = packs_dir / "entities.json"
    if approved is None or not f.exists():
        return {"status": "identical" if approved is None else "regression", "lost": [], "lost_unapproved": [], "renamed": 0}
    new_raw = f.read_bytes()
    if new_raw == approved:
        return {"status": "identical", "lost": [], "lost_unapproved": [], "renamed": 0}
    old = {e["id"]: e for e in json.loads(approved)}
    new = {e["id"]: e for e in json.loads(new_raw)}
    lost, renamed = [], 0
    for i in sorted(set(old) & set(new)):
        a, b = old[i], new[i]
        if a == b:
            continue
        names = {_fold(n) for n in [b.get("name", ""), *b.get("aliases", [])]}
        lost += [f"{i} aliases[]={x}" for x in a.get("aliases", []) if _fold(x) not in names]
        # M02 review: the approved name is an accepted answer too; a new spelling (accents, case) keeps it, another
        # name that leaves it out loses it, and so does a person that becomes a club (or the reverse)
        if a.get("name") and _fold(a["name"]) not in names:
            lost.append(f"{i} name={a['name']}")
        if a.get("kind") != b.get("kind"):
            lost.append(f"{i} kind={a.get('kind')}")
        renamed += a.get("name") != b.get("name")
    unapproved = [k for k in lost if not _excepted(exc, "facts", k, "entities")]
    status = "regression" if unapproved else "approved_removal" if lost else "new_information" if renamed else "normalization"
    return {"status": status, "lost": lost[:10], "lost_unapproved": unapproved, "renamed": renamed}


# ---- outputs ------------------------------------------------------------------------------------------------------
def _items_by_id(packs_dir: Path) -> dict[str, dict[str, str]]:
    out = {}
    for f in sorted((packs_dir / "games").glob("*.json")):
        out[f.stem] = {it["id"]: json.dumps(it, sort_keys=True, ensure_ascii=False) for it in json.loads(f.read_text("utf-8"))}
    return out


def output_parity(packs_dir: Path, *, reference_dir: Path | None = None, ref: str | None = None,
                  approved: tuple[dict, dict, str] | None = None, exceptions_path: Path = EXCEPTIONS) -> dict:
    the_ref = ref if ref is not None else approved_ref()
    approved = approved or load_baseline(the_ref)
    if approved is None:
        raise FileNotFoundError("no approved baseline: create it with `python -m trivela_data.platform baseline`")
    base, base_ids, base_sha = approved
    old_content = approved_packs(base, the_ref)
    exc = load_exceptions(base_sha, exceptions_path, packs_fingerprint(old_content) if old_content else None)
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
    content = content_parity(packs_dir, old_content, exc, expected=list(base["outputs"]["games"]))
    content["entities"] = entity_content(packs_dir, approved_entities(base, the_ref), exc)
    if content["entities"]["status"] == "regression":
        content["status"] = "regression"
        content["facts_unapproved"]["entities"] = content["entities"]["lost_unapproved"]
    bump(content["status"])
    return {
        "status": worst,
        "content": content,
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


def content_report(packs_dir: Path, ref: str, exceptions_path: Path = EXCEPTIONS) -> dict:
    """Content parity against the packs committed at `ref` when `ref` has no approved baseline yet (the first pull
    request of the platform): items and facts, with the exceptions bound to those packs."""
    old = approved_packs(None, ref)
    exc = load_exceptions(None, exceptions_path, packs_fingerprint(old) if old else None)
    rep = content_parity(packs_dir, old, exc)
    rep["entities"] = entity_content(packs_dir, approved_entities(None, ref), exc)
    if rep["entities"]["status"] == "regression":
        rep["status"] = "regression"
        rep["facts_unapproved"]["entities"] = rep["entities"]["lost_unapproved"]
    rep["approved_ref"] = ref
    rep["removed_unapproved"] = {g: x["removed_unapproved"] for g, x in rep["games"].items() if x.get("removed_unapproved")}
    if not old:
        rep["status"] = "regression"
        rep["why"] = f"no packs committed at {ref}"
    return rep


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
    facts = {g: {k: f"{PLACEHOLDER}: perché questo fatto di una domanda approvata sparisce nella candidate {candidate}?"
                 for k in keys} for g, keys in report.get("content", {}).get("facts_unapproved", {}).items() if keys}
    if not (items or ents or doms or facts):
        return None
    return {"base_baseline_sha256": report["approved_baseline_sha256"],
            "base_packs_sha256": report.get("content", {}).get("approved_packs_sha256"), "candidate": candidate,
            "note": ("Ogni voce va motivata a mano al posto di «DA COMPILARE» (almeno cinque parole che spiegano "
                     "la perdita): finché resta il segnaposto la verifica della PR fallisce. Valgono solo per la "
                     "baseline indicata."), "items": items, "entities": ents, "domains": doms, "facts": facts}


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
    lines += content_markdown(report.get("content"))
    if report.get("removed_unapproved") or report.get("content", {}).get("facts_unapproved"):
        lines += ["", "## Rimozioni che richiedono approvazione esplicita", "",
                  "Sono elencate in `exceptions-proposed.json`: la candidate non può essere approvata senza di esse."]
    return "\n".join(lines) + "\n"


def content_markdown(content: dict | None) -> list[str]:
    if not content:
        return []
    lines = ["", f"## Contenuto delle domande approvate, fatto per fatto: {content['status']}", "",
             "| gioco | esito | domande cambiate | fatti persi (non approvati) | testi cambiati | fatti nuovi |",
             "|---|---|---|---|---|---|"]
    for g, x in content["games"].items():
        if x["status"] == "identical":
            continue
        lines.append(f"| {g} | {x['status']} | {x.get('changed_items', '')} | {x.get('lost_facts', x.get('why', ''))} "
                     f"({x.get('lost_facts_unapproved', '')}) | {x.get('lost_text', '')} | {x.get('gained_facts', '')} |")
    ent = content.get("entities")
    if ent and ent["status"] != "identical":
        lines.append(f"| entità (nomi e alias) | {ent['status']} | {ent['renamed']} nomi cambiati | "
                     f"{len(ent['lost'])} alias persi ({len(ent['lost_unapproved'])}) | | |")
    for g, keys in content.get("facts_unapproved", {}).items():
        lines += ["", f"Fatti persi senza eccezione in {g} (campione):", ""] + [f"- `{k}`" for k in keys[:20]]
    return lines
