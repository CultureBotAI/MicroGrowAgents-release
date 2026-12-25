#!/usr/bin/env python3
"""
Generate simplified architecture diagrams for MicroGrowAgents with accessible language.

Avoids technical jargon and uses general, understandable terms.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, Circle
from pathlib import Path

# Configure matplotlib for better SVG text rendering
plt.rcParams['svg.fonttype'] = 'none'  # Keep text as text in SVG (not paths)


def create_main_architecture_simplified(output_path: Path):
    """Create simplified main architecture diagram."""

    fig, ax = plt.subplots(figsize=(11, 9.0), facecolor='white')
    ax.set_xlim(0, 11)
    # TASKS boxes at the bottom now span y=-0.3 to y=+0.3 (slimmer); pad a bit below.
    ax.set_ylim(-0.5, 8.5)
    ax.axis('off')

    # Color scheme
    data_color = '#64B5F6'  # Blue
    core_color = '#FFB74D'  # Orange
    specialist_color = '#BA68C8'  # Purple
    service_color = '#43A047'  # Vivid green
    output_color = '#E57373'  # Red

    # Title
    ax.text(5.5, 8.3, 'MicroGrowAgents Framework', fontsize=20, fontweight='bold',
           ha='center', va='top')
    ax.text(5.5, 7.9, 'AI System for Designing Microbial Growth Experiments',
           fontsize=12, ha='center', va='top', style='italic', color='#666666')

    # Background boxes (drawn first, behind everything)
    # Very light green background for Data Sources only (more visible)
    data_bg = mpatches.Rectangle((0.3, 6.55), 10.4, 1.0,
                                  facecolor='#E8F5E9', edgecolor='none',
                                  alpha=0.6, zorder=0)
    ax.add_patch(data_bg)

    # Very light gray background for Agent rows (Core + Specialized + Integration) (more visible)
    agents_bg = mpatches.Rectangle((0.3, 2.3), 10.4, 3.9,
                                    facecolor='#F5F5F5', edgecolor='none',
                                    alpha=0.7, zorder=0)
    ax.add_patch(agents_bg)

    # Layer 1: Data Sources (dashed borders)
    y_pos = 7.0
    ax.text(5.5, y_pos + 0.45, 'DATA SOURCES', fontsize=14, fontweight='bold',
           ha='center', color='#1565C0', zorder=100)

    # KG-Microbe grouping label (above boxes)
    ax.text(2, y_pos + 0.55, 'KG-Microbe', fontsize=9, fontweight='bold',
           ha='center', color='#555555', style='italic', zorder=100)

    data_sources = [
        ('Organism\nDatabase', 1.0),
        ('Growth Media\nLibrary', 2.0),
        ('Chemical\nDatabases', 3.0),
        ('Scientific\nLiterature', 5.5),
        ('Genome\nAnalysis Tools', 7.5),
    ]

    for label, x in data_sources:
        # Dashed green border for external sources
        box = FancyBboxPatch((x-0.6, y_pos-0.3), 1.2, 0.6,
                            boxstyle="round,pad=0.05",
                            facecolor=data_color, edgecolor=service_color,
                            linewidth=5, alpha=0.3, linestyle='--')
        ax.add_patch(box)
        ax.text(x, y_pos, label, fontsize=9, ha='center', va='center',
               color='#333333', fontweight='bold')

    # Layer 2: Core Analysis (AGENTS - bold borders)
    y_pos = 5.6
    ax.text(5.5, y_pos + 0.45, 'CORE ANALYSIS AGENTS', fontsize=14, fontweight='bold',
           ha='center', color='#FF8A65', zorder=100)  # Peach color

    core_agents = [
        ('Genome\nAnalysis', 2.5),
        ('Knowledge\nGraph Search', 5.5),
        ('Literature\nRetrieval', 8),
        ('Pattern\nMining', 9.5)
    ]

    for label, x in core_agents:
        # Bold dark gray border for agents
        box = FancyBboxPatch((x-0.6, y_pos-0.3), 1.2, 0.6,
                            boxstyle="round,pad=0.05",
                            facecolor=core_color, edgecolor='#37474f',
                            linewidth=4, alpha=0.3)
        ax.add_patch(box)
        ax.text(x, y_pos, label, fontsize=9, ha='center', va='center',
               color='#333333', fontweight='bold')

    # Layer 3: Specialized Analysis (AGENTS - bold borders)
    y_pos = 4.2
    ax.text(5.5, y_pos + 0.45, 'SPECIALIZED ANALYSIS AGENTS', fontsize=14, fontweight='bold',
           ha='center', color='#6A1B9A', zorder=100)

    specialists = [
        ('Metabolic\nPathways', 1.5),
        ('Growth\nSimulation', 3),
        ('Nutrient\nTracing', 4.5),
        ('Transport\nSystems', 6),
        ('Ingredient\nPatterns', 7.5),
        ('Similarity\nSearch', 9)
    ]

    for label, x in specialists:
        # Bold dark gray border for agents
        box = FancyBboxPatch((x-0.6, y_pos-0.3), 1.2, 0.6,
                            boxstyle="round,pad=0.05",
                            facecolor=specialist_color, edgecolor='#37474f',
                            linewidth=4, alpha=0.3)
        ax.add_patch(box)
        ax.text(x, y_pos, label, fontsize=9, ha='center', va='center',
               color='#333333', fontweight='bold')

    # Layer 4: Integration & Orchestration (AGENTS - bold borders)
    y_pos = 2.8
    ax.text(5.5, y_pos + 0.45, 'INTEGRATION & DECISION MAKING AGENTS', fontsize=14,
           fontweight='bold', ha='center', color='#FF6F00', zorder=100)  # More orange, less red

    orchestration = [
        ('Media\nFormulation', 2.5),
        ('Concentration\nPrediction', 5),
        ('Ingredient\nSubstitution', 7.5)
    ]

    for label, x in orchestration:
        # Bold dark gray border for agents
        box = FancyBboxPatch((x-0.8, y_pos-0.3), 1.6, 0.6,
                            boxstyle="round,pad=0.05",
                            facecolor=core_color, edgecolor='#37474f',
                            linewidth=4, alpha=0.5)
        ax.add_patch(box)
        ax.text(x, y_pos, label, fontsize=10, ha='center', va='center',
               fontweight='bold', color='#333333')

    # Layer 5: Services
    y_pos = 1.4
    ax.text(5.5, y_pos + 0.45, 'SUPPORT SERVICES', fontsize=14, fontweight='bold',
           ha='center', color='#2E7D32', zorder=100)

    services = [
        ('Evidence\nValidation', 1.5),
        ('Quality\nScoring', 4.0),
        ('Fast Data\nRetrieval', 6.5),
        ('Research\nAuditor', 9.0),  # Promoted from rotated bracket label to first-class service box
    ]

    for label, x in services:
        # Research Auditor gets a bold dark-gray border to mark it as the audit agent
        is_auditor = label.startswith('Research')
        box = FancyBboxPatch((x-0.6, y_pos-0.3), 1.2, 0.6,
                            boxstyle="round,pad=0.05",
                            facecolor=service_color,
                            edgecolor='#37474f' if is_auditor else 'white',
                            linewidth=4 if is_auditor else 2,
                            alpha=0.45 if is_auditor else 0.3)
        ax.add_patch(box)
        ax.text(x, y_pos, label, fontsize=9, ha='center', va='center',
               color='#333333', fontweight='bold')

    # Layer 6: Outputs/Tasks
    y_pos = 0.0
    # Move TASKS label above the boxes
    ax.text(5.5, y_pos + 0.75, 'TASKS', fontsize=14, fontweight='bold',
           ha='center', color='#C62828', zorder=100)

    outputs = [
        ('Growth Media\nRecipes', 2),
        ('Ingredient\nConcentrations', 5),
        ('Experiment\nDesigns', 8)
    ]

    for label, x in outputs:
        # Box height 0.6 (down from 1.0) — slimmer while still holding 2 lines @ fontsize 9
        box = FancyBboxPatch((x-1.4, y_pos-0.3), 2.8, 0.6,
                            boxstyle="round,pad=0.05",
                            facecolor=output_color, edgecolor='white',
                            linewidth=2, alpha=0.3)
        ax.add_patch(box)
        # Text positioned inside the colored boxes
        ax.text(x, y_pos, label, fontsize=9, ha='center', va='center',
               color='#333333', fontweight='bold', zorder=50)

    # Add legend aligned with DATA SOURCES title
    legend_x = 9.0
    legend_y = 7.0  # Aligned so "Legend" top matches "DATA SOURCES" (6.8 + 0.45 = 7.25, legend_y + 0.25 = 7.25)

    # Legend title
    ax.text(legend_x, legend_y + 0.25, 'Legend', fontsize=10, fontweight='bold',
           ha='left', color='#333333')

    # External data sources (green dashed)
    box = FancyBboxPatch((legend_x, legend_y - 0.1), 0.3, 0.2,
                        boxstyle="round,pad=0.02",
                        facecolor='none', edgecolor=service_color,
                        linewidth=3, linestyle='--')
    ax.add_patch(box)
    ax.text(legend_x + 0.4, legend_y, 'External Data', fontsize=8,
           ha='left', va='center', color='#333333')

    # AI Agents (light purple with dark gray border)
    box = FancyBboxPatch((legend_x, legend_y - 0.45), 0.3, 0.2,
                        boxstyle="round,pad=0.02",
                        facecolor='none', edgecolor='#37474f',
                        linewidth=4)
    ax.add_patch(box)
    ax.text(legend_x + 0.4, legend_y - 0.35, 'AI Agents', fontsize=8,
           ha='left', va='center', color='#333333')

    # NOTE: previous diagram had a rotated 'audit-agent' label inside a
    # vertical box on the left bracket; in this revision the audit agent
    # has been promoted to a first-class box in the SUPPORT SERVICES row
    # ('Research Auditor' at x=9 above) with its own arrows to the
    # integration layer + a dotted cross-cutting audit arrow drawn below.

    # Add comprehensive connecting arrows to show data flow
    arrow_style = dict(arrowstyle='->', lw=1.5, color='#999999', alpha=0.35)
    arrow_style_thick = dict(arrowstyle='->', lw=2, color='#666666', alpha=0.5)

    # Layer 1 -> Layer 2: Data sources to Core analysis
    # KG-Microbe boxes -> Knowledge Graph Search (x=5.5)
    # Organism DB (x=1.0) -> Knowledge Graph Search
    ax.annotate('', xy=(5.5, 5.9), xytext=(1.0, 6.7), arrowprops=arrow_style)
    # Growth Media Library (x=2.0) -> Knowledge Graph Search
    ax.annotate('', xy=(5.5, 5.9), xytext=(2.0, 6.7), arrowprops=arrow_style)
    # Chemical Databases (x=3.0) -> Knowledge Graph Search
    ax.annotate('', xy=(5.5, 5.9), xytext=(3.0, 6.7), arrowprops=arrow_style)

    # Organism DB -> Genome Analysis
    ax.annotate('', xy=(2.5, 5.9), xytext=(1.0, 6.7), arrowprops=arrow_style)

    # Literature (x=5.5) -> Literature Retrieval
    ax.annotate('', xy=(8, 5.9), xytext=(5.5, 6.7), arrowprops=arrow_style)
    # Literature -> Knowledge Graph Search
    ax.annotate('', xy=(5.5, 5.9), xytext=(5.5, 6.7), arrowprops=arrow_style)

    # Genome Tools (x=7.5) -> Genome Analysis
    ax.annotate('', xy=(2.5, 5.9), xytext=(7.5, 6.7), arrowprops=arrow_style)

    # Chemical Databases -> Pattern Mining
    ax.annotate('', xy=(9.5, 5.9), xytext=(3.0, 6.7), arrowprops=arrow_style)

    # Layer 2 -> Layer 3: Core analysis to Specialists
    # Genome Analysis (x=2.5) -> Metabolic Pathways, Growth Simulation, Transport Systems
    ax.annotate('', xy=(1.5, 4.5), xytext=(2.5, 5.3), arrowprops=arrow_style)  # -> Metabolic Pathways
    ax.annotate('', xy=(3, 4.5), xytext=(2.5, 5.3), arrowprops=arrow_style)    # -> Growth Simulation
    ax.annotate('', xy=(6, 4.5), xytext=(2.5, 5.3), arrowprops=arrow_style)    # -> Transport Systems

    # Knowledge Graph Search (x=5.5) -> Multiple specialists
    ax.annotate('', xy=(1.5, 4.5), xytext=(5.5, 5.3), arrowprops=arrow_style)  # -> Metabolic Pathways
    ax.annotate('', xy=(4.5, 4.5), xytext=(5.5, 5.3), arrowprops=arrow_style)  # -> Nutrient Tracing
    ax.annotate('', xy=(7.5, 4.5), xytext=(5.5, 5.3), arrowprops=arrow_style)  # -> Ingredient Patterns
    ax.annotate('', xy=(9, 4.5), xytext=(5.5, 5.3), arrowprops=arrow_style)    # -> Similarity Search

    # Literature Retrieval (x=8) -> Ingredient Patterns
    ax.annotate('', xy=(7.5, 4.5), xytext=(8, 5.3), arrowprops=arrow_style)

    # Pattern Mining (x=9.5) -> Ingredient Patterns, Similarity Search
    ax.annotate('', xy=(7.5, 4.5), xytext=(9.5, 5.3), arrowprops=arrow_style)  # -> Ingredient Patterns
    ax.annotate('', xy=(9, 4.5), xytext=(9.5, 5.3), arrowprops=arrow_style)    # -> Similarity Search

    # Layer 3 -> Layer 4: Specialists to Orchestration
    # Metabolic Pathways -> Media Formulation
    ax.annotate('', xy=(2.5, 3.1), xytext=(1.5, 3.9), arrowprops=arrow_style_thick)
    # Growth Simulation -> Media Formulation
    ax.annotate('', xy=(2.5, 3.1), xytext=(3, 3.9), arrowprops=arrow_style_thick)

    # Nutrient Tracing -> Media Formulation
    ax.annotate('', xy=(2.5, 3.1), xytext=(4.5, 3.9), arrowprops=arrow_style)
    # Nutrient Tracing -> Concentration Prediction
    ax.annotate('', xy=(5, 3.1), xytext=(4.5, 3.9), arrowprops=arrow_style_thick)

    # Transport Systems -> Media Formulation
    ax.annotate('', xy=(2.5, 3.1), xytext=(6, 3.9), arrowprops=arrow_style)
    # Transport Systems -> Ingredient Substitution
    ax.annotate('', xy=(7.5, 3.1), xytext=(6, 3.9), arrowprops=arrow_style)

    # Ingredient Patterns -> Concentration Prediction
    ax.annotate('', xy=(5, 3.1), xytext=(7.5, 3.9), arrowprops=arrow_style_thick)
    # Ingredient Patterns -> Ingredient Substitution
    ax.annotate('', xy=(7.5, 3.1), xytext=(7.5, 3.9), arrowprops=arrow_style_thick)

    # Similarity Search -> Media Formulation
    ax.annotate('', xy=(2.5, 3.1), xytext=(9, 3.9), arrowprops=arrow_style_thick)
    # Similarity Search -> Ingredient Substitution
    ax.annotate('', xy=(7.5, 3.1), xytext=(9, 3.9), arrowprops=arrow_style_thick)

    # Layer 5 -> Layer 4: Services support ALL Integration agents (green arrows)
    # Service x-positions (Option B layout, 4 boxes): 1.5, 4, 6.5, 9
    # Integration x-positions: 2.5, 5, 7.5
    green_arrow = dict(arrowstyle='->', lw=1.5, color='#81C784', alpha=0.6)
    integration_x = [2.5, 5, 7.5]
    for sx in [1.5, 4.0, 6.5]:
        for ix in integration_x:
            ax.annotate('', xy=(ix, 3.1), xytext=(sx, 1.7), arrowprops=green_arrow)

    # Research Auditor (x=9) — distinct darker-green arrows to mark its
    # cross-cutting audit role across the integration layer + a vertical
    # dotted arrow up the right margin to suggest pipeline-wide audit reach
    auditor_arrow = dict(arrowstyle='->', lw=1.8, color='#2E7D32', alpha=0.75)
    for ix in integration_x:
        ax.annotate('', xy=(ix, 3.1), xytext=(9, 1.7), arrowprops=auditor_arrow)
    # Cross-cutting audit arrow: from Research Auditor up the right side to data/core/specialised layers
    ax.annotate(
        '', xy=(10.45, 7.3), xytext=(10.45, 1.4),
        arrowprops=dict(arrowstyle='->', lw=1.5, color='#2E7D32',
                        alpha=0.55, linestyle=(0, (5, 3)))
    )
    ax.text(10.55, 4.4, 'audits all\nlayers', fontsize=7,
            ha='left', va='center', color='#2E7D32', style='italic')

    # Layer 4 -> Layer 6: Orchestration to Tasks
    # Media Formulation -> Growth Media Recipes
    ax.annotate('', xy=(2, 0.3), xytext=(2.5, 3.1), arrowprops=arrow_style_thick)
    # Media Formulation -> Experiment Designs
    ax.annotate('', xy=(8, 0.3), xytext=(2.5, 3.1), arrowprops=arrow_style_thick)

    # Concentration Prediction -> Ingredient Concentrations
    ax.annotate('', xy=(5, 0.3), xytext=(5, 3.1), arrowprops=arrow_style_thick)
    # Concentration Prediction -> Experiment Designs
    ax.annotate('', xy=(8, 0.3), xytext=(5, 3.1), arrowprops=arrow_style)

    # Ingredient Substitution -> Growth Media Recipes (alternatives)
    ax.annotate('', xy=(2, 0.3), xytext=(7.5, 3.1), arrowprops=arrow_style)
    # Ingredient Substitution -> Experiment Designs
    ax.annotate('', xy=(8, 0.3), xytext=(7.5, 3.1), arrowprops=arrow_style_thick)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ Simplified architecture diagram saved: {output_path.name}")


def create_workflow_examples_simplified(output_path: Path):
    """Create simplified workflow examples diagram with circular nodes."""

    fig, ax = plt.subplots(figsize=(11, 8.5), facecolor='white')
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 8.5)
    ax.axis('off')

    # Title
    ax.text(5.5, 8.2, 'Example Workflows', fontsize=20, fontweight='bold',
           ha='center', va='top')
    ax.text(5.5, 7.8, 'Four Common Use Cases',
           fontsize=12, ha='center', va='top', style='italic', color='#666666')

    # Path colors
    path1_color = '#E57373'  # Red
    path2_color = '#64B5F6'  # Blue
    path3_color = '#81C784'  # Green
    path4_color = '#BA68C8'  # Purple

    def draw_workflow_node(ax, x, y, text, color, is_endpoint=False, size=0.4):
        """Draw a circular workflow node."""
        if is_endpoint:
            # Solid fill for input/output
            circle = Circle((x, y), size, facecolor=color, edgecolor='white',
                          linewidth=3, alpha=0.9, zorder=10)
        else:
            # White fill with colored border for intermediate steps
            circle = Circle((x, y), size, facecolor='white', edgecolor=color,
                          linewidth=2.5, alpha=0.9, zorder=10)
        ax.add_patch(circle)

        # Text with larger font
        ax.text(x, y, text, fontsize=8.5, ha='center', va='center',
               color='white' if is_endpoint else color,
               fontweight='bold' if is_endpoint else 'normal',
               zorder=11)

    def draw_arrow(ax, x1, y1, x2, y2, color):
        """Draw a curved arrow between nodes."""
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                   arrowprops=dict(arrowstyle='->', lw=2.5, color=color,
                                 alpha=0.7, connectionstyle="arc3,rad=0.1",
                                 shrinkA=0, shrinkB=0))

    # Path 1: Design Growth Medium (stretched across canvas)
    x_start = 0.8
    y_start = 6.5

    ax.text(5.5, y_start + 0.7, 'Path 1: Design Growth Medium for an Organism',
           fontsize=13, fontweight='bold', color=path1_color, ha='center')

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
    node_spacing = 1.25  # Increased from 0.6
    for i, (step, is_endpoint) in enumerate(steps1):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path1_color, is_endpoint, size=0.4)

        if i < len(steps1) - 1:
            draw_arrow(ax, x + 0.4, y, x + node_spacing - 0.4, y, path1_color)

    # Path 2: Predict Concentrations (stretched)
    y_start = 4.8

    ax.text(5.5, y_start + 0.7, 'Path 2: Predict Ingredient Concentrations',
           fontsize=13, fontweight='bold', color=path2_color, ha='center')

    steps2 = [
        ('Input:\nIngredients', True),
        ('Find\npairings', False),
        ('Analyze\npatterns', False),
        ('Predict\namounts', False),
        ('Add\nranges', False),
        ('Output:\nValues', True)
    ]

    y = y_start
    node_spacing = 1.65  # Increased from 0.8
    for i, (step, is_endpoint) in enumerate(steps2):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path2_color, is_endpoint, size=0.4)

        if i < len(steps2) - 1:
            draw_arrow(ax, x + 0.4, y, x + node_spacing - 0.4, y, path2_color)

    # Path 3: Find Substitutes (stretched)
    y_start = 3.2

    ax.text(5.5, y_start + 0.7, 'Path 3: Find Ingredient Substitutes',
           fontsize=13, fontweight='bold', color=path3_color, ha='center')

    steps3 = [
        ('Input:\nIngredient', True),
        ('Identify\nrole', False),
        ('Search\nsimilar', False),
        ('Find\nalternatives', False),
        ('Rank by\nevidence', False),
        ('Output:\nOptions', True)
    ]

    y = y_start
    node_spacing = 1.65  # Increased from 0.8
    for i, (step, is_endpoint) in enumerate(steps3):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path3_color, is_endpoint, size=0.4)

        if i < len(steps3) - 1:
            draw_arrow(ax, x + 0.4, y, x + node_spacing - 0.4, y, path3_color)

    # Path 4: Add Missing Nutrients (stretched)
    y_start = 1.6

    ax.text(5.5, y_start + 0.7, 'Path 4: Add Missing Nutrients to Existing Medium',
           fontsize=13, fontweight='bold', color=path4_color, ha='center')

    steps4 = [
        ('Input:\nMedium', True),
        ('Check\ngenome', False),
        ('Identify\nmissing', False),
        ('Add\nnutrients', False),
        ('Output:\nEnhanced', True)
    ]

    y = y_start
    node_spacing = 2.0  # Increased from 1.0
    for i, (step, is_endpoint) in enumerate(steps4):
        x = x_start + i * node_spacing
        draw_workflow_node(ax, x, y, step, path4_color, is_endpoint, size=0.4)

        if i < len(steps4) - 1:
            draw_arrow(ax, x + 0.4, y, x + node_spacing - 0.4, y, path4_color)

    # Add key features box
    y_pos = 0.3
    feature_box = FancyBboxPatch((0.5, y_pos), 10, 1,
                                boxstyle="round,pad=0.1",
                                facecolor='#f5f5f5', edgecolor='#999999',
                                linewidth=2, alpha=0.5)
    ax.add_patch(feature_box)

    ax.text(5.5, y_pos + 0.7, 'Key Features', fontsize=12, fontweight='bold',
           ha='center', color='#333333')

    features = [
        '• Evidence-based recommendations with citations',
        '• Quality scoring (high/medium/low confidence)',
        '• Multi-constraint validation (balance, concentration ranges)',
        '• Experiment designs optimized for information gain',
        '• Automated protocol generation for lab robots'
    ]

    for i, feat in enumerate(features):
        ax.text(1, y_pos + 0.45 - i*0.12, feat, fontsize=8,
               ha='left', color='#333333')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ Simplified workflows diagram saved: {output_path.name}")


def main():
    """Generate simplified architecture diagrams."""
    base_dir = Path(__file__).parent.parent
    output_dir = base_dir / "docs" / "architecture"

    print("=" * 80)
    print("GENERATING SIMPLIFIED ARCHITECTURE DIAGRAMS")
    print("=" * 80)
    print(f"\nOutput directory: {output_dir}\n")

    # Generate diagrams (both SVG and PNG)
    create_main_architecture_simplified(
        output_dir / "microgrow_agents_architecture_simplified.svg"
    )
    create_main_architecture_simplified(
        output_dir / "microgrow_agents_architecture_simplified.png"
    )
    create_workflow_examples_simplified(
        output_dir / "microgrow_agents_workflows_simplified.svg"
    )
    create_workflow_examples_simplified(
        output_dir / "microgrow_agents_workflows_simplified.png"
    )

    print("\n" + "=" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nSimplified diagrams use accessible language:")
    print("  • No technical jargon (TF-IDF, FAISS, FBA, etc.)")
    print("  • Clear, descriptive terms")
    print("  • Focus on what the system does, not how")
    print("\nVisual conventions:")
    print("  • Dashed borders = External data sources")
    print("  • Bold borders = AI Agents")
    print("  • Normal borders = Services and outputs")
    print("=" * 80)


if __name__ == "__main__":
    main()
