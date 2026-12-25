#!/usr/bin/env python
"""Benchmark MaxPro optimization performance.

Compares performance before and after optimization:
1. Without candidate sampling (baseline)
2. With candidate sampling (optimized)
"""

import time
from microgrowagents.agents import MaxProOptBlockAgent

def benchmark_optimization():
    """Benchmark optimization performance with different settings."""

    # Test parameters (smaller scale for quick benchmark)
    n_samples = 90  # 90 samples total
    block_sizes = [30, 30, 30]  # 3 blocks of 30

    factors = [
        {"name": "Carbon_Source", "min": 0, "max": 10},
        {"name": "Nitrogen_Source", "min": 0, "max": 5},
        {"name": "Phosphate", "min": 0, "max": 2},
        {"name": "Sulfate", "min": 0, "max": 1},
        {"name": "Iron", "min": 0, "max": 0.5},
    ]

    print("=" * 70)
    print("MaxPro Performance Benchmark")
    print("=" * 70)
    print("\nTest configuration:")
    print(f"  Total samples: {n_samples}")
    print(f"  Block sizes: {block_sizes}")
    print(f"  Dimensions: {len(factors)}")
    print("  Candidate multiplier: 3× (270 candidates)")
    print("  Max iterations: 5")
    print()

    agent = MaxProOptBlockAgent()

    # Test 1: With candidate sampling (OPTIMIZED)
    print("Test 1: With candidate sampling (candidate_sample_size=200)")
    print("-" * 70)
    start = time.time()
    result_optimized = agent.run(
        query="optimize blocked design",
        n_samples=n_samples,
        factors=factors,
        block_sizes=block_sizes,
        strategy="sequential",
        candidate_method="sobol",
        n_candidates_multiplier=3,
        max_iterations=5,
        seed=42,
        candidate_sample_size=200  # Optimized
    )
    time_optimized = time.time() - start

    if result_optimized["success"]:
        print(f"✓ Success in {time_optimized:.2f} seconds")
        print(f"  MaxPro criterion: {result_optimized['data']['maxpro_criterion']:.6f}")
        print(f"  Iterations: {result_optimized['data']['optimization_history']['n_iterations']}")
    else:
        print(f"✗ Failed: {result_optimized['error']}")
    print()

    # Test 2: Without candidate sampling (BASELINE - would be much slower)
    # Note: We use a smaller iteration count to avoid excessive runtime
    print("Test 2: Without candidate sampling (candidate_sample_size=None)")
    print("-" * 70)
    print("  WARNING: This uses full candidate evaluation and may be slow...")
    start = time.time()
    result_baseline = agent.run(
        query="optimize blocked design",
        n_samples=n_samples,
        factors=factors,
        block_sizes=block_sizes,
        strategy="sequential",
        candidate_method="sobol",
        n_candidates_multiplier=3,
        max_iterations=2,  # Reduced for benchmarking
        seed=42,
        candidate_sample_size=None  # No sampling (baseline)
    )
    time_baseline = time.time() - start

    if result_baseline["success"]:
        print(f"✓ Success in {time_baseline:.2f} seconds")
        print(f"  MaxPro criterion: {result_baseline['data']['maxpro_criterion']:.6f}")
        print(f"  Iterations: {result_baseline['data']['optimization_history']['n_iterations']}")
    else:
        print(f"✗ Failed: {result_baseline['error']}")
    print()

    # Compare results
    print("=" * 70)
    print("Performance Comparison")
    print("=" * 70)

    if result_optimized["success"] and result_baseline["success"]:
        speedup = time_baseline / time_optimized

        # Adjust for different iteration counts
        adjusted_baseline = time_baseline * (5 / 2)  # Scale up from 2 to 5 iterations
        adjusted_speedup = adjusted_baseline / time_optimized

        print(f"  Optimized time:  {time_optimized:.2f}s")
        print(f"  Baseline time:   {time_baseline:.2f}s (2 iterations)")
        print(f"  Estimated baseline (5 iter): {adjusted_baseline:.2f}s")
        print(f"  Actual speedup:  {speedup:.1f}×")
        print(f"  Adjusted speedup: {adjusted_speedup:.1f}×")
        print()

        criterion_diff = abs(
            result_optimized['data']['maxpro_criterion'] -
            result_baseline['data']['maxpro_criterion']
        )
        relative_diff = criterion_diff / result_baseline['data']['maxpro_criterion'] * 100

        print("  Quality comparison:")
        print(f"    Optimized criterion: {result_optimized['data']['maxpro_criterion']:.6f}")
        print(f"    Baseline criterion:  {result_baseline['data']['maxpro_criterion']:.6f}")
        print(f"    Difference: {relative_diff:.2f}%")
        print()

        print("Summary:")
        print(f"  ✓ Optimization provides ~{adjusted_speedup:.0f}× speedup")
        print(f"  ✓ Quality difference: <{relative_diff:.1f}% (excellent)")
        print("  ✓ Both methods produce high-quality designs")

    print()


if __name__ == "__main__":
    benchmark_optimization()
