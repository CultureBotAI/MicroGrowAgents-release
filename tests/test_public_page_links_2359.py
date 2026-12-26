"""The public pages carry no address known to be dead, and name the audit's rubric for what it is (#2359).

The outside links were requested signed out on 2026-12-25, when the repository became public. A test
cannot repeat that without the network, so this one keeps the addresses that were dead from coming
back. The dead link in `provenance/curated_inputs/NOTICE.md` is not listed: the deposit candidate pins
that file (#2360).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
RUBRIC = "MGA_AGENTIC_PRINCIPLES.md"
DEAD = (
    "github.com/lmquestion/GEMsembler",
    "github.com/biolink/bbop-skills",
    "github.com/linkml/linkml/tree/main/linkml/generators/docgen",
)


@pytest.mark.parametrize("address", DEAD)
def test_no_public_page_links_to_an_address_that_was_dead(address: str) -> None:
    pages = [REPO / "README.md", *sorted((REPO / "docs").rglob("*.md"))]
    assert len(pages) > 50
    assert [str(p.relative_to(REPO)) for p in pages if address in p.read_text(encoding="utf-8")] == []


def test_the_readme_calls_the_audit_rubric_the_projects_own() -> None:
    """The nine criteria were written inside the project; no outside standard holds them."""
    text = (REPO / "README.md").read_text(encoding="utf-8")
    section = text.split("### ResearchAuditor", 1)[1].split("\n### ", 1)[0]
    assert re.search(rf"project's own\s+\[[^\]]+\]\(docs/{re.escape(RUBRIC)}\)", section)
    assert not re.search(r"\]\(https?://[^)]*bbop-skills", text)


def test_the_audit_report_says_where_its_criteria_come_from() -> None:
    head = (REPO / "docs" / "AUDIT_REPORT_BBOP_SKILLS.md").read_text(encoding="utf-8").split("\n---", 1)[0]
    assert f"]({RUBRIC})" in head and "written inside this project" in " ".join(head.split())
