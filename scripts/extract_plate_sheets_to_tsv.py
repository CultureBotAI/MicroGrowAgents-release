"""
Extract sheets from Excel files and save as TSV.

This script extracts individual sheets from experimental Excel files
and saves them as tab-separated value (TSV) files for easier processing.

Usage:
    uv run python scripts/extract_plate_sheets_to_tsv.py <input_xlsx> [output_dir]

Examples:
    # Extract all sheets
    uv run python scripts/extract_plate_sheets_to_tsv.py --all data/experimental/v1/BER_CMM_results_v1.xlsx

    # Extract only plate sheets (default)
    uv run python scripts/extract_plate_sheets_to_tsv.py data/experimental/v1/BER_CMM_results_v1.xlsx

    # Extract to specific output directory
    uv run python scripts/extract_plate_sheets_to_tsv.py --all data/experimental/v1/BER_CMM_results_v1.xlsx data/experimental/v1/

Features:
    - Extract all sheets or filter by pattern
    - Automatically detects sheets named 'plate1', 'plate2', 'plate3', etc.
    - Preserves all columns and data
    - Saves as TSV for compatibility with analysis tools
    - Reports extracted sheets and file locations
"""

import argparse
import sys
from pathlib import Path

import pandas as pd


def extract_plate_sheets(
    input_xlsx: str | Path,
    output_dir: str | Path | None = None,
    sheet_pattern: str = "plate",
    extract_all: bool = False,
) -> dict[str, Path]:
    """
    Extract sheets from Excel file and save as TSV.

    Parameters
    ----------
    input_xlsx : str or Path
        Path to input Excel file
    output_dir : str or Path or None, optional
        Output directory for TSV files. If None, uses same directory as input file.
    sheet_pattern : str, optional
        Pattern to match sheet names (default: "plate"). Ignored if extract_all is True.
    extract_all : bool, optional
        If True, extract all sheets. If False, only extract sheets matching pattern.

    Returns
    -------
    dict[str, Path]
        Mapping of sheet names to output file paths

    Examples
    --------
    >>> result = extract_plate_sheets("data/experimental/v1/BER_CMM_results_v1.xlsx")
    >>> len(result)
    3
    >>> 'plate1' in result
    True
    >>> result_all = extract_plate_sheets("data/experimental/v1/BER_CMM_results_v1.xlsx", extract_all=True)
    >>> len(result_all)
    6
    """
    input_path = Path(input_xlsx)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    # Determine output directory
    if output_dir is None:
        output_path = input_path.parent
    else:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

    # Load Excel file
    print(f"Loading Excel file: {input_path}")
    with pd.ExcelFile(input_path) as xl:
        return _extract_loaded_sheets(
            xl,
            output_path=output_path,
            sheet_pattern=sheet_pattern,
            extract_all=extract_all,
        )


def _extract_loaded_sheets(
    xl: pd.ExcelFile,
    output_path: Path,
    sheet_pattern: str,
    extract_all: bool,
) -> dict[str, Path]:
    """Extract selected sheets while the caller owns the open workbook."""

    # Determine which sheets to extract
    if extract_all:
        sheets_to_extract = xl.sheet_names
        print(f"Extracting all {len(sheets_to_extract)} sheet(s): {', '.join(sheets_to_extract)}")
    else:
        sheets_to_extract = [
            sheet for sheet in xl.sheet_names if sheet.lower().startswith(sheet_pattern.lower())
        ]

        if not sheets_to_extract:
            print(f"Warning: No sheets found matching pattern '{sheet_pattern}*'")
            print(f"Available sheets: {xl.sheet_names}")
            return {}

        print(f"Found {len(sheets_to_extract)} sheet(s) matching '{sheet_pattern}*': {', '.join(sheets_to_extract)}")

    # Extract and save each sheet
    output_files = {}

    for sheet_name in sheets_to_extract:
        # Read sheet
        df = pd.read_excel(xl, sheet_name)

        # Create output filename
        output_file = output_path / f"{sheet_name}.tsv"

        # Save as TSV
        df.to_csv(output_file, sep="\t", index=False)

        output_files[sheet_name] = output_file

        print(
            f"  ✓ Extracted '{sheet_name}': {df.shape[0]} rows × {df.shape[1]} columns → {output_file}"
        )

    return output_files


def main():
    """Command-line interface for extracting sheets."""
    parser = argparse.ArgumentParser(
        description="Extract sheets from Excel file and save as TSV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Extract all sheets
  %(prog)s --all data/experimental/v1/BER_CMM_results_v1.xlsx

  # Extract only plate sheets (default)
  %(prog)s data/experimental/v1/BER_CMM_results_v1.xlsx

  # Extract to specific output directory
  %(prog)s --all data/experimental/v1/BER_CMM_results_v1.xlsx data/experimental/v1/

  # Extract sheets with custom pattern
  %(prog)s --pattern Sheet data/results.xlsx data/output
        """,
    )

    parser.add_argument("input_xlsx", help="Input Excel file path")

    parser.add_argument(
        "output_dir",
        nargs="?",
        default=None,
        help="Output directory (default: same as input file)",
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Extract all sheets (default: only sheets matching pattern)",
    )

    parser.add_argument(
        "--pattern",
        default="plate",
        help="Sheet name pattern to match (default: 'plate', ignored if --all is used)",
    )

    args = parser.parse_args()

    try:
        output_files = extract_plate_sheets(
            input_xlsx=args.input_xlsx,
            output_dir=args.output_dir,
            sheet_pattern=args.pattern,
            extract_all=args.all,
        )

        if output_files:
            print(f"\n✓ Successfully extracted {len(output_files)} sheet(s)")
            return 0
        else:
            print("\n✗ No sheets extracted")
            return 1

    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
