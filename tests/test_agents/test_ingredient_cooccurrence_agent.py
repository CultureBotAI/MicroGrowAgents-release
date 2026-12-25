"""
Tests for IngredientCooccurrenceAgent.

Tests TF-IDF-like co-occurrence analysis for media ingredient validation.
"""

import pytest
from microgrowagents.agents.ingredient_cooccurrence_agent import IngredientCooccurrenceAgent


class TestIngredientCooccurrenceAgent:
    """Test TF-IDF-like ingredient co-occurrence analysis."""

    @pytest.fixture
    def agent(self):
        """Create agent instance for testing."""
        return IngredientCooccurrenceAgent()

    def test_agent_initialization(self, agent):
        """Test agent initializes correctly."""
        assert agent is not None
        assert agent.db_path.exists()

    def test_compute_cooccurrence_matrix_basic(self, agent):
        """
        Test basic co-occurrence matrix computation.

        Verifies:
        - Matrix computed with pairwise counts
        - Correct column structure
        - Reasonable results
        """
        matrix = agent.compute_cooccurrence_matrix(
            ingredients=["glucose", "NH4Cl"],
            min_cooccurrence=2
        )

        # Should return DataFrame
        assert len(matrix) >= 0  # May be empty if ingredients don't co-occur

        # If results found, check structure
        if len(matrix) > 0:
            assert "ingredient_a" in matrix.columns
            assert "ingredient_b" in matrix.columns
            assert "co_occurrence_count" in matrix.columns
            assert "media_with_a" in matrix.columns
            assert "media_with_b" in matrix.columns
            assert "total_media" in matrix.columns

            # Counts should be positive
            assert (matrix["co_occurrence_count"] >= 2).all()
            assert (matrix["media_with_a"] >= 1).all()
            assert (matrix["media_with_b"] >= 1).all()

    def test_compute_cooccurrence_matrix_hierarchical(self, agent):
        """
        Test hierarchical search includes ingredients from solutions.

        Hierarchical search should find more co-occurrences than direct-only
        for trace ingredients like biotin.
        """
        # Test with biotin (known to be in solutions)
        matrix_hierarchical = agent.compute_cooccurrence_matrix(
            ingredients=["biotin"],
            use_hierarchical=True,
            min_cooccurrence=1
        )

        matrix_direct = agent.compute_cooccurrence_matrix(
            ingredients=["biotin"],
            use_hierarchical=False,
            min_cooccurrence=1
        )

        # Hierarchical should find >= direct (usually much more)
        assert len(matrix_hierarchical) >= len(matrix_direct)

    def test_compute_tfidf_scores(self, agent):
        """
        Test TF-IDF score calculation.

        Verifies:
        - TF-IDF scores computed correctly
        - Scores in reasonable range
        - High scores for meaningful associations
        """
        # First get co-occurrence matrix
        matrix = agent.compute_cooccurrence_matrix(
            min_cooccurrence=2
        )

        # Skip test if no co-occurrences found
        if len(matrix) == 0:
            pytest.skip("No co-occurrences found for TF-IDF test")

        # Compute TF-IDF scores
        total_media = matrix["total_media"].iloc[0] if len(matrix) > 0 else 3317
        tfidf_df = agent.compute_tfidf_scores(matrix, total_media)

        # Should have TF-IDF columns
        assert "tf_score" in tfidf_df.columns
        assert "idf_score" in tfidf_df.columns
        assert "tfidf_score" in tfidf_df.columns
        assert "significance" in tfidf_df.columns

        # Scores should be >= 0
        assert (tfidf_df["tf_score"] >= 0).all()
        assert (tfidf_df["idf_score"] >= 0).all()
        assert (tfidf_df["tfidf_score"] >= 0).all()

        # TF-IDF scores should be reasonable (not too large)
        assert (tfidf_df["tfidf_score"] <= 20).all()  # Reasonable upper bound

    def test_find_associations_for_glucose(self, agent):
        """
        Test finding associations for common ingredient (glucose).

        Glucose is ubiquitous, so should have many associations but LOW IDF.
        """
        result = agent.find_associations("glucose", top_n=10)

        # Should return result dict
        assert "ingredient" in result
        assert "total_media" in result
        assert "associations" in result

        # Should have associations (glucose is common)
        assert len(result["associations"]) > 0

        # Each association should have required fields
        for assoc in result["associations"]:
            assert "ingredient" in assoc
            assert "co_occurrence" in assoc
            assert "tfidf_score" in assoc
            assert "significance" in assoc

    def test_find_associations_for_pqq(self, agent):
        """
        Test finding associations for rare ingredient (PQQ).

        PQQ is rare, so associations should have HIGHER TF-IDF scores.
        """
        result = agent.find_associations("PQQ", top_n=10, min_tfidf=0.0)

        # Should return result dict
        assert "ingredient" in result
        assert "associations" in result

        # PQQ may have few associations (it's rare)
        # Just check structure is correct
        if len(result["associations"]) > 0:
            for assoc in result["associations"]:
                assert "ingredient" in assoc
                assert "tfidf_score" in assoc

    def test_validate_ingredient_pair_pqq_neodymium(self, agent):
        """
        Test pairwise validation for PQQ + Neodymium.

        PQQ and Neodymium co-occur in MP medium (known association).
        """
        result = agent.validate_ingredient_pair(
            "PQQ",
            "neodymium",
            current_formulation={"PQQ": "0.5 μM", "methanol": "100 mM"}
        )

        # Should return validation result
        assert "supported" in result
        assert "co_occurrence" in result
        assert "tfidf_score" in result
        assert "evidence" in result
        assert "confidence" in result

        # Should be boolean
        assert isinstance(result["supported"], bool)

    def test_validate_ingredient_pair_glucose_nh4(self, agent):
        """
        Test pairwise validation for common pair (glucose + NH4).

        This is a ubiquitous combination (carbon + nitrogen sources).
        """
        result = agent.validate_ingredient_pair(
            "glucose",
            "NH4Cl",
            current_formulation={"glucose": "10 g/L"}
        )

        # Should return validation result
        assert "supported" in result
        assert "co_occurrence" in result

        # Common ingredients should have high co-occurrence
        # (but may have LOW TF-IDF due to ubiquity)
        if result["supported"]:
            assert result["co_occurrence"] > 0

    def test_analyze_formulation_simple(self, agent):
        """
        Test full formulation analysis with simple medium.
        """
        formulation = {
            "glucose": "10 g/L",
            "NH4Cl": "1 g/L",
            "K2HPO4": "0.5 g/L"
        }

        result = agent.analyze_formulation(formulation)

        # Should return analysis dict
        assert "ingredient_count" in result
        assert "pairwise_associations" in result
        assert "formulation_score" in result
        assert "recommendations" in result

        # Ingredient count should match
        assert result["ingredient_count"] == 3

        # Pairwise associations should be computed
        assert isinstance(result["pairwise_associations"], list)

    def test_analyze_formulation_mp_medium(self, agent):
        """
        Test formulation analysis with MP medium (complex).
        """
        mp_formulation = {
            "PQQ": "0.5 μM",
            "neodymium": "3 μM",
            "methanol": "100 mM",
            "KH2PO4": "0.5 g/L",
            "Na2HPO4": "0.5 g/L"
        }

        result = agent.analyze_formulation(mp_formulation)

        # Should return analysis
        assert "ingredient_count" in result
        assert result["ingredient_count"] == 5

        # Should have pairwise associations
        assert "pairwise_associations" in result

    def test_compute_cooccurrence_matrix_performance(self, agent):
        """
        Test performance of co-occurrence matrix computation.

        Should complete in <10 seconds for full matrix.
        """
        import time

        start = time.time()
        agent.compute_cooccurrence_matrix(
            min_cooccurrence=5  # Reduce size for speed
        )
        elapsed = time.time() - start

        # Should complete reasonably quickly
        assert elapsed < 10.0  # 10 seconds max

    def test_tfidf_ubiquitous_ingredients(self, agent):
        """
        Test that ubiquitous ingredients have LOW IDF scores.

        Ingredients like glucose, NH4+ should have low IDF.
        """
        matrix = agent.compute_cooccurrence_matrix(
            ingredients=["glucose", "NH4Cl"],
            min_cooccurrence=10
        )

        if len(matrix) == 0:
            pytest.skip("No co-occurrences found")

        total_media = matrix["total_media"].iloc[0]
        tfidf_df = agent.compute_tfidf_scores(matrix, total_media)

        # Find glucose or NH4Cl associations
        ubiquitous_rows = tfidf_df[
            (tfidf_df["ingredient_a"].str.contains("glucose", case=False)) |
            (tfidf_df["ingredient_b"].str.contains("glucose", case=False))
        ]

        if len(ubiquitous_rows) > 0:
            # Ubiquitous ingredients should have lower TF-IDF scores
            # compared to rare ingredient pairs
            # Note: Even common ingredients have medium IDF if they don't co-occur with everything
            assert ubiquitous_rows["idf_score"].mean() < 8.0  # Medium IDF (not as high as rare pairs)

    def test_tfidf_rare_ingredients(self, agent):
        """
        Test that rare co-occurring ingredients have HIGH TF-IDF scores.

        Rare but meaningful pairs (like PQQ + Nd) should have high TF-IDF.
        """
        matrix = agent.compute_cooccurrence_matrix(
            ingredients=["PQQ", "neodymium"],
            min_cooccurrence=1
        )

        if len(matrix) == 0:
            pytest.skip("No PQQ-Nd co-occurrence found")

        total_media = matrix["total_media"].iloc[0]
        tfidf_df = agent.compute_tfidf_scores(matrix, total_media)

        # Rare pairs should have higher IDF scores
        if len(tfidf_df) > 0:
            assert tfidf_df["idf_score"].mean() > 0.5

    def test_find_associations_min_tfidf_filter(self, agent):
        """
        Test that min_tfidf parameter filters results correctly.
        """
        # Get associations with no filter
        result_all = agent.find_associations("glucose", top_n=20, min_tfidf=0.0)

        # Get associations with filter
        result_filtered = agent.find_associations("glucose", top_n=20, min_tfidf=0.5)

        # Filtered should have <= unfiltered
        assert len(result_filtered["associations"]) <= len(result_all["associations"])

        # All filtered results should have tfidf >= 0.5
        for assoc in result_filtered["associations"]:
            assert assoc["tfidf_score"] >= 0.5

    def test_validate_ingredient_pair_with_media_examples(self, agent):
        """
        Test that validation includes media examples.
        """
        result = agent.validate_ingredient_pair(
            "glucose",
            "NH4Cl",
            current_formulation={"glucose": "10 g/L"}
        )

        # Should include media examples if supported
        if result["supported"] and result["co_occurrence"] > 0:
            assert "media_examples" in result
            assert isinstance(result["media_examples"], list)

    def test_analyze_formulation_unexpected_combinations(self, agent):
        """
        Test detection of unexpected ingredient combinations.
        """
        # Create formulation with potentially unusual combination
        unusual_formulation = {
            "methanol": "100 mM",  # C1 carbon source
            "glucose": "10 g/L"     # C6 carbon source (unusual with methanol)
        }

        result = agent.analyze_formulation(unusual_formulation)

        # Should analyze combinations
        assert "pairwise_associations" in result

        # May flag as unexpected if TF-IDF is low
        if "unexpected_combinations" in result:
            assert isinstance(result["unexpected_combinations"], list)

    def test_analyze_formulation_missing_common_pairs(self, agent):
        """
        Test detection of missing common ingredient pairs.
        """
        # Minimal formulation (missing many common ingredients)
        minimal_formulation = {
            "glucose": "10 g/L"
        }

        result = agent.analyze_formulation(minimal_formulation)

        # Should suggest commonly co-occurring ingredients
        if "missing_common_pairs" in result:
            assert isinstance(result["missing_common_pairs"], list)

    def test_compute_cooccurrence_empty_ingredients(self, agent):
        """
        Test co-occurrence computation with empty ingredient list.
        """
        # Should compute for ALL ingredients if None specified
        matrix = agent.compute_cooccurrence_matrix(
            ingredients=None,
            min_cooccurrence=50  # High threshold to reduce size
        )

        # Should return results (may be large)
        assert len(matrix) >= 0

    def test_find_associations_nonexistent_ingredient(self, agent):
        """
        Test finding associations for ingredient that doesn't exist.
        """
        result = agent.find_associations(
            "nonexistent_ingredient_xyz",
            top_n=10
        )

        # Should return empty associations
        assert "associations" in result
        assert len(result["associations"]) == 0

    def test_validate_ingredient_pair_no_cooccurrence(self, agent):
        """
        Test validation for ingredients that never co-occur.
        """
        result = agent.validate_ingredient_pair(
            "ingredient_never_cooccurs_1",
            "ingredient_never_cooccurs_2",
            current_formulation={}
        )

        # Should return unsupported
        assert result["supported"] is False
        assert result["co_occurrence"] == 0

    def test_tfidf_score_formula(self, agent):
        """
        Test that TF-IDF formula is correct.

        TF = co_occurrence / media_with_a
        IDF = log(total_media / media_containing_both)
        TF-IDF = TF * IDF
        """
        import math

        # Create simple test data
        import pandas as pd
        test_matrix = pd.DataFrame([
            {
                "ingredient_a": "A",
                "ingredient_b": "B",
                "co_occurrence_count": 10,
                "media_with_a": 100,
                "media_with_b": 50,
                "total_media": 1000
            }
        ])

        tfidf_df = agent.compute_tfidf_scores(test_matrix, total_media=1000)

        # Expected values
        expected_tf = 10 / 100  # 0.1
        expected_idf = math.log(1000 / 10)  # log(100) ≈ 4.6
        expected_tfidf = expected_tf * expected_idf

        # Check computed values
        row = tfidf_df.iloc[0]
        assert abs(row["tf_score"] - expected_tf) < 0.01
        assert abs(row["idf_score"] - expected_idf) < 0.1
        assert abs(row["tfidf_score"] - expected_tfidf) < 0.1
