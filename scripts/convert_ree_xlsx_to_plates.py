#!/usr/bin/env python3
"""
Convert REE depletion assay Excel data to plate TSV format.

This script extracts the REE (Rare Earth Element) depletion assay data from
the Excel file and converts it to the same plate TSV format used for OD600 analysis.

The last 4 columns of the Excel file contain:
- Nd_uM_t1, Nd_uM_t2, Nd_uM_t3: Neodymium concentration measurements (replicates with bacteria)
- Nd_uM_no_bacteria_Abs660_t1: No bacteria control

Usage:
    python scripts/convert_ree_xlsx_to_plates.py <xlsx_path> <output_dir>

Example:
    python scripts/convert_ree_xlsx_to_plates.py \
        data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx \
        data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/
"""

import argparse
import sys
from pathlib import Path
import pandas as pd


def convert_ree_xlsx_to_plates(xlsx_path: Path, output_dir: Path):
    """
    Convert REE Excel data to plate TSV files.

    Args:
        xlsx_path: Path to Excel file with REE data
        output_dir: Output directory for plate TSV files

    The function creates plate1.tsv, plate2.tsv, plate3.tsv with columns:
    - Condition_ID
    - Well
    - Replicate (derived from well position within condition)
    - Nd_uM_t1, Nd_uM_t2, Nd_uM_t3 (REE measurements)
    - All ingredient columns
    - Plate identifier
    """
    print("="*80)
    print("REE Depletion Assay Data Conversion")
    print("="*80)
    print()
    print(f"📁 Input:  {xlsx_path}")
    print(f"📁 Output: {output_dir}")
    print()

    # Read Sheet2 which contains REE data
    df = pd.read_excel(xlsx_path, sheet_name='Sheet2')
    print(f"✓ Loaded {len(df)} rows from Sheet2")
    print()

    # Identify control wells
    # Controls have Condition_ID starting with "ctrl_media"
    df['is_control'] = df['Condition_ID'].str.startswith('ctrl_media')
    n_controls = df['is_control'].sum()
    n_experimental = (~df['is_control']).sum()

    print("📊 Data summary:")
    print(f"   Control wells:      {n_controls}")
    print(f"   Experimental wells: {n_experimental}")
    print(f"   Total:              {len(df)}")
    print()

    # For control wells, use the no_bacteria control as the "timepoint" values
    # This way the control wells represent "no bacteria baseline"
    # For experimental wells, use the actual Nd_uM measurements

    # Create output columns
    output_df = df[['Condition_ID', 'Well', 'plate']].copy()

    # Add replicate number (derived from position in each condition group)
    output_df['Replicate'] = df.groupby('Condition_ID').cumcount()

    # For controls: use no_bacteria control value for all timepoints (baseline REE)
    # For experimental: use actual Nd_uM measurements
    for i, tp in enumerate(['t1', 't2', 't3'], 1):
        col_name = f'Nd_uM_{tp}' if tp != 't1' else 'Nd_uM_t1'
        # Clean column name (remove trailing space)
        if col_name not in df.columns and f'{col_name} ' in df.columns:
            col_name = f'{col_name} '

        output_df[f'Nd_uM_t{i}'] = df[col_name]

    # Add ingredient columns - normalize to expected names
    # The analysis pipeline expects certain column names without units
    ingredient_mapping = {
        'Total_Phosphate_mM': 'Total_Phosphate_mM',  # Keep as is
        '(NH4)2SO4_mM': '(NH4)2SO4_mM',  # Keep as is
        'CoCl2 mM': 'CoCl2',  # Remove ' mM' suffix
        'Succinate_mM': 'Succinate_mM',  # Keep as is
        'Methanol_mM': 'Methanol_mM',  # Keep as is
        'PQQ mM ': 'PQQ',  # Remove ' mM ' suffix
    }

    for source_col, target_col in ingredient_mapping.items():
        # Try both with and without trailing space
        if source_col in df.columns:
            output_df[target_col] = df[source_col]
        elif source_col.strip() in df.columns:
            output_df[target_col] = df[source_col.strip()]
        elif source_col.strip() + ' ' in df.columns:
            output_df[target_col] = df[source_col.strip() + ' ']

    # Rename plate column and clean up Condition_ID
    output_df['Plate'] = output_df['plate']
    output_df = output_df.drop(columns=['plate'])

    # For controls, standardize Condition_ID to "ctrl_media"
    output_df.loc[output_df['Condition_ID'].str.startswith('ctrl_media'), 'Condition_ID'] = 'ctrl_media'

    # Split by plate and save
    output_dir.mkdir(parents=True, exist_ok=True)

    for plate_num in sorted(output_df['Plate'].unique()):
        plate_df = output_df[output_df['Plate'] == plate_num].copy()

        # Reorder columns to match expected format
        # Note: ingredient columns have been normalized (removed ' mM' suffixes where needed)
        column_order = [
            'Condition_ID',
            'Well',
            'Replicate',
            'Nd_uM_t1',
            'Nd_uM_t2',
            'Nd_uM_t3',
            'Total_Phosphate_mM',
            '(NH4)2SO4_mM',
            'CoCl2',  # Normalized from 'CoCl2 mM'
            'Succinate_mM',
            'Methanol_mM',
            'PQQ',  # Normalized from 'PQQ mM '
            'Plate'
        ]

        # Select only the columns that exist
        available_cols = [c for c in column_order if c in plate_df.columns]
        plate_df = plate_df[available_cols]

        # Save to TSV
        output_file = output_dir / f"plate{plate_num}.tsv"
        plate_df.to_csv(output_file, sep='\t', index=False)
        print(f"✓ Saved plate{plate_num}.tsv ({len(plate_df)} wells)")

    print()
    print("="*80)
    print("✅ Conversion Complete!")
    print("="*80)
    print()
    print("Output files:")
    for plate_file in sorted(output_dir.glob("plate*.tsv")):
        print(f"  - {plate_file}")
    print()
    print("Next steps:")
    print("  1. Run dual analysis:")
    print(f"     just analyze-experimental {output_dir}")
    print()
    print("  2. The analysis will treat:")
    print("     - ctrl_media wells as baseline (no bacteria)")
    print("     - MPOB_* wells as experimental conditions")
    print("     - Absolute mode: raw Nd_uM values")
    print("     - Relative mode: Nd_uM change vs ctrl_media baseline")
    print()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Convert REE depletion assay Excel data to plate TSV format",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Convert REE Excel data to plate TSVs
  python scripts/convert_ree_xlsx_to_plates.py \\
      data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx \\
      data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/

  # Then run dual analysis
  just analyze-experimental data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran
        """
    )

    parser.add_argument(
        'xlsx_path',
        type=str,
        help='Path to Excel file with REE data'
    )

    parser.add_argument(
        'output_dir',
        type=str,
        help='Output directory for plate TSV files'
    )

    args = parser.parse_args()

    xlsx_path = Path(args.xlsx_path)
    if not xlsx_path.exists():
        print(f"❌ Error: Excel file not found: {xlsx_path}")
        sys.exit(1)

    output_dir = Path(args.output_dir)

    convert_ree_xlsx_to_plates(xlsx_path, output_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())
