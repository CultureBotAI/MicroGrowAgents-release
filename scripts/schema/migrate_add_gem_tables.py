#!/usr/bin/env python3
"""
Database migration: Add GEM (Genome-scale Metabolic Model) tables.

This migration adds support for the GEMsemblerAgent by creating tables
to store reconstructed metabolic models and FBA predictions.

Usage:
    uv run python scripts/schema/migrate_add_gem_tables.py

Tables added:
- gem_models: Metadata for reconstructed metabolic models
- fba_predictions: FBA growth predictions for different media conditions
"""

from pathlib import Path
from typing import Optional

import duckdb

# SQL for GEM-related tables
GEM_TABLES_SQL = """
-- ============================================================================
-- Genome-scale Metabolic Model (GEM) Tables
-- ============================================================================

-- GEM Models: Metadata for reconstructed metabolic models
CREATE TABLE IF NOT EXISTS gem_models (
    model_id VARCHAR PRIMARY KEY,           -- e.g., "SAMN31331780_carveme_v1"
    genome_id VARCHAR NOT NULL,             -- REFERENCES genome_metadata(genome_id)
    reconstruction_tool VARCHAR NOT NULL,   -- "carveme", "modelseed", "gapseq", "consensus"
    file_path VARCHAR NOT NULL,             -- Path to SBML file
    created_at TIMESTAMP DEFAULT NOW(),

    -- Model statistics
    num_reactions INTEGER,                  -- Number of reactions in model
    num_metabolites INTEGER,                -- Number of metabolites
    num_genes INTEGER,                      -- Number of genes

    -- Validation metrics
    fba_feasible BOOLEAN,                   -- Whether FBA optimization succeeds
    max_growth_rate DOUBLE,                 -- Maximum growth rate (1/h)

    -- Reconstruction parameters (JSON)
    reconstruction_params JSON,             -- Tool-specific parameters used

    FOREIGN KEY (genome_id) REFERENCES genome_metadata(genome_id)
);

-- FBA Predictions: Growth predictions for different media conditions
CREATE TABLE IF NOT EXISTS fba_predictions (
    prediction_id VARCHAR PRIMARY KEY,      -- Unique prediction ID
    model_id VARCHAR NOT NULL,              -- REFERENCES gem_models(model_id)
    media_condition VARCHAR,                -- "MP", "minimal", "custom"
    growth_rate DOUBLE,                     -- Predicted growth rate (1/h)
    growth_feasible BOOLEAN,                -- Whether growth is possible
    essential_nutrients JSON,               -- List of essential nutrients identified
    created_at TIMESTAMP DEFAULT NOW(),
    fba_solver VARCHAR,                     -- "glpk", "cplex", etc.

    FOREIGN KEY (model_id) REFERENCES gem_models(model_id)
);

-- Indexes for GEM tables
CREATE INDEX IF NOT EXISTS idx_gem_models_genome ON gem_models(genome_id);
CREATE INDEX IF NOT EXISTS idx_gem_models_tool ON gem_models(reconstruction_tool);
CREATE INDEX IF NOT EXISTS idx_fba_predictions_model ON fba_predictions(model_id);
CREATE INDEX IF NOT EXISTS idx_fba_predictions_media ON fba_predictions(media_condition);
"""


def migrate_database(db_path: Optional[Path] = None) -> None:
    """
    Run migration to add GEM tables.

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
            WHERE table_name IN ('gem_models', 'fba_predictions')
            """
        ).fetchone()[0]

        if tables_exist > 0:
            print("⚠️  Warning: GEM tables already exist. Skipping migration.")
            print("   To re-run migration, manually drop tables first:")
            print("   DROP TABLE IF EXISTS fba_predictions;")
            print("   DROP TABLE IF EXISTS gem_models;")
            return

        # Execute migration
        print("📊 Creating GEM tables...")
        conn.execute(GEM_TABLES_SQL)

        # Verify tables were created
        result = conn.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_name IN ('gem_models', 'fba_predictions')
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
    Rollback migration by dropping GEM tables.

    Args:
        db_path: Path to DuckDB database. If None, uses default location.

    Example:
        >>> from pathlib import Path
        >>> db_path = Path("data/processed/test.duckdb")
        >>> rollback_migration(db_path)  # doctest: +SKIP
    """
    if db_path is None:
        db_path = Path("data/processed/microgrow.duckdb")

    print(f"🔄 Rolling back GEM tables from: {db_path}")

    with duckdb.connect(str(db_path)) as conn:
        # Drop tables in reverse order (to respect foreign keys)
        conn.execute("DROP TABLE IF EXISTS fba_predictions")
        conn.execute("DROP TABLE IF EXISTS gem_models")

    print("✅ Rollback completed successfully!")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Migrate database to add GEM tables"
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
        help="Rollback migration (drop GEM tables)",
    )

    args = parser.parse_args()

    if args.rollback:
        rollback_migration(args.db_path)
    else:
        migrate_database(args.db_path)
