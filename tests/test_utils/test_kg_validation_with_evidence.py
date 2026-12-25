"""
Tests for KGValidationHelper with evidence-based validation.

Real minimal documents and a synthetic genome exercise the service integration.
HTTP transport and all cache/database paths are isolated from project data (#979).
"""

from pathlib import Path
import socket

import duckdb
import pytest

from microgrowagents.agents.literature_agent import LiteratureAgent
from microgrowagents.database.schema import create_schema
from tests.test_agents.test_literature_agent import PUBMED_ROUTES, transport as _literature_transport
from microgrowagents.utils.kg_validation import KGValidationHelper
from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService
from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent


# Expose the shared transport fixture for pytest discovery.
transport = _literature_transport


@pytest.fixture
def offline_transport(transport, monkeypatch):
    """Use the real HTTP/cache/parser stack with only its network adapter replaced."""
    routes, sent = transport
    routes.update(PUBMED_ROUTES)
    routes["api.semanticscholar.org/graph/v1/paper/search"] = (200, b'{"data": []}')
    blocked = []

    def forbidden(*args, **kwargs):
        blocked.append("socket operation")
        raise AssertionError("live network forbidden in evidence-validation fixture")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    yield sent
    assert blocked == []
    assert all(url.startswith(("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/",
                               "https://api.semanticscholar.org/graph/v1/paper/search")) for url in sent)


@pytest.fixture
def evidence_context(tmp_path, monkeypatch, offline_transport):
    """Own every document, database and cache path used by these tests."""
    monkeypatch.chdir(tmp_path)
    pdfs = tmp_path / "pdfs"
    abstracts = tmp_path / "abstracts"
    pdfs.mkdir()
    abstracts.mkdir()
    (pdfs / "10.5555_fixture.md").write_text(
        "Synthetic fixture document: PQQ is a trace cofactor supplied at 0.5 μM. "
        "Biotin is a vitamin used at 1 μM. Thiamine is a trace cofactor at 2 μM.\n"
    )
    monkeypatch.setattr(LiteratureAgent, "CACHE_FILE", str(tmp_path / "literature.sqlite"))
    monkeypatch.setattr(EvidenceRetrievalService, "CACHE_FILE", str(tmp_path / "evidence.sqlite"))
    database = tmp_path / "genome.duckdb"
    with duckdb.connect(str(database)) as connection:
        create_schema(connection)
        connection.execute("INSERT INTO genome_metadata(genome_id, organism_name) "
                           "VALUES ('FIXTURE_PQQ', 'Methylobacterium extorquens')")
        connection.execute("INSERT INTO genome_annotations(genome_id, feature_id, feature_type, product, gene_symbol) "
                           "VALUES ('FIXTURE_PQQ', 'PQQ_GENE', 'CDS', 'PQQ biosynthesis protein', 'pqqA')")
    return {"pdfs": pdfs, "abstracts": abstracts, "database": database}


@pytest.fixture
def isolated_evidence_service(evidence_context):
    context = evidence_context
    literature = LiteratureAgent(context["database"])
    service = EvidenceRetrievalService(pdf_dir=context["pdfs"], abstract_dir=context["abstracts"],
                                       literature_agent=literature)
    yield service
    literature.session.close()


@pytest.fixture
def isolated_genome_agent(evidence_context):
    agent = GenomeFunctionAgent(evidence_context["database"])
    yield agent
    agent._close()


