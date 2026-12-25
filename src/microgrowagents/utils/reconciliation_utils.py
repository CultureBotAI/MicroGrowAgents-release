"""
Utility functions for ReconcileAgent.

Helper functions for reconciliation analysis:
- Loading experimental data
- Agreement score calculation
- Discrepancy classification
- Rationale generation
- FBA to OD600 conversion
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def load_experimental_data(
    data_path: str | Path,
    source_data_id: Optional[str] = None
) -> pd.DataFrame:
    """
    Load experimental growth results with optional source data ID prefixing.

    Args:
        data_path: Path to replicate_statistics.tsv file or directory
        source_data_id: Source experimental data ID for file prefixing

    Returns:
        DataFrame with experimental results

    Example:
        >>> df = load_experimental_data(
        ...     "outputs/experimental_analysis",
        ...     source_data_id="v10_maxprooptblock_long__results"
        ... )
        >>> "Condition_ID" in df.columns
        True
        >>> df["Condition_ID"].iloc[0]
        'MPOB_001'
    """
    data_path = Path(data_path)

    # If directory, look for replicate_statistics.tsv with source_data_id prefix
    if data_path.is_dir():
        if source_data_id:
            file_path = data_path / f"{source_data_id}_replicate_statistics.tsv"
        else:
            # Search for any replicate_statistics.tsv file
            files = list(data_path.glob("*_replicate_statistics.tsv"))
            if not files:
                raise FileNotFoundError(
                    f"No replicate_statistics.tsv file found in {data_path}"
                )
            file_path = files[0]
    else:
        file_path = data_path

    if not file_path.exists():
        raise FileNotFoundError(f"Experimental data not found: {file_path}")

    df = pd.read_csv(file_path, sep="\t")
    logger.info(f"Loaded {len(df)} experimental conditions from {file_path.name}")

    return df


def calculate_agreement_score(
    predicted: List[bool] | np.ndarray,
    observed: List[bool] | np.ndarray,
    threshold: float = 0.8
) -> Dict[str, float]:
    """
    Calculate agreement metrics between predicted and observed outcomes.

    Args:
        predicted: Binary predictions (True=growth, False=no growth)
        observed: Binary observations (True=growth, False=no growth)
        threshold: Agreement threshold for classification

    Returns:
        Dictionary with agreement metrics:
            - agreement_rate: Fraction of matching predictions
            - precision: True positives / (True positives + False positives)
            - recall: True positives / (True positives + False negatives)
            - f1_score: Harmonic mean of precision and recall

    Example:
        >>> predicted = [True, True, False, False]
        >>> observed = [True, False, False, True]
        >>> scores = calculate_agreement_score(predicted, observed)
        >>> scores["agreement_rate"]
        0.5
    """
    predicted = np.array(predicted, dtype=bool)
    observed = np.array(observed, dtype=bool)

    if len(predicted) != len(observed):
        raise ValueError(
            f"Length mismatch: predicted={len(predicted)}, observed={len(observed)}"
        )

    # Calculate confusion matrix elements
    # predicted/observed are bool ndarrays — use element-wise ~ (not the scalar
    # `not`, which raises on arrays; this was a bad E712 autofix).
    true_positives = np.sum(predicted & observed)
    true_negatives = np.sum(~predicted & ~observed)
    false_positives = np.sum(predicted & ~observed)
    false_negatives = np.sum(~predicted & observed)

    total = len(predicted)
    agreement_rate = (true_positives + true_negatives) / total if total > 0 else 0.0

    # Calculate precision, recall, F1
    precision = (
        true_positives / (true_positives + false_positives)
        if (true_positives + false_positives) > 0
        else 0.0
    )
    recall = (
        true_positives / (true_positives + false_negatives)
        if (true_positives + false_negatives) > 0
        else 0.0
    )
    f1_score = (
        2 * (precision * recall) / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    return {
        "agreement_rate": agreement_rate,
        "precision": precision,
        "recall": recall,
        "f1_score": f1_score,
        "true_positives": int(true_positives),
        "true_negatives": int(true_negatives),
        "false_positives": int(false_positives),
        "false_negatives": int(false_negatives),
        "total": int(total),
    }


def classify_discrepancy(
    predicted: bool,
    observed: bool,
    predicted_value: Optional[float] = None,
    observed_value: Optional[float] = None
) -> Tuple[str, str]:
    """
    Classify type of discrepancy between prediction and observation.

    Args:
        predicted: Binary prediction (True=growth, False=no growth)
        observed: Binary observation (True=growth, False=no growth)
        predicted_value: Optional quantitative prediction (growth rate, OD600)
        observed_value: Optional quantitative observation

    Returns:
        Tuple of (discrepancy_type, severity):
            discrepancy_type: One of:
                - "agreement": Prediction matches observation
                - "predicted_growth_observed_no_growth": False positive
                - "predicted_no_growth_observed_growth": False negative
                - "quantitative_mismatch": Both show growth but values differ
            severity: "high", "medium", "low"

    Example:
        >>> classify_discrepancy(True, False)
        ('predicted_growth_observed_no_growth', 'high')
        >>> classify_discrepancy(True, True, 0.35, 0.95)
        ('quantitative_mismatch', 'medium')
    """
    # Binary discrepancies
    if predicted and not observed:
        return ("predicted_growth_observed_no_growth", "high")
    elif not predicted and observed:
        return ("predicted_no_growth_observed_growth", "high")
    elif predicted and observed:
        # Both show growth - check quantitative mismatch
        if predicted_value is not None and observed_value is not None:
            # Calculate relative difference
            rel_diff = abs(predicted_value - observed_value) / max(
                abs(observed_value), 0.01
            )
            if rel_diff > 0.5:
                return ("quantitative_mismatch", "medium")
            else:
                return ("agreement", "low")
        else:
            return ("agreement", "low")
    else:
        # Both show no growth
        return ("agreement", "low")


def generate_rationale(
    discrepancy_type: str,
    context: Dict[str, Any]
) -> Tuple[str, str]:
    """
    Generate rationale and solution for a discrepancy.

    Args:
        discrepancy_type: Type of discrepancy from classify_discrepancy
        context: Dictionary with contextual information:
            - condition_id: Condition identifier
            - media_composition: Dict of ingredients
            - organism: Organism ID
            - data_source: Prediction source (FBA, Genome, GapMind, etc.)

    Returns:
        Tuple of (rationale, solution)

    Example:
        >>> context = {
        ...     "condition_id": "MPOB_015",
        ...     "media_composition": {"NH4": 120},
        ...     "data_source": "FBA"
        ... }
        >>> rationale, solution = generate_rationale(
        ...     "predicted_growth_observed_no_growth",
        ...     context
        ... )
        >>> "ammonia" in rationale.lower() or "toxicity" in rationale.lower()
        True
    """
    data_source = context.get("data_source", "Unknown")
    media = context.get("media_composition", {})

    # Rationale templates based on discrepancy type and data source
    if discrepancy_type == "predicted_growth_observed_no_growth":
        # Check for potential toxicity
        if "NH4" in media and media.get("NH4", 0) > 100:
            rationale = (
                f"High ammonium concentration ({media['NH4']:.1f} mM) likely "
                "causes toxicity or pH stress. {data_source} model may not "
                "include ammonia inhibition kinetics."
            )
            solution = (
                "Add ammonia toxicity constraint to model. Measure pH in "
                "experimental wells to validate pH stress hypothesis."
            )
        elif "Methanol_mM" in media and media.get("Methanol_mM", 0) > 100:
            rationale = (
                f"High methanol concentration ({media['Methanol_mM']:.1f} mM) "
                "may cause formaldehyde accumulation. {data_source} model may "
                "not capture oxidation capacity limits."
            )
            solution = (
                "Add formaldehyde toxicity constraint to model. Validate with "
                "formaldehyde measurements in culture."
            )
        else:
            rationale = (
                f"{data_source} predicted growth but experimental shows no growth. "
                "Possible causes: (1) missing toxic compound in model, "
                "(2) kinetic limitations not captured by steady-state analysis, "
                "(3) pH/osmotic stress, (4) experimental error."
            )
            solution = (
                "Review media composition for toxic compounds. Check experimental "
                "conditions (pH, temperature). Validate inoculation success."
            )

    elif discrepancy_type == "predicted_no_growth_observed_growth":
        rationale = (
            f"{data_source} predicted auxotrophy or pathway gap, but organism "
            "grows in nutrient-deficient medium. Possible causes: "
            "(1) alternative biosynthetic pathway (annotation gap), "
            "(2) salvage pathway from media components, "
            "(3) nutrient reserves from inoculum, "
            "(4) non-canonical pathway not in database."
        )
        solution = (
            "Search for alternative biosynthetic genes. Check for salvage pathway "
            "enzymes. Review literature for non-canonical pathways. Verify "
            "inoculum preparation (pre-grown in rich medium?)."
        )

    elif discrepancy_type == "quantitative_mismatch":
        rationale = (
            f"{data_source} predicted growth rate differs from experimental OD600. "
            "Possible causes: (1) biomass composition mismatch, "
            "(2) maintenance energy incorrect, (3) substrate uptake limitations, "
            "(4) cofactor requirements not modeled."
        )
        solution = (
            "Refine biomass equation. Adjust maintenance ATP coefficient. "
            "Check substrate uptake rate constraints. Validate cofactor availability."
        )

    else:  # agreement or unknown
        rationale = "Prediction agrees with experimental observation."
        solution = "No action needed - validated prediction."

    return (rationale, solution)


def convert_fba_to_od(growth_rate: float, max_growth_rate: float = 0.5) -> float:
    """
    Convert FBA growth rate (1/h) to comparable OD600 metric.

    Simple linear scaling for comparison purposes.

    Args:
        growth_rate: FBA growth rate in 1/h
        max_growth_rate: Maximum expected growth rate for normalization

    Returns:
        Normalized OD600-equivalent value (0-1 scale)

    Example:
        >>> convert_fba_to_od(0.35, max_growth_rate=0.5)
        0.7
        >>> convert_fba_to_od(0.0)
        0.0
    """
    if growth_rate < 0:
        growth_rate = 0.0

    normalized = growth_rate / max_growth_rate if max_growth_rate > 0 else 0.0
    return min(normalized, 1.0)


def calculate_confidence_score(
    agreement_rate: float,
    cross_validation_scores: Dict[str, float]
) -> float:
    """
    Calculate confidence score for a prediction source.

    Confidence = 0.6 * agreement_rate + 0.4 * mean(cross_validation)

    Args:
        agreement_rate: Fraction of predictions matching experimental (0-1)
        cross_validation_scores: Dict of agreement scores with other sources

    Returns:
        Confidence score (0-1)

    Example:
        >>> calculate_confidence_score(0.85, {"FBA": 0.80, "Genome": 0.75})
        0.82
    """
    if not cross_validation_scores:
        return agreement_rate

    cross_val_mean = np.mean(list(cross_validation_scores.values()))
    confidence = 0.6 * agreement_rate + 0.4 * cross_val_mean

    return float(confidence)


def classify_growth(od_value: float, threshold: float = 0.1) -> bool:
    """
    Classify growth outcome based on OD600 value.

    Args:
        od_value: Normalized OD600 measurement
        threshold: Minimum OD for growth classification

    Returns:
        True if growth, False if no growth

    Example:
        >>> classify_growth(0.15)
        True
        >>> classify_growth(0.05)
        False
    """
    return bool(od_value > threshold)
