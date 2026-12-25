"""Supplementary error metrics for complete retained held-out predictions.

No helper fits a model, discovers artifacts, or changes a retained prediction.
Bootstrap rows must represent the independent units of the supplied evaluation.
"""

from collections.abc import Mapping, Sequence
from numbers import Integral
from typing import TypedDict

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import spearmanr


class PointMetrics(TypedDict):
    """Pooled point metrics, with explicitly undefined ranking statistics."""

    n: int
    rmse: float
    mae: float
    r2: float | None
    spearman: float | None
    precision_at_k: float | None
    precision_at_k_reason: str | None


class ErrorDraws(TypedDict):
    """Corresponding RMSE and MAE values in shared bootstrap-draw order."""

    rmse: NDArray[np.float64]
    mae: NDArray[np.float64]


def _vector(values: ArrayLike, name: str) -> NDArray[np.float64]:
    try:
        result = np.asarray(values, dtype=np.float64)
    except (ValueError, TypeError) as error:
        raise ValueError(f"{name} must contain finite numeric values") from error
    if result.ndim != 1 or result.size < 2:
        raise ValueError(f"{name} must be a one-dimensional array with at least two rows")
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must contain only finite values; rows cannot be dropped")
    return result


def _pair(y: ArrayLike, pred: ArrayLike) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    observed = _vector(y, "observed")
    predicted = _vector(pred, "predicted")
    if observed.shape != predicted.shape:
        raise ValueError("observed and predicted arrays must have equal lengths")
    return observed, predicted


def _positive_integer(value: int, name: str) -> int:
    if not isinstance(value, Integral) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return int(value)


def _residuals(observed: NDArray[np.float64], predicted: NDArray[np.float64]) -> NDArray[np.float64]:
    with np.errstate(over="ignore", invalid="ignore"):
        residuals = predicted - observed
        squared = residuals**2
    if not np.isfinite(squared).all():
        raise ValueError("Squared prediction errors exceed finite numeric range")
    return residuals


def point_metrics(y: ArrayLike, pred: ArrayLike, k: int = 5) -> PointMetrics:
    """Summarize pooled held-out errors and descending top-k agreement.

    R2 uses the mean of all supplied observations as its denominator reference.
    It is undefined for constant observations. Spearman is undefined when either
    vector has population standard deviation below 1e-9, matching the retained
    benchmark's constant-prediction convention. Top-k precision is undefined when
    exact ties cross either cutoff; ties entirely within a selected set are fine.
    """
    observed, predicted = _pair(y, pred)
    k = _positive_integer(k, "k")
    if k > observed.size:
        raise ValueError("k must not exceed the number of observations")
    errors = _residuals(observed, predicted)
    ss_total = float(np.sum((observed - observed.mean()) ** 2))
    r2 = float(1 - np.sum(errors**2) / ss_total) if ss_total > 0 else None
    spearman = None
    if np.std(observed) >= 1e-9 and np.std(predicted) >= 1e-9:
        spearman = float(spearmanr(observed, predicted).statistic)
    observed_order = np.argsort(observed)[::-1]
    predicted_order = np.argsort(predicted)[::-1]
    tied = []
    if k < observed.size:
        for name, values, order in (
            ("observed", observed, observed_order),
            ("predicted", predicted, predicted_order),
        ):
            if values[order[k - 1]] == values[order[k]]:
                tied.append(name)
    reason = f"{' and '.join(tied)} top-{k} boundary contains tied values" if tied else None
    precision = None if tied else float(len(set(observed_order[:k]) & set(predicted_order[:k])) / k)
    return {
        "n": int(observed.size),
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "mae": float(np.mean(np.abs(errors))),
        "r2": r2,
        "spearman": spearman,
        "precision_at_k": precision,
        "precision_at_k_reason": reason,
    }


def paired_error_bootstrap(
    y: ArrayLike,
    predictions: Mapping[str, ArrayLike],
    iterations: int,
    seed: int,
    groups: Sequence[str] | None = None,
) -> dict[str, ErrorDraws]:
    """Resample independent rows or whole groups, sharing draws across models.

    Without groups, each row must be an independent unit, such as a condition mean.
    With groups, sorted unique IDs are sampled uniformly with replacement and all
    rows of each selected group are retained, including each repeated selection.
    Error metrics weight the pooled rows equally; unequal group sizes therefore
    vary the number of rows per draw. RMSE is the root of pooled mean squared error,
    never the mean of individual absolute errors. Draws condition on the retained
    fitted predictions: models are not retrained and selection uncertainty is absent.
    """
    iterations = _positive_integer(iterations, "iterations")
    if not isinstance(seed, Integral) or isinstance(seed, bool) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    seed = int(seed)
    observed = _vector(y, "observed")
    if not predictions:
        raise ValueError("At least one prediction model is required")
    errors_by_model: dict[str, NDArray[np.float64]] = {}
    for name, values in predictions.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Each prediction model must have a nonempty string name")
        _, predicted = _pair(observed, values)
        errors_by_model[name] = _residuals(observed, predicted)
    generator = np.random.default_rng(seed)
    result: dict[str, ErrorDraws] = {}
    if groups is not None:
        identifiers = np.asarray(groups, dtype=object)
        if identifiers.shape != observed.shape or not all(
            isinstance(value, str) and value.strip() for value in identifiers
        ):
            raise ValueError("groups must provide one nonempty string ID per observation")
        unique = sorted(set(identifiers))
        if len(unique) < 2:
            raise ValueError("groups must identify at least two independent resampling units")
        members = [np.flatnonzero(identifiers == group) for group in unique]
        group_indices = generator.integers(0, len(unique), size=(iterations, len(unique)))
        sizes = np.array([len(indices) for indices in members])
        sampled_size = np.sum(sizes[group_indices], axis=1)
        for name, errors in errors_by_model.items():
            squared_sums = np.array([np.sum(errors[indices] ** 2) for indices in members])
            absolute_sums = np.array([np.sum(np.abs(errors[indices])) for indices in members])
            result[name] = {
                "rmse": np.sqrt(np.sum(squared_sums[group_indices], axis=1) / sampled_size),
                "mae": np.sum(absolute_sums[group_indices], axis=1) / sampled_size,
            }
        return result
    indices = generator.integers(0, observed.size, size=(iterations, observed.size))
    for name, errors in errors_by_model.items():
        sampled = errors[indices]
        result[name] = {
            "rmse": np.sqrt(np.mean(sampled**2, axis=1)),
            "mae": np.mean(np.abs(sampled), axis=1),
        }
    return result
