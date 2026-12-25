"""
Statistical analysis of plate reader data with replicate processing.

Handles:
- Replicate averaging and statistics (mean, std, CV)
- Control well normalization (background subtraction)
- Outlier detection (Z-score, IQR methods)
- Growth metrics (max OD, lag phase, growth rate)
- Export of processed datasets

Usage:
    uv run python scripts/analyze_plate_replicates.py data/experimental/v1/
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

# Add parent directory to path for importing microgrowagents module
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from microgrowagents.utils.checksums import (
    append_to_central_manifest,
    compute_directory_checksums,
    save_checksums_manifest,
    validate_checksum_manifest,
)


def load_plate_data(data_dir: Path) -> pd.DataFrame:
    """
    Load and merge all three plate files.

    Harmonizes timepoint naming:
    - Plate 1/2: OD600_t1, OD600_t2, OD600_t3
    - Plate 3: OD600_17hrs, OD600_30hrs, OD600_46hrs → renamed to t1/t2/t3

    Parameters
    ----------
    data_dir : Path
        Directory containing plate1.tsv, plate2.tsv, plate3.tsv

    Returns
    -------
    pd.DataFrame
        Combined data from all plates with standardized columns
    """
    plates = []

    for plate_num in [1, 2, 3]:
        df = pd.read_csv(data_dir / f"plate{plate_num}.tsv", sep="\t")
        df["Plate"] = f"Plate_{plate_num}"

        # Standardize timepoint naming for Plate 3
        if plate_num == 3:
            df.rename(columns={
                "OD600_17hrs": "OD600_t1",
                "OD600_30hrs": "OD600_t2",
                "OD600_46hrs": "OD600_t3",
            }, inplace=True)

        # Drop empty column
        if "Unnamed: 12" in df.columns:
            df.drop(columns=["Unnamed: 12"], inplace=True)

        plates.append(df)

    return pd.concat(plates, ignore_index=True)


def calculate_control_statistics(df: pd.DataFrame) -> dict:
    """
    Calculate statistics for control wells.

    Control wells have Condition_ID == 'ctrl_media' or Replicate == 0

    Parameters
    ----------
    df : pd.DataFrame
        Plate data with control wells

    Returns
    -------
    dict
        Control statistics: mean, std, median, range for each timepoint
    """
    controls = df[df["Condition_ID"] == "ctrl_media"].copy()

    stats_dict = {}
    for tp in ["OD600_t1", "OD600_t2", "OD600_t3"]:
        stats_dict[tp] = {
            "mean": controls[tp].mean(),
            "std": controls[tp].std(),
            "median": controls[tp].median(),
            "min": controls[tp].min(),
            "max": controls[tp].max(),
            "n": len(controls),
        }

    return stats_dict


def normalize_by_controls(
    df: pd.DataFrame,
    control_stats: dict,
    method: str = "subtract_mean"
) -> pd.DataFrame:
    """
    DEPRECATED: Use process_by_controls() instead.

    Normalize experimental data using control well statistics.

    Parameters
    ----------
    df : pd.DataFrame
        Experimental data
    control_stats : dict
        Control well statistics from calculate_control_statistics()
    method : str
        Normalization method:
        - "subtract_mean": OD_norm = OD - control_mean
        - "divide_mean": OD_norm = OD / control_mean
        - "zscore": OD_norm = (OD - control_mean) / control_std

    Returns
    -------
    pd.DataFrame
        Data with additional columns: OD600_t1_norm, OD600_t2_norm, OD600_t3_norm
    """
    df_norm = df.copy()

    for tp in ["OD600_t1", "OD600_t2", "OD600_t3"]:
        if method == "subtract_mean":
            df_norm[f"{tp}_norm"] = df_norm[tp] - control_stats[tp]["mean"]
        elif method == "divide_mean":
            df_norm[f"{tp}_norm"] = df_norm[tp] / control_stats[tp]["mean"]
        elif method == "zscore":
            df_norm[f"{tp}_norm"] = (
                df_norm[tp] - control_stats[tp]["mean"]
            ) / control_stats[tp]["std"]
        else:
            raise ValueError(f"Unknown normalization method: {method}")

    return df_norm


def process_by_controls(
    df: pd.DataFrame,
    control_stats: dict,
    mode: str = "absolute"
) -> pd.DataFrame:
    """
    Process experimental data based on analysis mode.

    This function supports two analysis modes:
    1. Absolute: Use raw OD600 values (no control subtraction)
    2. Relative: Calculate relative metrics comparing to control baseline

    Parameters
    ----------
    df : pd.DataFrame
        Experimental data with OD600 columns
    control_stats : dict
        Control well statistics from calculate_control_statistics()
    mode : str
        Analysis mode (default: "absolute"):
        - "absolute": Use raw OD600 values directly
        - "relative": Calculate fold-change, difference, and percent change vs controls

    Returns
    -------
    pd.DataFrame
        Data with mode-specific processed columns:
        - Absolute mode: OD600_t1_absolute, OD600_t2_absolute, OD600_t3_absolute
        - Relative mode: OD600_t*_fold_change, OD600_t*_difference, OD600_t*_pct_change

    Raises
    ------
    ValueError
        If mode is not "absolute" or "relative"

    Examples
    --------
    >>> # Absolute analysis (raw OD600)
    >>> df_abs = process_by_controls(df, control_stats, mode="absolute")
    >>> # Values match raw OD600
    >>> assert (df_abs["OD600_t1_absolute"] == df["OD600_t1"]).all()

    >>> # Relative analysis (variation vs baseline)
    >>> df_rel = process_by_controls(df, control_stats, mode="relative")
    >>> # Fold-change shows 2x improvement
    >>> mpob_040 = df_rel[df_rel["Condition_ID"] == "MPOB_040"]
    >>> assert mpob_040["OD600_t3_fold_change"].mean() == 2.0
    """
    df_processed = df.copy()

    if mode == "absolute":
        # Absolute mode: use raw OD600 values (no subtraction)
        for tp in ["OD600_t1", "OD600_t2", "OD600_t3"]:
            df_processed[f"{tp}_absolute"] = df_processed[tp]

    elif mode == "relative":
        # Relative mode: calculate multiple relative metrics vs control baseline
        for tp in ["OD600_t1", "OD600_t2", "OD600_t3"]:
            baseline = control_stats[tp]["mean"]

            # Fold-change (primary relative metric)
            df_processed[f"{tp}_fold_change"] = df_processed[tp] / baseline

            # Difference from baseline
            df_processed[f"{tp}_difference"] = df_processed[tp] - baseline

            # Percent change
            df_processed[f"{tp}_pct_change"] = (
                (df_processed[tp] - baseline) / baseline * 100
            )

    else:
        raise ValueError(
            f"Unknown analysis mode: {mode}. "
            f"Must be 'absolute' or 'relative'."
        )

    return df_processed


def detect_outliers(
    values: np.ndarray,
    method: str = "zscore",
    threshold: float = 3.0
) -> np.ndarray:
    """
    Detect outliers in replicate measurements.

    Parameters
    ----------
    values : np.ndarray
        Array of replicate values
    method : str
        Detection method: "zscore" or "iqr"
    threshold : float
        Z-score threshold (default: 3.0) or IQR multiplier (default: 1.5)

    Returns
    -------
    np.ndarray
        Boolean array where True indicates outlier
    """
    if method == "zscore":
        z_scores = np.abs(stats.zscore(values, nan_policy="omit"))
        return z_scores > threshold

    elif method == "iqr":
        q1, q3 = np.percentile(values, [25, 75])
        iqr = q3 - q1
        lower = q1 - threshold * iqr
        upper = q3 + threshold * iqr
        return (values < lower) | (values > upper)

    else:
        raise ValueError(f"Unknown outlier method: {method}")


def calculate_replicate_statistics(
    df: pd.DataFrame,
    use_normalized: bool = True,
    remove_outliers: bool = False,
    mode: str = "absolute"
) -> pd.DataFrame:
    """
    Calculate statistics across replicates for each condition.

    Parameters
    ----------
    df : pd.DataFrame
        Plate data (processed with absolute or relative mode)
    use_normalized : bool
        DEPRECATED: Use mode parameter instead
    remove_outliers : bool
        Remove outliers before calculating statistics
    mode : str
        Analysis mode: "absolute" or "relative"
        - "absolute": Use OD600_t*_absolute columns
        - "relative": Use OD600_t*_fold_change columns (primary relative metric)

    Returns
    -------
    pd.DataFrame
        Summary statistics per condition:
        - Condition_ID
        - n_replicates
        - mean_OD600 (t1, t2, t3) - mode-specific suffix
        - std_OD600 (t1, t2, t3)
        - cv_OD600 (coefficient of variation, t1, t2, t3)
        - max_OD600 (maximum across timepoints)
        - Ingredient concentrations (first value)
    """
    # Exclude controls from replicate analysis
    exp_data = df[df["Condition_ID"] != "ctrl_media"].copy()

    # Select OD600 columns based on mode
    if mode == "absolute":
        od_cols = ["OD600_t1_absolute", "OD600_t2_absolute", "OD600_t3_absolute"]
        suffix = "absolute"
    elif mode == "relative":
        # Use fold_change as primary relative metric for statistics
        od_cols = ["OD600_t1_fold_change", "OD600_t2_fold_change", "OD600_t3_fold_change"]
        suffix = "fold_change"
    elif use_normalized:
        # Backward compatibility for old "normalized" mode
        od_cols = ["OD600_t1_norm", "OD600_t2_norm", "OD600_t3_norm"]
        suffix = "norm"
    else:
        # Backward compatibility for raw mode
        od_cols = ["OD600_t1", "OD600_t2", "OD600_t3"]
        suffix = ""

    # Group by condition
    grouped = exp_data.groupby("Condition_ID")

    # Aggregate statistics
    agg_dict = {"Replicate": "count"}  # Count replicates

    # Add OD600 statistics
    for col in od_cols:
        agg_dict[col] = ["mean", "std"]  # type: ignore[assignment]

    # Add ingredient concentrations (take first value per condition)
    ingredient_cols = [
        "Total_Phosphate_mM",
        "(NH4)2SO4_mM",
        "CoCl2",
        "Succinate_mM",
        "Methanol_mM",
        "PQQ",
    ]
    for col in ingredient_cols:
        agg_dict[col] = "first"

    summary = grouped.agg(agg_dict).reset_index()

    # Flatten column names
    new_columns = ["_".join(col).strip("_") if col[1] else col[0]
                   for col in summary.columns.values]
    summary.columns = new_columns  # type: ignore[assignment]

    # Calculate coefficient of variation (CV = std/mean)
    for tp in ["t1", "t2", "t3"]:
        if suffix:
            mean_col = f"OD600_{tp}_{suffix}_mean"
            std_col = f"OD600_{tp}_{suffix}_std"
            cv_col = f"OD600_{tp}_{suffix}_cv"
        else:
            mean_col = f"OD600_{tp}_mean"
            std_col = f"OD600_{tp}_std"
            cv_col = f"OD600_{tp}_cv"

        # Avoid division by zero
        summary[cv_col] = np.where(
            summary[mean_col] > 0,
            summary[std_col] / summary[mean_col],
            np.nan
        )

    # Calculate max OD600 across timepoints
    if suffix:
        summary[f"max_OD600_{suffix}"] = summary[[
            f"OD600_t1_{suffix}_mean",
            f"OD600_t2_{suffix}_mean",
            f"OD600_t3_{suffix}_mean"
        ]].max(axis=1)
    else:
        summary["max_OD600"] = summary[[
            "OD600_t1_mean",
            "OD600_t2_mean",
            "OD600_t3_mean"
        ]].max(axis=1)

    return summary


def calculate_growth_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate growth-related metrics for each condition.

    Metrics:
    - max_OD: Maximum OD600 across all timepoints
    - final_OD: OD600 at last timepoint
    - delta_OD: Change from t1 to t3
    - growth_rate: Approximate exponential growth rate

    Parameters
    ----------
    df : pd.DataFrame
        Plate data with OD600 columns

    Returns
    -------
    pd.DataFrame
        Data with additional growth metric columns
    """
    # Calculate per-replicate metrics
    df_metrics = df.copy()

    # Max OD across timepoints
    df_metrics["max_OD"] = df_metrics[["OD600_t1", "OD600_t2", "OD600_t3"]].max(axis=1)

    # Final OD
    df_metrics["final_OD"] = df_metrics["OD600_t3"]

    # Delta OD (growth from t1 to t3)
    df_metrics["delta_OD"] = df_metrics["OD600_t3"] - df_metrics["OD600_t1"]

    # Approximate growth rate (assuming exponential phase)
    # r ≈ ln(OD_t3 / OD_t1) / time_interval
    # Note: time_interval unknown, so this is relative growth rate
    df_metrics["growth_rate"] = np.log(
        df_metrics["OD600_t3"] / df_metrics["OD600_t1"]
    )

    return df_metrics


