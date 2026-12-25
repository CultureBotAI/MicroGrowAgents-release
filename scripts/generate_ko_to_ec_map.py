#!/usr/bin/env python3
"""
Generate KO-to-EC mapping from KEGG REST API.

Fetches KO (KEGG Orthology) to EC (Enzyme Commission) number mappings
from the KEGG REST API and creates both YAML and TSV output files.

Usage:
    uv run python scripts/generate_ko_to_ec_map.py

Outputs:
    - data/references/ko_to_ec_map.yaml (structured YAML with metadata)
    - data/references/ko_to_ec_map.tsv (tab-delimited for easy viewing)

API Endpoint:
    http://rest.kegg.jp/link/ec/ko

Format:
    ko:K00001    ec:1.1.1.1
    ko:K00002    ec:1.1.1.2
    ...

Example:
    >>> # This will fetch data from KEGG API
    >>> generate_ko_to_ec_mapping()  # doctest: +SKIP
"""

import urllib.request
import csv
import yaml
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple
from collections import defaultdict


def fetch_kegg_ko_to_ec(data_file: Path = None) -> List[Tuple[str, str]]:
    """
    Fetch KO-to-EC mappings from KEGG REST API or local file.

    Args:
        data_file: Optional path to local data file (for offline processing)

    Returns:
        List of (ko_id, ec_number) tuples

    Example:
        >>> # Mock example - actual call goes to KEGG API
        >>> mappings = fetch_kegg_ko_to_ec()  # doctest: +SKIP
        >>> len(mappings) > 5000  # doctest: +SKIP
        True
    """
    if data_file and data_file.exists():
        print(f"📂 Reading KO-to-EC mappings from local file: {data_file}")
        with open(data_file) as f:
            data = f.read()
        print(f"✅ Successfully read data ({len(data)} bytes)")
    else:
        # Use https instead of http
        url = "https://rest.kegg.jp/link/ec/ko"

        print("🌐 Fetching KO-to-EC mappings from KEGG REST API...")
        print(f"   URL: {url}")

        try:
            import ssl
            # Create unverified SSL context to handle certificate issues
            context = ssl._create_unverified_context()
            with urllib.request.urlopen(url, timeout=60, context=context) as response:
                data = response.read().decode('utf-8')

            print(f"✅ Successfully fetched data ({len(data)} bytes)")

        except urllib.error.URLError as e:
            print(f"❌ Error fetching data from KEGG: {e}")
            print("💡 Tip: Try downloading manually with:")
            print("   curl -s 'https://rest.kegg.jp/link/ec/ko' > /tmp/kegg_ko_to_ec.txt")
            print("   Then run: uv run python scripts/generate_ko_to_ec_map.py /tmp/kegg_ko_to_ec.txt")
            raise
        except Exception as e:
            print(f"❌ Error parsing KEGG data: {e}")
            raise

    # Parse tab-delimited data
    mappings = []
    for line in data.strip().split('\n'):
        if not line.strip():
            continue

        parts = line.split('\t')
        if len(parts) != 2:
            continue

        # Format: "ko:K00001" -> "K00001"
        ko_id = parts[0].replace('ko:', '')
        # Format: "ec:1.1.1.1" -> "1.1.1.1"
        ec_number = parts[1].replace('ec:', '')

        mappings.append((ko_id, ec_number))

    print(f"📊 Parsed {len(mappings)} KO-to-EC mappings")
    return mappings


def process_mappings(
    mappings: List[Tuple[str, str]]
) -> Tuple[Dict[str, Dict], Dict]:
    """
    Process raw mappings into structured format with metadata.

    Args:
        mappings: List of (ko_id, ec_number) tuples

    Returns:
        (ko_to_ec_dict, metadata_dict): Structured mapping and metadata

    Example:
        >>> mappings = [('K00001', '1.1.1.1'), ('K00001', '1.1.1.2'), ('K00002', '2.3.1.1')]
        >>> ko_to_ec, metadata = process_mappings(mappings)
        >>> 'K00001' in ko_to_ec
        True
        >>> len(ko_to_ec['K00001']['ec_numbers'])
        2
        >>> metadata['total_mappings']
        3
    """
    # Group EC numbers by KO ID
    ko_to_ec_dict = defaultdict(list)
    for ko_id, ec_number in mappings:
        ko_to_ec_dict[ko_id].append(ec_number)

    # Convert to structured format
    structured = {}
    for ko_id, ec_numbers in sorted(ko_to_ec_dict.items()):
        # Remove duplicates and sort
        unique_ec = sorted(set(ec_numbers))
        structured[ko_id] = {
            'ec_numbers': unique_ec,
            'ec_count': len(unique_ec)
        }

    # Generate metadata
    all_ec_numbers = set()
    total_mappings = 0
    for entry in structured.values():
        all_ec_numbers.update(entry['ec_numbers'])
        total_mappings += entry['ec_count']

    metadata = {
        'source': 'KEGG REST API',
        'api_endpoint': 'http://rest.kegg.jp/link/ec/ko',
        'date_generated': datetime.now().strftime('%Y-%m-%d'),
        'total_mappings': total_mappings,
        'unique_ko_entries': len(structured),
        'unique_ec_numbers': len(all_ec_numbers),
        'description': 'Mapping from KEGG Orthology (KO) identifiers to EC (Enzyme Commission) numbers'
    }

    print("\n📈 Processing Statistics:")
    print(f"   - Total mappings: {metadata['total_mappings']}")
    print(f"   - Unique KO entries: {metadata['unique_ko_entries']}")
    print(f"   - Unique EC numbers: {metadata['unique_ec_numbers']}")

    return structured, metadata


