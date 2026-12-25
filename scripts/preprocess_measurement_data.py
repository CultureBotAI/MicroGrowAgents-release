#!/usr/bin/env python3
"""
Preprocess measurement data to standardize column names.

This script converts any measurement type (OD600, Nd_uM, etc.) to a standardized
format that can be processed by the analysis pipeline, then converts the outputs
back to the original measurement type.

Usage:
    python scripts/preprocess_measurement_data.py <data_dir>

The script:
1. Auto-detects measurement columns (OD600_t*, Nd_uM_t*, etc.)
2. Creates temporary files with standardized "OD600_t*" column names
3. These can then be processed by the standard analysis pipeline
4. After analysis, use postprocess_measurement_data.py to convert back
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import shutil


def detect_measurement_type(df: pd.DataFrame) -> tuple[str, list[str]]:
    """
    Detect measurement column type.

    Returns:
        (measurement_prefix, timepoint_columns)
        e.g., ("Nd_uM", ["Nd_uM_t1", "Nd_uM_t2", "Nd_uM_t3"])
    """
    for prefix in ["OD600", "Nd_uM", "Abs660"]:
        t1_col = f"{prefix}_t1"
        if t1_col in df.columns:
            timepoint_cols = [f"{prefix}_t{i}" for i in [1, 2, 3]]
            if all(col in df.columns for col in timepoint_cols):
                return prefix, timepoint_cols

    # Try to detect any *_t1, *_t2, *_t3 pattern
    for col in df.columns:
        if col.endswith("_t1"):
            prefix = col[:-3]
            timepoint_cols = [f"{prefix}_t{i}" for i in [1, 2, 3]]
            if all(col in df.columns for col in timepoint_cols):
                return prefix, timepoint_cols

    raise ValueError("Could not detect measurement columns")


def standardize_measurement_columns(data_dir: Path, backup: bool = True):
    """
    Convert measurement columns to standard OD600_t* format.

    Args:
        data_dir: Directory containing plate*.tsv files
        backup: Whether to create .orig backups

    This enables the standard analysis pipeline to work with any measurement type.
    """
    print("="*80)
    print("Preprocessing Measurement Data")
    print("="*80)
    print()
    print(f"📁 Data directory: {data_dir}")
    print()

    # Check first plate to detect measurement type
    plate1 = pd.read_csv(data_dir / "plate1.tsv", sep="\t")
    measurement_prefix, timepoint_cols = detect_measurement_type(plate1)

    print(f"✓ Detected measurement type: {measurement_prefix}")
    print(f"  Columns: {timepoint_cols}")
    print()

    if measurement_prefix == "OD600":
        print("✓ Already in standard format (OD600_t*), no preprocessing needed")
        print()
        return measurement_prefix

    # Save measurement type to file for postprocessing
    metadata_file = data_dir / ".measurement_type"
    with open(metadata_file, "w") as f:
        f.write(measurement_prefix)
    print(f"✓ Saved measurement type to {metadata_file.name}")
    print()

    # Process each plate file
    for plate_file in sorted(data_dir.glob("plate*.tsv")):
        # Backup original
        if backup and not (data_dir / f"{plate_file.name}.orig").exists():
            shutil.copy(plate_file, data_dir / f"{plate_file.name}.orig")

        # Load, rename, save
        df = pd.read_csv(plate_file, sep="\t")

        # Rename measurement columns to standard OD600 format
        rename_map = {
            timepoint_cols[0]: "OD600_t1",
            timepoint_cols[1]: "OD600_t2",
            timepoint_cols[2]: "OD600_t3",
        }
        df.rename(columns=rename_map, inplace=True)

        # Save
        df.to_csv(plate_file, sep="\t", index=False)
        print(f"✓ Standardized {plate_file.name}")

    print()
    print("="*80)
    print("✅ Preprocessing Complete!")
    print("="*80)
    print()
    print(f"Measurement columns renamed: {measurement_prefix}_t* → OD600_t*")
    print()
    print("Next steps:")
    print("  1. Run analysis: just analyze-experimental", data_dir)
    print("  2. Run postprocessing to rename outputs back to", measurement_prefix)
    print()

    return measurement_prefix


def main():
    parser = argparse.ArgumentParser(
        description="Preprocess measurement data to standardize column names"
    )
    parser.add_argument(
        "data_dir",
        type=str,
        help="Directory containing plate*.tsv files"
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not create .orig backup files"
    )

    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        print(f"❌ Error: Directory not found: {data_dir}")
        sys.exit(1)

    standardize_measurement_columns(data_dir, backup=not args.no_backup)

    return 0


if __name__ == "__main__":
    sys.exit(main())
