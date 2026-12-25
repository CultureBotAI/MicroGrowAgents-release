"""
Tests for document-skill meta-skill.
"""

import pytest
import tempfile

from microgrowagents.skills.meta.document_skill import DocumentSkillSkill
from microgrowagents.skills.meta.create_skill import CreateSkillSkill


def test_document_skill_initialization():
    """Test document-skill can be initialized."""
    skill = DocumentSkillSkill()
    assert skill is not None


def test_document_skill_metadata():
    """Test document-skill metadata is complete."""
    skill = DocumentSkillSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "document-skill"
    assert metadata.description
    assert metadata.category == "meta"
    assert len(metadata.parameters) > 0
    assert metadata.examples


def test_to_class_name():
    """Test skill name to class name conversion."""
    skill = DocumentSkillSkill()

    assert skill._to_class_name("predict-concentration") == "PredictConcentrationSkill"
    assert skill._to_class_name("analyze-pathway") == "AnalyzePathwaySkill"
    assert skill._to_class_name("simple") == "SimpleSkill"


def test_document_skill_nonexistent():
    """Test documenting nonexistent skill."""
    skill = DocumentSkillSkill()

    result = skill.execute(skill_name="nonexistent-skill")

    assert result["success"] is False
    assert "not found" in result["error"].lower()


def test_generate_documentation():
    """Test documentation generation."""
    skill = DocumentSkillSkill()

    # Generate documentation for CreateSkillSkill
    from microgrowagents.skills.base_skill import SkillMetadata, SkillParameter

    metadata = SkillMetadata(
        name="test-skill",
        description="A test skill",
        category="meta",
        parameters=[
            SkillParameter(
                name="param1",
                type="str",
                description="Test parameter",
                required=True,
            )
        ],
        examples=["test-skill param1=value"],
        triggers=["test trigger"],
        dependencies=["other-skill"],
    )

    doc = skill._generate_documentation(
        skill_name="test-skill",
        metadata=metadata,
        skill_class=CreateSkillSkill,
    )

    # Check documentation contains key sections
    assert "# Skill: test-skill" in doc
    assert "## Category" in doc
    assert "## Description" in doc
    assert "## Parameters" in doc
    assert "## Examples" in doc
    assert "## Auto-Activation Triggers" in doc
    assert "## Dependencies" in doc


def test_document_skill_output_path():
    """Test custom output path."""
    with tempfile.TemporaryDirectory():
        # Skip this test - requires skill to be discoverable
        pytest.skip("Requires skill to be discoverable on filesystem")


def test_documentation_contains_metadata():
    """Test generated documentation contains metadata."""
    skill = DocumentSkillSkill()

    from microgrowagents.skills.base_skill import SkillMetadata

    metadata = SkillMetadata(
        name="example-skill",
        description="Example description",
        category="core/test",
        parameters=[],
        examples=[],
        supports_parallel=True,
        requires_database=False,
        requires_internet=True,
    )

    doc = skill._generate_documentation(
        skill_name="example-skill",
        metadata=metadata,
        skill_class=CreateSkillSkill,
    )

    # Check requirements section
    assert "Database: No" in doc
    assert "Internet: Yes" in doc
    # Reworded 2026-08-04 (#213): "Parallel Execution: Supported" reads as a claim that
    # the skill parallelises its own work. The flag means only that it is safe to run
    # concurrently WITH OTHER SKILLS, which is what the rendered line must now say.
    assert "Safe to run concurrently with other skills: Yes" in doc
    assert "Parallel Execution" not in doc


def test_documentation_parameter_table():
    """Test parameter table generation."""
    skill = DocumentSkillSkill()

    from microgrowagents.skills.base_skill import SkillMetadata, SkillParameter

    metadata = SkillMetadata(
        name="param-test",
        description="Test",
        category="meta",
        parameters=[
            SkillParameter(
                name="required_param",
                type="str",
                description="Required parameter",
                required=True,
            ),
            SkillParameter(
                name="optional_param",
                type="int",
                description="Optional parameter",
                required=False,
                default=42,
            ),
        ],
        examples=[],
    )

    doc = skill._generate_documentation(
        skill_name="param-test",
        metadata=metadata,
        skill_class=CreateSkillSkill,
    )

    # Check parameter table
    assert "| required_param | str | Yes |" in doc
    assert "| optional_param | int | No | 42 |" in doc
