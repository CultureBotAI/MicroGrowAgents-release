"""
Tests for SkillRegistry.
"""

from microgrowagents.skills.registry import SkillRegistry, get_global_registry
from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class MockSkill(BaseSkill):
    """Mock skill for testing."""

    def get_metadata(self) -> SkillMetadata:
        return SkillMetadata(
            name="mock-skill",
            description="A mock skill for testing",
            category="core/test",
            parameters=[
                SkillParameter(
                    name="param1",
                    type="str",
                    description="Test parameter",
                    required=True,
                )
            ],
            examples=["mock-skill param1"],
            supports_parallel=True,
            triggers=["mock test", "test skill"],
            dependencies=["other-skill"],
        )

    def execute(self, **kwargs):
        return {"success": True, "data": kwargs}


def test_registry_initialization():
    """Test registry can be initialized."""
    registry = SkillRegistry()
    assert registry is not None
    assert len(registry.get_all_skills()) == 0


def test_register_skill():
    """Test registering a skill."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    assert "mock-skill" in registry.get_all_skills()
    assert registry.get_skill("mock-skill") == MockSkill


def test_get_metadata():
    """Test retrieving skill metadata."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    metadata = registry.get_metadata("mock-skill")
    assert metadata is not None
    assert metadata.name == "mock-skill"
    assert metadata.category == "core/test"


def test_find_by_category():
    """Test finding skills by category."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    # Exact match
    skills = registry.find_by_category("core/test")
    assert "mock-skill" in skills

    # Prefix match
    skills = registry.find_by_category("core")
    assert "mock-skill" in skills


def test_find_by_trigger():
    """Test finding skills by trigger."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    skills = registry.find_by_trigger("I want to mock test something")
    assert "mock-skill" in skills

    skills = registry.find_by_trigger("run test skill")
    assert "mock-skill" in skills

    skills = registry.find_by_trigger("unrelated query")
    assert "mock-skill" not in skills


def test_get_dependencies():
    """Test getting skill dependencies."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    deps = registry.get_dependencies("mock-skill")
    assert "other-skill" in deps


def test_validate_all():
    """Test validation of all skills."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    errors = registry.validate_all()
    # MockSkill should have an error for missing dependency
    assert "mock-skill" in errors
    assert any("Missing dependency: other-skill" in err for err in errors["mock-skill"])


def test_get_stats():
    """Test getting registry statistics."""
    registry = SkillRegistry()
    registry.register_skill(MockSkill)

    stats = registry.get_stats()
    assert stats["total_skills"] == 1
    assert stats["categories"] >= 1
    assert stats["triggers"] >= 2
    assert stats["skills_with_dependencies"] == 1


def test_global_registry():
    """Test global registry singleton."""
    registry1 = get_global_registry()
    registry2 = get_global_registry()

    assert registry1 is registry2
    assert isinstance(registry1, SkillRegistry)
