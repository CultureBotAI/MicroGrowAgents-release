#!/usr/bin/env python
"""
Import Bakta annotations for M. extorquens AM1 into microgrow.duckdb.

This script parses the Bakta JSON output and imports gene annotations
into the genome_annotations and genome_metadata tables.

Usage:
    uv run python scripts/import_am1_bakta_annotations.py [--db-path PATH] [--bakta-json PATH]
"""

import argparse
import json
import duckdb
from pathlib import Path

#: Historical default locations (#672). Previously hardcoded with no override --
#: any caller passing different paths on the command line had them silently
#: ignored, since main() never parsed sys.argv at all.
DEFAULT_BAKTA_JSON = Path("data/processed/bakta_annotations/SAMN02604258/SAMN02604258.json")
DEFAULT_DB_PATH = Path("data/processed/microgrow.duckdb")


def parse_bakta_json(json_file: Path) -> dict:
    """Parse Bakta JSON output and extract annotations."""
    with open(json_file) as f:
        data = json.load(f)

    annotations = []

    # Extract genome info
    genome_info = {
        "genome_id": "SAMN02604258",
        "organism_id": "NCBITaxon:272630",
        "organism_name": "Methylorubrum extorquens AM1",
        "biosample_id": "SAMN02604258",
        "assembly_accession": "GCF_000022685.1"
    }

    # Extract features from top-level features array
    for feature in data.get("features", []):
        # Skip if not a gene feature
        if feature.get("type") not in ["cds", "tRNA", "rRNA", "tmRNA", "ncRNA", "ncRNA-region", "CRISPR", "oriC"]:
            continue

        annotation = {
            "genome_id": "SAMN02604258",
            "feature_id": feature.get("id", ""),
            "feature_type": feature.get("type", ""),
            "contig_id": feature.get("sequence", ""),
            "start_pos": feature.get("start", 0),
            "end_pos": feature.get("stop", 0),
            "strand": feature.get("strand", "+"),
            "locus_tag": feature.get("locus", ""),
            "gene_symbol": feature.get("gene", None),
            "product": feature.get("product", ""),
            "ec_numbers": None,
            "go_terms": None,
            "kegg_ids": None,
            "cog_ids": None,
            "cog_categories": None,
            "protein_id": None,
            "dbxref": None,
            "source": "Bakta",
            "score": None,
            "phase": feature.get("frame", None)
        }

        # Extract EC numbers
        if "db_xrefs" in feature:
            ec_nums = [x.replace("EC:", "") for x in feature["db_xrefs"] if x.startswith("EC:")]
            if ec_nums:
                annotation["ec_numbers"] = ",".join(ec_nums)

            # Extract GO terms
            go_terms = [x for x in feature["db_xrefs"] if x.startswith("GO:")]
            if go_terms:
                annotation["go_terms"] = ",".join(go_terms)

            # Extract KEGG IDs
            kegg_ids = [x.replace("KEGG:", "") for x in feature["db_xrefs"] if x.startswith("KEGG:")]
            if kegg_ids:
                annotation["kegg_ids"] = ",".join(kegg_ids)

            # Extract COG IDs
            cog_ids = [x for x in feature["db_xrefs"] if x.startswith("COG")]
            if cog_ids:
                annotation["cog_ids"] = ",".join(cog_ids)

        annotations.append(annotation)

    return {
        "genome_info": genome_info,
        "annotations": annotations
    }


def import_to_database(data: dict, db_path: Path):
    """Import annotations into DuckDB database."""
    conn = duckdb.connect(str(db_path))

    genome_info = data["genome_info"]
    annotations = data["annotations"]

    print(f"Importing {len(annotations)} annotations for {genome_info['organism_name']}...")
    print()

    # Check if genome already exists
    existing = conn.execute("""
        SELECT COUNT(*) FROM genome_annotations
        WHERE genome_id = ?
    """, [genome_info["genome_id"]]).fetchone()[0]

    if existing > 0:
        print(f"WARNING: {existing} existing annotations for {genome_info['genome_id']}")
        print("Deleting existing annotations to replace with Bakta annotations...")
        conn.execute("DELETE FROM genome_annotations WHERE genome_id = ?",
                    [genome_info["genome_id"]])
        print(f"Deleted {existing} existing annotations")
    print()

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

    print()
    print("✓ Import complete!")
    print()


def main():
    """Main import function."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--bakta-json", type=Path, default=DEFAULT_BAKTA_JSON,
        help=f"Bakta JSON output for SAMN02604258 (default: {DEFAULT_BAKTA_JSON})",
    )
    parser.add_argument(
        "--db-path", type=Path, default=DEFAULT_DB_PATH,
        help=f"Target DuckDB database (default: {DEFAULT_DB_PATH})",
    )
    args = parser.parse_args()
    bakta_json = args.bakta_json
    db_path = args.db_path

    # Check inputs
    if not bakta_json.exists():
        print(f"ERROR: Bakta JSON file not found: {bakta_json}")
        print("Please run the annotation script first:")
        print("  uv run python scripts/annotate_am1_with_bakta.py")
        return 1

    if not db_path.exists():
        print(f"ERROR: Database not found: {db_path}")
        return 1

    # Parse and import
    print("Parsing Bakta JSON output...")
    data = parse_bakta_json(bakta_json)

    print(f"Found {len(data['annotations'])} annotations")
    print()

    import_to_database(data, db_path)

    # Verify import
    conn = duckdb.connect(str(db_path))
    count = conn.execute("""
        SELECT COUNT(*) FROM genome_annotations
        WHERE genome_id = 'SAMN02604258'
    """).fetchone()[0]
    conn.close()

    print(f"Verification: {count} annotations in database for SAMN02604258")
    print()
    print("Next step: Re-run curated lanthanide gene analysis:")
    print("  uv run python scripts/generate_am1_lanthanide_genes_curated.py")
    return 0


if __name__ == "__main__":
    exit(main())
