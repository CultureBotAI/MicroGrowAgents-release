# MicroGrowAgents: Complete Reference

Comprehensive guide to all agents, skills, tools, and sequential interactions in the MicroGrowAgents system.

**Last Updated:** 2026-03-18
**Version:** 1.6

---

## Table of Contents

1. [Overview](#overview)
2. [Core Agents](#core-agents)
3. [Skills by Category](#skills-by-category)
4. [Analysis Scripts and Tools](#analysis-scripts-and-tools)
5. [Sequential Agent Interactions](#sequential-agent-interactions)
6. [Pipelines and Workflows](#pipelines-and-workflows)
7. [Usage Examples](#usage-examples)

---

## Overview

The MicroGrowAgents system provides a comprehensive framework for microbial growth medium design, optimization, and analysis. The system is organized into three main layers:

1. **Agents** - Specialized components that interact with external tools, databases, and models
2. **Skills** - Reusable capabilities that wrap agents or implement specific functionality
3. **Scripts** - Analysis pipelines, validation tools, and utility scripts

> **Manuscript-release counts (code-grounded, authoritative):** **24 agents** and
> **43 skills** — the capabilities exercised to produce documented results for the
> v1.0.0 release. The 43 is **generated** from the code registry by
> `scripts/validate_architecture_taxonomy.py` and splits into **30 scientific
> capabilities + 3 infrastructure utilities + 10 development/meta skills** that act on
> this repository's own source (#721); the headline capability count is the 30. The
> catalog below enumerates exactly the registry's release set (the validator fails on
> any difference); it shows 44 entries because one skill is deliberately cross-listed.
> The agent side has a generated counterpart too: `docs/architecture/agent_inventory.md`
> (`just agent-inventory`, #726) — one row per class under `agents/` with role class, release
> status, model-call check and campaign use derived from code and the provenance record. The full code registry defines **29 agents** and **60 skills**
> (`SkillRegistry.discover_skills()`, collision-free — verified in
> `tests/test_skill_count.py`); the difference is **5 agents + 15 skills held back
> as experimental** (GapMind, GrowthCodon, KGReasoning, Reconcile, Literature — all
> future work) plus two post-release tooling/analysis skills
> (`manuscript-contribution-review` and `analyze-reasoning-trace`, added 2026-08-12).
> See `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` §8 and
> `docs/MANUSCRIPT_CONTRIBUTION_MAP.md`. This reference enumerates the release
> entries; the audit report's 32/63 is a deliberately broader inventory.


### System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Claude Code Skills                        │
│  (User-facing interface for natural language interaction)   │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                      Skills Layer                            │
│  • Core Skills (modeling, genome, chemistry, knowledge)      │
│  • Design Skills (media, DoE, validation)                   │
│  • Analysis Skills (statistical, experimental, viz)          │
│  • Workflow Skills (orchestrations, multi-agent)            │
│  • Meta Skills (create, document, validate skills)          │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│                     Agents Layer                             │
│  • Knowledge Agents (KG, literature, databases)             │
│  • Modeling Agents (GEM-Sembler, GAPMind, growth models)   │
│  • Analysis Agents (chemistry, sensitivity, optimization)   │
│  • Design Agents (media formulation, DoE, MaxPro)          │
└──────────────────────┬──────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│              External Tools & Data Sources                   │
│  • KG-Microbe (knowledge graph)                             │
│  • GEM-Sembler (genome-scale models)                        │
│  • GAPMind (metabolic pathway analysis)                     │
│  • PubMed/DOI (literature)                                  │
│  • DuckDB (ingredient database)                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Core Agents

### Knowledge & Database Agents

#### 1. **SQLAgent** (`sql_agent.py`)
- **Purpose:** Query ingredient properties database
- **Key Methods:**
  - `query_ingredients()` - Search ingredient properties
  - `get_concentration_ranges()` - Retrieve concentration data
- **Data Source:** DuckDB (`microgrow.duckdb`)
- **Use Cases:** Ingredient lookup, concentration prediction

#### 2. **SheetQueryAgent** (`sheet_query_agent.py`)
- **Purpose:** Query structured data from CSV/TSV files
- **Key Methods:**
  - `query_by_ingredient()` - Look up ingredient by name
  - `filter_by_property()` - Filter by chemical/biological properties
- **Data Source:** MP medium ingredient properties CSV
- **Use Cases:** Quick ingredient lookups, property validation

### Modeling Agents

#### 3. **GEMsemblerAgent** (`gemsembler_agent.py`)
- **Purpose:** Generate genome-scale metabolic models (GEMs)
- **Key Methods:**
  - `reconstruct_model()` - Build draft GEM from genome
  - `gap_fill_model()` - Identify and fill metabolic gaps
  - `predict_growth()` - Simulate growth on media
- **External Tool:** GEM-Sembler (CarveMe, Memote, COBRApy)
- **Use Cases:** De novo model reconstruction, auxotrophy prediction

#### 4. **GenomeFunctionAgent** (`genome_function_agent.py`)
- **Purpose:** Analyze genome functional capabilities
- **Key Methods:**
  - `annotate_genome()` - Functional annotation
  - `predict_metabolism()` - Infer metabolic capabilities
- **Data Source:** NCBI GenBank, UniProt
- **Use Cases:** Functional genomics, metabolism prediction

#### 5. **TransporterAgent** (`transporter_agent.py`)
- **Purpose:** Identify and analyze nutrient transporters
- **Key Methods:**
  - `predict_transporters()` - Predict transport systems
  - `check_uptake_capability()` - Verify nutrient uptake
- **Data Source:** TCDB (Transporter Classification Database)
- **Use Cases:** Transport requirement analysis, uptake validation

#### 6. **LanthanideGenesAgent** (`lanthanide_genes_agent.py`)
- **Purpose:** Analyze lanthanide-dependent growth pathways
- **Key Methods:**
  - `check_xoxf_pathway()` - Check for XoxF-MDH (lanthanide-dependent)
  - `check_mxaf_pathway()` - Check for MxaF-MDH (lanthanide-independent)
- **Use Cases:** Methylotroph-specific media design, lanthanide optimization

### Chemistry & Analysis Agents

#### 7. **ChemistryAgent** (`chemistry_agent.py`)
- **Purpose:** Chemical compatibility and property calculations
- **Key Methods:**
  - `calculate_osmolarity()` - Compute osmotic pressure
  - `calculate_ionic_strength()` - Compute ionic strength
  - `check_precipitation()` - Predict precipitation reactions
  - `estimate_ph()` - Estimate solution pH
- **Use Cases:** Media validation, chemical compatibility checks

#### 8. **SensitivityAnalysisAgent** (`sensitivity_analysis_agent.py`)
- **Purpose:** Sobol sensitivity analysis for ingredient importance
- **Key Methods:**
  - `compute_sobol_indices()` - Variance decomposition
  - `rank_ingredients()` - Rank by impact on growth
- **Use Cases:** Ingredient prioritization, design space reduction

#### 9. **EnsembleOptimizationAgent** (`ensemble_optimization_agent.py`)
- **Purpose:** Multi-model optimization for next experiments
- **Key Methods:**
  - `fit_ensemble()` - Train GP + Polynomial + RF models
  - `predict_with_uncertainty()` - Ensemble predictions with variance
  - `suggest_next_experiments()` - Bayesian optimization (EI acquisition)
- **Use Cases:** Response surface modeling, adaptive DoE

#### 10. **MediaPhCalculator** (`media_ph_calculator.py`)
- **Purpose:** Calculate media pH from ingredient composition
- **Key Methods:**
  - `calculate_ph()` - Estimate pH from buffer composition
  - `suggest_buffer_adjustment()` - Recommend pH adjustment
- **Use Cases:** pH optimization, buffer design

### Media Design Agents

#### 11. **MediaFormulationAgent** (`media_formulation_agent.py`)
- **Purpose:** Orchestrate comprehensive media design
- **Key Methods:**
  - `design_medium()` - Generate complete formulation
  - `validate_formulation()` - Check chemical/biological constraints
- **Orchestrates:** KGReasoningAgent + MediaRoleAgent + GenMediaConcAgent + ChemistryAgent + LiteratureAgent + AlternateIngredientAgent
- **Use Cases:** De novo media design, formulation optimization

#### 12. **AlternateIngredientAgent** (`alternate_ingredient_agent.py`)
- **Purpose:** Find alternative ingredients for substitution
- **Key Methods:**
  - `find_alternatives()` - Search by chemical/functional similarity
  - `rank_alternatives()` - Score by compatibility and availability
- **Use Cases:** Ingredient substitution, cost reduction

#### 13. **GenMediaConcAgent** (`gen_media_conc_agent.py`)
- **Purpose:** Predict ingredient concentration ranges
- **Key Methods:**
  - `predict_concentration()` - ML-based concentration prediction
  - `suggest_range()` - Recommend min/max bounds
- **Data Source:** MP medium database (158 ingredients)
- **Use Cases:** Concentration optimization, range setting

#### 14. **MediaRoleAgent** (`media_role_agent.py`)
- **Purpose:** Ensure all essential metabolic roles are covered
- **Key Methods:**
  - `classify_role()` - Classify ingredient function (C, N, P, S, cofactor, trace)
  - `check_completeness()` - Verify all roles present
- **Use Cases:** Formulation validation, role-based filtering

#### 15. **CofactorMediaAgent** (`cofactor_media_agent.py`)
- **Purpose:** Design cofactor/vitamin supplementation
- **Key Methods:**
  - `predict_cofactor_requirements()` - Infer cofactor needs from genome
  - `suggest_vitamins()` - Recommend vitamin mix
- **Use Cases:** Cofactor optimization, vitamin design

#### 16. **MediaMatchAgent** (`mediamatch_agent.py`)
- **Purpose:** Find existing media matching requirements
- **Key Methods:**
  - `search_media()` - Search media database by organism/conditions
  - `rank_media()` - Score by match quality
- **Use Cases:** Quick media selection, literature-based design

### Experimental Design Agents

#### 17. **MaxProOptBlockAgent** (`maxpro_optblock_agent.py`)
- **Purpose:** Generate optimal blocked experimental designs
- **Key Methods:**
  - `generate_design()` - Create MaxPro space-filling design
  - `optimize_blocking()` - Minimize plate blocking effects
  - `evaluate_design()` - Compute quality metrics (MaxPro, D-optimality)
- **Use Cases:** Multi-plate DoE, optimal sampling

#### 18. **IngredientCooccurrenceAgent** (`ingredient_cooccurrence_agent.py`)
- **Purpose:** Analyze ingredient co-occurrence patterns in media
- **Key Methods:**
  - `compute_cooccurrence()` - Calculate pairwise frequencies
  - `suggest_combinations()` - Recommend ingredient pairs
- **Use Cases:** Ingredient synergy analysis, formulation priors

### Evidence & Enrichment Agents

#### 19. **PDFEvidenceExtractor** (`pdf_evidence_extractor.py`)
- **Purpose:** Extract evidence snippets from PDF papers
- **Key Methods:**
  - `extract_from_pdf()` - Parse PDF markdown, extract relevant text
  - `link_to_property()` - Match snippets to ingredient properties
- **Use Cases:** Evidence curation, citation verification

#### 20. **EvidenceExtractionOrchestrator** (`evidence_extraction_orchestrator.py`)
- **Purpose:** Orchestrate evidence extraction pipeline
- **Sequential Flow:**
  1. DOIMappingService - Map DOIs to markdown files
  2. OrganismExtractor - Extract organism context (21 columns)
  3. EvidenceSnippetExtractor - Extract property evidence (25 columns)
  4. CSV update - Populate ingredient properties CSV
- **Features:** Dry-run mode, incremental saves, resume capability
- **Use Cases:** Database enrichment, property validation

#### 21. **IngredientEffectsEnrichmentAgent** (`ingredient_effects_enrichment_agent.py`)
- **Purpose:** Enrich ingredient effects from literature
- **Key Methods:**
  - `enrich_metabolic_role()` - Infer metabolic function
  - `enrich_regulatory_effects()` - Extract regulatory relationships
- **Use Cases:** Property enrichment, knowledge graph construction

#### 22. **CSVAllDOIsEnrichmentAgent** (`csv_all_dois_enrichment_agent.py`)
- **Purpose:** Batch enrich all DOI citations in CSV
- **Key Methods:**
  - `validate_all_dois()` - Check HTTP resolution
  - `download_missing_pdfs()` - Retrieve papers
- **Use Cases:** Citation curation, evidence collection

### Analysis & Interpretation Agents

#### 23. **AnalogyReasoningAgent** (`analogy_reasoning_agent.py`)
- **Purpose:** Transfer knowledge from related organisms
- **Key Methods:**
  - `find_analogs()` - Identify similar organisms by phylogeny/metabolism
  - `transfer_knowledge()` - Apply known media to new organism
- **Use Cases:** Cross-organism inference, rapid prototyping

#### 24. **MetabolicSourceAgent** (`metabolic_source_agent.py`)
- **Purpose:** Analyze C/N/P/S source utilization
- **Key Methods:**
  - `predict_carbon_utilization()` - Check C source compatibility
  - `predict_nitrogen_utilization()` - Check N source compatibility
- **Use Cases:** Source validation, substrate optimization

---

## Skills by Category

### Core Skills: Modeling

Located in `src/microgrowagents/skills/core/modeling/`

#### **predict-growth** (`predict_growth.py`)
- **Agent:** GEMsemblerAgent
- **Purpose:** Predict growth using genome-scale metabolic model (FBA)
- **Parameters:** `organism` (str), `media_composition` (dict)
- **Returns:** Growth rate, biomass yield, limiting nutrients
- **Example:**
  ```python
  skill = PredictGrowthSkill()
  result = skill.run(organism="Methylorubrum AM1", media_composition={...})
  ```

#### **analyze-cofactors** (`analyze_cofactors.py`)
- **Agent:** CofactorMediaAgent
- **Purpose:** Predict cofactor/vitamin requirements from genome
- **Returns:** Required cofactors, recommended concentrations

#### **predict-transport-requirements** (`predict_transport_requirements.py`)
- **Agent:** TransporterAgent
- **Purpose:** Identify required nutrient transporters
- **Returns:** Transport systems, uptake predictions

#### **reconstruct-model** (`reconstruct_model.py`)
- **Agent:** GEMsemblerAgent
- **Purpose:** Reconstruct genome-scale metabolic model from genome
- **Returns:** Draft GEM (SBML format), quality metrics

### Core Skills: Genome Analysis

Located in `src/microgrowagents/skills/core/genome/`

#### **analyze-genome** (`analyze_genome.py`)
- **Agent:** GenomeFunctionAgent
- **Purpose:** Comprehensive genome functional analysis
- **Returns:** Metabolic capabilities, transporters, auxotrophies

#### **analyze-lanthanide-genes** (`analyze_lanthanide_genes.py`)
- **Agent:** LanthanideGenesAgent
- **Purpose:** Detect lanthanide-dependent methanol dehydrogenase pathways
- **Returns:** XoxF/MxaF presence, lanthanide requirements
- **Organism-Specific:** Methylotrophs (e.g., *Methylorubrum extorquens* AM1)

#### **analyze-transporters** (`analyze_transporters.py`)
- **Agent:** TransporterAgent
- **Purpose:** Identify nutrient transport systems
- **Returns:** Transporter families (ABC, MFS, etc.), substrates

#### **annotate-transporters** (`annotate_transporters.py`)
- **Agent:** TransporterAgent
- **Purpose:** Annotate transporters with TCDB classifications
- **Returns:** TCDB IDs, substrate specificity

### Core Skills: Chemistry

Located in `src/microgrowagents/skills/core/chemistry/`

#### **calculate-chemistry** (`calculate_chemistry.py`)
- **Agent:** ChemistryAgent
- **Purpose:** Calculate media chemical properties
- **Returns:** Osmolarity, ionic strength, pH estimate, precipitation warnings

#### **analyze-electron-balance** (`analyze_electron_balance.py`)
- **Agent:** ChemistryAgent
- **Purpose:** Check electron donor/acceptor balance
- **Returns:** Redox balance, electron equivalents

#### **predict-concentration** (`predict_concentration.py`)
- **Agent:** GenMediaConcAgent
- **Purpose:** Predict optimal ingredient concentrations
- **Returns:** Concentration ranges (min, max, optimal)

### Core Skills: Knowledge

Located in `src/microgrowagents/skills/core/knowledge/`

#### **query-knowledge-graph** (`query_knowledge_graph.py`)
- **Agent:** KGReasoningAgent
- **Purpose:** Query KG-Microbe for organism/media relationships
- **Returns:** Organism requirements, media recommendations, literature links

#### **query-database** (`query_database.py`)
- **Agent:** SQLAgent
- **Purpose:** Query DuckDB ingredient database
- **Returns:** Ingredient properties, concentration ranges

#### **search-mediadive** (`search_mediadive.py`)
- **Agent:** MediaMatchAgent
- **Purpose:** Search MediaDive for existing media
- **Returns:** Matching media formulations, literature citations

#### **sheet-query** (`sheet_query.py`)
- **Agent:** SheetQueryAgent
- **Purpose:** Query MP medium ingredient CSV
- **Returns:** Ingredient properties, DOI citations

### Design Skills: Media

Located in `src/microgrowagents/skills/design/media/`

#### **recommend-media** (`recommend_media.py`)
- **Workflow:** Quick media recommendation from database
- **Agents:** MediaMatchAgent + GenMediaConcAgent
- **Purpose:** Fast media selection for known organisms
- **Returns:** Top 3-5 media formulations with evidence

#### **recommend-media-quick** (`recommend_media_quick.py`)
- **Purpose:** Simplified quick recommendation (single-agent)
- **Agent:** MediaMatchAgent only
- **Returns:** Existing media matches

#### **recommend-media-comprehensive** (see Workflows section)

#### **find-alternates** (`find_alternates.py`)
- **Agent:** AlternateIngredientAgent
- **Purpose:** Find ingredient substitutions
- **Returns:** Alternative ingredients ranked by similarity/compatibility

#### `optimize_growth_conditions()` — a helper function, not a registered skill
- **File:** `optimize_growth_conditions.py` (a plain function; no `BaseSkill` subclass, so it
  is not in the registry and not in the 43)
- **Agent:** EnsembleOptimizationAgent
- **Purpose:** Optimize media composition for maximum growth
- **Returns:** Optimized formulation, predicted OD600

### Design Skills: DoE (Design of Experiments)

Located in `src/microgrowagents/skills/design/doe/`

#### **design-maxpro-optblock** (`design_maxpro_optblock.py`)
- **Agent:** MaxProOptBlockAgent
- **Purpose:** Generate optimal experimental designs
- **Parameters:** `n_samples`, `factors_json`, `n_blocks` (plates)
- **Returns:** Design matrix (CSV), quality metrics (MaxPro, D-optimality)
- **Superior to:** Traditional Latin Hypercube Sampling
- **Example:**
  ```python
  skill = DesignMaxProOptBlockSkill()
  result = skill.run(
      n_samples=96,
      factors_json='[{"name":"pH","min":6,"max":8}, ...]',
      n_blocks=4
  )
  ```

### Design Skills: Validation

Located in `src/microgrowagents/skills/design/validation/`

#### **validate-media** (`validate_media.py`)
- **Agent:** ChemistryAgent
- **Purpose:** Validate media formulation constraints
- **Checks:** Osmolarity (<900 mM), pH range (5-9), precipitation, C:N ratio (1.5-120)
- **Returns:** Validation report, warnings, suggestions

#### **classify-role** (`classify_role.py`)
- **Agent:** MediaRoleAgent
- **Purpose:** Classify ingredient metabolic role
- **Returns:** Role category (carbon, nitrogen, phosphate, sulfur, cofactor, trace, buffer)

#### **validate-formulation-comprehensive** (`validate_formulation_comprehensive.py`)
- **Agents:** MediaRoleAgent + ChemistryAgent + MetabolicSourceAgent
- **Purpose:** Comprehensive formulation validation
- **Checks:** All roles covered, chemistry valid, sources compatible
- **Returns:** Detailed validation report

### Analysis Skills: Statistical

Located in `src/microgrowagents/skills/analysis/statistical/`

#### **analyze-sensitivity** (`analyze_sensitivity.py`)
- **Agent:** SensitivityAnalysisAgent
- **Purpose:** Sobol sensitivity analysis on experimental data
- **Returns:** Sobol indices (ST, S1), ingredient rankings, tornado plot

#### **analyze-ingredient-cooccurrence** (`analyze_cooccurrence.py`)
- **Agent:** IngredientCooccurrenceAgent
- **Purpose:** Analyze ingredient co-occurrence in media database
- **Returns:** Cooccurrence matrix, frequent pairs, network visualization

#### **recommend-next-design** (`recommend_next_design.py`)
- **Agent:** EnsembleOptimizationAgent
- **Purpose:** Suggest next experimental design based on current data
- **Method:** Bayesian optimization with Expected Improvement
- **Returns:** Top 20 suggested conditions, EI scores, predicted responses

### Analysis Skills: Metabolic Modeling

Located in `src/microgrowagents/skills/analysis/`

#### **fba-gene-knockout-lanthanophore** (`fba_gene_deletion_lanthanophore.py`)
- **Purpose:** FBA single-gene deletion screen for knockouts that raise carbon flux toward
  lanthanophore (methylolanthanin) biosynthesis in *M. extorquens* AM1
- **Returns:** Ranked knockout candidates with flux deltas
- *Registered skill that this catalog had never listed (#721).*

### Analysis Skills: Experimental

Located in `src/microgrowagents/skills/analysis/experimental/`

#### **interpret-experimental-results** (`interpret_experimental_results.py`)
- **Purpose:** Generate evidence-based interpretation of experimental data
- **Inputs:** Replicate statistics TSV, cluster assignments, clustering plots
- **Outputs:**
  1. `INTERPRETATION_REPORT.md` - Comprehensive biological interpretation
  2. `INTERPRETATION_EVIDENCE.md` - Data snippets and citations
  3. `INTERPRETATION_REPORT_evidence.md` - Report with inline citations
  4. `interpretation_metadata.json` - Provenance tracking
- **Use Cases:** Experimental analysis, biological interpretation, publication

### Analysis Skills: Visualization

#### plot — a Claude Code skill, not a registry skill
- **Population:** a Markdown skill under `.claude/skills/`, a different population from
  the Python `BaseSkill` registry this catalog counts (#721); not in the 43
- **Purpose:** Generate publication-quality plots from data files using natural language
- **Location:** `.claude/skills/plot/SKILL.md`
- **Script:** `scripts/microgrow-plot.py`
- **Usage:** `/plot data.csv "scatter plot of x vs y"`
- **Features:**
  - Natural language plot descriptions
  - 11 plot types: bar, scatter, line, box, violin, heatmap, histogram, KDE, count, strip, swarm
  - Journal style presets: nature, science, minimal, dark
  - Multiple output formats: PNG, PDF, SVG
  - Publication quality: 300 DPI default (configurable to 600)
  - Automatic parameter inference from data
- **Examples:**
  ```bash
  /plot outputs/replicate_statistics_absolute.tsv "scatter plot of OD600 vs Neodymium"
  /plot outputs/processed_data.csv "heatmap showing correlation between all ingredients"
  /plot data.tsv "box plot" --x category --y growth --style nature --dpi 600
  ```
- **Dependencies:** matplotlib, seaborn, pandas, numpy

Additional visualization functions are in analysis scripts (see Scripts section).

### Development Skills

Located in `src/microgrowagents/skills/development/`

These skills support development workflows:

#### **test-driven-development** (`test_driven_development.py`)
- **Purpose:** TDD workflow guidance
- **Phases:** Write test → Run test (expect fail) → Write code → Run test (expect pass)

#### **code-review** (`code_review.py`)
- **Purpose:** Code review checklist
- **Checks:** Tests, docstrings, type hints, error handling

#### **systematic-debugging** (`systematic_debugging.py`)
- **Purpose:** Debugging workflow
- **Steps:** Reproduce → Isolate → Hypothesize → Test → Fix → Verify

#### **verification-before-completion** (`verification_before_completion.py`)
- **Purpose:** Final verification checklist
- **Checks:** Tests pass, docs updated, no regressions

### Meta Skills

Located in `src/microgrowagents/skills/meta/`

Skills for managing skills:

#### **create-skill** (`create_skill.py`)
- **Purpose:** Generate new skill scaffold
- **Outputs:** Skill file, test file, documentation

#### **document-skill** (`document_skill.py`)
- **Purpose:** Generate skill documentation
- **Outputs:** Markdown docs with examples

#### **test-skill** (`test_skill.py`)
- **Purpose:** Run skill tests
- **Outputs:** Test results, coverage report

#### **validate-skill** (`validate_skill.py`)
- **Purpose:** Validate skill structure and metadata
- **Checks:** Required methods, parameter types, docstrings

#### **validate-linkml** (`validate_linkml.py`)
- **Purpose:** Validate YAML against LinkML schema
- **Schemas:** `mp_plus_schema.yaml`, `experimental_analysis_outputs_schema.yaml`
- **Use Cases:** Schema validation, v14 recommendations validation

#### **review-schema** (`review_schema.py`)
- **Purpose:** Audit LinkML schemas for usage gaps and manual reimplementations
- **Outputs:** Schema-usage report
- *Registered skill that this catalog had never listed (#721).*

### Workflow Skills

Located in `src/microgrowagents/skills/workflows/`

Multi-agent orchestrations:

#### **recommend-media-comprehensive** (`recommend_media_comprehensive.py`)
- **Orchestrates:** 6 agents in sequence
  1. KGReasoningAgent - Query organism requirements
  2. MediaRoleAgent - Ensure essential roles covered
  3. GenMediaConcAgent - Predict concentrations
  4. ChemistryAgent - Validate compatibility
  5. LiteratureAgent - Find evidence
  6. AlternateIngredientAgent - Suggest alternatives
- **Purpose:** Comprehensive de novo media design
- **Returns:** Complete formulation with evidence, chemistry notes, alternatives
- **vs recommend-media:** Comprehensive = full orchestration, Quick = database lookup

#### **optimize-medium** (`optimize_medium.py`)
- **Orchestrates:** MediaFormulationAgent + EnsembleOptimizationAgent
- **Purpose:** Design + optimize media in one workflow
- **Returns:** Optimized formulation, predicted performance

#### **ingredient-report** (`ingredient_report.py`)
- **Orchestrates:** Multiple agents for ingredient deep dive
- **Purpose:** Generate comprehensive ingredient report
- **Returns:** Markdown report with properties, evidence, usage patterns

### Utility Skills

Located in `src/microgrowagents/skills/utilities/`

#### **initialize-database** (`initialize_database.py`)
- **Purpose:** Initialize DuckDB from CSV
- **Creates:** Tables for ingredients, media, organisms, literature

#### **export-results** (`export_results.py`)
- **Purpose:** Export analysis results to various formats
- **Formats:** CSV, TSV, JSON, YAML, Excel

#### **validate-ingredient** (`validate_ingredient.py`)
- **Purpose:** Validate ingredient data quality
- **Checks:** Required fields, DOI validity, concentration ranges

### Executor Skills

Located in `src/microgrowagents/skills/executors/`

#### `ParallelSkillExecutor` — an executor class, not a registry skill
- **File:** `parallel_executor.py` (runs registered skills; is not one, so not in the 43)
- **Purpose:** Execute multiple skills in parallel
- **Use Cases:** Batch analysis, multi-organism predictions

---

## Analysis Scripts and Tools

Located in `scripts/`

### Experimental Analysis Pipeline

#### **run_dual_analysis.py**
- **Purpose:** Orchestrate complete experimental analysis pipeline
- **Modes:** Absolute (raw OD600) + Relative (fold-change vs baseline)
- **Steps:**
  1. `analyze_plate_replicates.py` - Replicate statistics
  2. `cluster_heatmap_replicates.py` - Hierarchical clustering
  3. `visualize_plate_data.py` - Plots (growth curves, PCA, heatmaps)
  4. `analyze_response_surfaces.py` - GP response surfaces, Pareto frontier
  5. `generate_optimization_report.py` - Bayesian optimization, Sobol sensitivity
  6. `recommend_v14_design.py` - Auto-generate v14 recommendations
- **Command:** `just analyze-experimental <DATA_DIR>`
- **Outputs:** 16 files (absolute) + 16 files (relative) + clustering + optimization + v14 YAML

#### **analyze_plate_replicates.py**
- **Purpose:** Compute replicate statistics (mean, std, CV, SEM)
- **Inputs:** Plate reader data (CSV/TSV with OD600 columns)
- **Outputs:**
  - `control_statistics.tsv` - Baseline control stats
  - `processed_data_{mode}.tsv` - Per-well processed data
  - `replicate_statistics_{mode}.tsv` - Per-condition summary stats
- **Handles:** Missing data, technical replicates; a z-score outlier *flag* (3 SD from the
  replicate mean) whose removal switch defaults off and is never enabled in the pipeline (#719)

#### **cluster_heatmap_replicates.py**
- **Purpose:** Hierarchical clustering of experimental conditions
- **Method:** Ward linkage on Euclidean distances
- **Outputs:**
  - `clustered_heatmap_{measurement}.pdf/png` - Clustered heatmap
  - `cluster_assignments_{measurement}.csv` - Cluster IDs per condition
  - `cluster_descriptions_{measurement}.txt` - Cluster summaries
  - `cluster_summary_{measurement}.pdf` - Cluster profiles
- **Use Cases:** Pattern identification, condition grouping

#### **visualize_plate_data.py**
- **Purpose:** Generate publication-quality plots
- **Plots:**
  1. Growth curves (time series)
  2. Dose-response curves (ingredient vs OD600)
  3. Heatmaps (conditions × measurements)
  4. PCA ingredient space (2D/3D projections)
  5. Replicate variability (CV distributions)
  6. Summary statistics (bar charts)
- **Formats:** PDF (vector) + PNG (raster) at 300 DPI

#### **analyze_response_surfaces.py**
- **Purpose:** Fit Gaussian Process response surfaces
- **Models:** GP with RBF kernel + StandardScaler
- **Features:**
  - Single-measurement surfaces (e.g., OD600)
  - Joint multi-objective analysis (OD600 + Nd_uM)
  - Pareto frontier (experimental data only - predicted Pareto in optimization report)
- **Outputs:**
  - `surface_predictions_{measurement}_{mode}.csv` - Predictions over grid
  - `surface_3d_{measurement}_{mode}.pdf/png` - 3D surface plots
  - `pareto_frontier_{mode}.csv` - Pareto-optimal conditions
  - `pareto_frontier_{mode}.pdf/png` - Pareto plot
  - `optimization_report_{mode}.txt` - Model parameters

#### **generate_optimization_report.py** ⭐
- **Purpose:** Comprehensive optimization inference for v14 design
- **Methods:**
  1. **Pareto Frontier on GP Surface** - 10,000-point grid predictions, non-dominated sorting
  2. **Bayesian Optimization** - Expected Improvement, top 20 suggestions
  3. **Sobol Sensitivity Analysis** - Variance decomposition, ingredient ranking
  4. **Boundary Effect Detection** - Identify ingredients at design space limits
  5. **Uncertainty Quantification** - GP std, high-uncertainty regions
- **Outputs:**
  - `OPTIMIZATION_REPORT_{mode}.md` - 6-section report
  - `pareto_experimental_{mode}.csv` - Experimental Pareto
  - `pareto_predicted_{mode}.csv` - GP surface Pareto (NOVEL OPTIMA)
  - `next_experiments_bayesian_{mode}.csv` - BO suggestions
  - `sensitivity_sobol_{mode}.csv` - Sobol indices
  - `boundary_effects_{mode}.csv` - Boundary flags
  - 4 plot types (PDF + PNG): pareto_comparison, acquisition_surface, sensitivity_tornado, uncertainty_heatmap
- **See:** `docs/OPTIMIZATION_GUIDE.md` for detailed usage

#### **recommend_v14_design.py** ⭐
- **Purpose:** Auto-generate v14 design recommendations from optimization report
- **Inputs:** Optimization report CSVs
- **Logic:**
  - **EXPAND_UPPER/LOWER:** 50% increase/decrease if Pareto at boundary
  - **CONTRACT:** Narrow to ±20% median if Sobol < 0.05
  - **SHIFT:** Recenter on Pareto median if interior optimum
  - **MAINTAIN:** Otherwise
- **Priority Scoring:** 0.5×Sobol_ST + 0.3×(1-EI_rank/20) + 0.2×boundary_flag
- **Outputs:**
  - `recommendations_v14.yaml` - LinkML-validated recommendations
  - `v14_factor_recommendations.csv` - Tabular summary
  - `v14_generation_provenance.json` - Decision log
- **Validation:** Automatic LinkML validation against `mp_plus_schema.yaml` v1.4

#### **validate_analysis_outputs.py**
- **Purpose:** Validate experimental analysis outputs against schema
- **Schema:** `src/microgrowagents/schema/experimental_analysis_outputs_schema.yaml`
- **Checks:** All expected files present (analysis + clustering + optimization)
- **Command:** `just validate-experimental <SOURCE_DATA_ID>`

### Response Surface & Optimization Tools

#### **model_growth_response.py**
- **Purpose:** Fit response surface models (GP, Polynomial, RF)
- **Methods:** Cross-validation, hyperparameter tuning
- **Outputs:** Pickled models, performance metrics

#### **suggest_next_experiments.py**
- **Purpose:** Bayesian optimization for next experiments
- **Acquisition:** Expected Improvement (EI)
- **Constraints:** Osmolarity (<900), C:N ratio (1.5-120)
- **Outputs:** Top N suggestions with EI scores

#### **analyze_response_surfaces.py**
- **Purpose:** Response surface analysis (see above in Experimental Pipeline)

### DOI & Citation Tools

Located in `scripts/doi_validation/`, `scripts/doi_corrections/`, `scripts/pdf_downloads/`

See `STATUS.md` for complete DOI workflow documentation.

#### Key Scripts:
- `validate_failed_dois.py` - Check DOI HTTP resolution
- `find_correct_dois.py` - Research correct DOIs
- `apply_doi_corrections.py` - Apply validated corrections
- `download_all_pdfs_automated.py` - Batch PDF download
- `retry_failed_dois_with_fallbackpdf.py` - Use fallback services

### Schema & Enrichment Tools

Located in `scripts/enrichment/`, `scripts/schema/`

- `enrich_ingredient_effects.py` - Enrich metabolic role, regulatory effects
- `add_role_columns.py` - Add organism context columns
- `migrate_schema.py` - Schema version migrations

### Validation & Testing

- `validate_linkml_cli.py` - CLI for LinkML validation
- `validate_analysis_outputs.py` - Pipeline output validation
- Test files in `tests/` (unit tests, integration tests)

---

## Sequential Agent Interactions

### Type 1: Linear Pipelines

**Example 1: Evidence Extraction Pipeline**

```
EvidenceExtractionOrchestrator
    ↓
1. DOIMappingService.map_doi_to_markdown()
    ↓ (DOI → markdown file path)
2. OrganismExtractor.extract_organisms()
    ↓ (markdown → organism names)
3. EvidenceSnippetExtractor.extract_snippets()
    ↓ (markdown → property evidence)
4. CSV update (populate columns)
    ↓
RESULT: Enriched ingredient properties CSV
```

**Example 2: Experimental Analysis Pipeline**

```
run_dual_analysis.py (orchestrator)
    ↓
Step 1: analyze_plate_replicates.py
    ↓ (raw data → statistics)
Step 2: cluster_heatmap_replicates.py
    ↓ (statistics → clusters)
Step 3: visualize_plate_data.py
    ↓ (statistics + clusters → plots)
Step 4: analyze_response_surfaces.py
    ↓ (statistics → GP models + Pareto)
Step 5: generate_optimization_report.py
    ↓ (GP models → Sobol + BO + boundaries)
Step 6: recommend_v14_design.py
    ↓ (optimization report → v14 YAML)
RESULT: Complete experimental analysis + v14 recommendations
```

### Type 2: Branching Workflows

**Example: Comprehensive Media Recommendation**

```
RecommendMediaComprehensiveWorkflow
    ↓
MediaFormulationAgent.design_medium()
    ├─→ KGReasoningAgent.query_organism()
    │       ↓ (organism → requirements)
    ├─→ MediaRoleAgent.classify_roles()
    │       ↓ (ingredients → role coverage)
    ├─→ GenMediaConcAgent.predict_concentrations()
    │       ↓ (ingredients → ranges)
    ├─→ ChemistryAgent.validate_compatibility()
    │       ↓ (formulation → chemistry check)
    ├─→ LiteratureAgent.find_evidence()
    │       ↓ (ingredients → citations)
    └─→ AlternateIngredientAgent.find_alternatives()
            ↓ (ingredients → substitutes)
            ↓
    MERGE results → comprehensive formulation
```

### Type 3: Iterative Loops

**Example: Optimization Loop**

```
INITIAL: v10 experimental data
    ↓
1. analyze_response_surfaces.py → GP models
    ↓
2. generate_optimization_report.py → Sobol + BO
    ↓
3. recommend_v14_design.py → v14 factor ranges
    ↓
4. design_maxpro_optblock.py → v14 experimental design
    ↓
5. Run v14 experiments → NEW DATA
    ↓
6. REPEAT: fit new GP models with v14 data
    ↓
    → v15 recommendations
```

### Type 4: Ensemble Aggregation

**Example: Growth Prediction Ensemble**

```
PredictGrowthHybridSkill
    ├─→ GEMsemblerAgent.predict_growth() → FBA prediction
    ├─→ GrowthCodonAgent.predict_from_cub() → Codon bias prediction
    └─→ GapMindAgent.check_auxotrophy() → Pathway completeness
            ↓
    ReconcileAgent.reconcile_predictions()
            ↓ (weighted average by confidence)
    RESULT: Ensemble growth prediction
```

**Example: Response Surface Ensemble**

```
EnsembleOptimizationAgent
    ├─→ GaussianProcessRegressor (GP)
    ├─→ PolynomialRegressor (Poly)
    └─→ RandomForestRegressor (RF)
            ↓
    fit_ensemble() → weighted predictions
            ↓ (weights by cross-validation R²)
    suggest_next_experiments() → Bayesian optimization on ensemble mean
            ↓
    RESULT: Top 20 suggestions with uncertainty
```

### Type 5: Validation Cascades

**Example: Formulation Validation**

```
ValidateFormulationComprehensiveSkill
    ↓
1. MediaRoleAgent.check_completeness()
    ├─ Carbon source? ✓/✗
    ├─ Nitrogen source? ✓/✗
    ├─ Phosphate source? ✓/✗
    └─ All essential roles? ✓/✗
        ↓ (if ✗, FAIL with suggestions)
2. ChemistryAgent.validate_compatibility()
    ├─ Osmolarity < 900? ✓/✗
    ├─ pH in range 5-9? ✓/✗
    ├─ Precipitation risk? ✓/✗
    └─ C:N ratio 1.5-120? ✓/✗
        ↓ (if ✗, FAIL with warnings)
3. MetabolicSourceAgent.check_utilization()
    ├─ Organism can use C source? ✓/✗
    └─ Organism can use N source? ✓/✗
        ↓
    RESULT: Validation report (PASS/FAIL with details)
```

---

## Pipelines and Workflows

### Main Pipeline: Experimental Analysis (Dual-Mode)

**Command:** `just analyze-experimental <DATA_DIR>`

**Directory Convention:**
```
Input:  data/experimental/plate_designs_v10_maxprooptblock_long__results/
Output: outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_{absolute,relative}/
```

**Workflow:**

```
┌─────────────────────────────────────────────────────────────────┐
│  Step 1: Replicate Statistics (analyze_plate_replicates.py)   │
│  - Compute mean, std, CV, SEM per condition                    │
│  - Handle missing data, outliers                               │
│  - Separate control baseline from variations                   │
├─────────────────────────────────────────────────────────────────┤
│  Step 2: Clustering (cluster_heatmap_replicates.py)            │
│  - Hierarchical clustering (Ward linkage)                      │
│  - Assign cluster IDs                                          │
│  - Generate cluster descriptions                               │
├─────────────────────────────────────────────────────────────────┤
│  Step 3: Visualization (visualize_plate_data.py)               │
│  - Growth curves, dose-response, heatmaps                      │
│  - PCA ingredient space                                        │
│  - Replicate variability plots                                 │
├─────────────────────────────────────────────────────────────────┤
│  Step 4: Response Surfaces (analyze_response_surfaces.py)      │
│  - Fit GP models to OD600, Nd_uM                               │
│  - Predict over design space                                   │
│  - Pareto frontier (experimental data)                         │
│  - 3D surface plots, contour maps                              │
├─────────────────────────────────────────────────────────────────┤
│  Step 5: Optimization Report (generate_optimization_report.py) │
│  - Pareto frontier on GP surface (NOVEL OPTIMA)                │
│  - Bayesian optimization (EI acquisition)                      │
│  - Sobol sensitivity analysis                                  │
│  - Boundary effect detection                                   │
│  - Uncertainty quantification                                  │
├─────────────────────────────────────────────────────────────────┤
│  Step 6: v14 Recommendations (recommend_v14_design.py)         │
│  - Auto-generate factor range adjustments                      │
│  - Priority ranking (Sobol + EI + boundary)                    │
│  - LinkML validation                                           │
│  - Export YAML + CSV + provenance JSON                         │
└─────────────────────────────────────────────────────────────────┘
```

**Outputs:** 38 files total
- 16 files (absolute mode): 3 TSV + 10 plots + 3 response surface files
- 16 files (relative mode): 3 TSV + 10 plots + 3 response surface files
- 5 files (clustering): 2 plots + 2 data files + 1 description
- 8 files (optimization absolute): 1 report + 6 CSVs + 8 plots
- 3 files (v14 recommendations): 1 YAML + 1 CSV + 1 JSON

### Workflow: Media Design (Comprehensive)

**Command:** Use `recommend-media-comprehensive` skill

```
┌─────────────────────────────────────────────────────────────────┐
│  Input: Organism name, growth conditions                       │
├─────────────────────────────────────────────────────────────────┤
│  Stage 1: Knowledge Gathering                                  │
│  - KGReasoningAgent → Query KG-Microbe                         │
│  - LiteratureAgent → Search PubMed                             │
├─────────────────────────────────────────────────────────────────┤
│  Stage 2: Initial Formulation                                  │
│  - MediaRoleAgent → Identify required roles                    │
│  - GenMediaConcAgent → Predict concentrations                  │
├─────────────────────────────────────────────────────────────────┤
│  Stage 3: Validation & Refinement                              │
│  - ChemistryAgent → Check compatibility                        │
│  - MediaRoleAgent → Verify completeness                        │
├─────────────────────────────────────────────────────────────────┤
│  Stage 4: Enhancement                                          │
│  - AlternateIngredientAgent → Suggest alternatives             │
│  - CofactorMediaAgent → Optimize cofactors                     │
├─────────────────────────────────────────────────────────────────┤
│  Output: Markdown report with formulation + evidence           │
└─────────────────────────────────────────────────────────────────┘
```

### Workflow: DoE Generation

**Command:** `just design-maxpro <FACTORS_CSV> <N_SAMPLES> <N_PLATES>`

```
┌─────────────────────────────────────────────────────────────────┐
│  Input: Factor definitions (name, min, max, type)             │
├─────────────────────────────────────────────────────────────────┤
│  Stage 1: MaxPro Optimal Design                                │
│  - MaxProOptBlockAgent.generate_design()                       │
│  - Latin Hypercube initialization                              │
│  - MaxPro optimization (1000 iterations)                       │
├─────────────────────────────────────────────────────────────────┤
│  Stage 2: Blocking Optimization                                │
│  - Assign samples to plates (blocks)                           │
│  - Minimize blocking effects                                   │
├─────────────────────────────────────────────────────────────────┤
│  Stage 3: Quality Evaluation                                   │
│  - Compute MaxPro criterion                                    │
│  - Compute D-optimality                                        │
│  - Check space-filling properties                              │
├─────────────────────────────────────────────────────────────────┤
│  Output: Design CSV + quality report                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## Usage Examples

### Example 1: Complete Experimental Analysis

```bash
# Run full dual-mode pipeline (absolute + relative)
just analyze-experimental data/experimental/plate_designs_v10_maxprooptblock_long__results

# Results in:
# - outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/
#   - control_statistics.tsv
#   - processed_data_absolute.tsv
#   - replicate_statistics_absolute.tsv
#   - 10 plots (growth curves, PCA, heatmaps, etc.)
#   - response_surfaces/ (GP models, Pareto frontier)
#   - optimization/ (OPTIMIZATION_REPORT, Sobol, BO, plots)
# - outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_relative/
#   - [same structure for relative mode]
# - outputs/recommendations/
#   - recommendations_v14.yaml (LinkML-validated)
#   - v14_factor_recommendations.csv
#   - v14_generation_provenance.json
```

### Example 2: Interpret Optimization Report

```bash
# Read optimization report
cat outputs/.../optimization/OPTIMIZATION_REPORT_absolute.md

# Section 1: Executive Summary
# - Best experimental condition: OD600=1.234
# - Best predicted condition (GP surface): OD600=1.456 (NOVEL)

# Section 2: Pareto Frontier
# - 12 experimental Pareto points
# - 23 predicted Pareto points (not in experimental data)

# Section 3: Bayesian Optimization
# - Top 20 next experiments ranked by Expected Improvement
# - EI scores: 0.0076, 0.0059, 0.0053, ...

# Section 4: Sensitivity Analysis (Sobol) — round-1 v10 values (#501;
#   round-2 differs in kind: Phosphate ST=0.653, PQQ ST=0.060)
# - (NH4)2SO4_mM: ST=0.521 (HIGH IMPACT)
# - Succinate_mM: ST=0.380 (HIGH IMPACT)
# - Total_Phosphate_mM: ST=0.326 (HIGH IMPACT)
# - PQQ: ST=0.244 (LOW IMPACT)

# Section 5: Boundary Effects
# - Succinate_mM at UPPER boundary → EXPAND_UPPER recommended
# - Total_Phosphate_mM at LOWER boundary → EXPAND_LOWER recommended

# Section 6: Uncertainty
# - Mean GP std: 0.179
# - High-uncertainty regions: 99.9% (explore more!)
```

### Example 3: Use v14 Recommendations

```bash
# Review v14 recommendations
cat outputs/recommendations/recommendations_v14.yaml

# Example recommendation:
# - ingredient: (NH4)2SO4_mM_first
#   current_range: [1.90, 28.45]
#   recommended_range: [1.90, 42.67]  # 50% increase
#   adjustment_type: EXPAND_UPPER
#   sobol_index: 0.520
#   boundary_effect: UPPER
#   priority: HIGH
#   rationale: "High impact (ST=0.52) + at upper boundary"

# Use recommendations to generate v14 MaxPro design
python scripts/design_maxpro_optblock.py \
    --factors-from-yaml outputs/recommendations/recommendations_v14.yaml \
    --n-samples 96 \
    --n-blocks 4 \
    --output-dir data/designs/v14/
```

### Example 4: Design Media for New Organism

```python
from microgrowagents.skills.workflows import RecommendMediaComprehensiveWorkflow

# Initialize workflow
workflow = RecommendMediaComprehensiveWorkflow(
    db_path="data/processed/microgrow.duckdb"
)

# Design media
result = workflow.run(
    query="Design growth medium for Methylococcus capsulatus",
    organism="Methylococcus capsulatus",
    temperature=37.0,
    pH=7.0,
    output_format="markdown"
)

# Result includes:
# - Complete ingredient list with concentrations
# - Evidence from KG-Microbe and literature
# - Chemistry validation (osmolarity, pH, precipitation)
# - Alternative ingredients
# - Confidence scores

print(result["formulation"])
```

### Example 5: Predict Growth with Ensemble

```python
from microgrowagents.skills.core.modeling import PredictGrowthHybridSkill

# Initialize hybrid prediction skill
skill = PredictGrowthHybridSkill(db_path="data/processed/microgrow.duckdb")

# Predict growth
result = skill.run(
    organism="Methylorubrum extorquens AM1",
    media_composition={
        "Methanol_mM": 50.0,
        "NH4_2SO4_mM": 10.0,
        "Total_Phosphate_mM": 40.0,
        "Succinate_mM": 20.0,
        "PQQ_uM": 3.0,
        "CoCl2_uM": 20.0,
        # ... other ingredients
    }
)

# Result includes:
# - Ensemble growth prediction (FBA + Codon + GAPMind)
# - Individual model predictions
# - Confidence scores
# - Limiting nutrients
# - Auxotrophy warnings

print(f"Predicted OD600: {result['predicted_od600']:.3f}")
print(f"Confidence: {result['confidence']:.1%}")
print(f"Limiting: {result['limiting_nutrients']}")
```

### Example 6: Sequential Agent Workflow - Evidence Extraction

```python
from microgrowagents.agents.evidence_extraction_orchestrator import EvidenceExtractionOrchestrator
from pathlib import Path

# Initialize orchestrator
orchestrator = EvidenceExtractionOrchestrator(
    csv_path=Path("data/raw/mp_medium_ingredient_properties.csv"),
    pdf_dir=Path("data/pdfs"),
    abstract_dir=Path("data/abstracts")
)

# Run extraction (dry-run first to validate)
result = orchestrator.run(
    dry_run=True,  # Don't modify CSV
    sample_size=5  # Test on 5 ingredients
)

print(f"Organisms extracted: {result['organisms_extracted']}")
print(f"Evidence snippets: {result['evidence_snippets_extracted']}")
print(f"Validation errors: {len(result['validation_errors'])}")

# If validation passes, run actual extraction
if len(result['validation_errors']) == 0:
    result = orchestrator.run(
        dry_run=False,
        sample_size=None  # Process all ingredients
    )
```

---

## Quick Reference Tables

### Agents by Function

| Function | Agents | Use Cases |
|----------|--------|-----------|
| **Knowledge** | KGReasoningAgent, LiteratureAgent, SQLAgent, SheetQueryAgent | Organism requirements, evidence gathering, database queries |
| **Modeling** | GEMsemblerAgent, GapMindAgent, GenomeFunctionAgent, TransporterAgent | Growth prediction, auxotrophy detection, pathway analysis |
| **Chemistry** | ChemistryAgent, MediaPhCalculator | Osmolarity, pH, precipitation, compatibility |
| **Analysis** | SensitivityAnalysisAgent, EnsembleOptimizationAgent | Sobol sensitivity, Bayesian optimization, ensemble predictions |
| **Media Design** | MediaFormulationAgent, AlternateIngredientAgent, GenMediaConcAgent, MediaRoleAgent | Formulation, concentration prediction, alternative ingredients |
| **DoE** | MaxProOptBlockAgent | Optimal experimental designs, blocked designs |
| **Evidence** | PDFEvidenceExtractor, EvidenceExtractionOrchestrator, IngredientEffectsEnrichmentAgent | Evidence extraction, database enrichment |
| **Organism-Specific** | LanthanideGenesAgent, GrowthCodonAgent, AnalogyReasoningAgent | Methylotrophs, codon bias, cross-organism inference |

### Skills by Workflow Stage

| Stage | Skills | Outputs |
|-------|--------|---------|
| **Design** | recommend-media, recommend-media-comprehensive, find-alternates, design-maxpro-optblock | Media formulations, DoE matrices |
| **Validation** | validate-media, validate-formulation-comprehensive, classify-role, check-carbon-sources | Validation reports, warnings |
| **Analysis** | analyze-sensitivity, recommend-next-design, interpret-experimental-results | Sobol indices, BO suggestions, biological interpretation |
| **Modeling** | predict-growth, predict-growth-hybrid, analyze-gaps, analyze-cofactors | Growth predictions, auxotrophies, cofactor requirements |
| **Optimization** | optimize-growth-conditions, generate-optimization-report, recommend-v14-design | Optimized formulations, v14 recommendations |

### Scripts by Category

| Category | Scripts | Purpose |
|----------|---------|---------|
| **Pipeline** | run_dual_analysis.py | Orchestrate experimental analysis |
| **Statistics** | analyze_plate_replicates.py, cluster_heatmap_replicates.py | Replicate stats, clustering |
| **Visualization** | visualize_plate_data.py | Publication plots |
| **Response Surfaces** | analyze_response_surfaces.py, model_growth_response.py | GP fitting, surface plots |
| **Optimization** | generate_optimization_report.py, suggest_next_experiments.py | Sobol, BO, Pareto |
| **Recommendations** | recommend_v14_design.py | Auto-generate v14 YAML |
| **Validation** | validate_analysis_outputs.py, validate_linkml_cli.py | Output schema validation |
| **DOI/Citations** | validate_failed_dois.py, download_all_pdfs_automated.py | DOI validation, PDF download |

---

## Documentation Index

- **This File:** Complete agent/skill/tool reference
- **CLAUDE.md:** Project instructions, quick start commands
- **STATUS.md:** Current project status, metrics, DOI coverage
- **COFACTOR_REFERENCE.md:** Complete cofactor reference with TSV files
- **OPTIMIZATION_GUIDE.md:** Detailed optimization system guide
- **OPTIMIZATION_QUICK_REFERENCE.md:** Quick command reference for optimization
- **notes/:** Research notes, DOI corrections, session summaries
- **tests/:** Test files with usage examples (doctest format)

## Cofactor Reference

Complete cofactor information available in TSV format:
- `data/references/cofactors_complete.tsv` - All 60 cofactors with CHEBI IDs, EC associations, usage tracking
- `data/references/cofactors_metals.tsv` - Metal and rare earth element subset (19 cofactors including 5 lanthanides)

**Generate:** `just generate-cofactor-reference`

**See:** [COFACTOR_REFERENCE.md](COFACTOR_REFERENCE.md) for complete documentation including:
- Cofactor categories (vitamins, metals, nucleotides, energy, other)
- Ontology mappings (CHEBI, CAS-RN, PubChem)
- Usage tracking (which agents/skills use each cofactor)
- MP medium providers
- Individual lanthanide elements (La, Ce, Nd, Pr, Dy) for XoxF-MDH pathway

---

## Version History

- **v1.5** (2026-03-12): Added cofactor reference TSV files, complete cofactor documentation
- **v1.4** (2026-02-16): Added optimization report, v14 recommendations, sequential workflows
- **v1.3** (2026-02-15): Added response surface analysis, ensemble optimization
- **v1.2** (2026-02-14): Added experimental analysis pipeline, clustering
- **v1.1** (2026-02-10): Added evidence extraction, DOI validation
- **v1.0** (2026-01-10): Initial agents and skills framework

---

**For Questions or Issues:** See `CLAUDE.md` or open an issue on GitHub.

---

## Audit-Enabled Workflows

### ResearchAuditor Integration

**Purpose:** Continuous workflow monitoring, multi-scale auditing, and checkpoint-based validation for scientific reproducibility.

All agents and skills can be audit-enabled for real-time monitoring and validation:

#### Agent-Level Audit

```python
# Enable audit for any agent
agent = KGReasoningAgent(enable_audit=True, enable_provenance=True)

# Execute with expected outputs
result = agent.execute(
    query="What are Methylorubrum AM1 nutrient requirements?",
    organism="Methylorubrum extorquens AM1",
    _expected_outputs=["requirements.yaml"]  # Optional validation
)

# Check audit results
if "_audit" in result:
    print(f"Audit verdict: {result['_audit']['verdict']}")
    print(f"Session ID: {result['_audit']['session_id']}")
```

**Supported Agents:**
- All agents inheriting from `BaseAgent` support `enable_audit=True` parameter
- Audit runs automatically after successful execution
- Verdict: PASS / WARNING / FAIL

#### Skill-Level Audit

```python
# Enable audit for any skill
skill = QueryKGMicrobeSkill(enable_audit=True)

# Execute with validation
result_json = skill.run(
    output_format="json",
    query="organism requirements"
)

result = json.loads(result_json)

# Audit results included if validate_outputs=True in skill metadata
if "_audit" in result:
    print(f"Audit verdict: {result['_audit']['verdict']}")
```

**Skill Metadata for Audit:**
```python
class MyAuditedSkill(BaseSkill):
    def get_metadata(self) -> SkillMetadata:
        return SkillMetadata(
            name="my-skill",
            description="Skill with audit support",
            category="core",
            validate_outputs=True,  # Enable audit validation
            expected_outputs=["col1", "col2"],  # Expected schema
            output_schema="my_schema"  # Optional LinkML schema
        )
```

#### Workflow-Level Audit

Multi-step workflows with checkpoints:

```python
from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

workflow_id = str(uuid.uuid4())
auditor = ResearchAuditor(enable_provenance=True)

# Register workflow
auditor.workflow_monitor.register_workflow(
    workflow_id=workflow_id,
    config={
        "pipeline": "mp_plus_generation",
        "steps": 5,
        "workflow_type": "design_generation"
    }
)

# Step 1: Execute agent
kg_result = kg_agent.execute(query="...")

# Create checkpoint
checkpoint_1 = auditor.create_checkpoint(
    workflow_id=workflow_id,
    step_number=1,
    session_id=kg_result.get("session_id")
)

# Save checkpoint
auditor.checkpoint_manager.save_checkpoint(
    checkpoint_1,
    output_dir / "audits" / workflow_id
)

# Assess whether to proceed (pause/assess/apply pattern)
proceed, reason = auditor.checkpoint_manager.assess_proceed(
    checkpoint_1,
    rules={"halt_on_fail": True}
)

if not proceed:
    raise WorkflowHaltedError(f"Step 1 failed: {reason}")
```

#### Pipeline-Level Audit

End-to-end pipeline validation:

```python
# Final pipeline audit with input validation
final_audit = auditor.run(
    query="Audit complete pipeline",
    scope="pipeline",
    pipeline_id=f"my_pipeline_{workflow_id}",
    input_dir=data_dir,
    input_checksums=checksums  # SHA256 checksums
)

# Generate reports
auditor.report_generator.generate_markdown_report(
    final_audit,
    output_dir / "AUDIT_REPORT.md"
)
```

### Audit Workflows (Just Recipes)

**MP_plus v10 Generation with Audit:**
```bash
just generate-mp-plus-v10-audited
```

**Experimental Analysis with Audit:**
```bash
just analyze-experimental-audited data/experimental/v10_results
```

**Minimal Audit (faster, essential checks only):**
```bash
just analyze-experimental-audited-minimal data/experimental/v10_results
```

### Audit Output Structure

```
output_dir/
├── audits/
│   └── {workflow_id}/
│       ├── audit_report.json         # Machine-readable report
│       ├── AUDIT_REPORT.md          # Human-readable report
│       ├── input_checksums.json     # Input data validation
│       └── checkpoints/             # Per-step checkpoints
│           ├── checkpoint_001.json
│           ├── checkpoint_002.json
│           └── ...
└── {pipeline_outputs}/              # Pipeline-specific outputs
```

### Audit Scales

| Scale | Scope | When to Use | Example |
|-------|-------|-------------|---------|
| **Tool** | Single skill output | Validate file schema | Skill with `validate_outputs=True` |
| **Agent** | Single agent execution | Track agent session | Agent with `enable_audit=True` |
| **Workflow** | Multi-agent sequence | Monitor complex workflows | MP_plus generation pipeline |
| **Pipeline** | End-to-end process | Full reproducibility audit | Experimental analysis pipeline |

### Checkpoint-Based Validation

**Pause/Assess/Apply Pattern:**

1. **Pause:** Create checkpoint after each major step
2. **Assess:** Evaluate checkpoint verdict (PASS/WARNING/FAIL)
3. **Apply:** Proceed only if assessment passes

```python
# Checkpoint rules
rules = {
    "halt_on_fail": True,      # Stop on FAIL verdict
    "halt_on_warning": False,  # Continue on WARNING
    "require_human_approval": False  # Auto-proceed or manual
}

proceed, reason = auditor.checkpoint_manager.assess_proceed(
    checkpoint,
    rules=rules
)
```

### Audit Verdicts

- **PASS**: All validations successful
- **WARNING**: Minor issues detected (e.g., missing optional files)
- **FAIL**: Critical issues detected (e.g., missing required files, schema mismatch)
- **SKIP**: Audit disabled or not applicable

### Benefits

1. **Scientific Reproducibility:** Complete audit trails for all workflows
2. **Error Detection:** Catch issues early with checkpoint validation
3. **Transparency:** Human-readable reports for scientific documentation
4. **Compliance:** bbop-skills framework alignment for local-first AI systems
5. **Quality Assurance:** Automated validation of outputs and schemas

### See Also

- **ResearchAuditor Implementation:** `src/microgrowagents/agents/analysis/research_auditor.py`
- **Audit Tests:** `tests/agents/test_research_auditor.py` (26 tests)
- **Base Infrastructure:** `tests/skills/test_base_skill_audit.py`, `tests/agents/test_base_agent_audit.py`
- **Audit Report Template:** `.claude/provenance/README.md`
