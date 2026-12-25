---
task: Suggest Additional Ingredients for Neodymium Depletion Enhancement
organism: Methylorubrum extorquens AM-1
base_medium: MP (Methylobacterium Pink) medium v2/v8 experimental design
goal: Exceed 92% Nd depletion while maintaining growth (OD₆₀₀ > 1.5)
constraints: Compatible with existing MP medium, no precipitation issues
version: v4 (Baseline correction: v2/v8 experimental design, NOT single formulation)
critical_corrections: Baseline understanding corrected, alternate ingredients capability added
---

# Additional Ingredient Recommendations for Enhanced Neodymium Depletion (v4 - Baseline Corrected)

## ⚠️ CRITICAL: v4 Baseline Correction

**MAJOR UPDATE FROM v3:** The baseline is the **MP medium v2/v8 experimental design** (Latin Hypercube Sampling with MaxPro optimization), NOT a single formulation like MP-Nd-10.

### What This Means

**The baseline is a 276-condition experimental design that includes:**

1. **FIXED ingredients** - Present in ALL 276 conditions at constant concentrations
2. **VARIED ingredients** - Systematically tested across concentration ranges in 276 conditions
3. **EXCLUDED ingredients** - Deliberately NOT present (e.g., citrate 0 mM, CaCl₂ 0 µM)

### Critical Implications for Recommendations

**DO NOT recommend:**
- ❌ Ingredients already FIXED in baseline (e.g., Thiamin 0.5 µM, Biotin 0.05 µM, PIPES 30 mM)
- ❌ Ingredients already VARIED in baseline (e.g., Succinate 0-150 mM, PQQ 0-5000 nM, Phosphate 0.5-50 mM)
- ❌ Replacements for EXCLUDED ingredients with no replacement needed (e.g., malate for citrate when citrate is already 0 mM)

**DO recommend:**
- ✅ NEW ingredients NOT in baseline (neither fixed, varied, nor excluded)
- ✅ ALTERNATE chemical forms for existing baseline ingredients (e.g., MgSO₄ instead of MgCl₂)

---

## v4 Updates from v3

**Changes in v4:**
1. **Baseline corrected**: MP medium v2/v8 experimental design (276 conditions), NOT MP-Nd-10 single formulation
2. **Citrate status corrected**: Citrate is EXCLUDED at 0 mM (Ca-free design), NOT present at 12 mM
3. **Succinate status corrected**: Already VARIED (0-150 mM) in baseline, do NOT recommend adding
4. **PQQ status corrected**: Already VARIED (0-5000 nM) in baseline, testing biosynthesis vs. supplementation
5. **Thiamin/Biotin corrected**: Already FIXED at 0.5 µM and 0.05 µM, do NOT recommend adding
6. **Alternate ingredients added**: New capability to suggest chemical form variants with full formulas
7. **Section 2.2 added**: Complete baseline documentation (FIXED/VARIED/EXCLUDED)
8. **Section 4.6 added**: Alternate ingredients recommendation framework
9. **Examples updated**: Reflect correct baseline understanding

**What Changed from v3 Recommendations:**
- **Malate replacement**: NOT NEEDED (citrate already excluded at 0 mM, no replacement required)
- **Succinate addition**: NOT NEEDED (already varied 0-150 mM in 276 conditions)
- **PQQ optimization**: NOT NEEDED (already varied 0-5000 nM in 276 conditions)
- **Thiamin addition**: NOT NEEDED (already fixed at 0.5 µM in all 276 conditions)
- **Biotin addition**: NOT NEEDED (already fixed at 0.05 µM in all 276 conditions)
- **Focus shifts to**: Ingredients NOT in baseline (e.g., Niacin, Pantothenic Acid, Riboflavin, Fumarate, Formate, α-Ketoglutarate, Cobalamin)
- **New capability**: Suggest alternate chemical forms (e.g., MgSO₄ vs MgCl₂, Nd(NO₃)₃ vs NdCl₃)

---

## ⚠️ CRITICAL: v3 Corrections Still Apply

This prompt incorporates ALL critical corrections from v3:

1. **CITRATE OVER-CHELATION PREVENTED**: But now clarified - citrate is already EXCLUDED at 0 mM
2. **PQQ REMOVAL PREVENTED**: But now clarified - PQQ is already VARIED 0-5000 nM
3. **EVIDENCE HIERARCHY CORRECTED**: Domain expertise > genome > MediaDive (zero weight for trace cofactors)

---

## 1. Header & Objective

### Primary Goal
Recommend **ADDITIONAL ingredients** beyond the MP medium v2/v8 experimental design to further enhance neodymium (Nd) bioaccumulation and depletion by *Methylorubrum extorquens* AM-1.

### Current State (CORRECTED)
- **Baseline Performance:** 70-92% Nd depletion across 276 conditions (best conditions: 85-92%)
- **Growth Performance:** OD₆₀₀ 1.0-1.8 (healthy cell density, varies across conditions)
- **Experimental Design:** MP medium v2/v8 with 6 varied factors (Total_Phosphate, (NH₄)₂SO₄, CoCl₂, Succinate, Methanol, PQQ)
- **Design Method:** Latin Hypercube Sampling with MaxPro optimization (276 samples, 3 blocks)

### Target Outcomes
- **Primary:** Achieve >95% Nd depletion (improvement from 85-92% baseline range)
- **Alternative:** Accelerate depletion kinetics (reach 90% depletion faster than current 3-5 days)
- **Secondary:** Increase total Nd bioaccumulated per cell (higher intracellular concentration)

### Scope
This prompt guides the recommendation of:
1. **ADDITIONAL ingredients** NOT in the v2/v8 baseline (neither fixed, varied, nor excluded)
2. **ALTERNATE chemical forms** for existing baseline ingredients (e.g., MgSO₄ vs MgCl₂)

These are enhancements that can be:
- Added to the existing v2/v8 design at fixed concentrations (Strategy A)
- Tested in phased experiments (Strategy B)
- Incorporated into a new v9 design with expanded factors (Strategy C)
- Screened for superior chemical forms (Strategy D)

---

## 2. Current System Context (CORRECTED)

### 2.1 MP Medium v2/v8 Experimental Design Overview

**Design Type:** Latin Hypercube Sampling (LHS) with MaxPro criterion
**Total Conditions:** 276 samples across 3 plates (92 samples per block)
**Factors Varied:** 6 factors systematically tested
**Purpose:** Optimize growth conditions for lanthanide-dependent methylotrophy

**Performance Range Across 276 Conditions:**
- Nd depletion: 70-92% (best conditions: 85-92%)
- Growth (OD₆₀₀): 1.0-1.8
- Time to 90% depletion: 3-5 days
- pH stability: 6.8-7.0

**Constraints Applied:**
- Osmolarity: ≤800 mOsm/kg (satisfied: 120-799 mOsm, mean 623 mOsm)
- C:N ratio: 2-100 (satisfied: 2.0-99.8, mean 14.9)

---

### 2.2 Complete Baseline Specification (NEW)

**⚠️ CRITICAL: Read this section carefully before making recommendations**

The MP medium v2/v8 baseline has THREE categories of ingredients:

---

#### Category A: FIXED Ingredients (Present in ALL 276 conditions at constant concentrations)

**DO NOT recommend adding these (already present at constant levels):**

