# Prompt Update Summary: v3 → v4

**Date:** 2026-01-26
**Prompt File:** `SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v4.md`
**Status:** ✅ COMPLETE

---

## Executive Summary

The v4 prompt incorporates **CRITICAL baseline correction** from the MP_plus_v4 CORRECTED implementation. The fundamental change is understanding that the baseline is the **MP medium v2/v8 experimental design** (276 conditions with FIXED, VARIED, and EXCLUDED ingredients), NOT a single formulation like MP-Nd-10.

**Impact:** This correction eliminates 5 redundant recommendations (malate, succinate, PQQ, thiamin, biotin) that were already in the baseline, and adds a NEW capability to recommend alternate chemical forms.

---

## Major Changes from v3 to v4

### 1. Baseline Understanding Correction (CRITICAL)

**v3 Baseline (INCORRECT):**
- Assumed baseline was MP-Nd-10 single formulation
- Citrate present at 12 mM (over-chelation problem)
- Succinate not in baseline
- PQQ fixed at 0.5 µM
- Thiamin and Biotin not mentioned

**v4 Baseline (CORRECT):**
- Baseline is MP medium v2/v8 experimental design (276 conditions)
- **FIXED ingredients:** PIPES 30 mM, MgCl₂ 0.5 mM, **Thiamin 0.5 µM**, **Biotin 0.05 µM**, Methanol 150 mM, trace elements
- **VARIED ingredients:** Total_Phosphate 0.5-50 mM, (NH₄)₂SO₄ 1-100 mM, **Succinate 0-150 mM**, **PQQ 0-5000 nM**, CoCl₂ 0.1-100 µM, Fe, Zn, Nd
- **EXCLUDED ingredients:** **Citrate 0 mM**, CaCl₂ 0 µM

**Result:** Recommendations must focus on ingredients NOT in baseline.

---

### 2. Section 2.2 Added: Complete Baseline Specification

**NEW section (60+ lines):**
- **Category A: FIXED Ingredients** - Table of 9 ingredients present in ALL 276 conditions
- **Category B: VARIED Ingredients** - Table of 8 ingredients tested across ranges
- **Category C: EXCLUDED Ingredients** - Table of 2 ingredients deliberately NOT present

**Purpose:** Provides crystal-clear documentation of what IS and IS NOT in the baseline before making recommendations.

**Key Notes:**
- "DO NOT recommend adding these (already present at constant levels)"
- "DO NOT recommend adding or optimizing these (already being tested)"
- "DO NOT recommend adding these (excluded by design)"
- "CAN recommend: Alternate chemical forms"

---

### 3. Category 3 Updated: Nd Solubility Maintainers

**v3 Category 3 (INCORRECT):**
- Focus: Replace citrate (12 mM) with malate (8-12 mM)
- Rationale: Citrate is strong chelator (Kd ~10⁻⁶ M), malate is weaker (Kd ~10⁻⁵ M)

**v4 Category 3 (CORRECT):**
- Focus: pH stabilizers (PIPES 30 mM already optimized)
- Citrate is **ALREADY EXCLUDED** at 0 mM (Ca-free design)
- NO malate replacement needed
- Optional: Weak organic acids for TCA cycle benefit (NOT for citrate replacement)

**Result:** Category 3 no longer focuses on citrate replacement (not needed).

---

### 4. Category 6 Added: Alternate Chemical Forms (NEW)

**NEW category (100+ lines):**
- **Purpose:** Recommend alternate chemical forms for existing baseline ingredients
- **Examples:**
  - MgCl₂·6H₂O → MgSO₄·7H₂O (dual Mg+S benefit)
  - FeSO₄·7H₂O → Fe(NH₄)₂(SO₄)₂·6H₂O (more stable Fe)
  - NdCl₃·6H₂O → Nd(NO₃)₃·6H₂O (highly soluble, Cl-free)
  - PIPES → HEPES (higher buffering at pH 7.0-7.5)

**Candidate Types:**
1. Metal salts with different counterions (Cl⁻ → NO₃⁻, SO₄²⁻, acetate)
2. Different hydration states (·6H₂O → ·7H₂O)
3. Stabilized forms (FeSO₄ → ferrous ammonium sulfate)
4. Buffer alternatives (PIPES → HEPES, MOPS, MES)
5. Chelated vs. free forms (FeSO₄ → Fe-EDTA, with warnings)

