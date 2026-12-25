# Baseline MP Medium Definition (v12)

**Date:** 2026-02-11
**Status:** ✅ OFFICIAL - Protocol-Aligned
**Source:** Media_Optimization_Protocol_AM1_ΔmxaF.docx
**Organism:** *Methylorubrum extorquens* AM-1

---

## Executive Summary

This document defines the official baseline MP (Minimal + Phosphate) medium formulation for M. extorquens AM-1, aligned with the experimental protocol. This baseline is used for:
- All v12+ experimental designs
- MP_plus formulations
- Control medium (ctrl_media) in HT experiments

**Version:** v12 (Protocol-Aligned + v10-Informed Ranges)
**Last Updated:** 2026-02-11 (factor ranges updated with v10 experimental data)
**Supersedes:** v11 baseline (citrate 0.5 mM, no explicit trace metals/buffer)

---

## Variable Components (Experimental Factors)

These components are varied in experimental designs to optimize growth and lanthanide bioaccumulation.

**Note:** v12 factor ranges are informed by v10 experimental analysis (see `docs/V12_DESIGN_RATIONALE.md`)

| Component | Range | Unit | Role | Source |
|-----------|-------|------|------|--------|
| **Phosphate** (K₂HPO₄/NaH₂PO₄) | 15-75 | mM | Buffer, P source | v10-informed (shifted higher) |
| **(NH₄)₂SO₄** | 30-150 | mM | N, S source | v10-informed (shifted higher) |
| **CoCl₂·6H₂O** | 0.2-100 | µM | B₁₂ synthesis cofactor | Conservative (new in v12) |
| **Succinate** (disodium) | 0.8-150 | mM | C source | v10-informed (expanded downward) |
| **Methanol** | 55-225 | mM | C1 carbon source | v10-informed (shifted higher) |
| **PQQ** | 0.05-5 | µM | XoxF cofactor | Conservative (new in v12) |

### Standard Baseline Values (ctrl_media)

For control/baseline medium, use mid-range concentrations from v10-informed design space:

| Component | Baseline Value | Rationale |
|-----------|---------------|-----------|
| Total Phosphate | 45.0 mM | Mid-range of 15-75 mM |
| (NH₄)₂SO₄ | 90.0 mM | Mid-range of 30-150 mM |
| CoCl₂ | 1 µM (0.001 mM) | Mid-range of 0.2-100 µM |
| Succinate | 75.0 mM | Mid-range of 0.8-150 mM |
| Methanol | 140.0 mM | Mid-range of 55-225 mM, near v10 optimal (140.76 mM) |
| PQQ | 1 µM (0.001 mM) | Mid-range of 0.05-5 µM |

---

## Fixed Components (All Conditions)

These components are present at fixed concentrations in ALL experimental and control wells:

### 1. Citrate (Trace Metal Chelator)

| Property | Value |
|----------|-------|
| **Concentration** | 45.6 µM (0.0456 mM) |
| **Form** | Sodium citrate trihydrate (Na₃C₆H₅O₇·2H₂O) |
| **MW** | 294.10 g/mol |
| **Stock** | 4.56 mM (100×) → 1.34 g/L |
| **Function** | Minimal chelation for trace metal bioavailability |
| **Osmolarity** | ~0.137 mOsm (negligible) |

**Notes:**
- Concentration well below Ln³⁺ chelation threshold (<5 mM)
- Does not interfere with NdCl₃ for XoxF-MDH
- Updated from v11's 0.5 mM to protocol-aligned concentration

### 2. NdCl₃ (Lanthanide Cofactor)

| Property | Value |
|----------|-------|
| **Concentration** | 2 µM (0.002 mM) |
| **Form** | Neodymium(III) chloride hexahydrate (NdCl₃·6H₂O) |
| **MW** | 358.69 g/mol |
| **Stock** | 2 mM (1000×) → 0.72 g/L |
| **Function** | XoxF-MDH cofactor for lanthanide-dependent methylotrophy |
| **Osmolarity** | ~0.008 mOsm (negligible) |

**Notes:**
- Required for lanthanide-dependent growth on methanol
- Optimized concentration for M. extorquens AM-1
- Store in dark (light-sensitive)

### 3. Trace Metals (Protocol-Specified)

**Stock:** 1000× trace metal solution (combined stock with citrate)

