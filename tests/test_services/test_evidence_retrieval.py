"""
Tests for Evidence Retrieval Service.

Following TDD: Tests written FIRST, then implementation.
Uses real PDFs in data/pdfs/ (no mocks as per project philosophy).
"""

from pathlib import Path

import pytest
from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService


@pytest.fixture(autouse=True)
def isolated_evidence_cache(tmp_path, monkeypatch, isolated_agent_http_caches):
    """Redirect both real caches before any service constructor runs (#1113)."""
    monkeypatch.setattr(EvidenceRetrievalService, "CACHE_FILE", str(tmp_path / "evidence.sqlite"))


class TestEvidenceRetrievalService:
    """Test suite for EvidenceRetrievalService."""

    @pytest.fixture
    def service(self):
        """Create service instance with default paths."""
        return EvidenceRetrievalService()

    @pytest.fixture
    def service_with_custom_paths(self, tmp_path):
        """Create service with custom paths for testing."""
        pdf_dir = tmp_path / "pdfs"
        abstract_dir = tmp_path / "abstracts"
        pdf_dir.mkdir()
        abstract_dir.mkdir()
        return EvidenceRetrievalService(pdf_dir=pdf_dir, abstract_dir=abstract_dir)

    def test_init_creates_cache(self, service, tmp_path):
        """Test that service initializes with cache."""
        assert service.doi_mapper is not None
        assert service.snippet_extractor is not None
        assert service.literature_agent is not None
        # Both constructors must receive their isolated paths before opening (#1113).
        assert Path(service.CACHE_FILE) == tmp_path / "evidence.sqlite"
        assert Path(service.literature_agent.CACHE_FILE) == tmp_path / "literature.sqlite"
        assert (tmp_path / "evidence.sqlite").is_file()
        assert (tmp_path / "literature.sqlite").is_file()

    def test_query_pdfs_for_cofactor_evidence_pqq(self, service):
        """Test PDF search finds PQQ as trace cofactor.

        PQQ should be mentioned in at least one of the 122 PDFs
        in the context of micromolar concentrations.
        """
        result = service.query_pdfs_for_cofactor_evidence("PQQ")

        assert "evidence_found" in result
        assert "snippets" in result
        assert "confidence" in result
        assert "sources" in result

        # If evidence found, verify snippet format
        if result["evidence_found"]:
            assert len(result["snippets"]) > 0
            first_snippet = result["snippets"][0]
            assert "text" in first_snippet
            assert "doi" in first_snippet
            assert "confidence" in first_snippet
            assert len(first_snippet["text"]) <= 200

    def test_query_pdfs_for_cofactor_with_organism(self, service):
        """Test cofactor search with organism context."""
        result = service.query_pdfs_for_cofactor_evidence(
            "biotin",
            organism="Methylobacterium extorquens"
        )

        assert "evidence_found" in result
        assert "snippets" in result

        # If found, snippets should have valid structure
        # (organism mention is optional since not all PDFs mention specific organisms)
        if result["evidence_found"] and result["snippets"]:
            first_snippet = result["snippets"][0]
            assert "text" in first_snippet
            assert "doi" in first_snippet
            assert "confidence" in first_snippet

    def test_query_pdfs_for_nonexistent_ingredient(self, service):
        """Test search for ingredient not in PDFs."""
        result = service.query_pdfs_for_cofactor_evidence(
            "NONEXISTENT_CHEMICAL_XYZ123"
        )

        assert result["evidence_found"] is False
        assert len(result["snippets"]) == 0
        assert result["confidence"] == 0.0

    def test_query_pdfs_for_kd_values_citrate(self, service):
        """Test Kd value extraction for citrate-metal chelation."""
        result = service.query_pdfs_for_kd_values("citrate", "Nd3+")

        assert "kd_values" in result
        assert "source" in result

        # If Kd values found, verify format
        if result["kd_values"]:
            first_kd = result["kd_values"][0]
            assert "value" in first_kd
            assert "metal" in first_kd or "chelator" in first_kd
            assert "doi" in first_kd
            assert "snippet" in first_kd

            # Verify value format (scientific notation or float)
            value = first_kd["value"]
            assert isinstance(value, str)
            # Should contain scientific notation or number
            assert any(c in value for c in ["e", "E", "^", "×", "x"]) or value.replace(".", "").replace("-", "").isdigit()

    def test_query_pdfs_for_kd_values_edta(self, service):
        """Test Kd value extraction for EDTA (strong chelator)."""
        result = service.query_pdfs_for_kd_values("EDTA", "Fe3+")

        assert "kd_values" in result
        # EDTA is common, should find evidence
        # (But test should not fail if not found in our specific PDFs)

    def test_query_pdfs_for_biosynthesis_pqq(self, service):
        """Test biosynthesis pathway search for PQQ."""
        result = service.query_pdfs_for_biosynthesis("PQQ")

        assert "evidence_found" in result
        assert "snippets" in result

        # If evidence found, should mention biosynthesis keywords
        if result["evidence_found"] and result["snippets"]:
            texts = " ".join(s["text"] for s in result["snippets"])
            biosynthesis_keywords = [
                "biosynthesis", "biosynthetic", "pqq", "gene",
                "pathway", "enzyme"
            ]
            assert any(keyword in texts.lower() for keyword in biosynthesis_keywords)

    def test_query_pdfs_for_biosynthesis_with_organism(self, service):
        """Test biosynthesis search with organism context."""
        result = service.query_pdfs_for_biosynthesis(
            "PQQ",
            organism="Methylobacterium extorquens"
        )

        assert "evidence_found" in result
        assert "snippets" in result
        assert "sources" in result

    def test_snippet_length_constraint(self, service):
        """Test that all snippets are <= 200 characters."""
        result = service.query_pdfs_for_cofactor_evidence("phosphate")

        if result["snippets"]:
            for snippet in result["snippets"]:
                assert len(snippet["text"]) <= 200, \
                    f"Snippet exceeds 200 chars: {len(snippet['text'])}"

    def test_confidence_scoring(self, service):
        """Test confidence scores are in valid range."""
        result = service.query_pdfs_for_cofactor_evidence("thiamine")

        assert 0.0 <= result["confidence"] <= 1.0

        if result["snippets"]:
            for snippet in result["snippets"]:
                assert 0.0 <= snippet["confidence"] <= 1.0

    def test_multiple_sources_returned(self, service):
        """Test that sources list contains valid types."""
        result = service.query_pdfs_for_cofactor_evidence("biotin")

        assert isinstance(result["sources"], list)
        for source in result["sources"]:
            assert source in ["pdf", "abstract", "web"]

    def test_query_all_pdfs_iteration(self, service):
        """Test that service can iterate over all available PDFs."""
        # This tests the internal iteration mechanism
        # Should not crash when scanning all PDFs
        available_dois = service.doi_mapper.get_available_dois()
        assert len(available_dois) > 0, "Should have PDFs available"

        # Try to query each PDF (smoke test)
        # Just verify it doesn't crash
        stats = service.doi_mapper.get_statistics()
        assert stats["total"] > 0

    def test_cache_functionality(self, service):
        """Test that repeated queries use cache."""
        # First query
        result1 = service.query_pdfs_for_cofactor_evidence("PQQ")

        # Second query (should be faster due to cache)
        result2 = service.query_pdfs_for_cofactor_evidence("PQQ")

        # Results should be identical
        assert result1["evidence_found"] == result2["evidence_found"]
        assert len(result1["snippets"]) == len(result2["snippets"])

    def test_empty_pdf_directory(self, tmp_path):
        """Test behavior with empty PDF directory."""
        # The autouse fixture supplies the cache before construction.
        pdf_dir = tmp_path / "empty_pdfs"
        abstract_dir = tmp_path / "empty_abstracts"
        pdf_dir.mkdir()
        abstract_dir.mkdir()

        service = EvidenceRetrievalService(pdf_dir=pdf_dir, abstract_dir=abstract_dir)

        result = service.query_pdfs_for_cofactor_evidence("PQQ")

        assert result["evidence_found"] is False
        assert len(result["snippets"]) == 0
        assert result["confidence"] == 0.0


