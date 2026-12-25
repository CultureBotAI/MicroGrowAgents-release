#!/usr/bin/env python
"""
Advanced gap-filling using COBRApy's gapfilling algorithm.

This uses a universal reaction database to find and add missing reactions.
"""

import cobra
from cobra import Model
from cobra.flux_analysis import gapfill
from pathlib import Path


def load_model(model_path: Path) -> Model:
    """Load model from SBML file."""
    print(f"Loading model from {model_path}...")
    model = cobra.io.read_sbml_model(str(model_path))
    print(f"  Reactions: {len(model.reactions)}")
    print(f"  Metabolites: {len(model.metabolites)}")
    return model


def perform_gapfilling(model: Model) -> list:
    """
    Use COBRApy's gapfilling to add missing reactions.

    This uses the BiGG universal model as the source of reactions.
    """
    print("\nPerforming gap-filling...")
    print("Loading universal model (BiGG database)...")

    try:
        # Load universal model from BiGG
        universal = cobra.io.load_model("universal")
        print(f"  Universal model: {len(universal.reactions)} reactions")

    except Exception as e:
        print(f"Could not load universal model: {e}")
        print("Trying alternative approach with E. coli as template...")
        universal = cobra.io.load_model("iML1515")

    # Ensure model has biomass objective
    if not model.objective or model.objective.expression == 0:
        print("Error: Model needs a biomass objective for gap-filling")
        return []

    print(f"Current objective: {model.objective}")
    print(f"Objective value before gap-filling: {model.slim_optimize()}")

    # Perform gap-filling
    print("\nSearching for reactions to add...")

    try:
        solution = gapfill(model, universal, demand_reactions=False)

        # Get the reactions that were added
        added_reactions = [rxn for rxn in solution[0]]

        print("\n✓ Gap-filling complete!")
        print(f"  Reactions to add: {len(added_reactions)}")

        if added_reactions:
            print("\nReactions to be added:")
            for i, rxn in enumerate(added_reactions[:10], 1):  # Show first 10
                print(f"  {i}. {rxn.id}: {rxn.reaction}")
            if len(added_reactions) > 10:
                print(f"  ... and {len(added_reactions) - 10} more")

        return added_reactions

    except Exception as e:
        print(f"Gap-filling failed: {e}")
        print("\nTrying manual gap-filling approach...")
        return manual_gapfill(model, universal)


def manual_gapfill(model: Model, universal: Model) -> list:
    """
    Manual gap-filling by trying to add reactions systematically.
    """
    print("Manual gap-filling approach:")

    # Start with essential pathways for growth
    essential_pathways = [
        # Glycolysis
        'PGI', 'PFK', 'FBA', 'TPI', 'GAPD', 'PGK', 'PGM', 'ENO', 'PYK',
        # TCA cycle
        'CS', 'ACONTa', 'ACONTb', 'ICDHyr', 'AKGDH', 'SUCOAS', 'SUCD1i', 'FUM', 'MDH',
        # Pentose phosphate
        'G6PDH2r', 'PGL', 'GND', 'RPE', 'RPI', 'TKT1', 'TALA', 'TKT2',
        # ATP synthase
        'ATPS4r',
        # Electron transport
        'NADH16', 'CYTBO3', 'ATPM',
    ]

    added = []
    for rxn_id in essential_pathways:
        if rxn_id not in model.reactions and rxn_id in universal.reactions:
            rxn = universal.reactions.get_by_id(rxn_id).copy()
            model.add_reactions([rxn])
            added.append(rxn)

    print(f"Added {len(added)} essential reactions")
    return added


def test_gapfilled_model(model: Model) -> dict:
    """Test if gap-filled model can grow."""
    print("\nTesting gap-filled model...")

    try:
        solution = model.optimize()

        result = {
            'status': solution.status,
            'objective_value': solution.objective_value,
            'success': solution.status == 'optimal' and solution.objective_value > 1e-6
        }

        if result['success']:
            print("✓ Gap-filled model can grow!")
            print(f"  Growth rate: {solution.objective_value:.6f} h⁻¹")

            # Show some active fluxes
            print("\n  Top 5 active reactions:")
            fluxes = solution.fluxes[solution.fluxes.abs() > 1e-6].abs().sort_values(ascending=False)
            for rxn_id in list(fluxes.index[:5]):
                flux = fluxes[rxn_id]
                rxn = model.reactions.get_by_id(rxn_id)
                print(f"    {rxn_id}: {flux:.3f} ({rxn.name})")

        else:
            print("✗ Model still cannot grow")
            print(f"  Status: {solution.status}")

        return result

    except Exception as e:
        print(f"✗ Error during optimization: {e}")
        return {'status': 'error', 'error': str(e), 'success': False}


def save_model(model: Model, output_path: Path):
    """Save model in SBML format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cobra.io.write_sbml_model(model, str(output_path))
    print(f"\n✓ Model saved to: {output_path}")


def main():
    """Main workflow."""
    # Configuration
    input_model = Path("data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml")
    output_model = Path("data/processed/models/cobrapy/SAMN31331780_final_model.xml")

    print("="*60)
    print("ADVANCED GAP-FILLING")
    print("="*60)

    # Step 1: Load model
    model = load_model(input_model)

    # Check if model has objective
    if not list(model.objective.variables):
        print("\nAdding objective function...")
        if 'BIOMASS_Mextorquens' in model.reactions:
            model.objective = 'BIOMASS_Mextorquens'
        else:
            print("Error: No biomass reaction found!")
            return

    # Step 2: Perform gap-filling
    added_reactions = perform_gapfilling(model)

    if added_reactions:
        print(f"\n✓ Added {len(added_reactions)} reactions through gap-filling")

    # Step 3: Test gap-filled model
    result = test_gapfilled_model(model)

    # Step 4: Save final model
    save_model(model, output_model)

    # Summary
    print("\n" + "="*60)
    print("FINAL MODEL SUMMARY")
    print("="*60)
    print(f"Input: {input_model}")
    print(f"Output: {output_model}")
    print(f"Reactions: {len(model.reactions)} (+{len(added_reactions)} from gap-filling)")
    print(f"Metabolites: {len(model.metabolites)}")
    print(f"Genes: {len(model.genes)}")
    print(f"Growth test: {'PASS ✓' if result['success'] else 'FAIL ✗'}")
    if result['success']:
        print(f"Growth rate: {result['objective_value']:.6f} h⁻¹")
    print("="*60)


if __name__ == "__main__":
    main()
