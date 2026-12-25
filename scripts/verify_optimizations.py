#!/usr/bin/env python
"""Quick verification that optimizations are working."""

import time
import numpy as np
from microgrowagents.utils.maxpro_optblock import (
    MaxProCriterion,
    ExchangeOptimizer,
    CandidateSetGenerator,
)

def test_delta_update_performance():
    """Test that delta update is faster than full recalculation."""
    print("=" * 70)
    print("Delta Update Performance Test")
    print("=" * 70)

    criterion = MaxProCriterion()
    n_samples = 92
    n_dims = 6

    # Create test design
    np.random.seed(42)
    design = np.random.rand(n_samples, n_dims)
    current_value = criterion.calculate(design)

    # Test delta update
    new_point = np.random.rand(n_dims)
    swap_idx = 50

    # Time delta update
    n_trials = 1000
    start = time.time()
    for _ in range(n_trials):
        criterion.calculate_delta(design, current_value, swap_idx, new_point)
    delta_time = time.time() - start

    # Time full recalculation
    start = time.time()
    for _ in range(n_trials):
        new_design = design.copy()
        new_design[swap_idx] = new_point
        criterion.calculate(new_design)
    full_time = time.time() - start

    print(f"\nResults ({n_trials} iterations):")
    print(f"  Delta update: {delta_time:.4f}s ({delta_time/n_trials*1000:.2f}ms per call)")
    print(f"  Full recalc:  {full_time:.4f}s ({full_time/n_trials*1000:.2f}ms per call)")
    print(f"  Speedup: {full_time/delta_time:.1f}×")
    print()

    return full_time / delta_time


def test_candidate_sampling_performance():
    """Test that candidate sampling reduces evaluations."""
    print("=" * 70)
    print("Candidate Sampling Performance Test")
    print("=" * 70)

    criterion = MaxProCriterion()
    optimizer = ExchangeOptimizer(criterion)
    gen = CandidateSetGenerator()

    # Small-scale test
    n_samples = 30
    n_dims = 6
    n_candidates = 300

    candidates = gen.generate_sobol(n_candidates, n_dims, [(0, 1)] * n_dims, seed=42)
    initial_design = candidates[:n_samples]

    # Test without sampling
    print(f"\nTest configuration: {n_samples} samples, {n_candidates} candidates")
    print("\n1. Without candidate sampling (all {n_candidates} candidates):")
    start = time.time()
    result_full = optimizer.optimize(
        candidates=candidates,
        initial_design=initial_design.copy(),
        max_iterations=3,
        candidate_sample_size=None  # No sampling
    )
    time_full = time.time() - start
    print(f"  Time: {time_full:.2f}s")
    print(f"  Criterion: {result_full['criterion_value']:.6f}")

    # Test with sampling
    print("\n2. With candidate sampling (200 candidates):")
    start = time.time()
    result_sampled = optimizer.optimize(
        candidates=candidates,
        initial_design=initial_design.copy(),
        max_iterations=3,
        candidate_sample_size=200
    )
    time_sampled = time.time() - start
    print(f"  Time: {time_sampled:.2f}s")
    print(f"  Criterion: {result_sampled['criterion_value']:.6f}")

    print(f"\n  Speedup: {time_full/time_sampled:.1f}×")
    quality_diff = abs(result_full['criterion_value'] - result_sampled['criterion_value']) / result_full['criterion_value'] * 100
    print(f"  Quality difference: {quality_diff:.2f}%")
    print()

    return time_full / time_sampled


if __name__ == "__main__":
    delta_speedup = test_delta_update_performance()
    sampling_speedup = test_candidate_sampling_performance()

    print("=" * 70)
    print("Summary")
    print("=" * 70)
    print(f"Delta update speedup: {delta_speedup:.1f}×")
    print(f"Candidate sampling speedup: {sampling_speedup:.1f}×")
    print(f"Combined theoretical speedup: {delta_speedup * sampling_speedup:.1f}×")
    print("\nNote: Real-world speedup depends on problem size and other factors.")
    print()
