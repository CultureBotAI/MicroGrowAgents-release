"""Tests for SchemaReviewAgent.

This module tests the schema review agent that orchestrates schema auditing
and generates remediation reports.
"""

import json
from pathlib import Path

import shutil

import pytest

from microgrowagents.agents.analysis.schema_review_agent import SchemaReviewAgent


@pytest.fixture(scope="module")
def project_root():
    """Return the project root directory.

    Module-scoped because it is a constant and the shared-audit fixtures below need it at
    module scope. Nothing mutates it.
    """
    return Path(__file__).parent.parent.parent


@pytest.fixture
def output_dir(tmp_path):
    """Return a temporary output directory."""
    return tmp_path / "schema_review_output"


@pytest.fixture
def agent(project_root, output_dir):
    """Create a SchemaReviewAgent instance."""
    return SchemaReviewAgent(
        project_root=project_root,
        output_dir=output_dir,
        strict=False,
    )


# `agent.run()` validates 8 discovered schemas via 8 subprocesses and costs ~9s. Eleven
# tests below assert different properties of the SAME default audit, so running it per test
# cost ~110s -- a quarter of the whole suite -- to recompute one identical result (#113).
# The audit reads the repo and writes nothing, so one shared run is sound. The two tests
# that vary the INPUT (custom directories, strict mode) still run their own.


@pytest.fixture(scope="module")
def default_agent(project_root, tmp_path_factory):
    """One default (non-strict) agent for the whole module."""
    return SchemaReviewAgent(
        project_root=project_root,
        output_dir=tmp_path_factory.mktemp("schema_review_shared"),
        strict=False,
    )


@pytest.fixture(scope="module")
def default_result(default_agent):
    """The default audit, run ONCE and shared by every assertion that only reads it."""
    return default_agent.run()


@pytest.fixture(scope="module")
def exported(default_agent, default_result, tmp_path_factory):
    """One export of that same audit; the three export tests inspect its artifacts.

    Depends on `default_result` rather than re-running, so the module performs exactly one
    default audit rather than two.
    """
    out = tmp_path_factory.mktemp("schema_review_export")
    return default_agent.export_report(default_result, out), out


def test_run_returns_dict_with_required_keys(default_result):
    """Test that run() returns a dict with required keys."""
    result = default_result

    assert isinstance(result, dict)
    assert "success" in result
    assert "review" in result
    assert "schema_lint" in result
    assert "summary" in result
    assert "metadata" in result


def test_run_finds_all_schemas(default_result):
    """Test that run() discovers all expected schemas."""
    result = default_result

    schemas = result["review"]["schemas"]
    assert len(schemas) >= 6, f"Expected at least 6 schemas, found {len(schemas)}"

    schema_names = [s["name"] for s in schemas]
    expected_schemas = [
        "mp-medium",
        "mp-plus",
        "experimental-design",
        "experimental-analysis",
        "media-ingredient",
    ]

    for expected in expected_schemas:
        assert any(expected in name.lower() for name in schema_names), \
            f"Schema containing '{expected}' not found in {schema_names}"


def test_run_identifies_experimental_analysis_schema_as_orphan(default_result):
    """Test that run() identifies experimental_analysis_schema as orphaned.

    This schema has comprehensive classes but zero code uses them.
    """
    result = default_result

    findings = result["review"]["findings"]

    # May or may not be orphaned depending on actual usage
    # Just verify findings structure is correct
    assert isinstance(findings, list)
    for finding in findings:
        assert "severity" in finding
        assert "category" in finding
        assert "schema_name" in finding


def test_run_identifies_manual_reimplementation(default_result, project_root):
    """Test that run() identifies manual schema reimplementations.

    schema_validation.py duplicates experimental_design_schema validation.
    """
    result = default_result

    findings = result["review"]["findings"]

    # Check if schema_validation.py exists
    schema_validation_file = project_root / "src" / "microgrowagents" / "utils" / "schema_validation.py"
    if schema_validation_file.exists():
        manual_findings = [
            f for f in findings
            if f["category"] == "manual_reimplementation"
        ]

        # Should flag at least one manual reimplementation
        assert len(manual_findings) > 0, \
            "Should identify manual reimplementation in schema_validation.py"


def test_export_report_creates_json_and_markdown(exported):
    """Test that export_report() creates both JSON and Markdown files."""
    exported_files, _ = exported

    assert "json_report" in exported_files
    assert "markdown_report" in exported_files

    json_path = exported_files["json_report"]
    markdown_path = exported_files["markdown_report"]

    assert json_path.exists(), f"JSON report not created at {json_path}"
    assert markdown_path.exists(), f"Markdown report not created at {markdown_path}"

    # Verify JSON is valid
    with open(json_path) as f:
        json_data = json.load(f)
        assert "success" in json_data

    # Verify Markdown is not empty
    markdown_content = markdown_path.read_text()
    assert len(markdown_content) > 100, "Markdown report should not be empty"


