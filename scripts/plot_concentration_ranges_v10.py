#!/usr/bin/env python3
"""
Plot concentration ranges and actual chosen concentrations for v10 plate design.

This script creates a visualization showing:
1. The min-max concentration range for each varied ingredient
2. The actual concentrations chosen in the plate design (marked as points)
"""

import json
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path


def load_design_data(design_dir: Path):
    """Load factors (ranges) and design matrix (chosen concentrations)."""
    # Load ranges
    with open(design_dir / "factors_v10.json") as f:
        factors = json.load(f)

    # Load chosen concentrations
    design_matrix = pd.read_csv(design_dir / "design_matrix_v10.csv")

    return factors, design_matrix


def plot_concentration_ranges(factors, design_matrix, output_path: Path):
    """Create a plot showing ranges and chosen concentrations."""

    # Set up the plot
    fig, ax = plt.subplots(figsize=(12, 8))

    # Number of ingredients
    n_ingredients = len(factors)
    y_positions = np.arange(n_ingredients)

    # Colors for different ingredients
    colors = plt.cm.Set2(np.linspace(0, 1, n_ingredients))

    # Plot each ingredient
    for i, factor in enumerate(factors):
        name = factor["name"]
        min_val = factor["min"]
        max_val = factor["max"]

        # Get actual concentrations for this ingredient from design matrix
        actual_concentrations = design_matrix[name].values

        # Plot range as a horizontal line
        ax.plot([min_val, max_val], [i, i], 'o-', color=colors[i],
                linewidth=3, markersize=10, alpha=0.6, label=f'{name} range')

        # Plot actual chosen concentrations as scatter points
        ax.scatter(actual_concentrations, [i] * len(actual_concentrations),
                  color=colors[i], s=50, alpha=0.7, zorder=10, marker='|', linewidths=2)

        # Add range text annotation
        ax.text(min_val, i - 0.15, f'{min_val:.2e}', fontsize=8, ha='center', va='top')
        ax.text(max_val, i - 0.15, f'{max_val:.2e}', fontsize=8, ha='center', va='top')

    # Set y-axis labels
    ingredient_labels = [f"{f['name']}\n({f['unit']})" for f in factors]
    ax.set_yticks(y_positions)
    ax.set_yticklabels(ingredient_labels, fontsize=11)

    # Use log scale for x-axis since ranges vary widely
    ax.set_xscale('log')
    ax.set_xlabel('Concentration (log scale)', fontsize=13, fontweight='bold')
    ax.set_ylabel('Ingredient', fontsize=13, fontweight='bold')
    ax.set_title('Concentration Ranges and Chosen Values\nMP Medium v10 MaxPro OptBlock Design',
                 fontsize=14, fontweight='bold', pad=20)

    # Add grid
    ax.grid(True, alpha=0.3, axis='x')

    # Add legend explaining the visualization
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], color='gray', linewidth=3, marker='o', markersize=8,
               label='Min-Max Range', alpha=0.6),
        Line2D([0], [0], color='gray', marker='|', linewidth=0, markersize=10,
               label='Chosen Concentrations', markeredgewidth=2)
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=11)

    # Adjust layout
    plt.tight_layout()

    # Save the plot
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"Plot saved to: {output_path}")

    # Also save as PDF for publication quality
    pdf_path = output_path.with_suffix('.pdf')
    plt.savefig(pdf_path, bbox_inches='tight')
    print(f"PDF saved to: {pdf_path}")

    plt.close()


