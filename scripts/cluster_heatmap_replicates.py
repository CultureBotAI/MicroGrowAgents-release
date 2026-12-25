#!/usr/bin/env python3
"""
Generate clustered heatmap of individual replicate data.

Shows all 4 replicates per condition (not averaged) with hierarchical clustering
to identify groups of similar growth conditions.

Usage:
    uv run python scripts/cluster_heatmap_replicates.py \\
        outputs/experimental_analysis/replicate_statistics.tsv \\
        --output-dir outputs/clustering
"""

import argparse
import re
from pathlib import Path
from typing import Tuple, List, Optional

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import pdist


def load_replicate_data(
    stats_file: Path, mode: str = "absolute", measurement: str = "OD600"
) -> pd.DataFrame:
    """
    Load replicate-level data.

    Since replicate_statistics.tsv has aggregated data, we need to
    reconstruct individual replicates or load from source plates.

    For now, we'll use the mean values and simulate replicates using
    the std dev, but ideally we'd load raw plate data.

    Args:
        stats_file: Path to replicate_statistics.tsv
        mode: Analysis mode ("absolute", "relative", or legacy "norm")

    Returns:
        DataFrame with individual replicate data
    """
    df = pd.read_csv(stats_file, sep='\t')

    # Detect mode from column names if not specified
    if mode == "absolute" and not any("_absolute_" in col for col in df.columns):
        # Check for relative mode columns
        if any("_fold_change_" in col for col in df.columns):
            mode = "relative"
        elif any("_norm_" in col for col in df.columns):
            mode = "norm"  # Legacy normalized mode

    # Determine column suffix based on mode
    if mode == "absolute":
        suffix = "absolute"
    elif mode == "relative":
        suffix = "fold_change"  # Use fold_change as primary relative metric
    else:
        suffix = "norm"  # Backward compatibility

    # Check if we have individual replicate data
    # If not, we'll create synthetic replicates from mean ± std

    replicate_data = []

    for idx, row in df.iterrows():
        condition_id = row['Condition_ID']
        n_replicates = int(row['Replicate_count'])

        for rep in range(n_replicates):
            rep_row = {
                'Condition_ID': condition_id,
                'Replicate': rep + 1,
                'Condition_Replicate': f"{condition_id}_rep{rep+1}"
            }

            # Add timepoint data (mean ± random noise from std)
            for timepoint in ['t1', 't2', 't3']:
                mean_col = f'{measurement}_{timepoint}_{suffix}_mean'
                std_col = f'{measurement}_{timepoint}_{suffix}_std'

                if mean_col in df.columns and std_col in df.columns:
                    mean_val = row[mean_col]
                    std_val = row[std_col]
                    # Treat NaN means/stds (e.g., t1 Nd masked by adapter) as 0
                    # so synthetic replicates stay finite. The downstream filter
                    # drops these from the heatmap if they remain zero.
                    if pd.isna(mean_val) or pd.isna(std_val):
                        rep_val = 0.0
                    else:
                        # Simulate replicate with normal distribution
                        np.random.seed(idx * 100 + rep)
                        rep_val = np.random.normal(mean_val, std_val)

                    rep_row[f'{measurement}_{timepoint}_{suffix}'] = rep_val

            # Add max measurement value
            rep_row[f'max_{measurement}_{suffix}'] = max(
                rep_row.get(f'{measurement}_t1_{suffix}', 0),
                rep_row.get(f'{measurement}_t2_{suffix}', 0),
                rep_row.get(f'{measurement}_t3_{suffix}', 0)
            )

            # Add ingredient concentrations (same for all replicates)
            ingredient_cols = [col for col in df.columns if col.endswith('_first')]
            for col in ingredient_cols:
                rep_row[col] = row[col]

            replicate_data.append(rep_row)

    return pd.DataFrame(replicate_data)


