# OD600 Normalization: Why Normalized Values Can Be Negative

**Date:** 2026-02-11  
**Context:** MicroGrowAgents experimental data processing  
**Status:** ✅ DOCUMENTATION

---

## Executive Summary

Normalized OD600 values **can and should be negative** when using background subtraction normalization. Negative values indicate that a well has **less optical density than the control media**, which is scientifically meaningful and expected.

## Quick Answer

**Why are normalized OD600 values negative?**

Our normalization method:
```python
OD600_normalized = OD600_raw - mean(control_OD600_raw)
```

**Control means** (from 12 ctrl_media wells):
- t1: mean = 0.2097
- t2: mean = 0.1645  
- t3: mean = 0.3297

**Example causing negative value:**
```
Well with low growth:
  OD600_t2_raw = 0.127
  - Control_mean_t2 = 0.1645
  = OD600_t2_norm = -0.0375  ← NEGATIVE!
```

**Interpretation:** This well has 0.0375 OD units **less** than the baseline media turbidity.

---

## What Gets Normalized

### Our Data Files

**Raw data:**
- `outputs/.../processed_data_raw.tsv`
- Columns: OD600_t1, OD600_t2, OD600_t3 (always positive)

**Normalized data:**
- `outputs/.../processed_data_normalized.tsv`  
- Additional columns: OD600_t1_norm, OD600_t2_norm, OD600_t3_norm
- **Can contain negative values!**

### Verification

```bash
# Example from actual data (ctrl_media well A1):
# Raw:        OD600_t2 = 0.127
# Normalized: OD600_t2_norm = -0.0375
# Calculation: 0.127 - 0.1645 = -0.0375 ✓
```

---

## When Negative Values Occur

### Scenario 1: Low/No Growth
```
OD600_raw = 0.10 (minimal cells)
Control_mean = 0.20 (media baseline)
OD600_norm = 0.10 - 0.20 = -0.10
```
**Meaning:** Growth is below the control baseline.

### Scenario 2: Early Timepoints
Before bacteria have grown substantially:
```
OD600_t1_raw = 0.12 (inoculum only)
Control_mean_t1 = 0.21  
OD600_t1_norm = -0.09
```
**Meaning:** Too early for measurable growth above baseline.

### Scenario 3: Clearer Media
Some formulations have less background turbidity:
```
OD600_raw = 0.15 (clear formulation)
Control_mean = 0.20  
OD600_norm = -0.05
```
**Meaning:** Media composition is clearer than control.

### Scenario 4: Inhibitory Conditions
Toxic/inhibitory ingredients:
```
OD600_raw = 0.08 (cell lysis/death)
Control_mean = 0.20
OD600_norm = -0.12
```
**Meaning:** Condition inhibited growth or killed cells.

---

## Hamilton Vantage & Plate Readers

### What Does Hamilton Vantage Do?

**Typical output:**
- ✅ Raw absorbance values (what we see in Excel files)
- ✅ Instrument blank (air reference) - **may be** pre-subtracted
- ✅ Path length correction - **optional**

**What it does NOT do:**
- ❌ Subtract biological control (ctrl_media) 
- ❌ Calculate normalized growth metrics
- ❌ Apply statistical corrections

### Who Does Biological Normalization?

**Answer:** **WE DO** (in our analysis pipeline)

```python
# Our analysis code (pseudo-code):
control_wells = data[data['Condition_ID'] == 'ctrl_media']
control_mean = control_wells['OD600'].mean()

data['OD600_norm'] = data['OD600_raw'] - control_mean
```

This is why we can have negative values - the plate reader doesn't know about our biological controls.

---

## Interpreting Normalized Values

| Normalized OD600 | Meaning | Example |
|------------------|---------|---------|
| **< -0.15** | Strong inhibition | Toxic condition |
| **-0.15 to -0.05** | No growth | Condition not supportive |
| **-0.05 to +0.05** | Baseline | Minimal effect |
| **+0.05 to +0.20** | Moderate growth | Acceptable |
| **> +0.20** | Strong growth | Excellent condition |

