"""
Tests for embedding index with FAISS backend.

Following TDD principles - these tests define the expected behavior.
"""

import hashlib

import numpy as np
import pytest

from microgrowagents.utils.embedding_index import EmbeddingIndex


@pytest.fixture
def sample_embeddings_file(tmp_path):
    """Create a sample .npz file with test embeddings."""
    # Create 100 sample embeddings with 512 dimensions
    np.random.seed(42)
    node_ids = np.array([f"CHEBI:{i:05d}" for i in range(100)])
    embeddings = np.random.randn(100, 512).astype(np.float32)

    # Normalize to unit length (for cosine similarity)
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / norms

    output_path = tmp_path / "test_embeddings.npz"
    np.savez(output_path, embeddings=embeddings, node_ids=node_ids)

    return output_path


@pytest.fixture
def embedding_index(sample_embeddings_file):
    """Create an EmbeddingIndex instance with test data."""
    index = EmbeddingIndex(embedding_path=sample_embeddings_file)
    index.load_filtered_embeddings()
    return index


class TestEmbeddingIndexInitialization:
    """Test embedding index initialization and loading."""

    def test_init_with_path(self, sample_embeddings_file):
        """Test initialization with embedding path."""
        index = EmbeddingIndex(embedding_path=sample_embeddings_file)
        assert index.embedding_path == sample_embeddings_file
        assert index.embeddings is None  # Lazy loading
        assert index.node_ids is None
        assert index.index is None

    def test_load_embeddings(self, sample_embeddings_file):
        """Test loading embeddings from .npz file."""
        index = EmbeddingIndex(embedding_path=sample_embeddings_file)
        index.load_filtered_embeddings()

        assert index.embeddings is not None
        assert index.node_ids is not None
        assert index.embeddings.shape == (100, 512)
        assert len(index.node_ids) == 100
        assert index.embeddings.dtype == np.float32

    def test_build_index(self, embedding_index):
        """Test index is built correctly (FAISS or numpy fallback)."""
        # If FAISS available, check index; otherwise check normalized embeddings
        if embedding_index.use_faiss:
            assert embedding_index.index is not None
            assert embedding_index.index.ntotal == 100  # All vectors indexed
        else:
            assert embedding_index._normalized_embeddings is not None
            assert embedding_index._normalized_embeddings.shape == (100, 512)

    def test_load_nonexistent_file(self, tmp_path):
        """Test error handling for missing file."""
        nonexistent = tmp_path / "missing.npz"
        index = EmbeddingIndex(embedding_path=nonexistent)

        with pytest.raises(FileNotFoundError):
            index.load_filtered_embeddings()


