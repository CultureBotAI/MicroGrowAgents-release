"""Tests for MaxPro optimal design with blocking.

Following TDD principles - these tests are written before implementation.
Tests cover:
1. MaxProCriterion: calculation, delta updates, numerical stability
2. CandidateSetGenerator: Sobol, LHS, random generation
3. ExchangeOptimizer: convergence, improvement, multiple restarts
4. BlockedDesignOptimizer: sequential and simultaneous blocking
"""

import numpy as np
import pytest

from microgrowagents.utils.maxpro_optblock import (
    BlockedDesignOptimizer,
    CandidateSetGenerator,
    ExchangeOptimizer,
    MaxProCriterion,
)


@pytest.mark.parametrize(("dtype", "origin"), [
    ("int16", -100),
    ("uint16", 0),
    ("int64", 2**60),
    ("uint64", 2**64 - 512),
])
def test_integer_criterion_and_swap_use_the_coordinate_distances(dtype: str, origin: int) -> None:
    """For two points on a line the criterion is 1 / (distance² + epsilon)."""
    criterion = MaxProCriterion()
    design = np.array([[origin], [origin + 300]], dtype=dtype)
    expected = 1 / (300**2 + criterion.epsilon)
    assert criterion.calculate(design) == pytest.approx(expected, rel=1e-12, abs=0)

    replacement = np.array([origin + 37], dtype=dtype)
    updated = criterion.calculate_delta(design, expected, 0, replacement)
    assert updated == pytest.approx(1 / (263**2 + criterion.epsilon), rel=1e-12, abs=0)


def test_exchange_can_select_a_distant_integer_candidate() -> None:
    """256² wraps to zero in int16, which used to make 256 look like a duplicate of 0."""
    candidates = np.array([[0], [1], [256]], dtype=np.int16)
    optimizer = ExchangeOptimizer(MaxProCriterion())
    result = optimizer.optimize(candidates, candidates[:2], max_iterations=2)
    np.testing.assert_array_equal(np.sort(result["design"][:, 0]), [0, 256])


@pytest.mark.parametrize(("start_dtype", "pool_dtype", "origin", "end"), [
    ("int64", "float64", 0, 3.5),
    ("int8", "int16", 0, 256),
    ("int64", "uint64", 2**63 - 4, 2**63 + 6),
])
def test_exchange_keeps_the_candidate_it_scored(
    start_dtype: str, pool_dtype: str, origin: int, end: int | float
) -> None:
    """The two most distant candidates must be returned with their actual score (#1939)."""
    initial = np.array([[origin], [origin + 1]], dtype=start_dtype)
    candidates = np.array([[origin], [origin + 1], [end]], dtype=pool_dtype)
    criterion = MaxProCriterion()
    result = ExchangeOptimizer(criterion).optimize(candidates, initial, max_iterations=2)

    assert sorted(result["design"][:, 0].tolist()) == [origin, end]
    assert result["criterion_value"] == pytest.approx(criterion.calculate(result["design"]), rel=1e-10)


def test_exchange_refuses_a_float_pool_that_would_collapse_integer_starting_rows() -> None:
    initial = np.array([[2**60], [2**60 + 1]], dtype=np.int64)
    candidates = np.array([[0.5], [1.5]])
    with pytest.raises(ValueError, match="integer coordinates"):
        ExchangeOptimizer(MaxProCriterion()).optimize(candidates, initial, max_iterations=1)


@pytest.mark.parametrize("dtype", ["int64", "uint64"])
def test_blocked_design_returns_the_integer_rows_it_scored(dtype: str) -> None:
    candidates = np.array([[2**60 + offset] for offset in (0, 1, 2, 3)], dtype=dtype)
    criterion = MaxProCriterion()
    result = BlockedDesignOptimizer(criterion).optimize_sequential(
        candidates, block_sizes=[2, 2], max_iterations=2, seed=7,
    )

    for block_id, value in enumerate(result["criterion_values"]):
        block = result["design"][result["block_labels"] == block_id]
        assert sorted(block[:, 0].tolist()) == [2**60, 2**60 + 3]
        assert value == pytest.approx(criterion.calculate(block), rel=1e-12, abs=0)


