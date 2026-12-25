"""
Visualization utilities for optimization report.

Provides plotting functions for:
- Pareto frontier comparison (experimental vs predicted)
- Sobol sensitivity tornado charts
- Bayesian optimization acquisition surfaces
- Uncertainty heatmaps
"""

import functools
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# Publication-quality defaults. APPLIED PER FIGURE, NOT AT IMPORT (#755): this block used
# to be `plt.rcParams.update({...})` at module level, so merely importing this module --
# for any reason, including transitively -- changed how every later figure in the process
# rendered. Arial first meant that on macOS, where Arial has no U+2084, any figure drawn
# afterwards with an "(NH4)2SO4" subscript label got a missing-glyph box; in the test
# suite that surfaced as an escalated UserWarning in an unrelated test module whose only
# offence was being collected after this one. Each plotting function below now applies the
# style inside an `rc_context`, so a caller gets exactly the same figure and the process
# is left as it was found. Importing is free of side effects, and "what does this figure
# look like" no longer depends on import order.
HOUSE_STYLE: Dict[str, object] = {
    'font.size': 10,
    'axes.labelsize': 11,
    'axes.titlesize': 12,
    'xtick.labelsize': 9,
    'ytick.labelsize': 9,
    'legend.fontsize': 9,
    'figure.titlesize': 13,
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
}


