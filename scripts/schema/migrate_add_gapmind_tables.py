#!/usr/bin/env python3
"""
Database migration: Add GapMind metabolic gap analysis tables.

This migration adds support for the GapMindAgent by creating tables
to store metabolic pathway gap analysis results from LBNL's GapMind tool.

Usage:
    uv run python scripts/schema/migrate_add_gapmind_tables.py

Tables added:
- gapmind_results: Pathway analysis results (amino acids, carbon sources)
- gapmind_pathway_steps: Individual pathway steps and gene candidates
"""

from pathlib import Path
from typing import Optional

import duckdb

# SQL for GapMind-related tables
GAPMIND_TABLES_SQL = """
-- ============================================================================
-- GapMind Metabolic Gap Analysis Tables
-- ============================================================================

-- GapMind Results: High-level pathway analysis results
CREATE TABLE IF NOT EXISTS gapmind_results (
    result_id VARCHAR PRIMARY KEY,          -- Unique result ID
    genome_id VARCHAR NOT NULL,             -- REFERENCES genome_metadata(genome_id)
    analysis_type VARCHAR NOT NULL,         -- "amino_acids" or "carbon_sources"
    pathway_name VARCHAR NOT NULL,          -- e.g., "L-arginine", "D-glucose"
    confidence_level VARCHAR,               -- "high", "medium", "low", "gap"
    num_steps_total INTEGER,                -- Total steps in pathway
    num_steps_complete INTEGER,             -- Steps with gene candidates
    completeness_score DOUBLE,              -- num_steps_complete / num_steps_total
    created_at TIMESTAMP DEFAULT NOW(),

    FOREIGN KEY (genome_id) REFERENCES genome_metadata(genome_id)
);

-- GapMind Pathway Steps: Individual steps within pathways
CREATE TABLE IF NOT EXISTS gapmind_pathway_steps (
    step_id VARCHAR PRIMARY KEY,            -- Unique step ID
    result_id VARCHAR NOT NULL,             -- REFERENCES gapmind_results(result_id)
    step_number INTEGER,                    -- Order in pathway
    step_name VARCHAR,                      -- e.g., "ArgA: N-acetylglutamate synthase"
    enzyme_name VARCHAR,                    -- Enzyme/protein name
    gene_candidate VARCHAR,                 -- Bakta gene ID (if found)
    identity_percent DOUBLE,                -- Sequence identity (%)
    coverage_percent DOUBLE,                -- Query coverage (%)
    confidence VARCHAR,                     -- "high", "medium", "low"
    is_gap BOOLEAN,                         -- Whether this step is a gap

    FOREIGN KEY (result_id) REFERENCES gapmind_results(result_id)
);

-- Indexes for GapMind tables
CREATE INDEX IF NOT EXISTS idx_gapmind_results_genome ON gapmind_results(genome_id);
CREATE INDEX IF NOT EXISTS idx_gapmind_results_type ON gapmind_results(analysis_type);
CREATE INDEX IF NOT EXISTS idx_gapmind_results_pathway ON gapmind_results(pathway_name);
CREATE INDEX IF NOT EXISTS idx_gapmind_results_confidence ON gapmind_results(confidence_level);
CREATE INDEX IF NOT EXISTS idx_gapmind_steps_result ON gapmind_pathway_steps(result_id);
CREATE INDEX IF NOT EXISTS idx_gapmind_steps_gap ON gapmind_pathway_steps(is_gap);
"""


def migrate_database(db_path: Optional[Path] = None) -> None:
    """
    Run migration to add GapMind tables.

    Args:
        db_path: Path to DuckDB database. If None, uses default location.

    Example:
        >>> from pathlib import Path
        >>> db_path = Path("data/processed/test.duckdb")
        >>> migrate_database(db_path)  # doctest: +SKIP
    """
    if db_path is None:
        db_path = Path("data/processed/microgrow.duckdb")

    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path}. "
            f"Please run initialization scripts first."
        )

    print(f"🔧 Migrating database: {db_path}")

    # Connect and run migration
    with duckdb.connect(str(db_path)) as conn:
        # Check if tables already exist
        tables_exist = conn.execute(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name IN ('gapmind_results', 'gapmind_pathway_steps')
            """
        ).fetchone()[0]

        if tables_exist > 0:
            print("⚠️  Warning: GapMind tables already exist. Skipping migration.")
            print("   To re-run migration, manually drop tables first:")
            print("   DROP TABLE IF EXISTS gapmind_pathway_steps;")
            print("   DROP TABLE IF EXISTS gapmind_results;")
            return

        # Execute migration
        print("📊 Creating GapMind tables...")
        conn.execute(GAPMIND_TABLES_SQL)

        # Verify tables were created
        result = conn.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_name IN ('gapmind_results', 'gapmind_pathway_steps')
            ORDER BY table_name
            """
        ).fetchall()

        created_tables = [row[0] for row in result]
        print(f"✅ Created {len(created_tables)} tables:")
        for table in created_tables:
            print(f"   - {table}")

        # Show table structures
        print("\n📋 Table structures:")
        for table in created_tables:
            columns = conn.execute(
                f"DESCRIBE {table}"
            ).fetchall()
            print(f"\n{table}:")
            for col in columns:
                col_name, col_type = col[0], col[1]
                print(f"  - {col_name}: {col_type}")

    print("\n✅ Migration completed successfully!")
    print(f"\n📁 Database location: {db_path}")


def rollback_migration(db_path: Optional[Path] = None) -> None:
    """
    Rollback migration by dropping GapMind tables.

    Args:
        db_path: Path to DuckDB database. If None, uses default location.

    Example:
        >>> from pathlib import Path
        >>> db_path = Path("data/processed/test.duckdb")
        >>> rollback_migration(db_path)  # doctest: +SKIP
    """
    if db_path is None:
        db_path = Path("data/processed/microgrow.duckdb")

    print(f"🔄 Rolling back GapMind tables from: {db_path}")

    with duckdb.connect(str(db_path)) as conn:
        # Drop tables in reverse order (to respect foreign keys)
        conn.execute("DROP TABLE IF EXISTS gapmind_pathway_steps")
        conn.execute("DROP TABLE IF EXISTS gapmind_results")

    print("✅ Rollback completed successfully!")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Migrate database to add GapMind tables"
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="Path to DuckDB database (default: data/processed/microgrow.duckdb)",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Rollback migration (drop GapMind tables)",
    )

    args = parser.parse_args()

    if args.rollback:
        rollback_migration(args.db_path)
    else:
        migrate_database(args.db_path)
