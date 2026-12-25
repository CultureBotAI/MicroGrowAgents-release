#!/usr/bin/env python
"""Profile MaxPro optimization to identify bottlenecks."""

import time
from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.design_constraints import create_mp_medium_filter
import json
from pathlib import Path

def profile_optimization():
    """Profile v7-scale optimization."""

    BASE_DIR = Path(__file__).parent.parent
    FACTORS_FILE = BASE_DIR / "data/designs/MP_latinhypercube/factors_v7_maxpro.json"

    # v7 parameters
    N_SAMPLES = 276
    BLOCK_SIZES = [92, 92, 92]
    SEED = 42

    print("=" * 70)
    print("MaxPro Performance Profiling (v7 Scale)")
    print("=" * 70)

    # Load factors
    with open(FACTORS_FILE, 'r') as f:
        factors = json.load(f)

    print("\nConfiguration:")
    print(f"  Samples: {N_SAMPLES} ({len(BLOCK_SIZES)} blocks of {BLOCK_SIZES[0]})")
    print(f"  Dimensions: {len(factors)}")
    print(f"  Seed: {SEED}")
    print()

    # Create constraint filter
    constraint_filter = create_mp_medium_filter()

    # Test different candidate_sample_sizes
    test_configs = [
        {"label": "Baseline (no sampling)", "candidate_sample_size": None, "multiplier": 3, "iters": 2},
        {"label": "Optimized (sample=200)", "candidate_sample_size": 200, "multiplier": 3, "iters": 5},
        {"label": "Very aggressive (sample=100)", "candidate_sample_size": 100, "multiplier": 3, "iters": 5},
    ]

    results = []

    for config in test_configs:
        print(f"\nTesting: {config['label']}")
        print(f"  candidate_sample_size: {config['candidate_sample_size']}")
        print(f"  max_iterations: {config['iters']}")
        print("-" * 70)

        agent = MaxProOptBlockAgent()

        start = time.time()
        result = agent.run(
            query="optimize blocked design",
            n_samples=N_SAMPLES,
            factors=factors,
            block_sizes=BLOCK_SIZES,
            strategy="sequential",
            candidate_method="sobol",
            n_candidates_multiplier=config['multiplier'],
            max_iterations=config['iters'],
            seed=SEED,
            constraint_filter=constraint_filter,
            candidate_sample_size=config['candidate_sample_size']
        )
        elapsed = time.time() - start

        if result["success"]:
            print(f"  ✓ Success in {elapsed:.2f}s")
            print(f"    MaxPro criterion: {result['data']['maxpro_criterion']:.2f}")
            print(f"    Iterations: {result['data']['optimization_history']['n_iterations']}")

            results.append({
                "label": config['label'],
                "time": elapsed,
                "criterion": result['data']['maxpro_criterion'],
                "iters": result['data']['optimization_history']['n_iterations']
            })
        else:
            print(f"  ✗ Failed: {result['error']}")

    # Summary
    print("\n" + "=" * 70)
    print("Performance Summary")
    print("=" * 70)

    if len(results) >= 2:
        baseline = results[0]
        optimized = results[1]

        # Adjust baseline for iteration count difference
        baseline_scaled = baseline['time'] * (5 / baseline['iters'][0])

        speedup = baseline_scaled / optimized['time']

        print("\nBaseline (no sampling, 2 iters):")
        print(f"  Time: {baseline['time']:.2f}s")
        print(f"  Scaled to 5 iters: {baseline_scaled:.2f}s (estimated)")

        print("\nOptimized (sample=200, 5 iters):")
        print(f"  Time: {optimized['time']:.2f}s")
        print(f"  Speedup: {speedup:.1f}×")

        quality_diff = abs(optimized['criterion'] - baseline['criterion']) / baseline['criterion'] * 100
        print(f"  Quality difference: {quality_diff:.2f}%")

    if len(results) >= 3:
        aggressive = results[2]
        print("\nVery aggressive (sample=100, 5 iters):")
        print(f"  Time: {aggressive['time']:.2f}s")
        quality_diff = abs(aggressive['criterion'] - optimized['criterion']) / optimized['criterion'] * 100
        print(f"  Quality vs optimized: {quality_diff:.2f}%")

    print()


if __name__ == "__main__":
    profile_optimization()
