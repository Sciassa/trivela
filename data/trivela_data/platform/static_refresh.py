"""Automatic refresh of the versioned inputs in data/static (hardening of PR 38: no manual updates).

Every refresher wraps the module that already knew how to rebuild its file (the same queries, the same checks), and
adds what the manual command lacked:

- it runs in its own process against the game-ready layer (`TRIVELA_TM_DB` = gold), so it sees the same data as the
  generators;
- the previous file is kept aside and restored if the refresh fails, times out, or produces a file that does not pass
  validation (unreadable, empty, or with fewer than MIN_KEEP of the previous entries: a partial answer of a public
  endpoint is never taken for the truth);
- the differences (entries added, removed, changed) go to the candidate's report and pull request: nothing disappears
  silently, and the question-level parity still blocks any question that would be lost.

Sources: Wikidata SPARQL (CC0, public endpoint, no account), openfootball/worldcup (CC0, public git), the pinned CSV of
Fjelstul (CC BY-SA 4.0) and bokamosho98 (user's decision, SPEC §0.10) on raw.githubusercontent.com. None needs a key.

Not automated here: the crests and photos (assets.py), see docs/data-sources/source-registry.md.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ..paths import ROOT

STATIC = ROOT / "static"
MIN_KEEP = 0.9          # a refreshed file must keep at least 90% of the previous entries, or it is refused


@dataclass(frozen=True)
class Refresher:
    id: str
    file: str
    cadence: str            # weekly | monthly
    source: str             # registry id of the source the file belongs to
    timeout_min: int


REFRESHERS = (
    Refresher("awards", "awards.json", "monthly", "wikidata_static", 20),
    Refresher("managers", "managers.json", "monthly", "wikidata_static", 40),
    Refresher("careers", "wd_careers.json", "monthly", "wikidata_static", 90),
    Refresher("wc2026", "openfootball_wc2026.json", "monthly", "openfootball_worldcup", 15),
    Refresher("intl", "intl_lineups.json", "monthly", "fjelstul_worldcup", 30),
)


def is_due(r: Refresher, today: dt.date) -> bool:
    """Weekly refreshers run on Mondays, monthly ones on the first Monday of the month (one scheduled run)."""
    if today.weekday() != 0:
        return False
    return r.cadence == "weekly" or today.day <= 7


def _entries(rid: str, data) -> dict[str, str]:
    """The comparable entries of a static file: key -> canonical JSON of the value."""
    def dump(v):
        return json.dumps(v, sort_keys=True, ensure_ascii=False)
    if rid == "awards":
        return {f"{k}:{r.get('qid')}:{r.get('year')}": dump(r) for k in ("pallone", "scarpa") for r in data.get(k, [])}
    if rid == "managers":            # Wikidata people (QID -> date of birth, labels): never Transfermarkt names
        return {k: dump(v) for k, v in data.get("people", {}).items()}
    if rid == "careers":
        return {f"{s[0]}:{s[1]}:{s[2]}": dump(s) for s in data["spells"]}
    if rid == "wc2026":
        return {f"{k}:{i}": dump(g) for k in ("games", "finals") for i, g in enumerate(data.get(k, []))}
    if rid == "intl":
        return {f"{m['comp']}:{m['date']}:{m['home']}:{m['away']}": dump(m) for m in data.get("matches", [])}
    raise KeyError(rid)


def _run_child(rid: str) -> None:
    """Executed in a child process: rebuild one file in place with the module's own refresh function."""
    from .. import awards, careers, intl, intl_store, managers, openfootball
    from ..tm_core import TM, TM_DB
    out = STATIC / {r.id: r.file for r in REFRESHERS}[rid]
    if rid == "awards":
        data, kw = awards.refresh(), {"ensure_ascii": False, "indent": 1}
    elif rid == "managers":
        data, kw = managers.to_file(managers.refresh(str(TM_DB))), {"ensure_ascii": False, "indent": 0}
    elif rid == "careers":
        careers.RAW.parent.mkdir(parents=True, exist_ok=True)      # resumable batch cache (empty on a fresh runner)
        data, kw = careers.refresh(str(TM_DB)), {"ensure_ascii": False, "separators": (",", ":")}
    elif rid == "wc2026":
        data, kw = openfootball.refresh(), {"ensure_ascii": False, "indent": 1}
    elif rid == "intl":
        # the two repositories are read at a pinned commit; a new commit upstream is adopted automatically
        for attr, repo in (("WC_COMMIT", "https://github.com/jfjelstul/worldcup"),
                           ("EURO_COMMIT", "https://github.com/bokamosho98/EURO-1960-2024")):
            head = subprocess.run(["git", "ls-remote", repo, "HEAD"], capture_output=True, text=True, check=True,
                                  timeout=120).stdout.split()[0]
            setattr(intl, attr, head)
        intl.WC_URL = f"https://raw.githubusercontent.com/jfjelstul/worldcup/{intl.WC_COMMIT}/data-csv/"
        intl.EURO_URL = f"https://raw.githubusercontent.com/bokamosho98/EURO-1960-2024/{intl.EURO_COMMIT}/"
        shutil.rmtree(intl.CACHE, ignore_errors=True)
        # always built cold (the Transfermarkt layer sees no line-ups yet): deterministic; written split by licence,
        # the World Cups to data/static (public), the Euros to data/cache/intl (private, intl_store.py)
        os.environ[intl_store.PUBLIC_ONLY_ENV] = "1"
        intl.write(intl.build(TM()), tm_db_sha256=intl.tm_db_sha256())
        return
    else:
        raise KeyError(rid)
    # same serialisation as the module's own __main__, so an unchanged source leaves the file byte-identical
    out.write_text(json.dumps(data, **kw), encoding="utf-8")


