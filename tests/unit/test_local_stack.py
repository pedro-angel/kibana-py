"""`local-stack.sh -o start` warns when .env names another version than the template."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
WARNING = "WARNING: elastic-start-local/.env sets the stack to"


@pytest.fixture
def start(tmp_path):
    """Run a start in a copy of the scripts, with `docker` and `curl` replaced."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / "local-stack.sh", tmp_path)
    shutil.copy(REPO / "scripts" / "proxy-ca.sh", tmp_path / "scripts")

    stack = tmp_path / "elastic-start-local"
    stack.mkdir()
    (stack / ".env.example").write_text(
        "ES_LOCAL_VERSION=9.6.0\nES_LOCAL_URL=http://localhost:9200\n"
    )

    # The API-key check of a start expects curl to print the HTTP status.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for path, body in (
        (stack / "start.sh", "echo containers-start >&2"),
        (bin_dir / "docker", 'echo "$*" >&2'),
        (bin_dir / "curl", "echo 200"),
    ):
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def run(env_version: str | None) -> subprocess.CompletedProcess:
        if env_version is not None:
            template = (stack / ".env.example").read_text()
            (stack / ".env").write_text(template.replace("9.6.0", env_version))
        return subprocess.run(
            ["sh", str(tmp_path / "local-stack.sh"), "-o", "start"],
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
            capture_output=True,
            text=True,
            check=True,
        )

    return run


def test_start_warns_when_env_holds_another_version(start):
    result = start("9.5.9")
    before, _, after = result.stderr.partition("containers-start\n")
    # Once before the containers start, and once after the last of them (the APM server).
    for output in (before, after.partition("apm-server\n")[2]):
        assert output.count(f"{WARNING} 9.5.9; this checkout pins 9.6.0.") == 1
        assert "set ES_LOCAL_VERSION=9.6.0 in elastic-start-local/.env" in output
        assert (
            "Run 'make stack-destroy' first if the stack's version is the newer"
            in output
        )


@pytest.mark.parametrize("env_version", ["9.6.0", '"9.6.0"', "'9.6.0'", None])
def test_start_does_not_warn_on_the_pinned_version(start, env_version):
    result = start(env_version)
    assert "APM server started" in result.stdout
    assert WARNING not in result.stderr


def test_start_names_a_quoted_version_without_its_quotes(start):
    result = start('"9.5.9"')
    assert f"{WARNING} 9.5.9; this checkout pins 9.6.0." in result.stderr


def test_start_goes_on_without_the_template(start, tmp_path):
    stack = tmp_path / "elastic-start-local"
    (stack / ".env.example").rename(stack / ".env")
    result = start(None)
    assert "APM server started" in result.stdout
    assert WARNING not in result.stderr
