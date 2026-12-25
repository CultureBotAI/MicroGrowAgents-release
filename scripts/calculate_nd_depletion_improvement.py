#!/usr/bin/env python3
"""Calculate Nd depletion improvement metrics for all conditions vs baseline.

This script computes Nd depletion improvement (increased consumption) for all
experimental conditions compared to baseline control media.

For Nd_uM measurements (baseline-subtracted):
- MORE NEGATIVE = BETTER (high Nd consumption, lanthanide-dependent growth)
- LESS NEGATIVE/POSITIVE = WORSE (low Nd consumption)

Usage:
    python scripts/calculate_nd_depletion_improvement.py

Outputs:
    outputs/{source_data_id}_nd_depletion_improvement/nd_depletion_improvement_analysis.tsv
    outputs/{source_data_id}_nd_depletion_improvement/nd_depletion_improvement_analysis.txt
"""

from __future__ import annotations

import argparse
import numpy as np
import pandas as pd
from pathlib import Path


def load_data(
    stats_file: Path,
    control_file: Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load Nd_uM statistics and control statistics.

    Parameters
    ----------
    stats_file : Path
        Path to replicate statistics TSV file (with Nd_uM data)
    control_file : Path
        Path to control statistics TSV file (with Nd_uM baseline)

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


def calculate_nd_improvements(
    stats: pd.DataFrame,
    baseline_mean: float,
    baseline_std: float
) -> pd.DataFrame:
    """Calculate Nd depletion improvement metrics for all conditions.

    For Nd depletion, MORE NEGATIVE = BETTER (more Nd consumption).
    So "improvement" means becoming MORE NEGATIVE compared to baseline.

    Parameters
    ----------
    stats : pd.DataFrame
        Condition statistics with Nd_uM data
    baseline_mean : float
        Baseline (control) Nd_uM mean
    baseline_std : float
        Baseline (control) Nd_uM standard deviation

    Returns
    -------
    pd.DataFrame
        Table with Nd depletion improvement metrics
    """
    # Extract relevant columns
    result = pd.DataFrame()

    result['Condition_ID'] = stats['Condition_ID']

    # Rank by Nd_uM (LOWEST/most negative is best)
    result['Rank'] = stats['Nd_uM_t3_absolute_mean'].rank(ascending=True).astype(int)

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

    # Nd depletion measurements
    result['Nd_uM_t3_mean'] = stats['Nd_uM_t3_absolute_mean']
    result['Nd_uM_t3_std'] = stats['Nd_uM_t3_absolute_std']
    result['Nd_uM_t3_cv'] = stats['Nd_uM_t3_absolute_cv']
    result['Replicate_count'] = stats['Replicate_count']

    # Improvement metrics vs baseline
    # For Nd: baseline_mean - condition_mean = improvement
    # (more negative condition means higher consumption = improvement)
    result['Absolute_improvement'] = baseline_mean - stats['Nd_uM_t3_absolute_mean']

    # Fold-change: baseline / condition
    # More negative condition → larger absolute fold-change
    # But need to handle signs carefully
    with np.errstate(divide='ignore', invalid='ignore'):
        fold_change = baseline_mean / stats['Nd_uM_t3_absolute_mean']
        # Replace inf/-inf/nan with meaningful values
        fold_change = fold_change.replace([np.inf, -np.inf], np.nan)
    result['Fold_change_vs_baseline'] = fold_change

    # Percent change: (baseline - condition) / abs(baseline) * 100
    # Positive % = improvement (more negative than baseline)
    # Negative % = worse (less negative than baseline)
    result['Percent_change_vs_baseline'] = (
        (baseline_mean - stats['Nd_uM_t3_absolute_mean']) / abs(baseline_mean) * 100
    )

    # Statistical context
    result['Effect_size_vs_baseline'] = (
        (baseline_mean - stats['Nd_uM_t3_absolute_mean']) / baseline_std
    )

    # Sort by Nd_uM (lowest/most negative first = best depletion)
    result = result.sort_values('Nd_uM_t3_mean', ascending=True)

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
        Nd depletion improvement analysis results
    baseline_mean : float
        Baseline Nd_uM mean
    baseline_std : float
        Baseline Nd_uM std
    baseline_n : int
        Number of baseline replicates

    Returns
    -------
    str
        Formatted summary text
    """
    # Top condition (most negative Nd = best depletion)
    top = result.iloc[0]

    summary = []
    summary.append("=" * 80)
    summary.append("Nd DEPLETION IMPROVEMENT ANALYSIS SUMMARY")
    summary.append("=" * 80)
    summary.append("")

    summary.append("INTERPRETATION:")
    summary.append("  For Nd_uM (baseline-subtracted):")
    summary.append("    - MORE NEGATIVE = BETTER (high Nd consumption)")
    summary.append("    - LESS NEGATIVE/POSITIVE = WORSE (low Nd consumption)")
    summary.append("")

    summary.append("BASELINE (ctrl_media):")
    summary.append(f"  Nd_uM_t3: {baseline_mean:.4f} ± {baseline_std:.4f} µM (n={baseline_n})")
    summary.append("")

    summary.append(f"TOP CONDITION (Best Nd Depletion): {top['Condition_ID']}")
    summary.append(f"  Rank: #1 of {len(result)}")
    summary.append(f"  Nd_uM_t3: {top['Nd_uM_t3_mean']:.4f} ± {top['Nd_uM_t3_std']:.4f} µM")
    summary.append(f"  Current labels: Methanol={top['Methanol_mM_current']:.1f} mM, "
                   f"Succinate={top['Succinate_mM_current']:.1f} mM")
    summary.append(f"  If swapped:     Methanol={top['Methanol_mM_swapped']:.1f} mM, "
                   f"Succinate={top['Succinate_mM_swapped']:.1f} mM")
    summary.append("")

    summary.append("IMPROVEMENT METRICS:")
    summary.append(f"  Absolute improvement: {top['Absolute_improvement']:+.4f} µM")
    summary.append(f"    (Baseline: {baseline_mean:.4f} µM → Best: {top['Nd_uM_t3_mean']:.4f} µM)")
    if not np.isnan(top['Fold_change_vs_baseline']):
        summary.append(f"  Fold-change: {top['Fold_change_vs_baseline']:.2f}×")
    else:
        summary.append("  Fold-change: N/A (division by zero)")
    summary.append(f"  Percent change: {top['Percent_change_vs_baseline']:+.1f}%")
    summary.append(f"  Effect size: {top['Effect_size_vs_baseline']:.2f} SD")
    summary.append("")

    # Top 10 conditions (most negative Nd = best depletion)
    summary.append("TOP 10 CONDITIONS (Best Nd Depletion):")
    for idx, row in result.head(10).iterrows():
        fc_str = f"{row['Fold_change_vs_baseline']:.2f}×" if not np.isnan(row['Fold_change_vs_baseline']) else "N/A"
        summary.append(
            f"  #{row['Rank']:2d} {row['Condition_ID']:10s} "
            f"Nd={row['Nd_uM_t3_mean']:+.4f} µM "
            f"({fc_str}, {row['Percent_change_vs_baseline']:+.0f}%)"
        )
    summary.append("")

    # Statistics across all conditions
    summary.append("DISTRIBUTION STATISTICS:")
    summary.append(f"  Mean Nd_uM: {result['Nd_uM_t3_mean'].mean():.4f} µM")
    summary.append(f"  Median Nd_uM: {result['Nd_uM_t3_mean'].median():.4f} µM")
    summary.append(f"  Most negative (best): {result['Nd_uM_t3_mean'].min():.4f} µM")
    summary.append(f"  Least negative (worst): {result['Nd_uM_t3_mean'].max():.4f} µM")
    summary.append(f"  Std Nd_uM: {result['Nd_uM_t3_mean'].std():.4f} µM")
    summary.append("")

    # Conditions better than baseline
    better = (result['Nd_uM_t3_mean'] < baseline_mean).sum()
    worse = (result['Nd_uM_t3_mean'] > baseline_mean).sum()
    similar = (result['Nd_uM_t3_mean'] == baseline_mean).sum()

    summary.append("PERFORMANCE vs BASELINE:")
    summary.append(f"  Better (more negative): {better} conditions ({better/len(result)*100:.1f}%)")
    summary.append(f"  Worse (less negative): {worse} conditions ({worse/len(result)*100:.1f}%)")
    summary.append(f"  Similar (same): {similar} conditions ({similar/len(result)*100:.1f}%)")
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
        Source data ID (e.g., "plate_designs_v10_maxprooptblock_long__results_asezuran")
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
        description="Calculate Nd depletion improvement metrics vs baseline"
    )
    parser.add_argument(
        "--stats-file",
        type=Path,
        default=Path(
            "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/"
            "v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv"
        ),
        help="Path to Nd replicate statistics TSV file"
    )
    parser.add_argument(
        "--control-file",
        type=Path,
        default=None,
        help="Path to Nd control statistics TSV file (optional, defaults to 0.0 baseline)"
    )
    parser.add_argument(
        "--baseline-mean",
        type=float,
        default=0.0,
        help="Baseline Nd_uM mean (default: 0.0 for baseline-subtracted data)"
    )
    parser.add_argument(
        "--baseline-std",
        type=float,
        default=1.0,
        help="Baseline Nd_uM std (default: 1.0 for effect size calculation)"
    )
    parser.add_argument(
        "--baseline-n",
        type=int,
        default=12,
        help="Number of baseline replicates (default: 12)"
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
        args.output_dir = args.output_base / f"{source_data_id}_nd_depletion_improvement"

    # Set output file paths
    output_tsv = args.output_dir / "nd_depletion_improvement_analysis.tsv"
    output_txt = args.output_dir / "nd_depletion_improvement_analysis.txt"

    print("\n" + "=" * 80)
    print("Nd DEPLETION IMPROVEMENT ANALYSIS")
    print("=" * 80)
    print("\nInput files:")
    print(f"  Statistics: {args.stats_file}")
    print(f"  Control: {args.control_file}")
    print("\nOutput directory:")
    print(f"  {args.output_dir}")
    print("  - nd_depletion_improvement_analysis.tsv")
    print("  - nd_depletion_improvement_analysis.txt")
    print()

    # Load data
    print("Loading data...")

    # Load condition statistics
    stats = pd.read_csv(args.stats_file, sep='\t')
    print(f"  Loaded {len(stats)} experimental conditions")

    # Get baseline values
    if args.control_file and args.control_file.exists():
        print(f"  Loading control data from: {args.control_file}")
        control = pd.read_csv(args.control_file, sep='\t', index_col=0)
        baseline_mean = control.loc['Nd_uM_t3', 'mean']
        baseline_std = control.loc['Nd_uM_t3', 'std']
        baseline_n = int(control.loc['Nd_uM_t3', 'n'])
    else:
        print("  Using baseline-subtracted data (control = 0.0 µM reference)")
        baseline_mean = args.baseline_mean
        baseline_std = args.baseline_std
        baseline_n = args.baseline_n

    print(f"  Baseline: Nd_uM={baseline_mean:.4f} ± {baseline_std:.4f} µM (n={baseline_n})")

    # Calculate improvements
    print("\nCalculating Nd depletion improvement metrics...")
    result = calculate_nd_improvements(stats, baseline_mean, baseline_std)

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
