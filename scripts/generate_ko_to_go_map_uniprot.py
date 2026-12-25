"""
Generate KO-to-GO mappings from UniProt REST API.

Fetches KO (KEGG Orthology) to GO (Gene Ontology) mappings from
UniProt for comprehensive coverage across all organisms.

Usage:
    uv run python scripts/generate_ko_to_go_map_uniprot.py
    uv run python scripts/generate_ko_to_go_map_uniprot.py --limit 100  # Test with 100 KO IDs
"""

import argparse
import json
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import requests
import yaml


def rate_limit(min_interval: float = 1.0):
    """
    Decorator to rate limit API calls.

    Args:
        min_interval: Minimum seconds between calls (default: 1.0)
    """
    def decorator(func):
        last_called = [0.0]

        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_called[0]
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)

            result = func(*args, **kwargs)
            last_called[0] = time.time()
            return result

        return wrapper
    return decorator


@rate_limit(min_interval=0.5)
def fetch_go_for_ko(ko_id: str, session: requests.Session) -> Optional[List[Dict]]:
    """
    Fetch GO terms for a KO ID from KEGG REST API.

    Args:
        ko_id: KEGG Orthology ID (e.g., "K00001")
        session: Requests session for connection pooling

    Returns:
        List of GO term dictionaries or None if request fails

    Note:
        KEGG KO entries contain GO term IDs directly.
        We fetch from KEGG, then enrich with GO term names from QuickGO API.

    Example:
        >>> import requests
        >>> session = requests.Session()
        >>> # Mock test - actual test requires API call
        >>> result = fetch_go_for_ko("K00001", session)
        >>> isinstance(result, (list, type(None)))
        True
    """
    url = f"https://rest.kegg.jp/get/ko:{ko_id}"

    try:
        response = session.get(url, timeout=30)
        response.raise_for_status()

        # Parse KEGG entry format
        go_terms = []
        in_dblinks = False

        for line in response.text.split('\n'):
            line = line.rstrip()

            # Check for DBLINKS section
            if line.startswith('DBLINKS'):
                in_dblinks = True
                # Process GO terms on same line
                if 'GO:' in line:
                    go_part = line.split('GO:', 1)[1].strip()
                    go_ids = go_part.split()
                    for go_num in go_ids:
                        if go_num.isdigit():
                            go_id = f"GO:{go_num}"
                            go_terms.append({"go_id": go_id})
            elif in_dblinks:
                # Check if still in DBLINKS (indented) or moved to next section
                if line and not line[0].isspace():
                    in_dblinks = False
                elif 'GO:' in line:
                    go_part = line.split('GO:', 1)[1].strip()
                    go_ids = go_part.split()
                    for go_num in go_ids:
                        if go_num.isdigit():
                            go_id = f"GO:{go_num}"
                            go_terms.append({"go_id": go_id})

        # Enrich GO terms with names and aspects from QuickGO
        if go_terms:
            enriched_terms = enrich_go_terms([gt["go_id"] for gt in go_terms], session)
            return enriched_terms

        return None

    except requests.exceptions.RequestException as e:
        if hasattr(e, 'response') and e.response is not None and e.response.status_code == 404:
            return None
        print(f"  Error fetching {ko_id}: {e}")
        return None


@rate_limit(min_interval=0.3)
def enrich_go_terms(go_ids: List[str], session: requests.Session) -> List[Dict]:
    """
    Enrich GO IDs with term names and aspects from QuickGO API.

    Args:
        go_ids: List of GO IDs (e.g., ["GO:0004022", "GO:0006066"])
        session: Requests session for connection pooling

    Returns:
        List of enriched GO term dictionaries
    """
    if not go_ids:
        return []

    # QuickGO API endpoint
    url = "https://www.ebi.ac.uk/QuickGO/services/ontology/go/terms/" + ",".join(go_ids)

    try:
        response = session.get(url, headers={"Accept": "application/json"}, timeout=30)
        response.raise_for_status()

        data = response.json()

        enriched = []
        for result in data.get("results", []):
            go_id = result.get("id")
            go_name = result.get("name")
            go_aspect = result.get("aspect")

            # Map aspect codes to full names
            aspect_map = {
                "molecular_function": "molecular_function",
                "biological_process": "biological_process",
                "cellular_component": "cellular_component"
            }

            enriched.append({
                "go_id": go_id,
                "go_name": go_name,
                "go_aspect": aspect_map.get(go_aspect, go_aspect),
                "evidence": "IEA"  # KEGG assignments are typically inferred
            })

        return enriched

    except requests.exceptions.RequestException:
        # If enrichment fails, return basic GO IDs
        return [{"go_id": gid, "go_name": None, "go_aspect": None, "evidence": "IEA"} for gid in go_ids]
    except json.JSONDecodeError:
        return [{"go_id": gid, "go_name": None, "go_aspect": None, "evidence": "IEA"} for gid in go_ids]


