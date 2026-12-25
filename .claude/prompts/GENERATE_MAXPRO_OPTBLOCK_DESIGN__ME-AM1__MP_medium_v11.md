# MaxPro OptBlock Design Generation - v11

**Organism:** *Methylorubrum extorquens* AM-1
**Medium Base:** MP medium
**Design Method:** Maximum Projection Optimal with Optimal Blocking and Replicates
**Version:** v11 (2026-02-10)
**Purpose:** Generate experimental design for growth optimization with extended methanol range and minimal citrate

---

## Revision Summary (v11 vs v10)

This design incorporates experimental feedback for capturing full response curves:

### Key Changes

1. **Extended Methanol Range**
   - Previous (v10): 15-500 mM (Ceci's max range)
   - Updated (v11): **15-750 mM** (1.5× maximum, research-based optimal)
   - Rationale:
     - Capture growth dropoff at high concentrations
     - Research shows growth inhibition starts at ~560-617 mM for evolved strains
     - 750 mM captures full dose-response curve including toxicity threshold
     - Reduces osmolarity load (saves 250 mOsm vs 1000 mM max)
     - More biologically realistic than higher concentrations
   - Impact: Better characterization of toxicity threshold without excessive stress

2. **Citrate Added as Fixed Component**
   - Previous (v10): **Excluded** - Removed per experimental requirements
   - Updated (v11): **0.5 mM (fixed)** - Minimal chelation for trace metals
   - Rationale:
     - Minimal amount needed for trace metal bioavailability
     - Low enough to avoid significant Ln³⁺ chelation (<5 mM threshold)
     - Standard concentration in minimal microbial media
     - Does not interfere with lanthanide depletion objectives
   - Form: Sodium citrate (trisodium citrate dihydrate)

3. **Osmolarity Constraint Update**
   - Updated to include citrate contribution
   - Methanol max increase requires constraint verification
   - All conditions validated against 800 mOsm limit

---

## Pipetting Constraints

### Minimum Transfer Volume: 10 µL

**Reason:** Automation team (Randy) feedback shows high pipetting errors below 10 µL

**Impact on Concentration Ranges:**
- CoCl2 minimum: 0.2 µM (raised from 0.1 µM in v8)
- Succinate minimum: 0.4 mM (raised from 0 mM in v8)
- PQQ minimum: 50 nM (raised from 0 nM in v8)

**Stock Concentrations:**
- All stocks prepared at 10× final concentration
- Minimum transfer volume calculation: Transfer = (Final_Conc / Stock_Conc) × Total_Volume
- With 10× stocks and 500 µL final volume: Min_Transfer = (Min_Conc / (10 × Min_Conc)) × 500 µL = 50 µL

---

## Factor Concentration Ranges

### Variable Factors (6 factors)

| Factor | Min | Max | Unit | Display Unit | Change from v10 | Stock Calc |
|--------|-----|-----|------|--------------|-----------------|------------|
| **Total_Phosphate** | 0.5 | 50 | mM | mM | - | 10× → 5-500 mM stock |
| **(NH4)2SO4** | 1 | 100 | mM | mM | - | 10× → 10-1000 mM stock |
| **CoCl2** | 0.0002 | 0.1 | mM | **µM** | - | 10× → 0.002-1 mM stock |
|  | (0.2 µM) | (100 µM) |  |  |  | (2-1000 µM stock) |
| **Succinate** | 0.4 | 150 | mM | mM | - | 10× → 4-1500 mM stock |
| **Methanol** | 15 | **750** | mM | mM | **Max: 500→750** | 10× → 150-**7500** mM stock |
| **PQQ** | 0.00005 | 0.005 | mM | **nM** | - | 10× → 0.0005-0.05 mM stock |
|  | (50 nM) | (5000 nM) |  |  |  | (500-50000 nM stock) |

**Critical Constraints:**
- **Methanol maximum:** 750 mM (increased for full response curve, research-based)
- **Methanol stock:** 7.5 M (7500 mM) - feasible, prepare fresh
- **Succinate minimum:** 0.4 mM (not 0) - Required for pipetting accuracy
- **CoCl2 display:** Always report in µM (0.0002-0.1 mM = 0.2-100 µM)
- **PQQ display:** Always report in nM (0.00005-0.005 mM = 50-5000 nM)

### Fixed Components (not varied)

**NEW in v11:**
- **Sodium citrate:** **0.5 mM (fixed)** - Minimal chelation for trace metals

**Unchanged from v10:**
- MgSO₄·7H₂O: 1 mM
- FeSO₄·7H₂O: 0.01 mM (10 µM)
- Trace elements (Zn, Mn, Cu, Mo, W): MP medium concentrations
- Vitamins (Biotin, Thiamin): Standard MP concentrations

**Excluded Components:**
- ✗ **CaCl₂** (calcium) - Removed per experimental requirements (competes with lanthanides)
- ✗ **Rare earth elements** (Nd, Pr) - Not included in v11 (lanthanide depletion)

---

## Replicate Design

### Structure

- **Total wells:** 288 (3 plates × 96 wells)
- **Experimental wells:** 276 (69 unique conditions × 4 replicates)
- **Control wells:** 12 ctrl_media (4 per plate × 3 plates)

**v11 Implementation:**
- ✅ 69 unique conditions × 4 replicates = 276 experimental runs
- ✅ 12 ctrl_media control wells (baseline inoculated medium)

### Randomized Well Positions

**Control Wells:** Same 4 random positions on all 3 plates
- Randomly selected from all 96 positions (using seed for reproducibility)
- Control types randomly assigned to these 4 positions
- **Same positions and order across all 3 plates**
- Example: G02, G06, G10, H11 (positions will vary based on random seed)

**Experimental Wells:** Fully randomized independently per plate
- Available positions = 96 total - 4 control positions = 92 per plate
- Each plate gets independent random assignment of experimental runs
- Minimizes position effects (edge wells, thermal gradients, pipetting order)

**Benefits:**
- Controls in fixed positions enable direct plate-to-plate comparison
- Experimental randomization removes systematic position biases
- Supports mixed-effects modeling: Growth ~ Condition + (1|Plate) + (1|Position)

### Distribution Strategy (Replicates Across Plates)

**Goal:** Measure plate-to-plate variation

**Method:** Round-robin assignment across plates
- Condition 1: R1→Plate1, R2→Plate2, R3→Plate3, R4→Plate1
- Condition 2: R1→Plate1, R2→Plate2, R3→Plate3, R4→Plate1
- ...
- Each condition appears on multiple plates (at least 2 of 3)
- **Each replicate gets randomized well position on its assigned plate**

**Benefits:**
- Detect plate-to-plate variation
- Detect position effects within plates
- Enable mixed-effects modeling (condition + plate random effects)

### Control Samples

**In Design:** 4 ctrl_media wells per plate (12 total)

**ctrl_media wells:**
- Baseline inoculated medium (standard MP_plus formulation with v11 fixed components)
- **Includes:** 0.5 mM citrate (same as experimental wells)
- 4 wells per plate × 3 plates = 12 total
- Same 4 random positions across all plates
- Purpose: Baseline growth reference and quality control

**Additional Controls (via experimental workflow):**

These controls are NOT in the design files but are handled via experimental setup:

1. **ctrl_negative** (sterility check)
   - Method: Split-plate approach
   - Prepare each condition as 1ml → split into 2×0.5ml plates
   - Plate B receives NO bacteria
   - Purpose: Detect contamination

2. **ctrl_positive** (system validation)
   - Method: Split-plate approach
   - Plate A with ctrl_media + bacteria
   - Purpose: Verify good growth conditions

3. **ctrl_blank** (instrument baseline)
   - Method: Dummy plates
   - Separate ctrl_media plates prepared with bulk medium
   - Measured alongside experimental plates during OD reads
   - Purpose: OD600 calibration

---

## Required Output Columns (v6 Style)

### Primary Output: `pipetting_protocol_v11.csv`

| Column | Type | Description | Example |
|--------|------|-------------|---------|
| **Plate** | string | Plate identifier | `Plate_1` |
| **Well** | string | Well position (A1-H12) | `B3` |
| **Condition_ID** | string | MPOB_nnn format | `MPOB_001` |
| **MPOB_Condition_Number** | integer | Condition index (1-69) | `1` |
| **Type** | enum | Run type | `experimental` |
| **Replicate** | integer | Replicate number (1-4) | `1` |
| **Volume_ml** | float | Total well volume (mL) | `0.5` |
| **Transfer_ml** | float | Transfer volume (mL) | `0.48` |
| **Total_Phosphate_mM** | float | Total P concentration (mM) | `25.3` |
| **K2HPO4_mM** | float | Dibasic phosphate (mM) | `11.0` |
| **NaH2PO4_mM** | float | Monobasic phosphate (mM) | `14.3` |
| **(NH4)2SO4_mM** | float | Ammonium sulfate (mM) | `50.5` |
| **CoCl2_uM** | float | **Cobalt in µM** | `12.3` |
| **Succinate_mM** | float | Succinate (mM) | `75.0` |
| **Methanol_mM** | float | Methanol (mM) | `750.0` |
| **PQQ_nM** | float | **PQQ in nM** | `2500.0` |
| **Citrate_mM** | float | **Sodium citrate (mM) [NEW]** | `0.5` |

**Important:**
- CoCl2 in **µM** (not mM) - convert from design matrix
- PQQ in **nM** (not mM) - convert from design matrix
- **Citrate_mM:** Fixed at 0.5 mM for all conditions (NEW in v11)
- Phosphate decomposed into K₂HPO₄ and NaH₂PO₄ (ratio 1:1.3)
- Condition IDs use **MPOB_** prefix (not LHS_ or Condition_)

### Additional Outputs

1. **design_matrix_v11.csv**
   - 69 unique conditions × 6 factors
   - All concentrations in mM (as in design space)
   - No replicates, no metadata columns

2. **replicate_mapping_v11.csv**
   - Run_ID, Condition_ID, MPOB_Condition_Number, Replicate, Plate, Well

3. **block_assignments_v11.csv**
   - Plate, Well, Condition_ID, Replicate, Block

4. **complete_formulations_v11.json**
   - Full JSON with metadata and all formulations

5. **stock_solutions_v11.tsv**
   - Stock preparation recipes (10× concentration)
   - **Includes citrate stock recipe (NEW)**

6. **phosphate_stock_recipe.tsv**
   - K₂HPO₄ + NaH₂PO₄ stock formula

7. **citrate_stock_recipe.tsv** *(NEW in v11)*
   - Sodium citrate stock preparation
   - Final concentration: 0.5 mM (same in all wells)
   - Stock concentration: 5 mM (10×)

8. **data_collection_template_v11.csv**
   - Template for recording OD600 measurements

9. **design_quality_metrics_v11.yaml**
   - MaxPro criterion, convergence, constraint satisfaction

10. **validation_report_v11.yaml**
    - LinkML schema validation results

11. **README_v11.md** and **DESIGN_CRITERIA_v11.md**
    - Comprehensive documentation with v11 changes highlighted

---

## Design Constraints

### 1. Osmolarity Constraint (UPDATED for v11)

```
Total_Phosphate × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 + Citrate × 3 ≤ 800 mOsm
```

**Rationale:**
- Prevents hyperosmotic stress
- Based on *M. extorquens* AM-1 osmotic tolerance
- Includes all major osmotic contributors (complete calculation)

**Osmotic Coefficients:**
- Phosphate salts: ~3× (K₂HPO₄ and NaH₂PO₄ dissociate to 3 ions)
- Ammonium sulfate: ~3× (dissociates to 2NH₄⁺ + SO₄²⁻)
- Succinate: ~3× (dissociates to succinate²⁻ + 2Na⁺)
- Methanol: ~1× (non-dissociating)
- **Citrate: ~3× (trisodium citrate dissociates to 3Na⁺ + citrate³⁻)** *(NEW)*

**Impact of v11 Changes:**
- Methanol max increase (500→750 mM): adds +250 mOsm (moderate)
- Citrate fixed (0.5 mM): adds +1.5 mOsm (negligible)
- **Net impact:** Primarily from methanol increase
- **Constraint check required:** Ensure all conditions satisfy ≤800 mOsm

### 2. C:N Ratio Constraint

```
2 < (Methanol + Succinate) / (NH4)2SO4 < 100
```

**Rationale:**
- Prevents nitrogen limitation (C:N > 100)
- Prevents carbon limitation (C:N < 2)
- Maintains balanced growth conditions

---

## MaxPro Optimization Parameters

### Intensive Optimization (Target: maximum quality)

- **Candidate generation:** Sobol sequences (low-discrepancy)
- **Candidate pool size:** 69 × 20 = 1380 candidates (large pool)
- **Max iterations:** 50 (intensive)
- **Candidate sample size:** 400 per iteration (thorough search)
- **Convergence tolerance:** 1e-8
- **Expected runtime:** ~2-5 minutes

### Quality Metrics

- **MaxPro criterion:** Measure of space-filling quality (higher is better)
- **Convergence:** Should reach stable value within 50 iterations
- **Constraint satisfaction:** 100% (all runs must satisfy constraints)

---

## Phosphate Decomposition

### Ratio

K₂HPO₄ : NaH₂PO₄ = 1 : 1.3 (from v6 design)

### Calculation

```
Total_Phosphate = K₂HPO₄ + NaH₂PO₄
K₂HPO₄ = Total_Phosphate / (1 + 1.3) = Total_Phosphate / 2.3
NaH₂PO₄ = 1.3 × K₂HPO₄
```

### Example

Total_Phosphate = 25 mM
- K₂HPO₄ = 25 / 2.3 ≈ 10.87 mM
- NaH₂PO₄ = 1.3 × 10.87 ≈ 14.13 mM
- Sum = 10.87 + 14.13 = 25.0 mM ✓

---

## Unit Conversions

### CoCl2: mM → µM

```python
CoCl2_uM = CoCl2_mM × 1000
```

Example: 0.0005 mM → 0.5 µM

### PQQ: mM → nM

```python
PQQ_nM = PQQ_mM × 1e6
```

Example: 0.0025 mM → 2500 nM

---

## Schema Validation

All outputs must validate against `src/microgrowagents/schema/experimental_design_schema.yaml`

### Validation Checks

1. **Plate pattern:** `Plate_1`, `Plate_2`, ...
2. **Well pattern:** `A1`-`H12`
3. **Condition_ID pattern:** `MPOB_001`-`MPOB_069`
4. **MPOB_Condition_Number range:** 1-69
5. **Replicate range:** 1-4
6. **Type enum:** `experimental`, `ctrl_negative`, `ctrl_media`, etc.
7. **Concentration non-negativity:** All concentrations ≥ 0
8. **Volume ranges:** 0 < Volume_ml ≤ 2.0
9. **Citrate fixed:** All conditions have Citrate_mM = 0.5 *(NEW)*

### Validation Report

Generated as `validation_report_v11.yaml` with:
- Status: PASS/FAIL
- Number of errors
- Detailed error messages
- Column validation summary

---

## Implementation Checklist

- [ ] Update methanol range: 15-750 mM (was 15-500 mM, research-based)
- [ ] Add citrate as fixed component: 0.5 mM
- [ ] Update osmolarity constraint to include citrate
- [ ] Verify all conditions satisfy osmolarity ≤800 mOsm with new methanol max
- [ ] Generate 69 unique conditions with MaxPro optimization
- [ ] Expand to 4 replicates per condition (276 total runs)
- [ ] Distribute replicates across 3 plates (round-robin)
- [ ] Generate v6-style pipetting protocol with Citrate_mM column
- [ ] Decompose phosphate into K₂HPO₄ and NaH₂PO₄
- [ ] Convert CoCl2 to µM and PQQ to nM
- [ ] Use MPOB_ condition prefix
- [ ] Create citrate stock recipe
- [ ] Validate against LinkML schema
- [ ] Generate all 11 output files
- [ ] Create comprehensive documentation highlighting v11 changes
- [ ] Package as tarball

---

## Expected Quality Metrics

- **MaxPro criterion:** ≥ 3.0 (good space-filling)
- **Optimization convergence:** TRUE
- **Constraint satisfaction:** 100% (critical with increased methanol range)
- **Schema validation:** PASS
- **Replicate distribution:** Each condition on ≥2 plates
- **Osmolarity check:** All conditions ≤800 mOsm

---

## Important Notes for v11

### Methanol Range Extension
- **Stock preparation:** 7.5 M methanol stock (7500 mM)
  - Prepare fresh before use
  - Store in sealed container (volatile)
  - Use chemical fume hood
- **Toxicity monitoring:** High methanol may show growth inhibition
  - Expected: growth dropoff above ~560-617 mM (literature-based)
  - 750 mM max captures full dose-response curve including toxic range

### Citrate Addition
- **Rationale:** Minimal chelation for Fe, Zn, Cu bioavailability
- **Concentration:** 0.5 mM (well below 5 mM Ln³⁺ chelation threshold)
- **Form:** Trisodium citrate dihydrate (Na₃C₆H₅O₇·2H₂O)
- **MW:** 294.10 g/mol
- **Stock:** 5 mM (10×) → 1.47 g/L
- **Impact:** Negligible osmotic contribution (+1.5 mOsm)

### Validation with Biochemical Constraints
- **Calcium exclusion maintained:** No CaCl₂ (prevents Ca-Ln competition)
- **Citrate below threshold:** 0.5 mM << 5 mM limit (from validation framework)
- **No lanthanides in v11:** Lanthanide depletion experiment
- **Compatible with validation framework:** All constraints satisfied

---

## References

- MaxPro criterion: Joseph & Hung (2008) Biometrika
- Optimal blocking: Johnson et al. (2016) J. Quality Technology
- MP medium formulation: Hou et al. (2008) J. Bacteriol.
- Pipetting constraints: Laboratory automation team feedback (2026-01-26)
- v6 design: Previous validated design with standardized columns
- v10 design: Previous design with pipetting optimizations
- Validation framework: MicroGrowAgents biochemical constraints (2026-02-10)
- Methanol toxicity: Literature review on *M. extorquens* methanol tolerance
- Citrate chelation: Standard microbial media formulations

---

**Generated:** 2026-02-10
**Author:** MicroGrowAgents Team
**Version:** v11
**Previous Version:** v10 (2026-01-28)
