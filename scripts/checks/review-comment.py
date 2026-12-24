#!/usr/bin/env python3
"""Check the independent review's comment before the review session posts it.

Usage::

    python3 scripts/checks/review-comment.py COMMENT HEAD

``COMMENT`` is the file holding the comment to post and ``HEAD`` the full SHA of the
reviewed commit. The public comment of a CLEAR review is fixed: the ``Checked:`` line, a
blank line, and the CLEAR marker for that commit. Findings never go in it. The check
passes (exit 0) only when the comment is exactly that text, trailing whitespace aside;
anything else fails (exit 1). It never prints the comment or any part of it.

AGENTS.md (merge gate, step 4) runs it; a failure means nothing is posted. Claude Code
adds its footer after posting, and the ``review-gate`` job of ``ci.yml`` removes it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CHECKED_LINE = (
    "Checked: the diff against `main`, every changed file in full with its callers and "
    "tests, and every check in `REVIEW.md`, read from `main`."
)
SHA_RE = re.compile(r"[0-9a-f]{40}")


def expected(head: str) -> str:
    """The only comment a CLEAR review posts for ``head``."""
    return f"{CHECKED_LINE}\n\n<!-- independent-review: CLEAR {head} -->"


def normalise(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.rstrip().splitlines())


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not SHA_RE.fullmatch(argv[1]):
        print(
            "usage: review-comment.py COMMENT HEAD (full 40-character SHA)",
            file=sys.stderr,
        )
        return 2
    comment = Path(argv[0]).read_text(encoding="utf-8")
    if normalise(comment) != expected(argv[1]):
        print(
            "FAIL: the comment is not exactly the Checked line, a blank line and the CLEAR "
            f"marker for {argv[1]}"
        )
        return 1
    print(f"OK: the comment is the fixed CLEAR comment for {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
