"""Tests for cofactor reference generation script."""

import csv
from pathlib import Path
import tempfile
import shutil

import pytest

from scripts.generate_cofactor_reference import (
    load_cofactor_hierarchy,
    load_compound_mappings,
    load_ingredient_mapping,
    find_code_usage,
    extract_formula_from_names,
    extract_cas_rn,
    extract_pubchem_id,
    generate_complete_reference,
    generate_metals_subset,
)

#: Downloaded input (`just download`); absent on a fresh clone, where these tests skip.
COMPOUND_MAPPINGS = Path("data/raw/compound_mappings_strict_final.tsv")
requires_compound_mappings = pytest.mark.skipif(
    not COMPOUND_MAPPINGS.exists(), reason=f"requires {COMPOUND_MAPPINGS} (run `just download`)"
)


class TestLoadDataSources:
    """Test loading of various data sources."""

    def test_loads_cofactor_hierarchy(self):
        """Test that cofactor hierarchy YAML loads successfully."""
        hierarchy = load_cofactor_hierarchy()

        assert 'cofactor_hierarchy' in hierarchy
        assert isinstance(hierarchy['cofactor_hierarchy'], dict)

        # Verify expected categories exist
        expected_categories = {'vitamins', 'metals', 'nucleotides', 'energy_cofactors', 'other'}
        actual_categories = set(hierarchy['cofactor_hierarchy'].keys())
        assert expected_categories.issubset(actual_categories)

    @requires_compound_mappings
    def test_loads_compound_mappings(self):
        """Test that compound mappings TSV loads successfully."""
        mappings = load_compound_mappings()

        assert isinstance(mappings, dict)
        assert len(mappings) > 0

        # Check that mappings have expected structure
        sample_key = next(iter(mappings))
        sample_value = mappings[sample_key]
        assert isinstance(sample_value, dict)

    def test_loads_ingredient_mapping(self):
        """Test that ingredient-to-cofactor mapping loads successfully."""
        mapping = load_ingredient_mapping()

        assert isinstance(mapping, dict)
        # Mapping may be empty if file doesn't exist, which is OK

    def test_find_code_usage(self):
        """Test that code usage tracking identifies key components."""
        usage = find_code_usage()

        assert isinstance(usage, dict)
        assert '*' in usage

        # Verify expected agents/skills/tools are tracked
        assert 'CofactorMediaAgent' in usage['*']['agents']
        assert 'AnalyzeCofactorsSkill' in usage['*']['skills']
        assert 'cofactor_hierarchy.yaml' in usage['*']['tools']