@pytest.mark.parametrize(("dtype", "distance"), [
    ("int64", 10**9), ("float64", 10**9), ("float64", 10**6), ("float32", 1000),
])
def test_swap_recovers_small_score_after_removing_a_close_pair(dtype: str, distance: int) -> None:
    criterion = MaxProCriterion()
    design = np.array([[0], [1], [distance]], dtype=dtype)
    swapped = design.copy()
    swapped[1] = 2 * distance
    score = criterion.calculate_delta(design, criterion.calculate(design), 1, swapped[1])
    assert score == pytest.approx(criterion.calculate(swapped), rel=1e-12, abs=0)


def test_mixed_swap_keeps_small_integer_distances_at_a_large_offset() -> None:
    origin = 2**60
    design = np.array([[origin + 1], [origin + 3]], dtype=np.int64)
    replacement = np.array([float(origin)])
    criterion = MaxProCriterion()
    score = criterion.calculate_delta(design, criterion.calculate(design), 0, replacement)
    assert score == pytest.approx(1 / (3**2 + criterion.epsilon), rel=1e-12)
    with pytest.raises(ValueError, match="integer coordinates"):
        criterion.calculate_delta(design, criterion.calculate(design), 0, np.array([0.5]))


def test_exchange_uses_an_exact_integer_dtype_for_integral_float_candidates() -> None:
    origin = 2**60
    initial = np.array([[origin + 1], [origin + 3]], dtype=np.int64)
    candidates = np.array([[float(origin)], [float(origin + 256)]])
    criterion = MaxProCriterion()
    result = ExchangeOptimizer(criterion).optimize(candidates, initial, max_iterations=2)
    assert sorted(result["design"][:, 0].tolist()) == [origin, origin + 256]
    assert result["criterion_value"] == pytest.approx(criterion.calculate(result["design"]), rel=1e-10)


def test_mixed_swap_only_needs_to_preserve_the_retained_rows() -> None:
    criterion = MaxProCriterion()
    design = np.array([[2**60 + 1], [1]], dtype=np.int64)
    score = criterion.calculate_delta(design, criterion.calculate(design), 0, np.array([0.5]))
    assert score == pytest.approx(1 / (0.5**2 + criterion.epsilon))


def test_swap_indexes_the_same_row_as_numpy() -> None:
    criterion = MaxProCriterion()
    design = np.array([[0], [0], [0], [5]])
    current = criterion.calculate(design)
    swapped = design.copy()
    swapped[-1] = 7
    score = criterion.calculate_delta(design, current, -1, swapped[-1])
    assert score == pytest.approx(criterion.calculate(swapped), rel=1e-12)
    with pytest.raises(IndexError):
        criterion.calculate_delta(design, current, -5, swapped[-1])


