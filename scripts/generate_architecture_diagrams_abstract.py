#!/usr/bin/env python3
"""
Generate highly abstract architecture diagram for MicroGrowAgents.

Focus on:
- Large text labels (18-24pt for categories, 14-16pt for details)
- Minimal boxes (5-8 major components)
- Category-level grouping
- Clear visual hierarchy
"""

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

# Configure matplotlib for better SVG text rendering
plt.rcParams['svg.fonttype'] = 'none'  # Keep text as text in SVG (not paths)


def create_abstract_architecture(output_path: Path):
    """Create highly abstract architecture diagram with large fonts."""

    fig, ax = plt.subplots(figsize=(14, 10), facecolor='white')
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis('off')

    # Color scheme - simplified
    input_color = '#64B5F6'      # Blue
    ai_color = '#BA68C8'         # Purple
    analysis_color = '#81C784'   # Green
    optimize_color = '#FFB74D'   # Orange
    output_color = '#E57373'     # Red

    # Title
    ax.text(7, 9.4, 'MicroGrowAgents System', fontsize=28, fontweight='bold',
           ha='center', va='top')
    ax.text(7, 9, 'AI-Driven Microbial Growth Medium Design',
           fontsize=16, ha='center', va='top', style='italic', color='#666666')

    # Main component boxes with LARGE text

    # 1. DATA SOURCES (top)
    y_pos = 7.8
    box = FancyBboxPatch((0.5, y_pos), 13, 1.2,
                        boxstyle="round,pad=0.1",
                        facecolor=input_color, edgecolor='white',
                        linewidth=3, alpha=0.4)
    ax.add_patch(box)
    ax.text(7, y_pos + 0.85, 'DATA SOURCES', fontsize=22, ha='center', va='center',
           fontweight='bold', color='#1565C0')
    ax.text(7, y_pos + 0.4, 'Knowledge Graphs • Literature • Genomes • Experimental Data',
           fontsize=14, ha='center', va='center', color='#333333')

    # 2. AI AGENTS (middle-top)
    y_pos = 6.1
    box = FancyBboxPatch((0.5, y_pos), 13, 1.4,
                        boxstyle="round,pad=0.1",
                        facecolor=ai_color, edgecolor='white',
                        linewidth=3, alpha=0.4)
    ax.add_patch(box)
    ax.text(7, y_pos + 1.0, 'AI AGENTS', fontsize=22, ha='center', va='center',
           fontweight='bold', color='#6A1B9A')
    ax.text(7, y_pos + 0.6, '29 Specialized Agents • 70+ Skills',
           fontsize=14, ha='center', va='center', color='#333333', fontweight='bold')
    ax.text(7, y_pos + 0.25, 'Knowledge Reasoning • Genome Analysis • Chemistry • Media Design',
           fontsize=13, ha='center', va='center', color='#333333')

    # 3. DESIGN (middle-left)
    y_pos = 4.0
    box = FancyBboxPatch((0.5, y_pos), 6.2, 1.6,
                        boxstyle="round,pad=0.1",
                        facecolor='#F3E5F5', edgecolor='white',
                        linewidth=3, alpha=0.7)
    ax.add_patch(box)
    ax.text(3.6, y_pos + 1.15, 'DESIGN', fontsize=20, ha='center', va='center',
           fontweight='bold', color='#6A1B9A')
    ax.text(3.6, y_pos + 0.7, 'Media Formulation', fontsize=14, ha='center', va='center',
           color='#333333', fontweight='bold')
    ax.text(3.6, y_pos + 0.35, 'Ingredient Selection',
           fontsize=13, ha='center', va='center', color='#555555')
    ax.text(3.6, y_pos + 0.05, 'Experimental Design (DoE)',
           fontsize=13, ha='center', va='center', color='#555555')

    # 4. TEST (middle-right)
    y_pos = 4.0
    box = FancyBboxPatch((7.3, y_pos), 6.2, 1.6,
                        boxstyle="round,pad=0.1",
                        facecolor=analysis_color, edgecolor='white',
                        linewidth=3, alpha=0.4)
    ax.add_patch(box)
    ax.text(10.4, y_pos + 1.15, 'TEST', fontsize=20, ha='center', va='center',
           fontweight='bold', color='#2E7D32')
    ax.text(10.4, y_pos + 0.7, 'Experimental Analysis', fontsize=14, ha='center', va='center',
           color='#333333', fontweight='bold')
    ax.text(10.4, y_pos + 0.35, 'Statistical Analysis',
           fontsize=13, ha='center', va='center', color='#555555')
    ax.text(10.4, y_pos + 0.05, 'Visualization & Clustering',
           fontsize=13, ha='center', va='center', color='#555555')

    # 5. LEARN (bottom-middle)
    y_pos = 2.0
    box = FancyBboxPatch((0.5, y_pos), 13, 1.6,
                        boxstyle="round,pad=0.1",
                        facecolor=optimize_color, edgecolor='white',
                        linewidth=3, alpha=0.4)
    ax.add_patch(box)
    ax.text(7, y_pos + 1.15, 'LEARN', fontsize=20, ha='center', va='center',
           fontweight='bold', color='#E65100')
    ax.text(7, y_pos + 0.7, 'Optimization & Recommendations', fontsize=14, ha='center', va='center',
           color='#333333', fontweight='bold')
    ax.text(7, y_pos + 0.35, 'Bayesian Optimization • Sensitivity Analysis • Response Surfaces',
           fontsize=13, ha='center', va='center', color='#555555')
    ax.text(7, y_pos + 0.05, 'Next Design Generation',
           fontsize=13, ha='center', va='center', color='#555555')

    # 6. OUTPUTS (bottom)
    y_pos = 0.5
    box = FancyBboxPatch((0.5, y_pos), 13, 1.2,
                        boxstyle="round,pad=0.1",
                        facecolor=output_color, edgecolor='white',
                        linewidth=3, alpha=0.4)
    ax.add_patch(box)
    ax.text(7, y_pos + 0.85, 'OUTPUTS', fontsize=22, ha='center', va='center',
           fontweight='bold', color='#C62828')
    ax.text(7, y_pos + 0.4, 'Media Recipes • Plate Designs • Analysis Reports • Recommendations',
           fontsize=14, ha='center', va='center', color='#333333')

    # Arrows showing flow
    arrow_style = dict(arrowstyle='->', lw=4, color='#666666', alpha=0.6,
                      connectionstyle="arc3,rad=0")

    # Data -> AI Agents
    ax.annotate('', xy=(7, 7.5), xytext=(7, 7.8),
               arrowprops=arrow_style)

    # AI Agents -> DESIGN
    ax.annotate('', xy=(3.6, 5.6), xytext=(5, 6.1),
               arrowprops=arrow_style)

    # AI Agents -> TEST
    ax.annotate('', xy=(10.4, 5.6), xytext=(9, 6.1),
               arrowprops=arrow_style)

    # DESIGN -> TEST (via BUILD)
    ax.annotate('', xy=(7.3, 4.8), xytext=(6.7, 4.8),
               arrowprops=dict(arrowstyle='->', lw=4, color='#666666',
                             alpha=0.6, linestyle='dashed'))
    ax.text(7, 5.0, 'BUILD\n(Wet Lab)', fontsize=11, ha='center', va='bottom',
           color='#666666', fontweight='bold',
           bbox=dict(boxstyle='round,pad=0.3', facecolor='#F5F5F5', alpha=0.8))

    # TEST -> LEARN
    ax.annotate('', xy=(7, 3.6), xytext=(10.4, 4.0),
               arrowprops=arrow_style)

    # DESIGN -> LEARN
    ax.annotate('', xy=(7, 3.6), xytext=(3.6, 4.0),
               arrowprops=arrow_style)

    # LEARN -> OUTPUTS
    ax.annotate('', xy=(7, 1.7), xytext=(7, 2.0),
               arrowprops=arrow_style)

    # LEARN -> DESIGN (feedback loop)
    feedback_arrow = dict(arrowstyle='->', lw=4, color='#9C27B0',
                         alpha=0.7, linestyle='dashed',
                         connectionstyle="arc3,rad=0.5")
    ax.annotate('', xy=(0.5, 5.0), xytext=(0.5, 2.5),
               arrowprops=feedback_arrow)
    ax.text(-0.2, 3.7, 'ITERATE', fontsize=13, ha='center', va='center',
           color='#9C27B0', fontweight='bold', rotation=90)

    # Add DBTL cycle indicator
    ax.text(7, 0.15, 'Design → Build → Test → Learn Cycle',
           fontsize=12, ha='center', va='top', style='italic',
           color='#999999', fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ Abstract architecture diagram saved: {output_path.name}")


def create_abstract_workflow(output_path: Path):
    """Create abstract workflow diagram showing major steps."""

    fig, ax = plt.subplots(figsize=(14, 8), facecolor='white')
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis('off')

    # Title
    ax.text(7, 7.5, 'MicroGrowAgents Workflow', fontsize=26, fontweight='bold',
           ha='center', va='top')
    ax.text(7, 7.1, 'From Organism to Optimized Growth Medium',
           fontsize=15, ha='center', va='top', style='italic', color='#666666')

    # Define workflow steps
    steps = [
        ('INPUT', '#64B5F6', 'Organism\nName', 1.5, 5.5),
        ('DESIGN', '#BA68C8', 'AI-Generated\nMedia Recipe', 4.5, 5.5),
        ('BUILD', '#90A4AE', 'Laboratory\nExperiment', 7.5, 5.5),
        ('TEST', '#81C784', 'Growth\nAnalysis', 10.5, 5.5),
        ('LEARN', '#FFB74D', 'Optimization\nRecommendations', 7, 2.5),
        ('OUTPUT', '#E57373', 'Next Design\nVersion', 1.5, 2.5),
    ]

    # Draw workflow boxes
    for label, color, text, x, y in steps:
        # Box
        width = 2.5
        height = 1.6
        box = FancyBboxPatch((x - width/2, y - height/2), width, height,
                            boxstyle="round,pad=0.15",
                            facecolor=color, edgecolor='white',
                            linewidth=4, alpha=0.5)
        ax.add_patch(box)

        # Label
        ax.text(x, y + 0.5, label, fontsize=18, ha='center', va='center',
               fontweight='bold', color='#1A1A1A')

        # Description
        for i, line in enumerate(text.split('\n')):
            ax.text(x, y - 0.1 - i*0.3, line, fontsize=14, ha='center', va='center',
                   color='#333333')

    # Arrows
    arrow_style = dict(arrowstyle='->', lw=5, color='#666666', alpha=0.7,
                      shrinkA=10, shrinkB=10)

    # INPUT -> DESIGN
    ax.annotate('', xy=(3.25, 5.5), xytext=(2.75, 5.5),
               arrowprops=arrow_style)

    # DESIGN -> BUILD
    ax.annotate('', xy=(6.25, 5.5), xytext=(5.75, 5.5),
               arrowprops=arrow_style)

    # BUILD -> TEST
    ax.annotate('', xy=(9.25, 5.5), xytext=(8.75, 5.5),
               arrowprops=arrow_style)

    # TEST -> LEARN
    ax.annotate('', xy=(8.5, 3.8), xytext=(9.7, 4.7),
               arrowprops=arrow_style)

    # DESIGN -> LEARN
    ax.annotate('', xy=(6.5, 3.8), xytext=(5.3, 4.7),
               arrowprops=arrow_style)

    # LEARN -> OUTPUT
    ax.annotate('', xy=(4.5, 2.5), xytext=(5.75, 2.5),
               arrowprops=arrow_style)

    # OUTPUT -> DESIGN (feedback)
    feedback_arrow = dict(arrowstyle='->', lw=5, color='#9C27B0',
                         alpha=0.7, linestyle='dashed',
                         connectionstyle="arc3,rad=0.8",
                         shrinkA=10, shrinkB=10)
    ax.annotate('', xy=(3.25, 6.3), xytext=(2.75, 3.3),
               arrowprops=feedback_arrow)
    ax.text(1.0, 4.8, 'ITERATE', fontsize=14, ha='center', va='center',
           color='#9C27B0', fontweight='bold', rotation=60)

    # Add details boxes below
    details_y = 0.8
    details = [
        ('70+ Skills', 2),
        ('29 AI Agents', 5),
        ('6-Step Pipeline', 8),
        ('Evidence-Based', 11),
    ]

    for text, x in details:
        box = FancyBboxPatch((x - 0.9, details_y - 0.25), 1.8, 0.5,
                            boxstyle="round,pad=0.05",
                            facecolor='#F5F5F5', edgecolor='#999999',
                            linewidth=2)
        ax.add_patch(box)
        ax.text(x, details_y, text, fontsize=13, ha='center', va='center',
               fontweight='bold', color='#333333')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ Abstract workflow diagram saved: {output_path.name}")


def main():
    """Generate abstract architecture diagrams."""
    base_dir = Path(__file__).parent.parent
    output_dir = base_dir / "docs" / "architecture"

    print("=" * 80)
    print("GENERATING ABSTRACT ARCHITECTURE DIAGRAMS")
    print("=" * 80)
    print(f"\nOutput directory: {output_dir}\n")

    # Generate diagrams
    create_abstract_architecture(
        output_dir / "microgrow_agents_architecture_abstract.svg"
    )
    create_abstract_architecture(
        output_dir / "microgrow_agents_architecture_abstract.png"
    )

    create_abstract_workflow(
        output_dir / "microgrow_agents_workflow_abstract.svg"
    )
    create_abstract_workflow(
        output_dir / "microgrow_agents_workflow_abstract.png"
    )

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nAbstract diagrams use:")
    print("  • Large font sizes (18-28pt for categories)")
    print("  • Minimal boxes (5-6 major components)")
    print("  • Category-level grouping")
    print("  • Clear visual hierarchy")
    print("=" * 80)


if __name__ == "__main__":
    main()
