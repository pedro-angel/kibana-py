#!/usr/bin/env python3
"""Check an independent-review comment before the review session posts it.

Usage::

    python3 scripts/checks/review-comment.py COMMENT CHANGED_FILES DIFF

``COMMENT`` is the comment to post, ``CHANGED_FILES`` the list of changed files (one
path per line) and ``DIFF`` the diff of the head against ``main``. The check fails
(exit 1) when:

- the comment names a file that is neither in the changed-file list nor a path the diff
  renames or deletes. A file is a path-like word ending in a known extension, optionally
  followed by ``:line``; a bare name such as ``ci.yml`` matches a changed path that ends
  with ``/ci.yml``. An absolute or ``~/`` path always counts as a file. The fixed
  ``Checked:`` line, links and the CLEAR marker are not checked;
- the comment contains the value of any environment variable whose name contains
  ``TOKEN``, ``KEY``, ``SECRET`` or ``HEADERS`` and whose value is at least 8 characters.
  A value made of comma-separated ``name=value`` pairs is also compared pair by pair.
  The names of such variables with a shorter, non-empty value or pair value are listed
  as skipped. Only the variable's name is
  printed, never its value.

AGENTS.md (merge gate, step 4) runs it; a failure means nothing is posted.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

CHECKED_LINE = (
    "Checked: the diff against `main`, every changed file in full with its callers and\n"
    "tests, and every check in `REVIEW.md`, read from `main`."
)
SECRET_NAME_PARTS = ("TOKEN", "KEY", "SECRET", "HEADERS")
# Shorter values are flags, not credentials: a variable set to "1" would match any comment.
MIN_SECRET_LENGTH = 8
EXTENSIONS = "cfg|css|html|in|ini|js|json|lock|md|py|pyi|rst|sh|toml|ts|txt|yaml|yml"
PATH_RE = re.compile(
    rf"(?<![\w./-])((?:[\w.-]+/)*[\w.-]*\.(?:{EXTENSIONS}))(?::\d+(?:-\d+)?)?(?![\w/-])"
)
# An absolute or home path is checked whatever its extension (``/etc/passwd``).
ABS_RE = re.compile(r"(?<![\w.:/~-])(~?/[\w.-]+(?:/[\w.-]+)+)")
URL_RE = re.compile(r"https?://\S+")
MARKER_RE = re.compile(r"<!-- independent-review: CLEAR [0-9a-f]{40} -->")
DIFF_PATH_RE = re.compile(r"^(?:--- a/|\+\+\+ b/|rename from |rename to )(.+)$", re.M)


def named_files(comment: str) -> set[str]:
    """Return the file paths the comment names, outside the parts that are not checked."""
    text = " ".join(comment.split())
    text = text.replace(" ".join(CHECKED_LINE.split()), " ")
    text = URL_RE.sub(" ", text)
    text = MARKER_RE.sub(" ", text)
    named = {m.group(1) for m in PATH_RE.finditer(text)}
    return named | {m.group(1) for m in ABS_RE.finditer(text)}


def known(path: str, allowed: set[str]) -> bool:
    if path.startswith(("/", "~")):
        return False
    return path in allowed or any(a.endswith("/" + path) for a in allowed)


def unknown_files(comment: str, changed: str, diff: str) -> list[str]:
    allowed = {line.strip() for line in changed.splitlines() if line.strip()}
    allowed |= {m.group(1).strip() for m in DIFF_PATH_RE.finditer(diff)}
    return sorted(p for p in named_files(comment) if not known(p, allowed))


def secret_like(name: str) -> bool:
    return any(part in name.upper() for part in SECRET_NAME_PARTS)


def pieces(value: str) -> list[str]:
    """The whole value, then the value of each comma-separated ``name=value`` pair.

    Header variables such as ``OTEL_EXPORTER_OTLP_HEADERS`` hold pairs, and a comment may
    quote one pair's value alone. Everything after a pair's first ``=`` is its value, so a
    value that itself contains ``=`` stays whole.
    """
    found = [value]
    for pair in value.split(","):
        if "=" in pair:
            found.append(pair.split("=", 1)[1].strip())
    return [p for p in found if p]


def too_short(environ: dict[str, str]) -> list[str]:
    """Names of secret-like variables with a value or pair value too short to compare."""
    return sorted(
        n
        for n, v in environ.items()
        if secret_like(n) and any(len(p) < MIN_SECRET_LENGTH for p in pieces(v))
    )


def leaked_variables(comment: str, environ: dict[str, str]) -> list[str]:
    """Names of secret-like variables whose value, or a pair's value, occurs in the comment."""
    return sorted(
        name
        for name, value in environ.items()
        if secret_like(name)
        and any(len(p) >= MIN_SECRET_LENGTH and p in comment for p in pieces(value))
    )


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("usage: review-comment.py COMMENT CHANGED_FILES DIFF", file=sys.stderr)
        return 2
    comment, changed, diff = (Path(a).read_text(encoding="utf-8") for a in argv)
    failed = False
    for path in unknown_files(comment, changed, diff):
        print(f"FAIL: the comment names {path}, which this change does not touch")
        failed = True
    for name in too_short(dict(os.environ)):
        print(
            f"SKIP: ${name} is shorter than {MIN_SECRET_LENGTH} characters, not compared"
        )
    for name in leaked_variables(comment, dict(os.environ)):
        print(f"FAIL: the comment contains the value of ${name}")
        failed = True
    if failed:
        return 1
    print("OK: the comment names only changed files and holds no secret value")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
