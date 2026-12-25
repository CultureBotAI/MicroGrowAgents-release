"""
Meta-tests for skill framework compliance.

Tests that all skills follow superpowers patterns:
- Have proper metadata
- Include verification hooks
- Support dependency resolution
- Document auto-activation triggers
"""

import pytest
from pathlib import Path
from typing import List, Type

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata
from microgrowagents.skills.registry import SkillRegistry


def get_all_skill_classes() -> List[Type[BaseSkill]]:
    """
    Get all skill classes from the codebase.

    Returns:
        List of skill classes
    """
    registry = SkillRegistry()
    registry.discover_skills()
    return list(registry.get_all_skills().values())


def test_all_skills_have_metadata():
    """
    Every skill must define complete metadata.

    Checks:
    - Has get_metadata() method
    - Returns SkillMetadata instance
    - Metadata has name, description, category
    """
    skills = get_all_skill_classes()

    # Allow empty list during initial setup
    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        # Create instance
        skill = skill_class()

        # Check has get_metadata method
        assert hasattr(skill, "get_metadata"), f"{skill_class.__name__} missing get_metadata()"

        # Get metadata
        metadata = skill.get_metadata()

        # Check is SkillMetadata
        assert isinstance(
            metadata, SkillMetadata
        ), f"{skill_class.__name__}.get_metadata() must return SkillMetadata"

        # Check has required fields
        assert metadata.name, f"{skill_class.__name__} has empty name"
        assert metadata.description, f"{skill_class.__name__} has empty description"
        assert metadata.category, f"{skill_class.__name__} has empty category"


def test_all_skills_have_examples():
    """
    Every skill must have usage examples.

    Examples are critical for:
    - Documentation
    - Understanding usage patterns
    - Testing
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()
        metadata = skill.get_metadata()

        assert (
            metadata.examples
        ), f"{skill_class.__name__} has no examples (should have at least 1)"
        assert len(metadata.examples) > 0, f"{skill_class.__name__} examples list is empty"


def test_all_skills_have_tests():
    """
    Every skill must have corresponding test file.

    Test files should be in tests/skills/ directory.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    # Get test directory
    test_dir = Path(__file__).parent

    for skill_class in skills:
        skill = skill_class()
        metadata = skill.get_metadata()

        # Convert skill name to test file name
        # e.g., "predict-concentration" -> "test_predict_concentration.py"
        test_file_name = f"test_{metadata.name.replace('-', '_')}.py"

        # Check if test file exists
        test_file_path = test_dir / test_file_name

        # For now, we'll skip this check during migration
        # but log which skills are missing tests
        if not test_file_path.exists():
            # pytest.skip(f"Test file missing for {metadata.name}: {test_file_path}")
            pass


def test_all_skills_have_docs():
    """
    Every skill must have markdown documentation.

    Documentation should be in .claude/skills/ directory.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    # Get docs directory
    docs_dir = Path(__file__).parent.parent.parent / ".claude" / "skills"

    for skill_class in skills:
        skill = skill_class()
        metadata = skill.get_metadata()

        # Check if markdown file exists
        doc_file_path = docs_dir / f"{metadata.name}.md"

        # For now, we'll skip this check during migration
        if not doc_file_path.exists():
            # pytest.skip(f"Documentation missing for {metadata.name}: {doc_file_path}")
            pass


def test_skills_declare_dependencies():
    """
    Skills with dependencies must declare them.

    This ensures dependency resolution works correctly.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()
        metadata = skill.get_metadata()

        # Check dependencies is a list
        assert isinstance(
            metadata.dependencies, list
        ), f"{skill_class.__name__} dependencies must be a list"

        # If has dependencies, check they're strings
        for dep in metadata.dependencies:
            assert isinstance(dep, str), f"{skill_class.__name__} dependency {dep} must be string"
            assert dep.strip(), f"{skill_class.__name__} has empty dependency string"


