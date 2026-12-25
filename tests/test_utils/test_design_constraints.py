"""Tests for experimental design constraints.

Tests the ConstraintFilter class for filtering candidate designs based on
experimental constraints like osmolarity, C:N ratio, and precipitation.
"""

import numpy as np

from microgrowagents.utils.design_constraints import (
    ConstraintFilter,
    OsmolarityConstraint,
    CNRatioConstraint,
)


class TestConstraintFilter:
    """Test ConstraintFilter class."""

    def test_filter_initialization(self):
        """Test that filter can be initialized."""
        filter = ConstraintFilter()
        assert filter is not None
        assert len(filter.constraints) == 0

    def test_add_constraint(self):
        """Test adding constraints to filter."""
        filter = ConstraintFilter()

        def simple_constraint(candidates, factor_indices):
            # All points with first factor > 0.5 are valid
            return candidates[:, factor_indices[0]] > 0.5

        filter.add_constraint(simple_constraint, "simple", factor_indices=[0])

        assert len(filter.constraints) == 1
        assert filter.constraints[0]["name"] == "simple"

    def test_filter_candidates_no_constraints(self):
        """Test filtering with no constraints (all pass)."""
        filter = ConstraintFilter()

        candidates = np.array([
            [0.1, 0.2],
            [0.5, 0.6],
            [0.9, 0.8]
        ])

        valid, stats = filter.filter_candidates(candidates)

        assert len(valid) == 3
        assert stats["total"] == 3
        assert stats["valid"] == 3
        assert stats["invalid"] == 0

    def test_filter_candidates_with_constraint(self):
        """Test filtering with a simple constraint."""
        filter = ConstraintFilter()

        def constraint_func(candidates, factor_indices):
            # Only points with first factor > 0.5 are valid
            return candidates[:, factor_indices[0]] > 0.5

        filter.add_constraint(constraint_func, "test", factor_indices=[0])

        candidates = np.array([
            [0.1, 0.2],
            [0.5, 0.6],
            [0.9, 0.8]
        ])

        valid, stats = filter.filter_candidates(candidates)

        # Only last point should pass (0.9 > 0.5)
        assert len(valid) == 1
        assert np.allclose(valid[0], [0.9, 0.8])
        assert stats["total"] == 3
        assert stats["valid"] == 1
        assert stats["invalid"] == 2

    def test_filter_candidates_multiple_constraints(self):
        """Test filtering with multiple constraints."""
        filter = ConstraintFilter()

        def constraint1(candidates, factor_indices):
            return candidates[:, 0] > 0.3

        def constraint2(candidates, factor_indices):
            return candidates[:, 1] < 0.7

        filter.add_constraint(constraint1, "constraint1", factor_indices=[0])
        filter.add_constraint(constraint2, "constraint2", factor_indices=[1])

        candidates = np.array([
            [0.1, 0.2],  # Fails constraint1
            [0.5, 0.6],  # Passes both
            [0.9, 0.8]   # Fails constraint2
        ])

        valid, stats = filter.filter_candidates(candidates)

        # Only middle point passes both
        assert len(valid) == 1
        assert np.allclose(valid[0], [0.5, 0.6])

    def test_filter_candidates_all_fail(self):
        """Test when all candidates fail constraints."""
        filter = ConstraintFilter()

        def impossible_constraint(candidates, factor_indices):
            return np.zeros(len(candidates), dtype=bool)

        filter.add_constraint(impossible_constraint, "impossible", factor_indices=[0])

        candidates = np.array([
            [0.1, 0.2],
            [0.5, 0.6]
        ])

        valid, stats = filter.filter_candidates(candidates)

        assert len(valid) == 0
        assert stats["valid"] == 0
        assert stats["invalid"] == 2


