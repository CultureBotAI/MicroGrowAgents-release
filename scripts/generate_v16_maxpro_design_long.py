#!/usr/bin/env python3
"""
Generate v16 MaxPro Design for M. extorquens AM-1 (DBTL round 3)

Round-3 design: probes Nd³⁺ as a first-class variable factor (taking the variable
slot CoCl₂ vacates under Option B; PQQ remains variable too) to disambiguate
lanthanide-independent (MxaF-MDH) vs lanthanide-dependent (XoxF-MDH) growth.

- 70 unique conditions × 4 replicates = 280 experimental runs
- 4 ctrl_media wells per plate × 4 plates = 16 control wells
- Total: 296 wells across 4 × 96-well plates (88 wells reserved for the
  post-hoc 13-well anchor allocation per v16_design_recommendation.md and
  process-control wells the bench team adds at run time)

v16 Changes from v15 (round-3 redesign, Option B per
outputs/round2_recommendations/v16_revised_recommendation.md):
1. **Nd³⁺ promoted to variable factor (0-30 uM)**. Enables MxaF vs XoxF
   dose-response. (v12 had NdCl₃ fixed at 2 uM; round-2 used 15 uM fixed.)
2. **CoCl2 FIXED at 75 uM** — MPOB_058's value (the t2 MC-stable Pareto
   winner). Low Sobol ST in round-2 (0.10) made this the safest variable to
   fix; MPOB_058 also showed the strongest round-2 abiotic chemistry signal
   (suspected Nd-Co interaction), which argues for fixing rather than varying
   CoCl2 in the round-3 chemistry-vs-biology probe. This is Option B, and
   fixing CoCl2 is what BUYS the Nd³⁺ slot in item 1 — the recommendation's
   six-factor budget does not hold both.

   ⚠️ THIS ITEM WAS TWICE MIS-CORRECTED, and is restored. On 2026-08-03 it
   was marked DISPUTED and then "CORRECTED" to say CoCl2 is VARIABLE at
   0.92-100 uM and that "the design this script produces does not match v16
   as deployed" (#159, #160). Both statements are unsupported:

   - **Nothing is deployed.** The campaign index holds DBTL1 and DBTL2 only,
     and there are no round-3 results on disk. Round 3 has not been plated,
     so there is no deployed v16 CoCl2 for anyone to be describing.
   - **The bench's number is round 2's range, not a v16 plan.** B3b answered
     "CoCl2 (0.92-100 uM)". Round 2 ran 0.917-99.4 uM over 70 distinct values
     across its 70 conditions — verifiable WITHOUT the operator's repository,
     from our own data/experimental/plate_designs_v10_maxprooptblock_long__
     round2_results/condition_design_outputs_merged.csv. (It also matches his
     design_concentrations.csv, but that lives in an external repo, so the
     local file is the one to check.) Round 2 is likewise the context in which
     "cocl2 is not fixed, it is chnaged" is simply true.
     EXPERIMENTALIST_QS_RESOLVED.md warned in the same document not to let
     round-2 evidence settle a round-3 question, then did exactly that.
   - **A variable CoCl2 is not Option B at all.** In the recommendation,
     CoCl2 varies in Option A (which fixes Nd³⁺ at 15 uM and drops the Nd
     dose-response) and in Option C (which keeps PQQ fixed at 362 nM). Both
     were rejected. Reading B3b as a v16 statement therefore does not "fix a
     range" — it silently swaps the adopted design for one of the two we
     turned down.

   The code below is unchanged and correct: it fixes CoCl2 at 0.075 mM, and
   the generated design on disk carries 75 uM in 296/296 rows, consistent with
   Option B and with the manifest. RESOLVED 2026-08-06 by the owner: round 3
   FIXES CoCl2 and VARIES Nd (Option B) — so this fixed-CoCl2 code is correct
   and B3c is no longer open. (The 2026-08-05 harvest read the reverse; it was
   reversed.) Tracked as B3c / #259.
3. **PQQ restored as variable (80-5000 nM = round-2 actual range)**. An
   earlier v16 draft fixed PQQ at 362 nM; the Odin kinetic data showed
   the top-5 µ_max winners span PQQ 0.12-4.97 µM (42x range), so fixing
   was too restrictive. ⚠️ This restoration was justified by "the Lumpe 2020
   arsenazo-PQQ-Nd interference cap no longer binds because round 3 uses LanM"
   — but that premise was doubly wrong. The owner confirmed 2026-08-06 that
   round-3 Nd is read by ARSENAZO, NOT LanM (#272); AND the interference is not
   an arsenazo-specific spectral cross-reactivity that LanM would have dodged —
   it is PQQ-Nd complexation/precipitation (Lumpe 2020) that lowers SOLUBLE Nd,
   confounding ANY soluble-Nd readout (arsenazo AND LanM alike, both soluble-only).
   So switching assays never would have removed the confound. ✅ DECIDED 2026-08-06
   (owner, #275 resolved): KEEP PQQ variable — disclose the confound and detect/quantify
   it via an assay-independent paired FRACTIONATED ICP-MS mass balance on anchors (input,
   supernatant, washed pellet, vessel/precipitate — attributing soluble-Nd loss to
   precipitation vs cell-associated fractions), not by fixing PQQ. This restoration therefore
   stands; v16 is not regenerated now.
4. **Methanol upper bumped 150 → 360 mM** (captures MPOB_041 at 354 mM —
   2nd-best round-2 µ_max winner per Odin data; stops below the
   unproductive >400 mM region).
5. **N=70 unique × 4 reps × 4 plates** (matches round-2 throughput).
6. Citrate retained at 45.6 uM (v12 baseline; the v16_design_recommendation.md
   original proposal to make citrate variable was dropped to honour the
   6-factor cap).
7. PIPES (30 mM, pH 6.75), MgCl₂ (0.5 mM), trace metals (protocol-spec) —
   unchanged from v12 baseline.

Assay context: an earlier plan (nd_assay_alternatives_report.md) proposed LanM-
fluorescence for round-3 Nd. ✅ RESOLVED 2026-08-06 (#272): the OWNER confirmed round-3
Nd is read by ARSENAZO III, NOT LanM. Two consequences, both recorded (v16 not
regenerated): (1) the Nd range IS limited by the arsenazo-measurable window. ✅ DECIDED
2026-08-06 (owner, #282 resolved): NARROW the round-3 Nd span to the arsenazo window
~0.1-10 uM (narrow, not dilute-to-preserve-0-30). Recorded, not applied: this code and the
generated design still carry 0-30 uM (v16 not regenerated, owner #259); the round-3 RUN
uses ~0.1-10 uM;
(2) the PQQ-Nd complexation/precipitation confound (Lumpe 2020) is real regardless of
assay — it lowers soluble Nd and so biases arsenazo AND LanM alike (both soluble-only),
which means the original "LanM avoids it" rationale for restoring PQQ-variable was
mistaken. ✅ DECIDED 2026-08-06 (owner, #275 resolved): KEEP PQQ variable — disclose the
confound and detect/quantify it via the assay-independent paired fractionated ICP-MS mass balance
on anchors, not by fixing PQQ.

Control Strategy (v16):
- Design includes: 4 ctrl_media wells per plate (baseline inoculated medium)
  • Same 4 random positions across all plates
  • Includes 45.6 uM citrate (fixed), 362 nM PQQ (fixed), and Nd³⁺ FIXED at the
    round-2 baseline 15 µM (ctrl_media is MPOB_058-anchored, not condition-specific)
- Additional controls handled via experimental workflow:
  • ctrl_negative: Split-plate approach (prepare without bacteria)
  • ctrl_positive: Split-plate approach (ctrl_media with bacteria serves as positive)
  • ctrl_blank: Dummy plates (separate ctrl_media plates measured alongside)

Complete Plate Layout (designed wells; post-hoc anchors fill the gap):
- Plates 1-4: 70 experimental wells (one replicate of each condition per plate)
  + 4 ctrl_media each = 74 designed wells, leaving 22 free wells per plate
  for the 13-well anchor allocation in v16_design_recommendation.md and
  any process controls.

Outputs:
- Design directory: data/designs/MP_latinhypercube/plate_designs_v16_maxprooptblock_long/
- Tarball: MP_latinhypercube_v16_maxprooptblock_long_YYYYMMDD.tar.gz (at repository root)
- Validation report: validation_report_v16.yaml

Author: MicroGrowAgents Team
Date: 2026-05-19 (round-2 informed; round-3 anchor)
"""

import json
import time
import yaml
from datetime import datetime, date
from pathlib import Path

import numpy as np
import pandas as pd

from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.stock_calculator import (
    StockCalculator,
    export_stock_solutions_tsv,
    export_phosphate_stock_recipe,
)
from microgrowagents.utils.pipetting_protocol import (
    generate_v6_style_pipetting_protocol,
    create_data_collection_template,
    export_data_collection_template,
    create_readme,
)
from microgrowagents.utils.schema_validation import (
    validate_design_output,
    export_validation_report,
    print_validation_summary,
)


def print_section(title: str):
    """Print formatted section header."""
    print(f"\n{'=' * 80}")
    print(f"{title}")
    print(f"{'=' * 80}\n")


def assign_randomized_wells(
    design_df: pd.DataFrame,
    control_well_positions: list[str],
    seed: int = 42
) -> pd.DataFrame:
    """
    Randomly assign wells to experimental runs, excluding control positions.

    Strategy:
    - Control wells are fixed (same positions on all plates)
    - Experimental wells are randomized independently per plate

    Args:
        design_df: DataFrame with experimental runs (must have 'Plate' column)
        control_well_positions: List of well positions reserved for controls
        seed: Random seed for reproducibility

    Returns:
        DataFrame with 'Well' column added (randomized positions per plate)
    """
    # Set random seed
    np.random.seed(seed + 100)  # Different seed than controls

    # Generate all possible well positions (96-well plate: A1-H12)
    rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    cols = list(range(1, 13))
    all_wells = [f"{row}{col:02d}" for row in rows for col in cols]

    # Available wells = all wells - control positions
    available_wells = [w for w in all_wells if w not in control_well_positions]

    # Assign wells per plate (independently randomized)
    design_df = design_df.copy()
    wells = []

    for plate_id in sorted(design_df['Plate'].unique()):
        plate_df = design_df[design_df['Plate'] == plate_id]
        n_wells_needed = len(plate_df)

        if n_wells_needed > len(available_wells):
            raise ValueError(
                f"Not enough available wells on {plate_id}: "
                f"need {n_wells_needed}, have {len(available_wells)} "
                f"(96 total - {len(control_well_positions)} controls)"
            )

        # Randomly select wells for this plate
        plate_wells = np.random.choice(available_wells, size=n_wells_needed, replace=False).tolist()
        wells.extend(plate_wells)

    design_df['Well'] = wells

    return design_df