class TestSimilaritySearch:
    """Test similarity search functionality."""

    def test_find_similar_basic(self, embedding_index):
        """Test finding similar nodes."""
        # Query with first node
        query_node = "CHEBI:00000"
        results = embedding_index.find_similar(query_node, top_k=5)

        assert len(results) == 5
        assert all(isinstance(r, tuple) for r in results)
        assert all(len(r) == 2 for r in results)  # (node_id, score)

        # First result should be the query node itself
        assert results[0][0] == query_node
        assert results[0][1] > 0.99  # Near perfect similarity

    def test_find_similar_top_k(self, embedding_index):
        """Test top_k parameter."""
        query_node = "CHEBI:00000"

        results_5 = embedding_index.find_similar(query_node, top_k=5)
        results_10 = embedding_index.find_similar(query_node, top_k=10)

        assert len(results_5) == 5
        assert len(results_10) == 10

        # First 5 should be the same
        assert [r[0] for r in results_5] == [r[0] for r in results_10[:5]]

    def test_find_similar_scores_descending(self, embedding_index):
        """Test that results are sorted by similarity score (descending)."""
        query_node = "CHEBI:00000"
        results = embedding_index.find_similar(query_node, top_k=10)

        scores = [r[1] for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_find_similar_invalid_node(self, embedding_index):
        """Test error handling for node not in index."""
        with pytest.raises(ValueError, match="not found in index"):
            embedding_index.find_similar("CHEBI:99999", top_k=5)

    def test_find_similar_filter_types(self, tmp_path):
        """Test filtering by node type prefix."""
        # Create mixed dataset
        node_ids = np.array(
            [f"CHEBI:{i:05d}" for i in range(50)] +
            [f"NCBITaxon:{i:05d}" for i in range(50)]
        )
        embeddings = np.random.randn(100, 512).astype(np.float32)
        embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

        output_path = tmp_path / "mixed_embeddings.npz"
        np.savez(output_path, embeddings=embeddings, node_ids=node_ids)

        index = EmbeddingIndex(embedding_path=output_path)
        index.load_filtered_embeddings()

        # Search only in CHEBI nodes
        results = index.find_similar("CHEBI:00000", top_k=10, filter_types=["CHEBI:"])

        assert len(results) == 10
        assert all(node_id.startswith("CHEBI:") for node_id, _ in results)


class TestAnalogyComputation:
    """Test analogy computation (A:B :: C:X)."""

    def test_compute_analogy_basic(self, embedding_index):
        """Test basic analogy computation."""
        # A:B :: C:X means X = B - A + C
        source_a = "CHEBI:00000"
        source_b = "CHEBI:00001"
        query_a = "CHEBI:00002"

        results = embedding_index.compute_analogy(
            source_a, source_b, query_a, top_k=5
        )

        assert len(results) == 5
        assert all(isinstance(r, tuple) for r in results)

        # Results should not include source nodes
        result_ids = [r[0] for r in results]
        assert source_a not in result_ids
        assert source_b not in result_ids
        assert query_a not in result_ids

    def test_compute_analogy_scores(self, embedding_index):
        """Test that analogy results are sorted by score."""
        source_a = "CHEBI:00000"
        source_b = "CHEBI:00001"
        query_a = "CHEBI:00002"

        results = embedding_index.compute_analogy(
            source_a, source_b, query_a, top_k=10
        )

        scores = [r[1] for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_compute_analogy_invalid_nodes(self, embedding_index):
        """Test error handling for invalid nodes."""
        with pytest.raises(ValueError):
            embedding_index.compute_analogy(
                "CHEBI:99999", "CHEBI:00001", "CHEBI:00002", top_k=5
            )


class TestBatchOperations:
    """Test batch processing functionality."""

    def test_batch_similarity(self, embedding_index):
        """Test batch similarity search."""
        query_nodes = ["CHEBI:00000", "CHEBI:00001", "CHEBI:00002"]
        results = embedding_index.batch_similarity(query_nodes, top_k=5)

        assert len(results) == 3
        assert all(query in results for query in query_nodes)
        assert all(len(results[query]) == 5 for query in query_nodes)

    def test_batch_similarity_is_vectorized_and_equivalent(self, embedding_index):
        """Load-independent replacement for the retired wall-clock ratio (#205).

        The old assertion compared two sub-millisecond timings at a 1.5x
        ratio — pure timer noise under any concurrent load, and it fired on
        unrelated PRs for months (recorded on #205 and #446). What "batch is
        efficient" actually promises is algorithmic: ONE vectorized pass that
        never falls back to per-query calls, producing the same answers.
        Both properties are asserted directly and cannot flake under load.
        """
        query_nodes = [f"CHEBI:{i:05d}" for i in range(10)]

        # Batch must not delegate to the per-query path.
        calls = []
        original = embedding_index.find_similar
        embedding_index.find_similar = lambda *a, **k: (
            calls.append(a) or original(*a, **k)
        )
        batch_results = embedding_index.batch_similarity(query_nodes, top_k=5)
        embedding_index.find_similar = original
        assert calls == [], "batch_similarity looped over find_similar"

        # And it must return exactly what per-query search returns.
        for node in query_nodes:
            individual = original(node, top_k=5)
            batch_ids = [n for n, _ in batch_results[node]]
            individual_ids = [n for n, _ in individual]
            assert batch_ids == individual_ids, f"result mismatch for {node}"


class TestPerformance:
    """Test performance requirements."""

    def test_search_performance_small_dataset(self, embedding_index):
        """Test that search completes quickly on small dataset."""
        import time

        query_node = "CHEBI:00000"

        start = time.time()
        embedding_index.find_similar(query_node, top_k=10)
        elapsed = time.time() - start

        # Should complete in <10ms for 100 nodes
        assert elapsed < 0.01

    def test_search_performance_large_dataset(self, tmp_path):
        """Test search performance on larger dataset (10K nodes).

        Was marked `slow`, but it runs in 0.28s and is the ONLY test asserting the <20ms
        search bound at 10,000 x 512 — the fast sibling above covers 100 nodes. The marker
        was inert while `addopts` excluded only `llm`; the moment `not slow` was added
        (#108) it silently dropped this test from every default run and from CI. Unmarked
        rather than kept excluded, because it is not slow and it is not redundant.
        """
        import time

        # Create 10K embeddings
        np.random.seed(42)
        node_ids = np.array([f"CHEBI:{i:05d}" for i in range(10000)])
        embeddings = np.random.randn(10000, 512).astype(np.float32)
        embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

        output_path = tmp_path / "large_embeddings.npz"
        np.savez(output_path, embeddings=embeddings, node_ids=node_ids)

        index = EmbeddingIndex(embedding_path=output_path)
        index.load_filtered_embeddings()

        query_node = "CHEBI:00000"

        # Warmup
        index.find_similar(query_node, top_k=10)

        # Benchmark
        start = time.time()
        for _ in range(100):
            index.find_similar(query_node, top_k=10)
        elapsed = time.time() - start

        avg_time = elapsed / 100

        # Should average <20ms per query for 10K nodes
        assert avg_time < 0.02


class TestNodeIdMapping:
    """Test node ID to index mapping."""

    def test_get_node_embedding(self, embedding_index):
        """Test retrieving embedding for a specific node."""
        node_id = "CHEBI:00000"
        embedding = embedding_index.get_node_embedding(node_id)

        assert embedding is not None
        assert embedding.shape == (512,)
        assert embedding.dtype == np.float32

    def test_node_id_to_index(self, embedding_index):
        """Test mapping node ID to array index."""
        node_id = "CHEBI:00000"
        idx = embedding_index.node_id_to_index(node_id)

        assert idx == 0
        assert embedding_index.node_ids[idx] == node_id

    def test_index_to_node_id(self, embedding_index):
        """Test mapping array index to node ID."""
        idx = 0
        node_id = embedding_index.index_to_node_id(idx)

        assert node_id == "CHEBI:00000"


# --- Source-embedding provenance of a loaded cache (#1145, refs #1052) ---------------

_SOURCE = "data/embeddings/example_embedding_512_v2_2026-04-25.tsv.gz"
_SOURCE_SHA = "0de03c4d" + "0" * 56


def _write_cache(cache_dir, n_nodes=6, name="combined_ingredients.npz"):
    """A real cache file of ``n_nodes`` CHEBI/NCBITaxon rows, as the builder writes it."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    node_ids = np.array(
        [f"CHEBI:{i}" for i in range(n_nodes - 2)] + ["NCBITaxon:1", "NCBITaxon:2"]
    )
    rng = np.random.default_rng(0)
    path = cache_dir / name
    np.savez(path, embeddings=rng.standard_normal((n_nodes, 8)).astype(np.float32),
             node_ids=node_ids)
    return path


def _write_metadata(cache_dir, source=_SOURCE, node_count=6, name="combined_ingredients"):
    """The sibling ``metadata.json`` shape written by ``scripts/filter_embeddings.py``."""
    import json

    (cache_dir / "metadata.json").write_text(json.dumps({
        "source_file": source,
        "domains": {
            name: {
                "node_count": node_count,
                "output_path": f"data/cache/embeddings/{name}.npz",
            }
        },
        "total_domains": 1,
    }))


def _write_manifest(root, key=_SOURCE, sha=_SOURCE_SHA):
    """A ``kg_artifacts_manifest.json`` pinning one source embedding."""
    import json

    path = root / "kg_artifacts_manifest.json"
    path.write_text(json.dumps({"checksums": {key: {"sha256": sha, "size_bytes": 1}}}))
    return path


class TestSourceProvenance:
    """A load records which pinned source embedding built the cache (#1145)."""

    def test_resolves_source_and_pinned_sha(self, tmp_path):
        cache_dir = tmp_path / "data" / "cache" / "embeddings"
        cache = _write_cache(cache_dir)
        _write_metadata(cache_dir)
        manifest = _write_manifest(tmp_path)

        index = EmbeddingIndex(embedding_path=cache)
        index.load_filtered_embeddings(node_types=["CHEBI:"])
        prov = index.source_provenance

        assert prov["status"] == "resolved"
        assert prov["unknown_reasons"] == []
        assert prov["cache_path"] == str(cache.resolve())
        assert prov["cache_size_bytes"] == cache.stat().st_size
        assert prov["cache_node_count"] == 6
        assert prov["loaded_node_count"] == 4
        assert prov["metadata_path"] == str((cache_dir / "metadata.json").resolve())
        assert prov["source_file"] == _SOURCE
        assert prov["source_sha256"] == _SOURCE_SHA
        assert prov["artifacts_manifest_path"] == str(manifest.resolve())

    def test_pin_found_by_file_name_when_paths_differ(self, tmp_path):
        cache_dir = tmp_path / "cache"
        cache = _write_cache(cache_dir)
        _write_metadata(cache_dir, source="/elsewhere/example_embedding_512_v2_2026-04-25.tsv.gz")
        manifest = _write_manifest(tmp_path)

        index = EmbeddingIndex(embedding_path=cache, artifacts_manifest_path=manifest)
        index.load_filtered_embeddings()

        assert index.source_provenance["status"] == "resolved"
        assert index.source_provenance["source_sha256"] == _SOURCE_SHA

    def test_missing_metadata_is_unknown_and_degraded_not_fatal(self, tmp_path, monkeypatch):
        from microgrowagents.failures import capture_degraded_operations

        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache = _write_cache(tmp_path / "cache")
        manifest = _write_manifest(tmp_path)

        index = EmbeddingIndex(embedding_path=cache, artifacts_manifest_path=manifest)
        with capture_degraded_operations() as degraded:
            index.load_filtered_embeddings()

        assert len(index) == 6  # the load itself is unaffected
        prov = index.source_provenance
        assert prov["status"] == "unknown"
        assert prov["source_file"] is None
        assert prov["source_sha256"] is None
        assert any("metadata" in reason for reason in prov["unknown_reasons"])
        assert [op.operation for op in degraded] == ["embedding_index.source_provenance"]
        assert prov["degraded_operations"] == [op.as_dict() for op in degraded]

    def test_unparseable_metadata_is_unknown(self, tmp_path, monkeypatch):
        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache_dir = tmp_path / "cache"
        cache = _write_cache(cache_dir)
        (cache_dir / "metadata.json").write_text("{not json")
        manifest = _write_manifest(tmp_path)

        index = EmbeddingIndex(embedding_path=cache, artifacts_manifest_path=manifest)
        index.load_filtered_embeddings()

        assert index.source_provenance["status"] == "unknown"
        assert index.source_provenance["source_sha256"] is None
        assert index.source_provenance["degraded_operations"][0]["exception_type"] == (
            "JSONDecodeError"
        )

    def test_unpinned_source_is_unknown_but_keeps_source_file(self, tmp_path, monkeypatch):
        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache_dir = tmp_path / "cache"
        cache = _write_cache(cache_dir)
        _write_metadata(cache_dir, source="data/embeddings/never_pinned.tsv.gz")
        manifest = _write_manifest(tmp_path)

        index = EmbeddingIndex(embedding_path=cache, artifacts_manifest_path=manifest)
        index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "unknown"
        assert prov["source_file"] == "data/embeddings/never_pinned.tsv.gz"
        assert prov["source_sha256"] is None
        assert any("pin" in reason for reason in prov["unknown_reasons"])

    def test_no_manifest_found_is_unknown(self, tmp_path, monkeypatch):
        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache_dir = tmp_path / "cache"
        cache = _write_cache(cache_dir)
        _write_metadata(cache_dir)

        index = EmbeddingIndex(
            embedding_path=cache, artifacts_manifest_path=tmp_path / "absent.json"
        )
        index.load_filtered_embeddings()

        assert index.source_provenance["status"] == "unknown"
        assert index.source_provenance["source_file"] == _SOURCE
        assert index.source_provenance["source_sha256"] is None

    def test_metadata_describing_a_different_cache_is_not_attributed(
        self, tmp_path, monkeypatch
    ):
        """A sibling metadata.json whose node count disagrees with the loaded cache
        describes some other build; attributing its source would be the silent
        mislabel this record exists to prevent."""
        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache_dir = tmp_path / "cache"
        cache = _write_cache(cache_dir, n_nodes=6)
        _write_metadata(cache_dir, node_count=999)
        manifest = _write_manifest(tmp_path)

        index = EmbeddingIndex(embedding_path=cache, artifacts_manifest_path=manifest)
        index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "unknown"
        assert prov["source_sha256"] is None
        assert prov["metadata_node_count"] == 999

    def test_strict_mode_raises_on_unknown_provenance(self, tmp_path, monkeypatch):
        from microgrowagents.failures import DegradedOperationError

        monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
        cache = _write_cache(tmp_path / "cache")
        index = EmbeddingIndex(
            embedding_path=cache, artifacts_manifest_path=tmp_path / "absent.json"
        )
        with pytest.raises(DegradedOperationError):
            index.load_filtered_embeddings()

    def test_provenance_is_none_before_load(self, tmp_path):
        index = EmbeddingIndex(embedding_path=_write_cache(tmp_path / "cache"))
        assert index.source_provenance is None


def _write_pins(root, pins):
    """A ``kg_artifacts_manifest.json`` with arbitrary ``{repo-relative path: entry}`` pins."""
    import json

    path = root / "kg_artifacts_manifest.json"
    path.write_text(json.dumps({"checksums": pins}))
    return path


_CACHE_REL = "data/cache/embeddings/v1/combined_ingredients.npz"


class TestPinnedCacheWithoutMetadata:
    """A cache pinned in the artifact manifest resolves without metadata.json (#1167, #1168)."""

    def test_pinned_cache_resolves_by_cache_pin_without_degradation(self, tmp_path, monkeypatch):
        from microgrowagents.failures import capture_degraded_operations

        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        _write_pins(tmp_path, {_CACHE_REL: {
            "sha256": hashlib.sha256(cache.read_bytes()).hexdigest(),
            "size_bytes": cache.stat().st_size,
            "note": "Rebuilt from the pinned February embedding.",
        }})

        index = EmbeddingIndex(embedding_path=cache)
        with capture_degraded_operations() as degraded:
            index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "resolved_by_cache_pin"
        assert prov["cache_pin_sha256"] == hashlib.sha256(cache.read_bytes()).hexdigest()
        assert prov["cache_pin_match"] is True
        assert prov["cache_pin_key"] == _CACHE_REL
        assert prov["cache_pin_note"] == "Rebuilt from the pinned February embedding."
        # No structured source reference in the entry: the source stays unknown, but a
        # pinned cache is not a degraded load.
        assert prov["source_file"] is None
        assert prov["source_sha256"] is None
        assert prov["degraded_operations"] == []
        assert degraded == []

    def test_cache_pin_with_structured_source_resolves_source(self, tmp_path):
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        _write_pins(tmp_path, {
            _CACHE_REL: {
                "sha256": hashlib.sha256(cache.read_bytes()).hexdigest(),
                "size_bytes": cache.stat().st_size,
                "source_file": _SOURCE,
            },
            _SOURCE: {"sha256": _SOURCE_SHA, "size_bytes": 1},
        })

        index = EmbeddingIndex(embedding_path=cache)
        index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "resolved_by_cache_pin"
        assert prov["source_file"] == _SOURCE
        assert prov["source_sha256"] == _SOURCE_SHA

    def test_cache_pin_size_mismatch_stays_unknown_and_degraded(self, tmp_path, monkeypatch):
        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        _write_pins(tmp_path, {_CACHE_REL: {
            "sha256": "bb" * 32, "size_bytes": cache.stat().st_size + 1,
        }})

        index = EmbeddingIndex(embedding_path=cache)
        index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "unknown"
        assert prov["cache_pin_sha256"] == "bb" * 32
        assert any("size" in reason for reason in prov["unknown_reasons"])
        assert len(prov["degraded_operations"]) == 1

    def test_strict_mode_loads_pinned_cache(self, tmp_path, monkeypatch):
        monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        _write_pins(tmp_path, {_CACHE_REL: {
            "sha256": hashlib.sha256(cache.read_bytes()).hexdigest(), "size_bytes": cache.stat().st_size,
        }})

        index = EmbeddingIndex(embedding_path=cache)
        index.load_filtered_embeddings()

        assert len(index) == 6
        assert index.source_provenance["status"] == "resolved_by_cache_pin"

    def test_strict_mode_still_raises_for_unpinned_unannotated_cache(self, tmp_path, monkeypatch):
        from microgrowagents.failures import DegradedOperationError

        monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        _write_pins(tmp_path, {"data/cache/embeddings/other.npz": {"sha256": "dd" * 32}})

        with pytest.raises(DegradedOperationError):
            EmbeddingIndex(embedding_path=cache).load_filtered_embeddings()


class TestMetadataPinVerification:
    """The cache's metadata.json is checked against its own pin (#1169)."""

    @staticmethod
    def _layout(tmp_path):
        cache_dir = tmp_path / "data" / "cache" / "embeddings"
        cache = _write_cache(cache_dir)
        _write_metadata(cache_dir)
        return cache, cache_dir / "metadata.json"

    def test_matching_metadata_pin(self, tmp_path):
        import hashlib

        cache, metadata = self._layout(tmp_path)
        digest = hashlib.sha256(metadata.read_bytes()).hexdigest()
        _write_pins(tmp_path, {
            _SOURCE: {"sha256": _SOURCE_SHA},
            "data/cache/embeddings/metadata.json": {"sha256": digest},
        })

        index = EmbeddingIndex(embedding_path=cache)
        index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "resolved"
        assert prov["metadata_sha256"] == digest
        assert prov["metadata_pin_match"] is True
        assert prov["degraded_operations"] == []

    def test_unpinned_metadata_records_null_match(self, tmp_path):
        cache, _ = self._layout(tmp_path)
        _write_pins(tmp_path, {_SOURCE: {"sha256": _SOURCE_SHA}})

        index = EmbeddingIndex(embedding_path=cache)
        index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["status"] == "resolved"
        assert len(prov["metadata_sha256"]) == 64
        assert prov["metadata_pin_match"] is None
        assert prov["degraded_operations"] == []

    def test_metadata_pin_mismatch_is_degraded(self, tmp_path, monkeypatch):
        from microgrowagents.failures import capture_degraded_operations

        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache, _ = self._layout(tmp_path)
        _write_pins(tmp_path, {
            _SOURCE: {"sha256": _SOURCE_SHA},
            "data/cache/embeddings/metadata.json": {"sha256": "ee" * 32},
        })

        index = EmbeddingIndex(embedding_path=cache)
        with capture_degraded_operations() as degraded:
            index.load_filtered_embeddings()

        prov = index.source_provenance
        assert prov["metadata_pin_match"] is False
        assert any("metadata.json" in issue for issue in prov["integrity_issues"])
        assert [op.operation for op in degraded] == ["embedding_index.source_provenance"]
        assert prov["degraded_operations"] == [op.as_dict() for op in degraded]


# Malformed optional provenance must not prevent default-mode cache use (#1183, #1184).
def _assert_loaded_cache_preserved(index, cache, original_files):
    for path, raw in original_files.items():
        assert path.read_bytes() == raw
    with np.load(cache) as data:
        np.testing.assert_array_equal(index.embeddings, data["embeddings"])
        np.testing.assert_array_equal(index.node_ids, data["node_ids"])
    assert len(index) == 6
    assert index.find_similar("CHEBI:0", top_k=1)[0][0] == "CHEBI:0"


@pytest.mark.parametrize(
    "metadata_json",
    ["null", "[]", '\"source\"', "1", "false"],
    ids=["null", "list", "string", "integer", "boolean"],
)
def test_nonobject_metadata_is_unknown_and_preserves_cache(
    tmp_path, monkeypatch, metadata_json
):
    """JSON null and other non-object metadata cannot resolve a source (#1183)."""
    from microgrowagents.failures import capture_degraded_operations

    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    cache = _write_cache(tmp_path / "cache")
    metadata = cache.parent / "metadata.json"
    metadata.write_text(metadata_json)
    manifest = _write_manifest(tmp_path)
    original_files = {path: path.read_bytes() for path in (cache, metadata, manifest)}
    index = EmbeddingIndex(
        embedding_path=cache, artifacts_manifest_path=manifest, use_faiss=False
    )

    with capture_degraded_operations() as degraded:
        index.load_filtered_embeddings()

    provenance = index.source_provenance
    assert provenance["status"] == "unknown"
    assert provenance["source_file"] is None
    assert provenance["source_sha256"] is None
    assert any("metadata" in reason for reason in provenance["unknown_reasons"])
    assert [operation.operation for operation in degraded] == [
        "embedding_index.source_provenance"
    ]
    assert provenance["degraded_operations"] == [operation.as_dict() for operation in degraded]
    _assert_loaded_cache_preserved(index, cache, original_files)


@pytest.mark.parametrize(
    "metadata_json",
    ["null", "[]", '\"source\"', "1", "false"],
    ids=["null", "list", "string", "integer", "boolean"],
)
def test_nonobject_metadata_raises_degradation_in_strict_mode(
    tmp_path, monkeypatch, metadata_json
):
    """Strict mode rejects JSON null through the degradation contract (#1183)."""
    from microgrowagents.failures import DegradedOperationError

    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    cache = _write_cache(tmp_path / "cache")
    metadata = cache.parent / "metadata.json"
    metadata.write_text(metadata_json)
    manifest = _write_manifest(tmp_path)
    original_files = {path: path.read_bytes() for path in (cache, metadata, manifest)}
    index = EmbeddingIndex(
        embedding_path=cache, artifacts_manifest_path=manifest, use_faiss=False
    )

    with pytest.raises(DegradedOperationError) as failure:
        index.load_filtered_embeddings()

    assert failure.value.operation == "embedding_index.source_provenance"
    for path, raw in original_files.items():
        assert path.read_bytes() == raw


@pytest.mark.parametrize("with_metadata", [True, False], ids=["metadata", "no-metadata"])
def test_invalid_utf8_manifest_is_unknown_and_preserves_cache(
    tmp_path, monkeypatch, with_metadata
):
    """Unreadable optional manifest bytes degrade a real cache load (#1184)."""
    from microgrowagents.failures import capture_degraded_operations

    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    cache = _write_cache(tmp_path / "cache")
    if with_metadata:
        _write_metadata(cache.parent)
    manifest = tmp_path / "kg_artifacts_manifest.json"
    manifest.write_bytes(b"\xff\xfeinvalid UTF-8")
    paths = [cache, manifest]
    if with_metadata:
        paths.append(cache.parent / "metadata.json")
    original_files = {path: path.read_bytes() for path in paths}
    index = EmbeddingIndex(
        embedding_path=cache, artifacts_manifest_path=manifest, use_faiss=False
    )

    with capture_degraded_operations() as degraded:
        index.load_filtered_embeddings()

    provenance = index.source_provenance
    assert provenance["status"] == "unknown"
    assert provenance["artifacts_manifest_path"] == str(manifest.resolve())
    assert provenance["source_file"] == (_SOURCE if with_metadata else None)
    assert provenance["source_sha256"] is None
    assert any("manifest unreadable" in reason for reason in provenance["unknown_reasons"])
    assert [operation.operation for operation in degraded] == [
        "embedding_index.source_provenance"
    ]
    assert provenance["degraded_operations"] == [operation.as_dict() for operation in degraded]
    if with_metadata:
        assert degraded[0].exception_type == "UnicodeDecodeError"
    _assert_loaded_cache_preserved(index, cache, original_files)


@pytest.mark.parametrize("with_metadata", [True, False], ids=["metadata", "no-metadata"])
def test_invalid_utf8_manifest_raises_degradation_in_strict_mode(
    tmp_path, monkeypatch, with_metadata
):
    """Strict mode must report degradation, not a raw decode failure (#1184)."""
    from microgrowagents.failures import DegradedOperationError

    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    cache = _write_cache(tmp_path / "cache")
    if with_metadata:
        _write_metadata(cache.parent)
    manifest = tmp_path / "kg_artifacts_manifest.json"
    manifest.write_bytes(b"\xff\xfeinvalid UTF-8")
    paths = [cache, manifest]
    if with_metadata:
        paths.append(cache.parent / "metadata.json")
    original_files = {path: path.read_bytes() for path in paths}
    index = EmbeddingIndex(
        embedding_path=cache, artifacts_manifest_path=manifest, use_faiss=False
    )

    with pytest.raises(DegradedOperationError) as failure:
        index.load_filtered_embeddings()

    assert failure.value.operation == "embedding_index.source_provenance"
    if with_metadata:
        assert isinstance(failure.value.__cause__, UnicodeDecodeError)
    for path, raw in original_files.items():
        assert path.read_bytes() == raw


class TestCacheContentIdentity:
    """Observed cache identity is independent of its optional source pin (#1170)."""

    def test_unpinned_cache_records_observed_digest_without_changing_arrays(self, tmp_path):
        import hashlib

        cache = _write_cache(tmp_path / "cache")
        _write_metadata(cache.parent)
        manifest = _write_manifest(tmp_path)
        original = {path: path.read_bytes() for path in (cache, manifest)}
        index = EmbeddingIndex(cache, use_faiss=False)
        index.load_filtered_embeddings()

        assert index.source_provenance["cache_sha256"] == hashlib.sha256(original[cache]).hexdigest()
        assert index.source_provenance["cache_pin_sha256"] is None
        assert index.source_provenance["cache_pin_match"] is None
        assert index.source_provenance["cache_mtime_ns"] == cache.stat().st_mtime_ns
        assert index.source_provenance["status"] == "resolved"
        _assert_loaded_cache_preserved(index, cache, original)

    def test_unchanged_cache_reuses_streamed_digest(self, tmp_path, monkeypatch):
        from pathlib import Path

        cache = _write_cache(tmp_path / "cache")
        _write_metadata(cache.parent)
        _write_manifest(tmp_path)
        opened = []
        original_open = Path.open

        def count_open(path, *args, **kwargs):
            if path.resolve() == cache.resolve() and args == ("rb",):
                opened.append(path)
            return original_open(path, *args, **kwargs)

        monkeypatch.setattr(Path, "open", count_open)
        first = EmbeddingIndex(cache, use_faiss=False)
        first.load_filtered_embeddings()
        first_count = len(opened)
        second = EmbeddingIndex(cache, use_faiss=False)
        second.load_filtered_embeddings()

        # One archive read per load, and only the first load opens it again to hash.
        assert first_count == 2
        assert len(opened) == 3
        assert first.source_provenance["cache_sha256"] == second.source_provenance["cache_sha256"]

    @pytest.mark.parametrize("replacement", [False, True], ids=["rewrite", "replace"])
    def test_same_size_changed_cache_invalidates_digest_even_with_restored_mtime(
        self, tmp_path, replacement
    ):
        import hashlib
        import os

        cache = _write_cache(tmp_path / "cache")
        _write_metadata(cache.parent)
        _write_manifest(tmp_path)
        first = EmbeddingIndex(cache, use_faiss=False)
        first.load_filtered_embeddings()
        before = cache.stat()
        with np.load(cache) as data:
            embeddings, nodes = data["embeddings"].copy(), data["node_ids"].copy()
        embeddings[0, 0] += 1
        destination = cache.with_name("replacement.npz") if replacement else cache
        np.savez(destination, embeddings=embeddings, node_ids=nodes)
        os.utime(destination, ns=(before.st_atime_ns, before.st_mtime_ns))
        if replacement:
            destination.replace(cache)
        assert cache.stat().st_size == before.st_size
        assert cache.stat().st_mtime_ns == before.st_mtime_ns
        second = EmbeddingIndex(cache, use_faiss=False)
        second.load_filtered_embeddings()

        assert second.source_provenance["cache_sha256"] == hashlib.sha256(cache.read_bytes()).hexdigest()
        assert second.source_provenance["cache_sha256"] != first.source_provenance["cache_sha256"]
        np.testing.assert_array_equal(second.embeddings, embeddings)

    @pytest.mark.parametrize("with_metadata", [False, True])
    def test_same_size_pin_mismatch_is_explicit_and_preserves_default_load(
        self, tmp_path, monkeypatch, with_metadata
    ):
        import hashlib
        from microgrowagents.failures import capture_degraded_operations

        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        if with_metadata:
            _write_metadata(cache.parent)
        manifest = _write_pins(tmp_path, {
            _CACHE_REL: {"sha256": "00" * 32, "size_bytes": cache.stat().st_size},
            _SOURCE: {"sha256": _SOURCE_SHA},
        })
        original = {path: path.read_bytes() for path in (cache, manifest)}
        index = EmbeddingIndex(cache, use_faiss=False)
        with capture_degraded_operations() as degraded:
            index.load_filtered_embeddings()

        assert index.source_provenance["cache_sha256"] == hashlib.sha256(original[cache]).hexdigest()
        assert index.source_provenance["cache_pin_sha256"] == "00" * 32
        assert index.source_provenance["cache_pin_match"] is False
        assert any("cache sha256" in issue for issue in index.source_provenance["integrity_issues"])
        assert [op.operation for op in degraded] == ["embedding_index.source_provenance"]
        _assert_loaded_cache_preserved(index, cache, original)

    def test_changed_after_array_load_does_not_attribute_replacement_digest(
        self, tmp_path, monkeypatch
    ):
        import os
        from microgrowagents.failures import capture_degraded_operations

        monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
        cache = _write_cache(tmp_path / "cache")
        _write_metadata(cache.parent)
        _write_manifest(tmp_path)
        before = cache.stat()
        original_build = EmbeddingIndex._build_index

        def change_after_load(index):
            original_build(index)
            changed = index.embeddings.copy()
            changed[0, 0] += 1
            np.savez(cache, embeddings=changed, node_ids=index.node_ids)
            os.utime(cache, ns=(before.st_atime_ns, before.st_mtime_ns))

        monkeypatch.setattr(EmbeddingIndex, "_build_index", change_after_load)
        index = EmbeddingIndex(cache, use_faiss=False)
        with capture_degraded_operations() as degraded:
            index.load_filtered_embeddings()

        assert len(index) == 6
        assert index.source_provenance["cache_sha256"] is None
        assert index.source_provenance["status"] == "unknown"
        assert any("changed" in reason for reason in index.source_provenance["unknown_reasons"])
        assert len(degraded) == 1


    @pytest.mark.parametrize("strict", [False, True])
    def test_hash_read_failure_uses_degradation_contract(self, tmp_path, monkeypatch, strict):
        from pathlib import Path
        from microgrowagents.failures import DegradedOperationError, capture_degraded_operations

        monkeypatch.setenv("MGA_STRICT_FAILURES", "1" if strict else "0")
        cache = _write_cache(tmp_path / "cache")
        _write_metadata(cache.parent)
        _write_manifest(tmp_path)
        original_open = Path.open
        read_count = 0

        def fail_only_hash_read(path, *args, **kwargs):
            nonlocal read_count
            if path.resolve() == cache.resolve() and args == ("rb",):
                read_count += 1
                if read_count == 2:
                    raise PermissionError("cache is no longer readable after the array load")
            return original_open(path, *args, **kwargs)

        monkeypatch.setattr(Path, "open", fail_only_hash_read)
        index = EmbeddingIndex(cache, use_faiss=False)
        if strict:
            with pytest.raises(DegradedOperationError) as error:
                index.load_filtered_embeddings()
            assert error.value.operation == "embedding_index.source_provenance"
        else:
            with capture_degraded_operations() as degraded:
                index.load_filtered_embeddings()
            assert len(index) == 6
            assert index.source_provenance["cache_sha256"] is None
            assert index.source_provenance["status"] == "unknown"
            assert len(degraded) == 1
            assert degraded[0].exception_type == "PermissionError"

    def test_strict_mode_rejects_cache_pin_content_mismatch(self, tmp_path, monkeypatch):
        from microgrowagents.failures import DegradedOperationError

        monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
        cache = _write_cache(tmp_path / "data/cache/embeddings/v1")
        _write_pins(tmp_path, {
            _CACHE_REL: {"sha256": "00" * 32, "size_bytes": cache.stat().st_size},
        })
        index = EmbeddingIndex(cache, use_faiss=False)
        with pytest.raises(DegradedOperationError) as error:
            index.load_filtered_embeddings()
        assert error.value.operation == "embedding_index.source_provenance"
        assert len(index) == 6
