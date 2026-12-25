"""Euclidean distance-based exploratory analysis.

Computes pairwise Euclidean distances between experimental conditions
in ingredient space, measurement space, and combined space. Generates
visualizations and identifies nearest neighbors.
"""

import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from scipy.spatial.distance import pdist, squareform
from sklearn.preprocessing import StandardScaler
from typing import List, Optional


# ── Constants ─────────────────────────────────────────────────────────────────

INGREDIENT_COLS = [
    "Total_Phosphate_mM_first",
    "(NH4)2SO4_mM_first",
    "CoCl2_first",
    "Succinate_mM_first",
    "Methanol_mM_first",
    "PQQ_first",
]


# ── Helper functions ──────────────────────────────────────────────────────────

def get_measurement_cols(mode: str, df: Optional[pd.DataFrame] = None) -> List[str]:
    """Get measurement columns based on analysis mode.

    Parameters
    ----------
    mode : str
        Analysis mode ('absolute' or 'relative')
    df : pd.DataFrame, optional
        Dataframe to auto-detect measurement columns from. If provided,
        will detect whether OD600 or Nd_uM columns are available.

    Returns
    -------
    list[str]
        List of measurement column names

    Raises
    ------
    ValueError
        If mode is not 'absolute' or 'relative'

    Examples
    --------
    >>> get_measurement_cols("absolute")
    ['OD600_t1_absolute_mean', 'OD600_t2_absolute_mean', 'OD600_t3_absolute_mean']
    >>> get_measurement_cols("relative")
    ['OD600_t1_fold_change_mean', 'OD600_t2_fold_change_mean', 'OD600_t3_fold_change_mean']
    """
    if mode == "absolute":
        suffix = "absolute"
    elif mode == "relative":
        suffix = "fold_change"
    else:
        raise ValueError(f"Invalid mode: {mode}")

    # Default to OD600
    measurement_type = "OD600"

    # Auto-detect measurement type if dataframe provided
    if df is not None:
        # Check for Nd_uM columns first (lanthanide datasets)
        if f"Nd_uM_t1_{suffix}_mean" in df.columns:
            measurement_type = "Nd_uM"
        # Otherwise default to OD600
        elif f"OD600_t1_{suffix}_mean" in df.columns:
            measurement_type = "OD600"
        else:
            # Try to find any measurement columns
            for col in df.columns:
                if f"_t1_{suffix}_mean" in col:
                    measurement_type = col.split("_t1_")[0]
                    break

    return [
        f"{measurement_type}_t1_{suffix}_mean",
        f"{measurement_type}_t2_{suffix}_mean",
        f"{measurement_type}_t3_{suffix}_mean",
    ]


def compute_distance_matrix(
    df: pd.DataFrame,
    feature_cols: List[str],
    standardize: bool = True,
) -> pd.DataFrame:
    """Compute pairwise Euclidean distance matrix.

    Parameters
    ----------
    df : pd.DataFrame
        Data with Condition_ID column and feature columns
    feature_cols : list[str]
        Column names to use for distance calculation
    standardize : bool
        If True, z-score normalize features before computing distances

    Returns
    -------
    pd.DataFrame
        Square distance matrix (n_conditions × n_conditions)

    Examples
    --------
    >>> df = pd.DataFrame({
    ...     'Condition_ID': ['C1', 'C2', 'C3'],
    ...     'A': [0.0, 1.0, 2.0],
    ...     'B': [0.0, 0.0, 0.0],
    ... })
    >>> dist = compute_distance_matrix(df, ['A', 'B'], standardize=False)
    >>> float(dist.loc['C1', 'C2'])
    1.0
    """
    # Extract feature matrix
    X = df[feature_cols].astype(float).values

    # Median-impute NaNs (e.g. the t1 column when the round-2 adapter masks it
    # for the documented Nd t1 calibration bias). scipy.cluster.linkage rejects
    # any non-finite entries downstream, so guard here.
    if np.isnan(X).any():
        col_medians = np.nanmedian(X, axis=0)
        # If an entire column is NaN, fall back to 0 so the standardiser
        # doesn't divide by zero std.
        col_medians = np.where(np.isnan(col_medians), 0.0, col_medians)
        inds = np.where(np.isnan(X))
        X[inds] = np.take(col_medians, inds[1])

    # Standardize if requested
    if standardize:
        scaler = StandardScaler()
        X = scaler.fit_transform(X)

    # Compute pairwise distances
    distances = pdist(X, metric='euclidean')
    dist_matrix = squareform(distances)

    # Return as DataFrame with condition IDs
    return pd.DataFrame(
        dist_matrix,
        index=df['Condition_ID'],
        columns=df['Condition_ID']
    )


