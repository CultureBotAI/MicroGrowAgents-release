#!/usr/bin/env python
"""
Systematic gap-filling for metabolic models using COBRApy.

This script implements a multi-stage gap-filling approach:
1. Start with EC-filtered template model
2. Add essential pathways systematically
3. Add biomass precursors
4. Perform iterative gap-filling
5. Validate growth capability
"""

import cobra
from cobra import Model, Reaction
from pathlib import Path
import duckdb


def load_genome_data(genome_id: str, db_path: Path) -> dict:
    """Load genome annotations from database."""
    conn = duckdb.connect(str(db_path), read_only=True)

    # Get EC numbers
    ec_query = """
    SELECT DISTINCT ec_numbers
    FROM genome_annotations
    WHERE genome_id = ?
    AND ec_numbers IS NOT NULL
    """

    ec_results = conn.execute(ec_query, [genome_id]).fetchall()

    ec_set = set()
    for row in ec_results:
        if row[0]:
            for ec in row[0].split(';'):
                ec = ec.strip()
                if ec and ec != '-':
                    ec_set.add(ec)

    # Get organism info
    org_query = """
    SELECT organism_name
    FROM genome_metadata
    WHERE genome_id = ?
    """

    org_result = conn.execute(org_query, [genome_id]).fetchone()
    conn.close()

    return {
        'ec_numbers': ec_set,
        'organism_name': org_result[0] if org_result else genome_id
    }


def create_base_model(genome_id: str, genome_data: dict) -> Model:
    """Create base model from E. coli template filtered by EC numbers."""
    print("Loading E. coli template (iML1515)...")
    template = cobra.io.load_model("iML1515")

    print(f"Template: {len(template.reactions)} reactions, {len(template.metabolites)} metabolites")
    print(f"Genome: {len(genome_data['ec_numbers'])} EC numbers")

    # Create new model
    model = Model(f"{genome_id}_draft")
    model.name = genome_data['organism_name']

    # Add reactions matching EC numbers
    matched_rxns = []
    for rxn in template.reactions:
        if hasattr(rxn, 'annotation') and 'ec-code' in rxn.annotation:
            rxn_ecs = rxn.annotation['ec-code']
            if not isinstance(rxn_ecs, list):
                rxn_ecs = [rxn_ecs]

            if any(ec in genome_data['ec_numbers'] for ec in rxn_ecs):
                matched_rxns.append(rxn)

    print(f"Matched {len(matched_rxns)} reactions by EC numbers")
    model.add_reactions(matched_rxns)

    return model, template


def add_essential_pathways(model: Model, template: Model) -> int:
    """
    Add essential metabolic pathways required for growth.

    These are added regardless of EC match to ensure basic metabolism.
    """
    print("\nAdding essential pathways...")

    essential_pathways = {
        'Exchange reactions': [
            'EX_glc__D_e', 'EX_o2_e', 'EX_co2_e', 'EX_h2o_e', 'EX_h_e',
            'EX_nh4_e', 'EX_pi_e', 'EX_so4_e', 'EX_k_e', 'EX_mg2_e',
            'EX_ca2_e', 'EX_cl_e', 'EX_fe2_e', 'EX_fe3_e', 'EX_cu2_e',
            'EX_zn2_e', 'EX_mn2_e', 'EX_cobalt2_e', 'EX_mobd_e'
        ],
        'Transport': [
            'GLCpts', 'O2t', 'CO2t', 'H2Ot', 'NH4t', 'PIt2r', 'SO4t2',
            'Kt3', 'MG2t3', 'CA2t3'
        ],
        'Glycolysis': [
            'HEX1', 'PGI', 'PFK', 'FBA', 'TPI', 'GAPD', 'PGK', 'PGM', 'ENO', 'PYK'
        ],
        'TCA Cycle': [
            'CS', 'ACONTa', 'ACONTb', 'ICDHyr', 'AKGDH', 'SUCOAS',
            'SUCD1i', 'FUM', 'MDH', 'MDH2', 'MDH3'
        ],
        'Pentose Phosphate': [
            'G6PDH2r', 'PGL', 'GND', 'RPE', 'RPI', 'TKT1', 'TALA', 'TKT2'
        ],
        'Oxidative Phosphorylation': [
            'NADH16', 'CYTBO3_4pp', 'ATPS4rpp', 'ATPM'
        ],
        'Amino Acid Biosynthesis (Core)': [
            'ASPTA', 'GHMT2r', 'MTHFD', 'GLUDy', 'GLNS',
            'ASNS1', 'CYSS3', 'THRS'
        ]
    }

    added = 0
    for pathway, rxn_ids in essential_pathways.items():
        pathway_added = 0
        for rxn_id in rxn_ids:
            if rxn_id not in model.reactions and rxn_id in template.reactions:
                rxn = template.reactions.get_by_id(rxn_id).copy()
                model.add_reactions([rxn])
                added += 1
                pathway_added += 1

        if pathway_added > 0:
            print(f"  {pathway}: +{pathway_added} reactions")

    print(f"✓ Added {added} essential reactions")
    return added


