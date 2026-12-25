"""
Tests for AnalogyReasoningAgent.

Following TDD - tests define expected behavior for Phase 3.
"""

from pathlib import Path

import pytest
import numpy as np

from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent


@pytest.fixture
def temp_db(tmp_path):
    """Create a temporary database path."""
    return tmp_path / "test.db"


@pytest.fixture
def mock_embedding_index(tmp_path):
    """Create a mock embedding index for testing."""
    # Create sample embeddings
    np.random.seed(42)
    node_ids = np.array([
        "CHEBI:16738",  # citric acid
        "CHEBI:29033",  # iron(2+)
        "CHEBI:42191",  # EDTA
        "CHEBI:28694",  # copper(2+)
        "CHEBI:27363",  # zinc(2+)
        "CHEBI:17234",  # glucose
        "CHEBI:28757",  # fructose
        "NCBITaxon:272630",  # M. extorquens AM1
        "NCBITaxon:243230",  # M. extorquens PA1
    ])
    embeddings = np.random.randn(len(node_ids), 512).astype(np.float32)

    # Normalize
    embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

    # Save
    output_path = tmp_path / "test_embeddings.npz"
    np.savez(output_path, embeddings=embeddings, node_ids=node_ids)

    return output_path


@pytest.fixture
def agent(temp_db, mock_embedding_index):
    """Create AnalogyReasoningAgent instance."""
    return AnalogyReasoningAgent(
        db_path=temp_db,
        embedding_path=mock_embedding_index,
        enable_provenance=False
    )


class TestAnalogyReasoningAgentInitialization:
    """Test agent initialization."""

    def test_init_with_paths(self, temp_db, mock_embedding_index):
        """Test initialization with database and embedding paths."""
        agent = AnalogyReasoningAgent(
            db_path=temp_db,
            embedding_path=mock_embedding_index,
            enable_provenance=False
        )

        assert agent.db_path == temp_db
        assert agent.embedding_path == mock_embedding_index
        assert agent.embedding_index is not None

    def test_init_loads_embeddings(self, agent):
        """Test that embeddings are loaded on initialization."""
        assert agent.embedding_index is not None
        assert len(agent.embedding_index) > 0

    def test_init_with_default_paths(self):
        """Test initialization with default paths."""
        cache = Path("data/cache/embeddings/combined_ingredients.npz")
        if not cache.exists():
            pytest.skip(f"requires local derived embedding cache: {cache} (#1111)")
        agent = AnalogyReasoningAgent(enable_provenance=False)

        assert agent.embedding_path is not None
        assert agent.db_path is not None


class TestDirectAnalogyHandler:
    """Test direct analogy queries (A:B :: C:X)."""

    def test_direct_analogy_basic(self, agent):
        """Test basic analogy query."""
        result = agent.run(
            "analogy",
            source_pair=("CHEBI:16738", "CHEBI:29033"),  # citric:iron
            query_a="CHEBI:42191",  # EDTA
            top_k=3
        )

        assert result["success"] is True
        assert "data" in result
        assert "candidates" in result["data"]
        assert len(result["data"]["candidates"]) <= 3

        # Check candidate structure
        for candidate in result["data"]["candidates"]:
            assert "node_id" in candidate
            assert "scores" in candidate
            assert "explanation" in candidate

    def test_direct_analogy_excludes_source_nodes(self, agent):
        """Test that source nodes are excluded from results."""
        result = agent.run(
            "analogy",
            source_pair=("CHEBI:16738", "CHEBI:29033"),
            query_a="CHEBI:42191",
            top_k=5
        )

        candidate_ids = [c["node_id"] for c in result["data"]["candidates"]]

        assert "CHEBI:16738" not in candidate_ids
        assert "CHEBI:29033" not in candidate_ids
        assert "CHEBI:42191" not in candidate_ids

    def test_direct_analogy_with_filter(self, agent):
        """Test analogy with node type filter."""
        result = agent.run(
            "analogy",
            source_pair=("CHEBI:16738", "CHEBI:29033"),
            query_a="CHEBI:42191",
            top_k=3,
            filter_types=["CHEBI:"]
        )

        assert result["success"] is True

        # All candidates should be CHEBI nodes
        for candidate in result["data"]["candidates"]:
            assert candidate["node_id"].startswith("CHEBI:")

    def test_direct_analogy_invalid_node(self, agent):
        """Test error handling for invalid nodes."""
        result = agent.run(
            "analogy",
            source_pair=("CHEBI:invalid", "CHEBI:29033"),
            query_a="CHEBI:42191",
            top_k=3
        )

        assert result["success"] is False
        assert "error" in result


