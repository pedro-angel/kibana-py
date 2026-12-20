"""The `ci` job of .github/workflows/ci.yml gates every other job in that workflow.

The `main` ruleset requires `ci` by name, so a job left out of its `needs` would run
without blocking a merge. These tests fail when a job is added without being gated.
"""

from pathlib import Path

import yaml

CI_WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"


def _jobs() -> dict:
    return yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def test_ci_needs_every_other_job():
    jobs = _jobs()
    needs = jobs["ci"]["needs"]
    needs = [needs] if isinstance(needs, str) else needs
    assert sorted(needs) == sorted(name for name in jobs if name != "ci")


def test_ci_runs_even_when_a_needed_job_fails_or_is_skipped():
    # Without always(), a failed dependency skips `ci`, and GitHub counts a skipped
    # required check as passing.
    assert _jobs()["ci"]["if"] == "always()"


def test_ci_check_name_is_ci():
    assert _jobs()["ci"].get("name", "ci") == "ci"
