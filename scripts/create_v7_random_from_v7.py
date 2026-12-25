#!/usr/bin/env python3
"""
Create v7_random: Randomized replicate positions with randomized control wells per plate.

Strategy:
1. Use same 69 conditions from v7 (same maximin selection)
2. Randomize assignment of 276 replicates across all plate positions
3. Randomize 4 control positions per plate (not fixed corners)

Author: Claude Code
Date: 2026-01-21
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import List
import random

# Paths
BASE_DIR = Path(__file__).resolve().parents[1]
V7_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v7"
OUTPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v7_random"
OUTPUT_DIR.mkdir(exist_ok=True)

# Constants
N_PLATES = 3
WELLS_PER_PLATE = 96
CONTROLS_PER_PLATE = 4
EXPERIMENTAL_WELLS_PER_PLATE = WELLS_PER_PLATE - CONTROLS_PER_PLATE  # 92
RANDOM_SEED = 42

def coords_to_well(row: int, col: int) -> str:
    """Convert (row, col) indices to well name."""
    return f"{chr(ord('A') + row)}{col + 1}"

def generate_all_well_positions() -> List[str]:
    """Generate all 96 well positions."""
    wells = []
    for row in range(8):  # A-H
        for col in range(12):  # 1-12
            wells.append(coords_to_well(row, col))
    return wells

def select_random_control_positions(all_wells: List[str], n_controls: int, seed: int) -> List[str]:
    """Randomly select n_controls positions from all wells."""
    rng = random.Random(seed)
    return rng.sample(all_wells, n_controls)

def main():
    print("=" * 80)
    print("Creating v7_random: Randomized Replicate Positions")
    print("=" * 80)

    # Set random seed for reproducibility
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    # Load v7 formulations (we'll use same conditions, just randomize positions)
    print("\n[1/6] Loading v7 formulations...")
    v7_json_file = V7_DIR / "complete_formulations_v7.json"
    with open(v7_json_file, 'r') as f:
        v7_formulations = json.load(f)

    print(f"✓ Loaded {len(v7_formulations)} replicated conditions from v7")
    print("  (69 unique conditions × 4 replicates)")

    # Generate control positions for each plate (randomized per plate)
    print("\n[2/6] Randomizing control well positions per plate...")
    all_wells = generate_all_well_positions()

    control_positions = {}
    for plate_num in range(1, N_PLATES + 1):
        # Different seed per plate for different control positions
        plate_seed = RANDOM_SEED + plate_num
        controls = select_random_control_positions(all_wells, CONTROLS_PER_PLATE, plate_seed)
        control_positions[plate_num] = sorted(controls)
        print(f"  Plate {plate_num} controls: {', '.join(controls)}")

    # Create experimental well positions for each plate (all wells except controls)
    print("\n[3/6] Determining experimental well positions...")
    experimental_positions = {}
    for plate_num in range(1, N_PLATES + 1):
        exp_wells = [w for w in all_wells if w not in control_positions[plate_num]]
        experimental_positions[plate_num] = exp_wells
        print(f"  Plate {plate_num}: {len(exp_wells)} experimental wells available")

    # Randomize replicate assignments across plates
    print("\n[4/6] Randomizing replicate assignments across plates...")

    # Shuffle all formulations
    shuffled_formulations = v7_formulations.copy()
    random.shuffle(shuffled_formulations)
    print(f"✓ Shuffled {len(shuffled_formulations)} replicates randomly")

    # Assign to plates
    plate_assignments = []
    formulation_idx = 0

    for plate_num in range(1, N_PLATES + 1):
        exp_wells = experimental_positions[plate_num]

        # Shuffle experimental well positions for this plate
        shuffled_wells = exp_wells.copy()
        random.shuffle(shuffled_wells)

        # Assign formulations to shuffled positions
        wells_to_fill = min(len(exp_wells), len(shuffled_formulations) - formulation_idx)

        for i in range(wells_to_fill):
            formulation = shuffled_formulations[formulation_idx]
            well = shuffled_wells[i]

            plate_assignments.append({
                'plate': plate_num,
                'well': well,
                'condition_id': formulation['condition_id'],
                'v7_condition_number': formulation['v7_condition_number'],
                'replicate': formulation['replicate_number'],
                'type': 'experimental'
            })

            formulation_idx += 1

        # Add control wells
        for control_well in control_positions[plate_num]:
            plate_assignments.append({
                'plate': plate_num,
                'well': control_well,
                'condition_id': f'Control_P{plate_num}_{control_well}',
                'v7_condition_number': 0,
                'replicate': 0,
                'type': 'control'
            })

        print(f"  Plate {plate_num}: {wells_to_fill} experimental + {CONTROLS_PER_PLATE} control = {wells_to_fill + CONTROLS_PER_PLATE} wells")

    # Create plate layouts
    print("\n[5/6] Creating randomized plate layouts...")
    for plate_num in range(1, N_PLATES + 1):
        plate_data = [row for row in plate_assignments if row['plate'] == plate_num]

        # Create 8×12 layout grid
        layout = [[''] * 12 for _ in range(8)]

        for assignment in plate_data:
            well = assignment['well']
            row = ord(well[0]) - ord('A')
            col = int(well[1:]) - 1
            layout[row][col] = assignment['condition_id']

        # Convert to DataFrame
        layout_df = pd.DataFrame(layout,
                                 index=['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'],
                                 columns=range(1, 13))

        # Save
        layout_file = OUTPUT_DIR / f"Plate_{plate_num}_v7_random_layout.csv"
        layout_df.to_csv(layout_file)
        print(f"  ✓ Saved {layout_file.name}")

    # Save assignment details
    print("\n[6/6] Saving assignment details...")

    # Pipetting protocol
    pipetting_data = []
    for assignment in sorted(plate_assignments, key=lambda x: (x['plate'], x['well'])):
        if assignment['type'] == 'experimental':
            # Find formulation details
            formulation = next(f for f in v7_formulations
                             if f['condition_id'] == assignment['condition_id'])

            pipetting_data.append({
                'Plate': assignment['plate'],
                'Well': assignment['well'],
                'Condition_ID': assignment['condition_id'],
                'V7_Condition_Number': assignment['v7_condition_number'],
                'Replicate': assignment['replicate'],
                'Type': 'Experimental',
                'Total_Phosphate_mM': formulation['varied_components']['Total_Phosphate']['concentration'],
                'NH4SO4_mM': formulation['varied_components']['(NH₄)₂SO₄']['concentration'],
                'CoCl2_uM': formulation['varied_components']['CoCl₂·6H₂O']['concentration'],
                'Succinate_mM': formulation['varied_components']['Succinate']['concentration'],
                'Methanol_mM': formulation['varied_components']['Methanol']['concentration'],
                'PQQ_nM': formulation['varied_components']['PQQ']['concentration']
            })
        else:
            # Control well - baseline MP medium
            pipetting_data.append({
                'Plate': assignment['plate'],
                'Well': assignment['well'],
                'Condition_ID': assignment['condition_id'],
                'V7_Condition_Number': 0,
                'Replicate': 0,
                'Type': 'Control',
                'Total_Phosphate_mM': 3.33,
                'NH4SO4_mM': 10.0,
                'CoCl2_uM': 2.0,
                'Succinate_mM': 15.0,
                'Methanol_mM': 125.0,
                'PQQ_nM': 1000.0
            })

    pipetting_df = pd.DataFrame(pipetting_data)
    pipetting_file = OUTPUT_DIR / "pipetting_protocol_v7_random.csv"
    pipetting_df.to_csv(pipetting_file, index=False)
    print(f"✓ Saved {pipetting_file.name}")

    # Randomization summary
    summary = {
        'design': 'v7_random',
        'created': '2026-01-21',
        'random_seed': RANDOM_SEED,
        'total_wells': len(plate_assignments),
        'experimental_wells': len([a for a in plate_assignments if a['type'] == 'experimental']),
        'control_wells': len([a for a in plate_assignments if a['type'] == 'control']),
        'plates': N_PLATES,
        'control_positions': control_positions,
        'randomization_method': 'Full shuffle of all 276 replicates across all experimental positions',
        'control_randomization': 'Independent random selection per plate'
    }

    summary_file = OUTPUT_DIR / "randomization_summary.json"
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"✓ Saved {summary_file.name}")

    # Verify randomization
    print("\n" + "=" * 80)
    print("Randomization Verification")
    print("=" * 80)

    # Check replicates across plates
    condition_plate_counts = {}
    for assignment in plate_assignments:
        if assignment['type'] == 'experimental':
            cond_num = assignment['v7_condition_number']
            if cond_num not in condition_plate_counts:
                condition_plate_counts[cond_num] = {1: 0, 2: 0, 3: 0}
            condition_plate_counts[cond_num][assignment['plate']] += 1

    # Statistics
    plate_distributions = []
    for cond_num, plates in condition_plate_counts.items():
        n_plates = len([p for p in plates.values() if p > 0])
        plate_distributions.append(n_plates)

    from collections import Counter
    dist_counts = Counter(plate_distributions)

    print("\nReplicate distribution across plates:")
    print(f"  Conditions with replicates on 1 plate: {dist_counts[1]} ({dist_counts[1]/69*100:.1f}%)")
    print(f"  Conditions with replicates on 2 plates: {dist_counts[2]} ({dist_counts[2]/69*100:.1f}%)")
    print(f"  Conditions with replicates on 3 plates: {dist_counts[3]} ({dist_counts[3]/69*100:.1f}%)")

    print("\n✓ Randomization complete!")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print(f"Files created: {len(list(OUTPUT_DIR.glob('*')))}")

if __name__ == "__main__":
    main()
