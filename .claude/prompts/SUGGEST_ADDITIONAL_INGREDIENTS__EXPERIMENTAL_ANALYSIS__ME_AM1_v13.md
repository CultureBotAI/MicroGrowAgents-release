---
task: Analyze Experimental Data and Suggest Optimized Ingredients
organism: Methylorubrum extorquens AM-1
experimental_data: v10 OD600 growth results, v12 Nd depletion results
goal: Identify ingredient combinations that maximize both growth AND REE depletion
constraints: Data-driven optimization, compatible with MP medium chemistry
version: v13 (Experimental Data-Driven Discovery with Provenance Tracking)
base: MP_plus_reasoning_v9 + v10/v12 experimental analysis
new_in_v13: Dual-objective optimization (growth + REE depletion), PCA-guided discovery, cluster-based recommendations, comprehensive decision logging, skills usage tracking
dependencies: All v9 dependencies + ExperimentalInterpretationAgent, PCA analysis, hierarchical clustering
provenance: Decision log (JSON), Skills usage (TSV), v12 comparison (TSV), Complete audit trail (MD)
outputs: 15 files (11 analysis + 4 provenance)
---

# Ingredient Discovery v13: Experimental Data-Driven Optimization
# M. extorquens AM1 - Integrated Growth & REE Depletion Analysis

**Version:** v13 (Experimental Data-Driven Discovery)
**Date:** 2026-02-13
**Base:** MP_plus_reasoning_v9 + Experimental analysis pipeline
**Data Sources:**
- v10 OD600 growth data: `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_*`
- v12 Nd_uM REE depletion data: `outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_*`
- v12 agentic recommendations: `data/designs/MP_plus/MP_plus_v12_agentic/`

---

## Overview

This prompt guides analysis of **real experimental data** from high-throughput plate designs to:
1. **Identify optimal ingredient combinations** from tested conditions
2. **Discover ingredient synergies** via PCA and clustering
3. **Recommend additional ingredients** to further improve performance
4. **Suggest alternate ingredients** for underperforming components

**Key Innovation:** Integrate **both** growth (OD600) and REE depletion (Nd_uM) objectives simultaneously.

---

## Data Analysis Pipeline

### Phase 1: Load and Integrate Experimental Data

**Growth Data (v10 - OD600):**
```
outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/
├── v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv
├── v10_maxprooptblock_long__results_processed_data_absolute.tsv
└── v10_maxprooptblock_long__results_pca_measurement_space.png
```

**REE Depletion Data (v12 - Nd_uM):**
```
outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/
├── v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv
├── v10_maxprooptblock_long__results_asezuran_processed_data_absolute.tsv
└── v10_maxprooptblock_long__results_asezuran_pca_measurement_space.png
```

**Clustering Results:**
```
outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering_absolute/
└── v10_maxprooptblock_long__results_cluster_assignments_growth.csv

outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_clustering_absolute/
└── v10_maxprooptblock_long__results_asezuran_cluster_assignments_growth.csv
```

**Load Steps:**
1. Read growth statistics (OD600_t1/t2/t3_absolute_mean)
2. Read REE depletion statistics (Nd_uM_t1/t2/t3_absolute_mean)
3. Join on Condition_ID (MPOB_001 - MPOB_069)
4. Load cluster assignments for both objectives
5. Load PCA loadings for ingredient-space and measurement-space

---

### Phase 2: Identify Top Performers

**Dual-Objective Optimization:**

Define performance metrics:
- **Growth Quality:** max_OD600_absolute (higher is better)
- **REE Depletion Quality:** min_Nd_uM_absolute (lower is better, more depletion)
- **Dual Score:** Weighted combination or Pareto ranking

**Analysis Steps:**

1. **Rank by Single Objectives:**
   - Top 10 growth conditions (highest OD600)
   - Top 10 REE depletion conditions (lowest Nd_uM)

2. **Identify Pareto Front:**
   - Conditions that are non-dominated on both objectives
   - High growth AND high REE depletion

