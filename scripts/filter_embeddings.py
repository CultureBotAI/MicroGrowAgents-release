#!/usr/bin/env python3
"""
Filter large embedding files by node type to create domain-specific indexes.

.. warning::

   Name the embedding file explicitly. There are now **two** in
   ``data/embeddings/`` -- the 2026-02-01 build and the 2026-04-25 v2 -- so the
   pattern ``DeepWalkSkipGram*.tsv.gz`` that these examples used to carry expands
   to both, and they are different embeddings (3.48 GB vs 5.69 GB, and the derived
   indexes differ: 208,811 vs 208,857 nodes). Both are checksummed in
   ``kg_artifacts_manifest.json``; the 2026-02-01 file is the one the v13 agentic
   run used.

This script processes the large DeepWalk embedding file (3.2GB, 1.4M nodes)
and creates smaller, domain-specific .npz files for efficient loading.

Usage:
    # Filter CHEBI compounds
    python scripts/filter_embeddings.py \\
        --input data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz \\
        --output data/cache/embeddings/chebi_embeddings.npz \\
        --node-types CHEBI:

    # Create all domain indexes
    python scripts/filter_embeddings.py \\
        --input data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz \\
        --create-all \\
        --output-dir data/cache/embeddings
"""

import gzip
import json
import argparse
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np
from tqdm import tqdm


# Buffer size for streaming (number of rows to accumulate before flushing)
BUFFER_SIZE = 50000


def _guard_overwrite(output_path: Path, force: bool) -> None:
    """Refuse to overwrite an existing index unless explicitly forced.

    A derived index is not reproducible once its source embedding is gone, and
    rebuilding one in place is how ``data/cache/kg_microbe/combined_ingredients.npz``
    (the 208,811-embedding index the v13 agentic run read) was destroyed on
    2026-05-04. The loss was only noticed months later. Overwriting must therefore be
    a deliberate act, not the default.
    """
    if output_path.exists() and not force:
        raise FileExistsError(
            f"{output_path} already exists. Refusing to overwrite a derived index: "
            "doing so in place is how a previous index was lost with no trace. "
            "Write to a versioned path (the default output dir is derived from the "
            "source embedding filename), or pass --force if you really mean to "
            "replace it."
        )


def default_output_dir(embedding_file: Path, base: Path = Path("data/cache/embeddings")) -> Path:
    """Versioned output directory derived from the source embedding filename.

    Two embeddings live in ``data/embeddings/`` and produce different indexes
    (208,811 vs 208,857 nodes). Keying the output directory on the source filename
    means a second build cannot silently replace the first.
    """
    return base / embedding_file.name.replace(".tsv.gz", "")


def filter_embeddings_by_type(
    embedding_file: Path,
    node_types: List[str],
    output_path: Path,
    force: bool = False,
    buffer_size: int = BUFFER_SIZE
) -> Dict[str, any]:
    """
    Filter embeddings by node type prefix and save to .npz file.

    Args:
        embedding_file: Path to gzipped TSV embedding file
        node_types: List of node type prefixes to filter (e.g., ["CHEBI:", "NCBITaxon:"])
        output_path: Output path for .npz file
        buffer_size: Number of rows to buffer before flushing to array

    Returns:
        Dictionary with statistics:
            - node_count: Number of nodes extracted
            - node_types: Node type prefixes used
            - output_path: Path to output file
            - file_size_mb: Size of output file in MB

    Examples:
        >>> stats = filter_embeddings_by_type(
        ...     Path("embeddings.tsv.gz"),
        ...     ["CHEBI:"],
        ...     Path("chebi.npz")
        ... )
        >>> print(f"Extracted {stats['node_count']} CHEBI nodes")  # doctest: +SKIP
    """
    print(f"Filtering embeddings by types: {node_types}")
    print(f"Input: {embedding_file}")
    print(f"Output: {output_path}")

    _guard_overwrite(output_path, force)
    # Create output directory if needed
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Buffers
    node_id_buffer = []
    embedding_buffer = []

    # Statistics
    total_rows = 0
    matched_rows = 0

    # Open gzipped file and stream
    with gzip.open(embedding_file, "rt") as f:
        # Skip header
        header = f.readline()
        header_cols = header.strip().split("\t")
        expected_dims = len(header_cols)

        print(f"Embedding dimensions: {expected_dims}")
        print("Processing rows...")

        # Process each row
        for line in tqdm(f, desc="Filtering", unit=" rows"):
            total_rows += 1

            parts = line.strip().split("\t")
            if len(parts) != expected_dims + 1:  # node_id + embeddings
                print(f"Warning: Row {total_rows} has {len(parts)} columns, expected {expected_dims + 1}")
                continue

            node_id = parts[0]

            # Check if node matches any prefix
            if any(node_id.startswith(prefix) for prefix in node_types):
                matched_rows += 1

                # Parse embedding
                try:
                    embedding = np.array([float(x) for x in parts[1:]], dtype=np.float32)
                except ValueError as e:
                    print(f"Warning: Failed to parse embedding for {node_id}: {e}")
                    continue

                # Add to buffer
                node_id_buffer.append(node_id)
                embedding_buffer.append(embedding)

                # Flush buffer if full
                if len(embedding_buffer) >= buffer_size:
                    print(f"  Buffer full ({len(embedding_buffer)} rows), continuing...")
                    # Keep accumulating (we'll save all at once at the end)

    print(f"\nTotal rows processed: {total_rows:,}")
    print(f"Matched rows: {matched_rows:,}")

    # Convert to numpy arrays
    if matched_rows > 0:
        embeddings = np.array(embedding_buffer, dtype=np.float32)
        node_ids = np.array(node_id_buffer, dtype=str)
    else:
        # Empty arrays with correct shape
        embeddings = np.zeros((0, expected_dims), dtype=np.float32)
        node_ids = np.array([], dtype=str)

    print(f"Final shape: {embeddings.shape}")

    # Save to .npz
    print(f"Saving to {output_path}...")
    np.savez(output_path, embeddings=embeddings, node_ids=node_ids)

    # Compute file size
    file_size_mb = output_path.stat().st_size / (1024 * 1024)

    print(f"Saved {matched_rows:,} nodes ({file_size_mb:.2f} MB)")

    return {
        "node_count": matched_rows,
        "node_types": node_types,
        "output_path": str(output_path),
        "file_size_mb": round(file_size_mb, 2)
    }


