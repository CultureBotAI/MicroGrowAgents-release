"""
Exploratory visualization of plate reader data.

Creates comprehensive set of plots:
- Growth curves (timepoint progression)
- Dose-response curves (ingredient effects)
- Heatmaps (condition comparison)
- Statistical distributions (box, violin plots)
- PCA and dimensionality reduction
- Correlation analyses

Usage:
    uv run python scripts/visualize_plate_data.py outputs/experimental_analysis/ --mode absolute
"""

import argparse
import sys
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore', category=UserWarning)
warnings.filterwarnings('ignore', category=FutureWarning)

# Global mode suffix (set by main())
__mode_suffix__ = "norm"  # Default for backward compatibility
__measurement_type__ = "OD600"  # Default measurement type
__plot_prefix__ = ""  # Output filename prefix (set by main())
__analysis_dir__ = None  # Analysis output directory (set by main())

# Measurement-specific labels
__measurement_labels__ = {
    "OD600": {
        "short": "OD600",
        "long": "Optical Density (OD600)",
        "growth_metric": "Max OD600",
    },
    "Nd_uM": {
        "short": "Nd Depletion (μM)",
        "long": "Nd Depletion vs Control Baseline (μM)",
        "growth_metric": "Max Nd Depletion (μM)",
    },
    "Abs660": {
        "short": "Abs660",
        "long": "Absorbance at 660nm",
        "growth_metric": "Max Abs660",
    },
}


def detect_measurement_type(df: pd.DataFrame) -> str:
    """
    Auto-detect measurement type from dataframe columns.

    Args:
        df: DataFrame with measurement columns

    Returns:
        Measurement type prefix (e.g., "OD600", "Nd_uM", "Abs660")
    """
    # Look for pattern {PREFIX}_t1_* in columns
    for col in df.columns:
        if "_t1_" in col:
            # Extract prefix before "_t1"
            prefix = col.split("_t1")[0]
            if prefix in ["OD600", "Nd_uM", "Abs660"]:
                return prefix

    # Default to OD600 if not detected
    return "OD600"


def get_label(label_type: str = "short") -> str:
    """
    Get measurement-specific label.

    Args:
        label_type: Type of label ("short", "long", "growth_metric")

    Returns:
        Label string

    Examples:
        >>> __measurement_type__ = "Nd_uM"
        >>> get_label("short")
        'Nd (μM)'
    """
    labels = __measurement_labels__.get(__measurement_type__, __measurement_labels__["OD600"])
    return labels.get(label_type, "")


def get_col(base_col: str, stat: str | None = None) -> str:
    """
    Get mode-specific column name.

    Args:
        base_col: Base column name (e.g., "OD600_t1", f"max_{__measurement_type__}")
        stat: Optional statistic suffix (e.g., "mean", "std", "cv")

    Returns:
        Full column name with mode suffix

    Examples:
        >>> __mode_suffix__ = "absolute"
        >>> get_col(f"{__measurement_type__}_t1", "mean")
        'OD600_t1_absolute_mean'
        >>> get_col(f"max_{__measurement_type__}")
        'max_OD600_absolute'
    """
    if stat:
        return f"{base_col}_{__mode_suffix__}_{stat}"
    else:
        return f"{base_col}_{__mode_suffix__}"


def get_colorscale_limits(data: pd.DataFrame, plot_type: str = "measurement") -> tuple:
    """
    Determine appropriate colorscale limits based on plot type.

    Args:
        data: DataFrame containing values to be plotted
        plot_type: Type of plot ("measurement" or "correlation")

    Returns:
        Tuple of (vmin, vmax) for the colorscale

    Examples:
        >>> import pandas as pd
        >>> data = pd.DataFrame({"a": [0.1, 0.5, 0.7], "b": [0.2, 0.6, 0.8]})
        >>> get_colorscale_limits(data, "measurement")
        (0.1, 0.8)
        >>> get_colorscale_limits(data, "correlation")
        (-1, 1)

    Note:
        Correlation matrices should always use [-1, 1] scale.
        Measurement heatmaps should use data-driven limits to avoid
        visual compression (e.g., OD600 values 0-0.67 with center=0
        would create a symmetrical scale -0.67 to +0.67, making
        high values indistinguishable).
    """
    if plot_type == "correlation":
        return -1, 1
    else:
        # Data-driven limits for measurement heatmaps
        return data.min().min(), data.max().max()