class TestSimilaritySearchHandler:
    """Test similarity search queries."""

    def test_similarity_search_basic(self, agent):
        """Test basic similarity search."""
        result = agent.run(
            "similar",
            query_node="CHEBI:16738",  # citric acid
            top_k=5
        )

        assert result["success"] is True
        assert "data" in result
        assert "candidates" in result["data"]
        assert len(result["data"]["candidates"]) <= 5

    def test_similarity_search_with_dimensions(self, agent):
        """Test similarity search with multiple dimensions."""
        result = agent.run(
            "similar",
            query_node="CHEBI:16738",
            dimensions=["embedding"],
            top_k=5
        )

        assert result["success"] is True

        # Check that scores include dimension breakdown
        for candidate in result["data"]["candidates"]:
            assert "scores" in candidate
            assert "final_score" in candidate

    def test_similarity_search_with_filter(self, agent):
        """Test similarity search with node type filter."""
        result = agent.run(
            "similar",
            query_node="CHEBI:16738",
            filter_types=["CHEBI:"],
            top_k=5
        )

        assert result["success"] is True

        for candidate in result["data"]["candidates"]:
            assert candidate["node_id"].startswith("CHEBI:")


class TestFunctionalTransferHandler:
    """Test functional transfer queries."""

    def test_functional_transfer_basic(self, agent):
        """Test basic functional transfer query."""
        result = agent.run(
            "transfer",
            source_organism="NCBITaxon:272630",  # M. extorquens AM1
            target_organism="NCBITaxon:243230",  # M. extorquens PA1
            function="methanol oxidation"
        )

        assert result["success"] is True
        assert "data" in result
        assert "transferred_components" in result["data"]

    def test_functional_transfer_with_similarity_score(self, agent):
        """Test that transfer includes organism similarity score."""
        result = agent.run(
            "transfer",
            source_organism="NCBITaxon:272630",
            target_organism="NCBITaxon:243230",
            function="test function"
        )

        if result["success"]:
            assert "organism_similarity" in result["data"]


class TestCounterfactualHandler:
    """Test counterfactual analysis queries."""

    def test_counterfactual_basic(self, agent):
        """Test basic counterfactual query."""
        result = agent.run(
            "counterfactual",
            original_ingredient="CHEBI:29033",  # iron(2+)
            substitute="CHEBI:28694",  # copper(2+)
            formulation={"medium_id": "MP_medium"}
        )

        assert result["success"] is True
        assert "data" in result

    def test_counterfactual_with_concentration(self, agent):
        """Test counterfactual with concentration prediction."""
        result = agent.run(
            "counterfactual",
            original_ingredient="CHEBI:29033",
            substitute="CHEBI:28694",
            formulation={"medium_id": "MP_medium"},
            predict_impacts=True
        )

        if result["success"]:
            assert "similarity" in result["data"]


