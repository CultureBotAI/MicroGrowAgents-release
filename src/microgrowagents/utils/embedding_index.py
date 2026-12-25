"""
Embedding index with FAISS backend for fast similarity search.

Provides efficient k-nearest neighbor search for graph embeddings.
Supports cosine similarity via inner product on normalized vectors.

Falls back to numpy-based search if FAISS is not available.
"""

from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import warnings

from microgrowagents.failures import report_degraded_operation

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    warnings.warn(
        "faiss-cpu not available. Falling back to numpy-based similarity search. "
        "For better performance on large datasets, install faiss-cpu.",
        ImportWarning
    )


#: Committed manifest pinning source embeddings by SHA-256 (see ``scripts/hash_kg_artifacts.py``).
ARTIFACTS_MANIFEST_NAME = "kg_artifacts_manifest.json"
#: Build record ``scripts/filter_embeddings.py`` writes beside the caches it builds.
CACHE_METADATA_NAME = "metadata.json"


class EmbeddingProvenanceUnknown(LookupError):
    """The source embedding that built a loaded cache cannot be established."""


def _find_artifacts_manifest(cache_path: Path) -> Optional[Path]:
    """Nearest ``kg_artifacts_manifest.json`` in an ancestor of ``cache_path``."""
    seen: set[Path] = set()
    for start in (cache_path.absolute(), cache_path.resolve()):
        for parent in start.parents:
            if parent in seen:
                continue
            seen.add(parent)
            candidate = parent / ARTIFACTS_MANIFEST_NAME
            if candidate.is_file():
                return candidate
    return None


def _pinned_sha256(manifest: Dict[str, Any], source_file: str) -> Tuple[Optional[str], Optional[str]]:
    """Look up ``source_file``'s pin: exact manifest key first, then a unique file name.

    Returns ``(sha256, manifest_key)``, or ``(None, None)`` when there is no pin or the
    file name is ambiguous (two pins of the same name with different digests).
    """
    checksums = manifest.get("checksums", {})
    if not isinstance(checksums, dict):
        return None, None
    entry = checksums.get(source_file)
    if isinstance(entry, dict) and entry.get("sha256"):
        return str(entry["sha256"]), source_file
    name = Path(source_file).name
    matches = {
        str(value["sha256"]): key
        for key, value in checksums.items()
        if Path(key).name == name and isinstance(value, dict) and value.get("sha256")
    }
    if len(matches) == 1:
        sha, key = next(iter(matches.items()))
        return sha, key
    return None, None


def _manifest_key(path: Path, manifest_path: Path) -> Optional[str]:
    """``path`` as a POSIX key relative to the manifest's directory, if it lies beneath it."""
    root = manifest_path.parent
    for candidate, base in ((path.absolute(), root.absolute()), (path.resolve(), root.resolve())):
        try:
            return candidate.relative_to(base).as_posix()
        except ValueError:
            continue
    return None


# A content observation can be reused only while the file's identity is unchanged.
# ctime and inode also detect same-size rewrites with restored mtime and replacement.
CacheFingerprint = Tuple[int, int, int, int, int, int]


def _cache_fingerprint(stat: os.stat_result) -> CacheFingerprint:
    return (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns,
            stat.st_dev, stat.st_ino, stat.st_mode)