---

## v10 Analysis Results

**Control wells (ctrl_media, n=12):**
```
OD600_t1: mean=0.2097, std=0.1039
OD600_t2: mean=0.1645, std=0.1057  
OD600_t3: mean=0.3297, std=0.1338
```

**Normalized control well example (A1):**
```
t1: 0.2781 - 0.2097 = +0.0684  ← slight above baseline
t2: 0.127  - 0.1645 = -0.0375  ← NEGATIVE (below baseline)
t3: 0.3287 - 0.3297 = -0.0010  ← at baseline
```

**Low growth condition (MPOB_001):**
```
t1: 0.1072 - 0.2097 = -0.1025  ← NEGATIVE
t2: 0.1942 - 0.1645 = +0.0297  ← some growth
t3: 0.1469 - 0.3297 = -0.1828  ← NEGATIVE
```

---

## Should We Fix Negative Values?

### NO! ❌

**Don't do this:**
```python
# WRONG: Converting negatives to zero loses information!
data['OD600_norm'] = data['OD600_norm'].clip(lower=0)  # ❌ BAD
```

**Why negative values are important:**
1. **Scientific meaning:** Indicates growth below baseline
2. **Statistical validity:** Preserves true distribution
3. **Downstream analysis:** DesignRecommendationAgent uses these correctly
4. **Comparability:** Allows ranking from worst to best

### Valid Operations on Normalized Data

**✅ OK:**
- Compare conditions: `OD_A - OD_B`
- Rank by growth: `sort(OD_norm)`
- Calculate statistics: `mean(OD_norm)`, `std(OD_norm)`
- Correlations: `corr(OD_norm, [ingredient])`

**❌ Not OK:**
- Log transform: `log(OD_norm)` ← undefined for negatives
- Ratios: `OD_A / OD_B` ← unstable near zero

---

## Data Files Reference

### Location
```
outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/
├── v10_maxprooptblock_long__results_processed_data_raw.tsv
│   └── OD600_t1, OD600_t2, OD600_t3 (columns 13-15, always positive)
│
├── v10_maxprooptblock_long__results_processed_data_normalized.tsv
│   └── OD600_t1, OD600_t2, OD600_t3 (columns 13-15, raw)
│   └── OD600_t1_norm, OD600_t2_norm, OD600_t3_norm (columns 17-19, CAN BE NEGATIVE)
│
└── v10_maxprooptblock_long__results_control_statistics.tsv
    └── Control well statistics used for normalization
```

### Verification Commands

```bash
# Count negative normalized values
awk -F'\t' 'NR>1 && $17<0' outputs/.../normalized.tsv | wc -l

# Show example negative values
awk -F'\t' 'NR>1 && $18<0 {print $1, $18}' outputs/.../normalized.tsv | head -5
```

---

## Summary

✅ **Negative normalized OD600 values are NORMAL**  
✅ **They indicate growth below control baseline**  
✅ **Hamilton Vantage provides RAW data**  
✅ **WE perform biological normalization (subtract ctrl_media mean)**  
✅ **Negative values are scientifically meaningful**  
✅ **Don't convert negatives to zero!**  

**Normalization formula:**
```
OD600_normalized = OD600_raw - mean(control_OD600)
```

**Where negative values appear:**
- Low/no growth conditions
- Early timepoints (before growth)
- Clearer media formulations
- Inhibitory conditions

**How we use them:**
- DesignRecommendationAgent analyzes all values (including negatives)
- Statistical comparisons and rankings
- Identifying optimal growth ranges
- Data-driven design for v12, v13, ...

---

**References:**
- `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/README.md`
- `data/experimental/README.md`
- `docs/V12_DESIGN_RATIONALE.md`
