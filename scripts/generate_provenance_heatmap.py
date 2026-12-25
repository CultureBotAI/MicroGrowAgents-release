#!/usr/bin/env python3
"""
Generate provenance heatmap showing agents/skills → evidence sources → heatmap.

Reuses the existing explanatory heatmap and adds agent network above.
"""

import argparse
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch
import matplotlib.image as mpimg
import pandas as pd
from pathlib import Path

# Configure matplotlib for proper text rendering in vector formats
plt.rcParams['svg.fonttype'] = 'none'  # Keep text as text in SVG (not paths)
plt.rcParams['pdf.fonttype'] = 42       # TrueType fonts in PDF (renders text as strings)

# Agent colors
AGENT_COLORS = {
    'Analogy\nReasoning': '#4472C4',                    # Deep blue
    'Graph Query\nAgent': '#70AD47',                    # Deep green
    'Metabolic Gap\nAnalysis Agent': '#FFC000',         # Deep yellow/gold
    'Literature\nAgent': '#ED7D31',                     # Deep orange
    'LLM\nReasoning': '#C55A11'                         # Deep brown/orange
}

# Database/Tool colors (lighter shades)
DATABASE_COLORS = {
    'KG-Microbe': '#8EAADB',                 # Light blue - embedding/pathways
    'ChEBI': '#A9D08E',                      # Light green - chemical ontology
    'GO': '#B8D4B8',                         # Lighter green - gene ontology
    'EC': '#C8E4C8',                         # Very light green - enzyme classification
    'Bakta': '#D4E4A8',                      # Light olive - bacterial genome annotation
    'GapMind': '#FFE699',                    # Light yellow - LBNL metabolic analysis tool
    'PubMed': '#F4B084',                     # Light orange - literature
    'Claude\nLLM': '#E2A47F'                 # Light brown - AI reasoning
}

# Mapping: agent → evidence column indices (0-indexed, after removing REE Chemistry)
# New order: Emb(0), Gen(1), Met(2), TCA(3), C1(4), Pub(5), ExpQ(6), ExpC(7), Estab(8), LLM(9)
# Shows primary contributions (multiple agents can contribute to same column)
AGENT_TO_COLUMNS = {
    'Analogy\nReasoning': [0],                      # Embedding_Similarity (ChEBI classifications)
    'Graph Query\nAgent': [1, 2, 4, 5, 8],          # Genome_Annotation, Metabolic_Gap, C1_Pathway (GO), Published_Media, Established_Biochem (ChEBI/EC)
    'Metabolic Gap\nAnalysis Agent': [2],           # Metabolic_Gap_Analysis
    'Literature\nAgent': [1, 4, 5, 8],              # Genome_Annotation (PMIDs), C1_Pathway (papers), Published_Media, Established_Biochem (papers)
    'LLM\nReasoning': [4, 8, 9]                     # C1_Pathway (reasoning), Established_Biochem (reasoning), LLM_Inference
}

# Mapping: database/tool → agents that use it
DATABASE_TO_AGENTS = {
    'KG-Microbe': ['Analogy\nReasoning', 'Graph Query\nAgent', 'Metabolic Gap\nAnalysis Agent'],
    'ChEBI': ['Graph Query\nAgent'],                                # Chemical classifications (queried from KG-Microbe)
    'GO': ['Graph Query\nAgent'],                                   # Gene Ontology (queried from KG-Microbe)
    'EC': ['Graph Query\nAgent'],                                   # Enzyme Classification (queried from KG-Microbe)
    'Bakta': ['Graph Query\nAgent', 'Metabolic Gap\nAnalysis Agent'],  # Bacterial genome annotations
    'GapMind': ['Metabolic Gap\nAnalysis Agent'],                   # LBNL metabolic pathway analysis tool
    'PubMed': ['Literature\nAgent'],                                # Published papers
    'Claude\nLLM': ['LLM\nReasoning']                               # AI reasoning/synthesis
}

