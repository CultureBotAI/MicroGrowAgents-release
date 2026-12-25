# MaxPro OptBlock Design Generation - v13

**Organism:** *Methylorubrum extorquens* AM-1
**Medium Base:** MP medium
**Design Method:** Maximum Projection Optimal with Optimal Blocking and Replicates
**Version:** v13 (2026-02-13)
**Purpose:** Agentic optimization design incorporating v12 experimental results and enhanced trace metal formulation

---

## Revision Summary (v13 vs v12)

This design incorporates data-driven optimization from v10/v12 experimental analysis and enhanced trace metal formulation.

### Key Changes

1. **Neodymium (Nd) Lanthanide Component**
   - Previous (v12): 2 µM NdCl₃ (fixed) - XoxF-MDH cofactor
   - Updated (v13): **VARIABLE 0-5 µM** - Optimize lanthanide requirement
   - Rationale:
     - v12 results showed variable REE depletion across conditions
     - Test lanthanide-dependent vs lanthanide-independent growth
     - Identify minimal Nd concentration for XoxF activation
     - Characterize dose-response for lanthanide uptake
   - Form: NdCl₃ (neodymium chloride)

2. **Citrate Concentration Refinement**
   - Previous (v12): 45.6 µM (0.0456 mM) - Updated baseline
   - Updated (v13): **VARIABLE 0-100 µM (0-0.1 mM)** - Optimize chelation balance
   - Rationale:
     - Balance trace metal bioavailability vs lanthanide chelation
     - Test minimal citrate needed for Fe/Zn/Cu availability
     - Characterize citrate-lanthanide competition
     - Data-driven range from metal chelation studies
   - Form: Sodium citrate (trisodium citrate dihydrate)

3. **Data-Driven Factor Range Updates** (from v10/v12 analysis)
   - **Phosphate**: 15-75 mM (was 0.5-50 mM in v11)
     - v10 peak at upper boundary → extend range upward
     - Better characterization of phosphate limitation
   - **Ammonium sulfate**: 30-150 mM (was 1-100 mM in v11)
     - v10 peak at upper boundary → extend range upward
     - Capture nitrogen saturation effects
   - **Succinate**: 0.8-150 mM (maintained from v12)
     - Good coverage, strong growth at low concentrations
   - **Methanol**: 55-225 mM (was 15-750 mM in v11)
     - v10 optimal ~140.76 mM, refocus around this range
     - Avoid toxicity range (>560 mM) for growth optimization
   - **CoCl2**: 0.2-100 µM (maintained)
     - Good coverage from v10 results
   - **PQQ**: 50-5000 nM (maintained)
     - Adequate range from v10 results

4. **Enhanced Trace Metal Formulation**
   - Previous (v12): Protocol-specified fixed concentrations
   - Updated (v13): **VERIFIED BIOAVAILABILITY** with citrate variation
   - Trace metals (fixed concentrations):
     - Zn: 1.2 µM
     - Mn: 1 µM
     - Fe: 18 µM
     - Mo: 2 µM
     - Cu: 1 µM
     - W: 0.33 µM
   - Rationale: Test citrate's role in metal bioavailability with varied citrate levels

5. **Buffer System**
   - Maintained (v12): PIPES (30 mM, pH 6.75)
   - Explicit pH control for reproducibility

6. **Magnesium Source**
   - Maintained (v12): MgCl₂·6H₂O (0.5 mM)
   - Replaces MgSO₄ to reduce sulfate load

---

## Factor Concentration Ranges

### Variable Factors (8 factors - **2 NEW in v13**)

| Factor | Min | Max | Unit | Display Unit | Change from v12 | Stock Calc |
|--------|-----|-----|------|--------------|-----------------|------------|
| **Total_Phosphate** | 15 | 75 | mM | mM | **Min: 0.5→15** | 10× → 150-750 mM stock |
| **(NH4)2SO4** | 30 | 150 | mM | mM | **Min: 1→30, Max: 100→150** | 10× → 300-1500 mM stock |
| **CoCl2** | 0.0002 | 0.1 | mM | **µM** | - | 10× → 0.002-1 mM stock |
|  | (0.2 µM) | (100 µM) |  |  |  | (2-1000 µM stock) |
| **Succinate** | 0.8 | 150 | mM | mM | **Min: 0.4→0.8** | 10× → 8-1500 mM stock |
| **Methanol** | 55 | 225 | mM | mM | **Range: 15-750→55-225** | 10× → 550-2250 mM stock |
| **PQQ** | 0.00005 | 0.005 | mM | **nM** | - | 10× → 0.0005-0.05 mM stock |
|  | (50 nM) | (5000 nM) |  |  |  | (500-50000 nM stock) |
| **NdCl₃** | 0 | 0.005 | mM | **µM** | **NEW: Fixed→Variable** | 10× → 0-0.05 mM stock |
|  | (0 µM) | (5 µM) |  |  |  | (0-50 µM stock) |
| **Citrate** | 0 | 0.1 | mM | **µM** | **NEW: Fixed→Variable** | 10× → 0-1 mM stock |
|  | (0 µM) | (100 µM) |  |  |  | (0-1000 µM stock) |

