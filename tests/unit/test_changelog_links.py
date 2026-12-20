"""The changelogs' link footers must list every release they describe.

The footer of ``docs/source/changelog.md`` once stopped at 0.6.1 for several releases
because nothing checked it. These tests fail as soon as a release heading has no link,
a link names no release, or ``[Unreleased]`` compares from an older tag.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHANGELOGS = [ROOT / "CHANGELOG.md", ROOT / "docs" / "source" / "changelog.md"]

HEADING = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)
FOOTER = re.compile(r"^\[(\d+\.\d+\.\d+)\]: (\S+)$", re.MULTILINE)
UNRELEASED = re.compile(r"^\[Unreleased\]: (\S+)$", re.MULTILINE)
REPO = "https://github.com/pedro-angel/kibana-py"


@pytest.mark.parametrize("path", CHANGELOGS, ids=lambda p: p.name)
def test_every_release_heading_has_a_footer_link(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    headings = HEADING.findall(text)
    footers = dict(FOOTER.findall(text))
    assert headings, f"{path} has no release headings"
    assert sorted(set(headings) - set(footers)) == []
    assert sorted(set(footers) - set(headings)) == []
    for version, url in footers.items():
        assert url == f"{REPO}/releases/tag/v{version}"


@pytest.mark.parametrize("path", CHANGELOGS, ids=lambda p: p.name)
def test_unreleased_compares_from_the_latest_release(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    latest = HEADING.findall(text)[0]
    match = UNRELEASED.search(text)
    assert match is not None, f"{path} has no [Unreleased] link"
    assert match.group(1) == f"{REPO}/compare/v{latest}...HEAD"