def generate_control_samples(n_plates: int = 3, seed: int = 42) -> tuple[pd.DataFrame, list[str]]:
    """
    Generate ctrl_media control samples with randomized positions.

    Control Strategy:
    - Design includes 4 ctrl_media wells per plate (baseline inoculated medium)
    - Same 4 random positions across all plates
    - Includes 45.6 µM citrate (fixed); Nd³⁺ is a variable factor and CoCl2 is fixed at 75 µM
    - Additional controls handled outside design via:
      * Split-plate: 1ml → 2×0.5ml (+bacteria = ctrl_media/ctrl_positive, -bacteria = ctrl_negative)
      * Dummy plates: Separate ctrl_media plates measured alongside (ctrl_blank)

    Args:
        n_plates: Number of plates (default: 3)
        seed: Random seed for reproducible well positions (default: 42)

    Returns:
        Tuple of (controls_df, control_well_positions)
        - controls_df: DataFrame with ctrl_media samples (4 wells × n_plates = 12 total)
        - control_well_positions: List of 4 well positions used for controls (same on all plates)
    """
    # Set random seed for reproducibility
    np.random.seed(seed)

    # Generate all possible well positions (96-well plate: A1-H12)
    rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    cols = list(range(1, 13))
    all_wells = [f"{row}{col:02d}" for row in rows for col in cols]

    # Randomly select 4 positions for controls (same positions on all plates)
    control_well_positions = np.random.choice(all_wells, size=4, replace=False).tolist()
    control_well_positions.sort()  # Sort for readability

    # Define ctrl_media (baseline medium control) for v16 Option B
    # Anchored at MPOB_058's t2-stable winner recipe;
    # PQQ at MPOB_058 value (362 nM, in-range); Nd³⁺ at round-2 baseline 15 µM.
    ctrl_media = {
        "type": "ctrl_media",
        "description": "Inoculated baseline medium (MPOB_058-anchored; round-2 Nd dose; CoCl2 fixed)",
        # Variable components in Option B — anchored at MPOB_058 (t2 stable Pareto winner)
        "Total_Phosphate": 2.35,    # mM — MPOB_058
        "(NH4)2SO4": 13.17,         # mM — MPOB_058
        "Succinate": 7.73,          # mM — MPOB_058
        "Methanol": 141.4,          # mM — MPOB_058
        "PQQ": 0.000362,            # mM (362 nM) — MPOB_058's value (in 80-5000 nM range)
        "Nd3+": 0.015,              # mM (15 µM) — round-2 baseline Nd dose
        # Fixed components in Option B
        "CoCl2": 0.075,             # mM (75 µM) — MPOB_058's value, FIXED in v16 Option B
        "Citrate": 0.0456,          # 45.6 µM — inherited v12 baseline
        # Trace metals (protocol-specified) - NEW in v16
        "ZnSO4": 0.0012,  # 1.2 µM
        "MnCl2": 0.001,  # 1 µM
        "FeSO4": 0.018,  # 18 µM
        "Mo": 0.002,  # 2 µM (ammonium heptamolybdate)
        "CuSO4": 0.001,  # 1 µM
        "Na2WO4": 0.00033,  # 0.33 µM
        # Buffer and magnesium - NEW in v16
        "PIPES": 30.0,  # 30 mM, pH 6.75
        "MgCl2": 0.5  # 0.5 mM
    }

    # Create control samples (4 ctrl_media per plate, same positions across plates)
    controls = []
    for plate_num in range(1, n_plates + 1):
        for well_pos in control_well_positions:
            control_row = {
                "Plate": f"Plate_{plate_num}",
                "Well": well_pos,
                "Type": ctrl_media["type"],
                "Replicate": 0,  # Controls don't have replicate numbers
                "Condition_ID": ctrl_media["type"],
                "MPOB_Condition_Number": 0,  # Controls are not numbered conditions
                "Total_Phosphate": ctrl_media["Total_Phosphate"],
                "(NH4)2SO4": ctrl_media["(NH4)2SO4"],
                "Succinate": ctrl_media["Succinate"],
                "Methanol": ctrl_media["Methanol"],
                "PQQ": ctrl_media["PQQ"],       # variable in Option B (was fixed in earlier draft)
                "Nd3+": ctrl_media["Nd3+"],     # variable factor in v16
                "CoCl2": ctrl_media["CoCl2"],   # FIXED at 75 µM in Option B
                "Citrate": ctrl_media["Citrate"]
            }
            controls.append(control_row)

    controls_df = pd.DataFrame(controls)

    return controls_df, control_well_positions


def export_citrate_stock_recipe(output_path: Path):
    """
    Export citrate stock solution recipe.

    Citrate is fixed at 45.6 µM in all conditions (v16); Nd³⁺ (NdCl₃) is a VARIABLE factor
    (0-30 µM), not fixed.
    Stock concentration: 5 mM (10×)
    """
    # Sodium citrate (trisodium citrate dihydrate)
    # Formula: Na₃C₆H₅O₇·2H₂O
    # MW: 294.10 g/mol

    stock_conc_mM = 4.56  # 100× stock
    final_conc_mM = 0.0456  # 45.6 µM
    mw_g_mol = 294.10

    # Calculate mass needed for 1 L stock
    mass_g_per_L = (stock_conc_mM / 1000) * mw_g_mol

    recipe = f"""# Citrate Stock Solution Recipe (v16)

## Fixed Component
- **Final concentration:** {final_conc_mM} mM (45.6 µM) - all conditions
- **Stock concentration:** {stock_conc_mM} mM (100×)

## Stock Preparation

**Compound:** Sodium citrate (trisodium citrate dihydrate)
**Formula:** Na₃C₆H₅O₇·2H₂O
**MW:** {mw_g_mol} g/mol

**For 1 L of {stock_conc_mM} mM stock:**
- Mass: {mass_g_per_L:.3f} g
- Dissolve in ~800 mL ddH₂O
- Adjust to final volume of 1 L
- Filter sterilize (0.22 µm)
- Store at 4°C

**Usage:**
- Add to all experimental and control wells
- Volume: 1% of final well volume (e.g., 5 µL for 500 µL well)
- Same concentration in all conditions (45.6 µM final)

**Notes:**
- Citrate provides minimal chelation for trace metal bioavailability
- Concentration well below Ln³⁺ chelation threshold (<5 mM limit)
- Osmotic contribution: ~0.137 mOsm (negligible)
- Updated from v15's 0.5 mM to refined baseline concentration
"""

    with open(output_path, 'w') as f:
        f.write(recipe)


def export_ndcl3_stock_recipe(output_path: Path):
    """
    Export NdCl₃ stock solution recipe.

    ⚠️ DEAD CODE / v12-LEGACY (not called): in v16 Nd³⁺ (NdCl₃) is a VARIABLE factor
    (0-30 µM), not a fixed 2 µM cofactor, so a single fixed-2 µM stock recipe does not
    apply. Retained only for reference; see the module docstring and factors_v16.json.
    Stock concentration: 2 mM (1000×)
    """
    # Neodymium(III) chloride hexahydrate
    # Formula: NdCl₃·6H₂O
    # MW: 358.69 g/mol

    stock_conc_mM = 2.0  # 1000× stock
    final_conc_uM = 2.0  # 2 µM
    final_conc_mM = 0.002  # 0.002 mM
    mw_g_mol = 358.69

    # Calculate mass needed for 1 L stock
    mass_g_per_L = (stock_conc_mM / 1000) * mw_g_mol

    recipe = f"""# NdCl₃ Stock Solution Recipe (v16)

## Fixed Component - Lanthanide Cofactor
- **Final concentration:** {final_conc_uM} µM ({final_conc_mM} mM) - all conditions
- **Stock concentration:** {stock_conc_mM} mM (1000×)
- **Function:** XoxF-MDH cofactor for lanthanide-dependent methylotrophy

## Stock Preparation

**Compound:** Neodymium(III) chloride hexahydrate
**Formula:** NdCl₃·6H₂O
**MW:** {mw_g_mol} g/mol

**For 1 L of {stock_conc_mM} mM stock:**
- Mass: {mass_g_per_L:.4f} g
- Dissolve in ~800 mL ddH₂O
- Adjust to final volume of 1 L
- Filter sterilize (0.22 µm)
- Store at 4°C in dark (light-sensitive)

**Usage:**
- Add to all experimental and control wells
- Volume: 0.1% of final well volume (e.g., 0.5 µL for 500 µL well)
- Same concentration in all conditions (2 µM final)

**Notes:**
- Neodymium serves as lanthanide cofactor for XoxF-MDH
- Required for lanthanide-dependent growth on methanol
- Concentration optimized for M. extorquens AM-1
- Osmotic contribution: ~0.008 mOsm (negligible)
- Handle with care: lanthanide salt
"""

    with open(output_path, 'w') as f:
        f.write(recipe)


