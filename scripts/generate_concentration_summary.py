#!/usr/bin/env python3
"""
Generate concentration summary document for v6 LHS design.

Lists all unique concentration values for each varied component
with counts and statistical summaries.

Author: Claude Code
Date: 2026-01-21
"""

import json
import numpy as np
from pathlib import Path
from collections import Counter

# Paths
BASE_DIR = Path(__file__).resolve().parents[1]
INPUT_FILE = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v6/complete_formulations_v6.json"
OUTPUT_FILE = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v6/CONCENTRATION_SUMMARY_v6.md"

def main():
    print("=" * 80)
    print("Generating Concentration Summary for v6")
    print("=" * 80)

    # Load formulations
    print("\n[1/2] Loading v6 formulations...")
    with open(INPUT_FILE, 'r') as f:
        formulations = json.load(f)

    print(f"✓ Loaded {len(formulations)} formulations")

    # Extract unique conditions (remove replicates)
    unique_conditions = {}
    for f in formulations:
        cond_num = f['v6_condition_number']
        if cond_num not in unique_conditions:
            unique_conditions[cond_num] = f

    unique_formulations = list(unique_conditions.values())
    print(f"✓ Extracted {len(unique_formulations)} unique conditions")

    # Extract concentrations
    print("\n[2/2] Analyzing concentrations...")

    components = {
        'Total_Phosphate': {'unit': 'mM', 'label': 'Total Phosphate', 'values': []},
        '(NH₄)₂SO₄': {'unit': 'mM', 'label': '(NH₄)₂SO₄', 'values': []},
        'CoCl₂·6H₂O': {'unit': 'µM', 'label': 'CoCl₂·6H₂O', 'values': []},
        'Succinate': {'unit': 'mM', 'label': 'Succinate', 'values': []},
        'Methanol': {'unit': 'mM', 'label': 'Methanol', 'values': []},
        'PQQ': {'unit': 'nM', 'label': 'PQQ', 'values': []}
    }

    for f in unique_formulations:
        varied = f['varied_components']
        components['Total_Phosphate']['values'].append(varied['Total_Phosphate']['concentration'])
        components['(NH₄)₂SO₄']['values'].append(varied['(NH₄)₂SO₄']['concentration'])
        components['CoCl₂·6H₂O']['values'].append(varied['CoCl₂·6H₂O']['concentration'])
        components['Succinate']['values'].append(varied['Succinate']['concentration'])
        components['Methanol']['values'].append(varied['Methanol']['concentration'])
        components['PQQ']['values'].append(varied['PQQ']['concentration'])

    # Generate markdown
    with open(OUTPUT_FILE, 'w') as f:
        f.write("# Concentration Summary - LHS Design v6\n\n")
        f.write("**Design ID:** v6\n")
        f.write("**Date:** 2026-01-21\n")
        f.write(f"**Unique Conditions:** {len(unique_formulations)}\n")
        f.write("**Replicates per Condition:** 4\n")
        f.write(f"**Total Wells:** {len(formulations)}\n\n")
        f.write("---\n\n")

        f.write("## Summary Statistics\n\n")
        f.write("| Component | Unit | Min | Max | Mean | Median | Std Dev | Unique Values |\n")
        f.write("|-----------|------|-----|-----|------|--------|---------|---------------|\n")

        for comp_name, comp_data in components.items():
            vals = np.array(comp_data['values'])
            unique_vals = len(set(vals))

            f.write(f"| {comp_data['label']} | {comp_data['unit']} | "
                   f"{vals.min():.3f} | {vals.max():.3f} | "
                   f"{vals.mean():.3f} | {np.median(vals):.3f} | "
                   f"{vals.std():.3f} | {unique_vals} |\n")

        f.write("\n---\n\n")

        # Detailed lists for each component
        for comp_name, comp_data in components.items():
            f.write(f"## {comp_data['label']} ({comp_data['unit']})\n\n")

            vals = comp_data['values']
            unique_vals = sorted(set(vals))
            val_counts = Counter(vals)

            f.write(f"**Range:** {min(vals):.6f} - {max(vals):.6f} {comp_data['unit']}\n")
            f.write(f"**Number of unique values:** {len(unique_vals)}\n")
            f.write(f"**Total conditions tested:** {len(vals)}\n\n")

            f.write("### All Concentration Values\n\n")
            f.write("| # | Concentration | Count | % of Total |\n")
            f.write("|---|---------------|-------|------------|\n")

            for i, val in enumerate(unique_vals, 1):
                count = val_counts[val]
                pct = (count / len(vals)) * 100
                f.write(f"| {i} | {val:.6f} | {count} | {pct:.1f}% |\n")

            f.write("\n")

            # Quartile breakdown
            f.write("### Distribution by Quartile\n\n")
            q1, q2, q3 = np.percentile(vals, [25, 50, 75])

            quartiles = {
                f"Q1 (≤{q1:.3f})": [v for v in vals if v <= q1],
                f"Q2 ({q1:.3f}-{q2:.3f})": [v for v in vals if q1 < v <= q2],
                f"Q3 ({q2:.3f}-{q3:.3f})": [v for v in vals if q2 < v <= q3],
                f"Q4 (>{q3:.3f})": [v for v in vals if v > q3]
            }

            for q_label, q_vals in quartiles.items():
                f.write(f"- **{q_label}:** {len(q_vals)} conditions\n")

            f.write("\n---\n\n")

        # Fixed components summary
        f.write("## Fixed Components\n\n")
        f.write("The following components are held constant across all conditions:\n\n")

        f.write("| Component | Concentration | Unit | Role |\n")
        f.write("|-----------|--------------|------|------|\n")
        f.write("| PIPES | 20.0 | mM | pH buffer |\n")
        f.write("| MgCl₂·6H₂O | 0.5 | mM | Essential cofactor |\n")
        f.write("| CaCl₂·2H₂O | 0.0 | µM | Excluded |\n")
        f.write("| ZnSO₄·7H₂O | 5.0 | µM | Essential trace |\n")
        f.write("| MnCl₂·4H₂O | 2.0 | µM | Essential trace |\n")
        f.write("| FeSO₄·7H₂O | 8.0 | µM | Essential trace |\n")
        f.write("| (NH₄)₆Mo₇O₂₄·4H₂O | 0.05 | µM | Trace element |\n")
        f.write("| CuSO₄·5H₂O | 0.5 | µM | Trace element |\n")
        f.write("| Na₂WO₄·2H₂O | 0.05 | µM | Trace element |\n")
        f.write("| Thiamin·HCl | 0.5 | µM | Vitamin |\n")
        f.write("| Biotin | 0.05 | µM | Vitamin |\n")

        f.write("\n---\n\n")

        # Phosphate detail
        f.write("## Phosphate Stock Details\n\n")
        f.write("Total phosphate is split into K₂HPO₄·3H₂O and NaH₂PO₄·H₂O using a fixed 1:1.30 ratio:\n\n")

        f.write("| Total Phosphate (mM) | K₂HPO₄ (mM) | NaH₂PO₄ (mM) | K₂HPO₄ % | NaH₂PO₄ % |\n")
        f.write("|----------------------|-------------|--------------|----------|----------|\n")

        # Show a few examples
        example_totals = [0.5, 1.58, 5.0, 15.8, 50.0]
        for total_p in example_totals:
            k2hpo4 = 0.4348 * total_p
            nah2po4 = 0.5652 * total_p
            f.write(f"| {total_p:.2f} | {k2hpo4:.4f} | {nah2po4:.4f} | 43.48% | 56.52% |\n")

        f.write("\n**Calculation:**\n")
        f.write("- K₂HPO₄·3H₂O = 0.4348 × [Total_Phosphate]\n")
        f.write("- NaH₂PO₄·H₂O = 0.5652 × [Total_Phosphate]\n\n")

        f.write("---\n\n")

        # Condition examples
        f.write("## Example Conditions\n\n")
        f.write("### Condition 1 (Low Phosphate, Low PQQ)\n\n")

        example_cond = unique_formulations[0]
        varied = example_cond['varied_components']

        f.write("| Component | Concentration | Unit |\n")
        f.write("|-----------|--------------|------|\n")
        f.write(f"| Total Phosphate | {varied['Total_Phosphate']['concentration']:.3f} | mM |\n")
        f.write(f"| (NH₄)₂SO₄ | {varied['(NH₄)₂SO₄']['concentration']:.3f} | mM |\n")
        f.write(f"| CoCl₂·6H₂O | {varied['CoCl₂·6H₂O']['concentration']:.3f} | µM |\n")
        f.write(f"| Succinate | {varied['Succinate']['concentration']:.3f} | mM |\n")
        f.write(f"| Methanol | {varied['Methanol']['concentration']:.3f} | mM |\n")
        f.write(f"| PQQ | {varied['PQQ']['concentration']:.3f} | nM ({varied['PQQ']['concentration']/1000:.3f} µM) |\n")

        f.write("\n### Condition 35 (Mid-Range)\n\n")

        example_cond = unique_formulations[34]
        varied = example_cond['varied_components']

        f.write("| Component | Concentration | Unit |\n")
        f.write("|-----------|--------------|------|\n")
        f.write(f"| Total Phosphate | {varied['Total_Phosphate']['concentration']:.3f} | mM |\n")
        f.write(f"| (NH₄)₂SO₄ | {varied['(NH₄)₂SO₄']['concentration']:.3f} | mM |\n")
        f.write(f"| CoCl₂·6H₂O | {varied['CoCl₂·6H₂O']['concentration']:.3f} | µM |\n")
        f.write(f"| Succinate | {varied['Succinate']['concentration']:.3f} | mM |\n")
        f.write(f"| Methanol | {varied['Methanol']['concentration']:.3f} | mM |\n")
        f.write(f"| PQQ | {varied['PQQ']['concentration']:.3f} | nM ({varied['PQQ']['concentration']/1000:.3f} µM) |\n")

        f.write("\n### Condition 69 (High Phosphate, High PQQ)\n\n")

        example_cond = unique_formulations[-1]
        varied = example_cond['varied_components']

        f.write("| Component | Concentration | Unit |\n")
        f.write("|-----------|--------------|------|\n")
        f.write(f"| Total Phosphate | {varied['Total_Phosphate']['concentration']:.3f} | mM |\n")
        f.write(f"| (NH₄)₂SO₄ | {varied['(NH₄)₂SO₄']['concentration']:.3f} | mM |\n")
        f.write(f"| CoCl₂·6H₂O | {varied['CoCl₂·6H₂O']['concentration']:.3f} | µM |\n")
        f.write(f"| Succinate | {varied['Succinate']['concentration']:.3f} | mM |\n")
        f.write(f"| Methanol | {varied['Methanol']['concentration']:.3f} | mM |\n")
        f.write(f"| PQQ | {varied['PQQ']['concentration']:.3f} | nM ({varied['PQQ']['concentration']/1000:.3f} µM) |\n")

        f.write("\n---\n\n")
        f.write("**Document Version:** 1.0\n")
        f.write("**Date:** 2026-01-21\n")
        f.write("**Design ID:** v6\n")

    print(f"✓ Saved concentration summary to {OUTPUT_FILE.name}")
    print("\n✓ Concentration summary generation complete")

if __name__ == "__main__":
    main()