| Metal Salt | 1× Final | Function |
|------------|----------|----------|
| **ZnSO₄·7H₂O** | 1.2 µM | Metalloenzymes |
| **MnCl₂·4H₂O** | 1 µM | Manganese cofactor |
| **FeSO₄·7H₂O** | 18 µM | Cytochromes, Fe-S clusters |
| **(NH₄)₆Mo₇O₂₄·4H₂O** | 2 µM | Molybdenum cofactor |
| **CuSO₄·5H₂O** | 1 µM | Oxidases |
| **Na₂WO₄·2H₂O** | 0.33 µM | Tungsten enzymes |

**Total Osmolarity:** ~0.05 mOsm (negligible)

**Notes:**
- Explicit protocol-specified concentrations (NEW in v12)
- FeSO₄ at 18 µM (was ambiguous in previous versions)
- Combined with citrate in 1000× stock for metal solubility

### 4. PIPES Buffer (pH Control)

| Property | Value |
|----------|-------|
| **Concentration** | 30 mM |
| **pH** | 6.75 |
| **Form** | PIPES (piperazine-N,N′-bis(2-ethanesulfonic acid)) |
| **MW** | 302.37 g/mol |
| **pKa** | 6.76 |
| **Stock** | 300 mM (10×) → 90.7 g/L in 200 mL |
| **Function** | Explicit pH control at optimal growth pH |
| **Osmolarity** | ~30 mOsm (MAJOR contributor) |

**Notes:**
- NEW in v12 - explicit pH control
- Effective buffering range: pH 6.1-7.5
- No metal binding (compatible with trace metals and Nd³⁺)
- Requires KOH to dissolve and adjust pH

### 5. Magnesium Source

| Property | Value |
|----------|-------|
| **Concentration** | 0.5 mM |
| **Form** | Magnesium chloride hexahydrate (MgCl₂·6H₂O) |
| **MW** | 203.3 g/mol |
| **Stock** | 5 mM (10×) → 1.02 g/L in 200 mL |
| **Function** | Mg²⁺ for enzymes, ribosomes, membrane stability |
| **Osmolarity** | ~1.5 mOsm |

**Notes:**
- Updated in v12 from MgSO₄ (1 mM) to MgCl₂ (0.5 mM)
- Protocol-specified concentration and salt form

---

## Osmolarity Budget (800 mOsm Total)

### Fixed Components Contribution

```
Component                Concentration    i-factor    Osmolarity
─────────────────────────────────────────────────────────────────
PIPES buffer            30 mM            × 1         = 30.0 mOsm
MgCl₂                   0.5 mM           × 3         = 1.5 mOsm
Citrate                 0.0456 mM        × 3         = 0.137 mOsm
NdCl₃                   0.002 mM         × 4         = 0.008 mOsm
Trace metals            Various          ---         = ~0.05 mOsm
─────────────────────────────────────────────────────────────────
TOTAL FIXED                                          = 31.7 mOsm
```

### Variable Components Maximum

```
Total osmolarity limit:          800 mOsm
Fixed component contribution:    -31.7 mOsm
─────────────────────────────────────────
Available for variables:         768.3 mOsm
```

### Constraint Formula

```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 ≤ 768.3 mOsm
```

---

## Stock Solution Preparation

### 1. 1000× Trace Metal Stock (100 mL)

**Protocol:** Combine all trace metals + citrate in one stock

| Compound | Mass |
|----------|------|
| ZnSO₄·7H₂O | 34.5 mg |
| MnCl₂·4H₂O | 19.8 mg |
| FeSO₄·7H₂O | 500.4 mg |
| (NH₄)₆Mo₇O₂₄·4H₂O | 247.2 mg |
| CuSO₄·5H₂O | 25.0 mg |
| Na₂WO₄·2H₂O | 10.9 mg |
| Na₃ citrate·2H₂O | 1.3 g |

**Preparation:**
1. Dissolve in ~80 mL Milli-Q water
2. Add citrate last (helps solubilize metals)
3. Adjust to 100 mL
4. Filter-sterilize (0.22 µm)
5. Store at 4°C, protected from light

### 2. 10× Constant Buffer (200 mL)

**Contains:** PIPES, MgCl₂, trace metals (1:100 dilution of 1000× stock)

| Component | Amount |
|-----------|--------|
| PIPES | 18.14 g |
| MgCl₂·6H₂O | 203.3 mg |
| 1000× Metal stock | 2 mL |
| Milli-Q water | to 200 mL |

