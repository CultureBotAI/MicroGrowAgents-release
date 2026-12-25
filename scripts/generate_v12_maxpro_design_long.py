#!/usr/bin/env python3
"""
Generate v12 MaxPro Design for M. extorquens AM-1

This design updates the baseline MP medium definition with lanthanide cofactor:
- 69 unique conditions × 4 replicates = 276 experimental runs
- 4 ctrl_media wells per plate × 3 plates = 12 control wells
- Total: 288 wells across 3 × 96-well plates
- v6-style output columns with standardized metadata
- MPOB_ prefix for condition IDs (MaxPro OptBlock)
- LinkML schema validation
- Excludes calcium and vitamins from fixed components
- **NEW in v12:** Updated baseline MP with citrate (45.6 µM) and NdCl₃ (2 µM)

v12 Changes from v11:
1. Citrate: 0.5 mM → 45.6 µM (0.0456 mM) - Updated baseline concentration
2. Neodymium added: 2 µM (0.002 mM) NdCl₃ (fixed) - XoxF-MDH cofactor for lanthanide-dependent growth
3. Trace metals: Protocol-specified concentrations (Zn: 1.2 µM, Mn: 1 µM, Fe: 18 µM, Mo: 2 µM, Cu: 1 µM, W: 0.33 µM)
4. Buffer: PIPES (30 mM, pH 6.75) - Explicit pH control
5. Magnesium: MgCl₂·6H₂O (0.5 mM) replacing MgSO₄
6. Factor ranges: Data-driven updates based on v10 experimental analysis (see outputs/recommendations_for_v11.yaml):
   - Phosphate: 15-75 mM (shifted higher, peak at boundary in v10)
   - Ammonium sulfate: 30-150 mM (shifted higher, peak at boundary in v10)
   - Succinate: 0.8-150 mM (expanded downward, strong growth at low concentrations in v10)
   - Methanol: 55-225 mM (shifted higher within protocol limits, peak at 140.76 mM in v10)
7. Osmolarity constraint updated to include citrate contribution
8. All outputs include Citrate_mM column

Control Strategy (v12):
- Design includes: 4 ctrl_media wells per plate (baseline inoculated medium)
  • Same 4 random positions across all plates
  • Includes 45.6 µM citrate and 2 µM NdCl₃ (same as experimental wells)
- Additional controls handled via experimental workflow:
  • ctrl_negative: Split-plate approach (prepare without bacteria)
  • ctrl_positive: Split-plate approach (ctrl_media with bacteria serves as positive)
  • ctrl_blank: Dummy plates (separate ctrl_media plates measured alongside)

Complete Plate Layout:
- Plate 1: 92 experimental wells + 4 ctrl_media = 96 wells
- Plate 2: 92 experimental wells + 4 ctrl_media = 96 wells
- Plate 3: 92 experimental wells + 4 ctrl_media = 96 wells

Outputs:
- Design directory: data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/
- Tarball: MP_latinhypercube_v12_maxprooptblock_long_YYYYMMDD.tar.gz (at repository root)
- Validation report: validation_report_v12.yaml

Author: MicroGrowAgents Team
Date: 2026-02-11 (v10-informed factor ranges)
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
    - Includes 45.6 µM citrate and 2 µM NdCl₃ (NEW in v12)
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

    # Define ctrl_media (baseline medium control)
    # Updated for v12: Protocol-aligned MP medium with v10-informed ranges
    ctrl_media = {
        "type": "ctrl_media",
        "description": "Inoculated baseline medium (MP with protocol-specified trace metals, buffer, citrate, and NdCl₃)",
        # Variable components - mid-range values from v10-informed design
        "Total_Phosphate": 45.0,  # mM (mid-range of 15-75 mM, v10-informed)
        "(NH4)2SO4": 90.0,  # mM (mid-range of 30-150 mM, v10-informed)
        "CoCl2": 0.001,  # 1 µM (mid-range of 0.2-100 µM)
        "Succinate": 75.0,  # mM (mid-range of 0.8-150 mM, v10-informed)
        "Methanol": 140.0,  # mM (mid-range of 55-225 mM, v10-informed, near optimal from v10: 140.76)
        "PQQ": 0.001,  # 1 µM (1000 nM, mid-range of 50-5000 nM)
        # Fixed components - NEW in v12
        "Citrate": 0.0456,  # 45.6 µM - trace metal chelator
        "NdCl3": 0.002,  # 2 µM - XoxF-MDH lanthanide cofactor
        # Trace metals (protocol-specified) - NEW in v12
        "ZnSO4": 0.0012,  # 1.2 µM
        "MnCl2": 0.001,  # 1 µM
        "FeSO4": 0.018,  # 18 µM
        "Mo": 0.002,  # 2 µM (ammonium heptamolybdate)
        "CuSO4": 0.001,  # 1 µM
        "Na2WO4": 0.00033,  # 0.33 µM
        # Buffer and magnesium - NEW in v12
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
                "CoCl2": ctrl_media["CoCl2"],
                "Succinate": ctrl_media["Succinate"],
                "Methanol": ctrl_media["Methanol"],
                "PQQ": ctrl_media["PQQ"],
                "Citrate": ctrl_media["Citrate"]  # NEW in v12
            }
            controls.append(control_row)

    controls_df = pd.DataFrame(controls)

    return controls_df, control_well_positions


def export_citrate_stock_recipe(output_path: Path):
    """
    Export citrate stock solution recipe.

    Citrate is fixed at 45.6 µM and NdCl₃ at 2 µM in all conditions (v12).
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

    recipe = f"""# Citrate Stock Solution Recipe (v12)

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
- Updated from v11's 0.5 mM to refined baseline concentration
"""

    with open(output_path, 'w') as f:
        f.write(recipe)