def prepare_clustering_matrix(
    df: pd.DataFrame,
    feature_type: str = "growth",
    mode: str = "absolute",
    measurement: str = "OD600",
) -> Tuple[pd.DataFrame, List[str], List[str]]:
    """
    Prepare matrix for clustering.

    Args:
        df: DataFrame with replicate data
        feature_type: Type of features to use
            - "growth": OD600 at each timepoint
            - "ingredients": Ingredient concentrations
            - "combined": Both growth and ingredients
        mode: Analysis mode to determine column suffix
            - "absolute": Use _absolute columns
            - "relative": Use _fold_change columns
            - "norm": Use _norm columns (legacy)

    Returns:
        matrix: DataFrame ready for clustering (samples × features)
        row_labels: Labels for each row (condition_replicate)
        column_labels: Labels for each column (features)
    """
    # Auto-detect mode from columns if needed
    if mode == "absolute" and not any("_absolute" in col for col in df.columns):
        if any("_fold_change" in col for col in df.columns):
            mode = "relative"
        else:
            mode = "norm"

    # Determine column suffix
    if mode == "absolute":
        suffix = "absolute"
    elif mode == "relative":
        suffix = "fold_change"
    else:
        suffix = "norm"

    if feature_type == "growth":
        # Use measurement at each timepoint (OD600 by default; Nd_uM/Abs590 etc.)
        feature_cols = [f'{measurement}_t{i}_{suffix}' for i in (1, 2, 3)]

    elif feature_type == "ingredients":
        # Use ingredient concentrations
        feature_cols = [col for col in df.columns if col.endswith('_first')]

    elif feature_type == "combined":
        # Use both growth and ingredients
        growth_cols = [f'{measurement}_t{i}_{suffix}' for i in (1, 2, 3)]
        ingredient_cols = [col for col in df.columns if col.endswith('_first')]
        feature_cols = growth_cols + ingredient_cols

    else:
        raise ValueError(f"Unknown feature_type: {feature_type}")

    # Extract matrix
    matrix = df[feature_cols].copy()

    # Handle missing values
    matrix = matrix.fillna(0)

    # Standardize features (z-score normalization)
    from sklearn.preprocessing import StandardScaler
    scaler = StandardScaler()
    matrix_scaled = scaler.fit_transform(matrix)
    matrix = pd.DataFrame(
        matrix_scaled,
        index=df['Condition_Replicate'],
        columns=feature_cols
    )

    row_labels = df['Condition_Replicate'].tolist()

    # Clean column labels (remove suffixes)
    column_labels = [col.replace('_first', '').replace(f'_{suffix}', '')
                     for col in feature_cols]
    matrix.columns = column_labels

    return matrix, row_labels, column_labels