3. **Cluster Analysis:**
   - Which growth clusters correspond to best performance?
   - Which ingredient combinations cluster together?
   - Do good growers also deplete REE efficiently?

4. **Ingredient Correlation Analysis:**
   - PCA ingredient space: Which ingredients drive separation?
   - Which ingredient ranges correlate with high performance?
   - Identify synergistic combinations

**Output Table 1:** `top_performers_dual_objective_v13.tsv`

| Condition_ID | Max_OD600 | Min_Nd_uM | Dual_Score | Phosphate_mM | NH4_mM | Succinate_mM | Methanol_mM | CoCl2_uM | PQQ_nM | Growth_Cluster | REE_Cluster |
|--------------|-----------|-----------|------------|--------------|--------|--------------|-------------|----------|--------|----------------|-------------|
| MPOB_042     | 0.850     | -8.2      | 0.95       | 65.2         | 142.0  | 88.4         | 140.8       | 42.0     | 2800   | 1              | 3           |
| ...          | ...       | ...       | ...        | ...          | ...    | ...          | ...         | ...      | ...    | ...            | ...         |

---

### Phase 3: Ingredient Range Optimization

**Goal:** Identify optimal ranges for each ingredient based on experimental data.

**Analysis Method:**
1. Bin each ingredient into 5 quantiles (0-20%, 20-40%, ..., 80-100%)
2. Calculate mean performance (OD600, Nd depletion) for each bin
3. Identify optimal range (bin with best performance)
4. Test for boundary effects (peak at min/max suggests extend range)

**v10 Experimental Findings:**
- **Phosphate:** Peak at upper boundary (50 mM) → Extend to 75 mM in v13
- **Ammonium:** Peak at upper boundary (100 mM) → Extend to 150 mM in v13
- **Methanol:** Optimal ~140 mM (mid-range) → Refocus 55-225 mM in v13
- **Succinate:** Strong growth at low concentrations → Maintain 0.8-150 mM
- **CoCl2:** Broad optimal range → Maintain 0.2-100 µM
- **PQQ:** Minimal effect observed → Maintain 50-5000 nM

**Output Table 2:** `ingredient_range_optimization_v13.tsv`

| Ingredient | Current_Min | Current_Max | Optimal_Range | Peak_Location | Recommendation | Rationale |
|------------|-------------|-------------|---------------|---------------|----------------|-----------|
| Phosphate  | 0.5 mM      | 50 mM       | 40-50 mM      | Upper boundary| Extend to 75 mM| Peak at max, likely higher optimum |
| ...        | ...         | ...         | ...           | ...           | ...            | ...       |

---

### Phase 4: Synergy Discovery

**Goal:** Identify ingredient combinations that work synergistically.

**Methods:**

1. **PCA Ingredient Space Analysis:**
   - Which ingredients co-vary in high-performing conditions?
   - Ingredient loading vectors on PC1/PC2
   - Conditions with similar ingredient profiles

2. **Correlation Matrix:**
   - Pearson correlation between all ingredient pairs
   - Identify positive/negative synergies
   - Example: High phosphate + High ammonium → Better growth?

3. **Cluster-Based Discovery:**
   - Analyze ingredient composition of top-performing clusters
   - Identify common patterns across best conditions
   - Example: Cluster 3 has high methanol + low succinate

4. **Interaction Effects:**
   - Test for multiplicative effects (A × B > A + B)
   - Identify non-linear synergies
   - Example: CoCl2 × PQQ interaction for XoxF activation

**Output Table 3:** `ingredient_synergies_v13.tsv`

| Ingredient_A | Ingredient_B | Correlation | Synergy_Type | Performance_Impact | Mechanistic_Hypothesis |
|--------------|--------------|-------------|--------------|--------------------|-----------------------|
| Phosphate    | NH4          | +0.72       | Positive     | +0.15 OD600        | Nutrient co-limitation relief |
| Methanol     | Succinate    | -0.45       | Negative     | See notes          | Carbon source competition |
| CoCl2        | PQQ          | +0.38       | Positive     | +0.08 OD600        | XoxF cofactor synergy |
| ...          | ...          | ...         | ...          | ...                | ...                    |

