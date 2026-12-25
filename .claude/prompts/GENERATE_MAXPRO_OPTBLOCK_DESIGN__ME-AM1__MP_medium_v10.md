# MaxPro OptBlock Design Generation - v10

**Organism:** *Methylorubrum extorquens* AM-1
**Medium Base:** MP medium
**Design Method:** Maximum Projection Optimal with Optimal Blocking and Replicates
**Version:** v10 (2026-01-28)
**Purpose:** Generate experimental design for growth optimization with automation-compatible pipetting

---

## Revision Summary (v10 vs v8)

This design incorporates automation feedback from v8:

### Key Changes

1. **10µL Minimum Pipetting Volume**
   - Previous designs allowed <10µL transfers (high error rates)
   - Updated concentration ranges to support 10µL minimum
   - Impact: CoCl2, Succinate, and PQQ minimum concentrations raised

2. **Replicate Structure**
   - v8: 276 unique conditions (0 replicates, no controls)
   - v10: 69 unique conditions × 4 replicates = 276 total runs
   - Enables plate-to-plate variation measurement
   - Replicates distributed across plates (not all on same plate)
   - ⚠️ **Controls:** v10 does not yet include control samples (4 per plate required)

3. **v6-Style Output Columns**
   - Standardized column names and units
   - Phosphate decomposed into K₂HPO₄ and NaH₂PO₄
   - Unit conversions: CoCl2 in µM (not mM), PQQ in nM (not mM)
   - MPOB_ condition prefix (MaxPro OptBlock)

4. **Schema Validation**
   - All outputs validated against LinkML schema
   - Automated quality checks
   - Validation report generated

---

## Pipetting Constraints (UPDATED 2026-01-28)

### Minimum Transfer Volume: 10 µL

**Reason:** Automation team (Randy) feedback shows high pipetting errors below 10 µL

**Impact on Concentration Ranges:**
- CoCl2 minimum raised from 0.1 µM to 0.2 µM (2× increase)
- Succinate minimum raised from 0 mM to 0.4 mM
- PQQ minimum raised from 0 nM to 50 nM

**Stock Concentrations:**
- All stocks prepared at 10× final concentration
- Minimum transfer volume calculation: Transfer = (Final_Conc / Stock_Conc) × Total_Volume
- With 10× stocks and 500 µL final volume: Min_Transfer = (Min_Conc / (10 × Min_Conc)) × 500 µL = 50 µL
- But for very low concentrations, need higher stock multipliers or accept limitations

---

## Factor Concentration Ranges

| Factor | Min | Max | Unit | Display Unit | Change from v8 | Stock Calc |
|--------|-----|-----|------|--------------|----------------|------------|
| **Total_Phosphate** | 0.5 | 50 | mM | mM | - | 10× → 5-500 mM stock |
| **(NH4)2SO4** | 1 | 100 | mM | mM | - | 10× → 10-1000 mM stock |
| **CoCl2** | 0.0002 | 0.1 | mM | **µM** | **Min: 0.0001→0.0002** | 10× → 0.002-1 mM stock |
|  | (0.2 µM) | (100 µM) |  |  | **(0.1→0.2 µM)** | (2-1000 µM stock) |
| **Succinate** | 0.4 | 150 | mM | mM | **Min: 0→0.4** | 10× → 4-1500 mM stock |
| **Methanol** | 15 | 500 | mM | mM | - | 10× → 150-5000 mM stock |
| **PQQ** | 0.00005 | 0.005 | mM | **nM** | **Min: 0→0.00005** | 10× → 0.0005-0.05 mM stock |
|  | (50 nM) | (5000 nM) |  |  | **(0→50 nM)** | (500-50000 nM stock) |

**Critical Constraints:**
- **Succinate minimum:** 0.4 mM (not 0) - Required for pipetting accuracy
- **CoCl2 display:** Always report in µM (0.0002-0.1 mM = 0.2-100 µM)
- **PQQ display:** Always report in nM (0.00005-0.005 mM = 50-5000 nM)

**Fixed Components (not varied):**
- MgSO₄·7H₂O: 1 mM
- FeSO₄·7H₂O: 0.01 mM (10 µM)
- Trace elements (Zn, Mn, Cu, Mo, W): MP medium concentrations
- Vitamins (Biotin, Thiamin): Standard MP concentrations

**Excluded Components (NEW in v10):**
- ✗ **CaCl₂** (calcium) - Removed per experimental requirements
- ✗ **Citrate** - Removed per experimental requirements
- ✗ **Rare earth elements** (Nd, Pr) - Not included in v10

---

## Replicate Design

### Structure

