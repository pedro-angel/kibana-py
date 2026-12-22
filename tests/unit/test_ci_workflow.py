"""The `ci` job of .github/workflows/ci.yml gates every other job in that workflow.

The `main` ruleset requires `ci` by name, so a job left out of its `needs` would run
without blocking a merge. These tests fail when a job is added without being gated.
"""

import json
import os
import shutil
import subprocess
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


# `review-gate` is a review rule (AGENTS.md, "Before you merge", step 4). These tests pin
# what it accepts as proof of the independent review, and that it holds no secret.

_HEAD = "0123456789abcdef0123456789abcdef01234567"
_MARKER = f"<!-- independent-review: CLEAR {_HEAD} -->"
_APP = {"id": 1236702, "slug": "claude"}


def _steps(job: str) -> list[dict]:
    return _jobs()[job]["steps"]


def test_ci_accepts_a_skip_only_from_the_review_gate_on_push():
    script = _steps("ci")[0]["run"]
    assert '.value.result == "success"' in script
    assert '$event == "push" and .value.result == "skipped"' in script
    assert '.key == "review-gate"' in script
    assert "draft" not in script


def test_review_gate_runs_on_every_pull_request_event_that_changes_the_head():
    on = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))[
        True
    ]  # YAML 1.1: on -> True
    assert set(on["pull_request"]["types"]) >= {
        "opened",
        "synchronize",
        "reopened",
        "ready_for_review",
    }
    assert "pull_request_target" not in on
    assert _jobs()["review-gate"]["if"] == "github.event_name == 'pull_request'"


def test_review_gate_holds_no_secret_and_checks_out_no_code():
    job = _jobs()["review-gate"]
    assert job["permissions"] == {"pull-requests": "read"}
    text = yaml.safe_dump(job)
    assert "secrets." not in text
    assert "actions/checkout" not in text
    assert [s["name"] for s in job["steps"]] == ["Find the CLEAR marker for this head"]
    step = job["steps"][0]
    assert step["env"]["HEAD"] == "${{ github.event.pull_request.head.sha }}"
    assert step["env"]["REVIEWER"] == "pedro-angel"
    assert step["env"]["REVIEW_APP_ID"] == "1236702"


def test_no_claude_credential_or_model_in_ci():
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in text
    assert "claude-code-action" not in text
    workflow = yaml.safe_load(text)
    assert set(workflow) == {"name", True, "permissions", "concurrency", "jobs"}
    assert workflow["permissions"] == {}


def _comment(body: str, login: str = "pedro-angel", app=_APP, cid: int = 1) -> dict:
    return {
        "id": cid,
        "user": {"login": login},
        "performed_via_github_app": app,
        "body": body,
    }


def _gate(tmp_path, pages: list[list[dict]]) -> subprocess.CompletedProcess:
    """Run the step's script in bash, with `gh api` answering from `pages`."""
    assert shutil.which("jq"), "these tests need jq, which the job's runner has"
    bindir = tmp_path / "bin"
    bindir.mkdir(parents=True)
    for n, page in enumerate(pages, start=1):
        (tmp_path / f"page{n}.json").write_text(json.dumps(page), encoding="utf-8")
    gh = bindir / "gh"
    gh.write_text(
        "#!/bin/bash\n"
        'page=$(sed -E "s/.*[?&]page=([0-9]+).*/\\1/" <<<"$2")\n'
        'f="$PAGES/page$page.json"\n'
        '[ -f "$f" ] && cat "$f" || echo "[]"\n',
        encoding="utf-8",
    )
    gh.chmod(0o755)
    script = tmp_path / "gate.sh"
    script.write_text(_steps("review-gate")[0]["run"], encoding="utf-8")
    env = {
        "PATH": f"{bindir}:{os.environ['PATH']}",
        "PAGES": str(tmp_path),
        "GITHUB_REPOSITORY": "o/r",
        "NUMBER": "7",
        "HEAD": _HEAD,
        "REVIEWER": "pedro-angel",
        "REVIEW_APP_ID": "1236702",
    }
    return subprocess.run(
        ["bash", "-e", str(script)], env=env, capture_output=True, text=True
    )


def _refused(done: subprocess.CompletedProcess) -> bool:
    # The job's own error, not a crash: a missing tool or a script error exits otherwise.
    return done.returncode == 1 and "No independent review is CLEAR" in done.stdout


def test_review_gate_passes_on_the_marker_for_this_head(tmp_path):
    done = _gate(tmp_path, [[_comment(f"Checked: ...\n\n{_MARKER}\n")]])
    assert done.returncode == 0, done.stdout + done.stderr


def test_review_gate_finds_the_marker_past_the_first_page(tmp_path):
    first = [_comment("other", cid=n) for n in range(100)]
    assert _gate(tmp_path, [first, [_comment(_MARKER, cid=200)]]).returncode == 0


def test_review_gate_fails_on_another_author(tmp_path):
    assert _refused(_gate(tmp_path, [[_comment(_MARKER, login="someone")]]))


def test_review_gate_fails_on_another_app_or_none(tmp_path):
    other_app = _gate(tmp_path / "a", [[_comment(_MARKER, app={"id": 15368})]])
    no_app = _gate(tmp_path / "b", [[_comment(_MARKER, app=None)]])
    assert _refused(other_app)
    assert _refused(no_app)


def test_review_gate_fails_on_another_head(tmp_path):
    other = _MARKER.replace(_HEAD, "f" * 40)
    assert _refused(_gate(tmp_path, [[_comment(other)]]))


def test_review_gate_fails_without_a_marker(tmp_path):
    assert _refused(_gate(tmp_path, [[]]))
    assert _refused(_gate(tmp_path / "x", [[_comment("Verdict: CLEAR")]]))


def test_review_gate_fails_when_the_marker_does_not_end_the_comment(tmp_path):
    quoted = _comment(f"{_MARKER}\nmore text after it")
    blocking = _comment(_MARKER.replace("CLEAR", "BLOCKING"))
    assert _refused(_gate(tmp_path / "a", [[quoted]]))
    assert _refused(_gate(tmp_path / "b", [[blocking]]))