def find_nearest_neighbors(
    dist_matrix: pd.DataFrame,
    k: int = 5
) -> pd.DataFrame:
    """Find k-nearest neighbors for each condition.

    Parameters
    ----------
    dist_matrix : pd.DataFrame
        Square distance matrix
    k : int
        Number of neighbors to find

    Returns
    -------
    pd.DataFrame
        Columns: Condition_ID, nearest_neighbor_{1..k}, distance_{1..k}

    Examples
    --------
    >>> dist = pd.DataFrame(
    ...     [[0.0, 1.0, 5.0],
    ...      [1.0, 0.0, 4.0],
    ...      [5.0, 4.0, 0.0]],
    ...     index=['C1', 'C2', 'C3'],
    ...     columns=['C1', 'C2', 'C3']
    ... )
    >>> neighbors = find_nearest_neighbors(dist, k=1)
    >>> neighbors.loc[neighbors['Condition_ID'] == 'C1', 'nearest_neighbor_1'].values[0]
    'C2'
    """
    neighbors = []

    for condition in dist_matrix.index:
        # Get distances to all other conditions
        dists = dist_matrix.loc[condition].drop(condition)
        # Sort by distance
        sorted_dists = dists.sort_values()
        # Take top k
        top_k = sorted_dists.head(k)

        row = {'Condition_ID': condition}
        for i, (neighbor, distance) in enumerate(top_k.items(), 1):
            row[f'nearest_neighbor_{i}'] = neighbor
            row[f'distance_{i}'] = distance

        neighbors.append(row)

    return pd.DataFrame(neighbors)


def compute_distance_summary(dist_matrix: pd.DataFrame) -> pd.DataFrame:
    """Compute summary statistics for each condition's distances.

    Parameters
    ----------
    dist_matrix : pd.DataFrame
        Square distance matrix

    Returns
    -------
    pd.DataFrame
        Columns: Condition_ID, mean_distance, median_distance, std_distance,
                 min_distance, max_distance

    Examples
    --------
    >>> dist = pd.DataFrame(
    ...     [[0.0, 1.0, 2.0],
    ...      [1.0, 0.0, 3.0],
    ...      [2.0, 3.0, 0.0]],
    ...     index=['C1', 'C2', 'C3'],
    ...     columns=['C1', 'C2', 'C3']
    ... )
    >>> summary = compute_distance_summary(dist)
    >>> float(summary.loc[summary['Condition_ID'] == 'C1', 'mean_distance'].values[0])
    1.5
    """
    summary = []

    for condition in dist_matrix.index:
        # Exclude self (diagonal = 0)
        dists = dist_matrix.loc[condition].drop(condition)

        summary.append({
            'Condition_ID': condition,
            'mean_distance': dists.mean(),
            'median_distance': dists.median(),
            'std_distance': dists.std(),
            'min_distance': dists.min(),
            'max_distance': dists.max(),
        })

    return pd.DataFrame(summary)


def plot_distance_heatmap(
    dist_matrix: pd.DataFrame,
    output_path: Path,
    title: str
) -> None:
    """Generate hierarchical clustered heatmap of distance matrix.

    Parameters
    ----------
    dist_matrix : pd.DataFrame
        Square distance matrix
    output_path : Path
        Output path without extension (will save .pdf and .png)
    title : str
        Plot title
    """
    fig = sns.clustermap(
        dist_matrix,
        cmap='viridis',
        figsize=(12, 10),
        cbar_kws={'label': 'Euclidean Distance'},
        xticklabels=False,  # Too many conditions to show labels
        yticklabels=False,
    )

    fig.fig.suptitle(title, fontsize=14, fontweight='bold', y=0.98)

    for ext in ['pdf', 'png']:
        fig.savefig(f"{output_path}.{ext}", dpi=150, bbox_inches='tight')

    plt.close()


def plot_distance_distribution(
    dist_matrix: pd.DataFrame,
    output_path: Path,
    title: str
) -> None:
    """Plot distribution of pairwise distances.

    Parameters
    ----------
    dist_matrix : pd.DataFrame
        Square distance matrix
    output_path : Path
        Output path without extension (will save .pdf and .png)
    title : str
        Plot title
    """
    # Extract upper triangle (exclude diagonal, avoid duplicates)
    mask = np.triu(np.ones_like(dist_matrix), k=1).astype(bool)
    distances = dist_matrix.values[mask]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Histogram
    axes[0].hist(distances, bins=50, edgecolor='black', alpha=0.7)
    axes[0].set_xlabel('Euclidean Distance', fontsize=11)
    axes[0].set_ylabel('Frequency', fontsize=11)
    axes[0].set_title('Distance Distribution', fontsize=12, fontweight='bold')
    axes[0].axvline(np.median(distances), color='red', linestyle='--',
                    label=f'Median: {np.median(distances):.2f}')
    axes[0].legend()

    # Box plot
    axes[1].boxplot(distances, vert=True)
    axes[1].set_ylabel('Euclidean Distance', fontsize=11)
    axes[1].set_title('Distance Statistics', fontsize=12, fontweight='bold')
    axes[1].grid(axis='y', alpha=0.3)

    fig.suptitle(title, fontsize=14, fontweight='bold', y=1.02)
    plt.tight_layout()

    for ext in ['pdf', 'png']:
        plt.savefig(f"{output_path}.{ext}", dpi=150, bbox_inches='tight')

    plt.close()


