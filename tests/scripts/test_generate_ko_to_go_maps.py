"""
Tests for KO-to-GO mapping generation scripts.

Tests both Bakta-based and UniProt-based mapping generation.
"""

import re
from pathlib import Path

import pytest
import yaml

# Requires KO→GO maps generated from full genome data (absent in CI / fresh checkouts).
pytestmark = pytest.mark.skipif(
    not Path("data/references/ko_to_go_map_bakta.yaml").exists(),
    reason="requires generated data/references/ko_to_go_map_bakta.yaml (full-data only)",
)


# Test data paths
DATA_DIR = Path(__file__).parent.parent.parent / "data"
REFERENCES_DIR = DATA_DIR / "references"
BAKTA_MAP_YAML = REFERENCES_DIR / "ko_to_go_map_bakta.yaml"
BAKTA_MAP_TSV = REFERENCES_DIR / "ko_to_go_map_bakta.tsv"
UNIPROT_MAP_YAML = REFERENCES_DIR / "ko_to_go_map_uniprot.yaml"
UNIPROT_MAP_TSV = REFERENCES_DIR / "ko_to_go_map_uniprot.tsv"


# Regex patterns
KO_PATTERN = re.compile(r'^K\d{5}$')
GO_PATTERN = re.compile(r'^GO:\d{7}$')


class TestBaktaMapping:
    """Tests for Bakta-based KO-to-GO mapping."""

    def test_bakta_mapping_file_exists(self):
        """Verify YAML file was created."""
        assert BAKTA_MAP_YAML.exists(), f"Bakta mapping file not found: {BAKTA_MAP_YAML}"

    def test_bakta_tsv_file_exists(self):
        """Verify TSV file was created."""
        assert BAKTA_MAP_TSV.exists(), f"Bakta TSV file not found: {BAKTA_MAP_TSV}"

    def test_bakta_mapping_structure(self):
        """Verify YAML structure is correct."""
        with open(BAKTA_MAP_YAML) as f:
            data = yaml.safe_load(f)

        # Check top-level keys
        assert "metadata" in data, "Missing 'metadata' key"
        assert "ko_to_go" in data, "Missing 'ko_to_go' key"

        # Check metadata structure
        metadata = data["metadata"]
        assert "source" in metadata
        assert "genomes_analyzed" in metadata
        assert "total_ko_entries" in metadata
        assert "total_go_terms" in metadata
        assert "date_generated" in metadata

        # Check at least one KO entry has proper structure
        if data["ko_to_go"]:
            ko_id = next(iter(data["ko_to_go"]))
            ko_entry = data["ko_to_go"][ko_id]
            assert "go_terms" in ko_entry
            assert "total_go_terms" in ko_entry

            if ko_entry["go_terms"]:
                go_term = ko_entry["go_terms"][0]
                assert "go_id" in go_term
                assert "support_genes" in go_term

    def test_bakta_ko_id_format(self):
        """Verify all KO IDs match Kxxxxx format."""
        with open(BAKTA_MAP_YAML) as f:
            data = yaml.safe_load(f)

        for ko_id in data["ko_to_go"].keys():
            assert KO_PATTERN.match(ko_id), f"Invalid KO ID format: {ko_id}"

    def test_bakta_go_id_format(self):
        """Verify all GO IDs match GO:xxxxxxx format."""
        with open(BAKTA_MAP_YAML) as f:
            data = yaml.safe_load(f)

        for ko_entry in data["ko_to_go"].values():
            for go_term in ko_entry.get("go_terms", []):
                go_id = go_term["go_id"]
                assert GO_PATTERN.match(go_id), f"Invalid GO ID format: {go_id}"

    def test_bakta_metadata_consistency(self):
        """Verify metadata counts match actual data."""
        with open(BAKTA_MAP_YAML) as f:
            data = yaml.safe_load(f)

        metadata = data["metadata"]
        ko_to_go = data["ko_to_go"]

        # Count actual KO entries
        actual_ko_count = len(ko_to_go)
        assert metadata["total_ko_entries"] == actual_ko_count, \
            f"Metadata KO count ({metadata['total_ko_entries']}) doesn't match actual ({actual_ko_count})"

        # Count actual GO terms
        all_go_terms = set()
        for ko_entry in ko_to_go.values():
            for go_term in ko_entry.get("go_terms", []):
                all_go_terms.add(go_term["go_id"])
        actual_go_count = len(all_go_terms)
        assert metadata["total_go_terms"] == actual_go_count, \
            f"Metadata GO count ({metadata['total_go_terms']}) doesn't match actual ({actual_go_count})"

    def test_bakta_tsv_structure(self):
        """Verify TSV file has correct columns and format."""
        with open(BAKTA_MAP_TSV) as f:
            lines = f.readlines()

        # Check header
        assert len(lines) > 0, "TSV file is empty"
        header = lines[0].strip().split('\t')
        assert "ko_id" in header
        assert "go_terms" in header
        assert "go_count" in header
        assert "support_genes" in header

        # Check at least one data row
        if len(lines) > 1:
            row = lines[1].strip().split('\t')
            assert len(row) == len(header), "Row column count doesn't match header"


