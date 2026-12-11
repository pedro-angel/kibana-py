"""Unit tests for ``scripts/checks/pip-audit.py``, the ``make audit`` gate.

The script is loaded by path because it is a script, not a package module (its
file name has a hyphen).
"""

import datetime
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "checks" / "pip-audit.py"
TODAY = datetime.date(2026, 12, 11)


@pytest.fixture
def gate():
    spec = importlib.util.spec_from_file_location("pip_audit_gate", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "pip-audit-ignore.toml"
    path.write_text(body, encoding="utf-8")
    return path


def _entry(
    vuln_id: str = "PYSEC-1", until: str = "2027-01-10", reason: str = "why"
) -> str:
    return f'[[ignore]]\nid = "{vuln_id}"\nuntil = {until}\nreason = "{reason}"\n'


def test_valid_entries_return_their_ids(gate, tmp_path):
    path = _write(tmp_path, _entry("PYSEC-1") + _entry("GHSA-2"))
    assert gate.load_ignores(path, TODAY) == ["PYSEC-1", "GHSA-2"]


def test_no_entries_ignores_nothing(gate, tmp_path):
    assert gate.load_ignores(_write(tmp_path, "# nothing ignored\n"), TODAY) == []


def test_until_is_the_last_valid_day(gate, tmp_path):
    path = _write(tmp_path, _entry(until="2026-12-11"))
    assert gate.load_ignores(path, TODAY) == ["PYSEC-1"]


def test_expired_entry_fails(gate, tmp_path):
    path = _write(tmp_path, _entry(until="2026-12-10"))
    with pytest.raises(ValueError, match="PYSEC-1.*expired on 2026-12-10"):
        gate.load_ignores(path, TODAY)


def test_non_table_entry_fails(gate, tmp_path):
    path = _write(tmp_path, 'ignore = ["PYSEC-1"]\n')
    with pytest.raises(ValueError, match="must be a table"):
        gate.load_ignores(path, TODAY)


@pytest.mark.parametrize("key", ["id", "until", "reason"])
def test_missing_key_fails(gate, tmp_path, key):
    lines = [line for line in _entry().splitlines() if not line.startswith(key)]
    path = _write(tmp_path, "\n".join(lines) + "\n")
    with pytest.raises(ValueError, match=f"missing {key}"):
        gate.load_ignores(path, TODAY)


@pytest.mark.parametrize("until", ['"2027-01-10"', "2027-01-10T00:00:00"])
def test_until_must_be_a_plain_date(gate, tmp_path, until):
    with pytest.raises(ValueError, match="must be a date"):
        gate.load_ignores(_write(tmp_path, _entry(until=until)), TODAY)


def test_main_passes_each_ignore_to_pip_audit(gate, tmp_path, monkeypatch):
    monkeypatch.setattr(
        gate, "IGNORE_FILE", _write(tmp_path, _entry("A") + _entry("B"))
    )
    calls = []
    monkeypatch.setattr(gate.subprocess, "call", lambda cmd: calls.append(cmd) or 7)
    assert gate.main(["--strict"]) == 7
    assert calls == [
        [
            sys.executable,
            "-m",
            "pip_audit",
            "--ignore-vuln=A",
            "--ignore-vuln=B",
            "--strict",
        ]
    ]


def test_main_fails_without_running_pip_audit_on_expired_entry(
    gate, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        gate, "IGNORE_FILE", _write(tmp_path, _entry(until="2000-01-01"))
    )
    monkeypatch.setattr(
        gate.subprocess, "call", lambda cmd: pytest.fail("pip-audit ran")
    )
    assert gate.main([]) == 1


def test_repository_ignore_file_is_well_formed(gate):
    """The committed file parses and every entry has its keys (expiry is make audit's job)."""
    gate.load_ignores(gate.IGNORE_FILE, datetime.date.min)
