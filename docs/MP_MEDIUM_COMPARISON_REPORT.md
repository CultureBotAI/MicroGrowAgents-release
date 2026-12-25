# MP Medium Definition Comparison Report

**Date:** 2026-02-11
**Comparing:**
- **Protocol Document:** `Media_Optimization_Protocol_AM1_ΔmxaF.docx`
- **Current Implementation:** v12 MaxPro design script (`scripts/generate_v12_maxpro_design_long.py`)

---

## Executive Summary

The MP medium definitions between the protocol document and v12 implementation are **largely aligned** for variable components but show **critical differences in methanol range and trace metal specifications**.

### Key Findings:

✅ **Aligned:**
- 5/6 variable components match exactly (phosphate, ammonium, cobalt, succinate, PQQ)
- Citrate concentration: 45.5 µM (protocol) vs 45.6 µM (v12) - **essentially identical**
- NdCl₃ concentration: 2 µM - **exact match**

⚠️ **Critical Differences:**
- **Methanol range:** Protocol (15-150 mM) vs v12 (15-**750 mM**) - **5× maximum difference**
- **Trace metal specifications:** Protocol has detailed concentrations, v12 references "MP standard" without explicit values
- **Buffer system:** Protocol uses PIPES (30 mM, pH 6.75), v12 doesn't specify buffer
- **Magnesium source:** Protocol uses MgCl₂ (0.5 mM), v12 mentions MgSO₄ (1 mM)

---

## 1. Variable Components (Experimental Factors)

| Component | Protocol Range | v12 Range | Match? | Notes |
|-----------|----------------|-----------|--------|-------|
| **KH₂PO₄/Na₂HPO₄** | 0.5-50 mM | 0.5-50 mM | ✅ | Perfect match |
| **(NH₄)₂SO₄** | 1-100 mM | 1-100 mM | ✅ | Perfect match |
| **CoCl₂·6H₂O** | 0.2-100 µM | 0.2-100 µM | ✅ | Perfect match |
| **Succinate** | 0.4-150 mM | 0.4-150 mM | ✅ | Perfect match |
| **Methanol** | 15-**150** mM | 15-**750** mM | ⚠️ | **v12 extends to 750 mM (5× max)** |
| **PQQ** | 0.05-5 µM | 0.05-5 µM | ✅ | Perfect match |

### Analysis: Methanol Range Difference

**Protocol Document:**
- Range: 15-150 mM
- Context: Optimizing for lanthanide bioaccumulation and growth
- Conservative range based on typical M. extorquens growth conditions

**v12 Implementation:**
- Range: 15-750 mM (research-based optimal)
- Rationale (from v12 design criteria):
  - Capture growth dropoff at high concentrations
  - Full dose-response curve including toxic range
  - Literature supports up to 1 M methanol for M. extorquens
  - Sampling strategy: unlikely to hit exact max value

**Impact:**
- Protocol design: Focuses on optimal growth zone
- v12 design: Captures complete response curve including toxicity threshold
- **Recommendation:** Choose range based on experimental goal (growth optimization vs full characterization)

---

## 2. Fixed Components Comparison

### 2.1 Citrate (Chelator for Trace Metals)

| Source | Concentration | Form | Stock Preparation |
|--------|---------------|------|-------------------|
| **Protocol** | 45.5 µM (calculated) | Na₃ citrate·2H₂O | 45.5 mM in 1000× metal stock |
| **v12** | 45.6 µM | Na₃ citrate·2H₂O | 4.56 mM (100× stock) |
| **Match?** | ✅ **Yes** (0.1 µM difference = rounding) | ✅ **Yes** | Different stock strategy |

**Notes:**
- Protocol includes citrate in 1000× trace metal solution
- v12 uses separate 100× citrate stock
- Both serve same purpose: minimal chelation for trace metal bioavailability
- Both below Ln³⁺ chelation threshold (<5 mM limit)

### 2.2 NdCl₃ (Lanthanide Cofactor)

| Source | Concentration | Form | Stock Preparation |
|--------|---------------|------|-------------------|
| **Protocol** | 2 µM | NdCl₃·6H₂O | 20 mM stock → 23 µM working solution |
| **v12** | 2 µM | NdCl₃·6H₂O | 2 mM (1000× stock) |
| **Match?** | ✅ **Yes** | ✅ **Yes** | Different stock concentration |

**Notes:**
- Both protocols use identical final concentration
- Purpose: XoxF-MDH cofactor for lanthanide-dependent methylotrophy
- v12 uses 1000× stock (simpler), protocol uses 20 mM → 23 µM working solution

### 2.3 Trace Metals

