#!/usr/bin/env python3
"""Run pip-audit, ignoring only the dated, reasoned entries in ``pip-audit-ignore.toml``.

``make audit`` (and so ``make check`` and the DoD criterion ``audit_clean``), the
``Unit/Lint/Type`` CI job and the daily ``Dependency audit`` workflow
(``.github/workflows/dependency-audit.yml``) run this instead of calling ``pip-audit``
directly, so the list of ignored advisories lives in one file and every ignore carries
a reason and an end date. An entry past its ``until`` date, or one missing a key, fails the audit
before pip-audit runs: an ignore cannot outlive the decision behind it unnoticed.

Run it with the interpreter of the environment to audit; extra arguments go to
pip-audit unchanged. Exit codes: pip-audit's own, or 1 when the ignore file is
invalid or has an expired entry.
"""

from __future__ import annotations

import datetime
import subprocess  # nosec B404 - runs pip-audit from this interpreter, fixed argv
import sys
import tomllib
from pathlib import Path

IGNORE_FILE = Path(__file__).with_name("pip-audit-ignore.toml")
REQUIRED_KEYS = ("id", "until", "reason")


def load_ignores(path: Path, today: datetime.date) -> list[str]:
    """Return the advisory IDs to ignore, or raise ValueError naming the bad entry."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entries = data.get("ignore", [])
    if not isinstance(entries, list):
        raise ValueError(f"{path.name}: 'ignore' must be an array of tables")
    ids: list[str] = []
    for number, entry in enumerate(entries, start=1):
        label = f"{path.name} entry {number}"
        if not isinstance(entry, dict):
            raise ValueError(
                f"{label}: must be a table ([[ignore]] with id, until, reason)"
            )
        missing = [key for key in REQUIRED_KEYS if not entry.get(key)]
        if missing:
            raise ValueError(f"{label}: missing {', '.join(missing)}")
        until = entry["until"]
        # A TOML date parses to datetime.date; a datetime or a string is a typo.
        if type(until) is not datetime.date:
            raise ValueError(
                f"{label} ({entry['id']}): 'until' must be a date like 2027-01-31"
            )
        if until < today:
            raise ValueError(
                f"{label} ({entry['id']}): ignore expired on {until.isoformat()}. "
                "Upgrade past the advisory, or decide again and set a new date and reason."
            )
        ids.append(str(entry["id"]))
    return ids


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    today = datetime.date.today()
    try:
        ids = load_ignores(IGNORE_FILE, today)
    except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
        print(f"pip-audit ignore list: {error}", file=sys.stderr)
        return 1
    for vuln_id in ids:
        print(
            f"pip-audit: ignoring {vuln_id} (see {IGNORE_FILE.name})", file=sys.stderr
        )
    command = [sys.executable, "-m", "pip_audit"]
    command += [f"--ignore-vuln={vuln_id}" for vuln_id in ids]
    return subprocess.call(command + args)  # nosec B603 - no shell, fixed argv


if __name__ == "__main__":
    sys.exit(main())