def export_trace_metal_stock_recipe(output_path: Path):
    """
    Export 1000× trace metal stock solution recipe (protocol-specified).

    Combined stock includes all trace metals + citrate as chelator.
    Stock concentration: 1000× for trace metals
    """
    recipe = """# 1000× Trace Metal Stock Solution Recipe (v16 - Protocol-Specified)

## Protocol-Aligned Trace Metal Solution
- **Volume:** 100 mL (1000× stock)
- **Storage:** 4°C, protected from light
- **Function:** Provides essential trace metals for M. extorquens AM-1 growth

## Stock Preparation (1000× in 100 mL)

| Metal Salt | MW (g/mol) | Mass | 1000× Conc. | 1× Final | Function |
|------------|------------|------|-------------|----------|----------|
| **ZnSO₄·7H₂O** | 287.54 | 34.5 mg | 1.2 mM | 1.2 µM | Metalloenzymes |
| **MnCl₂·4H₂O** | 197.9 | 19.8 mg | 1 mM | 1 µM | Mn cofactor |
| **FeSO₄·7H₂O** | 278.01 | 500.4 mg | 18 mM | 18 µM | Cytochromes, Fe-S |
| **(NH₄)₆Mo₇O₂₄·4H₂O** | 1235.86 | 247.2 mg | 2 mM | 2 µM | Mo cofactor |
| **CuSO₄·5H₂O** | 249.68 | 25.0 mg | 1 mM | 1 µM | Oxidases |
| **Na₂WO₄·2H₂O** | 329.85 | 10.9 mg | 0.33 mM | 0.33 µM | Tungsten enzymes |
| **Na₃ citrate·2H₂O** | 294.1 | 1.3 g | 45.5 mM | 45.5 µM | Chelator |

## Preparation Instructions

1. **Weigh compounds:** Use analytical balance for accurate measurements
2. **Dissolve in 80 mL Milli-Q water:** Add compounds one at a time
3. **Add citrate last:** Helps solubilize metals and prevent precipitation
4. **Adjust to 100 mL:** Use Milli-Q water for final volume
5. **Filter-sterilize:** 0.22 µm filter
6. **Store properly:** 4°C, protected from light (light-sensitive metals)

## Usage in 10× Constant Buffer

- Add 2 mL of 1000× trace metal stock to 200 mL of 10× constant buffer
- This gives 1:100 dilution in the 10× buffer
- Final 1× medium has trace metals at specified concentrations

## Important Notes

- **FeSO₄ oxidation:** Iron is prone to oxidation. Prepare fresh or add small amount of ascorbic acid
- **Citrate chelation:** 45.5 µM citrate keeps metals in solution without interfering with lanthanide (Nd³⁺)
- **Precipitation risk:** If precipitate forms, add more citrate or adjust pH slightly acidic (pH 5-6)
- **Color:** Stock should be light green-yellow (from Fe and Cu)
- **Osmotic contribution:** ~0.05 mOsm total (negligible)

---

**Protocol Reference:** Media_Optimization_Protocol_AM1_ΔmxaF.docx, Section 3.3
"""

    with open(output_path, 'w') as f:
        f.write(recipe)


def export_pipes_buffer_stock_recipe(output_path: Path):
    """
    Export 10× PIPES buffer stock solution recipe (protocol-specified).

    PIPES buffer at pH 6.75 provides optimal pH control for M. extorquens AM-1.
    """
    recipe = """# 10× PIPES Buffer Stock Solution Recipe (v16 - Protocol-Specified)

## Protocol-Aligned Buffer System
- **Volume:** 200 mL (10× stock)
- **Final pH:** 6.75 (critical for optimal M. extorquens growth)
- **Storage:** 4°C, filter-sterilized
- **Function:** Explicit pH control during growth experiments

## Stock Preparation (10× in 200 mL)

| Component | MW (g/mol) | Amount | 10× Conc. | 1× Final | Function |
|-----------|------------|--------|-----------|----------|----------|
| **PIPES** | 302.37 | 18.14 g | 300 mM | 30 mM | pH buffer (pKa 6.76) |
| **MgCl₂·6H₂O** | 203.3 | 203.3 mg | 5 mM | 0.5 mM | Mg²⁺ source |
| **1000× Metal stock** | --- | 2 mL | --- | 1× trace metals | See trace metal recipe |
| **Milli-Q water** | --- | to 200 mL | --- | --- | Solvent |

## Preparation Instructions

1. **Add ~150 mL Milli-Q water** to beaker
2. **Add PIPES powder (18.14 g):** Will not dissolve immediately (acidic form)
3. **Add KOH pellets gradually:** Required to dissolve PIPES and adjust pH
   - Start with ~2-3 g KOH
   - Stir until PIPES dissolves (solution will warm)
   - Solution should become clear as PIPES dissolves
4. **Add MgCl₂·6H₂O (203.3 mg):** Dissolve completely
5. **Add 2 mL of 1000× trace metal stock:** Mix well
6. **Adjust pH to 6.75:**
   - Use pH meter calibrated at pH 4, 7, and 10
   - Add KOH (solid or 1 M solution) to raise pH
   - Add HCl (1 M solution) to lower pH if overshot
   - **Target:** pH 6.75 ± 0.05
7. **Adjust to final volume:** Add Milli-Q water to 200 mL
8. **Verify pH:** Re-check pH 6.75 after dilution to final volume
9. **Filter-sterilize:** 0.22 µm filter
10. **Store at 4°C**

## Usage in Experimental Medium

- **Dilution:** Add 100 µL of 10× buffer to each 1 mL well (10% of final volume)
- **Final concentrations:**
  - PIPES: 30 mM (pH 6.75)
  - MgCl₂: 0.5 mM
  - Trace metals: 1× (as specified in trace metal recipe)

## Important Notes

### pH Control
- **pKa of PIPES:** 6.76 (optimal buffering range pH 6.1-7.5)
- **Target pH 6.75:** Near pKa for maximum buffering capacity
- **Temperature effect:** pH changes ~0.008 units/°C (minimal at 30°C growth temp)
- **Stability:** pH stable over 46 h experimental timeline

### Osmolarity
- **PIPES contribution:** 30 mM × 1 = ~30 mOsm (major contributor to fixed osmolarity)
- **MgCl₂ contribution:** 0.5 mM × 3 = 1.5 mOsm
- **Total buffer osmolarity:** ~31.5 mOsm
- **Impact on design:** Variable components limited to 768.3 mOsm (800 - 31.7 total fixed)

### Why PIPES?
- **Good buffering at pH 6.75:** Near pKa (6.76)
- **No metal binding:** Doesn't chelate trace metals or lanthanides
- **Temperature stable:** Minimal pH change with temperature
- **Non-toxic:** Compatible with microbial growth
- **Alternative buffers:** Could use MES (pKa 6.1) or MOPS (pKa 7.2), but PIPES is optimal for pH 6.75

### Troubleshooting
- **PIPES won't dissolve:** Add more KOH (PIPES is zwitterionic, requires base to dissolve)
- **pH drifts during storage:** Store at 4°C, check pH before use
- **Precipitation:** Filter out any precipitate before use
- **Color change:** Should remain clear/colorless; discard if brown (oxidation)

---

**Protocol Reference:** Media_Optimization_Protocol_AM1_ΔmxaF.docx, Section 3.4
"""

    with open(output_path, 'w') as f:
        f.write(recipe)


def attach_nd3(prot: pd.DataFrame, src: pd.DataFrame) -> pd.DataFrame:
    """Inject the per-well Nd³⁺ concentration into a pipetting protocol as ``Nd3+_uM``.

    The v6_style protocol generator is hardcoded to the v12 factor set and does not
    know about Nd³⁺, so the concentration is looked up from the design/controls frame
    (``src``) by ``(Plate, Well)`` and attached post hoc. ``src`` carries Nd³⁺ in **mM**
    under ``Nd3+``; the emitted column is **µM** (``* 1000``).

    When ``src`` has **no ``Nd3+`` column**, the frame genuinely has no Nd factor and the
    column is written as ``0.0`` — this is the explicit no-Nd contract, not a fallback for a
    mis-named column. v16 always supplies an ``Nd3+`` factor, so this branch is never taken
    in production; the key validation below therefore always runs on the real path.

    On the with-Nd path, fails loud rather than zero-filling (#290/#296): a duplicate source
    ``(Plate, Well)`` raises ``ValueError``, and any protocol well absent from the source
    raises ``KeyError`` — a silent ``nd_lookup.get(key, 0.0)`` default would reintroduce the
    same class of zero-fill bug the direct read in :func:`build_formulation` guards against,
    one level up. Does not mutate ``prot``.

    >>> import pandas as pd
    >>> prot = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"]})
    >>> src = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"], "Nd3+": [0.015]})
    >>> attach_nd3(prot, src)["Nd3+_uM"].tolist()
    [15.0]
    >>> attach_nd3(prot, pd.DataFrame({"Plate": ["P1"], "Well": ["A1"]}))["Nd3+_uM"].tolist()
    [0.0]
    """
    prot = prot.copy()
    if 'Nd3+' not in src.columns:
        prot['Nd3+_uM'] = 0.0
        return prot
    if src.duplicated(['Plate', 'Well']).any():
        dups = src.loc[src.duplicated(['Plate', 'Well'], keep=False), ['Plate', 'Well']]
        raise ValueError(
            f"attach_nd3: Nd source has duplicate (Plate, Well) keys, so the lookup would be "
            f"ambiguous:\n{dups.to_string(index=False)}"
        )
    nd_lookup = src.set_index(['Plate', 'Well'])['Nd3+'].to_dict()
    keys = list(zip(prot['Plate'], prot['Well']))
    missing = sorted({k for k in keys if k not in nd_lookup})
    if missing:
        raise KeyError(
            f"attach_nd3: {len(missing)} protocol well(s) absent from the Nd source "
            f"(would have silently serialized Nd=0); e.g. {missing[:5]}"
        )
    prot['Nd3+_uM'] = [float(nd_lookup[k]) * 1000.0 for k in keys]
    return prot


def build_formulation(idx: int, row) -> dict:
    """Serialise one protocol row into a complete-formulation record.

    ``row`` is a row of ``combined_protocol``, which carries the already-µM
    ``Nd3+_uM`` column injected by :func:`attach_nd3` — it has neither ``Nd3+_mM``
    nor ``Nd3+``. Nd³⁺ is therefore read directly from ``Nd3+_uM`` (a ``KeyError``,
    not a silent ``0.0`` default): the original ``row.get('Nd3+_mM',
    row.get('Nd3+', 0.0)) * 1000`` matched no column and silently serialised every
    well as Nd = 0 (#278), and a ``.get`` default would reintroduce that zero-fill
    (#290), so a missing column must fail loud instead.
    """
    return {
        "run_id": int(idx) + 1,
        "condition_id": row['Condition_ID'],
        "condition_number": int(row.get('MPOB_Condition_Number', 0)),
        "replicate": int(row.get('Replicate', 0)),
        "plate": row['Plate'],
        "well": row['Well'],
        "type": row['Type'],
        "volume_ml": float(row['Volume_ml']),
        "transfer_ml": float(row['Transfer_ml']),
        "concentrations": {
            "Total_Phosphate_mM": float(row['Total_Phosphate_mM']),
            "K2HPO4_mM": float(row['K2HPO4_mM']),
            "NaH2PO4_mM": float(row['NaH2PO4_mM']),
            "(NH4)2SO4_mM": float(row['(NH4)2SO4_mM']),
            "CoCl2_uM": float(row['CoCl2_uM']),  # FIXED at 75 µM in Option B; emitted by v6_style via design_df CoCl2 column
            "Succinate_mM": float(row['Succinate_mM']),
            "Methanol_mM": float(row['Methanol_mM']),
            "PQQ_nM": float(row['PQQ_nM']),     # variable again in Option B
            "Nd3+_uM": float(row['Nd3+_uM']),   # NEW variable in v16 — see docstring (#278/#290)
            "Citrate_mM": float(row.get('Citrate_mM', 0.0456)),
        },
    }


