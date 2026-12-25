"""Tests for MaxProOptBlockAgent with constraint filtering.

Tests that constraint filtering works correctly during design generation.
"""

import numpy as np
import pytest

from microgrowagents.agents.maxpro_optblock_agent import MaxProOptBlockAgent
from microgrowagents.utils.design_constraints import (
    ConstraintFilter,
    CNRatioConstraint,
    OsmolarityConstraint,
    create_mp_medium_filter,
)


class TestConstrainedDesignGeneration:
    """Test design generation with constraints."""

    def test_generate_design_with_simple_constraint(self):
        """Test that constraints are applied during design generation."""
        agent = MaxProOptBlockAgent()

        # Create simple constraint: all points must have factor 0 > 0.3
        constraint_filter = ConstraintFilter()

        def simple_constraint(candidates, factor_indices):
            return candidates[:, 0] > 0.3

        constraint_filter.add_constraint(
            simple_constraint,
            "min_value",
            factor_indices=[0]
        )

        factors = [
            {"name": "X", "min": 0, "max": 1},
            {"name": "Y", "min": 0, "max": 1}
        ]

        result = agent.run(
            query="generate design",
            n_samples=10,
            factors=factors,
            constraint_filter=constraint_filter,
            seed=42
        )

        assert result["success"] is True

        # All points should satisfy constraint
        design = result["data"]["design"]
        assert np.all(design["X"].values > 0.3)

    def test_insufficient_valid_candidates_error(self):
        """Test error when not enough valid candidates after filtering."""
        agent = MaxProOptBlockAgent()

        # Create very restrictive constraint
        constraint_filter = ConstraintFilter()

        def restrictive_constraint(candidates, factor_indices):
            # Only points in tiny corner are valid
            return (candidates[:, 0] > 0.95) & (candidates[:, 1] > 0.95)

        constraint_filter.add_constraint(
            restrictive_constraint,
            "restrictive",
            factor_indices=[0, 1]
        )

        factors = [
            {"name": "X", "min": 0, "max": 1},
            {"name": "Y", "min": 0, "max": 1}
        ]

        result = agent.run(
            query="generate design",
            n_samples=50,  # Too many to satisfy constraint
            factors=factors,
            constraint_filter=constraint_filter,
            n_candidates_multiplier=10,  # Not enough candidates
            seed=42
        )

        # Should fail due to insufficient candidates
        assert result["success"] is False
        assert "insufficient" in result["error"].lower()