**Critical Constraints:**
- **Methanol range:** Refocused 55-225 mM (captures optimal without toxicity)
- **Neodymium:** 0-5 µM (test lanthanide-dependent growth)
- **Citrate:** 0-100 µM (optimize chelation balance)
- **Phosphate/Ammonium:** Extended ranges based on v10 boundary peaks

### Fixed Components (Maintained from v12)

| Component | Concentration | Form | Note |
|-----------|---------------|------|------|
| **PIPES** | 30 mM | pH 6.75 | Buffer |
| **MgCl₂** | 0.5 mM | MgCl₂·6H₂O | Magnesium source |
| **Trace Metals** | See v12 | Various | Zn, Mn, Fe, Mo, Cu, W |

---

## Pipetting Constraints

### Minimum Transfer Volume: 10 µL

**Reason:** Automation team feedback shows high pipetting errors below 10 µL

**Impact on Concentration Ranges:**
- All minima set to allow ≥10 µL transfers with 10× stocks
- 500 µL final volume per well
- Minimum transfer = 10 µL → Minimum final concentration = (10 µL / 500 µL) × Stock_Conc

**Stock Concentrations:**
- All stocks prepared at **10× final concentration**
- New stocks for v13:
  - **NdCl₃**: 0-50 µM (10×) → 0-5 µM final
  - **Citrate**: 0-1000 µM (10×) → 0-100 µM final

---

## Design Parameters

### MaxPro Optimal Blocking Design

**Algorithm:** Maximum Projection Criterion with Optimal Blocking

**Parameters:**
- **Number of conditions:** 69 unique conditions
- **Number of factors:** 8 (6 from v11 + 2 new in v13)
- **Number of replicates:** 4 per condition
- **Total experimental runs:** 276 (69 × 4)
- **Blocking strategy:** Distribute replicates across 3 plates (round-robin)
- **Control wells:** 4 ctrl_media per plate (12 total)
- **Total wells:** 288 (276 experimental + 12 control)

**Optimization Criteria:**
- **MaxPro criterion:** ≥3.0 (space-filling quality)
- **Constraint satisfaction:** 100%
- **Osmolarity limit:** ≤800 mOsm (all conditions)

---

## Plate Layout

### 3 × 96-well plates

**Distribution:**
- **Plate 1:** 92 experimental + 4 ctrl_media = 96 wells
- **Plate 2:** 92 experimental + 4 ctrl_media = 96 wells
- **Plate 3:** 92 experimental + 4 ctrl_media = 96 wells

**Control Well Positions:** (same random positions on all 3 plates)
- Example: B3, D7, F11, H5 (randomized, fixed across plates)

**Replicate Distribution:**
- Round-robin: Condition 1 → Plates 1,2,3,1; Condition 2 → Plates 2,3,1,2; etc.
- Ensures each condition appears on ≥2 plates for plate effect detection

---

## Output Files (11 files total)

### 1. Master Design File
**File:** `plate_designs_v13_maxprooptblock_long.tsv`

**Columns (31 total):**
- Plate identifiers: `Plate`, `Well`, `Plate_Number`
- Condition identifiers: `Condition_ID`, `MPOB_Condition_Number`, `Replicate`, `Type`
- Variable factors (8): `Total_Phosphate_mM`, `(NH4)2SO4_mM`, `CoCl2`, `Succinate_mM`, `Methanol_mM`, `PQQ`, `NdCl3_uM`, `Citrate_uM` **(2 NEW)**
- Fixed components: `PIPES_mM`, `MgCl2_mM`, trace metals
- Derived: `Total_Volume_ml`, `Osmolarity_mOsm`
- Stock decomposition: `K2HPO4_mM`, `NaH2PO4_mM`

