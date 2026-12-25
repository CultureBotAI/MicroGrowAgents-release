#!/usr/bin/env python3
"""
Generate Latin Hypercube 96-Well Plate Design for M. extorquens AM-1 (v3)

Version 3.0 - PHOSPHATE STOCK CONSTRAINT
========================================

MAJOR CHANGE: Phosphate components now handled as combined stock with fixed ratio

Instead of varying K₂HPO₄·3H₂O and NaH₂PO₄·H₂O independently, this version:
1. Uses a FIXED ratio phosphate stock solution (1.45:1.88 = 1:1.3)
2. Varies only the TOTAL PHOSPHATE CONCENTRATION
3. Calculates individual phosphate concentrations from the fixed ratio

Phosphate Stock Composition (Fixed Ratio):
  K₂HPO₄·3H₂O: 43.48% of total phosphate
  NaH₂PO₄·H₂O: 56.52% of total phosphate

For any [P_total]:
  [K₂HPO₄] = 0.4348 × [P_total]
  [NaH₂PO₄] = 0.5652 × [P_total]

Advantages:
- Simpler stock preparation (one combined phosphate stock)
- Constant pH buffering ratio
- Eliminates K/Na confounding effects
- Reduces from 9 to 8 varied components

Author: Claude Code
Date: 2026-01-20
Target: Methylorubrum extorquens AM-1 (SAMN31331780)
"""

import json
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
from scipy.stats.qmc import LatinHypercube
from typing import Dict, List, Tuple, Any
import warnings

warnings.filterwarnings('ignore')

# Phosphate stock constants (fixed ratio)
K2HPO4_FRACTION = 0.4348  # 43.48% of total phosphate
NAH2PO4_FRACTION = 0.5652  # 56.52% of total phosphate

# Constants
BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube"
OUTPUT_DIR = INPUT_DIR / "plate_designs_v3"
OUTPUT_DIR.mkdir(exist_ok=True)

VARIED_FILE = INPUT_DIR / "MP_latinhypercube_list_ranges_v3_PHOSPHATE_STOCK.txt"
FIXED_FILE = INPUT_DIR / "fixed_concentrations_FINAL.txt"

N_SAMPLES = 240
N_PLATES = 3
WELLS_PER_PLATE = 96
CONTROLS_PER_PLATE = 4
SEED = 42


def print_section(title: str):
    """Print formatted section header."""
    print(f"\n{'=' * 80}")
    print(f"{title}")
    print(f"{'=' * 80}\n")


def calculate_individual_phosphates(total_phosphate: float) -> Tuple[float, float]:
    """
    Calculate individual phosphate concentrations from total using fixed ratio.

    Args:
        total_phosphate: Total phosphate concentration (mM)

    Returns:
        Tuple of (K₂HPO₄ concentration, NaH₂PO₄ concentration) in mM
    """
    k2hpo4 = K2HPO4_FRACTION * total_phosphate
    nah2po4 = NAH2PO4_FRACTION * total_phosphate
    return k2hpo4, nah2po4


def discretize_concentration_range(
    component: str, lower: float, upper: float, unit: str, n_levels: int = 4
) -> List[float]:
    """
    Discretize concentration range into n levels.

    Uses logarithmic spacing for wide ranges (ratio > 10),
    linear spacing for narrow ranges.
    """
    if lower == 0 and upper == 0:
        return [0] * n_levels

    log_ratio = upper / lower if lower > 0 else float('inf')

    if log_ratio > 10:
        # Wide range → logarithmic spacing
        if lower == 0:
            if n_levels == 1:
                levels = [0]
            else:
                levels = [0] + list(np.logspace(np.log10(upper/100), np.log10(upper), n_levels-1))
        else:
            levels = np.logspace(np.log10(lower), np.log10(upper), n_levels)
    else:
        # Narrow range → linear spacing
        levels = np.linspace(lower, upper, n_levels)

    return [round(float(x), 6) for x in levels]