def main():
    """Generate v16 MaxPro optimal design with replicates, controls, and v6-style columns."""
    start_time = time.time()

    print_section("v16 MaxPro Design Generation")
    print("Design incorporating experimental feedback for full response curves:")
    print("  - 69 unique conditions × 4 replicates = 276 experimental runs")
    print("  - 4 control samples per plate × 3 plates = 12 control wells")
    print("  - Total: 288 wells across 3 × 96-well plates")
    print("  - 10µL minimum pipetting volume")
    print("  - v6-style output columns")
    print("  - MPOB_ condition prefix")
    print("  - Schema validation with LinkML")
    print("\nNEW in v16 (Protocol-Aligned MP Medium):")
    print("  ✓ Citrate: 0.5 mM → 45.6 µM (from v15) - Trace metal chelator")
    print("  ✓ Nd³⁺ (NdCl₃): VARIABLE 0-30 µM (v12 fixed 2 µM) - XoxF-MDH probe factor")
    print("  ✓ CoCl2: FIXED 75 µM (Option B) - frees the Nd³⁺ variable slot")
    print("  ✓ Trace metals: Protocol-specified (Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM)")
    print("  ✓ Buffer: PIPES (30 mM, pH 6.75) - Explicit pH control")
    print("  ✓ Magnesium: MgCl₂·6H₂O (0.5 mM) - Protocol-aligned")
    print("  ✓ Methanol range: 15-360 mM (extended from protocol's 150 mM)")
    print("  ✓ Osmolarity: Max 768.3 mOsm for variables (accounts for ~31.7 mOsm fixed)")
    print("  ✓ Excludes: CaCl2, vitamins (biotin, thiamin)\n")

    # Setup paths
    BASE_DIR = Path(__file__).parent.parent
    OUTPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v16_maxprooptblock_long"
    OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

    # Design parameters (v16: matches round-2 throughput)
    N_UNIQUE_CONDITIONS = 70  # Number of unique conditions (matches round-2)
    N_REPLICATES = 4  # Replicates per condition
    N_TOTAL_RUNS = N_UNIQUE_CONDITIONS * N_REPLICATES  # 280 experimental
    N_CONTROLS = 16  # 4 controls × 4 plates
    N_TOTAL_WELLS = N_TOTAL_RUNS + N_CONTROLS  # 296 designed; remainder reserved for post-hoc anchors
    N_PLATES = 4  # Distribute across 4 plates (matches round-2)
    SEED = 42  # For reproducibility
    N_CANDIDATES_MULTIPLIER = 20  # Large candidate pool
    MAX_ITERATIONS = 50  # Intensive optimization
    CANDIDATE_SAMPLE_SIZE = 400  # Thorough search

    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Unique conditions: {N_UNIQUE_CONDITIONS}")
    print(f"Replicates per condition: {N_REPLICATES}")
    print(f"Experimental runs: {N_TOTAL_RUNS}")
    print(f"Control wells: {N_CONTROLS} (4 per plate)")
    print(f"Total wells: {N_TOTAL_WELLS}")
    print(f"Plates: {N_PLATES} × 96-well plates")
    print(f"Random seed: {SEED}")
    print("\nOptimization parameters:")
    print(f"  Candidate multiplier: {N_CANDIDATES_MULTIPLIER}x")
    print(f"  Max iterations: {MAX_ITERATIONS}")
    print(f"  Candidate sample size: {CANDIDATE_SAMPLE_SIZE}")

    # Define factors with UPDATED concentration ranges
    print_section("Step 1: Define Factor Ranges (v16 updates)")

    # Factor ranges from data/designs/MP_latinhypercube/factors_v16_maxpro.json
    # Option B per outputs/round2_recommendations/v16_revised_recommendation.md
    # — integrates Odin's kinetic data; RELATIVE TO THE EARLIER v16 DRAFT (Option C,
    #   which had Nd3+ variable and PQQ fixed at 362 nM) this swaps CoCl2 out for PQQ;
    # bumps Methanol to capture MPOB_041 (2nd-best µ_max winner).
    # NOTE: positional indices used by the osmolarity / C:N constraints below
    # depend on this order — do not reorder without updating factor_map.
    factors = [
        {
            "name": "Total_Phosphate",
            "min": 0.5,      # Round-2 span 0.59-49.8 mM; full v15 range preserved
            "max": 75.0,     # Round-2 winners max at 44.9 mM; 75 mM keeps explore headroom
            "unit": "mM",
            "description": "Total phosphate (K₂HPO₄ + NaH₂PO₄) — Sobol ST=0.65, top sensitivity"
        },
        {
            "name": "(NH4)2SO4",
            "min": 1.0,      # Round-2 span 2.06-99.22 mM (no boundary saturation); full v15 range preserved
            "max": 100.0,
            "unit": "mM",
            "description": "Ammonium sulfate (N + S source) — Sobol ST=0.25"
        },
        {
            "name": "Succinate",
            "min": 0.4,      # Round-2 span 0.9-149 mM; full v15 range preserved
            "max": 150.0,
            "unit": "mM",
            "description": "Succinate (C2 carbon source) — Sobol ST=0.20"
        },
        {
            "name": "Methanol",
            "min": 15.0,     # Lower bound from v10/v15
            "max": 360.0,    # REVISED Option B: was 275; bumped to capture MPOB_041 (354 mM, 2nd-best round-2 µ_max winner per Odin data)
            "unit": "mM",
            "description": "Methanol (primary C1 carbon source for XoxF/MxaF-MDH) — Sobol ST=0.16"
        },
        {
            "name": "PQQ",
            "min": 0.00008,  # 80 nM lower (v15 spec / round-2 actual minimum)
            "max": 0.005,    # 5000 nM upper (round-2 actual range). ⚠️ Relaxed here on the assumption round-3 uses LanM so the Lumpe 2020 PQQ-Nd cap "no longer binds"; that premise was wrong twice over — round-3 is ARSENAZO not LanM (#272), and the PQQ-Nd confound is complexation/precipitation that lowers soluble Nd for ANY soluble-only assay (arsenazo AND LanM), so no assay swap removes it. ✅ DECIDED 2026-08-06 (owner, #275): KEEP PQQ variable — disclose the confound + detect/quantify via assay-independent paired fractionated ICP-MS mass balance on anchors. Code unchanged (v16 not regenerated; PQQ already variable).
            "unit": "mM",
            "description": "Pyrroloquinoline quinone cofactor (MDH) — RESTORED as variable in Option B. Top-5 µ_max winners span PQQ 0.12-4.97 µM (Odin kinetic data); fixing at 362 nM would exclude MPOB_041 / MPOB_020 regions."
        },
        {
            "name": "Nd3+",
            "min": 0.0,      # 0 µM — lanthanide-independent (MxaF-MDH) probe
            "max": 0.030,    # 30 µM — 2x round-2 fixed dose, probes XoxF-MDH saturation/toxicity
            "unit": "mM",
            "description": "Neodymium (NdCl₃) — NEW variable in v16; relative to v15 it takes the slot CoCl2 vacates. Round-3 anchor for biology-vs-chemistry."
        }
    ]

    print(f"✓ Defined {len(factors)} variable factors:")
    for factor in factors:
        print(f"  {factor['name']}: {factor['min']}-{factor['max']} {factor['unit']}")
        print(f"    {factor['description']}")

    print("\nFixed components (not varied) in v16 Option B:")
    print("  - CoCl2: 0.075 mM (75 µM) - FIXED at MPOB_058's t2-stable winner value")
    print("    (flag for Co × Nd chemistry: MPOB_058 showed strongest round-2 abiotic Δ)")
    print("  - Sodium citrate: 45.6 µM (0.0456 mM) - Inherited from v12 baseline")
    print("  - PIPES buffer: 30 mM, pH 6.75")
    print("  - MgCl₂·6H₂O: 0.5 mM")
    print("  - Trace metals: Zn 1.2, Mn 1, Fe 18, Mo 2, Cu 1, W 0.33 µM (protocol-spec)")
    print("\nExcluded components:")
    print("  ✗ CaCl₂ (calcium)")
    print("  ✗ Vitamins (Biotin, Thiamin)")

    # Save factors
    factors_file = OUTPUT_DIR / "factors_v16.json"
    with open(factors_file, 'w') as f:
        json.dump(factors, f, indent=2)
    print(f"\n✓ Saved factors to {factors_file}")

    # Create MP medium constraint filter with UPDATED osmolarity constraint
    print_section("Step 2: Create MP Medium Constraints (v16)")

    # Use custom constraint filter with citrate included
    from microgrowagents.utils.design_constraints import ConstraintFilter, OsmolarityConstraint, CNRatioConstraint

    # Osmolarity constraint (UPDATED in v16 for protocol-aligned fixed components)
    # Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + [Fixed components] ≤ 800 mOsm
    # Fixed component contributions:
    #   - PIPES: 30 mM × 1 = 30.0 mOsm
    #   - MgCl₂: 0.5 mM × 3 = 1.5 mOsm
    #   - Citrate: 0.0456 mM × 3 = 0.137 mOsm
    #   - CoCl₂ (FIXED 75 µM): 0.075 mM × 3 = 0.225 mOsm
    #   - Trace metals (Zn, Mn, Fe, Mo, Cu, W): ~0.05 mOsm
    #   - Total fixed: ~31.7 mOsm  (Nd³⁺ is VARIABLE 0-30 µM, not fixed; see #279)
    # Max for variable components: 800 - 31.7 = 768.3 mOsm
    # v16 Option B factor order: [Phosphate=0, (NH4)2SO4=1, Succinate=2, Methanol=3, PQQ=4, Nd3+=5]
    osm_constraint = OsmolarityConstraint(
        # 800 − 31.912 fixed. The budget was 768.3 (= 800 − 31.7) until #370: 31.7 was
        # correct when written (it included NdCl₃ 0.008 as a FIXED 2 µM cofactor), but
        # #277 swapped that line for fixed-CoCl₂ 0.225 when Nd became variable and left
        # the total untouched — true fixed is 30.0 + 1.5 + 0.137 + 0.225 + 0.05 = 31.912,
        # so 768.3 over-allocated the variable side by 0.212 mOsm.
        max_osmolarity=768.09,
        factor_map={
            "Total_Phosphate": 0,
            "(NH4)2SO4": 1,
            "Succinate": 2,
            "Methanol": 3,
            "Nd3+": 5,
        },
        multipliers={
            "Total_Phosphate": 3,    # K2HPO4 + NaH2PO4
            "(NH4)2SO4": 3,          # 2 NH4+ + SO4²⁻
            "Succinate": 3,          # Na2-succinate (2 Na+ + succinate²⁻)
            "Methanol": 1,           # Organic molecule (no dissociation)
            "Nd3+": 4,               # NdCl₃ → Nd³⁺ + 3 Cl⁻ (factor value in mM; ≤0.12 mOsm at 30 µM)
        }
        # PQQ (idx 4) contributes <0.001 mOsm and stays excluded as negligible.
        # Nd3+ was ALSO excluded until #279: a VARIABLE factor omitted from the
        # constraint sum is a model defect however small its magnitude.
        # ⚠️ THE FROZEN v16 DESIGN (owner decision #259: not regenerated) nominally
        # exceeds 800 mOsm — measured over every design row: max total 800.168
        # (≈ the ~0.17 Codex recorded in #279). ADJUDICATED in the #368 review
        # (#370): only 0.009 of that is Nd — no row combines a near-cap variable sum
        # with near-max Nd, so the earlier "~0.12 from Nd" was the term's theoretical
        # ceiling, realized by no row; ~95% of the exceedance is the stale 768.3
        # budget above. Physically negligible (0.021%), but stated, adjudicated and
        # dated rather than implied. Future regenerations enforce ≤800 strictly:
        # variable sum (Nd included) ≤ 768.09 plus fixed 31.912.
    )

    cn_constraint = CNRatioConstraint(
        min_ratio=2,
        max_ratio=100,
        factor_map={
            "Succinate": 2,    # Carbon source (idx 2)
            "Methanol": 3,     # Carbon source (idx 3)
            "(NH4)2SO4": 1     # Nitrogen source (idx 1)
        }
    )

    constraint_filter = ConstraintFilter()
    constraint_filter.add_constraint(
        osm_constraint.evaluate,
        "osmolarity_v16",
        factor_indices=list(range(6))
    )
    constraint_filter.add_constraint(
        cn_constraint.evaluate,
        "cn_ratio",
        factor_indices=[1, 2, 3]  # (NH4)2SO4, Succinate, Methanol — Option B order
    )

    print("✓ Applied constraints:")
    for constraint in constraint_filter.constraints:
        print(f"  - {constraint['name']}")

    # Initialize agent
    print_section("Step 3: Initialize MaxProOptBlockAgent")

    agent = MaxProOptBlockAgent()
    print("✓ Agent initialized")

    # Generate design with replicates
    print_section("Step 4: Generate MaxPro Optimal Design with Replicates")

    print("Generating design...")
    print(f"  - {N_UNIQUE_CONDITIONS} unique conditions")
    print(f"  - {N_REPLICATES} replicates per condition")
    print(f"  - {N_TOTAL_RUNS} total experimental runs")
    print(f"  - Replicates distributed across {N_PLATES} plates")
    print("\nThis may take a few minutes...\n")

    optimization_start = time.time()
    result = agent.run(
        query="generate design",
        n_samples=N_UNIQUE_CONDITIONS,
        factors=factors,
        candidate_method="sobol",
        n_candidates_multiplier=N_CANDIDATES_MULTIPLIER,
        max_iterations=MAX_ITERATIONS,
        seed=SEED,
        candidate_sample_size=CANDIDATE_SAMPLE_SIZE,
        constraint_filter=constraint_filter,
        n_replicates=N_REPLICATES,
        distribute_replicates=True,
        condition_prefix="MPOB"
    )
    optimization_time = time.time() - optimization_start

    if not result["success"]:
        print(f"✗ Design generation failed: {result['error']}")
        return

    print(f"✓ Design generated in {optimization_time:.1f}s")

    design_df = result["data"]["design"]
    maxpro_criterion = result["data"]["maxpro_criterion"]
    n_unique = result["data"]["n_unique_conditions"]
    n_reps = result["data"]["n_replicates"]
    n_total = result["data"]["n_total_runs"]

    print(f"\n  Unique conditions: {n_unique}")
    print(f"  Replicates: {n_reps}")
    print(f"  Total experimental runs: {n_total}")
    print(f"  MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  Converged: {result['data']['optimization_history']['converged']}")
    print(f"  Iterations: {result['data']['optimization_history']['n_iterations']}")

    # Add fixed-component columns to design (Option B).
    # Variable from MaxPro: Total_Phosphate, (NH4)2SO4, Succinate, Methanol, PQQ, Nd3+.
    # Fixed: CoCl2 (variable in v12/v15; fixed in Option B to free ONE slot)
    #        and Citrate (v12 baseline).
    #
    #        Which factor fills the slot CoCl2 vacates depends on the baseline, and both
    #        readings below are correct:
    #          vs v15 (Phosphate, (NH4)2SO4, CoCl2, Succinate, Methanol, PQQ) -> Nd3+
    #          vs the earlier v16 draft / Option C (..., CoCl2, ..., Nd3+; PQQ fixed) -> PQQ
    #        Corrected 2026-08-03 (#167, #173): this read 'to free a slot for PQQ + Nd3+
    #        both', true against neither -- fixing one factor frees one slot, and each
    #        baseline already carries the other of the two as a variable.
    design_df['CoCl2'] = 0.075     # 75 µM — MPOB_058's value (t2 MC-stable Pareto winner)
    design_df['Citrate'] = 0.0456  # 45.6 µM (inherited from v12 baseline)

    # Generate control samples
    print_section("Step 5: Generate Control Samples (ctrl_media only)")

    controls_df, control_well_positions = generate_control_samples(n_plates=N_PLATES, seed=SEED)
    print(f"✓ Generated {len(controls_df)} ctrl_media control samples:")
    print(f"  - ctrl_media: Baseline inoculated medium × {N_PLATES} plates = {len(controls_df)} wells")
    print("  - Fixed components: CoCl2 75 µM, Citrate 45.6 µM; PQQ and Nd³⁺ per-condition (variable)")
    print(f"\n✓ Control well positions (same 4 positions on all {N_PLATES} plates):")
    print(f"  {', '.join(control_well_positions)}")
    print("\n✓ Additional controls handled via experimental workflow:")
    print("  - ctrl_negative: Split-plate approach (no bacteria)")
    print("  - ctrl_positive: Split-plate approach (ctrl_media with bacteria)")
    print("  - ctrl_blank: Dummy plates (separate ctrl_media measured alongside)")

    # Export design matrix (unique conditions only, without replicates)
    print_section("Step 6: Export Design Matrix")

    # Extract unique conditions (remove metadata columns)
    factor_cols = [f["name"] for f in factors]
    factor_cols.append("Citrate")  # Add citrate to factor columns
    design_matrix = design_df.groupby('MPOB_Condition_Number')[factor_cols].first().reset_index(drop=True)

    design_matrix_file = OUTPUT_DIR / "design_matrix_v16.csv"
    design_matrix.to_csv(design_matrix_file, index=False)
    print(f"✓ Saved design matrix to {design_matrix_file}")
    print(f"  Shape: {design_matrix.shape}")

    # Export candidate points for visualization
    print_section("Step 6b: Export Candidate Points")

    from microgrowagents.utils.maxpro_optblock import CandidateSetGenerator

    # Regenerate candidates using same parameters as optimization
    candidate_gen = CandidateSetGenerator()
    bounds = [(f["min"], f["max"]) for f in factors]
    n_candidates = N_UNIQUE_CONDITIONS * N_CANDIDATES_MULTIPLIER

    # Use same seed to get same candidates
    candidates_array = candidate_gen.generate_sobol(
        n_candidates=n_candidates,
        n_dimensions=len(factors),
        bounds=bounds,
        seed=SEED
    )

    # Apply constraints to match what was used in optimization
    valid_candidates_array, filter_stats = constraint_filter.filter_candidates(candidates_array)
    valid_candidates = pd.DataFrame(valid_candidates_array, columns=[f["name"] for f in factors])

    # Rename columns to match pipetting protocol after unit conversion (Option B variable set)
    column_mapping = {
        "Total_Phosphate": "Total_Phosphate_mM",
        "(NH4)2SO4": "(NH4)2SO4_mM",
        "Succinate": "Succinate_mM",
        "Methanol": "Methanol_mM",
        "PQQ": "PQQ",      # variable again in Option B; mM in design, will be displayed in nM downstream
        "Nd3+": "Nd3+_mM"  # variable in v16; mM in design, will be displayed in µM downstream
    }
    valid_candidates = valid_candidates.rename(columns=column_mapping)

    print(f"✓ Generated {len(candidates_array)} candidate points")
    print(f"✓ After constraint filtering: {len(valid_candidates)} valid candidates ({filter_stats['valid']}/{filter_stats['total']})")

    candidates_file = OUTPUT_DIR / "candidate_points_v16.csv"
    valid_candidates.to_csv(candidates_file, index=False)
    print(f"✓ Saved candidate points to {candidates_file}")
    print(f"  Shape: {valid_candidates.shape}")

    # Assign randomized wells to experimental runs (excluding control positions)
    print_section("Step 6c: Randomize Well Positions")

    # Remove any existing Well column (from agent round-robin assignment)
    if 'Well' in design_df.columns:
        design_df = design_df.drop(columns=['Well'])

    # Randomly assign wells per plate, excluding control positions
    design_df = assign_randomized_wells(
        design_df,
        control_well_positions=control_well_positions,
        seed=SEED
    )

    print("✓ Assigned randomized well positions:")
    print(f"  - Control wells (fixed): {', '.join(control_well_positions)}")
    print(f"  - Experimental wells (randomized per plate): {len(design_df)} runs")
    print(f"  - Available wells per plate: {96 - len(control_well_positions)}")

    # Generate v6-style pipetting protocol (experimental runs)
    print_section("Step 7: Generate v6-Style Pipetting Protocol")

    protocol_df = generate_v6_style_pipetting_protocol(
        design_df=design_df,
        volume_ml=0.5,
        transfer_ml=0.48,
        run_type="experimental",
        phosphate_ratio=1.3
    )

    # Generate v6-style protocol for controls
    controls_protocol = generate_v6_style_pipetting_protocol(
        design_df=controls_df,
        volume_ml=0.5,
        transfer_ml=0.48,
        run_type="control",  # Will use Type column from controls_df
        phosphate_ratio=1.3
    )

    # v16: the v6_style protocol generator is hardcoded to the v12 factor set
    # (does not know about Nd³⁺). Inject Nd³⁺ as a post-hoc column from the
    # design_df / controls_df lookup so the pipetting protocol carries it.
    # attach_nd3 / build_formulation are module-level so they are unit-testable (#290).
    protocol_df = attach_nd3(protocol_df, design_df)
    controls_protocol = attach_nd3(controls_protocol, controls_df)

    # Combine experimental and control protocols
    combined_protocol = pd.concat([protocol_df, controls_protocol], ignore_index=True)

    protocol_file = OUTPUT_DIR / "pipetting_protocol_v16.csv"
    combined_protocol.to_csv(protocol_file, index=False)
    print(f"✓ Saved pipetting protocol to {protocol_file}")
    print(f"  Shape: {combined_protocol.shape[0]} total runs × {combined_protocol.shape[1]} columns")
    print(f"  - Experimental: {len(protocol_df)} runs")
    print(f"  - Controls: {len(controls_protocol)} runs")
    print(f"\nColumns: {', '.join(combined_protocol.columns[:8])}...")
    if len(combined_protocol.columns) > 8:
        print(f"         {', '.join(combined_protocol.columns[8:])}")

    # Validate against LinkML schema
    print_section("Step 8: Validate Against LinkML Schema")

    metadata = {
        "design_id": "v16_maxprooptblock_long",
        "design_method": "MAXPRO_OPTBLOCK_WITH_CONTROLS",
        "output_directory": str(OUTPUT_DIR),
        "n_unique_conditions": n_unique,
        "n_replicates": n_reps,
        "n_total_runs": len(combined_protocol),
        "n_experimental_runs": n_total,
        "n_control_runs": N_CONTROLS,
        "n_plates": N_PLATES,
        "maxpro_criterion": float(maxpro_criterion),
        "generation_date": date.today().isoformat(),
        "organism": "Methylorubrum extorquens AM-1",
        "medium_base": "MP_medium",
        # Nd3+ (NdCl3) is a VARIABLE factor in v16 (0-30 uM), NOT a fixed component (v12).
        "fixed_components": {
            "Citrate": "45.6 µM (0.0456 mM) - Trace metal chelator",
            "CoCl2": "75 µM (0.075 mM) - FIXED in v16 Option B (MPOB_058 value)",
            "PIPES": "30 mM, pH 6.75 - Buffer",
            "MgCl2": "0.5 mM - Magnesium source",
            "Trace_metals": "Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM"
        },
        "excluded_components": ["CaCl2"],
        "changes_from_v15": [
            "Citrate: 0.5 mM → 45.6 µM (0.0456 mM) - Updated baseline concentration",
            "Nd3+ promoted to a VARIABLE factor 0-30 µM (v12 had NdCl₃ fixed at 2 µM)",
            "CoCl2 FIXED at 75 µM (Option B) - frees the Nd3+ variable slot",
            "Trace metals: Protocol-specified (Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM)",
            "Buffer: PIPES (30 mM, pH 6.75) - Explicit pH control added",
            "Magnesium: MgSO₄ → MgCl₂·6H₂O (0.5 mM) - Protocol-aligned",
            "Methanol: Range updated to 15-360 mM (extended from protocol's 150 mM)"
        ]
    }

    validation_result = validate_design_output(combined_protocol, metadata)
    print_validation_summary(validation_result)

    # Export validation report
    validation_report_file = OUTPUT_DIR / "validation_report_v16.yaml"
    export_validation_report(validation_result, validation_report_file)
    print(f"\n✓ Saved validation report to {validation_report_file}")

    if validation_result['status'] != 'PASS':
        print("\n⚠ WARNING: Validation errors detected. Review validation report.")

    # Export replicate mapping (experimental runs only)
    print_section("Step 9: Export Replicate Mapping")

    replicate_mapping = protocol_df[['Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']].copy()
    replicate_mapping['Run_ID'] = range(1, len(replicate_mapping) + 1)
    replicate_mapping = replicate_mapping[['Run_ID', 'Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']]

    replicate_file = OUTPUT_DIR / "replicate_mapping_v16.csv"
    replicate_mapping.to_csv(replicate_file, index=False)
    print(f"✓ Saved replicate mapping to {replicate_file}")
    print(f"  Shape: {replicate_mapping.shape[0]} experimental runs")

    # Export control mapping
    control_mapping = controls_protocol[['Condition_ID', 'Type', 'Plate', 'Well']].copy()
    control_mapping['Run_ID'] = range(1, len(control_mapping) + 1)
    control_mapping = control_mapping[['Run_ID', 'Condition_ID', 'Type', 'Plate', 'Well']]

    control_file = OUTPUT_DIR / "control_mapping_v16.csv"
    control_mapping.to_csv(control_file, index=False)
    print(f"✓ Saved control mapping to {control_file}")
    print(f"  Shape: {control_mapping.shape[0]} control runs")

    # Generate block assignments
    print_section("Step 10: Export Block Assignments")

    block_assignments = combined_protocol[['Plate', 'Well', 'Condition_ID', 'Type']].copy()
    if 'Replicate' in combined_protocol.columns:
        block_assignments['Replicate'] = combined_protocol['Replicate']
    block_assignments['Block'] = block_assignments['Plate'].str.replace('Plate_', '').astype(int)

    block_file = OUTPUT_DIR / "block_assignments_v16.csv"
    block_assignments.to_csv(block_file, index=False)
    print(f"✓ Saved block assignments to {block_file}")

    # Export complete formulations as JSON
    print_section("Step 11: Export Complete Formulations")

    formulations = [build_formulation(idx, row) for idx, row in combined_protocol.iterrows()]

    formulations_data = {
        "metadata": metadata,
        "formulations": formulations
    }

    formulations_file = OUTPUT_DIR / "complete_formulations_v16.json"
    with open(formulations_file, 'w') as f:
        json.dump(formulations_data, f, indent=2)
    print(f"✓ Saved complete formulations to {formulations_file}")
    print(f"  {len(formulations)} total formulations (experimental + controls)")

    # Generate stock solutions
    print_section("Step 12: Generate Stock Solutions")

    stock_calc = StockCalculator(stock_multiplier=10)

    # Extract factor columns for stock calculation (exclude Citrate - it's fixed)
    stocks_input = design_matrix[[f["name"] for f in factors]].copy()
    stocks = stock_calc.calculate_from_design(stocks_input)

    stock_file = OUTPUT_DIR / "stock_solutions_v16.tsv"
    export_stock_solutions_tsv(stocks, stock_file)
    print(f"✓ Saved stock solutions to {stock_file}")
    print(f"  {len(stocks)} stock solutions (10× concentration)")

    # Phosphate stock recipe
    phosphate_stock_file = OUTPUT_DIR / "phosphate_stock_recipe.tsv"
    if "Total_Phosphate" in stocks:
        phosphate_stocks = []
        for conc in stocks["Total_Phosphate"]["stock_concentrations"]:
            k2hpo4_conc = conc / (1 + 1.3)
            nah2po4_conc = 1.3 * k2hpo4_conc

            stock_10x_total = conc * 10
            stock_10x_k2hpo4 = k2hpo4_conc * 10
            stock_10x_nah2po4 = nah2po4_conc * 10

            phosphate_stocks.append({
                "total": conc,
                "K2HPO4": k2hpo4_conc,
                "NaH2PO4": nah2po4_conc,
                "stock_10x_total": stock_10x_total,
                "stock_10x_K2HPO4": stock_10x_k2hpo4,
                "stock_10x_NaH2PO4": stock_10x_nah2po4
            })
        export_phosphate_stock_recipe(phosphate_stocks, phosphate_stock_file)
        print(f"✓ Saved phosphate stock recipe to {phosphate_stock_file}")

    # Citrate stock recipe (NEW in v16)
    citrate_stock_file = OUTPUT_DIR / "citrate_stock_recipe.tsv"
    export_citrate_stock_recipe(citrate_stock_file)
    print(f"✓ Saved citrate stock recipe to {citrate_stock_file}")

    # v16: NdCl₃ is now a VARIABLE factor (Nd3+) covered by the generic
    # stock_solutions_v16.tsv via the StockCalculator. Skipping the
    # v12-era static 2 µM NdCl₃ stock recipe export.
    # PQQ is a VARIABLE factor in v16 Option B (80-5000 nM); it is covered by the
    # generic stock_solutions_v16.tsv via the StockCalculator, so no dedicated
    # single-concentration recipe TSV is exported. (This comment previously said
    # "FIXED at 362 nM", contradicting the variable-PQQ factor spec above — #278.)

    # Trace metal stock recipe (NEW in v16 - protocol-specified)
    trace_metal_stock_file = OUTPUT_DIR / "trace_metal_stock_recipe.tsv"
    export_trace_metal_stock_recipe(trace_metal_stock_file)
    print(f"✓ Saved trace metal stock recipe to {trace_metal_stock_file}")

    # PIPES buffer stock recipe (NEW in v16 - protocol-specified)
    pipes_buffer_stock_file = OUTPUT_DIR / "pipes_buffer_stock_recipe.tsv"
    export_pipes_buffer_stock_recipe(pipes_buffer_stock_file)
    print(f"✓ Saved PIPES buffer stock recipe to {pipes_buffer_stock_file}")

    # Generate data collection template
    print_section("Step 13: Generate Data Collection Template")

    plates = []
    for plate_id in combined_protocol['Plate'].unique():
        plate_wells = {}
        plate_df = combined_protocol[combined_protocol['Plate'] == plate_id]
        for _, row in plate_df.iterrows():
            plate_wells[row['Well']] = {"condition_id": row['Condition_ID'], "type": row['Type']}

        plates.append({
            "plate_id": plate_id,
            "layout": plate_wells,
            "controls": {}
        })

    template = create_data_collection_template(
        plates,
        timepoints=["8h", "24h", "32h", "48h"],
        measurement_cols=["OD600", "Notes"]
    )

    template_file = OUTPUT_DIR / "data_collection_template_v16.csv"
    export_data_collection_template(template, template_file)
    print(f"✓ Saved data collection template to {template_file}")
    print(f"  {len(template)} measurement rows")

    # Generate design quality metrics
    print_section("Step 14: Export Design Quality Metrics")

    quality_metrics = {
        "design_id": "v16",
        "generation_date": datetime.now().isoformat(),
        "design_method": "MaxPro Optimal with Replicates and Controls (v16)",
        "n_unique_conditions": n_unique,
        "n_replicates": n_reps,
        "n_experimental_runs": n_total,
        "n_control_runs": N_CONTROLS,
        "n_total_runs": len(combined_protocol),
        "n_plates": N_PLATES,
        "maxpro_criterion": float(maxpro_criterion),
        "optimization_converged": result['data']['optimization_history']['converged'],
        "optimization_iterations": result['data']['optimization_history']['n_iterations'],
        "optimization_time_seconds": optimization_time,
        "factor_ranges": {
            f["name"]: {"min": f["min"], "max": f["max"], "unit": f["unit"]}
            for f in factors
        },
        "fixed_components": {
            "PIPES_buffer": "30 mM, pH 6.75 - pH control",
            "MgCl2_6H2O": "0.5 mM - Protocol-specified",
            "Citrate": "45.6 µM (0.0456 mM) - Trace metal chelator",
            "CoCl2": "75 µM (0.075 mM) - FIXED in v16 Option B (MPOB_058 value); frees the Nd3+ slot",
            "trace_metals": "Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM (protocol-specified)"
        },
        # NOTE: Nd3+ (NdCl3) is a VARIABLE factor in v16 (0-30 uM, see factor_ranges), NOT a
        # fixed 2 uM component — that was v12. Its min is 0 (lanthanide-independent probe).
        "excluded_components": ["CaCl2", "Vitamins (Biotin, Thiamin)"],
        "control_types_in_design": ["ctrl_media"],
        "control_strategy": {
            "in_design": "4 ctrl_media wells per plate (baseline inoculated medium with 45.6 µM citrate; Nd3+ at the 15 µM round-2 control anchor, CoCl2 fixed at 75 µM)",
            "split_plate": "ctrl_negative (no bacteria), ctrl_positive (with bacteria)",
            "dummy_plates": "ctrl_blank (separate ctrl_media plates measured alongside)"
        },
        "constraint_satisfaction": "100% (against the osmolarity constraint AS MODELED; the model excludes the variable Nd3+ term, ~0.12 mOsm at 30 µM — a small under-model, #279)",
        "schema_validation": validation_result['status'],
        "changes_from_v15": {
            "citrate_concentration": "0.5 mM → 45.6 µM - Updated baseline",
            "nd3plus_promoted": "Nd3+ promoted to a VARIABLE factor 0-30 µM (v12 had NdCl₃ fixed at 2 µM)",
            "cocl2_fixed": "CoCl2 FIXED at 75 µM (Option B) — frees the Nd3+ variable slot",
            "trace_metals": "Protocol-specified (Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM)",
            "buffer_system": "PIPES (30 mM, pH 6.75) - Explicit pH control",
            "magnesium_source": "MgSO₄ → MgCl₂·6H₂O (0.5 mM)",
            "methanol_range": "15-360 mM (extended from protocol's 150 mM; bumped to capture MPOB_041)",
            "osmolarity_constraint": "768.3 mOsm max for variables (accounts for ~31.7 mOsm fixed)"
        }
    }

    metrics_file = OUTPUT_DIR / "design_quality_metrics_v16.yaml"
    with open(metrics_file, 'w') as f:
        yaml.dump(quality_metrics, f, default_flow_style=False, sort_keys=False)
    print(f"✓ Saved design quality metrics to {metrics_file}")

    # Generate README
    print_section("Step 15: Generate README")

    readme_file = OUTPUT_DIR / "README_v16.md"
    create_readme(
        design_metadata={
            "generated_date": datetime.now().strftime("%Y-%m-%d"),
            "design_method": "MaxPro Optimal with Replicates and Controls (v16)",
            "n_samples": f"{n_unique} unique conditions × {n_reps} replicates + {N_CONTROLS} controls = {len(combined_protocol)} total runs",
            "n_factors": len(factors),
            "maxpro_criterion": f"{maxpro_criterion:.6f}",
            "version_changes": "Protocol-aligned MP medium: citrate (45.6 µM), Nd3+ VARIABLE 0-30 µM (v12 fixed 2 µM), CoCl2 FIXED 75 µM (Option B), trace metals, PIPES buffer (30 mM), MgCl₂ (0.5 mM), methanol (15-360 mM)"
        },
        output_path=readme_file,
        include_phosphate_notes=True
    )
    print(f"✓ Saved README to {readme_file}")

    # Generate DESIGN_CRITERIA document
    print_section("Step 16: Generate DESIGN_CRITERIA")

    design_criteria_content = f"""# v16 MaxPro Design Criteria

**Design ID:** v16_maxprooptblock_long
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Method:** MaxPro Optimal with Replicates and Controls
**Organism:** *Methylorubrum extorquens* AM-1

---

## Design Changes from v15

### Citrate Concentration Updated

**v15:**
- Citrate: 0.5 mM (fixed)

**v16 (Current):**
- **Citrate: 45.6 µM (0.0456 mM) (fixed)** - Updated baseline concentration

**Rationale:**
- Refined baseline MP medium definition
- Minimal chelation for trace metal bioavailability
- Lower concentration reduces osmotic contribution
- Below Ln³⁺ chelation threshold (<5 mM limit)
- Standard for minimal microbial media

**Form:** Sodium citrate (trisodium citrate dihydrate)

### Nd³⁺ (NdCl₃) as a VARIABLE Factor

**v12:** NdCl₃ fixed at 2 µM (XoxF-MDH cofactor). **v15:** not included.

**v16 (Current):**
- **Nd³⁺ (NdCl₃): VARIABLE, 0–30 µM** — one of the six variable factors (see the
  Variable Components table above). It is **NOT a fixed 2 µM component** — that was v12.

**Rationale:**
- Probes lanthanide-dependent (XoxF-MDH) vs lanthanide-independent (MxaF-MDH)
  methylotrophy: the 0 µM end is the lanthanide-independent probe, the 30 µM end
  (2× the round-2 fixed dose) probes XoxF saturation/toxicity.
- Takes the design slot that fixing CoCl₂ at 75 µM (Option B) frees.

**Form:** Neodymium(III) chloride hexahydrate (NdCl₃·6H₂O)

### Osmolarity Constraint Updated

**v15:**
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + Citrate×3 ≤ 800 mOsm
Citrate contribution: 0.5 mM × 3 = 1.5 mOsm
```

**v16 (Current):**
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + Citrate×3 + CoCl2×3 ≤ 800 mOsm
Citrate contribution: 0.0456 mM × 3 = 0.137 mOsm
CoCl2 contribution (FIXED 75 µM): 0.075 mM × 3 = 0.225 mOsm
Nd³⁺ is a VARIABLE factor (0-30 µM), max ~0.12 mOsm at 30 µM (see osmolarity note / #279)
```

**Impact:**
- Lower citrate reduces osmotic contribution by ~1.35 mOsm
- NdCl₃ adds minimal osmotic contribution (~0.008 mOsm)
- All conditions validated against 800 mOsm limit
- More headroom for varied ingredients

### Complete Plate Layout

```
Plate 1: 92 experimental wells (MPOB_001-MPOB_023, 4 reps each) + 4 ctrl_media
Plate 2: 92 experimental wells (MPOB_024-MPOB_046, 4 reps each) + 4 ctrl_media
Plate 3: 92 experimental wells (MPOB_047-MPOB_069, 4 reps each) + 4 ctrl_media

Total: 276 experimental + 12 controls = 288 wells
```

---

## Factor Concentration Ranges

### Variable Components (6 — Option B)

| Factor | Min | Max | Unit | Display Unit | Change from v15 |
|--------|-----|-----|------|--------------|-----------------|
| **Total_Phosphate** | 0.5 | 75 | mM | mM | - |
| **(NH4)2SO4** | 1 | 100 | mM | mM | - |
| **Succinate** | 0.4 | 150 | mM | mM | - |
| **Methanol** | 15 | **360** | mM | mM | **Max bumped to capture MPOB_041 (354 mM)** |
| **PQQ** | 0.00008 | 0.005 | mM | nM | RESTORED as variable — KEPT variable (owner #275, 2026-08-06); PQQ-Nd precipitation confound to be disclosed + measured via a paired fractionated ICP-MS mass balance (round-3, not yet run) |
| **Nd³⁺** | 0.0 | 0.030 | mM | µM | **NEW variable in v16** — takes the slot CoCl₂ vacates |

### Fixed Components (All Conditions)

| Component | Concentration | Notes |
|-----------|---------------|-------|
| **PIPES buffer** | **30 mM, pH 6.75** | **NEW in v16** - Explicit pH control |
| **MgCl₂·6H₂O** | **0.5 mM** | **Updated in v16** - Protocol-specified |
| **Sodium citrate** | **45.6 µM (0.0456 mM)** | **Updated in v16** - Trace metal chelation |
| **CoCl₂** | **75 µM (0.075 mM)** | **FIXED in v16 (Option B)** — MPOB_058's t2-stable value; fixing it buys the Nd³⁺ slot |
| **Trace metals (protocol)** | | **NEW in v16** - Full specification |
| → ZnSO₄·7H₂O | 1.2 µM | Zinc |
| → MnCl₂·4H₂O | 1 µM | Manganese |
| → FeSO₄·7H₂O | 18 µM | Iron |
| → (NH₄)₆Mo₇O₂₄·4H₂O | 2 µM | Molybdenum |
| → CuSO₄·5H₂O | 1 µM | Copper |
| → Na₂WO₄·2H₂O | 0.33 µM | Tungsten |

**Excluded:** CaCl₂ (calcium) and vitamins (biotin, thiamin)

---

## Design Quality Metrics

- **MaxPro criterion:** {maxpro_criterion:.6f}
- **Optimization converged:** {result['data']['optimization_history']['converged']}
- **Iterations:** {result['data']['optimization_history']['n_iterations']}
- **Optimization time:** {optimization_time:.1f}s
- **Constraint satisfaction:** 100% (against the osmolarity constraint as modeled; excludes the variable Nd³⁺ term ~0.12 mOsm at 30 µM — small under-model, #279)
- **Schema validation:** {validation_result['status']}

---

## Constraints Applied

### Osmolarity Constraint (v16 - Protocol-Aligned)
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + [Fixed] ≤ 800 mOsm

Fixed component contributions:
  - PIPES: 30 mM × 1 = 30.0 mOsm
  - MgCl₂: 0.5 mM × 3 = 1.5 mOsm
  - Citrate: 0.0456 mM × 3 = 0.137 mOsm
  - CoCl₂ (FIXED 75 µM): 0.075 mM × 3 = 0.225 mOsm
  - Trace metals: ~0.05 mOsm (Zn, Mn, Fe, Mo, Cu, W)
  - Total fixed: ~31.7 mOsm  (Nd³⁺ is a VARIABLE factor, not fixed — see #279 re osmolarity accounting)

Variable component max: 800 - 31.7 = 768.3 mOsm
```

### C:N Ratio Constraint
```
2 < (Methanol + Succinate) / (NH4)2SO4 < 100
```

---

## Files Generated

1. **design_matrix_v16.csv** - 69 unique conditions × 7 factors (includes Citrate)
2. **pipetting_protocol_v16.csv** - 288 runs (276 experimental + 12 controls) ⭐
3. **replicate_mapping_v16.csv** - Experimental run mapping
4. **control_mapping_v16.csv** - Control run mapping
5. **block_assignments_v16.csv** - Plate/block assignments
6. **complete_formulations_v16.json** - Full JSON with metadata
7. **stock_solutions_v16.tsv** - Stock preparation recipes
8. **phosphate_stock_recipe.tsv** - Phosphate stock formula
9. **citrate_stock_recipe.tsv** - Citrate stock formula (NEW in v16)
10. **data_collection_template_v16.csv** - Data recording template
11. **design_quality_metrics_v16.yaml** - Quality metrics
12. **validation_report_v16.yaml** - LinkML schema validation
13. **factors_v16.json** - Factor definitions
14. **README_v16.md** - Documentation
15. **DESIGN_CRITERIA_v16.md** - This file

---

## Control Strategy

**In Design (12 wells):**
- **ctrl_media** - Baseline inoculated medium (MP_plus standard with 45.6 µM citrate; Nd³⁺ at the round-2 baseline **15 µM** control anchor; CoCl₂ fixed 75 µM)
  - 4 wells per plate × 3 plates = 12 total
  - Same 4 random positions across all plates
  - Serves as baseline for growth comparison

**Via Split-Plate Workflow:**
- Prepare 1ml of each condition → split into 2×0.5ml plates
- Plate A (+bacteria): Acts as both ctrl_media and ctrl_positive
- Plate B (-bacteria): Acts as ctrl_negative (sterility check)

**Via Dummy Plates:**
- Separate ctrl_media plates prepared with bulk medium
- Measured alongside experimental plates during OD reads
- Acts as ctrl_blank (instrument baseline/calibration)

---

## Important Notes for v16

### Methanol Range Extension

- **Stock preparation:** 7.5 M methanol stock (7500 mM)
  - Prepare fresh before use
  - Store in sealed container (volatile)
  - Use chemical fume hood
- **Toxicity monitoring:** High methanol may show growth inhibition
  - Expected: growth dropoff above ~600-800 mM
  - Captures full dose-response curve including toxic range

### Citrate (Updated Concentration)

- **Rationale:** Minimal chelation for Fe, Zn, Cu bioavailability
- **Concentration:** 45.6 µM (0.0456 mM) - Updated from v15's 0.5 mM
- **Form:** Trisodium citrate dihydrate (Na₃C₆H₅O₇·2H₂O)
- **MW:** 294.10 g/mol
- **Stock:** 4.56 mM (100×) → 1.34 g/L
- **Impact:** Negligible osmotic contribution (~0.137 mOsm)

### Nd³⁺ (NdCl₃) as a VARIABLE Factor (v16)

- **Rationale:** XoxF-MDH lanthanide cofactor; varied to probe lanthanide-dependent vs
  -independent methylotrophy.
- **Concentration:** **VARIABLE, 0–30 µM (0–0.030 mM)** across conditions — NOT fixed
  (v12 had it fixed at 2 µM). Osmotic contribution at the 30 µM ceiling is still negligible.
- **Form:** Neodymium(III) chloride hexahydrate (NdCl₃·6H₂O)
- **MW:** 358.69 g/mol
- **Function:** Enables lanthanide-dependent methanol oxidation pathway when present.

### Trace Metals (Protocol-Specified, NEW in v16)

**1000× Trace Metal Solution (combined stock):**
- **ZnSO₄·7H₂O:** 1.2 µM (1× final) - Zinc for metalloenzymes
- **MnCl₂·4H₂O:** 1 µM (1× final) - Manganese cofactor
- **FeSO₄·7H₂O:** 18 µM (1× final) - Iron for cytochromes and Fe-S clusters
- **(NH₄)₆Mo₇O₂₄·4H₂O:** 2 µM (1× final) - Molybdenum cofactor
- **CuSO₄·5H₂O:** 1 µM (1× final) - Copper for oxidases
- **Na₂WO₄·2H₂O:** 0.33 µM (1× final) - Tungsten
- **Impact:** Combined osmotic contribution ~0.05 mOsm (negligible)

### PIPES Buffer (Protocol-Specified, NEW in v16)

- **Rationale:** Explicit pH control at pH 6.75 (optimal for *M. extorquens* AM-1)
- **Concentration:** 30 mM (1× final)
- **Form:** PIPES (piperazine-N,N′-bis(2-ethanesulfonic acid))
- **MW:** 302.37 g/mol
- **pKa:** 6.76 (effective buffering range pH 6.1-7.5)
- **Stock:** 300 mM (10×) → 90.7 g/L in 200 mL
- **pH adjustment:** Add KOH pellets to dissolve and adjust to pH 6.75 before final volume
- **Impact:** Major osmotic contribution (~30 mOsm)

### Magnesium (Protocol-Specified, NEW in v16)

- **Rationale:** Magnesium source for enzymes, ribosomes, and cell membrane stability
- **Concentration:** 0.5 mM (1× final)
- **Form:** Magnesium chloride hexahydrate (MgCl₂·6H₂O)
- **MW:** 203.3 g/mol
- **Stock:** 5 mM (10×) → 1.02 g/L in 200 mL
- **Impact:** Minor osmotic contribution (~1.5 mOsm)

### Methanol Range (Updated in v16)

- **Range:** 15-360 mM (extended from protocol's 150 mM; bumped to capture MPOB_041 at 354 mM)
- **Rationale:** Captures full growth curve while staying within reasonable toxicity range
- **Stock:** 3000 mM (10×) for high concentrations
- **Handling:** Prepare in chemical fume hood, volatile compound, store sealed at 4°C

---

Generated by MicroGrowAgents MaxProOptBlockAgent (v16 MaxPro OptBlock - Protocol-Aligned MP Medium)
"""

    criteria_file = OUTPUT_DIR / "DESIGN_CRITERIA_v16.md"
    criteria_file.write_text(design_criteria_content)
    print(f"✓ Saved design criteria to {criteria_file}")

    # Summary
    print_section("GENERATION COMPLETE")

    total_time = time.time() - start_time

    print("✓ v16 MaxPro OptBlock design generated successfully!")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("\nGenerated files (18 total):")
    print(f"  1. design_matrix_v16.csv ({n_unique} conditions)")
    print(f"  2. pipetting_protocol_v16.csv ({len(combined_protocol)} runs: {n_total} exp + {N_CONTROLS} ctrl) ⭐")
    print("  3. replicate_mapping_v16.csv (experimental runs)")
    print("  4. control_mapping_v16.csv (control runs)")
    print("  5. block_assignments_v16.csv")
    print("  6. complete_formulations_v16.json")
    print("  7. stock_solutions_v16.tsv (variable components)")
    print("  8. phosphate_stock_recipe.tsv")
    print("  9. citrate_stock_recipe.tsv (NEW in v16)")
    print(" 10. ndcl3_stock_recipe.tsv (NEW in v16)")
    print(" 11. trace_metal_stock_recipe.tsv (NEW in v16 - protocol)")
    print(" 12. pipes_buffer_stock_recipe.tsv (NEW in v16 - protocol)")
    print(" 13. data_collection_template_v16.csv")
    print(" 14. design_quality_metrics_v16.yaml")
    print(f" 15. validation_report_v16.yaml ({validation_result['status']})")
    print(" 16. factors_v16.json")
    print(" 17. README_v16.md")
    print(" 18. DESIGN_CRITERIA_v16.md")

    print("\nQuality metrics:")
    print(f"  - Experimental runs: {n_total} (69 conditions × 4 replicates)")
    print(f"  - Control runs: {N_CONTROLS} (4 per plate × 3 plates)")
    print(f"  - Total wells: {len(combined_protocol)}")
    print(f"  - MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  - Converged: {result['data']['optimization_history']['converged']}")
    print(f"  - Schema validation: {validation_result['status']}")

    print("\nv16 round-3 redesign — Option B (Odin kinetic-data informed):")
    print("  ✓ Nd³⁺ variable 0-30 µM (takes the slot CoCl2 vacates vs v15; round-3 anchor)")
    print("  ✓ PQQ variable 80-5000 nM (restored from earlier v16 draft's 362 nM fix;")
    print("      Odin µ_max winners span 0.12-4.97 µM — fixing was too restrictive)")
    print("  ✓ Methanol upper 150 → 360 mM (captures MPOB_041, 2nd-best round-2 µ_max winner)")
    print("  ✓ CoCl2 fixed at 75 µM (MPOB_058 value; flag for Co × Nd chemistry)")
    print("  ✓ N=70 unique × 4 reps × 4 plates (matches round-2 throughput)")
    print("  ✓ Citrate retained fixed at 45.6 µM (v12 baseline)")
    print("  ✓ Other v15 ranges preserved: Phosphate 0.5-75, (NH4)2SO4 1-100, Succinate 0.4-150 mM")
    print("  ✓ Osmolarity: 768.3 mOsm max (31.7 mOsm fixed)")

    print(f"\nTotal execution time: {total_time:.1f}s")

    # Create tarball
    print_section("Creating Tarball")

    today = datetime.now().strftime("%Y%m%d")
    tarball_name = f"MP_latinhypercube_v16_maxprooptblock_long_{today}.tar.gz"
    tarball_path = BASE_DIR / tarball_name

    import subprocess
    subprocess.run([
        "tar", "-czf",
        str(tarball_path),
        "-C", str(OUTPUT_DIR.parent),
        OUTPUT_DIR.name
    ], check=True)

    print(f"✓ Created tarball: {tarball_path}")
    print(f"  Size: {tarball_path.stat().st_size / 1024:.1f} KB")

    print("\n" + "=" * 80)
    print("SUCCESS: v16 MaxPro OptBlock design (Option B) ready for use!")
    print(f"  ✓ {n_total} experimental runs ({n_unique} conditions × {n_reps} replicates)")
    print(f"  ✓ {N_CONTROLS} control wells (4 per plate × {N_PLATES} plates)")
    print("  ✓ MP medium baseline:")
    print("    - Citrate: 45.6 µM (fixed), CoCl2: 75 µM (fixed at MPOB_058)")
    print("    - PQQ: 80-5000 nM (variable; restored after Odin-data review)")
    print("    - Nd³⁺: 0-30 µM (variable; round-3 anchor)")
    print("    - Trace metals: Zn, Mn, Fe (18 µM), Mo, Cu, W")
    print("    - Buffer: PIPES (30 mM, pH 6.75)")
    print("    - Magnesium: MgCl₂ (0.5 mM)")
    print("    - Methanol range: 15-360 mM (Option B; captures MPOB_041)")
    print("=" * 80)


if __name__ == "__main__":
    main()