# Database positions (x-coordinates).
# Agent positions: Analogy(0.0), GraphQuery(1.5), Metabolic Gap Analysis(3.5), Literature(7.5), LLM(9.5).
# Box width is 0.7; minimum 0.85 centre-to-centre spacing avoids overlap.
# Previously 5 boxes were jammed into x=1.5–4.0 (≤0.5 gaps) → boxes occluded
# each other. Redistributed across x=0–5 (1.0 gaps) plus the original PubMed +
# Claude LLM positions. Conceptual proximity to connected agents preserved:
# - ChEBI/GO/EC sit around GraphQuery (1.5)
# - GapMind/Bakta sit around Metabolic Gap Analysis (3.5)
# - Arrows handle any remaining geometric offset via diagonal lines.
DATABASE_LAYOUT = {
    'KG-Microbe': 0.0,           # Above Analogy(0.0)
    'ChEBI':      1.0,
    'GO':         2.0,           # Above Graph Query Agent(1.5)
    'EC':         3.0,
    'GapMind':    4.0,           # Above Metabolic Gap Analysis Agent(3.5)
    'Bakta':      5.0,
    'PubMed':     7.5,           # Above Literature(7.5)
    'Claude\nLLM': 9.5,          # Above LLM(9.5)
}


def create_provenance_heatmap(heatmap_image_path: Path, tsv_path: Path,
                               row_number: int, output_dir: Path,
                               output_prefix: str = None):
    """
    Create provenance heatmap by loading existing heatmap and adding agent network.

    Args:
        heatmap_image_path: Path to existing explanatory heatmap PNG
        tsv_path: Path to evidence sources TSV file
        row_number: Row number (1-indexed)
        output_dir: Directory for output files
        output_prefix: Optional prefix for output filenames
    """
    # Read TSV to get evidence values
    df = pd.read_csv(tsv_path, sep='\t')
    row = df.iloc[row_number - 1]
    ingredient_name = row['Ingredient']
    evidence_values = row.iloc[3:14].values.astype(int).tolist()
    # BUGFIX: the displayed heatmap has REE_Chemistry removed (10 columns:
    # Emb0 Gen1 Met2 TCA3 C1_4 Pub5 ExpQ6 ExpC7 Estab8 LLM9), but iloc[3:14] returns 11
    # values INCLUDING REE at index 5. Without this pop() the gate
    # `evidence_values[col_idx]` reads the wrong column from index 5 onward, which
    # silently suppressed the Published_Media and Established_Biochemistry arrows.
    evidence_values.pop(5)  # drop REE_Chemistry to match AGENT_TO_COLUMNS indexing

    # Auto-generate prefix
    if output_prefix is None:
        output_prefix = f"provenance_heatmap_{ingredient_name.lower().replace(' ', '_')}"

    # Load existing heatmap image
    heatmap_img = mpimg.imread(heatmap_image_path)

    # Create figure with GridSpec for precise control
    fig = plt.figure(figsize=(18, 11), dpi=300, facecolor='white')

    from matplotlib.gridspec import GridSpec
    # Network gets less space, heatmap gets proportional space based on aspect ratio
    gs = GridSpec(2, 1, height_ratios=[0.6, 1.0], hspace=0.005, figure=fig,
                 top=0.95, bottom=0.05, left=0.05, right=0.95)

    ax_network = fig.add_subplot(gs[0])
    ax_heatmap = fig.add_subplot(gs[1])

    # ============================================================
    # BOTTOM: Display heatmap with preserved aspect ratio.
    # Top-anchor (set_anchor('N')) so the image hugs the network axis above
    # instead of being centred — eliminates the within-axis whitespace gap
    # that used to appear between the agent-arrow tails and the heatmap top.
    # ============================================================
    ax_heatmap.imshow(heatmap_img, aspect='equal', interpolation='bilinear')
    ax_heatmap.set_anchor('N')
    ax_heatmap.axis('off')
    ax_heatmap.set_facecolor('white')

    # ============================================================
    # TOP: Network layer (using same x-coordinates as heatmap columns)
    # ============================================================
    ax = ax_network  # Use network axis for drawing
    ax.set_xlim(-0.5, 10.5)  # 10 columns now (removed REE Chemistry)
    ax.set_ylim(-0.2, 1.0)   # Extended below 0 to allow arrows to reach heatmap
    ax.axis('off')
    ax.set_facecolor('white')

    # ============================================================
    # TIER 0: Title
    # ============================================================
    ax.text(5.5, 0.98, 'Workflow Provenance: Databases/Tools → Agents/Skills → Evidence',
           ha='center', va='top', fontsize=14, fontweight='bold',
           color='#222222', zorder=10)

    # ============================================================
    # TIER 1: Databases/Tools
    # ============================================================

    # Agent positions (middle tier) - updated for 10 columns (REE Chemistry removed)
    # Only actual agents (removed Biochemical Knowledge - not a real agent)
    agent_layout = {
        'Analogy\nReasoning': 0.0,
        'Graph Query\nAgent': 1.5,                  # Spaced from Analogy (box_width=1.4, gap=0.1)
        'Metabolic Gap\nAnalysis Agent': 3.5,       # Renamed from GapMind Agent
        'Literature\nAgent': 7.5,
        'LLM\nReasoning': 9.5
    }

    db_y_center = 0.55  # Y position for database boxes (raised higher for clearer arrow visibility)

    for db_name, x_pos in DATABASE_LAYOUT.items():
        color = DATABASE_COLORS[db_name]

        # Database box - narrower to prevent overlap (especially EC and PubMed)
        box_width = 0.7  # Reduced from 0.9 to prevent overlap
        box_height = 0.25  # Compact layout

        box = mpatches.FancyBboxPatch(
            (x_pos - box_width/2, db_y_center - box_height/2),
            box_width, box_height,
            boxstyle="round,pad=0.02",
            facecolor=color,
            edgecolor='#666666',
            linewidth=1.5,
            alpha=0.85,
            zorder=5
        )
        ax.add_patch(box)

        # Database label (smaller font for compact boxes)
        ax.text(x_pos, db_y_center, db_name, ha='center', va='center',
               fontsize=7, fontweight='bold', color='#333333',
               linespacing=0.8, zorder=6)

    # ============================================================
    # TIER 2: Agents/Skills - Below databases
    # ============================================================
    agent_y_center = 0.15  # Moved closer to heatmap

    for agent, x_pos in agent_layout.items():
        color = AGENT_COLORS[agent]

        # Agent box with colored border matching agent color
        box_width = 1.4
        box_height = 0.3  # Slightly smaller for compact layout

        box = mpatches.FancyBboxPatch(
            (x_pos - box_width/2, agent_y_center - box_height/2),
            box_width, box_height,
            boxstyle="round,pad=0.03",
            facecolor=color,
            edgecolor=color,  # Border color matches agent color
            linewidth=3.0,    # Slightly thicker border for visibility
            alpha=0.92,
            zorder=4
        )
        ax.add_patch(box)

        # Agent label
        ax.text(x_pos, agent_y_center, agent, ha='center', va='center',
               fontsize=10, fontweight='bold', color='white',
               linespacing=0.9, zorder=5)

    # ============================================================
    # ARROWS: Connect databases → agents → evidence
    # ============================================================

    # 1. Solid colored lines: Databases → Agents
    for db_name, db_x in DATABASE_LAYOUT.items():
        if db_name in DATABASE_TO_AGENTS:
            for agent in DATABASE_TO_AGENTS[db_name]:
                if agent in agent_layout:
                    agent_x = agent_layout[agent]
                    # Get agent color for the connection line
                    agent_color = AGENT_COLORS[agent]
                    # Solid line from database bottom to agent top, colored by target agent
                    arrow = FancyArrowPatch(
                        (db_x, db_y_center - 0.125),      # From: database bottom (0.25/2)
                        (agent_x, agent_y_center + 0.15), # To: agent top (0.3/2)
                        arrowstyle='-',
                        color=agent_color,                # Use agent color for clarity
                        linewidth=2.5,                    # Thicker for visibility
                        alpha=0.7,                        # Higher alpha for prominence
                        zorder=6,                         # Bring to foreground (above boxes)
                        capstyle='round'
                    )
                    ax.add_patch(arrow)

    # 2. Solid arrows: Agents → Evidence columns
    # These arrows connect to the heatmap in the axis below
    for agent, x_pos in agent_layout.items():
        color = AGENT_COLORS[agent]

        for col_idx in AGENT_TO_COLUMNS[agent]:
            if evidence_values[col_idx] >= 1:
                # Arrow from agent center to column label (may be diagonal if agent not at column position)
                arrow = FancyArrowPatch(
                    (x_pos, agent_y_center - 0.15),     # From: agent bottom center
                    (col_idx, -0.2),                     # To: column x-position, down to heatmap
                    arrowstyle='->,head_width=0.5,head_length=0.3',
                    color=color,
                    linewidth=3.5,
                    alpha=0.9,
                    zorder=3,
                    capstyle='round',                    # Rounded line caps to avoid artifacts
                    joinstyle='round'                    # Rounded joints
                )
                ax.add_patch(arrow)

    # ============================================================
    # Save outputs
    # ============================================================
    saved_files = []
    for ext in ['png', 'pdf']:
        output_path = output_dir / f'{output_prefix}.{ext}'
        plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white',
                   pad_inches=0.2)
        print(f"✓ Saved: {output_path}")
        saved_files.append(output_path)

    plt.close()
    return saved_files


