#!/usr/bin/env python3
"""
Generate explanatory single-row heatmap for alternate ingredients.

Exactly matches the styling of the original full evidence sources heatmap.
Uses multi-layer column-based rendering with 7 distinct evidence type colors.

Can generate heatmaps for any row in evidence_sources_v13.tsv via command-line arguments.
"""

import argparse
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Polygon
from matplotlib.colors import ListedColormap
from matplotlib.legend_handler import HandlerPatch
import numpy as np
import pandas as pd
from pathlib import Path

# Configure matplotlib for proper text rendering in vector formats
plt.rcParams['svg.fonttype'] = 'none'  # Keep text as text in SVG (not paths)
plt.rcParams['pdf.fonttype'] = 42       # TrueType fonts in PDF (renders text as strings)


class DiagonalHatchHandler(HandlerPatch):
    """Custom legend handler for diagonal hatched triangle."""
    def create_artists(self, legend, orig_handle, xdescent, ydescent, width, height, fontsize, trans):
        # Create rectangle background
        rect = mpatches.Rectangle([xdescent, ydescent], width, height,
                                   facecolor=orig_handle.get_facecolor(),
                                   edgecolor=orig_handle.get_edgecolor(),
                                   linewidth=orig_handle.get_linewidth(),
                                   transform=trans)

        # Create lower diagonal triangle with hatching
        triangle = Polygon([[xdescent, ydescent],
                           [xdescent + width, ydescent],
                           [xdescent + width, ydescent + height]],
                          facecolor=orig_handle.get_facecolor(),
                          edgecolor='none',
                          hatch='///',
                          transform=trans)

        return [rect, triangle]

# Complete color palette extracted from original heatmap (pastel for cells)
EVIDENCE_COLORS = {
    'Embedding_Similarity': '#AEC0DB',           # Light blue
    'Genome_Annotation': '#A1CAAF',              # Light green - Metabolic/Genomic
    'Metabolic_Gap_Analysis': '#A1CAAF',         # Light green - Metabolic/Genomic (same as Genome)
    'TCA_Pathway': '#A1CAAF',                    # Light green - Metabolic/Genomic (same as Genome)
    'C1_Pathway': '#A1CAAF',                     # Light green - Metabolic/Genomic (same as Genome)
    'REE_Chemistry': '#C6C0DC',                  # Lavender - Chemistry
    'Published_Media': '#E4AFB1',                # Light pink - Published Media
    'Experimental_Quintile': '#E8BA8C',          # Light orange - Experimental
    'Experimental_Correlation': '#E8BA8C',       # Light orange - Experimental (same as Quintile)
    'Established_Biochemistry': '#D4B1A1',       # Tan/beige
    'LLM_Inference': '#DFA0A2'                   # Dusty rose
}

# Vivid colors for column headers (more saturated versions)
HEADER_COLORS = {
    'Embedding_Similarity': '#5B8BC4',           # Vivid blue
    'Genome_Annotation': '#4A9B5E',              # Vivid green - Metabolic/Genomic
    'Metabolic_Gap_Analysis': '#4A9B5E',         # Vivid green - Metabolic/Genomic
    'TCA_Pathway': '#4A9B5E',                    # Vivid green - Metabolic/Genomic
    'C1_Pathway': '#4A9B5E',                     # Vivid green - Metabolic/Genomic
    'REE_Chemistry': '#8B7FC7',                  # Vivid lavender - Chemistry
    'Published_Media': '#D97B7F',                # Vivid pink - Published Media
    'Experimental_Quintile': '#D89654',          # Vivid orange - Experimental
    'Experimental_Correlation': '#D89654',       # Vivid orange - Experimental
    'Established_Biochemistry': '#B8906B',       # Vivid tan/brown
    'LLM_Inference': '#C96B70'                   # Vivid dusty rose
}

# Mapping evidence types to legend categories (7 distinct)
LEGEND_CATEGORIES = {
    'Embedding_Similarity': ('Embedding (KG)', '#AEC0DB'),
    'Genome_Annotation': ('Metabolic / Genomic', '#A1CAAF'),
    'Metabolic_Gap_Analysis': ('Metabolic / Genomic', '#A1CAAF'),  # Same as Genome
    'TCA_Pathway': ('Metabolic / Genomic', '#A1CAAF'),  # Same as Genome
    'C1_Pathway': ('Metabolic / Genomic', '#A1CAAF'),  # Same as Genome
    'REE_Chemistry': ('Chemistry', '#C6C0DC'),
    'Published_Media': ('Published Media', '#E4AFB1'),
    'Experimental_Quintile': ('Experimental', '#E8BA8C'),
    'Experimental_Correlation': ('Experimental', '#E8BA8C'),  # Same as Quintile
    'Established_Biochemistry': ('Established Biochemistry', '#D4B1A1'),
    'LLM_Inference': ('LLM Inference', '#DFA0A2')
}