**Recommendation Format:**
- Current ingredient (name, formula, MW, concentration)
- Alternate ingredient (name, formula, MW, suggested concentration)
- Trade-offs (pros/cons)
- Compatibility notes
- Recommendation status (GOOD ALTERNATE, EXPERIMENTAL, NOT RECOMMENDED)
- Testing strategy

---

### 5. Examples Updated

**v3 Example 1 (INCORRECT):**
- **Sodium Malate** (citrate replacement)
- Rationale: Replace citrate 12 mM with malate 8-12 mM (weaker chelator)
- Priority: HIGH (addresses primary bottleneck)

**v4 Example 1 (CORRECT):**
- **Niacin (Vitamin B3)** - ADDITIONAL ingredient
- Rationale: NAD+ biosynthesis for XoxF electron transfer, NOT in baseline
- Baseline status: NOT in baseline (Thiamin and Biotin present, Niacin is not)
- Priority: HIGH (addresses cofactor gap)

**v3 Example 2 (INCORRECT/INCOMPLETE):**
- **PQQ Optimization** (0.5-2.0 µM)
- Rationale: Test higher PQQ for XoxF-MDH saturation
- Note: "NEVER recommend PQQ removal"

**v4 Example 2 (NEW):**
- **Magnesium Sulfate** - ALTERNATE chemical form
- Current: MgCl₂·6H₂O 0.5 mM (FIXED in baseline)
- Alternate: MgSO₄·7H₂O 0.5 mM (dual Mg+S benefit)
- Trade-offs: Pros (dual nutrient), Cons (adds sulfate)
- Recommendation: GOOD ALTERNATE

**v4 Example 3 (NEW):**
- **Neodymium Nitrate** - ALTERNATE chemical form
- Current: NdCl₃·6H₂O 1-10 µM (VARIED in baseline)
- Alternate: Nd(NO₃)₃·6H₂O 1-10 µM (highly soluble, Cl-free)
- Trade-offs: Pros (better solubility), Cons (adds nitrate, higher cost)
- Recommendation: EXPERIMENTAL

---

### 6. Validation Checklist Updated

**NEW baseline status check section:**
```markdown
#### 1. Baseline Status Check (NEW - CRITICAL)

- [ ] **Read baseline files:** Reviewed v2/v8 design specification
- [ ] **FIXED ingredients checked:** Ingredient is NOT in fixed list
- [ ] **VARIED ingredients checked:** Ingredient is NOT in varied list
- [ ] **EXCLUDED ingredients checked:** Ingredient is NOT in excluded list
- [ ] **Baseline status documented:** Clearly stated whether ingredient is in baseline
- [ ] **If in baseline:** Recommend alternate form only, NOT adding ingredient
- [ ] **If NOT in baseline:** Recommend as ADDITIONAL ingredient
```

**Rationale:** Prevents recommending ingredients already being tested.

---

### 7. Output Files Updated

**v3 Output Files (9 files):**
1-9. Standard MP_plus output files

**v4 Output Files (13 files, 4 NEW):**
1-9. Standard files (same as v3)
10. **alternate_ingredients.yaml** (NEW) - 30-60 alternate chemical forms
11. **baseline_formulation.yaml** (NEW) - Complete v2/v8 specification
12. **README.md** (updated with baseline clarification)
13. **PROMPT_UPDATE_SUMMARY.md** (NEW) - v3 → v4 changes

---

### 8. Appendix D Added: Alternate Ingredients Examples

**NEW appendix (40+ lines):**
- Buffer alternates (PIPES vs HEPES, MOPS, MES)
- Magnesium alternates (MgCl₂ vs MgSO₄, Mg(NO₃)₂)
- Iron alternates (FeSO₄ vs Fe(NH₄)₂(SO₄)₂, FeCl₂, Fe-citrate)
- Neodymium alternates (NdCl₃ vs Nd(NO₃)₃, Nd₂(SO₄)₃, Nd-acetate)
- Cobalt alternates (CoCl₂ vs Co(NO₃)₂, CoSO₄, Co-acetate)

**Format:** Table with formula, pros/cons, recommendations

---

## What Changed in Recommendations?

### Eliminated Recommendations (already in baseline)

| v3 Recommendation | v4 Status | Reason |
|------------------|-----------|--------|
| **Malate (citrate replacement)** | ❌ NOT NEEDED | Citrate already EXCLUDED at 0 mM |
| **Succinate (TCA intermediate)** | ❌ NOT NEEDED | Already VARIED 0-150 mM in baseline |
| **PQQ optimization (0.5-2.0 µM)** | ❌ NOT NEEDED | Already VARIED 0-5000 nM in baseline |
| **Thiamin (Vitamin B1)** | ❌ NOT NEEDED | Already FIXED at 0.5 µM in baseline |
| **Biotin (Vitamin H)** | ❌ NOT NEEDED | Already FIXED at 0.05 µM in baseline |

