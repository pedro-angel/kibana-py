"""Namespaces that send an ``accept`` header send it on every request.

Most namespace modules send no ``accept`` header at all. Those that do send
``accept: application/json`` on every JSON call, and methods added later must
follow the module's convention. Before this test, 45 methods sent none while
their siblings did: most of them the Kibana 9.5 and 9.6 additions to cases,
Fleet, osquery, entity analytics and Synthetics.

A method whose response is not JSON (a file, YAML, CSV or NDJSON) is listed in
``NOT_JSON`` and is left to set its own header or none.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "kibana"
SIDES = ("_sync", "_async")

# (module, method) pairs whose response is not JSON.
NOT_JSON = {
    ("fleet_agents", "get_file"),
    ("fleet_epm", "get_package_file"),
    ("fleet_epm", "get_inputs_template"),
    ("osquery", "export_live_query_results"),
    ("osquery", "export_scheduled_query_results"),
    ("timeline", "export"),
}


def _sends_accept(call: ast.Call) -> bool:
    """Whether the call's ``headers=`` dict literal has an ``accept`` key.

    A ``headers=`` that is not a dict literal (a variable) counts as sending it,
    since its keys cannot be read here.
    """
    for keyword in call.keywords:
        if keyword.arg != "headers":
            continue
        if not isinstance(keyword.value, ast.Dict):
            return True
        return any(
            isinstance(k, ast.Constant) and k.value == "accept"
            for k in keyword.value.keys
        )
    return False


def _requests(path: Path) -> list[tuple[str, bool]]:
    """(method name, sends an accept header) for each perform_request call."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("_"):
            continue
        for call in ast.walk(node):
            if (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == "perform_request"
            ):
                found.append((node.name, _sends_accept(call)))
    return found


def _modules() -> list[Path]:
    return sorted(p for side in SIDES for p in (ROOT / side / "client").glob("*.py"))


def _uses_accept(path: Path) -> bool:
    return '"accept": "application/json"' in path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "path",
    [p for p in _modules() if _uses_accept(p)],
    ids=lambda p: f"{p.parent.parent.name}/{p.stem}",
)
def test_every_json_request_sends_the_modules_accept_header(path: Path) -> None:
    missing = sorted(
        name
        for name, has_headers in _requests(path)
        if not has_headers and (path.stem, name) not in NOT_JSON
    )
    assert missing == [], (
        f"{path.stem}: these methods send no accept header while the rest of the "
        f"module does: {missing}"
    )


def test_not_json_entries_still_exist() -> None:
    names = {(p.stem, name) for p in _modules() for name, _ in _requests(p)}
    assert NOT_JSON <= names, sorted(NOT_JSON - names)
