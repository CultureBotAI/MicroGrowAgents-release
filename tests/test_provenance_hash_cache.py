"""describe_file caches the sha256 of large inputs by size+mtime (#561).

Large frozen inputs (the ~200 MB KG-snapshot node TSVs and DeepWalk embeddings) were
re-hashed on every provenance build. describe_file now caches the hash of files at or
above a threshold, keyed by (size, mtime), so a frozen input is hashed once. The cache
accelerates the BUILD only — verify-provenance re-hashes independently, so a stale entry
is caught there. (The 4.6 GB MediaDive DuckDB that first motivated this is no longer a
manifest entity as of #565; the cache still serves the remaining large inputs.)
"""

from __future__ import annotations

import json
from pathlib import Path

from microgrowagents.provenance.builder import runtime as builder

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_cache_returns_stored_hash_without_rehashing(tmp_path, monkeypatch):
    """A hit (same size AND mtime) must return the cached hash without re-reading."""
    monkeypatch.setattr(builder, "_HASH_CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(builder, "_hash_cache", None)
    f = tmp_path / "big.bin"
    f.write_bytes(b"AAAA")
    h1 = builder._cached_sha256(f, "big.bin", 4, 111)
    assert builder._HASH_CACHE_PATH.exists()
    # Mutate the content but call with the SAME (size, mtime): the cache is trusted,
    # so it returns h1 — proving it did not re-hash the changed bytes.
    f.write_bytes(b"BBBB")
    assert builder._cached_sha256(f, "big.bin", 4, 111) == h1


def test_cache_recomputes_when_mtime_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "_HASH_CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(builder, "_hash_cache", None)
    f = tmp_path / "big.bin"
    f.write_bytes(b"AAAA")
    h1 = builder._cached_sha256(f, "big.bin", 4, 111)
    f.write_bytes(b"BBBB")
    assert builder._cached_sha256(f, "big.bin", 4, 222) != h1  # changed mtime -> recompute


def test_describe_file_below_threshold_skips_the_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "_HASH_CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(builder, "_hash_cache", None)
    monkeypatch.setattr(builder, "REPO_ROOT", tmp_path)
    (tmp_path / "small.txt").write_text("hi")
    info = builder.describe_file("small.txt")
    assert info["availability"] == "IN_REPO" and info["sha256"]
    assert not (tmp_path / "cache.json").exists()  # small file: never cached


def test_describe_file_caches_at_or_above_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(builder, "_HASH_CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(builder, "_hash_cache", None)
    monkeypatch.setattr(builder, "_HASH_CACHE_MIN_BYTES", 1)  # force the cached path
    monkeypatch.setattr(builder, "REPO_ROOT", tmp_path)
    (tmp_path / "input.bin").write_bytes(b"data")
    info = builder.describe_file("input.bin")
    assert info["sha256"]
    cache = json.loads((tmp_path / "cache.json").read_text())
    assert "input.bin" in cache and cache["input.bin"]["sha256"] == info["sha256"]


def test_load_prunes_entries_for_missing_files(tmp_path, monkeypatch):
    """#564: a cached entry whose file is gone is dropped on load, not carried forever."""
    monkeypatch.setattr(builder, "_HASH_CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(builder, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(builder, "_hash_cache", None)
    (tmp_path / "here.bin").write_bytes(b"x")
    (tmp_path / "cache.json").write_text(
        json.dumps(
            {
                "here.bin": {"size_bytes": 1, "mtime_ns": 1, "sha256": "aa"},
                "gone.bin": {"size_bytes": 1, "mtime_ns": 1, "sha256": "bb"},
            }
        )
    )
    cache = builder._load_cache()
    assert "here.bin" in cache
    assert "gone.bin" not in cache


def test_write_is_atomic_and_leaves_no_temp(tmp_path, monkeypatch):
    """#564: persisting goes through temp + rename, leaving a valid file and no .tmp."""
    monkeypatch.setattr(builder, "_HASH_CACHE_PATH", tmp_path / "cache.json")
    monkeypatch.setattr(builder, "_hash_cache", {"a": {"size_bytes": 1, "mtime_ns": 1, "sha256": "aa"}})
    builder._write_cache()
    assert (tmp_path / "cache.json").exists()
    assert not (tmp_path / "cache.json.tmp").exists()
    assert json.loads((tmp_path / "cache.json").read_text())["a"]["sha256"] == "aa"
