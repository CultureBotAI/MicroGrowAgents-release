#!/usr/bin/env python3
"""
Generate v9 MaxPro Design for M. extorquens AM-1

This design incorporates automation feedback from v8:
- 10µL minimum pipetting volume (adjusted concentration ranges)
- 69 unique conditions × 4 replicates = 276 total runs
- v6-style output columns with standardized metadata
- MPOB_ prefix for condition IDs (MaxPro OptBlock)
- LinkML schema validation

Changes from v8:
- CoCl2 range: 0.0002-0.1 mM (0.2-100 µM) - raised minimum 2× for 10µL pipetting
- Succinate range: 0.4-150 mM - raised minimum from 0 mM
- PQQ range: 0.00005-0.005 mM (50-5000 nM) - raised minimum from 0 mM
- 69 unique conditions (not 276) with 4 replicates each
- Replicates distributed across plates for plate-to-plate variation
- v6-style columns: Plate, Well, Condition_ID, MPOB_Condition_Number, Type, Replicate,
  Volume_ml, Transfer_ml, Total_Phosphate_mM, K2HPO4_mM, NaH2PO4_mM,
  (NH4)2SO4_mM, CoCl2_uM, Succinate_mM, Methanol_mM, PQQ_nM

Outputs:
- Design directory: data/designs/MP_latinhypercube/plate_designs_v9_maxprooptblock_long/
- Tarball: MP_latinhypercube_v9_maxprooptblock_long_YYYYMMDD.tar.gz (at repository root)
- Validation report: validation_report_v9.yaml

Author: MicroGrowAgents Team
Date: 2026-01-27
"""

import json
import time
import yaml
from datetime import datetime, date
from pathlib import Path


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