def export_results(
    df_raw: pd.DataFrame,
    df_processed: pd.DataFrame,
    summary_stats: pd.DataFrame,
    control_stats: dict,
    output_dir: Path,
    output_prefix: str = "",
    mode: str = "absolute"
):
    """
    Export all processed datasets and summary statistics.

    Exports (with optional prefix and mode suffix):
    - {prefix}processed_data_raw.tsv: Raw data with growth metrics
    - {prefix}processed_data_{mode}.tsv: Processed data (absolute or relative)
    - {prefix}replicate_statistics_{mode}.tsv: Summary statistics per condition
    - {prefix}control_statistics.tsv: Control well statistics

    Parameters
    ----------
    df_raw : pd.DataFrame
        Raw data with growth metrics
    df_processed : pd.DataFrame
        Processed data (absolute or relative mode)
    summary_stats : pd.DataFrame
        Summary statistics per condition
    control_stats : dict
        Control well statistics
    output_dir : Path
        Output directory path
    output_prefix : str
        Prefix for output files (default: "")
    mode : str
        Analysis mode: "absolute" or "relative"
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Export raw data (same for both modes)
    df_raw.to_csv(output_dir / f"{output_prefix}processed_data_raw.tsv", sep="\t", index=False)

    # Export processed data with mode suffix
    df_processed.to_csv(
        output_dir / f"{output_prefix}processed_data_{mode}.tsv", sep="\t", index=False
    )

    # Export summary statistics with mode suffix
    summary_stats.to_csv(
        output_dir / f"{output_prefix}replicate_statistics_{mode}.tsv", sep="\t", index=False
    )

    # Export control statistics (same for both modes)
    control_df = pd.DataFrame(control_stats).T
    control_df.to_csv(output_dir / f"{output_prefix}control_statistics.tsv", sep="\t")

    print(f"\nExported results to {output_dir}/")
    print(f"  - {output_prefix}processed_data_raw.tsv ({len(df_raw)} rows)")
    print(f"  - {output_prefix}processed_data_{mode}.tsv ({len(df_processed)} rows)")
    print(f"  - {output_prefix}replicate_statistics_{mode}.tsv ({len(summary_stats)} rows)")
    print(f"  - {output_prefix}control_statistics.tsv (3 timepoints)")


def main():
    """Command-line interface for plate data analysis."""
    parser = argparse.ArgumentParser(
        description="Statistical analysis of plate reader data with dual-mode support"
    )

    parser.add_argument(
        "data_dir",
        help="Directory containing plate TSV files"
    )

    parser.add_argument(
        "--output-dir",
        default="outputs/experimental_analysis/",
        help="Output directory for results (default: outputs/experimental_analysis/)"
    )

    parser.add_argument(
        "--source-data-id",
        type=str,
        default=None,
        help="Source data identifier for output file prefixing (auto-detected if not provided)"
    )

    parser.add_argument(
        "--mode",
        choices=["absolute", "relative"],
        default="absolute",
        help="Analysis mode: absolute (raw OD600) or relative (variation vs baseline)"
    )

    parser.add_argument(
        "--normalization",
        choices=["subtract_mean", "divide_mean", "zscore"],
        default="subtract_mean",
        help="DEPRECATED: Use --mode instead. Control normalization method (default: subtract_mean)"
    )

    parser.add_argument(
        "--checksum-manifest", type=Path, default=None,
        help="Central checksum destination (default: the repository's data/checksums.txt)"
    )

    args = parser.parse_args()
    if args.checksum_manifest is not None:
        try:
            validate_checksum_manifest(args.checksum_manifest)
        except (ValueError, OSError) as exc:
            parser.error(f"--checksum-manifest: {exc}")

    data_dir = Path(args.data_dir)

    # Extract source_data_id from data_dir if not provided
    source_data_id = args.source_data_id
    if source_data_id is None:
        source_data_id = data_dir.name

    # Construct output directory with source_data_id prefix and mode suffix
    # Pattern: outputs/{source_data_id}_experimental_analysis_{mode}/
    output_base = Path(args.output_dir)
    output_base_str = str(output_base).rstrip('/')

    # Determine final output directory based on whether it's the default or custom
    if args.output_dir == "outputs/experimental_analysis/" or output_base_str.endswith("/experimental_analysis"):
        # Default case OR custom path ending with "experimental_analysis":
        # construct full path with source_data_id prefix and mode suffix
        # Example: outputs/plate_designs_v10_..._experimental_analysis_absolute/
        output_dir = output_base.parent / f"{source_data_id}_experimental_analysis_{args.mode}"
    else:
        # Custom output_dir provided: use as-is if it already ends with mode suffix,
        # otherwise append the mode suffix
        if not output_base_str.endswith(f"_{args.mode}"):
            # Append mode suffix
            output_dir = Path(output_base_str + f"_{args.mode}")
        else:
            # Already has mode suffix, use as-is
            output_dir = output_base

    # Generate output file prefix (for files within the directory)
    output_prefix = source_data_id.replace("plate_designs_", "")
    if not output_prefix.endswith("_"):
        output_prefix += "_"

    print("="*80)
    print(f"Plate Data Statistical Analysis - {args.mode.upper()} MODE")
    print("="*80)
    print()
    print(f"🏷️  Source Data ID: {source_data_id}")
    print(f"🏷️  Output Prefix: {output_prefix}")
    print(f"📊 Analysis Mode: {args.mode}")
    if args.mode == "absolute":
        print("   → Using raw OD600 values (no control subtraction)")
    else:
        print("   → Calculating relative metrics (variation vs baseline)")
    print()

    # Compute input data checksums BEFORE loading
    print("Computing input data checksums...")
    input_checksums = compute_directory_checksums(data_dir)
    print(f"  ✓ Checksummed {input_checksums['total_files']} files ({input_checksums['total_size_bytes']} bytes)")
    print()

    # Load data
    print("Loading plate data...")
    df = load_plate_data(data_dir)
    print(f"  Loaded {len(df)} wells from 3 plates")
    print()

    # Calculate control statistics
    print("Analyzing control wells (baseline media)...")
    control_stats = calculate_control_statistics(df)
    for tp, tp_stats in control_stats.items():
        print(f"  {tp}: mean={tp_stats['mean']:.4f}, std={tp_stats['std']:.4f}, n={tp_stats['n']}")
    print()

    # Process by mode
    print(f"Processing data ({args.mode} mode)...")
    df_processed = process_by_controls(df, control_stats, mode=args.mode)
    print(f"  ✓ {args.mode.capitalize()} columns added")
    print()

    # Calculate growth metrics on raw data
    print("Calculating growth metrics...")
    df_raw = calculate_growth_metrics(df)
    print("  ✓ Growth metrics calculated")
    print()

    # Calculate replicate statistics with mode
    print("Calculating replicate statistics...")
    summary_stats = calculate_replicate_statistics(df_processed, mode=args.mode)
    print(f"  ✓ Statistics calculated for {len(summary_stats)} conditions")
    print()

    # Export results with mode suffix
    export_results(
        df_raw, df_processed, summary_stats, control_stats,
        output_dir, output_prefix, mode=args.mode
    )

    # Save checksums to output directory and central manifest
    print("Saving input data checksums...")
    checksums_file = output_dir / "input_data_checksums.json"
    save_checksums_manifest(input_checksums, checksums_file)
    print(f"  ✓ Saved to {checksums_file}")

    # Append to central manifest (data/checksums.txt)
    append_to_central_manifest(input_checksums, manifest_path=args.checksum_manifest)
    print(f"  ✓ Appended to {args.checksum_manifest or 'data/checksums.txt'}")
    print()

    print("✅ Analysis complete!")
    print(f"📁 Results saved to: {output_dir}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
