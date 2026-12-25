"""Design-only evaluation of the two executed six-factor designs (post hoc, exploratory).

Implements the pre-specified plan ``provenance/exploratory/v10_design_evaluation_v1.yaml``.
The analysis is new, post hoc and exploratory, and design-only: it reads no growth, Nd, fit
or other response, adds nothing to ``frozen_baseline.json`` and changes no frozen input,
output, pin or reported result.

Two designs are evaluated, each in its own declared box and never pooled: ``v10`` (round 1's
executed matrix) and ``matrix_20260129`` (the matrix round 2 executed). Every space-filling,
projection and estimability metric is computed on the unit scale ``u = (x - lo) / (hi - lo)``
and on the log scale ``v = (log10 x - log10 lo) / (log10 hi - log10 lo)``; raw mM is used only
for bounds, constraints, feasibility, the low-decade count and the generator's own criterion
(metrics.f), which documents unit dependence and is never used to rank.

This module holds the statistics only: scalings, metrics a-g, the reference sets, the
baseline generators, percentiles, the layout null and the seed-sweep call. File access,
provenance gates, the sweep's process pool and plotting live in
``scripts/run_design_evaluation.py``.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from scipy.linalg import solve_triangular
from scipy.spatial.distance import pdist
from scipy.stats import qmc

from microgrowagents.utils.design_constraints import create_mp_medium_filter
from microgrowagents.utils.maxpro_optblock import (
    CandidateSetGenerator,
    ExchangeOptimizer,
    MaxProCriterion,
)

PLAN_RELPATH = "provenance/exploratory/v10_design_evaluation_v1.yaml"
PLAN_SHA256 = "c0e5141bb491ebf403ba0a0cc3451d8a8dab32df6379884c4b7eeecd4e8c6c83"
AMENDMENTS_RELPATH = "provenance/exploratory/v10_design_evaluation_v1_amendments.yaml"
#: The amendments decided before the canary (A1-A5, interpretations and the exposure after the
#: freeze). A file without a pin, or a pin without the file, is refused.
AMENDMENTS_SHA256: str | None = "f9d67ed5fc3c2ef088a8be56ccd15237d7de71767e4a670a62fc5b09aa5c55e9"

#: scalings.factor_order; create_mp_medium_filter indexes columns by this position.
FACTORS: tuple[str, ...] = ("Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
#: Column names of the candidate pools and of the round-1 plate levels (inputs.v10_pool).
POOL_COLUMNS: tuple[str, ...] = (
    "Total_Phosphate_mM", "(NH4)2SO4_mM", "CoCl2", "Succinate_mM", "Methanol_mM", "PQQ",
)
PAIRS: tuple[tuple[int, int], ...] = tuple(itertools.combinations(range(len(FACTORS)), 2))
PAIR_NAMES: tuple[str, ...] = tuple(f"{FACTORS[a]}:{FACTORS[b]}" for a, b in PAIRS)
CONTROL = "ctrl_media"
DESIGNS: tuple[str, ...] = ("v10", "matrix_20260129")
ROUNDS: tuple[str, ...] = ("round1", "round2")
ROUND_DESIGN: dict[str, str] = {"round1": "v10", "round2": "matrix_20260129"}
ROUND_INDEX: dict[str, int] = {"round1": 1, "round2": 2}
SCALINGS: tuple[str, ...] = ("unit", "log")
BASELINES: tuple[str, ...] = ("pool_subset", "sobol_filtered", "lhs_filtered", "uniform_feasible")
REFERENCE_SETS: tuple[str, ...] = ("feasible", "box")
LAYOUT_OBJECTIVES: tuple[str, ...] = ("J_maxpro_unit", "J_maxpro_log", "H_sum")

#: regeneration.parameters_source and optimiser_typicality.call_per_seed.
N_POINTS = 69
POOL_SEED = 42
CANDIDATES_MULTIPLIER = 20
MAX_ITERATIONS = 50
CANDIDATE_SAMPLE_SIZE = 400
EXCHANGE_TOLERANCE = 1e-8
MAXPRO_EPSILON = 1e-6
#: metrics.f.identity_check: raw eps-0 MaxPro x prod_k range_k^(2/d) equals the unit one.
IDENTITY_EXPONENT = 2.0 / len(FACTORS)
IDENTITY_RTOL = 1e-9
#: regeneration.gate: every matrix row is a pool member within this relative tolerance.
MEMBERSHIP_GATE_RTOL = 1e-12
#: metrics.f.values.recorded (raw mM, as the generator computed and recorded them).
RECORDED_CRITERION: dict[str, float] = {"v10": 0.9615377417536678, "matrix_20260129": 0.6650877629782945}
#: The nitrogen offset CNRatioConstraint adds before dividing (reported C:N uses it too).
CN_DENOMINATOR_EPSILON = 1e-10
#: The two-sided 95% normal quantile for the Wilson interval of a sweep share.
Z95 = 1.959963984540054
#: outputs.headline_metrics, each on the unit and the log scale.
HEADLINE_METRICS: tuple[str, ...] = (
    "maxpro", "maximin", "cd2_sq", "min_occupied_bins_69", "max_ks_uniform",
    "min_2d_min_distance", "min_2d_occupied_cells_8x8", "max_abs_r", "d_efficiency",
    "spv_mean_feasible", "max_vif", "nearest_distance",
)
#: A baseline generator that needs more points than this has met an empty feasible region.
MAX_BASELINE_POINTS = 1 << 22

_DIRECTIONS: dict[str, str] = {
    "maxpro": "lower", "maxpro_eps0": "lower", "maximin": "higher", "cd2_sq": "lower",
    "occupied_bins": "higher", "ks_uniform": "lower", "min_gap": "higher",
    "min_occupied_bins": "higher", "max_ks_uniform": "lower", "min_min_gap": "higher",
    "min_distance": "higher", "occupied_cells": "higher", "pearson_r": "descriptive",
    "min_2d_min_distance": "higher", "min_2d_occupied_cells": "higher", "max_abs_r": "lower",
    "d_efficiency": "higher", "spv_mean": "lower", "spv_max": "lower", "max_vif": "lower",
    "nearest_distance": "descriptive", "low_decade_count": "descriptive",
    "low_log_tenth_count": "descriptive", "criterion_raw_mM": "lower",
}
_SIZED_PREFIXES: tuple[str, ...] = (
    "min_occupied_bins_", "occupied_bins_", "min_2d_occupied_cells_", "occupied_cells_",
    "spv_mean_", "spv_max_",
)
_WELL = re.compile(r"^([A-H])0?([1-9]|1[0-2])$")


def metric_direction(metric: str) -> str:
    """``higher``, ``lower`` or ``descriptive`` for a scalar metric name.

    Per-factor and per-pair names (``ks_uniform:PQQ``) take their base metric's direction;
    sized names (``occupied_bins_69``, ``spv_mean_feasible``) take their family's.
    """
    base = metric.split(":", 1)[0]
    if base in _DIRECTIONS:
        return _DIRECTIONS[base]
    for prefix in _SIZED_PREFIXES:
        if base.startswith(prefix):
            return _DIRECTIONS[prefix.rstrip("_")]
    raise KeyError(metric)


# --- scalings -------------------------------------------------------------------------------


def scale_unit(x: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """``u = (x - lo) / (hi - lo)`` in the design's own box."""
    low = np.asarray(lo, float)
    return np.asarray((np.asarray(x, float) - low) / (np.asarray(hi, float) - low), float)


