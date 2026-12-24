"""The check the review session runs on its comment before posting (scripts/checks/review-comment.py)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "scripts" / "checks" / "review-comment.py"
_HEAD = "0123456789abcdef0123456789abcdef01234567"
_OTHER = "89abcdef0123456789abcdef0123456789abcdef"
_CHECKED = (
    "Checked: the diff against `main`, every changed file in full with its callers and "
    "tests, and every check in `REVIEW.md`, read from `main`."
)
_MARKER = f"<!-- independent-review: CLEAR {_HEAD} -->"
_SECRET = "s3cr3t-in-the-comment"


def _run(tmp_path: Path, comment: str, head: str = _HEAD):
    path = tmp_path / "comment.md"
    path.write_text(comment, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(_SCRIPT), str(path), head],
        capture_output=True,
        text=True,
        check=False,
    )


def _failed(done: subprocess.CompletedProcess) -> bool:
    return done.returncode == 1 and done.stdout.startswith("FAIL:")


def test_passes_on_the_fixed_comment(tmp_path):
    done = _run(tmp_path, f"{_CHECKED}\n\n{_MARKER}\n")
    assert done.returncode == 0, done.stdout + done.stderr


def test_ignores_trailing_whitespace(tmp_path):
    assert _run(tmp_path, f"{_CHECKED}  \n \n{_MARKER}\t\n\n").returncode == 0


def test_fails_on_any_extra_text_and_never_prints_it(tmp_path):
    for comment in (
        f"{_CHECKED}\n\n- 🟣 {_SECRET}\n\n{_MARKER}",
        f"{_CHECKED}\n\n{_MARKER}\n{_SECRET}",
        f"{_SECRET}\n{_CHECKED}\n\n{_MARKER}",
        f"{_CHECKED} {_SECRET}\n\n{_MARKER}",
        f"> {_CHECKED}\n\n{_MARKER}",
    ):
        done = _run(tmp_path, comment)
        assert _failed(done), comment
        assert _SECRET not in done.stdout + done.stderr


def test_fails_on_a_missing_line(tmp_path):
    for comment in (_MARKER, _CHECKED, f"{_CHECKED}\n{_MARKER}", ""):
        assert _failed(_run(tmp_path, comment)), comment


def test_fails_on_another_head(tmp_path):
    assert _failed(_run(tmp_path, f"{_CHECKED}\n\n{_MARKER}", head=_OTHER))


def test_needs_a_full_head_sha(tmp_path):
    assert _run(tmp_path, f"{_CHECKED}\n\n{_MARKER}", head=_HEAD[:7]).returncode == 2


def test_its_checked_line_is_the_one_agents_md_shows():
    agents = (_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    quoted = " ".join(
        line.strip().removeprefix(">").strip()
        for line in agents.splitlines()
        if line.strip().startswith(">")
    )
    assert _CHECKED in " ".join(quoted.split())
    spec = importlib.util.spec_from_file_location("review_comment", _SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.CHECKED_LINE == _CHECKED
