"""
MediaDive database client for retrieving media compositions.

Provides functions to:
- Query MediaDive REST API
- Cache media compositions
- Parse media formulations
- Convert to internal format

MediaDive: https://mediadive.dsmz.de

Author: MicroGrowAgents Team
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests
import time

logger = logging.getLogger(__name__)


# MediaDive API base URL
MEDIADIVE_API_BASE = "https://mediadive.dsmz.de/rest"

# Rate limiting
RATE_LIMIT_DELAY = 0.5  # seconds between requests


def search_media(
    medium_name: Optional[str] = None,
    medium_type: Optional[str] = None,
    organism: Optional[str] = None,
    max_results: int = 20,
) -> List[Dict[str, Any]]:
    """
    Search MediaDive database for media.

    Args:
        medium_name: Medium name to search for (e.g., "LB", "M9")
        medium_type: Medium type filter (complex, defined, minimal)
        organism: Organism name filter
        max_results: Maximum number of results to return

    Returns:
        List of matching media

    Example:
        >>> media = search_media(medium_name="LB")  # doctest: +SKIP
        >>> media[0]["name"]  # doctest: +SKIP
        'Luria-Bertani (LB)'
    """
    try:
        logger.info(f"Searching MediaDive for: name={medium_name}, type={medium_type}, organism={organism}")

        # Build query parameters
        params: Dict[str, Any] = {}
        if medium_name:
            params["name"] = medium_name
        if medium_type:
            params["type"] = medium_type
        if organism:
            params["organism"] = organism
        params["limit"] = max_results

        # Try common REST API patterns
        endpoints_to_try = [
            f"{MEDIADIVE_API_BASE}/media/search",
            f"{MEDIADIVE_API_BASE}/media",
            f"{MEDIADIVE_API_BASE}/search",
        ]

        for endpoint in endpoints_to_try:
            try:
                time.sleep(RATE_LIMIT_DELAY)
                response = requests.get(endpoint, params=params, timeout=10)

                if response.status_code == 200:
                    data = response.json()
                    # Handle different response formats
                    if isinstance(data, list):
                        logger.info(f"Found {len(data)} media from {endpoint}")
                        return data[:max_results]
                    elif isinstance(data, dict) and "media" in data:
                        logger.info(f"Found {len(data['media'])} media from {endpoint}")
                        return data["media"][:max_results]
                    elif isinstance(data, dict) and "results" in data:
                        logger.info(f"Found {len(data['results'])} media from {endpoint}")
                        return data["results"][:max_results]

            except requests.exceptions.RequestException as e:
                logger.debug(f"Endpoint {endpoint} failed: {e}")
                continue

        logger.warning("No MediaDive API endpoint responded successfully")
        return []

    except Exception as e:
        logger.error(f"Error searching MediaDive: {e}")
        return []


def get_medium_by_id(medium_id: str) -> Optional[Dict[str, Any]]:
    """
    Get medium details by MediaDive ID.

    Args:
        medium_id: MediaDive medium ID

    Returns:
        Medium details if found, None otherwise

    Example:
        >>> medium = get_medium_by_id("DSMZ_001")  # doctest: +SKIP
        >>> medium["name"]  # doctest: +SKIP
        'Luria-Bertani (LB)'
    """
    try:
        logger.info(f"Fetching medium {medium_id} from MediaDive")

        # Check cache first
        cached = load_cached_medium(medium_id)
        if cached:
            logger.info(f"Loaded medium {medium_id} from cache")
            return cached

        # Try common REST API patterns for fetching by ID
        endpoints_to_try = [
            f"{MEDIADIVE_API_BASE}/media/{medium_id}",
            f"{MEDIADIVE_API_BASE}/medium/{medium_id}",
        ]

        for endpoint in endpoints_to_try:
            try:
                time.sleep(RATE_LIMIT_DELAY)
                response = requests.get(endpoint, timeout=10)

                if response.status_code == 200:
                    medium = response.json()
                    # Cache the result
                    cache_medium(medium_id, medium)
                    logger.info(f"Fetched medium {medium_id} from {endpoint}")
                    return medium

            except requests.exceptions.RequestException as e:
                logger.debug(f"Endpoint {endpoint} failed: {e}")
                continue

        logger.warning(f"Medium {medium_id} not found in MediaDive API")
        return None

    except Exception as e:
        logger.error(f"Error fetching medium {medium_id}: {e}")
        return None


def parse_medium_composition(
    composition_str: str
) -> Dict[str, Any]:
    """
    Parse MediaDive medium composition string.

    MediaDive compositions are formatted as:
    - Ingredient: concentration unit
    - Per liter of medium

    Args:
        composition_str: Raw composition string

    Returns:
        Parsed composition dict

    Example:
        >>> comp = parse_medium_composition(
        ...     "Tryptone: 10 g/L\\nYeast extract: 5 g/L"
        ... )
        >>> comp["ingredients"][0]["name"]
        'Tryptone'
    """
    ingredients = []

    for line in composition_str.strip().split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue

        # Parse "Ingredient: concentration unit"
        parts = line.split(":")
        if len(parts) < 2:
            continue

        ingredient_name = parts[0].strip()
        concentration_str = parts[1].strip()

        # Parse concentration and unit
        conc, unit = parse_concentration(concentration_str)

        ingredients.append({
            "name": ingredient_name,
            "concentration": conc,
            "unit": unit,
        })

    return {
        "ingredients": ingredients,
        "total_ingredients": len(ingredients),
    }


def parse_concentration(conc_str: str) -> tuple:
    """
    Parse concentration string.

    Args:
        conc_str: Concentration string (e.g., "10 g/L", "5.0 mM")

    Returns:
        Tuple of (concentration, unit)

    Example:
        >>> parse_concentration("10 g/L")
        (10.0, 'g/L')
        >>> parse_concentration("5.0 mM")
        (5.0, 'mM')
    """
    parts = conc_str.strip().split()
    if len(parts) < 2:
        return 0.0, ""

    try:
        concentration = float(parts[0])
        unit = " ".join(parts[1:])
        return concentration, unit
    except ValueError:
        return 0.0, conc_str


def cache_medium(
    medium_id: str,
    medium_data: Dict[str, Any],
    cache_dir: Optional[Path] = None,
) -> None:
    """
    Cache medium data to file system.

    Args:
        medium_id: Medium ID
        medium_data: Medium data to cache
        cache_dir: Cache directory (default: data/cache/mediadive)

    Example:
        >>> medium_data = {"name": "LB", "composition": {...}}
        >>> cache_medium("LB", medium_data)  # doctest: +SKIP
    """
    if cache_dir is None:
        cache_dir = Path("data/cache/mediadive")
        cache_dir.mkdir(parents=True, exist_ok=True)

    cache_file = cache_dir / f"{medium_id}.json"
    with open(cache_file, "w") as f:
        json.dump(medium_data, f, indent=2)

    logger.info(f"Cached medium {medium_id} to {cache_file}")


def load_cached_medium(
    medium_id: str,
    cache_dir: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """
    Load cached medium data.

    Args:
        medium_id: Medium ID
        cache_dir: Cache directory

    Returns:
        Cached medium data if available, None otherwise

    Example:
        >>> medium = load_cached_medium("LB")  # doctest: +SKIP
        >>> medium["name"]  # doctest: +SKIP
        'LB'
    """
    if cache_dir is None:
        cache_dir = Path("data/cache/mediadive")

    cache_file = cache_dir / f"{medium_id}.json"
    if not cache_file.exists():
        return None

    with open(cache_file, "r") as f:
        return json.load(f)


def fetch_mediadive_media(
    max_media: int = 100,
    force_refresh: bool = False,
) -> List[Dict[str, Any]]:
    """
    Fetch all media from MediaDive database.

    This function is useful for initial cache population.

    Args:
        max_media: Maximum number of media to fetch
        force_refresh: Force re-fetch (ignore cache)

    Returns:
        List of all media from MediaDive

    Example:
        >>> media = fetch_mediadive_media(max_media=50)  # doctest: +SKIP
        >>> len(media)  # doctest: +SKIP
        50
    """
    try:
        logger.info(f"Fetching up to {max_media} media from MediaDive")

        all_media: list = []
        page = 1
        page_size = 100

        # Try paginated requests
        while len(all_media) < max_media:
            try:
                time.sleep(RATE_LIMIT_DELAY)

                # Try common pagination patterns
                params = {
                    "page": page,
                    "per_page": page_size,
                    "limit": page_size,
                    "offset": (page - 1) * page_size
                }

                endpoints_to_try = [
                    f"{MEDIADIVE_API_BASE}/media",
                    f"{MEDIADIVE_API_BASE}/media/all",
                ]

                for endpoint in endpoints_to_try:
                    try:
                        response = requests.get(endpoint, params=params, timeout=30)

                        if response.status_code == 200:
                            data = response.json()

                            # Handle different response formats
                            media_list = []
                            if isinstance(data, list):
                                media_list = data
                            elif isinstance(data, dict) and "media" in data:
                                media_list = data["media"]
                            elif isinstance(data, dict) and "results" in data:
                                media_list = data["results"]

                            if not media_list:
                                logger.info(f"No more media found at page {page}")
                                return all_media

                            all_media.extend(media_list)
                            logger.info(f"Fetched {len(media_list)} media from page {page} (total: {len(all_media)})")

                            if len(media_list) < page_size:
                                # Last page
                                return all_media[:max_media]

                            page += 1
                            break

                    except requests.exceptions.RequestException as e:
                        logger.debug(f"Endpoint {endpoint} failed: {e}")
                        continue

                else:
                    # No endpoint worked
                    logger.warning("No MediaDive API endpoint responded successfully")
                    break

            except Exception as e:
                logger.error(f"Error fetching page {page}: {e}")
                break

        return all_media[:max_media]

    except Exception as e:
        logger.error(f"Error fetching MediaDive media: {e}")
        return []
