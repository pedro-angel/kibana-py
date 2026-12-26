"""The order and the records of the Definition-of-Done gate (scripts/checks/definition-of-done.sh).

The gate runs in a scratch git repository with stubs on the PATH for `make` and `docker`,
and a stub `scripts/independent-review.sh` that logs its calls, so no criterion really
runs. Each stub `make` target passes unless the test names it as failing.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_GATE = _ROOT / "scripts" / "checks" / "definition-of-done.sh"
_FAST = [
    "versions",
    "vocabulary",
    "sast",
    "lint",
    "hooks",
    "audit",
    "docs",
    "test",
    "test-python-matrix",
]
_SLOW = ["test-benchmark", "test-integration"]


def _criteria() -> list[str]:
    rows = (_ROOT / "dod.config").read_text(encoding="utf-8").splitlines()
    return [
        r.split("=")[0].strip() for r in rows if r.strip() and not r.startswith("#")
    ]


@pytest.fixture
def gate(tmp_path):
    """Return run(config=..., fail=..., skip=..., record_fails=..., change=..., clean_at=...).

    It returns (done, make, review). `change` adds an uncommitted file before the run, and
    `clean_at` names the make target that removes it again.
    """
    if not shutil.which("git"):
        pytest.skip("needs git")
    repo = tmp_path / "repo"
    (repo / "scripts" / "checks").mkdir(parents=True)
    shutil.copy(_GATE, repo / "scripts" / "checks" / "definition-of-done.sh")
    shutil.copy(_ROOT / "dod.config", repo / "dod.config")
    (repo / "subset.config").write_text("unit_green = required\n", encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n", encoding="utf-8"
    )
    (repo / ".gitignore").write_text("*.log\n", encoding="utf-8")
    review = repo / "scripts" / "independent-review.sh"
    review.write_text(
        "#!/bin/sh\n"
        'echo "$*" >> "$STUBS/review.log"\n'
        'case " $RECORD_FAILS " in *" $1 "*) exit 1 ;; esac\n',
        encoding="utf-8",
    )
    review.chmod(0o755)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    make = bindir / "make"
    make.write_text(
        "#!/bin/sh\n"
        'echo "$1" >> "$STUBS/make.log"\n'
        '[ "$1" != "$CLEAN_AT" ] || rm new.txt\n'
        'case " $FAIL " in *" $1 "*) echo "1 failed"; exit 1 ;; esac\n'
        'case "$1" in\n'
        "  test)\n"
        '    if [ -n "$SKIP" ]; then\n'
        '      echo "SKIPPED [1] tests/unit/test_x.py:1: capability:$SKIP: missing"\n'
        '      echo "== 3 passed, 1 skipped in 1s =="\n'
        '    else echo "== 3 passed in 1s =="; fi ;;\n'
        '  test-*) echo "== 3 passed in 1s ==" ;;\n'
        "esac\n",
        encoding="utf-8",
    )
    make.chmod(0o755)
    docker = bindir / "docker"
    docker.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    docker.chmod(0o755)

    def git(*args):
        subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull},
        )

    git("init", "-q")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "c")
    head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    def run(
        config="dod.config",
        fail=(),
        skip="",
        record_fails=(),
        change=False,
        clean_at="",
    ):
        if change:
            (repo / "new.txt").write_text("new\n", encoding="utf-8")
        for log in ("make.log", "review.log"):
            (tmp_path / log).unlink(missing_ok=True)
        env = {
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "STUBS": str(tmp_path),
            "FAIL": " ".join(fail),
            "SKIP": skip,
            "RECORD_FAILS": " ".join(record_fails),
            "CLEAN_AT": clean_at,
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
        done = subprocess.run(
            ["sh", "scripts/checks/definition-of-done.sh", config],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
        )

        def lines(name):
            path = tmp_path / name
            return path.read_text().splitlines() if path.exists() else []

        return done, lines("make.log"), lines("review.log")

    run.head = head
    run.repo = repo
    return run


def test_every_criterion_of_dod_config_is_one_the_stubs_cover():
    assert set(_criteria()) == {
        "unit_green",
        "types_clean",
        "hygiene_hooks",
        "audit_clean",
        "sast_clean",
        "docs_strict",
        "vocabulary_conformant",
        "versions_consistent",
        "integration_green",
        "benchmark_green",
        "matrix_green",
        "changelog_entry",
    }


def test_a_go_records_the_quick_go_after_the_fast_checks_and_the_go_at_the_end(gate):
    done, make, review = gate()
    assert done.returncode == 0, done.stdout
    assert done.stdout.rstrip().endswith("VERDICT: GO")
    assert make == _FAST + _SLOW
    assert review == [
        f"drop-go {gate.head}",
        f"record-quick-go {gate.head}",
        f"record-go {gate.head}",
    ]
    quick = done.stdout.index("QUICK GO recorded")
    assert done.stdout.index("GO    matrix_green") < quick
    assert quick < done.stdout.index("benchmark_green")


def test_a_failing_fast_check_stops_before_the_stack_suites(gate):
    done, make, review = gate(fail=["lint"])
    assert done.returncode == 1
    assert "NO-GO types_clean" in done.stdout
    assert "the stack suites did not run" in done.stdout
    # Every fast check still runs, so the report lists all their failures.
    assert make == _FAST
    assert review == [f"drop-go {gate.head}"]


def test_a_blocked_fast_check_records_no_quick_go_and_no_go(gate):
    done, make, review = gate(skip="ipv6")
    assert done.returncode == 3
    assert "BLOCKED unit_green" in done.stdout
    assert "VERDICT: BLOCKED" in done.stdout
    assert make == _FAST + _SLOW
    assert review == [f"drop-go {gate.head}"]


def test_a_subset_of_the_criteria_records_nothing(gate):
    done, make, review = gate(config="subset.config")
    assert done.returncode == 0, done.stdout
    assert done.stdout.rstrip().endswith("VERDICT: GO")
    assert make == ["test"]
    assert review == []


def test_a_refused_quick_go_stops_before_the_stack_suites(gate):
    done, make, review = gate(record_fails=["record-quick-go"])
    assert done.returncode == 1
    assert "no quick GO could be recorded" in done.stdout
    assert make == _FAST
    assert review == [f"drop-go {gate.head}", f"record-quick-go {gate.head}"]


def test_a_refused_go_is_a_no_go(gate):
    done, make, review = gate(record_fails=["record-go"])
    assert done.returncode == 1
    assert "the GO could not be recorded" in done.stdout
    assert "VERDICT: GO" not in done.stdout
    assert make == _FAST + _SLOW
    assert review == [
        f"drop-go {gate.head}",
        f"record-quick-go {gate.head}",
        f"record-go {gate.head}",
    ]


def test_a_failing_stack_suite_is_a_no_go_after_the_quick_go(gate):
    done, make, review = gate(fail=["test-integration"])
    assert done.returncode == 1
    assert "NO-GO integration_green" in done.stdout
    assert review == [f"drop-go {gate.head}", f"record-quick-go {gate.head}"]


def test_a_run_starts_only_once_the_earlier_go_is_removed(gate):
    # Before the first check, so a run that fails or is killed leaves no earlier GO.
    done, make, review = gate(record_fails=["drop-go"])
    assert done.returncode == 2
    assert f"FAIL: cannot remove the record of an earlier run on {gate.head}" in (
        done.stdout
    )
    assert "VERDICT" not in done.stdout
    assert make == []
    assert review == [f"drop-go {gate.head}"]


@pytest.mark.parametrize("clean_at", ["", "lint"])
def test_a_run_that_starts_with_uncommitted_files_changes_no_record(gate, clean_at):
    # Also when the files are gone again before the end.
    done, make, review = gate(change=True, clean_at=clean_at)
    assert done.returncode == 1
    assert "VERDICT: NO-GO" in done.stdout
    assert "uncommitted files when the run" in done.stdout
    assert make == _FAST
    assert review == []


def test_a_run_that_cannot_read_the_state_of_the_tree_does_not_start(gate):
    (gate.repo / ".git" / "index").write_bytes(b"not an index")
    done, make, review = gate()
    assert done.returncode == 2
    assert "FAIL: cannot read the state of the working tree" in done.stdout
    assert make == []
    assert review == []