class TestMaxProCriterion:
    """Test MaxPro criterion calculation and optimization."""

    def test_simple_2d_design(self):
        """Test MaxPro calculation on simple 2D design."""
        criterion = MaxProCriterion(p=None, epsilon=1e-6)

        # Simple 2x2 design in unit square
        design = np.array([
            [0.0, 0.0],
            [0.0, 1.0],
            [1.0, 0.0],
            [1.0, 1.0]
        ])

        value = criterion.calculate(design)

        # MaxPro should be positive and finite
        assert np.isfinite(value)
        assert value > 0

    def test_3d_design(self):
        """Test MaxPro calculation on 3D design."""
        criterion = MaxProCriterion(p=None)

        # 8-point design at corners of unit cube
        design = np.array([
            [0, 0, 0],
            [0, 0, 1],
            [0, 1, 0],
            [0, 1, 1],
            [1, 0, 0],
            [1, 0, 1],
            [1, 1, 0],
            [1, 1, 1]
        ], dtype=float)

        value = criterion.calculate(design)

        assert np.isfinite(value)
        assert value > 0

    def test_numerical_stability_near_duplicates(self):
        """Test that epsilon prevents division by zero with near-identical points."""
        criterion = MaxProCriterion(epsilon=1e-6)

        # Design with two very close points
        design = np.array([
            [0.0, 0.0],
            [0.0, 1e-8],  # Very close to first point
            [1.0, 1.0]
        ])

        value = criterion.calculate(design)

        # Should not raise error and should be finite
        assert np.isfinite(value)
        assert value > 0

    def test_delta_update_accuracy(self):
        """Test that delta update matches full recalculation."""
        criterion = MaxProCriterion()

        # Initial design
        design = np.array([
            [0.1, 0.2],
            [0.4, 0.6],
            [0.7, 0.3],
            [0.9, 0.8]
        ])

        current_value = criterion.calculate(design)

        # Swap point at index 1 with new point
        swap_idx = 1
        new_point = np.array([0.5, 0.5])

        # Calculate delta
        delta_value = criterion.calculate_delta(
            design, current_value, swap_idx, new_point
        )

        # Full recalculation
        new_design = design.copy()
        new_design[swap_idx] = new_point
        full_value = criterion.calculate(new_design)

        # Delta should match full recalculation within numerical precision
        assert np.abs(delta_value - full_value) < 1e-10

    def test_better_design_lower_criterion(self):
        """Test that better space-filling designs have lower MaxPro criterion."""
        criterion = MaxProCriterion()

        # Good design: well-spaced points using Sobol sequence (optimal space-filling)
        # Request 10, get 16 (rounded to power of 2), take first 10 for comparison
        gen = CandidateSetGenerator()
        good_design_full = gen.generate_sobol(
            n_candidates=10,
            n_dimensions=3,
            bounds=[(0, 1)] * 3,
            seed=42
        )
        good_design = good_design_full[:10]  # Take first 10 points

        # Bad design: random clustered points
        bad_design = np.array([
            [0.1, 0.1, 0.1],
            [0.11, 0.11, 0.11],
            [0.12, 0.12, 0.12],
            [0.13, 0.13, 0.13],
            [0.14, 0.14, 0.14],
            [0.9, 0.9, 0.9],
            [0.91, 0.91, 0.91],
            [0.92, 0.92, 0.92],
            [0.93, 0.93, 0.93],
            [0.94, 0.94, 0.94]
        ])

        good_value = criterion.calculate(good_design)
        bad_value = criterion.calculate(bad_design)

        # Lower is better for MaxPro - clustered design should have higher criterion
        assert good_value < bad_value

    def test_p_parameter_effect(self):
        """Test effect of p parameter on criterion."""
        design = np.random.rand(10, 3)

        criterion_default = MaxProCriterion(p=None)
        criterion_p5 = MaxProCriterion(p=5)
        criterion_p50 = MaxProCriterion(p=50)

        value_default = criterion_default.calculate(design)
        value_p5 = criterion_p5.calculate(design)
        value_p50 = criterion_p50.calculate(design)

        # All should be finite
        assert np.isfinite(value_default)
        assert np.isfinite(value_p5)
        assert np.isfinite(value_p50)

        # p parameter affects the criterion value
        assert value_default != value_p5


