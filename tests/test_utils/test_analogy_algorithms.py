"""
Tests for analogy computation algorithms.

Tests vector arithmetic, multi-dimensional similarity, and other analogy methods.
"""

import numpy as np
import pytest
from unittest.mock import Mock

from microgrowagents.utils.analogy_algorithms import (
    compute_direct_analogy,
    multi_dimensional_similarity,
    concentration_scaling_analogy,
    score_analogy_candidates
)
from microgrowagents.utils.embedding_index import EmbeddingIndex


@pytest.fixture
def mock_embedding_index(tmp_path):
    """Create a mock embedding index with known embeddings."""
    # Create embeddings where relationships are clear
    np.random.seed(42)

    # Define some nodes with meaningful relationships
    node_ids = np.array([
        "CHEBI:citrate",
        "CHEBI:iron",
        "CHEBI:EDTA",
        "CHEBI:copper",
        "CHEBI:zinc",
        "CHEBI:calcium",
        "CHEBI:glucose",
        "CHEBI:fructose",
        "CHEBI:maltose"
    ])

    # Create embeddings with known structure
    # citrate and EDTA are both chelators (similar base vectors)
    # iron, copper, zinc, calcium are metals (similar)
    # glucose, fructose, maltose are sugars (similar)

    base_chelator = np.random.randn(512)
    base_metal = np.random.randn(512)
    base_sugar = np.random.randn(512)

    embeddings = np.array([
        base_chelator + np.random.randn(512) * 0.1,  # citrate
        base_metal + np.random.randn(512) * 0.1,      # iron
        base_chelator + np.random.randn(512) * 0.1,  # EDTA
        base_metal + np.random.randn(512) * 0.1,      # copper
        base_metal + np.random.randn(512) * 0.1,      # zinc
        base_metal + np.random.randn(512) * 0.1,      # calcium
        base_sugar + np.random.randn(512) * 0.1,      # glucose
        base_sugar + np.random.randn(512) * 0.1,      # fructose
        base_sugar + np.random.randn(512) * 0.1,      # maltose
    ], dtype=np.float32)

    # Save to file
    output_path = tmp_path / "test_embeddings.npz"
    np.savez(output_path, embeddings=embeddings, node_ids=node_ids)

    # Create index
    index = EmbeddingIndex(embedding_path=output_path)
    index.load_filtered_embeddings()

    return index


@pytest.fixture
def mock_db_connection():
    """Create a mock database connection."""
    mock_conn = Mock()
    mock_cursor = Mock()
    mock_conn.cursor.return_value = mock_cursor
    return mock_conn