class TestKEGGMapping:
    """Tests for KEGG-based KO-to-GO mapping (via generate_ko_to_go_map_uniprot.py)."""

    pytestmark = pytest.mark.skipif(
        not (UNIPROT_MAP_YAML.is_file() and UNIPROT_MAP_TSV.is_file()),
        reason="requires both local-only ko_to_go_map_uniprot files (KEGG licence; #966)",
    )

    def test_kegg_mapping_file_exists(self):
        """Verify YAML file was created."""
        assert UNIPROT_MAP_YAML.exists(), f"KEGG mapping file not found: {UNIPROT_MAP_YAML}"

    def test_kegg_tsv_file_exists(self):
        """Verify TSV file was created."""
        assert UNIPROT_MAP_TSV.exists(), f"KEGG TSV file not found: {UNIPROT_MAP_TSV}"

    def test_kegg_mapping_structure(self):
        """Verify YAML structure is correct."""
        with open(UNIPROT_MAP_YAML) as f:
            data = yaml.safe_load(f)

        # Check top-level keys
        assert "metadata" in data, "Missing 'metadata' key"
        assert "ko_to_go" in data, "Missing 'ko_to_go' key"

        # Check metadata structure
        metadata = data["metadata"]
        assert "source" in metadata
        assert "KEGG" in metadata["source"], "Source should mention KEGG"
        assert "api_endpoints" in metadata or "api_endpoint" in metadata
        assert "ko_entries_queried" in metadata
        assert "successful_mappings" in metadata
        assert "date_generated" in metadata

        # Check at least one KO entry has proper structure
        if data["ko_to_go"]:
            ko_id = next(iter(data["ko_to_go"]))
            ko_entry = data["ko_to_go"][ko_id]
            assert "go_terms" in ko_entry
            assert "total_go_terms" in ko_entry

            if ko_entry["go_terms"]:
                go_term = ko_entry["go_terms"][0]
                assert "go_id" in go_term
                assert "go_aspect" in go_term

    def test_kegg_ko_coverage(self):
        """Verify reasonable coverage (>50% of KO IDs)."""
        with open(UNIPROT_MAP_YAML) as f:
            data = yaml.safe_load(f)

        metadata = data["metadata"]
        queried = metadata["ko_entries_queried"]
        successful = metadata["successful_mappings"]

        # Should have >50% coverage
        coverage_ratio = successful / queried if queried > 0 else 0
        assert coverage_ratio > 0.5, \
            f"Coverage too low: {successful}/{queried} = {coverage_ratio:.1%}"

    def test_kegg_go_id_format(self):
        """Verify all GO IDs match GO:xxxxxxx format."""
        with open(UNIPROT_MAP_YAML) as f:
            data = yaml.safe_load(f)

        for ko_entry in data["ko_to_go"].values():
            for go_term in ko_entry.get("go_terms", []):
                go_id = go_term["go_id"]
                assert GO_PATTERN.match(go_id), f"Invalid GO ID format: {go_id}"

    def test_kegg_go_aspect_values(self):
        """Verify GO aspects are valid."""
        valid_aspects = {
            "molecular_function",
            "biological_process",
            "cellular_component",
            None  # Some entries may not have aspect enriched
        }

        with open(UNIPROT_MAP_YAML) as f:
            data = yaml.safe_load(f)

        for ko_entry in data["ko_to_go"].values():
            for go_term in ko_entry.get("go_terms", []):
                aspect = go_term.get("go_aspect")
                assert aspect in valid_aspects, \
                    f"Invalid GO aspect: {aspect}"

    def test_kegg_known_mapping(self):
        """Verify known KO-GO mapping (K00001 -> GO:0004022)."""
        with open(UNIPROT_MAP_YAML) as f:
            data = yaml.safe_load(f)

        # K00001 is alcohol dehydrogenase and should have GO:0004022
        if "K00001" in data["ko_to_go"]:
            ko_entry = data["ko_to_go"]["K00001"]
            go_ids = [gt["go_id"] for gt in ko_entry.get("go_terms", [])]
            assert "GO:0004022" in go_ids, \
                f"Expected GO:0004022 for K00001, got: {go_ids}"

    def test_kegg_metadata_consistency(self):
        """Verify metadata counts match actual data."""
        with open(UNIPROT_MAP_YAML) as f:
            data = yaml.safe_load(f)

        metadata = data["metadata"]
        ko_to_go = data["ko_to_go"]

        # Count actual successful mappings
        actual_successful = len(ko_to_go)
        assert metadata["successful_mappings"] == actual_successful, \
            f"Metadata successful count ({metadata['successful_mappings']}) doesn't match actual ({actual_successful})"

    def test_kegg_tsv_structure(self):
        """Verify TSV file has correct columns and format."""
        with open(UNIPROT_MAP_TSV) as f:
            lines = f.readlines()

        # Check header
        assert len(lines) > 0, "TSV file is empty"
        header = lines[0].strip().split('\t')
        assert "ko_id" in header
        assert "go_terms" in header
        assert "go_count" in header

        # Check at least one data row
        if len(lines) > 1:
            row = lines[1].strip().split('\t')
            assert len(row) == len(header), "Row column count doesn't match header"