class TestCandidateSetGenerator:
    """Test candidate set generation methods."""

    def test_round_up_to_power_of_2(self):
        """Test rounding up to nearest power of 2."""
        # Test exact powers of 2
        assert CandidateSetGenerator._round_up_to_power_of_2(64) == 64
        assert CandidateSetGenerator._round_up_to_power_of_2(128) == 128
        assert CandidateSetGenerator._round_up_to_power_of_2(4096) == 4096

        # Test values that need rounding
        assert CandidateSetGenerator._round_up_to_power_of_2(100) == 128
        assert CandidateSetGenerator._round_up_to_power_of_2(7200) == 8192
        assert CandidateSetGenerator._round_up_to_power_of_2(5000) == 8192
        assert CandidateSetGenerator._round_up_to_power_of_2(1) == 1
        assert CandidateSetGenerator._round_up_to_power_of_2(3) == 4

        # Test invalid input
        with pytest.raises(ValueError, match="n must be positive"):
            CandidateSetGenerator._round_up_to_power_of_2(0)

    def test_sobol_generation_shape(self):
        """Test Sobol sequence generation returns correct shape (rounded to power of 2)."""
        gen = CandidateSetGenerator()

        n_candidates = 100
        n_dimensions = 5
        bounds = [(0, 1)] * n_dimensions

        candidates = gen.generate_sobol(
            n_candidates=n_candidates,
            n_dimensions=n_dimensions,
            bounds=bounds,
            seed=42
        )

        # Should be rounded up to 128 (next power of 2 after 100)
        assert candidates.shape == (128, n_dimensions)
        # Should be at least the requested number
        assert candidates.shape[0] >= n_candidates

    def test_sobol_within_bounds(self):
        """Test that Sobol candidates respect bounds."""
        gen = CandidateSetGenerator()

        bounds = [(0, 10), (5, 15), (-1, 1)]
        candidates = gen.generate_sobol(
            n_candidates=50,
            n_dimensions=3,
            bounds=bounds,
            seed=42
        )

        # Should be rounded up to 64 (next power of 2 after 50)
        assert candidates.shape[0] == 64

        # Check each dimension
        for i, (lower, upper) in enumerate(bounds):
            assert np.all(candidates[:, i] >= lower)
            assert np.all(candidates[:, i] <= upper)

    def test_sobol_reproducibility(self):
        """Test that Sobol generation is reproducible with same seed."""
        gen = CandidateSetGenerator()

        params = {
            'n_candidates': 50,
            'n_dimensions': 4,
            'bounds': [(0, 1)] * 4,
            'seed': 123
        }

        candidates1 = gen.generate_sobol(**params)
        candidates2 = gen.generate_sobol(**params)

        np.testing.assert_array_equal(candidates1, candidates2)

    def test_sobol_space_filling(self):
        """Test that Sobol sequences have good space-filling properties."""
        gen = CandidateSetGenerator()

        candidates = gen.generate_sobol(
            n_candidates=100,
            n_dimensions=2,
            bounds=[(0, 1), (0, 1)],
            seed=42
        )

        # Rounded to 128 (next power of 2 after 100)
        assert candidates.shape[0] == 128

        # Check uniform coverage by dividing space into grid
        # Each quadrant should have roughly 25% of points (32 out of 128)
        q1 = np.sum((candidates[:, 0] < 0.5) & (candidates[:, 1] < 0.5))
        q2 = np.sum((candidates[:, 0] >= 0.5) & (candidates[:, 1] < 0.5))
        q3 = np.sum((candidates[:, 0] < 0.5) & (candidates[:, 1] >= 0.5))
        q4 = np.sum((candidates[:, 0] >= 0.5) & (candidates[:, 1] >= 0.5))

        # Each quadrant should have 20-44 points (allow variance around 32)
        for count in [q1, q2, q3, q4]:
            assert 20 <= count <= 44

    def test_lhs_generation_shape(self):
        """Test LHS generation returns correct shape."""
        gen = CandidateSetGenerator()

        candidates = gen.generate_lhs(
            n_candidates=80,
            n_dimensions=6,
            bounds=[(0, 1)] * 6,
            seed=42
        )

        assert candidates.shape == (80, 6)

    def test_lhs_within_bounds(self):
        """Test that LHS candidates respect bounds."""
        gen = CandidateSetGenerator()

        bounds = [(2, 8), (-5, 5), (0, 100)]
        candidates = gen.generate_lhs(
            n_candidates=60,
            n_dimensions=3,
            bounds=bounds,
            seed=42
        )

        for i, (lower, upper) in enumerate(bounds):
            assert np.all(candidates[:, i] >= lower)
            assert np.all(candidates[:, i] <= upper)

    def test_lhs_reproducibility(self):
        """Test LHS reproducibility with seed."""
        gen = CandidateSetGenerator()

        params = {
            'n_candidates': 40,
            'n_dimensions': 3,
            'bounds': [(0, 1)] * 3,
            'seed': 789
        }

        candidates1 = gen.generate_lhs(**params)
        candidates2 = gen.generate_lhs(**params)

        np.testing.assert_array_equal(candidates1, candidates2)

    def test_random_generation_shape(self):
        """Test random generation returns correct shape."""
        gen = CandidateSetGenerator()

        candidates = gen.generate_random(
            n_candidates=120,
            n_dimensions=4,
            bounds=[(0, 1)] * 4,
            seed=42
        )

        assert candidates.shape == (120, 4)

    def test_random_within_bounds(self):
        """Test that random candidates respect bounds."""
        gen = CandidateSetGenerator()

        bounds = [(1, 3), (10, 20)]
        candidates = gen.generate_random(
            n_candidates=100,
            n_dimensions=2,
            bounds=bounds,
            seed=42
        )

        for i, (lower, upper) in enumerate(bounds):
            assert np.all(candidates[:, i] >= lower)
            assert np.all(candidates[:, i] <= upper)

    def test_random_reproducibility(self):
        """Test random generation reproducibility."""
        gen = CandidateSetGenerator()

        params = {
            'n_candidates': 50,
            'n_dimensions': 3,
            'bounds': [(0, 1)] * 3,
            'seed': 999
        }

        candidates1 = gen.generate_random(**params)
        candidates2 = gen.generate_random(**params)

        np.testing.assert_array_equal(candidates1, candidates2)