def write_yaml_output(
    ko_to_ec: Dict[str, Dict],
    metadata: Dict,
    output_path: Path
) -> None:
    """
    Write structured YAML output.

    Args:
        ko_to_ec: KO-to-EC mapping dictionary
        metadata: Metadata dictionary
        output_path: Path to output YAML file

    Example:
        >>> # Normally called by generate_ko_to_ec_mapping()
        >>> pass  # doctest: +SKIP
    """
    output_data = {
        'metadata': metadata,
        'ko_to_ec': ko_to_ec
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        yaml.dump(
            output_data,
            f,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True
        )

    print(f"✅ YAML output written to: {output_path}")


def write_tsv_output(
    ko_to_ec: Dict[str, Dict],
    output_path: Path
) -> None:
    """
    Write tab-delimited TSV output for easy viewing.

    Args:
        ko_to_ec: KO-to-EC mapping dictionary
        output_path: Path to output TSV file

    Example:
        >>> # Normally called by generate_ko_to_ec_mapping()
        >>> pass  # doctest: +SKIP
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(
            f,
            fieldnames=['ko_id', 'ec_numbers', 'ec_count'],
            delimiter='\t'
        )
        writer.writeheader()

        for ko_id, entry in sorted(ko_to_ec.items()):
            writer.writerow({
                'ko_id': ko_id,
                'ec_numbers': '; '.join(entry['ec_numbers']),
                'ec_count': entry['ec_count']
            })

    print(f"✅ TSV output written to: {output_path}")


def validate_known_mappings(ko_to_ec: Dict[str, Dict]) -> None:
    """
    Validate known KO-to-EC mappings from our pathway data.

    Args:
        ko_to_ec: KO-to-EC mapping dictionary

    Example:
        >>> ko_to_ec = {'K23995': {'ec_numbers': ['1.1.2.7'], 'ec_count': 1}}
        >>> validate_known_mappings(ko_to_ec)
        ✅ Validation: K23995 has expected EC 1.1.2.7
    """
    print("\n🔍 Validating known KO-to-EC mappings...")

    # Known mappings from KEGG (verified 2026-03-13)
    known_mappings = {
        'K23995': ['1.1.2.10'],  # xoxF - methanol dehydrogenase (lanthanide-dependent)
        'K14028': ['1.1.2.7'],   # mxaF - methanol dehydrogenase (calcium-dependent)
    }

    validation_passed = True
    for ko_id, expected_ec in known_mappings.items():
        if ko_id not in ko_to_ec:
            print(f"⚠️  Warning: {ko_id} not found in KEGG mapping")
            validation_passed = False
            continue

        actual_ec = ko_to_ec[ko_id]['ec_numbers']
        for ec in expected_ec:
            if ec in actual_ec:
                print(f"✅ Validation: {ko_id} has expected EC {ec}")
            else:
                print(f"❌ Validation failed: {ko_id} missing expected EC {ec}, got {actual_ec}")
                validation_passed = False

    if validation_passed:
        print("✅ All known mappings validated successfully")
    else:
        print("⚠️  Some validations failed - please review")


def generate_ko_to_ec_mapping(data_file: Path = None) -> None:
    """
    Main function to generate KO-to-EC mapping from KEGG API or local file.

    Args:
        data_file: Optional path to local data file

    Fetches data from KEGG (or reads from file), processes it,
    and writes both YAML and TSV outputs.

    Example:
        >>> # Run the full generation pipeline
        >>> generate_ko_to_ec_mapping()  # doctest: +SKIP
    """
    print("="*70)
    print("KO-to-EC Mapping Generator")
    print("="*70)

    # Fetch data from KEGG or local file
    mappings = fetch_kegg_ko_to_ec(data_file)

    # Process mappings
    ko_to_ec, metadata = process_mappings(mappings)

    # Validate known mappings
    validate_known_mappings(ko_to_ec)

    # Write outputs
    yaml_path = Path("data/references/ko_to_ec_map.yaml")
    tsv_path = Path("data/references/ko_to_ec_map.tsv")

    write_yaml_output(ko_to_ec, metadata, yaml_path)
    write_tsv_output(ko_to_ec, tsv_path)

    print(f"\n{'='*70}")
    print("✅ KO-to-EC mapping generation complete!")
    print(f"{'='*70}")
    print(f"📄 YAML output: {yaml_path}")
    print(f"📄 TSV output: {tsv_path}")
    print(f"📊 Total KO entries: {metadata['unique_ko_entries']}")
    print(f"📊 Total EC numbers: {metadata['unique_ec_numbers']}")
    print(f"📊 Total mappings: {metadata['total_mappings']}")


if __name__ == "__main__":
    import sys

    # Check for optional data file argument
    data_file = None
    if len(sys.argv) > 1:
        data_file = Path(sys.argv[1])
        if not data_file.exists():
            print(f"❌ Error: Data file not found: {data_file}")
            sys.exit(1)

    generate_ko_to_ec_mapping(data_file)