def load_stats_file(output_dir: Path, file_suffix: str | None = None) -> pd.DataFrame:
    """
    Load the replicate statistics file with mode-specific naming.

    Also detects and sets the global measurement type.

    Args:
        output_dir: Directory containing statistics files
        file_suffix: File suffix to use (auto-detected if None)

    Returns:
        DataFrame with replicate statistics
    """
    global __measurement_type__

    # Map column suffix to file suffix (fold_change -> relative)
    if file_suffix is None:
        file_suffix = "relative" if __mode_suffix__ == "fold_change" else __mode_suffix__

    # Try mode-specific file first
    stats_file = output_dir / f"{__plot_prefix__}replicate_statistics_{file_suffix}.tsv"
    if not stats_file.exists():
        stats_file = output_dir / f"replicate_statistics_{file_suffix}.tsv"

    # Fallback to legacy naming
    if not stats_file.exists():
        stats_file = output_dir / f"{__plot_prefix__}replicate_statistics.tsv"
    if not stats_file.exists():
        stats_file = output_dir / "replicate_statistics.tsv"

    df = pd.read_csv(stats_file, sep="\t")

    # Auto-detect measurement type from columns
    __measurement_type__ = detect_measurement_type(df)

    return df

# Set publication-quality defaults
plt.rcParams.update({
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "font.size": 10,
    "axes.labelsize": 11,
    "axes.titlesize": 12,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    "figure.titlesize": 13,
})


