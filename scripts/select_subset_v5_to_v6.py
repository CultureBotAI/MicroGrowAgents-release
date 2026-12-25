#!/usr/bin/env python3
"""
Select best 69 conditions from v5 (133 conditions) and create v6 with 4 replicates.

Strategy: Maximize space-filling by selecting conditions that preserve LHS diversity.
Uses maximin distance criterion to select subset that maximizes minimum distance.

Output: 69 conditions × 4 replicates = 276 wells in 3 plates

Author: Claude Code
Date: 2026-01-21
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import List, Dict
import shutil

# Paths
BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v5"
OUTPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v6"
OUTPUT_DIR.mkdir(exist_ok=True)

# Constants
TARGET_CONDITIONS = 69  # Maximum that fits in 3 plates with 4 replicates
REPLICATES_PER_CONDITION = 4
CONTROLS_PER_PLATE = 4
WELLS_PER_PLATE = 96
EXPERIMENTAL_WELLS_PER_PLATE = WELLS_PER_PLATE - CONTROLS_PER_PLATE  # 92
N_PLATES = 3

# Control positions (corners)
CONTROL_WELLS = ['A1', 'A12', 'H1', 'H12']

def normalize_concentrations(formulations: List[Dict]) -> np.ndarray:
    """Extract and normalize component concentrations for distance calculations."""
    matrix = []
    for f in formulations:
        row = [
            f['varied_components']['Total_Phosphate']['concentration'],
            f['varied_components']['(NH₄)₂SO₄']['concentration'],
            f['varied_components']['CoCl₂·6H₂O']['concentration'],
            f['varied_components']['Succinate']['concentration'],
            f['varied_components']['Methanol']['concentration'],
            f['varied_components']['PQQ']['concentration']
        ]
        matrix.append(row)

    matrix = np.array(matrix)

    # Normalize to [0, 1] range for each component
    for i in range(matrix.shape[1]):
        col_min = matrix[:, i].min()
        col_max = matrix[:, i].max()
        if col_max > col_min:
            matrix[:, i] = (matrix[:, i] - col_min) / (col_max - col_min)

    return matrix

def select_space_filling_subset(formulations: List[Dict], n_select: int) -> List[int]:
    """
    Select n_select conditions that maximize space-filling using maximin distance.

    This is a greedy algorithm:
    1. Start with condition that's closest to center of design space
    2. Iteratively add condition that maximizes minimum distance to already selected
    """
    X = normalize_concentrations(formulations)
    n_total = len(X)

    # Calculate center of design space
    center = X.mean(axis=0)

    # Start with condition closest to center
    distances_to_center = np.sqrt(((X - center) ** 2).sum(axis=1))
    selected_indices = [int(np.argmin(distances_to_center))]

    print(f"Selecting {n_select} conditions from {n_total} using maximin criterion...")
    print(f"  Starting with condition {selected_indices[0] + 1} (closest to center)")

    # Iteratively add conditions
    for i in range(n_select - 1):
        # Calculate distances from each unselected point to all selected points
        unselected = [j for j in range(n_total) if j not in selected_indices]

        max_min_dist = -1
        best_idx = None

        for candidate in unselected:
            # Find minimum distance from candidate to any selected point
            min_dist = min(
                np.sqrt(((X[candidate] - X[selected]) ** 2).sum())
                for selected in selected_indices
            )

            # Keep candidate with maximum minimum distance
            if min_dist > max_min_dist:
                max_min_dist = min_dist
                best_idx = candidate

        selected_indices.append(best_idx)

        if (i + 1) % 10 == 0:
            print(f"  Selected {i + 1}/{n_select - 1} conditions...")

    selected_indices.sort()  # Sort for easier tracking
    print(f"✓ Selected {len(selected_indices)} conditions")

    return selected_indices

def well_to_coords(well: str) -> tuple:
    """Convert well name (e.g., 'A1') to (row, col) indices."""
    row = ord(well[0]) - ord('A')
    col = int(well[1:]) - 1
    return row, col

def coords_to_well(row: int, col: int) -> str:
    """Convert (row, col) indices to well name."""
    return f"{chr(ord('A') + row)}{col + 1}"

def generate_well_positions() -> List[str]:
    """Generate all 96 well positions excluding controls."""
    all_wells = []
    for row in range(8):  # A-H
        for col in range(12):  # 1-12
            well = coords_to_well(row, col)
            if well not in CONTROL_WELLS:
                all_wells.append(well)
    return all_wells

def main():
    print("=" * 80)
    print("Creating v6: 69 conditions × 4 replicates in 3 plates")
    print("=" * 80)

    # Load v5 formulations
    print("\n[1/8] Loading v5 formulations...")
    v5_json_file = INPUT_DIR / "complete_formulations_v5.json"
    with open(v5_json_file, 'r') as f:
        v5_formulations = json.load(f)

    print(f"✓ Loaded {len(v5_formulations)} unique conditions from v5")

    # Select best 69 conditions
    print(f"\n[2/8] Selecting best {TARGET_CONDITIONS} conditions (space-filling subset)...")
    selected_indices = select_space_filling_subset(v5_formulations, TARGET_CONDITIONS)
    selected_formulations = [v5_formulations[i] for i in selected_indices]

    # Save selection info
    selection_info = pd.DataFrame({
        'Selected_Index': range(1, len(selected_indices) + 1),
        'Original_v5_Index': [i + 1 for i in selected_indices],
        'Original_Condition_ID': [v5_formulations[i]['condition_id'] for i in selected_indices]
    })
    selection_file = OUTPUT_DIR / "selected_conditions_v6.csv"
    selection_info.to_csv(selection_file, index=False)
    print(f"✓ Saved selection mapping to {selection_file.name}")

    # Create replicated formulations
    print(f"\n[3/8] Creating replicated formulations ({TARGET_CONDITIONS} × {REPLICATES_PER_CONDITION})...")
    v6_formulations = []
    replicate_mapping = []

    for i, formulation in enumerate(selected_formulations, 1):
        original_id = formulation['condition_id']
        new_base_id = f"LHS_v6_{i:03d}"

        for rep in range(1, REPLICATES_PER_CONDITION + 1):
            replicated = formulation.copy()
            replicated['condition_id'] = f"{new_base_id}_R{rep}"
            replicated['v6_condition_number'] = i
            replicated['original_v5_condition'] = original_id
            replicated['replicate_number'] = rep

            v6_formulations.append(replicated)
            replicate_mapping.append({
                'replicated_id': replicated['condition_id'],
                'v6_condition_number': i,
                'original_v5_id': original_id,
                'replicate': rep
            })

    print(f"✓ Created {len(v6_formulations)} replicated conditions")
    print(f"  ({len(selected_formulations)} unique × {REPLICATES_PER_CONDITION} replicates)")

    # Assign to plates
    print(f"\n[4/8] Assigning conditions to {N_PLATES} plates...")
    available_wells = generate_well_positions()

    plate_assignments = []
    well_idx = 0

    for plate_num in range(1, N_PLATES + 1):
        wells_in_this_plate = min(EXPERIMENTAL_WELLS_PER_PLATE,
                                   len(v6_formulations) - well_idx)

        for i in range(wells_in_this_plate):
            formulation = v6_formulations[well_idx]
            well = available_wells[well_idx % EXPERIMENTAL_WELLS_PER_PLATE]

            plate_assignments.append({
                'plate': plate_num,
                'well': well,
                'condition_id': formulation['condition_id'],
                'v6_condition_number': formulation['v6_condition_number'],
                'original_v5_condition': formulation['original_v5_condition'],
                'replicate': formulation['replicate_number'],
                'type': 'experimental'
            })

            well_idx += 1

        # Add control wells for this plate
        for ctrl_well in CONTROL_WELLS:
            plate_assignments.append({
                'plate': plate_num,
                'well': ctrl_well,
                'condition_id': f'Control_P{plate_num}_{ctrl_well}',
                'v6_condition_number': 0,
                'original_v5_condition': 'Control',
                'replicate': CONTROL_WELLS.index(ctrl_well) + 1,
                'type': 'control'
            })

        print(f"  Plate {plate_num}: {wells_in_this_plate} experimental + {CONTROLS_PER_PLATE} control = {wells_in_this_plate + CONTROLS_PER_PLATE} wells")

    # Create plate layouts
    print("\n[5/8] Creating plate layout files...")
    for plate_num in range(1, N_PLATES + 1):
        plate_data = [a for a in plate_assignments if a['plate'] == plate_num]

        layout = pd.DataFrame(index=list('ABCDEFGH'), columns=list(range(1, 13)))

        for assignment in plate_data:
            row, col = well_to_coords(assignment['well'])
            layout.iloc[row, col] = assignment['condition_id']

        layout_file = OUTPUT_DIR / f"Plate_{plate_num}_v6_layout.csv"
        layout.to_csv(layout_file)
        print(f"  ✓ {layout_file.name}")

    # Create pipetting protocol
    print("\n[6/8] Creating pipetting protocol...")
    pipetting_rows = []

    for assignment in plate_assignments:
        if assignment['type'] == 'control':
            row = {
                'Plate': assignment['plate'],
                'Well': assignment['well'],
                'Condition_ID': assignment['condition_id'],
                'Type': 'Control',
                'Replicate': assignment['replicate'],
                'Volume_ml': 1.0,
                'Transfer_ml': 0.5,
                'Total_Phosphate_mM': 3.33,
                'K2HPO4_mM': 1.45,
                'NaH2PO4_mM': 1.88,
                '(NH4)2SO4_mM': 10.0,
                'CoCl2_uM': 2.0,
                'Succinate_mM': 15.0,
                'Methanol_mM': 125.0,
                'PQQ_nM': 1000.0
            }
        else:
            formulation = next(f for f in v6_formulations
                             if f['condition_id'] == assignment['condition_id'])

            varied = formulation['varied_components']
            total_p = varied['Total_Phosphate']['concentration']
            k2hpo4 = formulation['phosphate_stock']['K2HPO4_concentration']
            nah2po4 = formulation['phosphate_stock']['NaH2PO4_concentration']

            row = {
                'Plate': assignment['plate'],
                'Well': assignment['well'],
                'Condition_ID': assignment['condition_id'],
                'V6_Condition_Number': assignment['v6_condition_number'],
                'Original_V5_Condition': assignment['original_v5_condition'],
                'Type': 'Experimental',
                'Replicate': assignment['replicate'],
                'Volume_ml': 1.0,
                'Transfer_ml': 0.5,
                'Total_Phosphate_mM': total_p,
                'K2HPO4_mM': k2hpo4,
                'NaH2PO4_mM': nah2po4,
                '(NH4)2SO4_mM': varied['(NH₄)₂SO₄']['concentration'],
                'CoCl2_uM': varied['CoCl₂·6H₂O']['concentration'],
                'Succinate_mM': varied['Succinate']['concentration'],
                'Methanol_mM': varied['Methanol']['concentration'],
                'PQQ_nM': varied['PQQ']['concentration']
            }

        pipetting_rows.append(row)

    pipetting_df = pd.DataFrame(pipetting_rows)
    pipetting_df = pipetting_df.sort_values(['Plate', 'Well'])
    pipetting_file = OUTPUT_DIR / "pipetting_protocol_v6.csv"
    pipetting_df.to_csv(pipetting_file, index=False)
    print(f"✓ Created {pipetting_file.name} ({len(pipetting_df)} wells)")

    # Create transfer protocol
    print("\n[7/8] Creating transfer protocol...")
    transfer_rows = []

    for assignment in plate_assignments:
        transfer_rows.append({
            'Source_Plate': assignment['plate'],
            'Source_Well': assignment['well'],
            'Destination_Plate': f"{assignment['plate']}_Backup",
            'Destination_Well': assignment['well'],
            'Transfer_Volume_ml': 0.5,
            'Condition_ID': assignment['condition_id'],
            'Type': assignment['type'],
            'Notes': 'Uninoculated backup for QC'
        })

    transfer_df = pd.DataFrame(transfer_rows)
    transfer_df = transfer_df.sort_values(['Source_Plate', 'Source_Well'])
    transfer_file = OUTPUT_DIR / "transfer_protocol_v6.csv"
    transfer_df.to_csv(transfer_file, index=False)
    print(f"✓ Created {transfer_file.name} ({len(transfer_df)} transfers)")

    # Save files
    print("\n[8/8] Saving formulations and mappings...")

    # Save v6 formulations
    v6_json_file = OUTPUT_DIR / "complete_formulations_v6.json"
    with open(v6_json_file, 'w') as f:
        json.dump(v6_formulations, f, indent=2)
    print(f"✓ Saved {v6_json_file.name} ({len(v6_formulations)} formulations)")

    # Save replicate mapping
    mapping_file = OUTPUT_DIR / "replicate_mapping_v6.csv"
    pd.DataFrame(replicate_mapping).to_csv(mapping_file, index=False)
    print(f"✓ Saved {mapping_file.name}")

    # Copy files from v5
    print("\n[Copying additional files from v5...]")
    files_to_copy = [
        "phosphate_stock_recipe.tsv",
        "fixed_components.tsv",
        "other_stock_solutions.tsv"
    ]

    for filename in files_to_copy:
        src = INPUT_DIR / filename
        dst = OUTPUT_DIR / filename
        if src.exists():
            shutil.copy(src, dst)
            print(f"  ✓ Copied {filename}")

    # Summary
    print("\n" + "=" * 80)
    print("v6 GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nUnique conditions: {len(selected_formulations)} (selected from 133)")
    print(f"Replicates per condition: {REPLICATES_PER_CONDITION}")
    print(f"Total experimental wells: {len(v6_formulations)}")
    print(f"Control wells per plate: {CONTROLS_PER_PLATE}")
    print(f"Total plates: {N_PLATES}")
    print(f"Total wells used: {len(plate_assignments)}")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("\nFiles created:")
    print(f"  - {N_PLATES} plate layout files")
    print("  - pipetting_protocol_v6.csv")
    print("  - transfer_protocol_v6.csv")
    print("  - complete_formulations_v6.json")
    print("  - replicate_mapping_v6.csv")
    print("  - selected_conditions_v6.csv (selection mapping)")

if __name__ == "__main__":
    main()
