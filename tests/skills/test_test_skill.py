"""
Tests for test-skill meta-skill.
"""


from microgrowagents.skills.meta.test_skill import TestSkillSkill


def test_test_skill_initialization():
    """Test test-skill can be initialized."""
    skill = TestSkillSkill()
    assert skill is not None


def test_test_skill_metadata():
    """Test test-skill metadata is complete."""
    skill = TestSkillSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "test-skill"
    assert metadata.description
    assert metadata.category == "meta"
    assert len(metadata.parameters) > 0
    assert metadata.examples


def test_test_skill_nonexistent():
    """Test testing nonexistent skill."""
    skill = TestSkillSkill()

    result = skill.execute(skill_name="nonexistent-skill", test_types=["docs"])

    # Should fail gracefully
    assert "data" in result
    assert "test_results" in result["data"]


def test_check_docs_missing():
    """Test documentation check for missing file."""
    skill = TestSkillSkill()

    result = skill._check_docs("nonexistent-skill")

    assert result["passed"] is False
    assert "not found" in result["message"].lower()


def test_test_types_parameter():
    """Test different test types."""
    skill = TestSkillSkill()

    # Test with specific test types
    result = skill.execute(
        skill_name="nonexistent-skill",
        test_types=["docs"],
    )

    assert "test_results" in result["data"]
    assert "docs" in result["data"]["test_results"]


def test_verbose_parameter():
    """Test verbose parameter."""
    skill = TestSkillSkill()

    result = skill.execute(
        skill_name="nonexistent-skill",
        test_types=["docs"],
        verbose=True,
    )

    assert result["metadata"]["verbose"] is True


def test_summary_structure():
    """Test result summary structure."""
    skill = TestSkillSkill()

    result = skill.execute(
        skill_name="nonexistent-skill",
        test_types=["docs"],
    )

    assert "summary" in result["data"]
    assert "total_checks" in result["data"]["summary"]
    assert "passed_checks" in result["data"]["summary"]
    assert "failed_checks" in result["data"]["summary"]