| Ingredient | Chemical Formula | Concentration | Unit | Role | Notes |
|-----------|------------------|---------------|------|------|-------|
| **PIPES** | C₈H₁₈N₂O₆S₂ | 30 | mM | pH buffer (pH 7.0) | Increased for stronger buffering without citrate |
| **Magnesium Chloride** | MgCl₂·6H₂O | 0.5 | mM | Essential Mg source | Can suggest ALTERNATES (e.g., MgSO₄·7H₂O) |
| **Thiamin (Vitamin B1)** | C₁₂H₁₇ClN₄OS·HCl | 0.5 | µM | TPP cofactor precursor | **ALREADY SUPPLEMENTED** |
| **Biotin (Vitamin H)** | C₁₀H₁₆N₂O₃S | 0.05 | µM | Carboxylase cofactor | **ALREADY SUPPLEMENTED** |
| **Methanol** | CH₃OH | 150 | mM | Primary C1 carbon source | In some designs varied 15-500 mM |
| **Manganese Chloride** | MnCl₂·4H₂O | 1 | µM | Trace element (Mn) | Can suggest alternates |
| **Ammonium Heptamolybdate** | (NH₄)₆Mo₇O₂₄·4H₂O | 2 | µM | Trace element (Mo) | Can suggest alternates |
| **Copper Sulfate** | CuSO₄·5H₂O | 1 | µM | Trace element (Cu) | Can suggest alternates |
| **Sodium Tungstate** | Na₂WO₄·2H₂O | 0.33 | µM | Trace element (W) | Can suggest alternates |

**Key Points:**
- Thiamin and Biotin are ALREADY supplemented at constant levels → **DO NOT recommend adding**
- Methanol is fixed at 150 mM (or varied 15-500 mM in some designs) → **DO NOT recommend adjusting**
- PIPES is increased to 30 mM for stronger buffering → **DO NOT recommend changing**
- **CAN recommend:** Alternate chemical forms (e.g., MgSO₄ instead of MgCl₂)

---

#### Category B: VARIED Ingredients (Experimentally tested across concentration ranges in 276 conditions)

**DO NOT recommend adding or optimizing these (already being tested):**

| Ingredient | Chemical Formula | Range Tested | Unit | Role | Notes |
|-----------|------------------|--------------|------|------|-------|
| **Total Phosphate** | K₂HPO₄ + NaH₂PO₄ (fixed ratio) | 0.5-50 | mM | P source + buffering | **ALREADY VARIED** |
| **Ammonium Sulfate** | (NH₄)₂SO₄ | 1-100 | mM | N + S source | **ALREADY VARIED** |
| **Iron(II) Sulfate** | FeSO₄·7H₂O | 0.5-20 | µM | Essential Fe source | Tested separately |
| **Zinc Sulfate** | ZnSO₄·7H₂O | 0.5-5 | µM | Essential Zn source | Tested separately |
| **Neodymium Chloride** | NdCl₃·6H₂O | 1-10 | µM | XoxF cofactor | Tested separately |
| **Cobalt Chloride** | CoCl₂·6H₂O | 0.1-100 | µM | Co for B12 biosynthesis | **VARIED for biosynthesis** |
| **Disodium Succinate** | Na₂C₄H₄O₄·6H₂O | 0-150 | mM | Alternative C + TCA | **ALREADY VARIED** (0 = absent) |
| **PQQ** | C₁₄H₆N₂O₈ | 0-5000 | nM | Essential XoxF prosthetic group | **ALREADY VARIED** (0 = tests biosynthesis) |

**Key Points:**
- **Succinate is ALREADY varied (0-150 mM)** → **DO NOT recommend adding succinate**
- **PQQ is ALREADY varied (0-5000 nM)** → **DO NOT recommend optimizing PQQ**
  - 0 nM tests biosynthesis capability
  - 5000 nM tests maximum supplementation
- **CoCl₂ is varied (0.1-100 µM) for B12 biosynthesis**, but **cobalamin (B12) itself is NOT supplemented**
  - **CAN recommend:** Adding cobalamin (B12) directly if biosynthesis pathway incomplete
- **Phosphate is ALREADY varied (0.5-50 mM)** → **DO NOT recommend adjusting phosphate**
- **Ammonium Sulfate is ALREADY varied (1-100 mM)** → **DO NOT recommend adjusting**
- **CAN recommend:** Alternate chemical forms (e.g., Nd(NO₃)₃ instead of NdCl₃)

---

#### Category C: EXCLUDED Ingredients (Deliberately NOT present)

**DO NOT recommend adding these (excluded by design):**

| Ingredient | Chemical Formula | Concentration | Reason for Exclusion | Implications |
|-----------|------------------|---------------|---------------------|--------------|
| **Sodium Citrate** | Na₃C₆H₅O₇·2H₂O | **0 mM** | Strong Nd³⁺ chelator (Kd ~10⁻⁶ M) reduces bioavailability | **NO malate replacement needed** - citrate already excluded |
| **Calcium Chloride** | CaCl₂·2H₂O | **0 µM** | Ca-free design to force XoxF pathway (not MxaF-MDH) | Ultra-low Ca (<3 µM total) is CRITICAL |

**Key Points:**
- **Citrate is EXCLUDED at 0 mM** (Ca-free design to maximize Nd bioavailability)
  - **v3 ERROR CORRECTED:** NO malate replacement needed (citrate not present)
- **Calcium is EXCLUDED** (forces XoxF-dependent growth)
  - **NEVER recommend ingredients that increase Ca above 3 µM total**

---

### 2.3 What to Recommend (Focus Areas)

Based on the corrected baseline, recommend:

**ADDITIONAL Ingredients (NOT in baseline):**
1. **Vitamin cofactors NOT in baseline:**
   - Baseline has: Thiamin (B1), Biotin (B7)
   - NOT in baseline: **Niacin (B3), Pantothenic Acid (B5), Riboflavin (B2), Cobalamin (B12)**
   - **Recommendation opportunity:** Add vitamins NOT currently supplemented

2. **TCA cycle intermediates NOT varied:**
   - Baseline varies: Succinate (0-150 mM)
   - NOT in baseline: **Fumarate, α-Ketoglutarate, Malate, Citrate (0 mM)**
   - **Recommendation opportunity:** Add TCA intermediates to complement varied succinate

3. **Alternative carbon sources NOT varied:**
   - Baseline has: Methanol (fixed 150 mM or varied 15-500 mM), Succinate (varied 0-150 mM)
   - NOT in baseline: **Formate, Acetate, Methylamine**
   - **Recommendation opportunity:** Add alternative C sources

4. **Amino acids** (if genome shows auxotrophies):
   - NOT in baseline (no amino acids supplemented)
   - **Recommendation opportunity:** Add amino acids if biosynthesis pathways incomplete

**ALTERNATE Chemical Forms (for existing baseline ingredients):**
1. **Magnesium source:** MgCl₂·6H₂O (current) → **MgSO₄·7H₂O** (dual Mg+S benefit)
2. **Iron source:** FeSO₄·7H₂O (current) → **Fe(NH₄)₂(SO₄)₂·6H₂O** (more stable)
3. **Neodymium source:** NdCl₃·6H₂O (current) → **Nd(NO₃)₃·6H₂O** (highly soluble, Cl-free)
4. **Buffer:** PIPES (current) → **HEPES** (higher buffering at pH 7.0-7.5)
5. **Cobalt source:** CoCl₂·6H₂O (current) → **Co(NO₃)₂·6H₂O** (Cl-free)