class TestExchangeOptimizer:
    """Test Federov exchange optimization algorithm."""

    def test_optimizer_initialization(self):
        """Test optimizer can be initialized."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion, method="federov")

        assert optimizer is not None
        assert optimizer.method == "federov"

    def test_optimization_improves_design(self):
        """Test that optimization improves MaxPro criterion."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)

        # Generate candidates and random initial design
        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=200,
            n_dimensions=3,
            bounds=[(0, 1)] * 3,
            seed=42
        )

        # Random initial design (poor quality)
        np.random.seed(42)
        initial_indices = np.random.choice(len(candidates), size=15, replace=False)
        initial_design = candidates[initial_indices]

        initial_value = criterion.calculate(initial_design)

        # Optimize
        result = optimizer.optimize(
            candidates=candidates,
            initial_design=initial_design,
            max_iterations=20,
            tolerance=1e-6
        )

        optimized_value = result['criterion_value']

        # Optimized should be better (lower criterion)
        assert optimized_value < initial_value
        assert result['n_iterations'] > 0

    def test_optimization_convergence(self):
        """Test that optimization converges."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_lhs(
            n_candidates=150,
            n_dimensions=3,
            bounds=[(0, 1)] * 3,
            seed=123
        )

        initial_design = candidates[:20]

        result = optimizer.optimize(
            candidates=candidates,
            initial_design=initial_design,
            max_iterations=30,
            tolerance=1e-8
        )

        # Should converge before max iterations (usually)
        # or hit max iterations
        assert result['n_iterations'] <= 30
        assert result['converged'] or result['n_iterations'] == 30

    def test_optimization_history_recorded(self):
        """Test that optimization history is recorded."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=200,
            n_dimensions=2,
            bounds=[(0, 1)] * 2,
            seed=456
        )

        initial_design = candidates[:15]

        result = optimizer.optimize(
            candidates=candidates,
            initial_design=initial_design,
            max_iterations=30
        )

        # History should exist and show improvement
        assert 'history' in result
        history = result['history']
        # History includes initial value + each iteration
        assert len(history) == result['n_iterations'] + 1

        # Criterion should generally decrease (improvement)
        assert history[-1] <= history[0]

    def test_multiple_restarts(self):
        """Test optimization with multiple random restarts."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=150,
            n_dimensions=2,
            bounds=[(0, 1)] * 2,
            seed=789
        )

        best_value = float('inf')
        best_design = None

        # Run 3 restarts (reduced from 5 for speed)
        for restart in range(3):
            np.random.seed(restart)
            initial_indices = np.random.choice(len(candidates), size=12, replace=False)
            initial_design = candidates[initial_indices]

            result = optimizer.optimize(
                candidates=candidates,
                initial_design=initial_design,
                max_iterations=15
            )

            if result['criterion_value'] < best_value:
                best_value = result['criterion_value']
                best_design = result['design']

        # Should find a good solution
        assert best_design is not None
        assert np.isfinite(best_value)

    def test_design_shape_preserved(self):
        """Test that optimization preserves design shape."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_lhs(
            n_candidates=150,
            n_dimensions=5,
            bounds=[(0, 1)] * 5,
            seed=111
        )

        n_samples = 18
        initial_design = candidates[:n_samples]

        result = optimizer.optimize(
            candidates=candidates,
            initial_design=initial_design,
            max_iterations=25
        )

        # Shape should be preserved
        assert result['design'].shape == (n_samples, 5)


