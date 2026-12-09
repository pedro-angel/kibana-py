"""Unit tests for the prose-pin check in ``scripts/checks/supported-versions.py``.

The script is the ``make versions`` gate. It is loaded by path because it is a
script, not a package module (its file name has a hyphen).
"""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2] / "scripts" / "checks" / "supported-versions.py"
)
ROWS = [("9.6", "9.6.0"), ("9.5", "9.5.7")]

SENTENCES = {
    "README.md": "verified live against **Kibana {pins}** — see below.\n",
    "docs/source/quickstart.md": "tested live against **Kibana {pins}** —\n",
    "examples/README.md": "every supported Kibana version ({pins} today).\n",
}


@pytest.fixture
def gate(tmp_path, monkeypatch):
    """The script as a module, with its repository root pointed at *tmp_path*."""
    spec = importlib.util.spec_from_file_location("supported_versions_gate", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "REPO", tmp_path)
    return module


def _write(root: Path, pins_by_file: dict[str, str]) -> None:
    for relative, template in SENTENCES.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.format(pins=pins_by_file[relative]), encoding="utf-8")


def _run(gate, capsys) -> tuple[bool, str]:
    report = gate.Report()
    gate.check_prose_statements(ROWS, report)
    return report.failed, capsys.readouterr().out


def test_every_checked_sentence_is_one_the_test_knows(gate):
    assert {path for path, _pattern in gate.PROSE_PIN_STATEMENTS} == set(SENTENCES)


def test_matching_sentences_pass(gate, tmp_path, capsys):
    _write(tmp_path, dict.fromkeys(SENTENCES, "9.6.0 and 9.5.7"))
    failed, out = _run(gate, capsys)
    assert not failed
    assert out.count("GO    ") == len(SENTENCES)


@pytest.mark.parametrize("stale", sorted(SENTENCES))
@pytest.mark.parametrize(
    "pins", ["9.5.7 and 9.4.10", "9.6.0 and 9.5.6", "9.5.7 and 9.6.0", "9.6.0, 9.5.7"]
)
def test_one_stale_sentence_fails_and_is_named(gate, tmp_path, capsys, stale, pins):
    by_file = dict.fromkeys(SENTENCES, "9.6.0 and 9.5.7")
    by_file[stale] = pins
    _write(tmp_path, by_file)
    failed, out = _run(gate, capsys)
    assert failed
    assert f"NO-GO {stale}: says '{pins}', expected '9.6.0 and 9.5.7'" in out
    assert out.count("NO-GO") == 1


def test_a_reworded_sentence_fails_rather_than_passing_unchecked(
    gate, tmp_path, capsys
):
    _write(tmp_path, dict.fromkeys(SENTENCES, "9.6.0 and 9.5.7"))
    (tmp_path / "README.md").write_text("Works with Kibana.\n", encoding="utf-8")
    failed, out = _run(gate, capsys)
    assert failed
    assert "NO-GO README.md: the sentence naming the tested pins is gone" in out


def test_a_missing_file_fails(gate, tmp_path, capsys):
    _write(tmp_path, dict.fromkeys(SENTENCES, "9.6.0 and 9.5.7"))
    (tmp_path / "examples" / "README.md").unlink()
    failed, out = _run(gate, capsys)
    assert failed
    assert "NO-GO examples/README.md: unreadable" in out
