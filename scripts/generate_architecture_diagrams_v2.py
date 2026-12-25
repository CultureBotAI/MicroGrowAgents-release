#!/usr/bin/env python3
"""
Generate v2 architecture diagrams for MicroGrowAgents.

Creates:
- docs/architecture/microgrow_agents_architecture_v2.svg
- docs/architecture/microgrow_agents_architecture_v2.png
- docs/architecture/microgrow_agents_workflows_v2.svg
- docs/architecture/microgrow_agents_workflows_v2.png
"""

from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "architecture"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def esc(s: str) -> str:
    """Escape XML special characters for use in SVG text content."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def generate_architecture_svg() -> str:
    """Generate comprehensive architecture SVG showing all agents, skills, tools."""
    W, H = 1600, 1550

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="#f8f9fa"/>',
    ]

    def rect(x, y, w, h, fill, stroke, rx=6, stroke_width=2):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" rx="{rx}"/>'

    def text(x, y, content, size=12, weight="normal", anchor="middle", fill="#1a1a1a"):
        return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{esc(content)}</text>'

    # Arrowhead markers
    lines.append('<defs>')
    lines.append('<marker id="arrowhead" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">')
    lines.append('<polygon points="0 0, 10 3.5, 0 7" fill="#666"/>')
    lines.append('</marker>')
    lines.append('<marker id="arrowhead-purple" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">')
    lines.append('<polygon points="0 0, 10 3.5, 0 7" fill="#6a1b9a"/>')
    lines.append('</marker>')
    lines.append('</defs>')

    # --- TITLE ---
    lines.append(text(W//2, 42, "MicroGrowAgents: Complete System Architecture v2", 28, "bold", fill="#1a1a1a"))
    lines.append(text(W//2, 68, "All Agents - Skills - Analysis Tools - DBTL Cycle", 16, fill="#555"))

    # --- LEGEND ---
    legend_y = 85
    legend_items = [
        ("#e3f2fd", "#1976d2", "External Data (dashed)", True, False),
        ("#e8eaf6", "#3949ab", "Agent (bold)", False, True),
        ("#fff3e0", "#e65100", "Modeling Agent", False, True),
        ("#e0f2f1", "#00695c", "Chemistry Agent", False, True),
        ("#f3e5f5", "#6a1b9a", "Design Agent", False, True),
        ("#e8f5e9", "#2e7d32", "Analysis/Skill", False, False),
        ("#fff9c4", "#f57f17", "Workflow", False, False),
        ("#e8eaf6", "#283593", "Optimization Tool", False, False),
        ("#fce4ec", "#880e4f", "Output", False, False),
    ]
    lx = 30
    for fill, stroke, label, is_external, is_agent in legend_items:
        if is_external:
            # Dashed border for external sources
            lines.append(f'<rect x="{lx}" y="{legend_y}" width="28" height="18" fill="{fill}" stroke="{stroke}" stroke-width="3" rx="3" stroke-dasharray="4,2"/>')
        elif is_agent:
            # Bold border for agents
            lines.append(rect(lx, legend_y, 28, 18, fill, stroke, rx=3, stroke_width=3))
        else:
            # Normal border
            lines.append(rect(lx, legend_y, 28, 18, fill, stroke, rx=3, stroke_width=2))
        lines.append(text(lx + 34, legend_y + 13, label, 11, anchor="start"))
        lx += 170

    # --- SECTION HELPER ---
    def section_header(x, y, w, label, color):
        lines.append(rect(x, y, w, 28, color, color, rx=4, stroke_width=1))
        lines.append(text(x + w//2, y + 19, label, 14, "bold", fill="white"))

    def agent_box(x, y, w, h, title, subtitle, bullets, fill, stroke, stroke_width=2, is_agent=False, is_external=False):
        """Draw a box with optional bold borders for agents and dashed borders for external sources."""
        if is_agent:
            stroke_width = 4  # Bold outline for actual agents
        if is_external:
            stroke_width = 5  # Extra bold for external data sources
            # Add dashed border for external sources
            lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}" rx="6" stroke-dasharray="8,4"/>')
        else:
            lines.append(rect(x, y, w, h, fill, stroke, stroke_width=stroke_width))
        lines.append(text(x + w//2, y + 16, title, 11, "bold"))
        if subtitle:
            lines.append(text(x + w//2, y + 28, subtitle, 9, fill="#555"))
        for i, b in enumerate(bullets):
            lines.append(text(x + w//2, y + 40 + i * 12, b, 9, fill="#333"))

    # --- DBTL CYCLE ---
    dbtl_y = 115
    dbtl_phases = [
        (30,  "DESIGN", "#1565c0", "#bbdefb", "Media Design\n+ DoE"),
        (430, "BUILD",  "#4e342e", "#d7ccc8", "Wet Lab\n(external)"),
        (830, "TEST",   "#1b5e20", "#c8e6c9", "Experimental\nAnalysis"),
        (1230,"LEARN",  "#4a148c", "#e1bee7", "Optimization\n+ Recs"),
    ]
    for px, label, stroke_c, fill_c, desc in dbtl_phases:
        lines.append(rect(px, dbtl_y, 360, 52, fill_c, stroke_c, rx=8, stroke_width=3))
        lines.append(text(px + 180, dbtl_y + 20, label, 16, "bold", fill=stroke_c))
        for di, dl in enumerate(desc.split("\n")):
            lines.append(text(px + 180, dbtl_y + 35 + di * 13, dl, 10, fill="#444"))

    # Arrows between DBTL phases
    for ax in [390, 790, 1190]:
        lines.append(f'<polygon points="{ax},132 {ax+38},141 {ax},150" fill="#666"/>')

    # Feedback arrow (LEARN to DESIGN)
    lines.append('<path d="M 1590,141 Q 1615,200 1615,1450 Q 1615,1520 800,1520 Q 30,1520 30,168" stroke="#9c27b0" stroke-width="2.5" fill="none" stroke-dasharray="8,4" marker-end="url(#arrowhead-purple)"/>')
    lines.append(text(1625, 800, "LEARN to DESIGN", 10, fill="#9c27b0"))

    # --- DATA SOURCES ---
    ds_y = 185
    section_header(30, ds_y, 1540, "DATA SOURCES AND EXTERNAL TOOLS", "#1565c0")
    data_sources = [
        ("KG-Microbe", "Knowledge Graph", ["40K+ organisms", "1800+ media", "OAK / Neo4j"]),
        ("MediaDive", "Media Database", ["Curated formulas", "TF-IDF patterns", "Literature links"]),
        ("PubMed / DOI", "Literature", ["PDF abstracts", "Evidence snippets", "Citation curation"]),
        ("Bakta / NCBI", "Genome Annotation", ["Gene functions", "Protein families", "GO terms"]),
        ("GAPMind", "Pathway Analysis", ["Gap detection", "Auxotrophy pred.", "Web service"]),
        ("GEMSembler", "Metabolic Models", ["CarveMe / COBRApy", "FBA simulation", "Draft GEM"]),
        ("TCDB / UniProt", "Transporter DB", ["Transport families", "ABC / MFS", "Substrate spec."]),
        ("Experimental Data", "Plate Reader CSV", ["OD600 time series", "96-well layout", "Replicate data"]),
    ]
    bw, bh = 185, 72
    for i, (title, sub, bullets) in enumerate(data_sources):
        bx = 35 + i * (bw + 5)
        by = ds_y + 32
        agent_box(bx, by, bw, bh, title, sub, bullets, "#e3f2fd", "#1976d2", is_external=True)

    # --- KNOWLEDGE & DB AGENTS ---
    ag1_y = 300
    section_header(30, ag1_y, 755, "KNOWLEDGE AND DATABASE AGENTS", "#3949ab")
    knowledge_agents = [
        ("KGReasoningAgent", "kg_reasoning_agent.py", ["Query KG-Microbe", "Graph traversal", "Similar organisms"]),
        ("LiteratureAgent", "literature_agent.py", ["PubMed search", "Evidence extract", "Citation links"]),
        ("SQLAgent", "sql_agent.py", ["DuckDB queries", "Ingredient props", "Conc. ranges"]),
        ("SheetQueryAgent", "sheet_query_agent.py", ["CSV/TSV lookup", "DOI mapping", "Property filter"]),
    ]
    for i, (title, sub, bullets) in enumerate(knowledge_agents):
        bx = 35 + i * (bw + 5)
        agent_box(bx, ag1_y + 32, bw, 72, title, sub, bullets, "#e8eaf6", "#3949ab", is_agent=True)

    # --- MODELING AGENTS ---
    section_header(800, ag1_y, 775, "GENOMICS AND MODELING AGENTS", "#e65100")
    modeling_agents = [
        ("GEMSemblerAgent", "gemsembler_agent.py", ["Draft GEM / FBA", "Gap-fill model", "Predict growth"]),
        ("GAPMindAgent", "gapmind_agent.py", ["Pathway gaps", "Auxotrophy pred.", "Transport req."]),
        ("GenomeFunctionAgent", "genome_function_agent.py", ["Functional annot.", "Metabolism infer.", "GO analysis"]),
        ("TransporterAgent", "transporter_agent.py", ["TCDB classify", "ABC/MFS/TonB", "Substrate match"]),
    ]
    for i, (title, sub, bullets) in enumerate(modeling_agents):
        bx = 805 + i * (bw + 5)
        agent_box(bx, ag1_y + 32, bw, 72, title, sub, bullets, "#fff3e0", "#e65100", is_agent=True)

    # --- CHEMISTRY & ANALYSIS AGENTS ---
    ag2_y = 410
    section_header(30, ag2_y, 560, "CHEMISTRY AND ANALYSIS AGENTS", "#00695c")
    chem_agents = [
        ("ChemistryAgent", "chemistry_agent.py", ["Osmolarity calc.", "Ionic strength", "Precipitation"]),
        ("SensitivityAnalysisAgent", "sensitivity_analysis_agent.py", ["Sobol S1/ST", "Variance decomp.", "SALib integration"]),
        ("EnsembleOptimizationAgent", "ensemble_optimization_agent.py", ["GP + Poly + RF", "Weighted ensemble", "BO acquisition"]),
    ]
    for i, (title, sub, bullets) in enumerate(chem_agents):
        bx = 35 + i * (bw + 5)
        agent_box(bx, ag2_y + 32, bw, 72, title, sub, bullets, "#e0f2f1", "#00695c", is_agent=True)

    # --- SPECIALIST AGENTS ---
    section_header(610, ag2_y, 965, "SPECIALIST AGENTS", "#6a1b9a")
    specialist_agents = [
        ("LanthanideGenesAgent", "lanthanide_genes_agent.py", ["XoxF/MxaF detect.", "Methylotroph spec.", "Ln requirements"]),
        ("GrowthCodonAgent", "growthcodon_agent.py", ["Codon bias (CUB)", "Optimal conditions", "Growth predict"]),
        ("AnalogyReasoningAgent", "analogy_reasoning_agent.py", ["FAISS embeddings", "KG similarity", "Cross-org. inf."]),
        ("ReconcileAgent", "reconcile_agent.py", ["Multi-model merge", "Conflict resolve", "Confidence score"]),
        ("IngredientCooccurrenceAgent", "ingredient_coocurrence_agent.py", ["TF-IDF patterns", "Ingredient pairs", "MediaDive stats"]),
    ]
    for i, (title, sub, bullets) in enumerate(specialist_agents):
        bx = 615 + i * (bw + 5)
        agent_box(bx, ag2_y + 32, bw, 72, title, sub, bullets, "#f3e5f5", "#6a1b9a", is_agent=True)

    # --- MEDIA DESIGN AGENTS ---
    ag3_y = 520
    section_header(30, ag3_y, 1160, "MEDIA DESIGN AGENTS", "#ad1457")
    media_agents = [
        ("MediaFormulationAgent", "media_formulation_agent.py", ["Orchestrates 6+", "Full formulation", "Evidence-backed"]),
        ("AlternateIngredientAgent", "alternate_ingredient_agent.py", ["Substitutions", "Chem. similarity", "Role validation"]),
        ("GenMediaConcAgent", "gen_media_conc_agent.py", ["Conc. prediction", "Min/max ranges", "MediaDive priors"]),
        ("MediaRoleAgent", "media_role_agent.py", ["Role classify", "C/N/P/S/cofactor", "Completeness check"]),
        ("CofactorMediaAgent", "cofactor_media_agent.py", ["Vitamin predict", "Cofactor req.", "Genome-derived"]),
        ("MediaMatchAgent", "mediamatch_agent.py", ["MediaDive search", "Organism match", "Literature links"]),
    ]
    for i, (title, sub, bullets) in enumerate(media_agents):
        bx = 35 + i * (bw + 5)
        agent_box(bx, ag3_y + 32, bw, 72, title, sub, bullets, "#fce4ec", "#ad1457", is_agent=True)

    # --- ORCHESTRATION AGENTS ---
    section_header(1200, ag3_y, 375, "ORCHESTRATION AGENTS", "#37474f")
    orch_agents = [
        ("EvidenceExtractionOrchestrator", "evidence_extraction_orchestrator.py", ["DOI to PDF to CSV", "Organism extract.", "Evidence snippets"]),
        ("DesignRecommendationAgent", "design_recommendation_agent.py", ["Interpret clusters", "Factor ranges", "Next version recs"]),
    ]
    for i, (title, sub, bullets) in enumerate(orch_agents):
        bx = 1205 + i * (bw + 5)
        agent_box(bx, ag3_y + 32, bw, 72, title, sub, bullets, "#eceff1", "#37474f", is_agent=True)

    # --- ADDITIONAL AGENTS ---
    ag4_y = 630
    section_header(30, ag4_y, 560, "ADDITIONAL AGENTS", "#546e7a")
    add_agents = [
        ("MediaPHCalculator", "media_ph_calculator.py", ["pH from buffers", "Buffer adjustment", "Henderson-Hassel."]),
        ("MetabolicSourceAgent", "metabolic_source_agent.py", ["C/N/P/S sources", "Substrate compat.", "Utilization pred."]),
        ("MaxProOptBlockAgent", "maxpro_optblock_agent.py", ["MaxPro criterion", "Blocked designs", "DoE quality eval."]),
    ]
    for i, (title, sub, bullets) in enumerate(add_agents):
        bx = 35 + i * (bw + 5)
        agent_box(bx, ag4_y + 32, bw, 72, title, sub, bullets, "#e0e0e0", "#546e7a", is_agent=True)

    # --- SKILLS ---
    sk_y = 740
    section_header(30, sk_y, 1540, "SKILLS LAYER (Reusable Capabilities)", "#f57f17")

    skill_categories = [
        ("Core: Modeling", "#fff3e0", "#e65100", [
            "predict-growth", "predict-growth-hybrid", "analyze-gaps",
            "analyze-carbon-sources", "analyze-nitrogen-sources",
            "analyze-cofactors", "predict-transport-req.", "reconstruct-model", "compare-gap-fba"]),
        ("Core: Genome", "#e8eaf6", "#3949ab", [
            "analyze-genome", "analyze-lanthanide-genes",
            "analyze-transporters", "annotate-transporters", "compare-auxotrophy-methods"]),
        ("Core: Chemistry", "#e0f2f1", "#00695c", [
            "calculate-chemistry", "analyze-electron-balance",
            "predict-concentration"]),
        ("Core: Knowledge", "#e3f2fd", "#1565c0", [
            "query-knowledge-graph", "query-database",
            "search-literature", "search-mediadive", "sheet-query"]),
        ("Design: Media", "#fce4ec", "#880e4f", [
            "recommend-media", "recommend-media-quick",
            "find-alternates", "optimize-growth-conditions"]),
        ("Design: DoE", "#f3e5f5", "#6a1b9a", [
            "design-maxpro-optblock"]),
        ("Design: Validation", "#f1f8e9", "#33691e", [
            "validate-media", "classify-role",
            "check-carbon-sources", "validate-formulation-comprehensive"]),
        ("Analysis: Statistical", "#e8f5e9", "#2e7d32", [
            "analyze-sensitivity", "analyze-cooccurrence", "recommend-next-design"]),
        ("Analysis: Experimental", "#fff8e1", "#f57f17", [
            "interpret-experimental-results",
            "reconcile-growth-predictions", "growth-prediction-dashboard"]),
        ("Workflows", "#fce4ec", "#c62828", [
            "recommend-media-comprehensive", "optimize-medium", "ingredient-report"]),
        ("Meta Skills", "#eceff1", "#37474f", [
            "create-skill", "document-skill",
            "test-skill", "validate-skill", "validate-linkml"]),
        ("Development", "#f3e5f5", "#4a148c", [
            "test-driven-development", "code-review",
            "systematic-debugging", "verification-before-completion"]),
        ("Utilities", "#e8f5e9", "#1b5e20", [
            "initialize-database", "export-results", "validate-ingredient", "parallel-executor"]),
    ]

    row1 = skill_categories[:7]
    row2 = skill_categories[7:]

    def draw_skill_category(x, y, w, cat_name, fill, stroke, skills):
        n = len(skills)
        h = 18 + n * 13
        lines.append(rect(x, y, w, h, fill, stroke))
        lines.append(text(x + w//2, y + 12, cat_name, 9, "bold", fill=stroke))
        for i, s in enumerate(skills):
            lines.append(text(x + w//2, y + 22 + i * 13, "- " + s, 8, fill="#333"))
        return h

    cat_w = 218
    cat_x = 35
    max_h_r1 = 0
    for cat in row1:
        h = draw_skill_category(cat_x, sk_y + 32, cat_w, cat[0], cat[1], cat[2], cat[3])
        max_h_r1 = max(max_h_r1, h)
        cat_x += cat_w + 5

    cat_x = 35
    row2_y = sk_y + 32 + max_h_r1 + 8
    for cat in row2:
        h = draw_skill_category(cat_x, row2_y, cat_w, cat[0], cat[1], cat[2], cat[3])
        cat_x += cat_w + 5

    # --- ANALYSIS PIPELINE ---
    pipe_y = row2_y + 140
    section_header(30, pipe_y, 1540, "ANALYSIS PIPELINE (run_dual_analysis.py - Absolute + Relative Modes)", "#283593")

    pipeline_steps = [
        ("1", "analyze_plate_replicates.py", "#e3f2fd", "#1565c0",
         ["Replicate stats", "mean/std/CV/SEM", "Control baseline"]),
        ("2", "cluster_heatmap_replicates.py", "#e8f5e9", "#2e7d32",
         ["Ward clustering of", "condition means", "(no well removal)"]),
        ("3", "visualize_plate_data.py", "#fff3e0", "#e65100",
         ["Growth curves", "Dose-response", "PCA ingredient space"]),
        ("4", "analyze_response_surfaces.py", "#f3e5f5", "#6a1b9a",
         ["GP regression", "3D surface plots", "Pareto (expt.)"]),
        ("5", "generate_optimization_report.py", "#e8eaf6", "#283593",
         ["Pareto on GP surf.", "Bayesian optim.", "Sobol sensitivity"]),
        ("6", "recommend_v14_design.py", "#fce4ec", "#880e4f",
         ["Factor adj. logic", "Priority ranking", "LinkML YAML"]),
    ]

    step_w = 252
    for i, (num, script, fill, stroke, bullets) in enumerate(pipeline_steps):
        sx = 35 + i * (step_w + 5)
        sy = pipe_y + 32
        lines.append(rect(sx, sy, step_w, 82, fill, stroke))
        lines.append(f'<circle cx="{sx + 20}" cy="{sy + 20}" r="13" fill="{stroke}"/>')
        lines.append(text(sx + 20, sy + 25, num, 12, "bold", fill="white"))
        lines.append(text(sx + step_w//2 + 10, sy + 18, script, 9, "bold"))
        for bi, b in enumerate(bullets):
            lines.append(text(sx + step_w//2 + 10, sy + 33 + bi * 15, b, 9, fill="#444"))
        if i < 5:
            ax = sx + step_w + 1
            ay = sy + 41
            lines.append(f'<polygon points="{ax},{ay-7} {ax+4},{ay} {ax},{ay+7}" fill="{stroke}"/>')

    # --- OPTIMIZATION STACK ---
    opt_y = pipe_y + 130
    section_header(30, opt_y, 1540, "OPTIMIZATION STACK (Steps 5 and 6 Detail)", "#4a148c")

    opt_tools = [
        ("Response Surface\nModeling", "#e8eaf6", "#3949ab",
         "analyze_response_surfaces.py",
         ["Gaussian Process (RBF)", "Polynomial Regression", "Random Forest",
          "3D surface plots", "Pareto (experimental)"]),
        ("Sobol Sensitivity\nAnalysis", "#e0f2f1", "#00695c",
         "generate_optimization_report.py",
         ["SALib integration", "First-order S1 indices", "Total-order ST indices",
          "Ingredient ranking", "Variance decomposition"]),
        ("Bayesian\nOptimization", "#fff3e0", "#e65100",
         "suggest_next_experiments.py",
         ["Expected Improvement", "Local search (best cond.)", "Uncertainty sampling",
          "Hybrid strategy", "Top-20 suggestions"]),
        ("Pareto Frontier\nAnalysis", "#fce4ec", "#880e4f",
         "generate_optimization_report.py",
         ["GP surface grid (10K)", "Non-dominated sort", "Novel optima discovery",
          "Pareto comparison plots", "Expt. vs predicted"]),
        ("Boundary Effect\nDetection", "#f3e5f5", "#6a1b9a",
         "generate_optimization_report.py",
         ["+/-5% boundary margin", "EXPAND_UPPER/LOWER", "Range adj. triggers",
          "boundary_effects.csv", "Visualization heatmap"]),
        ("v14 Design\nRecommendations", "#fff9c4", "#f57f17",
         "recommend_v14_design.py",
         ["EXPAND/CONTRACT/SHIFT", "Priority scoring", "LinkML validation",
          "YAML + CSV + JSON", "Full provenance track."]),
    ]

    ow = 252
    for i, (title, fill, stroke, script, bullets) in enumerate(opt_tools):
        ox = 35 + i * (ow + 5)
        oy = opt_y + 32
        lines.append(rect(ox, oy, ow, 100, fill, stroke))
        for ti, tl in enumerate(title.split("\n")):
            lines.append(text(ox + ow//2, oy + 14 + ti * 13, tl, 11, "bold", fill=stroke))
        lines.append(text(ox + ow//2, oy + 43, script, 8, fill="#666"))
        for bi, b in enumerate(bullets):
            lines.append(text(ox + ow//2, oy + 55 + bi * 10, "- " + b, 8, fill="#333"))

    # --- OUTPUTS ---
    out_y = opt_y + 148
    section_header(30, out_y, 1540, "OUTPUTS", "#b71c1c")

    outputs = [
        ("Media Recipe", ["Ingredients + amounts", "JSON / TSV / Markdown", "Evidence citations", "Confidence scores"]),
        ("Concentration Ranges", ["Min / max / optimal", "Literature-backed", "Confidence intervals", "Stock solutions"]),
        ("Plate Design (DoE)", ["96/384-well layout", "MaxPro blocking", "Hamilton protocol", "Design quality metrics"]),
        ("Experimental Stats", ["Replicate statistics", "Cluster assignments", "Fold-change vs ctrl", "CV distributions"]),
        ("Response Surfaces", ["GP surface plots (3D)", "Pareto frontier CSV", "Expt. vs predicted", "Surface predictions"]),
        ("Optimization Report", ["Sobol ST indices", "BO suggestions (top 20)", "Boundary effects", "Uncertainty heatmap"]),
        ("v14 Recommendations", ["YAML (LinkML valid.)", "Factor adj. types", "Priority rankings", "Provenance JSON"]),
        ("Interpretation Report", ["Biological interp.", "Evidence file", "Inline citations", "Metadata JSON"]),
    ]

    ow2 = 188
    for i, (title, bullets) in enumerate(outputs):
        ox = 35 + i * (ow2 + 5)
        oy = out_y + 32
        lines.append(rect(ox, oy, ow2, 72, "#ffebee", "#c62828"))
        lines.append(text(ox + ow2//2, oy + 14, title, 10, "bold", fill="#b71c1c"))
        for bi, b in enumerate(bullets):
            lines.append(text(ox + ow2//2, oy + 28 + bi * 12, b, 9, fill="#444"))

    # Footer
    lines.append(text(W//2, H - 12, "MicroGrowAgents v2  |  29 Agents - 70+ Skills - 6-Step DBTL Pipeline  |  Evidence-Based Microbial Growth Medium Design", 11, fill="#666"))

    lines.append('</svg>')
    return "\n".join(lines)


def generate_workflows_svg() -> str:
    """Generate DBTL workflow paths SVG."""
    W, H = 1600, 1500

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="#f8f9fa"/>',
    ]

    def rect(x, y, w, h, fill, stroke, rx=6, sw=2):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" rx="{rx}"/>'

    def text(x, y, content, size=12, weight="normal", anchor="middle", fill="#1a1a1a"):
        return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{esc(content)}</text>'

    lines.append('<defs>')
    for cid, color in [("k","#555"), ("b","#1565c0"), ("g","#2e7d32"), ("o","#e65100"), ("p","#6a1b9a"), ("r","#b71c1c"), ("t","#006064")]:
        lines.append(f'<marker id="arr-{cid}" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto"><polygon points="0 0,10 3.5,0 7" fill="{color}"/></marker>')
    lines.append('</defs>')

    # Title
    lines.append(text(W//2, 40, "MicroGrowAgents: DBTL Workflow Paths v2", 28, "bold", fill="#1a1a1a"))
    lines.append(text(W//2, 65, "Complete Design-Build-Test-Learn Cycle", 16, fill="#555"))

    def workflow(y_start, color, label_color, num, title, subtitle, steps, height=145):
        lines.append(text(60, y_start - 5, f"DBTL Phase {num}: {title}", 18, "bold", fill=label_color))
        lines.append(text(60, y_start + 12, subtitle, 12, fill="#555", anchor="start"))
        lines.append(rect(30, y_start + 20, W - 60, height, "#fff", color, rx=10, sw=3))

        step_w = (W - 90) // len(steps)
        color_map = {"#1565c0":"b","#2e7d32":"g","#e65100":"o","#6a1b9a":"p","#b71c1c":"r","#006064":"t"}
        arr_id = color_map.get(color, "k")

        for si, (step_title, step_agent, step_desc) in enumerate(steps):
            sx = 45 + si * step_w
            sy = y_start + 30
            bw = step_w - 12
            bh = height - 22

            lines.append(rect(sx, sy, bw, bh, "#f8f9fa", color, rx=5))
            lines.append(f'<circle cx="{sx + 20}" cy="{sy + 20}" r="14" fill="{color}"/>')
            lines.append(text(sx + 20, sy + 25, str(si + 1), 13, "bold", fill="white"))
            for ti, tl in enumerate(step_title.split("\n")):
                lines.append(text(sx + bw//2 + 8, sy + 16 + ti * 14, tl, 11, "bold", fill=label_color, anchor="middle"))
            if step_agent:
                lines.append(text(sx + bw//2, sy + 43, step_agent, 9, fill="#777", anchor="middle"))
            for di, dl in enumerate(step_desc):
                lines.append(text(sx + bw//2, sy + 57 + di * 13, "- " + dl, 9, fill="#444", anchor="middle"))
            if si < len(steps) - 1:
                ax = sx + bw + 2
                ay = sy + bh//2
                lines.append(f'<line x1="{ax}" y1="{ay}" x2="{ax+8}" y2="{ay}" stroke="{color}" stroke-width="3" marker-end="url(#arr-{arr_id})"/>')

        return y_start + height + 35

    # WORKFLOW 1: Media Design (DESIGN phase)
    y = 90
    y = workflow(y, "#1565c0", "#1565c0", 1,
        "DESIGN: Comprehensive Media Formulation",
        "Design new growth medium for a target organism (RecommendMediaComprehensiveWorkflow)",
        [
            ("User\nQuery", None, ["Organism name", "Target conditions", "Natural language"]),
            ("KGReasoningAgent", "kg_reasoning_agent.py", ["Query KG-Microbe", "Organism require.", "Similar organisms"]),
            ("GEMSemblerAgent\n+ GAPMindAgent", "genome modeling", ["FBA growth pred.", "Pathway gaps", "Auxotrophies"]),
            ("MediaRoleAgent\n+ MediaRoleAgent", "role classification", ["Essential roles", "C/N/P/S check", "Completeness"]),
            ("GenMediaConcAgent", "gen_media_conc_agent.py", ["Predict conc.", "MediaDive priors", "Conf. intervals"]),
            ("ChemistryAgent", "chemistry_agent.py", ["Osmolarity", "Precipitation", "pH validation"]),
            ("LiteratureAgent\n+ AlternateAgent", "literature + alternates", ["Citations", "Evidence snippets", "Substitutes"]),
            ("Output:\nRecipe", None, ["Full formulation", "Evidence-backed", "Markdown / JSON"]),
        ], height=140)

    # WORKFLOW 2: DoE Generation (PLAN phase)
    y = workflow(y, "#006064", "#006064", 2,
        "PLAN: Experimental Design Generation",
        "Generate optimal multi-plate experimental design (DesignMaxProOptBlockSkill)",
        [
            ("v14 YAML\nRecommendations", None, ["Factor ranges", "Priority rankings", "From LEARN phase"]),
            ("MaxProOptBlockAgent", "maxpro_optblock_agent.py", ["LHS initialization", "MaxPro criterion", "1000 iterations"]),
            ("Blocking\nOptimization", "maxpro_optblock_agent.py", ["Assign to plates", "Minimize effects", "Balance blocks"]),
            ("Quality\nEvaluation", "maxpro_optblock_agent.py", ["MaxPro score", "D-optimality", "Space-filling"]),
            ("Design\nOutput", None, ["Design matrix CSV", "Plate layouts", "Hamilton protocol"]),
        ], height=140)

    # WORKFLOW 3: Experimental Analysis (TEST phase)
    y = workflow(y, "#2e7d32", "#2e7d32", 3,
        "TEST: Experimental Analysis Pipeline",
        "Analyze plate reader data from experiment (run_dual_analysis.py -- both absolute and relative modes)",
        [
            ("Plate Reader\nData (CSV)", None, ["Raw OD600", "96-well layout", "Time series"]),
            ("Replicate\nStatistics", "analyze_plate_replicates.py", ["mean/std/CV/SEM", "Control baseline", "z-score flag (off)"]),
            ("Hierarchical\nClustering", "cluster_heatmap_replicates.py", ["Ward linkage, means", "no well removal", "Heatmap + profiles"]),
            ("Visualization\n(6 plot types)", "visualize_plate_data.py", ["Growth curves", "PCA space", "Dose-response"]),
            ("Response\nSurfaces", "analyze_response_surfaces.py", ["GP fitting", "3D surface plots", "Pareto (expt.)"]),
            ("Interpretation\nReport", "interpret_experimental_results.py", ["Biological interp.", "Evidence links", "Citations"]),
        ], height=140)

    # WORKFLOW 4: Optimization (LEARN phase)
    y = workflow(y, "#6a1b9a", "#6a1b9a", 4,
        "LEARN: Optimization and Design Recommendations",
        "Extract insights and generate next design version (generate_optimization_report.py + recommend_v14_design.py)",
        [
            ("GP Models\n+ Expt. Data", None, ["Fitted surfaces", "Replicate stats", "From TEST phase"]),
            ("Pareto Frontier\non GP Surface", "generate_optimization_report.py", ["10K-point grid", "Non-dominated sort", "Novel optima!"]),
            ("Sobol Sensitivity\nAnalysis", "generate_optimization_report.py", ["SALib S1 + ST", "Ingredient rank", "Variance decomp."]),
            ("Bayesian\nOptimization", "generate_optimization_report.py", ["Exp. Improvement", "Multi-strategy", "Top 20 next expt."]),
            ("Boundary Effect\nDetection", "generate_optimization_report.py", ["+/-5% threshold", "EXPAND triggers", "Uncertainty quant."]),
            ("v14 Design\nRecommendations", "recommend_v14_design.py", ["Factor adj. YAML", "LinkML validated", "Provenance JSON"]),
            ("Output:\nv14 YAML", None, ["to PLAN phase", "Factor ranges", "Priority rankings"]),
        ], height=140)

    # WORKFLOW 5: Evidence Extraction (supporting workflow)
    y = workflow(y, "#b71c1c", "#b71c1c", 5,
        "SUPPORT: Evidence Extraction Pipeline",
        "Enrich ingredient database from literature (EvidenceExtractionOrchestrator)",
        [
            ("Ingredient CSV\n158 ingredients", None, ["MP medium props", "DOI citations", "Property columns"]),
            ("DOIMappingService", "doi_mapping_service.py", ["DOI to PDF path", "Abstract fallback", "Markdown files"]),
            ("OrganismExtractor", "organism_extractor.py", ["21 context cols", "Organism mentions", "NLP extraction"]),
            ("EvidenceSnippet\nExtractor", "evidence_snippet_extractor.py", ["25 property cols", "Text snippets", "Property matching"]),
            ("CSV Update", "evidence_extraction_orchestrator.py", ["Incremental saves", "Dry-run mode", "Resume support"]),
            ("Output:\nEnriched CSV", None, ["90.5% DOI cov.", "Evidence snippets", "to DuckDB ingestion"]),
        ], height=140)

    # Footer
    lines.append(text(W//2, H - 12, "MicroGrowAgents v2  |  5 DBTL Workflow Paths  |  29 Agents  |  70+ Skills  |  Evidence-Based Microbial Growth Medium Design", 11, fill="#666"))

    lines.append('</svg>')
    return "\n".join(lines)


def svg_to_png(svg_path: Path, png_path: Path, dpi: int = 150):
    """Convert SVG to PNG using cairosvg or inkscape fallback."""
    import subprocess
    import shutil

    # Try cairosvg first
    try:
        import cairosvg
        scale = dpi / 96.0
        cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), scale=scale)
        print(f"  [cairosvg] Saved: {png_path}")
        return True
    except ImportError:
        pass

    # Try inkscape
    if shutil.which("inkscape"):
        result = subprocess.run(
            ["inkscape", "--export-type=png", f"--export-dpi={dpi}",
             f"--export-filename={png_path}", str(svg_path)],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            print(f"  [inkscape] Saved: {png_path}")
            return True
        else:
            print(f"  [inkscape error] {result.stderr}")

    # Try rsvg-convert
    if shutil.which("rsvg-convert"):
        result = subprocess.run(
            ["rsvg-convert", "-d", str(dpi), "-p", str(dpi), "-o", str(png_path), str(svg_path)],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            print(f"  [rsvg-convert] Saved: {png_path}")
            return True

    # Matplotlib fallback placeholder
    try:
        import matplotlib.pyplot as plt
        import xml.etree.ElementTree as ET

        tree = ET.parse(svg_path)
        root = tree.getroot()
        vb = root.get('viewBox', '0 0 1600 1500').split()
        vw, vh = float(vb[2]), float(vb[3])

        fig_w = vw / 96.0
        fig_h = vh / 96.0
        fig, ax = plt.subplots(figsize=(fig_w, fig_h))
        ax.text(fig_w/2, fig_h/2,
                f"[PNG render requires cairosvg or inkscape]\nSVG saved at:\n{svg_path}",
                ha='center', va='center', fontsize=14, wrap=True,
                bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
        ax.axis('off')
        plt.tight_layout()
        plt.savefig(png_path, dpi=dpi, bbox_inches='tight')
        plt.close()
        print(f"  [fallback placeholder] Saved: {png_path}")
        return True
    except Exception as e:
        print(f"  [all PNG methods failed]: {e}")
        return False


def main():
    print("Generating MicroGrowAgents Architecture Diagrams v2...")

    # Architecture diagram
    arch_svg = OUTPUT_DIR / "microgrow_agents_architecture_v2.svg"
    arch_png = OUTPUT_DIR / "microgrow_agents_architecture_v2.png"
    print(f"\n[1/4] Writing architecture SVG: {arch_svg}")
    arch_svg.write_text(generate_architecture_svg(), encoding="utf-8")
    print(f"      SVG size: {arch_svg.stat().st_size:,} bytes")

    print(f"[2/4] Converting to PNG: {arch_png}")
    svg_to_png(arch_svg, arch_png, dpi=150)

    # Workflows diagram
    wf_svg = OUTPUT_DIR / "microgrow_agents_workflows_v2.svg"
    wf_png = OUTPUT_DIR / "microgrow_agents_workflows_v2.png"
    print(f"\n[3/4] Writing workflows SVG: {wf_svg}")
    wf_svg.write_text(generate_workflows_svg(), encoding="utf-8")
    print(f"      SVG size: {wf_svg.stat().st_size:,} bytes")

    print(f"[4/4] Converting to PNG: {wf_png}")
    svg_to_png(wf_svg, wf_png, dpi=150)

    print("\nDone!")
    print(f"  Architecture: {arch_svg}")
    print(f"              : {arch_png}")
    print(f"  Workflows   : {wf_svg}")
    print(f"              : {wf_png}")


if __name__ == "__main__":
    main()