def step1_load_and_validate() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Step 1: Load and validate LHS design files."""
    print_section("Step 1: Load and Validate LHS Design Files (v3 - Phosphate Stock)")

    # Load varied components
    varied_df = pd.read_csv(VARIED_FILE, sep='\t', comment='#')
    print(f"✓ Loaded varied components: {len(varied_df)} components")
    print(varied_df[['Component', 'Lower_Bound', 'Upper_Bound', 'Unit']])

    # Validate that Total_Phosphate is present
    if 'Total_Phosphate' not in varied_df['Component'].values:
        raise ValueError("ERROR: 'Total_Phosphate' not found in varied components!")

    print("\n✓ PHOSPHATE STOCK APPROACH:")
    print("  Total_Phosphate will be varied, individual phosphates calculated using fixed ratio:")
    print(f"  K₂HPO₄·3H₂O = {K2HPO4_FRACTION:.4f} × [Total_Phosphate]")
    print(f"  NaH₂PO₄·H₂O = {NAH2PO4_FRACTION:.4f} × [Total_Phosphate]")

    # Load fixed components
    fixed_df = pd.read_csv(FIXED_FILE, sep='\t', comment='#')
    print(f"\n✓ Loaded fixed components: {len(fixed_df)} components")
    print(fixed_df[['Component', 'Fixed_Concentration', 'Unit']].head())

    print(f"\n✓ Total components: {len(varied_df) + len(fixed_df)} ({len(varied_df)} varied + {len(fixed_df)} fixed)")

    return varied_df, fixed_df


def step2_discretize_ranges(varied_df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    """Step 2: Discretize concentration ranges."""
    print_section("Step 2: Discretize Concentration Ranges")

    discretized = {}

    for _, row in varied_df.iterrows():
        component = row['Component']
        lower = row['Lower_Bound']
        upper = row['Upper_Bound']
        unit = row['Unit']

        # Adjust n_levels based on component importance
        if component in ['NdCl₃·6H₂O', 'Methanol', 'PQQ']:
            n_levels = 5  # Critical components
        elif component in ['Succinate']:
            n_levels = 3  # Optional component
        elif component == 'Total_Phosphate':
            n_levels = 5  # Important - more levels for phosphate exploration
        else:
            n_levels = 4  # Standard

        levels = discretize_concentration_range(component, lower, upper, unit, n_levels)

        discretized[component] = {
            'levels': levels,
            'unit': unit,
            'n_levels': n_levels,
            'lower': lower,
            'upper': upper
        }

        print(f"{component}: {n_levels} levels")
        if component == 'Total_Phosphate':
            print(f"  [{', '.join([f'{x:.4g}' for x in levels])}] {unit} (combined phosphate stock)")
            # Show what this means for individual phosphates
            for level in levels[:3]:  # Show first 3 examples
                k2, na = calculate_individual_phosphates(level)
                print(f"    @ {level:.2f} mM total: K₂HPO₄={k2:.3f} mM, NaH₂PO₄={na:.3f} mM")
            if len(levels) > 3:
                print("    ...")
        else:
            print(f"  [{', '.join([f'{x:.4g}' for x in levels])}] {unit}")

    # Calculate total combinations
    total_combinations = np.prod([d['n_levels'] for d in discretized.values()])
    print(f"\n✓ Total possible combinations: {total_combinations:,}")
    print(f"✓ Sampling {N_SAMPLES} conditions from this space")

    return discretized


def step3_generate_lhs_samples(discretized: Dict[str, Dict[str, Any]]) -> pd.DataFrame:
    """Step 3: Generate Latin Hypercube Samples."""
    print_section("Step 3: Generate Latin Hypercube Samples")

    n_components = len(discretized)
    components = list(discretized.keys())

    # Generate LHS in unit hypercube
    sampler = LatinHypercube(d=n_components, seed=SEED)
    lhs_continuous = sampler.random(n=N_SAMPLES)

    print(f"✓ Generated {N_SAMPLES} continuous LHS samples in {n_components}D space")

    # Map to discrete levels
    samples = []
    for sample_idx, sample in enumerate(lhs_continuous):
        condition = {}
        for i, component in enumerate(components):
            levels = discretized[component]['levels']
            level_idx = int(sample[i] * len(levels))
            if level_idx >= len(levels):
                level_idx = len(levels) - 1

            concentration = levels[level_idx]

            # For Total_Phosphate, also calculate individual phosphates
            if component == 'Total_Phosphate':
                k2hpo4, nah2po4 = calculate_individual_phosphates(concentration)
                condition[component] = {
                    'concentration': concentration,
                    'unit': discretized[component]['unit'],
                    'K2HPO4_concentration': k2hpo4,
                    'NaH2PO4_concentration': nah2po4
                }
            else:
                condition[component] = {
                    'concentration': concentration,
                    'unit': discretized[component]['unit']
                }

        samples.append(condition)

    # Convert to DataFrame
    samples_data = []
    for idx, sample in enumerate(samples):
        row = {'sample_id': idx + 1}
        for component, data in sample.items():
            row[f"{component}_conc"] = data['concentration']
            row[f"{component}_unit"] = data['unit']
            # Add individual phosphates if present
            if 'K2HPO4_concentration' in data:
                row['K2HPO4_conc'] = data['K2HPO4_concentration']
                row['NaH2PO4_conc'] = data['NaH2PO4_concentration']
        samples_data.append(row)

    lhs_samples_df = pd.DataFrame(samples_data)

    # Check for duplicates
    conc_cols = [col for col in lhs_samples_df.columns if col.endswith('_conc') and 'K2HPO4' not in col and 'NaH2PO4' not in col]
    n_unique = lhs_samples_df[conc_cols].drop_duplicates().shape[0]
    n_duplicates = len(lhs_samples_df) - n_unique

    print(f"✓ Unique samples: {n_unique}/{len(lhs_samples_df)}")
    if n_duplicates > 0:
        print(f"⚠️  Duplicates found: {n_duplicates} (will be removed)")
        lhs_samples_df = lhs_samples_df.drop_duplicates(subset=conc_cols, keep='first').reset_index(drop=True)
        lhs_samples_df['sample_id'] = range(1, len(lhs_samples_df) + 1)

    return lhs_samples_df


def step4_apply_constraints(lhs_samples_df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict]]:
    """Step 4: Apply design constraints."""
    print_section("Step 4: Apply Design Constraints")

    valid_samples = []
    invalid_samples = []

    for idx, row in lhs_samples_df.iterrows():
        # Extract concentrations
        total_phosphate = row['Total_Phosphate_conc']
        nh4_so4 = row['(NH₄)₂SO₄_conc']
        citrate = row['Sodium citrate_conc']
        nd = row['NdCl₃·6H₂O_conc']
        succinate = row['Succinate_conc']
        methanol = row['Methanol_conc']

        valid = True
        reason = "Valid"

        # Constraint 1: High P + High Nd → Need high citrate
        if total_phosphate > 10 and nd > 5:
            if citrate < 1:
                valid = False
                reason = f"Precipitation risk: High P ({total_phosphate:.1f} mM) + High Nd ({nd:.1f} µM) + Low citrate ({citrate:.3f} mM)"

        # Constraint 2: Minimum buffering capacity
        if total_phosphate < 2 and citrate < 0.1:
            valid = False
            reason = f"Insufficient buffering: Low P ({total_phosphate:.1f} mM) + Low citrate ({citrate:.3f} mM)"

        # Constraint 3: Osmolarity (rough estimate) - RELAXED to 800 mOsm
        osmolarity = total_phosphate * 3  # Phosphates dissociate
        osmolarity += nh4_so4 * 3  # Ammonium sulfate
        osmolarity += citrate * 4  # Citrate dissociation

        if osmolarity > 800:
            valid = False
            reason = f"Hyperosmotic: {osmolarity:.0f} mOsm"

        # Constraint 4: C:N ratio - RELAXED to 2-100
        cn_ratio = (methanol + succinate) / nh4_so4 if nh4_so4 > 0 else 999
        if not (2 < cn_ratio < 100):
            valid = False
            reason = f"C:N ratio out of range: {cn_ratio:.1f} (should be 2-100)"

        if valid:
            valid_samples.append(row)
        else:
            invalid_samples.append({'sample_id': row['sample_id'], 'reason': reason})

    valid_df = pd.DataFrame(valid_samples).reset_index(drop=True)

    print(f"✓ Valid samples: {len(valid_df)}/{len(lhs_samples_df)} ({100*len(valid_df)/len(lhs_samples_df):.1f}%)")
    print(f"✗ Invalid samples: {len(invalid_samples)}")

    if invalid_samples:
        print("\nInvalid sample reasons:")
        reason_counts = {}
        for inv in invalid_samples[:10]:
            reason_key = inv['reason'].split(':')[0]
            reason_counts[reason_key] = reason_counts.get(reason_key, 0) + 1
        for reason, count in reason_counts.items():
            print(f"  - {reason}: {count} samples")

    if len(valid_df) < N_SAMPLES:
        print(f"\n⚠️  Only {len(valid_df)} valid samples (need {N_SAMPLES})")
        print(f"   Using all {len(valid_df)} valid samples")
    else:
        valid_df = valid_df.iloc[:N_SAMPLES].reset_index(drop=True)
        print(f"\n✓ Selected first {N_SAMPLES} valid samples")

    return valid_df, invalid_samples


def step5_add_fixed_components(valid_df: pd.DataFrame, fixed_df: pd.DataFrame) -> List[Dict]:
    """Step 5: Add fixed components to create complete formulations."""
    print_section("Step 5: Add Fixed Components")

    complete_formulations = []

    for idx, row in valid_df.iterrows():
        formulation = {
            'condition_id': f"LHS_v3_{idx+1:03d}",
            'varied_components': {},
            'fixed_components': {},
            'phosphate_stock': {}  # New: Track phosphate stock details
        }

        # Add varied components
        for col in valid_df.columns:
            if col.endswith('_conc') and col not in ['sample_id', 'K2HPO4_conc', 'NaH2PO4_conc']:
                component = col.replace('_conc', '')
                unit_col = f"{component}_unit"

                # Special handling for Total_Phosphate
                if component == 'Total_Phosphate':
                    formulation['phosphate_stock'] = {
                        'total_concentration': row[col],
                        'unit': row[unit_col],
                        'K2HPO4_concentration': row['K2HPO4_conc'],
                        'NaH2PO4_concentration': row['NaH2PO4_conc'],
                        'ratio': f"1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f}",
                        'note': f'Fixed ratio phosphate stock: {K2HPO4_FRACTION:.1%} K₂HPO₄ + {NAH2PO4_FRACTION:.1%} NaH₂PO₄'
                    }
                    # Also add to varied components for backwards compatibility
                    formulation['varied_components'][component] = {
                        'concentration': row[col],
                        'unit': row[unit_col]
                    }
                else:
                    formulation['varied_components'][component] = {
                        'concentration': row[col],
                        'unit': row[unit_col] if unit_col in row else 'unknown'
                    }

        # Add fixed components
        for _, fix_row in fixed_df.iterrows():
            component = fix_row['Component']
            formulation['fixed_components'][component] = {
                'concentration': fix_row['Fixed_Concentration'],
                'unit': fix_row['Unit'],
                'role': fix_row.get('Role', '')
            }

        complete_formulations.append(formulation)

    n_varied = len(complete_formulations[0]['varied_components'])
    n_fixed = len(complete_formulations[0]['fixed_components'])

    print(f"✓ Created {len(complete_formulations)} complete formulations")
    print(f"✓ Components per formulation: {n_varied + n_fixed} ({n_varied} varied + {n_fixed} fixed)")
    print(f"✓ Phosphate stock: Fixed ratio (1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f}) across all conditions")

    return complete_formulations


def step6_assign_to_plates(formulations: List[Dict]) -> List[Dict]:
    """Step 6: Assign formulations to 96-well plates."""
    print_section("Step 6: Assign to 96-Well Plates")

    conditions_per_plate = WELLS_PER_PLATE - CONTROLS_PER_PLATE
    plates = []

    for plate_num in range(N_PLATES):
        plate = {
            'plate_id': f"Plate_{plate_num+1}_v3",
            'layout': {},
            'controls': {}
        }

        # Assign controls to corners
        plate['controls']['A1'] = {'type': 'negative', 'description': 'No inoculum'}
        plate['controls']['A12'] = {'type': 'negative', 'description': 'No inoculum'}
        plate['controls']['H1'] = {'type': 'media', 'description': 'Standard MP medium'}
        plate['controls']['H12'] = {'type': 'media', 'description': 'Standard MP medium'}

        # Assign conditions
        start_idx = plate_num * conditions_per_plate
        end_idx = min(start_idx + conditions_per_plate, len(formulations))

        condition_idx = 0
        for row in 'ABCDEFGH':
            for col in range(1, 13):
                well = f"{row}{col}"

                if well in plate['controls']:
                    continue

                global_idx = start_idx + condition_idx
                if global_idx < end_idx:
                    plate['layout'][well] = {
                        'condition_id': formulations[global_idx]['condition_id'],
                        'formulation': formulations[global_idx]
                    }
                    condition_idx += 1

        plates.append(plate)
        print(f"Plate {plate_num+1}: {condition_idx} conditions + {len(plate['controls'])} controls")

    total_conditions = sum(len(p['layout']) for p in plates)
    total_controls = sum(len(p['controls']) for p in plates)
    print(f"\n✓ Total: {total_conditions} conditions + {total_controls} controls across {N_PLATES} plates")

    return plates


def step7_calculate_stock_solutions(formulations: List[Dict]) -> Dict[str, Dict]:
    """Step 7: Calculate stock solutions."""
    print_section("Step 7: Calculate Stock Solutions")

    component_concentrations = {}

    # Collect all unique concentrations for varied components
    for formulation in formulations:
        for component, details in formulation['varied_components'].items():
            if component not in component_concentrations:
                component_concentrations[component] = set()
            component_concentrations[component].add(details['concentration'])

    # Build stocks dictionary
    stocks = {}
    for component, concentrations in component_concentrations.items():
        sorted_concs = sorted(concentrations)
        stocks[component] = {
            'unique_levels': sorted_concs,
            'n_levels': len(sorted_concs),
            'stock_concentrations_10x': [c * 10 for c in sorted_concs],
            'unit': formulations[0]['varied_components'][component]['unit']
        }

    # Add phosphate stock details
    if 'Total_Phosphate' in stocks:
        stocks['Total_Phosphate']['note'] = f'Combined phosphate stock: {K2HPO4_FRACTION:.1%} K₂HPO₄ + {NAH2PO4_FRACTION:.1%} NaH₂PO₄'
        stocks['Total_Phosphate']['composition'] = {
            'K2HPO4_fraction': K2HPO4_FRACTION,
            'NaH2PO4_fraction': NAH2PO4_FRACTION,
            'ratio': f"1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f}"
        }

    print(f"✓ Stock solutions calculated for {len(stocks)} varied components\n")

    print("PHOSPHATE STOCK (Combined):")
    if 'Total_Phosphate' in stocks:
        details = stocks['Total_Phosphate']
        print(f"  Total Phosphate: {details['n_levels']} unique concentrations")
        print(f"  Range: {details['unique_levels'][0]:.4g} - {details['unique_levels'][-1]:.4g} {details['unit']}")
        print(f"  Composition: {K2HPO4_FRACTION:.1%} K₂HPO₄ + {NAH2PO4_FRACTION:.1%} NaH₂PO₄")
        print(f"  Ratio: 1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f} (K:Na)")

    print("\nOTHER COMPONENTS:")
    for component, details in stocks.items():
        if component != 'Total_Phosphate':
            print(f"{component}: {details['n_levels']} unique concentrations")
            print(f"  Working: [{', '.join([f'{x:.4g}' for x in details['unique_levels'][:5]])}{'...' if len(details['unique_levels']) > 5 else ''}] {details['unit']}")

    return stocks


def step8_export_files(plates: List[Dict], formulations: List[Dict], stocks: Dict[str, Dict], fixed_df: pd.DataFrame):
    """Step 8: Export all layouts and protocols."""
    print_section("Step 8: Export All Layouts and Protocols")

    # Export 1: Plate layouts
    for plate in plates:
        plate_file = OUTPUT_DIR / f"{plate['plate_id']}_layout.csv"

        layout_df = pd.DataFrame(index=list('ABCDEFGH'), columns=range(1, 13))

        for well, details in plate['layout'].items():
            row = well[0]
            col = int(well[1:])
            layout_df.loc[row, col] = details['condition_id']

        for well, details in plate['controls'].items():
            row = well[0]
            col = int(well[1:])
            layout_df.loc[row, col] = f"CTRL_{details['type'].upper()}"

        layout_df.to_csv(plate_file)
        print(f"✓ Exported: {plate_file.name}")

    # Export 2: Complete formulations (JSON)
    formulations_file = OUTPUT_DIR / "complete_formulations_v3.json"
    with open(formulations_file, 'w') as f:
        json.dump(formulations, f, indent=2)
    print(f"✓ Exported: {formulations_file.name}")

    # Export 3: Phosphate stock recipe (TSV)
    phosphate_stock_file = OUTPUT_DIR / "phosphate_stock_recipe.tsv"
    phosphate_stock_data = []

    if 'Total_Phosphate' in stocks:
        for i, conc in enumerate(stocks['Total_Phosphate']['unique_levels']):
            k2hpo4 = conc * K2HPO4_FRACTION
            nah2po4 = conc * NAH2PO4_FRACTION
            phosphate_stock_data.append({
                'Level': i + 1,
                'Total_Phosphate_mM': conc,
                'K2HPO4_mM': k2hpo4,
                'NaH2PO4_mM': nah2po4,
                'Stock_10x_Total_mM': conc * 10,
                'Stock_10x_K2HPO4_mM': k2hpo4 * 10,
                'Stock_10x_NaH2PO4_mM': nah2po4 * 10,
                'Ratio': f"1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f}"
            })

    if phosphate_stock_data:
        phosphate_df = pd.DataFrame(phosphate_stock_data)
        phosphate_df.to_csv(phosphate_stock_file, sep='\t', index=False)
        print(f"✓ Exported: {phosphate_stock_file.name} (PHOSPHATE STOCK RECIPES)")

    # Export 4: Other stock solutions (TSV)
    stock_file = OUTPUT_DIR / "other_stock_solutions.tsv"
    stock_rows = []
    for component, details in stocks.items():
        if component != 'Total_Phosphate':  # Exclude phosphate (has its own file)
            for i, conc in enumerate(details['unique_levels']):
                stock_rows.append({
                    'Component': component,
                    'Level': i + 1,
                    'Working_Concentration': conc,
                    'Stock_10x_Concentration': details['stock_concentrations_10x'][i],
                    'Unit': details['unit']
                })
    stock_df = pd.DataFrame(stock_rows)
    stock_df.to_csv(stock_file, sep='\t', index=False)
    print(f"✓ Exported: {stock_file.name}")

    # Export 5: Fixed components
    fixed_export_file = OUTPUT_DIR / "fixed_components.tsv"
    fixed_df.to_csv(fixed_export_file, sep='\t', index=False)
    print(f"✓ Exported: {fixed_export_file.name}")

    # Export 6: Pipetting protocol
    pipetting_file = OUTPUT_DIR / "pipetting_protocol.csv"
    pipetting_rows = []
    for plate in plates:
        for well, details in sorted(plate['layout'].items()):
            formulation = details['formulation']
            row_data = {
                'Plate': plate['plate_id'],
                'Well': well,
                'Condition_ID': details['condition_id']
            }

            # Add phosphate stock info
            if 'phosphate_stock' in formulation:
                phos = formulation['phosphate_stock']
                row_data['Total_Phosphate_mM'] = f"{phos['total_concentration']}"
                row_data['K2HPO4_mM'] = f"{phos['K2HPO4_concentration']:.3f}"
                row_data['NaH2PO4_mM'] = f"{phos['NaH2PO4_concentration']:.3f}"

            # Add other varied components
            for component, data in formulation['varied_components'].items():
                if component != 'Total_Phosphate':
                    row_data[component] = f"{data['concentration']} {data['unit']}"

            pipetting_rows.append(row_data)

    pipetting_df = pd.DataFrame(pipetting_rows)
    pipetting_df.to_csv(pipetting_file, index=False)
    print(f"✓ Exported: {pipetting_file.name}")

    # Export 7: Data collection template
    data_template_file = OUTPUT_DIR / "data_collection_template.csv"
    template_rows = []
    timepoints = ['8h', '24h', '32h']
    for plate in plates:
        for well in sorted(plate['layout'].keys()) + sorted(plate['controls'].keys()):
            for tp in timepoints:
                template_rows.append({
                    'Plate': plate['plate_id'],
                    'Well': well,
                    'Timepoint': tp,
                    'OD600': '',
                    'A652_Arsenazo': '',
                    'Nd_Concentration_uM': '',
                    'Notes': ''
                })
    template_df = pd.DataFrame(template_rows)
    template_df.to_csv(data_template_file, index=False)
    print(f"✓ Exported: {data_template_file.name}")

    # Export 8: README
    readme_file = OUTPUT_DIR / "README.md"
    readme_content = f"""# Latin Hypercube 96-Well Plate Design (v3 - Phosphate Stock)