@lru_cache(maxsize=128)
def _memoized_cache_sha256(path: Path, fingerprint: CacheFingerprint) -> str:
    """Stream a stable cache once per observed file identity, within this process."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        if _cache_fingerprint(os.fstat(stream.fileno())) != fingerprint:
            raise OSError("cache changed before its content hash was read")
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        if _cache_fingerprint(os.fstat(stream.fileno())) != fingerprint:
            raise OSError("cache changed while its content hash was read")
    if _cache_fingerprint(path.stat()) != fingerprint:
        raise OSError("cache was replaced while its content hash was read")
    return digest.hexdigest()


def resolve_cache_source_provenance(
    cache_path: Path,
    cache_node_count: int,
    loaded_node_count: int,
    artifacts_manifest_path: Optional[Path] = None,
    loaded_cache_stat: Optional[os.stat_result] = None,
) -> Dict[str, Any]:
    """Record the observed cache identity and which pinned source embedding built it.

    ``cache_sha256`` hashes the cache bytes, separately from any expected manifest pin.
    Hashes are streamed and memoized by resolved path and filesystem identity (#1170).
    ``loaded_cache_stat`` binds the observation to the file opened by the loader; a
    change during loading or hashing leaves the digest unknown and reports degradation.
    This is a filesystem observation, not a lock against concurrent writers.

    Source resolution, in order:

    1. The cache's sibling ``metadata.json`` (written by ``scripts/filter_embeddings.py``)
       names ``source_file``; that source's SHA-256 is its pin in
       ``kg_artifacts_manifest.json``. ``status`` is ``"resolved"``. The small metadata
       file is hashed and checked against its own pin when it has one (#1169).
    2. With no ``metadata.json``, the cache's own path is looked up in the manifest
       (exact key relative to the manifest's directory, size and SHA-256 must match).
       A match is ``"resolved_by_cache_pin"`` and is not a
       degraded load (#1167, #1168). The source is resolved only when the pin entry
       carries a structured ``source_file``.

    Anything that cannot be established is ``"unknown"`` with reasons; it and any
    integrity mismatch are reported via :func:`report_degraded_operation`, which raises
    only in strict mode (``MGA_STRICT_FAILURES=1``). Multi-GB sources are never hashed.
    """
    cache_path = Path(cache_path)
    metadata_path = cache_path.parent / CACHE_METADATA_NAME
    manifest_path = (
        Path(artifacts_manifest_path)
        if artifacts_manifest_path is not None
        else _find_artifacts_manifest(cache_path)
    )
    cache_stat = loaded_cache_stat if loaded_cache_stat is not None else cache_path.stat()
    cache_size = cache_stat.st_size
    record: Dict[str, Any] = {
        "cache_path": str(cache_path.resolve()),
        "cache_size_bytes": cache_size,
        "cache_mtime_ns": cache_stat.st_mtime_ns,
        "cache_sha256": None,
        "cache_pin_match": None,
        "cache_node_count": int(cache_node_count),
        "loaded_node_count": int(loaded_node_count),
        "metadata_path": None,
        "metadata_sha256": None,
        "metadata_pin_match": None,
        "metadata_node_count": None,
        "cache_pin_sha256": None,
        "cache_pin_key": None,
        "cache_pin_note": None,
        "source_file": None,
        "source_sha256": None,
        "source_pin_key": None,
        "artifacts_manifest_path": None,
        "status": "unknown",
        "unknown_reasons": [],
        "integrity_issues": [],
        "degraded_operations": [],
    }
    problems: List[BaseException] = []

    def unknown(reason: str, error: BaseException) -> None:
        record["unknown_reasons"].append(reason)
        problems.append(error)

    try:
        fingerprint = _cache_fingerprint(cache_stat)
        resolved_cache = cache_path.resolve()
        if _cache_fingerprint(resolved_cache.stat()) != fingerprint:
            raise OSError("cache changed after its arrays were loaded")
        digest = _memoized_cache_sha256(resolved_cache, fingerprint)
        if _cache_fingerprint(cache_path.stat()) != fingerprint:
            raise OSError("cache changed before provenance was recorded")
        record["cache_sha256"] = digest
    except OSError as error:
        unknown(f"cache content identity unavailable: {error}", error)

    # The manifest is optional context: loaded once, its absence handled per use.
    manifest: Optional[Dict[str, Any]] = None
    manifest_error: Optional[BaseException] = None
    if manifest_path is not None and manifest_path.is_file():
        record["artifacts_manifest_path"] = str(manifest_path.resolve())
        try:
            loaded = json.loads(manifest_path.read_text())
            manifest = loaded if isinstance(loaded, dict) else {}
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            manifest_error = error
    checksums = manifest.get("checksums", {}) if manifest is not None else {}
    if not isinstance(checksums, dict):
        checksums = {}

    cache_key = _manifest_key(cache_path, manifest_path) if manifest_path else None
    cache_entry = checksums.get(cache_key) if cache_key else None
    if isinstance(cache_entry, dict) and cache_entry.get("sha256"):
        # Expected bytes stay distinct from the observed digest, even on mismatch.
        record["cache_pin_sha256"] = str(cache_entry["sha256"])
        record["cache_pin_key"] = cache_key
        record["cache_pin_note"] = cache_entry.get("note")
        if record["cache_sha256"] is not None:
            record["cache_pin_match"] = cache_entry["sha256"] == record["cache_sha256"]
            if not record["cache_pin_match"]:
                issue = (
                    f"cache sha256 {record['cache_sha256'][:12]}… "
                    f"does not match its pin {str(cache_entry['sha256'])[:12]}…"
                )
                record["integrity_issues"].append(issue)
                problems.append(EmbeddingProvenanceUnknown(issue))

    def manifest_unavailable(purpose: str) -> None:
        if manifest_error is not None:
            unknown(f"artifact manifest unreadable: {manifest_error}", manifest_error)
        else:
            unknown(
                f"no {ARTIFACTS_MANIFEST_NAME} to look up {purpose}",
                EmbeddingProvenanceUnknown(f"artifact manifest not found: {manifest_path}"),
            )

    def resolve_source(source_file: str) -> None:
        record["source_file"] = source_file
        if manifest is None:
            manifest_unavailable("the source pin")
            return
        sha, key = _pinned_sha256(manifest, source_file)
        if sha is None:
            unknown(
                f"no unique pin for {Path(source_file).name} in {ARTIFACTS_MANIFEST_NAME}",
                EmbeddingProvenanceUnknown(f"source not pinned: {source_file}"),
            )
        else:
            record["source_sha256"] = sha
            record["source_pin_key"] = key

    if metadata_path.is_file():
        record["metadata_path"] = str(metadata_path.resolve())
        try:
            raw = metadata_path.read_bytes()
            record["metadata_sha256"] = hashlib.sha256(raw).hexdigest()
            metadata = json.loads(raw)
            if not isinstance(metadata, dict):
                raise ValueError("cache metadata must be a JSON object")
        except (OSError, ValueError) as error:
            unknown(f"cache metadata unreadable: {error}", error)
            metadata = None

        # Verify the build record against its own pin, when it has one (#1169).
        if record["metadata_sha256"] is not None and manifest_path is not None:
            key = _manifest_key(metadata_path, manifest_path)
            entry = checksums.get(key) if key else None
            if isinstance(entry, dict) and entry.get("sha256"):
                record["metadata_pin_match"] = entry["sha256"] == record["metadata_sha256"]
                if not record["metadata_pin_match"]:
                    issue = (
                        f"{CACHE_METADATA_NAME} sha256 {record['metadata_sha256'][:12]}… "
                        f"does not match its pin {str(entry['sha256'])[:12]}…"
                    )
                    record["integrity_issues"].append(issue)
                    problems.append(EmbeddingProvenanceUnknown(issue))

        if metadata is not None:
            declared = metadata.get("source_file") if isinstance(metadata, dict) else None
            domains = metadata.get("domains", {}) if isinstance(metadata, dict) else {}
            described = [
                domain
                for domain in (domains.values() if isinstance(domains, dict) else [])
                if isinstance(domain, dict)
                and Path(str(domain.get("output_path", ""))).name == cache_path.name
            ]
            if described:
                record["metadata_node_count"] = described[0].get("node_count")
            if not declared:
                unknown(
                    "cache metadata names no source_file",
                    EmbeddingProvenanceUnknown(f"no source_file in {metadata_path}"),
                )
            elif not described:
                record["source_file"] = str(declared)
                unknown(
                    f"cache metadata does not describe {cache_path.name}",
                    EmbeddingProvenanceUnknown(
                        f"{metadata_path} lists no domain for {cache_path.name}"
                    ),
                )
            elif record["metadata_node_count"] != record["cache_node_count"]:
                record["source_file"] = str(declared)
                unknown(
                    "cache metadata node count "
                    f"{record['metadata_node_count']} != cache {record['cache_node_count']}"
                    "; metadata describes a different build",
                    EmbeddingProvenanceUnknown(
                        f"{metadata_path} node count disagrees with {cache_path.name}"
                    ),
                )
            else:
                resolve_source(str(declared))
        if not record["unknown_reasons"]:
            record["status"] = "resolved"
    else:
        # No build record: fall back to the cache's own pin (#1167).
        if manifest is None:
            unknown(
                f"no cache metadata at {metadata_path}",
                EmbeddingProvenanceUnknown(f"cache metadata not found: {metadata_path}"),
            )
            manifest_unavailable("a cache pin")
        else:
            key = _manifest_key(cache_path, manifest_path) if manifest_path else None
            entry = checksums.get(key) if key else None
            if not (isinstance(entry, dict) and entry.get("sha256")):
                unknown(
                    f"no cache metadata at {metadata_path} and no pin for the cache",
                    EmbeddingProvenanceUnknown(
                        f"cache metadata not found and cache not pinned: {cache_path}"
                    ),
                )
            elif entry.get("size_bytes") != cache_size:
                unknown(
                    f"cache pin size {entry.get('size_bytes')} != file size {cache_size}",
                    EmbeddingProvenanceUnknown(
                        f"cache {cache_path} does not match its pin {key} by size"
                    ),
                )
            elif record["cache_pin_match"] is not True:
                unknown(
                    "cache content does not match its pin or could not be established",
                    EmbeddingProvenanceUnknown(f"cache content is not verified: {cache_path}"),
                )
            else:
                record["status"] = "resolved_by_cache_pin"
                source = entry.get("source_file")
                if isinstance(source, str) and source:
                    resolve_source(source)
                    if record["unknown_reasons"]:
                        record["status"] = "unknown"

    if problems:
        failure = report_degraded_operation(
            "embedding_index.source_provenance",
            problems[0],
            cache_path=record["cache_path"],
            unknown_reasons=list(record["unknown_reasons"]),
            integrity_issues=list(record["integrity_issues"]),
        )
        record["degraded_operations"].append(failure.as_dict())
    return record


class EmbeddingIndex:
    """
    Fast embedding similarity search using FAISS.

    Supports:
    - k-nearest neighbor search
    - Analogy computation (A:B :: C:X)
    - Batch processing
    - Filtered search by node type

    Examples:
        >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
        >>> index.load_filtered_embeddings()
        >>> results = index.find_similar("CHEBI:citrate", top_k=5)
        >>> [(node_id, score) for node_id, score in results[:3]]  # doctest: +SKIP
        [('CHEBI:citrate', 1.0), ('CHEBI:isocitrate', 0.92), ('CHEBI:malate', 0.89)]

        >>> # Analogy: citrate:iron :: EDTA:?
        >>> results = index.compute_analogy(
        ...     "CHEBI:citrate", "CHEBI:iron", "CHEBI:EDTA", top_k=5
        ... )  # doctest: +SKIP
    """

    def __init__(
        self,
        embedding_path: Path,
        cache_dir: Optional[Path] = None,
        similarity_metric: str = "cosine",
        use_faiss: bool = True,
        artifacts_manifest_path: Optional[Path] = None,
    ):
        """
        Initialize embedding index.

        Args:
            embedding_path: Path to .npz file with embeddings and node_ids
            cache_dir: Optional cache directory (not currently used)
            similarity_metric: Similarity metric to use (only "cosine" supported)
            use_faiss: Whether to use FAISS (will fall back to numpy if unavailable)
            artifacts_manifest_path: ``kg_artifacts_manifest.json`` used to look up the
                source embedding's pinned SHA-256. Default: nearest one in an ancestor
                directory of ``embedding_path``.
        """
        if similarity_metric != "cosine":
            raise ValueError(
                f"Only 'cosine' similarity is supported, got '{similarity_metric}'"
            )

        self.embedding_path = Path(embedding_path)
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.similarity_metric = similarity_metric
        self.use_faiss = use_faiss and FAISS_AVAILABLE

        # Lazy-loaded attributes
        self.embeddings: Any = None
        self.node_ids: Any = None
        self.index: Any = None  # Can be faiss.Index or None
        self._node_id_to_idx: Optional[Dict[str, int]] = None
        self._normalized_embeddings: Any = None
        self.artifacts_manifest_path = (
            Path(artifacts_manifest_path) if artifacts_manifest_path else None
        )
        #: Which source embedding built the loaded cache; set by
        #: :meth:`load_filtered_embeddings` (see :func:`resolve_cache_source_provenance`).
        self.source_provenance: Optional[Dict[str, Any]] = None

    def load_filtered_embeddings(
        self,
        node_types: Optional[List[str]] = None,
        node_ids: Optional[List[str]] = None
    ) -> None:
        """
        Load embeddings from .npz file.

        Args:
            node_types: Optional list of prefixes to filter by (e.g., ["CHEBI:", "NCBITaxon:"])
            node_ids: Optional list of specific node IDs to load

        Raises:
            FileNotFoundError: If embedding file does not exist
            ValueError: If .npz file is missing required keys
        """
        if not self.embedding_path.exists():
            raise FileNotFoundError(
                f"Embedding file not found: {self.embedding_path}"
            )

        # Load from .npz; close the archive once both arrays are materialized.
        with self.embedding_path.open("rb") as cache_stream:
            loaded_cache_stat = os.fstat(cache_stream.fileno())
            with np.load(cache_stream) as data:
                if "embeddings" not in data or "node_ids" not in data:
                    raise ValueError(
                        f"Invalid .npz file: must contain 'embeddings' and 'node_ids' keys. "
                        f"Found keys: {list(data.keys())}"
                    )

                embeddings = data["embeddings"]
                node_ids_array = data["node_ids"]
        cache_node_count = len(node_ids_array)

        # Apply filters if specified
        if node_types is not None or node_ids is not None:
            mask = np.ones(len(node_ids_array), dtype=bool)

            if node_types:
                # Filter by prefix
                type_mask = np.zeros(len(node_ids_array), dtype=bool)
                for prefix in node_types:
                    type_mask |= np.char.startswith(node_ids_array.astype(str), prefix)
                mask &= type_mask

            if node_ids:
                # Filter by specific IDs
                id_set = set(node_ids)
                id_mask = np.array([nid in id_set for nid in node_ids_array])
                mask &= id_mask

            embeddings = embeddings[mask]
            node_ids_array = node_ids_array[mask]

        # Store
        self.embeddings = embeddings.astype(np.float32)
        self.node_ids = node_ids_array

        # Build node_id -> index mapping
        self._node_id_to_idx = {
            node_id: idx for idx, node_id in enumerate(self.node_ids)
        }

        # Build FAISS index
        self._build_index()

        self.source_provenance = resolve_cache_source_provenance(
            self.embedding_path,
            cache_node_count=cache_node_count,
            loaded_node_count=len(self.node_ids),
            artifacts_manifest_path=self.artifacts_manifest_path,
            loaded_cache_stat=loaded_cache_stat,
        )

    def _build_index(self) -> None:
        """Build FAISS index or prepare numpy arrays for search."""
        if self.embeddings is None:
            raise ValueError("Embeddings not loaded. Call load_filtered_embeddings() first.")

        # Normalize embeddings to unit length (for cosine similarity)
        norms = np.linalg.norm(self.embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1  # Avoid division by zero
        self._normalized_embeddings = self.embeddings / norms

        if self.use_faiss and FAISS_AVAILABLE:
            # Use FAISS for fast search
            dimension = self.embeddings.shape[1]
            self.index = faiss.IndexFlatIP(dimension)
            self.index.add(self._normalized_embeddings)
        else:
            # Use numpy-based search (slower but no dependencies)
            self.index = None

    def _search_numpy(
        self,
        query_vector: np.ndarray,
        top_k: int
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Numpy-based similarity search (fallback when FAISS unavailable).

        Args:
            query_vector: Normalized query vector (1, dims)
            top_k: Number of results

        Returns:
            Tuple of (scores, indices) arrays
        """
        # Compute cosine similarities (dot product with normalized vectors)
        similarities = np.dot(self._normalized_embeddings, query_vector.T).flatten()

        # Get top-k indices
        if top_k >= len(similarities):
            indices = np.argsort(-similarities)
            scores = similarities[indices]
        else:
            # Use argpartition for efficiency
            top_k_indices = np.argpartition(-similarities, top_k)[:top_k]
            indices = top_k_indices[np.argsort(-similarities[top_k_indices])]
            scores = similarities[indices]

        return scores.reshape(1, -1), indices.reshape(1, -1)

    def find_similar(
        self,
        query_node: str,
        top_k: int = 10,
        filter_types: Optional[List[str]] = None
    ) -> List[Tuple[str, float]]:
        """
        Find k most similar nodes to query node.

        Args:
            query_node: Node ID to query
            top_k: Number of results to return
            filter_types: Optional node type prefixes to filter results

        Returns:
            List of (node_id, similarity_score) tuples, sorted by score descending

        Raises:
            ValueError: If query_node not found in index

        Examples:
            >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
            >>> index.load_filtered_embeddings()
            >>> results = index.find_similar("CHEBI:citrate", top_k=5)  # doctest: +SKIP
        """
        if self._normalized_embeddings is None:
            raise ValueError("Index not built. Call load_filtered_embeddings() first.")

        # Get query embedding
        query_embedding = self.get_node_embedding(query_node)

        # Normalize
        query_embedding = query_embedding / np.linalg.norm(query_embedding)
        query_embedding = query_embedding.reshape(1, -1)

        # Search using FAISS or numpy
        if self.index is not None:
            scores, indices = self.index.search(query_embedding, top_k)
        else:
            scores, indices = self._search_numpy(query_embedding, top_k)

        # Convert to node IDs
        results = []
        for idx, score in zip(indices[0], scores[0]):
            node_id = self.index_to_node_id(int(idx))

            # Apply filter if specified
            if filter_types:
                if not any(node_id.startswith(prefix) for prefix in filter_types):
                    continue

            results.append((node_id, float(score)))

        # If filtering reduced results, get more
        if filter_types and len(results) < top_k:
            # Search with larger k and filter again
            extended_k = min(top_k * 3, len(self.node_ids))

            if self.index is not None:
                scores, indices = self.index.search(query_embedding, extended_k)
            else:
                scores, indices = self._search_numpy(query_embedding, extended_k)

            results = []
            for idx, score in zip(indices[0], scores[0]):
                node_id = self.index_to_node_id(int(idx))

                if any(node_id.startswith(prefix) for prefix in filter_types):
                    results.append((node_id, float(score)))

                if len(results) >= top_k:
                    break

        return results[:top_k]

    def compute_analogy(
        self,
        source_a: str,
        source_b: str,
        query_a: str,
        top_k: int = 10,
        filter_types: Optional[List[str]] = None
    ) -> List[Tuple[str, float]]:
        """
        Compute analogy: A:B :: C:X (find X).

        Uses vector arithmetic: X ≈ B - A + C

        Args:
            source_a: First element of source pair (A)
            source_b: Second element of source pair (B)
            query_a: Query element (C)
            top_k: Number of results to return
            filter_types: Optional node type prefixes to filter results

        Returns:
            List of (node_id, similarity_score) tuples for X candidates

        Raises:
            ValueError: If any node not found in index

        Examples:
            >>> # Citrate:Iron :: EDTA:?
            >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
            >>> index.load_filtered_embeddings()
            >>> results = index.compute_analogy(
            ...     "CHEBI:citrate", "CHEBI:iron", "CHEBI:EDTA", top_k=5
            ... )  # doctest: +SKIP
        """
        if self._normalized_embeddings is None:
            raise ValueError("Index not built. Call load_filtered_embeddings() first.")

        # Get embeddings
        emb_a = self.get_node_embedding(source_a)
        emb_b = self.get_node_embedding(source_b)
        emb_c = self.get_node_embedding(query_a)

        # Compute target: X = B - A + C
        vec_relation = emb_b - emb_a
        vec_target = emb_c + vec_relation

        # Normalize
        vec_target = vec_target / np.linalg.norm(vec_target)
        vec_target = vec_target.reshape(1, -1)

        # Search for nearest neighbors
        # Request more results to account for filtering out source nodes
        search_k = top_k + 10

        if self.index is not None:
            scores, indices = self.index.search(vec_target, search_k)
        else:
            scores, indices = self._search_numpy(vec_target, search_k)

        # Convert to node IDs and filter out source nodes
        exclude_nodes = {source_a, source_b, query_a}
        results = []

        for idx, score in zip(indices[0], scores[0]):
            node_id = self.index_to_node_id(int(idx))

            # Skip source nodes
            if node_id in exclude_nodes:
                continue

            # Apply type filter if specified
            if filter_types:
                if not any(node_id.startswith(prefix) for prefix in filter_types):
                    continue

            results.append((node_id, float(score)))

            if len(results) >= top_k:
                break

        return results[:top_k]

    def batch_similarity(
        self,
        query_nodes: List[str],
        top_k: int = 10,
        filter_types: Optional[List[str]] = None
    ) -> Dict[str, List[Tuple[str, float]]]:
        """
        Batch similarity search for multiple query nodes.

        Args:
            query_nodes: List of node IDs to query
            top_k: Number of results per query
            filter_types: Optional node type prefixes to filter results

        Returns:
            Dictionary mapping query node ID to list of (node_id, score) tuples

        Examples:
            >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
            >>> index.load_filtered_embeddings()
            >>> results = index.batch_similarity(
            ...     ["CHEBI:citrate", "CHEBI:malate"], top_k=5
            ... )  # doctest: +SKIP
        """
        if self._normalized_embeddings is None:
            raise ValueError("Index not built. Call load_filtered_embeddings() first.")

        # Get all query embeddings
        query_embeddings = np.array([
            self.get_node_embedding(node) for node in query_nodes
        ])

        # Normalize
        norms = np.linalg.norm(query_embeddings, axis=1, keepdims=True)
        query_embeddings = query_embeddings / norms

        # Batch search
        if self.index is not None:
            scores, indices = self.index.search(query_embeddings, top_k)
        else:
            # Numpy batch search
            similarities = np.dot(self._normalized_embeddings, query_embeddings.T).T
            if top_k >= similarities.shape[1]:
                indices = np.argsort(-similarities, axis=1)
                scores = np.take_along_axis(similarities, indices, axis=1)
            else:
                # Use argpartition for each query
                indices_list = []
                scores_list = []
                for sim_row in similarities:
                    top_k_idx = np.argpartition(-sim_row, top_k)[:top_k]
                    sorted_idx = top_k_idx[np.argsort(-sim_row[top_k_idx])]
                    indices_list.append(sorted_idx)
                    scores_list.append(sim_row[sorted_idx])
                indices = np.array(indices_list)
                scores = np.array(scores_list)

        # Convert to dictionary of results
        results = {}
        for i, query_node in enumerate(query_nodes):
            node_results = []
            for idx, score in zip(indices[i], scores[i]):
                node_id = self.index_to_node_id(int(idx))

                # Apply filter if specified
                if filter_types:
                    if not any(node_id.startswith(prefix) for prefix in filter_types):
                        continue

                node_results.append((node_id, float(score)))

            results[query_node] = node_results[:top_k]

        return results

    def get_node_embedding(self, node_id: str) -> np.ndarray:
        """
        Get embedding vector for a node.

        Args:
            node_id: Node ID to retrieve

        Returns:
            Embedding vector (512-dimensional)

        Raises:
            ValueError: If node not found in index
        """
        idx = self.node_id_to_index(node_id)
        return self.embeddings[idx]

    def node_id_to_index(self, node_id: str) -> int:
        """
        Map node ID to array index.

        Args:
            node_id: Node ID

        Returns:
            Integer index in embeddings array

        Raises:
            ValueError: If node not found
        """
        if self._node_id_to_idx is None:
            raise ValueError("Node ID mapping not initialized. Load embeddings first.")

        if node_id not in self._node_id_to_idx:
            raise ValueError(f"Node ID '{node_id}' not found in index")

        return self._node_id_to_idx[node_id]

    def index_to_node_id(self, idx: int) -> str:
        """
        Map array index to node ID.

        Args:
            idx: Integer index

        Returns:
            Node ID string

        Raises:
            IndexError: If index out of bounds
        """
        if self.node_ids is None:
            raise ValueError("Node IDs not loaded. Load embeddings first.")

        if idx < 0 or idx >= len(self.node_ids):
            raise IndexError(f"Index {idx} out of bounds for {len(self.node_ids)} nodes")

        return str(self.node_ids[idx])

    def __len__(self) -> int:
        """Return number of indexed nodes."""
        if self.node_ids is None:
            return 0
        return len(self.node_ids)

    def __repr__(self) -> str:
        """String representation."""
        if self.embeddings is None:
            return f"EmbeddingIndex(unloaded, path={self.embedding_path})"
        return (
            f"EmbeddingIndex(nodes={len(self)}, "
            f"dims={self.embeddings.shape[1]}, "
            f"metric={self.similarity_metric})"
        )