def plot_growth_curves(df: pd.DataFrame, output_dir: Path):
    """
    Plot OD600 vs timepoint for each condition (sample).

    Shows mean ± std for each condition across timepoints.
    Separate panels for different conditions or ingredient ranges.

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(f"{get_label('long')} by Condition", fontsize=14, fontweight="bold")

    # Load summary statistics
    summary = load_stats_file(output_dir)

    # Sample 24 conditions to avoid overcrowding
    n_samples = min(24, len(summary))
    conditions = summary["Condition_ID"].sample(n_samples, random_state=42)

    # Plot 1: All sampled conditions overlaid
    for condition in conditions:
        cond_data = summary[summary["Condition_ID"] == condition].iloc[0]

        timepoints = [1, 2, 3]
        means = [
            cond_data[get_col(f"{__measurement_type__}_t1", "mean")],
            cond_data[get_col(f"{__measurement_type__}_t2", "mean")],
            cond_data[get_col(f"{__measurement_type__}_t3", "mean")],
        ]
        stds = [
            cond_data[get_col(f"{__measurement_type__}_t1", "std")],
            cond_data[get_col(f"{__measurement_type__}_t2", "std")],
            cond_data[get_col(f"{__measurement_type__}_t3", "std")],
        ]

        axes[0, 0].plot(timepoints, means, marker="o", alpha=0.5, linewidth=1)
        axes[0, 0].fill_between(
            timepoints,
            np.array(means) - np.array(stds),
            np.array(means) + np.array(stds),
            alpha=0.15
        )

    axes[0, 0].set_xlabel("Timepoint")
    axes[0, 0].set_ylabel(f"{get_label('short')}")
    axes[0, 0].set_title(f"All Conditions (n={n_samples} sample)")
    axes[0, 0].grid(True, alpha=0.3)
    axes[0, 0].axhline(y=0, color='black', linestyle='--', linewidth=0.5, alpha=0.3)

    # Plot 2: Top 10 growers
    top_growers = summary.nlargest(10, get_col(f"max_{__measurement_type__}"))
    for idx, row in top_growers.iterrows():
        timepoints = [1, 2, 3]
        means = [
            row[get_col(f"{__measurement_type__}_t1", "mean")],
            row[get_col(f"{__measurement_type__}_t2", "mean")],
            row[get_col(f"{__measurement_type__}_t3", "mean")],
        ]
        axes[0, 1].plot(timepoints, means, marker="o", linewidth=2, alpha=0.7,
                       label=row["Condition_ID"])

    axes[0, 1].set_xlabel("Timepoint")
    axes[0, 1].set_ylabel(f"{get_label('short')}")
    axes[0, 1].set_title(f"Top 10 by {get_label('growth_metric')}")
    axes[0, 1].grid(True, alpha=0.3)
    axes[0, 1].axhline(y=0, color='black', linestyle='--', linewidth=0.5, alpha=0.3)
    axes[0, 1].legend(fontsize=7, loc='best')

    # Plot 3: Bottom 10 growers
    bottom_growers = summary.nsmallest(10, get_col(f"max_{__measurement_type__}"))
    for idx, row in bottom_growers.iterrows():
        timepoints = [1, 2, 3]
        means = [
            row[get_col(f"{__measurement_type__}_t1", "mean")],
            row[get_col(f"{__measurement_type__}_t2", "mean")],
            row[get_col(f"{__measurement_type__}_t3", "mean")],
        ]
        axes[1, 0].plot(timepoints, means, marker="o", linewidth=2, alpha=0.7,
                       label=row["Condition_ID"])

    axes[1, 0].set_xlabel("Timepoint")
    axes[1, 0].set_ylabel(f"{get_label('short')}")
    axes[1, 0].set_title(f"Bottom 10 by {get_label('growth_metric')}")
    axes[1, 0].grid(True, alpha=0.3)
    axes[1, 0].axhline(y=0, color='black', linestyle='--', linewidth=0.5, alpha=0.3)
    axes[1, 0].legend(fontsize=7, loc='best')

    # Plot 4: Mean trajectory with confidence interval
    mean_t1 = summary[get_col(f"{__measurement_type__}_t1", "mean")].mean()
    mean_t2 = summary[get_col(f"{__measurement_type__}_t2", "mean")].mean()
    mean_t3 = summary[get_col(f"{__measurement_type__}_t3", "mean")].mean()
    sem_t1 = summary[get_col(f"{__measurement_type__}_t1", "mean")].sem()
    sem_t2 = summary[get_col(f"{__measurement_type__}_t2", "mean")].sem()
    sem_t3 = summary[get_col(f"{__measurement_type__}_t3", "mean")].sem()

    timepoints = [1, 2, 3]
    means = [mean_t1, mean_t2, mean_t3]
    sems = [sem_t1, sem_t2, sem_t3]

    axes[1, 1].plot(timepoints, means, marker="o", linewidth=3, color="darkblue")
    axes[1, 1].fill_between(
        timepoints,
        np.array(means) - 1.96 * np.array(sems),
        np.array(means) + 1.96 * np.array(sems),
        alpha=0.3,
        color="darkblue"
    )
    axes[1, 1].set_xlabel("Timepoint")
    axes[1, 1].set_ylabel(f"{get_label('short')}")
    axes[1, 1].set_title(f"Mean {get_label('short')} Trajectory (95% CI)")
    axes[1, 1].grid(True, alpha=0.3)
    axes[1, 1].axhline(y=0, color='black', linestyle='--', linewidth=0.5, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}growth_curves.png")
    plt.savefig(output_dir / f"{__plot_prefix__}growth_curves.pdf")
    plt.close()

    print("  ✓ Growth curves plotted")


def plot_dose_response(df: pd.DataFrame, output_dir: Path):
    """
    Plot OD600 vs ingredient concentration for each ingredient.

    Shows dose-response relationship with log scale for concentrations.
    Separate subplot for each of the 6 variable ingredients.

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    summary = load_stats_file(output_dir)

    ingredients = [
        ("Total_Phosphate_mM_first", "Total Phosphate (mM)"),
        ("(NH4)2SO4_mM_first", "Ammonium Sulfate (mM)"),
        ("CoCl2_first", "Cobalt Chloride (µM)"),
        ("Succinate_mM_first", "Succinate (mM)"),
        ("Methanol_mM_first", "Methanol (mM)"),
        ("PQQ_first", "PQQ (µM)"),
    ]

    fig, axes = plt.subplots(2, 3, figsize=(15, 10))
    fig.suptitle("Dose-Response Curves", fontsize=14, fontweight="bold")

    for idx, (col, label) in enumerate(ingredients):
        ax = axes[idx // 3, idx % 3]

        # Plot max_OD vs ingredient concentration
        ax.scatter(
            summary[col],
            summary[get_col(f"max_{__measurement_type__}")],
            alpha=0.6,
            edgecolors="black",
            linewidths=0.5,
            s=50
        )

        ax.set_xlabel(label)
        ax.set_ylabel(f"Max {get_label('short')}")
        ax.set_xscale("log")
        ax.grid(True, alpha=0.3)
        ax.axhline(y=0, color='red', linestyle='--', linewidth=0.5, alpha=0.3)

        # Add trend line
        x_vals = summary[col].values
        y_vals = summary[get_col(f"max_{__measurement_type__}")].values

        # Remove any NaN or inf values
        mask = np.isfinite(x_vals) & np.isfinite(y_vals) & (x_vals > 0)
        if np.sum(mask) > 2:
            log_x = np.log10(x_vals[mask])
            y_clean = y_vals[mask]

            # Fit polynomial
            z = np.polyfit(log_x, y_clean, 1)
            p = np.poly1d(z)

            x_sorted = np.sort(x_vals[mask])
            ax.plot(x_sorted, p(np.log10(x_sorted)), "r--", alpha=0.5, linewidth=2)

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}dose_response_curves.png")
    plt.savefig(output_dir / f"{__plot_prefix__}dose_response_curves.pdf")
    plt.close()

    print("  ✓ Dose-response curves plotted")