### 2-4. Individual Plate Files
**Files:** `plate1.tsv`, `plate2.tsv`, `plate3.tsv`
- Same columns as master design
- Filtered to 96 wells per plate

### 5. Pipetting Protocol
**File:** `pipetting_protocol_v13.tsv`
- Step-by-step liquid handling instructions
- Includes **Citrate_mM** and **NdCl3_uM** columns **(NEW in v13)**
- Compatible with Hamilton liquid handler

### 6. Stock Solutions
**File:** `stock_solutions_v13.tsv`
- All reagent stock concentrations
- Preparation instructions
- Includes **NdCl₃ and Citrate stocks** **(NEW)**

### 7. Phosphate Stock Recipe
**File:** `phosphate_stock_recipe_v13.tsv`
- K₂HPO₄ and NaH₂PO₄ amounts for buffered phosphate

### 8. Data Collection Template
**File:** `data_collection_template_v13.tsv`
- Pre-formatted for OD600 measurements
- Timepoint columns: `OD600_t1`, `OD600_t2`, `OD600_t3`
- Additional columns for **REE depletion**: `Nd_uM_t1`, `Nd_uM_t2`, `Nd_uM_t3` **(IMPORTANT for v13)**

### 9. Hamilton Transfer Instructions
**File:** `hamilton_transfer_instructions_v13.tsv`
- Automation-ready transfer list
- Includes **NdCl₃ and Citrate** pipetting steps **(NEW)**

### 10. Validation Report
**File:** `validation_report_v13.yaml`
- LinkML schema validation results
- Constraint check summary
- Error/warning messages

### 11. README
**File:** `README_v13.md`
- Design overview
- v13 changes summary
- Usage instructions
- File descriptions

---

## Validation Requirements

### Schema Validation (LinkML)
- Validate against `src/microgrowagents/schema/plate_design_schema.yaml`
- All columns present and correctly typed
- Enum values valid

### Constraint Validation

1. **Osmolarity:** All conditions ≤800 mOsm
2. **Factor ranges:** All concentrations within specified min/max
3. **Well identifiers:** Valid A1-H12 format
4. **Plate identifiers:** Plate_1, Plate_2, Plate_3
5. **Condition IDs:** MPOB_001 through MPOB_069
6. **Replicate counts:** Each condition has exactly 4 replicates
7. **Control wells:** 4 per plate, same positions across plates
8. **Total wells:** 288 (276 experimental + 12 control)
9. **New in v13:**
   - **NdCl₃ range:** 0-5 µM
   - **Citrate range:** 0-100 µM
   - **Citrate-Lanthanide balance:** Monitor for chelation effects

### Validation Checks

1. **Plate pattern:** `Plate_1`, `Plate_2`, `Plate_3`
2. **Well pattern:** `A1`-`H12`
3. **Condition_ID pattern:** `MPOB_001`-`MPOB_069`
4. **MPOB_Condition_Number range:** 1-69
5. **Replicate range:** 1-4
6. **Type enum:** `experimental`, `ctrl_media`
7. **Concentration non-negativity:** All concentrations ≥ 0
8. **Volume ranges:** 0 < Volume_ml ≤ 2.0
9. **New columns present:** `NdCl3_uM`, `Citrate_uM` **(v13)**

### Validation Report

Generated as `validation_report_v13.yaml` with:
- Status: PASS/FAIL
- Number of errors
- Detailed error messages
- Column validation summary

---

## Implementation Checklist

### Data-Driven Updates
- [ ] Update phosphate range: 15-75 mM (v10 boundary peak)
- [ ] Update ammonium range: 30-150 mM (v10 boundary peak)
- [ ] Refocus methanol range: 55-225 mM (around v10 optimal)
- [ ] Maintain succinate range: 0.8-150 mM (good coverage)

### New Variable Factors
- [ ] Add NdCl₃ as variable: 0-5 µM (lanthanide optimization)
- [ ] Add Citrate as variable: 0-100 µM (chelation optimization)
- [ ] Update factor count: 6 → 8 factors
- [ ] Create NdCl₃ stock solution (10× = 0-50 µM)
- [ ] Create Citrate stock solution (10× = 0-1000 µM)

### Design Generation
- [ ] Generate 69 unique conditions with MaxPro (8 factors)
- [ ] Verify osmolarity ≤800 mOsm with new factors
- [ ] Expand to 4 replicates per condition (276 total)
- [ ] Distribute replicates across 3 plates (round-robin)