def house_style(func):
    """Run ``func`` with HOUSE_STYLE active and restore rcParams afterwards."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with plt.rc_context(HOUSE_STYLE):
            return func(*args, **kwargs)

    return wrapper


@house_style
def plot_pareto_frontier_comparison(
    experimental_file: Path,
    predicted_file: Path,
    output_file: Path,
    measurements: List[str],
    measurement_columns: Dict[str, str],
    mode: str = "absolute"
):
    """
    Plot 3D scatter comparing experimental vs predicted Pareto frontiers.

    Args:
        experimental_file: Path to experimental Pareto CSV
        predicted_file: Path to predicted Pareto CSV
        output_file: Output path (without extension, will create .pdf and .png)
        measurements: List of measurement names (e.g., ["OD600", "Nd_uM"])
        measurement_columns: Mapping of measurement names to actual column names
        mode: "absolute" or "relative"
    """
    if not experimental_file.exists() or not predicted_file.exists():
        print("  ⚠️  Pareto files not found, skipping visualization")
        return

    if len(measurements) < 2:
        print("  ⚠️  Need at least 2 measurements for Pareto plot, skipping")
        return

    # Load data
    exp_data = pd.read_csv(experimental_file)
    pred_data = pd.read_csv(predicted_file)

    # Get actual column names
    meas1_col = measurement_columns.get(measurements[0], measurements[0])
    meas2_col = measurement_columns.get(measurements[1], measurements[1])

    # Check columns exist
    if meas1_col not in exp_data.columns or meas2_col not in exp_data.columns:
        print("  ⚠️  Measurement columns not found in experimental data, skipping")
        return

    # Extract objectives
    exp_obj1 = exp_data[meas1_col].values
    exp_obj2 = exp_data[meas2_col].values

    pred_obj1 = pred_data[measurements[0]].values  # Predicted uses measurement names directly
    pred_obj2 = pred_data[measurements[1]].values

    # Create figure
    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')

    # Plot experimental Pareto (blue, larger)
    ax.scatter(
        exp_obj1, exp_obj2, np.zeros_like(exp_obj1),
        c='#2E86AB', marker='o', s=100, alpha=0.7,
        edgecolors='black', linewidths=0.5,
        label=f'Experimental Pareto (n={len(exp_obj1)})'
    )

    # Plot predicted Pareto (red, smaller)
    ax.scatter(
        pred_obj1, pred_obj2, np.ones_like(pred_obj1) * 0.1,
        c='#A23B72', marker='^', s=60, alpha=0.6,
        edgecolors='black', linewidths=0.5,
        label=f'Predicted Pareto (n={len(pred_obj1)})'
    )

    # Labels and title
    ax.set_xlabel(f'{measurements[0]} ({mode})', fontsize=11, labelpad=10)
    ax.set_ylabel(f'{measurements[1]} ({mode})', fontsize=11, labelpad=10)
    ax.set_zlabel('Layer', fontsize=11, labelpad=10)

    title = f'Pareto Frontier Comparison - {mode.title()} Mode'
    ax.set_title(title, fontsize=13, fontweight='bold', pad=20)

    # Legend
    ax.legend(loc='upper left', frameon=True, framealpha=0.9)

    # View angle
    ax.view_init(elev=20, azim=45)

    # Grid
    ax.grid(True, alpha=0.3, linestyle='--')

    plt.tight_layout()

    # Save both formats
    for ext in ['.pdf', '.png']:
        output_path = output_file.with_suffix(ext)
        fig.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved {ext[1:].upper()}: {output_path.name}")

    plt.close(fig)


@house_style
def plot_sobol_tornado(
    sensitivity_file: Path,
    output_file: Path,
    measurement: str,
    top_n: int = 10,
    mode: str = "absolute"
):
    """
    Plot tornado chart of Sobol sensitivity indices.

    Args:
        sensitivity_file: Path to sensitivity CSV
        output_file: Output path (without extension)
        measurement: Measurement to plot (e.g., "OD600")
        top_n: Number of top ingredients to show
        mode: "absolute" or "relative"
    """
    if not sensitivity_file.exists():
        print("  ⚠️  Sensitivity file not found, skipping tornado plot")
        return

    # Load data
    sensitivity_df = pd.read_csv(sensitivity_file)

    # Filter by measurement
    data = sensitivity_df[sensitivity_df['measurement'] == measurement].copy()

    if data.empty:
        print(f"  ⚠️  No sensitivity data for {measurement}, skipping tornado plot")
        return

    # Sort by total-order index and take top N
    data = data.nlargest(top_n, 'ST')
    data = data.sort_values('ST', ascending=True)  # Ascending for horizontal bars

    # Create figure
    fig, ax = plt.subplots(figsize=(10, max(6, top_n * 0.5)))

    # Colors for bars
    colors = plt.cm.RdYlGn_r(data['ST'].values / data['ST'].max())

    # Horizontal bar chart
    y_pos = np.arange(len(data))
    ax.barh(
        y_pos,
        data['ST'].values,
        color=colors,
        edgecolor='black',
        linewidth=0.5,
        alpha=0.8
    )

    # Add value labels on bars
    for i, (idx, row) in enumerate(data.iterrows()):
        ax.text(
            row['ST'] + 0.02,
            i,
            f"{row['ST']:.3f}",
            va='center',
            ha='left',
            fontsize=9,
            fontweight='bold'
        )

    # Y-axis: ingredient names
    ingredient_labels = [ing.replace('_first', '').replace('_mM', ' (mM)').replace('_uM', ' (µM)')
                        for ing in data['ingredient'].values]
    ax.set_yticks(y_pos)
    ax.set_yticklabels(ingredient_labels, fontsize=10)

    # X-axis
    ax.set_xlabel('Total-Order Sobol Index (ST)', fontsize=11, fontweight='bold')
    ax.set_xlim(0, min(1.2, data['ST'].max() * 1.2))

    # Title
    title = f'Ingredient Sensitivity Analysis - {measurement} ({mode.title()})'
    ax.set_title(title, fontsize=13, fontweight='bold', pad=15)

    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    # Add interpretation text
    textstr = (
        f"Higher ST → Greater influence on {measurement}\n"
        f"ST > 0.3: High impact | ST > 0.1: Moderate | ST < 0.1: Low"
    )
    ax.text(
        0.98, 0.02, textstr,
        transform=ax.transAxes,
        fontsize=8,
        verticalalignment='bottom',
        horizontalalignment='right',
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.3)
    )

    plt.tight_layout()

    # Save both formats
    for ext in ['.pdf', '.png']:
        output_path = output_file.with_suffix(ext)
        fig.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved {ext[1:].upper()}: {output_path.name}")

    plt.close(fig)


@house_style
def plot_acquisition_surface_2d(
    suggestions_file: Path,
    output_file: Path,
    ingredient1: str,
    ingredient2: str,
    mode: str = "absolute"
):
    """
    Plot 2D contour of Expected Improvement acquisition function.

    Args:
        suggestions_file: Path to Bayesian optimization suggestions CSV
        output_file: Output path (without extension)
        ingredient1: First ingredient for x-axis
        ingredient2: Second ingredient for y-axis
        mode: "absolute" or "relative"
    """
    if not suggestions_file.exists():
        print("  ⚠️  Suggestions file not found, skipping acquisition plot")
        return

    # Load suggestions
    suggestions = pd.read_csv(suggestions_file)

    # Check ingredients exist
    if ingredient1 not in suggestions.columns or ingredient2 not in suggestions.columns:
        # Use first two ingredient columns
        ingredient_cols = [c for c in suggestions.columns
                          if c not in ['EI'] and not c.endswith('_predicted') and not c.endswith('_std')]
        if len(ingredient_cols) >= 2:
            ingredient1 = ingredient_cols[0]
            ingredient2 = ingredient_cols[1]
        else:
            print("  ⚠️  Insufficient ingredient columns, skipping acquisition plot")
            return

    # Extract data
    x = suggestions[ingredient1].values
    y = suggestions[ingredient2].values
    ei = suggestions['EI'].values

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 8))

    # Scatter plot with EI as color
    scatter = ax.scatter(
        x, y, c=ei,
        cmap='YlOrRd',
        s=100,
        alpha=0.7,
        edgecolors='black',
        linewidths=0.5
    )

    # Colorbar
    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label('Expected Improvement (EI)', fontsize=11, fontweight='bold')

    # Mark top 5 suggestions
    top5_idx = np.argsort(ei)[-5:]
    ax.scatter(
        x[top5_idx], y[top5_idx],
        marker='*', s=500, c='gold',
        edgecolors='black', linewidths=1.5,
        label='Top 5 EI', zorder=10
    )

    # Annotate top 3
    for i, idx in enumerate(top5_idx[-3:], 1):
        ax.annotate(
            f'#{i}',
            (x[idx], y[idx]),
            xytext=(10, 10),
            textcoords='offset points',
            fontsize=10,
            fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.7),
            arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0', lw=1.5)
        )

    # Labels and title
    ing1_label = ingredient1.replace('_first', '').replace('_mM', ' (mM)')
    ing2_label = ingredient2.replace('_first', '').replace('_mM', ' (mM)')

    ax.set_xlabel(ing1_label, fontsize=11, fontweight='bold')
    ax.set_ylabel(ing2_label, fontsize=11, fontweight='bold')

    title = f'Expected Improvement Acquisition Surface - {mode.title()}'
    ax.set_title(title, fontsize=13, fontweight='bold', pad=15)

    # Legend
    ax.legend(loc='best', frameon=True, framealpha=0.9)

    # Grid
    ax.grid(True, alpha=0.3, linestyle='--')

    plt.tight_layout()

    # Save both formats
    for ext in ['.pdf', '.png']:
        output_path = output_file.with_suffix(ext)
        fig.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved {ext[1:].upper()}: {output_path.name}")

    plt.close(fig)


@house_style
def plot_uncertainty_heatmap(
    uncertainty_file: Path,
    experimental_file: Path,
    output_file: Path,
    measurement: str,
    ingredient1: str,
    ingredient2: str,
    mode: str = "absolute"
):
    """
    Plot 2D heatmap of GP prediction uncertainty.

    Args:
        uncertainty_file: Path to uncertainty grid CSV
        experimental_file: Path to experimental data (for overlay)
        output_file: Output path (without extension)
        measurement: Measurement to plot uncertainty for
        ingredient1: First ingredient for x-axis
        ingredient2: Second ingredient for y-axis
        mode: "absolute" or "relative"
    """
    if not uncertainty_file.exists():
        print("  ⚠️  Uncertainty file not found, skipping heatmap")
        return

    # Load uncertainty grid
    uncertainty = pd.read_csv(uncertainty_file)

    # Check columns
    sigma_col = f'{measurement}_std'
    if sigma_col not in uncertainty.columns:
        print(f"  ⚠️  Uncertainty column {sigma_col} not found, skipping heatmap")
        return

    if ingredient1 not in uncertainty.columns or ingredient2 not in uncertainty.columns:
        # Use first two ingredients
        ingredient_cols = [c for c in uncertainty.columns
                          if not c.endswith('_std') and c != 'index']
        if len(ingredient_cols) >= 2:
            ingredient1 = ingredient_cols[0]
            ingredient2 = ingredient_cols[1]
        else:
            print("  ⚠️  Insufficient ingredient columns, skipping heatmap")
            return

    # Create figure
    fig, ax = plt.subplots(figsize=(11, 9))

    # Extract data
    x = uncertainty[ingredient1].values
    y = uncertainty[ingredient2].values
    sigma = uncertainty[sigma_col].values

    # Create hexbin plot (good for scattered data)
    hexbin = ax.hexbin(
        x, y, C=sigma,
        gridsize=25,
        cmap='plasma',
        mincnt=1,
        edgecolors='none',
        alpha=0.8,
        reduce_C_function=np.mean
    )

    # Colorbar
    cbar = plt.colorbar(hexbin, ax=ax)
    cbar.set_label(f'Prediction Uncertainty (σ) - {measurement}',
                   fontsize=11, fontweight='bold')

    # Overlay experimental points if available
    if experimental_file.exists():
        exp_data = pd.read_csv(experimental_file)
        if ingredient1 in exp_data.columns and ingredient2 in exp_data.columns:
            ax.scatter(
                exp_data[ingredient1],
                exp_data[ingredient2],
                marker='x',
                s=80,
                c='white',
                linewidths=2,
                alpha=0.9,
                label='Experimental conditions'
            )
            ax.legend(loc='best', frameon=True, framealpha=0.9)

    # Labels and title
    ing1_label = ingredient1.replace('_first', '').replace('_mM', ' (mM)')
    ing2_label = ingredient2.replace('_first', '').replace('_mM', ' (mM)')

    ax.set_xlabel(ing1_label, fontsize=11, fontweight='bold')
    ax.set_ylabel(ing2_label, fontsize=11, fontweight='bold')

    title = f'Uncertainty Heatmap - {measurement} ({mode.title()})'
    ax.set_title(title, fontsize=13, fontweight='bold', pad=15)

    # Add interpretation text
    textstr = (
        "Higher σ → Greater uncertainty\n"
        "Explore high-σ regions to improve model"
    )
    ax.text(
        0.02, 0.98, textstr,
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment='top',
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.8)
    )

    plt.tight_layout()

    # Save both formats
    for ext in ['.pdf', '.png']:
        output_path = output_file.with_suffix(ext)
        fig.savefig(output_path, dpi=300, bbox_inches='tight')
        print(f"  ✓ Saved {ext[1:].upper()}: {output_path.name}")

    plt.close(fig)


@house_style
def generate_all_visualizations(
    output_dir: Path,
    mode: str,
    measurements: List[str],
    measurement_columns: Dict[str, str],
    ingredient_names: List[str]
):
    """
    Generate all optimization report visualizations.

    Args:
        output_dir: Directory containing optimization outputs
        mode: "absolute" or "relative"
        measurements: List of measurement names
        measurement_columns: Mapping of measurement names to column names
        ingredient_names: List of ingredient column names
    """
    print(f"\n[Visualizations] Generating plots for {mode} mode...")

    # File paths
    exp_pareto_file = output_dir / f"pareto_experimental_{mode}.csv"
    pred_pareto_file = output_dir / f"pareto_predicted_{mode}.csv"
    sensitivity_file = output_dir / f"sensitivity_sobol_{mode}.csv"
    suggestions_file = output_dir / f"next_experiments_bayesian_{mode}.csv"
    uncertainty_file = output_dir / f"uncertainty_grid_{mode}.csv"

    # 1. Pareto frontier comparison (only if 2+ measurements)
    if len(measurements) >= 2:
        print("  [1/4] Pareto frontier comparison...")
        plot_pareto_frontier_comparison(
            experimental_file=exp_pareto_file,
            predicted_file=pred_pareto_file,
            output_file=output_dir / f"pareto_comparison_{mode}",
            measurements=measurements,
            measurement_columns=measurement_columns,
            mode=mode
        )
    else:
        print("  [1/4] Pareto frontier skipped (need 2+ measurements)")

    # 2. Sobol tornado chart
    print("  [2/4] Sobol sensitivity tornado...")
    plot_sobol_tornado(
        sensitivity_file=sensitivity_file,
        output_file=output_dir / f"sensitivity_tornado_{mode}",
        measurement=measurements[0],  # Primary measurement
        top_n=min(10, len(ingredient_names)),
        mode=mode
    )

    # 3. Acquisition surface
    print("  [3/4] Expected Improvement surface...")
    if len(ingredient_names) >= 2:
        plot_acquisition_surface_2d(
            suggestions_file=suggestions_file,
            output_file=output_dir / f"acquisition_surface_{mode}",
            ingredient1=ingredient_names[0],
            ingredient2=ingredient_names[1],
            mode=mode
        )
    else:
        print("  ⚠️  Need 2+ ingredients for acquisition surface, skipping")

    # 4. Uncertainty heatmap
    print("  [4/4] Uncertainty heatmap...")
    if len(ingredient_names) >= 2:
        plot_uncertainty_heatmap(
            uncertainty_file=uncertainty_file,
            experimental_file=exp_pareto_file,
            output_file=output_dir / f"uncertainty_heatmap_{mode}",
            measurement=measurements[0],
            ingredient1=ingredient_names[0],
            ingredient2=ingredient_names[1],
            mode=mode
        )
    else:
        print("  ⚠️  Need 2+ ingredients for uncertainty heatmap, skipping")

    print("  ✓ All visualizations complete")