def create_domain_indexes(
    embedding_file: Path,
    output_dir: Path,
    force: bool = False,
) -> Dict[str, Dict]:
    """
    Create all domain-specific embedding indexes.

    Creates:
    - chebi_embeddings.npz: CHEBI compounds
    - mediadive_ingredients.npz: MediaDive ingredients and media
    - organisms.npz: NCBITaxon organisms
    - combined_ingredients.npz: CHEBI + mediadive combined

    Args:
        embedding_file: Path to full embedding file
        output_dir: Directory to save domain indexes

    Returns:
        Dictionary mapping domain name to statistics

    Examples:
        >>> results = create_domain_indexes(
        ...     Path("embeddings.tsv.gz"),
        ...     Path("data/cache/embeddings")
        ... )  # doctest: +SKIP
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = {}

    # Domain definitions
    domains = {
        "chebi": {
            "prefixes": ["CHEBI:"],
            "output": output_dir / "chebi_embeddings.npz",
            "description": "CHEBI chemical compounds"
        },
        "mediadive_ingredients": {
            "prefixes": ["mediadive.ingredient:", "mediadive.medium:"],
            "output": output_dir / "mediadive_ingredients.npz",
            "description": "MediaDive ingredients and media"
        },
        "organisms": {
            "prefixes": ["NCBITaxon:"],
            "output": output_dir / "organisms.npz",
            "description": "NCBITaxon organisms"
        }
    }

    # Process each domain
    for domain_name, config in domains.items():
        print(f"\n{'='*60}")
        print(f"Creating {domain_name} index")
        print(f"Description: {config['description']}")
        print(f"{'='*60}")

        stats = filter_embeddings_by_type(
            embedding_file,
            config["prefixes"],
            config["output"],
            force=force,
        )

        results[domain_name] = stats

    # Create combined ingredients index
    print(f"\n{'='*60}")
    print("Creating combined ingredients index (CHEBI + mediadive)")
    print(f"{'='*60}")

    stats = filter_embeddings_by_type(
        embedding_file,
        ["CHEBI:", "mediadive.ingredient:", "mediadive.medium:"],
        output_dir / "combined_ingredients.npz",
        force=force,
    )
    results["combined_ingredients"] = stats

    # Save metadata
    metadata_path = output_dir / "metadata.json"
    print(f"\nSaving metadata to {metadata_path}")

    metadata = {
        "source_file": str(embedding_file),
        "domains": results,
        "total_domains": len(results)
    }

    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)

    # Print summary
    print(f"\n{'='*60}")
    print("Summary")
    print(f"{'='*60}")
    for domain_name, stats in results.items():
        print(f"{domain_name:30s}: {stats['node_count']:>8,} nodes ({stats['file_size_mb']:>7.2f} MB)")

    return results


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """
    Parse command-line arguments.

    Args:
        argv: Optional argument list (for testing)

    Returns:
        Parsed arguments
    """
    parser = argparse.ArgumentParser(
        description="Filter embeddings by node type to create domain-specific indexes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Filter CHEBI compounds
  python scripts/filter_embeddings.py \\
      --input data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz \\
      --output data/cache/embeddings/chebi_embeddings.npz \\
      --node-types CHEBI:

  # Create all domain indexes
  python scripts/filter_embeddings.py \\
      --input data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz \\
      --create-all \\
      --output-dir data/cache/embeddings
        """
    )

    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Input gzipped TSV embedding file"
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Output .npz file path (required if not --create-all)"
    )

    parser.add_argument(
        "--node-types",
        nargs="+",
        help="Node type prefixes to filter (e.g., CHEBI: NCBITaxon:)"
    )

    parser.add_argument(
        "--create-all",
        action="store_true",
        help="Create all domain indexes"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing index. Off by default: rebuilding a derived index "
             "in place is how the v13 embedding index was lost with no trace.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for domain indexes. Default is versioned: "
             "data/cache/embeddings/<source-embedding-name>/ so two different "
             "embeddings cannot overwrite each other's indexes."
    )

    args = parser.parse_args(argv)

    # Validate arguments
    if not args.create_all:
        if not args.output:
            parser.error("--output is required when not using --create-all")
        if not args.node_types:
            parser.error("--node-types is required when not using --create-all")

    return args


def main():
    """Main entry point."""
    args = parse_args()

    if args.create_all:
        # Create all domain indexes
        out_dir = args.output_dir or default_output_dir(args.input)
        results = create_domain_indexes(args.input, out_dir, force=args.force)
        print(f"\nCreated {len(results)} domain indexes in {out_dir}")
    else:
        # Filter for specific node types
        stats = filter_embeddings_by_type(
            args.input,
            args.node_types,
            args.output,
            force=args.force,
        )
        print(f"\nDone! Created {args.output} with {stats['node_count']:,} nodes")


if __name__ == "__main__":
    main()