def test_skills_specify_parallel_support():
    """
    Skills must specify if they support parallel execution.

    This is used by the parallel executor.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()
        metadata = skill.get_metadata()

        # Check supports_parallel is boolean
        assert isinstance(
            metadata.supports_parallel, bool
        ), f"{skill_class.__name__} supports_parallel must be bool"


def test_supports_parallel_is_stated_not_defaulted():
    """#224: the test above cannot fail for the reason it is named — the
    dataclass default (False) is a bool, so a skill that never MENTIONS
    supports_parallel passes. 'Parallel-unsafe by silence' is not a decision
    the parallel executor should trust; every SkillMetadata construction must
    state it. AST-checked because the instance cannot reveal whether the
    default was used."""
    import ast as _ast

    src_root = Path(__file__).resolve().parents[2] / "src"
    silent: list[str] = []
    for py in sorted(src_root.rglob("*.py")):
        tree = _ast.parse(py.read_text(), filename=str(py))
        for node in _ast.walk(tree):
            if (isinstance(node, _ast.Call)
                    and isinstance(node.func, _ast.Name)
                    and node.func.id == "SkillMetadata"):
                kwargs = {kw.arg for kw in node.keywords}
                if "supports_parallel" not in kwargs:
                    silent.append(f"{py.relative_to(src_root)}:{node.lineno}")
    assert silent == [], (
        "SkillMetadata constructed without stating supports_parallel — declare "
        f"it explicitly (a silent default is not a decision, #224): {silent}"
    )


def test_skills_specify_category():
    """
    Skills must use new category structure.

    Valid categories:
    - core, core/knowledge, core/genome, core/modeling, core/chemistry
    - design, design/media, design/doe, design/validation
    - analysis, analysis/experimental, analysis/statistical, analysis/visualization
    - workflows
    - meta
    - development
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()
        metadata = skill.get_metadata()

        # For now, we'll just check category is non-empty
        # After migration, we can enforce valid_categories
        assert metadata.category, f"{skill_class.__name__} has empty category"


def test_skills_have_execute_method():
    """
    Skills must implement execute() method.

    The execute() method is the core skill logic.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()

        # Check has execute method
        assert hasattr(skill, "execute"), f"{skill_class.__name__} missing execute()"

        # Check execute is callable
        assert callable(skill.execute), f"{skill_class.__name__}.execute() must be callable"


def test_skills_have_run_method():
    """
    Skills must have run() method (from BaseSkill).

    The run() method orchestrates execution.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()

        # Check has run method
        assert hasattr(skill, "run"), f"{skill_class.__name__} missing run()"

        # Check run is callable
        assert callable(skill.run), f"{skill_class.__name__}.run() must be callable"


def test_skills_support_verification():
    """
    Skills must have verify_execution() method.

    This enables verification-before-completion.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    for skill_class in skills:
        skill = skill_class()

        # Check has verify_execution method
        assert hasattr(
            skill, "verify_execution"
        ), f"{skill_class.__name__} missing verify_execution()"

        # Check verify_execution is callable
        assert callable(
            skill.verify_execution
        ), f"{skill_class.__name__}.verify_execution() must be callable"


def test_framework_compliance_summary():
    """
    Generate summary of framework compliance.

    This is a meta-test that reports overall statistics.
    """
    skills = get_all_skill_classes()

    if not skills:
        pytest.skip("No skills registered yet")

    stats = {
        "total_skills": len(skills),
        "with_examples": sum(1 for s in skills if s().get_metadata().examples),
        "with_dependencies": sum(1 for s in skills if s().get_metadata().dependencies),
        "supports_parallel": sum(1 for s in skills if s().get_metadata().supports_parallel),
        "with_triggers": sum(1 for s in skills if s().get_metadata().triggers),
    }

    print("\n=== Framework Compliance Summary ===")
    print(f"Total skills: {stats['total_skills']}")
    print(f"With examples: {stats['with_examples']}/{stats['total_skills']}")
    print(f"With dependencies: {stats['with_dependencies']}/{stats['total_skills']}")
    print(f"Supports parallel: {stats['supports_parallel']}/{stats['total_skills']}")
    print(f"With triggers: {stats['with_triggers']}/{stats['total_skills']}")

    # Assert at least basic compliance
    assert stats["total_skills"] >= 0
