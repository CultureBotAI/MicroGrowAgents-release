"""
Tests for systematic-debugging skill.
"""

from microgrowagents.skills.development.systematic_debugging import SystematicDebuggingSkill


def test_systematic_debugging_initialization():
    """Test skill can be initialized."""
    skill = SystematicDebuggingSkill()
    assert skill is not None


def test_systematic_debugging_metadata():
    """Test skill metadata is complete."""
    skill = SystematicDebuggingSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "systematic-debugging"
    assert metadata.category == "development"
    assert len(metadata.parameters) > 0


def test_all_phases():
    """Test running all debugging phases."""
    skill = SystematicDebuggingSkill()
    result = skill.execute(
        error_description="Test error",
        phase="all",
    )

    assert result["success"] is True
    assert "phases" in result["data"]
    assert "reproduce" in result["data"]["phases"]
    assert "isolate" in result["data"]["phases"]
    assert "diagnose" in result["data"]["phases"]
    assert "verify" in result["data"]["phases"]


def test_single_phase():
    """Test running a single phase."""
    skill = SystematicDebuggingSkill()
    result = skill.execute(
        error_description="Test error",
        phase="diagnose",
    )

    assert result["success"] is True
    assert "diagnose" in result["data"]["phases"]
    assert len(result["data"]["phases"]) == 1


def test_recommendations():
    """Test recommendations are generated."""
    skill = SystematicDebuggingSkill()
    result = skill.execute(
        error_description="Test error",
        phase="all",
    )

    assert "recommendations" in result["data"]
    assert len(result["data"]["recommendations"]) > 0
