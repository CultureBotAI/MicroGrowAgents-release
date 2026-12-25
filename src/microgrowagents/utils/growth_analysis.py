"""
Growth analysis utilities for CUB/FBA comparison.

Provides functions to:
- Calculate CUB/FBA ratios
- Identify growth bottlenecks
- Interpret limitation categories
- Suggest optimization strategies

Author: MicroGrowAgents Team
"""

import logging
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)


def calculate_cub_fba_ratio(
    cub_max_rate: float,
    fba_actual_rate: float,
) -> float:
    """
    Calculate CUB/FBA ratio.

    Ratio = fba_actual_rate / cub_max_rate

    High ratio (>0.8): Near optimal growth
    Low ratio (<0.5): Strong limitations present

    Args:
        cub_max_rate: CUB-predicted maximal growth rate (1/h)
        fba_actual_rate: FBA-predicted actual growth rate (1/h)

    Returns:
        CUB/FBA ratio (0-1, or >1 if FBA exceeds CUB)

    Example:
        >>> calculate_cub_fba_ratio(0.5, 0.4)
        0.8
        >>> calculate_cub_fba_ratio(0.5, 0.2)
        0.4
    """
    if cub_max_rate <= 0:
        logger.warning("CUB max rate is 0 or negative, cannot calculate ratio")
        return 0.0

    ratio = fba_actual_rate / cub_max_rate

    # Ratio > 1 suggests model inconsistency
    if ratio > 1.0:
        logger.warning(
            f"FBA rate ({fba_actual_rate:.3f}) exceeds CUB max rate ({cub_max_rate:.3f}). "
            f"This may indicate model errors."
        )

    return ratio


def categorize_limitation(ratio: float) -> str:
    """
    Categorize growth limitation based on CUB/FBA ratio.

    Categories:
    - optimal: ratio > 0.8 (near maximal potential)
    - moderate: 0.5 < ratio <= 0.8 (some limitations)
    - strong: 0.2 < ratio <= 0.5 (major limitations)
    - severe: ratio <= 0.2 (critical limitations)

    Args:
        ratio: CUB/FBA ratio

    Returns:
        Limitation category string

    Example:
        >>> categorize_limitation(0.9)
        'optimal'
        >>> categorize_limitation(0.6)
        'moderate'
        >>> categorize_limitation(0.3)
        'strong'
        >>> categorize_limitation(0.1)
        'severe'
    """
    if ratio > 0.8:
        return "optimal"
    elif ratio > 0.5:
        return "moderate"
    elif ratio > 0.2:
        return "strong"
    else:
        return "severe"


