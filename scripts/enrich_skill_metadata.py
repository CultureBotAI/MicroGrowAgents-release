"""
Enrich migrated skills with superpowers metadata.

Reads metadata enrichment definitions from YAML and updates skill files
with dependencies, triggers, workflow_stage, and supports_parallel fields.

Usage:
    uv run python scripts/enrich_skill_metadata.py --dry-run  # Preview changes
    uv run python scripts/enrich_skill_metadata.py            # Apply changes
    uv run python scripts/enrich_skill_metadata.py --skill src/path/to/skill.py  # Single skill
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


class SkillMetadataEnricher:
    """Enrich skill files with superpowers metadata."""

    def __init__(self, enrichment_file: Path, dry_run: bool = False):
        """
        Initialize enricher.

        Args:
            enrichment_file: Path to YAML enrichment definitions
            dry_run: If True, preview changes without writing
        """
        self.enrichment_file = enrichment_file
        self.dry_run = dry_run
        self.enrichments = self._load_enrichments()

    def _load_enrichments(self) -> Dict[str, Dict[str, Any]]:
        """Load enrichment definitions from YAML."""
        with open(self.enrichment_file) as f:
            return yaml.safe_load(f)

    def enrich_skill(self, skill_file: Path) -> bool:
        """
        Enrich a single skill file with metadata.

        Args:
            skill_file: Path to skill file

        Returns:
            True if enrichment succeeded, False otherwise
        """
        # Get enrichment definition
        skill_path_str = str(skill_file)
        enrichment = self.enrichments.get(skill_path_str)

        if not enrichment:
            print(f"❌ No enrichment definition for {skill_file}")
            return False

        # Read current file
        try:
            content = skill_file.read_text()
        except Exception as e:
            print(f"❌ Failed to read {skill_file}: {e}")
            return False

        # Extract metadata
        dependencies = enrichment.get("dependencies", [])
        triggers = enrichment.get("triggers", [])
        workflow_stage = enrichment.get("workflow_stage", "implementation")
        supports_parallel = enrichment.get("supports_parallel", False)

        # Update metadata section
        new_content = self._update_metadata(
            content,
            dependencies=dependencies,
            triggers=triggers,
            workflow_stage=workflow_stage,
            supports_parallel=supports_parallel,
        )

        if new_content == content:
            print(f"⚠️  No changes needed for {skill_file.name}")
            return True

        # Preview or write changes
        if self.dry_run:
            print(f"\n📝 Preview changes for {skill_file.name}:")
            print(f"   Dependencies: {dependencies}")
            print(f"   Triggers: {triggers}")
            print(f"   Workflow Stage: {workflow_stage}")
            print(f"   Supports Parallel: {supports_parallel}")
            return True
        else:
            try:
                skill_file.write_text(new_content)
                print(f"✅ Enriched {skill_file.name}")
                print(f"   Dependencies: {dependencies}")
                print(f"   Triggers: {triggers}")
                print(f"   Workflow Stage: {workflow_stage}")
                print(f"   Supports Parallel: {supports_parallel}")
                return True
            except Exception as e:
                print(f"❌ Failed to write {skill_file}: {e}")
                return False

    def _update_metadata(
        self,
        content: str,
        dependencies: List[str],
        triggers: List[str],
        workflow_stage: str,
        supports_parallel: bool,
    ) -> str:
        """
        Update SkillMetadata section in skill file.

        Args:
            content: Current file content
            dependencies: Dependency skill names
            triggers: Trigger phrases
            workflow_stage: Workflow stage
            supports_parallel: Parallel execution support

        Returns:
            Updated file content
        """
        # Find SkillMetadata( ... ) closing paren
        # Need to match balanced parentheses
        pattern = r"(return SkillMetadata\s*\()(.*?)(\))"

        def count_parens(text):
            """Count unmatched opening parentheses."""
            return text.count('(') - text.count(')')

        def replace_metadata(match):
            prefix = match.group(1)
            metadata_block = match.group(2)
            suffix = match.group(3)

            # Check if each field already exists
            has_dependencies = "dependencies=" in metadata_block
            has_triggers = "triggers=" in metadata_block
            has_workflow_stage = "workflow_stage=" in metadata_block
            has_supports_parallel = "supports_parallel=" in metadata_block

            # Build additions
            additions = []

            if not has_dependencies and dependencies:
                deps_str = ",\n                ".join([f'"{d}"' for d in dependencies])
                additions.append(f"            dependencies=[\n                {deps_str},\n            ]")
            elif not has_dependencies:
                additions.append("            dependencies=[]")

            if not has_triggers and triggers:
                triggers_str = ",\n                ".join([f'"{t}"' for t in triggers])
                additions.append(f"            triggers=[\n                {triggers_str},\n            ]")
            elif not has_triggers:
                additions.append("            triggers=[]")

            if not has_workflow_stage:
                additions.append(f'            workflow_stage="{workflow_stage}"')

            if not has_supports_parallel:
                additions.append(f"            supports_parallel={str(supports_parallel)}")

            # Add fields before closing paren
            if additions:
                # Add comma and newline before additions if needed
                if not metadata_block.rstrip().endswith(","):
                    metadata_block += ","
                metadata_block += "\n" + ",\n".join(additions) + ",\n        "

            return prefix + metadata_block + suffix

        # Apply replacement with DOTALL to handle multi-line
        new_content = re.sub(pattern, replace_metadata, content, flags=re.DOTALL)

        return new_content

    def enrich_all(self, skill_files: Optional[List[Path]] = None) -> Dict[str, int]:
        """
        Enrich all skills from definitions.

        Args:
            skill_files: Optional list of specific skill files to enrich.
                        If None, enriches all skills in definitions.

        Returns:
            Dict with success/failure counts
        """
        if skill_files is None:
            skill_files = [Path(p) for p in self.enrichments.keys()]

        results = {"success": 0, "failed": 0, "skipped": 0}

        for skill_file in skill_files:
            if not skill_file.exists():
                print(f"⚠️  Skill file not found: {skill_file}")
                results["skipped"] += 1
                continue

            success = self.enrich_skill(skill_file)
            if success:
                results["success"] += 1
            else:
                results["failed"] += 1

        return results


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Enrich skill files with superpowers metadata"
    )
    parser.add_argument(
        "--enrichments",
        type=Path,
        default=Path("data/skill_metadata_enrichment.yaml"),
        help="Path to enrichment definitions YAML (default: data/skill_metadata_enrichment.yaml)",
    )
    parser.add_argument(
        "--skill",
        type=Path,
        help="Enrich a single skill file (default: enrich all)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without writing files",
    )
    parser.add_argument(
        "--category",
        type=str,
        help="Enrich only skills in a specific category (e.g., 'core/modeling')",
    )

    args = parser.parse_args()

    # Validate enrichment file
    if not args.enrichments.exists():
        print(f"❌ Enrichment file not found: {args.enrichments}")
        sys.exit(1)

    # Initialize enricher
    enricher = SkillMetadataEnricher(
        enrichment_file=args.enrichments,
        dry_run=args.dry_run,
    )

    print(f"{'🔍 DRY RUN MODE' if args.dry_run else '✨ ENRICHMENT MODE'}")
    print(f"📋 Loaded {len(enricher.enrichments)} enrichment definitions\n")

    # Enrich skills
    if args.skill:
        # Single skill
        results = {"success": 0, "failed": 0, "skipped": 0}
        success = enricher.enrich_skill(args.skill)
        if success:
            results["success"] += 1
        else:
            results["failed"] += 1
    elif args.category:
        # Category filter
        skill_files = [
            Path(p)
            for p in enricher.enrichments.keys()
            if args.category in p
        ]
        print(f"🎯 Filtering by category: {args.category}")
        print(f"📁 Found {len(skill_files)} skills in category\n")
        results = enricher.enrich_all(skill_files)
    else:
        # All skills
        results = enricher.enrich_all()

    # Print summary
    print("\n" + "=" * 60)
    print("📊 ENRICHMENT SUMMARY")
    print("=" * 60)
    print(f"✅ Success: {results['success']}")
    print(f"❌ Failed:  {results['failed']}")
    print(f"⚠️  Skipped: {results['skipped']}")
    print(f"📝 Total:   {sum(results.values())}")

    if args.dry_run:
        print("\n💡 Run without --dry-run to apply changes")

    # Exit with error if any failures
    sys.exit(0 if results["failed"] == 0 else 1)


if __name__ == "__main__":
    main()
