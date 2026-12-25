"""Tests for MaxProOptBlockAgent.

Following TDD principles - tests written before implementation.
Tests cover:
1. Agent initialization
2. Query routing (generate design, optimize blocked, augment, evaluate)
3. Return format consistency
4. Integration with core algorithm
"""

from pathlib import Path

import numpy as np
import pandas as pd

from microgrowagents.agents.maxpro_optblock_agent import MaxProOptBlockAgent


class TestMaxProOptBlockAgentInitialization:
    """Test agent initialization and setup."""

    def test_agent_initialization(self):
        """Test that agent can be initialized."""
        agent = MaxProOptBlockAgent()
        assert agent is not None
        assert hasattr(agent, 'run')

    def test_agent_initialization_with_db_path(self):
        """Test initialization with custom db_path."""
        db_path = Path("/tmp/test.duckdb")
        agent = MaxProOptBlockAgent(db_path=db_path)
        assert agent.db_path == db_path


class TestGenerateDesign:
    """Test 'generate design' query routing."""

    def test_generate_simple_design(self):
        """Test generating a simple unblocked design."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "Factor_A", "min": 0, "max": 10},
            {"name": "Factor_B", "min": 5, "max": 15},
            {"name": "Factor_C", "min": -1, "max": 1}
        ]

        result = agent.run(
            query="generate design",
            n_samples=20,
            factors=factors,
            seed=42
        )

        # Check response structure
        assert result["success"] is True
        assert "data" in result
        assert "metadata" in result

        # Check data content
        data = result["data"]
        assert "design" in data
        assert "maxpro_criterion" in data
        assert "optimization_history" in data

        # Check design shape
        design = data["design"]
        assert isinstance(design, pd.DataFrame)
        assert design.shape == (20, 3)
        assert list(design.columns) == ["Factor_A", "Factor_B", "Factor_C"]

        # Check metadata
        metadata = result["metadata"]
        assert metadata["n_samples"] == 20
        assert metadata["n_factors"] == 3
        assert "execution_time" in metadata

    def test_generate_design_with_different_candidate_method(self):
        """Test design generation with LHS candidates."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "X", "min": 0, "max": 1},
            {"name": "Y", "min": 0, "max": 1}
        ]

        result = agent.run(
            query="generate design",
            n_samples=15,
            factors=factors,
            candidate_method="lhs",
            seed=123
        )

        assert result["success"] is True
        assert result["data"]["design"].shape == (15, 2)


class TestOptimizeBlockedDesign:
    """Test 'optimize blocked' query routing."""

    def test_optimize_blocked_design_sequential(self):
        """Test blocked design with sequential strategy."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "Conc_A", "min": 0, "max": 100},
            {"name": "Conc_B", "min": 0, "max": 50},
            {"name": "pH", "min": 6, "max": 8}
        ]

        block_sizes = [10, 10, 8]

        result = agent.run(
            query="optimize blocked design",
            n_samples=28,  # sum(block_sizes)
            factors=factors,
            block_sizes=block_sizes,
            strategy="sequential",
            seed=42
        )

        # Check response structure
        assert result["success"] is True
        assert "data" in result

        # Check data content
        data = result["data"]
        assert "design" in data
        assert "block_labels" in data
        assert "maxpro_criterion" in data

        # Check design shape
        design = data["design"]
        assert isinstance(design, pd.DataFrame)
        assert design.shape == (28, 3)

        # Check block labels
        block_labels = data["block_labels"]
        assert isinstance(block_labels, (list, np.ndarray))
        assert len(block_labels) == 28
        assert len(np.unique(block_labels)) == 3  # 3 blocks

        # Check metadata
        metadata = result["metadata"]
        assert metadata["n_samples"] == 28
        assert metadata["blocking_strategy"] == "sequential"

    def test_optimize_blocked_design_n_samples_mismatch(self):
        """Test error handling when n_samples doesn't match block_sizes sum."""
        agent = MaxProOptBlockAgent()

        factors = [{"name": "X", "min": 0, "max": 1}]

        result = agent.run(
            query="optimize blocked design",
            n_samples=20,
            factors=factors,
            block_sizes=[8, 8],  # Sum is 16, not 20
            strategy="sequential"
        )

        # Should either error or adjust n_samples
        assert "error" in result or result["metadata"]["n_samples"] == 16


class TestEvaluateDesign:
    """Test 'evaluate design' query routing."""

    def test_evaluate_existing_design(self):
        """Test evaluating an existing design matrix."""
        agent = MaxProOptBlockAgent()

        # Create a simple design to evaluate
        design_data = {
            "X": [0.1, 0.5, 0.9],
            "Y": [0.2, 0.6, 0.8]
        }
        design_df = pd.DataFrame(design_data)

        result = agent.run(
            query="evaluate design quality",
            design=design_df
        )

        # Check response
        assert result["success"] is True
        assert "data" in result
        assert "maxpro_criterion" in result["data"]

        # Criterion should be a positive finite number
        criterion = result["data"]["maxpro_criterion"]
        assert isinstance(criterion, float)
        assert criterion > 0
        assert np.isfinite(criterion)


