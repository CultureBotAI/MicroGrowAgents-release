#!/usr/bin/env python3
"""
Generate the v3 "detailed view" architecture diagram — MANUSCRIPT-RELEASE figure.

Same visual language and layout as the earlier
``scripts/generate_architecture_diagrams_v2_simplified.py`` (matplotlib
FancyBboxPatch, pastel colors @ alpha=0.3, bold-dark-grey agent borders,
dashed-green external borders, six stacked layers, Research Auditor cross-cutting
reach, compact 3-item legend), but drawn over the **manuscript-release capability
set only** (25 agents / 44 skills — see
``docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`` §8).

Difference vs the original v2_simplified figure: the three held-back (experimental)
agents that the original named as boxes are removed, and their slots re-laid with
validated / kept agents so the layers stay balanced and every arrow terminates on a
real box:

  - Layer 2 (Core): ``KGReasoning Agent`` (held back) → ``Knowledge Graph
    (SQL Agent)`` — the validated DuckDB query engine now anchors the
    data → agent knowledge hub, inheriting KGReasoning's arrow topology.
  - Layer 3 (Specialized): ``Pathway Analysis (GapMind)`` and ``GrowthCodon
    Agent`` (both held back) removed; the row is redistributed to five kept
    specialists and backfilled with the validated ``Chemistry Agent``. No
    validated stand-in exists for GapMind pathway analysis or CUB growth
    prediction, so those capabilities are intentionally not depicted.

Output:
    docs/architecture/microgrow_agents_architecture_v3.png
    docs/architecture/microgrow_agents_architecture_v3.svg
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

plt.rcParams['svg.fonttype'] = 'none'

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "architecture"


def create_v3_architecture(out_png: Path, out_svg: Path) -> None:
    fig, ax = plt.subplots(figsize=(14, 11), facecolor='white')
    ax.set_xlim(0, 14)
    ax.set_ylim(-0.5, 11.0)
    ax.axis('off')

    # Colour palette (matches simplified.png)
    data_color       = '#64B5F6'  # Blue
    core_color       = '#FFB74D'  # Orange
    specialist_color = '#BA68C8'  # Purple
    decision_color   = '#FFB74D'  # Orange (same family as core)
    service_color    = '#43A047'  # Vivid green
    output_color     = '#E57373'  # Red

    agent_border    = '#37474f'         # Dark grey for AI Agent boxes
    external_border = service_color     # Green dashed for external

    # Box sizing (slightly larger than the earlier draft to support 11pt labels)
    BOX_W, BOX_H = 1.85, 0.85

    # ----- helpers -----
    def agent_box(label, x, y, fc, w=BOX_W, h=BOX_H, is_external=False,
                  is_auditor=False, fontsize=11):
        if is_external:
            box = FancyBboxPatch(
                (x - w / 2, y - h / 2), w, h,
                boxstyle="round,pad=0.05",
                facecolor=fc, edgecolor=external_border,
                linewidth=4, alpha=0.3, linestyle='--',
            )
        else:
            lw = 4
            alpha = 0.3
            if is_auditor:
                lw = 5
                alpha = 0.45
            box = FancyBboxPatch(
                (x - w / 2, y - h / 2), w, h,
                boxstyle="round,pad=0.05",
                facecolor=fc, edgecolor=agent_border,
                linewidth=lw, alpha=alpha,
            )
        ax.add_patch(box)
        ax.text(x, y, label, fontsize=fontsize, ha='center', va='center',
                color='#333333', fontweight='bold')

    def section_header(y, text, color):
        ax.text(7.0, y, text, fontsize=14, fontweight='bold',
                ha='center', color=color, zorder=100)

    # ----- title -----
    ax.text(7.0, 10.55,
            'MicroGrowAgents Framework — Detailed View',
            fontsize=20, fontweight='bold', ha='center', va='top')

    # ----- layer-band backgrounds -----
    ax.add_patch(mpatches.Rectangle((0.3, 9.05), 13.4, 1.05,
                                     facecolor='#E8F5E9', edgecolor='none',
                                     alpha=0.6, zorder=0))
    ax.add_patch(mpatches.Rectangle((0.3, 1.85), 13.4, 6.5,
                                     facecolor='#F5F5F5', edgecolor='none',
                                     alpha=0.7, zorder=0))

    # =====================================================================
    # Layer 1: DATA SOURCES (unchanged)
    # =====================================================================
    y = 9.55
    section_header(y + 0.65, 'DATA SOURCES', '#1565C0')
    data_sources = [
        ('Organism\nDatabase',      1.5),
        ('Media\nDatabase',         3.5),
        ('Chemical\nDatabases',     5.5),
        ('Scientific\nLiterature',  7.5),
        ('Genome\nAnnotation',      9.5),
        ('Experimental\nPlate Data', 11.5),
    ]
    for label, x in data_sources:
        agent_box(label, x, y, data_color, is_external=True)

    # =====================================================================
    # Layer 2: CORE ANALYSIS AGENTS
    # KGReasoning Agent (held back) replaced by the validated SQL Agent as the
    # knowledge/DB hub; it keeps the same x-slot and arrow topology.
    # =====================================================================
    y = 7.65
    CORE_Y = y
    section_header(y + 0.65, 'CORE ANALYSIS AGENTS', '#FF8A65')
    # x-slots preserved from the original so Layer 1 → Layer 2 arrows are unchanged.
    KNOWLEDGE_X = 2.2
    # LiteratureAgent (held back — API-only, failed at runtime) replaced by the
    # validated PDFEvidenceExtractor, which turned the curated data/pdfs/ corpus
    # into manuscript evidence (the real "literature" contribution).
    core_agents = [
        ('Knowledge Graph\n(SQL Agent)',      KNOWLEDGE_X, core_color),
        ('PDF Evidence\nExtractor',           4.4,  core_color),
        ('GenomeFunction\nAgent',             6.7,  core_color),
        ('Evidence Extraction\nOrchestrator', 9.2,  core_color),
        ('Pattern\nMining',                   11.5, core_color),
    ]
    for label, x, fc in core_agents:
        agent_box(label, x, y, fc)

    # =====================================================================
    # Layer 3: SPECIALIZED ANALYSIS AGENTS
    # GapMind ("Pathway Analysis") and GrowthCodon (held back) removed; the row
    # is redistributed to five kept specialists, backfilled with Chemistry Agent.
    # =====================================================================
    y = 5.85
    SPEC_Y = y
    section_header(y + 0.65, 'SPECIALIZED ANALYSIS AGENTS', '#6A1B9A')
    # Evenly spaced across the usable width (spacing ~2.4).
    SPEC_X = {
        'chemistry':  1.9,
        'modeling':   4.3,
        'transport':  6.7,
        'lanthanide': 9.1,
        'analogy':    11.5,
    }
    specialist_agents = [
        ('Chemistry\nAgent',                 SPEC_X['chemistry'],  specialist_color),
        ('Metabolic Modeling\n(GEMsembler)', SPEC_X['modeling'],   specialist_color),
        ('Transporter\nAgent',               SPEC_X['transport'],  specialist_color),
        ('Lanthanide\nGenes Agent',          SPEC_X['lanthanide'], specialist_color),
        ('Analogy\nReasoning Agent',         SPEC_X['analogy'],    specialist_color),
    ]
    for label, x, fc in specialist_agents:
        agent_box(label, x, y, fc)

    # =====================================================================
    # Layer 4: INTEGRATION & DECISION AGENTS (unchanged)
    # =====================================================================
    y = 4.05
    DEC_Y = y
    section_header(y + 0.65, 'INTEGRATION & DECISION AGENTS', '#FF6F00')
    decision_agents = [
        ('MediaFormulation\nAgent',                 1.7,  decision_color, 2.0),
        ('GenMediaConc\nAgent',                     4.1,  decision_color, 2.0),
        ('AlternateIngredient\nAgent',              6.6,  decision_color, 2.1),
        ('Design Recommendation\nAgent',            9.3,  decision_color, 2.25),
        ('Experimental Interpretation\nAgent',      12.1, decision_color, 2.45),
    ]
    for entry in decision_agents:
        label, x, fc = entry[0], entry[1], entry[2]
        w = entry[3] if len(entry) > 3 else BOX_W
        agent_box(label, x, y, fc, w=w)

    # =====================================================================
    # Layer 5: SUPPORT SERVICES (unchanged)
    # =====================================================================
    y = 2.30
    SVC_Y = y
    section_header(y + 0.65, 'SUPPORT SERVICES', '#2E7D32')
    services = [
        ('Evidence\nValidation',  2.0,  service_color),
        ('Quality\nScoring',      5.0,  service_color),
        ('Fast Data\nRetrieval',  8.0,  service_color),
        ('Research\nAuditor',     11.5, service_color),
    ]
    for label, x, fc in services:
        is_auditor = label.startswith('Research')
        agent_box(label, x, y, fc, h=0.65, is_auditor=is_auditor)

    # =====================================================================
    # Layer 6: TASKS (unchanged)
    # =====================================================================
    y = 0.45
    TASK_Y = y
    ax.text(7.0, y + 0.65, 'TASKS', fontsize=14, fontweight='bold',
            ha='center', color='#C62828', zorder=100)
    tasks = [
        ('Growth Media\nRecipes',         2.5,  output_color),
        ('Ingredient\nConcentrations',    7.0,  output_color),
        ('Experiment\nDesigns',           11.5, output_color),
    ]
    for label, x, fc in tasks:
        box = FancyBboxPatch(
            (x - 1.6, y - 0.30), 3.2, 0.60,
            boxstyle="round,pad=0.05",
            facecolor=fc, edgecolor='white',
            linewidth=2, alpha=0.3,
        )
        ax.add_patch(box)
        ax.text(x, y, label, fontsize=11, ha='center', va='center',
                color='#333333', fontweight='bold')

    # =====================================================================
    # Arrows. Layer y-centres:
    #   data sources   9.55 · core 7.65 · specialized 5.85
    #   integration    4.05 · services  2.30 · tasks    0.45
    # =====================================================================
    arrow       = dict(arrowstyle='->', lw=1.2, color='#999999', alpha=0.40)
    arrow_thick = dict(arrowstyle='->', lw=1.8, color='#666666', alpha=0.55)

    # --- Layer 1 → Layer 2 (unchanged; the knowledge hub kept slot x=2.2) ---
    ax.annotate('', xy=(KNOWLEDGE_X, CORE_Y + 0.45), xytext=(1.5, 9.55 - 0.45),
                arrowprops=arrow)   # Organism DB -> Knowledge Graph
    ax.annotate('', xy=(KNOWLEDGE_X, CORE_Y + 0.45), xytext=(3.5, 9.55 - 0.45),
                arrowprops=arrow)   # Media DB -> Knowledge Graph
    ax.annotate('', xy=(KNOWLEDGE_X, CORE_Y + 0.45), xytext=(5.5, 9.55 - 0.45),
                arrowprops=arrow)   # Chemical -> Knowledge Graph
    ax.annotate('', xy=(4.4, CORE_Y + 0.45), xytext=(7.5, 9.55 - 0.45),
                arrowprops=arrow)   # Literature -> Literature Agent
    ax.annotate('', xy=(6.7, CORE_Y + 0.45), xytext=(9.5, 9.55 - 0.45),
                arrowprops=arrow)   # Genome Annotation -> GenomeFunction
    ax.annotate('', xy=(11.5, CORE_Y + 0.45), xytext=(5.5, 9.55 - 0.45),
                arrowprops=arrow)   # Chemical -> Pattern Mining
    ax.annotate('', xy=(9.2, CORE_Y + 0.45), xytext=(7.5, 9.55 - 0.45),
                arrowprops=arrow)   # Literature -> Evidence Extraction
    ax.annotate('', xy=(9.2, CORE_Y + 0.45), xytext=(11.5, 9.55 - 0.45),
                arrowprops=arrow)   # Experimental Plate Data -> Evidence
    ax.annotate('', xy=(KNOWLEDGE_X, CORE_Y + 0.45), xytext=(11.5, 9.55 - 0.45),
                arrowprops=arrow)   # Experimental Plate Data -> Knowledge Graph

    # --- Layer 2 → Layer 3 (re-laid onto the new specialist positions) ---
    src_targets = [
        (6.7,         [SPEC_X['chemistry'], SPEC_X['modeling'],
                       SPEC_X['transport'], SPEC_X['lanthanide']]),  # GenomeFunction
        (KNOWLEDGE_X, [SPEC_X['chemistry'], SPEC_X['transport'],
                       SPEC_X['analogy']]),                          # Knowledge Graph
        (4.4,         [SPEC_X['analogy'], SPEC_X['chemistry']]),     # Literature
        (11.5,        [SPEC_X['analogy'], SPEC_X['modeling']]),      # Pattern Mining
        (9.2,         [SPEC_X['lanthanide'], SPEC_X['transport']]),  # Evidence Extraction
    ]
    for sx, tx_list in src_targets:
        for tx in tx_list:
            ax.annotate('', xy=(tx, SPEC_Y + 0.45), xytext=(sx, CORE_Y - 0.45),
                        arrowprops=arrow)

    # --- Layer 3 → Layer 4 (re-laid; thick) ---
    spec_to_dec = [
        (SPEC_X['chemistry'],  [1.7, 4.1]),   # Chemistry -> Media + Concentration
        (SPEC_X['modeling'],   [1.7, 9.3]),   # Metabolic Modeling -> Media + DesignRec
        (SPEC_X['transport'],  [4.1, 6.6]),   # Transporter -> Concentration + Alternate
        (SPEC_X['lanthanide'], [1.7, 12.1]),  # Lanthanide -> Media + Experimental Interp
        (SPEC_X['analogy'],    [6.6, 1.7]),   # Analogy -> Alternate + Media
    ]
    for sx, tx_list in spec_to_dec:
        for tx in tx_list:
            ax.annotate('', xy=(tx, DEC_Y + 0.45), xytext=(sx, SPEC_Y - 0.45),
                        arrowprops=arrow_thick)

    # --- Layer 5 → Layer 4 (services support decision agents — green) ---
    green_arrow = dict(arrowstyle='->', lw=1.5, color='#81C784', alpha=0.55)
    service_x_non_audit = [2.0, 5.0, 8.0]
    decision_x = [1.7, 4.1, 6.6, 9.3, 12.1]
    for sx in service_x_non_audit:
        for tx in decision_x:
            ax.annotate('', xy=(tx, DEC_Y - 0.45),
                        xytext=(sx, SVC_Y + 0.33),
                        arrowprops=green_arrow)

    # --- Layer 5 (Research Auditor) → Layer 4 (darker green, audit role) ---
    auditor_arrow = dict(arrowstyle='->', lw=1.8, color='#2E7D32', alpha=0.75)
    for tx in decision_x:
        ax.annotate('', xy=(tx, DEC_Y - 0.45),
                    xytext=(11.5, SVC_Y + 0.33),
                    arrowprops=auditor_arrow)

    # --- Research Auditor cross-cutting reach (L-shaped, up the right margin) ---
    ax.annotate(
        '',
        xy=(13.85, 9.55 - 0.45),
        xytext=(11.5 + 0.925, SVC_Y),
        arrowprops=dict(
            arrowstyle='->', lw=1.6, color='#2E7D32', alpha=0.7,
            linestyle=(0, (5, 3)),
            connectionstyle='angle,angleA=0,angleB=90,rad=8',
        ),
    )
    ax.text(13.95, 6.0, 'audits all\nlayers', fontsize=8,
            ha='left', va='center', color='#2E7D32', style='italic',
            rotation=90)

    # --- Layer 4 → Layer 6 (decision -> tasks) ---
    dec_to_task = [
        (1.7,  [2.5, 11.5]),
        (4.1,  [7.0, 11.5]),
        (6.6,  [2.5]),
        (9.3,  [11.5, 2.5]),
        (12.1, [11.5, 7.0]),
    ]
    for sx, tx_list in dec_to_task:
        for tx in tx_list:
            ax.annotate('', xy=(tx, TASK_Y + 0.30),
                        xytext=(sx, DEC_Y - 0.45),
                        arrowprops=arrow_thick)

    # =====================================================================
    # Legend — in the whitespace below the right end of the Specialized row
    # (Analogy Reasoning Agent at x=11.5, y=5.85; bottom at 5.425). The plate
    # occupies y in [4.83, 5.37] at x in [10.55, 13.7].
    # =====================================================================
    leg_y = 5.10
    ax.add_patch(FancyBboxPatch(
        (10.55, leg_y - 0.27), 3.15, 0.54,
        boxstyle="round,pad=0.04",
        facecolor='white', edgecolor='#cfd8dc',
        linewidth=1.0, alpha=0.95, zorder=80,
    ))
    ax.text(10.72, leg_y + 0.18, 'Legend', fontsize=10, fontweight='bold',
            ha='left', color='#333333', zorder=100)

    ax.add_patch(FancyBboxPatch(
        (10.72, leg_y - 0.10), 0.30, 0.20,
        boxstyle="round,pad=0.02", facecolor='none', edgecolor=external_border,
        linewidth=3, linestyle='--', zorder=100,
    ))
    ax.text(11.09, leg_y, 'External data', fontsize=9,
            ha='left', va='center', color='#333333', zorder=100)

    ax.add_patch(FancyBboxPatch(
        (12.42, leg_y - 0.10), 0.30, 0.20,
        boxstyle="round,pad=0.02", facecolor='none', edgecolor=agent_border,
        linewidth=4, zorder=100,
    ))
    ax.text(12.79, leg_y, 'AI Agents', fontsize=9,
            ha='left', va='center', color='#333333', zorder=100)

    # ----- save -----
    plt.tight_layout()
    fig.savefig(out_svg, bbox_inches='tight', facecolor='white')
    fig.savefig(out_png, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✓ v3 diagram saved: {out_png.name}")
    print(f"✓ v3 diagram saved: {out_svg.name}")


def main() -> None:
    out_png = OUTPUT_DIR / "microgrow_agents_architecture_v3.png"
    out_svg = OUTPUT_DIR / "microgrow_agents_architecture_v3.svg"
    create_v3_architecture(out_png, out_svg)
    print("\nDone.")


if __name__ == "__main__":
    main()
