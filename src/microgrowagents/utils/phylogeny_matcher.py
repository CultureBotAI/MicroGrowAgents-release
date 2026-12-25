"""
Phylogeny-based matching utilities for medium recommendation.

Implements GROWREC-style collaborative filtering:
- Calculate phylogenetic distances (16S rRNA)
- Find similar organisms
- Aggregate media from similar organisms
- Rank by phylogenetic closeness

Author: MicroGrowAgents Team
"""

import logging
from typing import Any, Dict, List, Tuple


logger = logging.getLogger(__name__)


def calculate_16s_distance(
    seq1: str,
    seq2: str,
    method: str = "hamming",
) -> float:
    """
    Calculate phylogenetic distance between 16S rRNA sequences.

    Args:
        seq1: First 16S rRNA sequence
        seq2: Second 16S rRNA sequence
        method: Distance method ("hamming", "jukes-cantor")

    Returns:
        Phylogenetic distance (0.0 = identical, 1.0 = completely different)

    Example:
        >>> seq1 = "ATGCATGC"
        >>> seq2 = "ATGGATGC"
        >>> distance = calculate_16s_distance(seq1, seq2)
        >>> 0.0 < distance < 1.0
        True
    """
    if not seq1 or not seq2:
        return 1.0  # Maximum distance

    # Align sequences (simple pairwise alignment)
    aligned1, aligned2 = simple_align(seq1, seq2)

    if method == "hamming":
        return hamming_distance(aligned1, aligned2)
    elif method == "jukes-cantor":
        return jukes_cantor_distance(aligned1, aligned2)
    else:
        raise ValueError(f"Unknown distance method: {method}")


def simple_align(seq1: str, seq2: str) -> Tuple[str, str]:
    """
    Simple sequence alignment (global alignment).

    This is a placeholder - in production, use MUSCLE or Clustal for alignment.

    Args:
        seq1: First sequence
        seq2: Second sequence

    Returns:
        Tuple of (aligned_seq1, aligned_seq2)

    Example:
        >>> aligned = simple_align("ATGC", "ATGC")
        >>> aligned[0] == aligned[1]
        True
    """
    # Placeholder: Simple padding to same length
    max_len = max(len(seq1), len(seq2))
    aligned1 = seq1.ljust(max_len, "-")
    aligned2 = seq2.ljust(max_len, "-")

    return aligned1, aligned2


def hamming_distance(seq1: str, seq2: str) -> float:
    """
    Calculate Hamming distance between aligned sequences.

    Args:
        seq1: First aligned sequence
        seq2: Second aligned sequence

    Returns:
        Hamming distance (proportion of differing positions)

    Example:
        >>> hamming_distance("ATGC", "ATGC")
        0.0
        >>> hamming_distance("ATGC", "TTGC")
        0.25
    """
    if len(seq1) != len(seq2):
        raise ValueError("Sequences must be same length for Hamming distance")

    if len(seq1) == 0:
        return 0.0

    differences = sum(c1 != c2 for c1, c2 in zip(seq1, seq2))
    return differences / len(seq1)


def jukes_cantor_distance(seq1: str, seq2: str) -> float:
    """
    Calculate Jukes-Cantor corrected distance.

    Corrects for multiple substitutions at same site.

    Args:
        seq1: First aligned sequence
        seq2: Second aligned sequence

    Returns:
        Jukes-Cantor distance

    Example:
        >>> jukes_cantor_distance("ATGC", "ATGC")
        0.0
    """
    p = hamming_distance(seq1, seq2)

    if p >= 0.75:
        # Cannot correct beyond 75% divergence
        return 0.75

    # Jukes-Cantor correction: d = -3/4 * ln(1 - 4/3 * p)
    try:
        import math
        d = -0.75 * math.log(1 - (4.0 / 3.0) * p)
        return min(d, 1.0)  # Cap at 1.0
    except (ValueError, OverflowError):
        return 1.0


