#!/usr/bin/env python3
"""Verify all domain embedding indexes load correctly."""

from pathlib import Path
from microgrowagents.utils.embedding_index import EmbeddingIndex

def main():
    """Test loading all domain indexes."""
    print("=" * 70)
    print("Verifying All Domain Indexes")
    print("=" * 70)

    domains = {
        "CHEBI": "data/cache/embeddings/chebi_embeddings.npz",
        "MediaDive": "data/cache/embeddings/mediadive_ingredients.npz",
        "Organisms": "data/cache/embeddings/organisms.npz",
        "Combined": "data/cache/embeddings/combined_ingredients.npz"
    }

    for name, path in domains.items():
        print(f"\n{name}:")
        print("-" * 70)

        path = Path(path)
        if not path.exists():
            print(f"  ❌ File not found: {path}")
            continue

        try:
            # Load index
            index = EmbeddingIndex(embedding_path=path)
            index.load_filtered_embeddings()

            print("  ✅ Loaded successfully")
            print(f"  Nodes: {len(index):,}")
            print(f"  Dimensions: {index.embeddings.shape[1]}")
            print(f"  Sample nodes: {list(index.node_ids[:3])}")

            # Test similarity search
            first_node = index.node_ids[0]
            results = index.find_similar(first_node, top_k=3)
            print("  ✅ Similarity search works")
            print(f"     Similar to {first_node}:")
            for node_id, score in results[:3]:
                print(f"       - {node_id}: {score:.3f}")

        except Exception as e:
            print(f"  ❌ Error: {e}")

    print("\n" + "=" * 70)
    print("Verification Complete!")
    print("=" * 70)

if __name__ == "__main__":
    main()
