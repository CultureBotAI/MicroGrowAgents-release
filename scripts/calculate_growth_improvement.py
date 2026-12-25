#!/usr/bin/env python3
"""Calculate growth improvement metrics for all conditions vs baseline.

This script computes improvement metrics (absolute, fold-change, percent) for
all experimental conditions compared to the baseline control media.

Usage:
    python scripts/calculate_growth_improvement.py

Outputs:
    outputs/growth_improvement_analysis.tsv
"""

from __future__ import annotations

import argparse
import pandas as pd
from pathlib import Path


def load_data(
    stats_file: Path,
    control_file: Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load OD600 statistics and control statistics.

    Parameters
    ----------
    stats_file : Path
        Path to replicate statistics TSV file
    control_file : Path
        Path to control statistics TSV file

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (condition_stats, control_stats)
    """
    # Load condition statistics
    stats = pd.read_csv(stats_file, sep='\t')

    # Load control statistics
    control = pd.read_csv(control_file, sep='\t', index_col=0)

    return stats, control


def calculate_improvements(
    stats: pd.DataFrame,
    baseline_mean: float,
    baseline_std: float
) -> pd.DataFrame:
    """Calculate improvement metrics for all conditions.

    Parameters
    ----------
    stats : pd.DataFrame
        Condition statistics with OD600 data
    baseline_mean : float
        Baseline (control) OD600 mean
    baseline_std : float
        Baseline (control) OD600 standard deviation

    Returns
    -------
    pd.DataFrame
        Table with improvement metrics
    """
    # Extract relevant columns
    result = pd.DataFrame()

    result['Condition_ID'] = stats['Condition_ID']
    result['Rank'] = stats['OD600_t3_absolute_mean'].rank(ascending=False).astype(int)

    # Current label assignment
    result['Methanol_mM_current'] = stats['Methanol_mM_first']
    result['Succinate_mM_current'] = stats['Succinate_mM_first']

    # Swapped label assignment (if columns are swapped)
    result['Methanol_mM_swapped'] = stats['Succinate_mM_first']
    result['Succinate_mM_swapped'] = stats['Methanol_mM_first']

    # Other ingredients
    result['Total_Phosphate_mM'] = stats['Total_Phosphate_mM_first']
    result['NH4_mM'] = stats['(NH4)2SO4_mM_first']
    result['CoCl2_uM'] = stats['CoCl2_first'] * 1000  # Convert to µM
    result['PQQ_nM'] = stats['PQQ_first'] * 1e6  # Convert to nM

    # Growth measurements
    result['OD600_t3_mean'] = stats['OD600_t3_absolute_mean']
    result['OD600_t3_std'] = stats['OD600_t3_absolute_std']
    result['OD600_t3_cv'] = stats['OD600_t3_absolute_cv']
    result['Replicate_count'] = stats['Replicate_count']

    # Improvement metrics vs baseline
    result['Absolute_improvement'] = stats['OD600_t3_absolute_mean'] - baseline_mean
    result['Fold_change_vs_baseline'] = stats['OD600_t3_absolute_mean'] / baseline_mean
    result['Percent_increase_vs_baseline'] = (
        (stats['OD600_t3_absolute_mean'] - baseline_mean) / baseline_mean * 100
    )

    # Statistical context
    result['Effect_size_vs_baseline'] = (
        (stats['OD600_t3_absolute_mean'] - baseline_mean) / baseline_std
    )

    # Sort by OD600 (highest first)
    result = result.sort_values('OD600_t3_mean', ascending=False)

    return result


def format_summary_stats(
    result: pd.DataFrame,
    baseline_mean: float,
    baseline_std: float,
    baseline_n: int
) -> str:
    """Format summary statistics as text.

    Parameters
    ----------
    result : pd.DataFrame
        Improvement analysis results
    baseline_mean : float
        Baseline OD600 mean
    baseline_std : float
        Baseline OD600 std
    baseline_n : int
        Number of baseline replicates

    Returns
    -------
    str
        Formatted summary text
    """
    # Top condition
    top = result.iloc[0]

    summary = []
    summary.append("=" * 80)
    summary.append("GROWTH IMPROVEMENT ANALYSIS SUMMARY")
    summary.append("=" * 80)
    summary.append("")

    summary.append("BASELINE (ctrl_media):")
    summary.append(f"  OD600_t3: {baseline_mean:.4f} ± {baseline_std:.4f} (n={baseline_n})")
    summary.append("")

    summary.append(f"TOP CONDITION ({top['Condition_ID']}):")
    summary.append(f"  Rank: #1 of {len(result)}")
    summary.append(f"  OD600_t3: {top['OD600_t3_mean']:.4f} ± {top['OD600_t3_std']:.4f}")
    summary.append(f"  Current labels: Methanol={top['Methanol_mM_current']:.1f} mM, "
                   f"Succinate={top['Succinate_mM_current']:.1f} mM")
    summary.append(f"  If swapped:     Methanol={top['Methanol_mM_swapped']:.1f} mM, "
                   f"Succinate={top['Succinate_mM_swapped']:.1f} mM")
    summary.append("")

    summary.append("IMPROVEMENT METRICS:")
    summary.append(f"  Absolute improvement: +{top['Absolute_improvement']:.4f} OD600 units")
    summary.append(f"  Fold-change: {top['Fold_change_vs_baseline']:.2f}×")
    summary.append(f"  Percent increase: +{top['Percent_increase_vs_baseline']:.1f}%")
    summary.append(f"  Effect size: {top['Effect_size_vs_baseline']:.2f} SD")
    summary.append("")

    # Top 10
    summary.append("TOP 10 CONDITIONS:")
    for idx, row in result.head(10).iterrows():
        summary.append(
            f"  #{row['Rank']:2d} {row['Condition_ID']:10s} "
            f"OD={row['OD600_t3_mean']:.4f} "
            f"({row['Fold_change_vs_baseline']:.2f}×, "
            f"+{row['Percent_increase_vs_baseline']:.0f}%)"
        )
    summary.append("")

    # Statistics across all conditions
    summary.append("DISTRIBUTION STATISTICS:")
    summary.append(f"  Mean fold-change: {result['Fold_change_vs_baseline'].mean():.2f}×")
    summary.append(f"  Median fold-change: {result['Fold_change_vs_baseline'].median():.2f}×")
    summary.append(f"  Max fold-change: {result['Fold_change_vs_baseline'].max():.2f}×")
    summary.append(f"  Min fold-change: {result['Fold_change_vs_baseline'].min():.2f}×")
    summary.append(f"  Std fold-change: {result['Fold_change_vs_baseline'].std():.2f}")
    summary.append("")

    # Conditions better than baseline
    better = (result['Fold_change_vs_baseline'] > 1.0).sum()
    worse = (result['Fold_change_vs_baseline'] < 1.0).sum()
    similar = (result['Fold_change_vs_baseline'] == 1.0).sum()

    summary.append("PERFORMANCE vs BASELINE:")
    summary.append(f"  Better (>1.0×): {better} conditions ({better/len(result)*100:.1f}%)")
    summary.append(f"  Worse (<1.0×): {worse} conditions ({worse/len(result)*100:.1f}%)")
    summary.append(f"  Similar (=1.0×): {similar} conditions ({similar/len(result)*100:.1f}%)")
    summary.append("")

    summary.append("=" * 80)

    return "\n".join(summary)


def extract_source_data_id(stats_file: Path) -> str:
    """Extract source data ID from statistics file path.

    Parameters
    ----------
    stats_file : Path
        Path to statistics file

    Returns
    -------
    str
        Source data ID (e.g., "plate_designs_v10_maxprooptblock_long__results")
    """
    # Extract from directory name pattern: {source_data_id}_experimental_analysis_{mode}
    parent_dir = stats_file.parent.name

    # Try to extract source_data_id from pattern
    if "_experimental_analysis_" in parent_dir:
        source_data_id = parent_dir.split("_experimental_analysis_")[0]
    else:
        # Fallback: use parent directory name
        source_data_id = parent_dir

    return source_data_id


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Calculate growth improvement metrics vs baseline"
    )
    parser.add_argument(
        "--stats-file",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv"
        ),
        help="Path to replicate statistics TSV file"
    )
    parser.add_argument(
        "--control-file",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__results_control_statistics.tsv"
        ),
        help="Path to control statistics TSV file"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: auto-detect from stats file)"
    )
    parser.add_argument(
        "--output-base",
        type=Path,
        default=Path("outputs"),
        help="Base output directory (default: outputs/)"
    )

    args = parser.parse_args()

    # Auto-detect source data ID and create output directory
    if args.output_dir is None:
        source_data_id = extract_source_data_id(args.stats_file)
        args.output_dir = args.output_base / f"{source_data_id}_growth_improvement"

    # Set output file paths
    output_tsv = args.output_dir / "growth_improvement_analysis.tsv"
    output_txt = args.output_dir / "growth_improvement_analysis.txt"

    print("\n" + "=" * 80)
    print("GROWTH IMPROVEMENT ANALYSIS")
    print("=" * 80)
    print("\nInput files:")
    print(f"  Statistics: {args.stats_file}")
    print(f"  Control: {args.control_file}")
    print("\nOutput directory:")
    print(f"  {args.output_dir}")
    print("  - growth_improvement_analysis.tsv")
    print("  - growth_improvement_analysis.txt")
    print()

    # Load data
    print("Loading data...")
    stats, control = load_data(args.stats_file, args.control_file)
    print(f"  Loaded {len(stats)} experimental conditions")

    # Get baseline values
    baseline_mean = control.loc['OD600_t3', 'mean']
    baseline_std = control.loc['OD600_t3', 'std']
    baseline_n = int(control.loc['OD600_t3', 'n'])

    print(f"  Baseline: OD600={baseline_mean:.4f} ± {baseline_std:.4f} (n={baseline_n})")

    # Calculate improvements
    print("\nCalculating improvement metrics...")
    result = calculate_improvements(stats, baseline_mean, baseline_std)

    # Add baseline info to metadata
    result.attrs['baseline_mean'] = baseline_mean
    result.attrs['baseline_std'] = baseline_std
    result.attrs['baseline_n'] = baseline_n

    # Save to TSV
    print(f"\nSaving results to {output_tsv}...")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    result.to_csv(output_tsv, sep='\t', index=False, float_format='%.6f')
    print(f"  Saved {len(result)} rows, {len(result.columns)} columns")

    # Print summary
    print()
    summary = format_summary_stats(result, baseline_mean, baseline_std, baseline_n)
    print(summary)

    # Save summary to text file
    with open(output_txt, 'w') as f:
        f.write(summary)
    print(f"\nSummary saved to: {output_txt}")

    print("\n✓ Analysis complete!")


if __name__ == "__main__":
    main()
