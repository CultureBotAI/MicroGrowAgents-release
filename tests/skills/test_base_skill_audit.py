"""Tests for BaseSkill audit support."""

import json
import pytest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


class AuditTestSkill(BaseSkill):
    """Test skill with audit support enabled."""

    def __init__(self, enable_audit=False):
        super().__init__(enable_audit=enable_audit)

    def get_metadata(self) -> SkillMetadata:
        return SkillMetadata(
            name="test-audit-skill",
            description="Test skill with audit",
            category="test",
            parameters=[],
            examples=["test-audit-skill"],
            requires_database=False,
            validate_outputs=True,
            expected_outputs=["col1", "col2"],
        )

    def execute(self, **kwargs):
        output_file = kwargs.get("output_file")
        return {
            "success": True,
            "data": {"test": "data"},
            "output_file": str(output_file) if output_file else None,
        }


def test_skill_audit_disabled_by_default():
    """Test that audit is disabled by default."""
    skill = AuditTestSkill(enable_audit=False)
    assert skill.enable_audit is False
    assert skill._auditor is None


def test_skill_audit_enabled():
    """Test that audit can be enabled."""
    skill = AuditTestSkill(enable_audit=True)
    assert skill.enable_audit is True


def test_skill_auditor_lazy_initialization():
    """Test that auditor is lazy-initialized when needed."""
    skill = AuditTestSkill(enable_audit=True)
    assert skill._auditor is None

    # Access auditor property
    with patch("microgrowagents.agents.analysis.research_auditor.ResearchAuditor"):
        _ = skill.auditor
        assert skill._auditor is not None


def test_skill_metadata_audit_fields():
    """Test that SkillMetadata has audit-related fields."""
    metadata = SkillMetadata(
        name="test",
        description="Test skill",
        category="test",
        parameters=[],
        examples=[],
        validate_outputs=True,
        expected_outputs=["col1", "col2"],
        output_schema="test_schema",
    )

    assert metadata.validate_outputs is True
    assert metadata.expected_outputs == ["col1", "col2"]
    assert metadata.output_schema == "test_schema"


def test_skill_execute_without_audit():
    """Test skill execution without audit."""
    with TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "output.tsv"
        output_file.write_text("col1\tcol2\n1\t2\n")

        skill = AuditTestSkill(enable_audit=False)
        result_json = skill.run(output_format="json", output_file=output_file)
        result = json.loads(result_json)

        assert result["success"] is True
        assert "_audit" not in result


def test_skill_execute_with_audit():
    """Test skill execution with audit enabled."""
    with TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "output.tsv"
        output_file.write_text("col1\tcol2\n1\t2\n")

        skill = AuditTestSkill(enable_audit=True)

        # Mock the auditor
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "PASS",
            "message": "Audit passed",
        }
        skill._auditor = mock_auditor

        result_json = skill.run(output_format="json", output_file=output_file)
        result = json.loads(result_json)

        assert result["success"] is True
        assert "_audit" in result
        assert result["_audit"]["verdict"] == "PASS"


def test_skill_audit_validation_called():
    """Test that audit validation is called with correct parameters."""
    with TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "output.tsv"
        output_file.write_text("col1\tcol2\n1\t2\n")

        skill = AuditTestSkill(enable_audit=True)

        # Mock the auditor
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "PASS",
            "message": "Audit passed",
        }
        skill._auditor = mock_auditor

        skill.run(output_format="json", output_file=output_file)

        # Verify auditor was called with correct parameters
        mock_auditor.run.assert_called_once()
        call_kwargs = mock_auditor.run.call_args[1]
        assert call_kwargs["scope"] == "tool"
        assert call_kwargs["tool_name"] == "test-audit-skill"
        assert call_kwargs["output_path"] == str(output_file)
        assert call_kwargs["expected_columns"] == ["col1", "col2"]


def test_skill_without_validate_outputs_skips_audit(isolated_working_directory):
    """Test that skills without validate_outputs skip audit even if enabled."""
    import duckdb
    from microgrowagents.database.schema import create_schema

    # The skill still requires a database; satisfy that independent precondition locally.
    database = isolated_working_directory / "data/processed/microgrow.duckdb"
    database.parent.mkdir(parents=True)
    with duckdb.connect(str(database)) as connection:
        create_schema(connection)

    class SkillNoValidation(BaseSkill):
        def __init__(self, enable_audit=False):
            super().__init__(enable_audit=enable_audit)

        def get_metadata(self) -> SkillMetadata:
            return SkillMetadata(
                name="no-validation",
                description="No validation",
                category="test",
                parameters=[],
                examples=[],
                validate_outputs=False,  # No validation
            )

        def execute(self, **kwargs):
            return {"success": True, "data": {}}

    skill = SkillNoValidation(enable_audit=True)
    result_json = skill.run(output_format="json")
    result = json.loads(result_json)

    assert result["success"] is True
    assert "_audit" not in result


def test_skill_audit_failure_included_in_result():
    """Test that audit failures are included in result."""
    with TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "output.tsv"
        output_file.write_text("wrong_col\n1\n")  # Wrong columns

        skill = AuditTestSkill(enable_audit=True)

        # Mock the auditor to return failure
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "FAIL",
            "message": "Schema validation failed",
        }
        skill._auditor = mock_auditor

        result_json = skill.run(output_format="json", output_file=output_file)
        result = json.loads(result_json)

        assert result["success"] is True  # Skill execution succeeded
        assert "_audit" in result
        assert result["_audit"]["verdict"] == "FAIL"