---

### Phase 5: Gap Analysis & Missing Ingredients

**Goal:** Identify nutrients/cofactors missing from current formulation that could enhance performance.

**Discovery Methods:**

#### Method 1: Literature-Based Discovery (Category 11 from v9)
- Search for ingredients used in M. extorquens growth media
- PubMed queries: "Methylorubrum extorquens" + "growth medium"
- Local PDF extraction from 123 PDFs + 122 markdown files
- Identify ingredients NOT in current v10/v12 designs

#### Method 2: Metabolic Gap Analysis (GapMindAgent from v6)
- Run GapMind on M. extorquens AM-1 genome
- Identify biosynthetic gaps for amino acids, vitamins, cofactors
- Predict which supplements could relieve auxotrophies

#### Method 3: FBA-Based Optimization (GEMsemblerAgent from v6)
- Load M. extorquens genome-scale metabolic model
- Run FBA to predict growth-limiting nutrients
- Identify exchange reactions with high shadow prices

#### Method 4: Analogy-Based Discovery (AnalogyReasoningAgent from v7)
- **Pattern 1:** Chelator analogy (find citrate-like chelators for REE)
- **Pattern 2:** Carbon source analogy (find methanol/succinate alternatives)
- **Pattern 3:** Cofactor analogy (find PQQ-like electron carriers)
- **Pattern 4:** Organism transfer (ingredients used in related Methylobacterium)

**With Tier 2D Safety Flagging:** (v9 approach)
- ChEBI classification → FLAG pesticides/herbicides as WARNING
- Literature toxicity screening → CAUTION/WARNING assignment
- Include ALL discoveries with toxicity warnings (transparency)

**Output Table 4:** `recommendations_additional_v13.tsv`

| Ingredient | Category | Discovery_Method | Similarity | Literature_Score | Rationale | Predicted_Impact | Toxicity_Warning | Safety_Notes |
|------------|----------|------------------|------------|------------------|-----------|------------------|------------------|--------------|
| Nicotinic acid | Cofactor | GapMind | N/A | 0.85 | NAD precursor biosynthesis gap | +0.12 OD600 | SAFE | Vitamin, essential nutrient |
| EDTA | Chelator | Analogy | 0.78 | 0.92 | Citrate analog, stronger REE chelation | -15% Nd_uM | SAFE | Food additive, well-studied |
| Formate | Carbon | Literature | N/A | 0.88 | C1 metabolism, M. extorquens papers | +0.08 OD600 | SAFE | Natural metabolite |
| ...        | ...      | ...              | ...        | ...              | ...       | ...              | ...              | ...          |

---

### Phase 6: Alternate Ingredient Recommendations

**Goal:** Suggest replacements for underperforming or problematic ingredients.

**Analysis:**

1. **Identify Underperformers:**
   - Ingredients with minimal effect on growth/REE depletion
   - Ingredients causing precipitation or compatibility issues
   - Ingredients with high cost or low availability

2. **Find Functional Alternatives:**
   - Use AnalogyReasoningAgent with high similarity threshold (>0.85)
   - Search for ingredients with similar biochemical function
   - Validate with literature (organism-specific)

3. **Cost/Availability Optimization:**
   - Suggest cheaper alternatives with similar function
   - Example: Replace expensive PQQ source with biosynthetic precursor

**Output Table 5:** `recommendations_alternates_v13.tsv`

| Original | Replacement | Similarity | Function | Cost_Ratio | Availability | Literature_Support | Rationale |
|----------|-------------|------------|----------|------------|--------------|--------------------| ---------|
| PQQ      | Pyrroloquinoline | 0.92 | Cofactor | 0.25× | Higher | 0.78 | Biosynthetic precursor, cheaper |
| Succinate| Malate      | 0.88       | C4 carbon| 1.1×   | Similar | 0.82 | TCA intermediate, alternative |
| ...      | ...         | ...        | ...      | ...    | ...     | ...  | ...      |