def plot_heatmaps(df: pd.DataFrame, output_dir: Path):
    """
    Create heatmaps showing:
    1. Condition × timepoint OD600 matrix
    2. Ingredient correlation matrix

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    summary = load_stats_file(output_dir)

    fig, axes = plt.subplots(1, 2, figsize=(15, 8))

    # Heatmap 1: Condition vs Timepoint (sample 40 conditions)
    n_sample = min(40, len(summary))
    conditions = summary["Condition_ID"].head(n_sample)
    heatmap_data = summary[summary["Condition_ID"].isin(conditions)][
        ["Condition_ID", get_col(f"{__measurement_type__}_t1", "mean"), get_col(f"{__measurement_type__}_t2", "mean"), get_col(f"{__measurement_type__}_t3", "mean")]
    ].set_index("Condition_ID")
    heatmap_data.columns = ["t1", "t2", "t3"]

    # Use data-driven color scale for measurement heatmaps
    vmin_data, vmax_data = get_colorscale_limits(heatmap_data, "measurement")

    sns.heatmap(
        heatmap_data,
        cmap="RdYlGn",
        vmin=vmin_data,
        vmax=vmax_data,
        annot=False,
        cbar_kws={"label": "{get_label('short')}"},
        ax=axes[0],
        yticklabels=True
    )
    axes[0].set_title(f"{get_label('short')} Across Timepoints (n={n_sample})")
    axes[0].set_ylabel("Condition ID")
    axes[0].set_xlabel("Timepoint")

    # Heatmap 2: Ingredient Correlation
    ingredient_cols = [
        "Total_Phosphate_mM_first",
        "(NH4)2SO4_mM_first",
        "CoCl2_first",
        "Succinate_mM_first",
        "Methanol_mM_first",
        "PQQ_first",
    ]

    # Rename for cleaner display
    ingredient_data = summary[ingredient_cols].copy()
    ingredient_data.columns = [
        "Phosphate",
        "NH4",
        "CoCl2",
        "Succinate",
        "Methanol",
        "PQQ"
    ]

    corr_matrix = ingredient_data.corr()

    sns.heatmap(
        corr_matrix,
        cmap="coolwarm",
        annot=True,
        fmt=".2f",
        center=0,
        vmin=-1,
        vmax=1,
        cbar_kws={"label": "Correlation"},
        ax=axes[1],
        square=True
    )
    axes[1].set_title("Ingredient Correlation Matrix")

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}heatmaps.png")
    plt.savefig(output_dir / f"{__plot_prefix__}heatmaps.pdf")
    plt.close()

    print("  ✓ Heatmaps plotted")


def plot_replicate_variability(df: pd.DataFrame, output_dir: Path):
    """
    Box plots showing replicate variability across conditions.

    Shows distribution of CV (coefficient of variation) across conditions.
    Identifies high-variability conditions.

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    summary = load_stats_file(output_dir)

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Replicate Variability Analysis", fontsize=14, fontweight="bold")

    # CV distribution for each timepoint (Box plots)
    cv_data = []
    for tp in ["t1", "t2", "t3"]:
        cv_col = get_col(f"{__measurement_type__}_{tp}", "cv")
        for val in summary[cv_col].dropna():
            cv_data.append({"Timepoint": tp, "CV": val})

    cv_df = pd.DataFrame(cv_data)

    sns.boxplot(data=cv_df, x="Timepoint", y="CV", ax=axes[0, 0])
    axes[0, 0].set_ylabel("Coefficient of Variation")
    axes[0, 0].set_title("CV Distribution by Timepoint")
    axes[0, 0].grid(True, axis="y", alpha=0.3)

    # Histogram of CV values
    all_cvs = pd.concat([
        summary[get_col(f"{__measurement_type__}_t1", "cv")],
        summary[get_col(f"{__measurement_type__}_t2", "cv")],
        summary[get_col(f"{__measurement_type__}_t3", "cv")]
    ]).dropna()

    axes[0, 1].hist(all_cvs, bins=30, edgecolor="black", alpha=0.7, color="steelblue")
    axes[0, 1].set_xlabel("Coefficient of Variation")
    axes[0, 1].set_ylabel("Frequency")
    axes[0, 1].set_title("Overall CV Distribution")
    axes[0, 1].grid(True, axis="y", alpha=0.3)
    axes[0, 1].axvline(all_cvs.median(), color='red', linestyle='--',
                       linewidth=2, label=f'Median: {all_cvs.median():.3f}')
    axes[0, 1].legend()

    # Standard deviation by timepoint
    std_data = []
    for tp in ["t1", "t2", "t3"]:
        std_col = get_col(f"{__measurement_type__}_{tp}", "std")
        for val in summary[std_col].dropna():
            std_data.append({"Timepoint": tp, "Std": val})

    std_df = pd.DataFrame(std_data)

    sns.violinplot(data=std_df, x="Timepoint", y="Std", ax=axes[1, 0])
    axes[1, 0].set_ylabel("Standard Deviation")
    axes[1, 0].set_title("Std Distribution by Timepoint")
    axes[1, 0].grid(True, axis="y", alpha=0.3)

    # High variability conditions (top 10)
    summary["mean_cv"] = summary[[
        get_col(f"{__measurement_type__}_t1", "cv"),
        get_col(f"{__measurement_type__}_t2", "cv"),
        get_col(f"{__measurement_type__}_t3", "cv")
    ]].mean(axis=1)

    high_var = summary.nlargest(10, "mean_cv")[["Condition_ID", "mean_cv"]]

    axes[1, 1].barh(range(len(high_var)), high_var["mean_cv"], color="coral",
                    edgecolor="black")
    axes[1, 1].set_yticks(range(len(high_var)))
    axes[1, 1].set_yticklabels(high_var["Condition_ID"], fontsize=8)
    axes[1, 1].set_xlabel("Mean Coefficient of Variation")
    axes[1, 1].set_title("Top 10 High-Variability Conditions")
    axes[1, 1].grid(True, axis="x", alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}replicate_variability.png")
    plt.savefig(output_dir / f"{__plot_prefix__}replicate_variability.pdf")
    plt.close()

    print("  ✓ Replicate variability plotted")