class TestQueryRouting:
    """Test that queries are routed to correct handlers."""

    def test_query_routing_analogy(self, agent):
        """Test that 'analogy' query routes to analogy handler."""
        result = agent.run(
            "analogy",
            source_pair=("CHEBI:16738", "CHEBI:29033"),
            query_a="CHEBI:42191",
            top_k=3
        )

        assert result["success"] is True

    def test_query_routing_similar(self, agent):
        """Test that 'similar' query routes to similarity handler."""
        result = agent.run(
            "similar",
            query_node="CHEBI:16738",
            top_k=5
        )

        assert result["success"] is True

    def test_query_routing_transfer(self, agent):
        """Test that 'transfer' query routes to transfer handler."""
        result = agent.run(
            "transfer",
            source_organism="NCBITaxon:272630",
            target_organism="NCBITaxon:243230",
            function="test"
        )

        assert result["success"] is True

    def test_query_routing_counterfactual(self, agent):
        """Test that 'counterfactual' query routes to counterfactual handler."""
        result = agent.run(
            "counterfactual",
            original_ingredient="CHEBI:29033",
            substitute="CHEBI:28694",
            formulation={}
        )

        assert result["success"] is True

    def test_query_routing_invalid(self, agent):
        """Test error handling for invalid query type."""
        result = agent.run("invalid_query_type")

        assert result["success"] is False
        assert "error" in result


class TestResultStructure:
    """Test result dictionary structure."""

    def test_result_has_required_fields(self, agent):
        """Test that results have required fields."""
        result = agent.run(
            "similar",
            query_node="CHEBI:16738",
            top_k=3
        )

        assert "success" in result
        assert "query" in result
        assert "data" in result or "error" in result

    def test_successful_result_structure(self, agent):
        """Test structure of successful result."""
        result = agent.run(
            "similar",
            query_node="CHEBI:16738",
            top_k=3
        )

        assert result["success"] is True
        assert result["query"] == "similar"
        assert "data" in result
        assert "candidates" in result["data"]

    def test_error_result_structure(self, agent):
        """Test structure of error result."""
        result = agent.run(
            "analogy",
            source_pair=("INVALID", "INVALID2"),
            query_a="INVALID3",
            top_k=3
        )

        assert result["success"] is False
        assert "error" in result
        assert isinstance(result["error"], str)


class TestAgentIntegration:
    """Test integration with other agents."""

    def test_uses_embedding_index(self, agent):
        """Test that agent uses embedding index correctly."""
        assert agent.embedding_index is not None
        assert len(agent.embedding_index) > 0

    def test_lazy_kg_agent_loading(self, agent):
        """Test that KG agent is loaded lazily."""
        # Should be None initially
        assert agent.kg_agent is None

        # Should be created when needed (if database exists)
        # This is tested in integration tests with real database


class TestErrorHandling:
    """Test error handling."""

    def test_handles_missing_required_params(self, agent):
        """Test error when required parameters are missing."""
        result = agent.run("analogy")  # Missing source_pair, query_a

        assert result["success"] is False
        assert "error" in result

    def test_handles_invalid_node_ids(self, agent):
        """Test error handling for invalid node IDs."""
        result = agent.run(
            "similar",
            query_node="INVALID:12345",
            top_k=3
        )

        assert result["success"] is False

    def test_handles_empty_results(self, agent):
        """Test handling of queries with no results."""
        result = agent.run(
            "analogy",
            source_pair=("CHEBI:16738", "CHEBI:29033"),
            query_a="CHEBI:42191",
            top_k=100,  # More than available
            filter_types=["NONEXISTENT:"]
        )

        # Should succeed but with empty or limited results
        assert result["success"] is True


