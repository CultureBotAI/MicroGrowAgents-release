#!/usr/bin/env python3
"""
Tests for validate_enhance_cofactors_metals.py

Validates CHEBI IDs and EC numbers against authoritative sources,
then verifies EC enzyme labels are correctly added.
"""

import csv
import hashlib
import yaml
from pathlib import Path
import pytest

# Requires the generated cofactors_metals reference (absent in CI / fresh checkouts).
pytestmark = pytest.mark.skipif(
    not Path("data/references/cofactors_metals_v1.txt").exists(),
    reason="requires generated data/references/cofactors_metals_v1.txt (full-data only)",
)


class TestCofactorsMetalsValidation:
    """Test validation logic for cofactors_metals_v1.txt"""

    @pytest.fixture
    def hierarchy_data(self):
        """Load cofactor hierarchy YAML"""
        yaml_path = Path("src/microgrowagents/data/cofactor_hierarchy.yaml")
        with open(yaml_path) as f:
            return yaml.safe_load(f)

    @pytest.fixture
    def ec_map_data(self):
        """Load EC to cofactor map YAML"""
        yaml_path = Path("src/microgrowagents/data/ec_to_cofactor_map.yaml")
        with open(yaml_path) as f:
            return yaml.safe_load(f)

    @pytest.fixture
    def nomenclature_data(self):
        """Load EC nomenclature YAML"""
        yaml_path = Path("data/references/ec_nomenclature.yaml")
        with open(yaml_path) as f:
            return yaml.safe_load(f)

    @pytest.fixture
    def v1_data(self):
        """Load cofactors_metals_v1.txt"""
        input_path = Path("data/references/cofactors_metals_v1.txt")
        rows = []
        with open(input_path) as f:
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                rows.append(row)
        return rows

    @pytest.mark.xfail(
        Path("data/references/cofactors_metals_v1.txt").is_file()
        and hashlib.sha256(Path("data/references/cofactors_metals_v1.txt").read_bytes()).hexdigest()
        == "7c363668aa0e7b271ff7277d2a9c889a042d515c9c1f7c870dcf17f5213e5c4e",
        strict=True,
        raises=AssertionError,
        reason="Frozen v1 retains the historical IDs from #685/#816; preserve its exact pin under #968",
    )
    def test_chebi_validation_all_match(self, v1_data, hierarchy_data):
        """Verify all CHEBI IDs match cofactor_hierarchy.yaml"""
        hierarchy = hierarchy_data.get('cofactor_hierarchy', {})

        mismatches = []
        for row in v1_data:
            cofactor_id = row['cofactor_id']
            chebi_id = row['chebi_id']

            # Find in hierarchy
            found = False
            for category, cat_data in hierarchy.items():
                for cof_id, cof_data in cat_data.get('cofactors', {}).items():
                    if cof_id == cofactor_id:
                        found = True
                        expected_chebi = cof_data.get('id', '')
                        if chebi_id != expected_chebi:
                            mismatches.append({
                                'cofactor_id': cofactor_id,
                                'v1_chebi': chebi_id,
                                'hierarchy_chebi': expected_chebi
                            })
                        break
                if found:
                    break

            if not found:
                mismatches.append({
                    'cofactor_id': cofactor_id,
                    'error': 'not found in hierarchy'
                })

        assert len(mismatches) == 0, f"CHEBI mismatches found: {mismatches}"

    def test_ec_validation_exact_matches(self, v1_data, hierarchy_data):
        """Verify EC numbers match those in cofactor_hierarchy.yaml"""
        hierarchy = hierarchy_data.get('cofactor_hierarchy', {})

        mismatches = []
        for row in v1_data:
            cofactor_id = row['cofactor_id']
            ec_associations = row['ec_associations']

            if not ec_associations.strip():
                # Empty EC associations (expected for cobalt_ion)
                continue

            ec_numbers = [ec.strip() for ec in ec_associations.split(';')]

            # Find in hierarchy
            found = False
            for category, cat_data in hierarchy.items():
                for cof_id, cof_data in cat_data.get('cofactors', {}).items():
                    if cof_id == cofactor_id:
                        found = True
                        expected_ec = cof_data.get('ec_associations', [])

                        # Check if all EC numbers are in expected set
                        for ec in ec_numbers:
                            if ec not in expected_ec:
                                mismatches.append({
                                    'cofactor_id': cofactor_id,
                                    'ec_number': ec,
                                    'expected_ec': expected_ec
                                })
                        break
                if found:
                    break

        assert len(mismatches) == 0, f"EC mismatches found: {mismatches}"

    def test_ec_label_mapping_complete(self, v1_data, nomenclature_data):
        """Verify all EC numbers have labels in ec_nomenclature.yaml"""
        ec_nomenclature = nomenclature_data.get('ec_nomenclature', {})

        missing_labels = []
        for row in v1_data:
            cofactor_id = row['cofactor_id']
            ec_associations = row['ec_associations']

            if not ec_associations.strip():
                continue

            ec_numbers = [ec.strip() for ec in ec_associations.split(';')]

            for ec in ec_numbers:
                if ec not in ec_nomenclature:
                    missing_labels.append({
                        'cofactor_id': cofactor_id,
                        'ec_number': ec
                    })

        assert len(missing_labels) == 0, f"Missing EC labels: {missing_labels}"

    def test_lanthanide_shared_ec(self, v1_data):
        """Verify all lanthanides have identical EC numbers: 1.1.2.7; 1.1.2.8; 1.1.2.9"""
        lanthanides = ['lanthanum', 'cerium', 'neodymium', 'praseodymium', 'dysprosium']
        expected_ec = '1.1.2.7; 1.1.2.8; 1.1.2.9'

        for row in v1_data:
            if row['cofactor_id'] in lanthanides:
                assert row['ec_associations'] == expected_ec, \
                    f"{row['cofactor_id']} has wrong EC: {row['ec_associations']}"

    def test_cobalt_no_ec(self, v1_data):
        """Verify cobalt_ion has empty EC associations"""
        for row in v1_data:
            if row['cofactor_id'] == 'cobalt_ion':
                assert row['ec_associations'] == '', \
                    f"cobalt_ion should have empty EC, got: {row['ec_associations']}"

    def test_v1_row_count(self, v1_data):
        """Verify v1 has 19 rows (metal cofactors only)"""
        assert len(v1_data) == 19, f"Expected 19 rows, got {len(v1_data)}"


