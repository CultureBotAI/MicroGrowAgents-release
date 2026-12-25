"""
Tests for create-skill meta-skill.
"""

import pytest
from pathlib import Path

from microgrowagents.skills.meta.create_skill import CreateSkillSkill


@pytest.fixture
def temp_skill_dirs(tmp_path):
    """Create temporary directories for skill creation."""
    skill_dir = tmp_path / "src" / "microgrowagents" / "skills" / "core" / "test"
    test_dir = tmp_path / "tests" / "skills"
    doc_dir = tmp_path / ".claude" / "skills"

    skill_dir.mkdir(parents=True)
    test_dir.mkdir(parents=True)
    doc_dir.mkdir(parents=True)

    # Change working directory to tmp_path for tests
    import os

    original_dir = os.getcwd()
    os.chdir(tmp_path)

    yield {
        "skill_dir": skill_dir,
        "test_dir": test_dir,
        "doc_dir": doc_dir,
        "tmp_path": tmp_path,
    }

    # Restore original directory
    os.chdir(original_dir)


def test_create_skill_initialization():
    """Test create-skill can be initialized."""
    skill = CreateSkillSkill()
    assert skill is not None


def test_create_skill_metadata():
    """Test create-skill metadata is complete."""
    skill = CreateSkillSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "create-skill"
    assert metadata.description
    assert metadata.category == "meta"
    assert len(metadata.parameters) > 0
    assert metadata.examples


def test_to_class_name():
    """Test skill name to class name conversion."""
    skill = CreateSkillSkill()

    assert skill._to_class_name("predict-concentration") == "PredictConcentrationSkill"
    assert skill._to_class_name("analyze-pathway") == "AnalyzePathwaySkill"
    assert skill._to_class_name("simple") == "SimpleSkill"


def test_create_skill_execute_basic(temp_skill_dirs):
    """Test basic skill creation."""
    skill = CreateSkillSkill()

    result = skill.execute(
        skill_name="test-skill",
        description="A test skill",
        category="core/test",
    )

    assert result["success"] is True
    assert result["data"]["skill_name"] == "test-skill"
    assert result["data"]["class_name"] == "TestSkillSkill"
    assert len(result["data"]["created_files"]) == 3

    # Check files were created
    skill_file = Path("src/microgrowagents/skills/core/test/test_skill.py")
    test_file = Path("tests/skills/test_test_skill.py")
    doc_file = Path(".claude/skills/test-skill.md")

    assert skill_file.exists()
    assert test_file.exists()
    assert doc_file.exists()

    # Check skill file contains class
    skill_content = skill_file.read_text()
    assert "class TestSkillSkill(BaseSkill):" in skill_content
    assert "A test skill" in skill_content


def test_create_skill_with_parameters(temp_skill_dirs):
    """Test skill creation with parameters."""
    skill = CreateSkillSkill()

    result = skill.execute(
        skill_name="param-skill",
        description="Skill with parameters",
        category="core/test",
        parameters=[
            {
                "name": "query",
                "type": "str",
                "description": "Query string",
                "required": True,
            },
            {
                "name": "limit",
                "type": "int",
                "description": "Result limit",
                "required": False,
                "default": 10,
            },
        ],
    )

    assert result["success"] is True

    # Check skill file contains parameters
    skill_file = Path("src/microgrowagents/skills/core/test/param_skill.py")
    skill_content = skill_file.read_text()

    assert 'name="query"' in skill_content
    assert 'name="limit"' in skill_content
    assert "query: str" in skill_content
    assert "limit: int = 10" in skill_content


def test_create_skill_invalid_name():
    """Test skill creation with invalid name."""
    skill = CreateSkillSkill()

    result = skill.execute(
        skill_name="Invalid_Name",  # Should be kebab-case
        description="Test skill",
        category="core/test",
    )

    assert result["success"] is False
    assert "kebab-case" in result["error"]


def test_create_skill_already_exists(temp_skill_dirs):
    """Test creating skill that already exists."""
    skill = CreateSkillSkill()

    # Create skill first time
    result1 = skill.execute(
        skill_name="existing-skill",
        description="First creation",
        category="core/test",
    )
    assert result1["success"] is True

    # Try to create again
    result2 = skill.execute(
        skill_name="existing-skill",
        description="Second creation",
        category="core/test",
    )
    assert result2["success"] is False
    assert "already exists" in result2["error"]


def test_create_skill_parallel_support(temp_skill_dirs):
    """Test skill creation with parallel support."""
    skill = CreateSkillSkill()

    result = skill.execute(
        skill_name="parallel-skill",
        description="Parallel skill",
        category="core/test",
        supports_parallel=True,
    )

    assert result["success"] is True

    # Check skill file has supports_parallel=True
    skill_file = Path("src/microgrowagents/skills/core/test/parallel_skill.py")
    skill_content = skill_file.read_text()

    assert "supports_parallel=True" in skill_content


def test_create_skill_doctests():
    """Run doctests for create-skill."""
    import doctest
    import microgrowagents.skills.meta.create_skill

    results = doctest.testmod(microgrowagents.skills.meta.create_skill)
    assert results.failed == 0, f"{results.failed} doctests failed"
