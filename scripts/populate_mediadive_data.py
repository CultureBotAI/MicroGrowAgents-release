#!/usr/bin/env python
"""
Populate mediadive_media table from KG-Microbe data and optionally MediaDive API.

This script:
1. Extracts medium information from KG-Microbe (METPO:2000517 edges)
2. Populates the mediadive_media table
3. Optionally augments with MediaDive API data if available

Usage:
    uv run python scripts/populate_mediadive_data.py
    uv run python scripts/populate_mediadive_data.py --db-path data/processed/microgrow.duckdb
    uv run python scripts/populate_mediadive_data.py --use-api  # Try to fetch from API

Author: MicroGrowAgents Team
"""

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List
import duckdb
import hashlib

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.utils.mediadive_client import (
    fetch_mediadive_media
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def extract_media_from_kg(conn: duckdb.DuckDBPyConnection) -> List[Dict[str, Any]]:
    """
    Extract medium information from KG-Microbe data.

    Uses METPO:2000517 predicate (organism grown in medium).

    Returns:
        List of media dicts with name, organisms, and metadata
    """
    logger.info("Extracting media from KG-Microbe...")

    # Query for organism-medium associations
    query = """
        SELECT DISTINCT
            e.object as medium_name,
            COUNT(DISTINCT e.subject) as organism_count,
            LIST(DISTINCT e.subject) as organism_ids
        FROM kg_edges e
        WHERE e.predicate = 'METPO:2000517'
        AND e.object IS NOT NULL
        AND e.object != ''
        GROUP BY e.object
        ORDER BY organism_count DESC
    """

    try:
        result = conn.execute(query).fetchall()
        logger.info(f"Found {len(result)} unique media in KG-Microbe")

        media_list = []
        for row in result:
            medium_name = row[0]
            organism_count = row[1]
            organism_ids = row[2] if len(row) > 2 else []

            # Generate a unique ID for this medium
            medium_id = f"KG_{hashlib.md5(medium_name.encode()).hexdigest()[:12]}"

            media_list.append({
                "medium_id": medium_id,
                "medium_name": medium_name,
                "medium_type": "unknown",  # Will try to infer
                "composition": {
                    "source": "KG-Microbe",
                    "organism_count": organism_count,
                    "organisms": organism_ids[:10] if organism_ids else []  # Limit to 10 for JSON size
                },
                "ph_range": None,
                "temperature_range": None,
                "source_url": "KG-Microbe METPO:2000517",
                "mediadive_id": None
            })

        return media_list

    except Exception as e:
        logger.error(f"Error extracting media from KG: {e}")
        return []


def infer_medium_type(medium_name: str) -> str:
    """
    Infer medium type from name.

    Args:
        medium_name: Name of the medium

    Returns:
        Medium type: "complex", "defined", "minimal", or "unknown"
    """
    medium_name_lower = medium_name.lower()

    # Common patterns for medium types
    if any(term in medium_name_lower for term in ["minimal", "m9", "ms", "m63"]):
        return "minimal"
    elif any(term in medium_name_lower for term in ["defined", "synthetic", "chemically defined"]):
        return "defined"
    elif any(term in medium_name_lower for term in ["complex", "lb", "nutrient", "tsa", "yeast extract"]):
        return "complex"

    return "unknown"


def augment_with_api(
    media_list: List[Dict[str, Any]],
    use_api: bool = False
) -> List[Dict[str, Any]]:
    """
    Augment KG media with MediaDive API data if available.

    Args:
        media_list: List of media from KG
        use_api: Whether to try fetching from API

    Returns:
        Augmented media list
    """
    if not use_api:
        logger.info("Skipping MediaDive API augmentation (use --use-api to enable)")
        return media_list

    logger.info("Attempting to augment with MediaDive API data...")

    # Try to fetch media from API
    try:
        api_media = fetch_mediadive_media(max_media=3500)

        if api_media:
            logger.info(f"Fetched {len(api_media)} media from MediaDive API")

            # Create lookup for KG media by name
            kg_media_by_name = {m["medium_name"].lower(): m for m in media_list}

            # Merge API data with KG data
            for api_medium in api_media:
                api_name = api_medium.get("name", "").lower()

                if api_name in kg_media_by_name:
                    # Update existing KG medium with API data
                    kg_medium = kg_media_by_name[api_name]
                    kg_medium["mediadive_id"] = api_medium.get("id")
                    kg_medium["medium_type"] = api_medium.get("type", kg_medium["medium_type"])
                    kg_medium["ph_range"] = api_medium.get("ph_range")
                    kg_medium["temperature_range"] = api_medium.get("temperature_range")

                    # Merge composition data
                    if "composition" in api_medium:
                        if isinstance(kg_medium["composition"], dict):
                            kg_medium["composition"]["mediadive_composition"] = api_medium["composition"]
                        else:
                            kg_medium["composition"] = api_medium["composition"]

                    logger.info(f"Augmented KG medium '{api_name}' with MediaDive data")
                else:
                    # Add new medium from API
                    new_medium = {
                        "medium_id": f"MD_{api_medium.get('id', hashlib.md5(api_name.encode()).hexdigest()[:12])}",
                        "medium_name": api_medium.get("name", ""),
                        "medium_type": api_medium.get("type", "unknown"),
                        "composition": api_medium.get("composition", {}),
                        "ph_range": api_medium.get("ph_range"),
                        "temperature_range": api_medium.get("temperature_range"),
                        "source_url": api_medium.get("source_url", "MediaDive API"),
                        "mediadive_id": api_medium.get("id")
                    }
                    media_list.append(new_medium)
                    logger.info(f"Added new medium from MediaDive API: '{api_name}'")

        else:
            logger.warning("MediaDive API returned no media")

    except Exception as e:
        logger.error(f"Error augmenting with MediaDive API: {e}")

    return media_list


def populate_table(
    conn: duckdb.DuckDBPyConnection,
    media_list: List[Dict[str, Any]]
) -> int:
    """
    Populate mediadive_media table with media data.

    Args:
        conn: DuckDB connection
        media_list: List of media dicts

    Returns:
        Number of media inserted
    """
    logger.info(f"Populating mediadive_media table with {len(media_list)} media...")

    # Clear existing data
    conn.execute("DELETE FROM mediadive_media")
    logger.info("Cleared existing mediadive_media data")

    # Insert media
    inserted_count = 0
    for medium in media_list:
        try:
            # Infer medium type if unknown
            if medium["medium_type"] == "unknown":
                medium["medium_type"] = infer_medium_type(medium["medium_name"])

            # Convert composition to JSON string
            composition_json = json.dumps(medium["composition"])

            conn.execute("""
                INSERT INTO mediadive_media (
                    medium_id,
                    medium_name,
                    medium_type,
                    composition,
                    ph_range,
                    temperature_range,
                    source_url,
                    mediadive_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                medium["medium_id"],
                medium["medium_name"],
                medium["medium_type"],
                composition_json,
                medium["ph_range"],
                medium["temperature_range"],
                medium["source_url"],
                medium["mediadive_id"]
            ])

            inserted_count += 1

            if inserted_count % 100 == 0:
                logger.info(f"Inserted {inserted_count}/{len(media_list)} media...")

        except Exception as e:
            logger.error(f"Error inserting medium '{medium['medium_name']}': {e}")
            continue

    conn.commit()
    logger.info(f"✓ Successfully inserted {inserted_count} media into mediadive_media table")

    return inserted_count


def verify_data(conn: duckdb.DuckDBPyConnection) -> None:
    """
    Verify the populated data.

    Args:
        conn: DuckDB connection
    """
    logger.info("Verifying populated data...")

    # Count total media
    total = conn.execute("SELECT COUNT(*) FROM mediadive_media").fetchone()[0]
    logger.info(f"  Total media: {total}")

    # Count by type
    type_counts = conn.execute("""
        SELECT medium_type, COUNT(*)
        FROM mediadive_media
        GROUP BY medium_type
        ORDER BY COUNT(*) DESC
    """).fetchall()

    logger.info("  Media by type:")
    for medium_type, count in type_counts:
        logger.info(f"    {medium_type}: {count}")

    # Count with MediaDive IDs
    with_md_id = conn.execute("""
        SELECT COUNT(*)
        FROM mediadive_media
        WHERE mediadive_id IS NOT NULL
    """).fetchone()[0]
    logger.info(f"  Media with MediaDive ID: {with_md_id}")

    # Show sample media
    samples = conn.execute("""
        SELECT medium_id, medium_name, medium_type
        FROM mediadive_media
        LIMIT 10
    """).fetchall()

    logger.info("  Sample media:")
    for medium_id, medium_name, medium_type in samples:
        logger.info(f"    {medium_id}: {medium_name} ({medium_type})")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Populate mediadive_media table from KG-Microbe and optionally MediaDive API")
    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/processed/microgrow.duckdb"),
        help="Path to DuckDB database"
    )
    parser.add_argument(
        "--use-api",
        action="store_true",
        help="Try to fetch data from MediaDive API (experimental)"
    )

    args = parser.parse_args()

    # Check if database exists
    if not args.db_path.exists():
        logger.error(f"Database not found: {args.db_path}")
        return 1

    # Connect to database
    logger.info(f"Connecting to database: {args.db_path}")
    conn = duckdb.connect(str(args.db_path))

    # Extract media from KG
    media_list = extract_media_from_kg(conn)

    if not media_list:
        logger.error("No media found in KG-Microbe")
        return 1

    # Augment with API data if requested
    media_list = augment_with_api(media_list, use_api=args.use_api)

    # Populate table
    inserted_count = populate_table(conn, media_list)

    if inserted_count == 0:
        logger.error("Failed to insert any media")
        return 1

    # Verify data
    verify_data(conn)

    conn.close()
    logger.info("✓ Done!")

    return 0


if __name__ == "__main__":
    exit(main())
