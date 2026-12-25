#!/usr/bin/env python3
"""
Generate vivid workflow diagram with large circles, bold text, and vibrant colors.

Removes key features box, uses larger fonts, more vivid colors, larger circles, and short arrows.
"""

import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from pathlib import Path

# Configure matplotlib for better SVG text rendering
plt.rcParams['svg.fonttype'] = 'none'  # Keep text as text in SVG (not paths)


def create_workflow_examples_vivid(output_path: Path):
    """Create vivid workflow examples diagram with larger circles and bold text."""

    fig, ax = plt.subplots(figsize=(11, 8.5), facecolor='white')
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 8.5)
    ax.axis('off')

    # Title with larger, bolder text
    ax.text(5.5, 8.2, 'Example Workflows', fontsize=24, fontweight='bold',
           ha='center', va='top')
    ax.text(5.5, 7.8, 'Four Common Use Cases',
           fontsize=14, ha='center', va='top', style='italic', color='#666666',
           fontweight='bold')

    # More vivid path colors (brighter, more saturated)
    path1_color = '#E53935'  # Bright red
    path2_color = '#1E88E5'  # Vivid blue
    path3_color = '#43A047'  # Vivid green
    path4_color = '#8E24AA'  # Vivid purple

    def draw_workflow_node(ax, x, y, text, color, is_endpoint=False, size=0.55):
        """Draw a larger circular workflow node with bold text."""
        if is_endpoint:
            # Solid fill for input/output
            circle = Circle((x, y), size, facecolor=color, edgecolor='white',
                          linewidth=4, alpha=1.0, zorder=10)
        else:
            # White fill with colored border for intermediate steps
            circle = Circle((x, y), size, facecolor='white', edgecolor=color,
                          linewidth=4, alpha=1.0, zorder=10)
        ax.add_patch(circle)

        # Text with larger, bold font
        ax.text(x, y, text, fontsize=11, ha='center', va='center',
               color='white' if is_endpoint else color,
               fontweight='bold',
               zorder=11)

    def draw_arrow(ax, x1, y1, x2, y2, color):
        """Draw a short arrow between nodes."""
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                   arrowprops=dict(arrowstyle='->', lw=3.5, color=color,
                                 alpha=0.8, connectionstyle="arc3,rad=0.0",
                                 shrinkA=0, shrinkB=0))

    # Path 1: Design Growth Medium (stretched across canvas)
    x_start = 0.7
    y_start = 6.5

    ax.text(5.5, y_start + 0.7, 'Path 1: Design Growth Medium for an Organism',
           fontsize=15, fontweight='bold', color=path1_color, ha='center')

    steps1 = [
        ('Input:\nOrganism', True),
        ('Query\ndata', False),
        ('Analyze\ngenome', False),
        ('Identify\ngaps', False),
        ('Find\nsimilar', False),
        ('Combine\nevidence', False),
        ('Predict\namounts', False),
        ('Output:\nRecipe', True)
    ]

    y = y_start
    node_spacing = 1.25
    for i, (step, is_endpoint) in enumerate(steps1):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path1_color, is_endpoint, size=0.55)

        if i < len(steps1) - 1:
            draw_arrow(ax, x + 0.55, y, x + node_spacing - 0.55, y, path1_color)

    # Path 2: Predict Concentrations (stretched)
    y_start = 4.8

    ax.text(5.5, y_start + 0.7, 'Path 2: Predict Ingredient Concentrations',
           fontsize=15, fontweight='bold', color=path2_color, ha='center')

    steps2 = [
        ('Input:\nIngredients', True),
        ('Find\npairings', False),
        ('Analyze\npatterns', False),
        ('Predict\namounts', False),
        ('Add\nranges', False),
        ('Output:\nValues', True)
    ]

    y = y_start
    node_spacing = 1.65
    for i, (step, is_endpoint) in enumerate(steps2):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path2_color, is_endpoint, size=0.55)

        if i < len(steps2) - 1:
            draw_arrow(ax, x + 0.55, y, x + node_spacing - 0.55, y, path2_color)

    # Path 3: Find Substitutes (stretched)
    y_start = 3.2

    ax.text(5.5, y_start + 0.7, 'Path 3: Find Ingredient Substitutes',
           fontsize=15, fontweight='bold', color=path3_color, ha='center')

    steps3 = [
        ('Input:\nIngredient', True),
        ('Identify\nrole', False),
        ('Search\nsimilar', False),
        ('Find\nalternatives', False),
        ('Rank by\nevidence', False),
        ('Output:\nOptions', True)
    ]

    y = y_start
    node_spacing = 1.65
    for i, (step, is_endpoint) in enumerate(steps3):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path3_color, is_endpoint, size=0.55)

        if i < len(steps3) - 1:
            draw_arrow(ax, x + 0.55, y, x + node_spacing - 0.55, y, path3_color)

    # Path 4: Add Missing Nutrients (stretched)
    y_start = 1.6

    ax.text(5.5, y_start + 0.7, 'Path 4: Add Missing Nutrients to Existing Medium',
           fontsize=15, fontweight='bold', color=path4_color, ha='center')

    steps4 = [
        ('Input:\nMedium', True),
        ('Check\ngenome', False),
        ('Identify\nmissing', False),
        ('Add\nnutrients', False),
        ('Output:\nEnhanced', True)
    ]

    y = y_start
    node_spacing = 2.0
    for i, (step, is_endpoint) in enumerate(steps4):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path4_color, is_endpoint, size=0.55)

        if i < len(steps4) - 1:
            draw_arrow(ax, x + 0.55, y, x + node_spacing - 0.55, y, path4_color)

    # NO KEY FEATURES BOX - removed as requested

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ Vivid workflows diagram saved: {output_path.name}")


def main():
    """Generate vivid workflow diagrams."""
    base_dir = Path(__file__).parent.parent
    output_dir = base_dir / "docs" / "architecture"

    print("=" * 80)
    print("GENERATING VIVID WORKFLOW DIAGRAMS")
    print("=" * 80)
    print(f"\nOutput directory: {output_dir}\n")

    # Generate diagrams (both SVG and PNG)
    create_workflow_examples_vivid(
        output_dir / "microgrow_agents_workflows_vivid.svg"
    )
    create_workflow_examples_vivid(
        output_dir / "microgrow_agents_workflows_vivid.png"
    )

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nVivid diagram features:")
    print("  • Larger circles (0.55 radius, up from 0.4)")
    print("  • Bolder text (all text is bold, fontsize 11-15)")
    print("  • More vivid colors (brighter, more saturated)")
    print("  • Shorter arrows (minimal spacing)")
    print("  • No key features box")
    print("=" * 80)


if __name__ == "__main__":
    main()
