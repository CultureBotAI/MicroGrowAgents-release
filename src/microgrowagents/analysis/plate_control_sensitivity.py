"""Paired bootstrap summaries with one shared control draw per plate.

These helpers operate on an explicit per-well AUC table. They do not read source
artifacts, select an endpoint, or change any retained analysis.
"""

from dataclasses import dataclass
from numbers import Integral

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike, NDArray


@dataclass(frozen=True)
class BootstrapMeans:
    """Candidate and control means from the same bootstrap iterations."""

    candidate_ids: tuple[str, ...]
    candidate_plates: tuple[int, ...]
    plate_ids: tuple[int, ...]
    candidate_means: NDArray[np.float64]
    control_means: NDArray[np.float64]

    @property
    def control_for_candidates(self) -> NDArray[np.float64]:
        """Return each candidate's plate control, reusing shared draws."""
        positions = {plate: index for index, plate in enumerate(self.plate_ids)}
        return self.control_means[:, [positions[plate] for plate in self.candidate_plates]]

    @property
    def raw(self) -> NDArray[np.float64]:
        """Return resampled candidate means without control adjustment."""
        return self.candidate_means

    @property
    def subtracted(self) -> NDArray[np.float64]:
        """Subtract the same resampled plate-control mean from each candidate."""
        return self.candidate_means - self.control_for_candidates

    @property
    def zero_control_mask(self) -> NDArray[np.bool_]:
        """Mark candidate iterations with an exactly zero control denominator."""
        return self.control_for_candidates == 0

    @property
    def ratio(self) -> NDArray[np.float64]:
        """Divide by shared controls; keep signed ratios and mark zero as NaN."""
        controls = self.control_for_candidates
        result = np.full_like(self.candidate_means, np.nan)
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            np.divide(self.candidate_means, controls, out=result, where=controls != 0)
        return result


@dataclass(frozen=True)
class RankingResult:
    """Descending ranks and fractional top-k membership per complete row."""

    average_ranks: NDArray[np.float64]
    top_k_membership: NDArray[np.float64]
    valid_rows: NDArray[np.bool_]

    @property
    def invalid_row_count(self) -> int:
        """Count rows invalidated by at least one nonfinite candidate."""
        return int(np.count_nonzero(~self.valid_rows))


def _validated_wells(wells: pd.DataFrame, control_condition: str) -> pd.DataFrame:
    required = ("plate", "well", "condition", "auc")
    missing = set(required) - set(wells.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    if wells.columns.duplicated().any():
        raise ValueError("Duplicate columns are not allowed")
    frame = wells.loc[:, list(required)].copy()
    if frame.empty:
        raise ValueError("At least one candidate and plate control are required")
    if not isinstance(control_condition, str) or not control_condition.strip():
        raise ValueError("control_condition must be a nonempty string")
    if not all(isinstance(value, Integral) and not isinstance(value, bool) for value in frame["plate"]):
        raise ValueError("plate identifiers must be integers")
    for column in ("well", "condition"):
        if not all(isinstance(value, str) and bool(value.strip()) for value in frame[column]):
            raise ValueError(f"{column} identifiers must be nonempty strings")
    if frame.duplicated(["plate", "well"]).any():
        raise ValueError("Each plate and well pair must be unique")
    try:
        values = frame["auc"].to_numpy(dtype=float)
    except (ValueError, TypeError) as error:
        raise ValueError("auc values must be finite numbers") from error
    if not np.isfinite(values).all():
        raise ValueError("auc values must be finite numbers")
    frame["auc"] = values
    candidates = frame[frame["condition"] != control_condition]
    if candidates.empty:
        raise ValueError("At least one candidate is required")
    if (candidates.groupby("condition")["plate"].nunique() != 1).any():
        raise ValueError("Each candidate condition must belong to exactly one plate")
    for plate, plate_rows in frame.groupby("plate"):
        if not (plate_rows["condition"] == control_condition).any():
            raise ValueError(f"Plate {plate} has no {control_condition} control wells")
    if (frame.groupby(["plate", "condition"]).size() < 2).any():
        raise ValueError("At least two wells are required per candidate and plate-control group")
    return frame.sort_values(["plate", "condition", "well"], kind="stable")


def bootstrap_means(
    wells: pd.DataFrame,
    *,
    seed: int,
    n_bootstrap: int,
    control_condition: str = "ctrl_media",
) -> BootstrapMeans:
    """Resample wells within groups, sharing one control draw per plate.

    Candidate groups are sampled independently. Every transformation uses the
    same candidate and plate-control draws. Stable group and well ordering makes
    a seed independent of input row order; no observed wells are modified.
    """
    if not isinstance(n_bootstrap, Integral) or isinstance(n_bootstrap, bool) or n_bootstrap < 1:
        raise ValueError("n_bootstrap must be a positive integer")
    if not isinstance(seed, Integral) or isinstance(seed, bool) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    frame = _validated_wells(wells, control_condition)
    plate_ids = tuple(int(plate) for plate in sorted(frame["plate"].unique()))
    candidates = frame[frame["condition"] != control_condition]
    candidate_ids = tuple(sorted(candidates["condition"].unique()))
    candidate_plates = tuple(
        int(candidates.loc[candidates["condition"] == condition, "plate"].iloc[0])
        for condition in candidate_ids
    )
    rng = np.random.default_rng(seed)

    def sample_means(values: NDArray[np.float64]) -> NDArray[np.float64]:
        indices = rng.integers(0, len(values), size=(n_bootstrap, len(values)))
        # Divide before summing so finite extreme inputs do not overflow a sum.
        return np.sum(values[indices] / len(values), axis=1)

    controls = frame[frame["condition"] == control_condition]
    control_means = np.column_stack([
        sample_means(controls.loc[controls["plate"] == plate, "auc"].to_numpy(dtype=float))
        for plate in plate_ids
    ])
    candidate_means = np.column_stack([
        sample_means(candidates.loc[candidates["condition"] == condition, "auc"].to_numpy(dtype=float))
        for condition in candidate_ids
    ])
    return BootstrapMeans(candidate_ids, candidate_plates, plate_ids, candidate_means, control_means)


def rank_candidates(values: ArrayLike, *, top_k: int) -> RankingResult:
    """Rank finite rows descending and share top-k mass equally across ties.

    A single nonfinite value invalidates the entire row, rather than allowing
    candidates on unaffected plates to receive ranks in a smaller competition.
    Invalid rows contain NaN for every rank and membership value.
    """
    array = np.asarray(values, dtype=float)
    if array.ndim != 2 or array.shape[1] == 0:
        raise ValueError("values must be a two-dimensional array with at least one candidate")
    if not isinstance(top_k, Integral) or isinstance(top_k, bool) or not 1 <= top_k <= array.shape[1]:
        raise ValueError("top_k must be an integer between one and the candidate count")
    valid_rows = np.isfinite(array).all(axis=1)
    ranks = np.full_like(array, np.nan)
    membership = np.full_like(array, np.nan)
    for index in np.flatnonzero(valid_rows):
        order = np.argsort(-array[index], kind="stable")
        ordered = array[index, order]
        starts = np.flatnonzero(np.r_[True, ordered[1:] != ordered[:-1]])
        sizes = np.diff(np.r_[starts, len(order)])
        ranks[index, order] = np.repeat(starts + (sizes + 1) / 2, sizes)
        membership[index, order] = np.repeat(np.clip(top_k - starts, 0, sizes) / sizes, sizes)
    return RankingResult(ranks, membership, valid_rows)
