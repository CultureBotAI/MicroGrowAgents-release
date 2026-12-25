"""
Tests for validate-skill meta-skill.
"""

import pytest

from microgrowagents.skills.meta.validate_skill import ValidateSkillSkill
from microgrowagents.skills.meta.create_skill import CreateSkillSkill


def test_validate_skill_initialization():
    """Test validate-skill can be initialized."""
    skill = ValidateSkillSkill()
    assert skill is not None


def test_validate_skill_metadata():
    """Test validate-skill metadata is complete."""
    skill = ValidateSkillSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "validate-skill"
    assert metadata.description
    assert metadata.category == "meta"
    assert len(metadata.parameters) > 0
    assert metadata.examples


def test_validate_skill_nonexistent():
    """Test validating nonexistent skill."""
    skill = ValidateSkillSkill()

    result = skill.execute(skill_name="nonexistent-skill")

    assert result["success"] is False
    assert "not found" in result["error"].lower()


def test_validate_create_skill():
    """Test validating the create-skill meta-skill itself."""
    # Skip this test for now - it requires the skill to be discoverable on filesystem
    # which happens after installation
    pytest.skip("Requires skill to be discoverable on filesystem")


def test_validate_skill_strict_mode():
    """Test strict validation mode."""
    pytest.skip("Requires skill to be discoverable on filesystem")


def test_check_metadata():
    """Test metadata validation."""
    skill = ValidateSkillSkill()

    # CreateSkillSkill has complete metadata
    errors = skill._check_metadata(CreateSkillSkill)

    # Should have no errors
    assert len(errors) == 0


def test_check_execute_method():
    """Test execute method validation."""
    skill = ValidateSkillSkill()

    # CreateSkillSkill has execute method
    errors = skill._check_execute_method(CreateSkillSkill)

    # Should have no errors
    assert len(errors) == 0


def test_check_type_hints():
    """Test type hints validation."""
    skill = ValidateSkillSkill()

    # CreateSkillSkill has type hints
    errors = skill._check_type_hints(CreateSkillSkill)

    # Should have no errors
    assert len(errors) == 0


def test_check_docstrings():
    """Test docstring validation."""
    skill = ValidateSkillSkill()

    # CreateSkillSkill has docstrings
    errors = skill._check_docstrings(CreateSkillSkill)

    # Should have no errors
    assert len(errors) == 0


def test_validation_summary():
    """Test validation summary structure."""
    pytest.skip("Requires skill to be discoverable on filesystem")


def test_validation_results_structure():
    """Test validation results structure."""
    pytest.skip("Requires skill to be discoverable on filesystem")
