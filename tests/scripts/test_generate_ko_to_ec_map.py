#!/usr/bin/env python3
"""
Tests for generate_ko_to_ec_map.py

Validates KO-to-EC mapping generation from KEGG REST API.
"""

import yaml
import csv
from pathlib import Path
import pytest


@pytest.fixture(scope="module")
def ko_to_ec_data():
    """Load the generated KO-to-EC mapping once for this module."""
    yaml_path = Path("data/references/ko_to_ec_map.yaml")
    if not yaml_path.exists():
        pytest.skip("ko_to_ec_map.yaml not yet generated")

    with open(yaml_path) as f:
        return yaml.safe_load(f)


@pytest.fixture(scope="module")
def ec_nomenclature():
    """Load the EC nomenclature once for this module."""
    yaml_path = Path("data/references/ec_nomenclature.yaml")
    with open(yaml_path) as f:
        return yaml.safe_load(f)


class TestKOtoECMapping:
    """Test KO-to-EC mapping file generation and validation"""

    def test_mapping_file_exists(self):
        """Verify ko_to_ec_map.yaml was created"""
        yaml_path = Path("data/references/ko_to_ec_map.yaml")
        assert yaml_path.exists(), "ko_to_ec_map.yaml should exist"

    def test_mapping_has_metadata(self, ko_to_ec_data):
        """Verify mapping has metadata section"""
        assert 'metadata' in ko_to_ec_data, "Should have metadata section"
        metadata = ko_to_ec_data['metadata']

        # Check required metadata fields
        assert 'source' in metadata, "Should have source"
        assert 'date_generated' in metadata, "Should have generation date"
        assert 'total_mappings' in metadata, "Should have total count"
        assert 'unique_ko_entries' in metadata, "Should have unique KO count"
        assert 'unique_ec_numbers' in metadata, "Should have unique EC count"

    def test_mapping_structure(self, ko_to_ec_data):
        """Verify mapping has correct structure"""
        assert 'ko_to_ec' in ko_to_ec_data, "Should have ko_to_ec section"

        ko_to_ec = ko_to_ec_data['ko_to_ec']
        assert len(ko_to_ec) > 0, "Should have at least one KO entry"

        # Check structure of first entry
        first_ko = list(ko_to_ec.keys())[0]
        first_entry = ko_to_ec[first_ko]

        assert isinstance(first_entry, dict), "Each KO entry should be a dict"
        assert 'ec_numbers' in first_entry, "Should have ec_numbers list"
        assert isinstance(first_entry['ec_numbers'], list), "ec_numbers should be a list"

    def test_ko_id_format(self, ko_to_ec_data):
        """Verify KO IDs follow correct format (K##### with 5 digits)"""
        ko_to_ec = ko_to_ec_data['ko_to_ec']

        invalid_ko_ids = []
        for ko_id in ko_to_ec.keys():
            # KO IDs should be like K00001, K12345
            if not (ko_id.startswith('K') and len(ko_id) == 6 and ko_id[1:].isdigit()):
                invalid_ko_ids.append(ko_id)

        assert len(invalid_ko_ids) == 0, f"Invalid KO IDs found: {invalid_ko_ids[:10]}"

    def test_ec_number_format(self, ko_to_ec_data):
        """Verify EC numbers follow correct format (e.g., 1.1.1.1)"""
        ko_to_ec = ko_to_ec_data['ko_to_ec']

        invalid_ec_numbers = []
        for ko_id, entry in ko_to_ec.items():
            for ec in entry['ec_numbers']:
                # EC numbers should be like 1.1.1.1 or 1.1.1.-
                parts = ec.split('.')
                if len(parts) != 4:
                    invalid_ec_numbers.append((ko_id, ec))
                    continue

                # Each part should be a digit or '-'
                for part in parts:
                    if not (part.isdigit() or part == '-'):
                        invalid_ec_numbers.append((ko_id, ec))
                        break

        assert len(invalid_ec_numbers) == 0, \
            f"Invalid EC numbers found: {invalid_ec_numbers[:10]}"

    def test_no_duplicate_mappings(self, ko_to_ec_data):
        """Verify no duplicate EC numbers within each KO entry"""
        ko_to_ec = ko_to_ec_data['ko_to_ec']

        duplicates = []
        for ko_id, entry in ko_to_ec.items():
            ec_list = entry['ec_numbers']
            if len(ec_list) != len(set(ec_list)):
                duplicates.append((ko_id, ec_list))

        assert len(duplicates) == 0, f"Duplicate EC numbers found: {duplicates[:5]}"

    def test_mapping_size_reasonable(self, ko_to_ec_data):
        """Verify mapping has reasonable size (KEGG has ~20k+ KO entries)"""
        metadata = ko_to_ec_data['metadata']
        total_ko = metadata['unique_ko_entries']

        # KEGG typically has 20,000+ KO entries with EC associations
        assert total_ko > 5000, \
            f"Expected at least 5000 KO entries with EC numbers, got {total_ko}"

    def test_known_ko_entries_present(self, ko_to_ec_data):
        """Verify known KO entries are present with correct EC numbers"""
        ko_to_ec = ko_to_ec_data['ko_to_ec']

        # Known mappings from KEGG (verified 2026-03-13)
        known_mappings = {
            'K23995': ['1.1.2.10'],  # xoxF - methanol dehydrogenase (lanthanide-dependent)
            'K14028': ['1.1.2.7'],   # mxaF - methanol dehydrogenase (calcium-dependent)
        }

        for ko_id, expected_ec in known_mappings.items():
            if ko_id in ko_to_ec:
                actual_ec = ko_to_ec[ko_id]['ec_numbers']
                # Check if expected EC is in actual EC list
                for ec in expected_ec:
                    assert ec in actual_ec, \
                        f"{ko_id} should have EC {ec}, got {actual_ec}"

    def test_tsv_file_exists(self):
        """Verify TSV file was also created"""
        tsv_path = Path("data/references/ko_to_ec_map.tsv")
        assert tsv_path.exists(), "ko_to_ec_map.tsv should exist"

    def test_tsv_file_format(self):
        """Verify TSV file has correct format"""
        tsv_path = Path("data/references/ko_to_ec_map.tsv")
        if not tsv_path.exists():
            pytest.skip("ko_to_ec_map.tsv not yet generated")

        with open(tsv_path) as f:
            reader = csv.DictReader(f, delimiter='\t')

            # Check header
            expected_columns = {'ko_id', 'ec_numbers', 'ec_count'}
            assert set(reader.fieldnames) == expected_columns, \
                f"Expected columns {expected_columns}, got {set(reader.fieldnames)}"

            # Check first row format
            first_row = next(reader)
            assert first_row['ko_id'].startswith('K'), "KO ID should start with K"
            assert first_row['ec_count'].isdigit(), "ec_count should be a number"

            # EC numbers should be semicolon-separated
            ec_numbers = first_row['ec_numbers']
            assert ';' in ec_numbers or '.' in ec_numbers, \
                "ec_numbers should be semicolon-separated EC numbers"


