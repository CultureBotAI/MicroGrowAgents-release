#!/usr/bin/env python3
"""
Validate experimental analysis outputs against the expected schema.

This script checks that all required files are present and validates
their structure according to the experimental_analysis_outputs_schema.yaml.

Usage:
    python scripts/validate_analysis_outputs.py <source_data_id> [--output-base <dir>]

Example:
    python scripts/validate_analysis_outputs.py plate_designs_v10_maxprooptblock_long__results_asezuran
"""

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd


# Expected file patterns based on schema
EXPECTED_FILES = {
    "absolute_analysis": {
        "data_files": [
            "processed_data_absolute.tsv",
            "replicate_statistics_absolute.tsv",
            "control_statistics.tsv",
        ],
        "plot_files": [
            "growth_curves.png",
            "growth_curves.pdf",
            "dose_response_curves.png",
            "dose_response_curves.pdf",
            "heatmaps.png",
            "heatmaps.pdf",
            "replicate_variability.png",
            "replicate_variability.pdf",
            "pca_ingredient_space.png",
            "pca_ingredient_space.pdf",
            "pca_measurement_space.png",
            "pca_measurement_space.pdf",
            "summary_statistics.png",
            "summary_statistics.pdf",
        ],
    },
    "relative_analysis": {
        "data_files": [
            "processed_data_relative.tsv",
            "replicate_statistics_relative.tsv",
            "control_statistics.tsv",
        ],
        "plot_files": [
            "growth_curves.png",
            "growth_curves.pdf",
            "dose_response_curves.png",
            "dose_response_curves.pdf",
            "heatmaps.png",
            "heatmaps.pdf",
            "replicate_variability.png",
            "replicate_variability.pdf",
            "pca_ingredient_space.png",
            "pca_ingredient_space.pdf",
            "pca_measurement_space.png",
            "pca_measurement_space.pdf",
            "summary_statistics.png",
            "summary_statistics.pdf",
        ],
    },
    "absolute_clustering": {
        "data_files": [
            "cluster_assignments_growth.csv",
        ],
        "plot_files": [
            "clustered_heatmap_growth.png",
            "clustered_heatmap_growth.pdf",
        ],
        "text_files": [
            "cluster_descriptions_growth.txt",
        ],
        "optional_files": [
            "cluster_summaries_growth.pdf",
        ],
    },
    "relative_clustering": {
        "data_files": [
            "cluster_assignments_growth.csv",
        ],
        "plot_files": [
            "clustered_heatmap_growth.png",
            "clustered_heatmap_growth.pdf",
        ],
        "text_files": [
            "cluster_descriptions_growth.txt",
        ],
        "optional_files": [
            "cluster_summaries_growth.pdf",
        ],
    },
}

# Response surface files (optional - only present if enabled)
RESPONSE_SURFACE_FILES = {
    "absolute_response_surfaces": {
        "base_dir": "response_surfaces",
        "data_files": [
            "surface_predictions_od600_absolute.csv",
            "surface_predictions_nd_um_absolute.csv",
            "pareto_frontier_absolute.csv",
        ],
        "plot_files": [
            "surface_3d_od600_absolute.png",
            "surface_3d_od600_absolute.pdf",
            "surface_3d_nd_um_absolute.png",
            "surface_3d_nd_um_absolute.pdf",
            "pareto_frontier_absolute.png",
            "pareto_frontier_absolute.pdf",
        ],
        "text_files": [
            "optimization_report_absolute.txt",
        ],
    },
    "relative_response_surfaces": {
        "base_dir": "response_surfaces",
        "data_files": [
            "surface_predictions_od600_relative.csv",
            "surface_predictions_nd_um_relative.csv",
            "pareto_frontier_relative.csv",
        ],
        "plot_files": [
            "surface_3d_od600_relative.png",
            "surface_3d_od600_relative.pdf",
            "surface_3d_nd_um_relative.png",
            "surface_3d_nd_um_relative.pdf",
            "pareto_frontier_relative.png",
            "pareto_frontier_relative.pdf",
        ],
        "text_files": [
            "optimization_report_relative.txt",
        ],
    },
}