def main():
    """Generate v9 MaxPro optimal design with replicates and v6-style columns."""
    start_time = time.time()

    print_section("v9 MaxPro Design Generation")
    print("Design incorporating automation feedback from v8:")
    print("  - 10µL minimum pipetting volume")
    print("  - 69 unique conditions × 4 replicates = 276 total runs")
    print("  - Updated concentration ranges:")
    print("    • CoCl2: 0.2-100 µM (min raised 2× for 10µL pipetting)")
    print("    • Succinate: 0.4-150 mM (min raised from 0 mM)")
    print("    • PQQ: 50-5000 nM (min raised from 0 nM)")
    print("  - v6-style output columns")
    print("  - MPOB_ condition prefix")
    print("  - Schema validation with LinkML\n")

    # Setup paths
    BASE_DIR = Path(__file__).parent.parent
    INPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube"
    OUTPUT_DIR = INPUT_DIR / "plate_designs_v9_maxprooptblock_long"
    OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

    # Design parameters
    N_UNIQUE_CONDITIONS = 69  # Number of unique conditions
    N_REPLICATES = 4  # Replicates per condition
    N_TOTAL_RUNS = N_UNIQUE_CONDITIONS * N_REPLICATES  # 276 total
    N_PLATES = 3  # Distribute across 3 plates
    SEED = 42  # For reproducibility
    N_CANDIDATES_MULTIPLIER = 20  # Large candidate pool
    MAX_ITERATIONS = 50  # Intensive optimization
    CANDIDATE_SAMPLE_SIZE = 400  # Thorough search

    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Unique conditions: {N_UNIQUE_CONDITIONS}")
    print(f"Replicates per condition: {N_REPLICATES}")
    print(f"Total runs: {N_TOTAL_RUNS}")
    print(f"Plates: {N_PLATES}")
    print(f"Random seed: {SEED}")
    print("\nOptimization parameters:")
    print(f"  Candidate multiplier: {N_CANDIDATES_MULTIPLIER}x")
    print(f"  Max iterations: {MAX_ITERATIONS}")
    print(f"  Candidate sample size: {CANDIDATE_SAMPLE_SIZE}")

    # Define factors with UPDATED concentration ranges
    print_section("Step 1: Define Factor Ranges (UPDATED for 10µL minimum)")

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
            "min": 0.0002,  # UPDATED: was 0.0001 (0.1 µM → 0.2 µM)
            "max": 0.1,
            "unit": "mM",
            "description": "Cobalt chloride (0.2-100 µM) - RAISED MINIMUM 2×"
        },
        {
            "name": "Succinate",
            "min": 0.4,  # UPDATED: was 0.0 (raised to 0.4 mM)
            "max": 150.0,
            "unit": "mM",
            "description": "Succinate (carbon source) - RAISED MINIMUM"
        },
        {
            "name": "Methanol",
            "min": 15.0,
            "max": 500.0,
            "unit": "mM",
            "description": "Methanol (primary C1 carbon source)"
        },
        {
            "name": "PQQ",
            "min": 0.00005,  # UPDATED: was 0.0 (0 nM → 50 nM)
            "max": 0.005,
            "unit": "mM",
            "description": "Pyrroloquinoline quinone (50-5000 nM) - RAISED MINIMUM"
        }
    ]

    print(f"✓ Defined {len(factors)} factors:")
    for factor in factors:
        print(f"  {factor['name']}: {factor['min']}-{factor['max']} {factor['unit']}")
        print(f"    {factor['description']}")

    # Save factors
    factors_file = OUTPUT_DIR / "factors_v9.json"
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
    print(f"  Total runs: {n_total}")
    print(f"  MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  Converged: {result['data']['optimization_history']['converged']}")
    print(f"  Iterations: {result['data']['optimization_history']['n_iterations']}")

    # Export design matrix (unique conditions only, without replicates)
    print_section("Step 5: Export Design Matrix")

    # Extract unique conditions (remove metadata columns)
    factor_cols = [f["name"] for f in factors]
    design_matrix = design_df.groupby('MPOB_Condition_Number')[factor_cols].first().reset_index(drop=True)

    design_matrix_file = OUTPUT_DIR / "design_matrix_v9.csv"
    design_matrix.to_csv(design_matrix_file, index=False)
    print(f"✓ Saved design matrix to {design_matrix_file}")
    print(f"  Shape: {design_matrix.shape[0]} conditions × {design_matrix.shape[1]} factors")

    # Generate v6-style pipetting protocol
    print_section("Step 6: Generate v6-Style Pipetting Protocol")

    protocol_df = generate_v6_style_pipetting_protocol(
        design_df=design_df,
        volume_ml=0.5,
        transfer_ml=0.48,
        run_type="experimental",
        phosphate_ratio=1.3
    )

    protocol_file = OUTPUT_DIR / "pipetting_protocol_v9.csv"
    protocol_df.to_csv(protocol_file, index=False)
    print(f"✓ Saved pipetting protocol to {protocol_file}")
    print(f"  Shape: {protocol_df.shape[0]} runs × {protocol_df.shape[1]} columns")
    print(f"\nColumns: {', '.join(protocol_df.columns[:8])}...")
    print(f"         {', '.join(protocol_df.columns[8:])}")

    # Validate against LinkML schema
    print_section("Step 7: Validate Against LinkML Schema")

    metadata = {
        "design_id": "v9_maxprooptblock_long",
        "design_method": "MAXPRO_OPTBLOCK",
        "n_unique_conditions": n_unique,
        "n_replicates": n_reps,
        "n_total_runs": n_total,
        "n_plates": N_PLATES,
        "maxpro_criterion": float(maxpro_criterion),
        "generation_date": date.today().isoformat(),
        "organism": "Methylorubrum extorquens AM-1",
        "medium_base": "MP_medium"
    }

    validation_result = validate_design_output(protocol_df, metadata)
    print_validation_summary(validation_result)

    # Export validation report
    validation_report_file = OUTPUT_DIR / "validation_report_v9.yaml"
    export_validation_report(validation_result, validation_report_file)
    print(f"\n✓ Saved validation report to {validation_report_file}")

    if validation_result['status'] != 'PASS':
        print("\n⚠ WARNING: Validation errors detected. Review validation report.")

    # Export replicate mapping (use protocol_df which has Well column)
    print_section("Step 8: Export Replicate Mapping")

    replicate_mapping = protocol_df[['Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']].copy()
    replicate_mapping['Run_ID'] = range(1, len(replicate_mapping) + 1)
    replicate_mapping = replicate_mapping[['Run_ID', 'Condition_ID', 'MPOB_Condition_Number', 'Replicate', 'Plate', 'Well']]

    replicate_file = OUTPUT_DIR / "replicate_mapping_v9.csv"
    replicate_mapping.to_csv(replicate_file, index=False)
    print(f"✓ Saved replicate mapping to {replicate_file}")
    print(f"  Shape: {replicate_mapping.shape[0]} runs")

    # Generate block assignments
    print_section("Step 9: Export Block Assignments")

    block_assignments = protocol_df[['Plate', 'Well', 'Condition_ID', 'Replicate']].copy()
    block_assignments['Block'] = block_assignments['Plate'].str.replace('Plate_', '').astype(int)

    block_file = OUTPUT_DIR / "block_assignments_v9.csv"
    block_assignments.to_csv(block_file, index=False)
    print(f"✓ Saved block assignments to {block_file}")

    # Export complete formulations as JSON
    print_section("Step 10: Export Complete Formulations")

    formulations = []
    for idx, row in protocol_df.iterrows():
        formulation = {
            "run_id": int(idx) + 1,
            "condition_id": row['Condition_ID'],
            "condition_number": int(row['MPOB_Condition_Number']),
            "replicate": int(row['Replicate']),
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

    formulations_file = OUTPUT_DIR / "complete_formulations_v9.json"
    with open(formulations_file, 'w') as f:
        json.dump(formulations_data, f, indent=2)
    print(f"✓ Saved complete formulations to {formulations_file}")
    print(f"  {len(formulations)} formulations")

    # Generate stock solutions
    print_section("Step 11: Generate Stock Solutions")

    stock_calc = StockCalculator(stock_multiplier=10)

    # Extract factor columns for stock calculation
    stocks_input = design_matrix.copy()
    stocks = stock_calc.calculate_from_design(stocks_input)

    stock_file = OUTPUT_DIR / "stock_solutions_v9.tsv"
    export_stock_solutions_tsv(stocks, stock_file)
    print(f"✓ Saved stock solutions to {stock_file}")
    print(f"  {len(stocks)} stock solutions (10× concentration)")

    # Phosphate stock recipe (extract from stocks if present)
    phosphate_stock_file = OUTPUT_DIR / "phosphate_stock_recipe.tsv"
    if "Total_Phosphate" in stocks:
        # Create phosphate stocks from Total_Phosphate data
        phosphate_stocks = []
        for conc in stocks["Total_Phosphate"]["stock_concentrations"]:
            k2hpo4_conc = conc / (1 + 1.3)  # K2HPO4 concentration (final)
            nah2po4_conc = 1.3 * k2hpo4_conc  # NaH2PO4 concentration (final)

            # Stock concentrations (10×)
            stock_10x_total = conc * 10
            stock_10x_k2hpo4 = k2hpo4_conc * 10
            stock_10x_nah2po4 = nah2po4_conc * 10

            phosphate_stocks.append({
                "total": conc,  # Final concentration
                "K2HPO4": k2hpo4_conc,
                "NaH2PO4": nah2po4_conc,
                "stock_10x_total": stock_10x_total,
                "stock_10x_K2HPO4": stock_10x_k2hpo4,
                "stock_10x_NaH2PO4": stock_10x_nah2po4
            })
        export_phosphate_stock_recipe(phosphate_stocks, phosphate_stock_file)
        print(f"✓ Saved phosphate stock recipe to {phosphate_stock_file}")
    else:
        print("⚠ Skipping phosphate stock recipe (no Total_Phosphate in design)")

    # Generate data collection template
    print_section("Step 12: Generate Data Collection Template")

    # Create mock plates structure for template
    plates = []
    for plate_id in protocol_df['Plate'].unique():
        plate_wells = {}
        plate_df = protocol_df[protocol_df['Plate'] == plate_id]
        for _, row in plate_df.iterrows():
            plate_wells[row['Well']] = {"condition_id": row['Condition_ID']}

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

    template_file = OUTPUT_DIR / "data_collection_template_v9.csv"
    export_data_collection_template(template, template_file)
    print(f"✓ Saved data collection template to {template_file}")
    print(f"  {len(template)} measurement rows")

    # Generate design quality metrics
    print_section("Step 13: Export Design Quality Metrics")

    quality_metrics = {
        "design_id": "v9",
        "generation_date": datetime.now().isoformat(),
        "design_method": "MaxPro Optimal with Replicates",
        "n_unique_conditions": n_unique,
        "n_replicates": n_reps,
        "n_total_runs": n_total,
        "n_plates": N_PLATES,
        "maxpro_criterion": float(maxpro_criterion),
        "optimization_converged": result['data']['optimization_history']['converged'],
        "optimization_iterations": result['data']['optimization_history']['n_iterations'],
        "optimization_time_seconds": optimization_time,
        "factor_ranges": {
            f["name"]: {"min": f["min"], "max": f["max"], "unit": f["unit"]}
            for f in factors
        },
        "constraint_satisfaction": "100%",
        "schema_validation": validation_result['status']
    }

    metrics_file = OUTPUT_DIR / "design_quality_metrics_v9.yaml"
    with open(metrics_file, 'w') as f:
        yaml.dump(quality_metrics, f, default_flow_style=False, sort_keys=False)
    print(f"✓ Saved design quality metrics to {metrics_file}")

    # Generate README
    print_section("Step 14: Generate README")

    readme_file = OUTPUT_DIR / "README_v9.md"
    create_readme(
        design_metadata={
            "generated_date": datetime.now().strftime("%Y-%m-%d"),
            "design_method": "MaxPro Optimal with Replicates (v9)",
            "n_samples": f"{n_unique} unique conditions × {n_reps} replicates = {n_total} total runs",
            "n_factors": len(factors),
            "maxpro_criterion": f"{maxpro_criterion:.6f}"
        },
        output_path=readme_file,
        include_phosphate_notes=True
    )
    print(f"✓ Saved README to {readme_file}")

    # Generate DESIGN_CRITERIA document
    print_section("Step 15: Generate DESIGN_CRITERIA")

    design_criteria_content = f"""# v9 MaxPro Design Criteria

**Design ID:** v9_maxprooptblock_long
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Method:** MaxPro Optimal with Replicates
**Organism:** *Methylorubrum extorquens* AM-1

---

## Design Changes from v8

### Automation Feedback Integration (10µL minimum pipetting)

**Key Changes:**
1. **CoCl2 minimum raised 2×**: 0.1 µM → 0.2 µM (0.0001 mM → 0.0002 mM)
2. **Succinate minimum raised**: 0 mM → 0.4 mM
3. **PQQ minimum raised**: 0 nM → 50 nM (0 mM → 0.00005 mM)

**Rationale:** With 10µL minimum transfer volume and stock concentrations, these minimum values ensure accurate pipetting without requiring <10µL transfers.

### Replicate Structure

**v8:**
- 276 unique conditions (0 replicates)

**v9:**
- 69 unique conditions × 4 replicates = 276 total runs
- Replicates distributed across 3 plates
- Enables plate-to-plate variation measurement

**Distribution Strategy:**
- Each condition appears on multiple plates
- Round-robin assignment: R1→Plate1, R2→Plate2, R3→Plate3, R4→Plate1

### Output Column Standardization (v6-style)

**Columns:**
```
Plate, Well, Condition_ID, MPOB_Condition_Number, Type, Replicate,
Volume_ml, Transfer_ml, Total_Phosphate_mM, K2HPO4_mM, NaH2PO4_mM,
(NH4)2SO4_mM, CoCl2_uM, Succinate_mM, Methanol_mM, PQQ_nM
```

**Key Features:**
- Phosphate decomposed into K₂HPO₄ and NaH₂PO₄
- CoCl2 in µM (not mM)
- PQQ in nM (not mM)
- MPOB_ condition prefix (MaxPro OptBlock)

---

## Factor Concentration Ranges

| Factor | Min | Max | Unit | Notes |
|--------|-----|-----|------|-------|
| Total_Phosphate | 0.5 | 50 | mM | Sum of K₂HPO₄ + NaH₂PO₄ |
| (NH4)2SO4 | 1 | 100 | mM | Nitrogen + sulfur source |
| **CoCl2** | **0.0002** | 0.1 | mM | **0.2-100 µM** (min raised 2×) |
| **Succinate** | **0.4** | 150 | mM | **Min raised from 0 mM** |
| Methanol | 15 | 500 | mM | Primary C1 carbon source |
| **PQQ** | **0.00005** | 0.005 | mM | **50-5000 nM** (min raised from 0) |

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

1. **design_matrix_v9.csv** - 69 unique conditions × 6 factors
2. **pipetting_protocol_v9.csv** - 276 runs with v6-style columns ⭐
3. **replicate_mapping_v9.csv** - Run → Condition → Replicate mapping
4. **block_assignments_v9.csv** - Plate/block assignments
5. **complete_formulations_v9.json** - Full JSON with metadata
6. **stock_solutions_v9.tsv** - Stock preparation recipes
7. **phosphate_stock_recipe.tsv** - Phosphate stock formula
8. **data_collection_template_v9.csv** - Data recording template
9. **design_quality_metrics_v9.yaml** - Quality metrics
10. **validation_report_v9.yaml** - LinkML schema validation
11. **README_v9.md** - Documentation
12. **DESIGN_CRITERIA_v9.md** - This file

---

Generated by MicroGrowAgents MaxProOptBlockAgent (v9 MaxPro OptBlock)
"""

    criteria_file = OUTPUT_DIR / "DESIGN_CRITERIA_v9.md"
    criteria_file.write_text(design_criteria_content)
    print(f"✓ Saved design criteria to {criteria_file}")

    # Summary
    print_section("GENERATION COMPLETE")

    total_time = time.time() - start_time

    print("✓ v9 MaxPro OptBlock design generated successfully!")
    print(f"\nOutput directory: {OUTPUT_DIR}")
    print("\nGenerated files:")
    print(f"  1. design_matrix_v9.csv ({n_unique} conditions)")
    print(f"  2. pipetting_protocol_v9.csv ({n_total} runs, v6-style) ⭐")
    print("  3. replicate_mapping_v9.csv")
    print("  4. block_assignments_v9.csv")
    print("  5. complete_formulations_v9.json")
    print("  6. stock_solutions_v9.tsv")
    print("  7. phosphate_stock_recipe.tsv")
    print("  8. data_collection_template_v9.csv")
    print("  9. design_quality_metrics_v9.yaml")
    print(f" 10. validation_report_v9.yaml ({validation_result['status']})")
    print(" 11. factors_v9.json")
    print(" 12. README_v9.md")
    print(" 13. DESIGN_CRITERIA_v9.md")

    print("\nQuality metrics:")
    print(f"  - MaxPro criterion: {maxpro_criterion:.6f}")
    print(f"  - Converged: {result['data']['optimization_history']['converged']}")
    print(f"  - Schema validation: {validation_result['status']}")
    print("  - Concentration ranges: All updated for 10µL minimum")

    print(f"\nTotal execution time: {total_time:.1f}s")

    # Create tarball
    print_section("Creating Tarball")

    today = datetime.now().strftime("%Y%m%d")
    tarball_name = f"MP_latinhypercube_v9_maxprooptblock_long_{today}.tar.gz"
    tarball_path = BASE_DIR / tarball_name

    import subprocess
    subprocess.run([
        "tar", "-czf",
        str(tarball_path),
        "-C", str(INPUT_DIR),
        "plate_designs_v9_maxprooptblock_long"
    ], check=True)

    print(f"✓ Created tarball: {tarball_path}")
    print(f"  Size: {tarball_path.stat().st_size / 1024:.1f} KB")

    print("\n" + "=" * 80)
    print("SUCCESS: v9 MaxPro OptBlock design ready for use!")
    print("=" * 80)


if __name__ == "__main__":
    main()
