#!/usr/bin/env python
"""
Annotate M. extorquens AM1 (SAMN02604258 / GCF_000022685.1) with Bakta.

This script runs Bakta annotation on the canonical M. extorquens AM1 genome
and prepares the results for import into the microgrow.duckdb database.

Usage:
    uv run python scripts/annotate_am1_with_bakta.py
"""

import subprocess
import sys
from pathlib import Path


def main():
    """Run Bakta annotation on M. extorquens AM1."""

    # Paths
    genome_file = Path("data/raw/genomes/SAMN02604258/GCF_000022685.1_ASM2268v1_genomic.fna")
    bakta_db = Path("data/bakta_db/db-light")
    output_dir = Path("data/processed/bakta_annotations/SAMN02604258")

    # Check inputs
    if not genome_file.exists():
        print(f"ERROR: Genome file not found: {genome_file}")
        sys.exit(1)

    if not bakta_db.exists():
        print(f"ERROR: Bakta database not found: {bakta_db}")
        print("Please extract the database first:")
        print("  cd data/bakta_db && tar -xzf db-light.tar.gz")
        sys.exit(1)

    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)

    # Run Bakta
    print("Running Bakta annotation on M. extorquens AM1...")
    print(f"  Genome: {genome_file}")
    print(f"  Database: {bakta_db}")
    print(f"  Output: {output_dir}")
    print()

    cmd = [
        "bakta",
        "--db", str(bakta_db),
        "--output", str(output_dir),
        "--prefix", "SAMN02604258",
        "--genus", "Methylorubrum",
        "--species", "extorquens",
        "--strain", "AM1",
        "--locus-tag", "MEAM",
        "--complete",  # This is a complete genome
        "--threads", "4",
        "--verbose",
        str(genome_file)
    ]

    print("Command:", " ".join(cmd))
    print()

    try:
        subprocess.run(cmd, check=True)
        print()
        print("✓ Bakta annotation complete!")
        print()
        print(f"Output files in: {output_dir}")
        print()

        # List output files
        print("Generated files:")
        for f in sorted(output_dir.glob("SAMN02604258.*")):
            print(f"  {f.name} ({f.stat().st_size / 1024:.1f} KB)")

    except subprocess.CalledProcessError as e:
        print(f"ERROR: Bakta annotation failed with exit code {e.returncode}")
        sys.exit(1)
    except FileNotFoundError:
        print("ERROR: Bakta command not found. Make sure it's installed:")
        print("  uv pip install bakta")
        sys.exit(1)


if __name__ == "__main__":
    main()