# ── Main analysis ─────────────────────────────────────────────────────────────

def main():
    """Run Euclidean distance exploratory analysis."""
    parser = argparse.ArgumentParser(
        description="Euclidean distance exploratory analysis"
    )
    parser.add_argument(
        "stats_file",
        type=Path,
        help="Replicate statistics TSV file"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Output directory for distance analysis"
    )
    parser.add_argument(
        "--mode",
        choices=["absolute", "relative"],
        default="absolute",
        help="Analysis mode (absolute or relative)"
    )
    parser.add_argument(
        "--k-neighbors",
        type=int,
        default=5,
        help="Number of nearest neighbors to identify"
    )

    args = parser.parse_args()

    # Create output directory
    args.output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading data from {args.stats_file}...")
    df = pd.read_csv(args.stats_file, sep='\t')

    measurement_cols = get_measurement_cols(args.mode, df=df)
    measurement_type = measurement_cols[0].split("_t1_")[0]  # Extract measurement type
    print(f"  Loaded {len(df)} conditions")
    print(f"  Mode: {args.mode}")
    print(f"  Measurement type: {measurement_type}")
    print(f"  Ingredients: {len(INGREDIENT_COLS)} features")
    print(f"  Measurements: {len(measurement_cols)} features")

    # ── Ingredient space analysis ────────────────────────────────────────────

    print("\n[1/3] Computing ingredient space distances...")
    dist_ingredients = compute_distance_matrix(df, INGREDIENT_COLS, standardize=True)

    dist_ingredients.to_csv(
        args.output_dir / "pairwise_distances_ingredients.csv"
    )

    neighbors_ingredients = find_nearest_neighbors(dist_ingredients, k=args.k_neighbors)
    neighbors_ingredients.to_csv(
        args.output_dir / "nearest_neighbors_ingredients.csv",
        index=False
    )

    summary_ingredients = compute_distance_summary(dist_ingredients)
    summary_ingredients.to_csv(
        args.output_dir / "distance_summary_ingredients.tsv",
        sep='\t',
        index=False
    )

    plot_distance_heatmap(
        dist_ingredients,
        args.output_dir / "distance_heatmap_ingredients",
        f"Ingredient Space Distances ({args.mode})"
    )

    plot_distance_distribution(
        dist_ingredients,
        args.output_dir / "distance_distribution_ingredients",
        f"Ingredient Space Distance Distribution ({args.mode})"
    )

    # Compute mean distance from upper triangle
    mask = np.triu(np.ones_like(dist_ingredients.values), k=1).astype(bool)
    mean_dist_ingredients = dist_ingredients.values[mask].mean()
    print(f"  Mean distance: {mean_dist_ingredients:.2f}")

    # ── Measurement space analysis ────────────────────────────────────────────

    print("\n[2/3] Computing measurement space distances...")
    dist_measurements = compute_distance_matrix(df, measurement_cols, standardize=True)

    dist_measurements.to_csv(
        args.output_dir / "pairwise_distances_measurements.csv"
    )

    neighbors_measurements = find_nearest_neighbors(dist_measurements, k=args.k_neighbors)
    neighbors_measurements.to_csv(
        args.output_dir / "nearest_neighbors_measurements.csv",
        index=False
    )

    summary_measurements = compute_distance_summary(dist_measurements)
    summary_measurements.to_csv(
        args.output_dir / "distance_summary_measurements.tsv",
        sep='\t',
        index=False
    )

    plot_distance_heatmap(
        dist_measurements,
        args.output_dir / "distance_heatmap_measurements",
        f"Measurement Space Distances ({args.mode})"
    )

    plot_distance_distribution(
        dist_measurements,
        args.output_dir / "distance_distribution_measurements",
        f"Measurement Space Distance Distribution ({args.mode})"
    )

    mask = np.triu(np.ones_like(dist_measurements.values), k=1).astype(bool)
    mean_dist_measurements = dist_measurements.values[mask].mean()
    print(f"  Mean distance: {mean_dist_measurements:.2f}")

    # ── Combined space analysis ───────────────────────────────────────────────

    print("\n[3/3] Computing combined space distances...")
    combined_cols = INGREDIENT_COLS + measurement_cols
    dist_combined = compute_distance_matrix(df, combined_cols, standardize=True)

    dist_combined.to_csv(
        args.output_dir / "pairwise_distances_combined.csv"
    )

    neighbors_combined = find_nearest_neighbors(dist_combined, k=args.k_neighbors)
    neighbors_combined.to_csv(
        args.output_dir / "nearest_neighbors_combined.csv",
        index=False
    )

    summary_combined = compute_distance_summary(dist_combined)
    summary_combined.to_csv(
        args.output_dir / "distance_summary_combined.tsv",
        sep='\t',
        index=False
    )

    plot_distance_heatmap(
        dist_combined,
        args.output_dir / "distance_heatmap_combined",
        f"Combined Space Distances ({args.mode})"
    )

    plot_distance_distribution(
        dist_combined,
        args.output_dir / "distance_distribution_combined",
        f"Combined Space Distance Distribution ({args.mode})"
    )

    mask = np.triu(np.ones_like(dist_combined.values), k=1).astype(bool)
    mean_dist_combined = dist_combined.values[mask].mean()
    print(f"  Mean distance: {mean_dist_combined:.2f}")

    # ── Summary report ────────────────────────────────────────────────────────

    report_path = args.output_dir / "distance_analysis_report.txt"
    with open(report_path, 'w') as f:
        f.write("EUCLIDEAN DISTANCE ANALYSIS REPORT\n")
        f.write(f"{'=' * 80}\n\n")
        f.write(f"Mode: {args.mode}\n")
        f.write(f"Conditions analyzed: {len(df)}\n")
        f.write(f"K-nearest neighbors: {args.k_neighbors}\n")
        f.write(f"Measurement type: {measurement_type}\n\n")

        # Add measurement-specific interpretation notes
        if measurement_type == "Nd_uM":
            f.write("MEASUREMENT INTERPRETATION (Nd_uM)\n")
            f.write(f"{'-' * 80}\n")
            f.write("Nd_uM values represent lanthanide depletion relative to control baseline:\n")
            f.write("  - Negative values: More Nd depletion than control (higher bacterial uptake)\n")
            f.write("  - Positive values: Less Nd depletion than control (lower bacterial uptake)\n")
            f.write("  - Initial Nd concentration in medium: 2.0 µM\n")
            f.write("  - Control baseline: No bacterial growth (Nd remains at 2.0 µM)\n\n")
            f.write("Example interpretation:\n")
            f.write("  - Nd_uM = -0.5: Bacteria consumed 0.5 µM more Nd than control\n")
            f.write("  - Nd_uM = +0.3: Bacteria consumed 0.3 µM less Nd than control\n\n")

        f.write("INGREDIENT SPACE (6 dimensions)\n")
        f.write(f"{'-' * 80}\n")
        f.write(f"Mean distance: {summary_ingredients['mean_distance'].mean():.4f}\n")
        f.write(f"Median distance: {summary_ingredients['median_distance'].median():.4f}\n")
        f.write(f"Distance range: [{summary_ingredients['min_distance'].min():.4f}, "
                f"{summary_ingredients['max_distance'].max():.4f}]\n\n")

        f.write("MEASUREMENT SPACE (3 dimensions)\n")
        f.write(f"{'-' * 80}\n")
        f.write(f"Mean distance: {summary_measurements['mean_distance'].mean():.4f}\n")
        f.write(f"Median distance: {summary_measurements['median_distance'].median():.4f}\n")
        f.write(f"Distance range: [{summary_measurements['min_distance'].min():.4f}, "
                f"{summary_measurements['max_distance'].max():.4f}]\n\n")

        f.write("COMBINED SPACE (9 dimensions)\n")
        f.write(f"{'-' * 80}\n")
        f.write(f"Mean distance: {summary_combined['mean_distance'].mean():.4f}\n")
        f.write(f"Median distance: {summary_combined['median_distance'].median():.4f}\n")
        f.write(f"Distance range: [{summary_combined['min_distance'].min():.4f}, "
                f"{summary_combined['max_distance'].max():.4f}]\n\n")

        f.write("OUTPUT FILES\n")
        f.write(f"{'-' * 80}\n")
        f.write("Distance matrices: pairwise_distances_{ingredients,measurements,combined}.csv\n")
        f.write("Nearest neighbors: nearest_neighbors_{ingredients,measurements,combined}.csv\n")
        f.write("Summary statistics: distance_summary_{ingredients,measurements,combined}.tsv\n")
        f.write("Heatmaps: distance_heatmap_*.{pdf,png}\n")
        f.write("Distributions: distance_distribution_*.{pdf,png}\n")

    print("\n✓ Distance analysis complete")
    print(f"  Outputs saved to: {args.output_dir}")
    print(f"  Report: {report_path}")


if __name__ == "__main__":
    main()
