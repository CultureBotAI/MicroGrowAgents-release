"""
Tests for LanthanideGenesAgent.
"""

import pytest
from pathlib import Path

from microgrowagents.agents.lanthanide_genes_agent import LanthanideGenesAgent


class TestLanthanideGenesAgent:
    """Test LanthanideGenesAgent functionality."""

    @pytest.fixture
    def agent(self):
        """Create LanthanideGenesAgent instance for testing."""
        return LanthanideGenesAgent(
            db_path=Path("data/processed/microgrow.duckdb")
        )

    @pytest.fixture
    def am1_organism(self):
        """M. extorquens AM1 genome ID."""
        return "SAMN31331780"

    def test_agent_initialization(self, agent):
        """Test agent initialization."""
        assert agent is not None
        assert agent.db_path is not None
        assert agent.gene_categories is not None
        assert len(agent.gene_categories) == 8

    def test_gene_categories_defined(self, agent):
        """Test all 8 gene categories are defined."""
        expected_categories = [
            "xoxf_methanol_dehydrogenase",
            "mxaf_comparison",
            "tonb_receptors",
            "siderophore_biosynthesis",
            "formaldehyde_metabolism",
            "pqq_biosynthesis",
            "metal_transport",
            "regulatory_systems"
        ]

        for category in expected_categories:
            assert category in agent.gene_categories
            assert "name" in agent.gene_categories[category]
            assert "description" in agent.gene_categories[category]
            assert "patterns" in agent.gene_categories[category]

    def test_category_patterns_structure(self, agent):
        """Test category patterns have required fields."""
        for category_name, category_data in agent.gene_categories.items():
            patterns = category_data["patterns"]
            assert "gene_symbols" in patterns
            assert "product_keywords" in patterns
            assert "ec_numbers" in patterns
            assert "go_terms" in patterns

    def test_find_xoxf_genes(self, agent, am1_organism):
        """
        Test finding XoxF genes in M. extorquens AM1.

        AM1 is known to have xoxF gene (JKFIOO_14125).
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        # Check structure
        assert "categories" in data
        assert "summary" in data
        assert "xoxf_methanol_dehydrogenase" in data["categories"]

        # Should find at least 1 XoxF gene
        xoxf_data = data["categories"]["xoxf_methanol_dehydrogenase"]
        assert xoxf_data["count"] >= 1

        # Check if JKFIOO_14125 found (known xoxF gene)
        genes = xoxf_data["genes"]
        locus_tags = [g.get("locus_tag") for g in genes]
        assert "JKFIOO_14125" in locus_tags

    def test_find_tonb_receptors(self, agent, am1_organism):
        """
        Test finding TonB-dependent receptors.

        AM1 should have multiple TonB receptors (typically 7-14).
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["tonb_receptors"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        tonb_data = data["categories"]["tonb_receptors"]
        # Should find multiple TonB receptors
        assert tonb_data["count"] >= 7, f"Expected ≥7 TonB receptors, found {tonb_data['count']}"

    def test_find_siderophore_genes(self, agent, am1_organism):
        """
        Test finding siderophore biosynthesis genes.

        AM1 should have siderophore-related genes.
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["siderophore_biosynthesis"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        sid_data = data["categories"]["siderophore_biosynthesis"]
        # Should find some siderophore genes
        assert sid_data["count"] >= 5, f"Expected ≥5 siderophore genes, found {sid_data['count']}"

    def test_find_pqq_genes(self, agent, am1_organism):
        """
        Test finding PQQ biosynthesis genes.

        AM1 should have pqq genes (pqqA-G).
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["pqq_biosynthesis"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        pqq_data = data["categories"]["pqq_biosynthesis"]
        # Should find PQQ biosynthesis genes
        assert pqq_data["count"] >= 7, f"Expected ≥7 PQQ genes, found {pqq_data['count']}"

    def test_find_formaldehyde_metabolism_genes(self, agent, am1_organism):
        """
        Test finding formaldehyde metabolism genes.

        AM1 should have formaldehyde-activating enzyme and related genes.
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["formaldehyde_metabolism"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        fald_data = data["categories"]["formaldehyde_metabolism"]
        # Should find formaldehyde metabolism genes
        assert fald_data["count"] >= 2

    def test_find_all_categories(self, agent, am1_organism):
        """
        Test finding genes across all 8 categories.

        Total should be ≥50 genes for AM1.
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=None,  # All categories
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        # Check summary
        summary = data["summary"]
        assert summary["total_genes"] >= 50, f"Expected ≥50 total genes, found {summary['total_genes']}"
        assert summary["total_categories"] == 8

        # Should have genes in multiple categories
        category_counts = summary["category_counts"]
        categories_with_genes = sum(1 for count in category_counts.values() if count > 0)
        assert categories_with_genes >= 6, "Expected genes in at least 6 categories"

    def test_confidence_classification(self, agent, am1_organism):
        """Test confidence classification works correctly."""
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        xoxf_data = data["categories"]["xoxf_methanol_dehydrogenase"]
        genes = xoxf_data["genes"]

        # All genes should have confidence assigned
        for gene in genes:
            assert "confidence" in gene
            assert gene["confidence"] in ["HIGH", "MEDIUM", "LOW"]

        # xoxF gene symbol should be HIGH confidence
        xoxf_gene = next((g for g in genes if g.get("gene_symbol") == "xoxF"), None)
        if xoxf_gene:
            assert xoxf_gene["confidence"] == "HIGH"

    def test_confidence_filtering(self, agent, am1_organism):
        """Test filtering by minimum confidence level."""
        # Get all genes
        result_low = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["tonb_receptors"],
            min_confidence="LOW"
        )

        # Get only high confidence
        result_high = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["tonb_receptors"],
            min_confidence="HIGH"
        )

        assert result_low["success"]
        assert result_high["success"]

        low_count = result_low["data"]["categories"]["tonb_receptors"]["count"]
        high_count = result_high["data"]["categories"]["tonb_receptors"]["count"]

        # High confidence should have fewer or equal genes
        assert high_count <= low_count

    def test_confidence_distribution(self, agent, am1_organism):
        """Test confidence distribution is calculated."""
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["tonb_receptors"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        tonb_data = data["categories"]["tonb_receptors"]
        conf_dist = tonb_data["confidence_distribution"]

        assert "HIGH" in conf_dist
        assert "MEDIUM" in conf_dist
        assert "LOW" in conf_dist

        # Counts should sum to total
        total = conf_dist["HIGH"] + conf_dist["MEDIUM"] + conf_dist["LOW"]
        assert total == tonb_data["count"]

    def test_summary_statistics(self, agent, am1_organism):
        """Test summary statistics are calculated correctly."""
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            min_confidence="LOW"
        )

        assert result["success"]
        summary = result["data"]["summary"]

        # Check required fields
        assert "total_genes" in summary
        assert "total_categories" in summary
        assert "confidence_distribution" in summary
        assert "category_counts" in summary
        assert "high_confidence_genes" in summary
        assert "medium_confidence_genes" in summary
        assert "low_confidence_genes" in summary

        # Confidence counts should sum to total
        conf_total = (
            summary["high_confidence_genes"] +
            summary["medium_confidence_genes"] +
            summary["low_confidence_genes"]
        )
        assert conf_total == summary["total_genes"]

    def test_invalid_organism(self, agent):
        """Test handling of invalid organism."""
        result = agent.find_lanthanide_genes(
            organism="INVALID_ORGANISM_ID",
            min_confidence="LOW"
        )

        # Should fail gracefully
        assert not result["success"]
        assert "error" in result

    def test_gene_deduplication(self, agent, am1_organism):
        """
        Test that genes are deduplicated by locus_tag.

        Same gene should not appear multiple times in same category.
        """
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["pqq_biosynthesis"],
            min_confidence="LOW"
        )

        assert result["success"]
        data = result["data"]

        pqq_data = data["categories"]["pqq_biosynthesis"]
        genes = pqq_data["genes"]

        # Check for duplicates
        locus_tags = [g.get("locus_tag") for g in genes]
        unique_locus_tags = set(locus_tags)

        assert len(locus_tags) == len(unique_locus_tags), "Found duplicate genes"

    def test_query_params_recorded(self, agent, am1_organism):
        """Test query parameters are recorded in result."""
        result = agent.find_lanthanide_genes(
            organism=am1_organism,
            categories=["xoxf_methanol_dehydrogenase"],
            min_confidence="MEDIUM"
        )

        assert result["success"]
        assert "query_params" in result

        params = result["query_params"]
        assert params["organism"] == am1_organism
        assert params["genome_id"] == am1_organism
        assert "xoxf_methanol_dehydrogenase" in params["categories"]
        assert params["min_confidence"] == "MEDIUM"