COUNT_COLOR = '#CC0000'  # Bright red for count column
TEXT_COLOR = '#333333'   # Dark gray for text
GRID_COLOR = '#FFFFFF'   # White grid lines


def sanitize_name(name: str) -> str:
    """Sanitize ingredient name for use in filename."""
    # Replace spaces and special characters with underscores
    return name.replace(' ', '_').replace('(', '').replace(')', '').replace('+', 'plus').lower()


def find_row_by_ingredient(ingredient_name: str, tsv_path: Path) -> int:
    """Find row number (1-indexed) by ingredient name."""
    df = pd.read_csv(tsv_path, sep='\t')
    matching_rows = df[df['Ingredient'].str.lower() == ingredient_name.lower()]
    if matching_rows.empty:
        raise ValueError(f"Ingredient '{ingredient_name}' not found in {tsv_path}")
    return matching_rows.index[0] + 1  # Convert to 1-indexed


def create_explanatory_heatmap(row_number: int, output_dir: Path,
                                output_prefix: str = None, tsv_path: Path = None):
    """
    Create single-row explanatory heatmap for specified row.

    Args:
        row_number: Row number in evidence_sources_v13.tsv (1-indexed, excluding header)
        output_dir: Directory for output files
        output_prefix: Optional prefix for output filenames (auto-generated if None)
        tsv_path: Path to evidence sources TSV file (default: data/designs/MP_plus/MP_plus_v13_agentic/evidence_sources_v13.tsv)
    """
    # Default TSV path
    if tsv_path is None:
        base_dir = Path(__file__).parent.parent
        tsv_path = base_dir / 'data' / 'designs' / 'MP_plus' / 'MP_plus_v13_agentic' / 'evidence_sources_v13.tsv'

    # Read TSV file
    df = pd.read_csv(tsv_path, sep='\t')

    # Extract data for specified row (convert to 0-indexed)
    row = df.iloc[row_number - 1]
    ingredient_name = row['Ingredient']
    original = row['Original']

    # Evidence column names (internal) - grouped by legend category for visual clarity
    # REE_Chemistry removed per user request
    evidence_columns = [
        'Embedding_Similarity',       # Blue - Embedding (KG)
        'Genome_Annotation',          # Green - Metabolic/Genomic
        'Metabolic_Gap_Analysis',     # Green - Metabolic/Genomic (grouped with Genome)
        'TCA_Pathway',                # Green - Metabolic/Genomic (grouped with Genome)
        'C1_Pathway',                 # Green - Metabolic/Genomic (grouped with Genome)
        'Published_Media',            # Pink - Published Media
        'Experimental_Quintile',      # Orange - Experimental
        'Experimental_Correlation',   # Orange - Experimental (grouped with Quintile)
        'Established_Biochemistry',   # Tan - Established Biochemistry
        'LLM_Inference'               # Rose - LLM Inference
    ]

    # Column labels for display (rotated 45°) - matches evidence_columns order
    # REE Chemistry removed
    column_labels = [
        'Embedding\nSimilarity',
        'Genome\nAnnotation',
        'Metabolic Gap\nAnalysis',
        'TCA\nPathway',
        'C1\nPathway',
        'Published\nMedia',
        'Expt. Quintile',
        'Expt. Correlation',
        'Established\nBiochemistry',
        'LLM\nInference',
        '# Sources'
    ]

    # Extract evidence values from TSV (columns 3-13), excluding REE_Chemistry
    # Get all 11 original columns, then remove REE_Chemistry (index 5 in 0-indexed after col 3)
    all_values = row.iloc[3:14].values.astype(int).tolist()
    # Remove REE_Chemistry (was at index 5: Emb, Gen, Met, TCA, C1, [REE], Pub...)
    evidence_values = all_values[:5] + all_values[6:]  # Skip index 5 (REE_Chemistry)

    # Calculate number of sources (excluding values > 1 for indirect evidence)
    num_sources = sum(min(v, 1) for v in evidence_values)

    # Auto-generate output prefix if not provided
    if output_prefix is None:
        output_prefix = f"explanatory_heatmap_{sanitize_name(ingredient_name)}"

    # Create figure with white background
    fig, ax = plt.subplots(figsize=(16, 4), dpi=300, facecolor='white')
    ax.set_facecolor('white')

    # Multi-layer column-based rendering
    # Each evidence column gets its own colormap (gray → evidence_color)
    for col_idx, (col_name, value) in enumerate(zip(evidence_columns, evidence_values)):
        # Create column-specific colormap: gray (0) → evidence_color (1 or 2)
        col_color = EVIDENCE_COLORS[col_name]
        cmap = ListedColormap(['#E0E0E0', col_color, col_color])  # 0=gray, 1=solid, 2=solid

        # Create single-column data (map 2→1 for colormap)
        col_data = np.array([[min(value, 1)]])

        # Render this column using imshow with extent positioning
        ax.imshow(col_data, cmap=cmap, aspect='auto', vmin=0, vmax=1,
                  extent=(col_idx - 0.5, col_idx + 0.5, -0.5, 0.5),
                  interpolation='nearest')

        # Add diagonal hatching for indirect evidence (value=2)
        if value == 2:
            triangle = Polygon([
                [col_idx - 0.5, -0.5],
                [col_idx + 0.5, -0.5],
                [col_idx + 0.5, 0.5]
            ], facecolor=col_color, edgecolor='none', hatch='///', linewidth=0)
            ax.add_patch(triangle)

    # Render count column separately with red colormap
    count_cmap = ListedColormap(['#E0E0E0', COUNT_COLOR])  # Light gray for empty
    count_data = np.array([[1]])  # Always colored when count > 0
    ax.imshow(count_data, cmap=count_cmap, aspect='auto', vmin=0, vmax=1,
              extent=(9.5, 10.5, -0.5, 0.5),
              interpolation='nearest')

    # Set axis limits (10 evidence columns + 1 count column = 11 total)
    ax.set_xlim(-0.5, 10.5)
    ax.set_ylim(-0.5, 0.5)

    # Set ticks for grid and labels
    ax.set_xticks(np.arange(11))
    ax.set_yticks([0])

    # Column headers - rotated 45°, positioned above, colored by evidence type
    ax.set_xticks(np.arange(11))
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position('top')

    # Color each column header according to its evidence type (vivid colors)
    for i, (label, col_name) in enumerate(zip(column_labels[:-1], evidence_columns)):
        color = HEADER_COLORS[col_name]
        ax.text(i, 0.7, label, rotation=45, ha='left', va='bottom',
                fontsize=14, fontweight='bold', color=color)

    # Count column header in red
    ax.text(10, 0.7, '# Sources', rotation=45, ha='left', va='bottom',
            fontsize=14, fontweight='bold', color=COUNT_COLOR)

    # Hide default tick labels
    ax.set_xticklabels([])

    # Row label: ingredient name with "(for Original)" below in lighter gray
    ax.set_yticklabels([])  # Clear default labels
    ax.text(-0.7, 0, ingredient_name, ha='right', va='center',
            fontsize=12, color=TEXT_COLOR, fontweight='bold')

    # Add subtitle for alternates (when Original is not "—")
    if original != "—" and pd.notna(original):
        ax.text(-0.7, -0.15, f'(for {original})', ha='right', va='top',
                fontsize=10, color='#999999', style='italic')  # Lighter gray

    # Add cell annotations
    for i, value in enumerate(evidence_values):
        # Symbol: ✓ for present, — for absent (not used in this minimal version)
        if value == 1:
            # Filled cell - no annotation needed (color shows presence)
            pass

    # Add count annotation
    ax.text(10, 0, str(num_sources), ha='center', va='center',
            fontsize=14, fontweight='bold', color='white')

    # Add white grid lines
    ax.set_xticks(np.arange(11) + 0.5, minor=True)
    ax.set_yticks(np.arange(1) + 0.5, minor=True)
    ax.grid(which='minor', color=GRID_COLOR, linestyle='-', linewidth=2)
    ax.tick_params(which='minor', size=0)

    # Remove spines
    for spine in ax.spines.values():
        spine.set_visible(False)

    # Create 9-item legend (7 evidence types + 2 fill styles)
    # Extract unique legend categories (7 distinct evidence types)
    unique_categories = {}
    for col_name in evidence_columns:
        cat_name, cat_color = LEGEND_CATEGORIES[col_name]
        unique_categories[cat_name] = cat_color

    legend_elements = []

    # Add 7 evidence type patches
    for cat_name, cat_color in unique_categories.items():
        patch = mpatches.Patch(
            facecolor=cat_color,
            edgecolor=TEXT_COLOR,
            linewidth=1,
            label=cat_name
        )
        legend_elements.append(patch)

    # Add 2 fill style indicators
    # Direct evidence (solid fill)
    legend_elements.append(
        mpatches.Patch(
            facecolor='#E8BA8C',  # Use experimental color as example
            edgecolor=TEXT_COLOR,
            linewidth=1,
            label='Direct evidence'
        )
    )

    # Indirect/secondary evidence (diagonal hatched fill in lower triangle only)
    indirect_patch = mpatches.Patch(
        facecolor='#E8BA8C',  # Use experimental color as example
        edgecolor=TEXT_COLOR,
        linewidth=1,
        label='Indirect / secondary evidence'
    )
    legend_elements.append(indirect_patch)

    # Position legend below heatmap, centered, 4 columns
    legend = ax.legend(
        handles=legend_elements,
        loc='upper center',
        bbox_to_anchor=(0.5, -0.15),
        ncol=4,
        fontsize=11,
        frameon=True,
        edgecolor=TEXT_COLOR,
        framealpha=1.0,
        handler_map={indirect_patch: DiagonalHatchHandler()}
    )
    legend.get_frame().set_linewidth(1.5)

    plt.tight_layout()

    # Save both PNG and PDF
    saved_files = []
    for ext in ['png', 'pdf']:
        output_path = output_dir / f'{output_prefix}.{ext}'
        plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
        print(f"✓ Saved: {output_path}")
        saved_files.append(output_path)

    plt.close()

    return saved_files