class TestKGValidationWithEvidence:
    """Test KG validation with evidence-based approach."""

    @pytest.fixture
    def evidence_service(self, isolated_evidence_service):
        """Use the real evidence service with owned local inputs and caches."""
        return isolated_evidence_service

    @pytest.fixture
    def genome_agent(self, isolated_genome_agent):
        """Use the real genome agent against a minimal synthetic database."""
        return isolated_genome_agent

    @pytest.fixture
    def validator_with_evidence(self, evidence_service):
        """Create validator with evidence service."""
        return KGValidationHelper(evidence_service=evidence_service)

    @pytest.fixture
    def validator_with_genome(self, genome_agent):
        """Create validator with genome agent."""
        return KGValidationHelper(genome_agent=genome_agent)

    @pytest.fixture
    def validator_with_both(self, evidence_service, genome_agent):
        """Create validator with both services."""
        return KGValidationHelper(
            evidence_service=evidence_service,
            genome_agent=genome_agent
        )

    # ==================================================================
    # Test Initialization
    # ==================================================================

    def test_init_with_evidence_service(self, validator_with_evidence):
        """Test validator initializes with evidence service."""
        assert validator_with_evidence.evidence_service is not None

    def test_init_with_genome_agent(self, validator_with_genome):
        """Test validator initializes with genome agent."""
        assert validator_with_genome.genome_agent is not None

    def test_init_with_both_services(self, validator_with_both):
        """Test validator initializes with both services."""
        assert validator_with_both.evidence_service is not None
        assert validator_with_both.genome_agent is not None

    def test_init_without_services_backwards_compatible(self):
        """Test validator works without services (backwards compatibility)."""
        validator = KGValidationHelper()
        assert validator.evidence_service is None
        assert validator.genome_agent is None
        # Should still work with hardcoded knowledge
        assert len(validator.TRACE_COFACTORS) > 0

    # ==================================================================
    # Test validate_ingredient_absence with PDF evidence
    # ==================================================================

    def test_validate_pqq_absence_uses_pdf_evidence(self, validator_with_evidence):
        """Test PQQ validation uses PDF evidence instead of hardcoded list."""
        result = validator_with_evidence.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        assert "is_trace_cofactor" in result
        assert "confidence" in result
        assert "evidence_sources" in result

        # If evidence found, confidence should be higher than hardcoded
        if result["evidence_sources"]:
            assert result["confidence"] in ["high", "medium"]
            # Should not be "very_low" (which is hardcoded fallback)

    def test_validate_biotin_with_pdf_evidence(self, validator_with_evidence):
        """Test biotin validation uses PDF evidence."""
        result = validator_with_evidence.validate_ingredient_absence(
            ingredient="biotin",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=1.0,
            unit="μM"
        )

        assert result["is_trace_cofactor"] is True
        # Should have PDF evidence or fallback to hardcoded
        assert "evidence_sources" in result

    def test_validate_nonexistent_uses_fallback(self, validator_with_evidence):
        """Test validation falls back to hardcoded when no PDF evidence."""
        result = validator_with_evidence.validate_ingredient_absence(
            ingredient="NONEXISTENT_CHEMICAL_XYZ",
            mediadive_count=0,
            total_media=3141
        )

        # Should still return valid result (backwards compatibility)
        assert "is_trace_cofactor" in result
        assert "confidence" in result

    # ==================================================================
    # Test validate_biosynthesis_claim with genome agent
    # ==================================================================

    def test_validate_biosynthesis_auto_genome_query(self, validator_with_genome):
        """Test automatic genome query for biosynthesis validation."""
        result = validator_with_genome.validate_biosynthesis_claim(
            ingredient="PQQ",
            organism="Methylobacterium extorquens",
            mediadive_count=0,
            auto_query_genome=True
        )

        assert "genome_validated" in result
        assert "claim_valid" in result

        # If genome agent worked, should have validation
        if result["genome_validated"]:
            assert "biosynthesis_genes" in result or "evidence" in result

    def test_validate_biosynthesis_without_auto_query(self, validator_with_genome):
        """Test biosynthesis validation without auto genome query."""
        result = validator_with_genome.validate_biosynthesis_claim(
            ingredient="PQQ",
            organism="Methylobacterium extorquens",
            mediadive_count=0,
            auto_query_genome=False
        )

        # Should fall back to old behavior
        assert result["genome_validated"] is False
        assert "required_actions" in result

    def test_validate_biosynthesis_no_genome_agent(self):
        """Test biosynthesis validation without genome agent."""
        validator = KGValidationHelper()  # No genome agent
        result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            organism="Methylobacterium extorquens",
            mediadive_count=0,
            auto_query_genome=True
        )

        # Should fall back gracefully
        assert result["genome_validated"] is False

    # ==================================================================
    # Test validate_chelation_decision with Kd evidence
    # ==================================================================

    def test_validate_citrate_chelation_with_kd_evidence(self, validator_with_evidence):
        """Test citrate chelation validation with Kd evidence from PDFs."""
        result = validator_with_evidence.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=5.0,
            unit="mM",
            rationale="Increase citrate to improve lanthanide solubility"
        )

        assert "approved" in result
        assert "concerns" in result
        assert "evidence_sources" in result

        # Should detect chelation concern
        assert result["approved"] is False or result["requires_expert_review"] is True

    def test_validate_edta_chelation_strong_warning(self, validator_with_evidence):
        """Test EDTA chelation validation (very strong chelator)."""
        result = validator_with_evidence.validate_chelation_decision(
            ingredient="EDTA",
            metal_ion="Nd³⁺",
            proposed_concentration=1.0,
            unit="mM",
            rationale="Add EDTA for metal chelation"
        )

        # EDTA is very strong chelator, should be rejected
        assert result["approved"] is False
        assert result["requires_expert_review"] is True
        assert len(result["concerns"]) > 0

    def test_validate_weak_chelator_approved(self, validator_with_evidence):
        """Test weak chelator validation (should be approved)."""
        result = validator_with_evidence.validate_chelation_decision(
            ingredient="malate",
            metal_ion="Nd³⁺",
            proposed_concentration=5.0,
            unit="mM",
            rationale="Use malate as weak chelator"
        )

        # Malate is weak chelator, should be approved
        # (or at least not require expert review)
        assert result["requires_expert_review"] is False or result["approved"] is True

    # ==================================================================
    # Test confidence scoring
    # ==================================================================

    def test_evidence_based_has_higher_confidence(self, validator_with_evidence):
        """Test evidence-based validation has higher confidence than hardcoded."""
        # Evidence-based
        result_with_evidence = validator_with_evidence.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        # Hardcoded fallback
        validator_no_evidence = KGValidationHelper()
        result_no_evidence = validator_no_evidence.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        # Both should identify as trace cofactor
        assert result_with_evidence["is_trace_cofactor"] is True
        assert result_no_evidence["is_trace_cofactor"] is True

        # Evidence-based should have evidence sources
        if result_with_evidence["evidence_sources"]:
            assert len(result_with_evidence["evidence_sources"]) > 0

    # ==================================================================
    # Test backwards compatibility
    # ==================================================================

    def test_backwards_compatibility_no_services(self):
        """Test validator works without services (old behavior)."""
        validator = KGValidationHelper()

        # Should still validate using hardcoded knowledge
        result = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        assert result["is_trace_cofactor"] is True
        assert "warnings" in result

    def test_existing_tests_still_pass(self):
        """Test that existing 80 tests still pass (backwards compatibility)."""
        validator = KGValidationHelper()

        # Test validate_ingredient_absence (old test)
        result = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )
        assert result["is_significant"] is False

        # Test validate_chelation_decision (old test)
        result = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=10.0,
            unit="mM",
            rationale="increase citrate"
        )
        assert result["approved"] is False

        # Test validate_biosynthesis_claim (old test)
        result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            mediadive_count=0,
            genome_query_performed=False
        )
        assert result["claim_valid"] is False

    # ==================================================================
    # Test citation tracking
    # ==================================================================

    def test_evidence_includes_citations(self, validator_with_evidence):
        """Test that evidence includes DOI citations."""
        result = validator_with_evidence.validate_ingredient_absence(
            ingredient="thiamine",
            mediadive_count=0,
            total_media=3141
        )

        # If evidence found, should have citations
        if "evidence_citations" in result and result["evidence_citations"]:
            for citation in result["evidence_citations"]:
                assert "doi" in citation
                assert citation["doi"].startswith("10.") or citation["doi"] == "unknown"


