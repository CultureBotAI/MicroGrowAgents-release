"""The stated limits of the PQQ evidence record stay true to the tracked files they point at (#1912).

The limits record is written by hand. Each test recomputes what one limit says was checked in tracked
files, so the record cannot drift from the evidence record, the agent-run record or the chart summary.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
LIMITS = REPO / "provenance/reproduction/pqq_evidence_record_limits_2026-12-07.json"
IDS = ["expected_result", "c1_pathway_term", "no_gap_analysis", "general_pathway", "published_media_sources"]


def load(path: str | Path) -> Any:
    """Read one tracked JSON file."""
    return json.loads((REPO / path).read_text())


@pytest.fixture(scope="module")
def limits() -> dict[str, Any]:
    """The limits record."""
    return load(LIMITS)


@pytest.fixture(scope="module")
def categories(limits: dict[str, Any]) -> dict[str, Any]:
    """The evidence categories of the record the limits apply to."""
    return load(limits["applies_to"]["record"])["evidence_categories"]


def test_the_record_names_the_decision_and_the_files_it_applies_to(limits: dict[str, Any]) -> None:
    assert limits["issue"] == "#1912"
    assert limits["decided_by"] == "owner"
    assert [limit["id"] for limit in limits["limits"]] == IDS
    for path in limits["applies_to"].values():
        assert (REPO / path).is_file(), path


def test_every_limit_says_what_was_checked_and_what_was_not(limits: dict[str, Any]) -> None:
    for limit in limits["limits"]:
        assert limit["statement"] and limit["checked_in_tracked_files"], limit["id"]
        unchecked = limit["taken_from_the_review"]
        assert unchecked is None or unchecked.endswith("Not checked again here."), limit["id"]


def test_the_categories_a_limit_names_are_marked_on_the_chart(limits: dict[str, Any]) -> None:
    marked = set(load(limits["applies_to"]["chart"])["marked_category_names"])
    named = {name for limit in limits["limits"] if limit["categories"] != "all" for name in limit["categories"]}
    assert named and named <= marked


def test_the_prompt_expected_every_marked_category_and_fixed_the_unmarked_at_zero(limits: dict[str, Any]) -> None:
    run = load(limits["applies_to"]["agent_run"])
    marked = set(load(limits["applies_to"]["chart"])["marked_category_names"])
    assert marked <= set(run["categories_the_prompt_expected_to_score_1"])
    table = REPO / Path(limits["applies_to"]["record"]).parent / "evidence_sources_pqq.tsv"
    with table.open(newline="") as handle:
        (row,) = list(csv.DictReader(handle, delimiter="\t"))
    unmarked = {name for name in row if name not in {"Ingredient", "Type", "Original"} | marked}
    assert unmarked
    assert unmarked == {name for name, score in run["scores_fixed_by_the_prompt"].items() if score == 0}
    assert {row[name] for name in unmarked} == {"0"}
    fixed_at_one = {name for name, score in run["scores_fixed_by_the_prompt"].items() if score == 1}
    assert fixed_at_one == {"C1_Pathway", "Established_Biochemistry"} and fixed_at_one <= marked
    (limit,) = [limit for limit in limits["limits"] if limit["id"] == "expected_result"]
    assert all(name in limit["statement"] for name in fixed_at_one)


def test_the_record_cites_the_term_the_limit_names(categories: dict[str, Any]) -> None:
    assert categories["C1_Pathway"]["sources"][0]["enzyme_class"] == "GO:0052934"


def test_no_gap_analysis_agent_ran(limits: dict[str, Any], categories: dict[str, Any]) -> None:
    agent = load(limits["applies_to"]["agent_run"])["agents_of_this_repository"]["GapMindAgent"]
    assert agent == {"requested": True, "ran": False}
    assert categories["Metabolic_Gap_Analysis"]["sources"][0]["type"] == "GapMind-like analysis"
    (limit,) = [limit for limit in limits["limits"] if limit["id"] == "no_gap_analysis"]
    # #1999: the tracked files show that this repository's agent did not run, and no more than that.
    assert limit["statement"].startswith("The repository's gap-analysis agent did not run")
    assert "No gap analysis ran" not in limit["statement"]


def test_the_graph_source_for_genome_annotation_is_a_pathway(categories: dict[str, Any]) -> None:
    source = categories["Genome_Annotation"]["sources"][0]
    assert source["type"] == "KG-Microbe"
    assert source["pathway_id"] == "UPA:UPA00539"


def test_one_published_media_source_is_a_reconstruction_and_the_count_is_zero(categories: dict[str, Any]) -> None:
    sources = categories["Published_Media"]["sources"]
    assert len(sources) == 2
    assert sum("reconstruction" in source["citation"].lower() for source in sources) == 1
    assert "**0 / 3,141 media** containing PQQ" in (REPO / "docs/PQQ_STORY.md").read_text()


def test_the_chart_the_limits_apply_to_is_the_current_one_and_the_later_change_is_recorded(limits: dict[str, Any]) -> None:
    """#2044: the owner had two boxes removed on 2026-12-08; the record is still not corrected."""
    assert limits["applies_to"]["chart"] == "provenance/reproduction/pqq_evidence_provenance_2026-12-08.json"
    (change,) = limits["changed_later"]
    assert (change["decided_on"], change["decided_by"], change["issue"]) == ("2026-12-08", "owner", "#2044")
    assert change["chart_before"] == "provenance/reproduction/pqq_evidence_provenance_2026-12-03.json"
    assert (REPO / change["chart_before"]).is_file()
    assert load(change["chart_before"])["marked_category_names"] == load(limits["applies_to"]["chart"])["marked_category_names"]
    # The two sentences of 2026-12-07 that no longer hold are kept as written and named as superseded.
    assert "the chart is not redrawn" in limits["decision"] and "the chart is not redrawn" in change["supersedes"][0]
    assert "keep their bytes and hashes" in limits["not_changed"] and "keep their bytes and hashes" in change["supersedes"][1]
    assert change["still_true"].startswith("The record is not corrected") and "five limits are unchanged" in change["still_true"]
    assert len(limits["limits"]) == 5
    before, now = load(change["chart_before"]), load(limits["applies_to"]["chart"])
    assert (before["edges"], now["edges"]) == (15, 12)
    assert [row["component"] for row in before["components"] if row not in now["components"]] == ["bakta", "facts"]
    assert (REPO / change["origin_record"]).is_file()