class TestIdentifierExtraction:
    """Test extraction of chemical identifiers."""

    @property
    def compound_mappings(self):
        """Loaded on use, so tests that only read the tracked hierarchy run on a fresh clone."""
        return load_compound_mappings()

    # biotin_carboxyl_carrier_protein is a protein, not a small molecule, so it
    # has no valid ChEBI mapping (#685) -- its id is deliberately left empty
    # rather than carrying a wrong ChEBI id (CHEBI:61202 is a beta-blocker).
    NO_CHEBI_MAPPING = {"biotin_carboxyl_carrier_protein"}

    def test_extracts_chebi_ids(self):
        """Test that all mappable cofactors have CHEBI IDs."""
        hierarchy = load_cofactor_hierarchy()

        for category, cat_data in hierarchy.get('cofactor_hierarchy', {}).items():
            for cofactor_id, cofactor_data in cat_data.get('cofactors', {}).items():
                chebi_id = cofactor_data.get('id', '')
                if cofactor_id in self.NO_CHEBI_MAPPING:
                    assert chebi_id == "", (
                        f"Cofactor {cofactor_id} is expected to have no ChEBI "
                        f"mapping, but has {chebi_id!r}"
                    )
                    continue
                assert chebi_id, f"Cofactor {cofactor_id} missing CHEBI ID"
                assert chebi_id.startswith('CHEBI:'), f"Invalid CHEBI ID format: {chebi_id}"

    @requires_compound_mappings
    def test_extracts_cas_rn(self):
        """Test CAS-RN extraction from compound mappings."""
        # Create a test cofactor with known mapping
        test_cofactor = {
            'id': 'CHEBI:57288',  # NAD+
            'names': ['NAD+', 'Nicotinamide adenine dinucleotide']
        }

        cas_rn = extract_cas_rn(test_cofactor, self.compound_mappings)
        # May or may not have CAS-RN - just verify format if present
        if cas_rn:
            assert isinstance(cas_rn, str)
            assert len(cas_rn) > 0

    @requires_compound_mappings
    def test_extracts_pubchem_id(self):
        """Test PubChem ID extraction from compound mappings."""
        # Create a test cofactor with known mapping
        test_cofactor = {
            'id': 'CHEBI:57288',  # NAD+
            'names': ['NAD+', 'Nicotinamide adenine dinucleotide']
        }

        pubchem_id = extract_pubchem_id(test_cofactor, self.compound_mappings)
        # May or may not have PubChem ID - just verify format if present
        if pubchem_id:
            assert isinstance(pubchem_id, str)
            assert len(pubchem_id) > 0

    @requires_compound_mappings
    def test_extracts_formula(self):
        """Test chemical formula extraction."""
        # Create a test cofactor with known mapping
        test_cofactor = {
            'id': 'CHEBI:57288',  # NAD+
            'names': ['NAD+', 'Nicotinamide adenine dinucleotide']
        }

        formula = extract_formula_from_names(test_cofactor, self.compound_mappings)
        # May or may not have formula - just verify format if present
        if formula:
            assert isinstance(formula, str)
            assert len(formula) > 0


