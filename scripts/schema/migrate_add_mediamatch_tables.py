#!/usr/bin/env python3
"""
Database migration: Add MediaMatch medium recommendation tables.

This migration adds support for the MediaMatchAgent by creating tables
to store media from MediaDive database and recommendation results.

Usage:
    uv run python scripts/schema/migrate_add_mediamatch_tables.py

Tables added:
- mediadive_media: Media compositions from MediaDive database
- media_recommendations: Medium recommendations for organisms
"""

from pathlib import Path
from typing import Optional

import duckdb

# SQL for MediaMatch-related tables
MEDIAMATCH_TABLES_SQL = """
-- ============================================================================
-- MediaMatch Medium Recommendation Tables
-- ============================================================================

-- MediaDive Media: Cached media compositions from MediaDive database
CREATE TABLE IF NOT EXISTS mediadive_media (
    medium_id VARCHAR PRIMARY KEY,          -- MediaDive medium ID
    medium_name VARCHAR NOT NULL,           -- e.g., "LB", "M9", "R2A"
    medium_type VARCHAR,                    -- e.g., "complex", "defined", "minimal"
    composition JSON,                       -- Full ingredient list with concentrations
    ph_range VARCHAR,                       -- e.g., "7.0-7.2"
    temperature_range VARCHAR,              -- e.g., "25-37°C"
    source_url VARCHAR,                     -- MediaDive URL
    mediadive_id VARCHAR,                   -- Original MediaDive ID
    last_updated TIMESTAMP DEFAULT NOW()
);

-- Media Recommendations: Organism-specific medium recommendations
CREATE TABLE IF NOT EXISTS media_recommendations (
    recommendation_id VARCHAR PRIMARY KEY,  -- Unique recommendation ID
    genome_id VARCHAR NOT NULL,             -- REFERENCES genome_metadata(genome_id)
    medium_id VARCHAR NOT NULL,             -- REFERENCES mediadive_media(medium_id)
    recommendation_method VARCHAR,          -- "phylogeny", "kg_microbe", "collaborative"
    match_score DOUBLE,                     -- Similarity/confidence score (0-1)
    confidence VARCHAR,                     -- "high", "medium", "low"
    rationale TEXT,                         -- Human-readable explanation
    phylogenetic_distance DOUBLE,          -- For phylogeny-based recommendations
    num_similar_organisms INTEGER,          -- Number of similar organisms using this medium
    created_at TIMESTAMP DEFAULT NOW(),

    FOREIGN KEY (genome_id) REFERENCES genome_metadata(genome_id),
    FOREIGN KEY (medium_id) REFERENCES mediadive_media(medium_id)
);

-- Indexes for MediaMatch tables
CREATE INDEX IF NOT EXISTS idx_mediadive_media_name ON mediadive_media(medium_name);
CREATE INDEX IF NOT EXISTS idx_mediadive_media_type ON mediadive_media(medium_type);
CREATE INDEX IF NOT EXISTS idx_media_recommendations_genome ON media_recommendations(genome_id);
CREATE INDEX IF NOT EXISTS idx_media_recommendations_medium ON media_recommendations(medium_id);
CREATE INDEX IF NOT EXISTS idx_media_recommendations_method ON media_recommendations(recommendation_method);
CREATE INDEX IF NOT EXISTS idx_media_recommendations_score ON media_recommendations(match_score);
"""


def migrate_database(db_path: Optional[Path] = None) -> None:
    """
    Run migration to add MediaMatch tables.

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
            WHERE table_name IN ('mediadive_media', 'media_recommendations')
            """
        ).fetchone()[0]

        if tables_exist > 0:
            print("⚠️  Warning: MediaMatch tables already exist. Skipping migration.")
            print("   To re-run migration, manually drop tables first:")
            print("   DROP TABLE IF EXISTS media_recommendations;")
            print("   DROP TABLE IF EXISTS mediadive_media;")
            return

        # Execute migration
        print("📊 Creating MediaMatch tables...")
        conn.execute(MEDIAMATCH_TABLES_SQL)

        # Verify tables were created
        result = conn.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_name IN ('mediadive_media', 'media_recommendations')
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
    Rollback migration by dropping MediaMatch tables.

    Args:
        db_path: Path to DuckDB database. If None, uses default location.

    Example:
        >>> from pathlib import Path
        >>> db_path = Path("data/processed/test.duckdb")
        >>> rollback_migration(db_path)  # doctest: +SKIP
    """
    if db_path is None:
        db_path = Path("data/processed/microgrow.duckdb")

    print(f"🔄 Rolling back MediaMatch tables from: {db_path}")

    with duckdb.connect(str(db_path)) as conn:
        # Drop tables in reverse order (to respect foreign keys)
        conn.execute("DROP TABLE IF EXISTS media_recommendations")
        conn.execute("DROP TABLE IF EXISTS mediadive_media")

    print("✅ Rollback completed successfully!")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Migrate database to add MediaMatch tables"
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
        help="Rollback migration (drop MediaMatch tables)",
    )

    args = parser.parse_args()

    if args.rollback:
        rollback_migration(args.db_path)
    else:
        migrate_database(args.db_path)
