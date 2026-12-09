"""The required checks of the default branch on the candidate's pull request (PR 38, ruleset of `main`).

A pull request opened or updated with the repository's GITHUB_TOKEN starts no `pull_request` workflow (GitHub's rule
against recursive runs), so the candidate job dispatches CI and verify on its branch (`workflow_dispatch` is the one
event a GITHUB_TOKEN may start). Their check runs are attached to the branch's head commit, which is what the
ruleset's required status checks look at. This module makes that observable instead of assumed: it reads the required
checks of the default branch (rules API, or the defaults below), waits until every one of them has a check run from
the required app on the pull request's head commit, waits for them to finish and reports their conclusions and the
pull request's merge state. A required check that never starts is an error of the automation (the job fails, so the
owner is told); a check that runs and fails is the pull request's verdict, reported as such.

    python -m trivela_data.platform pr-checks --sha <head sha> --pr <number> [--allow-failed]
"""

from __future__ import annotations

import os
import sys
import time
import urllib.error

from .ghrelease import GitHubAPI

DEFAULT_REQUIRED = ("web", "data", "verify")
GITHUB_ACTIONS_APP = 15368
OK = {"success", "neutral", "skipped"}


def required_checks(api: GitHubAPI, branch: str = "main") -> list[tuple[str, int | None]]:
    """(context, integration id) of the required status checks of `branch` (rulesets and classic protection)."""
    out: list[tuple[str, int | None]] = []
    try:
        for rule in api._json("GET", f"rules/branches/{branch}") or []:
            if rule.get("type") == "required_status_checks":
                out += [(c["context"], c.get("integration_id")) for c in rule["parameters"]["required_status_checks"]]
    except urllib.error.HTTPError:
        pass
    return sorted(set(out)) or [(n, GITHUB_ACTIONS_APP) for n in DEFAULT_REQUIRED]


def latest_runs(api: GitHubAPI, sha: str) -> dict[tuple[str, int], dict]:
    """The latest check run of every (name, app) on a commit."""
    runs = api._json("GET", f"commits/{sha}/check-runs?per_page=100&filter=latest") or {}
    out: dict[tuple[str, int], dict] = {}
    for r in runs.get("check_runs", []):
        key = (r["name"], (r.get("app") or {}).get("id"))
        if key not in out or r["id"] > out[key]["id"]:
            out[key] = r
    return out


def match(required: list[tuple[str, int | None]], runs: dict[tuple[str, int], dict]) -> dict[str, dict | None]:
    found: dict[str, dict | None] = {}
    for name, app in required:
        cands = [r for (n, a), r in runs.items() if n == name and (app is None or a == app)]
        found[name] = max(cands, key=lambda r: r["id"]) if cands else None
    return found


def wait(api: GitHubAPI, sha: str, *, branch: str = "main", appear_s: int = 1800, finish_s: int = 9000,
         poll_s: int = 30, sleep=time.sleep, clock=time.monotonic) -> dict:
    """{"required", "missing", "pending", "conclusions"} once every required check has finished, or at a timeout."""
    required = required_checks(api, branch)
    start = clock()
    while True:
        found = match(required, latest_runs(api, sha))
        missing = sorted(n for n, r in found.items() if r is None)
        pending = sorted(n for n, r in found.items() if r is not None and r["status"] != "completed")
        elapsed = clock() - start
        if not missing and not pending:
            break
        if (missing and elapsed >= appear_s) or elapsed >= finish_s:
            break
        sleep(poll_s)
    return {"required": [n for n, _ in required], "missing": missing, "pending": pending,
            "conclusions": {n: r["conclusion"] for n, r in found.items() if r is not None and r["status"] == "completed"},
            "urls": {n: r.get("html_url") for n, r in found.items() if r is not None}}


def verdict(res: dict, *, allow_failed: bool) -> tuple[int, str]:
    lines = [f"Controlli obbligatori di main sulla pull request: {', '.join(res['required'])}"]
    for n in res["required"]:
        state = ("NON PARTITO" if n in res["missing"] else "ancora in corso" if n in res["pending"]
                 else res["conclusions"].get(n, "?"))
        lines.append(f"- {n}: {state}" + (f" ({res['urls'][n]})" if res["urls"].get(n) else ""))
    failed = sorted(n for n, c in res["conclusions"].items() if c not in OK)
    if res["missing"]:
        return 1, "\n".join([*lines, ("Un controllo obbligatorio non è partito: la PR non si potrebbe unire. "
                                      "Controlla che ci.yml e data-verify.yml accettino workflow_dispatch.")])
    if res["pending"]:
        return 1, "\n".join(lines + ["Tempo scaduto prima che i controlli finissero."])
    if failed and not allow_failed:
        return 1, "\n".join(lines + [f"Controlli falliti: {', '.join(failed)} (vedi i link)."])
    return 0, "\n".join(lines)


def main(sha: str, pr: int | None, *, allow_failed: bool) -> int:
    api = GitHubAPI()
    res = wait(api, sha)
    code, text = verdict(res, allow_failed=allow_failed)
    if pr:
        try:
            info = api._json("GET", f"pulls/{pr}")
            text += f"\nStato di unione della PR #{pr}: {info.get('mergeable_state')}"
        except urllib.error.HTTPError:
            pass
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("\n## Controlli della pull request\n\n" + text + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None, allow_failed="--allow-failed" in sys.argv))