class TestMPMediumConstraints:
    """Test MP medium constraints for M. extorquens."""

    def test_mp_medium_filter_creation(self):
        """Test that MP medium filter can be created."""
        filter = create_mp_medium_filter()

        assert len(filter.constraints) == 2
        assert any(c["name"] == "osmolarity" for c in filter.constraints)
        assert any(c["name"] == "cn_ratio" for c in filter.constraints)

    def test_design_with_mp_constraints(self):
        """Test design generation with MP medium constraints."""
        agent = MaxProOptBlockAgent()

        # MP medium factors (LHS v5 order)
        factors = [
            {"name": "Total_Phosphate", "min": 0.5, "max": 50},     # mM
            {"name": "(NH4)2SO4", "min": 1, "max": 100},            # mM
            {"name": "CoCl2", "min": 0.01, "max": 100},             # µM
            {"name": "Succinate", "min": 0, "max": 150},            # mM
            {"name": "Methanol", "min": 15, "max": 500},            # mM
            {"name": "PQQ", "min": 0, "max": 5000}                  # nM
        ]

        # Create MP medium filter
        constraint_filter = create_mp_medium_filter()

        result = agent.run(
            query="generate design",
            n_samples=50,
            factors=factors,
            constraint_filter=constraint_filter,
            n_candidates_multiplier=50,  # Need more candidates due to constraints
            seed=42,
            # Every assertion below is about CONSTRAINT SATISFACTION, and constraints are
            # applied to the candidate pool before the optimizer ever runs
            # (maxpro_optblock_agent.py: filter_candidates precedes optimizer.optimize).
            # The optimizer only permutes already-valid candidates, so the default 50
            # iterations cannot change any asserted property -- they cost 25 of this
            # test's 27.9s for nothing (issue #113). Production-scale behaviour is kept
            # in test_design_with_mp_constraints_at_production_scale below.
            max_iterations=2,
        )

        assert result["success"] is True

        # Verify all designs satisfy osmolarity constraint
        design = result["data"]["design"]
        total_p = design["Total_Phosphate"].values
        nh4 = design["(NH4)2SO4"].values
        osmolarity = total_p * 3 + nh4 * 3

        assert np.all(osmolarity <= 800), f"Max osmolarity: {np.max(osmolarity)}"

        # Verify all designs satisfy C:N ratio constraint
        methanol = design["Methanol"].values
        succinate = design["Succinate"].values
        cn_ratio = (methanol + succinate) / nh4

        assert np.all(cn_ratio > 2), f"Min C:N ratio: {np.min(cn_ratio)}"
        assert np.all(cn_ratio < 100), f"Max C:N ratio: {np.max(cn_ratio)}"

    @pytest.mark.slow
    def test_design_with_mp_constraints_at_production_scale(self):
        """The same properties at the default 50 iterations, as designs are really made.

        Kept because dropping the iteration count from the fast test above trades away one
        real thing: that constraints still hold after a full optimization run, not just
        after two swaps. That is cheap reassurance to retain and expensive to run every
        time, so it lives behind the `slow` marker and runs in `just pytest-integration`.
        """
        agent = MaxProOptBlockAgent()
        factors = [
            {"name": "Total_Phosphate", "min": 0.5, "max": 50},
            {"name": "(NH4)2SO4", "min": 1, "max": 100},
            {"name": "CoCl2", "min": 0.01, "max": 100},
            {"name": "Succinate", "min": 0, "max": 150},
            {"name": "Methanol", "min": 15, "max": 500},
            {"name": "PQQ", "min": 0, "max": 5000},
        ]
        result = agent.run(
            query="generate design",
            n_samples=50,
            factors=factors,
            constraint_filter=create_mp_medium_filter(),
            n_candidates_multiplier=50,
            seed=42,
        )

        assert result["success"] is True
        design = result["data"]["design"]
        nh4 = design["(NH4)2SO4"].values
        osmolarity = design["Total_Phosphate"].values * 3 + nh4 * 3
        cn_ratio = (design["Methanol"].values + design["Succinate"].values) / nh4

        assert np.all(osmolarity <= 800), f"Max osmolarity: {np.max(osmolarity)}"
        assert np.all(cn_ratio > 2), f"Min C:N ratio: {np.min(cn_ratio)}"
        assert np.all(cn_ratio < 100), f"Max C:N ratio: {np.max(cn_ratio)}"

    def test_blocked_design_with_mp_constraints(self):
        """Test blocked design with MP medium constraints."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "Total_Phosphate", "min": 0.5, "max": 50},
            {"name": "(NH4)2SO4", "min": 1, "max": 100},
            {"name": "CoCl2", "min": 0.01, "max": 100},
            {"name": "Succinate", "min": 0, "max": 150},
            {"name": "Methanol", "min": 15, "max": 500},
            {"name": "PQQ", "min": 0, "max": 5000}
        ]

        constraint_filter = create_mp_medium_filter()

        result = agent.run(
            query="optimize blocked design",
            n_samples=60,
            factors=factors,
            block_sizes=[20, 20, 20],
            constraint_filter=constraint_filter,
            n_candidates_multiplier=50,
            seed=42
        )

        assert result["success"] is True

        # Verify constraints
        design = result["data"]["design"]
        total_p = design["Total_Phosphate"].values
        nh4 = design["(NH4)2SO4"].values
        osmolarity = total_p * 3 + nh4 * 3

        assert np.all(osmolarity <= 800)

        methanol = design["Methanol"].values
        succinate = design["Succinate"].values
        cn_ratio = (methanol + succinate) / nh4

        assert np.all((cn_ratio > 2) & (cn_ratio < 100))

    def test_constraint_statistics_reported(self):
        """Test that constraint filtering statistics are available."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "Total_Phosphate", "min": 0.5, "max": 50},
            {"name": "(NH4)2SO4", "min": 1, "max": 100},
            {"name": "CoCl2", "min": 0.01, "max": 100},
            {"name": "Succinate", "min": 0, "max": 150},
            {"name": "Methanol", "min": 15, "max": 500},
            {"name": "PQQ", "min": 0, "max": 5000}
        ]

        constraint_filter = create_mp_medium_filter()

        # Use lower multiplier to ensure some filtering happens
        result = agent.run(
            query="generate design",
            n_samples=30,
            factors=factors,
            constraint_filter=constraint_filter,
            n_candidates_multiplier=20,
            seed=42
        )

        assert result["success"] is True

        # Check that the agent logged constraint filtering
        # (would be visible in agent logs)


class TestCustomConstraints:
    """Test custom constraint definitions."""

    def test_osmolarity_only_constraint(self):
        """Test design with only osmolarity constraint."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "Total_Phosphate", "min": 0, "max": 100},
            {"name": "(NH4)2SO4", "min": 0, "max": 100},
            {"name": "Other", "min": 0, "max": 1}
        ]

        # Create osmolarity-only filter
        constraint_filter = ConstraintFilter()
        osm_constraint = OsmolarityConstraint(
            max_osmolarity=800,
            factor_map={"Total_Phosphate": 0, "(NH4)2SO4": 1},
            multipliers={"Total_Phosphate": 3, "(NH4)2SO4": 3}
        )
        constraint_filter.add_constraint(
            osm_constraint.evaluate,
            "osmolarity",
            factor_indices=list(range(3))
        )

        result = agent.run(
            query="generate design",
            n_samples=20,
            factors=factors,
            constraint_filter=constraint_filter,
            n_candidates_multiplier=50,
            seed=42
        )

        assert result["success"] is True

        # Verify osmolarity constraint
        design = result["data"]["design"]
        osmolarity = design["Total_Phosphate"] * 3 + design["(NH4)2SO4"] * 3
        assert np.all(osmolarity <= 800)

    def test_cn_ratio_only_constraint(self):
        """Test design with only C:N ratio constraint."""
        agent = MaxProOptBlockAgent()

        factors = [
            {"name": "Methanol", "min": 0, "max": 500},
            {"name": "Succinate", "min": 0, "max": 150},
            {"name": "(NH4)2SO4", "min": 1, "max": 100}
        ]

        # Create C:N-only filter
        constraint_filter = ConstraintFilter()
        cn_constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={"Methanol": 0, "Succinate": 1, "(NH4)2SO4": 2}
        )
        constraint_filter.add_constraint(
            cn_constraint.evaluate,
            "cn_ratio",
            factor_indices=list(range(3))
        )

        result = agent.run(
            query="generate design",
            n_samples=25,
            factors=factors,
            constraint_filter=constraint_filter,
            n_candidates_multiplier=50,
            seed=42
        )

        assert result["success"] is True

        # Verify C:N ratio constraint
        design = result["data"]["design"]
        cn_ratio = (design["Methanol"] + design["Succinate"]) / design["(NH4)2SO4"]
        assert np.all((cn_ratio > 2) & (cn_ratio < 100))