class TestOsmolarityConstraint:
    """Test osmolarity constraint."""

    def test_osmolarity_constraint_creation(self):
        """Test creating osmolarity constraint."""
        constraint = OsmolarityConstraint(
            max_osmolarity=800,
            factor_map={
                "Total_Phosphate": 0,
                "(NH4)2SO4": 1
            },
            multipliers={
                "Total_Phosphate": 3,
                "(NH4)2SO4": 3
            }
        )

        assert constraint.max_osmolarity == 800

    def test_osmolarity_constraint_valid(self):
        """Test osmolarity constraint with valid candidates."""
        constraint = OsmolarityConstraint(
            max_osmolarity=800,
            factor_map={
                "Total_Phosphate": 0,
                "(NH4)2SO4": 1
            },
            multipliers={
                "Total_Phosphate": 3,
                "(NH4)2SO4": 3
            }
        )

        # Total_P = 10, NH4 = 10
        # Osmolarity = 10*3 + 10*3 = 60 < 800 (valid)
        candidates = np.array([
            [10.0, 10.0, 0.5, 0.5, 0.5, 0.5],
            [20.0, 20.0, 0.5, 0.5, 0.5, 0.5]  # 120 < 800 (valid)
        ])

        valid_mask = constraint.evaluate(candidates)

        assert valid_mask[0]
        assert valid_mask[1]

    def test_osmolarity_constraint_invalid(self):
        """Test osmolarity constraint with invalid candidates."""
        constraint = OsmolarityConstraint(
            max_osmolarity=800,
            factor_map={
                "Total_Phosphate": 0,
                "(NH4)2SO4": 1
            },
            multipliers={
                "Total_Phosphate": 3,
                "(NH4)2SO4": 3
            }
        )

        # Total_P = 200, NH4 = 100
        # Osmolarity = 200*3 + 100*3 = 900 > 800 (invalid)
        candidates = np.array([
            [10.0, 10.0, 0.5, 0.5, 0.5, 0.5],   # 60 < 800 (valid)
            [200.0, 100.0, 0.5, 0.5, 0.5, 0.5]  # 900 > 800 (invalid)
        ])

        valid_mask = constraint.evaluate(candidates)

        assert valid_mask[0]
        assert not valid_mask[1]

    def test_osmolarity_typical_mp_medium(self):
        """Test osmolarity with typical MP medium ranges."""
        constraint = OsmolarityConstraint(
            max_osmolarity=800,
            factor_map={
                "Total_Phosphate": 0,
                "(NH4)2SO4": 1
            },
            multipliers={
                "Total_Phosphate": 3,
                "(NH4)2SO4": 3
            }
        )

        # Test cases from LHS v5:
        # Max phosphate = 50 mM, max NH4 = 100 mM
        # Osmolarity = 50*3 + 100*3 = 450 < 800 (should be valid)

        candidates = np.array([
            [50.0, 100.0, 0.5, 0.5, 0.5, 0.5],  # Max values
            [0.5, 1.0, 0.5, 0.5, 0.5, 0.5],     # Min values
            [25.0, 50.0, 0.5, 0.5, 0.5, 0.5]    # Mid values
        ])

        valid_mask = constraint.evaluate(candidates)

        # All should be valid with v5 ranges
        assert np.all(valid_mask)


