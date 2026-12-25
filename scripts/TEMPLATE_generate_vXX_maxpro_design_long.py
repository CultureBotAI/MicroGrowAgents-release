#!/usr/bin/env python3
"""
Generate vXX MaxPro Design for M. extorquens AM-1

TEMPLATE FILE - Copy and customize for new versions

To create a new version (e.g., v12):
1. Copy this file: cp TEMPLATE_generate_vXX_maxpro_design_long.py generate_v12_maxpro_design_long.py
2. Replace all "XX" with your version number (e.g., "12")
3. Update the changes section below
4. Modify factor ranges based on experimental feedback
5. Update constraints if needed
6. Test with: uv run python scripts/generate_v12_maxpro_design_long.py

vXX Changes from v(XX-1):
1. [CHANGE 1 - e.g., "Methanol range: 500→600 mM based on vXX-1 results"]
2. [CHANGE 2 - e.g., "Added temperature as variable factor"]
3. [CHANGE 3 - e.g., "Removed Factor X - no effect observed"]

Design:
- 69 unique conditions × 4 replicates = 276 experimental runs
- 4 ctrl_media wells per plate × 3 plates = 12 control wells
- Total: 288 wells across 3 × 96-well plates

Outputs:
- Design directory: outputs/plate_designs/vXX/
- Tarball: MP_latinhypercube_vXX_maxprooptblock_long_YYYYMMDD.tar.gz
- Validation report: validation_report_vXX.yaml

Author: MicroGrowAgents Team
Date: YYYY-MM-DD
"""

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from microgrowagents.agents import MaxProOptBlockAgent


# ============================================================================
# CONFIGURATION - UPDATE FOR NEW VERSION
# ============================================================================

VERSION = "XX"  # CHANGE THIS (e.g., "12")
PREVIOUS_VERSION = "XX-1"  # CHANGE THIS (e.g., "11")

# Design parameters
N_UNIQUE_CONDITIONS = 69
N_REPLICATES = 4
N_PLATES = 3
SEED = 42

# Optimization parameters
N_CANDIDATES_MULTIPLIER = 20
MAX_ITERATIONS = 50
CANDIDATE_SAMPLE_SIZE = 400

# File paths
INPUT_DIR = Path("data/designs/MP_latinhypercube")
OUTPUT_DIR = INPUT_DIR / f"plate_designs_v{VERSION}_maxprooptblock_long"


# ============================================================================
# HELPER FUNCTIONS (Usually don't need to change)
# ============================================================================

def agent_request(factors: list, constraint_filter: Any) -> tuple[str, dict[str, Any]]:
    """The query and arguments this template sends to MaxProOptBlockAgent.run.

    "generate design" is a query the agent routes, and n_candidates_multiplier is its parameter
    name (#1928). New designs compute MaxPro on unit-scaled factors (#1924); the archived
    v10-v16 generators kept native units, so their designs still reproduce.
    """
    return "generate design", {
        "n_samples": N_UNIQUE_CONDITIONS,
        "factors": factors,
        "n_replicates": N_REPLICATES,
        "candidate_method": "sobol",
        "n_candidates_multiplier": N_CANDIDATES_MULTIPLIER,
        "max_iterations": MAX_ITERATIONS,
        "candidate_sample_size": CANDIDATE_SAMPLE_SIZE,
        "seed": SEED,
        "constraint_filter": constraint_filter,
        "include_formulations": True,
        "include_lab_outputs": True,
        "criterion_scale": "unit",
    }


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
    """Randomly assign wells to experimental runs, excluding control positions.

    Each plate's wells are drawn without replacement and given to that plate's own runs, in
    row order. The v10, v11, v12 and v16 copies of this function joined the draws and assigned
    them by position, which put two to four runs in some wells (#1272). Copy this version.
    """
    np.random.seed(seed + 100)
    rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    cols = list(range(1, 13))
    all_wells = [f"{row}{col:02d}" for row in rows for col in cols]
    available_wells = [w for w in all_wells if w not in control_well_positions]

    design_df = design_df.copy()
    design_df['Well'] = None

    for plate_id in sorted(design_df['Plate'].unique()):
        on_plate = design_df['Plate'] == plate_id
        n_wells_needed = int(on_plate.sum())
        if n_wells_needed > len(available_wells):
            raise ValueError(
                f"Not enough available wells on {plate_id}: "
                f"need {n_wells_needed}, have {len(available_wells)}"
            )
        plate_wells = np.random.choice(available_wells, size=n_wells_needed, replace=False).tolist()
        design_df.loc[on_plate, 'Well'] = plate_wells

    return design_df


