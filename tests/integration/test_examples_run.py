"""Every example script runs to completion against the live stack.

The examples are documentation that executes: when Kibana changes under one, the
README still points users at it. ``examples/streams_management.py`` failed on a
fresh stack for a while before anyone noticed, because nothing ran the examples.
This suite runs each one in its own process with ``--cleanup`` (so it deletes what
it created) and asserts a zero exit status and no traceback: some examples catch an
error, print its traceback and still exit 0. An example that cannot run on the
connected stack prints why and exits 0 itself, the way it would for a user.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from .utils import is_kibana_available

pytestmark = pytest.mark.skipif(
    not is_kibana_available(),
    reason="Kibana not available. Set KIBANA_URL or start elastic-start-local stack.",
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

# Shared helpers the examples import; not runnable on their own.
NOT_EXAMPLES = {"utils.py"}

# Below the release gate's 180 s per-test timeout (Makefile, test-integration-ci),
# so a slow example fails here with its output instead of being killed.
TIMEOUT_S = 170


def _text(output: bytes | str | None) -> str:
    # TimeoutExpired carries bytes even when the run asked for text.
    if isinstance(output, bytes):
        return output.decode(errors="replace")
    return output or ""


def _scripts() -> list[Path]:
    return sorted(p for p in EXAMPLES.glob("*.py") if p.name not in NOT_EXAMPLES)


def _run_example(script: Path, env: dict[str, str]) -> None:
    # Telemetry is opt-in in the examples; keep the run independent of an APM server.
    env.setdefault("KIBANA_OTEL_ENABLED", "false")
    try:
        result = subprocess.run(  # noqa: S603 - fixed interpreter and a repository file
            [sys.executable, str(script), "--cleanup"],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        pytest.fail(
            f"{script.name} ran longer than {TIMEOUT_S} s\n"
            f"--- stdout (last 3000 chars) ---\n{_text(exc.stdout)[-3000:]}\n"
            f"--- stderr (last 3000 chars) ---\n{_text(exc.stderr)[-3000:]}"
        )
    failed = result.returncode != 0 or "Traceback (most recent call last)" in (
        result.stdout + result.stderr
    )
    assert not failed, (
        f"{script.name} exited {result.returncode}\n"
        f"--- stdout (last 3000 chars) ---\n{result.stdout[-3000:]}\n"
        f"--- stderr (last 3000 chars) ---\n{result.stderr[-3000:]}"
    )


@pytest.mark.parametrize("script", _scripts(), ids=lambda p: p.stem)
def test_example_runs(script: Path) -> None:
    _run_example(script, dict(os.environ))


@pytest.mark.skipif(
    not (os.getenv("KIBANA_USERNAME") and os.getenv("KIBANA_PASSWORD")),
    reason="Needs KIBANA_USERNAME and KIBANA_PASSWORD.",
)
def test_spaces_example_uses_the_password_when_the_api_key_is_blank() -> None:
    env = {k: v for k, v in os.environ.items() if k != "KIBANA_API_KEY"}
    # Set, not removed: an example fills a missing variable from .env.local.
    env["ES_LOCAL_API_KEY"] = ""
    _run_example(EXAMPLES / "spaces_management.py", env)