---

### 2.4 Known Limitations & Bottlenecks (CORRECTED)

**Current Constraints:**
1. **Nd depletion plateau:** Best conditions achieve 85-92%, target is ≥95%
2. **Precipitation Risk:** Nd-phosphate forms at pH >6.8 (managed by pH control + citrate exclusion)
3. **Growth-Depletion Trade-off:** Higher Nd (>10 µM) may inhibit growth
4. **XoxF-MDH Saturation:** Possible enzyme saturation (PQQ varied to test this)
5. **Methylolanthanin Production:** Production rate/quantity unknown
6. **Depletion Kinetics:** Reaches plateau at 85-92% after 3-5 days

**Hypothesized Bottlenecks:**
- XoxF-MDH turnover rate may be limiting
- Methylolanthanin production may be insufficient
- Nd transport across cell membrane may be rate-limiting
- **Cofactor availability** (NAD+, CoA, FAD/FMN) may limit metabolism
- **TCA cycle flux** may be limiting (only succinate varied, not other intermediates)

---

## 3. Biological & Chemical Constraints

[Content mostly same as v3, but update Nd Bioavailability section]

### Key Biological Mechanisms to Support

#### 4. Nd Bioavailability Optimization (CORRECTED for v4)

**Challenges:**
- Nd-phosphate precipitation at pH >6.8 (Ksp ~10⁻²⁵)
- Over-chelation sequesters Nd from cellular uptake
- Under-complexation allows precipitation

**v4 Optimization Strategy (CORRECTED):**
- **Citrate is ALREADY EXCLUDED (0 mM)** in Ca-free design
  - NO malate replacement needed (v3 error corrected)
  - Citrate exclusion maximizes free Nd³⁺ for cellular uptake
- pH maintenance at 6.8-7.0 (PIPES buffer 30 mM)
- Avoid strong chelators (EDTA, DTPA, excess organic acids)
- Balance solubility vs. bioavailability

**Current Solution (v2/v8 design):**
- 0 mM citrate (excluded) → No over-chelation
- 30 mM PIPES buffer → Maintains pH 6.8-7.0
- Phosphate varied (0.5-50 mM) → Tests optimal P level to prevent precipitation
- **Result:** Free Nd³⁺ available for cellular uptake

### Chemical Compatibility Requirements

#### MUST AVOID (Critical Exclusions)

[Content mostly same as v3, but update strong chelators section]

**3. Strong Chelators**
- EDTA, EGTA, DTPA, HEDTA, NTA
- **Citrate (already excluded at 0 mM in baseline)**
- **Reason:** Sequester Nd³⁺ too tightly, prevent cellular uptake
- **v4 NOTE:** Citrate ALREADY excluded, no action needed

---

## 4. Ingredient Recommendation Framework

[Categories 1-5 remain mostly same as v3, but update Category 3]

### Category 3: Nd Solubility Maintainers (CORRECTED for v4)

**Goal:** Prevent precipitation WITHOUT over-chelation → maximize cellular uptake

**v4 NOTE:** Citrate is ALREADY EXCLUDED (0 mM) in baseline. No citrate replacement needed.

#### Candidate Types (v4 CORRECTED)

1. **pH Stabilizers**
   - Maintain pH 6.8-7.0 tightly (PIPES 30 mM already provides this)
   - Prevent pH drift that causes precipitation
   - **v4 NOTE:** PIPES buffer already optimized at 30 mM

2. **Weak Complexing Agents (Optional, if additional buffering desired)**
   - **ONLY IF NEEDED:** Weak organic acids with Kd >10⁻⁵ M
   - Examples: Malate, α-ketoglutarate, fumarate
   - **v4 NOTE:** NOT required for citrate replacement (citrate already 0 mM)
   - **Use case:** TCA cycle intermediate benefit, not chelation management

3. **Phosphate Management**
   - Non-precipitating phosphorus sources
   - Organic phosphates that release P slowly
   - **v4 NOTE:** Phosphate ALREADY varied (0.5-50 mM) in baseline

#### Evaluation Criteria (CORRECTED)
- **Primary:** Does NOT introduce over-chelation (Kd >10⁻⁶ M)?
- **Bioavailability:** Maintains Nd³⁺ uptake by cells?
- **Stability:** Doesn't sequester Nd permanently?
- **Growth:** Doesn't inhibit cell growth?

#### Example Targets (v4 CORRECTED)
- **✅ OPTIONAL: Malate, Fumarate, α-Ketoglutarate** (TCA intermediates, NOT citrate replacement)
  - Kd ~10⁻⁵ M (weak chelation)
  - Metabolic benefit (TCA cycle)
  - Citrate ALREADY excluded, so NOT needed for replacement
- **❌ NOT NEEDED: Citrate replacement** (citrate already 0 mM)
- **❌ NOT RECOMMENDED: Citrate addition** (excluded for good reason)

---

### Category 6: Alternate Chemical Forms (NEW)

**Goal:** Optimize chemical form of existing baseline ingredients for better solubility, stability, or bioavailability

**⚠️ NEW CAPABILITY:** This is a NEW recommendation category in v4

#### What Are Alternate Chemical Forms?

Alternate chemical forms are **different salts or hydration states** of the same element or compound. Examples:
- Magnesium: MgCl₂·6H₂O (current) → MgSO₄·7H₂O (alternate)
- Iron: FeSO₄·7H₂O (current) → Fe(NH₄)₂(SO₄)₂·6H₂O (alternate)
- Neodymium: NdCl₃·6H₂O (current) → Nd(NO₃)₃·6H₂O (alternate)
- Buffer: PIPES (current) → HEPES (alternate)

#### Why Recommend Alternates?

1. **Solubility:** Some forms dissolve better or remain stable longer
2. **Bioavailability:** Chelated vs. free ions, different uptake rates
3. **Dual nutrient sources:** E.g., MgSO₄ provides Mg + S
4. **Reduced precipitation:** Different counterions may reduce interactions
5. **Improved stability:** Some forms oxidize slower (e.g., ferrous ammonium sulfate vs ferrous sulfate)
6. **Chemical compatibility:** Avoid Cl⁻ excess or switch counterions

#### Candidate Types

1. **Metal Salts with Different Counterions**
   - Chloride → Nitrate, Sulfate, Acetate
   - Example: NdCl₃·6H₂O → Nd(NO₃)₃·6H₂O (Cl-free, highly soluble)
   - Example: MgCl₂·6H₂O → MgSO₄·7H₂O (dual Mg+S benefit)

2. **Different Hydration States**
   - Example: CoCl₂·6H₂O (current) → CoCl₂·2H₂O (alternate)
   - Example: FeSO₄·7H₂O (current) → FeSO₄·5H₂O (alternate)

3. **Stabilized Forms**
   - Example: FeSO₄·7H₂O (oxidizes) → Fe(NH₄)₂(SO₄)₂·6H₂O (more stable)
   - Example: CoCl₂ → Co-acetate (less reactive)

4. **Buffer Alternatives**
   - Example: PIPES (current, pKa 6.8) → HEPES (alternate, pKa 7.5)
   - Example: PIPES → MOPS (pKa 7.2)

5. **Chelated vs. Free Forms**
   - Example: FeSO₄ (free Fe) → Fe-EDTA (chelated Fe)
   - **⚠️ WARNING:** Avoid chelators that interfere with Nd³⁺ (use only for Fe if needed)