| Metal | Protocol (1× final) | v12 Specification | Match? |
|-------|---------------------|-------------------|--------|
| **Zn** (ZnSO₄·7H₂O) | 1.2 µM | "MP standard" | ❓ Not specified |
| **Mn** (MnCl₂·4H₂O) | 1 µM | "MP standard" | ❓ Not specified |
| **Fe** (FeSO₄·7H₂O) | 18 µM | 10 µM (mentioned in metadata) | ⚠️ **Conflict** |
| **Mo** ((NH₄)₆Mo₇O₂₄·4H₂O) | 2 µM | "MP standard" | ❓ Not specified |
| **Cu** (CuSO₄·5H₂O) | 1 µM | "MP standard" | ❓ Not specified |
| **W** (Na₂WO₄·2H₂O) | 0.33 µM | "MP standard" | ❓ Not specified |

**Analysis:**
- Protocol provides explicit 1000× trace metal solution recipe
- v12 references "MP standard" but doesn't define exact concentrations
- **CRITICAL:** Fe concentration mismatch (18 µM vs 10 µM)
- Other metals not explicitly defined in v12 code

### 2.4 Buffer System

| Component | Protocol | v12 | Match? |
|-----------|----------|-----|--------|
| **Primary buffer** | PIPES (30 mM, pH 6.75) | Not specified | ❌ Missing |
| **Magnesium** | MgCl₂·6H₂O (0.5 mM) | MgSO₄·7H₂O (1 mM) | ⚠️ Different salt & concentration |

**Analysis:**
- Protocol uses PIPES buffer at 30 mM (pH 6.75) - **explicit pH control**
- v12 doesn't specify buffer system - **implicit reliance on phosphate buffering?**
- Magnesium source differs:
  - Protocol: MgCl₂ (0.5 mM) - chloride salt
  - v12: MgSO₄ (1 mM) - sulfate salt (2× concentration)
- **CRITICAL:** pH control is important for lanthanide chemistry and growth

---

## 3. Control/Baseline Medium (ctrl_media)

The v12 script defines a baseline control medium for comparison:

> ⚠️ **These are MP_plus values, not published-MP values (#517/#536).** `ctrl_media` is the standard point of **MP_plus**, the agent-driven design of 2026-01-24 now modelled as **DBTL0** (`act:r0_mp_plus_design` → the frozen `ent:ctrl_media_recipe`). Published MP is *methanol-only (no succinate), carries no added PQQ, ~3.3 mM phosphate and 8 mM ammonium* (`ent:published_mp_reference`). So against published MP the values below are enrichments, not standards: phosphate ~7.6×, ammonium ~6.3×, and **succinate and PQQ are absent from published MP altogether** — PQQ being the evidence-cited addition that motivated the DBTL0 step. The Notes column read "Standard MP concentration" until 2026-08-12; that wording is what made "~70% over standard MP" readable as a DBTL1/2 result when it is the DBTL0 contribution.

| Component | ctrl_media Value | Protocol Context | Notes |
|-----------|------------------|------------------|-------|
| Total_Phosphate | 25.0 mM | Mid-range (0.5-50) | MP_plus (DBTL0) design value |
| (NH₄)₂SO₄ | 50.0 mM | Mid-range (1-100) | MP_plus (DBTL0) design value |
| CoCl₂ | 1 µM (0.001 mM) | Mid-range (0.2-100 µM) | MP_plus (DBTL0) design value |
| Succinate | 15.0 mM | Low-range (0.4-150) | MP_plus (DBTL0) design value |
| Methanol | 125.0 mM | Protocol: high-range<br>v12: low-mid range | Within protocol range |
| PQQ | 1 µM (0.001 mM) | Mid-range (0.05-5 µM) | MP_plus (DBTL0) design value |
| **Citrate** | 45.6 µM | Matches protocol ✅ | Fixed in all conditions |
| **NdCl₃** | 2 µM | Matches protocol ✅ | Fixed in all conditions |

**Analysis:**
- ctrl_media is the **MP_plus (DBTL0) standard point** with fixed citrate and NdCl₃ — it is the
  baseline the DBTL1/2 loop optimises FROM, not published MP. Called "baseline MP medium" here
  until 2026-08-12, which is the same conflation the table above carried (#536/#517).
  *(2026-10-14: the MP_plus design records exclude citrate. The bench added it to the metal
  stock, a deviation from the design; see `docs/DESIGN_LINEAGE_ERRATA.md`, open question 2,
  and #1355.)*
- All component concentrations fall within protocol variable ranges
- Serves as inoculated positive control in v12 design

---

## 4. Stock Solution Strategy Comparison

### Protocol Document (§3.1-3.5):

**High Concentration Stocks:**
- KH₂PO₄/Na₂HPO₄: 500 mM (See MP recipe)
- (NH₄)₂SO₄: 1000 mM
- CoCl₂·6H₂O: 0.5 mM
- Succinate: 600 mM
- Methanol: 3000 mM
- PQQ: 0.035 mM

**1000× Trace Metal Solution:**
- Contains Zn, Mn, Fe, Mo, Cu, W + citrate (45.5 mM)
- Single combined stock for all trace metals
- Added at 1:1000 dilution to 10× buffer

**10× Constant Buffer:**
- PIPES (300 mM → 30 mM final)
- MgCl₂ (5 mM → 0.5 mM final)
- 1000× Metal stock (1:100 dilution in 10× buffer)

**NdCl₃ Stock:**
- 20 mM stock → 23 µM working solution → 2 µM final

### v12 Implementation:

**Variable Component Stocks:**
- 10× stocks for phosphate, ammonium, cobalt, succinate, PQQ
- Methanol: High concentration stocks to reach 750 mM

**Fixed Component Stocks:**
- Citrate: 4.56 mM (100× stock)
- NdCl₃: 2 mM (1000× stock)
- References "MP standard" for trace metals (not explicitly defined in code)

**Key Differences:**
1. Protocol combines citrate with trace metals in 1000× stock
2. v12 uses separate citrate stock
3. Protocol has explicit buffer system (10× constant buffer)
4. v12 doesn't specify buffer preparation
5. Protocol uses two-tier dilution for low-concentration stocks

---

## 5. Critical Gaps in v12 Implementation

### ⚠️ Missing Specifications:

1. **Trace Metal Concentrations:**
   - v12 references "MP standard" but doesn't define:
     - Zn: ? (protocol: 1.2 µM)
     - Mn: ? (protocol: 1 µM)
     - Fe: 10 µM mentioned, but protocol uses 18 µM
     - Mo: ? (protocol: 2 µM)
     - Cu: ? (protocol: 1 µM)
     - W: ? (protocol: 0.33 µM)

2. **Buffer System:**
   - No PIPES buffer specification
   - pH control mechanism unclear
   - Phosphate buffering capacity at extreme concentrations?

3. **Magnesium Specification:**
   - MgSO₄ mentioned (1 mM) but not in ctrl_media definition
   - Protocol uses MgCl₂ (0.5 mM)
   - Different salt could affect osmolarity and ion balance

4. **Stock Solution Recipes:**
   - v12 has citrate and NdCl₃ recipes
   - Missing: trace metal stock recipe
   - Missing: buffer stock recipe
   - Missing: comprehensive phosphate recipe (referenced but not defined)

---

## 6. Methanol Range Decision Matrix

| Consideration | Protocol (15-150 mM) | v12 (15-750 mM) | Recommendation |
|---------------|---------------------|----------------|----------------|
| **Growth optimization** | ✅ Better (focuses on growth range) | ⚠️ Includes toxic range | Use **protocol range** |
| **Full dose-response** | ⚠️ May miss toxicity threshold | ✅ Captures complete curve | Use **v12 range** |
| **Lanthanide bioaccumulation** | ✅ Optimal for uptake studies | ❓ Unknown effect at high MeOH | Use **protocol range** |
| **Mechanistic studies** | ⚠️ Limited high-MeOH data | ✅ Tests stress response | Use **v12 range** |
| **Resource efficiency** | ✅ Fewer toxic conditions | ⚠️ More failed wells expected | Use **protocol range** |
| **Experimental safety** | ✅ Lower MeOH handling | ⚠️ High MeOH volatility/toxicity | Use **protocol range** |

**Recommendation by Experimental Goal:**

- **For lanthanide bioaccumulation optimization:** Use **protocol range (15-150 mM)**
  - Focuses on conditions supporting growth and Nd uptake
  - Minimizes wasted wells on toxic conditions
  - Matches experimental design in protocol document

- **For comprehensive growth characterization:** Use **v12 range (15-750 mM)**
  - Captures full growth curve including decline phase
  - Identifies toxicity thresholds
  - Better for predictive modeling

---

## 7. Recommendations

### Immediate Actions:

1. **Clarify Trace Metal Concentrations:**
   - Add explicit trace metal specifications to v12 code
   - Verify if "MP standard" matches protocol values
   - Resolve Fe concentration discrepancy (10 µM vs 18 µM)

2. **Document Buffer System:**
   - Specify if PIPES buffer is used in v12 designs
   - If not, document pH control strategy
   - Add pH measurement to experimental protocol

3. **Align Magnesium Specification:**
   - Decide: MgCl₂ (0.5 mM) or MgSO₄ (1 mM)?
   - Document rationale for choice
   - Add to ctrl_media definition if fixed component

4. **Methanol Range Decision:**
   - For ΔmxaF lanthanide experiment: Use **protocol range (15-150 mM)**
   - For general growth characterization: Keep v12 range (15-750 mM)
   - Document decision in design criteria

### For Future Protocol Alignment:

5. **Create Unified MP Medium Definition:**
   - Document "MP standard" explicitly with all concentrations
   - Include trace metals, buffer, magnesium source
   - Version control for MP medium formulation

6. **Stock Solution Recipes:**
   - Add trace metal stock recipe to v12 script
   - Add buffer stock recipe
   - Ensure recipes match protocol document

7. **Validation:**
   - Cross-check all component concentrations
   - Verify osmolarity calculations include all fixed components
   - Test pH stability across variable component ranges

---

## 8. Osmolarity Impact Analysis

### Protocol Fixed Components:

```
PIPES:          30 mM × 1 = 30 mOsm
MgCl₂:         0.5 mM × 3 = 1.5 mOsm
Citrate:      45.5 µM × 3 = 0.137 mOsm
NdCl₃:          2 µM × 4 = 0.008 mOsm
Trace metals:               ~0.05 mOsm (negligible)
─────────────────────────────────────
Total fixed:               ~31.7 mOsm
```

### v12 Fixed Components:

```
Citrate:      45.6 µM × 3 = 0.137 mOsm
NdCl₃:          2 µM × 4 = 0.008 mOsm
MgSO₄:          1 mM × 2 = 2 mOsm (if included)
Trace metals:               ~0.05 mOsm (negligible)
Buffer:                     ??? (not specified)
─────────────────────────────────────
Total fixed:               ~2.2 mOsm (without buffer)
                          ~32+ mOsm (if PIPES included)
```

**Analysis:**
- Protocol has ~30 mOsm from PIPES buffer
- v12 osmolarity calculations may not account for buffer
- This affects the headroom for variable components
- **CRITICAL:** Verify v12 osmolarity constraint includes all fixed components

---

## 9. Summary Table: Protocol vs v12

| Aspect | Protocol | v12 | Alignment |
|--------|----------|-----|-----------|
| **Variable components** | 6 factors | 6 factors | ✅ 5/6 match |
| **Methanol range** | 15-150 mM | 15-750 mM | ⚠️ Different goals |
| **Citrate** | 45.5 µM | 45.6 µM | ✅ Identical |
| **NdCl₃** | 2 µM | 2 µM | ✅ Identical |
| **Trace metals** | Explicit (6 metals) | "MP standard" | ❌ Need definition |
| **Buffer system** | PIPES 30 mM, pH 6.75 | Not specified | ❌ Missing |
| **Magnesium** | MgCl₂ 0.5 mM | MgSO₄ 1 mM | ⚠️ Different |
| **Fe concentration** | 18 µM | 10 µM | ⚠️ Conflict |
| **Stock recipes** | Complete | Citrate + NdCl₃ only | ⚠️ Incomplete |

---

## 10. Conclusions

### ✅ Strengths:
- **Core variable components aligned** (phosphate, ammonium, cobalt, succinate, PQQ)
- **Citrate and NdCl₃ concentrations match** - critical for lanthanide chemistry
- **v12 successfully implements new baseline** with citrate and NdCl₃

### ⚠️ Areas Requiring Attention:
- **Methanol range decision** needs experimental context
- **Trace metal specifications** must be explicitly defined in v12
- **Buffer system** needs documentation
- **Magnesium source** discrepancy should be resolved
- **Fe concentration** conflict (10 vs 18 µM) must be addressed

### 🎯 Action Items:

**High Priority:**
1. Define explicit trace metal concentrations in v12 code
2. Resolve Fe concentration (10 vs 18 µM)
3. Document buffer system (PIPES or phosphate-only)
4. Decide methanol range based on experimental goal

**Medium Priority:**
5. Clarify magnesium source (MgCl₂ vs MgSO₄)
6. Add trace metal stock recipe to v12
7. Verify osmolarity constraints include all fixed components

**Low Priority:**
8. Create unified "MP standard" definition document
9. Version control for MP medium formulation changes
10. Cross-reference with other MP_plus designs

---

**Report Generated:** 2026-02-11
**Author:** Claude Code (MicroGrowAgents)
**Next Review:** After trace metal specifications are added to v12 code
