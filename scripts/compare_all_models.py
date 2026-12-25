#!/usr/bin/env python
"""
Compare all generated metabolic models for SAMN31331780.

This script loads and tests all models to compare:
- Growth rates
- Model size (reactions, metabolites, genes)
- FBA capabilities
- File size
"""

import cobra
from pathlib import Path
from tabulate import tabulate


def test_model(model_path: Path) -> dict:
    """Load and test a model."""
    try:
        model = cobra.io.read_sbml_model(str(model_path))

        # Set minimal medium
        medium_rxns = {
            'EX_co2_e': 1000,
            'EX_glc__D_e': 10,
            'EX_h2o_e': 1000,
            'EX_h_e': 1000,
            'EX_nh4_e': 1000,
            'EX_o2_e': 1000,
            'EX_pi_e': 1000,
        }

        for rxn_id, flux in medium_rxns.items():
            if rxn_id in model.reactions:
                model.reactions.get_by_id(rxn_id).lower_bound = -flux

        # Test aerobic growth
        solution = model.optimize()

        # Test anaerobic growth
        anaerobic_growth = 0
        if solution.status == 'optimal':
            with model:
                if 'EX_o2_e' in model.reactions:
                    model.reactions.EX_o2_e.lower_bound = 0
                    anaerobic_solution = model.optimize()
                    if anaerobic_solution.status == 'optimal':
                        anaerobic_growth = anaerobic_solution.objective_value

        # Get file size
        size_mb = model_path.stat().st_size / (1024 * 1024)

        return {
            'name': model_path.stem,
            'file_size_mb': size_mb,
            'reactions': len(model.reactions),
            'metabolites': len(model.metabolites),
            'genes': len(model.genes),
            'aerobic_growth': solution.objective_value if solution.status == 'optimal' else 0,
            'anaerobic_growth': anaerobic_growth,
            'status': solution.status,
            'functional': solution.status == 'optimal' and solution.objective_value > 1e-6
        }

    except Exception as e:
        return {
            'name': model_path.stem,
            'file_size_mb': model_path.stat().st_size / (1024 * 1024) if model_path.exists() else 0,
            'reactions': 0,
            'metabolites': 0,
            'genes': 0,
            'aerobic_growth': 0,
            'anaerobic_growth': 0,
            'status': f'Error: {str(e)[:50]}',
            'functional': False
        }


def main():
    """Main comparison."""
    models_dir = Path("data/processed/models/cobrapy")

    print("="*80)
    print("METABOLIC MODEL COMPARISON FOR SAMN31331780")
    print("="*80)
    print()

    # Find all models
    model_paths = sorted(models_dir.glob("SAMN31331780_*.xml"))

    if not model_paths:
        print("No models found!")
        return

    print(f"Found {len(model_paths)} models\n")

    # Test all models
    results = []
    for model_path in model_paths:
        print(f"Testing {model_path.name}...")
        result = test_model(model_path)
        results.append(result)

    # Sort by functional status and growth rate
    results.sort(key=lambda x: (x['functional'], x['aerobic_growth']), reverse=True)

    # Create comparison table
    print("\n" + "="*80)
    print("MODEL COMPARISON TABLE")
    print("="*80)
    print()

    table_data = []
    for r in results:
        table_data.append([
            r['name'].replace('SAMN31331780_', ''),
            f"{r['file_size_mb']:.1f}",
            r['reactions'],
            r['metabolites'],
            r['genes'],
            f"{r['aerobic_growth']:.4f}",
            f"{r['anaerobic_growth']:.4f}",
            '✓' if r['functional'] else '✗'
        ])

    headers = [
        'Model', 'Size (MB)', 'Reactions', 'Metabolites', 'Genes',
        'Aerobic (h⁻¹)', 'Anaerobic (h⁻¹)', 'Functional'
    ]

    print(tabulate(table_data, headers=headers, tablefmt='grid'))

    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)

    functional_models = [r for r in results if r['functional']]
    print(f"\nFunctional models: {len(functional_models)}/{len(results)}")

    if functional_models:
        print("\nRecommended models:")
        for i, model in enumerate(functional_models[:3], 1):
            print(f"\n{i}. {model['name']}")
            print(f"   Growth rate: {model['aerobic_growth']:.4f} h⁻¹ (aerobic), {model['anaerobic_growth']:.4f} h⁻¹ (anaerobic)")
            print(f"   Size: {model['reactions']} reactions, {model['metabolites']} metabolites")
            print(f"   File size: {model['file_size_mb']:.1f} MB")

            # Recommendations
            if 'proxy' in model['name']:
                print("   Use case: FBA validation, method development")
            elif 'full_template' in model['name']:
                print("   Use case: Comprehensive organism model, all pathways")
            elif 'core' in model['name']:
                print("   Use case: Fast simulations, core metabolism")

    print("\n" + "="*80)


if __name__ == "__main__":
    main()
