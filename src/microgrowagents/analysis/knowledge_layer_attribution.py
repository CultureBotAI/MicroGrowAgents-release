"""Post hoc, exploratory attribution of the Round-0 symbolic knowledge layer (WP8).

Plan of record: ``provenance/exploratory/knowledge_layer_attribution_v1.yaml``. Every result
this module helps produce is post hoc and exploratory; nothing here changes a frozen input,
output, pin, reported number or claim status.

Building blocks:

- **Exact Shapley values** over ``n`` factor moves from a start point to an end point, from the
  ``2**n`` values of the subset function (``n = 6`` gives the 64 subsets of A1). Vectorized over
  bootstrap or posterior draws.
- **One-at-a-time changes** from either end, for comparison with the Shapley values.
- **Linear-model design rows** for arbitrary factor levels in the exploratory ANOVA's coding
  (z-scores with the designed conditions' constants; plate effects averaged with equal
  weights, which cancels in every difference).
- **Distance from the design**: Mahalanobis distance in z-space and model leverage.
- **Factor-set scoring** with the "not assessed" rule: a factor the screen never varied gets
  the label ``not assessed``, never a zero and never an imputed value.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import factorial
from typing import Any

import numpy as np
import pandas as pd

from microgrowagents.analysis import exploratory_anova as ea

NOT_ASSESSED = "not assessed"

#: Canonical names of the six factors varied in Round 2 (the exploratory ANOVA's names).
VARIED: tuple[str, ...] = ea.FACTORS


# --- Shapley and one-at-a-time ------------------------------------------------------------


def subset_masks(n: int) -> np.ndarray:
    """All ``2**n`` subsets as bit masks; bit ``j`` set means factor ``j`` is moved."""
    if not 1 <= n <= 12:
        raise ValueError("n must be between 1 and 12")
    return np.arange(2**n)


def shapley_values(values: np.ndarray, n: int) -> np.ndarray:
    """Exact Shapley values from the subset function.

    ``values[mask]`` is the response with the factors in ``mask`` moved to the end point
    (shape ``(2**n,)`` or ``(2**n, B)`` for draws). Returns ``(n,)`` or ``(n, B)``. By
    construction the values sum to ``values[all] - values[none]`` (efficiency).
    """
    v = np.asarray(values, float)
    if v.shape[0] != 2**n:
        raise ValueError(f"expected {2**n} subset values, got {v.shape[0]}")
    phi = np.zeros((n,) + v.shape[1:])
    for j in range(n):
        bit = 1 << j
        for mask in range(2**n):
            if mask & bit:
                continue
            size = bin(mask).count("1")
            weight = factorial(size) * factorial(n - size - 1) / factorial(n)
            phi[j] += weight * (v[mask | bit] - v[mask])
    return phi


def one_at_a_time(values: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Single-factor changes: from the start point, and removing each move from the end point."""
    v = np.asarray(values, float)
    full = 2**n - 1
    from_start = np.stack([v[1 << j] - v[0] for j in range(n)])
    from_end = np.stack([v[full] - v[full ^ (1 << j)] for j in range(n)])
    return from_start, from_end


def subset_points(start: Mapping[str, float], end: Mapping[str, float], factors: Sequence[str]) -> pd.DataFrame:
    """The ``2**n`` factor-level rows, row ``mask`` taking the end level for each set bit."""
    rows = []
    for mask in subset_masks(len(factors)):
        rows.append({f: (end[f] if mask & (1 << j) else start[f]) for j, f in enumerate(factors)})
    return pd.DataFrame(rows, columns=list(factors))


# --- linear-model rows ----------------------------------------------------------------------


def design_rows(fam: ea.ModelFamily, model: str, points: pd.DataFrame) -> np.ndarray:
    """Model-matrix rows for arbitrary factor levels in ``fam``'s coding.

    Plate dummies are set to ``1/n_plates`` each (equal-weight plate average); the plate
    terms cancel in every difference between points. Descriptive covariates are refused.
    """
    if fam.covariates:
        raise ValueError("design rows for covariate models are not defined")
    frame = points.copy()
    frame["is_control"] = False
    z = ea.factor_scores(frame, fam.scale, fam.constants)
    columns = [np.ones(len(frame))]
    if fam.plate:
        plates = sorted(fam.cells.plate.unique())
        for _ in plates[1:]:
            columns.append(np.full(len(frame), 1.0 / len(plates)))
    for term in fam.models[model]:
        columns.append(ea.term_values(z, term))
    rows = np.column_stack(columns)
    if rows.shape[1] != fam.p(model):
        raise ValueError("design rows do not match the model's columns")
    return rows