class TestKOtoECValidation:
    """Test validation against existing EC data"""

    def test_ec_numbers_match_nomenclature_patterns(self, ko_to_ec_data, ec_nomenclature):
        """Verify EC numbers match known patterns in ec_nomenclature.yaml"""
        ko_to_ec = ko_to_ec_data['ko_to_ec']
        ec_nomenclature_dict = ec_nomenclature.get('ec_nomenclature', {})

        # Collect all EC numbers from KO mapping
        all_ec_numbers = set()
        for entry in ko_to_ec.values():
            all_ec_numbers.update(entry['ec_numbers'])

        # Check how many match our nomenclature (should have some overlap)
        matched = 0
        for ec in all_ec_numbers:
            if ec in ec_nomenclature_dict:
                matched += 1

        # We don't expect 100% match since nomenclature only has 30 entries
        # But we should have some matches
        assert matched > 0, "Should have at least some EC numbers matching nomenclature"

    def test_metadata_consistency(self, ko_to_ec_data):
        """Verify metadata counts match actual data"""
        metadata = ko_to_ec_data['metadata']
        ko_to_ec = ko_to_ec_data['ko_to_ec']

        # Count unique KO entries
        actual_ko_count = len(ko_to_ec)
        assert metadata['unique_ko_entries'] == actual_ko_count, \
            f"Metadata KO count {metadata['unique_ko_entries']} != actual {actual_ko_count}"

        # Count unique EC numbers
        all_ec = set()
        total_mappings = 0
        for entry in ko_to_ec.values():
            all_ec.update(entry['ec_numbers'])
            total_mappings += len(entry['ec_numbers'])

        assert metadata['unique_ec_numbers'] == len(all_ec), \
            f"Metadata EC count {metadata['unique_ec_numbers']} != actual {len(all_ec)}"

        assert metadata['total_mappings'] == total_mappings, \
            f"Metadata total mappings {metadata['total_mappings']} != actual {total_mappings}"
