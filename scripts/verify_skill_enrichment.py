"""
Verify skill enrichment results.

Generates a report showing adoption rates of superpowers metadata fields.

Usage:
    uv run python scripts/verify_skill_enrichment.py
"""

from collections import Counter
from microgrowagents.skills.registry import get_global_registry


def main():
    """Generate enrichment verification report."""
    registry = get_global_registry()
    all_skills = registry.get_all_skills()

    print("=" * 70)
    print("SKILL ENRICHMENT VERIFICATION REPORT")
    print("=" * 70)
    print(f"\nTotal Skills in Registry: {len(all_skills)}\n")

    # Count metadata field adoption
    workflow_stages = Counter()
    has_dependencies = 0
    has_triggers = 0
    has_workflow_stage = 0
    has_supports_parallel = 0
    skills_with_deps = []

    for skill_name, skill_class in all_skills.items():
        try:
            skill = skill_class()
            metadata = skill.get_metadata()

            # Check dependencies
            if metadata.dependencies:
                has_dependencies += 1
                skills_with_deps.append((skill_name, metadata.dependencies))

            # Check triggers
            if metadata.triggers:
                has_triggers += 1

            # Check workflow_stage
            if metadata.workflow_stage:
                has_workflow_stage += 1
                workflow_stages[metadata.workflow_stage] += 1

            # Check supports_parallel
            if hasattr(metadata, 'supports_parallel') and metadata.supports_parallel is not None:
                has_supports_parallel += 1

        except Exception as e:
            print(f"⚠️  Error loading {skill_name}: {e}")

    total = len(all_skills)

    # Print adoption rates
    print("METADATA FIELD ADOPTION RATES")
    print("-" * 70)
    print(f"{'Field':<25} {'Adopted':<15} {'Rate':<10}")
    print("-" * 70)
    print(f"{'dependencies':<25} {has_dependencies:>3}/{total:<8} {has_dependencies/total*100:>6.1f}%")
    print(f"{'triggers':<25} {has_triggers:>3}/{total:<8} {has_triggers/total*100:>6.1f}%")
    print(f"{'workflow_stage':<25} {has_workflow_stage:>3}/{total:<8} {has_workflow_stage/total*100:>6.1f}%")
    print(f"{'supports_parallel':<25} {has_supports_parallel:>3}/{total:<8} {has_supports_parallel/total*100:>6.1f}%")

    # Print workflow stage distribution
    print("\n" + "=" * 70)
    print("WORKFLOW STAGE DISTRIBUTION")
    print("-" * 70)
    print(f"{'Stage':<25} {'Count':<10}")
    print("-" * 70)
    for stage in ['brainstorming', 'planning', 'implementation', 'testing', 'review']:
        count = workflow_stages.get(stage, 0)
        print(f"{stage:<25} {count:>3} ({count/total*100:>5.1f}%)")

    # Print skills with dependencies
    print("\n" + "=" * 70)
    print("SKILLS WITH DEPENDENCIES")
    print("-" * 70)
    if skills_with_deps:
        for skill_name, deps in sorted(skills_with_deps):
            deps_str = ", ".join(deps)
            print(f"  {skill_name:<35} → [{deps_str}]")
    else:
        print("  (No skills with dependencies)")

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("-" * 70)
    avg_adoption = (has_dependencies + has_triggers + has_workflow_stage + has_supports_parallel) / (4 * total) * 100
    print(f"Average metadata field adoption: {avg_adoption:.1f}%")
    print(f"Skills with all 4 fields: {min(has_dependencies, has_triggers, has_workflow_stage, has_supports_parallel)}/{total}")

    if avg_adoption >= 75:
        print("\n✅ EXCELLENT: High metadata adoption enables advanced framework features")
    elif avg_adoption >= 50:
        print("\n⚠️  GOOD: Moderate adoption, but room for improvement")
    else:
        print("\n❌ NEEDS IMPROVEMENT: Low adoption limits framework capabilities")

    print("=" * 70)


if __name__ == "__main__":
    main()