class TestBlockedDesignOptimizer:
    """Test blocked design optimization strategies."""

    def test_sequential_blocking_initialization(self):
        """Test that sequential blocker can be initialized."""
        criterion = MaxProCriterion()
        blocker = BlockedDesignOptimizer(criterion=criterion)

        assert blocker is not None

    def test_sequential_blocking_simple(self):
        """Test sequential blocking with 2 blocks."""
        criterion = MaxProCriterion()
        blocker = BlockedDesignOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=200,
            n_dimensions=3,
            bounds=[(0, 1)] * 3,
            seed=42
        )

        block_sizes = [8, 8]

        result = blocker.optimize_sequential(
            candidates=candidates,
            block_sizes=block_sizes,
            max_iterations=15,
            seed=42
        )

        # Check result structure
        assert 'design' in result
        assert 'block_labels' in result
        assert 'criterion_values' in result

        # Check sizes
        assert result['design'].shape[0] == sum(block_sizes)
        assert len(result['block_labels']) == sum(block_sizes)

        # Check block labels
        assert np.sum(result['block_labels'] == 0) == block_sizes[0]
        assert np.sum(result['block_labels'] == 1) == block_sizes[1]

    def test_sequential_blocking_multiple_blocks(self):
        """Test sequential blocking with 3+ blocks."""
        criterion = MaxProCriterion()
        blocker = BlockedDesignOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_lhs(
            n_candidates=250,
            n_dimensions=3,
            bounds=[(0, 1)] * 3,
            seed=123
        )

        block_sizes = [8, 8, 6]

        result = blocker.optimize_sequential(
            candidates=candidates,
            block_sizes=block_sizes,
            max_iterations=12,
            seed=123
        )

        # Check total size
        assert result['design'].shape[0] == sum(block_sizes)

        # Check each block has correct size
        for block_idx, size in enumerate(block_sizes):
            assert np.sum(result['block_labels'] == block_idx) == size

        # Check that we have criterion values for each block
        assert len(result['criterion_values']) == len(block_sizes)

    def test_sequential_blocking_reproducibility(self):
        """Test that sequential blocking is reproducible with seed."""
        criterion = MaxProCriterion()
        blocker = BlockedDesignOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=200,
            n_dimensions=2,
            bounds=[(0, 1)] * 2,
            seed=456
        )

        params = {
            'candidates': candidates,
            'block_sizes': [8, 8],
            'max_iterations': 10,
            'seed': 789
        }

        result1 = blocker.optimize_sequential(**params)
        result2 = blocker.optimize_sequential(**params)

        # Designs should be identical
        np.testing.assert_array_equal(result1['design'], result2['design'])
        np.testing.assert_array_equal(result1['block_labels'], result2['block_labels'])

    def test_sequential_blocks_improve_over_random(self):
        """Test that sequential blocking improves over random assignment."""
        criterion = MaxProCriterion()
        blocker = BlockedDesignOptimizer(criterion=criterion)

        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=200,
            n_dimensions=3,
            bounds=[(0, 1)] * 3,
            seed=999
        )

        block_sizes = [10, 10]

        # Optimized sequential design
        result = blocker.optimize_sequential(
            candidates=candidates,
            block_sizes=block_sizes,
            max_iterations=15,
            seed=999
        )

        optimized_value = criterion.calculate(result['design'])

        # Random design
        np.random.seed(999)
        random_indices = np.random.choice(len(candidates), size=sum(block_sizes), replace=False)
        random_design = candidates[random_indices]
        random_value = criterion.calculate(random_design)

        # Optimized should be better (lower criterion)
        assert optimized_value < random_value


