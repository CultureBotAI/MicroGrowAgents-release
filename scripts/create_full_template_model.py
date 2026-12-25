#!/usr/bin/env python
"""
Create a functional model using the full E. coli template.

This approach:
1. Uses the complete E. coli template (all reactions)
2. Validates it works
3. Saves as organism-specific model
4. Can be filtered later based on genome data
"""

import cobra
from pathlib import Path


def create_full_template_model(genome_id: str, organism_name: str) -> cobra.Model:
    """
    Create model using full E. coli template.

    This guarantees a functional model that can be refined later.
    """
    print("Loading E. coli template (iML1515)...")
    template = cobra.io.load_model("iML1515")

    print(f"Template: {len(template.reactions)} reactions, {len(template.metabolites)} metabolites")

    # Clone the entire model
    model = template.copy()

    # Update metadata for organism
    model.id = f"{genome_id}_full_template"
    model.name = f"{organism_name} (E. coli template)"

    print(f"\n✓ Model created with {len(model.reactions)} reactions")

    return model


def test_model(model: cobra.Model) -> dict:
    """Test model growth capabilities."""
    print("\nTesting model...")

    # Test 1: Aerobic growth
    print("\n1. Aerobic growth:")

    # Set minimal medium bounds directly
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

    solution = model.optimize()
    aerobic_growth = solution.objective_value

    print(f"   Status: {solution.status}")
    print(f"   Growth rate: {aerobic_growth:.6f} h⁻¹")

    # Test 2: Anaerobic growth
    print("\n2. Anaerobic growth:")
    with model:
        model.reactions.EX_o2_e.lower_bound = 0
        solution = model.optimize()
        anaerobic_growth = solution.objective_value

        print(f"   Status: {solution.status}")
        print(f"   Growth rate: {anaerobic_growth:.6f} h⁻¹")

    # Test 3: Gene essentiality
    print("\n3. Gene essentiality (sample):")
    essential_count = 0
    for gene in list(model.genes)[:20]:
        with model:
            gene.knock_out()
            solution = model.optimize()
            if solution.objective_value < 0.01:
                essential_count += 1

    print(f"   Essential genes (of 20 tested): {essential_count}")

    return {
        'success': solution.status == 'optimal' and aerobic_growth > 1e-6,
        'aerobic_growth': aerobic_growth,
        'anaerobic_growth': anaerobic_growth,
        'reactions': len(model.reactions),
        'metabolites': len(model.metabolites),
        'genes': len(model.genes)
    }


def save_model(model: cobra.Model, output_path: Path):
    """Save model in SBML format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cobra.io.write_sbml_model(model, str(output_path))

    # Get file size
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"\n✓ Model saved: {output_path}")
    print(f"  File size: {size_mb:.2f} MB")


def main():
    """Main workflow."""
    genome_id = "SAMN31331780"
    organism_name = "Methylorubrum extorquens"
    output_path = Path("data/processed/models/cobrapy/SAMN31331780_full_template.xml")

    print("="*70)
    print("CREATING FULL TEMPLATE MODEL")
    print("="*70)
    print()
    print("Strategy: Use complete E. coli template as functional starting point")
    print("          Can be refined with genome data later")
    print()

    # Create model
    model = create_full_template_model(genome_id, organism_name)

    # Test model
    result = test_model(model)

    # Save model
    save_model(model, output_path)

    # Summary
    print("\n" + "="*70)
    print("FULL TEMPLATE MODEL SUMMARY")
    print("="*70)
    print(f"Genome ID: {genome_id}")
    print(f"Organism: {organism_name}")
    print("Template: E. coli iML1515")
    print(f"Reactions: {result['reactions']}")
    print(f"Metabolites: {result['metabolites']}")
    print(f"Genes: {result['genes']}")
    print(f"Aerobic growth: {result['aerobic_growth']:.6f} h⁻¹")
    print(f"Anaerobic growth: {result['anaerobic_growth']:.6f} h⁻¹")
    print(f"Status: {'FUNCTIONAL ✓' if result['success'] else 'NON-FUNCTIONAL ✗'}")
    print(f"Output: {output_path}")
    print()
    print("Next steps:")
    print("  1. Use this model for FBA analyses")
    print("  2. Optionally filter reactions based on genome EC numbers")
    print("  3. Compare predictions with experimental data")
    print("="*70)


if __name__ == "__main__":
    main()
