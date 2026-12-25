#!/usr/bin/env python
"""
Generate CURATED lanthanide utilization genes table for M. extorquens AM1.

This script generates analysis based on expert-curated data from UniProt
for M. extorquens AM1 lanthanide-related proteins.

Curated proteins from UniProt:
- C5ATJ3: XoxF - PQQ-dependent methanol dehydrogenase
- C5AXV8: ExaF - Lanthanide-dependent ethanol dehydrogenase
- C5B120: XoxF - Lanthanide-dependent methanol dehydrogenase (EC 1.1.2.10)
- C5B164: LanM - Lanmodulin (lanthanide-binding protein)
- P16027: MxaF - Methanol dehydrogenase [cytochrome c] subunit 1 (EC 1.1.2.7)

Usage:
    uv run python scripts/generate_am1_lanthanide_genes_curated.py
"""

import json
from pathlib import Path
import duckdb



# Curated gene data from UniProt
CURATED_GENES = {
    "C5ATJ3": {
        "gene_symbol": "xoxF",
        "product": "XoxF",
        "ec_numbers": None,
        "go_terms": "GO:0016020,GO:0005509,GO:0016614,GO:0070968",
        "chebi_terms": "CHEBI:29108 (Ca(2+)); CHEBI:58442 (pyrroloquinoline quinone)",
        "notes": "PQQ-dependent methanol dehydrogenase"
    },
    "C5AXV8": {
        "gene_symbol": "exaF",
        "product": "Lanthanide-dependent ethanol dehydrogenase",
        "ec_numbers": "1.1.2.-",
        "go_terms": "GO:0016020,GO:0030288,GO:0005509,GO:0016614",
        "chebi_terms": "CHEBI:49701 (La(3+)); CHEBI:58442 (pyrroloquinoline quinone); CHEBI:229785 (Nd(3+))",
        "notes": "ExaF - lanthanide-dependent ADH"
    },
    "C5B120": {
        "gene_symbol": "xoxF",
        "product": "Lanthanide-dependent methanol dehydrogenase",
        "ec_numbers": "1.1.2.10",
        "go_terms": "GO:0016020,GO:0030288,GO:0005509,GO:0016614,GO:0015945",
        "chebi_terms": "CHEBI:49701 (La(3+)); CHEBI:229785 (Nd(3+)); CHEBI:58442 (pyrroloquinoline quinone)",
        "notes": "Primary lanthanide-dependent MDH"
    },
    "C5B164": {
        "gene_symbol": "lanM",
        "product": "Lanmodulin",
        "ec_numbers": None,
        "go_terms": "GO:0042597,GO:0005509",
        "chebi_terms": None,
        "notes": "Lanthanide-binding protein"
    },
    "P16027": {
        "gene_symbol": "mxaF",
        "product": "Methanol dehydrogenase [cytochrome c] subunit 1",
        "ec_numbers": "1.1.2.7",
        "go_terms": "GO:0030288,GO:0005886,GO:0052933,GO:0005509,GO:0015945",
        "chebi_terms": "CHEBI:58442 (pyrroloquinoline quinone); CHEBI:29108 (Ca(2+))",
        "notes": "Calcium-dependent MDH (comparison)"
    }
}


def format_go_terms(go_terms: str) -> str:
    """Format GO terms as CURIEs."""
    if not go_terms:
        return ""
    terms = go_terms.split(",")
    formatted = []
    for term in terms:
        term = term.strip()
        if term and not term.startswith("GO:"):
            formatted.append(f"GO:{term}")
        else:
            formatted.append(term)
    return ",".join(formatted)