class TestCNRatioConstraint:
    """Test C:N ratio constraint."""

    def test_cn_ratio_constraint_creation(self):
        """Test creating C:N ratio constraint."""
        constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={
                "Methanol": 0,
                "Succinate": 1,
                "(NH4)2SO4": 2
            }
        )

        assert constraint.min_ratio == 2
        assert constraint.max_ratio == 100

    def test_cn_ratio_constraint_valid(self):
        """Test C:N ratio with valid candidates."""
        constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={
                "Methanol": 0,
                "Succinate": 1,
                "(NH4)2SO4": 2
            }
        )

        # Methanol=100, Succinate=50, NH4=50
        # Ratio = (100+50)/50 = 3 (valid: 2 < 3 < 100)
        candidates = np.array([
            [100.0, 50.0, 50.0, 0.5, 0.5, 0.5],
            [200.0, 100.0, 50.0, 0.5, 0.5, 0.5]  # (200+100)/50 = 6 (valid)
        ])

        valid_mask = constraint.evaluate(candidates)

        assert valid_mask[0]
        assert valid_mask[1]

    def test_cn_ratio_constraint_too_low(self):
        """Test C:N ratio that's too low."""
        constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={
                "Methanol": 0,
                "Succinate": 1,
                "(NH4)2SO4": 2
            }
        )

        # Methanol=10, Succinate=10, NH4=50
        # Ratio = (10+10)/50 = 0.4 < 2 (invalid)
        candidates = np.array([
            [100.0, 50.0, 50.0, 0.5, 0.5, 0.5],  # Valid
            [10.0, 10.0, 50.0, 0.5, 0.5, 0.5]    # Invalid (too low)
        ])

        valid_mask = constraint.evaluate(candidates)

        assert valid_mask[0]
        assert not valid_mask[1]

    def test_cn_ratio_constraint_too_high(self):
        """Test C:N ratio that's too high."""
        constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={
                "Methanol": 0,
                "Succinate": 1,
                "(NH4)2SO4": 2
            }
        )

        # Methanol=500, Succinate=150, NH4=1
        # Ratio = (500+150)/1 = 650 > 100 (invalid)
        candidates = np.array([
            [100.0, 50.0, 50.0, 0.5, 0.5, 0.5],  # Valid
            [500.0, 150.0, 1.0, 0.5, 0.5, 0.5]   # Invalid (too high)
        ])

        valid_mask = constraint.evaluate(candidates)

        assert valid_mask[0]
        assert not valid_mask[1]

    def test_cn_ratio_typical_mp_medium(self):
        """Test C:N ratio with typical MP medium ranges."""
        constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={
                "Methanol": 0,
                "Succinate": 1,
                "(NH4)2SO4": 2
            }
        )

        # Test typical LHS v5 ranges
        candidates = np.array([
            # Min carbon, max nitrogen: (15+0)/100 = 0.15 < 2 (invalid)
            [15.0, 0.0, 100.0, 0.5, 0.5, 0.5],
            # Max carbon, min nitrogen: (500+150)/1 = 650 > 100 (invalid)
            [500.0, 150.0, 1.0, 0.5, 0.5, 0.5],
            # Balanced: (125+15)/10 = 14 (valid)
            [125.0, 15.0, 10.0, 0.5, 0.5, 0.5],
            # Mid-range: (250+75)/25 = 13 (valid)
            [250.0, 75.0, 25.0, 0.5, 0.5, 0.5]
        ])

        valid_mask = constraint.evaluate(candidates)

        assert not valid_mask[0]  # Too low
        assert not valid_mask[1]  # Too high
        assert valid_mask[2]   # Valid
        assert valid_mask[3]   # Valid


class TestConstraintIntegration:
    """Test integration of multiple constraints."""

    def test_mp_medium_constraints_together(self):
        """Test osmolarity and C:N ratio constraints together."""
        filter = ConstraintFilter()

        # Add osmolarity constraint
        osm_constraint = OsmolarityConstraint(
            max_osmolarity=800,
            factor_map={"Total_Phosphate": 0, "(NH4)2SO4": 1},
            multipliers={"Total_Phosphate": 3, "(NH4)2SO4": 3}
        )
        filter.add_constraint(osm_constraint.evaluate, "osmolarity", factor_indices=list(range(6)))

        # Add C:N ratio constraint
        cn_constraint = CNRatioConstraint(
            min_ratio=2,
            max_ratio=100,
            factor_map={"Methanol": 2, "Succinate": 3, "(NH4)2SO4": 1}
        )
        filter.add_constraint(cn_constraint.evaluate, "cn_ratio", factor_indices=list(range(6)))

        # Test candidates
        # Format: [Total_P, NH4, Methanol, Succinate, Co, PQQ]
        candidates = np.array([
            # Valid: P=25, NH4=50, Met=125, Suc=15
            # Osm = 25*3 + 50*3 = 225 < 800 ✓
            # CN = (125+15)/50 = 2.8 ✓
            [25.0, 50.0, 125.0, 15.0, 1.0, 1.0],

            # Invalid: High osmolarity
            # P=200, NH4=100: Osm = 900 > 800 ✗
            [200.0, 100.0, 125.0, 15.0, 1.0, 1.0],

            # Invalid: Low C:N ratio
            # (15+0)/100 = 0.15 < 2 ✗
            [25.0, 100.0, 15.0, 0.0, 1.0, 1.0],

            # Valid: Mid-range
            [10.0, 25.0, 250.0, 75.0, 1.0, 1.0]
        ])

        valid, stats = filter.filter_candidates(candidates)

        # Only first and last should pass
        assert len(valid) == 2
        assert stats["valid"] == 2
        assert stats["invalid"] == 2