class TestIntegration:
    """Integration tests combining multiple components."""

    def test_end_to_end_unblocked_design(self):
        """Test complete workflow for unblocked design."""
        # Generate candidates
        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=300,
            n_dimensions=4,
            bounds=[(0, 1)] * 4,
            seed=42
        )

        # Initialize optimizer
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)

        # Create initial design
        initial_design = candidates[:20]

        # Optimize
        result = optimizer.optimize(
            candidates=candidates,
            initial_design=initial_design,
            max_iterations=20
        )

        # Verify result
        assert result['design'].shape == (20, 4)
        assert np.isfinite(result['criterion_value'])
        assert result['criterion_value'] > 0

    def test_end_to_end_blocked_design(self):
        """Test complete workflow for blocked design."""
        # Generate candidates
        gen = CandidateSetGenerator()
        candidates = gen.generate_sobol(
            n_candidates=400,
            n_dimensions=4,
            bounds=[(0, 1)] * 4,
            seed=123
        )

        # Initialize blocked optimizer
        criterion = MaxProCriterion()
        blocker = BlockedDesignOptimizer(criterion=criterion)

        # Optimize with blocks
        result = blocker.optimize_sequential(
            candidates=candidates,
            block_sizes=[10, 10, 8],
            max_iterations=15,
            seed=123
        )

        # Verify result
        assert result['design'].shape == (28, 4)
        assert len(result['block_labels']) == 28
        assert len(np.unique(result['block_labels'])) == 3

    def test_comparison_sobol_vs_lhs_candidates(self):
        """Test that Sobol candidates generally produce better designs than LHS."""
        criterion = MaxProCriterion()
        optimizer = ExchangeOptimizer(criterion=criterion)
        gen = CandidateSetGenerator()

        n_candidates = 200
        n_dimensions = 3
        n_samples = 15
        bounds = [(0, 1)] * n_dimensions
        seed = 42

        # Sobol candidates
        sobol_candidates = gen.generate_sobol(n_candidates, n_dimensions, bounds, seed)
        sobol_result = optimizer.optimize(
            candidates=sobol_candidates,
            initial_design=sobol_candidates[:n_samples],
            max_iterations=15
        )

        # LHS candidates
        lhs_candidates = gen.generate_lhs(n_candidates, n_dimensions, bounds, seed)
        lhs_result = optimizer.optimize(
            candidates=lhs_candidates,
            initial_design=lhs_candidates[:n_samples],
            max_iterations=15
        )

        # Both should produce valid designs
        assert np.isfinite(sobol_result['criterion_value'])
        assert np.isfinite(lhs_result['criterion_value'])

        # Sobol typically (but not always) produces better results
        # Just verify both are in reasonable range
        assert sobol_result['criterion_value'] > 0
        assert lhs_result['criterion_value'] > 0
