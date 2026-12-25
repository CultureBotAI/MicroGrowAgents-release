#!/usr/bin/env python3
"""
Generate comprehensive cofactor reference TSV files.

Outputs:
- data/references/cofactors_complete.tsv - All 44 cofactors
- data/references/cofactors_metals.tsv - 16 metal cofactors

Each TSV contains:
- cofactor_id, category, chemical_name, synonyms, formula
- chebi_id, cas_rn, pubchem_id, mediadive_id
- ec_associations, kegg_pathways
- metal_requirement, precursor_id, precursor_name
- skills_using, agents_using, tools_using
- mp_medium_providers, enzyme_examples
"""

import csv
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from collections import defaultdict


def load_cofactor_hierarchy() -> Dict:
    """Load cofactor hierarchy YAML.

    Returns:
        Dict containing cofactor_hierarchy with all categories and cofactors
    """
    yaml_path = Path("src/microgrowagents/data/cofactor_hierarchy.yaml")
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def load_compound_mappings() -> Dict[str, Dict]:
    """Load compound mappings TSV for CAS-RN and PubChem IDs.

    Returns:
        Dict mapping CHEBI IDs and chemical names to compound data
    """
    mapping_path = Path("data/raw/compound_mappings_strict_final.tsv")
    mappings = {}

    with open(mapping_path) as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            # Index by CHEBI ID and chemical name
            if row.get('chebi_id'):
                mappings[row['chebi_id']] = row
            if row.get('chebi_label'):
                mappings[row['chebi_label'].lower()] = row

    return mappings


