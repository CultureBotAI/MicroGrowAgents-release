#!/usr/bin/env python3
"""
Database migration: Add GrowthCodon hybrid growth prediction tables.

This migration adds support for the GrowthCodonAgent by creating tables
to store CUB-based (gRodon2) and hybrid (CUB+FBA) growth predictions.

Usage:
    uv run python scripts/schema/migrate_add_growthcodon_tables.py

Tables added:
- grodon_predictions: CUB-based maximal growth predictions (gRodon2)
- hybrid_growth_predictions: Combined CUB+FBA predictions with limitation analysis
"""

from pathlib import Path
from typing import Optional

import duckdb

# SQL for GrowthCodon-related tables
GROWTHCODON_TABLES_SQL = """
-- ============================================================================
-- GrowthCodon Hybrid Growth Prediction Tables
-- ============================================================================

-- gRodon2 Predictions: CUB-based maximal growth rate predictions
CREATE TABLE IF NOT EXISTS grodon_predictions (
    prediction_id VARCHAR PRIMARY KEY,      -- Unique prediction ID
    genome_id VARCHAR NOT NULL,             -- REFERENCES genome_metadata(genome_id)
    method VARCHAR NOT NULL,                -- "grodon2", "phydon"
    max_growth_rate DOUBLE,                 -- Predicted maximal growth rate (1/h)
    doubling_time DOUBLE,                   -- Doubling time (hours)
    temperature_optimum DOUBLE,             -- Temperature optimum (°C)
    consistency_score DOUBLE,               -- gRodon2 consistency metric
    gc_bias_corrected BOOLEAN,              -- Whether GC bias correction applied
    metagenome_mode BOOLEAN,                -- Whether run in metagenome mode
    created_at TIMESTAMP DEFAULT NOW(),

    FOREIGN KEY (genome_id) REFERENCES genome_metadata(genome_id)
);

-- Hybrid Growth Predictions: Combined CUB + FBA predictions
CREATE TABLE IF NOT EXISTS hybrid_growth_predictions (
    prediction_id VARCHAR PRIMARY KEY,      -- Unique prediction ID
    genome_id VARCHAR NOT NULL,             -- REFERENCES genome_metadata(genome_id)
    media_condition VARCHAR,                -- Media condition tested
    cub_max_rate DOUBLE,                    -- CUB-predicted maximal rate (1/h)
    fba_actual_rate DOUBLE,                 -- FBA-predicted actual rate (1/h)
    cub_fba_ratio DOUBLE,                   -- fba_actual_rate / cub_max_rate
    limitation_category VARCHAR,            -- "optimal", "moderate", "strong", "severe"
    bottleneck_analysis JSON,               -- Identified growth limitations
    temperature DOUBLE,                     -- Temperature (°C) for CUB prediction
    created_at TIMESTAMP DEFAULT NOW(),

    FOREIGN KEY (genome_id) REFERENCES genome_metadata(genome_id)
);

-- Indexes for GrowthCodon tables
CREATE INDEX IF NOT EXISTS idx_grodon_predictions_genome ON grodon_predictions(genome_id);
CREATE INDEX IF NOT EXISTS idx_grodon_predictions_method ON grodon_predictions(method);
CREATE INDEX IF NOT EXISTS idx_hybrid_predictions_genome ON hybrid_growth_predictions(genome_id);
CREATE INDEX IF NOT EXISTS idx_hybrid_predictions_media ON hybrid_growth_predictions(media_condition);
CREATE INDEX IF NOT EXISTS idx_hybrid_predictions_category ON hybrid_growth_predictions(limitation_category);
CREATE INDEX IF NOT EXISTS idx_hybrid_predictions_ratio ON hybrid_growth_predictions(cub_fba_ratio);
"""


def migrate_database(db_path: Optional[Path] = None) -> None:
    """
    Run migration to add GrowthCodon tables.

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
            WHERE table_name IN ('grodon_predictions', 'hybrid_growth_predictions')
            """
        ).fetchone()[0]

        if tables_exist > 0:
            print("⚠️  Warning: GrowthCodon tables already exist. Skipping migration.")
            print("   To re-run migration, manually drop tables first:")
            print("   DROP TABLE IF EXISTS hybrid_growth_predictions;")
            print("   DROP TABLE IF EXISTS grodon_predictions;")
            return

        # Execute migration
        print("📊 Creating GrowthCodon tables...")
        conn.execute(GROWTHCODON_TABLES_SQL)

        # Verify tables were created
        result = conn.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_name IN ('grodon_predictions', 'hybrid_growth_predictions')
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
    Rollback migration by dropping GrowthCodon tables.

    Args:
        db_path: Path to DuckDB database. If None, uses default location.

    Example:
        >>> from pathlib import Path
        >>> db_path = Path("data/processed/test.duckdb")
        >>> rollback_migration(db_path)  # doctest: +SKIP
    """
    if db_path is None:
        db_path = Path("data/processed/microgrow.duckdb")

    print(f"🔄 Rolling back GrowthCodon tables from: {db_path}")

    with duckdb.connect(str(db_path)) as conn:
        # Drop tables in reverse order (to respect foreign keys)
        conn.execute("DROP TABLE IF EXISTS hybrid_growth_predictions")
        conn.execute("DROP TABLE IF EXISTS grodon_predictions")

    print("✅ Rollback completed successfully!")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Migrate database to add GrowthCodon tables"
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
        help="Rollback migration (drop GrowthCodon tables)",
    )

    args = parser.parse_args()

    if args.rollback:
        rollback_migration(args.db_path)
    else:
        migrate_database(args.db_path)
