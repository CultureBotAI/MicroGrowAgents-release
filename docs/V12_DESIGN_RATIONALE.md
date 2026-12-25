# v12 Design Rationale: v10-Informed Factor Ranges

**Date:** 2026-02-11
**Status:** ✅ IMPLEMENTED
**Source:** v10 experimental analysis via DesignRecommendationAgent

---

## Overview

The v12 experimental design incorporates data-driven factor range recommendations derived from v10 experimental results. The DesignRecommendationAgent analyzed v10 growth data and clustering patterns to identify optimal concentration ranges for the next design iteration.

---

## Recommendation Source

- **Analysis Input:** `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/`
- **Clustering Input:** `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering/`
- **Recommendations:** `outputs/recommendations_for_v11.yaml` (generated 2026-02-11)
- **Quality:** HIGH confidence (288/288 valid measurements, 100% completeness)

---

## Factor Range Changes

### 1. Total Phosphate (K₂HPO₄ + NaH₂PO₄)

| Metric | v10 Design | v10 Analysis | v12 Design |
|--------|-----------|--------------|------------|
| **Range** | 0.67-49.88 mM | Peak at 49.27 mM (upper boundary) | 15-75 mM |
| **Optimal** | - | 49.27 mM | - |
| **Action** | - | Shift Higher | Implemented |
| **Rationale** | - | Peak near upper bound → explore higher concentrations | Shifted range up by ~30 mM |

**Implementation:**
```python
{
    "name": "Total_Phosphate",
    "min": 15.0,   # was 0.5 mM → 15.44 mM (v10 recommendation)
    "max": 75.0,   # was 50.0 mM → 74.82 mM (v10 recommendation)
    "unit": "mM"
}
```

### 2. Ammonium Sulfate ((NH₄)₂SO₄)

| Metric | v10 Design | v10 Analysis | v12 Design |
|--------|-----------|--------------|------------|
| **Range** | 1.36-99.99 mM | Peak at 85.11 mM (upper boundary) | 30-150 mM |
| **Optimal** | - | 85.11 mM | - |
| **Action** | - | Shift Higher | Implemented |
| **Rationale** | - | Peak near upper bound → explore higher concentrations | Shifted range up by ~30 mM, extended max to 150 mM |

**Implementation:**
```python
{
    "name": "(NH4)2SO4",
    "min": 30.0,   # was 1.0 mM → 30.95 mM (v10 recommendation)
    "max": 150.0,  # was 100.0 mM → 149.99 mM (v10 recommendation)
    "unit": "mM"
}
```

### 3. Succinate

| Metric | v10 Design | v10 Analysis | v12 Design |
|--------|-----------|--------------|------------|
| **Range** | 1.69-148.96 mM | Optimal at 59.82 mM (mid-range) | 0.8-150 mM |
| **Optimal** | - | 59.82 mM | - |
| **Action** | - | Expand Downward | Implemented |
| **Rationale** | - | Strong growth at low concentrations → explore lower | Minimum reduced to 0.85 mM |

**Implementation:**
```python
{
    "name": "Succinate",
    "min": 0.8,    # was 0.4 mM → 0.85 mM (v10 recommendation)
    "max": 150.0,  # maintained (no boundary effect observed)
    "unit": "mM"
}
```

### 4. Methanol (Primary C1 Carbon Source)

| Metric | v10 Design | v10 Analysis | v12 Design |
|--------|-----------|--------------|------------|
| **Range** | 15.83-149.28 mM | Peak at 140.76 mM (upper boundary) | 55-225 mM |
| **Optimal** | - | 140.76 mM | - |
| **Action** | - | Shift Higher | Implemented |
| **Rationale** | - | Peak near upper bound → explore higher (within protocol limits) | Shifted to 55-225 mM (within 15-300 mM protocol range) |

**Implementation:**
```python
{
    "name": "Methanol",
    "min": 55.0,   # was 15.0 mM → 55.87 mM (v10 recommendation)
    "max": 225.0,  # was 300.0 mM → 223.92 mM (v10 recommendation, protocol-compatible)
    "unit": "mM"
}
```

**Note:** The v12 methanol range balances v10 experimental findings (peak at 140.76 mM) with protocol specifications (15-300 mM acceptable range).

### 5. CoCl₂ and PQQ (No v10 Data)

These factors were not included in the v10 design, so no empirical recommendations exist. v12 uses conservative ranges:

- **CoCl₂:** 0.2-100 µM (0.0002-0.1 mM) - cobalt cofactor range
- **PQQ:** 50-5000 nM (0.00005-0.005 mM) - cofactor for methanol oxidation

---

## Control Sample Updates

The `ctrl_media` control samples use **mid-range values** from the v10-informed factor ranges:

