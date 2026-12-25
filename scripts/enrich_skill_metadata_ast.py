"""
Enrich migrated skills with superpowers metadata using AST parsing.

This version uses proper AST parsing to avoid breaking multi-line strings.

Usage:
    uv run python scripts/enrich_skill_metadata_ast.py --dry-run  # Preview changes
    uv run python scripts/enrich_skill_metadata_ast.py            # Apply changes
    uv run python scripts/enrich_skill_metadata_ast.py --skill src/path/to/skill.py  # Single skill
"""

import argparse
import ast
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


class MetadataEnricher(ast.NodeTransformer):
    """AST transformer to add superpowers metadata to SkillMetadata calls."""

    def __init__(self, dependencies: List[str], triggers: List[str], workflow_stage: str, supports_parallel: bool):
        self.dependencies = dependencies
        self.triggers = triggers
        self.workflow_stage = workflow_stage
        self.supports_parallel = supports_parallel
        self.modified = False

    def visit_Return(self, node: ast.Return) -> ast.Return:
        """Visit return statements looking for SkillMetadata() calls."""
        if not isinstance(node.value, ast.Call):
            return node

        call = node.value
        if not (isinstance(call.func, ast.Name) and call.func.id == "SkillMetadata"):
            return node

        # Check what fields already exist
        existing_keywords = {kw.arg for kw in call.keywords}

        # Add missing fields
        new_keywords = []

        if "dependencies" not in existing_keywords:
            # Create: dependencies=[...]
            deps_elts = [ast.Constant(value=d) for d in self.dependencies]
            new_keywords.append(
                ast.keyword(
                    arg="dependencies",
                    value=ast.List(elts=deps_elts, ctx=ast.Load()),
                )
            )
            self.modified = True

        if "triggers" not in existing_keywords:
            # Create: triggers=[...]
            triggers_elts = [ast.Constant(value=t) for t in self.triggers]
            new_keywords.append(
                ast.keyword(
                    arg="triggers",
                    value=ast.List(elts=triggers_elts, ctx=ast.Load()),
                )
            )
            self.modified = True

        if "workflow_stage" not in existing_keywords:
            # Create: workflow_stage="..."
            new_keywords.append(
                ast.keyword(
                    arg="workflow_stage",
                    value=ast.Constant(value=self.workflow_stage),
                )
            )
            self.modified = True

        if "supports_parallel" not in existing_keywords:
            # Create: supports_parallel=True/False
            new_keywords.append(
                ast.keyword(
                    arg="supports_parallel",
                    value=ast.Constant(value=self.supports_parallel),
                )
            )
            self.modified = True

        # Add new keywords to the call
        call.keywords.extend(new_keywords)

        return node


class SkillMetadataEnricher:
    """Enrich skill files with superpowers metadata using AST."""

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

        # Parse AST
        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            print(f"❌ Syntax error in {skill_file}: {e}")
            return False

        # Extract metadata
        dependencies = enrichment.get("dependencies", [])
        triggers = enrichment.get("triggers", [])
        workflow_stage = enrichment.get("workflow_stage", "implementation")
        supports_parallel = enrichment.get("supports_parallel", False)

        # Transform AST
        transformer = MetadataEnricher(
            dependencies=dependencies,
            triggers=triggers,
            workflow_stage=workflow_stage,
            supports_parallel=supports_parallel,
        )
        new_tree = transformer.visit(tree)

        if not transformer.modified:
            print(f"⚠️  No changes needed for {skill_file.name}")
            return True

        # Convert AST back to code
        try:
            new_content = ast.unparse(new_tree)
        except Exception as e:
            print(f"❌ Failed to unparse AST for {skill_file}: {e}")
            return False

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

    def enrich_all(self, skill_files: Optional[List[Path]]=None) -> Dict[str, int]:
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
        description="Enrich skill files with superpowers metadata using AST"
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