#### Recommendation Format for Alternates

For each alternate, provide:
1. **Current ingredient:** Name, formula, concentration
2. **Alternate ingredient:** Name, formula, suggested concentration
3. **Molecular weight comparison**
4. **Trade-offs:**
   - **Pros:** Benefits of alternate form
   - **Cons:** Drawbacks or risks
5. **Compatibility notes:** How alternate affects other ingredients
6. **Recommendation status:** GOOD ALTERNATE, EXPERIMENTAL, NOT RECOMMENDED

#### Example Alternate Recommendation

**Current Ingredient:** Magnesium Chloride (MgCl₂·6H₂O), 0.5 mM

**Alternate 1: Magnesium Sulfate**
- **Formula:** MgSO₄·7H₂O
- **Molecular Weight:** 246.48 g/mol (vs 203.30 g/mol for MgCl₂·6H₂O)
- **Concentration:** 0.5 mM (equimolar replacement)
- **Pros:**
  - Dual benefit: Provides Mg + S
  - Reduces reliance on (NH₄)₂SO₄ as sole S source
  - Good solubility
- **Cons:**
  - Adds sulfate (may interact if (NH₄)₂SO₄ is S-limited)
  - Slightly different osmolarity contribution
- **Compatibility:** Safe with Nd³⁺, no precipitation risk
- **Recommendation:** **GOOD ALTERNATE** (test in parallel with MgCl₂)

**Alternate 2: Magnesium Nitrate**
- **Formula:** Mg(NO₃)₂·6H₂O
- **Molecular Weight:** 256.41 g/mol
- **Concentration:** 0.5 mM
- **Pros:**
  - Highly soluble
  - Chloride-free (reduces Cl⁻ concentration)
  - May provide trace nitrogen
- **Cons:**
  - Adds nitrate (may affect nitrogen metabolism)
  - Less common in methylotroph media
- **Compatibility:** Safe, but monitor nitrogen balance
- **Recommendation:** **EXPERIMENTAL** (test if Cl⁻ reduction desired)

---

## 5. Recommendation Output Format

### Required Fields for ADDITIONAL Ingredients

[Content mostly same as v3, but add baseline status field]

**For EACH recommended ADDITIONAL ingredient, provide:**

1. **Ingredient Name:** Common name and chemical name
2. **Chemical Formula:** Full formula with hydration states (e.g., C₄H₄Na₂O₅·2H₂O)
3. **CAS Number:** Chemical registry number
4. **CHEBI ID:** Chemical Entities of Biological Interest identifier
5. **Category:** One of Categories 1-5
6. **Proposed Concentration Range:** Min-Max with units (must include multiple test points)
7. **Baseline Status:** (NEW) Is this ingredient in the v2/v8 baseline?
   - "NOT in baseline (neither fixed, varied, nor excluded)"
   - "FIXED at X concentration (do NOT recommend)"
   - "VARIED from X to Y (do NOT recommend)"
   - "EXCLUDED at 0 concentration (do NOT recommend)"
8. **Rationale:** [Same as v3]
9. **Evidence:** [Same as v3]
10. **MediaDive Validation:** [Same as v3]
11. **Compatibility Checks:** [Same as v3]
12. **Experimental Priority:** [Same as v3]
13. **Integration Notes:** [Same as v3]

---

### Required Fields for ALTERNATE Chemical Forms (NEW)

**For EACH recommended ALTERNATE ingredient, provide:**

1. **Current Ingredient:**
   - Name
   - Chemical Formula (with hydration state)
   - Molecular Weight (g/mol)
   - Current Concentration + Unit
   - Status in baseline (FIXED or VARIED)

2. **Alternate Ingredient:**
   - Name
   - Chemical Formula (with hydration state)
   - Molecular Weight (g/mol)
   - Suggested Concentration + Unit (usually equimolar)

3. **Trade-offs:**
   - **Pros:** List 2-4 benefits
   - **Cons:** List 1-3 drawbacks or risks

4. **Compatibility Notes:**
   - Impact on Nd³⁺ bioavailability
   - Impact on Ca²⁺ (must not increase)
   - Precipitation risk
   - Osmolarity impact

5. **Recommendation Status:**
   - "GOOD ALTERNATE" - Recommended for testing, clear benefits
   - "EXPERIMENTAL" - Worth testing, uncertain benefits
   - "NOT RECOMMENDED" - Risks outweigh benefits

6. **Testing Strategy:**
   - How to test (parallel comparison, sequential testing)
   - Conditions to compare
   - Metrics to measure

---

## 6. Data Sources to Consult

[Content mostly same as v3, but add note about baseline files]

### 1. MP Medium v2/v8 Baseline Files (CRITICAL - NEW)

**⚠️ IMPORTANT: Read these files BEFORE making recommendations**

**Baseline Documentation:**
- `data/designs/MP_latinhypercube/plate_designs_v8_maxprooptblock_long/DESIGN_CRITERIA_v8.md`
  - 6 factors varied: Total_Phosphate, (NH₄)₂SO₄, CoCl₂, Succinate, Methanol, PQQ
  - Ranges: 0.5-50 mM (phosphate), 1-100 mM (NH₄SO₄), 0.1-100 µM (Co), 0-150 mM (succinate), 15-500 mM (methanol), 0-5000 nM (PQQ)
- `data/designs/MP_latinhypercube/fixed_concentrations_v2.txt`
  - Fixed ingredients: PIPES 30 mM, MgCl₂ 0.5 mM, Thiamin 0.5 µM, Biotin 0.05 µM, Methanol 150 mM, trace elements
  - Excluded ingredients: Citrate 0 mM, CaCl₂ 0 µM
- `data/designs/MP_plus/MP_plus_v4/baseline_formulation.yaml`
  - Complete specification with FIXED, VARIED, EXCLUDED categories
  - Guidance on what NOT to recommend

**Why Read Baseline Files:**
- ✅ Prevent recommending ingredients already in baseline
- ✅ Understand what is FIXED vs VARIED vs EXCLUDED
- ✅ Identify gaps (ingredients NOT in baseline)
- ✅ Avoid redundant recommendations

**Decision Rule:**
```python
# Before recommending any ingredient:
if ingredient in FIXED_ingredients:
    # DO NOT recommend adding (already present)
    # CAN recommend alternate form
    pass
elif ingredient in VARIED_ingredients:
    # DO NOT recommend adding or optimizing (already tested)
    # CAN recommend alternate form
    pass
elif ingredient in EXCLUDED_ingredients:
    # DO NOT recommend adding (excluded for good reason)
    pass
else:
    # RECOMMEND adding (NOT in baseline)
    pass
```

[Rest of section 6 same as v3]

---

## 7. Constraints & Validation

### Validation Checklist for Each Recommendation

Before suggesting an ingredient, verify ALL items in this checklist:

#### 1. Baseline Status Check (NEW - CRITICAL)

- [ ] **Read baseline files:** Reviewed v2/v8 design specification
- [ ] **FIXED ingredients checked:** Ingredient is NOT in fixed list (Thiamin, Biotin, PIPES, MgCl₂, methanol, trace elements)
- [ ] **VARIED ingredients checked:** Ingredient is NOT in varied list (Phosphate, (NH₄)₂SO₄, Succinate, PQQ, CoCl₂, Fe, Zn, Nd)
- [ ] **EXCLUDED ingredients checked:** Ingredient is NOT in excluded list (Citrate 0 mM, CaCl₂ 0 µM)
- [ ] **Baseline status documented:** Clearly stated whether ingredient is in baseline or not
- [ ] **If in baseline:** Recommend alternate form only, NOT adding ingredient
- [ ] **If NOT in baseline:** Recommend as ADDITIONAL ingredient

