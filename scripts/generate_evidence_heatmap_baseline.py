#!/usr/bin/env python3
"""
Generate baseline evidence sources heatmap for v13 - ALL ingredients (Additional + Alternate).

This is the reference heatmap showing all 16 ingredients with proper labeling:
- Additional ingredients: shown with their names
- Alternate ingredients: shown with replacement labels in parentheses
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path

# Configure matplotlib for proper text rendering
plt.rcParams['svg.fonttype'] = 'none'
plt.rcParams['pdf.fonttype'] = 42

# Evidence category colors (pastel for cells)
EVIDENCE_COLORS = {
    'Embedding_Similarity': '#AEC0DB',
    'Genome_Annotation': '#A1CAAF',
    'Metabolic_Gap_Analysis': '#A1CAAF',
    'TCA_Pathway': '#A1CAAF',
    'C1_Pathway': '#A1CAAF',
    'REE_Chemistry': '#C6C0DC',
    'Published_Media': '#E4AFB1',
    'Experimental_Quintile': '#E8BA8C',
    'Experimental_Correlation': '#E8BA8C',
    'Established_Biochemistry': '#D4B1A1',
    'LLM_Inference': '#DFA0A2'
}

# Column header colors (vivid)
HEADER_COLORS = {
    'Embedding_Similarity': '#4472C4',
    'Genome_Annotation': '#70AD47',
    'Metabolic_Gap_Analysis': '#70AD47',
    'TCA_Pathway': '#70AD47',
    'C1_Pathway': '#70AD47',
    'REE_Chemistry': '#9966CC',
    'Published_Media': '#C55A11',
    'Experimental_Quintile': '#ED7D31',
    'Experimental_Correlation': '#ED7D31',
    'Established_Biochemistry': '#A0522D',
    'LLM_Inference': '#CC5555'
}

COUNT_COLOR = '#CC0000'
TEXT_COLOR = '#333333'
GRID_COLOR = 'white'


def create_evidence_heatmap_baseline(
    evidence_tsv: Path,
    output_dir: Path,
    output_prefix: str = "evidence_sources_heatmap_v13"
):
    """Create evidence sources heatmap for ALL ingredients (baseline reference)."""
    # Read evidence data
    df = pd.read_csv(evidence_tsv, sep='\t')

    # Evidence columns
    evidence_columns = [
        'Embedding_Similarity', 'Genome_Annotation', 'Metabolic_Gap_Analysis',
        'TCA_Pathway', 'C1_Pathway', 'REE_Chemistry', 'Published_Media',
        'Experimental_Quintile', 'Experimental_Correlation',
        'Established_Biochemistry', 'LLM_Inference'
    ]

    # Extract data (all rows - both Additional and Alternate)
    ingredients = df['Ingredient'].tolist()
    types = df['Type'].tolist()
    originals = df['Original'].tolist()
    evidence_matrix = df[evidence_columns].values

    # Calculate counts
    counts = evidence_matrix.sum(axis=1)

    # Create figure
    n_rows = len(ingredients)
    n_cols = len(evidence_columns)

    fig, ax = plt.subplots(figsize=(14, 2 + 0.6 * n_rows), dpi=300)

    # Calculate max count for red scale
    max_count = counts.max()

    # Create cells - light gray default, colored for values > 0
    for i in range(n_rows):
        for j in range(n_cols):
            value = evidence_matrix[i, j]
            ingredient = ingredients[i]
            col_name = evidence_columns[j]

            # Special case: PQQH2 Experimental_Quintile (value=2) = half diagonal
            if ingredient == "PQQH2" and col_name == "Experimental_Quintile" and value == 2:
                # Create half-diagonal fill (LLM inference + Experimental)
                base_color = EVIDENCE_COLORS['Experimental_Quintile']
                rect = mpatches.Rectangle(
                    (j, n_rows - i - 1), 1, 1,
                    facecolor=base_color,
                    edgecolor=GRID_COLOR,
                    linewidth=2
                )
                ax.add_patch(rect)

                # Add diagonal LLM overlay (triangle)
                llm_color = EVIDENCE_COLORS['LLM_Inference']
                triangle = mpatches.Polygon(
                    [
                        (j, n_rows - i - 1),      # Bottom-left
                        (j + 1, n_rows - i - 1),  # Bottom-right
                        (j + 1, n_rows - i)       # Top-right
                    ],
                    facecolor=llm_color,
                    edgecolor=GRID_COLOR,
                    linewidth=0,
                    zorder=3
                )
                ax.add_patch(triangle)
            else:
                # Default light gray for empty cells
                if value == 0:
                    color = '#E8E8E8'
                else:
                    color = EVIDENCE_COLORS[evidence_columns[j]]

                rect = mpatches.Rectangle(
                    (j, n_rows - i - 1), 1, 1,
                    facecolor=color,
                    edgecolor=GRID_COLOR,
                    linewidth=2
                )
                ax.add_patch(rect)

        # Add count cell with red color scale
        count = counts[i]
        if max_count > 0:
            intensity = count / max_count
            red_value = int(255 * (1 - intensity * 0.7))
            count_color = f'#{red_value:02x}3333'
        else:
            count_color = '#FFFFFF'

        count_rect = mpatches.Rectangle(
            (n_cols, n_rows - i - 1), 1, 1,
            facecolor=count_color,
            edgecolor=GRID_COLOR,
            linewidth=2
        )
        ax.add_patch(count_rect)

        # Add count text
        ax.text(
            n_cols + 0.5, n_rows - i - 0.5,
            str(int(count)),
            ha='center', va='center',
            fontsize=10, fontweight='bold',
            color='white' if count > max_count * 0.5 else TEXT_COLOR
        )

    # Column headers
    for j, col in enumerate(evidence_columns):
        header_rect = mpatches.Rectangle(
            (j, n_rows), 1, 0.8,
            facecolor=HEADER_COLORS[col],
            edgecolor=GRID_COLOR,
            linewidth=2
        )
        ax.add_patch(header_rect)

        # Column header text (rotated)
        col_display = col.replace('_', '\n')
        ax.text(
            j + 0.5, n_rows + 0.4,
            col_display,
            ha='center', va='center',
            fontsize=9, fontweight='bold',
            color='white',
            rotation=0
        )

    # Count column header
    count_header_rect = mpatches.Rectangle(
        (n_cols, n_rows), 1, 0.8,
        facecolor=COUNT_COLOR,
        edgecolor=GRID_COLOR,
        linewidth=2
    )
    ax.add_patch(count_header_rect)

    ax.text(
        n_cols + 0.5, n_rows + 0.4,
        'Count',
        ha='center', va='center',
        fontsize=10, fontweight='bold',
        color='white'
    )

    # Row labels with type-specific formatting
    for i, (ingredient, ingredient_type, original) in enumerate(zip(ingredients, types, originals)):
        y_pos = n_rows - i - 0.5

        if ingredient_type == 'Alternate' and original != '—':
            # Alternates: Show ingredient name + original in gray below
            ax.text(
                -0.1, y_pos + 0.15,
                ingredient,
                ha='right', va='center',
                fontsize=10, fontweight='bold',
                color=TEXT_COLOR
            )
            if ingredient != "Omit PQQ":  # Skip replacement text for "Omit PQQ"
                ax.text(
                    -0.1, y_pos - 0.20,
                    f'(replaces: {original})',
                    ha='right', va='center',
                    fontsize=7,
                    color='#888888'  # Gray
                )
        else:
            # Additional: Show ingredient name only
            ax.text(
                -0.1, y_pos,
                ingredient,
                ha='right', va='center',
                fontsize=10, fontweight='bold',
                color=TEXT_COLOR
            )

    # Set axis limits and remove axes
    ax.set_xlim(-8, n_cols + 1)
    ax.set_ylim(0, n_rows + 0.8)
    ax.axis('off')

    # Save outputs
    output_dir.mkdir(parents=True, exist_ok=True)

    png_path = output_dir / f'{output_prefix}.png'
    pdf_path = output_dir / f'{output_prefix}.pdf'

    plt.tight_layout()
    plt.savefig(png_path, dpi=300, bbox_inches='tight')
    plt.savefig(pdf_path, bbox_inches='tight')
    plt.close()

    return png_path, pdf_path


def main():
    """Main entry point."""
    project_root = Path(__file__).parent.parent
    evidence_tsv = project_root / 'data' / 'designs' / 'MP_plus' / 'MP_plus_v13_agentic' / 'evidence_sources_v13.tsv'
    output_dir = project_root / 'data' / 'designs' / 'MP_plus' / 'MP_plus_v13_agentic'

    print("=" * 80)
    print("GENERATING BASELINE EVIDENCE SOURCES HEATMAP — ALL INGREDIENTS")
    print("=" * 80)
    print(f"\nInput: {evidence_tsv}")
    print(f"Output: {output_dir}")

    png_path, pdf_path = create_evidence_heatmap_baseline(evidence_tsv, output_dir)

    print(f"\n✓ Saved: {png_path}")
    print(f"✓ Saved: {pdf_path}")

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nThis baseline heatmap shows ALL 16 ingredients:")
    print("  • Additional ingredients (9): shown with their names")
    print("  • Alternate ingredients (7): shown with replacement labels")
    print("\nSaved files:")
    print(f"  • {png_path}")
    print(f"  • {pdf_path}")
    print("=" * 80)


if __name__ == '__main__':
    main()