**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Target organism:** Methylorubrum extorquens AM-1 (SAMN31331780)
**Experimental design:** Latin Hypercube Sampling (LHS)
**Version:** 3.0 - Phosphate Stock Constraint

## Major Change in v3: Phosphate Stock Approach

Instead of varying K₂HPO₄·3H₂O and NaH₂PO₄·H₂O independently, this version:

1. **Uses a FIXED ratio phosphate stock solution**
   - Ratio: 1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f} (K₂HPO₄:NaH₂PO₄)
   - Based on baseline MP medium (1.45 mM : 1.88 mM)

2. **Varies only TOTAL PHOSPHATE CONCENTRATION**
   - Range: 1-40 mM
   - Individual phosphates calculated from total using fixed ratio

3. **Simplifies stock preparation**
   - One combined phosphate stock instead of two separate stocks
   - Maintains constant pH buffering ratio
   - Eliminates K/Na confounding effects

### Phosphate Stock Composition

For any total phosphate concentration `[P_total]`:
- K₂HPO₄·3H₂O = {K2HPO4_FRACTION:.4f} × [P_total] ({K2HPO4_FRACTION:.1%} of total)
- NaH₂PO₄·H₂O = {NAH2PO4_FRACTION:.4f} × [P_total] ({NAH2PO4_FRACTION:.1%} of total)

