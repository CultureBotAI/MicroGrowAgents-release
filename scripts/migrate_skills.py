#!/usr/bin/env python3
"""
Migrate skills from simple/ directory to new category structure.
"""

import shutil
from pathlib import Path

# Migration mapping
MIGRATION_MAP = {
    # core/knowledge (5 skills)
    "core/knowledge": [
        "query_database.py",
        "query_knowledge_graph.py",
        "search_literature.py",
        "search_mediadive.py",
        "sheet_query.py",
    ],
    # core/genome (5 skills)
    "core/genome": [
        "analyze_genome.py",
        "analyze_transporters.py",
        "annotate_transporters.py",
        "analyze_lanthanide_genes.py",
        "compare_auxotrophy_methods.py",
    ],
    # core/modeling (14 skills)
    "core/modeling": [
        "predict_growth.py",
        "predict_growth_cub.py",
        "predict_growth_hybrid.py",
        "predict_transport_requirements.py",
        "reconstruct_model.py",
        "analyze_gaps.py",
        "compare_gap_fba.py",
        "analyze_metabolic_requirements.py",
        "analyze_carbon_sources.py",
        "analyze_nitrogen_sources.py",
        "analyze_phosphate_sources.py",
        "analyze_sulfur_sources.py",
        "analyze_cofactors.py",
        "analyze_limitations.py",
    ],
    # core/chemistry (3 skills)
    "core/chemistry": [
        "calculate_chemistry.py",
        "predict_concentration.py",
        "analyze_electron_balance.py",
    ],
    # design/media (4 skills)
    "design/media": [
        "recommend_media.py",
        "recommend_media_quick.py",
        "find_alternates.py",
        "optimize_growth_conditions.py",
    ],
    # design/doe (1 skill)
    "design/doe": [
        "design_maxpro_optblock.py",
    ],
    # design/validation (4 skills)
    "design/validation": [
        "validate_media.py",
        "validate_formulation_comprehensive.py",
        "check_carbon_sources.py",
        "classify_role.py",
    ],
    # analysis/experimental (2 skills)
    "analysis/experimental": [
        "reconcile_growth_predictions.py",
        "growth_prediction_dashboard.py",
    ],
    # analysis/statistical (2 skills)
    "analysis/statistical": [
        "analyze_sensitivity.py",
        "analyze_cooccurrence.py",
    ],
}


def migrate_skills(dry_run=True):
    """
    Migrate skills to new directory structure.

    Args:
        dry_run: If True, only print what would be done
    """
    base_dir = Path("src/microgrowagents/skills")
    simple_dir = base_dir / "simple"

    if not simple_dir.exists():
        print(f"Error: {simple_dir} does not exist")
        return

    total_migrated = 0

    for category, skills in MIGRATION_MAP.items():
        category_dir = base_dir / category

        # Create category directory if needed
        if not category_dir.exists() and not dry_run:
            category_dir.mkdir(parents=True, exist_ok=True)
            print(f"Created directory: {category_dir}")

        for skill_file in skills:
            source = simple_dir / skill_file
            dest = category_dir / skill_file

            if not source.exists():
                print(f"Warning: {source} does not exist")
                continue

            if dry_run:
                print(f"Would move: {source} -> {dest}")
            else:
                shutil.move(str(source), str(dest))
                print(f"Moved: {source} -> {dest}")

            total_migrated += 1

    print(f"\nTotal skills to migrate: {total_migrated}")

    if not dry_run:
        # Check if simple/ directory is now empty (except __init__.py and __pycache__)
        remaining = list(simple_dir.glob("*.py"))
        remaining = [f for f in remaining if f.name != "__init__.py"]

        if remaining:
            print(f"\nWarning: {len(remaining)} files remaining in simple/:")
            for f in remaining:
                print(f"  - {f.name}")
        else:
            print("\nSuccess! All skills migrated from simple/")


if __name__ == "__main__":
    import sys

    dry_run = "--execute" not in sys.argv

    if dry_run:
        print("=== DRY RUN MODE ===")
        print("Add --execute flag to actually perform migration\n")
    else:
        print("=== EXECUTING MIGRATION ===\n")

    migrate_skills(dry_run=dry_run)
