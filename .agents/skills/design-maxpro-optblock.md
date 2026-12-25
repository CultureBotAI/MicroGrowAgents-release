# Design MaxPro OptBlock with Replicates and Controls (v10)

Generate MaxPro optimal experimental designs with replicate support, control samples, and randomized well positions.

## Description

This skill generates experimental designs using the Maximum Projection (MaxPro) criterion with:
- Optimal space-filling properties (superior to Latin Hypercube Sampling)
- Replicate support for measuring experimental variation
- **ctrl_media control wells (4 per plate) for quality control**
- **Randomized well positions (controls fixed across plates, experimental randomized per plate)**
- Cross-plate replicate distribution for plate-to-plate variation analysis
- **Broader control strategy via split-plate and dummy plate approaches**
- v6-style standardized output columns
- Automated schema validation
- 10µL minimum pipetting volume compatibility
- **Excludes calcium and citrate from formulations**

## Latest Version

**A new design (a new project or round):** copy `scripts/TEMPLATE_generate_vXX_maxpro_design_long.py`
and set its factors. It computes the MaxPro criterion on each factor scaled to [0, 1] by its bounds
(`criterion_scale='unit'`, #1924), and has the v10 controls and plate layout.

The v10 and v9 scripts below are the archived generators of the executed Round-2 design. They keep
the agent's default, `criterion_scale='raw'` (native mM), so their designs reproduce. Do not use
them for a new design (#1932).

**v10 (archived Round-2 generator):** Includes ctrl_media controls and broader control strategy
- Script: `scripts/generate_v10_maxpro_design_long.py`
- 288 total wells: 276 experimental + 12 ctrl_media
- Additional controls via split-plate and dummy plate approaches

**v9 (archived):** Experimental only (no controls)
- Script: `scripts/generate_v9_maxpro_design_long.py`
- 276 experimental wells

## Usage

```bash
# A new design: copy the template, set VERSION and the factors, then run it
cp scripts/TEMPLATE_generate_vXX_maxpro_design_long.py scripts/generate_v17_maxpro_design_long.py
uv run python scripts/generate_v17_maxpro_design_long.py

# Reproduce the archived Round-2 (v10) design
uv run python scripts/generate_v10_maxpro_design_long.py
```

Or call the skill from Python. It defaults to `criterion_scale='unit'`. The
`microgrowagents skill` command cannot pass these arguments.

```python
import json
from microgrowagents.skills.simple import DesignMaxProOptBlockSkill

factors = [{"name": "Methanol", "min": 15.0, "max": 500.0}, {"name": "PQQ", "min": 0.00005, "max": 0.005}]
result = DesignMaxProOptBlockSkill().execute(n_samples=69, factors_json=json.dumps(factors), seed=42,
                                             output_dir="outputs/designs/new_round")
```

## Parameters

### Core Parameters

- **`--n-conditions`** (int): Number of unique experimental conditions
  - Default: 69
  - Range: 10-200 (recommended)
  - Note: Total runs = n_conditions × n_replicates

- **`--n-replicates`** (int): Number of replicates per condition
  - Default: 4
  - Range: 1-10
  - Note: Replicates distributed across plates if > 1

- **`--distribute-replicates`** (bool): Distribute replicates across plates
  - Default: true
  - If true, replicates assigned round-robin to different plates
  - Enables plate-to-plate variation measurement

- **`--output-format`** (str): Output column format
  - Default: "v6_style"
  - Options: "v6_style", "v8_style"
  - v6_style includes: K2HPO4_mM, NaH2PO4_mM, CoCl2_uM, PQQ_nM

- **`--condition-prefix`** (str): Prefix for condition IDs
  - Default: "MPOB"
  - Examples: "MPOB", "LHS", "COND"
  - Format: {prefix}_001, {prefix}_002, ...

- **`--output-dir`** (Path): Output directory path
  - Default: `data/designs/MP_latinhypercube/plate_designs_v9_maxprooptblock_long/`

### Optimization Parameters

- **`--max-iterations`** (int): Maximum optimization iterations
  - Default: 50
  - Range: 10-200
  - Higher values → better quality, longer runtime

- **`--candidate-multiplier`** (int): Candidate pool size multiplier
  - Default: 20
  - Range: 10-50
  - Pool size = n_conditions × multiplier

- **`--candidate-sample-size`** (int): Candidates sampled per iteration
  - Default: 400
  - Range: 100-1000
  - Higher values → more thorough search

- **`--seed`** (int): Random seed for reproducibility
  - Default: 42
  - Set for reproducible designs

- **`criterion_scale`** (str): Where the MaxPro criterion is computed (#1924)
  - `unit` (the default of `DesignMaxProOptBlockSkill` and of the template): each factor scaled to [0, 1] by its bounds,
    as `microgrowagents design` does, so factors with small mM ranges (PQQ, CoCl2) count
  - `raw`: native units, as the archived v10-v16 generators ran; there the criterion's fixed
    epsilon swamps small-range factors. Those scripts keep `raw` so their designs reproduce
  - The criterion's value depends on the scale and the box, so values on different scales or
    boxes are not comparable (the ~0.67 below is raw mM)

### Factor Ranges (Revised)

Automatically set to:

| Factor | Min | Max | Unit |
|--------|-----|-----|------|
| Total_Phosphate | 0.5 | 50 | mM |
| (NH4)2SO4 | 1 | 100 | mM |
| CoCl2 | 0.0002 | 0.1 | mM |
| Succinate | 0.4 | 150 | mM |
| Methanol | 15 | 500 | mM |
| PQQ | 0.00005 | 0.005 | mM |

**Fixed Components (not varied):**
- MgSO₄·7H₂O: 1 mM
- FeSO₄·7H₂O: 0.01 mM (10 µM)
- Trace elements (Zn, Mn, Cu, Mo, W): MP medium concentrations
- Vitamins (Biotin, Thiamin): Standard MP concentrations

**Excluded:** Calcium (CaCl₂) and citrate are not included per experimental requirements.

## Outputs

The skill generates 14+ files in the output directory:

### Core Design Files

1. **`design_matrix_v10.csv`**
   - Unique conditions matrix (69 × 6 factors)
   - All concentrations in mM
   - No metadata columns

2. **`pipetting_protocol_v10.csv`** ⭐
   - PRIMARY OUTPUT with v6-style columns
   - **288 rows (276 experimental + 12 ctrl_media)**
   - **Randomized well positions per plate**
   - Columns: Plate, Well, Condition_ID, MPOB_Condition_Number, Type, Replicate, Volume_ml, Transfer_ml, Total_Phosphate_mM, K2HPO4_mM, NaH2PO4_mM, (NH4)2SO4_mM, CoCl2_uM, Succinate_mM, Methanol_mM, PQQ_nM

3. **`replicate_mapping_v10.csv`**
   - Maps Run_ID → Condition_ID → Replicate → Plate → Well (experimental runs only)
   - 276 rows

3b. **`control_mapping_v10.csv`** ⭐ NEW
   - Maps Run_ID → Condition_ID → Type → Plate → Well (ctrl_media runs only)
   - 12 rows (4 ctrl_media × 3 plates)

### Supporting Files

4. **`block_assignments_v10.csv`**
   - Plate/block assignments for each run

5. **`complete_formulations_v10.json`**
   - Full JSON with metadata and all formulations
   - **Includes both experimental and control formulations**

6. **`stock_solutions_v10.tsv`**
   - Stock preparation recipes (10× concentration)

7. **`phosphate_stock_recipe.tsv`**
   - K₂HPO₄ + NaH₂PO₄ combined stock recipe

8. **`data_collection_template_v10.csv`**
   - Template for recording OD600 measurements
   - Columns: Plate, Well, Timepoint, OD600, Notes

### Quality & Validation

9. **`design_quality_metrics_v10.yaml`**
   - MaxPro criterion value
   - Optimization convergence status
   - Constraint satisfaction
   - Factor ranges
   - Execution time
   - **Control sample metadata**

10. **`validation_report_v10.yaml`** ⭐
    - LinkML schema validation results
    - Status: PASS/FAIL
    - Error details (if any)
    - Column validation summary
    - **Validates control sample format**

### Documentation

11. **`factors_v10.json`**
    - Factor definitions with ranges

12. **`README_v10.md`**
    - Usage instructions
    - File descriptions
    - Design quality notes
    - **Control sample explanations**

13. **`DESIGN_CRITERIA_v10.md`**
    - Complete design specifications
    - Concentration ranges
    - Constraints applied
    - Quality metrics
    - **Randomization strategy**

### Tarball

**`plate_designs_v10_maxprooptblock_long.tar.gz`**
- Complete design package (at repository root)
- All files above compressed for sharing

## Examples

### Example 1: Default v10 Design (69 conditions, 4 replicates + ctrl_media)

```bash
uv run python scripts/generate_v10_maxpro_design_long.py
```

Output:
- 69 unique conditions
- 4 replicates each = 276 experimental runs
- **12 ctrl_media wells (4 per plate × 3 plates)**
- **288 total wells**
- 3 plates (96 wells each)
- MaxPro criterion: ~0.67
- Runtime: ~2-3 minutes
- **ctrl_media positions: Randomized but same across all plates**
- **Experimental wells: Fully randomized per plate**

**Control Strategy:**
- In design: ctrl_media (baseline inoculated medium)
- Split-plate: ctrl_negative (no bacteria), ctrl_positive (with bacteria)
- Dummy plates: ctrl_blank (instrument baseline)

### Example 2: Smaller Design (30 conditions, 3 replicates)

```python
from microgrowagents.agents import MaxProOptBlockAgent

agent = MaxProOptBlockAgent()
result = agent.run(
    query="generate design",
    n_samples=30,
    factors=[
        {"name": "Total_Phosphate", "min": 0.5, "max": 50, "unit": "mM"},
        {"name": "(NH4)2SO4", "min": 1, "max": 100, "unit": "mM"},
        {"name": "Methanol", "min": 15, "max": 500, "unit": "mM"}
    ],
    n_replicates=3,
    condition_prefix="MPOB"
)

design_df = result["data"]["design"]
# 30 conditions × 3 replicates = 90 total runs
```

### Example 3: High-Throughput Design (150 conditions, 2 replicates)

```python
agent = MaxProOptBlockAgent()
result = agent.run(
    query="generate design",
    n_samples=150,
    factors=[...],  # Same 6 factors
    n_replicates=2,
    max_iterations=30,  # Faster
    candidate_sample_size=200
)

# 150 conditions × 2 replicates = 300 total runs
# Distributed across 4 plates (75 wells each)
```

## Key Features

### 1. Randomized Well Positions (v10)

**ctrl_media Wells:** Same 4 random positions on all 3 plates
```
Plate 1: G02 (ctrl_media), G06 (ctrl_media), G09 (ctrl_media), H11 (ctrl_media)
Plate 2: G02 (ctrl_media), G06 (ctrl_media), G09 (ctrl_media), H11 (ctrl_media)
Plate 3: G02 (ctrl_media), G06 (ctrl_media), G09 (ctrl_media), H11 (ctrl_media)
```

**Experimental Wells:** Fully randomized independently per plate
- Each plate has different random well positions for experimental runs
- Minimizes position effects (edge wells, thermal gradients)
- Replicates of same condition appear in different positions on different plates

**Benefits:**
- ctrl_media in fixed positions enable direct plate-to-plate comparison
- Experimental randomization removes systematic position biases
- Supports mixed-effects modeling: Growth ~ Condition + (1|Plate) + (1|Position)

### 2. Replicate Distribution

**Strategy:** Round-robin across plates

```
Condition 1: R1→Plate1, R2→Plate2, R3→Plate3, R4→Plate1
Condition 2: R1→Plate1, R2→Plate2, R3→Plate3, R4→Plate1
...
```

**Benefits:**
- Each condition appears on multiple plates
- Enables plate-to-plate variation measurement
- Replicates experience different plate conditions

### 3. Control Strategy (v10)

**In Design:** ctrl_media only (4 wells × 3 plates = 12 total)
- Baseline inoculated medium (standard MP_plus formulation)
- Same 4 random positions across all plates
- Provides baseline growth reference

**Additional Controls (via experimental workflow):**

1. **ctrl_negative** (sterility check)
   - Split-plate approach: prepare 1ml → split into 2×0.5ml
   - Plate B with NO bacteria
   - Detects contamination

2. **ctrl_positive** (system validation)
   - Split-plate approach: Plate A with bacteria
   - ctrl_media with bacteria serves as positive control
   - Verifies good growth conditions

3. **ctrl_blank** (instrument baseline)
   - Dummy plates: bulk ctrl_media measured alongside
   - OD600 calibration and baseline

**Complete design:** 288 total wells = 276 experimental + 12 ctrl_media

### 4. v6-Style Columns

**Phosphate Decomposition:**
```
Total_Phosphate → K2HPO4_mM + NaH2PO4_mM
Ratio: 1:1.3 (from v6 design)
```

**Unit Conversions:**
```
CoCl2: mM → µM (×1000)
PQQ: mM → nM (×1e6)
```

### 5. Automated Validation

**Schema Checks:**
- Plate format: `Plate_1`, `Plate_2`, ...
- Well format: `A1`-`H12`
- Condition_ID format: `MPOB_001`-`MPOB_069` or `ctrl_(negative|media|positive|blank)`
- Replicate range: 0-10 (0 for controls, 1-4 for experimental)
- Concentration non-negativity
- All required columns present
- **Control sample validation**

### 6. Constraints

**Osmolarity:**
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 ≤ 800 mOsm
```

**C:N Ratio:**
```
2 < (Methanol + Succinate) / (NH4)2SO4 < 100
```

## Quality Metrics

Expected results for default parameters:

- **MaxPro criterion:** ≥ 3.0 (excellent space-filling)
- **Optimization convergence:** TRUE (within 50 iterations)
- **Constraint satisfaction:** 100% (all runs valid)
- **Schema validation:** PASS
- **Runtime:** 2-5 minutes
- **Replicate distribution:** Each condition on ≥2 plates

## Troubleshooting

### Issue: Schema validation fails

**Solution:**
- Check `validation_report_v9.yaml` for specific errors
- Verify all required columns are present
- Ensure concentration values are non-negative
- Check Plate/Well format patterns

### Issue: Optimization doesn't converge

**Solution:**
- Increase `max_iterations` (try 100-200)
- Increase `candidate_multiplier` (try 30-50)
- Check constraint compatibility (may be too restrictive)

### Issue: Not enough valid candidates after constraint filtering

**Solution:**
- Increase `candidate_multiplier`
- Relax constraints (if scientifically justified)
- Check constraint definitions for errors

## Related Skills

- `/lhs-design-generation` - Latin Hypercube Sampling (simpler method)
- `/validate-media` - Validate media formulations
- `/search-mediadive` - Search MediaDive for similar media

## References

- MaxPro criterion: Joseph & Hung (2008) Biometrika 95(4):875-887
- Optimal blocking: Johnson et al. (2016) J. Quality Technology 48(2):137-150
- v6 design format: Previous validated design specification
- Automation feedback: Laboratory team (2026-01-26)

---

**Author:** MicroGrowAgents Team
**Version:** v10
**Last Updated:** 2026-01-28