def find_gene_in_genome(gene_symbol: str, product: str, uniprot_id: str, gene_data: dict) -> tuple:
    """
    Find gene in AM1 genome by symbol or product.

    Returns tuple: (gene_dict, status, search_method)
    - status: "FOUND", "CANDIDATE", or "NOT_FOUND"
    - search_method: description of how it was found
    """
    conn = duckdb.connect('data/processed/microgrow.duckdb')

    # Try by gene symbol first
    result = conn.execute("""
        SELECT locus_tag, gene_symbol, product, ec_numbers, go_terms, kegg_ids, cog_ids
        FROM genome_annotations
        WHERE genome_id = 'SAMN02604258'
        AND (gene_symbol = ? OR gene_symbol = ?)
        AND LOWER(feature_type) = 'cds'
        LIMIT 1
    """, [gene_symbol, gene_symbol.lower()]).fetchdf()

    if not result.empty:
        gene_dict = result.iloc[0].to_dict()
        if gene_dict.get('go_terms'):
            gene_dict['go_terms'] = format_go_terms(gene_dict['go_terms'])
        conn.close()
        return (gene_dict, "FOUND", "Gene symbol match")

    # Try by product match
    result = conn.execute("""
        SELECT locus_tag, gene_symbol, product, ec_numbers, go_terms, kegg_ids, cog_ids
        FROM genome_annotations
        WHERE genome_id = 'SAMN02604258'
        AND LOWER(feature_type) = 'cds'
        AND LOWER(product) LIKE ?
        LIMIT 1
    """, [f"%{product.lower()}%"]).fetchdf()

    if not result.empty:
        gene_dict = result.iloc[0].to_dict()
        if gene_dict.get('go_terms'):
            gene_dict['go_terms'] = format_go_terms(gene_dict['go_terms'])
        conn.close()
        return (gene_dict, "FOUND", "Product match")

    # Special case for mxaF/moxF - search for methanol dehydrogenase cytochrome c
    if gene_symbol.lower() in ['mxaf', 'moxf']:
        result = conn.execute("""
            SELECT locus_tag, gene_symbol, product, ec_numbers, go_terms, kegg_ids, cog_ids
            FROM genome_annotations
            WHERE genome_id = 'SAMN02604258'
            AND LOWER(feature_type) = 'cds'
            AND LOWER(product) LIKE '%methanol dehydrogenase%cytochrome%'
            LIMIT 1
        """).fetchdf()

        if not result.empty:
            gene_dict = result.iloc[0].to_dict()
            if gene_dict.get('go_terms'):
                gene_dict['go_terms'] = format_go_terms(gene_dict['go_terms'])
            conn.close()
            return (gene_dict, "FOUND", "Product keyword match (methanol dehydrogenase cytochrome c)")

    # Special aggressive searches for specific genes
    if uniprot_id == "C5B164" and gene_symbol == "lanM":
        # Search for EF-hand domain proteins (lanmodulin characteristic)
        result = conn.execute("""
            SELECT locus_tag, gene_symbol, product, ec_numbers, go_terms, kegg_ids, cog_ids
            FROM genome_annotations
            WHERE genome_id = 'SAMN02604258'
            AND LOWER(product) LIKE '%ef-hand%'
            LIMIT 1
        """).fetchdf()

        if not result.empty:
            gene_dict = result.iloc[0].to_dict()
            if gene_dict.get('go_terms'):
                gene_dict['go_terms'] = format_go_terms(gene_dict['go_terms'])
            conn.close()
            return (gene_dict, "CANDIDATE", "EF-hand domain (potential lanmodulin)")

    if uniprot_id == "C5AXV8" and gene_symbol == "exaF":
        # Search for alcohol dehydrogenases near xoxF
        # First get xoxF location
        xoxf_loc = conn.execute("""
            SELECT contig_id, start_pos, end_pos
            FROM genome_annotations
            WHERE genome_id = 'SAMN02604258'
            AND locus_tag = 'MEAM_01710'
        """).fetchone()

        if xoxf_loc:
            # Search for alcohol/ethanol dehydrogenases within 20kb
            result = conn.execute("""
                SELECT locus_tag, gene_symbol, product, ec_numbers, go_terms, kegg_ids, cog_ids
                FROM genome_annotations
                WHERE genome_id = 'SAMN02604258'
                AND contig_id = ?
                AND start_pos BETWEEN ? AND ?
                AND (
                    LOWER(product) LIKE '%ethanol dehydrogenase%'
                    OR LOWER(product) LIKE '%alcohol dehydrogenase%'
                )
                AND locus_tag != 'JKFIOO_14125'
                LIMIT 1
            """, [xoxf_loc[0], xoxf_loc[1] - 20000, xoxf_loc[2] + 20000]).fetchdf()

            if not result.empty:
                gene_dict = result.iloc[0].to_dict()
                if gene_dict.get('go_terms'):
                    gene_dict['go_terms'] = format_go_terms(gene_dict['go_terms'])
                conn.close()
                return (gene_dict, "CANDIDATE", "Alcohol dehydrogenase near xoxF")

    conn.close()
    return (None, "NOT_FOUND", "No match found")


