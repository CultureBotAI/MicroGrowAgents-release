#!/usr/bin/env python
"""
Build a metabolic model using COBRApy template-based approach.

This script creates a genome-scale metabolic model for Methylorubrum extorquens
using EC numbers from the database and a template model as scaffold.
"""

import cobra
from cobra import Model, Reaction
import duckdb
from pathlib import Path


def load_ec_numbers_from_db(genome_id: str, db_path: Path) -> list:
    """Load EC numbers for the genome from database."""
    conn = duckdb.connect(str(db_path), read_only=True)

    query = """
    SELECT DISTINCT
        feature_id,
        ec_numbers,
        gene_symbol,
        product
    FROM genome_annotations
    WHERE genome_id = ?
    AND ec_numbers IS NOT NULL
    ORDER BY feature_id
    """

    results = conn.execute(query, [genome_id]).fetchall()
    conn.close()

    print(f"Found {len(results)} genes with EC annotations")

    ec_data = []
    for row in results:
        ec_list = row[1].split(';') if row[1] else []
        for ec in ec_list:
            ec = ec.strip()
            if ec and ec != '-':
                ec_data.append({
                    'gene_id': row[0],
                    'ec_number': ec,
                    'gene_name': row[2],
                    'product': row[3]
                })

    print(f"Extracted {len(ec_data)} EC number annotations")
    return ec_data


def create_model_from_template(genome_id: str, organism_name: str, ec_data: list) -> Model:
    """
    Create a draft metabolic model using E. coli as template.

    This is a simplified approach that:
    1. Starts with E. coli iML1515 template
    2. Filters reactions based on available EC numbers
    3. Creates a draft model for the organism
    """
    print("Loading E. coli template model (iML1515)...")
    template = cobra.io.load_model("iML1515")

    print(f"Template model: {len(template.reactions)} reactions, {len(template.metabolites)} metabolites")

    # Extract EC numbers from our genome
    genome_ecs = set(item['ec_number'] for item in ec_data)
    print(f"Genome has {len(genome_ecs)} unique EC numbers")

    # Create new model
    model = Model(f"{genome_id}_model")
    model.name = organism_name

    # Map template reactions to EC numbers and filter
    matched_reactions = []
    for rxn in template.reactions:
        # Check if reaction has EC number annotation
        if hasattr(rxn, 'annotation') and 'ec-code' in rxn.annotation:
            rxn_ecs = rxn.annotation['ec-code']
            if not isinstance(rxn_ecs, list):
                rxn_ecs = [rxn_ecs]

            # If any EC number matches, include reaction
            if any(ec in genome_ecs for ec in rxn_ecs):
                matched_reactions.append(rxn)

    print(f"Matched {len(matched_reactions)} reactions based on EC numbers")

    # Add matched reactions to new model (with their metabolites)
    model.add_reactions(matched_reactions)

    # Add exchange reactions for essential nutrients
    # (These allow nutrients to enter the system)
    essential_metabolites = [
        'glc__D_e',  # Glucose
        'o2_e',      # Oxygen
        'pi_e',      # Phosphate
        'so4_e',     # Sulfate
        'nh4_e',     # Ammonium
        'h2o_e',     # Water
        'co2_e',     # CO2
        'h_e',       # Protons
    ]

    for met_id in essential_metabolites:
        if met_id in template.metabolites:
            met = template.metabolites.get_by_id(met_id)
            if met not in model.metabolites:
                # Add exchange reaction
                ex_rxn = Reaction(f'EX_{met_id}')
                ex_rxn.name = f'Exchange reaction for {met.name}'
                ex_rxn.lower_bound = -1000  # Allow uptake
                ex_rxn.upper_bound = 1000   # Allow secretion
                ex_rxn.add_metabolites({met: -1})
                model.add_reactions([ex_rxn])

    # Copy objective from template (usually biomass)
    if template.objective:
        # Get objective reaction ID from template
        objective_rxns = [rxn for rxn in template.reactions if rxn.objective_coefficient != 0]
        if objective_rxns:
            objective_rxn_id = objective_rxns[0].id
            if objective_rxn_id in model.reactions:
                model.objective = objective_rxn_id
                print(f"Set objective to: {objective_rxn_id}")
            else:
                print("Warning: Template objective reaction not in filtered model")
                # Set a default objective if possible
                if matched_reactions:
                    model.objective = matched_reactions[0].id
        else:
            print("Warning: No objective found in template")
            if matched_reactions:
                model.objective = matched_reactions[0].id

    print("\nFinal model statistics:")
    print(f"  Reactions: {len(model.reactions)}")
    print(f"  Metabolites: {len(model.metabolites)}")
    print(f"  Genes: {len(model.genes)}")

    return model


def test_model_growth(model: Model) -> dict:
    """Test if model can produce biomass."""
    print("\nTesting model growth capability...")

    try:
        solution = model.optimize()

        result = {
            'status': solution.status,
            'objective_value': solution.objective_value,
            'growth_rate': solution.objective_value,
            'success': solution.status == 'optimal' and solution.objective_value > 1e-6
        }

        if result['success']:
            print(f"✓ Model is viable! Growth rate: {solution.objective_value:.4f}")
        else:
            print(f"✗ Model cannot grow. Status: {solution.status}")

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
    genome_id = "SAMN31331780"
    organism_name = "Methylorubrum extorquens NBC_00036"
    db_path = Path("data/processed/microgrow.duckdb")
    output_path = Path("data/processed/models/cobrapy/SAMN31331780_template_model.xml")

    print(f"Building metabolic model for {organism_name}")
    print(f"Genome ID: {genome_id}\n")

    # Step 1: Load EC numbers from database
    ec_data = load_ec_numbers_from_db(genome_id, db_path)

    if not ec_data:
        print("Error: No EC numbers found for this genome")
        return

    # Step 2: Build model from template
    model = create_model_from_template(genome_id, organism_name, ec_data)

    # Step 3: Test growth
    growth_result = test_model_growth(model)

    # Step 4: Save model
    save_model(model, output_path)

    # Summary
    print("\n" + "="*60)
    print("MODEL RECONSTRUCTION SUMMARY")
    print("="*60)
    print(f"Genome: {genome_id}")
    print(f"Organism: {organism_name}")
    print(f"EC annotations: {len(ec_data)}")
    print(f"Model reactions: {len(model.reactions)}")
    print(f"Model metabolites: {len(model.metabolites)}")
    print(f"Growth test: {'PASS' if growth_result['success'] else 'FAIL'}")
    if growth_result['success']:
        print(f"Growth rate: {growth_result['growth_rate']:.4f}")
    print(f"Output: {output_path}")
    print("="*60)


if __name__ == "__main__":
    main()