**Rationale:** Prevents recommending ingredients already being tested or already supplemented.

[Rest of validation checklist mostly same as v3]

---

## 8. Example Recommendations (Template Guidance - CORRECTED for v4)

### Purpose of Examples
These examples demonstrate proper format and reasoning. **Do NOT repeat these in actual recommendations** unless you have new evidence or modified proposals.

**⚠️ CRITICAL: Examples updated for v4 baseline correction**

---

### Example 1 (v4 CORRECTED): Niacin (Vitamin B3) - ADDITIONAL Ingredient

**Category:** 1 (XoxF-MDH Activity Enhancer) + 4 (Growth & Metabolic Enhancer)

**Chemical Formula:** C₆H₅NO₂ (nicotinic acid)

**CAS Number:** 59-67-6

**CHEBI ID:** CHEBI:15940

**Proposed Concentration Range:** 0.1-1.0 µM

**Baseline Status:** **NOT in baseline** (neither fixed, varied, nor excluded)
- Baseline has: Thiamin (B1) 0.5 µM fixed, Biotin (B7) 0.05 µM fixed
- Baseline does NOT have: Niacin (B3), Pantothenic Acid (B5), Riboflavin (B2), Cobalamin (B12)

#### Rationale
Niacin is a precursor for NAD+/NADP+ biosynthesis. NAD+ is essential for XoxF-MDH electron transfer, TCA cycle dehydrogenases, and formaldehyde oxidation. NADPH is required for biosynthetic reactions. Methylotrophic metabolism has HIGH NAD+ demand. **NOT present in current baseline** (neither fixed nor varied).

**Metabolic Role:**
- NAD+ required for XoxF-MDH → formaldehyde + 2H⁺ + 2e⁻ (electron acceptor)
- NADH generated by TCA cycle dehydrogenases
- NADPH required for biosynthetic reducing power
- High NAD+ turnover in methylotrophic metabolism

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [10.1128/mBio.00144-16] - XoxF-MDH electron transfer requires NAD+ pool
  - [10.1128/JB.00377-13] - Methylotroph NAD+ metabolism
  - [10.1016/j.mib.2014.05.002] - C1 metabolism NAD+ requirements
- **Related organism or system:** Methylorubrum extorquens strains, methylotrophic bacteria
- **Precedent in similar applications:** B-vitamin supplementation in methylotroph media

#### MediaDive Validation (KG-Microbe Evidence)

**Database Query:**
- **SQL Query Executed:**
  ```sql
  SELECT MIN(concentration), AVG(concentration), MAX(concentration), COUNT(*)
  FROM mediadive_media_ingredients
  WHERE ingredient LIKE '%niacin%' OR ingredient LIKE '%nicotinic acid%' AND units = 'μM'
  ```
- **Results:**
  - Found in 98 media formulations
  - Concentration range: 0.1-2.0 µM (avg: 0.6 µM, std: 0.4 µM)
  - Used in 4 M. extorquens-specific media (avg: 0.5 µM)
  - Co-occurs with thiamin in 78 media, with biotin in 65 media

**Cross-Validation:**
- ✓ Proposed concentration range (0.1-1.0 µM) within observed range (0.1-2.0 µM)
- ✓ Used in M. extorquens media (4 formulations, validates organism compatibility)
- ✓ Co-occurs with other B-vitamins (synergistic, complementary cofactors)
- ✓ Found in defined media (matches MP medium type)

**Priority Adjustment:**
- Initial: MEDIUM (literature-based)
- After MediaDive validation: **HIGH** (found in M. extorquens media + mechanistic support)
- After baseline check: **HIGH (NEW INGREDIENT)** - NOT in baseline, addresses cofactor gap

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** NO
- **Explanation:** Niacin does not bind Ca²⁺; no Ca source.

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** LOW
- **Explanation:** Vitamin at µM concentration; no precipitation risk.

**Chelation Concern:**
- **Risk:** NO
- **Kd for Nd³⁺:** Does not chelate metals
- **Explanation:** Organic vitamin, no metal coordination sites.

**Osmolarity Impact:**
- **Contribution:** Negligible (<0.001 mOsm at 1 µM)
- **Total medium osmolarity:** No measurable change

**pH Effects:**
- **Expected pH impact:** None (µM concentration)
- **Buffering capacity:** None

#### Experimental Priority
**Priority Level:** HIGH

**Justification:**
1. **Addresses cofactor gap** (NAD+ for XoxF-MDH electron transfer)
2. **NOT in baseline** (neither fixed nor varied)
3. **Dual benefit:** XoxF activity + TCA cycle support
4. **Strong literature support** for NAD+ requirement in methylotrophy
5. **MediaDive validated:** Found in 4 M. extorquens media
6. **Low risk:** Common vitamin, no toxicity at these concentrations
7. **Expected impact:** 5-10% improvement in Nd depletion via enhanced XoxF activity

#### Integration Notes

**Addition Method:**
- **Add to:** Fixed ingredient set at 0.5 µM OR Varied ingredient set (0.1, 0.5, 1.0 µM)
- **Replaces:** Nothing (NEW ingredient)
- **Complements:** XoxF-MDH (enzyme), PQQ (prosthetic group), Nd³⁺ (cofactor)

**Suggested Pairing:**
Test niacin in combination with current XoxF-optimized conditions (ultra-low Ca, Nd 3-10 µM, PQQ varied 0-5000 nM).

**Concentration Testing Strategy:**
- **Option 1 (Fixed supplementation):** Add niacin at 0.5 µM to all 276 v8 conditions
- **Option 2 (Varied):** Include in new v9 design, vary 0.1-1.0 µM
- **Control:** No niacin (v8 baseline)

**Controls Required:**
- Baseline: No niacin (current v8 design)
- Test: Niacin 0.5 µM (fixed supplementation)
- Optional: Niacin 0.1, 1.0 µM (if varying)

**Success Criteria:**
- Nd depletion ≥95% (vs 85-92% baseline)
- OD₆₀₀ ≥1.5 (no growth inhibition)
- Faster exponential growth phase (reduced lag time)

---

### Example 2 (v4 NEW): Magnesium Sulfate - ALTERNATE Chemical Form

**Category:** 6 (Alternate Chemical Form)

**Current Ingredient:**
- **Name:** Magnesium Chloride
- **Formula:** MgCl₂·6H₂O
- **Molecular Weight:** 203.30 g/mol
- **Concentration:** 0.5 mM (FIXED in all 276 conditions)
- **Status:** FIXED ingredient in baseline

**Alternate Ingredient:**
- **Name:** Magnesium Sulfate (Epsom salt)
- **Formula:** MgSO₄·7H₂O
- **Molecular Weight:** 246.48 g/mol
- **Suggested Concentration:** 0.5 mM (equimolar replacement)

#### Trade-offs

**Pros:**
1. **Dual nutrient benefit:** Provides both Mg²⁺ + SO₄²⁻ (sulfur source)
2. **Reduces reliance on (NH₄)₂SO₄:** Sulfur available from MgSO₄, allows lower (NH₄)₂SO₄ if desired
3. **Good solubility:** Highly soluble, no precipitation risk
4. **Well-characterized:** Commonly used in microbial media
5. **Compatible with methylotrophs:** Used in many Methylobacterium media

