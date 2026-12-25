"""
Generate KO-to-GO mappings from Bakta genome annotations.

Extracts KO (KEGG Orthology) to GO (Gene Ontology) mappings from
Bakta-annotated genomes. Provides organism-specific, empirical mappings
based on methylotroph genome data.

Usage:
    uv run python scripts/generate_ko_to_go_map_bakta.py
"""

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict

import yaml


def extract_ko_go_from_bakta(bakta_dir: Path) -> Dict[str, Dict]:
    """
    Extract KO-to-GO mappings from Bakta JSON annotations.

    Args:
        bakta_dir: Directory containing Bakta annotation subdirectories

    Returns:
        Dict mapping KO IDs to GO term information with support counts

    Example:
        >>> from pathlib import Path
        >>> # Mock test - actual test requires real Bakta files
        >>> bakta_dir = Path("data/processed/bakta_annotations")
        >>> result = extract_ko_go_from_bakta(bakta_dir)
        >>> isinstance(result, dict)
        True
    """
    # Track KO -> GO associations with counts
    ko_to_go_counts = defaultdict(lambda: defaultdict(int))
    # Track which genomes support each KO
    ko_to_genomes = defaultdict(set)
    # Track total genes supporting each KO-GO pair
    ko_go_to_genes = defaultdict(lambda: defaultdict(int))

    genomes_processed = 0

    # Iterate through all genome directories
    for genome_dir in sorted(bakta_dir.glob("SAMN*/")):
        # Look for JSON annotation file
        json_files = list(genome_dir.glob("*.json"))

        if not json_files:
            print(f"Warning: No JSON file found in {genome_dir.name}")
            continue

        json_file = json_files[0]
        genomes_processed += 1

        try:
            with open(json_file) as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            print(f"Error parsing {json_file}: {e}")
            continue

        # Extract features
        features = data.get("features", [])

        for feature in features:
            db_xrefs = feature.get("db_xrefs", [])

            if not db_xrefs:
                continue

            # Extract KO IDs (format: KEGG:Kxxxxx)
            ko_ids = []
            for xref in db_xrefs:
                if xref.startswith("KEGG:K"):
                    ko_id = xref.replace("KEGG:", "")
                    ko_ids.append(ko_id)

            # Extract GO terms (format: GO:xxxxxxx)
            go_terms = [xref for xref in db_xrefs if xref.startswith("GO:")]

            # Associate GO terms with KO IDs
            for ko_id in ko_ids:
                ko_to_genomes[ko_id].add(genome_dir.name)

                for go_term in go_terms:
                    ko_to_go_counts[ko_id][go_term] += 1
                    ko_go_to_genes[ko_id][go_term] += 1

    # Convert to structured output
    ko_to_go_map = {}

    for ko_id in sorted(ko_to_go_counts.keys()):
        go_data = ko_to_go_counts[ko_id]

        go_terms_list = []
        for go_id in sorted(go_data.keys()):
            go_terms_list.append({
                "go_id": go_id,
                "support_genomes": len(ko_to_genomes[ko_id]),
                "support_genes": ko_go_to_genes[ko_id][go_id]
            })

        ko_to_go_map[ko_id] = {
            "go_terms": go_terms_list,
            "total_go_terms": len(go_terms_list)
        }

    return {
        "ko_to_go_map": ko_to_go_map,
        "genomes_processed": genomes_processed,
        "unique_ko_count": len(ko_to_go_map),
        "unique_go_count": len(set(
            go_id
            for ko_data in ko_to_go_counts.values()
            for go_id in ko_data.keys()
        ))
    }


def write_yaml_output(data: Dict, output_path: Path) -> None:
    """
    Write KO-to-GO mapping to YAML file.

    Args:
        data: Mapping data with metadata
        output_path: Path to output YAML file
    """
    with open(output_path, 'w') as f:
        yaml.dump(data, f, sort_keys=False, default_flow_style=False)

    print(f"✓ Wrote YAML output to: {output_path}")


def write_tsv_output(ko_to_go_map: Dict, output_path: Path) -> None:
    """
    Write KO-to-GO mapping to TSV file.

    Args:
        ko_to_go_map: KO to GO mapping dictionary
        output_path: Path to output TSV file
    """
    with open(output_path, 'w') as f:
        # Write header
        f.write("ko_id\tgo_terms\tgo_count\tsupport_genes\n")

        # Write data rows
        for ko_id in sorted(ko_to_go_map.keys()):
            ko_data = ko_to_go_map[ko_id]
            go_terms = ko_data["go_terms"]

            # Format GO terms as comma-separated list
            go_ids = [gt["go_id"] for gt in go_terms]
            go_terms_str = ",".join(go_ids)

            # Total gene support (sum across all GO terms)
            total_support = sum(gt["support_genes"] for gt in go_terms)

            f.write(f"{ko_id}\t{go_terms_str}\t{ko_data['total_go_terms']}\t{total_support}\n")

    print(f"✓ Wrote TSV output to: {output_path}")


def main():
    """Generate KO-to-GO mappings from Bakta annotations."""
    # Set up paths
    project_root = Path(__file__).parent.parent
    bakta_dir = project_root / "data" / "processed" / "bakta_annotations"
    output_dir = project_root / "data" / "references"

    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)

    # Output file paths
    yaml_output = output_dir / "ko_to_go_map_bakta.yaml"
    tsv_output = output_dir / "ko_to_go_map_bakta.tsv"

    print("=" * 60)
    print("Generating KO-to-GO mappings from Bakta annotations")
    print("=" * 60)

    # Check if Bakta directory exists
    if not bakta_dir.exists():
        print(f"Error: Bakta directory not found: {bakta_dir}")
        return

    # Extract mappings
    print(f"\nScanning Bakta annotations in: {bakta_dir}")
    result = extract_ko_go_from_bakta(bakta_dir)

    ko_to_go_map = result["ko_to_go_map"]
    genomes_processed = result["genomes_processed"]
    unique_ko_count = result["unique_ko_count"]
    unique_go_count = result["unique_go_count"]

    print(f"\n✓ Processed {genomes_processed} genomes")
    print(f"✓ Found {unique_ko_count} unique KO IDs")
    print(f"✓ Found {unique_go_count} unique GO terms")

    # Prepare output data with metadata
    output_data = {
        "metadata": {
            "source": "Bakta genome annotations",
            "genomes_analyzed": genomes_processed,
            "total_ko_entries": unique_ko_count,
            "total_go_terms": unique_go_count,
            "date_generated": datetime.now().strftime("%Y-%m-%d"),
            "description": "KO-to-GO mappings extracted from methylotroph genome annotations"
        },
        "ko_to_go": ko_to_go_map
    }

    # Write outputs
    print("\nWriting output files...")
    write_yaml_output(output_data, yaml_output)
    write_tsv_output(ko_to_go_map, tsv_output)

    # Print sample entries
    if ko_to_go_map:
        print("\nSample entries:")
        for i, ko_id in enumerate(sorted(ko_to_go_map.keys())[:3]):
            ko_data = ko_to_go_map[ko_id]
            print(f"  {ko_id}: {ko_data['total_go_terms']} GO terms")
            for go_term in ko_data["go_terms"][:2]:
                print(f"    - {go_term['go_id']} (genes: {go_term['support_genes']}, genomes: {go_term['support_genomes']})")

    print("\n" + "=" * 60)
    print("✓ Bakta mapping generation complete")
    print("=" * 60)


if __name__ == "__main__":
    main()
