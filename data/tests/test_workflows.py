"""The required checks of main (ruleset «web», «data», «verify», GitHub Actions) and the workflows that produce them.

A required check is satisfied by a check run with that name on the head commit, and a job skipped by its `if:` reports
success. So each required job lives in exactly one workflow, without a job-level condition; that workflow runs on every
pull request (no path or branch filter) and can be dispatched, because the pull requests the data platform opens with
the GITHUB_TOKEN start no workflow by themselves (the candidate job dispatches them)."""

from __future__ import annotations

import re
from pathlib import Path

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows"
REQUIRED = {"web": "ci.yml", "data": "ci.yml", "verify": "data-verify.yml"}


def jobs(text: str) -> dict[str, str]:
    """{job id: its block} from the top-level `jobs:` mapping (two-space indented keys)."""
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"(?m)^  ([A-Za-z0-9_-]+):\s*$", body)
    return {parts[k]: parts[k + 1] for k in range(1, len(parts), 2)}


def triggers(text: str) -> str:
    return re.search(r"(?ms)^on:\n(.*?)^\S", text).group(1)


def test_each_required_check_is_one_unconditional_job_of_one_workflow():
    seen: dict[str, list[str]] = {}
    for f in sorted(WF.glob("*.yml")):
        for job, block in jobs(f.read_text(encoding="utf-8")).items():
            names = [job] + re.findall(r"(?m)^    name:\s*(.+?)\s*$", block)
            for n in names:
                seen.setdefault(n, []).append(f.name)
            if job in REQUIRED:
                assert not re.search(r"(?m)^    if:", block), f"{f.name}: {job} must never be skipped"
                assert not re.search(r"(?m)^    name:", block), f"{f.name}: {job} must keep its id as check name"
    assert {n: seen.get(n) for n in REQUIRED} == {n: [f] for n, f in REQUIRED.items()}


def test_the_workflows_of_the_required_checks_run_on_every_pull_request_and_on_dispatch():
    for f in set(REQUIRED.values()):
        on = triggers((WF / f).read_text(encoding="utf-8"))
        assert re.search(r"(?m)^  pull_request:\s*$", on) and re.search(r"(?m)^  workflow_dispatch:", on), f
        pr = re.search(r"(?ms)^  pull_request:\s*\n(.*?)(?=^  \S|\Z)", on).group(1)
        assert "paths" not in pr and "branches" not in pr, f"{f}: a filter would leave pull requests without the check"


def test_the_data_platform_never_reports_a_required_check_and_dispatches_both_workflows_on_its_pull_request():
    text = (WF / "data-platform.yml").read_text(encoding="utf-8")
    assert not set(jobs(text)) & set(REQUIRED)
    assert not re.search(r"(?m)^  pull_request:", triggers(text))
    assert "gh workflow run ci.yml --ref dati/aggiornamento" in text
    assert "gh workflow run data-verify.yml --ref dati/aggiornamento" in text
    assert re.search(r"(?m)^  actions: write", text) and "pr-checks" in text


def test_ci_is_read_only():
    text = (WF / "ci.yml").read_text(encoding="utf-8")
    assert re.search(r"(?m)^permissions:\n  contents: read\s*$", text)