def load_ingredient_mapping() -> Dict[str, List[str]]:
    """Load ingredient-to-cofactor mapping.

    Returns:
        Dict mapping cofactor_id to list of MP medium ingredients that provide it
    """
    mapping_path = Path("data/processed/ingredient_cofactor_mapping.csv")
    cofactor_providers = defaultdict(list)

    if not mapping_path.exists():
        return {}

    with open(mapping_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            cofactors = row.get('Cofactors_Provided', '').split(';')
            for cofactor in cofactors:
                cofactor_clean = cofactor.strip()
                if cofactor_clean:
                    cofactor_providers[cofactor_clean].append(row['Component'])

    return dict(cofactor_providers)


def find_code_usage() -> Dict[str, Dict[str, set]]:
    """
    Identify cofactor usage in agents/skills/tools.

    Returns:
        Dict mapping cofactor_id -> {
            'agents': set of agent classes,
            'skills': set of skill classes,
            'tools': set of tool/file names
        }
    """
    usage: dict = defaultdict(lambda: {
        'agents': set(),
        'skills': set(),
        'tools': set()
    })

    # Known agents/skills/tools using cofactor system
    # All cofactors are used by the cofactor analysis framework
    usage['*']['agents'].add('CofactorMediaAgent')
    usage['*']['agents'].add('GenomeFunctionAgent')
    usage['*']['skills'].add('AnalyzeCofactorsSkill')
    usage['*']['tools'].add('ec_to_cofactor_map.yaml')
    usage['*']['tools'].add('cofactor_hierarchy.yaml')

    return dict(usage)


def extract_formula_from_names(cofactor_data: Dict, compound_mappings: Dict) -> Optional[str]:
    """Extract chemical formula from compound mappings or CHEBI.

    Args:
        cofactor_data: Dict containing cofactor information from hierarchy
        compound_mappings: Dict mapping identifiers to compound data

    Returns:
        Chemical formula string or None if not found
    """
    chebi_id = cofactor_data.get('id', '')

    # Try CHEBI ID lookup
    if chebi_id in compound_mappings:
        formula = compound_mappings[chebi_id].get('chebi_formula', '')
        if formula:
            return formula

    # Try chemical name lookup
    for name in cofactor_data.get('names', []):
        if name.lower() in compound_mappings:
            formula = compound_mappings[name.lower()].get('chebi_formula', '')
            if formula:
                return formula

    return None


def extract_cas_rn(cofactor_data: Dict, compound_mappings: Dict) -> Optional[str]:
    """Extract CAS-RN from compound mappings.

    Args:
        cofactor_data: Dict containing cofactor information from hierarchy
        compound_mappings: Dict mapping identifiers to compound data

    Returns:
        CAS-RN string or None if not found
    """
    # CAS-RN format in compound_mappings: "CAS-RN:XXXXX-XX-X" in mapped column
    chebi_id = cofactor_data.get('id', '')

    if chebi_id in compound_mappings:
        mapped = compound_mappings[chebi_id].get('mapped', '')
        if mapped and mapped.startswith('CAS-RN:'):
            return mapped.replace('CAS-RN:', '')

    # Try name-based lookup
    for name in cofactor_data.get('names', []):
        if name.lower() in compound_mappings:
            mapped = compound_mappings[name.lower()].get('mapped', '')
            if mapped and mapped.startswith('CAS-RN:'):
                return mapped.replace('CAS-RN:', '')

    return None


def extract_pubchem_id(cofactor_data: Dict, compound_mappings: Dict) -> Optional[str]:
    """Extract PubChem ID from compound mappings.

    Args:
        cofactor_data: Dict containing cofactor information from hierarchy
        compound_mappings: Dict mapping identifiers to compound data

    Returns:
        PubChem ID string or None if not found
    """
    chebi_id = cofactor_data.get('id', '')

    if chebi_id in compound_mappings:
        mapped = compound_mappings[chebi_id].get('mapped', '')
        if mapped and mapped.startswith('PubChem:'):
            return mapped.replace('PubChem:', '')

    # Try name-based lookup
    for name in cofactor_data.get('names', []):
        if name.lower() in compound_mappings:
            mapped = compound_mappings[name.lower()].get('mapped', '')
            if mapped and mapped.startswith('PubChem:'):
                return mapped.replace('PubChem:', '')

    return None


def generate_complete_reference(output_path: Path) -> List[Dict]:
    """Generate complete cofactor reference TSV.

    Args:
        output_path: Path to output TSV file

    Returns:
        List of dicts containing all cofactor data
    """
    # Load all data sources
    hierarchy = load_cofactor_hierarchy()
    compound_mappings = load_compound_mappings()
    ingredient_mapping = load_ingredient_mapping()
    code_usage = find_code_usage()

    # Prepare output
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        'cofactor_id',
        'category',
        'chemical_name',
        'synonyms',
        'chemical_formula',
        'chebi_id',
        'cas_rn',
        'pubchem_id',
        'mediadive_id',
        'ec_associations',
        'kegg_pathways',
        'metal_requirement',
        'precursor_id',
        'precursor_name',
        'skills_using',
        'agents_using',
        'tools_using',
        'mp_medium_providers',
        'enzyme_examples'
    ]

    all_cofactors = []

    # Iterate through all categories
    for category, cat_data in hierarchy.get('cofactor_hierarchy', {}).items():
        for cofactor_id, cofactor_data in cat_data.get('cofactors', {}).items():

            # Extract names
            names = cofactor_data.get('names', [])
            chemical_name = names[0] if names else cofactor_id
            synonyms = '; '.join(names[1:]) if len(names) > 1 else ''

            # Extract identifiers
            chebi_id = cofactor_data.get('id', '')
            cas_rn = extract_cas_rn(cofactor_data, compound_mappings) or ''
            pubchem_id = extract_pubchem_id(cofactor_data, compound_mappings) or ''
            formula = extract_formula_from_names(cofactor_data, compound_mappings) or ''

            # Extract associations
            ec_assoc = '; '.join(cofactor_data.get('ec_associations', []))
            kegg = '; '.join(cofactor_data.get('kegg_pathways', []))

            # Precursor info
            precursor_id = cofactor_data.get('precursor_id', '')
            precursor_name = cofactor_data.get('precursor', '')

            # Metal requirement
            metal = cofactor_data.get('metal_requirement', '')

            # Enzyme examples
            examples = '; '.join(cofactor_data.get('enzyme_examples', []))

            # MP medium providers
            providers = ingredient_mapping.get(cofactor_id, [])
            mp_providers = '; '.join(providers) if providers else ''

            # Usage in code - use wildcard '*' entry for all cofactors
            usage = code_usage.get('*', {})
            agents = '; '.join(sorted(usage.get('agents', set())))
            skills = '; '.join(sorted(usage.get('skills', set())))
            tools = '; '.join(sorted(usage.get('tools', set())))

            row = {
                'cofactor_id': cofactor_id,
                'category': category,
                'chemical_name': chemical_name,
                'synonyms': synonyms,
                'chemical_formula': formula,
                'chebi_id': chebi_id,
                'cas_rn': cas_rn,
                'pubchem_id': pubchem_id,
                'mediadive_id': '',  # Not yet available
                'ec_associations': ec_assoc,
                'kegg_pathways': kegg,
                'metal_requirement': metal,
                'precursor_id': precursor_id,
                'precursor_name': precursor_name,
                'skills_using': skills,
                'agents_using': agents,
                'tools_using': tools,
                'mp_medium_providers': mp_providers,
                'enzyme_examples': examples
            }

            all_cofactors.append(row)

    # Write complete reference
    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter='\t')
        writer.writeheader()
        writer.writerows(all_cofactors)

    print(f"✅ Generated complete reference: {output_path}")
    print(f"   Total cofactors: {len(all_cofactors)}")

    # Report coverage statistics
    chebi_coverage = sum(1 for c in all_cofactors if c['chebi_id'])
    cas_coverage = sum(1 for c in all_cofactors if c['cas_rn'])
    pubchem_coverage = sum(1 for c in all_cofactors if c['pubchem_id'])

    print(f"   CHEBI coverage: {chebi_coverage}/{len(all_cofactors)} ({100*chebi_coverage/len(all_cofactors):.1f}%)")
    print(f"   CAS-RN coverage: {cas_coverage}/{len(all_cofactors)} ({100*cas_coverage/len(all_cofactors):.1f}%)")
    print(f"   PubChem coverage: {pubchem_coverage}/{len(all_cofactors)} ({100*pubchem_coverage/len(all_cofactors):.1f}%)")

    return all_cofactors