def plot_pca(df: pd.DataFrame, output_dir: Path):
    """
    Principal Component Analysis of ingredient space.

    Shows how conditions cluster in ingredient space.
    Colors points by max_OD600 (growth performance).

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    summary = load_stats_file(output_dir)

    # Prepare ingredient matrix
    ingredient_cols = [
        "Total_Phosphate_mM_first",
        "(NH4)2SO4_mM_first",
        "CoCl2_first",
        "Succinate_mM_first",
        "Methanol_mM_first",
        "PQQ_first",
    ]
    X = summary[ingredient_cols].values

    # Log-transform for better scaling
    X_log = np.log10(X + 1e-10)  # Add small constant to avoid log(0)

    # Standardize
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_log)

    # PCA
    pca = PCA(n_components=2)
    X_pca = pca.fit_transform(X_scaled)

    # Plot
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("PCA: Media Compositions (Ingredient Concentration Space)",
                 fontsize=14, fontweight="bold")

    # Panel 1: Colored by growth
    scatter = axes[0].scatter(
        X_pca[:, 0],
        X_pca[:, 1],
        c=summary[get_col(f"max_{__measurement_type__}")],
        cmap="viridis",
        alpha=0.7,
        edgecolors="black",
        linewidths=0.5,
        s=60
    )

    axes[0].set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%} variance)")
    axes[0].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%} variance)")
    axes[0].set_title(f"Colored by {get_label('growth_metric')}")
    axes[0].grid(True, alpha=0.3)

    cbar = plt.colorbar(scatter, ax=axes[0])
    cbar.set_label(get_label('growth_metric'))

    # Panel 2: Loading plot
    loadings = pca.components_.T
    ingredient_names = ["Phosphate", "NH4", "CoCl2", "Succinate", "Methanol", "PQQ"]

    for i, name in enumerate(ingredient_names):
        axes[1].arrow(0, 0, loadings[i, 0], loadings[i, 1],
                     head_width=0.05, head_length=0.05, fc='red', ec='red', alpha=0.7, linewidth=2)
        axes[1].text(loadings[i, 0]*1.15, loadings[i, 1]*1.15, name,
                    fontsize=12, ha='center', va='center', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='red', alpha=0.8))

    axes[1].set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%} variance)")
    axes[1].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%} variance)")
    axes[1].set_title("PCA Loadings (Ingredient Contributions)")
    axes[1].grid(True, alpha=0.3)
    axes[1].axhline(y=0, color='k', linestyle='-', linewidth=0.5)
    axes[1].axvline(x=0, color='k', linestyle='-', linewidth=0.5)

    # Set axis limits to ensure labels are visible
    max_abs = max(abs(loadings.min()), abs(loadings.max()))
    margin = max_abs * 0.3
    axes[1].set_xlim(-max_abs - margin, max_abs + margin)
    axes[1].set_ylim(-max_abs - margin, max_abs + margin)

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}pca_ingredient_space.png")
    plt.savefig(output_dir / f"{__plot_prefix__}pca_ingredient_space.pdf")
    plt.close()

    print("  ✓ PCA (Ingredient Space) plotted")


def plot_pca_measurement_space(df: pd.DataFrame, output_dir: Path):
    """
    Principal Component Analysis of measurement profiles (timepoint data).

    Uses measurement values (OD600/Nd_uM/Abs660) across timepoints as features
    to cluster conditions by their growth/depletion profiles.

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    summary = load_stats_file(output_dir)

    # Prepare measurement matrix (timepoints t1, t2, t3)
    # Column names depend on measurement type and mode
    measurement_cols = [
        get_col(f"{__measurement_type__}_t1", "mean"),
        get_col(f"{__measurement_type__}_t2", "mean"),
        get_col(f"{__measurement_type__}_t3", "mean"),
    ]

    # Verify columns exist
    missing_cols = [col for col in measurement_cols if col not in summary.columns]
    if missing_cols:
        print(f"  ⚠️  Skipping Measurement Space PCA: Missing columns {missing_cols}")
        return

    X = summary[measurement_cols].values

    # Handle missing values
    if np.any(np.isnan(X)):
        print("  ⚠️  Skipping Measurement Space PCA: Contains NaN values")
        return

    # Standardize (no log transform for measurements - they're already in comparable units)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # PCA
    pca = PCA(n_components=2)
    X_pca = pca.fit_transform(X_scaled)

    # Plot
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle(f"PCA: {get_label('long')} Profiles (Measurement Space)",
                 fontsize=14, fontweight="bold")

    # Panel 1: Colored by max growth
    scatter = axes[0].scatter(
        X_pca[:, 0],
        X_pca[:, 1],
        c=summary[get_col(f"max_{__measurement_type__}")],
        cmap="viridis",
        alpha=0.7,
        edgecolors="black",
        linewidths=0.5,
        s=60
    )

    axes[0].set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%} variance)")
    axes[0].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%} variance)")
    axes[0].set_title(f"Colored by {get_label('growth_metric')}")
    axes[0].grid(True, alpha=0.3)

    cbar = plt.colorbar(scatter, ax=axes[0])
    cbar.set_label(get_label('growth_metric'))

    # Panel 2: Loading plot (timepoint contributions)
    loadings = pca.components_.T
    timepoint_names = ["t1", "t2", "t3"]

    for i, name in enumerate(timepoint_names):
        axes[1].arrow(0, 0, loadings[i, 0], loadings[i, 1],
                     head_width=0.05, head_length=0.05, fc='red', ec='red', alpha=0.7, linewidth=2)
        axes[1].text(loadings[i, 0]*1.15, loadings[i, 1]*1.15, name,
                    fontsize=12, ha='center', va='center', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='red', alpha=0.8))

    axes[1].set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%} variance)")
    axes[1].set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%} variance)")
    axes[1].set_title("PCA Loadings (Timepoint Contributions)")
    axes[1].grid(True, alpha=0.3)
    axes[1].axhline(y=0, color='k', linestyle='-', linewidth=0.5)
    axes[1].axvline(x=0, color='k', linestyle='-', linewidth=0.5)

    # Set axis limits to ensure labels are visible
    max_abs = max(abs(loadings.min()), abs(loadings.max()))
    margin = max_abs * 0.3
    axes[1].set_xlim(-max_abs - margin, max_abs + margin)
    axes[1].set_ylim(-max_abs - margin, max_abs + margin)

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}pca_measurement_space.png")
    plt.savefig(output_dir / f"{__plot_prefix__}pca_measurement_space.pdf")
    plt.close()

    print("  ✓ PCA (Measurement Space) plotted")