def mahalanobis_from_design(fam: ea.ModelFamily, point: Mapping[str, float]) -> dict[str, float]:
    """Mahalanobis distance of a point from the designed conditions (linear z-space).

    Also returns the largest distance of any designed condition, for scale.
    """
    designed = fam.cells[~fam.cells.is_control.to_numpy(bool)]
    zd = ea.factor_scores(designed.assign(is_control=False), fam.scale, fam.constants)[list(VARIED)]
    cov = np.cov(zd.to_numpy(float), rowvar=False)
    inv = np.linalg.inv(cov)
    centre = zd.mean().to_numpy(float)
    zp = ea.factor_scores(
        pd.DataFrame([dict(point)]).assign(is_control=False), fam.scale, fam.constants
    )[list(VARIED)].to_numpy(float)[0]
    d = zp - centre
    design_d = np.sqrt(np.einsum("ij,jk,ik->i", zd.to_numpy(float) - centre, inv, zd.to_numpy(float) - centre))
    return {
        "mahalanobis": float(np.sqrt(d @ inv @ d)),
        "design_max_mahalanobis": float(design_d.max()),
        "design_median_mahalanobis": float(np.median(design_d)),
    }


def leverage_of(fit: ea.OLSFit, row: np.ndarray) -> float:
    """Leverage ``x0' (X'X)^-1 x0`` of a new row under a fitted model."""
    return float(row @ fit.xtx_inv @ row)


# --- factor-set scoring ---------------------------------------------------------------------


@dataclass(frozen=True)
class FactorScore:
    """One selected factor's importance on one measure, or ``not assessed``."""

    factor_set: str
    ingredient: str
    varied_as: str | None
    measure: str
    value: float | str
    rank: int | str


def score_factor_set(
    name: str,
    ingredients: Sequence[str],
    mapping: Mapping[str, str | None],
    measures: Mapping[str, Mapping[str, float]],
) -> list[FactorScore]:
    """Each ingredient's importance and rank per measure; unvaried ingredients are not assessed.

    ``mapping`` sends an ingredient to one of the six varied factors, or to ``None`` when the
    screen never varied it. ``measures[m]`` maps every varied factor to its importance on
    measure ``m`` (higher = more important); ranks are 1 = most important among the six.
    """
    out = []
    for measure, values in measures.items():
        missing = set(VARIED) - set(values)
        if missing:
            raise ValueError(f"measure {measure!r} lacks {sorted(missing)}")
        order = sorted(VARIED, key=lambda f: -values[f])
        ranks = {f: i + 1 for i, f in enumerate(order)}
        for ingredient in ingredients:
            if ingredient not in mapping:
                raise ValueError(f"no mapping for ingredient {ingredient!r}")
            factor = mapping[ingredient]
            if factor is None:
                out.append(FactorScore(name, ingredient, None, measure, NOT_ASSESSED, NOT_ASSESSED))
            else:
                if factor not in VARIED:
                    raise ValueError(f"{ingredient!r} maps to an unknown factor {factor!r}")
                out.append(FactorScore(name, ingredient, factor, measure, float(values[factor]), ranks[factor]))
    return out


def captured_importance(scores: Sequence[FactorScore], measure: str) -> dict[str, Any]:
    """Importance summed over the set's assessed factors (each varied factor counted once).

    The not-assessed ingredients are listed, never counted as zero.
    """
    rows = [s for s in scores if s.measure == measure]
    assessed = {s.varied_as: s.value for s in rows if s.varied_as is not None}
    return {
        "measure": measure,
        "assessed_factors": sorted(assessed),
        "captured": float(sum(float(v) for v in assessed.values())),
        "not_assessed": sorted(s.ingredient for s in rows if s.varied_as is None),
    }


# --- GP surrogate -----------------------------------------------------------------------------


