#!/usr/bin/env python3
"""Check an independent-review comment before the review session posts it.

Usage::

    python3 scripts/checks/review-comment.py COMMENT CHANGED_FILES DIFF

``COMMENT`` is the comment to post. ``CHANGED_FILES`` lists the changed files, one per
line, as ``git diff --name-only`` or ``--name-status`` prints them. ``DIFF`` is the diff
of the head against ``main``. The check fails (exit 1) when:

- the comment names a file the change does not touch. A word counts as a file when it
  contains ``/``, starts with ``.``, ends in a common file extension, or is ``Makefile``,
  ``Dockerfile``, ``LICENSE`` or ``CODEOWNERS``. Kibana API paths (``/api/...``,
  ``/internal/...``, ``/s/<space>/...``), media types (``application/json``) and links
  are not files. The change touches a
  path in the changed-file list or in a ``diff --git`` header, the end of one after a
  ``/`` (``ci.yml``), and a directory holding one (``kibana/``). So ``/etc/passwd``,
  ``~/.netrc``, ``../x`` and ``$HOME/.ssh/id_rsa`` always fail, and so does a word such
  as ``and/or``: reword it. The fixed ``Checked:`` line (with or without ``>`` quote
  marks) and the CLEAR marker are not checked;
- the comment contains a value of any environment variable whose name contains
  ``TOKEN``, ``KEY``, ``SECRET``, ``HEADERS``, ``PASSWORD``, ``PASSWD``, ``CREDENTIAL``
  or ``AUTH``. The parts compared are the whole value, the value of each comma-separated
  ``name=value`` pair (everything after its first ``=``), and each space-separated word
  of those, when at least 8 characters long. Only variable names are printed; a variable
  with a shorter part is listed as skipped.

AGENTS.md (merge gate, step 4) runs it; a failure means nothing is posted.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

CHECKED_LINE = (
    "Checked: the diff against `main`, every changed file in full with its callers and "
    "tests, and every check in `REVIEW.md`, read from `main`."
)
SECRET_NAME_PARTS = (
    "TOKEN",
    "KEY",
    "SECRET",
    "HEADERS",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "AUTH",
)
# Shorter values are flags, not credentials: a variable set to "1" would match any comment.
MIN_SECRET_LENGTH = 8
EXTENSIONS = set(
    "cfg csv env html in ini js json lock md ndjson patch py pyi rst sh toml ts txt "
    "typed xml yaml yml".split()
)
BARE_FILES = {"Makefile", "Dockerfile", "LICENSE", "CODEOWNERS"}
API_PREFIXES = ("/api/", "/internal/", "/s/")
MEDIA_TYPE_RE = re.compile(r"^(?:application|text|multipart)/[\w.+-]+$")
URL_RE = re.compile(r"\b[a-z][a-z0-9+.-]*://\S+")
MARKER_RE = re.compile(r"<!-- independent-review: CLEAR [0-9a-f]{40} -->")
QUOTE_RE = re.compile(r"^\s*(?:>\s?)+")
WORD_SPLIT_RE = re.compile(r"[\s`\"'()\[\]{}<>,;|*]+")
LINE_SUFFIX_RE = re.compile(r":\d+(?:-\d+)?$")
DIFF_GIT_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)$", re.M)


def _text(comment: str) -> str:
    """The comment on one line, without quote marks, links, the Checked line and marker."""
    lines = [QUOTE_RE.sub("", line) for line in comment.splitlines()]
    text = " ".join(" ".join(lines).split())
    text = text.replace(CHECKED_LINE, " ")
    text = MARKER_RE.sub(" ", text)
    return URL_RE.sub(" ", text)


def is_file(word: str) -> bool:
    if MEDIA_TYPE_RE.match(word):
        return False
    if "/" in word:
        return not (word.startswith(API_PREFIXES) and ".." not in word)
    if word in BARE_FILES or (word.startswith(".") and len(word) > 1):
        return True
    return "." in word and word.rsplit(".", 1)[1] in EXTENSIONS


def named_files(comment: str) -> set[str]:
    """The words of the comment that name a file (see the module docstring)."""
    found = set()
    for word in WORD_SPLIT_RE.split(_text(comment)):
        word = LINE_SUFFIX_RE.sub("", word.rstrip(".:!?"))
        if word not in ("", "/") and is_file(word):
            found.add(word)
    return found


def touched(word: str, allowed: set[str]) -> bool:
    path = word.rstrip("/")
    if not path or path.startswith(("/", "~", "$", "./", "../")) or "/../" in path:
        return False
    return any(
        a == path or a.endswith("/" + path) or a.startswith(path + "/") for a in allowed
    )


def changed_paths(changed: str, diff: str) -> set[str]:
    """Paths from the changed-file list and the ``diff --git`` headers only."""
    allowed: set[str] = set()
    for line in changed.splitlines():
        fields = [f for f in line.strip().split("\t") if f]
        # --name-status puts a status first, and two paths for a rename or copy.
        allowed.update(fields[1:] if len(fields) > 1 else fields)
    for match in DIFF_GIT_RE.finditer(diff):
        allowed.update(match.groups())
    return allowed


def unknown_files(comment: str, changed: str, diff: str) -> list[str]:
    allowed = changed_paths(changed, diff)
    return sorted(w for w in named_files(comment) if not touched(w, allowed))


def secret_like(name: str) -> bool:
    return any(part in name.upper() for part in SECRET_NAME_PARTS)


def pieces(value: str) -> list[str]:
    """The parts of a value that are compared, before the length limit.

    Header variables such as ``OTEL_EXPORTER_OTLP_HEADERS`` hold comma-separated pairs,
    and a header value such as ``Bearer <token>`` has words. Everything after a pair's
    first ``=`` is its value, so a value that itself contains ``=`` stays whole. Text with
    nothing but ``=`` after its first one (base64 padding) is not a pair.
    """
    found = [value]
    for pair in value.split(","):
        name, sep, rest = pair.partition("=")
        if sep and name.strip() and rest.strip("= "):
            found.append(rest.strip())
    for piece in list(found):
        found.extend(piece.split())
    return list(dict.fromkeys(p for p in found if p))


def too_short(environ: dict[str, str]) -> list[str]:
    """Names of secret-like variables with a part too short to compare."""
    return sorted(
        n
        for n, v in environ.items()
        if secret_like(n) and any(len(p) < MIN_SECRET_LENGTH for p in pieces(v))
    )


def leaked_variables(comment: str, environ: dict[str, str]) -> list[str]:
    """Names of secret-like variables with a compared part that occurs in the comment."""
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
    for word in unknown_files(comment, changed, diff):
        print(f"FAIL: the comment names {word}, which this change does not touch")
        failed = True
    for name in too_short(dict(os.environ)):
        print(
            f"SKIP: ${name} has a part under {MIN_SECRET_LENGTH} characters, not compared"
        )
    for name in leaked_variables(comment, dict(os.environ)):
        print(f"FAIL: the comment contains a value of ${name}")
        failed = True
    if failed:
        return 1
    print("OK: the comment names only changed files and holds no secret value")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