def plot_summary_statistics(df: pd.DataFrame, output_dir: Path):
    """
    Create summary statistics table and distribution plots.

    Parameters
    ----------
    df : pd.DataFrame
        Processed plate data
    output_dir : Path
        Output directory for plots
    """
    summary = load_stats_file(output_dir)

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Summary Statistics", fontsize=14, fontweight="bold")

    # Histogram of max_OD
    axes[0, 0].hist(summary[get_col(f"max_{__measurement_type__}")], bins=30, edgecolor="black",
                    alpha=0.7, color="steelblue")
    axes[0, 0].set_xlabel(f"Max {get_label('short')}")
    axes[0, 0].set_ylabel("Frequency")
    axes[0, 0].set_title(f"Distribution of {get_label('growth_metric')}")
    axes[0, 0].grid(True, axis="y", alpha=0.3)
    axes[0, 0].axvline(summary[get_col(f"max_{__measurement_type__}")].median(), color='red',
                       linestyle='--', linewidth=2,
                       label=f'Median: {summary[get_col(f"max_{__measurement_type__}")].median():.3f}')
    axes[0, 0].axvline(summary[get_col(f"max_{__measurement_type__}")].mean(), color='orange',
                       linestyle='--', linewidth=2,
                       label=f'Mean: {summary[get_col(f"max_{__measurement_type__}")].mean():.3f}')
    axes[0, 0].axvline(0, color='black', linestyle='-', linewidth=1, alpha=0.3)
    axes[0, 0].legend()

    # Histogram of replicate count
    axes[0, 1].hist(summary["Replicate_count"], bins=range(1, 8),
                    edgecolor="black", alpha=0.7, color="coral")
    axes[0, 1].set_xlabel("Number of Replicates")
    axes[0, 1].set_ylabel("Frequency")
    axes[0, 1].set_title("Replicate Count Distribution")
    axes[0, 1].grid(True, axis="y", alpha=0.3)

    # Violin plot of measurement at each timepoint
    timepoint_data = []
    for tp in ["t1", "t2", "t3"]:
        for val in summary[get_col(f"{__measurement_type__}_{tp}", "mean")]:
            timepoint_data.append({"Timepoint": tp, get_label('short'): val})

    tp_df = pd.DataFrame(timepoint_data)
    sns.violinplot(data=tp_df, x="Timepoint", y=get_label('short'), ax=axes[1, 0])
    axes[1, 0].set_title(f"{get_label('short')} Distribution by Timepoint")
    axes[1, 0].grid(True, axis="y", alpha=0.3)
    axes[1, 0].axhline(y=0, color='red', linestyle='--', linewidth=1, alpha=0.5)

    # Summary table (as text)
    summary_text = f"""
    CONDITIONS
    Total: {len(summary)}

    GROWTH ({get_label('growth_metric')})
    Mean: {summary[get_col(f'max_{__measurement_type__}')].mean():.3f}
    Median: {summary[get_col(f'max_{__measurement_type__}')].median():.3f}
    Std: {summary[get_col(f'max_{__measurement_type__}')].std():.3f}
    Range: [{summary[get_col(f'max_{__measurement_type__}')].min():.3f}, {summary[get_col(f'max_{__measurement_type__}')].max():.3f}]

    VARIABILITY (CV)
    Mean CV: {summary[[get_col(f'{__measurement_type__}_t1', 'cv'), get_col(f'{__measurement_type__}_t2', 'cv'), get_col(f'{__measurement_type__}_t3', 'cv')]].mean().mean():.3f}

    REPLICATES
    Mean: {summary['Replicate_count'].mean():.1f}
    Mode: {summary['Replicate_count'].mode()[0]}
    """
    axes[1, 1].text(0.1, 0.5, summary_text, fontsize=10, verticalalignment="center",
                   fontfamily="monospace")
    axes[1, 1].axis("off")
    axes[1, 1].set_title("Summary Statistics")

    plt.tight_layout()
    plt.savefig(output_dir / f"{__plot_prefix__}summary_statistics.png")
    plt.savefig(output_dir / f"{__plot_prefix__}summary_statistics.pdf")
    plt.close()

    print("  ✓ Summary statistics plotted")