**Cons:**
1. **Adds sulfate:** May interfere if (NH₄)₂SO₄ is already sulfur source (varied 1-100 mM in baseline)
2. **Different osmolarity:** MgSO₄ contributes slightly more osmolarity than MgCl₂ (marginal)
3. **May alter S:N ratio:** If (NH₄)₂SO₄ is optimal N+S source, MgSO₄ may disrupt balance

#### Compatibility Notes

**Nd³⁺ Bioavailability:**
- **Impact:** NEUTRAL
- **Explanation:** Mg²⁺ does not interfere with Nd³⁺; SO₄²⁻ does not chelate Nd

**Ca²⁺ Impact:**
- **Impact:** NONE
- **Explanation:** No Ca source; maintains ultra-low Ca design

**Precipitation Risk:**
- **Risk Level:** LOW
- **Explanation:** MgSO₄ highly soluble; no precipitation with Nd-phosphate

**Osmolarity Impact:**
- **Contribution:** +1.0 mOsm at 0.5 mM (vs +0.5 mOsm for MgCl₂, marginal difference)
- **Total medium osmolarity:** 623 mOsm + 0.5 mOsm = 623.5 mOsm (safe, <800 mOsm limit)

**pH Effects:**
- **Expected pH impact:** None (neutral salt)
- **Buffering capacity:** None

#### Recommendation Status
**Status:** **GOOD ALTERNATE** (recommended for testing)

**Justification:**
1. **Dual benefit:** Provides Mg + S (reduces ingredient count)
2. **Low risk:** Widely used, no known toxicity
3. **Compatible:** No interference with Nd³⁺, Ca²⁺, or XoxF pathway
4. **Cost-effective:** Similar cost to MgCl₂
5. **Precedent:** Used in many methylotroph media formulations

#### Testing Strategy

**How to Test:**
1. **Parallel comparison:** Run v8 design with MgCl₂ (baseline) vs MgSO₄ (alternate)
2. **Replicate best conditions:** Identify top 10 conditions from v8, re-test with MgSO₄
3. **Full LHS design:** Create new v9 design with MgSO₄ as fixed Mg source

**Conditions to Compare:**
- Baseline: MgCl₂·6H₂O 0.5 mM (current v8)
- Test: MgSO₄·7H₂O 0.5 mM (equimolar replacement)
- Optional: Mixed (MgCl₂ 0.25 mM + MgSO₄ 0.25 mM)

**Metrics to Measure:**
- Nd depletion % (primary)
- Growth rate (OD₆₀₀, doubling time)
- Final biomass (OD₆₀₀ at day 5)
- Sulfur balance (if measuring S uptake)

**Expected Outcome:**
- Similar or improved Nd depletion (dual nutrient benefit)
- No negative impact on growth
- Possible synergy with varied (NH₄)₂SO₄ (S availability)

---

### Example 3 (v4 NEW): Neodymium Nitrate - ALTERNATE Chemical Form

**Category:** 6 (Alternate Chemical Form)

**Current Ingredient:**
- **Name:** Neodymium Chloride
- **Formula:** NdCl₃·6H₂O
- **Molecular Weight:** 358.69 g/mol
- **Concentration:** 1-10 µM (VARIED in some conditions, tested separately)
- **Status:** VARIED ingredient in baseline

**Alternate Ingredient:**
- **Name:** Neodymium Nitrate
- **Formula:** Nd(NO₃)₃·6H₂O
- **Molecular Weight:** 438.35 g/mol
- **Suggested Concentration:** 1-10 µM (equimolar replacement)

#### Trade-offs

**Pros:**
1. **Highly soluble:** Better solubility than NdCl₃ (faster dissolution)
2. **Chloride-free:** Reduces total Cl⁻ concentration in medium
3. **Stable in solution:** Less prone to hydrolysis than NdCl₃
4. **May improve bioavailability:** Different counterion may affect uptake kinetics

**Cons:**
1. **Adds nitrate:** NO₃⁻ may affect nitrogen metabolism (competes with NH₄⁺)
2. **Higher molecular weight:** Requires more mass per mole (1.22× more)
3. **Higher cost:** Nd(NO₃)₃ typically more expensive than NdCl₃
4. **Less common:** Fewer precedents in lanthanide bioaccumulation studies

#### Compatibility Notes

**Nd³⁺ Bioavailability:**
- **Impact:** POTENTIALLY POSITIVE
- **Explanation:** NO₃⁻ is weaker ligand than Cl⁻; may increase free Nd³⁺ availability

**Ca²⁺ Impact:**
- **Impact:** NONE
- **Explanation:** No Ca source; maintains ultra-low Ca design

**Precipitation Risk:**
- **Risk Level:** LOW
- **Explanation:** Nd(NO₃)₃ highly soluble; no precipitation with phosphate at pH 6.8-7.0

**Osmolarity Impact:**
- **Contribution:** Similar to NdCl₃ (µM concentration, negligible)
- **Total medium osmolarity:** No measurable change

**pH Effects:**
- **Expected pH impact:** None (µM concentration)
- **Buffering capacity:** None

#### Recommendation Status
**Status:** **EXPERIMENTAL** (worth testing, uncertain benefits)

**Justification:**
1. **Better solubility:** May improve Nd³⁺ availability
2. **Cl⁻ reduction:** Reduces total chloride (may benefit if Cl⁻ is limiting)
3. **Uncertain benefit:** No strong literature support for NO₃⁻ vs Cl⁻ in lanthanide uptake
4. **Higher cost:** May not justify benefit unless significant improvement seen
5. **Worth testing:** Small-scale experiment to compare forms

#### Testing Strategy

**How to Test:**
1. **Small-scale comparison:** 10-20 conditions comparing NdCl₃ vs Nd(NO₃)₃
2. **Use best v8 conditions:** Identify top 5 conditions from v8, re-test with Nd(NO₃)₃
3. **Measure kinetics:** Track Nd depletion over time (0, 1, 3, 5 days)

**Conditions to Compare:**
- Baseline: NdCl₃·6H₂O 3 µM (optimal from v8)
- Test: Nd(NO₃)₃·6H₂O 3 µM (equimolar)
- Optional: Mixed (NdCl₃ 1.5 µM + Nd(NO₃)₃ 1.5 µM)

**Metrics to Measure:**
- Nd depletion % at 1, 3, 5 days (kinetics)
- Growth rate (OD₆₀₀, doubling time)
- Final biomass (OD₆₀₀ at day 5)
- Nd uptake per cell (ICP-MS of cells)

**Expected Outcome:**
- Possibly faster Nd uptake (better solubility)
- Similar or improved Nd depletion
- No negative impact on growth

---

## 9. Output Formatting Instructions

[Content mostly same as v3, but add alternate ingredients section]

### Required Output Files

**For ADDITIONAL Ingredients (10-15 recommendations):**
1. `recommendations_full.json` - Structured data with all metadata
2. `recommendations_summary_table.csv` - Spreadsheet-ready summary
3. `ingredient_recommendations.md` - Detailed descriptions
4. `validation_report.md` - KG-Microbe validation results
5. `experimental_integration_plan.md` - Testing strategies
6. `kg_microbe_query_results.md` - Database query summary
7. `kg_microbe_query_results_raw.json` - Raw database results
8. `provenance.md` - Audit trail
9. `baseline_formulation.yaml` - v2/v8 baseline specification