See `phosphate_stock_recipe.tsv` for exact recipes at each concentration level.

## Files in this directory

### Phosphate Stock (NEW!)
- `phosphate_stock_recipe.tsv` - **Combined phosphate stock recipes with fixed ratio**

### Plate Layouts
- `Plate_1_v3_layout.csv` - Well assignments for plate 1 (8×12 grid)
- `Plate_2_v3_layout.csv` - Well assignments for plate 2
- `Plate_3_v3_layout.csv` - Well assignments for plate 3

### Formulations
- `complete_formulations_v3.json` - All {len(formulations)} formulations with full details
- `fixed_components.tsv` - Components fixed across all conditions
- `other_stock_solutions.tsv` - Stock preparation recipes (10× concentrates) for non-phosphate components

### Protocols
- `pipetting_protocol.csv` - Well-by-well component concentrations (includes calculated K₂HPO₄ and NaH₂PO₄ values)
- `data_collection_template.csv` - Template for recording measurements
- `preparation_protocol_v3.md` - Step-by-step laboratory protocol with phosphate stock instructions

## Design Summary

**Plates:** {N_PLATES} × 96-well deep well plates
**Conditions:** {len(formulations)} unique medium formulations
**Controls:** {N_PLATES * CONTROLS_PER_PLATE} total ({CONTROLS_PER_PLATE} per plate)
**Varied components:** 8 (Total Phosphate + 7 others)
**Fixed components:** {len(fixed_df)}