def main():
    """Command-line interface for visualization."""
    parser = argparse.ArgumentParser(
        description="Exploratory visualization of plate data"
    )

    parser.add_argument(
        "analysis_dir",
        help="Directory containing analysis results from analyze_plate_replicates.py"
    )

    parser.add_argument(
        "--source-data-id",
        type=str,
        default=None,
        help="Source data identifier for output file prefixing (auto-detected from file names)"
    )

    parser.add_argument(
        "--mode",
        type=str,
        choices=["absolute", "relative", "norm"],
        default=None,
        help="Analysis mode: absolute (raw OD600), relative (variation vs baseline), or norm (legacy)"
    )

    args = parser.parse_args()

    # Set global mode suffix and measurement type
    global __mode_suffix__, __measurement_type__

    # Check for .measurement_type file to detect non-OD600 measurements
    # This file is created by preprocess_measurement_data.py
    analysis_dir_path = Path(args.analysis_dir)

    # Try to find .measurement_type in various locations
    metadata_locations = []

    # 1. Analysis directory itself
    metadata_locations.append(analysis_dir_path / ".measurement_type")

    # 2. Parent of analysis directory (output base)
    metadata_locations.append(analysis_dir_path.parent / ".measurement_type")

    # 3. Infer source data directory from analysis dir name
    # Pattern: "outputs/SOURCE_ID_experimental_analysis_MODE"
    #       -> "data/experimental/SOURCE_ID/"
    if "_experimental_analysis" in analysis_dir_path.name:
        source_id = analysis_dir_path.name.split("_experimental_analysis")[0]

        # Try both with and without common prefixes
        for prefix in ["data/experimental", "data/processed", "."]:
            possible_data_dir = Path(prefix) / source_id
            metadata_locations.append(possible_data_dir / ".measurement_type")

            # Also try removing common directory name suffixes
            if source_id.endswith("_results"):
                alt_source_id = source_id
                metadata_locations.append(Path(prefix) / alt_source_id / ".measurement_type")

    # 4. Check current directory
    metadata_locations.append(Path(".measurement_type"))

    # Try each location
    for metadata_file in metadata_locations:
        if metadata_file.exists():
            try:
                with open(metadata_file) as f:
                    __measurement_type__ = f.read().strip()
                    print(f"✓ Detected measurement type from {metadata_file}: {__measurement_type__}")
                    break
            except Exception:
                continue

    if args.mode:
        # Map mode to column suffix
        # Mode "relative" uses "fold_change" suffix in the data
        if args.mode == "relative":
            __mode_suffix__ = "fold_change"
        else:
            __mode_suffix__ = args.mode
    else:
        # Auto-detect from files
        __mode_suffix__ = "norm"  # Default for backward compatibility

    analysis_dir = Path(args.analysis_dir)

    if not analysis_dir.exists():
        print(f"Error: Directory not found: {analysis_dir}", file=sys.stderr)
        return 1

    # Auto-detect mode from files if not specified
    if not args.mode:
        if list(analysis_dir.glob("*_absolute.tsv")):
            __mode_suffix__ = "absolute"
        elif list(analysis_dir.glob("*_relative.tsv")):
            __mode_suffix__ = "fold_change"  # Relative mode uses fold_change columns
        else:
            __mode_suffix__ = "norm"  # Legacy

    # Map column suffix to file suffix (fold_change -> relative) early for file detection
    file_suffix = "relative" if __mode_suffix__ == "fold_change" else __mode_suffix__

    # Extract source_data_id from existing files if not provided
    source_data_id = args.source_data_id
    if source_data_id is None:
        # Try to detect from replicate_statistics files with mode suffix
        stats_pattern = f"*replicate_statistics_{file_suffix}.tsv"
        stats_files = list(analysis_dir.glob(stats_pattern))

        # Fallback to old naming
        if not stats_files:
            stats_files = list(analysis_dir.glob("*replicate_statistics.tsv"))

        if stats_files:
            stats_file = stats_files[0].name
            # Extract prefix before "replicate_statistics"
            # e.g., "v10_..._replicate_statistics_relative.tsv" -> "v10_..."
            prefix = stats_file.split("replicate_statistics")[0].rstrip("_")
            # Add back "plate_designs_" if it was removed
            if prefix and not prefix.startswith("plate_designs_"):
                source_data_id = f"plate_designs_{prefix}"
            else:
                source_data_id = prefix

        # Fallback to directory name
        if source_data_id is None or source_data_id == "":
            # Extract from directory name
            # e.g., "plate_designs_v10_..._experimental_analysis_relative"
            dir_name = analysis_dir.name
            if "_experimental_analysis" in dir_name:
                source_data_id = dir_name.split("_experimental_analysis")[0]
            else:
                source_data_id = "experimental_analysis"

    # Generate output file prefix
    output_prefix = source_data_id.replace("plate_designs_", "")
    if output_prefix and not output_prefix.endswith("_"):
        output_prefix += "_"

    # Check required files (mode-specific)
    required_base_files = [
        f"processed_data_{file_suffix}.tsv",
        f"replicate_statistics_{file_suffix}.tsv"
    ]

    # Try both prefixed and non-prefixed versions
    for base_fname in required_base_files:
        prefixed_fname = f"{output_prefix}{base_fname}"
        legacy_fname = base_fname.replace(f"_{file_suffix}", "_normalized" if __mode_suffix__ == "norm" else "")

        if not (analysis_dir / prefixed_fname).exists() and \
           not (analysis_dir / base_fname).exists() and \
           not (analysis_dir / f"{output_prefix}{legacy_fname}").exists():
            print(f"Error: Required file not found: {prefixed_fname}", file=sys.stderr)
            print(f"Run analyze_plate_replicates.py with --mode {file_suffix} first.", file=sys.stderr)
            return 1

    print("="*80)
    print(f"Exploratory Data Visualization - {__mode_suffix__.upper()} MODE")
    print("="*80)
    print()
    print(f"🏷️  Source Data ID: {source_data_id}")
    print(f"🏷️  Output Prefix: {output_prefix}")
    print(f"📊 Analysis Mode: {__mode_suffix__}")
    print()

    # Load processed data (try prefixed first, then non-prefixed)
    # Note: file suffix may differ from column suffix (relative vs fold_change)

    print("Loading processed data...")
    data_file = analysis_dir / f"{output_prefix}processed_data_{file_suffix}.tsv"
    if not data_file.exists():
        data_file = analysis_dir / f"processed_data_{file_suffix}.tsv"
    if not data_file.exists() and __mode_suffix__ == "norm":
        # Backward compatibility with old naming
        data_file = analysis_dir / f"{output_prefix}processed_data_normalized.tsv"
    if not data_file.exists():
        data_file = analysis_dir / "processed_data_normalized.tsv"

    df = pd.read_csv(data_file, sep="\t")
    print(f"  Loaded {len(df)} wells from {data_file.name}")
    print()

    # Generate plots. The plotting functions read the output filename prefix and
    # analysis dir from these module globals (they have safe defaults at module
    # load so the functions can also be called directly, e.g. in tests).
    print("Generating plots...")

    global __plot_prefix__, __analysis_dir__
    __plot_prefix__ = output_prefix
    __analysis_dir__ = analysis_dir

    plot_growth_curves(df, analysis_dir)
    plot_dose_response(df, analysis_dir)
    plot_heatmaps(df, analysis_dir)
    plot_replicate_variability(df, analysis_dir)
    plot_pca(df, analysis_dir)
    plot_pca_measurement_space(df, analysis_dir)
    plot_summary_statistics(df, analysis_dir)

    print()
    print(f"✓ All plots saved to {analysis_dir}/")
    print()
    print("Generated files:")
    print(f"  - {output_prefix}growth_curves.png/.pdf")
    print(f"  - {output_prefix}dose_response_curves.png/.pdf")
    print(f"  - {output_prefix}heatmaps.png/.pdf")
    print(f"  - {output_prefix}replicate_variability.png/.pdf")
    print(f"  - {output_prefix}pca_ingredient_space.png/.pdf")
    print(f"  - {output_prefix}pca_measurement_space.png/.pdf")
    print(f"  - {output_prefix}summary_statistics.png/.pdf")

    return 0


if __name__ == "__main__":
    sys.exit(main())
