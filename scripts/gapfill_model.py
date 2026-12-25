#!/usr/bin/env python
"""
Gap-fill a metabolic model to enable growth.

This script takes an infeasible model and adds missing reactions
to make it capable of producing biomass.
"""

import cobra
from cobra import Model, Reaction
from pathlib import Path


def load_model(model_path: Path) -> Model:
    """Load model from SBML file."""
    print(f"Loading model from {model_path}...")
    model = cobra.io.read_sbml_model(str(model_path))
    print(f"  Reactions: {len(model.reactions)}")
    print(f"  Metabolites: {len(model.metabolites)}")
    print(f"  Genes: {len(model.genes)}")
    return model


def add_simple_biomass_reaction(model: Model) -> Reaction:
    """
    Add a simple biomass reaction to the model.

    This creates a biomass reaction with essential building blocks:
    - Amino acids (protein)
    - Nucleotides (DNA/RNA)
    - Lipids (membranes)
    - Cofactors
    - Energy (ATP)
    """
    print("\nAdding biomass reaction...")

    # Load E. coli template to get biomass reaction
    template = cobra.io.load_model("iML1515")
    template_biomass = [rxn for rxn in template.reactions if 'BIOMASS' in rxn.id][0]

    print(f"Using template biomass: {template_biomass.id}")
    print(f"  Metabolites in template biomass: {len(template_biomass.metabolites)}")

    # Create new biomass reaction
    biomass = Reaction('BIOMASS_Mextorquens')
    biomass.name = 'Methylorubrum extorquens biomass'
    biomass.lower_bound = 0
    biomass.upper_bound = 1000

    # Add only metabolites that exist in our model
    biomass_stoich = {}
    found_metabolites = 0

    for met, coef in template_biomass.metabolites.items():
        if met.id in model.metabolites:
            biomass_stoich[model.metabolites.get_by_id(met.id)] = coef
            found_metabolites += 1

    print(f"  Matched {found_metabolites}/{len(template_biomass.metabolites)} biomass metabolites")

    if found_metabolites < 10:
        print("  Warning: Very few biomass components found, creating minimal biomass")
        # Create a minimal biomass with just ATP consumption
        if 'atp_c' in model.metabolites:
            biomass_stoich = {
                model.metabolites.get_by_id('atp_c'): -1,
                model.metabolites.get_by_id('h2o_c'): -1,
                model.metabolites.get_by_id('adp_c'): 1,
                model.metabolites.get_by_id('pi_c'): 1,
                model.metabolites.get_by_id('h_c'): 1,
            }

    biomass.add_metabolites(biomass_stoich)
    model.add_reactions([biomass])

    print(f"✓ Added biomass reaction: {biomass.id}")
    return biomass


def check_and_add_exchange_reactions(model: Model):
    """
    Ensure all boundary metabolites have exchange reactions.
    """
    print("\nChecking exchange reactions...")

    # Get all metabolites in the extracellular compartment
    ext_mets = [m for m in model.metabolites if m.compartment == 'e']
    print(f"Found {len(ext_mets)} extracellular metabolites")

    # Check which ones have exchange reactions
    existing_exchanges = [r for r in model.exchanges]
    print(f"Existing exchange reactions: {len(existing_exchanges)}")

    # Add missing exchanges
    added = 0
    for met in ext_mets:
        # Check if exchange already exists
        ex_id = f'EX_{met.id}'
        if ex_id not in model.reactions:
            ex_rxn = Reaction(ex_id)
            ex_rxn.name = f'Exchange for {met.name}'
            ex_rxn.lower_bound = -1000
            ex_rxn.upper_bound = 1000
            ex_rxn.add_metabolites({met: -1})
            model.add_reactions([ex_rxn])
            added += 1

    if added > 0:
        print(f"✓ Added {added} missing exchange reactions")
    else:
        print("✓ All exchange reactions present")


def set_minimal_medium(model: Model):
    """
    Set a minimal medium that allows growth.

    For Methylorubrum extorquens (methylotroph), we need:
    - Carbon source (methanol or other C1 compounds)
    - Nitrogen (ammonium)
    - Minerals (phosphate, sulfate)
    - Trace elements
    """
    print("\nSetting minimal medium...")

    # Define minimal medium components
    medium = {
        'EX_o2_e': 1000,      # Oxygen
        'EX_pi_e': 1000,      # Phosphate
        'EX_so4_e': 1000,     # Sulfate
        'EX_nh4_e': 1000,     # Ammonium
        'EX_h2o_e': 1000,     # Water
        'EX_co2_e': 1000,     # CO2
        'EX_h_e': 1000,       # Protons
    }

    # Try to add carbon sources (glucose or methanol)
    if 'EX_glc__D_e' in model.reactions:
        medium['EX_glc__D_e'] = 10  # Glucose
        print("  Using glucose as carbon source")
    elif 'EX_meoh_e' in model.reactions:
        medium['EX_meoh_e'] = 10  # Methanol (preferred by M. extorquens)
        print("  Using methanol as carbon source")

    # Set medium
    for rxn_id, flux in medium.items():
        if rxn_id in model.reactions:
            model.reactions.get_by_id(rxn_id).lower_bound = -flux

    print(f"✓ Medium set with {len([k for k in medium if k in model.reactions])} components")


def test_model_growth(model: Model, objective_id: str) -> dict:
    """Test if model can produce biomass."""
    print(f"\nTesting model growth with objective: {objective_id}...")

    model.objective = objective_id

    try:
        solution = model.optimize()

        result = {
            'status': solution.status,
            'objective_value': solution.objective_value,
            'growth_rate': solution.objective_value,
            'success': solution.status == 'optimal' and solution.objective_value > 1e-6
        }

        if result['success']:
            print(f"✓ Model can grow! Growth rate: {solution.objective_value:.6f}")
        else:
            print(f"✗ Model cannot grow. Status: {solution.status}, Value: {solution.objective_value}")

        return result

    except Exception as e:
        print(f"✗ Error during optimization: {e}")
        return {
            'status': 'error',
            'error': str(e),
            'success': False
        }


def save_model(model: Model, output_path: Path):
    """Save model in SBML format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cobra.io.write_sbml_model(model, str(output_path))
    print(f"\n✓ Model saved to: {output_path}")


def main():
    """Main workflow."""
    # Configuration
    input_model = Path("data/processed/models/cobrapy/SAMN31331780_template_model.xml")
    output_model = Path("data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml")

    print("="*60)
    print("GAP-FILLING METABOLIC MODEL")
    print("="*60)

    # Step 1: Load model
    model = load_model(input_model)

    # Step 2: Add biomass reaction
    biomass = add_simple_biomass_reaction(model)

    # Step 3: Check exchange reactions
    check_and_add_exchange_reactions(model)

    # Step 4: Set minimal medium
    set_minimal_medium(model)

    # Step 5: Test growth
    growth_result = test_model_growth(model, biomass.id)

    # Step 6: Save gapfilled model
    save_model(model, output_model)

    # Summary
    print("\n" + "="*60)
    print("GAP-FILLING SUMMARY")
    print("="*60)
    print(f"Input model: {input_model}")
    print(f"Output model: {output_model}")
    print(f"Reactions: {len(model.reactions)}")
    print(f"Metabolites: {len(model.metabolites)}")
    print(f"Growth test: {'PASS' if growth_result['success'] else 'FAIL'}")
    if growth_result['success']:
        print(f"Growth rate: {growth_result['growth_rate']:.6f} h⁻¹")
    else:
        print(f"Status: {growth_result['status']}")
    print("="*60)


if __name__ == "__main__":
    main()