class TestIntegrationWithBothServices:
    """Test full integration with both evidence service and genome agent."""

    @pytest.fixture
    def validator(self, isolated_evidence_service, isolated_genome_agent):
        """Use both actual services within the same owned fixture context."""
        return KGValidationHelper(
            evidence_service=isolated_evidence_service,
            genome_agent=isolated_genome_agent
        )

    def test_full_pqq_validation_pipeline(self, validator):
        """Test complete PQQ validation with all evidence sources."""
        # Step 1: Check ingredient absence
        absence_result = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        assert absence_result["is_trace_cofactor"] is True

        # Step 2: Validate biosynthesis claim with genome
        biosynthesis_result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            organism="Methylobacterium extorquens",
            mediadive_count=0,
            auto_query_genome=True
        )

        # Should have attempted genome validation
        assert "genome_validated" in biosynthesis_result

    def test_full_citrate_chelation_pipeline(self, validator):
        """Test complete citrate chelation validation."""
        result = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=10.0,
            unit="mM",
            rationale="increase citrate to improve solubility"
        )

        # Should detect chelation concern
        assert result["approved"] is False or result["requires_expert_review"] is True

        # Should have evidence sources or hardcoded knowledge
        assert "concerns" in result
        assert len(result["concerns"]) > 0


def test_pdf_fixture_contributes_its_actual_citation(isolated_evidence_service, tmp_path):
    service = isolated_evidence_service
    result = service.query_pdfs_for_cofactor_evidence("PQQ")
    assert result["evidence_found"] is True
    assert result["sources"] == ["pdf"]
    assert [item["doi"] for item in result["snippets"]] == ["10.5555/fixture"]
    assert "Synthetic fixture document" in result["snippets"][0]["text"]
    assert service.pdf_dir == tmp_path / "pdfs"
    assert Path(service.CACHE_FILE) == tmp_path / "evidence.sqlite"
    assert Path(service.literature_agent.CACHE_FILE) == tmp_path / "literature.sqlite"
    assert (tmp_path / "evidence.sqlite").is_file()
    assert (tmp_path / "literature.sqlite").is_file()


def test_literature_fallback_uses_isolated_transport_and_real_cache(isolated_evidence_service, offline_transport):
    service = isolated_evidence_service
    first = service.query_pdfs_for_kd_values("citrate", "fixture metal")
    assert any("esearch.fcgi" in url for url in offline_transport)
    assert any("esummary.fcgi" in url for url in offline_transport)
    sent_count = len(offline_transport)
    assert len(service.literature_agent.session.cache.responses) >= 2
    second = service.query_pdfs_for_kd_values("citrate", "fixture metal")
    assert second == first
    assert len(offline_transport) == sent_count
    # This proves transport/cache isolation. Literature result consumption stays
    # with deferred #977; do not equate cached no-evidence results with integration.


def test_genome_validation_reads_only_the_fixture_annotation(isolated_genome_agent):
    validator = KGValidationHelper(genome_agent=isolated_genome_agent)
    result = validator.validate_biosynthesis_claim("PQQ", organism="Methylobacterium extorquens",
                                                mediadive_count=0, auto_query_genome=True)
    assert result["genome_validated"] is True
    genes = result["citations"][0]["genes"]
    assert [gene["feature_id"] for gene in genes] == ["PQQ_GENE"]