| Factor | v12 ctrl_media | Rationale |
|--------|---------------|-----------|
| **Total_Phosphate** | 45.0 mM | Mid-range of 15-75 mM |
| **(NH₄)₂SO₄** | 90.0 mM | Mid-range of 30-150 mM |
| **Succinate** | 75.0 mM | Mid-range of 0.8-150 mM |
| **Methanol** | 140.0 mM | Mid-range of 55-225 mM, near v10 optimal (140.76 mM) |
| **CoCl₂** | 1.0 µM | Mid-range of 0.2-100 µM |
| **PQQ** | 1.0 µM | Mid-range of 50-5000 nM |

---

## Design Strategy

Based on v10 analysis:

- **Approach:** Comprehensive
- **Method:** MAXPRO_OPTBLOCK_WITH_CONTROLS
- **Conditions:** 69 unique conditions
- **Replicates:** 4 per condition
- **Rationale:** 4 factors need adjustment → use comprehensive design to capture interactions

---

## Quality Assessment

v10 analysis confidence metrics:

| Metric | Value |
|--------|-------|
| **Confidence** | HIGH |
| **Valid Measurements** | 288/288 (100%) |
| **Completeness** | 100% |
| **Recommendation** | Proceed with confidence |

---

## Comparison: v10 → v12 Factor Ranges

| Factor | v10 Range | v10 Peak | v12 Range | Change Type |
|--------|-----------|----------|-----------|-------------|
| **Phosphate** | 0.67-49.88 | 49.27 | 15-75 | Shift Higher (+30 mM) |
| **Ammonium** | 1.36-99.99 | 85.11 | 30-150 | Shift Higher (+30 mM, +50% max) |
| **Succinate** | 1.69-148.96 | 59.82 | 0.8-150 | Expand Downward (-50% min) |
| **Methanol** | 15.83-149.28 | 140.76 | 55-225 | Shift Higher (+40 mM min, +75 mM max) |
| **CoCl₂** | - | - | 0.2-100 µM | New factor |
| **PQQ** | - | - | 50-5000 nM | New factor |

---

## Fixed Components (v12 Baseline MP Medium)

In addition to variable factors, v12 includes protocol-aligned fixed components:

| Component | Concentration | Purpose |
|-----------|---------------|---------|
| **Citrate** | 45.6 µM | Trace metal chelator |
| **NdCl₃** | 2 µM | XoxF-MDH lanthanide cofactor |
| **ZnSO₄** | 1.2 µM | Metalloenzymes |
| **MnCl₂** | 1 µM | Mn cofactor |
| **FeSO₄** | 18 µM | Cytochromes, Fe-S clusters |
| **Mo** | 2 µM | Molybdoenzymes |
| **CuSO₄** | 1 µM | Electron transport |
| **Na₂WO₄** | 0.33 µM | Tungsten enzymes |
| **PIPES** | 30 mM | pH buffer (6.75) |
| **MgCl₂** | 0.5 mM | Magnesium |

---

## Implementation

The v12 design script incorporates these recommendations:

**Script:** `scripts/generate_v12_maxpro_design_long.py`

**Key changes:**
1. Factor ranges updated per recommendations (lines 540-583)
2. Control sample concentrations updated to mid-range values (lines 179-188)
3. Docstring updated with v10-informed rationale (lines 15-23)
4. Output directory: `data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/`

---

## Expected Outcomes

Based on v10 findings, the v12 design should:

1. **Capture optimal phosphate range** - v10 peaked at upper bound (49.27 mM), v12 explores 15-75 mM
2. **Identify ammonium optimum** - v10 peaked at 85.11 mM, v12 explores 30-150 mM
3. **Characterize succinate at low concentrations** - v10 showed strong growth at low end
4. **Define methanol optimum** - v10 peaked at 140.76 mM, v12 explores 55-225 mM
5. **Explore new cofactors** - CoCl₂ and PQQ ranges added in v12

---

## Workflow Integration

This design demonstrates the complete agentic workflow:

```
v10 Experimental Results
    ↓
ExperimentalAnalysisAgent (outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/)
    ↓
ClusteringAgent (outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering/)
    ↓
DesignRecommendationAgent (outputs/recommendations_for_v11.yaml)
    ↓
Human Review & Protocol Alignment
    ↓
v12 Design Script (scripts/generate_v12_maxpro_design_long.py)
    ↓
v12 Experimental Design (data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/)
```

---

## References

- **v10 Recommendations:** `outputs/recommendations_for_v11.yaml`
- **v10 Recommendations Summary:** `outputs/recommendations_for_v11.md`
- **v12 Design Script:** `scripts/generate_v12_maxpro_design_long.py`
- **v12 Baseline Definition:** `docs/MP_MEDIUM_BASELINE_v12.md`
- **Naming Conventions:** `docs/NAMING_CONVENTIONS.md`
- **Protocol Source:** `data/experimental/Media_Optimization_Protocol_AM1_ΔmxaF.docx`

---

**Document Version:** 1.0
**Last Updated:** 2026-02-11
**Status:** ✅ Implemented in v12 design script
**Next Review:** After v12 experimental results
