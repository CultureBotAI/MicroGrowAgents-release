"""
Tests for TransporterAgent.
"""

import pytest
from pathlib import Path

from microgrowagents.agents.transporter_agent import TransporterAgent


class TestTransporterAgent:
    """Test TransporterAgent functionality."""

    @pytest.fixture
    def agent(self):
        """Create TransporterAgent instance for testing."""
        return TransporterAgent(
            db_path=Path("data/processed/microgrow.duckdb"),
            enable_provenance=False,
        )

    def test_agent_initialization(self, agent):
        """Test agent initialization."""
        assert agent is not None
        assert agent.agent_type == "TransporterAgent"
        assert agent.db_path is not None

    def test_transporter_types_defined(self, agent):
        """Test transporter type classifications are defined."""
        assert len(agent.transporter_types) > 0
        assert "ABC" in agent.transporter_types
        assert "MFS" in agent.transporter_types
        assert "PTS" in agent.transporter_types

    def test_substrate_transporters_defined(self, agent):
        """Test substrate to transporter mappings are defined."""
        assert len(agent.substrate_transporters) > 0
        assert "glucose" in agent.substrate_transporters
        assert "iron" in agent.substrate_transporters
        assert "methanol" in agent.substrate_transporters

    def test_find_transporters_basic(self, agent):
        """Test basic transporter finding."""
        result = agent.find_transporters(
            query="find transporters",
            organism="SAMN00114986",
            max_results=10,
        )

        assert result["success"]
        assert "data" in result
        assert "transporters" in result["data"]
        assert "metadata" in result

    def test_find_transporters_with_substrate(self, agent):
        """Test finding transporters for specific substrate."""
        result = agent.find_transporters(
            query="find glucose transporters",
            organism="SAMN00114986",
            substrate="glucose",
            max_results=5,
        )

        assert result["success"]
        data = result["data"]
        assert data["substrate"] == "glucose"

    def test_find_transporters_with_type(self, agent):
        """Test finding specific transporter type."""
        result = agent.find_transporters(
            query="find ABC transporters",
            organism="SAMN00114986",
            transporter_type="ABC",
            max_results=10,
        )

        assert result["success"]
        # Should attempt to find ABC transporters
        assert result["metadata"]["search_criteria"]["transporter_type"] == "ABC"

    def test_find_transporters_returns_classification(self, agent):
        """Test that transporters are classified by type."""
        result = agent.find_transporters(
            query="find transporters",
            organism="SAMN00114986",
            max_results=5,
        )

        assert result["success"]
        transporters = result["data"]["transporters"]

        if transporters:
            # Check first transporter has type classification
            assert "transporter_type" in transporters[0]

    def test_find_transporters_returns_type_distribution(self, agent):
        """Test that type distribution is calculated."""
        result = agent.find_transporters(
            query="find transporters",
            organism="SAMN00114986",
            max_results=20,
        )

        assert result["success"]
        assert "type_distribution" in result["data"]

    def test_predict_transport_requirements_basic(self, agent):
        """Test basic transport requirement prediction."""
        result = agent.predict_transport_requirements(
            query="predict transport requirements",
            organism="SAMN00114986",
            ingredients=["glucose", "iron"],
        )

        assert result["success"]
        assert "data" in result
        assert "transport_requirements" in result["data"]

    def test_predict_transport_requirements_with_cofactors(self, agent):
        """Test transport prediction with cofactors."""
        result = agent.predict_transport_requirements(
            query="predict transport with cofactors",
            organism="SAMN00114986",
            ingredients=["glucose"],
            cofactors=["biotin", "thiamin"],
        )

        assert result["success"]
        data = result["data"]
        assert "transport_requirements" in data
        assert "summary" in data

    def test_predict_transport_requirements_summary(self, agent):
        """Test that prediction includes summary statistics."""
        result = agent.predict_transport_requirements(
            query="predict transport",
            organism="SAMN00114986",
            ingredients=["glucose", "iron", "magnesium"],
        )

        assert result["success"]
        summary = result["data"]["summary"]

        assert "total_substrates" in summary
        assert "covered_substrates" in summary
        assert "coverage_percent" in summary
        assert "gaps" in summary

    def test_annotate_transporters_basic(self, agent):
        """Test comprehensive transporter annotation."""
        result = agent.annotate_transporters(
            query="annotate transporters",
            organism="SAMN00114986",
            include_statistics=True,
        )

        assert result["success"]
        data = result["data"]

        assert "transporters" in data
        assert "by_type" in data
        assert "statistics" in data

    def test_annotate_transporters_statistics(self, agent):
        """Test annotation statistics are calculated."""
        result = agent.annotate_transporters(
            query="annotate all transporters",
            organism="SAMN00114986",
            include_statistics=True,
        )

        assert result["success"]
        stats = result["data"]["statistics"]

        assert "total_transporters" in stats
        assert "unique_types" in stats
        assert "type_distribution" in stats

    def test_integrate_with_cofactors_basic(self, agent):
        """Test integration with cofactor data."""
        # Mock cofactor data
        cofactor_data = {
            "success": True,
            "data": {
                "cofactors": [
                    {
                        "name": "biotin",
                        "function": "carboxylase cofactor",
                        "pathway": "biotin biosynthesis",
                    },
                    {
                        "name": "thiamin",
                        "function": "TPP cofactor",
                        "pathway": "thiamin biosynthesis",
                    },
                ],
            },
        }

        result = agent.integrate_with_cofactors(
            query="integrate transporters with cofactors",
            organism="SAMN00114986",
            cofactor_data=cofactor_data,
        )

        assert result["success"]
        data = result["data"]

        assert "integrated_requirements" in data
        assert "summary" in data

    def test_integrate_with_cofactors_requirements(self, agent):
        """Test integrated requirements structure."""
        cofactor_data = {
            "success": True,
            "data": {
                "cofactors": [
                    {"name": "biotin", "function": "test", "pathway": "test"},
                ],
            },
        }

        result = agent.integrate_with_cofactors(
            query="integrate",
            organism="SAMN00114986",
            cofactor_data=cofactor_data,
        )

        assert result["success"]
        requirements = result["data"]["integrated_requirements"]

        if requirements:
            req = requirements[0]
            assert "cofactor" in req
            assert "function" in req
            assert "pathway" in req
            assert "transport_required" in req

    def test_classify_transporter_type_abc(self, agent):
        """Test ABC transporter classification."""
        product = "ABC transporter ATP-binding protein"
        t_type = agent._classify_transporter_type(product)

        assert t_type == "ABC"

    def test_classify_transporter_type_mfs(self, agent):
        """Test MFS transporter classification."""
        product = "MFS transporter glucose permease"
        t_type = agent._classify_transporter_type(product)

        assert t_type == "MFS"

    def test_classify_transporter_type_pts(self, agent):
        """Test PTS system classification."""
        product = "PTS system glucose-specific EIIABC component"
        t_type = agent._classify_transporter_type(product)

        assert t_type == "PTS"

    def test_classify_transporter_type_unclassified(self, agent):
        """Test unclassified transporter."""
        product = "hypothetical protein"
        t_type = agent._classify_transporter_type(product)

        assert t_type == "Unclassified"

    def test_count_transporter_types(self, agent):
        """Test transporter type counting."""
        transporters = [
            {"transporter_type": "ABC"},
            {"transporter_type": "ABC"},
            {"transporter_type": "MFS"},
            {"transporter_type": "PTS"},
        ]

        counts = agent._count_transporter_types(transporters)

        assert counts["ABC"] == 2
        assert counts["MFS"] == 1
        assert counts["PTS"] == 1

    def test_run_method_find_transporters(self, agent):
        """Test run method routes to find_transporters."""
        result = agent.run(
            query="find transporters",
            organism="SAMN00114986",
            substrate="glucose",
        )

        assert result["success"]
        # Should call find_transporters method

    def test_run_method_predict_requirements(self, agent):
        """Test run method routes to predict_transport_requirements."""
        result = agent.run(
            query="predict requirements",
            organism="SAMN00114986",
            ingredients=["glucose"],
        )

        assert result["success"]
        # Should call predict_transport_requirements method

    def test_run_method_annotate(self, agent):
        """Test run method routes to annotate_transporters."""
        result = agent.run(
            query="annotate all",
            organism="SAMN00114986",
            include_statistics=True,
        )

        assert result["success"]
        # Should call annotate_transporters method

    def test_run_method_integrate(self, agent):
        """Test run method routes to integrate_with_cofactors."""
        cofactor_data = {
            "success": True,
            "data": {"cofactors": []},
        }

        result = agent.run(
            query="integrate",
            organism="SAMN00114986",
            cofactor_data=cofactor_data,
        )

        assert result["success"]
        # Should call integrate_with_cofactors method

    def test_error_handling_invalid_organism(self, agent):
        """Test error handling with invalid organism."""
        result = agent.find_transporters(
            query="find transporters",
            organism="INVALID_ORG_12345",
            max_results=10,
        )

        # Should still succeed but return empty results
        assert result["success"]
        assert result["data"]["count"] == 0

    def test_empty_ingredients_and_cofactors(self, agent):
        """Test prediction with empty inputs."""
        result = agent.predict_transport_requirements(
            query="predict",
            organism="SAMN00114986",
            ingredients=[],
            cofactors=[],
        )

        # Should handle empty lists gracefully
        assert result["success"]

    def test_multiple_substrate_search(self, agent):
        """Test searching for multiple substrates."""
        substrates = ["glucose", "iron", "magnesium"]

        results = []
        for substrate in substrates:
            result = agent.find_transporters(
                query=f"find {substrate} transporters",
                organism="SAMN00114986",
                substrate=substrate,
                max_results=5,
            )
            results.append(result)

        # All should succeed
        assert all(r["success"] for r in results)

    def test_provenance_tracking(self, monkeypatch, tmp_path):
        """Test provenance tracking is enabled when requested."""
        # Opt back in past the suite-wide MGA_PROVENANCE=off (#74), against a
        # tmp db path so the per-path tracker (#486) never touches production.
        monkeypatch.delenv("MGA_PROVENANCE", raising=False)
        agent_with_prov = TransporterAgent(
            db_path=tmp_path / "prov_probe.duckdb",
            enable_provenance=True,
        )

        assert agent_with_prov.enable_provenance is True

    def test_metadata_structure(self, agent):
        """Test result metadata structure."""
        result = agent.find_transporters(
            query="find transporters",
            organism="SAMN00114986",
        )

        assert result["success"]
        metadata = result["metadata"]

        assert "agent" in metadata
        assert metadata["agent"] == "TransporterAgent"
        assert "query" in metadata