**For ALTERNATE Ingredients (NEW, 30-60 recommendations):**
10. `alternate_ingredients.yaml` - 30-60 alternate chemical forms
    - Organized by ingredient type (buffer, metals, trace elements, varied ingredients)
    - Full chemical formulas with hydration states
    - Trade-offs (pros/cons) for each alternate
    - Recommendations (GOOD ALTERNATE, EXPERIMENTAL, NOT RECOMMENDED)
    - Testing strategies

11. `ingredient_alternates_matrix.tsv` - **Comprehensive TSV table** with:
    - **FIXED baseline ingredients + alternates** (rows for each fixed ingredient)
    - **VARIED baseline ingredients + alternates** (rows for each varied ingredient)
    - **NEW recommended ingredients + alternates** (rows for each new ingredient)
    - **14 columns:** Ingredient_Category, Baseline_Ingredient, Chemical_Formula, Concentration, Unit, Alternate_1, Alternate_1_Formula, Alternate_2, Alternate_2_Formula, Alternate_3, Alternate_3_Formula, Rationale, DOI_Citations, Recommendation_Status
    - **Each row must include:**
      - Full chemical formulas with hydration states for all compounds
      - Up to 3 alternates with complete formulas
      - Detailed rationale explaining mechanism, compatibility, literature support
      - 2-4 DOI citations (format: 10.xxxx/xxxxx separated by semicolons)
      - Recommendation status for each alternate (GOOD ALTERNATE, ALTERNATE, EXPERIMENTAL, NOT RECOMMENDED)
    - **Format requirements:**
      - Tab-separated values (TSV)
      - First column: "FIXED", "VARIED", or "NEW" category
      - Concentration column: numeric value or range (e.g., "0.5" or "0.5-50")
      - Unit column: mM, µM, or nM
      - Rationale column: 2-3 sentences combining mechanism + compatibility + literature
      - DOI_Citations: semicolon-separated (e.g., "10.1128/AEM.00062-07; 10.1016/j.jbiosc.2015.02.007")
      - Recommendation_Status: explicit recommendation for each alternate (e.g., "MgSO4: GOOD ALTERNATE; Mg(NO3)2: EXPERIMENTAL; MgCO3: NOT RECOMMENDED")
    - **Example row for FIXED ingredient:**
      ```
      FIXED	Magnesium Chloride	MgCl2·6H2O	0.5	mM	Magnesium Sulfate	MgSO4·7H2O	Magnesium Nitrate	Mg(NO3)2·6H2O	Magnesium Carbonate	MgCO3	Dual nutrient benefit: MgSO4 provides Mg+S reducing reliance on (NH4)2SO4; Mg(NO3)2 is Cl-free highly soluble; MgCO3 has low solubility and pH buffering but not recommended	10.1128/AEM.00062-07; 10.1016/j.jbiosc.2015.02.007	MgSO4: GOOD ALTERNATE; Mg(NO3)2: EXPERIMENTAL; MgCO3: NOT RECOMMENDED
      ```
    - **Example row for NEW ingredient:**
      ```
      NEW	Niacin (Vitamin B3)	C6H5NO2	0.1-1.0	µM	Nicotinic Acid	C6H5NO2	Nicotinamide	C6H6N2O	Niacinamide	C6H6N2O	NAD+ biosynthesis precursor: Essential for XoxF-MDH electron transfer and TCA cycle dehydrogenases; NOT in baseline (Thiamin/Biotin present Niacin NOT); High NAD+ demand in methylotrophic metabolism; Nicotinic acid and nicotinamide are interconvertible forms	10.1128/mBio.00144-16; 10.1128/JB.00377-13; 10.1016/j.mib.2014.05.002; 10.1128/AEM.00062-07	Nicotinic Acid: SAME (specify form); Nicotinamide: GOOD ALTERNATE (both convert to NAD+)
      ```

**Additional Documentation:**
12. `README.md` - Quick reference and overview
13. `PROMPT_UPDATE_SUMMARY.md` - Changes from v3
14. `IMPLEMENTATION_COMPLETE.md` - Status report

---

## 10. Success Criteria

[Content same as v3]

---

## 11. Final Guidelines & Recommendations Workflow

### Quality Assurance Checklist (CORRECTED for v4)

Before submitting recommendations, verify:

**Baseline Checks (NEW):**
- [ ] **Baseline files read:** Reviewed v2/v8 design specification
- [ ] **No FIXED ingredients recommended:** Thiamin, Biotin, PIPES, MgCl₂, Methanol, trace elements
- [ ] **No VARIED ingredients recommended:** Succinate, PQQ, Phosphate, (NH₄)₂SO₄, CoCl₂, Fe, Zn, Nd
- [ ] **No EXCLUDED ingredients recommended:** Citrate (0 mM), CaCl₂ (0 µM)
- [ ] **No malate replacement recommended:** Citrate already excluded, replacement not needed
- [ ] **All ADDITIONAL ingredients are NEW:** NOT in baseline (neither fixed, varied, nor excluded)
- [ ] **Baseline status documented:** Each recommendation clearly states baseline status

**v3 Corrections (still apply):**
- [ ] **No recommended ingredient increases citrate above 0 mM** (already excluded)
- [ ] **No recommended ingredient removal is based solely on database absence**
- [ ] **All trace cofactors (<10 μM) have mechanistic justification**
- [ ] **Chelation decisions validated (Kd >10⁻⁶ M for Nd ligands)**

**Standard Checks:**
- [ ] All recommendations use consistent template format
- [ ] Each recommendation has 2+ DOI citations (or strong mechanistic basis)
- [ ] All 6 categories have at least 1 representative (including ALTERNATE forms)
- [ ] No recommended ingredient contains Ca²⁺ or strong Nd chelators (Kd <10⁻⁶ M)
- [ ] All recommended concentrations are justified (not arbitrary)
- [ ] Risk assessment is provided for each ingredient
- [ ] Integration notes explain how to add to v8 medium or test alternates
- [ ] Priority levels assigned based on corrected criteria

**Alternate Ingredients (NEW):**
- [ ] **30-60 alternates documented:** At least 23 for FIXED, 37 for VARIED ingredients
- [ ] **Full chemical formulas:** All alternates include formula with hydration states
- [ ] **Trade-offs provided:** Pros/cons for each alternate
- [ ] **Recommendations clear:** GOOD ALTERNATE, EXPERIMENTAL, or NOT RECOMMENDED
- [ ] **Testing strategies included:** How to compare alternates

---

## 12. Additional Resources & References

[Content same as v3]

---

## Appendix A: MP Medium v2/v8 Baseline (Complete Specification)

### FIXED Ingredients (Constant in all 276 conditions)

| Ingredient | Formula | Concentration | Unit | Role |
|-----------|---------|---------------|------|------|
| PIPES | C₈H₁₈N₂O₆S₂ | 30 | mM | pH buffer |
| Magnesium Chloride | MgCl₂·6H₂O | 0.5 | mM | Mg source |
| Thiamin (B1) | C₁₂H₁₇ClN₄OS·HCl | 0.5 | µM | TPP cofactor |
| Biotin (B7) | C₁₀H₁₆N₂O₃S | 0.05 | µM | Carboxylase |
| Methanol | CH₃OH | 150 | mM | C1 carbon |
| Manganese Chloride | MnCl₂·4H₂O | 1 | µM | Trace Mn |
| Ammonium Heptamolybdate | (NH₄)₆Mo₇O₂₄·4H₂O | 2 | µM | Trace Mo |
| Copper Sulfate | CuSO₄·5H₂O | 1 | µM | Trace Cu |
| Sodium Tungstate | Na₂WO₄·2H₂O | 0.33 | µM | Trace W |