---

## Implementation Workflow

**Total Time:** ~100-120 minutes (including validation)

**Steps:**
1. Data Loading (5 min)
2. Top Performers Analysis (10 min)
3. Ingredient Range Optimization (15 min)
4. Synergy Discovery (20 min)
5. Additional Ingredients (30-45 min)
6. Alternate Ingredients (20 min)
7. **Validate Outputs (10 min)** ← NEW: LinkML schema validation

---

### Step 1: Data Loading (5 minutes)

```python
import pandas as pd
from pathlib import Path

# Load growth data
growth_stats = pd.read_csv(
    "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv",
    sep="\t"
)

# Load REE depletion data
ree_stats = pd.read_csv(
    "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv",
    sep="\t"
)

# Merge on Condition_ID
merged = pd.merge(growth_stats, ree_stats, on="Condition_ID", suffixes=("_growth", "_ree"))

# Load clusters
growth_clusters = pd.read_csv(
    "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering_absolute/v10_maxprooptblock_long__results_cluster_assignments_growth.csv"
)
```

### Step 2: Top Performers Analysis (10 minutes)

```python
# Rank by single objectives
top_growth = merged.nlargest(10, "max_OD600_absolute")
top_ree = merged.nsmallest(10, "min_Nd_uM_absolute")

# Dual-objective score (example: weighted sum)
merged["dual_score"] = 0.5 * merged["max_OD600_absolute"] + 0.5 * (1 - merged["min_Nd_uM_absolute"] / merged["min_Nd_uM_absolute"].max())

# Pareto front
pareto = merged.nlargest(20, "dual_score")

# Export
pareto.to_csv("data/designs/MP_plus/MP_plus_v13_agentic/top_performers_dual_objective_v13.tsv", sep="\t", index=False)
```

### Step 3: Ingredient Range Optimization (15 minutes)

```python
# For each ingredient, bin and analyze
ingredients = ["Total_Phosphate_mM", "(NH4)2SO4_mM", "Succinate_mM", "Methanol_mM", "CoCl2", "PQQ"]

results = []
for ing in ingredients:
    # Create quintiles
    merged[f"{ing}_quintile"] = pd.qcut(merged[ing], q=5, labels=[1,2,3,4,5])

    # Mean performance by quintile
    quintile_means = merged.groupby(f"{ing}_quintile").agg({
        "max_OD600_absolute": "mean",
        "min_Nd_uM_absolute": "mean"
    })

    # Find optimal quintile
    optimal_q = quintile_means["max_OD600_absolute"].idxmax()

    # Check boundary effects
    if optimal_q == 5:
        recommendation = f"Extend upper range (peak at max)"
    elif optimal_q == 1:
        recommendation = f"Extend lower range (peak at min)"
    else:
        recommendation = f"Optimal range captured"

    results.append({
        "Ingredient": ing,
        "Optimal_Quintile": optimal_q,
        "Recommendation": recommendation
    })

pd.DataFrame(results).to_csv("data/designs/MP_plus/MP_plus_v13_agentic/ingredient_range_optimization_v13.tsv", sep="\t", index=False)
```

### Step 4: Synergy Discovery (20 minutes)

```python
# Correlation matrix
corr = merged[ingredients].corr()

# Export synergies
synergies = []
for i, ing_a in enumerate(ingredients):
    for j, ing_b in enumerate(ingredients):
        if i < j:  # Upper triangle only
            corr_val = corr.loc[ing_a, ing_b]
            if abs(corr_val) > 0.5:  # Significant correlation
                synergies.append({
                    "Ingredient_A": ing_a,
                    "Ingredient_B": ing_b,
                    "Correlation": corr_val,
                    "Synergy_Type": "Positive" if corr_val > 0 else "Negative"
                })

pd.DataFrame(synergies).to_csv("data/designs/MP_plus/MP_plus_v13_agentic/ingredient_synergies_v13.tsv", sep="\t", index=False)
```

