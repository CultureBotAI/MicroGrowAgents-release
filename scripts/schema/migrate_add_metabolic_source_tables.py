#!/usr/bin/env python
"""
Database migration: Add metabolic source tables.

Creates tables for:
1. metabolic_source_classifications - Ingredient metabolic roles
2. organism_source_compatibility - Organism-source utilization predictions

Author: MicroGrowAgents Team
Date: 2026-01-23
"""

import argparse
import sys
from pathlib import Path

import duckdb


def create_metabolic_source_tables(db_path: Path) -> bool:
    """
    Create metabolic source tables in DuckDB database.

    Args:
        db_path: Path to DuckDB database

    Returns:
        True if successful, False otherwise
    """
    print(f"Connecting to database: {db_path}")

    try:
        conn = duckdb.connect(str(db_path), read_only=False)

        # Table 1: Metabolic source classifications
        print("Creating metabolic_source_classifications table...")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS metabolic_source_classifications (
                classification_id VARCHAR PRIMARY KEY,
                ingredient_id VARCHAR NOT NULL,
                ingredient_name VARCHAR,
                metabolic_role VARCHAR,  -- CARBON_SOURCE, NITROGEN_SOURCE, etc.
                redox_role VARCHAR,      -- electron_donor, electron_acceptor, neutral
                electron_equivalents DOUBLE,
                redox_potential_mv DOUBLE,
                can_be_sole_carbon BOOLEAN,
                can_be_sole_nitrogen BOOLEAN,
                can_be_sole_sulfur BOOLEAN,
                can_be_sole_phosphate BOOLEAN,
                doi_evidence VARCHAR,
                confidence DOUBLE,
                created_at TIMESTAMP DEFAULT NOW()
            );
        """)
        print("✓ metabolic_source_classifications table created")

        # Table 2: Organism-source compatibility
        print("Creating organism_source_compatibility table...")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS organism_source_compatibility (
                compatibility_id VARCHAR PRIMARY KEY,
                genome_id VARCHAR NOT NULL,
                source_ingredient VARCHAR,
                source_type VARCHAR,  -- carbon, nitrogen, sulfur, phosphate, e_donor, e_acceptor
                can_utilize BOOLEAN,
                confidence DOUBLE,
                evidence_type VARCHAR,  -- gapmind, fba, transporter, literature
                evidence_details TEXT,
                prediction_method VARCHAR,
                created_at TIMESTAMP DEFAULT NOW()
            );
        """)
        print("✓ organism_source_compatibility table created")

        # Create indexes for performance
        print("Creating indexes...")

        # Indexes for metabolic_source_classifications
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_source_class_role
            ON metabolic_source_classifications(metabolic_role);
        """)
        print("✓ Index idx_source_class_role created")

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_source_class_redox
            ON metabolic_source_classifications(redox_role);
        """)
        print("✓ Index idx_source_class_redox created")

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_source_class_ingredient
            ON metabolic_source_classifications(ingredient_name);
        """)
        print("✓ Index idx_source_class_ingredient created")

        # Indexes for organism_source_compatibility
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_organism_compat_genome
            ON organism_source_compatibility(genome_id);
        """)
        print("✓ Index idx_organism_compat_genome created")

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_organism_compat_type
            ON organism_source_compatibility(source_type);
        """)
        print("✓ Index idx_organism_compat_type created")

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_organism_compat_source
            ON organism_source_compatibility(source_ingredient);
        """)
        print("✓ Index idx_organism_compat_source created")

        # Verify tables were created
        print("\nVerifying tables...")
        tables = conn.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'main'
            AND table_name IN ('metabolic_source_classifications', 'organism_source_compatibility')
            ORDER BY table_name;
        """).fetchall()

        if len(tables) == 2:
            print("✓ Both tables verified:")
            for table in tables:
                print(f"  - {table[0]}")
        else:
            print(f"⚠ Warning: Expected 2 tables, found {len(tables)}")
            return False

        conn.close()
        print("\n✓ Migration completed successfully")
        return True

    except Exception as e:
        print(f"✗ Error during migration: {e}", file=sys.stderr)
        return False


def rollback_metabolic_source_tables(db_path: Path) -> bool:
    """
    Rollback metabolic source tables migration.

    Args:
        db_path: Path to DuckDB database

    Returns:
        True if successful, False otherwise
    """
    print(f"Rolling back migration for database: {db_path}")

    try:
        conn = duckdb.connect(str(db_path), read_only=False)

        # Drop tables (indexes will be dropped automatically)
        print("Dropping organism_source_compatibility table...")
        conn.execute("DROP TABLE IF EXISTS organism_source_compatibility;")
        print("✓ organism_source_compatibility table dropped")

        print("Dropping metabolic_source_classifications table...")
        conn.execute("DROP TABLE IF EXISTS metabolic_source_classifications;")
        print("✓ metabolic_source_classifications table dropped")

        conn.close()
        print("\n✓ Rollback completed successfully")
        return True

    except Exception as e:
        print(f"✗ Error during rollback: {e}", file=sys.stderr)
        return False


def check_tables_exist(db_path: Path) -> dict:
    """
    Check if metabolic source tables exist.

    Args:
        db_path: Path to DuckDB database

    Returns:
        Dictionary with table existence status
    """
    try:
        conn = duckdb.connect(str(db_path), read_only=True)

        tables = conn.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'main'
            AND table_name IN ('metabolic_source_classifications', 'organism_source_compatibility');
        """).fetchall()

        conn.close()

        return {
            "metabolic_source_classifications": any(t[0] == "metabolic_source_classifications" for t in tables),
            "organism_source_compatibility": any(t[0] == "organism_source_compatibility" for t in tables),
        }

    except Exception as e:
        print(f"Error checking tables: {e}", file=sys.stderr)
        return {
            "metabolic_source_classifications": False,
            "organism_source_compatibility": False,
        }


def main():
    """Main entry point for migration script."""
    parser = argparse.ArgumentParser(
        description="Add metabolic source tables to MicroGrowAgents database"
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/processed/microgrow.duckdb"),
        help="Path to DuckDB database (default: data/processed/microgrow.duckdb)",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Rollback migration (drop tables)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check if tables exist (don't modify database)",
    )

    args = parser.parse_args()

    if not args.db_path.exists():
        print(f"Error: Database not found at {args.db_path}", file=sys.stderr)
        print("Run 'uv run python run.py load-data' to create the database first.")
        return 1

    if args.check:
        # Check table existence
        status = check_tables_exist(args.db_path)
        print("Table existence status:")
        for table, exists in status.items():
            symbol = "✓" if exists else "✗"
            print(f"  {symbol} {table}: {'exists' if exists else 'missing'}")
        return 0 if all(status.values()) else 1

    if args.rollback:
        # Rollback migration
        success = rollback_metabolic_source_tables(args.db_path)
        return 0 if success else 1

    # Run migration
    success = create_metabolic_source_tables(args.db_path)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
