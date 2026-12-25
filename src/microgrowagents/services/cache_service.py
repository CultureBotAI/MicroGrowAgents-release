"""
Shared Cache Service for MicroGrowAgents.

Provides cross-agent caching for expensive operations:
- Genome annotations (used by 6+ agents)
- KG subgraphs (used by 4+ agents)
- Literature results (used by 3+ agents)
- Chemical properties (used by 5+ agents)

Target: 2-5× performance improvement through shared caching.

Design:
- SQLite backend for persistence
- LRU eviction policy
- Configurable TTL per cache type
- Thread-safe operations
- Transparent integration with agents

Author: MicroGrowAgents Team
Date: 2026-01-25
"""

import json
import logging
import sqlite3
import threading
from collections import OrderedDict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class CacheService:
    """
    Shared cache service for expensive operations across agents.

    This service provides a unified caching layer that multiple agents can share,
    avoiding redundant computations when the same data is needed by multiple agents.

    Cache Types:
    - **genome**: Genome annotations (GFF3 parsing, pathway analysis)
      - TTL: 24 hours (genomes don't change often)
      - Users: GenomeFunctionAgent, CofactorMediaAgent, GapMindAgent

    - **kg_subgraph**: KG-Microbe subgraph queries
      - TTL: 12 hours (KG updates infrequent)
      - Users: KGReasoningAgent, MediaMatchAgent, MediaFormulationAgent

    - **literature**: PubMed/literature search results
      - TTL: 7 days (literature changes slowly)
      - Users: LiteratureAgent, EvidenceRetrievalService

    - **chemistry**: Chemical property lookups (PubChem, ChEBI)
      - TTL: 30 days (chemical properties are constant)
      - Users: ChemistryAgent, GenMediaConcAgent

    Performance:
    - Cache hit: ~1ms (SQLite lookup)
    - Cache miss: Original operation time
    - Target hit rate: >80%

    Example:
        >>> cache = CacheService()
        >>> # Store genome annotation
        >>> cache.set("genome", "SAMN31331780", {"genes": 4500, "pathways": 120})
        >>> # Retrieve later
        >>> result = cache.get("genome", "SAMN31331780")
        >>> result["genes"]
        4500
    """

    # Default TTL (time-to-live) in seconds for each cache type
    DEFAULT_TTL = {
        "genome": 24 * 3600,      # 24 hours
        "kg_subgraph": 12 * 3600, # 12 hours
        "literature": 7 * 86400,  # 7 days
        "chemistry": 30 * 86400,  # 30 days
    }

    # Maximum cache size per type (LRU eviction)
    MAX_CACHE_SIZE = {
        "genome": 100,       # 100 genomes
        "kg_subgraph": 500,  # 500 subgraphs
        "literature": 1000,  # 1000 queries
        "chemistry": 2000,   # 2000 compounds
    }

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        enable_persistence: bool = True
    ):
        """
        Initialize cache service.

        Args:
            cache_dir: Directory for cache database (default: data/cache)
            enable_persistence: Use SQLite for persistence (default: True)
                If False, uses in-memory dict (faster but not persistent)
        """
        self.cache_dir = cache_dir or Path("data/cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.enable_persistence = enable_persistence

        # Thread lock for thread-safe operations
        self._lock = threading.RLock()

        # In-memory LRU cache (for speed)
        self._memory_cache: Dict[str, OrderedDict] = {
            "genome": OrderedDict(),
            "kg_subgraph": OrderedDict(),
            "literature": OrderedDict(),
            "chemistry": OrderedDict(),
        }

        # SQLite connection for persistence
        self._conn: Optional[sqlite3.Connection] = None
        if self.enable_persistence:
            self._init_db()

        # Statistics
        self.stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "evictions": 0,
        }

        logger.info(f"CacheService initialized (persistence={enable_persistence})")

    def _init_db(self) -> None:
        """Initialize SQLite database for persistent cache."""
        db_path = self.cache_dir / "cache.sqlite"
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)

        # Create cache table
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS cache (
                cache_type TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL,
                expires_at TIMESTAMP NOT NULL,
                PRIMARY KEY (cache_type, key)
            )
        """)

        # Create index for expiration cleanup
        self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_expires_at
            ON cache(expires_at)
        """)

        self._conn.commit()
        logger.debug(f"Cache database initialized at {db_path}")

    def get(
        self,
        cache_type: str,
        key: str,
        default: Any = None
    ) -> Optional[Any]:
        """
        Get value from cache.

        Args:
            cache_type: Type of cache (genome, kg_subgraph, literature, chemistry)
            key: Cache key (e.g., organism ID, query string)
            default: Default value if not found

        Returns:
            Cached value or default if not found/expired

        Example:
            >>> cache = CacheService()
            >>> cache.set("genome", "SAMN31331780", {"genes": 4500})
            >>> result = cache.get("genome", "SAMN31331780")
            >>> result["genes"]
            4500
        """
        with self._lock:
            # Check memory cache first (fastest)
            if key in self._memory_cache.get(cache_type, {}):
                value, expires_at = self._memory_cache[cache_type][key]

                # Check expiration
                if datetime.now() < expires_at:
                    # Move to end (LRU)
                    self._memory_cache[cache_type].move_to_end(key)
                    self.stats["hits"] += 1
                    logger.debug(f"Cache hit (memory): {cache_type}/{key}")
                    return value
                else:
                    # Expired - remove
                    del self._memory_cache[cache_type][key]
                    logger.debug(f"Cache expired (memory): {cache_type}/{key}")

            # Check persistent cache
            if self.enable_persistence and self._conn:
                result = self._conn.execute(
                    """
                    SELECT value, expires_at FROM cache
                    WHERE cache_type = ? AND key = ?
                    """,
                    (cache_type, key)
                ).fetchone()

                if result:
                    value_json, expires_at_str = result
                    expires_at = datetime.fromisoformat(expires_at_str)

                    # Check expiration
                    if datetime.now() < expires_at:
                        # Deserialize value
                        value = json.loads(value_json)

                        # Populate memory cache
                        self._add_to_memory_cache(cache_type, key, value, expires_at)

                        self.stats["hits"] += 1
                        logger.debug(f"Cache hit (persistent): {cache_type}/{key}")
                        return value
                    else:
                        # Expired - remove
                        self._conn.execute(
                            "DELETE FROM cache WHERE cache_type = ? AND key = ?",
                            (cache_type, key)
                        )
                        self._conn.commit()
                        logger.debug(f"Cache expired (persistent): {cache_type}/{key}")

            # Cache miss
            self.stats["misses"] += 1
            logger.debug(f"Cache miss: {cache_type}/{key}")
            return default

    def set(
        self,
        cache_type: str,
        key: str,
        value: Any,
        ttl: Optional[int] = None
    ) -> None:
        """
        Set value in cache.

        Args:
            cache_type: Type of cache (genome, kg_subgraph, literature, chemistry)
            key: Cache key
            value: Value to cache (must be JSON-serializable)
            ttl: Time-to-live in seconds (default: use DEFAULT_TTL for cache_type)

        Example:
            >>> cache = CacheService()
            >>> cache.set("genome", "SAMN31331780", {"genes": 4500, "pathways": 120})
            >>> # Custom TTL (1 hour)
            >>> cache.set("literature", "PQQ methylotroph", {"papers": [...]}, ttl=3600)
        """
        with self._lock:
            # Calculate expiration
            ttl = ttl or self.DEFAULT_TTL.get(cache_type, 3600)
            expires_at = datetime.now() + timedelta(seconds=ttl)

            # Add to memory cache
            self._add_to_memory_cache(cache_type, key, value, expires_at)

            # Add to persistent cache
            if self.enable_persistence and self._conn:
                value_json = json.dumps(value)
                created_at = datetime.now()

                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO cache
                    (cache_type, key, value, created_at, expires_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (cache_type, key, value_json, created_at, expires_at)
                )
                self._conn.commit()

            self.stats["sets"] += 1
            logger.debug(f"Cache set: {cache_type}/{key} (TTL={ttl}s)")

    def _add_to_memory_cache(
        self,
        cache_type: str,
        key: str,
        value: Any,
        expires_at: datetime
    ) -> None:
        """
        Add to memory cache with LRU eviction.

        Args:
            cache_type: Cache type
            key: Cache key
            value: Value to cache
            expires_at: Expiration datetime
        """
        # Ensure cache type exists
        if cache_type not in self._memory_cache:
            self._memory_cache[cache_type] = OrderedDict()

        # Add to cache
        self._memory_cache[cache_type][key] = (value, expires_at)
        self._memory_cache[cache_type].move_to_end(key)

        # LRU eviction if needed
        max_size = self.MAX_CACHE_SIZE.get(cache_type, 100)
        while len(self._memory_cache[cache_type]) > max_size:
            evicted_key, _ = self._memory_cache[cache_type].popitem(last=False)
            self.stats["evictions"] += 1
            logger.debug(f"Cache eviction (LRU): {cache_type}/{evicted_key}")

    def invalidate(self, cache_type: str, key: str) -> None:
        """
        Invalidate specific cache entry.

        Args:
            cache_type: Cache type
            key: Cache key to invalidate

        Example:
            >>> cache = CacheService()
            >>> cache.set("genome", "SAMN31331780", {"genes": 4500})
            >>> cache.invalidate("genome", "SAMN31331780")
            >>> cache.get("genome", "SAMN31331780")  # Returns None
        """
        with self._lock:
            # Remove from memory cache
            if key in self._memory_cache.get(cache_type, {}):
                del self._memory_cache[cache_type][key]
                logger.debug(f"Invalidated (memory): {cache_type}/{key}")

            # Remove from persistent cache
            if self.enable_persistence and self._conn:
                self._conn.execute(
                    "DELETE FROM cache WHERE cache_type = ? AND key = ?",
                    (cache_type, key)
                )
                self._conn.commit()
                logger.debug(f"Invalidated (persistent): {cache_type}/{key}")

    def clear(self, cache_type: Optional[str] = None) -> None:
        """
        Clear cache (all or specific type).

        Args:
            cache_type: Cache type to clear (if None, clears all)

        Example:
            >>> cache = CacheService()
            >>> cache.clear("genome")  # Clear only genome cache
            >>> cache.clear()  # Clear all caches
        """
        with self._lock:
            if cache_type:
                # Clear specific type
                if cache_type in self._memory_cache:
                    self._memory_cache[cache_type].clear()

                if self.enable_persistence and self._conn:
                    self._conn.execute(
                        "DELETE FROM cache WHERE cache_type = ?",
                        (cache_type,)
                    )
                    self._conn.commit()

                logger.info(f"Cache cleared: {cache_type}")
            else:
                # Clear all
                for ct in self._memory_cache:
                    self._memory_cache[ct].clear()

                if self.enable_persistence and self._conn:
                    self._conn.execute("DELETE FROM cache")
                    self._conn.commit()

                logger.info("All caches cleared")

    def cleanup_expired(self) -> int:
        """
        Remove expired entries from cache.

        Returns:
            Number of entries removed

        Example:
            >>> cache = CacheService()
            >>> removed = cache.cleanup_expired()
            >>> print(f"Removed {removed} expired entries")
        """
        with self._lock:
            removed = 0
            now = datetime.now()

            # Clean memory cache
            for cache_type in self._memory_cache:
                expired_keys = [
                    key for key, (value, expires_at) in self._memory_cache[cache_type].items()
                    if now >= expires_at
                ]
                for key in expired_keys:
                    del self._memory_cache[cache_type][key]
                    removed += 1

            # Clean persistent cache
            if self.enable_persistence and self._conn:
                cursor = self._conn.execute(
                    "DELETE FROM cache WHERE expires_at < ?",
                    (now,)
                )
                removed += cursor.rowcount
                self._conn.commit()

            if removed > 0:
                logger.info(f"Cleaned up {removed} expired cache entries")

            return removed

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dict with cache statistics including hit rate

        Example:
            >>> cache = CacheService()
            >>> stats = cache.get_stats()
            >>> print(f"Hit rate: {stats['hit_rate']:.1%}")
        """
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_rate = self.stats["hits"] / total_requests if total_requests > 0 else 0.0

        # Get memory cache sizes
        memory_sizes = {
            cache_type: len(cache)
            for cache_type, cache in self._memory_cache.items()
        }

        # Get persistent cache size
        persistent_size = 0
        if self.enable_persistence and self._conn:
            result = self._conn.execute("SELECT COUNT(*) FROM cache").fetchone()
            persistent_size = result[0] if result else 0

        return {
            "hits": self.stats["hits"],
            "misses": self.stats["misses"],
            "sets": self.stats["sets"],
            "evictions": self.stats["evictions"],
            "hit_rate": hit_rate,
            "memory_cache_sizes": memory_sizes,
            "persistent_cache_size": persistent_size,
            "total_memory_entries": sum(memory_sizes.values()),
        }

    def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None
            logger.info("Cache service closed")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


# Global cache instance (singleton pattern)
_global_cache: Optional[CacheService] = None
_cache_lock = threading.Lock()


def get_cache() -> CacheService:
    """
    Get global cache instance (singleton).

    Returns:
        Global CacheService instance

    Example:
        >>> cache = get_cache()
        >>> cache.set("genome", "SAMN31331780", {"genes": 4500})
        >>> # Later, from another agent:
        >>> cache = get_cache()  # Same instance
        >>> result = cache.get("genome", "SAMN31331780")
    """
    global _global_cache

    if _global_cache is None:
        with _cache_lock:
            if _global_cache is None:
                _global_cache = CacheService()

    return _global_cache