### Output Generation
- [ ] Generate v6-style pipetting protocol with NdCl3_uM and Citrate_uM columns
- [ ] Decompose phosphate into K₂HPO₄ and NaH₂PO₄
- [ ] Convert CoCl2 to µM, PQQ to nM, NdCl₃ to µM, Citrate to µM
- [ ] Use MPOB_ condition prefix
- [ ] Create NdCl₃ and Citrate stock recipes
- [ ] Update data collection template for REE measurements
- [ ] Validate against LinkML schema
- [ ] Generate all 11 output files
- [ ] Create comprehensive v13 documentation
- [ ] Package as tarball

---

## Expected Quality Metrics

- **MaxPro criterion:** ≥3.0 (good space-filling in 8-dimensional space)
- **Optimization convergence:** TRUE
- **Constraint satisfaction:** 100% (critical with 8 factors)
- **Schema validation:** PASS
- **Replicate distribution:** Each condition on ≥2 plates
- **Osmolarity check:** All conditions ≤800 mOsm
- **Factor coverage:** Uniform sampling across all 8 dimensions

---

## Important Notes for v13

### Neodymium (Lanthanide) Addition
- **Stock preparation:** 50 µM NdCl₃ stock (10×)
  - MW: 358.7 g/mol (NdCl₃·6H₂O)
  - For 100 mL: 1.79 mg
  - Store at room temperature
  - Stable in solution
- **Biological significance:**
  - XoxF methanol dehydrogenase requires lanthanide cofactor
  - Test lanthanide-dependent vs -independent growth
  - Characterize minimal Nd for XoxF activation

### Citrate Chelation Balance
- **Stock preparation:** 1000 µM (1 mM) citrate stock (10×)
  - Form: Trisodium citrate dihydrate (Na₃C₆H₅O₇·2H₂O)
  - MW: 294.10 g/mol
  - For 100 mL: 29.4 mg
- **Biological significance:**
  - Balance trace metal bioavailability vs lanthanide chelation
  - Test minimal citrate for Fe/Zn/Cu availability
  - Characterize citrate-lanthanide competition
  - Critical for interpreting REE depletion results

### Data Collection Requirements
- **Growth measurements:** OD600 at 3 timepoints (t1, t2, t3)
- **REE depletion measurements:** Nd concentration (µM) at 3 timepoints **(CRITICAL for v13)**
  - Arsenazo III assay or ICP-MS
  - Track lanthanide uptake/depletion
  - Compare to media composition (designed NdCl₃ levels)

### Validation with Biochemical Constraints
- **Calcium exclusion maintained:** No CaCl₂ (prevents Ca-Ln competition)
- **Citrate below high-chelation threshold:** Max 100 µM << 5000 µM (5 mM)
- **Lanthanide optimization:** Variable Nd enables dose-response analysis
- **Compatible with validation framework:** All constraints satisfied

---

## Output Directory Structure

```
data/designs/MP_latinhypercube/plate_designs_v13_maxprooptblock_long/
├── plate_designs_v13_maxprooptblock_long.tsv
├── plate1.tsv
├── plate2.tsv
├── plate3.tsv
├── pipetting_protocol_v13.tsv
├── stock_solutions_v13.tsv
├── phosphate_stock_recipe_v13.tsv
├── data_collection_template_v13.tsv
├── hamilton_transfer_instructions_v13.tsv
├── validation_report_v13.yaml
└── README_v13.md
```

**Tarball:** `MP_latinhypercube_v13_maxprooptblock_long_YYYYMMDD.tar.gz` (at repository root)

---

## References

- MaxPro criterion: Joseph & Hung (2008) Biometrika
- Optimal blocking: Johnson et al. (2016) J. Quality Technology
- MP medium formulation: Hou et al. (2008) J. Bacteriol.
- XoxF lanthanide requirement: Keltjens et al. (2014) Appl. Microbiol. Biotechnol.
- v10 experimental results: outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/
- v12 design: Previous validated design with Nd as fixed component
- Citrate chelation: Standard microbial media formulations
- REE depletion assay: Arsenazo III colorimetric method

---

**Generated:** 2026-02-13
**Author:** MicroGrowAgents Team
**Version:** v13
**Previous Versions:** v12 (2026-02-11), v11 (2026-02-10), v10 (2026-01-28)