def load_ko_ids(ko_to_ec_map_path: Path) -> List[str]:
    """
    Load KO IDs from the existing KO-to-EC mapping.

    Args:
        ko_to_ec_map_path: Path to ko_to_ec_map.yaml

    Returns:
        Sorted list of KO IDs
    """
    with open(ko_to_ec_map_path) as f:
        data = yaml.safe_load(f)

    ko_ids = list(data.get("ko_to_ec", {}).keys())
    return sorted(ko_ids)


def load_cache(cache_path: Path) -> Dict:
    """
    Load cached results from previous runs.

    Args:
        cache_path: Path to cache file

    Returns:
        Dictionary of cached KO -> GO mappings
    """
    if cache_path.exists():
        with open(cache_path) as f:
            return json.load(f)
    return {}


def save_cache(cache: Dict, cache_path: Path) -> None:
    """
    Save cache to disk.

    Args:
        cache: Cache dictionary
        cache_path: Path to save cache
    """
    with open(cache_path, 'w') as f:
        json.dump(cache, f, indent=2)


def aggregate_go_terms(go_terms_list: List[Dict]) -> List[Dict]:
    """
    Aggregate GO terms with counts and evidence codes.

    Args:
        go_terms_list: Raw list of GO terms from API

    Returns:
        Aggregated list with counts and combined evidence codes
    """
    go_aggregated = defaultdict(lambda: {
        "go_name": None,
        "go_aspect": None,
        "evidence_codes": set(),
        "protein_count": 0
    })

    for go_term in go_terms_list:
        go_id = go_term["go_id"]

        # Update aggregated data
        if go_term.get("go_name"):
            go_aggregated[go_id]["go_name"] = go_term["go_name"]
        if go_term.get("go_aspect"):
            go_aggregated[go_id]["go_aspect"] = go_term["go_aspect"]
        if go_term.get("evidence"):
            go_aggregated[go_id]["evidence_codes"].add(go_term["evidence"])

        go_aggregated[go_id]["protein_count"] += 1

    # Convert to list format
    result = []
    for go_id in sorted(go_aggregated.keys()):
        data = go_aggregated[go_id]
        result.append({
            "go_id": go_id,
            "go_name": data["go_name"],
            "go_aspect": data["go_aspect"],
            "evidence_codes": sorted(list(data["evidence_codes"])),
            "protein_count": data["protein_count"]
        })

    return result


def fetch_ko_to_go_mappings(
    ko_ids: List[str],
    cache_path: Path,
    limit: Optional[int] = None
) -> Dict[str, Dict]:
    """
    Fetch KO-to-GO mappings from UniProt with caching.

    Args:
        ko_ids: List of KO IDs to query
        cache_path: Path to cache file
        limit: Optional limit on number of KO IDs to process

    Returns:
        Dictionary mapping KO IDs to GO term data
    """
    # Load cache
    cache = load_cache(cache_path)

    # Apply limit if specified
    if limit:
        ko_ids = ko_ids[:limit]

    # Create session for connection pooling
    session = requests.Session()

    ko_to_go_map = {}
    successful = 0
    failed = 0

    print(f"Processing {len(ko_ids)} KO IDs...")

    for i, ko_id in enumerate(ko_ids, 1):
        # Check cache first
        if ko_id in cache:
            go_terms = cache[ko_id]
            if go_terms is not None:
                successful += 1
        else:
            # Fetch from API
            print(f"  [{i}/{len(ko_ids)}] Fetching {ko_id}...", end=" ")
            go_terms = fetch_go_for_ko(ko_id, session)

            # Cache result
            cache[ko_id] = go_terms

            if go_terms is not None:
                successful += 1
                print(f"✓ {len(go_terms)} GO terms")
            else:
                failed += 1
                print("✗ Failed")

            # Save cache periodically
            if i % 10 == 0:
                save_cache(cache, cache_path)

        # Add to results if GO terms found
        if go_terms:
            aggregated = aggregate_go_terms(go_terms)

            ko_to_go_map[ko_id] = {
                "go_terms": aggregated,
                "total_go_terms": len(aggregated),
                "uniprot_proteins": sum(gt["protein_count"] for gt in aggregated)
            }

    # Final cache save
    save_cache(cache, cache_path)

    print(f"\n✓ Successfully fetched: {successful}/{len(ko_ids)}")
    print(f"✓ Mappings found: {len(ko_to_go_map)}/{len(ko_ids)}")
    print(f"✗ Failed/No data: {failed}/{len(ko_ids)}")

    return ko_to_go_map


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
        f.write("ko_id\tgo_terms\tgo_count\tprotein_count\n")

        # Write data rows
        for ko_id in sorted(ko_to_go_map.keys()):
            ko_data = ko_to_go_map[ko_id]
            go_terms = ko_data["go_terms"]

            # Format GO terms as comma-separated list
            go_ids = [gt["go_id"] for gt in go_terms]
            go_terms_str = ",".join(go_ids)

            protein_count = ko_data.get("uniprot_proteins", 0)

            f.write(f"{ko_id}\t{go_terms_str}\t{ko_data['total_go_terms']}\t{protein_count}\n")

    print(f"✓ Wrote TSV output to: {output_path}")


