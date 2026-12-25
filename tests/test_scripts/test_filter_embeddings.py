"""
Tests for embedding filtering script.

Tests the script that filters large embedding files by node type.
"""

import json
import gzip
import numpy as np
import pytest
from pathlib import Path

# Import the script functions (we'll create this module)
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))

try:
    from filter_embeddings import (
        filter_embeddings_by_type,
        create_domain_indexes,
        parse_args
    )
except ImportError:
    pytest.skip("filter_embeddings script not yet implemented", allow_module_level=True)


@pytest.fixture
def sample_embedding_file(tmp_path):
    """Create a sample gzipped TSV embedding file."""
    # Create sample data with mixed node types
    lines = []

    # Header
    lines.append("\t".join([str(i) for i in range(512)]))

    # CHEBI nodes (10)
    for i in range(10):
        node_id = f"CHEBI:{i:05d}"
        embedding = np.random.randn(512).astype(str)
        lines.append(f"{node_id}\t" + "\t".join(embedding))

    # NCBITaxon nodes (10)
    for i in range(10):
        node_id = f"NCBITaxon:{i:05d}"
        embedding = np.random.randn(512).astype(str)
        lines.append(f"{node_id}\t" + "\t".join(embedding))

    # mediadive nodes (5)
    for i in range(5):
        node_id = f"mediadive.ingredient:{i:03d}"
        embedding = np.random.randn(512).astype(str)
        lines.append(f"{node_id}\t" + "\t".join(embedding))

    # Other nodes (5)
    for i in range(5):
        node_id = f"GO:{i:07d}"
        embedding = np.random.randn(512).astype(str)
        lines.append(f"{node_id}\t" + "\t".join(embedding))

    # Write gzipped file
    output_path = tmp_path / "test_embeddings.tsv.gz"
    with gzip.open(output_path, "wt") as f:
        f.write("\n".join(lines))

    return output_path


class TestFilterEmbeddingsByType:
    """Test filtering embeddings by node type prefix."""

    def test_filter_chebi_only(self, sample_embedding_file, tmp_path):
        """Test filtering only CHEBI nodes."""
        output_path = tmp_path / "chebi_embeddings.npz"

        stats = filter_embeddings_by_type(
            sample_embedding_file,
            node_types=["CHEBI:"],
            output_path=output_path
        )

        assert output_path.exists()
        assert stats["node_count"] == 10
        assert stats["node_types"] == ["CHEBI:"]

        # Load and verify
        data = np.load(output_path)
        assert "embeddings" in data
        assert "node_ids" in data
        assert data["embeddings"].shape == (10, 512)
        assert len(data["node_ids"]) == 10
        assert all(nid.startswith("CHEBI:") for nid in data["node_ids"])

    def test_filter_multiple_types(self, sample_embedding_file, tmp_path):
        """Test filtering multiple node types."""
        output_path = tmp_path / "multi_embeddings.npz"

        stats = filter_embeddings_by_type(
            sample_embedding_file,
            node_types=["CHEBI:", "mediadive.ingredient:"],
            output_path=output_path
        )

        assert stats["node_count"] == 15  # 10 CHEBI + 5 mediadive

        # Load and verify
        data = np.load(output_path)
        assert data["embeddings"].shape == (15, 512)
        assert all(
            nid.startswith("CHEBI:") or nid.startswith("mediadive.ingredient:")
            for nid in data["node_ids"]
        )

    def test_filter_no_matches(self, sample_embedding_file, tmp_path):
        """Test filtering with prefix that matches nothing."""
        output_path = tmp_path / "empty_embeddings.npz"

        stats = filter_embeddings_by_type(
            sample_embedding_file,
            node_types=["NONEXISTENT:"],
            output_path=output_path
        )

        assert stats["node_count"] == 0

        # Should still create file with empty arrays
        data = np.load(output_path)
        assert data["embeddings"].shape == (0, 512)
        assert len(data["node_ids"]) == 0

    def test_embeddings_normalized(self, sample_embedding_file, tmp_path):
        """Test that embeddings are properly stored as float32."""
        output_path = tmp_path / "chebi_embeddings.npz"

        filter_embeddings_by_type(
            sample_embedding_file,
            node_types=["CHEBI:"],
            output_path=output_path
        )

        data = np.load(output_path)
        assert data["embeddings"].dtype == np.float32

    def test_statistics_output(self, sample_embedding_file, tmp_path):
        """Test that statistics are properly reported."""
        output_path = tmp_path / "chebi_embeddings.npz"

        stats = filter_embeddings_by_type(
            sample_embedding_file,
            node_types=["CHEBI:"],
            output_path=output_path
        )

        assert "node_count" in stats
        assert "node_types" in stats
        assert "output_path" in stats
        assert "file_size_mb" in stats
        assert stats["file_size_mb"] > 0


