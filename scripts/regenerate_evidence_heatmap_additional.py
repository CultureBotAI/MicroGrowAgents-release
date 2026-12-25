#!/usr/bin/env python3
"""
Generate evidence sources heatmap for v13 additional ingredients.

Same style as alternates heatmap but for additional ingredients (no replacement labels).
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


def create_evidence_heatmap_additional(
    evidence_tsv: Path,
    output_dir: Path,
    output_prefix: str = "evidence_sources_heatmap_v13_additional"
):
    """Create evidence sources heatmap for additional ingredients."""
    # Read evidence data
    df = pd.read_csv(evidence_tsv, sep='\t')

    # Filter to additional only
    additional_df = df[df['Type'] == 'Additional'].copy()

    # Evidence columns
    evidence_columns = [
        'Embedding_Similarity', 'Genome_Annotation', 'Metabolic_Gap_Analysis',
        'TCA_Pathway', 'C1_Pathway', 'REE_Chemistry', 'Published_Media',
        'Experimental_Quintile', 'Experimental_Correlation',
        'Established_Biochemistry', 'LLM_Inference'
    ]

    # Extract data
    ingredients = additional_df['Ingredient'].tolist()
    evidence_matrix = additional_df[evidence_columns].values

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
            red_value = int(255 * (1 - intensity * 0.7))  # 255 (white) to ~77 (red)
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

        # Add count text (white for high intensity, dark for low)
        text_color = 'white' if intensity > 0.5 else TEXT_COLOR
        ax.text(
            n_cols + 0.5, n_rows - i - 0.5,
            str(int(count)),
            ha='center', va='center',
            fontsize=12, fontweight='bold', color=text_color
        )

    # Calculate column totals for marginal row
    column_totals = evidence_matrix.sum(axis=0)
    max_total = column_totals.max()

    # Add marginal red-scale row below heatmap
    for j in range(n_cols):
        total = column_totals[j]
        if max_total > 0:
            intensity = total / max_total
            red_value = int(255 * (1 - intensity * 0.7))
            color = f'#{red_value:02x}3333'
        else:
            color = '#FFFFFF'

        marginal_rect = mpatches.Rectangle(
            (j, -1), 1, 1,
            facecolor=color,
            edgecolor=GRID_COLOR,
            linewidth=2
        )
        ax.add_patch(marginal_rect)

        if total > 0:
            ax.text(
                j + 0.5, -0.5,
                str(int(total)),
                ha='center', va='center',
                fontsize=9, fontweight='bold',
                color='white' if intensity > 0.5 else TEXT_COLOR
            )

    # Add marginal cell for count column totals
    total_count = counts.sum()
    marginal_count_rect = mpatches.Rectangle(
        (n_cols, -1), 1, 1,
        facecolor='#CC0000',
        edgecolor=GRID_COLOR,
        linewidth=2
    )
    ax.add_patch(marginal_count_rect)

    ax.text(
        n_cols + 0.5, -0.5,
        str(int(total_count)),
        ha='center', va='center',
        fontsize=10, fontweight='bold', color='white'
    )

    # Set axis limits
    ax.set_xlim(0, n_cols + 1)
    ax.set_ylim(-3.0, n_rows + 3.0)  # Extra space for title above and legend below

    # Column headers (angled)
    ax.set_xticks([])

    column_labels = [
        'Embedding', 'Genome\nAnnot.', 'Metabolic\nGap', 'TCA',
        'C1', 'REE\nChem.', 'Published\nMedia', 'Exp.\nQuint.',
        'Exp.\nCorr.', 'Estab.\nBiochem.', 'LLM'
    ]

    for i, (col_label, col_name) in enumerate(zip(column_labels, evidence_columns)):
        color = HEADER_COLORS[col_name]
        ax.text(
            i + 0.5, n_rows,
            col_label,
            ha='left', va='bottom',
            fontsize=16, fontweight='bold', color=color,
            rotation=45,
            linespacing=0.9
        )

    # Add "#Sources" header (aligned with column)
    ax.text(
        n_cols + 0.5, n_rows,
        '#Sources',
        ha='left', va='bottom',
        fontsize=16, fontweight='bold', color=COUNT_COLOR,
        rotation=45
    )

    # Row labels
    ax.set_yticks([])

    for i, ingredient in enumerate(ingredients):
        y_pos = n_rows - i - 0.5
        ax.text(
            -0.1, y_pos,
            ingredient,
            ha='right', va='center',
            fontsize=12, color=TEXT_COLOR, fontweight='bold'
        )

    # Add "Count" label for marginal row
    ax.text(
        -0.1, -0.5,
        'Count',
        ha='right', va='center',
        fontsize=12, color=TEXT_COLOR, fontweight='bold'
    )

    # Title (positioned at top, well above column headers)
    title_y = n_rows + 2.5  # Higher above the angled column labels
    ax.text(
        (n_cols + 1) / 2, title_y,
        'Evidence Sources — Additional Ingredients',
        ha='center', va='bottom',
        fontsize=16, fontweight='bold', color=TEXT_COLOR
    )

    # Remove spines
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.tick_params(left=False, bottom=False, top=False)

    # Add legend below the heatmap
    legend_y = -2.2
    legend_x_start = 0.5

    LEGEND_CATEGORIES = {
        'Embedding_Similarity': ('Embedding (KG)', '#AEC0DB'),
        'Genome_Annotation': ('Metabolic / Genomic', '#A1CAAF'),
        'Metabolic_Gap_Analysis': ('Metabolic / Genomic', '#A1CAAF'),
        'TCA_Pathway': ('Metabolic / Genomic', '#A1CAAF'),
        'C1_Pathway': ('Metabolic / Genomic', '#A1CAAF'),
        'REE_Chemistry': ('Chemistry', '#C6C0DC'),
        'Published_Media': ('Published Media', '#E4AFB1'),
        'Experimental_Quintile': ('Experimental', '#E8BA8C'),
        'Experimental_Correlation': ('Experimental', '#E8BA8C'),
        'Established_Biochemistry': ('Established Biochemistry', '#D4B1A1'),
        'LLM_Inference': ('LLM Inference', '#DFA0A2')
    }

    unique_categories = {}
    for col_name in evidence_columns:
        if col_name in LEGEND_CATEGORIES:
            cat_name, cat_color = LEGEND_CATEGORIES[col_name]
            unique_categories[cat_name] = cat_color

    legend_items = list(unique_categories.items())

    items_per_row = 4
    item_width = 2.5
    item_height = 0.4

    for idx, (label, color) in enumerate(legend_items):
        row = idx // items_per_row
        col = idx % items_per_row

        x = legend_x_start + col * item_width
        y = legend_y - row * item_height

        # Regular colored box
        box_size = 0.25
        box = mpatches.Rectangle(
            (x, y - box_size/2), box_size, box_size,
            facecolor=color,
            edgecolor=TEXT_COLOR,
            linewidth=1
        )
        ax.add_patch(box)

        # Add label text
        ax.text(
            x + 0.35, y,
            label,
            ha='left', va='center',
            fontsize=8, color=TEXT_COLOR
        )

    plt.tight_layout()

    # Save outputs
    saved_files = []
    for ext in ['png', 'pdf']:
        output_path = output_dir / f'{output_prefix}.{ext}'
        plt.savefig(
            output_path,
            dpi=300,
            bbox_inches='tight',
            facecolor='white',
            pad_inches=0.2
        )
        print(f"✓ Saved: {output_path}")
        saved_files.append(output_path)

    plt.close()
    return saved_files


def main():
    """Generate evidence sources heatmap for additional ingredients."""
    base_dir = Path(__file__).parent.parent

    evidence_tsv = base_dir / "data" / "designs" / "MP_plus" / "MP_plus_v13_agentic" / "evidence_sources_v13.tsv"
    output_dir = base_dir / "data" / "designs" / "MP_plus" / "MP_plus_v13_agentic"

    print("=" * 80)
    print("GENERATING EVIDENCE SOURCES HEATMAP — ADDITIONAL INGREDIENTS")
    print("=" * 80)
    print(f"\nInput: {evidence_tsv}")
    print(f"Output: {output_dir}\n")

    saved_files = create_evidence_heatmap_additional(evidence_tsv, output_dir)

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nSaved files:")
    for f in saved_files:
        print(f"  • {f}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    main()