class TestReturnFormatConsistency:
    """Test that all methods return consistent format."""

    def test_successful_response_structure(self):
        """Test that successful responses have required fields."""
        agent = MaxProOptBlockAgent()

        factors = [{"name": "A", "min": 0, "max": 1}]

        result = agent.run(
            query="generate design",
            n_samples=5,
            factors=factors
        )

        # All successful responses must have these fields
        assert "success" in result
        assert "data" in result
        assert "metadata" in result
        assert result["success"] is True
        assert result.get("error") is None

    def test_error_response_structure(self):
        """Test that error responses have required fields."""
        agent = MaxProOptBlockAgent()

        # Try to run with invalid inputs
        result = agent.run(
            query="generate design",
            n_samples=-5,  # Invalid
            factors=[]
        )

        # Error responses must have these fields
        assert "success" in result
        assert "error" in result
        assert result["success"] is False
        assert isinstance(result["error"], str)


class TestQueryRouting:
    """Test query routing to correct methods."""

    def test_generate_design_routing(self):
        """Test that 'generate design' routes correctly."""
        agent = MaxProOptBlockAgent()

        factors = [{"name": "X", "min": 0, "max": 1}]

        # Different phrasings should all route to same method
        queries = [
            "generate design",
            "Generate a Design",
            "GENERATE DESIGN",
            "please generate design for me"
        ]

        for query in queries:
            result = agent.run(query=query, n_samples=5, factors=factors, seed=42)
            assert result["success"] is True
            assert result["data"]["design"].shape[0] == 5

    def test_optimize_blocked_routing(self):
        """Test that 'optimize blocked' routes correctly."""
        agent = MaxProOptBlockAgent()

        factors = [{"name": "X", "min": 0, "max": 1}]

        queries = [
            "optimize blocked design",
            "Optimize Blocked",
            "create blocked design"
        ]

        for query in queries:
            result = agent.run(
                query=query,
                n_samples=10,
                factors=factors,
                block_sizes=[5, 5],
                seed=42
            )
            assert result["success"] is True
            assert "block_labels" in result["data"]

    def test_evaluate_routing(self):
        """Test that 'evaluate' routes correctly."""
        agent = MaxProOptBlockAgent()

        design_df = pd.DataFrame({"X": [0.1, 0.5, 0.9]})

        queries = [
            "evaluate design",
            "Evaluate Design Quality",
            "assess design"
        ]

        for query in queries:
            result = agent.run(query=query, design=design_df)
            assert result["success"] is True
            assert "maxpro_criterion" in result["data"]


class TestIntegrationWithAlgorithm:
    """Test integration with core MaxPro algorithm."""

    def test_design_quality_improves(self):
        """Test that optimized design is better than random."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "A", "min": 0, "max": 1},
            {"name": "B", "min": 0, "max": 1},
            {"name": "C", "min": 0, "max": 1}
        ]

        # Generate optimized design
        result_opt = agent.run(
            query="generate design",
            n_samples=20,
            factors=factors,
            candidate_method="sobol",
            seed=42
        )

        optimized_criterion = result_opt["data"]["maxpro_criterion"]

        # Generate random design for comparison
        np.random.seed(42)
        random_design = pd.DataFrame({
            "A": np.random.uniform(0, 1, 20),
            "B": np.random.uniform(0, 1, 20),
            "C": np.random.uniform(0, 1, 20)
        })

        result_random = agent.run(
            query="evaluate design",
            design=random_design
        )

        random_criterion = result_random["data"]["maxpro_criterion"]

        # Optimized should be better (lower criterion)
        assert optimized_criterion < random_criterion

    def test_reproducibility_with_seed(self):
        """Test that same seed produces same design."""
        agent = MaxProOptBlockAgent()

        factors = [{"name": "X", "min": 0, "max": 1}]

        result1 = agent.run(
            query="generate design",
            n_samples=10,
            factors=factors,
            seed=123
        )

        result2 = agent.run(
            query="generate design",
            n_samples=10,
            factors=factors,
            seed=123
        )

        # Designs should be identical
        pd.testing.assert_frame_equal(
            result1["data"]["design"],
            result2["data"]["design"]
        )


class TestFormulationOutput:
    """Test that agent can generate formulation outputs."""

    def test_formulations_list_generated(self):
        """Test that formulations list is generated when requested."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "NaCl", "min": 0, "max": 10},
            {"name": "KCl", "min": 0, "max": 5}
        ]

        result = agent.run(
            query="generate design",
            n_samples=5,
            factors=factors,
            include_formulations=True
        )

        assert result["success"] is True
        assert "formulations" in result["data"]

        formulations = result["data"]["formulations"]
        assert isinstance(formulations, list)
        assert len(formulations) == 5

        # Check first formulation structure
        first_form = formulations[0]
        assert "run_id" in first_form
        assert "NaCl" in first_form
        assert "KCl" in first_form