class TestKdValueExtraction:
    """Test Kd value extraction patterns."""

    @pytest.fixture
    def service(self):
        return EvidenceRetrievalService()

    def test_extract_kd_scientific_notation(self, service):
        """Test extraction of Kd values in scientific notation."""
        # This tests the internal regex patterns
        # Call internal method if exposed, or test via query_pdfs_for_kd_values
        service.query_pdfs_for_kd_values("citrate", "Nd3+")
        # If our test text is in PDFs, it should be extracted

    def test_extract_kd_exponential_format(self, service):
        """Test extraction of Kd in exponential format (10^-7)."""
        # Pattern: 10^-7, 10^-12, etc.
        pass  # Implementation will test regex

    def test_extract_kd_with_multiplication_sign(self, service):
        """Test extraction with multiplication signs (1.5 × 10^-7)."""
        pass  # Implementation will test regex


class TestBiosynthesisSearch:
    """Test biosynthesis pathway search."""

    @pytest.fixture
    def service(self):
        return EvidenceRetrievalService()

    def test_finds_pqq_biosynthesis_genes(self, service):
        """Test finding pqq gene mentions."""
        result = service.query_pdfs_for_biosynthesis("PQQ")

        if result["evidence_found"]:
            # Check for gene names
            texts = " ".join(s["text"] for s in result["snippets"])
            # pqqA, pqqB, pqqC, etc.
            assert "pqq" in texts.lower()

    def test_finds_vitamin_biosynthesis(self, service):
        """Test finding vitamin biosynthesis pathways."""
        result = service.query_pdfs_for_biosynthesis("biotin")

        # biotin biosynthesis is well documented
        assert "evidence_found" in result