def main():
    """Generate curated lanthanide genes table for M. extorquens AM1."""
    # Create output directory
    output_dir = Path("outputs/lanthanide_genes")
    output_dir.mkdir(parents=True, exist_ok=True)

    # M. extorquens AM1 genome ID
    organism = "SAMN02604258"

    print(f"Generating CURATED lanthanide genes table for M. extorquens AM1 ({organism})...")
    print()
    print("NOTE: Curated mode uses expert-validated data from UniProt")
    print("      Only genes with experimental evidence and detailed annotations")
    print()

    # Map UniProt entries to genome locus tags
    all_genes = []

    print("Mapping UniProt entries to genome locus tags:")
    print()
    for uniprot_id, gene_data in CURATED_GENES.items():
        gene_symbol = gene_data["gene_symbol"]
        product = gene_data["product"]

        genome_gene, status, search_method = find_gene_in_genome(gene_symbol, product, uniprot_id, gene_data)

        if genome_gene:
            # Merge UniProt curated data with genome annotation
            merged_gene = {
                **genome_gene,
                "uniprot_id": uniprot_id,
                "curated_go_terms": gene_data["go_terms"],
                "chebi_terms": gene_data["chebi_terms"],
                "curated_ec": gene_data["ec_numbers"],
                "notes": gene_data["notes"],
                "confidence": "CURATED",
                "status": status,
                "search_method": search_method
            }
            all_genes.append(merged_gene)

            if status == "FOUND":
                print(f"  ✓ {uniprot_id} ({gene_symbol}): {genome_gene['locus_tag']} - {search_method}")
            elif status == "CANDIDATE":
                print(f"  ? {uniprot_id} ({gene_symbol}): {genome_gene['locus_tag']} - {search_method}")
        else:
            # Gene not found - still add to list with status
            merged_gene = {
                "uniprot_id": uniprot_id,
                "locus_tag": None,
                "gene_symbol": gene_symbol,
                "product": product,
                "ec_numbers": None,
                "go_terms": None,
                "kegg_ids": None,
                "cog_ids": None,
                "curated_go_terms": gene_data["go_terms"],
                "chebi_terms": gene_data["chebi_terms"],
                "curated_ec": gene_data["ec_numbers"],
                "notes": gene_data["notes"],
                "confidence": "CURATED",
                "status": "NOT_FOUND",
                "search_method": search_method
            }
            all_genes.append(merged_gene)
            print(f"  ✗ {uniprot_id} ({gene_symbol}): NOT FOUND - {search_method}")

    print()
    found_count = sum(1 for g in all_genes if g['status'] == 'FOUND')
    candidate_count = sum(1 for g in all_genes if g['status'] == 'CANDIDATE')
    not_found_count = sum(1 for g in all_genes if g['status'] == 'NOT_FOUND')

    print(f"Found: {found_count} genes")
    print(f"Candidates: {candidate_count} genes")
    print(f"Not found: {not_found_count} genes")
    print()

    # Generate markdown report
    print("Generating markdown report (curated genes)...")
    output_file = output_dir / "lanthanide_genes_am1_curated.md"

    with open(output_file, 'w') as f:
        f.write(f"# Curated Lanthanide Utilization Genes: {organism}\n\n")
        f.write("**Data Source:** Expert-curated from UniProt\n\n")
        f.write("## Summary\n\n")
        f.write(f"- **Total Curated Proteins**: {len(CURATED_GENES)} (UniProt)\n")
        f.write(f"- **Found in Genome**: {found_count}\n")
        f.write(f"- **Candidates**: {candidate_count}\n")
        f.write(f"- **Not Found**: {not_found_count}\n")
        f.write("- **Confidence**: CURATED (expert-validated)\n\n")

        f.write("## All Curated Genes\n\n")
        f.write("| Status | UniProt | Locus Tag | Gene | Product | EC Number | GO Terms (Curated) | CHEBI Terms | Search Method |\n")
        f.write("|--------|---------|-----------|------|---------|-----------|-------------------|-------------|---------------|\n")

        for gene in all_genes:
            status_icon = "✓" if gene['status'] == 'FOUND' else ("?" if gene['status'] == 'CANDIDATE' else "✗")
            status_text = f"{status_icon} {gene['status']}"
            uniprot = gene['uniprot_id']
            locus = gene['locus_tag'] or '-'
            symbol = gene['gene_symbol'] or '-'
            product = gene['product'][:50] + '...' if len(gene['product']) > 50 else gene['product']
            ec = gene['curated_ec'] or gene.get('ec_numbers') or '-'
            go = gene['curated_go_terms'][:50] + '...' if gene['curated_go_terms'] and len(gene['curated_go_terms']) > 50 else gene['curated_go_terms'] or '-'
            chebi = gene['chebi_terms'][:30] + '...' if gene['chebi_terms'] and len(gene['chebi_terms']) > 30 else gene['chebi_terms'] or '-'
            method = gene['search_method']

            f.write(f"| {status_text} | {uniprot} | {locus} | {symbol} | {product} | {ec} | {go} | {chebi} | {method} |\n")

        f.write("\n## Detailed Annotations\n\n")
        for gene in all_genes:
            if gene['locus_tag']:
                f.write(f"### {gene['uniprot_id']}: {gene['gene_symbol']} ({gene['locus_tag']}) - {gene['status']}\n\n")
            else:
                f.write(f"### {gene['uniprot_id']}: {gene['gene_symbol']} - {gene['status']}\n\n")

            f.write(f"**Product:** {gene['product']}\n\n")
            f.write(f"**Notes:** {gene['notes']}\n\n")
            f.write(f"**Search Method:** {gene['search_method']}\n\n")

            f.write("**Curated Annotations (UniProt):**\n")
            if gene['curated_ec']:
                f.write(f"- EC Number: {gene['curated_ec']}\n")
            if gene['curated_go_terms']:
                f.write(f"- GO Terms: {gene['curated_go_terms']}\n")
            if gene['chebi_terms']:
                f.write(f"- CHEBI Terms: {gene['chebi_terms']}\n")

            if gene['locus_tag']:
                f.write("\n**Genome Annotations:**\n")
                if gene.get('ec_numbers'):
                    f.write(f"- EC Number: {gene['ec_numbers']}\n")
                if gene.get('go_terms'):
                    f.write(f"- GO Terms: {gene['go_terms']}\n")
                if gene.get('kegg_ids'):
                    f.write(f"- KEGG IDs: {gene['kegg_ids']}\n")
                if gene.get('cog_ids'):
                    f.write(f"- COG IDs: {gene['cog_ids']}\n")
            else:
                f.write("\n*No genome annotation available*\n")
            f.write("\n")

        f.write("## References\n\n")
        f.write("- UniProt Consortium. Universal Protein Resource (UniProt)\n")
        f.write("- Good et al. 2016. *ISME J* (XoxF characterization)\n")
        f.write("- Cotruvo et al. 2019. *J Am Chem Soc* (Lanmodulin)\n")
        f.write("- Nakagawa et al. 2012. *Nature Chem* (Lanthanide mechanism)\n\n")

    print(f"  ✓ Saved to {output_file}")
    print()

    # Generate JSON export
    print("Generating JSON export (curated genes)...")
    output_file = output_dir / "lanthanide_genes_am1_curated.json"

    output_data = {
        "organism": organism,
        "source": "UniProt expert-curated",
        "summary": {
            "total_curated": len(CURATED_GENES),
            "found": found_count,
            "candidate": candidate_count,
            "not_found": not_found_count
        },
        "genes": all_genes
    }

    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)

    print(f"  ✓ Saved to {output_file}")
    print()

    # Generate TSV export
    print("Generating TSV export (curated genes)...")
    output_file = output_dir / "lanthanide_genes_am1_curated.tsv"

    with open(output_file, 'w') as f:
        # Header
        f.write("\t".join([
            "Status",
            "UniProt_ID",
            "Locus_Tag",
            "Gene_Symbol",
            "Product",
            "Curated_EC",
            "Genome_EC",
            "Curated_GO_Terms",
            "Genome_GO_Terms",
            "CHEBI_Terms",
            "KEGG_ID",
            "COG_ID",
            "Notes",
            "Search_Method",
            "Confidence"
        ]) + "\n")

        # Data rows
        for gene in all_genes:
            row = [
                gene['status'],
                gene['uniprot_id'],
                gene['locus_tag'] or '',
                gene['gene_symbol'] or '',
                gene['product'],
                gene['curated_ec'] or '',
                gene.get('ec_numbers') or '',
                gene['curated_go_terms'] or '',
                gene.get('go_terms') or '',
                gene['chebi_terms'] or '',
                gene.get('kegg_ids') or '',
                gene.get('cog_ids') or '',
                gene['notes'],
                gene['search_method'],
                'CURATED'
            ]
            f.write("\t".join(row) + "\n")

    print(f"  ✓ Saved to {output_file}")
    print()

    print("✓ Curated analysis complete!")
    print()
    print(f"Output files saved to: {output_dir}/")
    print()
    print("All curated genes:")
    for gene in all_genes:
        status_icon = "✓" if gene['status'] == 'FOUND' else ("?" if gene['status'] == 'CANDIDATE' else "✗")
        locus = gene['locus_tag'] or 'N/A'
        print(f"  {status_icon} {gene['uniprot_id']} ({gene['gene_symbol']}): {locus} - {gene['search_method']}")


if __name__ == "__main__":
    main()
