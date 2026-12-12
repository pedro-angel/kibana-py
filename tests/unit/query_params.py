"""Exact comparison of the query string a client method sent.

A presence check such as ``f"{key}=" in query`` passes when a value is wrong, when a
list is joined instead of repeated, and even when the key is missing but another key
ends with it (``tags=`` is inside ``excluded_tags=``). These helpers compare the
parsed query with the expected parameters instead.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs


def _as_query_values(value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [
        ("true" if v else "false") if isinstance(v, bool) else str(v) for v in values
    ]


def assert_query_params(target: str, params: dict[str, Any] | None) -> None:
    """Assert that ``target`` carries exactly ``params`` as its query string.

    A list value is expected as repeated keys and a bool as ``true``/``false``.
    No params (None or empty) means the target must have no query string at all.
    """
    if not params:
        assert "?" not in target, f"unexpected query string in {target!r}"
        return
    assert "?" in target, f"no query string in {target!r}"
    query = target.split("?", 1)[1]
    expected = {key: _as_query_values(value) for key, value in params.items()}
    assert parse_qs(query, keep_blank_values=True) == expected