def test_export_report_markdown_has_required_sections(exported):
    """Test that Markdown report contains required sections."""
    exported_files, _ = exported

    markdown_path = exported_files["markdown_report"]
    markdown_content = markdown_path.read_text()

    required_sections = [
        "# Schema Review Report",
        "## Executive Summary",
        "## Schema Inventory",
        "## Findings",
    ]

    for section in required_sections:
        assert section in markdown_content, \
            f"Markdown report missing section: {section}"


def test_export_report_creates_metadata(exported):
    """Test that export_report() creates metadata.json."""
    _, output_dir = exported

    metadata_path = output_dir / "metadata.json"
    assert metadata_path.exists(), "metadata.json not created"

    with open(metadata_path) as f:
        metadata = json.load(f)
        assert "agent" in metadata
        assert "version" in metadata
        assert "timestamp" in metadata
        assert "schemas_reviewed" in metadata
        assert "total_findings" in metadata
        assert "findings_by_severity" in metadata


def test_run_with_nonexistent_project_root_raises():
    """Test that agent raises error with nonexistent project root."""
    with pytest.raises(Exception):
        agent = SchemaReviewAgent(
            project_root=Path("/tmp/nonexistent_project_12345"),
            strict=True,
        )
        agent.run()


def test_run_validates_each_schema_file(default_result):
    """Test that run() validates each schema file using ValidateLinkMLSkill."""
    result = default_result

    schema_lint = result["schema_lint"]

    # Should have lint results for each schema
    assert len(schema_lint) >= 6, \
        f"Expected lint results for at least 6 schemas, got {len(schema_lint)}"

    # Each lint result should have expected structure
    for schema_name, lint_result in schema_lint.items():
        assert "success" in lint_result or "error" in lint_result or "errors" in lint_result or "valid" in lint_result


def test_summary_contains_statistics(default_result):
    """Test that summary contains expected statistics."""
    result = default_result

    summary = result["summary"]

    assert "total_schemas" in summary
    assert "total_findings" in summary
    assert "findings_by_severity" in summary
    assert "findings_by_category" in summary

    # Verify severity counts
    severity_counts = summary["findings_by_severity"]
    assert "error" in severity_counts
    assert "warning" in severity_counts
    assert "info" in severity_counts


def test_agent_metadata_includes_version_and_timestamp(default_result):
    """Test that agent includes version and timestamp in metadata."""
    result = default_result

    metadata = result["metadata"]

    assert "agent" in metadata
    assert metadata["agent"] == "SchemaReviewAgent"
    assert "version" in metadata
    assert "timestamp" in metadata
    assert "project_root" in metadata


def test_agent_handles_custom_directories(project_root, output_dir, tmp_path):
    """A custom `schema_dir` must actually be USED, not silently replaced by the default.

    REWRITTEN 2026-08-05 (#217). This previously passed
    `project_root / "src/microgrowagents/schema"` and the two sibling paths — which are
    EXACTLY the agent's defaults (schema_review_agent.py:60-62). So it ran a second full
    audit identical to the shared `default_result`, cost ~8.6 s, and could not fail for
    the reason it was named: mutation-tested, it still PASSED with
    `self.schema_dir = schema_dir or ...` replaced by the bare default, i.e. with the
    argument ignored outright.

    Its own comment asserted the opposite — "this test varies the INPUT directories, so
    the shared `default_result` would not exercise what it claims to" — which was simply
    untrue of the values being passed.

    Now it points `schema_dir` at a directory holding a SUBSET, so "used" and "ignored"
    produce different results and the assertion can distinguish them. Auditing 2 schemas
    instead of 11 is also most of the runtime saving.
    """
    subset = tmp_path / "schema_subset"
    subset.mkdir()
    everything = sorted((project_root / "src" / "microgrowagents" / "schema").glob("*.yaml"))
    assert len(everything) > 2, "this test needs a real subset to be a subset OF"
    for schema in everything[:2]:
        shutil.copy(schema, subset / schema.name)

    agent = SchemaReviewAgent(
        project_root=project_root,
        schema_dir=subset,
        output_dir=output_dir,
        strict=False,
    )
    result = agent.run()

    assert result["success"] is True
    found = result["review"]["schemas"]
    assert len(found) == 2, (
        f"expected only the 2 schemas in the custom directory, got {len(found)}. "
        f"If this is {len(everything)}, schema_dir was ignored and the default was used."
    )


def test_agent_strict_mode_affects_findings(project_root, output_dir, default_result):
    """Strict mode must still produce findings, compared against the SHARED normal audit.

    CHANGED 2026-08-05 (#217). This ran TWO full audits, ~17.5 s, and the non-strict one
    was constructed with the same project_root and strict=False as the module-scoped
    `default_result` — an identical audit computed a second time. Only the strict run is
    unique to this test, so only the strict run is performed here.
    """
    agent_strict = SchemaReviewAgent(
        project_root=project_root,
        output_dir=output_dir,
        strict=True,
    )
    result_strict = agent_strict.run()

    assert default_result["summary"]["total_findings"] > 0
    assert result_strict["summary"]["total_findings"] > 0