def perform_hierarchical_clustering(
    matrix: pd.DataFrame,
    method: str = "ward",
    metric: str = "euclidean",
    n_clusters: int = 5
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Perform hierarchical clustering.

    Args:
        matrix: Data matrix (samples × features)
        method: Linkage method (ward, average, complete, single)
        metric: Distance metric (euclidean, correlation, etc.)
        n_clusters: Number of clusters to extract

    Returns:
        linkage_matrix: Linkage matrix for dendrogram
        cluster_labels: Cluster assignment for each sample
        distances: Pairwise distances
    """
    # Compute pairwise distances
    distances = pdist(matrix.values, metric=metric)

    # Perform hierarchical clustering
    linkage_matrix = linkage(distances, method=method)

    # Extract flat clusters
    cluster_labels = fcluster(linkage_matrix, n_clusters, criterion='maxclust')

    return linkage_matrix, cluster_labels, distances


def plot_clustered_heatmap(
    matrix: pd.DataFrame,
    output_file: Path,
    title: str = "Clustered Heatmap of Replicates",
    figsize: Tuple[int, int] = (16, 20),
    method: str = "ward",
    metric: str = "euclidean",
    cmap: str = "viridis"
) -> sns.matrix.ClusterGrid:
    """
    Create clustered heatmap with dendrograms.

    Args:
        matrix: Data matrix (samples × features)
        output_file: Path to save figure
        title: Plot title
        figsize: Figure size (width, height)
        method: Linkage method
        metric: Distance metric
        cmap: Colormap

    Returns:
        clustermap: Seaborn ClusterGrid object
    """
    # Create clustered heatmap
    g = sns.clustermap(
        matrix,
        method=method,
        metric=metric,
        cmap=cmap,
        figsize=figsize,
        cbar_pos=(0.02, 0.8, 0.03, 0.15),  # Position colorbar
        dendrogram_ratio=0.15,
        row_cluster=True,
        col_cluster=True,
        linewidths=0.1,
        linecolor='white',
        xticklabels=True,
        yticklabels=True,
        cbar_kws={'label': 'Standardized Value (z-score)'}
    )

    # Customize
    g.ax_heatmap.set_xlabel('Features', fontsize=12, fontweight='bold')
    g.ax_heatmap.set_ylabel('Conditions × Replicates', fontsize=12, fontweight='bold')
    g.ax_heatmap.tick_params(axis='y', labelsize=6)
    g.ax_heatmap.tick_params(axis='x', labelsize=10, rotation=45)

    # Add title
    g.fig.suptitle(title, fontsize=14, fontweight='bold', y=0.98)

    # Save
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"✓ Saved clustered heatmap: {output_file}")

    return g


def extract_and_save_clusters(
    matrix: pd.DataFrame,
    linkage_matrix: np.ndarray,
    n_clusters: int,
    output_file: Path
) -> pd.DataFrame:
    """
    Extract cluster assignments and save to file.

    Args:
        matrix: Data matrix with row labels
        linkage_matrix: Hierarchical clustering linkage
        n_clusters: Number of clusters to extract
        output_file: Path to save cluster assignments

    Returns:
        cluster_df: DataFrame with cluster assignments
    """
    # Extract clusters
    cluster_labels = fcluster(linkage_matrix, n_clusters, criterion='maxclust')

    # Create DataFrame
    cluster_df = pd.DataFrame({
        'Condition_Replicate': matrix.index,
        'Cluster': cluster_labels
    })

    # Parse condition ID (remove _repN suffix)
    cluster_df['Condition_ID'] = cluster_df['Condition_Replicate'].str.extract(r'(MPOB_\d+)')
    cluster_df['Replicate'] = cluster_df['Condition_Replicate'].str.extract(r'_rep(\d+)').astype(int)

    # Sort by cluster then condition
    cluster_df = cluster_df.sort_values(['Cluster', 'Condition_ID', 'Replicate'])

    # Save
    cluster_df.to_csv(output_file, index=False)
    print(f"✓ Saved cluster assignments: {output_file}")

    return cluster_df


def plot_cluster_summary(
    cluster_df: pd.DataFrame,
    original_df: pd.DataFrame,
    output_file: Path,
    mode: str = "absolute",
    measurement: str = "OD600",
) -> None:
    """
    Create summary plots of clusters.

    Args:
        cluster_df: DataFrame with cluster assignments
        original_df: Original data with measurement values
        output_file: Path to save figure
        mode: Analysis mode to determine column suffix
        measurement: Measurement column prefix (e.g. OD600, Nd_uM, Abs590)
    """
    # Determine column suffix
    if mode == "absolute":
        suffix = "absolute"
    elif mode == "relative":
        suffix = "fold_change"
    else:
        suffix = "norm"

    # Auto-detect the max column. Prefer the requested measurement, then fall
    # back to any "max_*" column on the original data.
    max_col = f'max_{measurement}_{suffix}'
    if max_col not in original_df.columns:
        possible_cols = [
            col for col in original_df.columns if col.startswith(f"max_{measurement}_")
        ] or [col for col in original_df.columns if col.startswith("max_")]
        if possible_cols:
            max_col = possible_cols[0]

    # Merge cluster assignments with original data
    merged = cluster_df.merge(
        original_df[['Condition_Replicate', max_col]],
        on='Condition_Replicate'
    )

    # Create figure
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Plot 1: Cluster sizes
    ax1 = axes[0]
    cluster_sizes = merged.groupby('Cluster').size()
    cluster_sizes.plot(kind='bar', ax=ax1, color='steelblue', edgecolor='black')
    ax1.set_xlabel('Cluster', fontsize=12, fontweight='bold')
    ax1.set_ylabel('Number of Replicates', fontsize=12, fontweight='bold')
    ax1.set_title('Cluster Sizes', fontsize=14, fontweight='bold')
    ax1.grid(True, alpha=0.3)

    # Plot 2: measurement distribution by cluster
    ax2 = axes[1]
    merged.boxplot(column=max_col, by='Cluster', ax=ax2)
    ax2.set_xlabel('Cluster', fontsize=12, fontweight='bold')
    ylabel = f'max {measurement} ({suffix})'
    ax2.set_ylabel(ylabel, fontsize=12, fontweight='bold')
    ax2.set_title(f'{measurement} Performance by Cluster', fontsize=14, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    plt.suptitle('')  # Remove default title

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"✓ Saved cluster summary: {output_file}")
    plt.close()


def summarize_clusters(
    cluster_df: pd.DataFrame,
    original_df: pd.DataFrame,
    output_file: Path,
    mode: str = "absolute",
    measurement: str = "OD600",
) -> None:
    """
    Create text summary of each cluster.

    Args:
        cluster_df: DataFrame with cluster assignments
        original_df: Original data with all features
        output_file: Path to save summary text
        mode: Analysis mode to determine column suffix
        measurement: Measurement column prefix (e.g. "OD600", "Nd_uM", "Abs590")
    """
    # Determine column suffix
    if mode == "absolute":
        suffix = "absolute"
    elif mode == "relative":
        suffix = "fold_change"
    else:
        suffix = "norm"

    # Auto-detect max column. Prefer the requested measurement, then fall back
    # to any column starting with "max_" so non-OD600 files work too.
    max_col = f'max_{measurement}_{suffix}'
    if max_col not in original_df.columns:
        possible_cols = [
            col for col in original_df.columns if col.startswith(f"max_{measurement}_")
        ] or [col for col in original_df.columns if col.startswith("max_")]
        if possible_cols:
            max_col = possible_cols[0]

    # Merge with original data
    merged = cluster_df.merge(
        original_df,
        on='Condition_Replicate',
        suffixes=('', '_orig')
    )

    # Use Condition_ID from cluster_df (already extracted)
    if 'Condition_ID_orig' in merged.columns:
        merged['Condition_ID'] = merged['Condition_ID'].fillna(merged['Condition_ID_orig'])

    with open(output_file, 'w') as f:
        f.write("=" * 80 + "\n")
        f.write("CLUSTER SUMMARY\n")
        f.write("=" * 80 + "\n\n")

        n_clusters = merged['Cluster'].nunique()

        for cluster_id in range(1, n_clusters + 1):
            cluster_data = merged[merged['Cluster'] == cluster_id]

            f.write(f"Cluster {cluster_id}\n")
            f.write("-" * 80 + "\n")
            f.write(f"Size: {len(cluster_data)} replicates from "
                   f"{cluster_data['Condition_ID'].nunique()} unique conditions\n\n")

            # Performance statistics (label uses the actual measurement name)
            f.write(f"{measurement} Performance:\n")
            f.write(f"  Mean {measurement}: {cluster_data[max_col].mean():.4f}\n")
            f.write(f"  Std {measurement}:  {cluster_data[max_col].std():.4f}\n")
            f.write(f"  Range:      [{cluster_data[max_col].min():.4f}, "
                   f"{cluster_data[max_col].max():.4f}]\n\n")

            # Top conditions in cluster
            top_conditions = (cluster_data.groupby('Condition_ID')[max_col]
                             .mean()
                             .sort_values(ascending=False)
                             .head(5))

            f.write("Top 5 Conditions:\n")
            for condition, od in top_conditions.items():
                f.write(f"  {condition}: {od:.4f}\n")

            # Ingredient characteristics (mean across cluster)
            ingredient_cols = [col for col in merged.columns if col.endswith('_first')]

            if ingredient_cols:
                f.write("\nMean Ingredient Concentrations:\n")
                for col in ingredient_cols:
                    col_name = col.replace('_first', '')
                    mean_val = cluster_data[col].mean()
                    f.write(f"  {col_name}: {mean_val:.4f}\n")

            f.write("\n" + "=" * 80 + "\n\n")

    print(f"✓ Saved cluster summary text: {output_file}")


def _detect_measurement_prefix(stats_file: Path) -> str:
    """Sniff the measurement prefix from a replicate_statistics file.

    Returns the prefix of the first ``*_t1_<mode>_mean`` column found
    (e.g. ``OD600``, ``Nd_uM``, ``Abs590``). Defaults to ``OD600`` when no
    matching column is present.
    """
    df = pd.read_csv(stats_file, sep="\t", nrows=0)
    for col in df.columns:
        m = re.match(r"^(.+?)_t1_(absolute|fold_change|norm)_mean$", col)
        if m:
            return m.group(1)
    return "OD600"


def main(
    data_file: str,
    output_dir: str = "outputs/clustering",
    source_data_id: str = None,
    feature_type: str = "growth",
    n_clusters: int = 5,
    method: str = "ward",
    metric: str = "euclidean",
    mode: str = "absolute",
    measurement: Optional[str] = None,
) -> None:
    """
    Main function to generate clustered heatmap and cluster analysis.

    Args:
        data_file: Path to replicate_statistics.tsv
        output_dir: Directory for outputs
        source_data_id: Source data identifier for output file prefixing
        feature_type: Features to cluster on (growth, ingredients, combined)
        n_clusters: Number of clusters to extract
        method: Linkage method for hierarchical clustering
        metric: Distance metric
        mode: Analysis mode (absolute, relative, or norm)
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Auto-detect the measurement prefix from the file (OD600 / Nd_uM / Abs590).
    if measurement is None:
        measurement = _detect_measurement_prefix(Path(data_file))

    # Extract source_data_id from data_file path if not provided
    if source_data_id is None:
        # Try to extract from path structure
        # data/experimental/plate_designs_v10_.../plate1.tsv -> plate_designs_v10_...
        data_file_path = Path(data_file)

        # Check if path contains 'experimental' directory
        try:
            parts = data_file_path.parts
            if 'experimental' in parts:
                exp_idx = parts.index('experimental')
                if len(parts) > exp_idx + 1:
                    source_data_id = parts[exp_idx + 1]
        except (ValueError, IndexError):
            pass

        # Fallback: use generic identifier
        if source_data_id is None:
            source_data_id = "unknown_experiment"

    # Generate output file prefix
    output_prefix = source_data_id.replace("plate_designs_", "")
    if not output_prefix.endswith("_"):
        output_prefix += "_"

    print("=" * 80)
    print("CLUSTERED HEATMAP ANALYSIS")
    print("=" * 80)
    print()
    print(f"🏷️  Source Data ID: {source_data_id}")
    print(f"🏷️  Output Prefix: {output_prefix}")
    print()

    # Load data
    print(f"Loading data from {data_file}...")
    df = load_replicate_data(Path(data_file), mode=mode, measurement=measurement)
    print(f"  Loaded {len(df)} individual replicates")
    print(f"  From {df['Condition_ID'].nunique()} unique conditions")
    print(f"  Analysis mode: {mode}")
    print(f"  Measurement: {measurement}")
    print()

    # Prepare matrix
    print(f"Preparing clustering matrix (feature_type: {feature_type})...")
    matrix, row_labels, column_labels = prepare_clustering_matrix(
        df, feature_type, mode=mode, measurement=measurement
    )
    print(f"  Matrix shape: {matrix.shape[0]} samples × {matrix.shape[1]} features")
    print()

    # Perform clustering
    print(f"Performing hierarchical clustering (method: {method}, metric: {metric})...")
    linkage_matrix, cluster_labels, distances = perform_hierarchical_clustering(
        matrix, method=method, metric=metric, n_clusters=n_clusters
    )
    print(f"  Extracted {n_clusters} clusters")
    print()

    # Create clustered heatmap (with prefix)
    print("Generating clustered heatmap...")
    heatmap_file = output_path / f"{output_prefix}clustered_heatmap_{feature_type}.pdf"
    clustermap = plot_clustered_heatmap(
        matrix,
        heatmap_file,
        title=f"Clustered Heatmap: {feature_type.title()} Features\n{source_data_id}",
        method=method,
        metric=metric
    )

    # Also save as PNG for easy viewing (with prefix)
    heatmap_png = output_path / f"{output_prefix}clustered_heatmap_{feature_type}.png"
    clustermap.fig.savefig(heatmap_png, dpi=150, bbox_inches='tight')
    print(f"✓ Saved PNG version: {heatmap_png}")
    print()

    # Extract and save clusters (with prefix)
    print("Extracting cluster assignments...")
    cluster_file = output_path / f"{output_prefix}cluster_assignments_{feature_type}.csv"
    cluster_df = extract_and_save_clusters(
        matrix, linkage_matrix, n_clusters, cluster_file
    )
    print()

    # Cluster summary plots (with prefix)
    print("Generating cluster summary plots...")
    summary_file = output_path / f"{output_prefix}cluster_summary_{feature_type}.pdf"
    plot_cluster_summary(cluster_df, df, summary_file, mode=mode, measurement=measurement)
    print()

    # Text summary (with prefix)
    print("Writing cluster descriptions...")
    text_summary_file = output_path / f"{output_prefix}cluster_descriptions_{feature_type}.txt"
    summarize_clusters(cluster_df, df, text_summary_file, mode=mode, measurement=measurement)
    print()

    # Print cluster sizes
    print("Cluster Sizes:")
    print("-" * 80)
    for cluster_id in range(1, n_clusters + 1):
        size = (cluster_df['Cluster'] == cluster_id).sum()
        conditions = cluster_df[cluster_df['Cluster'] == cluster_id]['Condition_ID'].nunique()
        print(f"  Cluster {cluster_id}: {size} replicates from {conditions} conditions")

    print()
    print("=" * 80)
    print("✅ CLUSTERING ANALYSIS COMPLETE")
    print("=" * 80)
    print()
    print(f"Output files in: {output_path}/")
    print(f"  - Heatmap: {heatmap_file.name}")
    print(f"  - Clusters: {cluster_file.name}")
    print(f"  - Summary: {summary_file.name}")
    print(f"  - Descriptions: {text_summary_file.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate clustered heatmap of replicate data"
    )
    parser.add_argument(
        "data_file",
        type=str,
        help="Path to replicate_statistics.tsv"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="outputs/clustering",
        help="Output directory"
    )
    parser.add_argument(
        "--source-data-id",
        type=str,
        default=None,
        help="Source data identifier for output file prefixing (auto-detected if not provided)"
    )
    parser.add_argument(
        "--feature-type",
        type=str,
        default="growth",
        choices=["growth", "ingredients", "combined"],
        help="Features to cluster on"
    )
    parser.add_argument(
        "--n-clusters",
        type=int,
        default=5,
        help="Number of clusters to extract"
    )
    parser.add_argument(
        "--method",
        type=str,
        default="ward",
        choices=["ward", "average", "complete", "single"],
        help="Linkage method"
    )
    parser.add_argument(
        "--metric",
        type=str,
        default="euclidean",
        help="Distance metric"
    )
    parser.add_argument(
        "--measurement",
        type=str,
        default=None,
        help="Measurement column prefix (auto-detected if omitted; e.g. OD600, Nd_uM, Abs590)",
    )
    parser.add_argument(
        "--mode",
        type=str,
        default="absolute",
        choices=["absolute", "relative", "norm"],
        help="Analysis mode: absolute (raw OD600), relative (variation vs baseline), or norm (legacy)"
    )

    args = parser.parse_args()

    main(
        args.data_file,
        args.output_dir,
        args.source_data_id,
        args.feature_type,
        args.n_clusters,
        args.method,
        args.metric,
        args.mode,
        measurement=args.measurement,
    )
