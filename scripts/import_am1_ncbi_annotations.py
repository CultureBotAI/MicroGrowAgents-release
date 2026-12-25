#!/usr/bin/env python
"""
Import NCBI PGAP annotations for M. extorquens AM1 into microgrow.duckdb.

Downloads and parses the RefSeq GFF3 file and imports gene annotations
into the genome_annotations and genome_metadata tables.

Usage:
    uv run python scripts/import_am1_ncbi_annotations.py
"""

import gzip
import subprocess
from pathlib import Path
import duckdb


def download_ncbi_gff(output_dir: Path) -> Path:
    """Download NCBI GFF3 file for M. extorquens AM1."""
    url = "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/022/685/GCF_000022685.1_ASM2268v1/GCF_000022685.1_ASM2268v1_genomic.gff.gz"

    output_file = output_dir / "GCF_000022685.1_ASM2268v1_genomic.gff.gz"

    if output_file.exists():
        print(f"GFF file already exists: {output_file}")
        return output_file

    print(f"Downloading NCBI GFF3 from {url}...")
    subprocess.run(["curl", "-o", str(output_file), url], check=True)
    print(f"Downloaded to {output_file}")
    return output_file


def parse_gff_attributes(attr_string: str) -> dict:
    """Parse GFF3 attributes string into a dictionary."""
    attrs = {}
    for item in attr_string.split(';'):
        if '=' in item:
            key, value = item.split('=', 1)
            attrs[key] = value
    return attrs


def parse_ncbi_gff(gff_file: Path) -> dict:
    """Parse NCBI GFF3 file and extract annotations."""
    annotations = []

    print(f"Parsing GFF3 file: {gff_file}")

    with gzip.open(gff_file, 'rt') as f:
        for line in f:
            # Skip comments and headers
            if line.startswith('#'):
                continue

            # Parse GFF3 fields
            fields = line.strip().split('\t')
            if len(fields) != 9:
                continue

            seqid, source, feature_type, start, end, score, strand, phase, attributes = fields

            # Only process CDS, tRNA, rRNA, etc.
            if feature_type not in ['CDS', 'tRNA', 'rRNA', 'tmRNA', 'ncRNA', 'gene', 'region']:
                continue

            # Parse attributes
            attrs = parse_gff_attributes(attributes)

            # Extract relevant information
            annotation = {
                "genome_id": "SAMN02604258",
                "feature_id": attrs.get("ID", ""),
                "feature_type": feature_type,
                "contig_id": seqid,
                "start_pos": int(start),
                "end_pos": int(end),
                "strand": strand,
                "locus_tag": attrs.get("locus_tag", ""),
                "gene_symbol": attrs.get("gene", None),
                "product": attrs.get("product", ""),
                "ec_numbers": attrs.get("ec_number", None),
                "go_terms": None,  # NCBI GFF doesn't typically include GO terms inline
                "kegg_ids": None,
                "cog_ids": None,
                "cog_categories": None,
                "protein_id": attrs.get("protein_id", None),
                "dbxref": attrs.get("Dbxref", None),
                "source": "NCBI-PGAP",
                "score": float(score) if score != '.' else None,
                "phase": int(phase) if phase != '.' else None
            }

            annotations.append(annotation)

    print(f"Parsed {len(annotations)} features")
    return {
        "genome_info": {
            "genome_id": "SAMN02604258",
            "organism_id": "NCBITaxon:272630",
            "organism_name": "Methylorubrum extorquens AM1",
            "biosample_id": "SAMN02604258",
            "assembly_accession": "GCF_000022685.1"
        },
        "annotations": annotations
    }


def import_to_database(data: dict, db_path: Path):
    """Import annotations into DuckDB database."""
    conn = duckdb.connect(str(db_path))

    genome_info = data["genome_info"]
    annotations = data["annotations"]

    print(f"\nImporting {len(annotations)} annotations for {genome_info['organism_name']}...")

    # Check if genome already exists
    existing = conn.execute("""
        SELECT COUNT(*) FROM genome_annotations
        WHERE genome_id = ?
    """, [genome_info["genome_id"]]).fetchone()[0]

    if existing > 0:
        print(f"WARNING: {existing} existing annotations for {genome_info['genome_id']}")
        print("Deleting existing annotations...")
        conn.execute("DELETE FROM genome_annotations WHERE genome_id = ?",
                    [genome_info["genome_id"]])

    # Insert genome metadata
    print("Updating genome_metadata...")
    conn.execute("""
        INSERT OR REPLACE INTO genome_metadata
        (genome_id, organism_id, organism_name, biosample_id)
        VALUES (?, ?, ?, ?)
    """, [
        genome_info["genome_id"],
        genome_info["organism_id"],
        genome_info["organism_name"],
        genome_info["biosample_id"]
    ])

    # Insert annotations in batches
    print(f"Inserting {len(annotations)} annotations...")
    batch_size = 1000
    for i in range(0, len(annotations), batch_size):
        batch = annotations[i:i+batch_size]

        values = []
        for ann in batch:
            values.append((
                ann["genome_id"],
                ann["feature_id"],
                ann["feature_type"],
                ann["contig_id"],
                ann["start_pos"],
                ann["end_pos"],
                ann["strand"],
                ann["locus_tag"],
                ann["gene_symbol"],
                ann["product"],
                ann["ec_numbers"],
                ann["go_terms"],
                ann["kegg_ids"],
                ann["cog_ids"],
                ann["cog_categories"],
                ann["protein_id"],
                ann["dbxref"],
                ann["source"],
                ann["score"],
                ann["phase"]
            ))

        conn.executemany("""
            INSERT INTO genome_annotations
            (genome_id, feature_id, feature_type, contig_id, start_pos, end_pos, strand,
             locus_tag, gene_symbol, product, ec_numbers, go_terms, kegg_ids, cog_ids,
             cog_categories, protein_id, dbxref, source, score, phase)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, values)

        if (i + batch_size) % 5000 == 0:
            print(f"  Inserted {min(i + batch_size, len(annotations))} annotations...")

    conn.close()

    print("\n✓ Import complete!")


def main():
    """Main import function."""
    # Paths
    data_dir = Path("data/raw/genomes/SAMN02604258")
    db_path = Path("data/processed/microgrow.duckdb")

    # Create directory
    data_dir.mkdir(parents=True, exist_ok=True)

    # Download GFF
    gff_file = download_ncbi_gff(data_dir)

    # Parse GFF
    data = parse_ncbi_gff(gff_file)

    # Import to database
    import_to_database(data, db_path)

    # Verify import
    conn = duckdb.connect(str(db_path))
    count = conn.execute("""
        SELECT COUNT(*) FROM genome_annotations
        WHERE genome_id = 'SAMN02604258'
    """).fetchone()[0]

    cds_count = conn.execute("""
        SELECT COUNT(*) FROM genome_annotations
        WHERE genome_id = 'SAMN02604258' AND feature_type = 'CDS'
    """).fetchone()[0]

    conn.close()

    print("\n✓ Verification:")
    print(f"  Total annotations: {count}")
    print(f"  CDS features: {cds_count}")
    print()
    print("Next step: Re-run curated lanthanide gene analysis:")
    print("  uv run python scripts/generate_am1_lanthanide_genes_curated.py")
    return 0


if __name__ == "__main__":
    exit(main())