def generate_control_samples(n_plates: int = 3, seed: int = 42) -> tuple[pd.DataFrame, list[str]]:
    """Generate ctrl_media control samples with randomized positions."""
    # Fixed composition for controls
    ctrl_media = {
        "Total_Phosphate": 25.0,
        "(NH4)2SO4": 50.0,
        "CoCl2": 0.05,
        "Succinate": 75.0,
        "Methanol": 150.0,
        "PQQ": 0.001,
        # Add any new fixed components here
        # "New_Factor": 10.0,
    }

    # Generate random control positions (same 4 positions on all plates)
    np.random.seed(seed)
    rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    cols = list(range(1, 13))
    all_wells = [f"{row}{col:02d}" for row in rows for col in cols]
    control_positions = sorted(np.random.choice(all_wells, size=4, replace=False))

    # Create control dataframe
    controls = []
    for plate_num in range(1, n_plates + 1):
        for i, well in enumerate(control_positions):
            controls.append({
                "Plate": f"Plate_{plate_num}",
                "Well": well,
                "Condition_ID": f"ctrl_media_{plate_num}_{i+1}",
                "Type": "ctrl_media",
                "Replicate": 0,
                **ctrl_media
            })

    controls_df = pd.DataFrame(controls)
    return controls_df, control_positions


# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main():
    """Main execution function."""

    print_section(f"v{VERSION} MaxPro Design Generation")

    # Calculate derived parameters
    N_TOTAL_RUNS = N_UNIQUE_CONDITIONS * N_REPLICATES
    N_CONTROLS = N_PLATES * 4
    N_TOTAL_WELLS = N_TOTAL_RUNS + N_CONTROLS

    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Design incorporating experimental feedback from v{PREVIOUS_VERSION}:")
    print(f"  - {N_UNIQUE_CONDITIONS} unique conditions × {N_REPLICATES} replicates = {N_TOTAL_RUNS} experimental runs")
    print(f"  - {N_CONTROLS} control samples ({N_PLATES} plates × 4 controls)")
    print(f"  - Total: {N_TOTAL_WELLS} wells across {N_PLATES} × 96-well plates")
    print(f"\nNEW in v{VERSION}:")
    print("  ✓ [CHANGE 1 DESCRIPTION]")
    print("  ✓ [CHANGE 2 DESCRIPTION]")
    print("  ✓ [CHANGE 3 DESCRIPTION]")

    print(f"\nOutput directory: {OUTPUT_DIR}")
    print(f"Random seed: {SEED}")

    # ========================================================================
    # STEP 1: Define Factors
    # ========================================================================

    print_section(f"Step 1: Define Factor Ranges (v{VERSION} updates)")

    # UPDATE THIS SECTION FOR NEW VERSION
    factors = [
        {
            "name": "Total_Phosphate",
            "min": 0.5,
            "max": 50.0,
            "unit": "mM",
            "description": "Total phosphate (K₂HPO₄ + NaH₂PO₄)"
        },
        {
            "name": "(NH4)2SO4",
            "min": 1.0,
            "max": 100.0,
            "unit": "mM",
            "description": "Ammonium sulfate (nitrogen + sulfur source)"
        },
        {
            "name": "CoCl2",
            "min": 0.0002,  # 0.2 µM
            "max": 0.1,
            "unit": "mM",
            "description": "Cobalt chloride (0.2-100 µM)"
        },
        {
            "name": "Succinate",
            "min": 0.4,
            "max": 150.0,
            "unit": "mM",
            "description": "Succinate (carbon source)"
        },
        {
            "name": "Methanol",
            "min": 15.0,
            "max": 750.0,  # UPDATE BASED ON PREVIOUS VERSION RESULTS
            "unit": "mM",
            "description": "Methanol (primary C1 carbon source)"
        },
        {
            "name": "PQQ",
            "min": 0.00005,  # 50 nM
            "max": 0.005,
            "unit": "mM",
            "description": "Pyrroloquinoline quinone (50-5000 nM)"
        },
        # ADD NEW FACTORS HERE
        # {
        #     "name": "Temperature",
        #     "min": 25.0,
        #     "max": 37.0,
        #     "unit": "°C",
        #     "description": "Incubation temperature (NEW in vXX)"
        # },
    ]

    print(f"✓ Defined {len(factors)} variable factors:")
    for factor in factors:
        print(f"  {factor['name']}: {factor['min']}-{factor['max']} {factor['unit']}")

    print("\nFixed components (not varied):")
    print("  - MgSO₄·7H₂O: 1 mM")
    print("  - FeSO₄·7H₂O: 0.01 mM (10 µM)")
    # ADD/REMOVE FIXED COMPONENTS AS NEEDED

    # Save factors
    factors_file = OUTPUT_DIR / f"factors_v{VERSION}.json"
    with open(factors_file, 'w') as f:
        json.dump(factors, f, indent=2)
    print(f"\n✓ Saved factors to {factors_file}")

    # ========================================================================
    # STEP 2: Create Constraints
    # ========================================================================

    print_section(f"Step 2: Create Constraints (v{VERSION})")

    # UPDATE CONSTRAINTS IF NEEDED
    from microgrowagents.utils.design_constraints import (
        ConstraintFilter, OsmolarityConstraint, CNRatioConstraint
    )

    osm_constraint = OsmolarityConstraint(
        max_osmolarity=798.5,  # Adjust if needed
        factor_map={
            "Total_Phosphate": 0,
            "(NH4)2SO4": 1,
            "Succinate": 3,
            "Methanol": 4,
            "CoCl2": 2,
            "PQQ": 5
            # Add new factors to map
        },
        coefficients=[3, 3, 3, 1, 3, 3]  # Update if adding factors
    )

    cn_constraint = CNRatioConstraint(
        min_ratio=2.0,
        max_ratio=100.0,
        carbon_factor_indices=[3, 4],  # Succinate, Methanol
        nitrogen_factor_indices=[1]     # (NH4)2SO4
    )

    constraint_filter = ConstraintFilter(
        constraints=[osm_constraint, cn_constraint],
        constraint_names=[f"osmolarity_v{VERSION}", "cn_ratio"]
    )

    print("✓ Applied constraints:")
    for name in constraint_filter.constraint_names:
        print(f"  - {name}")

    # ========================================================================
    # STEP 3-4: Generate Design (Usually don't modify)
    # ========================================================================

    print_section("Step 3: Initialize MaxProOptBlockAgent")
    agent = MaxProOptBlockAgent()
    print("✓ Agent initialized")

    print_section("Step 4: Generate MaxPro Optimal Design")
    print(f"Generating {N_UNIQUE_CONDITIONS} conditions with {N_REPLICATES} replicates...")
    print("This may take a few minutes...")

    start_time = time.time()
    query, request = agent_request(factors, constraint_filter)
    result = agent.run(query, **request)

    elapsed = time.time() - start_time
    print(f"✓ Design generated in {elapsed:.1f}s")

    if not result.get("success"):
        print(f"❌ ERROR: {result.get('error')}")
        return

    # Extract results
    design_data = result["data"]
    design_df = design_data["design"]
    maxpro_criterion = design_data["maxpro_criterion"]
    converged = design_data["converged"]

    print(f"\n  Unique conditions: {N_UNIQUE_CONDITIONS}")
    print(f"  Replicates: {N_REPLICATES}")
    print(f"  Total runs: {len(design_df)}")
    print(f"  MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  Converged: {converged}")

    # ========================================================================
    # Continue with remaining steps (export files, validation, etc.)
    # Follow pattern from generate_v11_maxpro_design_long.py
    # ========================================================================

    # TODO: Add steps 5-16 (generate controls, export files, validate, etc.)
    # See generate_v11_maxpro_design_long.py for complete implementation, with two
    # changes (#1272):
    # - assign wells with assign_randomized_wells above, not v11's copy, which puts
    #   more than one run in some wells;
    # - validate with validate_design_output(..., check_unique_wells=True).

    print_section(f"v{VERSION} Design Generation Template")
    print("✅ Template executed successfully!")
    print("\n⚠️  NEXT STEPS:")
    print("1. Complete the remaining export steps (steps 5-16)")
    print("2. Test the full pipeline")
    print("3. Validate all outputs")
    print(f"4. Create tarball: MP_latinhypercube_v{VERSION}_maxprooptblock_long_YYYYMMDD.tar.gz")


if __name__ == "__main__":
    main()