### Step 5: Additional Ingredients (30-45 minutes)

**Use MicroGrowAgents Skills:**

```python
from microgrowagents.agents import (
    GapMindAgent,
    GEMsemblerAgent,
    AnalogyReasoningAgent,
    LiteratureAgent
)

# GapMind analysis
gapmind = GapMindAgent(organism="Methylorubrum extorquens AM-1")
gaps = gapmind.find_biosynthetic_gaps()

# Literature discovery
lit = LiteratureAgent()
papers = lit.search(query="Methylorubrum extorquens growth medium", years="2020-2026")
ingredients_from_lit = lit.extract_ingredients(papers)

# Analogy reasoning
analogy = AnalogyReasoningAgent()
chelator_analogs = analogy.find_analogs(
    reference="citrate",
    pattern="chelator",
    similarity_threshold=0.70
)

# Combine and rank
additional = combine_discoveries(gaps, ingredients_from_lit, chelator_analogs)
additional = assign_safety_flags(additional)  # Tier 2D toxicity flagging

# Export
additional.to_csv("data/designs/MP_plus/MP_plus_v13_agentic/recommendations_additional_v13.tsv", sep="\t", index=False)
```

### Step 6: Alternate Ingredients (20 minutes)

```python
# Identify underperformers (ingredients with minimal variance explained in PCA)
# Use AnalogyReasoningAgent to find high-similarity replacements

alternates = []
for ing in ["PQQ", "Succinate"]:  # Example underperformers
    replacements = analogy.find_analogs(
        reference=ing,
        pattern="functional_equivalent",
        similarity_threshold=0.85
    )
    alternates.extend(replacements)

pd.DataFrame(alternates).to_csv("data/designs/MP_plus/MP_plus_v13_agentic/recommendations_alternates_v13.tsv", sep="\t", index=False)
```

---

### Step 7: Validate Outputs (10 minutes)

**CRITICAL:** Validate all generated files against LinkML schema to ensure structural correctness and schema compliance.

Use the `validate-linkml` skill to check all YAML and JSON outputs:

```bash
# Validate main recommendations YAML
just validate-linkml data/designs/MP_plus/MP_plus_v13_experimental/recommendations_v13_experimental.yaml

# Validate decision log JSON
just validate-linkml data/designs/MP_plus/MP_plus_v13_experimental/decision_log_v13_experimental.json --target_class ProvenanceMetadata

# Validate all files in output directory (verbose)
just validate-linkml data/designs/MP_plus/MP_plus_v13_experimental/ --verbose
```

**Alternative using Python script:**
```bash
uv run python scripts/validate_linkml_cli.py --target data/designs/MP_plus/MP_plus_v13_experimental/recommendations_v13_experimental.yaml --verbose
```

**Iterative Fix Loop:**

If validation fails, follow this pattern (max 3 iterations):

1. **Read error details:**
   - Check `file`, `field`, `constraint`, `message`, `fix_suggestion`
   - Understand which field/constraint is violated

2. **Apply fixes using Edit tool:**
   - **Required field errors:** Add missing field with appropriate value
   - **Minimum/maximum value errors:** Adjust numeric values to meet constraints
   - **Pattern errors:** Fix string format (e.g., version pattern, date format)
   - **Enum errors:** Change value to one of the allowed options
   - **Type errors:** Convert to correct data type

3. **Re-validate:**
   - Run `validate-linkml` again on the fixed file
   - Check if error count decreased

4. **Repeat until success:**
   - Continue fixing remaining errors
   - If still failing after 3 iterations, report to user with error details

**Common Validation Issues:**

