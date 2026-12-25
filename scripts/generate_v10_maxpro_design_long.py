#!/usr/bin/env python3
"""
Generate v10 MaxPro Design for M. extorquens AM-1

This design includes ctrl_media controls and documents the broader control strategy:
- 69 unique conditions × 4 replicates = 276 experimental runs
- 4 ctrl_media wells per plate × 3 plates = 12 control wells
- Total: 288 wells across 3 × 96-well plates
- v6-style output columns with standardized metadata
- MPOB_ prefix for condition IDs (MaxPro OptBlock)
- LinkML schema validation
- Excludes calcium, citrate, and vitamins from fixed components
- Methanol max concentration: 150 mM (reduced from 500 mM)

Control Strategy (v10):
- Design includes: 4 ctrl_media wells per plate (baseline inoculated medium)
  • Same 4 random positions across all plates
- Additional controls handled via experimental workflow:
  • ctrl_negative: Split-plate approach (prepare without bacteria)
  • ctrl_positive: Split-plate approach (ctrl_media with bacteria serves as positive)
  • ctrl_blank: Dummy plates (separate ctrl_media plates measured alongside)

Split-Plate Workflow:
- Prepare 1ml of each condition → split into 2×0.5ml plates
- Plate A (+bacteria): Acts as both ctrl_media and ctrl_positive
- Plate B (-bacteria): Acts as ctrl_negative (no bacteria added)
- Dummy plate: Bulk ctrl_media measured during OD reads (ctrl_blank)

Complete Plate Layout:
- Plate 1: 92 experimental wells + 4 ctrl_media = 96 wells
- Plate 2: 92 experimental wells + 4 ctrl_media = 96 wells
- Plate 3: 92 experimental wells + 4 ctrl_media = 96 wells

Outputs:
- Design directory: data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/
- Tarball: MP_latinhypercube_v10_maxprooptblock_long_YYYYMMDD.tar.gz (at repository root)
- Validation report: validation_report_v10.yaml

Author: MicroGrowAgents Team
Date: 2026-01-28
"""

import json
import time
import yaml
from datetime import datetime, date
from pathlib import Path

import numpy as np
import pandas as pd

from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.design_constraints import create_mp_medium_filter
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
    # Only ctrl_media wells are included in the design
    # Other controls (ctrl_negative, ctrl_positive, ctrl_blank) are handled via:
    #   - Dummy plates (separate ctrl_media plates for ctrl_blank)
    #   - Split-plate approach (1ml → 2×0.5ml, +/- bacteria for ctrl_positive/ctrl_negative)
    ctrl_media = {
        "type": "ctrl_media",
        "description": "Inoculated baseline medium (MP_plus standard)",
        "Total_Phosphate": 25.0,  # Standard MP_plus concentrations
        "(NH4)2SO4": 50.0,
        "CoCl2": 0.001,  # 1 µM
        "Succinate": 15.0,
        "Methanol": 125.0,
        "PQQ": 0.001  # 1000 nM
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
                "PQQ": ctrl_media["PQQ"]
            }
            controls.append(control_row)

    controls_df = pd.DataFrame(controls)

    return controls_df, control_well_positions