def scale_log(x: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """``v = (log10 x - log10 lo) / (log10 hi - log10 lo)``; every level and bound must be > 0."""
    x, low, high = np.asarray(x, float), np.asarray(lo, float), np.asarray(hi, float)
    if (x <= 0).any() or (low <= 0).any():
        raise ValueError("log scaling needs strictly positive levels and bounds")
    return np.asarray((np.log10(x) - np.log10(low)) / (np.log10(high) - np.log10(low)), float)


def scale(x: np.ndarray, lo: np.ndarray, hi: np.ndarray, scaling: str) -> np.ndarray:
    """The unit or the log scaling of raw levels in a design's own box."""
    if scaling == "unit":
        return scale_unit(x, lo, hi)
    if scaling == "log":
        return scale_log(x, lo, hi)
    raise ValueError(f"Unknown scaling {scaling!r}")


def unscale_unit(w: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """``x = lo + w (hi - lo)``, the linear scaling every generator and baseline uses."""
    low = np.asarray(lo, float)
    return np.asarray(low + np.asarray(w, float) * (np.asarray(hi, float) - low), float)


def unscale_log(w: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """``x = lo (hi / lo)^w`` (the log version of a reference set)."""
    low = np.asarray(lo, float)
    return np.asarray(low * (np.asarray(hi, float) / low) ** np.asarray(w, float), float)


# --- metrics.a: bounds and constraints -----------------------------------------------------------


def constraint_masks(x: np.ndarray) -> dict[str, np.ndarray]:
    """Per-row masks from each constraint create_mp_medium_filter() registers, in raw mM."""
    x = np.asarray(x, float)
    return {
        c["name"]: np.asarray(c["function"](x, c["factor_indices"]), dtype=bool)
        for c in create_mp_medium_filter().constraints
    }


def osmolarity(x: np.ndarray) -> np.ndarray:
    """3 Total_Phosphate + 3 (NH4)2SO4 + 3 Succinate + Methanol, summed as the constraint sums."""
    x = np.asarray(x, float)
    total = np.zeros(len(x))
    for index, multiplier in ((0, 3.0), (1, 3.0), (3, 3.0), (4, 1.0)):
        total += x[:, index] * multiplier
    return total


def cn_ratio(x: np.ndarray) -> np.ndarray:
    """(Methanol + Succinate) / ((NH4)2SO4 + 1e-10), as the constraint computes it."""
    x = np.asarray(x, float)
    carbon = np.zeros(len(x))
    carbon += x[:, 4]
    carbon += x[:, 3]
    return np.asarray(carbon / (x[:, 1] + CN_DENOMINATOR_EPSILON), float)


def in_bounds(x: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """``lo <= x <= hi`` per value (closed interval, no tolerance)."""
    x = np.asarray(x, float)
    return np.asarray((x >= np.asarray(lo, float)) & (x <= np.asarray(hi, float)), dtype=bool)


def feasible(x: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Rows inside the design's own box that pass every registered constraint."""
    ok = in_bounds(x, lo, hi).all(axis=1)
    for mask in constraint_masks(x).values():
        ok &= mask
    return np.asarray(ok, dtype=bool)


def bounds_constraints(
    x: np.ndarray, lo: np.ndarray, hi: np.ndarray, ids: Sequence[str]
) -> tuple[pd.DataFrame, dict[str, int]]:
    """metrics.a per row (in-bounds flags, osmolarity, C:N, feasibility) and violation counts.

    The rows passing the registered constraints must number exactly what
    ``ConstraintFilter.filter_candidates`` keeps; a disagreement is an implementation error.
    """
    x = np.asarray(x, float)
    flags = in_bounds(x, lo, hi)
    masks = constraint_masks(x)
    table = pd.DataFrame({"condition_id": list(ids)})
    for j, factor in enumerate(FACTORS):
        table[f"in_bounds:{factor}"] = flags[:, j]
    table["osmolarity"] = osmolarity(x)
    table["cn_ratio"] = cn_ratio(x)
    table["osmolarity_ok"] = masks["osmolarity"]
    table["cn_ratio_ok"] = masks["cn_ratio"]
    table["in_bounds_all"] = flags.all(axis=1)
    passes = np.ones(len(x), dtype=bool)
    for mask in masks.values():
        passes &= mask
    table["feasible"] = table["in_bounds_all"].to_numpy(bool) & passes
    _, filter_stats = create_mp_medium_filter().filter_candidates(x)
    if int(filter_stats["valid"]) != int(passes.sum()):
        raise RuntimeError(
            f"Per-row constraint masks keep {int(passes.sum())} rows but "
            f"ConstraintFilter.filter_candidates keeps {int(filter_stats['valid'])}"
        )
    counts = {f"bounds:{f}": int((~flags[:, j]).sum()) for j, f in enumerate(FACTORS)}
    counts["osmolarity"] = int((~masks["osmolarity"]).sum())
    counts["cn_ratio"] = int((~masks["cn_ratio"]).sum())
    counts["infeasible_rows"] = int((~table["feasible"].to_numpy(bool)).sum())
    counts["rows"] = int(len(x))
    return table, counts


# --- metrics.b: space filling ---------------------------------------------------------------------


def maxpro(s: np.ndarray, epsilon: float = MAXPRO_EPSILON) -> float:
    """MaxPro, vectorised: ``{mean_{i<j} 1 / prod_k [(s_ik - s_jk)^2 + eps]}^(1/d)``.

    Equal to ``MaxProCriterion(p=None, epsilon).calculate`` within 1e-12 (tested); the pair
    terms are summed sequentially in the same order. With ``epsilon = 0`` a coordinate tie
    (or an underflowing product) gives +inf.
    """
    s = np.asarray(s, float)
    if s.ndim != 2 or len(s) < 2:
        raise ValueError("MaxPro needs a 2-D design with at least two points")
    n, d = s.shape
    i, j = np.triu_indices(n, 1)
    squared = (s[i] - s[j]) ** 2
    squared += epsilon
    if (squared == 0).any():
        return float("inf")
    product = np.prod(squared, axis=1)
    if (product == 0).any():
        return float("inf")
    with np.errstate(over="ignore"):
        terms = 1.0 / product
    total = float(np.cumsum(terms)[-1])
    if not np.isfinite(total):
        return float("inf")
    return float((total / (n * (n - 1) / 2)) ** (1.0 / d))


def maxpro_reference(x: np.ndarray, epsilon: float) -> float:
    """The repository's own ``MaxProCriterion(p=None, epsilon).calculate`` (metrics.f)."""
    with np.errstate(divide="ignore", over="ignore"):
        return float(MaxProCriterion(p=None, epsilon=epsilon).calculate(np.asarray(x, float)))


def maximin(s: np.ndarray) -> float:
    """The smallest pairwise Euclidean distance."""
    return float(pdist(np.asarray(s, float), "euclidean").min())


def cd2_sq(s: np.ndarray) -> float:
    """Squared centred L2 discrepancy, as scipy.stats.qmc.discrepancy(method='CD') returns it."""
    return float(qmc.discrepancy(np.asarray(s, float), method="CD", iterative=False, workers=1))


# --- metrics.c: projections -----------------------------------------------------------------------


def _bin_index(values: np.ndarray, k: int) -> np.ndarray:
    v = np.asarray(values, float)
    if v.size and ((v < 0) | (v > 1)).any():
        raise ValueError("Projected values must lie in [0, 1]")
    return np.minimum(np.floor(v * k).astype(int), k - 1)


def occupied_bins(values: np.ndarray, k: int) -> int:
    """Number of the ``k`` equal bins of [0, 1] holding a point (the last bin closed)."""
    return int(np.unique(_bin_index(values, k)).size)


def ks_uniform(values: np.ndarray) -> float:
    """The Kolmogorov-Smirnov distance to U(0, 1)."""
    return float(stats.kstest(np.asarray(values, float), "uniform").statistic)


def min_gap(values: np.ndarray) -> float:
    """The smallest difference between sorted projected values."""
    return float(np.diff(np.sort(np.asarray(values, float))).min())


def occupied_cells(points: np.ndarray, k: int) -> int:
    """Number of the ``k x k`` equal cells of [0, 1]^2 holding a point (last cells closed)."""
    index = _bin_index(np.asarray(points, float), k)
    return int(np.unique(index[:, 0] * k + index[:, 1]).size)


def min_distance(points: np.ndarray) -> float:
    """The smallest pairwise Euclidean distance of a projection."""
    return float(pdist(np.asarray(points, float), "euclidean").min())


def pearson_r(a: np.ndarray, b: np.ndarray) -> float:
    """scipy.stats.pearsonr; NaN (not a warning) when either input is constant."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(stats.pearsonr(a, b).statistic)


def projections_1d(s: np.ndarray, bins: Sequence[int] = (10, N_POINTS),
                   factors: Sequence[str] = FACTORS) -> pd.DataFrame:
    """Per factor: occupied bins for each bin count, KS distance to U(0, 1) and min gap."""
    s = np.asarray(s, float)
    rows = []
    for j, factor in enumerate(factors):
        row: dict[str, Any] = {"factor": factor}
        for k in bins:
            row[f"occupied_bins_{k}"] = occupied_bins(s[:, j], k)
        row["ks_uniform"] = ks_uniform(s[:, j])
        row["min_gap"] = min_gap(s[:, j])
        rows.append(row)
    return pd.DataFrame(rows)


def projections_2d(s: np.ndarray, grid: int = 8, factors: Sequence[str] = FACTORS) -> pd.DataFrame:
    """Per factor pair: minimum distance, occupied grid cells and Pearson r."""
    s = np.asarray(s, float)
    rows = []
    for a, b in itertools.combinations(range(len(factors)), 2):
        rows.append({
            "pair": f"{factors[a]}:{factors[b]}",
            "min_distance": min_distance(s[:, [a, b]]),
            f"occupied_cells_{grid}x{grid}": occupied_cells(s[:, [a, b]], grid),
            "pearson_r": pearson_r(s[:, a], s[:, b]),
        })
    return pd.DataFrame(rows)


# --- metrics.d: estimability ----------------------------------------------------------------------


def model_terms(model: str = "quadratic", factors: Sequence[str] = FACTORS) -> tuple[str, ...]:
    """Column names: intercept; main effects; squares; products (j < k, factor order)."""
    lin = tuple(f"lin:{f}" for f in factors)
    if model == "main":
        return ("intercept", *lin)
    if model == "quadratic":
        sq = tuple(f"sq:{f}" for f in factors)
        products = tuple(f"int:{factors[a]}:{factors[b]}"
                         for a, b in itertools.combinations(range(len(factors)), 2))
        return ("intercept", *lin, *sq, *products)
    raise ValueError(f"Unknown model {model!r}")


def model_matrix(z: np.ndarray, model: str = "quadratic") -> np.ndarray:
    """The model matrix of coded points ``z`` (squares not re-centred)."""
    z = np.atleast_2d(np.asarray(z, float))
    n, d = z.shape
    columns = [np.ones(n), *(z[:, j] for j in range(d))]
    if model == "quadratic":
        columns += [z[:, j] ** 2 for j in range(d)]
        columns += [z[:, a] * z[:, b] for a, b in itertools.combinations(range(d), 2)]
    elif model != "main":
        raise ValueError(f"Unknown model {model!r}")
    return np.column_stack(columns)


def model_rank(F: np.ndarray) -> int:
    """Numerical rank of a model matrix (numpy's default SVD tolerance)."""
    return int(np.linalg.matrix_rank(np.asarray(F, float)))


def d_efficiency(F: np.ndarray) -> float:
    """``100 exp(slogdet(F'F) / p) / n``; 0 when F'F is singular."""
    F = np.asarray(F, float)
    n, p = F.shape
    if model_rank(F) < p:
        return 0.0
    sign, logdet = np.linalg.slogdet(F.T @ F)
    if sign <= 0:
        return 0.0
    return float(100.0 * np.exp(logdet / p) / n)


def spv(F: np.ndarray, F_ref: np.ndarray) -> np.ndarray:
    """Scaled prediction variance ``n f(x)' (F'F)^-1 f(x)`` at each reference row.

    +inf everywhere when F'F is singular (the model is not estimable from the design).
    """
    F = np.asarray(F, float)
    F_ref = np.atleast_2d(np.asarray(F_ref, float))
    n, p = F.shape
    if model_rank(F) < p:
        return np.full(len(F_ref), np.inf)
    r = np.linalg.qr(F, mode="r")
    w = solve_triangular(r, F_ref.T, trans="T", lower=False)
    return np.asarray(n * np.sum(w * w, axis=0), float)


def _vif_singular(columns: np.ndarray) -> np.ndarray:
    """1 / (1 - R^2) per column of a rank-deficient set; +inf for columns in the others' span."""
    unit = columns / np.linalg.norm(columns, axis=0)
    rank = np.linalg.matrix_rank(unit)
    out = np.full(unit.shape[1], np.inf)
    for j in range(unit.shape[1]):
        others = np.delete(unit, j, axis=1)
        if np.linalg.matrix_rank(others) < rank:
            beta = np.linalg.lstsq(others, unit[:, j], rcond=None)[0]
            resid = unit[:, j] - others @ beta
            out[j] = 1.0 / float(resid @ resid)
    return out


def vif(X: np.ndarray, names: Sequence[str]) -> pd.Series:
    """Diagonal of the inverse correlation matrix of the columns of ``X``.

    A constant column, and every column of a singular set that lies in the others' span,
    has VIF +inf; the rest of a singular set get ``1 / (1 - R^2)``, which equals the
    diagonal of the inverse correlation matrix whenever that inverse exists.
    """
    X = np.asarray(X, float)
    out = np.full(X.shape[1], np.inf)
    keep = np.flatnonzero(np.ptp(X, axis=0) > 0)
    if keep.size:
        centred = X[:, keep] - X[:, keep].mean(axis=0)
        if np.linalg.matrix_rank(centred) == keep.size:
            corr = np.atleast_2d(np.corrcoef(centred, rowvar=False))
            out[keep] = np.diag(np.linalg.inv(corr))
        else:
            out[keep] = _vif_singular(centred)
    return pd.Series(out, index=list(names), name="vif")


@dataclass(frozen=True)
class ReferenceSet:
    """Scrambled Sobol points ``w`` with each scaling's feasible subset (metrics.d)."""

    w: np.ndarray
    feasible: Mapping[str, np.ndarray]
    F: np.ndarray
    F_feasible: Mapping[str, np.ndarray]


def sobol_reference(log2_size: int, seed: int, d: int = len(FACTORS)) -> np.ndarray:
    """``2^log2_size`` scrambled Sobol points, the integer seed passed as the ``rng`` keyword."""
    return np.asarray(qmc.Sobol(d=d, scramble=True, rng=seed).random(2**log2_size), float)


def reference_set(w: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> ReferenceSet:
    """The ``box`` set (all points) and each scaling's ``feasible`` set for one design's box.

    Unit version ``x = lo + w (hi - lo)``, log version ``x = lo (hi / lo)^w``; ``z = 2w - 1``
    in both, so the model rows are shared and only the feasible masks differ.
    """
    w = np.asarray(w, float)
    F = model_matrix(2 * w - 1)
    masks = {
        "unit": feasible(unscale_unit(w, lo, hi), lo, hi),
        "log": feasible(unscale_log(w, lo, hi), lo, hi),
    }
    return ReferenceSet(w=w, feasible=masks, F=F, F_feasible={k: F[m] for k, m in masks.items()})


def estimability(s: np.ndarray, reference: ReferenceSet, scaling: str) -> dict[str, Any]:
    """Full-quadratic estimability of one scaled design (box-centred ``z = 2s - 1``).

    D-efficiency and SPV do not depend on centring. VIF uses main effects centred at the
    design's own mean before squares and products are formed; the box-centred VIF is
    returned beside it for reference only.
    """
    s = np.asarray(s, float)
    z = 2 * s - 1
    F = model_matrix(z)
    names = model_terms()
    spv_sets: dict[str, tuple[int, float, float]] = {}
    for name, F_ref in (("feasible", reference.F_feasible[scaling]), ("box", reference.F)):
        if len(F_ref) == 0:
            spv_sets[name] = (0, float("nan"), float("nan"))
            continue
        values = spv(F, F_ref)
        spv_sets[name] = (int(len(F_ref)), float(values.mean()), float(values.max()))
    sample = vif(model_matrix(z - z.mean(axis=0))[:, 1:], names[1:])
    box = vif(F[:, 1:], names[1:])
    largest = float(sample.max())
    return {
        "rank": model_rank(F),
        "d_efficiency": d_efficiency(F),
        "spv": spv_sets,
        "vif": sample,
        "vif_box_centred": box,
        "max_vif": largest,
        "max_vif_term": ";".join(sample.index[sample.to_numpy() == largest]),
    }


# --- metrics.e: the reference medium ----------------------------------------------------------------


def nearest_distance(s: np.ndarray, s_ctrl: np.ndarray, ids: Sequence[str]) -> tuple[float, str]:
    """Smallest Euclidean distance to ctrl_media (same scaling) and the nearest condition."""
    distances = np.sqrt(((np.asarray(s, float) - np.asarray(s_ctrl, float)) ** 2).sum(axis=1))
    k = int(np.argmin(distances))
    return float(distances[k]), str(ids[k])


def low_decade_counts(x: np.ndarray, lo: np.ndarray) -> np.ndarray:
    """Per factor, the number of points with ``x < 10 lo`` (the lowest declared decade)."""
    return np.asarray((np.asarray(x, float) < 10 * np.asarray(lo, float)).sum(axis=0), dtype=int)


def low_decade_degenerate(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """True where the whole declared range lies within one decade (``hi <= 10 lo``)."""
    return np.asarray(np.asarray(hi, float) <= 10 * np.asarray(lo, float), dtype=bool)


def low_log_tenth_counts(v: np.ndarray) -> np.ndarray:
    """Per factor, the number of points with log-scale ``v < 0.1`` (scale-free companion)."""
    return np.asarray((np.asarray(v, float) < 0.1).sum(axis=0), dtype=int)


# --- metrics.f: the generator's raw-mM criterion -------------------------------------------------------


def eps_dominated_pair_share(x: np.ndarray, epsilon: float = MAXPRO_EPSILON) -> dict[str, float]:
    """Per factor, the share of pairs whose squared raw difference is below ``epsilon``."""
    x = np.asarray(x, float)
    i, j = np.triu_indices(len(x), 1)
    squared = (x[i] - x[j]) ** 2
    return {f: float((squared[:, k] < epsilon).mean()) for k, f in enumerate(FACTORS)}


def criterion_scale(
    x: np.ndarray,
    lo: np.ndarray,
    hi: np.ndarray,
    *,
    side_by_side: Mapping[str, float],
    recorded: float,
    epsilon: float = MAXPRO_EPSILON,
    recorded_rtol: float = 1e-9,
    identity_rtol: float = IDENTITY_RTOL,
    exponent: float | None = None,
) -> dict[str, Any]:
    """metrics.f: the raw-mM criterion beside the unit and log ones, with both checks.

    ``recorded_ok`` compares the raw criterion with the recorded generator value (a mismatch
    is a logged deviation). ``identity_ok`` requires ``raw_eps0 x prod_k range_k^exponent``
    to equal the unit eps-0 MaxPro (a failure is an implementation error and a gate).
    """
    power = IDENTITY_EXPONENT if exponent is None else exponent
    raw = maxpro_reference(x, epsilon)
    raw_eps0 = maxpro_reference(x, 0.0)
    factor = float(np.prod((np.asarray(hi, float) - np.asarray(lo, float)) ** power))
    lhs, rhs = raw_eps0 * factor, float(side_by_side["unit.maxpro_eps0"])
    if np.isinf(lhs) and np.isinf(rhs):
        relative = 0.0
    else:
        relative = float(abs(lhs - rhs) / abs(rhs))
    difference = float(abs(raw - recorded))
    return {
        "maxpro_raw_mM": raw,
        "maxpro_raw_mM_eps0": raw_eps0,
        "side_by_side": dict(side_by_side),
        "exponent": power,
        "range_factor": factor,
        "identity_lhs": lhs,
        "identity_rhs": rhs,
        "identity_relative_difference": relative,
        "identity_ok": bool(relative <= identity_rtol),
        "recorded": float(recorded),
        "recorded_abs_difference": difference,
        "recorded_ok": bool(difference <= recorded_rtol * abs(recorded)),
        "eps_dominated_pair_share": eps_dominated_pair_share(x, epsilon),
    }


# --- one design end to end ----------------------------------------------------------------------------


@dataclass(frozen=True)
class MetricSpec:
    """Everything metrics b-e need besides the points: the box, ctrl_media and references."""

    lo: np.ndarray
    hi: np.ndarray
    ctrl: np.ndarray
    reference: ReferenceSet
    bins: tuple[int, ...] = (10, N_POINTS)
    grid: int = 8
    epsilon: float = MAXPRO_EPSILON


@dataclass(frozen=True)
class DesignEvaluation:
    """Metrics b-e of one design: the long scalar table and the per-factor/pair tables."""

    scalar: pd.DataFrame
    projections_1d: pd.DataFrame
    projections_2d: pd.DataFrame
    estimability: pd.DataFrame
    vif: pd.DataFrame
    ctrl_media: pd.DataFrame


def _extreme(values: np.ndarray, labels: Sequence[str], how: str) -> tuple[float, str]:
    values = np.asarray(values, float)
    finite = ~np.isnan(values)
    if not finite.any():
        return float("nan"), ""
    target = float(values[finite].min() if how == "min" else values[finite].max())
    return target, ";".join(label for label, v in zip(labels, values) if v == target)


def evaluate_design(x: np.ndarray, spec: MetricSpec, ids: Sequence[str] | None = None) -> DesignEvaluation:
    """Every scalar metric of b-e on the unit and log scales (raw for the low-decade count)."""
    x = np.asarray(x, float)
    names = list(ids) if ids is not None else [f"row_{k:03d}" for k in range(1, len(x) + 1)]
    scalar: list[dict[str, Any]] = []
    one_tables: list[pd.DataFrame] = []
    two_tables: list[pd.DataFrame] = []
    est_rows: list[dict[str, Any]] = []
    vif_rows: list[dict[str, Any]] = []
    ctrl_rows: list[dict[str, Any]] = []

    def add(scaling: str, metric: str, value: float, detail: str = "") -> None:
        scalar.append({"scaling": scaling, "metric": metric, "value": float(value),
                       "direction": metric_direction(metric), "detail": detail})

    last = f"occupied_bins_{spec.bins[-1]}"
    cells = f"occupied_cells_{spec.grid}x{spec.grid}"
    for scaling in SCALINGS:
        s = scale(x, spec.lo, spec.hi, scaling)
        c = scale(np.asarray(spec.ctrl, float)[None, :], spec.lo, spec.hi, scaling)[0]
        add(scaling, "maxpro", maxpro(s, spec.epsilon))
        add(scaling, "maxpro_eps0", maxpro(s, 0.0))
        add(scaling, "maximin", maximin(s))
        add(scaling, "cd2_sq", cd2_sq(s))

        one = projections_1d(s, spec.bins)
        one_tables.append(one.assign(scaling=scaling))
        for row in one.to_dict("records"):
            for k in spec.bins:
                add(scaling, f"occupied_bins_{k}:{row['factor']}", row[f"occupied_bins_{k}"])
            add(scaling, f"ks_uniform:{row['factor']}", row["ks_uniform"])
            add(scaling, f"min_gap:{row['factor']}", row["min_gap"])
        factors = one["factor"].tolist()
        add(scaling, f"min_{last}", *_extreme(one[last].to_numpy(float), factors, "min"))
        add(scaling, "max_ks_uniform", *_extreme(one["ks_uniform"].to_numpy(float), factors, "max"))
        add(scaling, "min_min_gap", *_extreme(one["min_gap"].to_numpy(float), factors, "min"))

        two = projections_2d(s, spec.grid)
        two_tables.append(two.assign(scaling=scaling))
        for row in two.to_dict("records"):
            add(scaling, f"min_distance:{row['pair']}", row["min_distance"])
            add(scaling, f"{cells}:{row['pair']}", row[cells])
            add(scaling, f"pearson_r:{row['pair']}", row["pearson_r"])
        pairs = two["pair"].tolist()
        add(scaling, "min_2d_min_distance", *_extreme(two["min_distance"].to_numpy(float), pairs, "min"))
        add(scaling, f"min_2d_{cells}", *_extreme(two[cells].to_numpy(float), pairs, "min"))
        add(scaling, "max_abs_r", *_extreme(np.abs(two["pearson_r"].to_numpy(float)), pairs, "max"))

        est = estimability(s, spec.reference, scaling)
        add(scaling, "d_efficiency", est["d_efficiency"])
        for name in REFERENCE_SETS:
            n_ref, mean, worst = est["spv"][name]
            add(scaling, f"spv_mean_{name}", mean)
            add(scaling, f"spv_max_{name}", worst)
            est_rows.append({"scaling": scaling, "reference_set": name, "n_reference": n_ref,
                             "rank": est["rank"], "d_efficiency": est["d_efficiency"],
                             "spv_mean": mean, "spv_max": worst, "max_vif": est["max_vif"],
                             "term": est["max_vif_term"]})
        add(scaling, "max_vif", est["max_vif"], est["max_vif_term"])
        for term in est["vif"].index:
            vif_rows.append({"scaling": scaling, "term": term, "vif": float(est["vif"][term]),
                             "vif_box_centred": float(est["vif_box_centred"][term])})

        distance, nearest = nearest_distance(s, c, names)
        add(scaling, "nearest_distance", distance, nearest)
        ctrl_rows.append({"scaling": scaling, "metric": "nearest_distance", "factor": "",
                          "value": distance, "nearest_condition": nearest, "degenerate": ""})
        if scaling == "log":
            for factor, count in zip(FACTORS, low_log_tenth_counts(s)):
                add(scaling, f"low_log_tenth_count:{factor}", float(count))
                ctrl_rows.append({"scaling": scaling, "metric": "low_log_tenth_count", "factor": factor,
                                  "value": float(count), "nearest_condition": "", "degenerate": ""})
    degenerate = low_decade_degenerate(spec.lo, spec.hi)
    for factor, count, flag in zip(FACTORS, low_decade_counts(x, spec.lo), degenerate):
        detail = "degenerate: the declared range spans one decade" if flag else ""
        add("raw", f"low_decade_count:{factor}", float(count), detail)
        ctrl_rows.append({"scaling": "raw", "metric": "low_decade_count", "factor": factor,
                          "value": float(count), "nearest_condition": "", "degenerate": bool(flag)})

    one_d = pd.concat(one_tables, ignore_index=True)
    two_d = pd.concat(two_tables, ignore_index=True)
    return DesignEvaluation(
        scalar=pd.DataFrame(scalar, columns=["scaling", "metric", "value", "direction", "detail"]),
        projections_1d=one_d[["scaling", *[c for c in one_d.columns if c != "scaling"]]],
        projections_2d=two_d[["scaling", *[c for c in two_d.columns if c != "scaling"]]],
        estimability=pd.DataFrame(est_rows),
        vif=pd.DataFrame(vif_rows, columns=["scaling", "term", "vif", "vif_box_centred"]),
        ctrl_media=pd.DataFrame(ctrl_rows, columns=["scaling", "metric", "factor", "value",
                                                    "nearest_condition", "degenerate"]),
    )


# --- metrics.g: executed layouts ------------------------------------------------------------------------


def normalise_well(label: str) -> str:
    """A 96-well label as a letter plus a two-digit column (``G2`` -> ``G02``)."""
    match = _WELL.match(str(label).strip().upper())
    if not match:
        raise ValueError(f"Unrecognised well label {label!r}")
    return f"{match.group(1)}{int(match.group(2)):02d}"


def well_position(label: str) -> tuple[int, int]:
    """Row (1-8) and column (1-12) of a 96-well label."""
    well = normalise_well(label)
    return "ABCDEFGH".index(well[0]) + 1, int(well[1:])


def is_edge_well(label: str) -> bool:
    """Row A or H, or column 1 or 12 of the 8 x 12 plate."""
    row, column = well_position(label)
    return row in (1, 8) or column in (1, 12)


def kruskal_h(values: np.ndarray, labels: np.ndarray) -> tuple[float, float, int]:
    """scipy.stats.kruskal across plates: H, the asymptotic p (descriptive only) and df."""
    values, labels = np.asarray(values, float), np.asarray(labels)
    groups = [values[labels == plate] for plate in np.unique(labels)]
    result = stats.kruskal(*groups)
    return float(result.statistic), float(result.pvalue), len(groups) - 1


def random_partitions(n: int, count: int, seed: int) -> np.ndarray:
    """``count`` permutations of ``range(n)`` drawn in order from ``default_rng(seed)``."""
    rng = np.random.default_rng(seed)
    out = np.empty((count, n), dtype=int)
    for i in range(count):
        out[i] = rng.permutation(n)
    return out


def partition_labels(perm: np.ndarray, sizes: Sequence[int]) -> np.ndarray:
    """Plate labels (1, 2, ...) from a permutation cut at the cumulative plate sizes."""
    perm = np.asarray(perm, dtype=int)
    if sum(sizes) != len(perm):
        raise ValueError(f"Plate sizes {list(sizes)} do not add up to {len(perm)} conditions")
    labels = np.empty(len(perm), dtype=int)
    for plate, members in enumerate(np.split(perm, np.cumsum(sizes)[:-1]), start=1):
        labels[members] = plate
    return labels


def partition_objectives(unit: np.ndarray, log: np.ndarray, raw: np.ndarray, labels: np.ndarray,
                         epsilon: float = MAXPRO_EPSILON) -> dict[str, float]:
    """J_maxpro_unit, J_maxpro_log (sums over plates), H_sum and each factor's H."""
    labels = np.asarray(labels)
    plates = np.unique(labels)
    unit, log, raw = np.asarray(unit, float), np.asarray(log, float), np.asarray(raw, float)
    out = {
        "J_maxpro_unit": float(sum(maxpro(unit[labels == p], epsilon) for p in plates)),
        "J_maxpro_log": float(sum(maxpro(log[labels == p], epsilon) for p in plates)),
    }
    h = {f"H:{f}": kruskal_h(raw[:, j], labels)[0] for j, f in enumerate(FACTORS)}
    out["H_sum"] = float(sum(h.values()))
    out.update(h)
    return out


def layout_null(unit: np.ndarray, log: np.ndarray, raw: np.ndarray, sizes: Sequence[int], seed: int,
                count: int, epsilon: float = MAXPRO_EPSILON) -> pd.DataFrame:
    """The objectives of ``count`` random partitions into groups of the observed plate sizes."""
    columns = ["permutation", *LAYOUT_OBJECTIVES, *(f"H:{f}" for f in FACTORS)]
    rows = [
        {"permutation": i, **partition_objectives(unit, log, raw, partition_labels(perm, sizes), epsilon)}
        for i, perm in enumerate(random_partitions(len(unit), count, seed))
    ]
    return pd.DataFrame(rows, columns=columns)


def plate_factor_kw(raw: np.ndarray, labels: np.ndarray, null: pd.DataFrame) -> pd.DataFrame:
    """Per factor: Kruskal-Wallis H, df, the descriptive p and H's percentile in the null."""
    rows = []
    for j, factor in enumerate(FACTORS):
        h, p, df = kruskal_h(np.asarray(raw, float)[:, j], labels)
        rows.append({"factor": factor, "H": h, "df": df, "p_descriptive": p,
                     "null_pct_asc": percentile(h, null[f"H:{factor}"].to_numpy(float), "lower")["pct_asc"]})
    return pd.DataFrame(rows, columns=["factor", "H", "df", "p_descriptive", "null_pct_asc"])


def partition_summary(observed: Mapping[str, float], null: pd.DataFrame) -> pd.DataFrame:
    """Each layout objective's observed value against its null partitions (lower is better)."""
    rows = []
    for objective in LAYOUT_OBJECTIVES:
        row = percentile(observed[objective], null[objective].to_numpy(float), "lower")
        rows.append({"objective": objective, "observed": float(observed[objective]), "N": row["B"],
                     "median": row["median"], "q025": row["q025"], "q975": row["q975"],
                     "pct_asc": row["pct_asc"], "direction": "lower"})
    return pd.DataFrame(rows)


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 2 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(stats.spearmanr(a, b).statistic)


def plate_membership(layout: pd.DataFrame) -> pd.DataFrame:
    """One row per designed condition: its plate, its wells and how many are edge wells."""
    designed = layout[layout["role"] == "designed"]
    rows = []
    for condition, group in designed.groupby("condition", sort=True):
        plates = sorted({int(p) for p in group["plate"]})
        if len(plates) != 1:
            raise ValueError(f"{condition} is on plates {plates}")
        wells = sorted(normalise_well(w) for w in group["well"])
        rows.append({"condition_id": condition, "plate": plates[0], "wells": ";".join(wells),
                     "n_edge_wells": int(sum(is_edge_well(w) for w in wells))})
    return pd.DataFrame(rows, columns=["condition_id", "plate", "wells", "n_edge_wells"])


def edge_well_summary(layout: pd.DataFrame, levels: pd.DataFrame) -> pd.DataFrame:
    """Edge-well counts per plate and overall, long: plate, quantity, factor, value.

    ``layout`` has plate, well, condition and role (``designed`` or ``ctrl_media``);
    ``levels`` holds each designed condition's raw levels, indexed by condition. The
    Spearman rho between a condition's edge-well count and each factor's level is
    descriptive (no null).
    """
    frame = layout.assign(edge=[is_edge_well(w) for w in layout["well"]])
    rows: list[dict[str, Any]] = []
    plates: list[Any] = [*sorted(int(p) for p in frame["plate"].unique()), "all"]
    for plate in plates:
        subset = frame if plate == "all" else frame[frame["plate"] == plate]
        designed = subset[subset["role"] == "designed"]
        control = subset[subset["role"] == "ctrl_media"]
        per_condition = designed.groupby("condition", sort=True)["edge"].sum().astype(int)
        label = str(plate)

        def add(quantity: str, value: float, factor: str = "") -> None:
            rows.append({"plate": label, "quantity": quantity, "factor": factor, "value": float(value)})

        n_designed, n_conditions = len(designed), int(per_condition.size)
        add("designed_wells", n_designed)
        add("designed_edge_wells", int(designed["edge"].sum()))
        add("designed_edge_well_fraction", float(designed["edge"].mean()) if n_designed else float("nan"))
        add("designed_conditions", n_conditions)
        add("conditions_with_edge_well", int((per_condition > 0).sum()))
        add("conditions_with_edge_well_fraction",
            float((per_condition > 0).mean()) if n_conditions else float("nan"))
        for k in range(5):
            add(f"conditions_with_{k}_edge_wells", int((per_condition == k).sum()))
        add("ctrl_media_wells", len(control))
        add("ctrl_media_edge_wells", int(control["edge"].sum()))
        counts = per_condition.to_numpy(float)
        for factor in FACTORS:
            level = levels.loc[per_condition.index, factor].to_numpy(float)
            add("spearman_rho_edge_wells_vs_level", _spearman(counts, level), factor)
    return pd.DataFrame(rows, columns=["plate", "quantity", "factor", "value"])


# --- percentiles ------------------------------------------------------------------------------------------


def _order_keys(values: np.ndarray, direction: str) -> np.ndarray:
    """Sort keys that put +inf at the worst end of the metric's direction."""
    keys = np.asarray(values, float).copy()
    if direction == "higher":
        keys[np.isposinf(keys)] = -np.inf
    return keys


def _quantiles(values: np.ndarray, qs: Sequence[float] = (0.5, 0.025, 0.975)) -> list[float]:
    """numpy.quantile(method='linear'); an infinite neighbour gives an infinite quantile."""
    v = np.sort(np.asarray(values, float))
    if v.size == 0:
        return [float("nan")] * len(qs)
    with np.errstate(invalid="ignore"):
        result = np.quantile(v, list(qs), method="linear")
    out = []
    for q, r in zip(qs, result):
        h = (v.size - 1) * q
        i = int(np.floor(h))
        k = min(i + 1, v.size - 1)
        a, b = v[i], v[k]
        if np.isfinite(a) and np.isfinite(b):
            out.append(float(r))
        elif h == i or a == b:
            out.append(float(a))
        else:
            out.append(float(b) if np.isinf(b) else float(a))
    return out


def percentile(real: float, reference: np.ndarray, direction: str) -> dict[str, Any]:
    """pct_asc = 100 (#{ref < real} + 0.5 #{ref == real}) / B_eff, with its share and quantiles.

    +inf is ordered as the metric's worst value; NaN references are excluded and counted.
    ``share_beaten`` is the share of references the real value is better than (ties half),
    and NaN for a descriptive metric.
    """
    if direction not in ("higher", "lower", "descriptive"):
        raise ValueError(f"Unknown direction {direction!r}")
    ref = np.asarray(reference, float).ravel()
    missing = np.isnan(ref)
    kept = ref[~missing]
    median, q025, q975 = _quantiles(kept)
    value = float(real)
    if np.isnan(value) or kept.size == 0:
        pct = float("nan")
    else:
        keys = _order_keys(kept, direction)
        key = float(_order_keys(np.array([value]), direction)[0])
        pct = float(100.0 * (np.sum(keys < key) + 0.5 * np.sum(keys == key)) / kept.size)
    if direction == "higher":
        share = pct / 100.0
    elif direction == "lower":
        share = 1.0 - pct / 100.0
    else:
        share = float("nan")
    return {"B": int(ref.size), "B_eff": int(kept.size), "n_nan": int(missing.sum()),
            "n_inf": int(np.isinf(kept).sum()), "median": median, "q025": q025, "q975": q975,
            "pct_asc": pct, "share_beaten": float(share)}


def wilson_interval(share: float, n: int, z: float = Z95) -> tuple[float, float]:
    """The Wilson score interval of a share observed over ``n`` references."""
    if n <= 0 or np.isnan(share):
        return float("nan"), float("nan")
    denominator = 1 + z**2 / n
    centre = (share + z**2 / (2 * n)) / denominator
    half = z * np.sqrt(share * (1 - share) / n + z**2 / (4 * n**2)) / denominator
    return float(centre - half), float(centre + half)


# --- seeds and baselines ------------------------------------------------------------------------------------


def baseline_seed(base_seed: int, design_index: int, baseline_index: int, b: int) -> int:
    """seeds.baseline_replicate: base_seed + 10000 (100 design_index + baseline_index) + b."""
    return int(base_seed + 10000 * (100 * design_index + baseline_index) + b)


def layout_null_seed(base_seed: int, round_index: int) -> int:
    """seeds.layout_null: base_seed + 10000 (300 + round_index)."""
    return int(base_seed + 10000 * (300 + round_index))


def reference_set_seed(base_seed: int) -> int:
    """seeds.reference_set: base_seed + 4000000."""
    return int(base_seed + 4000000)


@dataclass(frozen=True)
class BaselineDraw:
    """One baseline replicate: the kept points, the draw-order prefix and all points drawn."""

    x: np.ndarray
    n_drawn: int
    n_generated: int


def _first_feasible(x: np.ndarray, lo: np.ndarray, hi: np.ndarray, n: int) -> BaselineDraw | None:
    keep = np.flatnonzero(feasible(x, lo, hi))
    if keep.size < n:
        return None
    return BaselineDraw(x=x[keep[:n]], n_drawn=int(keep[n - 1]) + 1, n_generated=int(len(x)))


def _accumulate(next_block: Callable[[int], np.ndarray], first: int, lo: np.ndarray, hi: np.ndarray,
                n: int, *, doubling: bool) -> BaselineDraw:
    unit = next_block(first)
    while True:
        draw = _first_feasible(unscale_unit(unit, lo, hi), lo, hi, n)
        if draw is not None:
            return draw
        if len(unit) >= MAX_BASELINE_POINTS:
            raise RuntimeError(f"Fewer than {n} feasible points in {len(unit)} draws")
        unit = np.vstack([unit, next_block(len(unit) if doubling else first)])


def draw_baseline(kind: str, lo: np.ndarray, hi: np.ndarray, n: int, seed: int, *,
                  pool: np.ndarray | None = None, first_block: int = 128) -> BaselineDraw:
    """One replicate of a baseline type under a design's own box and constraints.

    ``n_drawn`` is the length of the draw-order prefix holding the ``n`` kept points;
    ``n_generated`` is every point drawn from the generator.
    """
    low, high = np.asarray(lo, float), np.asarray(hi, float)
    d = low.size
    if kind == "pool_subset":
        if pool is None:
            raise ValueError("pool_subset needs the design's regenerated pool")
        rows = np.asarray(pool, float)
        index = np.random.default_rng(seed).choice(len(rows), size=n, replace=False)
        return BaselineDraw(x=rows[index], n_drawn=n, n_generated=n)
    if kind == "sobol_filtered":
        sobol = qmc.Sobol(d=d, scramble=True, rng=seed)
        return _accumulate(lambda size: np.asarray(sobol.random(size), float), first_block, low, high, n,
                           doubling=True)
    if kind == "lhs_filtered":
        lhs = qmc.LatinHypercube(d=d, scramble=True, strength=1, optimization=None, rng=seed)
        return _accumulate(lambda size: np.asarray(lhs.random(size), float), n, low, high, n, doubling=False)
    if kind == "uniform_feasible":
        rng = np.random.default_rng(seed)
        return _accumulate(lambda size: rng.random((size, d)), n, low, high, n, doubling=False)
    raise ValueError(f"Unknown baseline {kind!r}")


# --- regeneration and the seed sweep ----------------------------------------------------------------------


@dataclass(frozen=True)
class OptimiserSettings:
    """The generator's constants (regeneration.parameters_source, call_per_seed)."""

    n_points: int = N_POINTS
    multiplier: int = CANDIDATES_MULTIPLIER
    pool_seed: int = POOL_SEED
    max_iterations: int = MAX_ITERATIONS
    candidate_sample_size: int = CANDIDATE_SAMPLE_SIZE
    tolerance: float = EXCHANGE_TOLERANCE
    epsilon: float = MAXPRO_EPSILON


def _plain(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, np.generic):
        return value.item()
    return value


def regenerate_pool(bounds: Sequence[tuple[float, float]],
                    opt: OptimiserSettings | None = None) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """regeneration.call: the Sobol pool on its own seed, filtered by create_mp_medium_filter."""
    opt = opt or OptimiserSettings()
    box = [(float(low), float(high)) for low, high in bounds]
    raw = CandidateSetGenerator().generate_sobol(
        n_candidates=opt.n_points * opt.multiplier, n_dimensions=len(box), bounds=box, seed=opt.pool_seed
    )
    pool, filter_stats = create_mp_medium_filter().filter_candidates(raw)
    return raw, pool, _plain(filter_stats)


def sweep_call(pool: np.ndarray, seed: int, opt: OptimiserSettings | None = None) -> dict[str, Any]:
    """optimiser_typicality.call_per_seed, in MaxProOptBlockAgent._generate_design's draw order.

    The legacy global RNG is seeded, the initial design drawn and the stochastic exchange run
    on it, exactly as the agent does after its Sobol pool, without constructing the agent.
    """
    opt = opt or OptimiserSettings()
    candidates = np.asarray(pool, float)
    np.random.seed(seed)
    initial = candidates[np.random.choice(len(candidates), size=opt.n_points, replace=False)]
    optimizer = ExchangeOptimizer(MaxProCriterion(p=None, epsilon=opt.epsilon))
    return optimizer.optimize(candidates=candidates, initial_design=initial,
                              max_iterations=opt.max_iterations, tolerance=opt.tolerance,
                              candidate_sample_size=opt.candidate_sample_size)


def run_sweep_seed(pool: np.ndarray, seed: int, opt: OptimiserSettings | None = None) -> dict[str, Any]:
    """One seed of the sweep with its wall time (the worker each sweep process runs)."""
    started = time.perf_counter()
    result = sweep_call(pool, seed, opt)
    return {
        "seed": int(seed),
        "design": np.asarray(result["design"], float),
        "criterion_raw_mM": float(result["criterion_value"]),
        "iterations": int(result["n_iterations"]),
        "converged": bool(result["converged"]),
        "wall_seconds": time.perf_counter() - started,
        "pid": os.getpid(),
    }


def _relative_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        relative = np.abs(a - b) / np.abs(b)
    relative[a == b] = 0.0
    return np.asarray(relative, float)


def rows_match(a: np.ndarray, b: np.ndarray, rtol: float) -> dict[str, Any]:
    """Same shape and every value within ``rtol`` of ``b`` (rows in the same order)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        return {"ok": False, "shape": list(a.shape), "reference_shape": list(b.shape),
                "max_relative_difference": None, "rows_beyond_tolerance": None, "rtol": rtol}
    relative = _relative_difference(a, b)
    worst = float(relative.max()) if relative.size else 0.0
    return {"ok": bool(worst <= rtol), "shape": list(a.shape), "reference_shape": list(b.shape),
            "max_relative_difference": worst,
            "rows_beyond_tolerance": int((relative > rtol).any(axis=1).sum()), "rtol": rtol}


def pool_identity(archived: np.ndarray, regenerated: np.ndarray, rtol: float) -> dict[str, Any]:
    """regeneration.gate: the archived pool's row order and values within ``rtol``."""
    return rows_match(archived, regenerated, rtol)


def pool_membership(matrix: np.ndarray, pool: np.ndarray, rtol: float) -> dict[str, Any]:
    """Pool rows matching each matrix row in all factors within ``rtol`` of the matrix value."""
    rows, candidates = np.asarray(matrix, float), np.asarray(pool, float)
    indices = []
    for row in rows:
        close = np.all(np.abs(candidates - row) <= rtol * np.abs(row), axis=1)
        indices.append([int(i) for i in np.flatnonzero(close)])
    hits = [len(i) for i in indices]
    return {"ok": bool(all(h >= 1 for h in hits)), "indices": indices, "hits": hits,
            "rows_without_a_member": [k for k, h in enumerate(hits) if h == 0], "rtol": rtol}


def float64_sha256(values: np.ndarray) -> str:
    """sha256 of the array's little-endian float64 bytes in row-major order."""
    return hashlib.sha256(np.ascontiguousarray(values, dtype="<f8").tobytes()).hexdigest()


def _decimal(token: str) -> Decimal:
    try:
        value = Decimal(str(token).strip())
    except InvalidOperation as err:
        raise ValueError(f"Not a decimal token: {token!r}") from err
    if not value.is_finite():
        raise ValueError(f"Not a finite decimal token: {token!r}")
    return value


def half_unit(token: str) -> Decimal:
    """Half a unit in the last decimal place of a recorded CSV token."""
    exponent = _decimal(token).as_tuple().exponent
    return Decimal("0.5") * Decimal(10) ** int(exponent)


def within_half_unit(reported: str, reference: str) -> tuple[bool, Decimal, Decimal]:
    """Whether a reported token lies within its own half-unit of a reference token (exact)."""
    half = half_unit(reported)
    difference = abs(_decimal(reported) - _decimal(reference))
    return bool(difference <= half), difference, half