def plot_concentration_ranges_linear(factors, design_matrix, output_path: Path):
    """Create a second version with separate subplots (linear scale) for each ingredient."""

    n_ingredients = len(factors)
    fig, axes = plt.subplots(n_ingredients, 1, figsize=(14, 3 * n_ingredients))

    if n_ingredients == 1:
        axes = [axes]

    colors = plt.cm.Set2(np.linspace(0, 1, n_ingredients))

    for i, (factor, ax) in enumerate(zip(factors, axes)):
        name = factor["name"]
        min_val = factor["min"]
        max_val = factor["max"]
        unit = factor["unit"]

        # Get actual concentrations
        actual_concentrations = design_matrix[name].values

        # Create histogram/distribution
        ax.hist(actual_concentrations, bins=30, alpha=0.6, color=colors[i],
                edgecolor='black', linewidth=0.5)

        # Mark the range boundaries
        ax.axvline(min_val, color='red', linestyle='--', linewidth=2, label=f'Min ({min_val:.3e})')
        ax.axvline(max_val, color='red', linestyle='--', linewidth=2, label=f'Max ({max_val:.3e})')

        # Labels
        ax.set_xlabel(f'Concentration ({unit})', fontsize=11, fontweight='bold')
        ax.set_ylabel('Count', fontsize=11, fontweight='bold')
        ax.set_title(f'{name}', fontsize=12, fontweight='bold')
        ax.legend(loc='upper right', fontsize=9)
        ax.grid(True, alpha=0.3, axis='y')

    plt.suptitle('Distribution of Chosen Concentrations by Ingredient\nMP Medium v10 MaxPro OptBlock Design',
                 fontsize=14, fontweight='bold', y=0.995)
    plt.tight_layout()

    # Save
    histogram_path = output_path.parent / f"{output_path.stem}_histograms{output_path.suffix}"
    plt.savefig(histogram_path, dpi=300, bbox_inches='tight')
    print(f"Histogram plot saved to: {histogram_path}")

    pdf_path = histogram_path.with_suffix('.pdf')
    plt.savefig(pdf_path, bbox_inches='tight')
    print(f"Histogram PDF saved to: {pdf_path}")

    plt.close()


def print_summary_statistics(factors, design_matrix):
    """Print summary statistics for each ingredient."""
    print("\n" + "=" * 80)
    print("CONCENTRATION SUMMARY STATISTICS")
    print("=" * 80)

    for factor in factors:
        name = factor["name"]
        min_val = factor["min"]
        max_val = factor["max"]
        unit = factor["unit"]

        actual = design_matrix[name].values

        print(f"\n{name} ({unit}):")
        print(f"  Specified Range: [{min_val:.4e}, {max_val:.4e}]")
        print(f"  Actual Range:    [{actual.min():.4e}, {actual.max():.4e}]")
        print(f"  Mean ± SD:       {actual.mean():.4e} ± {actual.std():.4e}")
        print(f"  Median:          {np.median(actual):.4e}")
        print(f"  N points:        {len(actual)}")

        # Check if all points are within specified range
        if actual.min() >= min_val and actual.max() <= max_val:
            print("  ✓ All points within specified range")
        else:
            print("  ✗ WARNING: Some points outside specified range!")


def main():
    """Main execution function."""
    # Define paths
    base_dir = Path(__file__).parent.parent
    design_dir = base_dir / "data" / "designs" / "MP_latinhypercube" / "plate_designs_v10_maxprooptblock_long"
    output_dir = design_dir

    # Load data
    print("Loading design data...")
    factors, design_matrix = load_design_data(design_dir)

    # Print summary statistics
    print_summary_statistics(factors, design_matrix)

    # Create plots
    print("\nGenerating plots...")
    output_path = output_dir / "concentration_ranges_v10.png"
    plot_concentration_ranges(factors, design_matrix, output_path)

    # Create histogram version
    plot_concentration_ranges_linear(factors, design_matrix, output_path)

    print("\n" + "=" * 80)
    print("DONE! Plots saved to:")
    print(f"  - {output_dir / 'concentration_ranges_v10.png'}")
    print(f"  - {output_dir / 'concentration_ranges_v10.pdf'}")
    print(f"  - {output_dir / 'concentration_ranges_v10_histograms.png'}")
    print(f"  - {output_dir / 'concentration_ranges_v10_histograms.pdf'}")
    print("=" * 80)


if __name__ == "__main__":
    main()