### VARIED Ingredients (Tested across ranges in 276 conditions)

| Ingredient | Formula | Min | Max | Unit | Role |
|-----------|---------|-----|-----|------|------|
| Total Phosphate | K₂HPO₄ + NaH₂PO₄ | 0.5 | 50 | mM | P source |
| Ammonium Sulfate | (NH₄)₂SO₄ | 1 | 100 | mM | N + S source |
| Iron(II) Sulfate | FeSO₄·7H₂O | 0.5 | 20 | µM | Fe source |
| Zinc Sulfate | ZnSO₄·7H₂O | 0.5 | 5 | µM | Zn source |
| Neodymium Chloride | NdCl₃·6H₂O | 1 | 10 | µM | XoxF cofactor |
| Cobalt Chloride | CoCl₂·6H₂O | 0.1 | 100 | µM | B12 biosynthesis |
| Disodium Succinate | Na₂C₄H₄O₄·6H₂O | 0 | 150 | mM | Alternative C + TCA |
| PQQ | C₁₄H₆N₂O₈ | 0 | 5000 | nM | XoxF prosthetic group |

### EXCLUDED Ingredients (Deliberately NOT present)

| Ingredient | Formula | Concentration | Reason |
|-----------|---------|---------------|--------|
| Sodium Citrate | Na₃C₆H₅O₇·2H₂O | **0 mM** | Strong chelator, excluded to maximize Nd bioavailability |
| Calcium Chloride | CaCl₂·2H₂O | **0 µM** | Ca-free design to force XoxF pathway |

---

## Appendix B: Evidence Hierarchy (v3/v4 Corrected)

[Content same as v3]

---

## Appendix C: Validation Framework Methods

[Content same as v3]

---

## Appendix D: Alternate Ingredients Examples (NEW)

### Buffer Alternates

**Current:** PIPES (C₈H₁₈N₂O₆S₂, pKa 6.8, 30 mM)

| Alternate | Formula | pKa | Pros | Cons | Recommendation |
|-----------|---------|-----|------|------|----------------|
| HEPES | C₈H₁₈N₂O₄S | 7.5 | Higher buffering at pH 7.0-7.5 | Slightly higher pKa | GOOD ALTERNATE |
| MOPS | C₇H₁₅NO₄S | 7.2 | Good buffering at pH 7.0-7.4 | Lower capacity than PIPES | ALTERNATE |
| MES | C₆H₁₃NO₄S | 6.1 | Cheaper, good solubility | Lower pKa, less effective at pH 7.0 | NOT RECOMMENDED |

### Metal Salt Alternates

**Magnesium:**
- Current: MgCl₂·6H₂O (203.30 g/mol, 0.5 mM)
- Alternate 1: MgSO₄·7H₂O (246.48 g/mol) - GOOD ALTERNATE (dual Mg+S)
- Alternate 2: Mg(NO₃)₂·6H₂O (256.41 g/mol) - EXPERIMENTAL (Cl-free)

**Iron:**
- Current: FeSO₄·7H₂O (278.01 g/mol, 0.5-20 µM)
- Alternate 1: Fe(NH₄)₂(SO₄)₂·6H₂O (392.14 g/mol) - GOOD ALTERNATE (more stable)
- Alternate 2: FeCl₂·4H₂O (198.81 g/mol) - EXPERIMENTAL (less stable)
- Alternate 3: Fe-citrate - **NOT RECOMMENDED** (chelator, reduces Nd bioavailability)

**Neodymium:**
- Current: NdCl₃·6H₂O (358.69 g/mol, 1-10 µM)
- Alternate 1: Nd(NO₃)₃·6H₂O (438.35 g/mol) - GOOD ALTERNATE (highly soluble, Cl-free)
- Alternate 2: Nd₂(SO₄)₃·8H₂O (720.68 g/mol) - EXPERIMENTAL (lower solubility)
- Alternate 3: Nd-acetate - EXPERIMENTAL (mild chelation)

**Cobalt:**
- Current: CoCl₂·6H₂O (237.93 g/mol, 0.1-100 µM)
- Alternate 1: Co(NO₃)₂·6H₂O (291.03 g/mol) - GOOD ALTERNATE (Cl-free)
- Alternate 2: CoSO₄·7H₂O (281.10 g/mol) - GOOD ALTERNATE (dual Co+S)
- Alternate 3: Co-acetate - EXPERIMENTAL (less reactive)

---

**END OF CORRECTED PROMPT DOCUMENT (v4)**

---

## Document Version History

**v4 (2026-01-26):**
- ✅ **CRITICAL: Baseline corrected** - MP medium v2/v8 experimental design (276 conditions), NOT MP-Nd-10
- ✅ **Citrate status corrected** - EXCLUDED at 0 mM (Ca-free design), NOT present at 12 mM
- ✅ **Succinate corrected** - VARIED 0-150 mM, do NOT recommend adding
- ✅ **PQQ corrected** - VARIED 0-5000 nM, do NOT recommend optimizing
- ✅ **Thiamin/Biotin corrected** - FIXED at 0.5/0.05 µM, do NOT recommend adding
- ✅ **Section 2.2 added** - Complete baseline specification (FIXED/VARIED/EXCLUDED)
- ✅ **Category 6 added** - Alternate chemical forms recommendation framework
- ✅ **Examples updated** - Niacin (ADDITIONAL), MgSO₄ (ALTERNATE), Nd(NO₃)₃ (ALTERNATE)
- ✅ **Validation updated** - Baseline status check added to checklist
- ✅ **Appendix D added** - Alternate ingredients examples
- ✅ **TSV matrix added** - ingredient_alternates_matrix.tsv required output (FIXED/VARIED/NEW with alternates)

**v3 (2026-01-25):**
- ✅ Corrected Example 1: Replaced citrate increase with malate replacement
- ✅ Added Section 1.1: Critical Error Prevention Framework
- ✅ Corrected Category 3: Nd Solubility Maintainers (malate-focused)
- ✅ Updated Evidence Hierarchy: Domain expertise highest, MediaDive zero weight for trace cofactors
- ✅ Enhanced validation checklist with trace cofactor handling
- ✅ Added Example 2 correction: PQQ removal prevention
- ✅ Added Appendix C: Validation Framework Methods

**v2 (previous):**
- ❌ Contained critical error: Recommended citrate increase to 15-25 mM (over-chelation)
- ❌ Contained critical error: Did not prevent PQQ removal based on database absence
- ❌ Missing: Trace cofactor handling in evidence hierarchy
- ❌ Wrong baseline: Used MP-Nd-10 single formulation instead of v2/v8 experimental design

**Usage:**
- Use v4 for all future ingredient recommendations
- Read baseline files (Section 2.2) BEFORE making recommendations
- Apply validation framework at each recommendation step
- Recommend ADDITIONAL ingredients (NOT in baseline) and ALTERNATE chemical forms
- Prioritize domain expertise over database findings for trace cofactors