def identify_bottlenecks(
    ratio: float,
    limitation_category: str,
    gapmind_gaps: List[str] | None = None,
    missing_transporters: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Identify specific growth bottlenecks.

    Integrates multiple data sources:
    - CUB/FBA ratio
    - GapMind metabolic gaps
    - Missing transporters

    Args:
        ratio: CUB/FBA ratio
        limitation_category: Limitation category
        gapmind_gaps: List of GapMind-detected gaps (optional)
        missing_transporters: List of missing transporters (optional)

    Returns:
        Dict with bottleneck analysis

    Example:
        >>> bottlenecks = identify_bottlenecks(
        ...     0.3,
        ...     "strong",
        ...     gapmind_gaps=["L-arginine", "L-lysine"]
        ... )
        >>> "auxotrophies" in bottlenecks["primary_bottlenecks"]
        True
    """
    bottlenecks: dict = {
        "ratio": ratio,
        "category": limitation_category,
        "primary_bottlenecks": [],
        "secondary_bottlenecks": [],
        "recommendations": [],
    }

    # Analyze based on category
    if limitation_category == "optimal":
        bottlenecks["primary_bottlenecks"].append("No major bottlenecks")
        bottlenecks["recommendations"].append(
            "Growth is near optimal. No changes needed."
        )

    elif limitation_category == "moderate":
        bottlenecks["primary_bottlenecks"].extend([
            "Minor nutrient limitations",
            "Possible transporter availability issues",
        ])
        bottlenecks["recommendations"].extend([
            "Check transporter genes for key nutrients",
            "Consider minor media optimizations",
        ])

    elif limitation_category == "strong":
        bottlenecks["primary_bottlenecks"].extend([
            "Likely auxotrophies present",
            "Missing biosynthetic pathways",
        ])
        bottlenecks["recommendations"].extend([
            "Run GapMind to identify specific auxotrophies",
            "Supplement medium with identified auxotrophic requirements",
            "Check for missing transporters",
        ])

    else:  # severe
        bottlenecks["primary_bottlenecks"].extend([
            "Critical metabolic gaps",
            "Medium likely unsuitable",
        ])
        bottlenecks["recommendations"].extend([
            "Use GapMind for comprehensive pathway analysis",
            "Consider alternative media (MediaMatchAgent)",
            "Review organism-specific literature",
        ])

    # Integrate GapMind data
    if gapmind_gaps:
        bottlenecks["auxotrophies"] = gapmind_gaps
        bottlenecks["recommendations"].append(
            f"Supplement medium with: {', '.join(gapmind_gaps)}"
        )

    # Integrate transporter data
    if missing_transporters:
        bottlenecks["missing_transporters"] = missing_transporters
        bottlenecks["secondary_bottlenecks"].append(
            "Missing transporters for essential nutrients"
        )

    return bottlenecks


def suggest_media_optimization(
    bottlenecks: Dict[str, Any]
) -> List[str]:
    """
    Suggest media optimization strategies based on bottlenecks.

    Args:
        bottlenecks: Bottleneck analysis from identify_bottlenecks()

    Returns:
        List of optimization suggestions

    Example:
        >>> bottlenecks = {
        ...     "category": "strong",
        ...     "auxotrophies": ["L-arginine", "L-lysine"]
        ... }
        >>> suggestions = suggest_media_optimization(bottlenecks)
        >>> len(suggestions) > 0
        True
    """
    suggestions = []
    category = bottlenecks.get("category", "unknown")

    if category == "optimal":
        suggestions.append("No optimization needed - growth is near optimal")

    elif category == "moderate":
        suggestions.extend([
            "Increase concentrations of limiting nutrients",
            "Check pH and temperature optimization",
            "Consider adding trace elements or vitamins",
        ])

    elif category in ["strong", "severe"]:
        # Check for specific auxotrophies
        auxotrophies = bottlenecks.get("auxotrophies", [])
        if auxotrophies:
            suggestions.append(
                f"Add supplements for auxotrophies: {', '.join(auxotrophies)}"
            )

        # Check for missing transporters
        transporters = bottlenecks.get("missing_transporters", [])
        if transporters:
            suggestions.append(
                "Provide nutrients in alternative forms (check transporter specificity)"
            )

        # General suggestions
        suggestions.extend([
            "Try rich/complex medium (e.g., LB, TSB) as baseline",
            "Use MediaMatchAgent to find phylogenetically similar media",
            "Review organism-specific growth conditions in literature",
        ])

    return suggestions


def compare_growth_conditions(
    conditions: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Compare growth across multiple media conditions.

    Args:
        conditions: List of growth predictions for different media

    Returns:
        Dict with comparative analysis

    Example:
        >>> conditions = [
        ...     {"media": "MP", "cub_fba_ratio": 0.8, "fba_rate": 0.4},
        ...     {"media": "LB", "cub_fba_ratio": 0.6, "fba_rate": 0.3},
        ... ]
        >>> comparison = compare_growth_conditions(conditions)
        >>> comparison["best_medium"]
        'MP'
    """
    if not conditions:
        return {"error": "No conditions to compare"}

    # Sort by CUB/FBA ratio (descending)
    sorted_conditions = sorted(
        conditions,
        key=lambda x: x.get("cub_fba_ratio", 0.0),
        reverse=True,
    )

    best = sorted_conditions[0]
    worst = sorted_conditions[-1]

    return {
        "best_medium": best.get("media", "unknown"),
        "best_ratio": best.get("cub_fba_ratio", 0.0),
        "worst_medium": worst.get("media", "unknown"),
        "worst_ratio": worst.get("cub_fba_ratio", 0.0),
        "ranked_media": [c.get("media") for c in sorted_conditions],
        "all_conditions": sorted_conditions,
    }


def estimate_yield_improvement(
    current_ratio: float,
    optimized_ratio: float,
) -> Tuple[float, str]:
    """
    Estimate potential yield improvement from optimization.

    Args:
        current_ratio: Current CUB/FBA ratio
        optimized_ratio: Target CUB/FBA ratio after optimization

    Returns:
        Tuple of (improvement_factor, interpretation)

    Example:
        >>> improvement, interpretation = estimate_yield_improvement(0.4, 0.8)
        >>> improvement
        2.0
        >>> "2x" in interpretation
        True
    """
    if current_ratio <= 0:
        return 0.0, "Cannot estimate (invalid current ratio)"

    improvement = optimized_ratio / current_ratio

    if improvement > 2.0:
        interpretation = f"Major improvement possible (~{improvement:.1f}x yield increase)"
    elif improvement > 1.5:
        interpretation = f"Moderate improvement possible (~{improvement:.1f}x yield increase)"
    elif improvement > 1.2:
        interpretation = f"Minor improvement possible (~{improvement:.1f}x yield increase)"
    else:
        interpretation = "Limited improvement potential"

    return improvement, interpretation