def add_biomass_reaction(model: Model, template: Model) -> Reaction:
    """Add biomass reaction from template."""
    print("\nAdding biomass reaction...")

    # Find biomass reaction in template
    biomass_rxns = [r for r in template.reactions if 'BIOMASS' in r.id]
    if not biomass_rxns:
        print("Error: No biomass reaction found in template")
        return None

    template_biomass = biomass_rxns[0]
    print(f"Using template: {template_biomass.id}")

    # Create new biomass reaction
    biomass = Reaction(f'BIOMASS_{model.id}')
    biomass.name = f'{model.name} biomass'
    biomass.lower_bound = 0
    biomass.upper_bound = 1000

    # Add metabolites that exist in model
    biomass_stoich = {}
    matched = 0

    for met, coef in template_biomass.metabolites.items():
        if met.id in model.metabolites:
            biomass_stoich[model.metabolites.get_by_id(met.id)] = coef
            matched += 1

    print(f"Matched {matched}/{len(template_biomass.metabolites)} biomass components")

    if matched < 20:
        print("Warning: Very few biomass components - adding missing metabolites")
        # Add missing critical biomass metabolites
        for met, coef in template_biomass.metabolites.items():
            if met.id not in model.metabolites:
                new_met = met.copy()
                model.add_metabolites([new_met])
                biomass_stoich[new_met] = coef
                matched += 1

        print(f"After adding metabolites: {matched} components")

    biomass.add_metabolites(biomass_stoich)
    model.add_reactions([biomass])
    model.objective = biomass.id

    print(f"✓ Biomass reaction added: {len(biomass.metabolites)} components")
    return biomass


def iterative_gapfill(model: Model, template: Model, max_iterations: int = 3) -> list:
    """
    Perform iterative gap-filling to enable growth.

    Strategy:
    1. Check if model can grow
    2. If not, identify missing reactions from template
    3. Add reactions that would enable growth
    4. Repeat until growth or max iterations
    """
    print("\nPerforming iterative gap-filling...")

    all_added = []

    for iteration in range(max_iterations):
        print(f"\nIteration {iteration + 1}/{max_iterations}")

        # Test current model
        try:
            solution = model.optimize()
            if solution.status == 'optimal' and solution.objective_value > 1e-6:
                print(f"✓ Model can grow! Growth rate: {solution.objective_value:.6f}")
                return all_added
        except Exception as e:
            print(f"Optimization failed: {e}")

        # Model cannot grow - find reactions to add
        print("Model cannot grow yet, finding reactions to add...")

        # Strategy: Add reactions that connect to existing metabolites
        # and are from the same organism or universal
        candidate_reactions = []

        for rxn in template.reactions:
            if rxn.id not in model.reactions:
                # Check if reaction connects to existing metabolites
                met_overlap = sum(1 for m in rxn.metabolites if m.id in model.metabolites)
                if met_overlap > 0:
                    candidate_reactions.append((rxn, met_overlap))

        # Sort by metabolite overlap (reactions connecting well to model)
        candidate_reactions.sort(key=lambda x: x[1], reverse=True)

        # Add top candidates
        batch_size = min(50, len(candidate_reactions))
        added_this_round = 0

        for rxn, overlap in candidate_reactions[:batch_size]:
            rxn_copy = rxn.copy()

            # Add missing metabolites
            for met in rxn.metabolites:
                if met.id not in model.metabolites:
                    model.add_metabolites([met.copy()])

            model.add_reactions([rxn_copy])
            added_this_round += 1
            all_added.append(rxn.id)

        print(f"Added {added_this_round} reactions (top candidates by connectivity)")

    print(f"\n✓ Gap-filling complete: {len(all_added)} reactions added total")
    return all_added