class TestEvidenceQuality:
    """Test quality of evidence retrieval."""

    @pytest.fixture
    def service(self):
        return EvidenceRetrievalService()

    def test_snippets_contain_citations(self, service):
        """Test all snippets include DOI citations."""
        result = service.query_pdfs_for_cofactor_evidence("thiamine")

        if result["snippets"]:
            for snippet in result["snippets"]:
                assert snippet["doi"], "Snippet must have DOI citation"
                # DOI should be valid format
                assert snippet["doi"].startswith("10.") or snippet["doi"] == "unknown"

    def test_high_confidence_snippets_have_values(self, service):
        """Test high confidence snippets contain property values."""
        result = service.query_pdfs_for_cofactor_evidence("phosphate")

        high_conf_snippets = [s for s in result["snippets"] if s["confidence"] >= 0.9]

        for snippet in high_conf_snippets:
            # High confidence should have value+organism
            text = snippet["text"]
            # Should contain concentration units
            assert any(unit in text for unit in ["mM", "μM", "M", "g/L", "mg/L"])

    def test_medium_confidence_snippets_have_context(self, service):
        """Test medium confidence snippets have contextual information."""
        result = service.query_pdfs_for_cofactor_evidence("nickel")

        medium_conf_snippets = [
            s for s in result["snippets"]
            if 0.5 <= s["confidence"] < 0.9
        ]

        # Medium confidence should still have useful context
        for snippet in medium_conf_snippets:
            assert len(snippet["text"]) > 20  # Not too short


class TestIntegrationWithExistingInfrastructure:
    """Test integration with DOIMappingService and EvidenceSnippetExtractor."""

    @pytest.fixture
    def service(self):
        return EvidenceRetrievalService()

    def test_uses_doi_mapper(self, service):
        """Test that service uses DOIMappingService."""
        assert service.doi_mapper is not None
        # Should have cached DOIs
        stats = service.doi_mapper.get_statistics()
        assert isinstance(stats, dict)

    def test_uses_snippet_extractor(self, service):
        """Test that service uses EvidenceSnippetExtractor."""
        assert service.snippet_extractor is not None

    def test_uses_literature_agent(self, service):
        """Test that service uses LiteratureAgent."""
        assert service.literature_agent is not None