| Error Type | Example | Fix |
|------------|---------|-----|
| Missing required field | `'prompt_file' is a required property` | Add: `prompt_file: "SUGGEST_ADDITIONAL_INGREDIENTS__EXPERIMENTAL_ANALYSIS__ME_AM1_v13.md"` |
| Pattern mismatch | `'v13_test' does not match '^v[0-9]+(_agentic\|_experimental)?$'` | Change to: `version: v13_experimental` |
| Negative concentration | `value -1.0 violates minimum_value constraint (0)` | Change to: `concentration_min: 0.0` |
| Invalid category | `'invalid' is not one of ['1', '2', ..., '11']` | Change to: `category: "1"` |
| Wrong data type | `1 is not of type 'string'` | Change to: `category: "1"` |

**Validation Success Criteria:**
- ✅ `recommendations_v13_experimental.yaml` validates successfully
- ✅ `decision_log_v13_experimental.json` validates successfully
- ✅ All YAML/JSON files in directory pass validation
- ✅ No schema constraint violations (returncode 0 from linkml-validate)
- ✅ Error count = 0 for all files

**Example Iterative Fix:**

```python
# Iteration 1: Validation fails
result = validate_linkml("recommendations_v13_experimental.yaml")
# Error: 'organism' is a required property in /metadata

# Fix: Add missing field
# Use Edit tool to add: organism: "Methylorubrum extorquens AM-1"

# Iteration 2: Re-validate
result = validate_linkml("recommendations_v13_experimental.yaml")
# Error: 'v13_exp' does not match pattern

# Fix: Correct version format
# Use Edit tool to change: version: v13_experimental

# Iteration 3: Re-validate
result = validate_linkml("recommendations_v13_experimental.yaml")
# Success: True, error_count: 0
```

**Important Notes:**
- Validation is **mandatory** before considering the workflow complete
- Do not skip validation even if files "look correct"
- Fix all errors, not just the first one
- If validation consistently fails, review schema at `src/microgrowagents/schema/mp_plus_schema.yaml`
- Auto-detection will infer target class from file content (MPPlusRecommendationSet vs ProvenanceMetadata)

---

## Provenance & Decision Tracking

**CRITICAL:** Create detailed provenance records to track all decisions, skills used, and analysis methods.

### Decision Log (decision_log_v13_experimental.json)

Record **ALL** decisions made during analysis in JSON format:

```json
{
  "version": "v13_experimental",
  "generated": "YYYY-MM-DDTHH:MM:SS",
  "total_decisions": N,
  "decisions": [
    {
      "timestamp": "YYYY-MM-DDTHH:MM:SS",
      "phase": "pareto_optimization",
      "decision_type": "weight_selection",
      "decision": {"growth_weight": 0.5, "ree_weight": 0.5},
      "rationale": "Equal weighting chosen because both objectives are equally important for dual-objective optimization",
      "alternatives_considered": [
        {"growth_weight": 0.7, "ree_weight": 0.3},
        {"growth_weight": 0.6, "ree_weight": 0.4}
      ]
    },
    {
      "timestamp": "YYYY-MM-DDTHH:MM:SS",
      "phase": "synergy_discovery",
      "decision_type": "correlation_threshold",
      "decision": 0.5,
      "rationale": "Threshold of 0.5 balances discovery of meaningful synergies without noise",
      "data_driven": true,
      "evidence": "Correlation distribution analysis showed clear gap at 0.5"
    },
    {
      "timestamp": "YYYY-MM-DDTHH:MM:SS",
      "phase": "gap_analysis",
      "decision_type": "discovery_method_priority",
      "decision": ["literature", "gapmind", "analogy", "fba"],
      "rationale": "Literature has highest organism-specificity; GapMind second for mechanistic gaps",
      "experimental_context": "v10/v12 data suggests nutrient limitations, literature most relevant"
    }
  ]
}
```

**Decision Types to Log:**
- Pareto weighting (growth vs REE)
- Quintile boundaries for range optimization
- Correlation thresholds for synergy discovery
- Similarity thresholds for analogy searches
- Literature query formulation
- Safety flag assignment criteria
- Top-N cutoffs for recommendations

