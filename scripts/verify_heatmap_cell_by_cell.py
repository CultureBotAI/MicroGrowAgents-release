#!/usr/bin/env python3
"""
Cell-by-cell verification of heatmap coloring against TSV data.

Outputs detailed matrices showing exactly which cells should be colored
for manual verification against the generated PNG heatmaps.
"""

import pandas as pd
from pathlib import Path
from typing import List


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


def print_colored_matrix(df: pd.DataFrame, ingredient_type: str, evidence_columns: List[str]):
    """
    Print a visual matrix showing which cells should be colored.

    Legend:
    - ' . ' = Gray cell (value = 0)
    - ' ✓ ' = Colored cell (value = 1)
    - ' D ' = Diagonal split (value = 2, special case)
    """
    print(f"\n{'='*100}")
    print(f"{ingredient_type.upper()} INGREDIENTS - CELL-BY-CELL COLORING MATRIX")
    print(f"{'='*100}")
    print("\nLegend: '.' = Gray (no evidence), '✓' = Colored (evidence), 'D' = Diagonal split (value=2)")
    print()

    # Filter to type
    filtered_df = df[df['Type'] == ingredient_type].copy()

    # Print header
    print(f"{'Ingredient':<30}", end='')
    for col in evidence_columns:
        # Truncate column names for display
        short_name = col.replace('_', '').replace('Similarity', 'Sim')[:8]
        print(f"{short_name:>9}", end='')
    print(f"{'Count':>9}")
    print("-" * 100)

    # Print each row
    for _, row in filtered_df.iterrows():
        ingredient = row['Ingredient']
        print(f"{ingredient:<30}", end='')

        row_count = 0
        for col in evidence_columns:
            value = row[col]
            if value == 0:
                symbol = '.'
            elif value == 1:
                symbol = '✓'
                row_count += 1
            elif value == 2:
                symbol = 'D'
                row_count += 1
            else:
                symbol = '?'  # Unexpected value

            print(f"{symbol:>9}", end='')

        print(f"{row_count:>9}")

    # Print column totals
    print("-" * 100)
    print(f"{'Column Totals':<30}", end='')

    total_colored = 0
    for col in evidence_columns:
        col_count = (filtered_df[col] > 0).sum()
        total_colored += col_count
        print(f"{col_count:>9}", end='')

    print(f"{total_colored:>9}")


def print_detailed_evidence_list(df: pd.DataFrame, ingredient_type: str, evidence_columns: List[str]):
    """Print detailed list of which columns have evidence for each ingredient."""
    print(f"\n{'='*100}")
    print(f"{ingredient_type.upper()} INGREDIENTS - DETAILED EVIDENCE LIST")
    print(f"{'='*100}")

    filtered_df = df[df['Type'] == ingredient_type].copy()

    for _, row in filtered_df.iterrows():
        ingredient = row['Ingredient']
        evidence_list = []
        special_notes = []

        for col in evidence_columns:
            value = row[col]
            if value == 1:
                evidence_list.append(col)
            elif value == 2:
                evidence_list.append(f"{col} (DIAGONAL)")
                special_notes.append(f"⚠ {col} has value=2 (diagonal split rendering)")

        count = sum(1 for col in evidence_columns if row[col] > 0)

        print(f"\n{ingredient} (count: {count})")
        if evidence_list:
            for ev in evidence_list:
                print(f"  ✓ {ev}")
        else:
            print("  (no evidence - all cells should be gray)")

        for note in special_notes:
            print(f"  {note}")


def main():
    """Main verification workflow."""
    project_root = Path(__file__).parent.parent
    tsv_path = project_root / 'data' / 'designs' / 'MP_plus' / 'MP_plus_v13_agentic' / 'evidence_sources_v13.tsv'

    if not tsv_path.exists():
        print(f"ERROR: TSV file not found at {tsv_path}")
        return 1

    # Load data
    print(f"Loading data from: {tsv_path}")
    df = pd.read_csv(tsv_path, sep='\t')

    evidence_columns = get_evidence_columns()

    print(f"\n{'='*100}")
    print("HEATMAP COLORING VERIFICATION")
    print(f"{'='*100}")
    print(f"\nDataset: {tsv_path.name}")
    print(f"Total ingredients: {len(df)}")
    print(f"Additional: {(df['Type'] == 'Additional').sum()}")
    print(f"Alternate: {(df['Type'] == 'Alternate').sum()}")

    # Additional ingredients
    print_colored_matrix(df, 'Additional', evidence_columns)
    print_detailed_evidence_list(df, 'Additional', evidence_columns)

    # Alternate ingredients
    print_colored_matrix(df, 'Alternate', evidence_columns)
    print_detailed_evidence_list(df, 'Alternate', evidence_columns)

    # Final summary
    add_count = df[df['Type'] == 'Additional'][evidence_columns].apply(lambda x: (x > 0).sum()).sum()
    alt_count = df[df['Type'] == 'Alternate'][evidence_columns].apply(lambda x: (x > 0).sum()).sum()

    print(f"\n{'='*100}")
    print("FINAL VERIFICATION SUMMARY")
    print(f"{'='*100}")
    print(f"\nAdditional ingredients heatmap should have: {add_count} colored cells")
    print(f"Alternate ingredients heatmap should have:  {alt_count} colored cells")
    print(f"Total colored cells across both heatmaps:   {add_count + alt_count}")

    print("\n" + "="*100)
    print("VERIFICATION INSTRUCTIONS")
    print("="*100)
    print("\n1. Open the generated heatmaps:")
    print("   - evidence_sources_heatmap_v13_additional.png")
    print("   - evidence_sources_heatmap_v13_alternates.png")
    print("\n2. For each heatmap, verify that:")
    print("   - Cells marked '✓' above are COLORED (not gray)")
    print("   - Cells marked '.' above are GRAY")
    print("   - Cells marked 'D' above have DIAGONAL SPLIT rendering")
    print("\n3. Count totals should match:")
    print(f"   - Additional: {add_count} colored cells")
    print(f"   - Alternate: {alt_count} colored cells")
    print("\n" + "="*100)

    return 0


if __name__ == '__main__':
    exit(main())