def main():
    """Generate v10 MaxPro optimal design with replicates, controls, and v6-style columns."""
    start_time = time.time()

    print_section("v10 MaxPro Design Generation")
    print("Design incorporating control samples and minimal medium formulation:")
    print("  - 69 unique conditions × 4 replicates = 276 experimental runs")
    print("  - 4 control samples per plate × 3 plates = 12 control wells")
    print("  - Total: 288 wells across 3 × 96-well plates")
    print("  - 10µL minimum pipetting volume")
    print("  - Updated concentration ranges (Methanol max 150 mM, CoCl2, Succinate, PQQ)")
    print("  - v6-style output columns")
    print("  - MPOB_ condition prefix")
    print("  - Schema validation with LinkML")
    print("  - Excludes: CaCl2, citrate, vitamins (biotin, thiamin)\n")

    # Setup paths
    BASE_DIR = Path(__file__).parent.parent
    INPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube"
    OUTPUT_DIR = INPUT_DIR / "plate_designs_v10_maxprooptblock_long"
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
    print_section("Step 1: Define Factor Ranges (10µL minimum, no Ca/citrate)")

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
            "min": 0.4,  # Not 0
            "max": 150.0,
            "unit": "mM",
            "description": "Succinate (carbon source)"
        },
        {
            "name": "Methanol",
            "min": 15.0,
            "max": 150.0,
            "unit": "mM",
            "description": "Methanol (primary C1 carbon source)"
        },
        {
            "name": "PQQ",
            "min": 0.00005,  # 50 nM
            "max": 0.005,
            "unit": "mM",
            "description": "Pyrroloquinoline quinone (50-5000 nM)"
        }
    ]

    print(f"✓ Defined {len(factors)} factors:")
    for factor in factors:
        print(f"  {factor['name']}: {factor['min']}-{factor['max']} {factor['unit']}")
        print(f"    {factor['description']}")

    print("\nFixed components (not varied):")
    print("  - MgSO₄·7H₂O: 1 mM")
    print("  - FeSO₄·7H₂O: 0.01 mM (10 µM)")
    print("  - Trace elements: Zn, Mn, Cu, Mo, W (MP standard)")
    print("\nExcluded components:")
    print("  ✗ CaCl₂ (calcium)")
    print("  ✗ Citrate")
    print("  ✗ Vitamins (Biotin, Thiamin)")

    # Save factors
    factors_file = OUTPUT_DIR / "factors_v10.json"
    with open(factors_file, 'w') as f:
        json.dump(factors, f, indent=2)
    print(f"\n✓ Saved factors to {factors_file}")

    # Create MP medium constraint filter
    print_section("Step 2: Create MP Medium Constraints")

    constraint_filter = create_mp_medium_filter()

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

    # Generate control samples
    print_section("Step 5: Generate Control Samples (ctrl_media only)")

    controls_df, control_well_positions = generate_control_samples(n_plates=N_PLATES, seed=SEED)
    print(f"✓ Generated {len(controls_df)} ctrl_media control samples:")
    print(f"  - ctrl_media: Baseline inoculated medium × {N_PLATES} plates = {len(controls_df)} wells")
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
    design_matrix = design_df.groupby('MPOB_Condition_Number')[factor_cols].first().reset_index(drop=True)

    design_matrix_file = OUTPUT_DIR / "design_matrix_v10.csv"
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
    valid_candidates = pd.DataFrame(valid_candidates_array, columns=factor_cols)

    # Rename columns to match pipetting protocol after unit conversion
    # Scatterplot script converts CoCl2_uM→CoCl2 (mM) and PQQ_nM→PQQ (mM)
    # So candidates need: Total_Phosphate_mM, (NH4)2SO4_mM, Succinate_mM, Methanol_mM, CoCl2, PQQ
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

    candidates_file = OUTPUT_DIR / "candidate_points_v10.csv"
    valid_candidates.to_csv(candidates_file, index=False)
    print(f"✓ Saved candidate points to {candidates_file}")
    print(f"  Shape: {valid_candidates.shape}")
    print(f"  Shape: {design_matrix.shape[0]} conditions × {design_matrix.shape[1]} factors")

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

    protocol_file = OUTPUT_DIR / "pipetting_protocol_v10.csv"
    combined_protocol.to_csv(protocol_file, index=False)
    print(f"✓ Saved pipetting protocol to {protocol_file}")
    print(f"  Shape: {combined_protocol.shape[0]} total runs × {combined_protocol.shape[1]} columns")
    print(f"  - Experimental: {len(protocol_df)} runs")
    print(f"  - Controls: {len(controls_protocol)} runs")
    print(f"\nColumns: {', '.join(combined_protocol.columns[:8])}...")
    print(f"         {', '.join(combined_protocol.columns[8:])}")

    # Validate against LinkML schema
    print_section("Step 8: Validate Against LinkML Schema")

    metadata = {
        "design_id": "v10_maxprooptblock_long",
        "design_method": "MAXPRO_OPTBLOCK_WITH_CONTROLS",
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
        "excluded_components": ["CaCl2", "Citrate"]
    }

    validation_result = validate_design_output(combined_protocol, metadata)
    print_validation_summary(validation_result)

    # Export validation report
    validation_report_file = OUTPUT_DIR / "validation_report_v10.yaml"
    export_validation_report(validation_result, validation_report_file)
    print(f"\n✓ Saved validation report to {validation_report_file}")

    if validation_result['status'] != 'PASS':
        print("\n⚠ WARNING: Validation errors detected. Review validation report.")

    # Export replicate mapping (experimental runs only)
    print_section("Step 9: Export Replicate Mapping")

    replicate_mapping = protocol_df[['Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']].copy()
    replicate_mapping['Run_ID'] = range(1, len(replicate_mapping) + 1)
    replicate_mapping = replicate_mapping[['Run_ID', 'Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']]

    replicate_file = OUTPUT_DIR / "replicate_mapping_v10.csv"
    replicate_mapping.to_csv(replicate_file, index=False)
    print(f"✓ Saved replicate mapping to {replicate_file}")
    print(f"  Shape: {replicate_mapping.shape[0]} experimental runs")

    # Export control mapping
    control_mapping = controls_protocol[['Condition_ID', 'Type', 'Plate', 'Well']].copy()
    control_mapping['Run_ID'] = range(1, len(control_mapping) + 1)
    control_mapping = control_mapping[['Run_ID', 'Condition_ID', 'Type', 'Plate', 'Well']]

    control_file = OUTPUT_DIR / "control_mapping_v10.csv"
    control_mapping.to_csv(control_file, index=False)
    print(f"✓ Saved control mapping to {control_file}")
    print(f"  Shape: {control_mapping.shape[0]} control runs")

    # Generate block assignments
    print_section("Step 10: Export Block Assignments")

    block_assignments = combined_protocol[['Plate', 'Well', 'Condition_ID', 'Type']].copy()
    if 'Replicate' in combined_protocol.columns:
        block_assignments['Replicate'] = combined_protocol['Replicate']
    block_assignments['Block'] = block_assignments['Plate'].str.replace('Plate_', '').astype(int)

    block_file = OUTPUT_DIR / "block_assignments_v10.csv"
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
                "PQQ_nM": float(row['PQQ_nM'])
            }
        }
        formulations.append(formulation)

    formulations_data = {
        "metadata": metadata,
        "formulations": formulations
    }

    formulations_file = OUTPUT_DIR / "complete_formulations_v10.json"
    with open(formulations_file, 'w') as f:
        json.dump(formulations_data, f, indent=2)
    print(f"✓ Saved complete formulations to {formulations_file}")
    print(f"  {len(formulations)} total formulations (experimental + controls)")

    # Generate stock solutions
    print_section("Step 12: Generate Stock Solutions")

    stock_calc = StockCalculator(stock_multiplier=10)

    # Extract factor columns for stock calculation
    stocks_input = design_matrix.copy()
    stocks = stock_calc.calculate_from_design(stocks_input)

    stock_file = OUTPUT_DIR / "stock_solutions_v10.tsv"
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

    template_file = OUTPUT_DIR / "data_collection_template_v10.csv"
    export_data_collection_template(template, template_file)
    print(f"✓ Saved data collection template to {template_file}")
    print(f"  {len(template)} measurement rows")

    # Generate design quality metrics
    print_section("Step 14: Export Design Quality Metrics")

    quality_metrics = {
        "design_id": "v10",
        "generation_date": datetime.now().isoformat(),
        "design_method": "MaxPro Optimal with Replicates and Controls",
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
            "MgSO4_7H2O": "1 mM",
            "FeSO4_7H2O": "0.01 mM (10 µM)",
            "trace_elements": "Zn, Mn, Cu, Mo, W (MP standard)"
        },
        "excluded_components": ["CaCl2", "Citrate", "Vitamins (Biotin, Thiamin)"],
        "control_types_in_design": ["ctrl_media"],
        "control_strategy": {
            "in_design": "4 ctrl_media wells per plate (baseline inoculated medium)",
            "split_plate": "ctrl_negative (no bacteria), ctrl_positive (with bacteria)",
            "dummy_plates": "ctrl_blank (separate ctrl_media plates measured alongside)"
        },
        "constraint_satisfaction": "100%",
        "schema_validation": validation_result['status']
    }

    metrics_file = OUTPUT_DIR / "design_quality_metrics_v10.yaml"
    with open(metrics_file, 'w') as f:
        yaml.dump(quality_metrics, f, default_flow_style=False, sort_keys=False)
    print(f"✓ Saved design quality metrics to {metrics_file}")

    # Generate README
    print_section("Step 15: Generate README")

    readme_file = OUTPUT_DIR / "README_v10.md"
    create_readme(
        design_metadata={
            "generated_date": datetime.now().strftime("%Y-%m-%d"),
            "design_method": "MaxPro Optimal with Replicates and Controls (v10)",
            "n_samples": f"{n_unique} unique conditions × {n_reps} replicates + {N_CONTROLS} controls = {len(combined_protocol)} total runs",
            "n_factors": len(factors),
            "maxpro_criterion": f"{maxpro_criterion:.6f}"
        },
        output_path=readme_file,
        include_phosphate_notes=True
    )
    print(f"✓ Saved README to {readme_file}")

    # Generate DESIGN_CRITERIA document
    print_section("Step 16: Generate DESIGN_CRITERIA")

    design_criteria_content = f"""# v10 MaxPro Design Criteria

**Design ID:** v10_maxprooptblock_long
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Method:** MaxPro Optimal with Replicates and Controls
**Organism:** *Methylorubrum extorquens* AM-1

---

## Design Changes from v9

### Added Control Samples

**v9:**
- 276 experimental runs (69 conditions × 4 replicates)
- **Missing:** Control samples

**v10 (Current):**
- 276 experimental runs (69 conditions × 4 replicates)
- **Added:** 12 ctrl_media wells (4 per plate × 3 plates)
- **Total:** 288 wells across 3 × 96-well plates

**Control Strategy:**

The v10 design includes only ctrl_media wells in the pipetting protocol. Additional controls are handled via experimental workflow:

**In Design (12 wells):**
- **ctrl_media** - Baseline inoculated medium (MP_plus standard)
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

**Well Randomization Strategy:**
- ctrl_media wells: 4 randomly selected positions, identical across all 3 plates
- Experimental wells: Fully randomized independently for each plate
- Rationale: Controls at fixed positions enable plate-to-plate comparison; experimental wells randomized to minimize position effects

### Excluded Components

**Fixed components now exclude:**
- ✗ CaCl₂ (calcium)
- ✗ Citrate

**Rationale:** Per experimental requirements for v10 design.

### Complete Plate Layout

```
Plate 1: 92 experimental wells (MPOB_001-MPOB_023, 4 reps each) + 4 controls
Plate 2: 92 experimental wells (MPOB_024-MPOB_046, 4 reps each) + 4 controls
Plate 3: 92 experimental wells (MPOB_047-MPOB_069, 4 reps each) + 4 controls

Total: 276 experimental + 12 controls = 288 wells
```

---

## Factor Concentration Ranges

### Variable Components

| Factor | Min | Max | Unit | Display Unit | Notes |
|--------|-----|-----|------|--------------|-------|
| **Total_Phosphate** | 0.5 | 50 | mM | mM | Sum of K₂HPO₄ + NaH₂PO₄ |
| **(NH4)2SO4** | 1 | 100 | mM | mM | Nitrogen + sulfur source |
| **CoCl2** | **0.0002** | 0.1 | mM | **µM** | **0.2-100 µM** (min raised 2×) |
| **Succinate** | **0.4** | 150 | mM | mM | **Min raised from 0 mM** (not 0) |
| **Methanol** | 15 | 500 | mM | mM | Primary C1 carbon source |
| **PQQ** | **0.00005** | 0.005 | mM | **nM** | **50-5000 nM** (min raised from 0) |

### Fixed Components (All Conditions)

| Component | Concentration | Notes |
|-----------|---------------|-------|
| MgSO₄·7H₂O | 1 mM | Magnesium source |
| FeSO₄·7H₂O | 0.01 mM (10 µM) | Iron source |
| Trace elements | MP standard | Zn, Mn, Cu, Mo, W |
| Vitamins | MP standard | Biotin, Thiamin |

**Excluded:** CaCl₂ (calcium) and citrate are not included per experimental requirements.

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

### Osmolarity Constraint
```
Total_Phosphate × 3 + (NH4)2SO4 × 3 + Succinate × 3 + Methanol × 1 ≤ 800 mOsm
```

### C:N Ratio Constraint
```
2 < (Methanol + Succinate) / (NH4)2SO4 < 100
```

---

## Files Generated

1. **design_matrix_v10.csv** - 69 unique conditions × 6 factors
2. **pipetting_protocol_v10.csv** - 288 runs (276 experimental + 12 controls) ⭐
3. **replicate_mapping_v10.csv** - Experimental run mapping
4. **control_mapping_v10.csv** - Control run mapping
5. **block_assignments_v10.csv** - Plate/block assignments
6. **complete_formulations_v10.json** - Full JSON with metadata
7. **stock_solutions_v10.tsv** - Stock preparation recipes
8. **phosphate_stock_recipe.tsv** - Phosphate stock formula
9. **data_collection_template_v10.csv** - Data recording template
10. **design_quality_metrics_v10.yaml** - Quality metrics
11. **validation_report_v10.yaml** - LinkML schema validation
12. **factors_v10.json** - Factor definitions
13. **README_v10.md** - Documentation
14. **DESIGN_CRITERIA_v10.md** - This file

---

Generated by MicroGrowAgents MaxProOptBlockAgent (v10 MaxPro OptBlock with Controls)
"""

    criteria_file = OUTPUT_DIR / "DESIGN_CRITERIA_v10.md"
    criteria_file.write_text(design_criteria_content)
    print(f"✓ Saved design criteria to {criteria_file}")

    # Summary
    print_section("GENERATION COMPLETE")

    total_time = time.time() - start_time

    print("✓ v10 MaxPro OptBlock design generated successfully!")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("\nGenerated files:")
    print(f"  1. design_matrix_v10.csv ({n_unique} conditions)")
    print(f"  2. pipetting_protocol_v10.csv ({len(combined_protocol)} runs: {n_total} exp + {N_CONTROLS} ctrl) ⭐")
    print("  3. replicate_mapping_v10.csv (experimental runs)")
    print("  4. control_mapping_v10.csv (control runs)")
    print("  5. block_assignments_v10.csv")
    print("  6. complete_formulations_v10.json")
    print("  7. stock_solutions_v10.tsv")
    print("  8. phosphate_stock_recipe.tsv")
    print("  9. data_collection_template_v10.csv")
    print(" 10. design_quality_metrics_v10.yaml")
    print(f" 11. validation_report_v10.yaml ({validation_result['status']})")
    print(" 12. factors_v10.json")
    print(" 13. README_v10.md")
    print(" 14. DESIGN_CRITERIA_v10.md")

    print("\nQuality metrics:")
    print(f"  - Experimental runs: {n_total} (69 conditions × 4 replicates)")
    print(f"  - Control runs: {N_CONTROLS} (4 per plate × 3 plates)")
    print(f"  - Total wells: {len(combined_protocol)}")
    print(f"  - MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  - Converged: {result['data']['optimization_history']['converged']}")
    print(f"  - Schema validation: {validation_result['status']}")
    print("  - Fixed components exclude: CaCl2, Citrate")

    print(f"\nTotal execution time: {total_time:.1f}s")

    # Create tarball
    print_section("Creating Tarball")

    today = datetime.now().strftime("%Y%m%d")
    tarball_name = f"MP_latinhypercube_v10_maxprooptblock_long_{today}.tar.gz"
    tarball_path = BASE_DIR / tarball_name

    import subprocess
    subprocess.run([
        "tar", "-czf",
        str(tarball_path),
        "-C", str(INPUT_DIR),
        "plate_designs_v10_maxprooptblock_long"
    ], check=True)

    print(f"✓ Created tarball: {tarball_path}")
    print(f"  Size: {tarball_path.stat().st_size / 1024:.1f} KB")

    print("\n" + "=" * 80)
    print("SUCCESS: v10 MaxPro OptBlock design ready for use!")
    print("  ✓ 276 experimental runs (69 conditions × 4 replicates)")
    print("  ✓ 12 control wells (4 types × 3 plates)")
    print("  ✓ Excludes CaCl2 and citrate")
    print("=" * 80)


if __name__ == "__main__":
    main()