### Skills Usage Log (skills_usage_v13.tsv)

Track all MicroGrowAgents skills/agents invoked:

| Skill_Name | Invocation_Count | Parameters | Purpose | Output_Used | Success |
|------------|------------------|------------|---------|-------------|---------|
| GapMindAgent | 1 | organism="M. extorquens AM-1" | Find biosynthetic gaps | recommendations_additional_v13.tsv | Yes |
| AnalogyReasoningAgent | 4 | threshold=0.70, pattern="chelator" | Find citrate analogs | recommendations_additional_v13.tsv | Yes |
| LiteratureAgent | 1 | query="Methylorubrum growth", years="2020-2026" | Literature discovery | recommendations_additional_v13.tsv | Yes |
| GEMsemblerAgent | 1 | model="iME492" | FBA shadow prices | recommendations_additional_v13.tsv | Partial |
| ExperimentalInterpretationAgent | 2 | data="v10_growth,v12_ree" | Interpret experimental results | Top performers analysis | Yes |

### Comparison with v12 (comparison_v12_v13.tsv)

Compare v13 experimental-driven approach with v12 agentic reasoning-based approach:

| Feature | v12 (Agentic Reasoning) | v13 (Experimental Data-Driven) | Improvement |
|---------|-------------------------|--------------------------------|-------------|
| Data Sources | Literature + KG | v10 Growth + v12 REE experiments | Real data ✓ |
| Objectives | Single (REE depletion) | Dual (Growth + REE) | Multi-objective ✓ |
| Recommendations | 2 ingredients | N ingredients | Data-driven ✓ |
| Validation | Literature + similarity | Experimental evidence | Empirical ✓ |
| Synergies | Predicted | Measured (correlation) | Observed ✓ |
| Range Optimization | Not done | Quintile-based experimental | Evidence-based ✓ |
| Top Performers | Not identified | Pareto front analysis | Ranked ✓ |
| Decision Logging | 3 decisions | N decisions | Complete ✓ |

### Provenance Document (provenance.md)

Create comprehensive markdown provenance record:

```markdown
# MP_plus v13 Experimental - Provenance Record

**Generated:** YYYY-MM-DD HH:MM:SS
**Command:** /prompt .claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__EXPERIMENTAL_ANALYSIS__ME_AM1_v13.md
**User:** [User name]
**Session:** [Claude Code session ID]

---

## Data Sources

### Experimental Data
- **v10 Growth (OD600):** `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/`
  - 69 conditions tested
  - 3 timepoints (t1, t2, t3)
  - Replicate statistics loaded: [timestamp]
- **v12 REE Depletion (Nd_uM):** `outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/`
  - Same 69 conditions
  - 3 timepoints (t1, t2, t3)
  - Replicate statistics loaded: [timestamp]

### Reference Data
- **v12 Agentic Recommendations:** `data/designs/MP_plus/MP_plus_v12_agentic/recommendations_v12_agentic.yaml`
- **MP Ingredient Database:** `data/raw/mp_medium_ingredient_properties.csv` (158 ingredients)
- **PCA Analysis:** Ingredient space + Measurement space plots
- **Clustering:** Hierarchical clustering assignments

---

## Analysis Workflow

### Phase 1: Data Integration
[Log data loading steps, merge operations, data quality checks]

### Phase 2: Top Performers
[Log Pareto analysis, ranking methods, dual-objective scoring]

### Phase 3: Range Optimization
[Log quintile analysis for each ingredient, boundary effects identified]

### Phase 4: Synergy Discovery
[Log correlation analysis, PCA interpretation, cluster patterns]

### Phase 5: Gap Analysis
[Log each discovery method: GapMind, Literature, Analogy, FBA]

### Phase 6: Alternates
[Log underperformer identification, replacement search]

---

## Tools & Agents Used

[List all tools with parameters, execution times, success rates]

---

## Decisions Made

[Reference decision_log_v13_experimental.json with key highlights]

---

## Quality Metrics

- **Experimental Coverage:** 69 conditions analyzed
- **Data Completeness:** [%]
- **Top Performers Identified:** [N]
- **Synergies Discovered:** [N]
- **Additional Ingredients:** [N]
- **Alternate Ingredients:** [N]
- **Literature Evidence:** [N] papers cited
- **Safety Flagged:** [N] CAUTION/WARNING

---

## Reproducibility

**Command to regenerate:**
```bash
/prompt .claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__EXPERIMENTAL_ANALYSIS__ME_AM1_v13.md
```

**Dependencies:**
- Python 3.11+
- pandas, numpy, scipy
- MicroGrowAgents framework
- v10/v12 experimental data (must be present)

**Estimated Runtime:** 60-90 minutes
```