### Varied Components

1. **Total_Phosphate** (1-40 mM) - Fixed ratio: {K2HPO4_FRACTION:.1%} K₂HPO₄ + {NAH2PO4_FRACTION:.1%} NaH₂PO₄
2. (NH₄)₂SO₄ (1-100 mM)
3. Sodium citrate (0.01-10 mM)
4. CoCl₂·6H₂O (0.01-100 µM)
5. NdCl₃·6H₂O (0.5-10 µM)
6. Succinate (0-150 mM)
7. Methanol (15-500 mM)
8. PQQ (0-1000 nM)

## Advantages of Phosphate Stock Approach

1. **Simpler preparation:** One phosphate stock instead of two
2. **Constant buffering:** pH buffering capacity proportional to total phosphate
3. **No K/Na confounding:** K and Na concentrations always in fixed ratio
4. **Better space coverage:** 8D space instead of 9D (more samples per dimension)
5. **Practical:** Matches how medium would be prepared in practice

## Control Wells

Each plate has 4 control wells:
- **A1, A12:** Negative controls (no inoculum)
- **H1, H12:** Media controls (standard MP medium with baseline phosphate ratio)

## Usage

1. Review `preparation_protocol_v3.md` for detailed instructions
2. Prepare **combined phosphate stock** using `phosphate_stock_recipe.tsv`
3. Prepare other stock solutions from `other_stock_solutions.tsv`
4. Follow `pipetting_protocol.csv` for plate setup
5. Record data using `data_collection_template.csv`