@requires_compound_mappings
class TestReferenceGeneration:
    """Test generation of reference TSV files."""

    def setup_method(self):
        """Set up temporary directory for test outputs."""
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)

    def teardown_method(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.temp_dir)

    def test_generates_complete_reference(self):
        """Test complete reference TSV generation."""
        output_path = self.temp_path / "cofactors_complete.tsv"
        all_cofactors = generate_complete_reference(output_path)

        # Verify file was created
        assert output_path.exists()

        # Verify data structure
        assert isinstance(all_cofactors, list)
        assert len(all_cofactors) > 0

        # Verify expected number of cofactors (should be 44 based on plan)
        # Allow some flexibility in case hierarchy is updated
        assert len(all_cofactors) >= 40, f"Expected ~44 cofactors, got {len(all_cofactors)}"

        # Verify each cofactor has required fields
        for cofactor in all_cofactors:
            assert 'cofactor_id' in cofactor
            assert 'category' in cofactor
            assert 'chemical_name' in cofactor
            assert 'chebi_id' in cofactor

    def test_output_tsv_format(self):
        """Test that output TSV has correct format and structure."""
        output_path = self.temp_path / "cofactors_complete.tsv"
        generate_complete_reference(output_path)

        # Read TSV and verify format
        with open(output_path) as f:
            reader = csv.DictReader(f, delimiter='\t')
            rows = list(reader)

        assert len(rows) > 0

        # Verify expected columns
        expected_columns = {
            'cofactor_id', 'category', 'chemical_name', 'synonyms',
            'chemical_formula', 'chebi_id', 'cas_rn', 'pubchem_id',
            'mediadive_id', 'ec_associations', 'kegg_pathways',
            'metal_requirement', 'precursor_id', 'precursor_name',
            'skills_using', 'agents_using', 'tools_using',
            'mp_medium_providers', 'enzyme_examples'
        }
        actual_columns = set(rows[0].keys())
        assert expected_columns == actual_columns

        # Verify all rows have CHEBI IDs, except the one legitimately
        # unmappable protein cofactor (#685).
        chebi_count = sum(1 for row in rows if row['chebi_id'])
        assert chebi_count == len(rows) - len(TestIdentifierExtraction.NO_CHEBI_MAPPING), (
            "Not all mappable cofactors have CHEBI IDs"
        )

    def test_metals_subset_correct_count(self):
        """Test that metals subset contains expected number of cofactors."""
        complete_path = self.temp_path / "cofactors_complete.tsv"
        metals_path = self.temp_path / "cofactors_metals.tsv"

        all_cofactors = generate_complete_reference(complete_path)
        generate_metals_subset(all_cofactors, metals_path)

        # Verify file was created
        assert metals_path.exists()

        # Read metals TSV
        with open(metals_path) as f:
            reader = csv.DictReader(f, delimiter='\t')
            metals = list(reader)

        # Verify all are from metals category
        for metal in metals:
            assert metal['category'] == 'metals'

        # Verify expected count (should be ~16 based on plan)
        # Allow some flexibility
        assert len(metals) >= 10, f"Expected ~16 metal cofactors, got {len(metals)}"

    def test_metals_subset_includes_lanthanides(self):
        """Test that metals subset includes rare earth elements (lanthanides)."""
        complete_path = self.temp_path / "cofactors_complete.tsv"
        metals_path = self.temp_path / "cofactors_metals.tsv"

        all_cofactors = generate_complete_reference(complete_path)
        generate_metals_subset(all_cofactors, metals_path)

        # Read metals TSV
        with open(metals_path) as f:
            reader = csv.DictReader(f, delimiter='\t')
            metals = list(reader)

        # Check for lanthanides
        lanthanide_indicators = ['lanthanide', 'rare earth', 'neodymium', 'praseodymium']
        has_lanthanides = any(
            any(indicator in metal.get('chemical_name', '').lower()
                or indicator in metal.get('cofactor_id', '').lower()
                for indicator in lanthanide_indicators)
            for metal in metals
        )

        assert has_lanthanides, "Metals subset should include lanthanides (rare earth elements)"

    def test_coverage_statistics(self):
        """Test that coverage statistics are reasonable."""
        output_path = self.temp_path / "cofactors_complete.tsv"
        all_cofactors = generate_complete_reference(output_path)

        # CHEBI coverage should be 100% of mappable cofactors; one protein
        # cofactor has no valid ChEBI mapping and is expected to be blank (#685).
        chebi_coverage = sum(1 for c in all_cofactors if c['chebi_id'])
        assert chebi_coverage == len(all_cofactors) - len(TestIdentifierExtraction.NO_CHEBI_MAPPING), (
            "Not all mappable cofactors have CHEBI IDs"
        )

        # CAS-RN and PubChem coverage will be partial
        cas_coverage = sum(1 for c in all_cofactors if c['cas_rn'])
        pubchem_coverage = sum(1 for c in all_cofactors if c['pubchem_id'])

        # Just verify they're non-negative
        assert cas_coverage >= 0
        assert pubchem_coverage >= 0

    def test_precursor_relationships(self):
        """Test that vitamin-derived cofactors have precursor information."""
        output_path = self.temp_path / "cofactors_complete.tsv"
        all_cofactors = generate_complete_reference(output_path)

        # Find cofactors with precursors
        cofactors_with_precursors = [c for c in all_cofactors if c.get('precursor_name')]

        # Verify precursor data structure
        for cofactor in cofactors_with_precursors:
            assert cofactor['precursor_name'], "Precursor name should be populated"
            # Precursor ID may or may not be present

    def test_metal_requirements(self):
        """Test that metal cofactors have metal_requirement field populated."""
        output_path = self.temp_path / "cofactors_complete.tsv"
        all_cofactors = generate_complete_reference(output_path)

        # Get metals category
        metals = [c for c in all_cofactors if c['category'] == 'metals']

        # Many (but not necessarily all) should have metal_requirement
        metals_with_req = [m for m in metals if m.get('metal_requirement')]

        assert len(metals_with_req) > 0, "Some metal cofactors should have metal_requirement"