def main():
    """Generate provenance heatmap with command-line options."""
    parser = argparse.ArgumentParser(
        description='Generate provenance heatmap showing agents → evidence → heatmap',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate provenance heatmap for PQQ baseline
  python generate_provenance_heatmap.py \\
    --heatmap-image docs/figures/explanatory_heatmap_pqq_baseline.png \\
    --tsv-path data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/evidence_sources_pqq.tsv \\
    --row 1 \\
    --output-prefix provenance_heatmap_pqq_baseline
        """
    )
    parser.add_argument(
        '--heatmap-image',
        type=Path,
        required=True,
        help='Path to existing explanatory heatmap PNG image'
    )
    parser.add_argument(
        '--tsv-path',
        type=Path,
        required=True,
        help='Path to evidence sources TSV file'
    )
    parser.add_argument(
        '--row',
        type=int,
        required=True,
        help='Row number (1-indexed, excluding header)'
    )
    parser.add_argument(
        '--output-prefix',
        type=str,
        help='Output filename prefix (default: auto-generated)'
    )

    args = parser.parse_args()

    # Setup paths
    base_dir = Path(__file__).parent.parent
    output_dir = base_dir / "docs" / "figures"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Read ingredient name
    df = pd.read_csv(args.tsv_path, sep='\t')
    ingredient_name = df.iloc[args.row - 1]['Ingredient']

    print("=" * 80)
    print("GENERATING PROVENANCE HEATMAP")
    print("=" * 80)
    print(f"\nIngredient: {ingredient_name} (row {args.row})")
    print(f"Heatmap image: {args.heatmap_image}")
    print(f"TSV path: {args.tsv_path}")
    print(f"Output directory: {output_dir}\n")

    saved_files = create_provenance_heatmap(
        args.heatmap_image, args.tsv_path, args.row, output_dir, args.output_prefix
    )

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nProvenance heatmap features:")
    print(f"  • Ingredient: {ingredient_name}")
    print("  • Reuses existing heatmap image (exact dimensions)")
    print("  • Top: Agent/skill network with improved layout")
    print("  • Arrows: Agent → Evidence column connections")
    print("  • Shows complete workflow provenance")
    print("\nSaved files:")
    for f in saved_files:
        print(f"  • {f}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    main()