class TestCrossValidation:
    """Cross-validation tests between Bakta and KEGG mappings."""

    pytestmark = pytest.mark.skipif(
        not (UNIPROT_MAP_YAML.is_file() and UNIPROT_MAP_TSV.is_file()),
        reason="requires both local-only ko_to_go_map_uniprot files (KEGG licence; #966)",
    )

    @pytest.fixture
    def bakta_data(self):
        """Load Bakta mapping data."""
        with open(BAKTA_MAP_YAML) as f:
            return yaml.safe_load(f)

    @pytest.fixture
    def kegg_data(self):
        """Load KEGG mapping data."""
        with open(UNIPROT_MAP_YAML) as f:
            return yaml.safe_load(f)

    def test_bakta_kegg_overlap(self, bakta_data, kegg_data):
        """Compare KO IDs present in both mappings."""
        bakta_kos = set(bakta_data["ko_to_go"].keys())
        kegg_kos = set(kegg_data["ko_to_go"].keys())

        overlap = bakta_kos & kegg_kos

        # Report overlap statistics
        print(f"\nBakta KO entries: {len(bakta_kos)}")
        print(f"KEGG KO entries: {len(kegg_kos)}")
        print(f"Overlap: {len(overlap)} KO IDs")

        if bakta_kos:
            overlap_ratio = len(overlap) / len(bakta_kos)
            print(f"Bakta overlap coverage: {overlap_ratio:.1%}")

        # Should have some overlap if KEGG dataset is comprehensive (>1000 KO IDs)
        # For smaller test datasets, overlap is not guaranteed
        kegg_metadata = kegg_data["metadata"]
        if bakta_kos and kegg_metadata["ko_entries_queried"] > 1000:
            assert len(overlap) > 0, "No overlap between Bakta and KEGG mappings in comprehensive dataset"

    def test_go_term_consistency(self, bakta_data, kegg_data):
        """Check if GO terms agree between sources for overlapping KOs."""
        bakta_kos = set(bakta_data["ko_to_go"].keys())
        kegg_kos = set(kegg_data["ko_to_go"].keys())
        overlap = bakta_kos & kegg_kos

        if not overlap:
            pytest.skip("No overlapping KO IDs to compare")

        agreements = 0
        total_compared = 0

        for ko_id in overlap:
            bakta_gos = {g["go_id"] for g in bakta_data["ko_to_go"][ko_id].get("go_terms", [])}
            kegg_gos = {g["go_id"] for g in kegg_data["ko_to_go"][ko_id].get("go_terms", [])}

            if bakta_gos and kegg_gos:
                total_compared += 1
                # Check if there's any GO term agreement
                if bakta_gos & kegg_gos:
                    agreements += 1

        if total_compared > 0:
            agreement_ratio = agreements / total_compared
            print(f"\nGO term agreement: {agreements}/{total_compared} = {agreement_ratio:.1%}")

    def test_coverage_comparison(self, bakta_data, kegg_data):
        """Compare coverage statistics between sources."""
        bakta_metadata = bakta_data["metadata"]
        kegg_metadata = kegg_data["metadata"]

        print("\n=== Coverage Comparison ===")
        print("Bakta:")
        print(f"  - KO entries: {bakta_metadata['total_ko_entries']}")
        print(f"  - GO terms: {bakta_metadata['total_go_terms']}")
        print(f"  - Genomes analyzed: {bakta_metadata.get('genomes_analyzed', 'N/A')}")

        print("\nKEGG:")
        print(f"  - KO entries queried: {kegg_metadata['ko_entries_queried']}")
        print(f"  - Successful mappings: {kegg_metadata['successful_mappings']}")
        print(f"  - Coverage: {kegg_metadata['successful_mappings']/kegg_metadata['ko_entries_queried']:.1%}")

        # Both should have some data
        assert bakta_metadata["total_ko_entries"] >= 0
        assert kegg_metadata["successful_mappings"] > 0
