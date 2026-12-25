#!/usr/bin/env python3
"""
Replicate v5 LHS design to create v6 with 2 replicates per condition.

Takes v5 output (133 unique conditions) and creates v6 with:
- 2 replicates per condition = 266 experimental wells
- 3 plates (all plates ~90% full)
- 4 control wells per plate (A1, A12, H1, H12)
- Transfer protocol for 0.5 ml stamping

Author: Claude Code
Date: 2026-01-21
"""

import json
import pandas as pd
from pathlib import Path
from typing import List
import shutil

# Paths
BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v5"
OUTPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v6"
OUTPUT_DIR.mkdir(exist_ok=True)

# Constants
REPLICATES_PER_CONDITION = 2  # Changed from 4 to fit in 3 plates
CONTROLS_PER_PLATE = 4
WELLS_PER_PLATE = 96
EXPERIMENTAL_WELLS_PER_PLATE = WELLS_PER_PLATE - CONTROLS_PER_PLATE  # 92

# Control positions (corners)
CONTROL_WELLS = ['A1', 'A12', 'H1', 'H12']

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
    print("Replicating v5 LHS Design to v6 (4 replicates per condition)")
    print("=" * 80)

    # Load v5 formulations
    print("\n[1/7] Loading v5 formulations...")
    v5_json_file = INPUT_DIR / "complete_formulations_v5.json"
    with open(v5_json_file, 'r') as f:
        v5_formulations = json.load(f)

    print(f"✓ Loaded {len(v5_formulations)} unique conditions from v5")

    # Create replicated formulations
    print("\n[2/7] Creating replicated formulations...")
    v6_formulations = []
    replicate_mapping = []  # Track which replicate belongs to which original condition

    for i, formulation in enumerate(v5_formulations, 1):
        original_id = formulation['condition_id']

        for rep in range(1, REPLICATES_PER_CONDITION + 1):
            # Create new replicated formulation
            replicated = formulation.copy()
            replicated['condition_id'] = f"{original_id}_R{rep}"
            replicated['original_condition'] = original_id
            replicated['replicate_number'] = rep
            replicated['unique_condition_index'] = i

            v6_formulations.append(replicated)
            replicate_mapping.append({
                'replicated_id': replicated['condition_id'],
                'original_id': original_id,
                'replicate': rep,
                'unique_index': i
            })

    print(f"✓ Created {len(v6_formulations)} replicated conditions")
    print(f"  ({len(v5_formulations)} unique × {REPLICATES_PER_CONDITION} replicates)")

    # Assign to plates
    print("\n[3/7] Assigning conditions to plates...")
    available_wells = generate_well_positions()
    n_plates_needed = int(np.ceil(len(v6_formulations) / EXPERIMENTAL_WELLS_PER_PLATE))

    print(f"✓ Need {n_plates_needed} plates for {len(v6_formulations)} experimental wells")
    print(f"  (Each plate has {EXPERIMENTAL_WELLS_PER_PLATE} experimental wells)")

    plate_assignments = []
    well_idx = 0

    for plate_num in range(1, n_plates_needed + 1):
        wells_in_this_plate = min(EXPERIMENTAL_WELLS_PER_PLATE,
                                   len(v6_formulations) - well_idx)

        for i in range(wells_in_this_plate):
            formulation = v6_formulations[well_idx]
            well = available_wells[well_idx % EXPERIMENTAL_WELLS_PER_PLATE]

            plate_assignments.append({
                'plate': plate_num,
                'well': well,
                'condition_id': formulation['condition_id'],
                'original_condition': formulation['original_condition'],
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
                'original_condition': 'Control',
                'replicate': CONTROL_WELLS.index(ctrl_well) + 1,
                'type': 'control'
            })

        print(f"  Plate {plate_num}: {wells_in_this_plate} experimental + {CONTROLS_PER_PLATE} control = {wells_in_this_plate + CONTROLS_PER_PLATE} wells")

    # Create plate layouts
    print("\n[4/7] Creating plate layout files...")
    for plate_num in range(1, n_plates_needed + 1):
        plate_data = [a for a in plate_assignments if a['plate'] == plate_num]

        # Create layout dataframe
        layout = pd.DataFrame(index=list('ABCDEFGH'), columns=list(range(1, 13)))

        for assignment in plate_data:
            row, col = well_to_coords(assignment['well'])
            layout.iloc[row, col] = assignment['condition_id']

        # Save layout
        layout_file = OUTPUT_DIR / f"Plate_{plate_num}_v6_layout.csv"
        layout.to_csv(layout_file)
        print(f"  ✓ {layout_file.name}")

    # Create pipetting protocol
    print("\n[5/7] Creating pipetting protocol...")
    pipetting_rows = []

    for assignment in plate_assignments:
        if assignment['type'] == 'control':
            # Control wells use baseline MP medium
            row = {
                'Plate': assignment['plate'],
                'Well': assignment['well'],
                'Condition_ID': assignment['condition_id'],
                'Type': 'Control',
                'Replicate': assignment['replicate'],
                'Volume_ml': 1.0,
                'Transfer_ml': 0.5,
                # Add baseline concentrations for controls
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
            # Find formulation
            formulation = next(f for f in v6_formulations
                             if f['condition_id'] == assignment['condition_id'])

            # Extract concentrations
            varied = formulation['varied_components']
            total_p = varied['Total_Phosphate']['concentration']
            k2hpo4 = formulation['phosphate_stock']['K2HPO4_concentration']
            nah2po4 = formulation['phosphate_stock']['NaH2PO4_concentration']

            row = {
                'Plate': assignment['plate'],
                'Well': assignment['well'],
                'Condition_ID': assignment['condition_id'],
                'Original_Condition': assignment['original_condition'],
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
    print("\n[6/7] Creating transfer protocol...")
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

    # Save replicated formulations JSON
    print("\n[7/7] Saving replicated formulations...")
    v6_json_file = OUTPUT_DIR / "complete_formulations_v6.json"
    with open(v6_json_file, 'w') as f:
        json.dump(v6_formulations, f, indent=2)
    print(f"✓ Saved {v6_json_file.name} ({len(v6_formulations)} formulations)")

    # Save replicate mapping
    mapping_file = OUTPUT_DIR / "replicate_mapping_v6.csv"
    pd.DataFrame(replicate_mapping).to_csv(mapping_file, index=False)
    print(f"✓ Saved {mapping_file.name}")

    # Copy fixed components and stock solutions from v5
    print("\n[Copying additional files from v5...]")
    files_to_copy = [
        "phosphate_stock_recipe.tsv",
        "fixed_components.tsv",
        "other_stock_solutions.tsv",
        "README.md"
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
    print(f"\nUnique conditions: {len(v5_formulations)}")
    print(f"Replicates per condition: {REPLICATES_PER_CONDITION}")
    print(f"Total experimental wells: {len(v6_formulations)}")
    print(f"Control wells per plate: {CONTROLS_PER_PLATE}")
    print(f"Total plates: {n_plates_needed}")
    print(f"Total wells used: {len(plate_assignments)}")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("\nFiles created:")
    print(f"  - {n_plates_needed} plate layout files")
    print("  - pipetting_protocol_v6.csv")
    print("  - transfer_protocol_v6.csv")
    print("  - complete_formulations_v6.json")
    print("  - replicate_mapping_v6.csv")
    print("  - 4 copied files from v5")

if __name__ == "__main__":
    import numpy as np
    main()