## Important Notes

- All phosphate concentrations maintain the fixed 1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f} ratio
- Individual K₂HPO₄ and NaH₂PO₄ values are calculated and shown in pipetting protocol
- Stock preparation is simpler: one combined phosphate stock
- pH buffering capacity is proportional to total phosphate across all conditions

---

**Version:** 3.0
**Date:** {datetime.now().strftime('%Y-%m-%d')}
"""
    with open(readme_file, 'w') as f:
        f.write(readme_content)
    print(f"✓ Exported: {readme_file.name}")

    print(f"\n✓ All files exported to: {OUTPUT_DIR}")


def main():
    """Main execution function."""
    print("\n" + "="*80)
    print("LATIN HYPERCUBE 96-WELL PLATE DESIGN GENERATOR (v3)")
    print("Target: Methylorubrum extorquens AM-1")
    print("Design: 240 conditions across 3 plates")
    print("PHOSPHATE STOCK CONSTRAINT: Fixed ratio, variable total concentration")
    print("="*80)

    # Execute all steps
    varied_df, fixed_df = step1_load_and_validate()
    discretized = step2_discretize_ranges(varied_df)
    lhs_samples_df = step3_generate_lhs_samples(discretized)
    valid_df, invalid_samples = step4_apply_constraints(lhs_samples_df)
    formulations = step5_add_fixed_components(valid_df, fixed_df)
    plates = step6_assign_to_plates(formulations)
    stocks = step7_calculate_stock_solutions(formulations)
    step8_export_files(plates, formulations, stocks, fixed_df)

    # Final summary
    print_section("DESIGN COMPLETE - Summary")
    print(f"✓ Generated {len(formulations)} unique medium formulations")
    print(f"✓ Phosphate stock: Fixed ratio 1:{NAH2PO4_FRACTION/K2HPO4_FRACTION:.2f} (K₂HPO₄:NaH₂PO₄)")
    print(f"✓ Assigned to {len(plates)} × 96-well plates")
    print(f"✓ Total wells: {len(plates) * WELLS_PER_PLATE} ({sum(len(p['layout']) for p in plates)} conditions + {sum(len(p['controls']) for p in plates)} controls)")
    print(f"✓ Varied components: {len(discretized)} (Total Phosphate + 7 others)")
    print(f"✓ Fixed components: {len(fixed_df)}")
    print(f"\n✓ All files exported to: {OUTPUT_DIR}")
    print("\nNext steps:")
    print("1. Review README.md in output directory")
    print("2. Prepare combined phosphate stock from phosphate_stock_recipe.tsv")
    print("3. Prepare other stock solutions from other_stock_solutions.tsv")
    print("4. Follow pipetting_protocol.csv for plate setup")
    print("5. Record data using data_collection_template.csv")
    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    main()
