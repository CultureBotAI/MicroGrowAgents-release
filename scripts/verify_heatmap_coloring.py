#!/usr/bin/env python3
"""
Verify that heatmap coloring logic matches the evidence_sources_v13.tsv data.

This script analyzes the TSV file to determine which cells SHOULD be colored
in the Additional and Alternate ingredient heatmaps, then reports the expected
state for verification against the actual generated heatmaps.
"""

import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple


def load_evidence_data(tsv_path: Path) -> pd.DataFrame:
    """Load evidence sources TSV data."""
    return pd.read_csv(tsv_path, sep='\t')


def get_evidence_columns() -> List[str]:
    """Return the list of evidence columns used in heatmaps."""
    return [
        'Embedding_Similarity',
        'Genome_Annotation',
        'Metabolic_Gap_Analysis',
        'TCA_Pathway',
        'C1_Pathway',
        'REE_Chemistry',
        'Published_Media',
        'Experimental_Quintile',
        'Experimental_Correlation',
        'Established_Biochemistry',
        'LLM_Inference'
    ]


def analyze_colored_cells(df: pd.DataFrame, ingredient_type: str) -> Tuple[int, Dict[str, List[str]], Dict[str, int]]:
    """
    Analyze which cells should be colored for a given ingredient type.

    Returns:
        - Total count of colored cells
        - Dictionary mapping ingredient names to list of colored columns
        - Dictionary mapping column names to count of colored cells
    """
    evidence_columns = get_evidence_columns()

    # Filter to specific type
    filtered_df = df[df['Type'] == ingredient_type].copy()

    # Track results
    colored_cells_by_ingredient = {}
    colored_cells_by_column = {col: 0 for col in evidence_columns}
    total_colored = 0

    for _, row in filtered_df.iterrows():
        ingredient = row['Ingredient']
        colored_columns = []

        for col in evidence_columns:
            value = row[col]
            if value > 0:  # Non-zero = should be colored
                colored_columns.append(col)
                colored_cells_by_column[col] += 1
                total_colored += 1

        colored_cells_by_ingredient[ingredient] = colored_columns

    return total_colored, colored_cells_by_ingredient, colored_cells_by_column


def print_verification_report(ingredient_type: str, total: int, by_ingredient: Dict[str, List[str]], by_column: Dict[str, int]):
    """Print formatted verification report for a given ingredient type."""
    print(f"\n{'='*70}")
    print(f"{ingredient_type.upper()} INGREDIENTS VERIFICATION")
    print(f"{'='*70}")
    print(f"\nExpected colored cells: {total}")

    print("\nCells by ingredient:")
    for ingredient, columns in by_ingredient.items():
        if columns:
            print(f"  {ingredient}: {', '.join(columns)}")
        else:
            print(f"  {ingredient}: (no colored cells)")

    print("\nCells by column:")
    for column, count in by_column.items():
        print(f"  {column}: {count}")


def check_special_cases(df: pd.DataFrame) -> List[str]:
    """Check for special cases in the data that require special rendering."""
    evidence_columns = get_evidence_columns()
    special_cases = []

    for _, row in df.iterrows():
        ingredient = row['Ingredient']
        for col in evidence_columns:
            value = row[col]
            if value == 2:  # Indirect evidence - requires diagonal split
                special_cases.append(
                    f"  {ingredient} / {col}: value=2 (requires diagonal split)"
                )

    return special_cases


def main():
    """Main verification workflow."""
    # Define paths
    project_root = Path(__file__).parent.parent
    tsv_path = project_root / 'data' / 'designs' / 'MP_plus' / 'MP_plus_v13_agentic' / 'evidence_sources_v13.tsv'

    if not tsv_path.exists():
        print(f"ERROR: TSV file not found at {tsv_path}")
        return 1

    # Load data
    print(f"Loading data from: {tsv_path}")
    df = load_evidence_data(tsv_path)

    print(f"\nTotal ingredients in dataset: {len(df)}")
    print(f"Ingredient types: {df['Type'].value_counts().to_dict()}")

    # Analyze Additional ingredients
    add_total, add_by_ingredient, add_by_column = analyze_colored_cells(df, 'Additional')
    print_verification_report('Additional', add_total, add_by_ingredient, add_by_column)

    # Analyze Alternate ingredients
    alt_total, alt_by_ingredient, alt_by_column = analyze_colored_cells(df, 'Alternate')
    print_verification_report('Alternate', alt_total, alt_by_ingredient, alt_by_column)

    # Check for special cases
    special_cases = check_special_cases(df)
    if special_cases:
        print(f"\n{'='*70}")
        print("SPECIAL CASES (value=2 - indirect evidence)")
        print(f"{'='*70}")
        for case in special_cases:
            print(case)

    # Summary
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    print(f"Additional ingredients: {add_total} colored cells expected")
    print(f"Alternate ingredients: {alt_total} colored cells expected")
    print(f"Total colored cells across both heatmaps: {add_total + alt_total}")

    if special_cases:
        print(f"\n⚠ {len(special_cases)} special case(s) requiring diagonal split rendering")
    else:
        print("\n✓ No special cases (value=2) found")

    # Expected totals from plan
    expected_additional = 28
    expected_alternate = 25

    print(f"\n{'='*70}")
    print("VALIDATION AGAINST PLAN EXPECTATIONS")
    print(f"{'='*70}")

    if add_total == expected_additional:
        print(f"✓ Additional ingredients: {add_total} matches expected {expected_additional}")
    else:
        print(f"✗ Additional ingredients: {add_total} does NOT match expected {expected_additional}")

    if alt_total == expected_alternate:
        print(f"✓ Alternate ingredients: {alt_total} matches expected {expected_alternate}")
    else:
        print(f"✗ Alternate ingredients: {alt_total} does NOT match expected {expected_alternate}")

    if add_total == expected_additional and alt_total == expected_alternate:
        print("\n" + "="*70)
        print("✓ ALL CHECKS PASSED - Data matches plan expectations")
        print("="*70)
        return 0
    else:
        print("\n" + "="*70)
        print("⚠ MISMATCH DETECTED - Data does not match plan expectations")
        print("="*70)
        return 1


if __name__ == '__main__':
    exit(main())