---

## Output Files (15 files)

```
data/designs/MP_plus/MP_plus_v13_experimental/
├── top_performers_dual_objective_v13.tsv
├── ingredient_range_optimization_v13.tsv
├── ingredient_synergies_v13.tsv
├── recommendations_additional_v13.tsv
├── recommendations_alternates_v13.tsv
├── recommendations_summary_table.csv
├── recommendations_v13_experimental.yaml
├── literature_search_log.json
├── decision_log_v13_experimental.json         ← NEW (Provenance)
├── skills_usage_v13.tsv                        ← NEW (Provenance)
├── comparison_v12_v13.tsv                      ← NEW (Provenance)
├── provenance.md                               ← NEW (Provenance)
├── FILE_MANIFEST.md                            ← NEW (Provenance)
├── README.md
└── GENERATION_SUMMARY.md
```

---

## Success Criteria

### Data Analysis
- ✅ Integrated growth and REE depletion data (v10 + v12)
- ✅ Identified top 20 dual-objective performers (Pareto front)
- ✅ Optimized ingredient ranges based on experimental evidence (quintile analysis)
- ✅ Discovered ≥3 synergistic ingredient pairs (correlation >0.5)

### Recommendations
- ✅ Recommended ≥5 additional ingredients (all discovery methods)
- ✅ Suggested ≥3 alternate ingredients (similarity >0.85)
- ✅ All recommendations include toxicity flags (SAFE/CAUTION/WARNING)
- ✅ Literature evidence for all discoveries (confidence ≥0.70)
- ✅ Mechanistic rationale for each recommendation

### Provenance & Quality
- ✅ **Decision log created** (decision_log_v13_experimental.json)
- ✅ **Skills usage tracked** (skills_usage_v13.tsv)
- ✅ **v12 comparison** (comparison_v12_v13.tsv)
- ✅ **Complete provenance** (provenance.md with full audit trail)
- ✅ **File manifest** (FILE_MANIFEST.md listing all 15 outputs)
- ✅ **All output files validated against LinkML schema** (using validate-linkml skill)
  - `recommendations_v13_experimental.yaml` passes validation
  - `decision_log_v13_experimental.json` passes validation
  - Zero schema constraint violations

---

## References

- v10 experimental design: `data/experimental/plate_designs_v10_maxprooptblock_long__results/`
- v12 REE depletion data: `data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/`
- v12 agentic recommendations: `data/designs/MP_plus/MP_plus_v12_agentic/`
- Dual PCA analysis: `outputs/.../*_pca_measurement_space.png`
- MP_plus_reasoning_v9: `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v9_REASONING.md`
- Experimental analysis pipeline: `scripts/analyze_plate_replicates.py`, `scripts/visualize_plate_data.py`

---

**Generated:** 2026-02-13
**Author:** MicroGrowAgents Team
**Version:** v13 (Experimental Data-Driven Discovery)
**Dependencies:** Python 3.11+, pandas, numpy, scipy, MicroGrowAgents framework
**Estimated Runtime:** 60-90 minutes