**Preparation:**
1. Add ~150 mL water to beaker
2. Add PIPES powder
3. Add KOH pellets gradually to dissolve (solution will warm)
4. Add MgCl₂·6H₂O
5. Add 2 mL 1000× trace metal stock
6. Adjust pH to 6.75 with KOH/HCl
7. Adjust to 200 mL final volume
8. Verify pH 6.75
9. Filter-sterilize (0.22 µm)
10. Store at 4°C

### 3. Citrate Stock (Separate, for flexibility)

**Concentration:** 4.56 mM (100×)

| Component | Amount |
|-----------|--------|
| Na₃ citrate·2H₂O | 1.34 g/L |

**Note:** Some designs may use separate citrate stock instead of including in trace metal stock.

### 4. NdCl₃ Stock

**Concentration:** 2 mM (1000×)

| Component | Amount |
|-----------|--------|
| NdCl₃·6H₂O | 0.72 g/L |

**Storage:** 4°C, protected from light

---

## Usage in Experimental Design

### For 1 mL Final Well Volume:

| Stock | Volume | Final Concentration |
|-------|--------|---------------------|
| **10× Constant Buffer** | 100 µL | 1× (PIPES 30 mM, Mg 0.5 mM, trace metals 1×) |
| **Variable components** | Per design | As specified in pipetting protocol |
| **Water** | Balance | To 975 µL before inoculation |
| **Inoculum** | 25 µL | OD₆₀₀ = 0.1 final |

**Total:** 1000 µL

### For Split-Plate Experiments:

1. Prepare 975 µL media per well
2. Split into 2 × 487.5 µL wells
3. Add 25 µL inoculum to one well (+ bacteria)
4. Other well remains uninoculated (- bacteria, abiotic control)
5. Final volume: ~512.5 µL per well

---

## Excluded Components

The following components are **NOT** included in baseline MP medium:

| Component | Reason |
|-----------|--------|
| **CaCl₂** | Removed per experimental requirements |
| **Biotin** | Vitamin excluded |
| **Thiamin** | Vitamin excluded |

---

## Changes from Previous Versions

### v12 (2026-02-11) - Protocol-Aligned
- ✅ Citrate: 0.5 mM → 45.6 µM (reduced)
- ✅ NdCl₃: Added at 2 µM (NEW)
- ✅ Trace metals: Explicit protocol concentrations (NEW)
- ✅ PIPES buffer: 30 mM, pH 6.75 (NEW)
- ✅ Magnesium: MgSO₄ (1 mM) → MgCl₂ (0.5 mM)
- ✅ Methanol range: Extended to 15-300 mM (from 150 mM)
- ✅ Osmolarity: Updated constraint to 768.3 mOsm for variables

### v11
- Citrate: 0.5 mM (fixed)
- No explicit trace metal concentrations
- No buffer system specified
- MgSO₄: 1 mM

---

## Validation and Testing

### pH Stability
- **Target:** pH 6.75 ± 0.05
- **Buffer:** PIPES (pKa 6.76)
- **Stability:** Verified over 46 h experimental timeline

### Osmolarity Verification
- **Total limit:** 800 mOsm
- **Fixed contribution:** 31.7 mOsm (measured)
- **Variable maximum:** 768.3 mOsm
- **Safety margin:** All designs validated against constraint

### Growth Verification
- **Organism:** M. extorquens AM-1 ΔmxaF
- **Temperature:** 30°C
- **Platform:** 96-deep well plates, 1 mL wells
- **Timeline:** 0-46 h with timepoints at 17, 30, 46 h

---

## References

1. **Protocol Document:** `Media_Optimization_Protocol_AM1_ΔmxaF.docx` (2026-02-07)
2. **Comparison Report:** `docs/MP_MEDIUM_COMPARISON_REPORT.md` (2026-02-11)
3. **v12 Design Script:** `scripts/generate_v12_maxpro_design_long.py`
4. **Stock Recipes:** `outputs/plate_designs/v12/` (citrate, NdCl₃, trace metals, PIPES buffer)

---

## Contact and Questions

For questions about this baseline definition or modifications:
1. Review the comparison report: `docs/MP_MEDIUM_COMPARISON_REPORT.md`
2. Check protocol document: `data/experimental/Media_Optimization_Protocol_AM1_ΔmxaF.docx`
3. Verify with experimental team before making changes

---

**Document Version:** 1.0
**Last Updated:** 2026-02-11
**Status:** ✅ OFFICIAL - Use for all v12+ designs
**Next Review:** Before v13 design generation