def generate_metals_subset(all_cofactors: List[Dict], output_path: Path):
    """Generate metals and rare earth elements subset.

    Args:
        all_cofactors: List of all cofactor dicts
        output_path: Path to output TSV file
    """
    # Filter for metals category
    metals = [c for c in all_cofactors if c['category'] == 'metals']

    # Write metals reference
    fieldnames = all_cofactors[0].keys() if all_cofactors else []
    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter='\t')
        writer.writeheader()
        writer.writerows(metals)

    print(f"✅ Generated metals subset: {output_path}")
    print(f"   Metal cofactors: {len(metals)}")

    # List rare earth elements specifically
    ree_indicators = ['lanthanide', 'lanthanum', 'cerium', 'neodymium', 'praseodymium', 'dysprosium']
    ree = [c for c in metals if any(
        indicator in c['cofactor_id'].lower() or indicator in c.get('chemical_name', '').lower()
        for indicator in ree_indicators
    )]
    if ree:
        print(f"   Including rare earth elements (lanthanides): {len(ree)}")
        for r in ree:
            print(f"     - {r['chemical_name']} ({r['chebi_id']})")


def main():
    """Generate all cofactor reference files."""
    print("=" * 80)
    print("Generating Cofactor Reference TSV Files")
    print("=" * 80)
    print()

    # Generate complete reference
    complete_path = Path("data/references/cofactors_complete.tsv")
    all_cofactors = generate_complete_reference(complete_path)

    print()

    # Generate metals subset
    metals_path = Path("data/references/cofactors_metals.tsv")
    generate_metals_subset(all_cofactors, metals_path)

    print()
    print("=" * 80)
    print("✅ Cofactor Reference Generation Complete")
    print("=" * 80)
    print()
    print("Output files:")
    print(f"  - {complete_path}")
    print(f"  - {metals_path}")
    print()


if __name__ == "__main__":
    main()