- **Total wells:** 288 (3 plates × 96 wells)
- **Experimental wells:** 276 (69 unique conditions × 4 replicates)
- **Control wells:** 12 ctrl_media (4 per plate × 3 plates)

**v10 Implementation:**
- ✅ 69 unique conditions × 4 replicates = 276 experimental runs
- ✅ 12 ctrl_media control wells (baseline inoculated medium)

### Randomized Well Positions (NEW in v10)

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

### Control Samples (v10 Strategy)

**In Design:** 4 ctrl_media wells per plate (12 total)

**ctrl_media wells:**
- Baseline inoculated medium (standard MP_plus formulation)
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

**Plate Layout:**
```
Plate 1: 92 experimental wells + 4 ctrl_media = 96 wells
Plate 2: 92 experimental wells + 4 ctrl_media = 96 wells
Plate 3: 92 experimental wells + 4 ctrl_media = 96 wells
```

**Split-Plate Workflow:**
- Prepare 1ml of each designed condition
- Split into 2 plates (0.5ml each)
  - Plate A (+bacteria): ctrl_media / ctrl_positive
  - Plate B (-bacteria): ctrl_negative

---

## Required Output Columns (v6 Style)

### Primary Output: `pipetting_protocol_v10.csv`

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
| **Methanol_mM** | float | Methanol (mM) | `150.0` |
| **PQQ_nM** | float | **PQQ in nM** | `2500.0` |

**Important:**
- CoCl2 in **µM** (not mM) - convert from design matrix
- PQQ in **nM** (not mM) - convert from design matrix
- Phosphate decomposed into K₂HPO₄ and NaH₂PO₄ (ratio 1:1.3)
- Condition IDs use **MPOB_** prefix (not LHS_ or Condition_)

### Additional Outputs

1. **design_matrix_v10.csv**
   - 69 unique conditions × 6 factors
   - All concentrations in mM (as in design space)
   - No replicates, no metadata columns

2. **replicate_mapping_v10.csv**
   - Run_ID, Condition_ID, MPOB_Condition_Number, Replicate, Plate, Well

3. **block_assignments_v10.csv**
   - Plate, Well, Condition_ID, Replicate, Block

4. **complete_formulations_v10.json**
   - Full JSON with metadata and all formulations

5. **stock_solutions_v10.tsv**
   - Stock preparation recipes (10× concentration)

6. **phosphate_stock_recipe.tsv**
   - K₂HPO₄ + NaH₂PO₄ stock formula

7. **data_collection_template_v10.csv**
   - Template for recording OD600 measurements

8. **design_quality_metrics_v10.yaml**
   - MaxPro criterion, convergence, constraint satisfaction

9. **validation_report_v10.yaml**
   - LinkML schema validation results

10. **README_v10.md** and **DESIGN_CRITERIA_v10.md**
    - Comprehensive documentation

---

## Design Constraints

### 1. Osmolarity Constraint

```
Total_Phosphate × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 ≤ 800 mOsm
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

### Validation Report

Generated as `validation_report_v10.yaml` with:
- Status: PASS/FAIL
- Number of errors
- Detailed error messages
- Column validation summary

---

## Implementation Checklist

- [ ] Generate 69 unique conditions with MaxPro optimization
- [ ] Expand to 4 replicates per condition (276 total runs)
- [ ] Distribute replicates across 3 plates (round-robin)
- [ ] Apply concentration range updates (CoCl2, Succinate, PQQ minimums)
- [ ] Generate v6-style pipetting protocol with all required columns
- [ ] Decompose phosphate into K₂HPO₄ and NaH₂PO₄
- [ ] Convert CoCl2 to µM and PQQ to nM
- [ ] Use MPOB_ condition prefix
- [ ] Validate against LinkML schema
- [ ] Generate all 10+ output files
- [ ] Create comprehensive documentation
- [ ] Package as tarball

---

## Expected Quality Metrics

- **MaxPro criterion:** ≥ 3.0 (good space-filling)
- **Optimization convergence:** TRUE
- **Constraint satisfaction:** 100%
- **Schema validation:** PASS
- **Replicate distribution:** Each condition on ≥2 plates

---

## References

- MaxPro criterion: Joseph & Hung (2008) Biometrika
- Optimal blocking: Johnson et al. (2016) J. Quality Technology
- MP medium formulation: Hou et al. (2008) J. Bacteriol.
- Pipetting constraints: Laboratory automation team feedback (2026-01-26)
- v6 design: Previous validated design with standardized columns

---

**Generated:** 2026-01-28
**Author:** MicroGrowAgents Team
**Version:** v10