def fit_gp(X: np.ndarray, y: np.ndarray, seed: int) -> tuple[Any, Any]:
    """The named-response Sobol GP: StandardScaler, constant x isotropic RBF, alpha 1e-6,
    no noise kernel, 10 restarts, normalize_y (``scripts/recompute_sobol_named_response.py``)."""
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import RBF, ConstantKernel
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler().fit(X)
    kernel = ConstantKernel(1.0, (1e-3, 1e3)) * RBF(length_scale=1.0, length_scale_bounds=(1e-2, 1e2))
    gp = GaussianProcessRegressor(
        kernel=kernel, n_restarts_optimizer=10, alpha=1e-6, normalize_y=True, random_state=seed
    )
    gp.fit(scaler.transform(X), y)
    return gp, scaler


def gp_subset_draws(gp: Any, scaler: Any, points: np.ndarray, n_draws: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Posterior mean at the points and joint posterior draws ``(n_points, n_draws)``."""
    Z = scaler.transform(points)
    mean = gp.predict(Z)
    draws = gp.sample_y(Z, n_samples=n_draws, random_state=seed)
    return np.asarray(mean, float), np.asarray(draws, float)


def percentile_interval(draws: np.ndarray, level: float = 0.95) -> tuple[np.ndarray, np.ndarray]:
    """Percentile interval along the last axis."""
    lo = (1 - level) / 2 * 100
    return np.percentile(draws, lo, axis=-1), np.percentile(draws, 100 - lo, axis=-1)



# --- bootstrap for any linear model ---------------------------------------------------------


def bootstrap_betas(
    fam: ea.ModelFamily, model: str, y: np.ndarray, *, B: int, seed: int, scheme: str = "raw"
) -> tuple[ea.OLSFit, np.ndarray]:
    """Unrestricted-residual Rademacher wild bootstrap of a model's coefficients (B x p).

    Clusters as in the exploratory ANOVA: one per designed row, all control rows together.
    ``scheme`` is ``raw`` (the registered WP8 scheme) or ``hc2`` (leverage-adjusted residuals,
    the exploratory ANOVA's amended scheme; WP8 amendment AM1), via the ANOVA's own function.
    """
    fit = fam.fit(model, np.asarray(y, float))
    resid = ea.bootstrap_residuals(fit, scheme)
    W = ea.wild_weights(ea.cluster_ids(fam.cells), B, seed)
    Y = fit.fitted[:, None] + resid[:, None] * W
    return fit, (fit.xtx_inv @ fit.X.T @ Y).T


# --- A4 labels --------------------------------------------------------------------------------

SUPPORTED = "SUPPORTED"
NOT_SUPPORTED = "NOT SUPPORTED"
CONTRADICTED = "CONTRADICTED"
NOT_TESTABLE = "NOT TESTABLE"


def expected_sign(raise_sign: int, mp_level: float, mp_plus_level: float) -> int:
    """Sign the MP -> MP_plus Shapley value must take: raise sign x sign(MP_plus - MP)."""
    if raise_sign not in (-1, 1):
        raise ValueError("the predicted sign of raising a factor must be +1 or -1")
    move = np.sign(mp_plus_level - mp_level)
    if move == 0:
        raise ValueError("the factor does not move between MP and MP_plus")
    return int(raise_sign * move)


def label_directional(low: float, high: float, sign: int) -> str:
    """SUPPORTED if the interval lies on the expected sign, CONTRADICTED if on the other, else NOT SUPPORTED."""
    if low > high:
        raise ValueError("interval bounds are reversed")
    if (sign > 0 and low > 0) or (sign < 0 and high < 0):
        return SUPPORTED
    if (sign > 0 and high < 0) or (sign < 0 and low > 0):
        return CONTRADICTED
    return NOT_SUPPORTED


def label_importance(p_holm: float, alpha: float = 0.05) -> str:
    """SUPPORTED if the factor's Holm-adjusted H_tot p is below alpha, else NOT SUPPORTED (never CONTRADICTED)."""
    if not np.isfinite(p_holm):
        raise ValueError("a Holm p-value must be finite")
    return SUPPORTED if p_holm < alpha else NOT_SUPPORTED