def test_model(model: Model) -> dict:
    """Test model growth and collect stats."""
    print("\nTesting final model...")

    # Set medium
    medium = {
        'EX_co2_e': 1000,
        'EX_glc__D_e': 10,
        'EX_h2o_e': 1000,
        'EX_h_e': 1000,
        'EX_nh4_e': 1000,
        'EX_o2_e': 1000,
        'EX_pi_e': 1000,
    }

    for rxn_id in medium:
        if rxn_id in model.reactions:
            model.reactions.get_by_id(rxn_id).lower_bound = -medium[rxn_id]

    try:
        solution = model.optimize()

        result = {
            'status': solution.status,
            'growth_rate': solution.objective_value,
            'success': solution.status == 'optimal' and solution.objective_value > 1e-6,
            'reactions': len(model.reactions),
            'metabolites': len(model.metabolites),
            'genes': len(model.genes)
        }

        if result['success']:
            print("✓ Model is FUNCTIONAL!")
            print(f"  Growth rate: {solution.objective_value:.6f} h⁻¹")
            print(f"  Reactions: {len(model.reactions)}")
            print(f"  Metabolites: {len(model.metabolites)}")
            print(f"  Genes: {len(model.genes)}")

            # Show active fluxes
            active_fluxes = solution.fluxes[solution.fluxes.abs() > 1e-6]
            print(f"  Active fluxes: {len(active_fluxes)}")
        else:
            print("✗ Model cannot grow")
            print(f"  Status: {solution.status}")

        return result

    except Exception as e:
        print(f"✗ Error: {e}")
        return {'success': False, 'error': str(e)}


def save_model(model: Model, output_path: Path):
    """Save model in SBML format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cobra.io.write_sbml_model(model, str(output_path))
    print(f"\n✓ Model saved: {output_path}")


def main():
    """Main workflow."""
    genome_id = "SAMN31331780"
    db_path = Path("data/processed/microgrow.duckdb")
    output_path = Path("data/processed/models/cobrapy/SAMN31331780_systematic_gapfilled.xml")

    print("="*70)
    print("SYSTEMATIC GAP-FILLING FOR ORGANISM-SPECIFIC MODEL")
    print("="*70)
    print()

    # Step 1: Load genome data
    print(f"Loading genome data for {genome_id}...")
    genome_data = load_genome_data(genome_id, db_path)
    print(f"✓ Organism: {genome_data['organism_name']}")
    print(f"✓ EC numbers: {len(genome_data['ec_numbers'])}")
    print()

    # Step 2: Create base model
    model, template = create_base_model(genome_id, genome_data)

    # Step 3: Add essential pathways
    add_essential_pathways(model, template)

    # Step 4: Add biomass
    add_biomass_reaction(model, template)

    # Step 5: Iterative gap-filling
    added_reactions = iterative_gapfill(model, template, max_iterations=3)

    # Step 6: Test model
    result = test_model(model)

    # Step 7: Save model
    save_model(model, output_path)

    # Summary
    print("\n" + "="*70)
    print("SYSTEMATIC GAP-FILLING SUMMARY")
    print("="*70)
    print(f"Genome: {genome_id}")
    print(f"Organism: {genome_data['organism_name']}")
    print(f"EC numbers used: {len(genome_data['ec_numbers'])}")
    print(f"Final reactions: {len(model.reactions)}")
    print(f"Final metabolites: {len(model.metabolites)}")
    print(f"Gap-filled reactions: {len(added_reactions)}")
    print(f"Growth: {'FUNCTIONAL ✓' if result['success'] else 'NON-FUNCTIONAL ✗'}")
    if result['success']:
        print(f"Growth rate: {result['growth_rate']:.6f} h⁻¹")
    print(f"Output: {output_path}")
    print("="*70)


if __name__ == "__main__":
    main()