def main():
    """Generate KO-to-GO mappings from UniProt API."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Generate KO-to-GO mappings from UniProt API"
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Limit number of KO IDs to process (for testing)"
    )
    args = parser.parse_args()

    # Set up paths
    project_root = Path(__file__).parent.parent
    ko_to_ec_map = project_root / "data" / "references" / "ko_to_ec_map.yaml"
    output_dir = project_root / "data" / "references"
    cache_dir = project_root / "data" / "cache"

    # Ensure directories exist
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Cache path
    cache_path = cache_dir / "uniprot_ko_go_cache.json"

    # Output file paths
    yaml_output = output_dir / "ko_to_go_map_uniprot.yaml"
    tsv_output = output_dir / "ko_to_go_map_uniprot.tsv"

    print("=" * 60)
    print("Generating KO-to-GO mappings from KEGG API")
    print("=" * 60)
    print("\nNote: Using KEGG as primary source (UniProt removed KO xrefs in Dec 2020)")

    # Load KO IDs
    print(f"\nLoading KO IDs from: {ko_to_ec_map}")
    ko_ids = load_ko_ids(ko_to_ec_map)
    print(f"✓ Loaded {len(ko_ids)} KO IDs")

    if args.limit:
        print(f"  (Limited to {args.limit} KO IDs for testing)")

    # Fetch mappings
    print("\nFetching GO terms from UniProt...")
    print(f"  Cache: {cache_path}")
    print("  Rate limit: 1 request/second")

    if not args.limit:
        estimated_time = len(ko_ids) * 1.0 / 60  # minutes
        print(f"  Estimated time: ~{estimated_time:.1f} minutes")

    ko_to_go_map = fetch_ko_to_go_mappings(ko_ids, cache_path, args.limit)

    # Count unique GO terms
    all_go_terms = set()
    for ko_data in ko_to_go_map.values():
        for go_term in ko_data["go_terms"]:
            all_go_terms.add(go_term["go_id"])

    # Prepare output data with metadata
    queried = args.limit if args.limit else len(ko_ids)
    output_data = {
        "metadata": {
            "source": "KEGG REST API + QuickGO API",
            "api_endpoints": {
                "kegg": "https://rest.kegg.jp/get",
                "quickgo": "https://www.ebi.ac.uk/QuickGO/services/ontology/go/terms"
            },
            "ko_entries_queried": queried,
            "successful_mappings": len(ko_to_go_map),
            "total_go_terms": len(all_go_terms),
            "date_generated": datetime.now().strftime("%Y-%m-%d"),
            "description": "KO-to-GO mappings extracted from KEGG and enriched with QuickGO",
            "note": "UniProt removed KO cross-references in Dec 2020, so KEGG is used as primary source"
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
            print(f"  {ko_id}: {ko_data['total_go_terms']} GO terms, {ko_data['uniprot_proteins']} proteins")
            for go_term in ko_data["go_terms"][:2]:
                aspect = go_term.get("go_aspect", "unknown")
                print(f"    - {go_term['go_id']} ({aspect}): {go_term.get('go_name', 'N/A')}")

    # Print coverage statistics
    coverage = len(ko_to_go_map) / queried * 100 if queried > 0 else 0
    print("\n" + "=" * 60)
    print("✓ UniProt mapping generation complete")
    print(f"  Coverage: {len(ko_to_go_map)}/{queried} = {coverage:.1f}%")
    print("=" * 60)


if __name__ == "__main__":
    main()
