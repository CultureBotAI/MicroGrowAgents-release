"""
Confidence Propagation Service for MicroGrowAgents.

Provides standardized confidence scoring and propagation through agent workflows.

Design:
- Standardized confidence levels: high (>0.8), medium (0.5-0.8), low (<0.5)
- Confidence propagation: Child confidence = parent_confidence × child_confidence
- Confidence aggregation: Multiple sources → weighted average
- Uncertainty quantification: Track confidence sources and factors

Example:
    GenomeFunctionAgent: 0.8 confidence (pathway 75% complete)
      ↓
    CofactorMediaAgent: 0.8 × 0.9 = 0.72 (EC mapping confidence)
      ↓
    MediaFormulationAgent: 0.72 overall confidence for biotin recommendation

Author: MicroGrowAgents Team
Date: 2026-01-25
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class ConfidenceLevel(Enum):
    """Standardized confidence levels."""
    HIGH = "high"           # >0.8 - strong evidence, validated by multiple sources
    MEDIUM_HIGH = "medium-high"  # 0.7-0.8 - good evidence, some validation
    MEDIUM = "medium"       # 0.5-0.7 - moderate evidence, limited validation
    MEDIUM_LOW = "medium-low"    # 0.3-0.5 - weak evidence, single source
    LOW = "low"             # <0.3 - very weak evidence, speculative
    UNKNOWN = "unknown"     # Cannot determine confidence


@dataclass
class ConfidenceScore:
    """
    Confidence score with provenance tracking.

    Attributes:
        value: Numeric confidence (0-1)
        level: Standardized confidence level
        sources: List of evidence sources contributing to confidence
        factors: Dict of factors affecting confidence
        parent_confidence: Optional parent confidence (for propagation)
        notes: Additional notes about confidence assessment
    """
    value: float  # 0-1
    level: ConfidenceLevel
    sources: List[str]
    factors: Dict[str, float]
    parent_confidence: Optional[float] = None
    notes: Optional[str] = None

    def __post_init__(self):
        """Validate confidence value."""
        if not 0 <= self.value <= 1:
            raise ValueError(f"Confidence value must be 0-1, got {self.value}")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "value": self.value,
            "level": self.level.value,
            "sources": self.sources,
            "factors": self.factors,
            "parent_confidence": self.parent_confidence,
            "notes": self.notes
        }

    @classmethod
    def from_value(
        cls,
        value: float,
        sources: Optional[List[str]] = None,
        factors: Optional[Dict[str, float]] = None,
        notes: Optional[str] = None
    ) -> "ConfidenceScore":
        """
        Create confidence score from numeric value.

        Args:
            value: Confidence value (0-1)
            sources: Evidence sources
            factors: Confidence factors
            notes: Additional notes

        Returns:
            ConfidenceScore instance
        """
        level = cls._value_to_level(value)
        return cls(
            value=value,
            level=level,
            sources=sources or [],
            factors=factors or {},
            notes=notes
        )

    @staticmethod
    def _value_to_level(value: float) -> ConfidenceLevel:
        """Convert numeric value to confidence level."""
        if value > 0.8:
            return ConfidenceLevel.HIGH
        elif value > 0.7:
            return ConfidenceLevel.MEDIUM_HIGH
        elif value > 0.5:
            return ConfidenceLevel.MEDIUM
        elif value > 0.3:
            return ConfidenceLevel.MEDIUM_LOW
        else:
            return ConfidenceLevel.LOW


class ConfidenceService:
    """
    Service for confidence scoring and propagation.

    Provides utilities for:
    1. Creating standardized confidence scores
    2. Propagating confidence through agent workflows
    3. Aggregating confidence from multiple sources
    4. Tracking confidence provenance

    Example:
        >>> service = ConfidenceService()
        >>> # Parent agent confidence
        >>> parent = service.create_confidence(
        ...     value=0.8,
        ...     sources=["genome_annotation"],
        ...     factors={"pathway_completeness": 0.75}
        ... )
        >>> # Child agent propagates confidence
        >>> child = service.propagate_confidence(
        ...     parent_confidence=parent,
        ...     child_value=0.9,
        ...     child_sources=["ec_mapping"]
        ... )
        >>> child.value  # 0.8 × 0.9 = 0.72
        0.72
    """

    def create_confidence(
        self,
        value: float,
        sources: Optional[List[str]] = None,
        factors: Optional[Dict[str, float]] = None,
        notes: Optional[str] = None
    ) -> ConfidenceScore:
        """
        Create standardized confidence score.

        Args:
            value: Confidence value (0-1)
            sources: Evidence sources
            factors: Confidence factors (each 0-1)
            notes: Additional notes

        Returns:
            ConfidenceScore instance

        Example:
            >>> service = ConfidenceService()
            >>> conf = service.create_confidence(
            ...     value=0.8,
            ...     sources=["pathway_analysis", "literature"],
            ...     factors={"pathway_completeness": 0.75, "literature_support": 0.85}
            ... )
            >>> conf.level
            <ConfidenceLevel.HIGH: 'high'>
        """
        return ConfidenceScore.from_value(
            value=value,
            sources=sources,
            factors=factors,
            notes=notes
        )

    def propagate_confidence(
        self,
        parent_confidence: ConfidenceScore,
        child_value: float,
        child_sources: Optional[List[str]] = None,
        child_factors: Optional[Dict[str, float]] = None,
        notes: Optional[str] = None
    ) -> ConfidenceScore:
        """
        Propagate confidence from parent to child agent.

        Child confidence = parent_value × child_value

        This ensures confidence never increases through propagation - it can only
        stay the same or decrease.

        Args:
            parent_confidence: Parent agent's confidence
            child_value: Child agent's independent confidence
            child_sources: Child agent's evidence sources
            child_factors: Child agent's confidence factors
            notes: Additional notes

        Returns:
            Propagated confidence score

        Example:
            >>> service = ConfidenceService()
            >>> parent = service.create_confidence(0.8, sources=["genome"])
            >>> child = service.propagate_confidence(
            ...     parent_confidence=parent,
            ...     child_value=0.9,
            ...     child_sources=["ec_mapping"]
            ... )
            >>> child.value
            0.72
            >>> child.parent_confidence
            0.8
        """
        propagated_value = parent_confidence.value * child_value

        # Combine sources
        combined_sources = list(set(parent_confidence.sources + (child_sources or [])))

        # Combine factors
        combined_factors = {**parent_confidence.factors, **(child_factors or {})}

        return ConfidenceScore(
            value=propagated_value,
            level=ConfidenceScore._value_to_level(propagated_value),
            sources=combined_sources,
            factors=combined_factors,
            parent_confidence=parent_confidence.value,
            notes=notes
        )

    def aggregate_confidence(
        self,
        confidences: List[Tuple[float, float]],
        sources: Optional[List[str]] = None,
        method: str = "weighted_average"
    ) -> ConfidenceScore:
        """
        Aggregate confidence from multiple sources.

        Args:
            confidences: List of (value, weight) tuples
            sources: Combined evidence sources
            method: Aggregation method (weighted_average, min, max, product)

        Returns:
            Aggregated confidence score

        Example:
            >>> service = ConfidenceService()
            >>> # Combine 3 methods with different weights
            >>> conf = service.aggregate_confidence(
            ...     confidences=[
            ...         (0.95, 3.0),  # GapMind (weight=3)
            ...         (0.70, 2.0),  # Pathway (weight=2)
            ...         (0.60, 1.0),  # FBA (weight=1)
            ...     ],
            ...     sources=["gapmind", "pathway", "fba"]
            ... )
            >>> conf.value  # (0.95*3 + 0.70*2 + 0.60*1) / (3+2+1)
            0.7833...
        """
        if not confidences:
            return ConfidenceScore.from_value(0.0, sources=sources or [])

        if method == "weighted_average":
            total_value = sum(value * weight for value, weight in confidences)
            total_weight = sum(weight for _, weight in confidences)
            aggregated_value = total_value / total_weight if total_weight > 0 else 0.0

        elif method == "min":
            aggregated_value = min(value for value, _ in confidences)

        elif method == "max":
            aggregated_value = max(value for value, _ in confidences)

        elif method == "product":
            aggregated_value = 1.0
            for value, _ in confidences:
                aggregated_value *= value

        else:
            raise ValueError(f"Unknown aggregation method: {method}")

        # Build factors dict
        factors = {
            f"source_{i+1}": value
            for i, (value, weight) in enumerate(confidences)
        }

        return ConfidenceScore.from_value(
            value=aggregated_value,
            sources=sources or [],
            factors=factors,
            notes=f"Aggregated using {method} method"
        )

    def assess_agreement(
        self,
        predictions: Dict[str, Any],
        method_weights: Optional[Dict[str, float]] = None
    ) -> Tuple[float, str]:
        """
        Assess agreement between multiple methods.

        Args:
            predictions: Dict[method_name, prediction_value]
            method_weights: Optional weights for each method

        Returns:
            Tuple of (agreement_score, agreement_level)
            - agreement_score: 0-1 (1 = perfect agreement)
            - agreement_level: "perfect", "high", "medium", "low"

        Example:
            >>> service = ConfidenceService()
            >>> score, level = service.assess_agreement({
            ...     "pathway": "auxotrophic",
            ...     "gapmind": "auxotrophic",
            ...     "fba": "auxotrophic"
            ... })
            >>> score
            1.0
            >>> level
            'perfect'
        """
        if not predictions:
            return 0.0, "unknown"

        # Count agreement
        prediction_counts: dict[str, int] = {}
        for pred in predictions.values():
            prediction_counts[pred] = prediction_counts.get(pred, 0) + 1

        # Most common prediction
        max_count = max(prediction_counts.values())
        total_count = len(predictions)

        agreement_score = max_count / total_count

        # Categorize agreement level
        if agreement_score == 1.0:
            agreement_level = "perfect"
        elif agreement_score >= 0.75:
            agreement_level = "high"
        elif agreement_score >= 0.5:
            agreement_level = "medium"
        else:
            agreement_level = "low"

        return agreement_score, agreement_level

    def explain_confidence(
        self,
        confidence: ConfidenceScore
    ) -> str:
        """
        Generate human-readable explanation of confidence.

        Args:
            confidence: Confidence score to explain

        Returns:
            Explanation string

        Example:
            >>> service = ConfidenceService()
            >>> conf = service.create_confidence(
            ...     value=0.72,
            ...     sources=["genome", "ec_mapping"],
            ...     factors={"pathway_completeness": 0.8, "ec_mapping": 0.9}
            ... )
            >>> print(service.explain_confidence(conf))
            Confidence: 0.72 (medium-high)
            Sources: genome, ec_mapping
            Factors:
              - pathway_completeness: 0.80
              - ec_mapping: 0.90
        """
        lines = [
            f"Confidence: {confidence.value:.2f} ({confidence.level.value})"
        ]

        if confidence.sources:
            lines.append(f"Sources: {', '.join(confidence.sources)}")

        if confidence.factors:
            lines.append("Factors:")
            for factor, value in confidence.factors.items():
                lines.append(f"  - {factor}: {value:.2f}")

        if confidence.parent_confidence is not None:
            lines.append(f"Parent confidence: {confidence.parent_confidence:.2f}")
            lines.append(f"Propagation: {confidence.parent_confidence:.2f} × {confidence.value/confidence.parent_confidence:.2f} = {confidence.value:.2f}")

        if confidence.notes:
            lines.append(f"Notes: {confidence.notes}")

        return "\n".join(lines)


# Global confidence service instance (singleton pattern)
_global_confidence_service: Optional[ConfidenceService] = None


def get_confidence_service() -> ConfidenceService:
    """
    Get global confidence service instance (singleton).

    Returns:
        Global ConfidenceService instance

    Example:
        >>> service = get_confidence_service()
        >>> conf = service.create_confidence(0.8, sources=["genome"])
    """
    global _global_confidence_service

    if _global_confidence_service is None:
        _global_confidence_service = ConfidenceService()

    return _global_confidence_service
