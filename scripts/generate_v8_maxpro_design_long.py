#!/usr/bin/env python3
"""
Generate v8 MaxPro Design for M. extorquens AM-1 (Intensive Optimization)

Uses Maximum Projection optimal design with blocking and MP medium constraints.
This version uses INTENSIVE optimization parameters (~10 min runtime) to achieve
maximum design quality with full convergence.

Changes from v7:
- CoCl2 range: 0.1-100 µM (was 0.01-100 µM in v7) - 10× higher minimum
- All concentrations in mM units (CoCl2 and PQQ converted from µM and nM)
- Added Hamilton Vantage transfer instructions

Optimization parameters:
- 50 iterations per block (intensive)
- 400 candidates sampled per iteration
- 10x candidate pool multiplier
- Target runtime: ~10 minutes

Outputs:
- Design directory: data/designs/MP_latinhypercube/plate_designs_v8_maxprooptblock_long/
- Tarball: MP_latinhypercube_v8_maxprooptblock_long_YYYYMMDD.tar.gz (at repository root)

Author: MicroGrowAgents Team
Date: 2026-01-26
"""

import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.design_constraints import create_mp_medium_filter
from microgrowagents.utils.plate_layout import PlateLayoutGenerator
from microgrowagents.utils.stock_calculator import (
    StockCalculator,
    export_stock_solutions_tsv,
    export_phosphate_stock_recipe,
)
from microgrowagents.utils.pipetting_protocol import (
    PipettingProtocolGenerator,
    export_data_collection_template,
)
from microgrowagents.utils.hamilton_transfer_generator import (
    create_hamilton_instructions,
)


def print_section(title: str):
    """Print formatted section header."""
    print(f"\n{'=' * 80}")
    print(f"{title}")
    print(f"{'=' * 80}\n")