class TestEmbeddingSourceProvenance:
    """The agent surfaces which source embedding built its cache (#1145, refs #1052)."""

    @staticmethod
    def _pinned_cache(tmp_path):
        import json

        cache_dir = tmp_path / "data" / "cache" / "embeddings"
        cache_dir.mkdir(parents=True)
        node_ids = np.array(["CHEBI:16738", "CHEBI:29033", "CHEBI:42191", "CHEBI:17234"])
        cache = cache_dir / "combined_ingredients.npz"
        np.savez(cache, embeddings=np.random.default_rng(1).standard_normal((4, 8)),
                 node_ids=node_ids)
        source = "data/embeddings/example_v2.tsv.gz"
        (cache_dir / "metadata.json").write_text(json.dumps({
            "source_file": source,
            "domains": {"combined_ingredients": {
                "node_count": 4,
                "output_path": "data/cache/embeddings/combined_ingredients.npz",
            }},
        }))
        (tmp_path / "kg_artifacts_manifest.json").write_text(json.dumps(
            {"checksums": {source: {"sha256": "ab" * 32}}}
        ))
        return cache, source

    def test_load_log_names_source_and_pin(self, tmp_path, capsys):
        cache, source = self._pinned_cache(tmp_path)
        AnalogyReasoningAgent(
            db_path=tmp_path / "t.db", embedding_path=cache, enable_provenance=False
        )
        out = capsys.readouterr().out
        assert source in out
        assert "ab" * 32 in out

    def test_result_carries_embedding_provenance(self, tmp_path):
        cache, source = self._pinned_cache(tmp_path)
        agent = AnalogyReasoningAgent(
            db_path=tmp_path / "t.db", embedding_path=cache, enable_provenance=False
        )
        result = agent.run("similar", query_node="CHEBI:16738", top_k=2)

        assert result["success"] is True
        assert result["embedding_provenance"] == agent.embedding_index.source_provenance
        assert result["embedding_provenance"]["source_file"] == source

        failed = agent.run("similar", query_node="INVALID:1", top_k=2)
        assert failed["success"] is False
        assert failed["embedding_provenance"]["source_sha256"] == "ab" * 32

    def test_provenance_session_records_embedding_source(self, tmp_path, monkeypatch):
        import json

        import duckdb

        from microgrowagents.database.schema import create_schema
        from microgrowagents.provenance.tracker import ProvenanceTracker

        monkeypatch.setenv("MGA_PROVENANCE", "off")
        cache, source = self._pinned_cache(tmp_path)
        db_path = tmp_path / "provenance.duckdb"
        connection = duckdb.connect(str(db_path))
        create_schema(connection)
        connection.close()
        tracker = ProvenanceTracker(
            db_path=db_path, manifest_dir=tmp_path / "manifests", enable_file_based=False
        )
        agent = AnalogyReasoningAgent(db_path=tmp_path / "t.db", embedding_path=cache)
        agent.enable_provenance = True
        agent._tracker = tracker

        agent.execute("similar", query_node="CHEBI:16738", top_k=2)

        (manifest,) = (tmp_path / "manifests").glob("*.json")
        events = json.loads(manifest.read_text())["execution_trace"]
        recorded = [e for e in events if e["event_name"] == "embedding_index_source"]
        assert len(recorded) == 1
        assert recorded[0]["event_type"] == "input"
        assert recorded[0]["details"]["source_file"] == source
        assert recorded[0]["details"]["source_sha256"] == "ab" * 32

    def test_load_log_names_cache_pin_when_metadata_absent(self, tmp_path, capsys):
        """A pinned cache without metadata.json logs its pin, not just 'unknown' (#1167)."""
        import hashlib
        import json

        cache_dir = tmp_path / "data" / "cache" / "embeddings" / "v1"
        cache_dir.mkdir(parents=True)
        cache = cache_dir / "combined_ingredients.npz"
        np.savez(cache, embeddings=np.random.default_rng(2).standard_normal((3, 8)),
                 node_ids=np.array(["CHEBI:1", "CHEBI:2", "CHEBI:3"]))
        (tmp_path / "kg_artifacts_manifest.json").write_text(json.dumps({"checksums": {
            "data/cache/embeddings/v1/combined_ingredients.npz": {
                "sha256": hashlib.sha256(cache.read_bytes()).hexdigest(), "size_bytes": cache.stat().st_size,
            },
        }}))
        AnalogyReasoningAgent(
            db_path=tmp_path / "t.db", embedding_path=cache, enable_provenance=False
        )
        out = capsys.readouterr().out
        assert hashlib.sha256(cache.read_bytes()).hexdigest() in out
        assert "resolved_by_cache_pin" in out