def refresh(rid: str, *, tm_db: Path, staging: Path) -> dict:
    """Refresh one file; on any failure the previous file is restored. Returns a report."""
    r = {x.id: x for x in REFRESHERS}[rid]
    path = STATIC / r.file
    staging.mkdir(parents=True, exist_ok=True)
    backup = staging / f"{r.file}.previous"
    shutil.copyfile(path, backup)
    before = path.read_bytes()
    report = {"id": rid, "file": f"data/static/{r.file}", "source": r.source}
    env = {**os.environ, "TRIVELA_TM_DB": str(tm_db), "PYTHONHASHSEED": "0"}
    try:
        subprocess.run([sys.executable, "-m", "trivela_data.platform.static_refresh", "--child", rid], check=True,
                       env=env, cwd=ROOT, timeout=r.timeout_min * 60, capture_output=True, text=True)
        new = json.loads(path.read_text(encoding="utf-8"))
        old_e, new_e = _entries(rid, json.loads(before)), _entries(rid, new)
        if not new_e:
            raise ValueError("refreshed file is empty")
        if len(new_e) < MIN_KEEP * len(old_e):
            raise ValueError(f"refreshed file keeps {len(new_e)} of {len(old_e)} entries (< {MIN_KEEP:.0%})")
        removed = sorted(set(old_e) - set(new_e))
        changed = sorted(k for k in set(old_e) & set(new_e) if old_e[k] != new_e[k])
        added = set(new_e) - set(old_e)
        if not (removed or changed or added):
            shutil.copyfile(backup, path)       # same facts (only a fetch date or a commit moved): no change, no PR
        report.update(status="changed" if path.read_bytes() != before else "unchanged",
                      added=len(added), removed=len(removed), changed=len(changed),
                      removed_sample=removed[:20], changed_sample=changed[:20])
    except Exception as e:  # noqa: BLE001 - the previous file is the fallback for every failure
        shutil.copyfile(backup, path)
        detail = getattr(e, "stderr", None) or str(e)
        report.update(status="failed", error=f"{type(e).__name__}: {str(detail)[-800:]}")
    return report


def refresh_due(*, tm_db: Path, staging: Path, today: dt.date | None = None, only: list[str] | None = None,
                force: bool = False) -> list[dict]:
    today = today or dt.date.today()
    out = []
    for r in REFRESHERS:
        if only and r.id not in only:
            continue
        if not force and not is_due(r, today):
            out.append({"id": r.id, "file": f"data/static/{r.file}", "status": "not_due", "cadence": r.cadence})
            continue
        out.append(refresh(r.id, tm_db=tm_db, staging=staging))
    return out


def to_markdown(reports: list[dict]) -> str:
    lines = ["# File statici aggiornati automaticamente", "", "| file | esito | aggiunte | tolte | cambiate | note |",
             "|---|---|---|---|---|---|"]
    for r in reports:
        lines.append(f"| {r['file']} | {r['status']} | {r.get('added', '')} | {r.get('removed', '')} | "
                     f"{r.get('changed', '')} | {(r.get('error') or '')[:150].replace('|', '/')} |")
    removed = [r for r in reports if r.get("removed")]
    if removed:
        lines += ["", "Voci tolte dalle fonti (correzioni a monte, da rileggere):", ""]
        lines += [f"- {r['file']}: {', '.join(r['removed_sample'])}" for r in removed]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        _run_child(sys.argv[2])
    else:
        raise SystemExit("used by `python -m trivela_data.platform candidate`")