def find_analysis_directories(
    source_data_id: str, output_base: Path
) -> Dict[str, Path]:
    """
    Find analysis directories for a given source data ID.

    Args:
        source_data_id: Source data identifier
        output_base: Base output directory

    Returns:
        Dictionary mapping analysis type to directory path
    """
    # Strip "plate_designs_" prefix if present for pattern matching
    if source_data_id.startswith("plate_designs_"):
        search_id = source_data_id.replace("plate_designs_", "")
    else:
        search_id = source_data_id

    directories = {}

    # Search for analysis directories
    for analysis_type in ["absolute_analysis", "relative_analysis", "absolute_clustering", "relative_clustering"]:
        mode = analysis_type.split("_")[0]  # "absolute" or "relative"
        category = "_".join(analysis_type.split("_")[1:])  # "analysis" or "clustering"

        # Construct directory pattern
        # Analysis: *_experimental_analysis_{mode}
        # Clustering: *_experimental_analysis_clustering_{mode}
        if category == "clustering":
            dir_pattern = f"experimental_analysis_clustering_{mode}"
        else:
            dir_pattern = f"experimental_analysis_{mode}"

        # Try multiple patterns
        patterns = [
            f"{source_data_id}_{dir_pattern}",
            f"{search_id}_{dir_pattern}",
            f"*{search_id}*{dir_pattern}",
        ]

        for pattern in patterns:
            matches = list(output_base.glob(pattern))
            if matches:
                directories[analysis_type] = matches[0]
                break

    return directories


def validate_file_exists(
    directory: Path, filename: str, prefix: str = ""
) -> Tuple[bool, str]:
    """
    Check if a file exists in the directory.

    Args:
        directory: Directory to check
        filename: Filename to check
        prefix: Optional prefix to prepend to filename

    Returns:
        Tuple of (exists: bool, path: str)
    """
    # Try with prefix
    if prefix:
        prefixed_path = directory / f"{prefix}{filename}"
        if prefixed_path.exists():
            return True, str(prefixed_path)

    # Try without prefix
    plain_path = directory / filename
    if plain_path.exists():
        return True, str(plain_path)

    return False, ""


def validate_tsv_file(file_path: Path) -> Tuple[bool, str, int, int]:
    """
    Validate TSV file structure.

    Args:
        file_path: Path to TSV file

    Returns:
        Tuple of (valid: bool, error_msg: str, rows: int, cols: int)
    """
    try:
        df = pd.read_csv(file_path, sep="\t")
        rows = len(df)
        cols = len(df.columns)

        if rows == 0:
            return False, "File is empty (no data rows)", 0, cols

        return True, "", rows, cols
    except Exception as e:
        return False, f"Error reading file: {e}", 0, 0


def validate_analysis_output(
    analysis_type: str, directory: Path, source_data_id: str
) -> Tuple[bool, List[str], List[str]]:
    """
    Validate outputs for a single analysis type.

    Args:
        analysis_type: Type of analysis (e.g., "absolute_analysis")
        directory: Directory containing outputs
        source_data_id: Source data identifier for prefix detection

    Returns:
        Tuple of (all_valid: bool, found_files: List[str], errors: List[str])
    """
    errors = []
    found_files = []

    # Detect file prefix from source_data_id
    prefix = source_data_id.replace("plate_designs_", "")
    if prefix and not prefix.endswith("_"):
        prefix += "_"

    expected = EXPECTED_FILES[analysis_type]

    # Check required files
    for file_type in ["data_files", "plot_files", "text_files"]:
        if file_type not in expected:
            continue

        for filename in expected[file_type]:
            exists, path = validate_file_exists(directory, filename, prefix)

            if not exists:
                errors.append(f"❌ Missing required file: {prefix}{filename}")
            else:
                found_files.append(path)

                # Validate TSV files
                if filename.endswith(".tsv"):
                    valid, error_msg, rows, cols = validate_tsv_file(Path(path))
                    if not valid:
                        errors.append(f"❌ Invalid TSV file {filename}: {error_msg}")
                    else:
                        print(f"    ✓ {filename}: {rows} rows, {cols} columns")

                # Just check existence for other files
                else:
                    print(f"    ✓ {filename}")

    # Check optional files (warnings, not errors)
    if "optional_files" in expected:
        for filename in expected["optional_files"]:
            exists, path = validate_file_exists(directory, filename, prefix)
            if exists:
                found_files.append(path)
                print(f"    ✓ {filename} (optional)")
            else:
                print(f"    ⚠️  Optional file not found: {prefix}{filename}")

    all_valid = len(errors) == 0
    return all_valid, found_files, errors