class TestCofactorsMetalsEnhancement:
    """Test enhancement logic that adds EC labels"""

    @pytest.fixture
    def v2_data(self):
        """Load cofactors_metals_v2.txt if it exists"""
        output_path = Path("data/references/cofactors_metals_v2.txt")
        if not output_path.exists():
            pytest.skip("cofactors_metals_v2.txt not yet generated")

        rows = []
        with open(output_path) as f:
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                rows.append(row)
        return rows

    def test_v2_has_correct_columns(self, v2_data):
        """Verify v2 has 8 columns including ec_labels and validation_status"""
        expected_columns = {
            'cofactor_id', 'category', 'chemical_name', 'synonyms',
            'chebi_id', 'ec_associations', 'ec_labels', 'validation_status'
        }

        if len(v2_data) > 0:
            actual_columns = set(v2_data[0].keys())
            assert actual_columns == expected_columns, \
                f"Column mismatch. Expected: {expected_columns}, Got: {actual_columns}"

    def test_v2_row_count(self, v2_data):
        """Verify v2 has 19 rows (same as v1)"""
        assert len(v2_data) == 19, f"Expected 19 rows, got {len(v2_data)}"

    def test_ec_labels_match_count(self, v2_data):
        """Verify ec_labels count matches ec_associations count"""
        for row in v2_data:
            ec_associations = row['ec_associations']
            ec_labels = row['ec_labels']

            if not ec_associations.strip():
                # Empty EC associations should have empty labels
                assert ec_labels == '', \
                    f"{row['cofactor_id']}: empty EC should have empty labels, got '{ec_labels}'"
            else:
                # Count semicolons (number of items = semicolons + 1)
                ec_count = ec_associations.count(';') + 1
                label_count = ec_labels.count(';') + 1 if ec_labels else 0

                assert ec_count == label_count, \
                    f"{row['cofactor_id']}: EC count {ec_count} != label count {label_count}"

    def test_lanthanides_identical_labels(self, v2_data):
        """Verify all lanthanides have identical ec_labels"""
        lanthanides = ['lanthanum', 'cerium', 'neodymium', 'praseodymium', 'dysprosium']
        labels_set = set()

        for row in v2_data:
            if row['cofactor_id'] in lanthanides:
                labels_set.add(row['ec_labels'])

        assert len(labels_set) == 1, \
            f"Lanthanides should have identical ec_labels, got: {labels_set}"

    def test_cobalt_empty_labels(self, v2_data):
        """Verify cobalt_ion has empty ec_labels"""
        for row in v2_data:
            if row['cofactor_id'] == 'cobalt_ion':
                assert row['ec_labels'] == '', \
                    f"cobalt_ion should have empty ec_labels, got: {row['ec_labels']}"

    def test_all_valid_status(self, v2_data):
        """Verify all entries have VALID status (100% validation pass)"""
        invalid = []
        for row in v2_data:
            if row['validation_status'] != 'VALID':
                invalid.append({
                    'cofactor_id': row['cofactor_id'],
                    'status': row['validation_status']
                })

        assert len(invalid) == 0, f"Expected all VALID, found invalid: {invalid}"

    def test_iron_sulfur_clusters_labels(self, v2_data):
        """Verify iron_sulfur_clusters has 3 EC labels matching 3 EC numbers"""
        for row in v2_data:
            if row['cofactor_id'] == 'iron_sulfur_clusters':
                ec_associations = row['ec_associations']
                ec_labels = row['ec_labels']

                # Should have 3 EC numbers
                ec_count = ec_associations.count(';') + 1
                assert ec_count == 3, f"Expected 3 EC numbers, got {ec_count}"

                # Should have 3 labels
                label_count = ec_labels.count(';') + 1
                assert label_count == 3, f"Expected 3 EC labels, got {label_count}"

                # Verify labels are not empty
                labels = [label.strip() for label in ec_labels.split(';')]
                for label in labels:
                    assert label != '', "EC label should not be empty"
                    assert not label.startswith('MISSING_'), \
                        f"Found missing label placeholder: {label}"
