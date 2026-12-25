"""
Analogy computation algorithms using graph embeddings.

Provides vector arithmetic, multi-dimensional similarity, and concentration scaling
for analogical reasoning queries.
"""

from typing import Dict, List, Optional, Any
import numpy as np


def compute_direct_analogy(
    embedding_index,
    source_a: str,
    source_b: str,
    query_a: str,
    top_k: int = 10,
    filter_types: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Compute direct analogy: A:B :: C:X (find X).

    Uses vector arithmetic: X ≈ B - A + C

    Args:
        embedding_index: EmbeddingIndex instance
        source_a: First element of source pair (A)
        source_b: Second element of source pair (B)
        query_a: Query element (C)
        top_k: Number of results to return
        filter_types: Optional node type prefixes to filter

    Returns:
        List of dictionaries with:
            - node_id: Candidate node ID
            - score: Embedding similarity score
            - explanation: Brief explanation

    Examples:
        >>> from microgrowagents.utils.embedding_index import EmbeddingIndex
        >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
        >>> index.load_filtered_embeddings()
        >>> results = compute_direct_analogy(
        ...     index,
        ...     "CHEBI:citrate", "CHEBI:iron", "CHEBI:EDTA",
        ...     top_k=5
        ... )  # doctest: +SKIP
        >>> print(results[0]["node_id"])  # doctest: +SKIP
        CHEBI:copper
    """
    # Use embedding index's compute_analogy method
    raw_results = embedding_index.compute_analogy(
        source_a, source_b, query_a, top_k=top_k, filter_types=filter_types
    )

    # Format results
    results = []
    for node_id, score in raw_results:
        results.append({
            "node_id": node_id,
            "score": float(score),
            "explanation": f"Analogous to {query_a} based on {source_a}:{source_b} relationship"
        })

    return results


def multi_dimensional_similarity(
    embedding_index,
    query_node: str,
    dimensions: List[str] = ["embedding"],
    weights: Optional[Dict[str, float]] = None,
    top_k: int = 10,
    filter_types: Optional[List[str]] = None,
    db_conn: Optional[Any] = None,
    kg_agent: Optional[Any] = None
) -> List[Dict[str, Any]]:
    """
    Find similar nodes using multiple similarity dimensions.

    Supported dimensions:
    - embedding: Graph structure similarity (DeepWalk)
    - chemical: Chemical property similarity (requires CHEBI)
    - metabolic: Pathway participation similarity (requires KG)
    - phylogenetic: Taxonomic distance (requires NCBITaxon)

    Args:
        embedding_index: EmbeddingIndex instance
        query_node: Node ID to query
        dimensions: List of dimensions to use
        weights: Optional weights for each dimension (default: equal)
        top_k: Number of results
        filter_types: Optional node type filter
        db_conn: Optional database connection for chemical/metabolic data
        kg_agent: Optional KG reasoning agent for relationship queries

    Returns:
        List of dictionaries with:
            - node_id: Candidate node ID
            - scores: Dictionary of scores per dimension
            - final_score: Weighted combination
            - explanation: Multi-line explanation

    Examples:
        >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
        >>> index.load_filtered_embeddings()
        >>> results = multi_dimensional_similarity(
        ...     index,
        ...     "CHEBI:citrate",
        ...     dimensions=["embedding"],
        ...     top_k=5
        ... )  # doctest: +SKIP
    """
    # Default weights
    if weights is None:
        weights = {dim: 1.0 / len(dimensions) for dim in dimensions}

    # Get embedding similarity
    embedding_results = embedding_index.find_similar(
        query_node, top_k=top_k * 2, filter_types=filter_types
    )

    # Build results with scores for each dimension
    results = []

    for node_id, emb_score in embedding_results:
        if node_id == query_node:
            continue

        scores = {}
        scores["embedding"] = float(emb_score)

        # TODO: Add chemical similarity (requires CHEBI property queries)
        # if "chemical" in dimensions and db_conn:
        #     scores["chemical"] = compute_chemical_similarity(
        #         query_node, node_id, db_conn
        #     )

        # TODO: Add metabolic similarity (requires pathway queries)
        # if "metabolic" in dimensions and kg_agent:
        #     scores["metabolic"] = compute_metabolic_similarity(
        #         query_node, node_id, kg_agent
        #     )

        # TODO: Add phylogenetic similarity (requires taxonomy)
        # if "phylogenetic" in dimensions and kg_agent:
        #     scores["phylogenetic"] = compute_phylogenetic_similarity(
        #         query_node, node_id, kg_agent
        #     )

        # Compute weighted final score
        final_score = 0.0
        for dim in dimensions:
            if dim in scores:
                final_score += scores[dim] * weights.get(dim, 0.0)

        # Normalize final score
        total_weight = sum(weights.get(dim, 0.0) for dim in dimensions if dim in scores)
        if total_weight > 0:
            final_score /= total_weight

        results.append({
            "node_id": node_id,
            "scores": scores,
            "final_score": float(final_score),
            "explanation": _format_multidim_explanation(query_node, node_id, scores, dimensions)
        })

    # Sort by final score
    results.sort(key=lambda x: x["final_score"], reverse=True)

    return results[:top_k]


def concentration_scaling_analogy(
    embedding_index,
    db_conn: Any,
    original_ingredient: str,
    original_conc: float,
    substitute: str
) -> Dict[str, Any]:
    """
    Predict concentration for a substitute ingredient using analogy.

    Finds media containing both ingredients and computes concentration ratios
    weighted by embedding similarity.

    Args:
        embedding_index: EmbeddingIndex instance
        db_conn: Database connection
        original_ingredient: Original ingredient node ID
        original_conc: Original concentration (mM)
        substitute: Substitute ingredient node ID

    Returns:
        Dictionary with:
            - predicted_concentration: Predicted conc (mM) or None
            - confidence: Confidence score (0-1)
            - range: (min, max) concentration range
            - evidence_count: Number of media used for prediction
            - explanation: Text explanation

    Examples:
        >>> import sqlite3
        >>> conn = sqlite3.connect("kg_microbe.db")
        >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
        >>> index.load_filtered_embeddings()
        >>> result = concentration_scaling_analogy(
        ...     index, conn,
        ...     "CHEBI:iron", 0.1, "CHEBI:copper"
        ... )  # doctest: +SKIP
    """
    cursor = db_conn.cursor()

    # Query for media containing both ingredients
    query = """
    SELECT
        m1.medium_id,
        m1.ingredient_id AS orig_id,
        m2.ingredient_id AS subst_id,
        m1.concentration AS orig_conc,
        m2.concentration AS subst_conc
    FROM media_ingredients m1
    JOIN media_ingredients m2 ON m1.medium_id = m2.medium_id
    WHERE m1.ingredient_id = ?
      AND m2.ingredient_id = ?
      AND m1.concentration IS NOT NULL
      AND m2.concentration IS NOT NULL
    """

    cursor.execute(query, (original_ingredient, substitute))
    rows = cursor.fetchall()

    if not rows:
        return {
            "predicted_concentration": None,
            "confidence": 0.0,
            "range": (None, None),
            "evidence_count": 0,
            "explanation": f"No evidence found for {substitute} concentration scaling",
            "no_evidence": True
        }

    # Compute ratios
    ratios = []
    for row in rows:
        orig_conc_observed = row[3]
        subst_conc_observed = row[4]

        if orig_conc_observed > 0:
            ratio = subst_conc_observed / orig_conc_observed
            ratios.append(ratio)

    if not ratios:
        return {
            "predicted_concentration": None,
            "confidence": 0.0,
            "range": (None, None),
            "evidence_count": 0,
            "explanation": "Invalid concentration data",
            "no_evidence": True
        }

    # Compute statistics
    ratio_array = np.asarray(ratios, dtype=float)
    median_ratio = np.median(ratio_array)
    q1 = np.percentile(ratio_array, 25)
    q3 = np.percentile(ratio_array, 75)

    # Predicted concentration
    predicted = original_conc * median_ratio

    # Confidence based on consistency (IQR)
    iqr = q3 - q1
    confidence = 1.0 / (1.0 + iqr)  # Lower IQR = higher confidence

    return {
        "predicted_concentration": float(predicted),
        "confidence": float(confidence),
        "range": (float(original_conc * q1), float(original_conc * q3)),
        "evidence_count": len(ratios),
        "explanation": (
            f"Predicted {substitute} concentration: {predicted:.4f} mM\n"
            f"Based on {len(ratios)} media with both ingredients\n"
            f"Median ratio: {median_ratio:.3f}, IQR: {iqr:.3f}"
        )
    }


def score_analogy_candidates(
    embedding_index,
    query_node: str,
    candidate_id: str,
    embedding_score: float,
    kg_relationships: Optional[Dict[str, int]] = None,
    cooccurrence_score: Optional[float] = None,
    weights: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """
    Score an analogy candidate using multiple criteria.

    Args:
        embedding_index: EmbeddingIndex instance
        query_node: Query node ID
        candidate_id: Candidate node ID
        embedding_score: Pre-computed embedding similarity
        kg_relationships: Optional KG relationship counts
        cooccurrence_score: Optional co-occurrence score
        weights: Optional weights for scoring components

    Returns:
        Dictionary with:
            - final_score: Combined score (0-1)
            - breakdown: Dictionary of individual scores
            - explanation: Text explanation

    Examples:
        >>> index = EmbeddingIndex(embedding_path="embeddings.npz")
        >>> index.load_filtered_embeddings()
        >>> result = score_analogy_candidates(
        ...     index,
        ...     "CHEBI:iron",
        ...     "CHEBI:copper",
        ...     embedding_score=0.85
        ... )  # doctest: +SKIP
    """
    # Default weights
    if weights is None:
        weights = {
            "embedding": 0.6,
            "kg": 0.2,
            "cooccurrence": 0.2
        }

    # Build score breakdown
    breakdown = {
        "embedding": float(embedding_score)
    }

    # KG relationship score
    if kg_relationships:
        kg_score = _compute_kg_relationship_score(kg_relationships)
        breakdown["kg_relationships"] = kg_score
    else:
        breakdown["kg_relationships"] = 0.0

    # Co-occurrence score
    if cooccurrence_score is not None:
        breakdown["cooccurrence"] = float(cooccurrence_score)
    else:
        breakdown["cooccurrence"] = 0.0

    # Compute final score
    final_score = (
        breakdown["embedding"] * weights["embedding"] +
        breakdown["kg_relationships"] * weights["kg"] +
        breakdown["cooccurrence"] * weights["cooccurrence"]
    )

    # Normalize by sum of weights for components that had data
    active_weights = 0.0
    if breakdown["embedding"] > 0:
        active_weights += weights["embedding"]
    if breakdown["kg_relationships"] > 0:
        active_weights += weights["kg"]
    if breakdown["cooccurrence"] > 0:
        active_weights += weights["cooccurrence"]

    if active_weights > 0:
        final_score /= active_weights

    return {
        "final_score": float(final_score),
        "breakdown": breakdown,
        "explanation": _format_scoring_explanation(
            query_node, candidate_id, breakdown, final_score
        )
    }


def _compute_kg_relationship_score(kg_relationships: Dict[str, int]) -> float:
    """
    Compute normalized KG relationship score.

    Args:
        kg_relationships: Dictionary of relationship counts

    Returns:
        Normalized score (0-1)
    """
    # Simple scoring: normalize by maximum observed values
    # TODO: Calibrate these based on real KG statistics
    max_shared_parents = 10
    max_shared_properties = 20
    max_path_length = 5

    score = 0.0

    if "shared_parents" in kg_relationships:
        score += min(kg_relationships["shared_parents"] / max_shared_parents, 1.0) * 0.4

    if "shared_properties" in kg_relationships:
        score += min(kg_relationships["shared_properties"] / max_shared_properties, 1.0) * 0.3

    if "path_length" in kg_relationships:
        # Shorter path = higher score
        path_score = 1.0 - min(kg_relationships["path_length"] / max_path_length, 1.0)
        score += path_score * 0.3

    return score


def _format_multidim_explanation(
    query_node: str,
    candidate_id: str,
    scores: Dict[str, float],
    dimensions: List[str]
) -> str:
    """Format explanation for multi-dimensional similarity."""
    lines = [f"Similarity to {query_node}:"]

    if "embedding" in scores:
        lines.append(f"  - Embedding similarity: {scores['embedding']:.3f}")

    if "chemical" in scores:
        lines.append(f"  - Chemical similarity: {scores['chemical']:.3f}")

    if "metabolic" in scores:
        lines.append(f"  - Metabolic similarity: {scores['metabolic']:.3f}")

    if "phylogenetic" in scores:
        lines.append(f"  - Phylogenetic similarity: {scores['phylogenetic']:.3f}")

    return "\n".join(lines)


def _format_scoring_explanation(
    query_node: str,
    candidate_id: str,
    breakdown: Dict[str, float],
    final_score: float
) -> str:
    """Format explanation for candidate scoring."""
    lines = [
        f"Analogy score for {candidate_id}:",
        f"  Final score: {final_score:.3f}",
        "  Breakdown:",
        f"    - Embedding: {breakdown['embedding']:.3f}",
        f"    - KG relationships: {breakdown['kg_relationships']:.3f}",
        f"    - Co-occurrence: {breakdown['cooccurrence']:.3f}"
    ]
    return "\n".join(lines)