**Impact:** 5 recommendations eliminated (redundant with baseline)

---

### New Focus for Recommendations

**ADDITIONAL Ingredients (NOT in baseline):**
1. **Niacin (B3)** - NAD+ biosynthesis (Thiamin/Biotin present, Niacin NOT)
2. **Pantothenic Acid (B5)** - CoA biosynthesis
3. **Riboflavin (B2)** - FAD/FMN cofactors
4. **Cobalamin (B12)** - Methyltransferases (CoCl₂ varied for biosynthesis, B12 NOT supplemented)
5. **Fumarate** - TCA intermediate (Succinate varied, Fumarate NOT)
6. **Formate** - Alternative carbon (Methanol + Succinate present, Formate NOT)
7. **α-Ketoglutarate** - TCA + nitrogen assimilation

**ALTERNATE Chemical Forms (60 variants):**
- 23 alternates for FIXED ingredients (buffer, Mg, vitamins, trace elements)
- 37 alternates for VARIED ingredients (phosphate, N/S, Fe, Zn, Nd, Co, succinate, PQQ)

**Total v4 recommendations:** 7 ADDITIONAL + 60 ALTERNATES = 67 recommendations

---

## Data Sources Updated

### Section 6.1 Added: MP Medium v2/v8 Baseline Files

**NEW section (50+ lines):**
- **Baseline Documentation:** List of 3 critical files to read BEFORE recommendations
  - `DESIGN_CRITERIA_v8.md` - 6 factors varied
  - `fixed_concentrations_v2.txt` - Fixed ingredients
  - `baseline_formulation.yaml` - Complete specification
- **Why Read Baseline Files:** Prevent redundant recommendations
- **Decision Rule:** Python pseudocode for checking baseline status

**Purpose:** Ensures recommendations are made with full knowledge of what's already in baseline.

---

## Lessons Learned from MP_plus_v4 CORRECTED

### Critical Errors Prevented by v4 Prompt

**Error 1: Malate Replacement (v3 → v4 correction)**
- **v3 thinking:** Citrate 12 mM is over-chelating, replace with malate 8-12 mM
- **v4 reality:** Citrate ALREADY excluded at 0 mM, no replacement needed
- **v4 prompt fix:** Section 2.2 explicitly documents citrate as EXCLUDED

**Error 2: Succinate Addition (v3 → v4 correction)**
- **v3 thinking:** Succinate is TCA intermediate, recommend adding
- **v4 reality:** Succinate ALREADY varied 0-150 mM in 276 conditions
- **v4 prompt fix:** Section 2.2 lists Succinate as VARIED ingredient

**Error 3: PQQ Optimization (v3 → v4 correction)**
- **v3 thinking:** Current PQQ 0.5 µM, test higher (1.0, 2.0 µM)
- **v4 reality:** PQQ ALREADY varied 0-5000 nM (testing biosynthesis vs supplementation)
- **v4 prompt fix:** Section 2.2 lists PQQ as VARIED ingredient

**Error 4: Thiamin/Biotin Addition (v3 → v4 correction)**
- **v3 thinking:** B-vitamins may enhance metabolism, add if needed
- **v4 reality:** Thiamin 0.5 µM and Biotin 0.05 µM ALREADY fixed in baseline
- **v4 prompt fix:** Section 2.2 lists as FIXED ingredients with note "ALREADY SUPPLEMENTED"

**Error 5: Missing Alternate Forms (v3 → v4 addition)**
- **v3 limitation:** Only recommended adding NEW ingredients, not alternate forms
- **v4 enhancement:** Added Category 6 for alternate chemical forms (60 variants)
- **v4 prompt fix:** New section 4.6 and Appendix D with examples

---

## Testing the v4 Prompt

### How to Verify Correct Usage

**Step 1: Read Baseline Files**
```bash
# Agent should read these FIRST
cat data/designs/MP_latinhypercube/plate_designs_v8_maxprooptblock_long/DESIGN_CRITERIA_v8.md
cat data/designs/MP_latinhypercube/fixed_concentrations_v2.txt
cat data/designs/MP_plus/MP_plus_v4/baseline_formulation.yaml
```