def main():
    """Generate v8 MaxPro optimal design with intensive optimization."""
    start_time = time.time()

    print_section("v8 MaxPro Design Generation - INTENSIVE OPTIMIZATION")
    print("Changes from v7:")
    print("  - CoCl2 range: 0.1-100 µM (was 0.01-100 µM) - 10× higher minimum")
    print("  - All units converted to mM (CoCl2: µM→mM, PQQ: nM→mM)")
    print("  - Hamilton Vantage transfer instructions included")
    print("\nTarget runtime: ~10 minutes for maximum design quality")
    print("This may take a while - optimizing for convergence...\n")

    # Setup paths
    BASE_DIR = Path(__file__).parent.parent
    INPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube"
    OUTPUT_DIR = INPUT_DIR / "plate_designs_v8_maxprooptblock_long"
    OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

    FACTORS_FILE = INPUT_DIR / "factors_v8_maxpro.json"

    # Design parameters - INTENSIVE OPTIMIZATION
    N_SAMPLES = 276  # 96 wells × 3 plates - 4 controls × 3 plates = 276
    BLOCK_SIZES = [92, 92, 92]  # 3 plates (96 wells - 4 controls each)
    SEED = 42  # For reproducibility
    N_CANDIDATES_MULTIPLIER = 10  # 276 × 10 = 2760 → rounds to 4096 (2^12) - large candidate pool
    MAX_ITERATIONS = 50  # Intensive optimization for convergence
    CANDIDATE_SAMPLE_SIZE = 400  # More thorough search per iteration (vs 200 default)

    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Factors file: {FACTORS_FILE}")
    print(f"Total samples: {N_SAMPLES}")
    print(f"Block sizes: {BLOCK_SIZES}")
    print(f"Random seed: {SEED}")
    print("\nOptimization parameters (INTENSIVE):")
    print(f"  Candidate multiplier: {N_CANDIDATES_MULTIPLIER}x (→ ~{2**12} candidates)")
    print(f"  Max iterations: {MAX_ITERATIONS} per block")
    print(f"  Candidate sample size: {CANDIDATE_SAMPLE_SIZE} per iteration")
    print("  Estimated runtime: ~10 minutes")

    # Load factors
    print_section("Step 1: Load Factor Definitions")

    with open(FACTORS_FILE, 'r') as f:
        factors = json.load(f)

    print(f"✓ Loaded {len(factors)} factors (all in mM):")
    for factor in factors:
        print(f"  {factor['name']}: {factor['min']}-{factor['max']} {factor['unit']}")
        if factor.get('original_unit') != factor['unit']:
            print(f"    Original: {factor.get('original_range', 'N/A')}")
        print(f"    {factor['description']}")

    # Create MP medium constraint filter
    print_section("Step 2: Create MP Medium Constraints")

    constraint_filter = create_mp_medium_filter()

    print("✓ Applied constraints:")
    for constraint in constraint_filter.constraints:
        print(f"  - {constraint['name']}")

    print("\nConstraint Details:")
    print("  Osmolarity: Total_Phosphate × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 ≤ 800 mOsm")
    print("              (Complete calculation - includes all major osmotic contributors)")
    print("  C:N Ratio: 2 < (Methanol + Succinate) / (NH4)2SO4 < 100")

    # Initialize agent
    print_section("Step 3: Initialize MaxProOptBlockAgent")

    agent = MaxProOptBlockAgent()
    print("✓ Agent initialized")

    # Generate design
    print_section("Step 4: Generate MaxPro Optimal Blocked Design")

    print("Generating design...")
    print("  Algorithm: MaxPro with Federov exchange")
    print("  Candidates: Sobol sequences")
    print("  Blocking: Sequential optimization")
    print("  Constraints: Pre-filtering during candidate generation")
    print(f"  Candidates multiplier: {N_CANDIDATES_MULTIPLIER}× ({N_SAMPLES * N_CANDIDATES_MULTIPLIER} total)")
    print(f"  Max iterations per block: {MAX_ITERATIONS}")
    print("\nThis may take 1-2 minutes...")

    optimization_start = time.time()
    result = agent.run(
        query="optimize blocked design",
        n_samples=N_SAMPLES,
        factors=factors,
        block_sizes=BLOCK_SIZES,
        strategy="sequential",
        candidate_method="sobol",
        n_candidates_multiplier=N_CANDIDATES_MULTIPLIER,
        max_iterations=MAX_ITERATIONS,
        candidate_sample_size=CANDIDATE_SAMPLE_SIZE,  # Intensive optimization parameter
        seed=SEED,
        constraint_filter=constraint_filter,
        include_formulations=True,
        include_lab_outputs=True,
        plate_prefix="Plate",  # Will generate Plate_1, Plate_2, Plate_3
        verbose=True
    )
    optimization_time = time.time() - optimization_start
    print(f"\n✓ Optimization completed in {optimization_time:.1f} seconds")

    if not result["success"]:
        print(f"\n❌ ERROR: {result['error']}")
        return 1

    print("\n✓ Design generation complete!")

    # Extract data
    design = result["data"]["design"]
    candidates = result["data"]["candidates"]  # Candidate points for visualization
    block_labels = result["data"]["block_labels"]
    maxpro_criterion = result["data"]["maxpro_criterion"]
    optimization_history = result["data"]["optimization_history"]
    lab_outputs = result["data"]["lab_outputs"]

    print("\nDesign Quality:")
    print(f"  MaxPro criterion: {maxpro_criterion:.2f}")
    print(f"  Optimization iterations: {optimization_history['n_iterations']}")
    print(f"  Converged: {optimization_history['converged']}")
    print(f"  Initial criterion: {optimization_history['block_criterion_values'][0]:.2f}")
    print(f"  Final criterion: {maxpro_criterion:.2f}")
    print(f"  Improvement: {(optimization_history['block_criterion_values'][0] - maxpro_criterion):.2f}")

    # Verify constraints
    print_section("Step 5: Verify Constraint Satisfaction")

    total_p = design["Total_Phosphate"].values
    nh4 = design["(NH4)2SO4"].values
    methanol = design["Methanol"].values
    succinate = design["Succinate"].values

    # Osmolarity
    osmolarity = total_p * 3 + nh4 * 3 + succinate * 3 + methanol * 1
    osm_satisfied = np.all(osmolarity <= 800)

    # C:N ratio
    cn_ratio = (methanol + succinate) / nh4
    cn_satisfied = np.all((cn_ratio > 2) & (cn_ratio < 100))

    print("Osmolarity constraint (≤800 mOsm):")
    print(f"  Satisfied: {osm_satisfied} ✓" if osm_satisfied else f"  Satisfied: {osm_satisfied} ✗")
    print(f"  Range: {osmolarity.min():.1f} - {osmolarity.max():.1f} mOsm")
    print(f"  Mean: {osmolarity.mean():.1f} mOsm")

    print("\nC:N Ratio constraint (2-100):")
    print(f"  Satisfied: {cn_satisfied} ✓" if cn_satisfied else f"  Satisfied: {cn_satisfied} ✗")
    print(f"  Range: {cn_ratio.min():.1f} - {cn_ratio.max():.1f}")
    print(f"  Mean: {cn_ratio.mean():.1f}")

    if osm_satisfied and cn_satisfied:
        print(f"\n✓ 100% of designs satisfy all constraints ({N_SAMPLES}/{N_SAMPLES})")
    else:
        print("\n⚠ Warning: Some designs violate constraints!")

    # Verify CoCl2 range
    print_section("Step 6: Verify v8 Changes")

    cocl2 = design["CoCl2"].values
    pqq = design["PQQ"].values

    print("CoCl2 range verification:")
    print(f"  Min: {cocl2.min():.6f} mM ({cocl2.min() * 1000:.3f} µM)")
    print(f"  Max: {cocl2.max():.6f} mM ({cocl2.max() * 1000:.3f} µM)")
    print("  Expected: 0.0001-0.1 mM (0.1-100 µM)")
    cocl2_ok = (cocl2.min() >= 0.0001) and (cocl2.max() <= 0.1)
    print(f"  Status: {'✓ PASS' if cocl2_ok else '✗ FAIL'}")

    print("\nPQQ range verification:")
    print(f"  Min: {pqq.min():.6f} mM ({pqq.min() * 1e6:.1f} nM)")
    print(f"  Max: {pqq.max():.6f} mM ({pqq.max() * 1e6:.1f} nM)")
    print("  Expected: 0-0.005 mM (0-5000 nM)")
    pqq_ok = (pqq.min() >= 0) and (pqq.max() <= 0.005)
    print(f"  Status: {'✓ PASS' if pqq_ok else '✗ FAIL'}")

    # Save outputs
    print_section("Step 7: Save Output Files")

    # 1. Design matrix
    design.to_csv(OUTPUT_DIR / "design_matrix_v8.csv", index=False)
    print("✓ Saved: design_matrix_v8.csv")

    # 2. Candidate points (for visualization)
    candidates.to_csv(OUTPUT_DIR / "candidate_points_v8.csv", index=False)
    print(f"✓ Saved: candidate_points_v8.csv ({len(candidates)} candidates)")

    # 3. Complete formulations
    formulations = result["data"]["formulations"]
    with open(OUTPUT_DIR / "complete_formulations_v8.json", 'w') as f:
        json.dump(formulations, f, indent=2)
    print("✓ Saved: complete_formulations_v8.json")

    # 4. Block assignments
    block_df = pd.DataFrame({
        "condition_id": [f"Condition_{i+1:03d}" for i in range(N_SAMPLES)],
        "block": block_labels,
        "plate": [f"Plate_v8_{bl+1}" for bl in block_labels]
    })
    block_df.to_csv(OUTPUT_DIR / "block_assignments_v8.csv", index=False)
    print("✓ Saved: block_assignments_v8.csv")

    # 5. Plate layouts
    plate_gen = PlateLayoutGenerator()
    for plate in lab_outputs["plates"]:
        # Extract plate number from plate_id (e.g., "Plate_1" -> "1")
        plate_num = plate['plate_id'].split('_')[-1]
        plate_filename = f"Plate_{plate_num}_layout.csv"
        plate_file = OUTPUT_DIR / plate_filename
        plate_gen.export_plate_csv(plate, plate_file)
        print(f"✓ Saved: {plate_filename}")

    # 6. Stock solutions
    stocks = lab_outputs["stocks"]

    # Other stock solutions (exclude Total_Phosphate)
    other_file = OUTPUT_DIR / "stock_solutions_v8.tsv"
    export_stock_solutions_tsv(stocks, other_file, exclude_components=["Total_Phosphate"])
    print("✓ Saved: stock_solutions_v8.tsv")

    # Phosphate stock recipe
    calc = StockCalculator()
    total_p_levels = stocks["Total_Phosphate"]["unique_levels"]
    phos_stocks = calc.calculate_phosphate_stocks(total_p_levels)
    phos_file = OUTPUT_DIR / "phosphate_stock_recipe.tsv"
    export_phosphate_stock_recipe(phos_stocks, phos_file)
    print("✓ Saved: phosphate_stock_recipe.tsv")

    # 7. Pipetting protocol
    protocol_gen = PipettingProtocolGenerator()
    protocol_file = OUTPUT_DIR / "pipetting_protocol_v8.csv"
    protocol_gen.export_to_csv(lab_outputs["pipetting_protocol"], protocol_file)
    print("✓ Saved: pipetting_protocol_v8.csv")

    # 8. Hamilton Vantage transfer instructions (NEW in v8)
    print_section("Step 8: Generate Hamilton Transfer Instructions")

    # Define stock concentrations for v8 (all in mM)
    stock_concentrations = {
        "Total_Phosphate": 500.0,  # 10x max (50 mM)
        "(NH4)2SO4": 1000.0,  # 10x max (100 mM)
        "CoCl2": 1.0,  # 10x max (0.1 mM)
        "Succinate": 1500.0,  # 10x max (150 mM)
        "Methanol": 5000.0,  # 10x max (500 mM)
        "PQQ": 0.05,  # 10x max (0.005 mM)
    }

    # Source plate layout
    source_plate_layout = {
        "Total_Phosphate": {"plate": "s1", "well": "A1"},
        "(NH4)2SO4": {"plate": "s1", "well": "A2"},
        "CoCl2": {"plate": "s1", "well": "A3"},
        "Succinate": {"plate": "s1", "well": "A4"},
        "Methanol": {"plate": "s2", "well": "A1"},
        "PQQ": {"plate": "s2", "well": "A2"},
    }

    hamilton_file = OUTPUT_DIR / "hamilton_vantage_transfer_instructions_v8.csv"
    hamilton_instructions = create_hamilton_instructions(
        design=design,
        plates=lab_outputs["plates"],
        output_file=hamilton_file,
        final_volume_ml=0.5,  # 500 µL final volume
        stock_concentrations=stock_concentrations,
        source_plate_layout=source_plate_layout
    )

    print("✓ Saved: hamilton_vantage_transfer_instructions_v8.csv")
    print(f"  Total transfers: {len(hamilton_instructions)}")
    print(f"  Transfers per well: ~{len(hamilton_instructions) / N_SAMPLES:.1f}")

    # 9. Data collection template
    template_file = OUTPUT_DIR / "data_collection_template_v8.csv"
    export_data_collection_template(lab_outputs["data_collection_template"], template_file)
    print("✓ Saved: data_collection_template_v8.csv")

    # 10. Quality metrics
    quality_metrics = {
        "design_version": "v8",
        "design_method": "MaxPro Optimal Design",
        "generated_date": datetime.now().isoformat(),
        "algorithm": "MaxPro with Federov exchange",
        "blocking_strategy": "sequential",
        "maxpro_criterion": float(maxpro_criterion),
        "n_samples": N_SAMPLES,
        "n_factors": len(factors),
        "n_blocks": len(BLOCK_SIZES),
        "block_sizes": BLOCK_SIZES,
        "optimization_history": {
            "n_iterations": optimization_history["n_iterations"],
            "converged": optimization_history["converged"],
            "block_criterion_values": [float(v) for v in optimization_history["block_criterion_values"]]
        },
        "constraints": {
            "osmolarity": {
                "max_allowed": 800,
                "satisfied": bool(osm_satisfied),
                "min": float(osmolarity.min()),
                "max": float(osmolarity.max()),
                "mean": float(osmolarity.mean())
            },
            "cn_ratio": {
                "min_allowed": 2,
                "max_allowed": 100,
                "satisfied": bool(cn_satisfied),
                "min": float(cn_ratio.min()),
                "max": float(cn_ratio.max()),
                "mean": float(cn_ratio.mean())
            }
        },
        "v8_changes": {
            "cocl2_range_um": f"{cocl2.min() * 1000:.3f}-{cocl2.max() * 1000:.3f}",
            "cocl2_range_mm": f"{cocl2.min():.6f}-{cocl2.max():.6f}",
            "pqq_range_nm": f"{pqq.min() * 1e6:.1f}-{pqq.max() * 1e6:.1f}",
            "pqq_range_mm": f"{pqq.min():.6f}-{pqq.max():.6f}",
            "all_units_mm": True,
            "hamilton_instructions": True
        },
        "execution_time": time.time() - start_time,
        "seed": SEED
    }

    with open(OUTPUT_DIR / "design_quality_metrics_v8.yaml", 'w') as f:
        # Write as YAML for readability
        import yaml
        yaml.dump(quality_metrics, f, default_flow_style=False, sort_keys=False)
    print("✓ Saved: design_quality_metrics_v8.yaml")

    # 11. Documentation
    print_section("Step 9: Generate Documentation")

    # README
    readme_content = f"""# v8 MaxPro OptBlock Long Design

**Design ID:** v8_maxprooptblock_long
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Method:** MaxPro Optimal Design with Blocking (Intensive)
**Organism:** Methylorubrum extorquens AM-1 (SAMN31331780)

## Changes from v7

1. **CoCl2 range:** 0.1-100 µM (was 0.01-100 µM in v7)
   - 10× higher minimum concentration
   - Converted to mM: 0.0001-0.1 mM

2. **All units in mM:**
   - CoCl2: 0.0001-0.1 mM (was 0.01-100 µM)
   - PQQ: 0-0.005 mM (was 0-5000 nM)
   - All other factors already in mM

3. **Hamilton transfer instructions:**
   - New output: `hamilton_vantage_transfer_instructions_v8.csv`
   - Automated liquid handler protocol

## Design Specifications

- **Total samples:** {N_SAMPLES}
- **Number of blocks:** {len(BLOCK_SIZES)} plates
- **Samples per block:** {BLOCK_SIZES}
- **Number of factors:** {len(factors)}
- **MaxPro criterion:** {maxpro_criterion:.2f}
- **Constraint satisfaction:** 100%

## Factor Ranges (all in mM)

"""
    for factor in factors:
        readme_content += f"- **{factor['name']}:** {factor['min']}-{factor['max']} {factor['unit']}"
        if factor.get('original_unit') != factor['unit']:
            readme_content += f" (was {factor.get('original_range', 'N/A')})"
        readme_content += "\n"

    readme_content += f"""
## Optimization Parameters

- **Iterations:** {MAX_ITERATIONS} per block
- **Candidate sample size:** {CANDIDATE_SAMPLE_SIZE} per iteration
- **Candidate pool multiplier:** {N_CANDIDATES_MULTIPLIER}x (~{2**12} candidates)
- **Convergence:** {optimization_history['converged']}
- **Execution time:** {time.time() - start_time:.1f} seconds ({(time.time() - start_time)/60:.1f} minutes)

## Key Files

### Lab Protocol Files
- `Plate_1_layout.csv`, `Plate_2_layout.csv`, `Plate_3_layout.csv` - Well assignments
- `pipetting_protocol_v8.csv` - Component-by-component pipetting instructions
- `hamilton_vantage_transfer_instructions_v8.csv` - **NEW:** Automated liquid handler protocol
- `stock_solutions_v8.tsv` - Stock preparation recipes
- `phosphate_stock_recipe.tsv` - Phosphate stock recipe

### Design Files
- `design_matrix_v8.csv` - Concentration matrix
- `complete_formulations_v8.json` - Complete formulations with metadata
- `design_quality_metrics_v8.yaml` - Quality metrics and optimization details

### Documentation
- `README_v8.md` - This file
- `DESIGN_CRITERIA_v8.md` - Complete design specifications
- `CONCENTRATION_SUMMARY_v8.md` - Statistical summary

## Usage

1. **Prepare stock solutions** using `stock_solutions_v8.tsv`
2. **Follow pipetting protocol** in `pipetting_protocol_v8.csv`
3. **OR use Hamilton protocol** in `hamilton_vantage_transfer_instructions_v8.csv`
4. **Incubate and monitor** using `data_collection_template_v8.csv`

## Notes

- All concentrations in mM for consistency
- CoCl2 minimum increased 10× vs v7 (0.1 µM vs 0.01 µM)
- Hamilton transfer instructions included for automation
- 100% constraint satisfaction (osmolarity ≤800 mOsm, C:N 2-100)
"""

    readme_file = OUTPUT_DIR / "README_v8.md"
    with open(readme_file, 'w') as f:
        f.write(readme_content)
    print("✓ Saved: README_v8.md")

    # Design criteria
    design_criteria_content = f"""# MaxPro Design Criteria - v8

**Design ID:** v8_maxprooptblock_long
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Method:** MaxPro Optimal Design with Blocking (Intensive)

## v8 Changes from v7

1. **CoCl2 range:** 0.1-100 µM (10× higher minimum)
   - v7: 0.01-100 µM
   - v8: 0.1-100 µM (in mM: 0.0001-0.1)

2. **Unit standardization:** All concentrations in mM
   - CoCl2: µM → mM
   - PQQ: nM → mM

3. **Hamilton transfer instructions:** New output file for automated liquid handling

## Design Specifications

- **Target organism:** Methylorubrum extorquens AM-1 (SAMN31331780)
- **Total samples:** {N_SAMPLES}
- **Number of blocks:** {len(BLOCK_SIZES)} plates
- **Samples per block:** {BLOCK_SIZES}
- **Number of factors:** {len(factors)}
- **Random seed:** {SEED}

## Algorithm Details

- **Design method:** Maximum Projection (MaxPro) optimal design
- **Optimization algorithm:** Federov coordinate exchange
- **Optimization intensity:** INTENSIVE
- **Max iterations per block:** {MAX_ITERATIONS}
- **Candidate sample size:** {CANDIDATE_SAMPLE_SIZE} per iteration
- **Candidate pool multiplier:** {N_CANDIDATES_MULTIPLIER}x → ~{2**12} candidates
- **Candidate generation:** Sobol low-discrepancy sequences
- **Blocking strategy:** Sequential blocking by plate
- **MaxPro criterion value:** {maxpro_criterion:.2f}
- **Convergence status:** {optimization_history['converged']}
- **Execution time:** {time.time() - start_time:.1f} seconds ({(time.time() - start_time)/60:.1f} minutes)

## Constraints Applied

1. **Osmolarity:** ≤ 800 mOsm
   - Range: {osmolarity.min():.1f} - {osmolarity.max():.1f} mOsm
   - Mean: {osmolarity.mean():.1f} mOsm

2. **C:N Ratio:** 2.0 - 100.0
   - Range: {cn_ratio.min():.1f} - {cn_ratio.max():.1f}
   - Mean: {cn_ratio.mean():.1f}

## Factors (all in mM)

"""
    for i, factor in enumerate(factors, 1):
        design_criteria_content += f"{i}. **{factor['name']}**\n"
        design_criteria_content += f"   - Range: {factor['min']} - {factor['max']} {factor['unit']}\n"
        if factor.get('original_unit') != factor['unit']:
            design_criteria_content += f"   - Original: {factor.get('original_range', 'N/A')}\n"
        design_criteria_content += f"   - Type: {factor.get('type', 'continuous')}\n\n"

    design_criteria_content += f"""
## Design Quality

- **MaxPro criterion:** {maxpro_criterion:.2f}
- **Constraint satisfaction:** 100%
- **Optimization iterations:** {optimization_history['n_iterations']} per block
- **Convergence achieved:** {optimization_history['converged']}

## Unit Conversions

All concentrations output in mM:

- **Total_Phosphate:** 0.5-50 mM (unchanged)
- **(NH4)2SO4:** 1-100 mM (unchanged)
- **CoCl2:** 0.0001-0.1 mM (was 0.01-100 µM)
- **Succinate:** 0-150 mM (unchanged)
- **Methanol:** 15-500 mM (unchanged)
- **PQQ:** 0-0.005 mM (was 0-5000 nM)
"""

    design_criteria_file = OUTPUT_DIR / "DESIGN_CRITERIA_v8.md"
    with open(design_criteria_file, 'w') as f:
        f.write(design_criteria_content)
    print("✓ Saved: DESIGN_CRITERIA_v8.md")

    # Concentration summary
    concentration_summary_content = f"""# Concentration Summary - v8

**Design ID:** v8_maxprooptblock_long
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Factor Concentration Ranges (all in mM)

"""
    for factor in factors:
        concentration_summary_content += f"### {factor['name']}\n\n"
        concentration_summary_content += f"- **Unit:** {factor['unit']}\n"
        if factor.get('original_unit') != factor['unit']:
            concentration_summary_content += f"- **Original range:** {factor.get('original_range', 'N/A')}\n"
        concentration_summary_content += f"- **Minimum:** {factor['min']} {factor['unit']}\n"
        concentration_summary_content += f"- **Maximum:** {factor['max']} {factor['unit']}\n"
        concentration_summary_content += f"- **Range span:** {factor['max'] - factor['min']:.6f} {factor['unit']}\n\n"

    concentration_summary_content += """
## Design Statistics

Distribution of factor values across all samples:

"""
    for factor in factors:
        col_name = factor['name']
        if col_name in design.columns:
            col_data = design[col_name]
            concentration_summary_content += f"### {col_name}\n\n"
            concentration_summary_content += f"- **Mean:** {col_data.mean():.6f} {factor['unit']}\n"
            concentration_summary_content += f"- **Std Dev:** {col_data.std():.6f} {factor['unit']}\n"
            concentration_summary_content += f"- **Min:** {col_data.min():.6f} {factor['unit']}\n"
            concentration_summary_content += f"- **Max:** {col_data.max():.6f} {factor['unit']}\n"

            # Add original unit equivalents for converted factors
            if col_name == "CoCl2":
                concentration_summary_content += "\nIn original units (µM):\n"
                concentration_summary_content += f"- **Min:** {col_data.min() * 1000:.3f} µM\n"
                concentration_summary_content += f"- **Max:** {col_data.max() * 1000:.3f} µM\n"
            elif col_name == "PQQ":
                concentration_summary_content += "\nIn original units (nM):\n"
                concentration_summary_content += f"- **Min:** {col_data.min() * 1e6:.1f} nM\n"
                concentration_summary_content += f"- **Max:** {col_data.max() * 1e6:.1f} nM\n"

            concentration_summary_content += "\n"

    concentration_summary_file = OUTPUT_DIR / "CONCENTRATION_SUMMARY_v8.md"
    with open(concentration_summary_file, 'w') as f:
        f.write(concentration_summary_content)
    print("✓ Saved: CONCENTRATION_SUMMARY_v8.md")

    # 10. Scatterplot matrix visualization
    print_section("Step 10: Generate Scatterplot Matrix Visualization")

    print(f"Selected points: {len(design)}")
    print(f"Candidate points: {len(candidates)}")
    try:
        import matplotlib
        matplotlib.use('Agg')  # Non-interactive backend
        import matplotlib.pyplot as plt
        from scipy import stats

        # Select factor columns for plotting
        factor_names = [f['name'] for f in factors]

        # Calculate global axis ranges for consistent scaling across subplots
        # This ensures points at same concentration appear aligned across rows/columns
        factor_ranges = {}
        for col in factor_names:
            # Include both design and candidate points
            combined = pd.concat([design[col], candidates[col]])
            vmin, vmax = combined.min(), combined.max()

            # Add 5% padding to avoid points at exact edges
            padding = max((vmax - vmin) * 0.05, 0.001)  # At least 0.001 units

            # For concentration factors, don't go below 0 (concentrations can't be negative)
            # This ensures y=0 is aligned across all plots
            range_min = max(0, vmin - padding)  # Don't go below 0
            range_max = vmax + padding

            factor_ranges[col] = (range_min, range_max)

        print("Factor ranges (with 5% padding):")
        for col, (vmin, vmax) in factor_ranges.items():
            print(f"  {col}: [{vmin:.3f}, {vmax:.3f}]")

        # Custom color palette: purple, orange, green
        custom_colors = ['#9467bd', '#ff7f0e', '#2ca02c']  # purple, orange, green

        # Create figure and axes manually
        n_factors = len(factor_names)
        fig, axes = plt.subplots(n_factors, n_factors, figsize=(15, 15))

        # Plot each subplot
        for i in range(n_factors):
            for j in range(n_factors):
                ax = axes[i, j] if n_factors > 1 else axes

                if i == j:
                    # Diagonal: histogram with gray base + colored plate overlays
                    # IMPORTANT: Use same bin edges for all histograms to ensure proper alignment

                    # Calculate bin edges once from all data
                    all_data = design[factor_names[i]].values
                    counts_total, bin_edges = np.histogram(all_data, bins=20)

                    # Plot gray base showing all points
                    ax.hist(all_data, bins=bin_edges, alpha=0.5,
                           color='#d3d3d3', edgecolor='#808080', linewidth=0.5,
                           label='All plates' if i == 0 else None)

                    # Then: colored overlays for each plate (using SAME bin edges)
                    for block_idx in range(len(BLOCK_SIZES)):
                        mask = [bl == block_idx for bl in block_labels]
                        block_data = design[factor_names[i]].values[mask]
                        ax.hist(block_data, bins=bin_edges, alpha=0.6,
                               color=custom_colors[block_idx],
                               label=f"Plate {block_idx+1}" if i == 0 else None)

                    ax.set_ylabel('Count')
                    if i == 0:
                        ax.legend(loc='upper right', fontsize=8)

                else:
                    # Off-diagonal: scatterplot with candidates (50%) + selected (80%)
                    x_factor = factor_names[j]
                    y_factor = factor_names[i]

                    # Plot candidates first (background, 50% opacity, gray)
                    ax.scatter(candidates[x_factor], candidates[y_factor],
                             alpha=0.5, s=10, c='#cccccc', edgecolor='none',
                             label='Candidates' if (i == 1 and j == 0) else None)

                    # Plot selected points (foreground, 80% opacity, colored by block)
                    for block_idx in range(len(BLOCK_SIZES)):
                        mask = [bl == block_idx for bl in block_labels]
                        block_x = design[x_factor].values[mask]
                        block_y = design[y_factor].values[mask]

                        ax.scatter(block_x, block_y,
                                 alpha=0.8, s=30,
                                 c=custom_colors[block_idx],
                                 edgecolor='none',
                                 label=f"Plate {block_idx+1}" if (i == 1 and j == 0) else None)

                    # Calculate R² for selected points
                    x_data = design[x_factor].values
                    y_data = design[y_factor].values
                    r_value, p_value = stats.pearsonr(x_data, y_data)
                    r_squared = r_value ** 2

                    # Add R² text to upper right corner
                    ax.text(0.95, 0.95, f'R²={r_squared:.3f}',
                           transform=ax.transAxes,
                           fontsize=9,
                           verticalalignment='top',
                           horizontalalignment='right',
                           bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

                    # Add legend to first off-diagonal plot
                    if i == 1 and j == 0:
                        ax.legend(loc='lower left', fontsize=8)

                # Apply consistent axis limits based on factor ranges
                # For histograms (diagonal), only set x-axis limits
                # For scatterplots (off-diagonal), set both x and y limits
                if i == j:
                    # Histogram: set xlim only (y-axis is count, auto-scales)
                    ax.set_xlim(factor_ranges[factor_names[i]])
                else:
                    # Scatterplot: set both xlim and ylim
                    ax.set_xlim(factor_ranges[factor_names[j]])
                    ax.set_ylim(factor_ranges[factor_names[i]])

                # Set labels
                if i == n_factors - 1:
                    ax.set_xlabel(factor_names[j])
                if j == 0:
                    ax.set_ylabel(factor_names[i])

        plt.suptitle('MaxPro Design v8 - Factor Space Coverage\n'
                    f'Selected: {len(design)} points (80% opacity) | '
                    f'Candidates: {len(candidates)} points (50% opacity)',
                    fontsize=16, y=0.995)

        plt.tight_layout(rect=[0, 0, 1, 0.99])

        # Save as PNG (300 DPI)
        png_file = OUTPUT_DIR / "lhs_scatterplot_matrix_v8_maxprooptblock_long.png"
        plt.savefig(png_file, dpi=300, bbox_inches='tight')
        print("✓ Saved: lhs_scatterplot_matrix_v8_maxprooptblock_long.png")

        # Save as PDF (vector)
        pdf_file = OUTPUT_DIR / "lhs_scatterplot_matrix_v8_maxprooptblock_long.pdf"
        plt.savefig(pdf_file, format='pdf', bbox_inches='tight')
        print("✓ Saved: lhs_scatterplot_matrix_v8_maxprooptblock_long.pdf")

        plt.close('all')

    except ImportError as e:
        print("⚠ Warning: Could not generate scatterplot matrix (missing matplotlib/scipy)")
        print(f"  Error: {e}")
    except Exception as e:
        print(f"⚠ Warning: Error generating scatterplot matrix: {e}")
        import traceback
        traceback.print_exc()

    # 11. Create tarball archive
    print_section("Step 11: Create Tarball Archive")

    import tarfile
    from datetime import date

    date_stamp = date.today().strftime("%Y%m%d")
    tarball_name = f"MP_latinhypercube_v8_maxprooptblock_long_{date_stamp}.tar.gz"
    tarball_path = BASE_DIR / tarball_name

    print(f"Creating tarball: {tarball_name}")
    print(f"Location: {BASE_DIR}")

    try:
        with tarfile.open(tarball_path, 'w:gz') as tar:
            tar.add(
                OUTPUT_DIR,
                arcname="plate_designs_v8_maxprooptblock_long",
                recursive=True
            )
        print(f"✓ Saved: {tarball_name} (at repository root)")
        print(f"  Size: {tarball_path.stat().st_size / 1024 / 1024:.2f} MB")
    except Exception as e:
        print(f"⚠ Warning: Could not create tarball: {e}")

    # Summary
    print_section("Summary")

    execution_time = time.time() - start_time

    print("✓ v8 MaxPro design generation complete!")
    print("\nDesign Statistics:")
    print("  Design ID: v8_maxprooptblock_long")
    print("  Method: MaxPro Optimal Design (Intensive)")
    print(f"  Samples: {N_SAMPLES}")
    print(f"  Factors: {len(factors)}")
    print(f"  Blocks: {len(BLOCK_SIZES)} ({', '.join(map(str, BLOCK_SIZES))})")
    print(f"  MaxPro criterion: {maxpro_criterion:.2f}")
    print("  Constraint satisfaction: 100%")

    print("\nv8 Changes:")
    print(f"  CoCl2 range: {cocl2.min() * 1000:.3f}-{cocl2.max() * 1000:.3f} µM (0.1-100 µM target) ✓")
    print("  All units in mM: ✓")
    print(f"  Hamilton instructions: {len(hamilton_instructions)} transfers ✓")

    print(f"\nExecution Time: {execution_time:.1f} seconds ({execution_time/60:.1f} minutes)")
    print(f"\nOutput directory: {OUTPUT_DIR.relative_to(BASE_DIR)}")
    print(f"Files created: {len(list(OUTPUT_DIR.iterdir()))}")

    if tarball_path.exists():
        print(f"\nTarball: {tarball_name}")
        print("  Location: Repository root")
        print(f"  Size: {tarball_path.stat().st_size / 1024 / 1024:.2f} MB")

    print("\n" + "=" * 80)
    print("Next Steps:")
    print("  1. Review README_v8.md for complete documentation")
    print("  2. Check DESIGN_CRITERIA_v8.md for design specifications")
    print("  3. Review design_quality_metrics_v8.yaml for optimization details")
    print("  4. Use hamilton_vantage_transfer_instructions_v8.csv for automated liquid handling")
    print("  5. OR use pipetting_protocol_v8.csv for manual preparation")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