def main():
    """Generate explanatory heatmap with command-line options."""
    parser = argparse.ArgumentParser(
        description='Generate explanatory evidence heatmap for ingredients',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate heatmap for row 17 (Malate) - default
  python generate_explanatory_heatmap.py

  # Generate heatmap for row 11 (Omit PQQ)
  python generate_explanatory_heatmap.py --row 11

  # Generate heatmap for row 12 (PQQH2) with custom prefix
  python generate_explanatory_heatmap.py --row 12 --output-prefix my_pqqh2_heatmap

  # Generate heatmap by ingredient name
  python generate_explanatory_heatmap.py --ingredient "Omit PQQ"
        """
    )
    parser.add_argument(
        '--row',
        type=int,
        default=16,
        help='Row number in evidence_sources_v13.tsv (1-indexed, excluding header). Default: 16 (Malate)'
    )
    parser.add_argument(
        '--ingredient',
        type=str,
        help='Ingredient name (alternative to --row). Example: "Omit PQQ"'
    )
    parser.add_argument(
        '--output-prefix',
        type=str,
        help='Output filename prefix (default: auto-generated from ingredient name)'
    )
    parser.add_argument(
        '--tsv-path',
        type=Path,
        help='Path to evidence sources TSV file (default: data/designs/MP_plus/MP_plus_v13_agentic/evidence_sources_v13.tsv)'
    )

    args = parser.parse_args()

    # Setup paths
    base_dir = Path(__file__).parent.parent
    output_dir = base_dir / "docs" / "figures"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Default TSV path
    if args.tsv_path is None:
        args.tsv_path = base_dir / 'data' / 'designs' / 'MP_plus' / 'MP_plus_v13_agentic' / 'evidence_sources_v13.tsv'

    # Resolve row number from ingredient name if provided
    if args.ingredient:
        try:
            row_number = find_row_by_ingredient(args.ingredient, args.tsv_path)
            print(f"Found ingredient '{args.ingredient}' at row {row_number}")
        except ValueError as e:
            print(f"Error: {e}")
            return 1
    else:
        row_number = args.row

    # Read ingredient name for display
    df = pd.read_csv(args.tsv_path, sep='\t')
    ingredient_name = df.iloc[row_number - 1]['Ingredient']

    print("=" * 80)
    print("GENERATING EXPLANATORY HEATMAP - EXACT ORIGINAL STYLING")
    print("=" * 80)
    print(f"\nIngredient: {ingredient_name} (row {row_number})")
    print(f"Output directory: {output_dir}\n")

    saved_files = create_explanatory_heatmap(row_number, output_dir, args.output_prefix, args.tsv_path)

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nExplanatory heatmap features:")
    print(f"  • Single row: {ingredient_name}")
    print("  • 7 distinct evidence type colors (matching original)")
    print("  • Red count column (#CC0000)")
    print("  • White grid lines (#FFFFFF)")
    print("  • Dark gray text (#333333)")
    print("  • Column headers rotated 45°")
    print("  • 9-item legend (7 evidence types + 2 fill styles)")
    print("  • Multi-layer column-based rendering")
    print("  • Diagonal hatching for indirect evidence (value=2)")
    print("\nSaved files:")
    for f in saved_files:
        print(f"  • {f}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    main()