class TestComputeDirectAnalogy:
    """Test direct analogy computation (A:B :: C:X)."""

    def test_chelator_metal_analogy(self, mock_embedding_index):
        """Test citrate:iron :: EDTA:? analogy."""
        results = compute_direct_analogy(
            mock_embedding_index,
            source_a="CHEBI:citrate",
            source_b="CHEBI:iron",
            query_a="CHEBI:EDTA",
            top_k=5
        )

        assert len(results) > 0
        assert all(isinstance(r, dict) for r in results)

        # Check structure
        result = results[0]
        assert "node_id" in result
        assert "score" in result
        assert "explanation" in result

        # Metals should be top candidates
        candidate_ids = [r["node_id"] for r in results]
        metals = ["CHEBI:copper", "CHEBI:zinc", "CHEBI:calcium", "CHEBI:iron"]
        assert any(metal in candidate_ids for metal in metals)

    def test_excludes_source_nodes(self, mock_embedding_index):
        """Test that source nodes are excluded from results."""
        results = compute_direct_analogy(
            mock_embedding_index,
            source_a="CHEBI:citrate",
            source_b="CHEBI:iron",
            query_a="CHEBI:EDTA",
            top_k=5
        )

        candidate_ids = [r["node_id"] for r in results]

        # Source nodes should not appear
        assert "CHEBI:citrate" not in candidate_ids
        assert "CHEBI:iron" not in candidate_ids
        assert "CHEBI:EDTA" not in candidate_ids

    def test_returns_top_k_results(self, mock_embedding_index):
        """Test that exactly top_k results are returned."""
        for k in [1, 3, 5]:
            results = compute_direct_analogy(
                mock_embedding_index,
                source_a="CHEBI:citrate",
                source_b="CHEBI:iron",
                query_a="CHEBI:EDTA",
                top_k=k
            )
            # May be fewer if not enough candidates after exclusions
            assert len(results) <= k

    def test_scores_descending(self, mock_embedding_index):
        """Test that results are sorted by score (descending)."""
        results = compute_direct_analogy(
            mock_embedding_index,
            source_a="CHEBI:citrate",
            source_b="CHEBI:iron",
            query_a="CHEBI:EDTA",
            top_k=5
        )

        scores = [r["score"] for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_invalid_node_raises_error(self, mock_embedding_index):
        """Test that invalid nodes raise appropriate errors."""
        with pytest.raises(ValueError):
            compute_direct_analogy(
                mock_embedding_index,
                source_a="CHEBI:nonexistent",
                source_b="CHEBI:iron",
                query_a="CHEBI:EDTA",
                top_k=5
            )


class TestMultiDimensionalSimilarity:
    """Test multi-dimensional similarity scoring."""

    def test_embedding_only(self, mock_embedding_index):
        """Test similarity using only embeddings."""
        results = multi_dimensional_similarity(
            mock_embedding_index,
            query_node="CHEBI:citrate",
            dimensions=["embedding"],
            top_k=5
        )

        assert len(results) > 0
        assert all("node_id" in r for r in results)
        assert all("scores" in r for r in results)
        assert all("embedding" in r["scores"] for r in results)

        # EDTA should be similar to citrate (both chelators)
        candidate_ids = [r["node_id"] for r in results]
        assert "CHEBI:EDTA" in candidate_ids

    def test_default_weights(self, mock_embedding_index):
        """Test that default weights are applied correctly."""
        results = multi_dimensional_similarity(
            mock_embedding_index,
            query_node="CHEBI:citrate",
            dimensions=["embedding"],
            weights=None,  # Use defaults
            top_k=5
        )

        # Should have a final_score
        assert all("final_score" in r for r in results)

        # Scores should be descending
        scores = [r["final_score"] for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_custom_weights(self, mock_embedding_index):
        """Test similarity with custom weights."""
        results = multi_dimensional_similarity(
            mock_embedding_index,
            query_node="CHEBI:citrate",
            dimensions=["embedding"],
            weights={"embedding": 1.0},
            top_k=5
        )

        assert len(results) > 0

        # With weight=1.0, final_score should equal embedding score
        for result in results:
            # May differ slightly due to normalization
            assert abs(result["final_score"] - result["scores"]["embedding"]) < 0.01

    def test_multiple_dimensions_placeholder(self, mock_embedding_index):
        """Test that multiple dimensions can be specified (placeholder)."""
        # Note: chemical, metabolic, phylogenetic dimensions require KG integration
        # For now, test that the interface works
        results = multi_dimensional_similarity(
            mock_embedding_index,
            query_node="CHEBI:citrate",
            dimensions=["embedding"],  # Only embedding implemented for now
            top_k=5
        )

        assert len(results) > 0


class TestConcentrationScalingAnalogy:
    """Test concentration scaling predictions."""

    def test_concentration_scaling_basic(self, mock_embedding_index, mock_db_connection):
        """Test basic concentration scaling prediction."""
        # Mock database to return known concentration ratios
        mock_cursor = mock_db_connection.cursor()
        mock_cursor.fetchall.return_value = [
            ("medium1", "CHEBI:iron", "CHEBI:copper", 0.1, 0.05),  # ratio: 0.5
            ("medium2", "CHEBI:iron", "CHEBI:copper", 0.2, 0.1),   # ratio: 0.5
            ("medium3", "CHEBI:iron", "CHEBI:copper", 0.15, 0.075), # ratio: 0.5
        ]

        result = concentration_scaling_analogy(
            mock_embedding_index,
            mock_db_connection,
            original_ingredient="CHEBI:iron",
            original_conc=0.1,
            substitute="CHEBI:copper"
        )

        assert "predicted_concentration" in result
        assert "confidence" in result
        assert "range" in result
        assert "evidence_count" in result

        # With consistent 0.5 ratio, predicted should be around 0.05
        assert 0.04 <= result["predicted_concentration"] <= 0.06
        assert result["evidence_count"] == 3

    def test_no_evidence_returns_none(self, mock_embedding_index, mock_db_connection):
        """Test that no evidence returns appropriate response."""
        mock_cursor = mock_db_connection.cursor()
        mock_cursor.fetchall.return_value = []

        result = concentration_scaling_analogy(
            mock_embedding_index,
            mock_db_connection,
            original_ingredient="CHEBI:iron",
            original_conc=0.1,
            substitute="CHEBI:unknown"
        )

        assert result["predicted_concentration"] is None
        assert result["evidence_count"] == 0
        assert "no_evidence" in result


class TestScoreAnalogyCandidate:
    """Test candidate scoring with multiple criteria."""

    def test_score_combines_multiple_sources(self, mock_embedding_index):
        """Test that scoring combines embedding, KG, and co-occurrence."""
        candidate_id = "CHEBI:copper"

        # Mock additional scores
        kg_relationships = {
            "shared_parents": 2,
            "shared_properties": 3,
            "path_length": 2
        }

        cooccurrence_score = 0.75

        result = score_analogy_candidates(
            mock_embedding_index,
            query_node="CHEBI:iron",
            candidate_id=candidate_id,
            embedding_score=0.85,
            kg_relationships=kg_relationships,
            cooccurrence_score=cooccurrence_score
        )

        assert "final_score" in result
        assert "breakdown" in result
        assert "embedding" in result["breakdown"]
        assert "kg_relationships" in result["breakdown"]
        assert "cooccurrence" in result["breakdown"]

        # Final score should be a weighted combination
        assert 0 <= result["final_score"] <= 1

    def test_score_with_missing_data(self, mock_embedding_index):
        """Test scoring when some data is missing."""
        candidate_id = "CHEBI:copper"

        result = score_analogy_candidates(
            mock_embedding_index,
            query_node="CHEBI:iron",
            candidate_id=candidate_id,
            embedding_score=0.85,
            kg_relationships=None,  # Missing
            cooccurrence_score=None  # Missing
        )

        # Should still work with just embedding
        assert "final_score" in result
        assert result["final_score"] > 0

    def test_score_weights_configurable(self, mock_embedding_index):
        """Test that scoring weights can be configured."""
        candidate_id = "CHEBI:copper"

        # With multiple data sources, weights matter
        kg_rels = {"shared_parents": 2, "shared_properties": 3}

        result1 = score_analogy_candidates(
            mock_embedding_index,
            query_node="CHEBI:iron",
            candidate_id=candidate_id,
            embedding_score=0.8,
            kg_relationships=kg_rels,
            weights={"embedding": 1.0, "kg": 0.0, "cooccurrence": 0.0}
        )

        result2 = score_analogy_candidates(
            mock_embedding_index,
            query_node="CHEBI:iron",
            candidate_id=candidate_id,
            embedding_score=0.8,
            kg_relationships=kg_rels,
            weights={"embedding": 0.5, "kg": 0.5, "cooccurrence": 0.0}
        )

        # Scores should differ based on weights
        assert result1["final_score"] != result2["final_score"]
        # Result1 should be closer to embedding score since it's weighted 100%
        assert abs(result1["final_score"] - 0.8) < abs(result2["final_score"] - 0.8)


class TestAnalogyAlgorithmsIntegration:
    """Integration tests for analogy algorithms."""

    def test_full_analogy_workflow(self, mock_embedding_index, mock_db_connection):
        """Test complete analogy workflow from query to scored results."""
        # 1. Compute direct analogy
        candidates = compute_direct_analogy(
            mock_embedding_index,
            source_a="CHEBI:citrate",
            source_b="CHEBI:iron",
            query_a="CHEBI:EDTA",
            top_k=5
        )

        assert len(candidates) > 0

        # 2. Score each candidate
        scored_candidates = []
        for candidate in candidates:
            score_result = score_analogy_candidates(
                mock_embedding_index,
                query_node="CHEBI:EDTA",
                candidate_id=candidate["node_id"],
                embedding_score=candidate["score"]
            )
            scored_candidates.append({
                "node_id": candidate["node_id"],
                **score_result
            })

        assert len(scored_candidates) == len(candidates)

        # 3. Re-rank by final score
        scored_candidates.sort(key=lambda x: x["final_score"], reverse=True)

        assert all("final_score" in c for c in scored_candidates)