def export_ndcl3_stock_recipe(output_path: Path):
    """
    Export NdCl₃ stock solution recipe.

    NdCl₃ is fixed at 2 µM in all conditions (v12) as lanthanide cofactor for XoxF-MDH.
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

    recipe = f"""# NdCl₃ Stock Solution Recipe (v12)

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
    recipe = """# 1000× Trace Metal Stock Solution Recipe (v12 - Protocol-Specified)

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
    recipe = """# 10× PIPES Buffer Stock Solution Recipe (v12 - Protocol-Specified)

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


def main():
    """Generate v12 MaxPro optimal design with replicates, controls, and v6-style columns."""
    start_time = time.time()

    print_section("v12 MaxPro Design Generation")
    print("Design incorporating experimental feedback for full response curves:")
    print("  - 69 unique conditions × 4 replicates = 276 experimental runs")
    print("  - 4 control samples per plate × 3 plates = 12 control wells")
    print("  - Total: 288 wells across 3 × 96-well plates")
    print("  - 10µL minimum pipetting volume")
    print("  - v6-style output columns")
    print("  - MPOB_ condition prefix")
    print("  - Schema validation with LinkML")
    print("\nNEW in v12 (Protocol-Aligned MP Medium):")
    print("  ✓ Citrate: 0.5 mM → 45.6 µM (from v11) - Trace metal chelator")
    print("  ✓ NdCl₃: 2 µM (fixed) - XoxF-MDH lanthanide cofactor")
    print("  ✓ Trace metals: Protocol-specified (Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM)")
    print("  ✓ Buffer: PIPES (30 mM, pH 6.75) - Explicit pH control")
    print("  ✓ Magnesium: MgCl₂·6H₂O (0.5 mM) - Protocol-aligned")
    print("  ✓ Methanol range: 15-300 mM (extended from protocol's 150 mM)")
    print("  ✓ Osmolarity: Max 768.3 mOsm for variables (accounts for ~31.7 mOsm fixed)")
    print("  ✓ Excludes: CaCl2, vitamins (biotin, thiamin)\n")

    # Setup paths
    BASE_DIR = Path(__file__).parent.parent
    OUTPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long"
    OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

    # Design parameters
    N_UNIQUE_CONDITIONS = 69  # Number of unique conditions
    N_REPLICATES = 4  # Replicates per condition
    N_TOTAL_RUNS = N_UNIQUE_CONDITIONS * N_REPLICATES  # 276 experimental
    N_CONTROLS = 12  # 4 controls × 3 plates
    N_TOTAL_WELLS = N_TOTAL_RUNS + N_CONTROLS  # 288 total
    N_PLATES = 3  # Distribute across 3 plates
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
    print_section("Step 1: Define Factor Ranges (v12 updates)")

    # Factor ranges informed by v10 experimental analysis recommendations
    # See: outputs/recommendations_for_v11.yaml (generated 2026-02-11)
    factors = [
        {
            "name": "Total_Phosphate",
            "min": 15.0,     # UPDATED: 15.44 mM (v10 recommendation: shift higher, peak at 49.27 near boundary)
            "max": 75.0,     # UPDATED: 74.82 mM (explore higher concentrations)
            "unit": "mM",
            "description": "Total phosphate (K₂HPO₄ + NaH₂PO₄) - v10-informed range"
        },
        {
            "name": "(NH4)2SO4",
            "min": 30.0,     # UPDATED: 30.95 mM (v10 recommendation: shift higher, peak at 85.11 near boundary)
            "max": 150.0,    # UPDATED: 149.99 mM (explore higher concentrations)
            "unit": "mM",
            "description": "Ammonium sulfate (nitrogen + sulfur source) - v10-informed range"
        },
        {
            "name": "CoCl2",
            "min": 0.0002,  # 0.2 µM (no v10 data, new factor in v12)
            "max": 0.1,
            "unit": "mM",
            "description": "Cobalt chloride (0.2-100 µM)"
        },
        {
            "name": "Succinate",
            "min": 0.8,      # UPDATED: 0.85 mM (v10 recommendation: expand downward, strong growth at low conc)
            "max": 150.0,    # maintained: 148.96 mM (no boundary effect)
            "unit": "mM",
            "description": "Succinate (carbon source) - v10-informed range"
        },
        {
            "name": "Methanol",
            "min": 55.0,     # UPDATED: 55.87 mM (v10 recommendation: shift higher, peak at 140.76 near boundary)
            "max": 225.0,    # UPDATED: 223.92 mM (explore higher, within protocol-compatible 15-300 mM)
            "unit": "mM",
            "description": "Methanol (primary C1 carbon source) - v10-informed range within protocol limits"
        },
        {
            "name": "PQQ",
            "min": 0.00005,  # 50 nM (no v10 data, new factor in v12)
            "max": 0.005,
            "unit": "mM",
            "description": "Pyrroloquinoline quinone (50-5000 nM)"
        }
    ]

    print(f"✓ Defined {len(factors)} variable factors:")
    v10_informed_factors = {"Total_Phosphate", "(NH4)2SO4", "Succinate", "Methanol"}
    for factor in factors:
        change_note = " (v10-informed)" if factor["name"] in v10_informed_factors else ""
        print(f"  {factor['name']}: {factor['min']}-{factor['max']} {factor['unit']}{change_note}")
        print(f"    {factor['description']}")

    print("\nFixed components (not varied):")
    print("  - MgSO₄·7H₂O: 1 mM")
    print("  - FeSO₄·7H₂O: 0.01 mM (10 µM)")
    print("  - Trace elements: Zn, Mn, Cu, Mo, W (MP standard)")
    print("  - Sodium citrate: 45.6 µM (0.0456 mM) - Updated in v12")
    print("  - NdCl₃: 2 µM (0.002 mM) - NEW in v12 (lanthanide cofactor)")
    print("\nExcluded components:")
    print("  ✗ CaCl₂ (calcium)")
    print("  ✗ Vitamins (Biotin, Thiamin)")

    # Save factors
    factors_file = OUTPUT_DIR / "factors_v12.json"
    with open(factors_file, 'w') as f:
        json.dump(factors, f, indent=2)
    print(f"\n✓ Saved factors to {factors_file}")

    # Create MP medium constraint filter with UPDATED osmolarity constraint
    print_section("Step 2: Create MP Medium Constraints (v12)")

    # Use custom constraint filter with citrate included
    from microgrowagents.utils.design_constraints import ConstraintFilter, OsmolarityConstraint, CNRatioConstraint

    # Osmolarity constraint (UPDATED in v12 for protocol-aligned fixed components)
    # Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + [Fixed components] ≤ 800 mOsm
    # Fixed component contributions:
    #   - PIPES: 30 mM × 1 = 30.0 mOsm
    #   - MgCl₂: 0.5 mM × 3 = 1.5 mOsm
    #   - Citrate: 0.0456 mM × 3 = 0.137 mOsm
    #   - NdCl₃: 0.002 mM × 4 = 0.008 mOsm
    #   - Trace metals (Zn, Mn, Fe, Mo, Cu, W): ~0.05 mOsm
    #   - Total fixed: ~31.7 mOsm
    # Max for variable components: 800 - 31.7 = 768.3 mOsm
    osm_constraint = OsmolarityConstraint(
        max_osmolarity=768.3,  # Account for PIPES buffer + MgCl₂ + citrate + NdCl₃ + trace metals (~31.7 mOsm)
        factor_map={
            "Total_Phosphate": 0,
            "(NH4)2SO4": 1,
            "Succinate": 3,
            "Methanol": 4
        },
        multipliers={
            "Total_Phosphate": 3,    # K2HPO4 + NaH2PO4
            "(NH4)2SO4": 3,          # 2 NH4+ + SO4²⁻
            "Succinate": 3,          # Na2-succinate (2 Na+ + succinate²⁻)
            "Methanol": 1            # Organic molecule (no dissociation)
        }
    )

    # C:N ratio constraint (unchanged)
    cn_constraint = CNRatioConstraint(
        min_ratio=2,
        max_ratio=100,
        factor_map={
            "Succinate": 3,    # Carbon source (idx 3)
            "Methanol": 4,     # Carbon source (idx 4)
            "(NH4)2SO4": 1     # Nitrogen source (idx 1)
        }
    )

    constraint_filter = ConstraintFilter()
    constraint_filter.add_constraint(
        osm_constraint.evaluate,
        "osmolarity_v12",
        factor_indices=list(range(6))
    )
    constraint_filter.add_constraint(
        cn_constraint.evaluate,
        "cn_ratio",
        factor_indices=[1, 3, 4]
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

    # Add Citrate and NdCl₃ columns to design (fixed at 45.6 µM and 2 µM for all conditions)
    design_df['Citrate'] = 0.0456  # 45.6 µM
    design_df['NdCl3'] = 0.002  # 2 µM

    # Generate control samples
    print_section("Step 5: Generate Control Samples (ctrl_media only)")

    controls_df, control_well_positions = generate_control_samples(n_plates=N_PLATES, seed=SEED)
    print(f"✓ Generated {len(controls_df)} ctrl_media control samples:")
    print(f"  - ctrl_media: Baseline inoculated medium × {N_PLATES} plates = {len(controls_df)} wells")
    print("  - Includes 45.6 µM citrate and 2 µM NdCl₃ (same as experimental wells)")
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

    design_matrix_file = OUTPUT_DIR / "design_matrix_v12.csv"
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

    # Rename columns to match pipetting protocol after unit conversion
    column_mapping = {
        "Total_Phosphate": "Total_Phosphate_mM",
        "(NH4)2SO4": "(NH4)2SO4_mM",
        "CoCl2": "CoCl2",  # Already in mM, no suffix
        "Succinate": "Succinate_mM",
        "Methanol": "Methanol_mM",
        "PQQ": "PQQ"  # Already in mM, no suffix
    }
    valid_candidates = valid_candidates.rename(columns=column_mapping)

    print(f"✓ Generated {len(candidates_array)} candidate points")
    print(f"✓ After constraint filtering: {len(valid_candidates)} valid candidates ({filter_stats['valid']}/{filter_stats['total']})")

    candidates_file = OUTPUT_DIR / "candidate_points_v12.csv"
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

    # Combine experimental and control protocols
    combined_protocol = pd.concat([protocol_df, controls_protocol], ignore_index=True)

    protocol_file = OUTPUT_DIR / "pipetting_protocol_v12.csv"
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
        "design_id": "v12_maxprooptblock_long",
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
        "fixed_components": {
            "Citrate": "45.6 µM (0.0456 mM) - Trace metal chelator",
            "NdCl3": "2 µM (0.002 mM) - XoxF-MDH cofactor",
            "PIPES": "30 mM, pH 6.75 - Buffer",
            "MgCl2": "0.5 mM - Magnesium source",
            "Trace_metals": "Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM"
        },
        "excluded_components": ["CaCl2"],
        "changes_from_v11": [
            "Citrate: 0.5 mM → 45.6 µM (0.0456 mM) - Updated baseline concentration",
            "NdCl₃ added: 2 µM (fixed) - XoxF-MDH lanthanide cofactor",
            "Trace metals: Protocol-specified (Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM)",
            "Buffer: PIPES (30 mM, pH 6.75) - Explicit pH control added",
            "Magnesium: MgSO₄ → MgCl₂·6H₂O (0.5 mM) - Protocol-aligned",
            "Methanol: Range updated to 15-300 mM (extended from protocol's 150 mM)"
        ]
    }

    validation_result = validate_design_output(combined_protocol, metadata)
    print_validation_summary(validation_result)

    # Export validation report
    validation_report_file = OUTPUT_DIR / "validation_report_v12.yaml"
    export_validation_report(validation_result, validation_report_file)
    print(f"\n✓ Saved validation report to {validation_report_file}")

    if validation_result['status'] != 'PASS':
        print("\n⚠ WARNING: Validation errors detected. Review validation report.")

    # Export replicate mapping (experimental runs only)
    print_section("Step 9: Export Replicate Mapping")

    replicate_mapping = protocol_df[['Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']].copy()
    replicate_mapping['Run_ID'] = range(1, len(replicate_mapping) + 1)
    replicate_mapping = replicate_mapping[['Run_ID', 'Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']]

    replicate_file = OUTPUT_DIR / "replicate_mapping_v12.csv"
    replicate_mapping.to_csv(replicate_file, index=False)
    print(f"✓ Saved replicate mapping to {replicate_file}")
    print(f"  Shape: {replicate_mapping.shape[0]} experimental runs")

    # Export control mapping
    control_mapping = controls_protocol[['Condition_ID', 'Type', 'Plate', 'Well']].copy()
    control_mapping['Run_ID'] = range(1, len(control_mapping) + 1)
    control_mapping = control_mapping[['Run_ID', 'Condition_ID', 'Type', 'Plate', 'Well']]

    control_file = OUTPUT_DIR / "control_mapping_v12.csv"
    control_mapping.to_csv(control_file, index=False)
    print(f"✓ Saved control mapping to {control_file}")
    print(f"  Shape: {control_mapping.shape[0]} control runs")

    # Generate block assignments
    print_section("Step 10: Export Block Assignments")

    block_assignments = combined_protocol[['Plate', 'Well', 'Condition_ID', 'Type']].copy()
    if 'Replicate' in combined_protocol.columns:
        block_assignments['Replicate'] = combined_protocol['Replicate']
    block_assignments['Block'] = block_assignments['Plate'].str.replace('Plate_', '').astype(int)

    block_file = OUTPUT_DIR / "block_assignments_v12.csv"
    block_assignments.to_csv(block_file, index=False)
    print(f"✓ Saved block assignments to {block_file}")

    # Export complete formulations as JSON
    print_section("Step 11: Export Complete Formulations")

    formulations = []
    for idx, row in combined_protocol.iterrows():
        formulation = {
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
                "CoCl2_uM": float(row['CoCl2_uM']),
                "Succinate_mM": float(row['Succinate_mM']),
                "Methanol_mM": float(row['Methanol_mM']),
                "PQQ_nM": float(row['PQQ_nM']),
                "Citrate_mM": float(row.get('Citrate_mM', 0.0456)),  # Updated in v12
                "NdCl3_uM": float(row.get('NdCl3_uM', 2.0))  # NEW in v12
            }
        }
        formulations.append(formulation)

    formulations_data = {
        "metadata": metadata,
        "formulations": formulations
    }

    formulations_file = OUTPUT_DIR / "complete_formulations_v12.json"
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

    stock_file = OUTPUT_DIR / "stock_solutions_v12.tsv"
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

    # Citrate stock recipe (NEW in v12)
    citrate_stock_file = OUTPUT_DIR / "citrate_stock_recipe.tsv"
    export_citrate_stock_recipe(citrate_stock_file)
    print(f"✓ Saved citrate stock recipe to {citrate_stock_file}")

    # NdCl₃ stock recipe (NEW in v12)
    ndcl3_stock_file = OUTPUT_DIR / "ndcl3_stock_recipe.tsv"
    export_ndcl3_stock_recipe(ndcl3_stock_file)
    print(f"✓ Saved NdCl₃ stock recipe to {ndcl3_stock_file}")

    # Trace metal stock recipe (NEW in v12 - protocol-specified)
    trace_metal_stock_file = OUTPUT_DIR / "trace_metal_stock_recipe.tsv"
    export_trace_metal_stock_recipe(trace_metal_stock_file)
    print(f"✓ Saved trace metal stock recipe to {trace_metal_stock_file}")

    # PIPES buffer stock recipe (NEW in v12 - protocol-specified)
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

    template_file = OUTPUT_DIR / "data_collection_template_v12.csv"
    export_data_collection_template(template, template_file)
    print(f"✓ Saved data collection template to {template_file}")
    print(f"  {len(template)} measurement rows")

    # Generate design quality metrics
    print_section("Step 14: Export Design Quality Metrics")

    quality_metrics = {
        "design_id": "v12",
        "generation_date": datetime.now().isoformat(),
        "design_method": "MaxPro Optimal with Replicates and Controls (v12)",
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
            "NdCl3_6H2O": "2 µM (0.002 mM) - XoxF-MDH cofactor",
            "trace_metals": "Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM (protocol-specified)"
        },
        "excluded_components": ["CaCl2", "Vitamins (Biotin, Thiamin)"],
        "control_types_in_design": ["ctrl_media"],
        "control_strategy": {
            "in_design": "4 ctrl_media wells per plate (baseline inoculated medium with 45.6 µM citrate and 2 µM NdCl₃)",
            "split_plate": "ctrl_negative (no bacteria), ctrl_positive (with bacteria)",
            "dummy_plates": "ctrl_blank (separate ctrl_media plates measured alongside)"
        },
        "constraint_satisfaction": "100%",
        "schema_validation": validation_result['status'],
        "changes_from_v11": {
            "citrate_concentration": "0.5 mM → 45.6 µM - Updated baseline",
            "ndcl3_added": "2 µM (fixed) - XoxF-MDH cofactor",
            "trace_metals": "Protocol-specified (Zn: 1.2, Mn: 1, Fe: 18, Mo: 2, Cu: 1, W: 0.33 µM)",
            "buffer_system": "PIPES (30 mM, pH 6.75) - Explicit pH control",
            "magnesium_source": "MgSO₄ → MgCl₂·6H₂O (0.5 mM)",
            "methanol_range": "15-300 mM (extended from protocol's 150 mM)",
            "osmolarity_constraint": "768.3 mOsm max for variables (accounts for ~31.7 mOsm fixed)"
        }
    }

    metrics_file = OUTPUT_DIR / "design_quality_metrics_v12.yaml"
    with open(metrics_file, 'w') as f:
        yaml.dump(quality_metrics, f, default_flow_style=False, sort_keys=False)
    print(f"✓ Saved design quality metrics to {metrics_file}")

    # Generate README
    print_section("Step 15: Generate README")

    readme_file = OUTPUT_DIR / "README_v12.md"
    create_readme(
        design_metadata={
            "generated_date": datetime.now().strftime("%Y-%m-%d"),
            "design_method": "MaxPro Optimal with Replicates and Controls (v12)",
            "n_samples": f"{n_unique} unique conditions × {n_reps} replicates + {N_CONTROLS} controls = {len(combined_protocol)} total runs",
            "n_factors": len(factors),
            "maxpro_criterion": f"{maxpro_criterion:.6f}",
            "version_changes": "Protocol-aligned MP medium: citrate (45.6 µM), NdCl₃ (2 µM), trace metals, PIPES buffer (30 mM), MgCl₂ (0.5 mM), methanol (15-300 mM)"
        },
        output_path=readme_file,
        include_phosphate_notes=True
    )
    print(f"✓ Saved README to {readme_file}")

    # Generate DESIGN_CRITERIA document
    print_section("Step 16: Generate DESIGN_CRITERIA")

    design_criteria_content = f"""# v12 MaxPro Design Criteria

**Design ID:** v12_maxprooptblock_long
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Method:** MaxPro Optimal with Replicates and Controls
**Organism:** *Methylorubrum extorquens* AM-1

---

## Design Changes from v11

### Citrate Concentration Updated

**v11:**
- Citrate: 0.5 mM (fixed)

**v12 (Current):**
- **Citrate: 45.6 µM (0.0456 mM) (fixed)** - Updated baseline concentration

**Rationale:**
- Refined baseline MP medium definition
- Minimal chelation for trace metal bioavailability
- Lower concentration reduces osmotic contribution
- Below Ln³⁺ chelation threshold (<5 mM limit)
- Standard for minimal microbial media

**Form:** Sodium citrate (trisodium citrate dihydrate)

### NdCl₃ Added as Fixed Component

**v11:**
- **Not included**

**v12 (Current):**
- **NdCl₃: 2 µM (fixed)** - XoxF-MDH lanthanide cofactor

**Rationale:**
- Required for lanthanide-dependent methylotrophy in *M. extorquens* AM-1
- XoxF-MDH uses Nd³⁺ as cofactor for methanol oxidation
- Optimized concentration for growth on methanol
- Enables lanthanide-dependent pathway characterization

**Form:** Neodymium(III) chloride hexahydrate (NdCl₃·6H₂O)

### Osmolarity Constraint Updated

**v11:**
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + Citrate×3 ≤ 800 mOsm
Citrate contribution: 0.5 mM × 3 = 1.5 mOsm
```

**v12 (Current):**
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + Citrate×3 + NdCl₃×4 ≤ 800 mOsm
Citrate contribution: 0.0456 mM × 3 = 0.137 mOsm
NdCl₃ contribution: 0.002 mM × 4 = 0.008 mOsm
Total fixed contribution: ~0.15 mOsm (negligible)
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

### Variable Components

| Factor | Min | Max | Unit | Display Unit | Change from v10 |
|--------|-----|-----|------|--------------|-----------------|
| **Total_Phosphate** | 0.5 | 50 | mM | mM | - |
| **(NH4)2SO4** | 1 | 100 | mM | mM | - |
| **CoCl2** | 0.0002 | 0.1 | mM | µM | - |
| **Succinate** | 0.4 | 150 | mM | mM | - |
| **Methanol** | 15 | **750** | mM | mM | **Max: 500→750** |
| **PQQ** | 0.00005 | 0.005 | mM | nM | - |

### Fixed Components (All Conditions)

| Component | Concentration | Notes |
|-----------|---------------|-------|
| **PIPES buffer** | **30 mM, pH 6.75** | **NEW in v12** - Explicit pH control |
| **MgCl₂·6H₂O** | **0.5 mM** | **Updated in v12** - Protocol-specified |
| **Sodium citrate** | **45.6 µM (0.0456 mM)** | **Updated in v12** - Trace metal chelation |
| **NdCl₃·6H₂O** | **2 µM (0.002 mM)** | **NEW in v12** - XoxF-MDH cofactor |
| **Trace metals (protocol)** | | **NEW in v12** - Full specification |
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
- **Constraint satisfaction:** 100%
- **Schema validation:** {validation_result['status']}

---

## Constraints Applied

### Osmolarity Constraint (v12 - Protocol-Aligned)
```
Total_Phosphate×3 + (NH4)2SO4×3 + Succinate×3 + Methanol×1 + [Fixed] ≤ 800 mOsm

Fixed component contributions:
  - PIPES: 30 mM × 1 = 30.0 mOsm
  - MgCl₂: 0.5 mM × 3 = 1.5 mOsm
  - Citrate: 0.0456 mM × 3 = 0.137 mOsm
  - NdCl₃: 0.002 mM × 4 = 0.008 mOsm
  - Trace metals: ~0.05 mOsm (Zn, Mn, Fe, Mo, Cu, W)
  - Total fixed: ~31.7 mOsm

Variable component max: 800 - 31.7 = 768.3 mOsm
```

### C:N Ratio Constraint
```
2 < (Methanol + Succinate) / (NH4)2SO4 < 100
```

---

## Files Generated

1. **design_matrix_v12.csv** - 69 unique conditions × 7 factors (includes Citrate)
2. **pipetting_protocol_v12.csv** - 288 runs (276 experimental + 12 controls) ⭐
3. **replicate_mapping_v12.csv** - Experimental run mapping
4. **control_mapping_v12.csv** - Control run mapping
5. **block_assignments_v12.csv** - Plate/block assignments
6. **complete_formulations_v12.json** - Full JSON with metadata
7. **stock_solutions_v12.tsv** - Stock preparation recipes
8. **phosphate_stock_recipe.tsv** - Phosphate stock formula
9. **citrate_stock_recipe.tsv** - Citrate stock formula (NEW in v12)
10. **data_collection_template_v12.csv** - Data recording template
11. **design_quality_metrics_v12.yaml** - Quality metrics
12. **validation_report_v12.yaml** - LinkML schema validation
13. **factors_v12.json** - Factor definitions
14. **README_v12.md** - Documentation
15. **DESIGN_CRITERIA_v12.md** - This file

---

## Control Strategy

**In Design (12 wells):**
- **ctrl_media** - Baseline inoculated medium (MP_plus standard with 45.6 µM citrate and 2 µM NdCl₃)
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

## Important Notes for v12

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
- **Concentration:** 45.6 µM (0.0456 mM) - Updated from v11's 0.5 mM
- **Form:** Trisodium citrate dihydrate (Na₃C₆H₅O₇·2H₂O)
- **MW:** 294.10 g/mol
- **Stock:** 4.56 mM (100×) → 1.34 g/L
- **Impact:** Negligible osmotic contribution (~0.137 mOsm)

### NdCl₃ Addition (NEW in v12)

- **Rationale:** Lanthanide cofactor for XoxF-MDH in *M. extorquens* AM-1
- **Concentration:** 2 µM (0.002 mM) - Fixed in all wells
- **Form:** Neodymium(III) chloride hexahydrate (NdCl₃·6H₂O)
- **MW:** 358.69 g/mol
- **Stock:** 2 mM (1000×) → 0.72 g/L
- **Impact:** Negligible osmotic contribution (~0.008 mOsm)
- **Function:** Enables lanthanide-dependent methanol oxidation pathway

### Trace Metals (Protocol-Specified, NEW in v12)

**1000× Trace Metal Solution (combined stock):**
- **ZnSO₄·7H₂O:** 1.2 µM (1× final) - Zinc for metalloenzymes
- **MnCl₂·4H₂O:** 1 µM (1× final) - Manganese cofactor
- **FeSO₄·7H₂O:** 18 µM (1× final) - Iron for cytochromes and Fe-S clusters
- **(NH₄)₆Mo₇O₂₄·4H₂O:** 2 µM (1× final) - Molybdenum cofactor
- **CuSO₄·5H₂O:** 1 µM (1× final) - Copper for oxidases
- **Na₂WO₄·2H₂O:** 0.33 µM (1× final) - Tungsten
- **Impact:** Combined osmotic contribution ~0.05 mOsm (negligible)

### PIPES Buffer (Protocol-Specified, NEW in v12)

- **Rationale:** Explicit pH control at pH 6.75 (optimal for *M. extorquens* AM-1)
- **Concentration:** 30 mM (1× final)
- **Form:** PIPES (piperazine-N,N′-bis(2-ethanesulfonic acid))
- **MW:** 302.37 g/mol
- **pKa:** 6.76 (effective buffering range pH 6.1-7.5)
- **Stock:** 300 mM (10×) → 90.7 g/L in 200 mL
- **pH adjustment:** Add KOH pellets to dissolve and adjust to pH 6.75 before final volume
- **Impact:** Major osmotic contribution (~30 mOsm)

### Magnesium (Protocol-Specified, NEW in v12)

- **Rationale:** Magnesium source for enzymes, ribosomes, and cell membrane stability
- **Concentration:** 0.5 mM (1× final)
- **Form:** Magnesium chloride hexahydrate (MgCl₂·6H₂O)
- **MW:** 203.3 g/mol
- **Stock:** 5 mM (10×) → 1.02 g/L in 200 mL
- **Impact:** Minor osmotic contribution (~1.5 mOsm)

### Methanol Range (Updated in v12)

- **Range:** 15-300 mM (extended from protocol's 150 mM, reduced from draft v12's 750 mM)
- **Rationale:** Captures full growth curve while staying within reasonable toxicity range
- **Stock:** 3000 mM (10×) for high concentrations
- **Handling:** Prepare in chemical fume hood, volatile compound, store sealed at 4°C

---

Generated by MicroGrowAgents MaxProOptBlockAgent (v12 MaxPro OptBlock - Protocol-Aligned MP Medium)
"""

    criteria_file = OUTPUT_DIR / "DESIGN_CRITERIA_v12.md"
    criteria_file.write_text(design_criteria_content)
    print(f"✓ Saved design criteria to {criteria_file}")

    # Summary
    print_section("GENERATION COMPLETE")

    total_time = time.time() - start_time

    print("✓ v12 MaxPro OptBlock design generated successfully!")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("\nGenerated files (18 total):")
    print(f"  1. design_matrix_v12.csv ({n_unique} conditions)")
    print(f"  2. pipetting_protocol_v12.csv ({len(combined_protocol)} runs: {n_total} exp + {N_CONTROLS} ctrl) ⭐")
    print("  3. replicate_mapping_v12.csv (experimental runs)")
    print("  4. control_mapping_v12.csv (control runs)")
    print("  5. block_assignments_v12.csv")
    print("  6. complete_formulations_v12.json")
    print("  7. stock_solutions_v12.tsv (variable components)")
    print("  8. phosphate_stock_recipe.tsv")
    print("  9. citrate_stock_recipe.tsv (NEW in v12)")
    print(" 10. ndcl3_stock_recipe.tsv (NEW in v12)")
    print(" 11. trace_metal_stock_recipe.tsv (NEW in v12 - protocol)")
    print(" 12. pipes_buffer_stock_recipe.tsv (NEW in v12 - protocol)")
    print(" 13. data_collection_template_v12.csv")
    print(" 14. design_quality_metrics_v12.yaml")
    print(f" 15. validation_report_v12.yaml ({validation_result['status']})")
    print(" 16. factors_v12.json")
    print(" 17. README_v12.md")
    print(" 18. DESIGN_CRITERIA_v12.md")

    print("\nQuality metrics:")
    print(f"  - Experimental runs: {n_total} (69 conditions × 4 replicates)")
    print(f"  - Control runs: {N_CONTROLS} (4 per plate × 3 plates)")
    print(f"  - Total wells: {len(combined_protocol)}")
    print(f"  - MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  - Converged: {result['data']['optimization_history']['converged']}")
    print(f"  - Schema validation: {validation_result['status']}")

    print("\nv12 Changes from v11 (Protocol-Aligned):")
    print("  ✓ Citrate: 0.5 mM → 45.6 µM")
    print("  ✓ NdCl₃: 2 µM (XoxF-MDH cofactor)")
    print("  ✓ Trace metals: Protocol-specified (6 metals)")
    print("  ✓ Buffer: PIPES (30 mM, pH 6.75)")
    print("  ✓ Magnesium: MgCl₂ (0.5 mM)")
    print("  ✓ Methanol: 15-300 mM")
    print("  ✓ Osmolarity: 768.3 mOsm max (31.7 mOsm fixed)")

    print(f"\nTotal execution time: {total_time:.1f}s")

    # Create tarball
    print_section("Creating Tarball")

    today = datetime.now().strftime("%Y%m%d")
    tarball_name = f"MP_latinhypercube_v12_maxprooptblock_long_{today}.tar.gz"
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
    print("SUCCESS: v12 MaxPro OptBlock design ready for use!")
    print("  ✓ 276 experimental runs (69 conditions × 4 replicates)")
    print("  ✓ 12 control wells (4 per plate × 3 plates)")
    print("  ✓ Protocol-aligned MP medium baseline:")
    print("    - Citrate: 45.6 µM, NdCl₃: 2 µM")
    print("    - Trace metals: Zn, Mn, Fe (18 µM), Mo, Cu, W")
    print("    - Buffer: PIPES (30 mM, pH 6.75)")
    print("    - Magnesium: MgCl₂ (0.5 mM)")
    print("    - Methanol range: 15-300 mM")
    print("=" * 80)


if __name__ == "__main__":
    main()