**Step 2: Check Baseline Status**
```python
# For EACH ingredient before recommending:
if ingredient in ["Thiamin", "Biotin", "PIPES", "MgCl2", "Methanol", "trace_elements"]:
    # FIXED - Do NOT recommend adding, CAN recommend alternate form
    pass
elif ingredient in ["Succinate", "PQQ", "Phosphate", "NH4SO4", "CoCl2", "Fe", "Zn", "Nd"]:
    # VARIED - Do NOT recommend adding/optimizing, CAN recommend alternate form
    pass
elif ingredient in ["Citrate", "CaCl2"]:
    # EXCLUDED - Do NOT recommend adding (excluded for good reason)
    pass
else:
    # NEW - Recommend as ADDITIONAL ingredient
    pass
```

**Step 3: Verify Output**
- [ ] 7-10 ADDITIONAL ingredients (NOT in baseline)
- [ ] 30-60 ALTERNATE chemical forms (for existing baseline ingredients)
- [ ] NO recommendations for Malate (citrate replacement not needed)
- [ ] NO recommendations for Succinate (already varied)
- [ ] NO recommendations for PQQ optimization (already varied)
- [ ] NO recommendations for Thiamin/Biotin (already fixed)

---

## Files Modified

1. **Created:** `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v4.md` (86,098 chars)
2. **Created:** `.claude/prompts/PROMPT_UPDATE_v3_to_v4_SUMMARY.md` (THIS FILE)
3. **Reference:** `data/designs/MP_plus/MP_plus_v4/` (14 files documenting v4 CORRECTED implementation)

---

## Version Comparison Summary

| Aspect | v3 | v4 |
|--------|----|----|
| **Baseline** | MP-Nd-10 single formulation | MP v2/v8 experimental design (276 conditions) |
| **Citrate status** | Present at 12 mM | **EXCLUDED at 0 mM** |
| **Succinate status** | Not in baseline | **VARIED 0-150 mM** |
| **PQQ status** | Fixed at 0.5 µM | **VARIED 0-5000 nM** |
| **Thiamin/Biotin** | Not mentioned | **FIXED at 0.5/0.05 µM** |
| **Malate recommendation** | Replace citrate | **NOT NEEDED** (citrate excluded) |
| **Categories** | 5 (XoxF, methylolanthanin, Nd solubility, growth, selective pressure) | **6** (added Alternate Chemical Forms) |
| **Examples** | Malate, PQQ optimization, amino acids | **Niacin, MgSO₄, Nd(NO₃)₃** |
| **Output files** | 9 files | **13 files** (added alternates, baseline) |
| **Baseline documentation** | Appendix A only | **Section 2.2 + Appendix A** |
| **Validation checklist** | 6 sections | **7 sections** (added baseline check) |
| **Alternates** | Not mentioned | **60 variants documented** |
| **Total recommendations** | 10-15 ADDITIONAL | **7-10 ADDITIONAL + 60 ALTERNATES** |

---

## Usage Guidance

### When to Use v3 vs v4

**Use v3 if:**
- Working with single formulation baseline (e.g., MP-Nd-10)
- Citrate is present and needs replacement
- Baseline does NOT vary Succinate, PQQ, etc.

**Use v4 if:**
- Working with MP medium v2/v8 experimental design (276 conditions)
- Baseline has FIXED, VARIED, and EXCLUDED ingredients
- Need to recommend alternate chemical forms
- Want to avoid redundant recommendations

**Recommended:** Always use v4 for MicroGrowAgents MP_plus work.

---

## Next Steps

1. **Test v4 prompt:** Generate MP_plus_v5 recommendations using v4 prompt
2. **Verify baseline handling:** Ensure no FIXED/VARIED/EXCLUDED ingredients recommended
3. **Review alternates:** Check that 30-60 alternate forms documented
4. **Compare with v4 CORRECTED:** Validate alignment with MP_plus_v4 CORRECTED package

---

## Citation

When referencing this prompt update:

```
Prompt Update: SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1 v3 → v4
Date: 2026-01-26
Critical Change: Baseline correction (MP-Nd-10 → MP medium v2/v8 experimental design)
New Capability: Alternate chemical forms recommendation (60 variants)
Impact: Eliminated 5 redundant recommendations, added 60 alternate forms
Files: .claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v4.md
```

---

**Status:** ✅ COMPLETE - v4 prompt ready for use

**Recommendation:** Use v4 for all future MP_plus ingredient recommendations

---

*Generated: 2026-01-26*
*Author: MicroGrowAgents prompt engineering*
*Based on: MP_plus_v4 CORRECTED implementation*
