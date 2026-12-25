#!/usr/bin/env python3
"""
Test analogy reasoning with real CHEBI embeddings.

This script validates that the embedding infrastructure works correctly
with real data from KG-Microbe.
"""

from pathlib import Path
from microgrowagents.utils.embedding_index import EmbeddingIndex
from microgrowagents.utils.analogy_algorithms import (
    compute_direct_analogy,
    multi_dimensional_similarity
)


def main():
    """Run test queries on real CHEBI embeddings."""
    print("=" * 70)
    print("Testing Analogy Reasoning with Real CHEBI Embeddings")
    print("=" * 70)

    # Load CHEBI embeddings
    embedding_path = Path("data/cache/embeddings/chebi_embeddings.npz")

    if not embedding_path.exists():
        print(f"\nError: {embedding_path} not found")
        print("Run: uv run python scripts/filter_embeddings.py --create-all")
        return

    print(f"\nLoading embeddings from {embedding_path}...")
    index = EmbeddingIndex(embedding_path=embedding_path)
    index.load_filtered_embeddings()

    print(f"Loaded {len(index):,} CHEBI embeddings")
    print(f"Dimensions: {index.embeddings.shape[1]}")
    print(f"Using: {'FAISS' if index.use_faiss else 'numpy fallback'}")

    # Test 1: Similarity search
    print("\n" + "=" * 70)
    print("Test 1: Similarity Search")
    print("=" * 70)
    print("\nQuery: Find compounds similar to CHEBI:16738 (citric acid)")

    try:
        results = index.find_similar("CHEBI:16738", top_k=10)
        print("\nTop 10 similar compounds:")
        for i, (node_id, score) in enumerate(results[:10], 1):
            print(f"  {i:2d}. {node_id:20s} (score: {score:.3f})")
    except ValueError as e:
        print(f"Error: {e}")
        print("\nNote: CHEBI:16738 may not be in the embedding file.")
        print("Trying with first available node...")

        # Try with first node
        first_node = index.node_ids[0]
        print(f"\nQuery: Find compounds similar to {first_node}")
        results = index.find_similar(first_node, top_k=10)
        print("\nTop 10 similar compounds:")
        for i, (node_id, score) in enumerate(results[:10], 1):
            print(f"  {i:2d}. {node_id:20s} (score: {score:.3f})")

    # Test 2: Analogy computation
    print("\n" + "=" * 70)
    print("Test 2: Analogy Computation")
    print("=" * 70)

    # Find three nodes that exist
    node_a = index.node_ids[0]
    node_b = index.node_ids[1]
    node_c = index.node_ids[2]

    print(f"\nComputing analogy: {node_a}:{node_b} :: {node_c}:?")

    results = compute_direct_analogy(
        index,
        source_a=node_a,
        source_b=node_b,
        query_a=node_c,
        top_k=5
    )

    print("\nTop 5 analogous compounds:")
    for i, result in enumerate(results, 1):
        print(f"  {i}. {result['node_id']:20s} (score: {result['score']:.3f})")

    # Test 3: Multi-dimensional similarity
    print("\n" + "=" * 70)
    print("Test 3: Multi-Dimensional Similarity")
    print("=" * 70)

    first_node = index.node_ids[0]
    print(f"\nQuery: Multi-dimensional similarity to {first_node}")

    results = multi_dimensional_similarity(
        index,
        query_node=first_node,
        dimensions=["embedding"],
        top_k=5
    )

    print("\nTop 5 similar compounds:")
    for i, result in enumerate(results, 1):
        print(f"  {i}. {result['node_id']:20s}")
        print(f"     Final score: {result['final_score']:.3f}")
        print(f"     Embedding score: {result['scores']['embedding']:.3f}")

    # Test 4: Performance
    print("\n" + "=" * 70)
    print("Test 4: Performance Benchmark")
    print("=" * 70)

    import time

    query_node = index.node_ids[100]  # Use a node in the middle

    # Warmup
    index.find_similar(query_node, top_k=10)

    # Benchmark
    num_queries = 100
    start = time.time()
    for _ in range(num_queries):
        results = index.find_similar(query_node, top_k=10)
    elapsed = time.time() - start

    avg_time_ms = (elapsed / num_queries) * 1000

    print(f"\nDataset size: {len(index):,} nodes")
    print(f"Queries: {num_queries}")
    print(f"Total time: {elapsed:.2f}s")
    print(f"Average per query: {avg_time_ms:.1f}ms")

    if avg_time_ms < 50:
        print("✅ Performance: EXCELLENT (<50ms)")
    elif avg_time_ms < 100:
        print("✅ Performance: GOOD (<100ms)")
    else:
        print("⚠️  Performance: ACCEPTABLE but could be improved")

    print("\n" + "=" * 70)
    print("All tests completed successfully!")
    print("=" * 70)


if __name__ == "__main__":
    main()
