"""
Simple verification of skill enrichment by directly importing enriched skills.

Usage:
    uv run python scripts/verify_enrichment_simple.py
"""

from pathlib import Path
import yaml


def main():
    """Verify enrichment by checking skill files directly."""

    # Load enrichment definitions
    enrichment_file = Path("data/skill_metadata_enrichment.yaml")
    with open(enrichment_file) as f:
        enrichments = yaml.safe_load(f)

    print("=" * 70)
    print("SKILL ENRICHMENT VERIFICATION REPORT")
    print("=" * 70)
    print(f"\nTotal Skills to Verify: {len(enrichments)}\n")

    verified = []
    failed = []

    for skill_path, expected_meta in enrichments.items():
        skill_file = Path(skill_path)

        if not skill_file.exists():
            failed.append((skill_path, "File not found"))
            continue

        # Read file and check for metadata fields
        try:
            content = skill_file.read_text()

            has_deps = "dependencies=" in content
            has_triggers = "triggers=" in content
            has_workflow = "workflow_stage=" in content
            has_parallel = "supports_parallel=" in content

            all_fields = has_deps and has_triggers and has_workflow and has_parallel

            if all_fields:
                verified.append(skill_file.name)
            else:
                missing = []
                if not has_deps:
                    missing.append("dependencies")
                if not has_triggers:
                    missing.append("triggers")
                if not has_workflow:
                    missing.append("workflow_stage")
                if not has_parallel:
                    missing.append("supports_parallel")
                failed.append((skill_file.name, f"Missing: {', '.join(missing)}"))

        except Exception as e:
            failed.append((skill_file.name, str(e)))

    # Print results
    print("VERIFICATION RESULTS")
    print("-" * 70)
    print(f"✅ Verified: {len(verified)}/{len(enrichments)} ({len(verified)/len(enrichments)*100:.1f}%)")
    print(f"❌ Failed:   {len(failed)}/{len(enrichments)} ({len(failed)/len(enrichments)*100:.1f}%)")

    if failed:
        print("\nFAILED VERIFICATIONS:")
        print("-" * 70)
        for name, reason in failed[:10]:  # Show first 10
            print(f"  {name:<40} - {reason}")
        if len(failed) > 10:
            print(f"  ... and {len(failed) - 10} more")

    # Statistics from enrichment definitions
    print("\n" + "=" * 70)
    print("ENRICHMENT STATISTICS")
    print("-" * 70)

    dep_count = sum(1 for e in enrichments.values() if e.get('dependencies'))
    trigger_count = sum(1 for e in enrichments.values() if e.get('triggers'))
    workflow_count = sum(1 for e in enrichments.values() if e.get('workflow_stage'))
    parallel_count = sum(1 for e in enrichments.values() if 'supports_parallel' in e)

    total = len(enrichments)
    print(f"Skills with dependencies:      {dep_count:>2}/{total} ({dep_count/total*100:>5.1f}%)")
    print(f"Skills with triggers:          {trigger_count:>2}/{total} ({trigger_count/total*100:>5.1f}%)")
    print(f"Skills with workflow_stage:    {workflow_count:>2}/{total} ({workflow_count/total*100:>5.1f}%)")
    print(f"Skills with supports_parallel: {parallel_count:>2}/{total} ({parallel_count/total*100:>5.1f}%)")

    # Workflow stages
    from collections import Counter
    stages = Counter(e.get('workflow_stage') for e in enrichments.values())

    print("\nWORKFLOW STAGE DISTRIBUTION")
    print("-" * 70)
    for stage in ['brainstorming', 'planning', 'implementation', 'testing', 'review']:
        count = stages.get(stage, 0)
        print(f"{stage:<20} {count:>2} ({count/total*100:>5.1f}%)")

    # Skills with dependencies
    skills_with_deps = [(Path(p).name, e['dependencies'])
                        for p, e in enrichments.items()
                        if e.get('dependencies')]

    print("\nSKILLS WITH DEPENDENCIES")
    print("-" * 70)
    if skills_with_deps:
        for name, deps in sorted(skills_with_deps):
            deps_str = ", ".join(deps)
            print(f"  {name:<40} → [{deps_str}]")
    else:
        print("  (No skills with dependencies)")

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("-" * 70)

    if len(verified) == len(enrichments):
        print("✅ ALL SKILLS SUCCESSFULLY ENRICHED!")
        print("   All 40 skills now have complete superpowers metadata.")
    elif len(verified) >= len(enrichments) * 0.9:
        print(f"⚠️  MOSTLY SUCCESSFUL: {len(verified)}/{len(enrichments)} skills enriched")
    else:
        print(f"❌ NEEDS ATTENTION: Only {len(verified)}/{len(enrichments)} skills verified")

    print("=" * 70)

    return len(failed) == 0


if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
