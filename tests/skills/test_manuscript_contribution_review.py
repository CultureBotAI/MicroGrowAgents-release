"""Tests for the manuscript-contribution-review skill."""

from __future__ import annotations

from microgrowagents.skills.development.manuscript_contribution_review import (
    ManuscriptContributionReviewSkill,
    classify_capability,
)


# --- pure classification logic ------------------------------------------------


def test_held_back_overrides_everything():
    assert classify_capability(True, {"artifact", "trace_success"}) == "HELD_BACK"


def test_any_inclusion_evidence_includes():
    for ev in ("artifact", "engine", "kg", "trace_success", "negative_result"):
        assert classify_capability(False, {ev}) == "INCLUDE"


def test_failure_is_not_a_negative_result():
    # A runtime failure must be held back, never counted.
    assert classify_capability(False, {"trace_failure"}) == "HELD_BACK"


def test_documented_failure_dominates_structural_signals():
    # A documented failure (no success) overrides engine/kg/artifact — those are
    # structural or failure-documentation, not a manuscript contribution.
    assert classify_capability(False, {"trace_failure", "engine", "kg", "artifact"}) == "HELD_BACK"
    # But a success elsewhere means it did run -> its inclusion evidence stands.
    assert classify_capability(False, {"trace_failure", "trace_success"}) == "INCLUDE"


def test_missing_evidence_is_review_not_exclude():
    # The load-bearing rule: never silently exclude on absent evidence.
    assert classify_capability(False, set()) == "REVIEW"


def test_weak_mention_alone_is_review_not_include():
    # A bare name-mention in prose is NOT strong enough to include.
    assert classify_capability(False, {"mention"}) == "REVIEW"


# --- metadata -----------------------------------------------------------------


def test_metadata_is_experimental_dev_skill():
    meta = ManuscriptContributionReviewSkill().get_metadata()
    assert meta.name == "manuscript-contribution-review"
    assert meta.experimental is True
    assert meta.category == "development"


# --- execute writes a timestamped TSV of agents + skills ----------------------


def test_execute_writes_timestamped_tsv(tmp_path):
    skill = ManuscriptContributionReviewSkill()
    result = skill.execute(output_dir=str(tmp_path), timestamp="20260718_120000")

    assert result["success"] is True
    tsv = tmp_path / "manuscript_contribution_review_20260718_120000.tsv"
    md = tmp_path / "manuscript_contribution_review_20260718_120000.md"
    assert tsv.exists(), "timestamped TSV must be written"
    assert md.exists(), "timestamped Markdown summary must be written"

    lines = tsv.read_text().splitlines()
    assert lines[0].split("\t") == ["Type", "Name", "File", "Held_Back", "Evidence", "Verdict"]

    body = "\n".join(lines[1:])
    # Table must contain both agents and skills.
    assert "\tagent\t".replace("\t", "") or "agent" in body
    assert any(row.startswith("agent\t") for row in lines[1:])
    assert any(row.startswith("skill\t") for row in lines[1:])
    # A known validated agent and a known slug are present.
    assert "MaxProOptBlockAgent" in body
    assert "design-maxpro-optblock" in body


def test_held_back_capabilities_are_marked(tmp_path):
    skill = ManuscriptContributionReviewSkill()
    result = skill.execute(output_dir=str(tmp_path), timestamp="20260718_120001")
    rows = {(r["type"], r["name"]): r for r in result["data"]["rows"]}

    # GapMindAgent carries the # EXPERIMENTAL marker -> HELD_BACK.
    gapmind = rows.get(("agent", "GapMindAgent"))
    assert gapmind is not None
    assert gapmind["held_back"] is True
    assert gapmind["verdict"] == "HELD_BACK"


def test_counts_and_paths_returned(tmp_path):
    result = ManuscriptContributionReviewSkill().execute(
        output_dir=str(tmp_path), timestamp="20260718_120002"
    )
    data = result["data"]
    assert data["n_agents"] > 0 and data["n_skills"] > 0
    assert data["tsv_path"].endswith("manuscript_contribution_review_20260718_120002.tsv")
    assert set(data["counts"]).issubset({"INCLUDE", "HELD_BACK", "REVIEW"})
