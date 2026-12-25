#!/usr/bin/env python
"""
Create a test protein FASTA file from genome annotations.

This is a workaround for testing when we don't have the actual genome FASTA.
For CarveMe, we ideally need nucleotide sequences, but protein sequences can work.

Usage:
    uv run python scripts/create_test_fasta.py SAMN31331780
"""

import sys
import duckdb
from pathlib import Path


def create_protein_fasta(genome_id: str, output_path: Path, limit: int = None):
    """
    Create protein FASTA from genome annotations.

    Args:
        genome_id: Genome ID (BioSample)
        output_path: Output FASTA file path
        limit: Limit number of sequences (for testing)
    """
    db_path = Path("data/processed/microgrow.duckdb")
    conn = duckdb.connect(str(db_path))

    # Get CDS features with protein IDs
    query = """
        SELECT feature_id, gene_symbol, product, protein_id, locus_tag
        FROM genome_annotations
        WHERE genome_id = ?
        AND feature_type = 'CDS'
        AND protein_id IS NOT NULL
        ORDER BY feature_id
    """

    if limit:
        query += f" LIMIT {limit}"

    results = conn.execute(query, [genome_id]).fetchall()
    conn.close()

    if not results:
        print(f"❌ No protein sequences found for {genome_id}")
        return None

    # Create FASTA file (headers only, no sequences available)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        for feature_id, gene_symbol, product, protein_id, locus_tag in results:
            # FASTA header
            gene_name = gene_symbol or locus_tag or feature_id
            description = product or "hypothetical protein"

            header = f">{protein_id} {gene_name} {description}"
            f.write(header + "\n")

            # NOTE: We don't have actual sequences in the database
            # This creates a placeholder sequence for testing
            f.write("MSEQPLACEHOLDER\n")

    print(f"✓ Created FASTA with {len(results)} entries")
    print(f"✓ Output: {output_path}")
    print("\n⚠️  WARNING: This FASTA contains placeholder sequences!")
    print("   For real reconstruction, download genome from NCBI:")
    print(f"   https://www.ncbi.nlm.nih.gov/biosample/{genome_id}")

    return output_path


def download_genome_from_ncbi(genome_id: str, output_dir: Path):
    """
    Download genome from NCBI using datasets tool.

    Requires: ncbi-datasets-cli
    Install: conda install -c conda-forge ncbi-datasets-cli
    """
    import subprocess

    print(f"Attempting to download {genome_id} from NCBI...")

    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Try using NCBI datasets API
        cmd = [
            "datasets", "download", "genome", "accession", genome_id,
            "--filename", str(output_dir / f"{genome_id}.zip"),
            "--include", "genome,protein"
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode == 0:
            print(f"✓ Downloaded to {output_dir}")
            return True
        else:
            print(f"⚠️  datasets command failed: {result.stderr}")
            return False

    except FileNotFoundError:
        print("⚠️  ncbi-datasets-cli not installed")
        print("   Install: conda install -c conda-forge ncbi-datasets-cli")
        return False
    except Exception as e:
        print(f"⚠️  Download failed: {e}")
        return False


def main():
    """Create test FASTA or download real genome."""
    if len(sys.argv) < 2:
        print("Usage: python create_test_fasta.py <genome_id>")
        sys.exit(1)

    genome_id = sys.argv[1]

    print("=" * 70)
    print(f"Genome FASTA Preparation for {genome_id}")
    print("=" * 70)
    print()

    # Option 1: Try to download from NCBI
    print("Option 1: Download from NCBI")
    genome_dir = Path(f"data/genomes/{genome_id}")
    success = download_genome_from_ncbi(genome_id, genome_dir)

    if success:
        print("\n✅ Real genome downloaded!")
        return

    # Option 2: Create placeholder FASTA
    print("\nOption 2: Create placeholder FASTA from annotations")
    fasta_path = Path(f"data/cache/gem_reconstructions/fasta/{genome_id}.faa")
    create_protein_fasta(genome_id, fasta_path, limit=100)  # Limit for testing

    print("\n" + "=" * 70)
    print("Next Steps:")
    print("=" * 70)
    print()
    print("For real model reconstruction, you need actual genome sequences:")
    print()
    print("Manual download:")
    print(f"1. Visit: https://www.ncbi.nlm.nih.gov/biosample/{genome_id}")
    print("2. Find 'Assembly' link")
    print("3. Download genome FASTA")
    print(f"4. Place in: data/genomes/{genome_id}/")
    print()
    print("Or use NCBI datasets:")
    print("  conda install -c conda-forge ncbi-datasets-cli")
    print(f"  datasets download genome accession {genome_id}")
    print()


if __name__ == "__main__":
    main()
