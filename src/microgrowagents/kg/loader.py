"""KG (Knowledge Graph) data loader for KG-Microbe.

Loads 1.5M nodes and 5.1M edges from merged-kg_nodes.tsv and merged-kg_edges.tsv
into DuckDB tables for efficient querying and graph analysis.

Key features:
- Batch loading (50k nodes, 100k edges per batch)
- Materialized hierarchies (transitive closure of biolink:subclass_of)
- Predicate index (edge type statistics)
- Efficient INSERT OR IGNORE for idempotent loading
"""

from pathlib import Path

from typing import Any

import duckdb
import pandas as pd


class KGLoader:
    """Load KG-Microbe data into DuckDB.

    Examples:
        >>> loader = KGLoader("data/processed/microgrow.duckdb")  # doctest: +SKIP
        >>> loader.load_kg_microbe(  # doctest: +SKIP
        ...     nodes_file="data/raw/kg_microbe_core/merged-kg_nodes.tsv",  # doctest: +SKIP
        ...     edges_file="data/raw/kg_microbe_core/merged-kg_edges.tsv"  # doctest: +SKIP
        ... )  # doctest: +SKIP
        >>> loader.close()  # doctest: +SKIP
    """

    def __init__(self, db_path: Path):
        """
        Initialize KG loader.

        Args:
            db_path: Path to DuckDB database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn: Any = duckdb.connect(str(db_path))
        # Standalone use must not depend on DataLoader having run first
        # (#437 F6): create_schema is IF NOT EXISTS throughout, so this is a
        # no-op on an already-built DB and table creation on a fresh one.
        from microgrowagents.database.schema import create_schema

        create_schema(self.conn)

    def load_kg_microbe(
        self,
        nodes_file: Path,
        edges_file: Path,
        build_hierarchies: bool = True,
    ) -> None:
        """
        Load KG-Microbe data: nodes, edges, hierarchies, predicate index.

        Process:
        1. Load nodes in 50k batches
        2. Load edges in 100k batches
        3. Build materialized hierarchy table (recursive CTE, max 10 hops)
        4. Build predicate statistics index

        Args:
            nodes_file: Path to merged-kg_nodes.tsv
            edges_file: Path to merged-kg_edges.tsv
            build_hierarchies: Whether to build materialized hierarchies (default: True)
        """
        print("Loading KG-Microbe data...")

        # Load nodes
        if nodes_file.exists():
            self._load_nodes(nodes_file)
        else:
            print(f"  ⚠️  Nodes file not found: {nodes_file}")

        # Load edges
        if edges_file.exists():
            self._load_edges(edges_file)
        else:
            print(f"  ⚠️  Edges file not found: {edges_file}")

        # Build hierarchies
        if build_hierarchies:
            self._build_hierarchies()

        # Build predicate index
        self._build_predicate_index()

        print("✓ KG-Microbe data loaded successfully")

    @staticmethod
    def _conform_chunk(chunk, required, optional, label):
        """Validate REQUIRED columns loudly; fill absent OPTIONAL ones with NULL (#232).

        The insert below selects a fixed column list from the chunk DataFrame, and
        DuckDB Binder-fails on any name the file does not carry. That error hid 40
        agent tests (their fixture writes a minimal 3-column TSV) — and would have hit
        the REAL merged-kg_nodes.tsv too, whose current export has `same_as` but no
        `iri`. A loader must not depend on the optional tail of an export format:
        extras are ignored, absences become NULL, and a missing required column is a
        ValueError naming it rather than a Binder Error naming nothing useful.
        """
        missing_required = [c for c in required if c not in chunk.columns]
        if missing_required:
            raise ValueError(
                f"{label}: required column(s) {missing_required} absent — this does "
                f"not look like a KG-Microbe {label} export (columns: "
                f"{list(chunk.columns)})"
            )
        for col in optional:
            if col not in chunk.columns:
                chunk[col] = None
        return chunk

    def _load_nodes(self, nodes_file: Path) -> None:
        """
        Load KG nodes from TSV file in batches.

        Loads nodes in chunks of 50,000 to handle large files efficiently.
        Uses INSERT OR IGNORE for idempotent loading.

        Args:
            nodes_file: Path to merged-kg_nodes.tsv
        """
        if not nodes_file.exists():
            print(f"  ⚠️  Nodes file not found: {nodes_file}")
            return

        print(f"  Loading nodes from {nodes_file.name}...")

        # Read TSV in chunks
        chunk_size = 50000
        chunks_loaded = 0

        # lineterminator='\n' + header/value normalization (#232, corrected per
        # file by #379): the real NODES export is CRLF THROUGHOUT (1.51M lines,
        # zero bare CR), so with '\n' as the terminator every last-column value
        # carries a trailing \r — scrubbed below, restoring empty->NULL.
        with pd.read_csv(
            nodes_file,
            sep="\t",
            chunksize=chunk_size,
            low_memory=False,
            lineterminator="\n",
        ) as chunks:
            for chunk in chunks:
                chunk.columns = [str(c).strip() for c in chunk.columns]
                # The nodes export is CRLF THROUGHOUT, so with lineterminator='\n' every
                # last-column value carries a trailing \r (and an empty last field becomes
                # "\r", not NaN). Scrub the artifact and restore empty->NULL semantics.
                _last = chunk.columns[-1]
                if chunk[_last].dtype == object:
                    _scrubbed = chunk[_last].str.rstrip("\r")
                    chunk[_last] = _scrubbed.mask(_scrubbed == "", None)
                # Clean up the data
                # Replace NaN with None for proper NULL handling
                chunk = chunk.where(pd.notnull(chunk), None)
                chunk = self._conform_chunk(
                    chunk,
                    required=("id", "category", "name"),
                    optional=(
                        "description",
                        "xref",
                        "synonym",
                        "iri",
                        "provided_by",
                        "deprecated",
                        "subsets",
                    ),
                    label="nodes",
                )

                # Insert batch using DuckDB's DataFrame support
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO kg_nodes (
                        id, category, name, description, xref, synonym,
                        iri, provided_by, deprecated, subsets
                    )
                    SELECT
                        id, category, name, description, xref, synonym,
                        iri, provided_by, deprecated, subsets
                    FROM chunk
                    """
                )

                chunks_loaded += 1

        # Get total count
        total_nodes = self.conn.execute("SELECT COUNT(*) FROM kg_nodes").fetchone()[0]
        print(f"    ✓ Loaded {total_nodes:,} nodes ({chunks_loaded} batches)")

    def _load_edges(self, edges_file: Path) -> None:
        """
        Load KG edges from TSV file in batches.

        Loads edges in chunks of 100,000 to handle large files efficiently.
        Uses INSERT OR IGNORE for idempotent loading.

        Args:
            edges_file: Path to merged-kg_edges.tsv
        """
        if not edges_file.exists():
            print(f"  ⚠️  Edges file not found: {edges_file}")
            return

        print(f"  Loading edges from {edges_file.name}...")

        # Read TSV in chunks (larger for edges as they're smaller)
        chunk_size = 100000
        chunks_loaded = 0

        # lineterminator='\n' + header normalization (#232, corrected per file by
        # #379): the real EDGES export has bare-\n line ends with a lone \r in the
        # MIDDLE of its header (byte 58, `agent_type\r\tknowledge_level`) plus
        # 190,506 mid-line CRs confined to the non-inserted agent_type field.
        # Under pandas' default universal newlines the header \r reads as a line
        # break and the whole file dies with 'Expected 7 fields...' — the #232
        # error. NOTE the header .strip() below merges 'agent_type' and
        # 'agent_type\r' into duplicate names; harmless while neither is
        # inserted, recorded as #380(c).
        for chunk in pd.read_csv(
            edges_file, sep="\t", chunksize=chunk_size, low_memory=False,
            lineterminator="\n"
        ):
            chunk.columns = [str(c).strip() for c in chunk.columns]
            # The nodes export is CRLF THROUGHOUT, so with lineterminator='\n' every
            # last-column value carries a trailing \r (and an empty last field becomes
            # "\r", not NaN). Scrub the artifact and restore empty->NULL semantics.
            _last = chunk.columns[-1]
            if chunk[_last].dtype == object:
                _scrubbed = chunk[_last].str.rstrip("\r")
                chunk[_last] = _scrubbed.mask(_scrubbed == "", None)
            # Clean up the data
            chunk = chunk.where(pd.notnull(chunk), None)
            chunk = self._conform_chunk(
                chunk,
                required=("subject", "predicate", "object"),
                optional=("id", "relation", "knowledge_source",
                          "primary_knowledge_source"),
                label="edges",
            )
            # kg_edges.id is a NOT NULL PRIMARY KEY: a NULL id raises
            # ConstraintException and ABORTS the load mid-stream (INSERT OR IGNORE
            # suppresses only conflicts, never NOT NULL — #380 corrected an earlier
            # 'silently dropped' claim here). Synthesize a deterministic id from the
            # triple for every id-less ROW (fillna, not an all-or-nothing gate: the
            # per-chunk .all() gate let a file whose ids stop mid-export load its
            # early chunks and then abort, leaving a partial database). Exact
            # duplicate triples then dedupe, which is the honest reading of an
            # export that gives no way to tell its duplicates apart (#232).
            if chunk["id"].isna().any():
                chunk["id"] = chunk["id"].fillna(
                    chunk["subject"].astype(str) + "|"
                    + chunk["predicate"].astype(str) + "|"
                    + chunk["object"].astype(str)
                )

            # Insert batch
            self.conn.execute(
                """
                INSERT OR IGNORE INTO kg_edges (
                    id, subject, predicate, object, relation,
                    knowledge_source, primary_knowledge_source
                )
                SELECT
                    id, subject, predicate, object, relation,
                    knowledge_source, primary_knowledge_source
                FROM chunk
                """
            )

            chunks_loaded += 1

        # Get total count
        total_edges = self.conn.execute("SELECT COUNT(*) FROM kg_edges").fetchone()[0]
        print(f"    ✓ Loaded {total_edges:,} edges ({chunks_loaded} batches)")

    def _build_hierarchies(self) -> None:
        """
        Build materialized hierarchy table via transitive closure.

        Computes all ancestor-descendant pairs from biolink:subclass_of edges
        using a recursive CTE limited to 10 hops.

        Creates entries in kg_hierarchies with:
        - ancestor_id, descendant_id (primary key)
        - path_length (number of hops)
        - path (pipe-separated path of node IDs)

        This enables fast "find all ancestors" queries without graph traversal.
        """
        print("  Building materialized hierarchies (recursive CTE)...")

        # Clear existing hierarchies
        self.conn.execute("DELETE FROM kg_hierarchies")

        # Build transitive closure using recursive CTE
        # Limited to 10 hops to prevent infinite loops
        self.conn.execute(
            """
            INSERT INTO kg_hierarchies (ancestor_id, descendant_id, path_length, path)
            WITH RECURSIVE hierarchy AS (
                -- Base case: direct parent-child relationships
                SELECT
                    object AS ancestor_id,
                    subject AS descendant_id,
                    1 AS path_length,
                    object || '|' || subject AS path
                FROM kg_edges
                WHERE predicate = 'biolink:subclass_of'

                UNION ALL

                -- Recursive case: extend paths
                SELECT
                    h.ancestor_id,
                    e.subject AS descendant_id,
                    h.path_length + 1 AS path_length,
                    h.path || '|' || e.subject AS path
                FROM hierarchy h
                JOIN kg_edges e ON e.object = h.descendant_id
                WHERE
                    e.predicate = 'biolink:subclass_of'
                    AND h.path_length < 10  -- Limit depth to 10 hops
            )
            -- ONE row per (ancestor, descendant) — the table's PRIMARY KEY. The
            -- closure legitimately reaches the same pair via multiple paths (any
            -- diamond in the ontology), and DISTINCT over all four columns kept
            -- those as separate rows, crashing the INSERT on the real graph
            -- (#232: duplicate key "CHEBI:48120, CHEBI:28748"). Keep the SHORTEST
            -- path, tie-broken lexically so the result is deterministic.
            SELECT ancestor_id, descendant_id, path_length, path
            FROM (
                SELECT ancestor_id, descendant_id, path_length, path,
                       ROW_NUMBER() OVER (
                           PARTITION BY ancestor_id, descendant_id
                           ORDER BY path_length, path
                       ) AS rn
                FROM hierarchy
            )
            WHERE rn = 1
            """
        )

        # Get count
        total_hierarchies = self.conn.execute(
            "SELECT COUNT(*) FROM kg_hierarchies"
        ).fetchone()[0]
        print(f"    ✓ Built {total_hierarchies:,} hierarchy relationships")

    def _build_predicate_index(self) -> None:
        """
        Build predicate statistics index.

        Aggregates edge counts by predicate type and stores in kg_predicate_index.
        This enables fast queries like "how many biolink:subclass_of edges exist?"

        Creates entries with:
        - predicate (primary key)
        - edge_count (number of edges with this predicate)
        - description, domain_category, range_category (optional metadata)
        """
        print("  Building predicate index...")

        # Clear existing index
        self.conn.execute("DELETE FROM kg_predicate_index")

        # Aggregate edge counts by predicate
        self.conn.execute(
            """
            INSERT INTO kg_predicate_index (predicate, edge_count)
            SELECT
                predicate,
                COUNT(*) AS edge_count
            FROM kg_edges
            GROUP BY predicate
            ORDER BY edge_count DESC
            """
        )

        # Get count
        total_predicates = self.conn.execute(
            "SELECT COUNT(*) FROM kg_predicate_index"
        ).fetchone()[0]
        print(f"    ✓ Indexed {total_predicates:,} unique predicates")

    def close(self) -> None:
        """Close database connection."""
        if self.conn:
            self.conn.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
