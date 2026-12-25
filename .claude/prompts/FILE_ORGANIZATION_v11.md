# File Organization - v11 Design

**Version:** v11 (2026-02-10)
**Based on:** v10 with extended methanol range and citrate addition

---

## Design Prompt

**Location:** `.claude/prompts/GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v11.md`

**Key Parameters:**
- 69 unique conditions × 4 replicates = 276 runs
- 6 variable factors (same as v10)
- **Methanol: 15-1000 mM** (extended from 15-500 mM)
- **Citrate: 0.5 mM (fixed)** (added from v10 exclusion)
- 3 plates (92 experimental + 4 control wells each)
- MaxPro OptBlock design

---

## Output Files Structure

### Design Files (in output directory)

**Core Design:**
1. `design_matrix_v11.csv` - 69 unique conditions, 6 factors
2. `pipetting_protocol_v11.csv` - 276 runs with plate/well assignments
3. `replicate_mapping_v11.csv` - Condition to replicate mapping
4. `block_assignments_v11.csv` - Optimal blocking structure

**Stock Solutions:**
5. `stock_solutions_v11.tsv` - All stock preparations (10×)
6. `phosphate_stock_recipe.tsv` - K₂HPO₄ + NaH₂PO₄ recipe
7. **`citrate_stock_recipe.tsv`** - Sodium citrate recipe **(NEW in v11)**

**Data Collection:**
8. `data_collection_template_v11.csv` - OD600 measurement template

**Quality & Validation:**
9. `design_quality_metrics_v11.yaml` - MaxPro criterion, convergence
10. `validation_report_v11.yaml` - LinkML schema validation

**Documentation:**
11. `complete_formulations_v11.json` - Full JSON with metadata
12. `README_v11.md` - Comprehensive experiment guide
13. `DESIGN_CRITERIA_v11.md` - Rationale and constraints

**Package:**
14. `MP_latinhypercube_v11_maxprooptblock_long_YYYYMMDD.tar.gz` - Complete package

---

## Column Definitions

### pipetting_protocol_v11.csv

**Metadata Columns:**
- `Plate` - Plate identifier (Plate_1, Plate_2, Plate_3)
- `Well` - Well position (A1-H12)
- `Condition_ID` - MPOB_001 to MPOB_069
- `MPOB_Condition_Number` - 1 to 69
- `Type` - experimental or ctrl_media
- `Replicate` - 1 to 4
- `Volume_ml` - Total well volume (0.5 mL)
- `Transfer_ml` - Transfer volume (~0.48 mL)

**Concentration Columns:**
- `Total_Phosphate_mM` - Total phosphate (0.5-50 mM)
- `K2HPO4_mM` - Dibasic phosphate
- `NaH2PO4_mM` - Monobasic phosphate
- `(NH4)2SO4_mM` - Ammonium sulfate (1-100 mM)
- `CoCl2_uM` - Cobalt chloride (0.2-100 µM) *in µM*
- `Succinate_mM` - Sodium succinate (0.4-150 mM)
- `Methanol_mM` - Methanol (15-1000 mM) **[EXTENDED in v11]**
- `PQQ_nM` - PQQ (50-5000 nM) *in nM*
- **`Citrate_mM`** - Sodium citrate (0.5 mM fixed) **[NEW in v11]**

---

## Key Differences from v10

| Aspect | v10 | v11 |
|--------|-----|-----|
| **Methanol max** | 500 mM | **1000 mM** |
| **Citrate** | Excluded | **0.5 mM (fixed)** |
| **Output columns** | 16 | **17** (+Citrate_mM) |
| **Stock recipes** | 6 files | **7 files** (+citrate) |
| **Osmolarity formula** | No citrate | **Includes citrate** |

---

## File Naming Convention

All v11 files use consistent naming:
- **Design files:** `[name]_v11.[ext]`
- **Tarballs:** `MP_latinhypercube_v11_maxprooptblock_long_YYYYMMDD.tar.gz`
- **Prefix:** MPOB_ (MaxPro OptBlock)
- **Date format:** YYYYMMDD (e.g., 20260210)

---

## Directory Structure

```
outputs/plate_designs/v11/
├── design_matrix_v11.csv
├── pipetting_protocol_v11.csv
├── replicate_mapping_v11.csv
├── block_assignments_v11.csv
├── stock_solutions_v11.tsv
├── phosphate_stock_recipe.tsv
├── citrate_stock_recipe.tsv          # NEW
├── data_collection_template_v11.csv
├── design_quality_metrics_v11.yaml
├── validation_report_v11.yaml
├── complete_formulations_v11.json
├── README_v11.md
├── DESIGN_CRITERIA_v11.md
└── MP_latinhypercube_v11_maxprooptblock_long_20260210.tar.gz
```

---

## Version History

- **v6** - Initial validated design with standardized columns
- **v7** - Latin Hypercube Sampling, replicates added
- **v8** - MaxPro OptBlock, no replicates
- **v10** - MaxPro OptBlock with replicates, 10µL minimum pipetting
- **v11** - Extended methanol range (→1000 mM), citrate added (0.5 mM)

---

## Design Parameters Summary

**Organism:** *Methylorubrum extorquens* AM-1
**Base Medium:** MP medium
**Design Type:** MaxPro Optimal + Optimal Blocking
**Replicates:** 4 per condition
**Total Runs:** 276 (69 conditions × 4 reps)
**Controls:** 12 ctrl_media (4 per plate)
**Plates:** 3 (96 wells each)

**Variable Factors (6):**
1. Total Phosphate: 0.5-50 mM
2. (NH₄)₂SO₄: 1-100 mM
3. CoCl₂: 0.2-100 µM
4. Succinate: 0.4-150 mM
5. **Methanol: 15-1000 mM** ← Extended
6. PQQ: 50-5000 nM

**Fixed Components:**
- MgSO₄: 1 mM
- FeSO₄: 10 µM
- **Citrate: 0.5 mM** ← NEW
- Trace elements: Standard MP
- Vitamins: Standard MP

**Excluded:**
- CaCl₂ (calcium competition with lanthanides)
- Rare earth elements (lanthanide depletion experiment)

---

## Schema Validation

All files validated against:
`src/microgrowagents/schema/experimental_design_schema.yaml`

**v11 Additions:**
- Citrate_mM field (float, fixed at 0.5)
- Methanol_mM max increased to 1000

---

**Generated:** 2026-02-10
**Author:** MicroGrowAgents Team