def validate_response_surfaces(
    analysis_type: str, directory: Path, source_data_id: str
) -> Tuple[bool, List[str], List[str]]:
    """
    Validate response surface outputs (optional).

    Args:
        analysis_type: Type of response surface analysis (e.g., "absolute_response_surfaces")
        directory: Analysis directory containing response_surfaces/ subdirectory
        source_data_id: Source data identifier

    Returns:
        Tuple of (all_valid: bool, found_files: List[str], errors: List[str])
    """
    errors = []
    found_files = []

    expected = RESPONSE_SURFACE_FILES[analysis_type]
    base_dir = expected["base_dir"]

    # Check if response_surfaces directory exists
    surfaces_dir = directory / base_dir
    if not surfaces_dir.exists():
        # Response surfaces are optional - not an error
        return True, [], []

    print(f"  Response surfaces directory: {surfaces_dir}")

    # Check all expected files (all are optional since response surfaces are opt-in)
    for file_type in ["data_files", "plot_files", "text_files"]:
        if file_type not in expected:
            continue

        for filename in expected[file_type]:
            file_path = surfaces_dir / filename

            if file_path.exists():
                found_files.append(str(file_path))

                # Validate CSV files
                if filename.endswith(".csv"):
                    try:
                        df = pd.read_csv(file_path)
                        rows = len(df)
                        cols = len(df.columns)
                        print(f"    ✓ {filename}: {rows} rows, {cols} columns")
                    except Exception as e:
                        errors.append(f"❌ Invalid CSV file {filename}: {e}")
                else:
                    print(f"    ✓ {filename}")
            else:
                print(f"    ⚠️  Optional response surface file not found: {filename}")

    all_valid = len(errors) == 0
    return all_valid, found_files, errors


def main():
    parser = argparse.ArgumentParser(
        description="Validate experimental analysis outputs against schema",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate outputs for asezuran (REE) analysis
  python scripts/validate_analysis_outputs.py \\
      plate_designs_v10_maxprooptblock_long__results_asezuran

  # Validate with custom output directory
  python scripts/validate_analysis_outputs.py \\
      plate_designs_v10_maxprooptblock_long__results \\
      --output-base outputs/
        """,
    )

    parser.add_argument(
        "source_data_id", type=str, help="Source data identifier"
    )

    parser.add_argument(
        "--output-base",
        type=str,
        default="outputs",
        help="Base output directory (default: outputs/)",
    )

    args = parser.parse_args()

    output_base = Path(args.output_base)
    if not output_base.exists():
        print(f"❌ Error: Output directory not found: {output_base}")
        sys.exit(1)

    print("=" * 80)
    print("EXPERIMENTAL ANALYSIS OUTPUT VALIDATION")
    print("=" * 80)
    print()
    print(f"Source Data ID: {args.source_data_id}")
    print(f"Output Base: {output_base}")
    print()

    # Find analysis directories
    print("Finding analysis directories...")
    directories = find_analysis_directories(args.source_data_id, output_base)

    if not directories:
        print(f"❌ Error: No analysis directories found for {args.source_data_id}")
        sys.exit(1)

    for analysis_type, directory in directories.items():
        print(f"  ✓ {analysis_type}: {directory}")
    print()

    # Validate each analysis output
    all_errors = []
    all_found_files = []

    for analysis_type in ["absolute_analysis", "relative_analysis", "absolute_clustering", "relative_clustering"]:
        if analysis_type not in directories:
            error_msg = f"❌ Missing directory: {analysis_type}"
            all_errors.append(error_msg)
            print(error_msg)
            continue

        directory = directories[analysis_type]
        print(f"Validating {analysis_type}:")
        print(f"  Directory: {directory}")

        valid, found_files, errors = validate_analysis_output(
            analysis_type, directory, args.source_data_id
        )

        all_found_files.extend(found_files)
        all_errors.extend(errors)

        if not valid:
            for error in errors:
                print(f"  {error}")

        print()

    # Validate response surfaces (optional)
    print("Validating response surfaces (optional):")
    for response_type in ["absolute_response_surfaces", "relative_response_surfaces"]:
        mode = response_type.split("_")[0]  # "absolute" or "relative"
        analysis_key = f"{mode}_analysis"

        if analysis_key not in directories:
            print(f"  ⏭️  Skipping {response_type} (analysis not found)")
            continue

        directory = directories[analysis_key]
        print(f"  Checking {response_type} in {directory}:")

        valid, found_files, errors = validate_response_surfaces(
            response_type, directory, args.source_data_id
        )

        all_found_files.extend(found_files)
        all_errors.extend(errors)

        if errors:
            for error in errors:
                print(f"  {error}")

    print()

    # Summary
    print("=" * 80)
    if all_errors:
        print("❌ VALIDATION FAILED")
        print("=" * 80)
        print()
        print(f"Found {len(all_errors)} error(s):")
        for error in all_errors:
            print(f"  {error}")
        print()
        sys.exit(1)
    else:
        print("✅ VALIDATION PASSED")
        print("=" * 80)
        print()
        print(f"All required files found and validated ({len(all_found_files)} files)")
        print()
        sys.exit(0)


if __name__ == "__main__":
    main()
