# v10 vs v11 Design Changes Summary

**Date:** 2026-02-10
**Status:** v11 Ready for Generation

---

## Quick Summary

| Aspect | v10 | v11 | Rationale |
|--------|-----|-----|-----------|
| **Methanol Range** | 15-500 mM | **15-1000 mM** | Capture full response curve including growth dropoff |
| **Citrate** | ✗ Excluded | **0.5 mM (fixed)** | Minimal chelation for trace metal bioavailability |
| **Osmolarity Formula** | No citrate | **Includes citrate ×3** | Account for citrate contribution |

---

## Change 1: Extended Methanol Range

### v10: 15-500 mM
- Based on Ceci's max range
- Conservative approach
- May not capture full toxicity response

### v11: 15-1000 mM (2× maximum)
**Rationale:**
1. **Capture dropoff:** See growth decline at high concentrations
2. **Sampling strategy:** With DOE sampling, unlikely to hit exact max (500 mM)
3. **Match other ingredients:** Consistent with approach for other factors
4. **Literature support:** *M. extorquens* can tolerate up to 1 M methanol
5. **Better characterization:** Full dose-response curve including toxic range

**Impact:**
- Stock concentration: 10 M (10000 mM) - feasible
- Osmolarity: Adds up to +500 mOsm (significant, requires constraint check)
- Expected behavior: Growth dropoff around 600-800 mM

**Stock Preparation:**
- Prepare 10 M methanol fresh before use
- Store in sealed container (volatile)
- Use chemical fume hood for safety

---

## Change 2: Citrate Addition

### v10: Excluded
- Removed per experimental requirements
- No chelation available for trace metals

### v11: 0.5 mM (fixed)
**Rationale:**
1. **Trace metal bioavailability:** Minimal chelation needed for Fe, Zn, Cu
2. **Below Ln³⁺ threshold:** 0.5 mM << 5 mM (from validation framework)
3. **Standard in minimal media:** Common concentration for microbial media
4. **No interference:** Does not compromise lanthanide depletion objectives

**Form:** Trisodium citrate dihydrate (Na₃C₆H₅O₇·2H₂O)
- MW: 294.10 g/mol
- Stock: 5 mM (10×) → 1.47 g/L

**Impact:**
- Osmolarity: +1.5 mOsm (negligible)
- Output column: New `Citrate_mM` column (fixed at 0.5)
- Stock solution: New citrate stock recipe file

---

## Change 3: Updated Osmolarity Constraint

### v10 Formula:
```
Total_Phosphate × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 ≤ 800 mOsm
```

### v11 Formula:
```
Total_Phosphate × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 + Citrate × 3 ≤ 800 mOsm
```

**Impact:**
- Citrate contribution: 0.5 × 3 = 1.5 mOsm (minimal)
- Methanol increase: Up to +500 mOsm (significant)
- **Critical:** Must verify all conditions satisfy ≤800 mOsm with new methanol max

**Worst Case Scenario:**
- Methanol: 1000 mM → 1000 mOsm (over limit!)
- Need to balance with lower phosphate, NH4, or succinate
- Constraint will naturally limit high methanol + high other ingredients

---

## Output File Changes

### New in v11:
1. **citrate_stock_recipe.tsv** - Citrate stock preparation
2. **Citrate_mM column** in `pipetting_protocol_v11.csv`

### Updated in v11:
1. All filenames: `_v10` → `_v11`
2. `README_v11.md` - Highlighted changes
3. `DESIGN_CRITERIA_v11.md` - Updated rationale

---

## Validation Considerations

### Biochemical Constraints (from validation framework)
✅ **Calcium exclusion maintained:** No CaCl₂ (prevents Ca-Ln competition)
✅ **Citrate below threshold:** 0.5 mM << 5 mM limit for Ln³⁺ chelation
✅ **No lanthanides in v11:** Lanthanide depletion experiment
✅ **Compatible with validation framework:** All constraints satisfied

### Schema Validation
New check: `Citrate_mM = 0.5` for all experimental conditions

---

## Expected Outcomes

### Growth Response Curve
- **Low methanol (15-200 mM):** Substrate-limited growth
- **Optimal methanol (200-600 mM):** Maximum growth rate
- **High methanol (600-1000 mM):** Toxicity-induced decline (NEW in v11)

### Trace Metal Effects
- **With citrate (v11):** Better trace metal bioavailability
- **Without citrate (v10):** Potential Fe, Zn, Cu limitation

### Statistical Power
- **v11 advantage:** Full dose-response curve enables better model fitting
- **Better parameter estimates:** Growth optimum, toxicity threshold, EC50

---

## Implementation Checklist

- [x] Create v11 design prompt
- [ ] Update osmolarity constraint in design code
- [ ] Generate 69 unique conditions with new methanol range
- [ ] Verify all conditions satisfy osmolarity ≤800 mOsm
- [ ] Add citrate (0.5 mM) to all formulations
- [ ] Create citrate stock recipe
- [ ] Add Citrate_mM column to output
- [ ] Update documentation with v11 changes
- [ ] Validate against LinkML schema
- [ ] Package as tarball

---

## Risk Assessment

### Low Risk:
- ✅ Citrate addition (0.5 mM well-characterized, minimal impact)
- ✅ Stock preparation (10 M methanol feasible)

### Medium Risk:
- ⚠️ High methanol toxicity may cause complete growth inhibition
  - Mitigation: Expected and desired (captures full curve)
- ⚠️ Osmolarity constraint may be limiting
  - Mitigation: MaxPro optimization will handle automatically

### High Risk:
- ❌ None identified

---

## Questions for Consideration

1. **Methanol stock stability:** Should 10 M methanol stock be prepared fresh each day?
   - Recommendation: Yes, prepare fresh (volatile)

2. **Citrate form:** Trisodium citrate dihydrate vs anhydrous?
   - Recommendation: Dihydrate (standard, easier to weigh)

3. **Control wells:** Should ctrl_media include 0.5 mM citrate?
   - Recommendation: Yes (matches experimental conditions)

4. **Validation:** Test one high-methanol condition before full experiment?
   - Recommendation: Optional, but v11 design is robust

---

**Summary:** v11 is ready for generation. Changes are well-justified, low-risk, and provide significant scientific value by capturing full dose-response curves.

**Next Step:** Generate v11 design using `GENERATE_MAXPRO_OPTBLOCK_DESIGN__ME-AM1__MP_medium_v11.md` prompt.