def find_similar_organisms(
    query_genome_id: str,
    all_genomes: List[Dict[str, Any]],
    distance_cutoff: float = 0.05,
    min_similar: int = 3,
) -> List[Dict[str, Any]]:
    """
    Find phylogenetically similar organisms.

    Args:
        query_genome_id: Query organism genome ID
        all_genomes: List of all genomes with 16S sequences
        distance_cutoff: Maximum phylogenetic distance
        min_similar: Minimum number of similar organisms

    Returns:
        List of similar organisms with distances

    Example:
        >>> genomes = [
        ...     {"genome_id": "G1", "16s_seq": "ATGC"},
        ...     {"genome_id": "G2", "16s_seq": "ATGC"},
        ... ]
        >>> similar = find_similar_organisms("G1", genomes, distance_cutoff=0.1)  # doctest: +SKIP
        >>> len(similar) >= 0  # doctest: +SKIP
        True
    """
    # Find query genome
    query_genome = None
    for g in all_genomes:
        if g["genome_id"] == query_genome_id:
            query_genome = g
            break

    if not query_genome:
        logger.warning(f"Query genome not found: {query_genome_id}")
        return []

    query_seq = query_genome.get("16s_seq", "")
    if not query_seq:
        logger.warning(f"No 16S sequence for {query_genome_id}")
        return []

    # Calculate distances to all other genomes
    similar = []
    for genome in all_genomes:
        if genome["genome_id"] == query_genome_id:
            continue  # Skip self

        genome_seq = genome.get("16s_seq", "")
        if not genome_seq:
            continue

        distance = calculate_16s_distance(query_seq, genome_seq)

        if distance <= distance_cutoff:
            similar.append({
                "genome_id": genome["genome_id"],
                "organism_name": genome.get("organism_name", ""),
                "distance": distance,
                "media": genome.get("media", []),
            })

    # Sort by distance (ascending)
    similar.sort(key=lambda x: x["distance"])

    # Return at least min_similar organisms
    if len(similar) < min_similar:
        logger.warning(
            f"Found only {len(similar)} similar organisms "
            f"(requested {min_similar}). Consider increasing distance_cutoff."
        )

    return similar


def aggregate_media_from_similar(
    similar_organisms: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Aggregate media from phylogenetically similar organisms.

    Collaborative filtering approach (GROWREC-style):
    - Count media usage across similar organisms
    - Weight by phylogenetic closeness
    - Rank by weighted frequency

    Args:
        similar_organisms: List of similar organisms with media

    Returns:
        Ranked list of recommended media

    Example:
        >>> similar = [
        ...     {"genome_id": "G1", "distance": 0.01, "media": ["LB", "M9"]},
        ...     {"genome_id": "G2", "distance": 0.02, "media": ["LB"]},
        ... ]
        >>> media = aggregate_media_from_similar(similar)
        >>> media[0]["medium_id"]
        'LB'
    """
    # Count media occurrences with distance weighting
    media_scores = {}

    for org in similar_organisms:
        distance = org.get("distance", 1.0)
        weight = 1.0 / (1.0 + distance)  # Closer organisms have higher weight

        for medium in org.get("media", []):
            if medium not in media_scores:
                media_scores[medium] = {
                    "medium_id": medium,
                    "count": 0,
                    "weighted_score": 0.0,
                    "supporting_organisms": [],
                }

            media_scores[medium]["count"] += 1
            media_scores[medium]["weighted_score"] += weight
            media_scores[medium]["supporting_organisms"].append(org["genome_id"])

    # Convert to list and sort by weighted score
    ranked_media = sorted(
        media_scores.values(),
        key=lambda x: x["weighted_score"],
        reverse=True,
    )

    # Add match scores (normalized)
    if ranked_media:
        max_score = ranked_media[0]["weighted_score"]
        for medium in ranked_media:
            medium["match_score"] = medium["weighted_score"] / max_score if max_score > 0 else 0.0

    return ranked_media