class TestCreateDomainIndexes:
    """Test creating multiple domain-specific indexes."""

    def test_create_all_domains(self, sample_embedding_file, tmp_path):
        """Test creating all domain indexes."""
        output_dir = tmp_path / "embeddings"
        output_dir.mkdir()

        results = create_domain_indexes(
            sample_embedding_file,
            output_dir
        )

        # Check that files were created
        assert "chebi" in results
        assert "mediadive_ingredients" in results
        assert "organisms" in results

        # Check CHEBI
        assert (output_dir / "chebi_embeddings.npz").exists()
        assert results["chebi"]["node_count"] == 10

        # Check mediadive
        assert (output_dir / "mediadive_ingredients.npz").exists()
        assert results["mediadive_ingredients"]["node_count"] == 5

        # Check organisms
        assert (output_dir / "organisms.npz").exists()
        assert results["organisms"]["node_count"] == 10

    def test_metadata_file_created(self, sample_embedding_file, tmp_path):
        """Test that metadata.json is created."""
        output_dir = tmp_path / "embeddings"
        output_dir.mkdir()

        create_domain_indexes(
            sample_embedding_file,
            output_dir
        )

        metadata_path = output_dir / "metadata.json"
        assert metadata_path.exists()

        # Load and verify metadata
        with open(metadata_path) as f:
            metadata = json.load(f)

        assert "domains" in metadata
        assert "chebi" in metadata["domains"]
        assert "mediadive_ingredients" in metadata["domains"]
        assert metadata["domains"]["chebi"]["node_count"] == 10


class TestBufferedStreaming:
    """Test that large files are processed with buffering."""

    def test_processes_in_chunks(self, tmp_path):
        """Test that large file is processed in chunks (simulated)."""
        # Create a slightly larger file
        lines = []
        lines.append("\t".join([str(i) for i in range(512)]))

        for i in range(1000):  # 1000 nodes
            node_id = f"CHEBI:{i:05d}"
            embedding = np.random.randn(512).astype(str)
            lines.append(f"{node_id}\t" + "\t".join(embedding))

        input_path = tmp_path / "large_embeddings.tsv.gz"
        with gzip.open(input_path, "wt") as f:
            f.write("\n".join(lines))

        output_path = tmp_path / "chebi_embeddings.npz"

        stats = filter_embeddings_by_type(
            input_path,
            node_types=["CHEBI:"],
            output_path=output_path
        )

        assert stats["node_count"] == 1000

        # Verify all nodes were captured
        data = np.load(output_path)
        assert data["embeddings"].shape == (1000, 512)


class TestCommandLineInterface:
    """Test command-line argument parsing."""

    def test_parse_args_single_type(self):
        """Test parsing arguments for single node type."""
        args = parse_args([
            "--input", "embeddings.tsv.gz",
            "--output", "chebi.npz",
            "--node-types", "CHEBI:"
        ])

        assert args.input == Path("embeddings.tsv.gz")
        assert args.output == Path("chebi.npz")
        assert args.node_types == ["CHEBI:"]

    def test_parse_args_multiple_types(self):
        """Test parsing arguments for multiple node types."""
        args = parse_args([
            "--input", "embeddings.tsv.gz",
            "--output", "multi.npz",
            "--node-types", "CHEBI:", "NCBITaxon:"
        ])

        assert args.node_types == ["CHEBI:", "NCBITaxon:"]

    def test_parse_args_create_all(self):
        """Test parsing arguments for creating all domains."""
        args = parse_args([
            "--input", "embeddings.tsv.gz",
            "--create-all",
            "--output-dir", "cache/embeddings"
        ])

        assert args.create_all is True
        assert args.output_dir == Path("cache/embeddings")
