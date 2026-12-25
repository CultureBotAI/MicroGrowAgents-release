"""Exploratory regression ANOVA of ingredient effects on growth (post hoc).

Implements the pre-specified plan ``provenance/exploratory/anova_factor_decomposition_v1.yaml``
(prose companion ``docs/EXPLORATORY_ANOVA_PLAN.md``). The analysis is new, post hoc and
exploratory: it changes no frozen input, output, pin or reported result.

The unit of analysis is the cell mean (one condition on one plate). Every cell holds four
technical-replicate wells, so ordinary least squares on cell means equals the well-level
REML fixed effects of ``y ~ terms + C(plate) + (1|cell)``. Factor terms are tested against
between-condition residual error with nested-model F-tests; variance fractions are reported
against an explicit denominator (the plate-adjusted between-condition variation) and are
never clipped or renormalized.

This module holds the statistics only. File access, provenance gates and plotting live in
``scripts/run_exploratory_anova.py``.
"""

from __future__ import annotations

import itertools
import re
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests

from microgrowagents.failures import report_degraded_operation

FACTORS: tuple[str, ...] = ("Phosphate", "NH4", "Co", "Succinate", "Methanol", "PQQ")
PAIRS: tuple[tuple[str, str], ...] = tuple(itertools.combinations(FACTORS, 2))
CONTROL = "ctrl_media"
LIN: tuple[str, ...] = tuple(f"lin:{f}" for f in FACTORS)
SQ: tuple[str, ...] = tuple(f"sq:{f}" for f in FACTORS)
INT: tuple[str, ...] = tuple(f"int:{a}:{b}" for a, b in PAIRS)
MODEL_TERMS: dict[str, tuple[str, ...]] = {
    "P0": (),
    "M1": LIN,
    "MQ": LIN + SQ,
    "M2": LIN + INT,
    "M3": LIN + SQ + INT,
}
CV_MODELS: tuple[str, ...] = ("P0", "M1", "MQ", "M2", "M3", "M3-ridge")
LABELS: tuple[str, ...] = (
    "interaction_evidence_exploratory",
    "curvature_evidence_exploratory",
    "suggestive",
    "uncertain",
)
#: Sensitivity fits whose sign and size an evidence label must survive.
SIGN_FITS: tuple[str, ...] = ("no_plate", "controls_excluded", "cell_medians", "reml")
POSITION_COVARIATES: tuple[str, ...] = ("edge_fraction", "mean_row", "mean_col")

PLAN_RELPATH = "provenance/exploratory/anova_factor_decomposition_v1.yaml"
PLAN_SHA256 = "30b4bf061811580a62502afaf28585c74f74be2480f85c0640723309e748062f"
SEED = 20261007
N_BOOT = 9999
ALPHA = 0.05
SUGGESTIVE_Q = 0.10
CV_FOLDS = 10
CV_REPEATS = 50
CV_INNER_FOLDS = 5
#: The plan's "10^-3 .. 10^3" read as integer powers of ten.
RIDGE_GRID: tuple[float, ...] = tuple(10.0**k for k in range(-3, 4))
WELLS_PER_CELL = 4
#: Plan thresholds for the fallback triggers (none depends on significance).
COOKS_TRIGGER = 1.0
COOKS_TRIGGER_COUNT = 3
SE_RATIO_TRIGGER = 0.5
SE_RATIO_TRIGGER_COUNT = 3
LOCO_FRACTION_TRIGGER = 0.10
#: Diagnostic flag thresholds from the plan.
STUDENTIZED_FLAG = 3.5
LEVERAGE_FLAG = 0.75

R2_COLUMNS: dict[str, str] = {
    "Phosphate": "Phosphates",
    "NH4": "NH4SO4",
    "Co": "CoCl2",
    "Succinate": "Succinate",
    "Methanol": "Methanol",
    "PQQ": "PQQ",
}
R1_COLUMNS: dict[str, str] = {
    "Phosphate": "Total_Phosphate_mM",
    "NH4": "(NH4)2SO4_mM",
    "Co": "CoCl2",
    "Succinate": "Succinate_mM",
    "Methanol": "Methanol_mM",
    "PQQ": "PQQ",
}
_CONDITION = re.compile(r"^(MPOB_\d{3}|ctrl_media)$")
#: The arsenazo per-well table stores factor levels rounded to six decimals.
LEVEL_ROUNDING_TOLERANCE = 5.000001e-7
_WELL = re.compile(r"^([A-H])0?(\d{1,2})$")


# --- wells and cells ---------------------------------------------------------------------


def parse_well(well: str) -> tuple[int, int]:
    """Row (1-8) and column (1-12) of a 96-well identifier such as ``A01`` or ``H12``."""
    match = _WELL.match(str(well).strip())
    if not match or not 1 <= int(match.group(2)) <= 12:
        raise ValueError(f"Unrecognized well identifier {well!r}")
    return "ABCDEFGH".index(match.group(1)) + 1, int(match.group(2))


def wells_round2(
    table: pd.DataFrame, conditions: pd.DataFrame, response: str | None
) -> pd.DataFrame:
    """Culture wells of a round-2 per-well table with factor levels from the rollup.

    Calibration standards and anything else outside ``MPOB_nnn``/``ctrl_media`` are dropped.
    When the per-well table also carries factor columns they must agree with the rollup to
    within six-decimal rounding; the rollup's levels are the ones used.
    ``response=None`` leaves ``y`` empty so a design-only stage never reads a response.
    """
    keep = table.Condition_ID.astype(str).str.match(_CONDITION)
    t = table[keep].reset_index(drop=True)
    levels = conditions.rename(columns={v: k for k, v in R2_COLUMNS.items()})
    levels = levels.set_index("condition")[list(FACTORS)].astype(float)
    missing = sorted(set(t.Condition_ID) - set(levels.index))
    if missing:
        raise ValueError(f"Conditions without factor levels in the rollup: {missing}")
    out = pd.DataFrame(
        {
            "condition": t.Condition_ID.astype(str).to_numpy(),
            "plate": t.Plate.astype(int).to_numpy(),
            "well": t.Well.astype(str).to_numpy(),
            "y": t[response].astype(float).to_numpy() if response else np.nan,
        }
    ).join(levels, on="condition")
    own = [R2_COLUMNS[f] for f in FACTORS if R2_COLUMNS[f] in t.columns]
    if own:
        if len(own) != len(FACTORS):
            raise ValueError("The per-well table carries only some factor columns")
        mine = t[own].astype(float).to_numpy()
        if not np.isfinite(mine).all():
            raise ValueError("Per-well factor levels must be finite")
        worst = float(np.abs(mine - out[list(FACTORS)].to_numpy()).max())
        if worst > LEVEL_ROUNDING_TOLERANCE:
            raise ValueError(f"Per-well factor levels disagree with the rollup by {worst:g}")
    return out


def wells_round1(table: pd.DataFrame, response: str | None) -> pd.DataFrame:
    """Round-1 wells (288) with factor levels from the executed plate tables."""
    out = pd.DataFrame(
        {
            "condition": table.Condition_ID.astype(str).to_numpy(),
            "plate": table.Plate.astype(int).to_numpy(),
            "well": table.Well.astype(str).to_numpy(),
            "y": table[response].astype(float).to_numpy() if response else np.nan,
        }
    )
    for factor, column in R1_COLUMNS.items():
        out[factor] = table[column].astype(float).to_numpy()
    return out


def build_cells(wells: pd.DataFrame, *, balanced: bool = True) -> pd.DataFrame:
    """One row per (condition, plate) with the cell mean, median and within-cell variance.

    Designed conditions must each sit on one plate, every plate must hold a control cell,
    factor levels must be constant within a cell and, when ``balanced``, every cell must
    hold exactly four wells. Position covariates (edge fraction, mean row and column) are
    descriptive cell summaries of the physical wells.
    """
    need = {"condition", "plate", "well", "y", *FACTORS}
    missing = need - set(wells.columns)
    if missing:
        raise ValueError(f"The wells table lacks {sorted(missing)}")
    if not np.isfinite(wells.y.to_numpy(float)).all():
        raise ValueError("Responses must be finite")
    designed = wells[wells.condition != CONTROL]
    spread = designed.groupby("condition").plate.nunique()
    if (spread != 1).any():
        raise ValueError(f"Designed conditions must sit on one plate: {list(spread[spread != 1].index)}")
    plates = set(wells.plate)
    if set(wells.loc[wells.condition == CONTROL, "plate"]) != plates:
        raise ValueError("Every plate needs a control cell")
    if wells.duplicated(["plate", "well"]).any():
        raise ValueError("Duplicate plate/well identities")
    rows = []
    for (condition, plate), g in wells.groupby(["condition", "plate"], sort=True):
        levels = g[list(FACTORS)].to_numpy(float)
        if not np.allclose(levels, levels[0], rtol=1e-9, atol=0):
            raise ValueError(f"Factor levels are not constant within {condition} on plate {plate}")
        positions = np.array([parse_well(w) for w in g.well])
        edge = (positions[:, 0] == 1) | (positions[:, 0] == 8)
        edge |= (positions[:, 1] == 1) | (positions[:, 1] == 12)
        y = g.y.to_numpy(float)
        rows.append(
            {
                "condition": condition,
                "plate": int(plate),
                "is_control": condition == CONTROL,
                "n_wells": len(y),
                "y": float(y.mean()),
                "y_median": float(np.median(y)),
                "within_var": float(y.var(ddof=1)) if len(y) > 1 else np.nan,
                **dict(zip(FACTORS, levels[0].tolist())),
                "edge_fraction": float(edge.mean()),
                "mean_row": float(positions[:, 0].mean()),
                "mean_col": float(positions[:, 1].mean()),
            }
        )
    cells = pd.DataFrame(rows).sort_values(["plate", "is_control", "condition"])
    cells = cells.reset_index(drop=True)
    if balanced and not (cells.n_wells == WELLS_PER_CELL).all():
        raise ValueError(f"Every cell must hold {WELLS_PER_CELL} wells")
    return cells


# --- coding and models -------------------------------------------------------------------


def _factor_matrix(cells: pd.DataFrame, scale: str) -> pd.DataFrame:
    x = cells[list(FACTORS)].astype(float)
    if scale == "linear":
        return x
    if scale == "log10":
        if (x.to_numpy() <= 0).any():
            raise ValueError("log10 coding needs strictly positive factor levels")
        return np.log10(x)
    raise ValueError(f"Unknown factor scale {scale!r}")


def standardization(cells: pd.DataFrame, scale: str = "linear") -> pd.DataFrame:
    """Centre and SD (ddof=1) of each factor over the designed conditions only."""
    x = _factor_matrix(cells, scale)[~cells.is_control.to_numpy(bool)]
    return pd.DataFrame({"centre": x.mean(), "spread": x.std(ddof=1)}).T


def factor_scores(
    cells: pd.DataFrame, scale: str = "linear", constants: pd.DataFrame | None = None
) -> pd.DataFrame:
    """z-scores of each factor; controls are coded with the designed conditions' constants."""
    ref = standardization(cells, scale) if constants is None else constants
    return (_factor_matrix(cells, scale) - ref.loc["centre"]) / ref.loc["spread"]


def term_factors(term: str) -> tuple[str, ...]:
    """The factors a term contains (``lin:a`` -> (a,), ``int:a:b`` -> (a, b))."""
    return tuple(term.split(":")[1:])


def term_values(z: pd.DataFrame, term: str) -> np.ndarray:
    """Column of a model term: z, z squared (not re-centred) or a product of two z."""
    kind, *names = term.split(":")
    if kind == "lin":
        return z[names[0]].to_numpy(float)
    if kind == "sq":
        v = z[names[0]].to_numpy(float)
        return v * v
    if kind == "int":
        return z[names[0]].to_numpy(float) * z[names[1]].to_numpy(float)
    raise ValueError(f"Unknown term {term!r}")


def derived_models() -> dict[str, tuple[str, ...]]:
    """The plan's models plus every reduced model a Type II comparison or fraction needs."""
    models = dict(MODEL_TERMS)
    full = MODEL_TERMS["M3"]
    models["M3-lin"] = SQ + INT
    for term in full:
        models[f"M3-{term}"] = tuple(t for t in full if t != term)
    for factor in FACTORS:
        models[f"M3-tot:{factor}"] = tuple(t for t in full if factor not in term_factors(t))
        models[f"MQ-add:{factor}"] = tuple(
            t for t in MODEL_TERMS["MQ"] if factor not in term_factors(t)
        )
    return models


@dataclass(frozen=True)
class OLSFit:
    """An ordinary least-squares fit with the quantities every later step needs."""

    names: tuple[str, ...]
    X: np.ndarray
    beta: np.ndarray
    fitted: np.ndarray
    resid: np.ndarray
    rss: float
    df_resid: int
    xtx_inv: np.ndarray
    leverage: np.ndarray

    @property
    def ms_res(self) -> float:
        return self.rss / self.df_resid

    @property
    def se(self) -> np.ndarray:
        return np.sqrt(np.diag(self.xtx_inv) * self.ms_res)

    def robust_se(self, kind: str) -> np.ndarray:
        """Heteroskedasticity-consistent standard errors (HC0, HC2 or HC3)."""
        e2 = self.resid**2
        if kind == "HC0":
            weights = e2
        elif kind == "HC2":
            weights = e2 / (1 - self.leverage)
        elif kind == "HC3":
            weights = e2 / (1 - self.leverage) ** 2
        else:
            raise ValueError(f"Unknown robust standard error {kind!r}")
        a = self.xtx_inv @ self.X.T
        return np.sqrt(np.einsum("ij,j,ij->i", a, weights, a))


def ols(X: np.ndarray, y: np.ndarray, names: Sequence[str]) -> OLSFit:
    """Least squares through a QR decomposition; refuses a rank-deficient design."""
    n, p = X.shape
    q, r = np.linalg.qr(X)
    if np.linalg.matrix_rank(X) < p:
        raise ValueError("The design matrix is rank deficient")
    beta = np.linalg.solve(r, q.T @ y)
    fitted = X @ beta
    resid = y - fitted
    r_inv = np.linalg.inv(r)
    return OLSFit(
        names=tuple(names),
        X=X,
        beta=beta,
        fitted=fitted,
        resid=resid,
        rss=float(resid @ resid),
        df_resid=n - p,
        xtx_inv=r_inv @ r_inv.T,
        leverage=(q * q).sum(axis=1),
    )


class ModelFamily:
    """Every nested model for one coding of one set of cells.

    Columns: intercept, plate dummies (treatment coding, first plate as reference) unless
    ``plate=False``, optional descriptive covariates, then the model's factor terms.
    Standardization constants default to the designed conditions of ``cells``; pass the
    full design's constants when ``cells`` is a subset so that codings stay comparable.
    """

    def __init__(
        self,
        cells: pd.DataFrame,
        *,
        scale: str = "linear",
        plate: bool = True,
        covariates: Sequence[str] = (),
        constants: pd.DataFrame | None = None,
    ) -> None:
        self.cells = cells.reset_index(drop=True)
        self.scale = scale
        self.plate = plate
        self.covariates = tuple(covariates)
        self.constants = standardization(self.cells, scale) if constants is None else constants
        self.z = factor_scores(self.cells, scale, self.constants)
        self.models = derived_models()
        columns = [np.ones(len(self.cells))]
        names = ["intercept"]
        if plate:
            for p in sorted(self.cells.plate.unique())[1:]:
                columns.append((self.cells.plate == p).to_numpy(float))
                names.append(f"plate:{p}")
        for c in self.covariates:
            columns.append(self.cells[c].to_numpy(float))
            names.append(f"cov:{c}")
        self._base = np.column_stack(columns)
        self._base_names = tuple(names)
        self._X: dict[str, np.ndarray] = {}
        self._Q: dict[str, np.ndarray] = {}

    @property
    def n(self) -> int:
        return len(self.cells)

    def names(self, model: str) -> tuple[str, ...]:
        return self._base_names + self.models[model]

    def X(self, model: str) -> np.ndarray:
        if model not in self._X:
            terms = [term_values(self.z, t)[:, None] for t in self.models[model]]
            X = np.hstack([self._base, *terms])
            if np.linalg.matrix_rank(X) < X.shape[1]:
                raise ValueError(f"Model {model} is rank deficient for these cells")
            self._X[model] = X
        return self._X[model]

    def p(self, model: str) -> int:
        return self.X(model).shape[1]

    def df_resid(self, model: str) -> int:
        return self.n - self.p(model)

    def rss(self, model: str, Y: np.ndarray) -> Any:
        """Residual sum of squares for a response vector, or for each column of a matrix."""
        if model not in self._Q:
            self._Q[model] = np.linalg.qr(self.X(model))[0]
        q = self._Q[model]
        resid = Y - q @ (q.T @ Y)
        out = (resid * resid).sum(axis=0)
        return float(out) if np.ndim(Y) == 1 else out

    def fit(self, model: str, y: np.ndarray) -> OLSFit:
        return ols(self.X(model), np.asarray(y, float), self.names(model))

    def subset(self, mask: np.ndarray) -> ModelFamily:
        """The same coding on a subset of cells (standardization constants kept)."""
        return ModelFamily(
            self.cells[mask],
            scale=self.scale,
            plate=self.plate,
            covariates=self.covariates,
            constants=self.constants,
        )


# --- tests and multiplicity --------------------------------------------------------------


def nested_f(
    rss_reduced: float, rss_full: float, df_num: int, ms_den: float, df_den: int
) -> tuple[float, float]:
    """F statistic and p-value of a nested comparison against a stated error mean square."""
    f = ((rss_reduced - rss_full) / df_num) / ms_den
    return float(f), float(stats.f.sf(f, df_num, df_den))


def holm(p: Sequence[float] | np.ndarray) -> np.ndarray:
    return np.asarray(multipletests(np.asarray(p, float), method="holm")[1])


def bh(p: Sequence[float] | np.ndarray) -> np.ndarray:
    return np.asarray(multipletests(np.asarray(p, float), method="fdr_bh")[1])


def term_tests(fam: ModelFamily, y: np.ndarray) -> pd.DataFrame:
    """The plan's Type II (marginality-respecting) F-tests on cell means.

    Every test uses the full model's (M3) residual mean square and degrees of freedom.
    Holm and BH adjustments are applied within each family.
    """
    df_den = fam.df_resid("M3")
    ms = fam.rss("M3", y) / df_den
    specs = [("H_int", "all", "MQ", "M3"), ("H_curv", "all", "M2", "M3")]
    specs += [("H_ab", t, f"M3-{t}", "M3") for t in INT]
    specs += [("H_aa", t, f"M3-{t}", "M3") for t in SQ]
    specs += [("H_tot", f, f"M3-tot:{f}", "M3") for f in FACTORS]
    specs += [("H_add", f, f"MQ-add:{f}", "MQ") for f in FACTORS]
    rows = []
    for family, term, reduced, full in specs:
        df_num = fam.p(full) - fam.p(reduced)
        f, p = nested_f(fam.rss(reduced, y), fam.rss(full, y), df_num, ms, df_den)
        rows.append(
            dict(family=family, term=term, reduced=reduced, full=full,
                 df_num=df_num, df_den=df_den, F=f, p=p)
        )
    out = pd.DataFrame(rows)
    out["p_holm"] = out.p
    out["q_bh"] = out.p
    for _, idx in out.groupby("family").groups.items():
        if len(idx) > 1:
            out.loc[idx, "p_holm"] = holm(out.loc[idx, "p"])
            out.loc[idx, "q_bh"] = bh(out.loc[idx, "p"])
    return out


# --- variance fractions ------------------------------------------------------------------


def _fraction_components() -> list[tuple[str, str, str]]:
    comps = [
        ("seq:lin", "P0", "M1"),
        ("seq:curv", "M1", "MQ"),
        ("seq:int", "MQ", "M3"),
        ("seq_alt:int", "M1", "M2"),
        ("seq_alt:curv", "M2", "M3"),
        ("unique:lin", "M3-lin", "M3"),
        ("unique:curv", "M2", "M3"),
        ("unique:int", "MQ", "M3"),
    ]
    comps += [(f"unique:term:{t}", f"M3-{t}", "M3") for t in MODEL_TERMS["M3"]]
    comps += [(f"unique:factor:{f}", f"M3-tot:{f}", "M3") for f in FACTORS]
    return comps


def variance_fractions(fam: ModelFamily, Y: np.ndarray) -> dict[str, Any]:
    """Fractions of the plate-adjusted between-condition variation, D = RSS(P0).

    Sequential fractions (plate -> linear -> quadratic -> interactions) sum to one by
    construction; the alternative order goes through M2. Unique fractions drop one block,
    term or factor's 7-df set from M3; their overlap with the M3 fit may be negative.
    Adjusted fractions subtract the null expectation ``ddf * MS_res``; partial eta squared
    is ``dRSS / (dRSS + RSS_M3)``. Nothing is clipped or renormalized. ``Y`` may be a
    vector or a matrix of bootstrap responses (one per column).
    """
    cache: dict[str, Any] = {}

    def rss(model: str) -> Any:
        if model not in cache:
            cache[model] = fam.rss(model, Y)
        return cache[model]

    denominator = rss("P0")
    full = rss("M3")
    ms = full / fam.df_resid("M3")
    out: dict[str, Any] = {
        "denominator": denominator,
        "seq:res": full / denominator,
        "r2_plate_adjusted": 1 - full / denominator,
    }
    for name, reduced, base in _fraction_components():
        drop = rss(reduced) - rss(base)
        ddf = fam.p(base) - fam.p(reduced)
        out[name] = drop / denominator
        out[f"adj:{name}"] = (drop - ddf * ms) / denominator
        out[f"peta2:{name}"] = drop / (drop + full)
    out["overlap"] = out["r2_plate_adjusted"] - (
        out["unique:lin"] + out["unique:curv"] + out["unique:int"]
    )
    return out


# --- wild bootstrap -----------------------------------------------------------------------


def cluster_ids(cells: pd.DataFrame) -> np.ndarray:
    """One bootstrap cluster per designed cell; all control cells share one cluster."""
    ids = np.arange(len(cells))
    control = cells.is_control.to_numpy(bool)
    if control.any():
        ids[control] = ids[control][0]
    return np.unique(ids, return_inverse=True)[1]


def wild_weights(clusters: np.ndarray, B: int, seed: int) -> np.ndarray:
    """Rademacher weights, one draw per cluster, as an (n_cells, B) matrix."""
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, 2, size=(int(clusters.max()) + 1, B)) * 2.0 - 1.0
    return draws[clusters]


def bootstrap_residuals(fit: OLSFit, scheme: str) -> np.ndarray:
    """Residuals a wild bootstrap multiplies: raw, or leverage-adjusted (HC2) ``e/sqrt(1-h)``."""
    if scheme == "raw":
        return fit.resid.copy()
    if scheme == "hc2":
        if (fit.leverage >= 1 - 1e-10).any():
            raise ValueError("A leverage of one leaves an adjusted residual undefined")
        return fit.resid / np.sqrt(1 - fit.leverage)
    raise ValueError(f"Unknown bootstrap residual scheme {scheme!r}")


def bootstrap_global_test(
    fam: ModelFamily, y: np.ndarray, *, reduced: str, full: str = "M3",
    B: int = N_BOOT, seed: int = SEED,
) -> dict[str, float]:
    """Restricted-residual wild bootstrap p-value of a nested F-test."""
    restricted = fam.fit(reduced, y)
    df_num = fam.p(full) - fam.p(reduced)
    df_den = fam.df_resid(full)

    def statistic(Y: np.ndarray) -> Any:
        rf = fam.rss(full, Y)
        return ((fam.rss(reduced, Y) - rf) / df_num) / (rf / df_den)

    observed = float(statistic(np.asarray(y, float)))
    W = wild_weights(cluster_ids(fam.cells), B, seed)
    draws = statistic(restricted.fitted[:, None] + restricted.resid[:, None] * W)
    exceed = int((draws >= observed).sum())
    return {"F": observed, "p_boot": (1 + exceed) / (B + 1), "exceed": exceed, "B": B, "seed": seed}


def bootstrap_unrestricted(
    fam: ModelFamily, y: np.ndarray, *, B: int = N_BOOT, seed: int = SEED, scheme: str = "raw"
) -> tuple[np.ndarray, dict[str, Any]]:
    """Wild-bootstrap M3 coefficients (B x p) and variance fractions around the M3 fit."""
    fit = fam.fit("M3", y)
    resid = bootstrap_residuals(fit, scheme)
    W = wild_weights(cluster_ids(fam.cells), B, seed)
    Y = fit.fitted[:, None] + resid[:, None] * W
    betas = (fit.xtx_inv @ fit.X.T @ Y).T
    return betas, variance_fractions(fam, Y)


# --- cross-validation ----------------------------------------------------------------------


@dataclass(frozen=True)
class CVResult:
    """Out-of-fold predictions per model: (repeats, n_cells), NaN for control cells."""

    predictions: dict[str, np.ndarray]
    observed: np.ndarray
    ridge_lambda: np.ndarray
    seeds: tuple[int, ...]


def cv_folds(cells: pd.DataFrame, n_folds: int, seed: int) -> np.ndarray:
    """Plate-stratified folds of the designed conditions; control cells get -1.

    Each plate's conditions are shuffled and dealt in turn, continuing the fold counter
    across plates, so every fold draws on every plate as evenly as the counts allow.
    """
    rng = np.random.default_rng(seed)
    cells = cells.reset_index(drop=True)
    folds = np.full(len(cells), -1, dtype=int)
    designed = ~cells.is_control.to_numpy(bool)
    order: list[int] = []
    for plate in sorted(cells.plate.unique()):
        idx = np.flatnonzero(designed & (cells.plate.to_numpy() == plate))
        order.extend(int(i) for i in rng.permutation(idx))
    for position, i in enumerate(order):
        folds[i] = position % n_folds
    return folds


def ridge_beta(X: np.ndarray, y: np.ndarray, penalty: np.ndarray, lam: float) -> np.ndarray:
    """Ridge solution penalizing only the columns where ``penalty`` is one."""
    return np.linalg.solve(X.T @ X + lam * np.diag(penalty), X.T @ y)


def interaction_mask(fam: ModelFamily) -> np.ndarray:
    return np.array([1.0 if n.startswith("int:") else 0.0 for n in fam.names("M3")])


def _choose_lambda(
    fam: ModelFamily, y: np.ndarray, train: np.ndarray, grid: Sequence[float],
    n_folds: int, seed: int,
) -> float:
    inner = cv_folds(fam.cells[train], n_folds, seed)
    X = fam.X("M3")[train]
    yt = y[train]
    mask = interaction_mask(fam)
    best, best_sse = float(grid[0]), np.inf
    for lam in grid:
        sse = 0.0
        for k in range(n_folds):
            test = inner == k
            beta = ridge_beta(X[~test], yt[~test], mask, lam)
            sse += float(((yt[test] - X[test] @ beta) ** 2).sum())
        if sse <= best_sse:
            best, best_sse = float(lam), sse
    return best


def cross_validate(
    fam: ModelFamily,
    y: np.ndarray,
    *,
    repeats: int = CV_REPEATS,
    n_folds: int = CV_FOLDS,
    seed_base: int = SEED,
    inner_folds: int = CV_INNER_FOLDS,
    inner_seed: int = SEED,
    grid: Sequence[float] = RIDGE_GRID,
) -> CVResult:
    """Grouped CV; controls always train, and rank-deficient training fits are refused."""
    y = np.asarray(y, float)
    preds = {m: np.full((repeats, fam.n), np.nan) for m in CV_MODELS}
    lambdas = np.full((repeats, n_folds), np.nan)
    mask = interaction_mask(fam)
    for r in range(repeats):
        folds = cv_folds(fam.cells, n_folds, seed_base + r)
        for k in range(n_folds):
            test = folds == k
            train = ~test
            for model in CV_MODELS[:-1]:
                X = fam.X(model)
                beta, _, rank, _ = np.linalg.lstsq(X[train], y[train], rcond=None)
                if rank < X.shape[1]:
                    raise ValueError(
                        f"CV repeat {r + 1}, fold {k + 1}, model {model}: training design "
                        f"is rank deficient ({rank}/{X.shape[1]} columns)"
                    )
                preds[model][r, test] = X[test] @ beta
            lam = _choose_lambda(fam, y, train, grid, inner_folds, inner_seed)
            lambdas[r, k] = lam
            X = fam.X("M3")
            preds["M3-ridge"][r, test] = X[test] @ ridge_beta(X[train], y[train], mask, lam)
    return CVResult(preds, y.copy(), lambdas, tuple(seed_base + r for r in range(repeats)))


def pooled_within_variance(cells: pd.DataFrame) -> float:
    dof = cells.n_wells.to_numpy(float) - 1
    return float((dof * cells.within_var.to_numpy(float)).sum() / dof.sum())


def cv_summary(cv: CVResult, cells: pd.DataFrame) -> pd.DataFrame:
    """Out-of-fold RMSE, Q2 against P0 and Spearman correlation, over repeats."""
    designed = ~cells.is_control.to_numpy(bool)
    y = cv.observed[designed]
    base = ((cv.predictions["P0"][:, designed] - y) ** 2).sum(axis=1)
    ceiling = pooled_within_variance(cells) / WELLS_PER_CELL
    rows = []
    for model in CV_MODELS:
        pred = cv.predictions[model][:, designed]
        se = (pred - y) ** 2
        rmse = np.sqrt(se.mean(axis=1))
        q2 = 1 - se.sum(axis=1) / base
        rho = np.array([stats.spearmanr(p, y).statistic for p in pred])
        rows.append(
            dict(
                model=model,
                rmse_mean=rmse.mean(), rmse_min=rmse.min(), rmse_max=rmse.max(),
                q2_mean=q2.mean(), q2_min=q2.min(), q2_max=q2.max(),
                spearman_mean=rho.mean(), spearman_min=rho.min(), spearman_max=rho.max(),
                noise_ceiling_mse=ceiling, noise_ceiling_rmse=np.sqrt(ceiling),
                repeats=len(pred),
            )
        )
    return pd.DataFrame(rows)


def cv_paired(
    cv: CVResult, cells: pd.DataFrame, *, B: int = N_BOOT, seed: int = SEED,
    a: str = "MQ", b: str = "M3",
) -> dict[str, Any]:
    """Mean of d_i = SE_a - SE_b per condition (averaged over repeats), bootstrap CI."""
    designed = ~cells.is_control.to_numpy(bool)
    y = cv.observed[designed]
    d_rep = (cv.predictions[a][:, designed] - y) ** 2 - (cv.predictions[b][:, designed] - y) ** 2
    d = d_rep.mean(axis=0)
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, len(d), size=(B, len(d)))].mean(axis=1)
    low, high = np.percentile(boots, [2.5, 97.5])
    per_repeat = d_rep.mean(axis=1)
    return dict(
        comparison=f"{a} minus {b}", mean_d=float(d.mean()), ci_low=float(low),
        ci_high=float(high), repeat_min=float(per_repeat.min()),
        repeat_max=float(per_repeat.max()), n_conditions=int(len(d)), B=B, seed=seed,
    )


# --- influence, leave-one-condition-out, context -------------------------------------------


def influence(fit: OLSFit) -> pd.DataFrame:
    """Leverage, internally and externally studentized residuals and Cook's distance."""
    n, p = fit.X.shape
    h, e = fit.leverage, fit.resid
    internal = e / np.sqrt(fit.ms_res * (1 - h))
    s2_drop = (fit.rss - e**2 / (1 - h)) / (n - p - 1)
    return pd.DataFrame(
        {
            "fitted": fit.fitted,
            "resid": e,
            "leverage": h,
            "internal": internal,
            "studentized": e / np.sqrt(s2_drop * (1 - h)),
            "cooks_d": internal**2 * h / (p * (1 - h)),
        }
    )


def loco(fam: ModelFamily, y: np.ndarray) -> pd.DataFrame:
    """Refit M3 leaving out each designed condition in turn (full-design coding kept).

    Records coefficients and block fractions; refuses a rank-deficient retained design.
    """
    y = np.asarray(y, float)
    names = fam.names("M3")
    models = ("P0", "M1", "MQ", "M2", "M3", "M3-lin")
    rows = []
    for i in np.flatnonzero(~fam.cells.is_control.to_numpy(bool)):
        keep = np.ones(fam.n, bool)
        keep[i] = False
        rss = {}
        for m in models:
            X = fam.X(m)[keep]
            beta, _, rank, _ = np.linalg.lstsq(X, y[keep], rcond=None)
            if rank < X.shape[1]:
                raise ValueError(
                    f"LOCO condition {fam.cells.condition.iloc[i]}, model {m}: retained "
                    f"design is rank deficient ({rank}/{X.shape[1]} columns)"
                )
            resid = y[keep] - X @ beta
            rss[m] = float(resid @ resid)
            if m == "M3":
                coefs = beta
        d = rss["P0"]
        row: dict[str, Any] = {
            "left_out": fam.cells.condition.iloc[i],
            "plate": int(fam.cells.plate.iloc[i]),
            "seq:lin": (rss["P0"] - rss["M1"]) / d,
            "seq:curv": (rss["M1"] - rss["MQ"]) / d,
            "seq:int": (rss["MQ"] - rss["M3"]) / d,
            "unique:lin": (rss["M3-lin"] - rss["M3"]) / d,
            "unique:curv": (rss["M2"] - rss["M3"]) / d,
            "unique:int": (rss["MQ"] - rss["M3"]) / d,
        }
        row.update({f"beta:{n}": float(b) for n, b in zip(names, coefs)})
        rows.append(row)
    return pd.DataFrame(rows)


def lack_of_fit(cells: pd.DataFrame, fit: OLSFit) -> dict[str, Any]:
    """Lack-of-fit versus pure-error F from a balanced cell-mean fit (diagnostic only)."""
    n = cells.n_wells.to_numpy(float)
    if not np.allclose(n, n[0]):
        return {"skipped": "unbalanced cells"}
    ss_pe = float(((n - 1) * cells.within_var.to_numpy(float)).sum())
    df_pe = int((n - 1).sum())
    ss_lof = float(n[0] * fit.rss)
    f = (ss_lof / fit.df_resid) / (ss_pe / df_pe)
    return dict(ss_lack_of_fit=ss_lof, df_lack_of_fit=fit.df_resid, ss_pure_error=ss_pe,
                df_pure_error=df_pe, F=f, p=float(stats.f.sf(f, fit.df_resid, df_pe)))


def well_context(wells: pd.DataFrame) -> dict[str, float]:
    """SS_wells = n x SS_between_cells + SS_pure_error, on the well scale."""
    y = wells.y.to_numpy(float)
    cell_mean = wells.groupby(["condition", "plate"]).y.transform("mean").to_numpy(float)
    grand = y.mean()
    total = float(((y - grand) ** 2).sum())
    between = float(((cell_mean - grand) ** 2).sum())
    pure = float(((y - cell_mean) ** 2).sum())
    return dict(ss_total_wells=total, ss_between_cells_well_scale=between,
                ss_pure_error=pure, pure_error_fraction=pure / total, n_wells=int(len(y)))


def corner_counts(cells: pd.DataFrame) -> pd.DataFrame:
    """Designed points in each outer-quartile corner of every factor pair."""
    d = cells[~cells.is_control.to_numpy(bool)]
    rows = []
    for a, b in PAIRS:
        xa, xb = d[a].to_numpy(float), d[b].to_numpy(float)
        qa, qb = np.quantile(xa, [0.25, 0.75]), np.quantile(xb, [0.25, 0.75])
        lo_a, hi_a, lo_b, hi_b = xa <= qa[0], xa >= qa[1], xb <= qb[0], xb >= qb[1]
        counts = dict(
            lo_lo=int((lo_a & lo_b).sum()), lo_hi=int((lo_a & hi_b).sum()),
            hi_lo=int((hi_a & lo_b).sum()), hi_hi=int((hi_a & hi_b).sum()),
        )
        low = min(counts.values())
        rows.append(dict(pair=f"{a}:{b}", term=f"int:{a}:{b}", **counts, min_corner=low,
                         limited_by_rule=low <= 1,
                         spearman=float(stats.spearmanr(xa, xb).statistic)))
    return pd.DataFrame(rows)


def extrapolation_flags(cells: pd.DataFrame, named: Sequence[str] = ()) -> pd.DataFrame:
    """Corner counts plus the qualifier: the rule's pairs united with the plan's named pairs."""
    unknown = set(named) - {f"{a}:{b}" for a, b in PAIRS}
    if unknown:
        raise ValueError(f"Unknown factor pairs {sorted(unknown)}")
    corners = corner_counts(cells)
    corners["named_in_plan"] = corners.pair.isin(list(named))
    corners["extrapolation_limited"] = corners.limited_by_rule | corners.named_in_plan
    return corners


def normal_scores(y: np.ndarray) -> np.ndarray:
    """Blom normal scores (average ranks for ties)."""
    r = stats.rankdata(y)
    return np.asarray(stats.norm.ppf((r - 0.375) / (len(y) + 0.25)))


#: Balanced cells make the REML fixed effects equal to the cell-mean OLS estimates, so a
#: larger disagreement (relative to the coefficients' size) marks a degenerate fit.
REML_AGREEMENT_RTOL = 1e-6


def reml_tolerance(reference: np.ndarray) -> float:
    """Largest acceptable REML-versus-OLS fixed-effect difference for these coefficients."""
    return REML_AGREEMENT_RTOL * max(1.0, float(np.max(np.abs(reference))))


def reml_check(wells: pd.DataFrame, cells: pd.DataFrame, fam: ModelFamily) -> dict[str, Any]:
    """Well-level REML fit of ``y ~ M3 terms + plate + (1|cell)`` beside the cell-mean OLS.

    With the between-cell variance at its boundary, L-BFGS can meet a singular matrix or
    stop at a degenerate optimum and still report convergence. For balanced cells the REML
    fixed effects must equal the cell-mean OLS estimates, so a fit that disagrees with them
    is treated as failed. The derivative-free Powell optimizer is tried next. If both fail,
    the failure goes through :func:`report_degraded_operation` (which raises under
    ``MGA_STRICT_FAILURES=1``), ``fitted`` is False, and the cell-mean OLS estimates stand in.
    """
    key = pd.MultiIndex.from_frame(cells[["condition", "plate"]])
    idx = key.get_indexer(pd.MultiIndex.from_frame(wells[["condition", "plate"]]))
    if (idx < 0).any():
        raise ValueError("Some wells match no cell")
    X = fam.X("M3")[idx]
    reference = fam.fit("M3", cells.y.to_numpy(float))
    tolerance = reml_tolerance(reference.beta)
    attempts: list[dict[str, Any]] = []
    result = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for method in ("lbfgs", "powell"):
            try:
                candidate = sm.MixedLM(wells.y.to_numpy(float), X, groups=idx).fit(
                    reml=True, method=[method]
                )
            except np.linalg.LinAlgError as err:
                attempts.append({"method": method, "error": str(err)})
                continue
            gap = float(np.max(np.abs(np.asarray(candidate.fe_params, float) - reference.beta)))
            if not np.isfinite(gap) or gap > tolerance:
                attempts.append({"method": method, "error": (
                    f"fixed effects differ from the cell-mean OLS estimates by {gap:.3g} "
                    f"(tolerance {tolerance:.3g}): degenerate fit")})
                continue
            attempts.append({"method": method, "error": None})
            result = candidate
            break
    messages = [str(w.message) for w in caught]
    if result is None:
        reason = "; ".join(f"{a['method']}: {a['error']}" for a in attempts)
        failure = report_degraded_operation(
            "exploratory_anova.reml_check", RuntimeError(reason), attempts=attempts
        )
        p = 2 * stats.t.sf(np.abs(reference.beta / reference.se), reference.df_resid)
        return dict(
            beta=reference.beta, se=reference.se, p=p, max_abs_beta_difference=float("nan"),
            between_cell_variance=float("nan"), residual_variance=float("nan"),
            converged=False, fitted=False, attempts=attempts, warnings=messages,
            degraded=failure.as_dict(),
        )
    beta = np.asarray(result.fe_params, float)
    return dict(
        beta=beta,
        se=np.asarray(result.bse_fe, float),
        p=np.asarray(result.pvalues, float)[: len(beta)],
        max_abs_beta_difference=float(np.max(np.abs(beta - reference.beta))),
        between_cell_variance=float(np.asarray(result.cov_re)[0, 0]),
        residual_variance=float(result.scale),
        converged=bool(result.converged),
        fitted=True,
        attempts=attempts,
        warnings=messages,
        degraded=None,
    )


def reml_notes(reml: Mapping[str, Any]) -> list[str]:
    """Endpoint notes for a REML check that needed a rescue or a fallback."""
    failed = [f"{a['method']}: {a['error']}" for a in reml["attempts"] if a["error"]]
    if reml["fitted"] and failed:
        method = reml["attempts"][-1]["method"]
        return [f"reml: rescued by {method} after {'; '.join(failed)}"]
    if not reml["fitted"]:
        return [
            f"reml: the mixed model could not be fitted ({'; '.join(failed)}); the cell-mean "
            "OLS estimates, equal to the REML fixed effects for balanced cells, stand in"
        ]
    return []


def reml_row_note(reml: Mapping[str, Any]) -> str:
    """The marker carried by each ``reml`` sensitivity row."""
    if not reml["fitted"]:
        return "cell-mean OLS stands in: REML not fitted"
    if len(reml["attempts"]) > 1:
        return f"REML rescued by {reml['attempts'][-1]['method']}"
    return ""


# --- classification ----------------------------------------------------------------------


@dataclass(frozen=True)
class TermEvidence:
    """What the plan's decision rules read for one interaction or curvature term."""

    term: str
    estimate: float
    p: float
    p_holm: float
    q_bh: float
    boot_low: float
    boot_high: float
    gate_passed: bool
    sensitivity: Mapping[str, float]
    loco_signs_preserved: bool
    response_scale: tuple[float, float] | None
    factor_scale: tuple[float, float] | None
    extrapolation_limited: bool


def _same_sign_and_size(value: float, reference: float) -> bool:
    return bool(
        np.isfinite(value)
        and np.sign(value) == np.sign(reference)
        and abs(value) >= 0.5 * abs(reference)
    )


def _absent(alternative: tuple[float, float], reference: float) -> bool:
    estimate, p = alternative
    return bool(p >= ALPHA or np.sign(estimate) != np.sign(reference))


def classify_term(
    ev: TermEvidence, *, evidence_label: str = "interaction_evidence_exploratory"
) -> dict[str, Any]:
    """Apply the plan's decision rules; absence of an effect is never a label."""
    checks = {
        "gate": bool(ev.gate_passed),
        "holm": bool(ev.p_holm < ALPHA),
        "bootstrap_ci_excludes_zero": bool(ev.boot_low > 0 or ev.boot_high < 0),
        "sensitivity_sign_and_size": bool(ev.sensitivity)
        and all(_same_sign_and_size(v, ev.estimate) for v in ev.sensitivity.values()),
        "loco_sign": bool(ev.loco_signs_preserved),
    }
    if all(checks.values()):
        label = evidence_label
    elif ev.q_bh < SUGGESTIVE_Q or ev.p < ALPHA:
        label = "suggestive"
    else:
        label = "uncertain"
    qualifiers = []
    if ev.response_scale is not None and _absent(ev.response_scale, ev.estimate):
        qualifiers.append("scale_dependent")
    if ev.factor_scale is not None and _absent(ev.factor_scale, ev.estimate):
        qualifiers.append("scale_ambiguous")
    if ev.extrapolation_limited:
        qualifiers.append("extrapolation_limited")
    return {"term": ev.term, "label": label, "qualifiers": ";".join(qualifiers),
            **{f"check_{k}": v for k, v in checks.items()}}


def global_non_additivity(p_int: float, d_ci_low: float) -> str:
    """Combine the in-sample H_int test with the grouped-CV comparison of MQ and M3."""
    in_sample, predictive = p_int < ALPHA, d_ci_low > 0
    if in_sample and predictive:
        return "evidence"
    if in_sample:
        return "in_sample_only"
    if predictive:
        return "predictive_only"
    return "uncertain"


def fallback_triggers(
    cooks: np.ndarray, se_ratio_int: np.ndarray, loco_max_change: float
) -> dict[str, bool]:
    """The plan's three significance-free triggers for the primary M3+P fit."""
    return {
        "influential_cells": int((np.asarray(cooks) > COOKS_TRIGGER).sum()) >= COOKS_TRIGGER_COUNT,
        "unstable_standard_errors": int(
            (np.abs(np.asarray(se_ratio_int) - 1) > SE_RATIO_TRIGGER).sum()
        ) > SE_RATIO_TRIGGER_COUNT,
        "unstable_fractions": bool(loco_max_change > LOCO_FRACTION_TRIGGER),
    }


def choose_fallback(triggers: Mapping[str, bool], *, mq_cooks: np.ndarray) -> str:
    """``none``; F1 when any trigger fires; F2 when MQ+P is itself dominated by influence."""
    if not any(triggers.values()):
        return "none"
    if int((np.asarray(mq_cooks) > COOKS_TRIGGER).sum()) >= COOKS_TRIGGER_COUNT:
        return "F2"
    return "F1"


# --- design-only summary --------------------------------------------------------------------


def _vif(X: np.ndarray, names: Sequence[str]) -> pd.Series:
    keep = [i for i, n in enumerate(names) if n != "intercept"]
    corr = np.corrcoef(X[:, keep], rowvar=False)
    return pd.Series(np.diag(np.linalg.inv(corr)), index=[names[i] for i in keep])


def mde_multiplier(df: int, family_size: int, power: float = 0.8) -> float:
    """Coefficient size, in SE units, detectable at the first Holm step with this power."""
    return float(stats.t.ppf(1 - ALPHA / (2 * family_size), df) + stats.t.ppf(power, df))


def expected_se_ratios(fit_X: np.ndarray, names: Sequence[str]) -> pd.DataFrame:
    """Design-only expectations under homoskedastic errors.

    Ratios of the expected robust (HC2, HC3) and raw-residual wild-bootstrap standard
    errors to the classical one; HC2 is unbiased, so its ratio is one.
    """
    q, r = np.linalg.qr(fit_X)
    h = (q * q).sum(axis=1)
    r_inv = np.linalg.inv(r)
    c = r_inv @ r_inv.T @ fit_X.T
    c2 = c**2
    classical = c2.sum(axis=1)
    df = fit_X.shape[0] - fit_X.shape[1]
    return pd.DataFrame(
        {
            "term": list(names),
            "se_over_sigma": np.sqrt(classical),
            "hc2_over_classical": np.sqrt((c2 * (1 - h) / (1 - h)).sum(axis=1) / classical),
            "hc3_over_classical": np.sqrt((c2 / (1 - h)).sum(axis=1) / classical),
            "raw_boot_over_classical": np.sqrt((c2 * (1 - h)).sum(axis=1) / classical),
            "mde_over_sigma": [
                np.sqrt(v) * mde_multiplier(df, 15 if n.startswith("int:") else 6 if n.startswith("sq:") else 1)
                for n, v in zip(names, classical)
            ],
        }
    )


def design_summary(cells: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Everything the plan checks from the design alone; reads no response."""
    designed = cells[~cells.is_control.to_numpy(bool)]
    control = cells[cells.is_control.to_numpy(bool)]
    out: dict[str, pd.DataFrame] = {}
    out["factor_ranges"] = pd.DataFrame(
        {
            "min": designed[list(FACTORS)].min(),
            "q1": designed[list(FACTORS)].quantile(0.25),
            "median": designed[list(FACTORS)].median(),
            "q3": designed[list(FACTORS)].quantile(0.75),
            "max": designed[list(FACTORS)].max(),
            "control": control[list(FACTORS)].iloc[0] if len(control) else np.nan,
        }
    ).rename_axis("factor").reset_index()
    out["correlations_linear"] = designed[list(FACTORS)].corr().rename_axis("factor").reset_index()
    out["correlations_log10"] = (
        np.log10(designed[list(FACTORS)]).corr().rename_axis("factor").reset_index()
    )
    out["plates"] = (
        cells.groupby("plate")
        .agg(cells=("condition", "size"), designed=("is_control", lambda s: int((~s).sum())),
             edge_fraction=("edge_fraction", "mean"))
        .reset_index()
    )
    for scale, key in (("linear", "models"), ("log10", "models_log10")):
        rows = []
        for plate in (True, False):
            fam = ModelFamily(cells, scale=scale, plate=plate)
            for model in MODEL_TERMS:
                X = fam.X(model)
                names = fam.names(model)
                h = (np.linalg.qr(X)[0] ** 2).sum(axis=1)
                vif = _vif(X, names) if len(names) > 1 else pd.Series(dtype=float)
                scaled = X / np.linalg.norm(X, axis=0)
                rows.append(dict(model=f"{model}+plate" if plate else model, n=fam.n,
                                 p=X.shape[1], rank=int(np.linalg.matrix_rank(X)),
                                 df_resid=fam.df_resid(model),
                                 max_vif=float(vif.max()) if len(vif) else np.nan,
                                 max_vif_term=str(vif.idxmax()) if len(vif) else "",
                                 max_leverage=float(h.max()),
                                 condition_number=float(np.linalg.cond(scaled))))
        out[key] = pd.DataFrame(rows)
    fam = ModelFamily(cells)
    X, names = fam.X("M3"), fam.names("M3")
    out["vif_M3_plate"] = _vif(X, names).rename_axis("term").rename("vif").reset_index()
    log_fam = ModelFamily(cells, scale="log10")
    out["vif_M3_plate_log10"] = (
        _vif(log_fam.X("M3"), names).rename_axis("term").rename("vif").reset_index()
    )
    h = (np.linalg.qr(X)[0] ** 2).sum(axis=1)
    out["leverage_M3_plate"] = cells[["condition", "plate", "is_control"]].assign(leverage=h)
    out["corners"] = corner_counts(cells)
    out["expected_se_ratios"] = expected_se_ratios(X, names)
    return out


def trigger_operating_characteristics(
    cells: pd.DataFrame, *, n_sim: int = 200, seed: int = SEED
) -> pd.DataFrame:
    """How often each fallback trigger fires on simulated responses over this design.

    Two scenarios, both synthetic: pure noise, and a quadratic surface with two
    interactions under normal errors. Reads no response; used only to judge, before any
    real response is fitted, whether a trigger reacts to the design rather than the data.
    """
    fam = ModelFamily(cells)
    signal = {
        "lin:Phosphate": 0.5, "lin:NH4": 0.3, "lin:Co": 0.1, "lin:Succinate": 0.4,
        "lin:Methanol": -0.3, "lin:PQQ": 0.2, "sq:Methanol": -0.3, "sq:Succinate": -0.2,
        "int:Phosphate:NH4": 0.2, "int:Succinate:Methanol": -0.2,
    }
    mean = sum(beta * term_values(fam.z, term) for term, beta in signal.items())
    scenarios = {"null": (np.zeros(fam.n), 1.0), "signal": (np.asarray(mean), 0.5)}
    int_idx = [i for i, n in enumerate(fam.names("M3")) if n.startswith("int:")]
    rng = np.random.default_rng(seed)
    rows = []
    for name, (mu, sd) in scenarios.items():
        for s in range(n_sim):
            y = mu + rng.normal(0, sd, fam.n)
            fit = fam.fit("M3", y)
            cooks = influence(fit).cooks_d.to_numpy()
            frac = variance_fractions(fam, y)
            table = loco(fam, y)
            change = max(
                float(np.abs(table[f"unique:{b}"] - frac[f"unique:{b}"]).max())
                for b in ("lin", "curv", "int")
            )
            base = fit.se[int_idx]
            for kind in ("HC3", "HC2"):
                fired = fallback_triggers(cooks, fit.robust_se(kind)[int_idx] / base, change)
                rows.append(dict(scenario=name, sim=s, se_kind=kind, **fired,
                                 max_loco_unique_change=change,
                                 n_cooks_over_1=int((cooks > COOKS_TRIGGER).sum())))
    sims = pd.DataFrame(rows)
    return (
        sims.groupby(["scenario", "se_kind"])
        .agg(n_sim=("sim", "size"),
             influential_cells=("influential_cells", "mean"),
             unstable_standard_errors=("unstable_standard_errors", "mean"),
             unstable_fractions=("unstable_fractions", "mean"),
             median_loco_unique_change=("max_loco_unique_change", "median"))
        .reset_index()
    )


# --- one endpoint end to end -------------------------------------------------------------------


@dataclass
class EndpointResult:
    """Every table the plan asks for, for one endpoint."""

    cells: pd.DataFrame
    coefficients: pd.DataFrame
    tests: pd.DataFrame
    global_tests: pd.DataFrame
    fractions: pd.DataFrame
    well_context: dict[str, float]
    cv_summary: pd.DataFrame
    cv_paired: dict[str, Any]
    cv_lambdas: np.ndarray
    sensitivity: pd.DataFrame
    sensitivity_tests: pd.DataFrame
    loco: pd.DataFrame
    loco_summary: pd.DataFrame
    influence: pd.DataFrame
    flags: pd.DataFrame
    lack_of_fit: dict[str, Any]
    reml: dict[str, Any]
    pairs: pd.DataFrame
    curvature: pd.DataFrame
    global_label: str
    triggers: dict[str, bool]
    fallback: str
    fallback_tables: dict[str, pd.DataFrame]
    corners: pd.DataFrame
    settings: dict[str, Any]
    notes: list[str] = field(default_factory=list)


def coefficient_table(
    fit: OLSFit, boots: Mapping[str, np.ndarray]
) -> pd.DataFrame:
    """Estimates with t, HC3 and wild-bootstrap intervals and the minimum detectable size."""
    tcrit = stats.t.ppf(0.975, fit.df_resid)
    hc3 = fit.robust_se("HC3")
    table = pd.DataFrame(
        {
            "term": fit.names,
            "estimate": fit.beta,
            "se": fit.se,
            "t": fit.beta / fit.se,
            "df": fit.df_resid,
            "p": 2 * stats.t.sf(np.abs(fit.beta / fit.se), fit.df_resid),
            "ci_low": fit.beta - tcrit * fit.se,
            "ci_high": fit.beta + tcrit * fit.se,
            "se_hc3": hc3,
            "ci_hc3_low": fit.beta - tcrit * hc3,
            "ci_hc3_high": fit.beta + tcrit * hc3,
            "se_hc2": fit.robust_se("HC2"),
        }
    )
    for scheme, draws in boots.items():
        low, high = np.percentile(draws, [2.5, 97.5], axis=0)
        table[f"boot_{scheme}_low"] = low
        table[f"boot_{scheme}_high"] = high
    sizes = [15 if t.startswith("int:") else 6 if t.startswith("sq:") else 1 for t in fit.names]
    table["mde_80"] = [
        mde_multiplier(fit.df_resid, k) * s if t.split(":")[0] in {"lin", "sq", "int"} else np.nan
        for t, k, s in zip(fit.names, sizes, fit.se)
    ]
    return table


def fraction_table(point: Mapping[str, Any], boots: Mapping[str, Mapping[str, Any]]) -> pd.DataFrame:
    rows = []
    for key, value in point.items():
        row: dict[str, Any] = {"quantity": key, "value": float(value)}
        for scheme, draws in boots.items():
            arr = np.asarray(draws[key], float)
            row[f"boot_{scheme}_low"], row[f"boot_{scheme}_high"] = np.percentile(arr, [2.5, 97.5])
            row[f"boot_{scheme}_bias"] = float(arr.mean() - value)
        rows.append(row)
    return pd.DataFrame(rows)


def _fit_rows(name: str, fam: ModelFamily, y: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    fit = fam.fit("M3", y)
    p = 2 * stats.t.sf(np.abs(fit.beta / fit.se), fit.df_resid)
    coefs = pd.DataFrame({"fit": name, "term": fit.names, "estimate": fit.beta, "se": fit.se,
                          "p": p, "df": fit.df_resid, "n_cells": fam.n})
    tests = term_tests(fam, y).assign(fit=name)
    return coefs, tests


def light_endpoint(wells: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Primary M3+P coefficients, tests and fractions only (for sensitivity responses)."""
    cells = build_cells(wells)
    fam = ModelFamily(cells)
    y = cells.y.to_numpy(float)
    fit = fam.fit("M3", y)
    return {
        "coefficients": coefficient_table(fit, {}),
        "tests": term_tests(fam, y),
        "fractions": fraction_table(variance_fractions(fam, y), {}),
    }


def analyse_endpoint(
    wells: pd.DataFrame,
    *,
    B: int = N_BOOT,
    cv_repeats: int = CV_REPEATS,
    seed: int = SEED,
    positions: bool = True,
    exclude_wells: np.ndarray | None = None,
    boot_scheme: str = "raw",
    trigger_se: str = "HC3",
    extrapolation_named: Sequence[str] = (),
) -> EndpointResult:
    """The whole pre-specified analysis of one endpoint's wells.

    ``boot_scheme`` names the wild-bootstrap residuals the decision rules read and
    ``trigger_se`` the robust standard error the fallback trigger compares; both schemes
    and both standard errors are always computed and reported. ``extrapolation_named``
    lists the pairs the plan names for the extrapolation qualifier.
    """
    notes: list[str] = []
    cells = build_cells(wells)
    fam = ModelFamily(cells)
    y = cells.y.to_numpy(float)
    fit = fam.fit("M3", y)
    tests = term_tests(fam, y)

    global_rows = []
    for family, reduced in (("H_int", "MQ"), ("H_curv", "M2")):
        boot = bootstrap_global_test(fam, y, reduced=reduced, B=B, seed=seed)
        classical = tests[tests.family == family].iloc[0]
        global_rows.append(dict(family=family, F=classical.F, df_num=classical.df_num,
                                df_den=classical.df_den, p=classical.p, p_boot=boot["p_boot"],
                                B=B, seed=seed))
    global_tests = pd.DataFrame(global_rows)

    boot_betas, boot_fracs = {}, {}
    for scheme in ("raw", "hc2"):
        boot_betas[scheme], boot_fracs[scheme] = bootstrap_unrestricted(
            fam, y, B=B, seed=seed, scheme=scheme
        )
    coefficients = coefficient_table(fit, boot_betas)
    fractions = fraction_table(variance_fractions(fam, y), boot_fracs)

    cv = cross_validate(fam, y, repeats=cv_repeats)
    summary = cv_summary(cv, cells)
    paired = cv_paired(cv, cells, B=B, seed=seed)

    # Sensitivity fits.
    designed = ~cells.is_control.to_numpy(bool)
    control_means = cells[~designed].set_index("plate").y
    fits: list[tuple[str, ModelFamily, np.ndarray]] = [
        ("no_plate", ModelFamily(cells, plate=False), y),
        ("control_referenced",
         ModelFamily(cells[designed], plate=False, constants=fam.constants),
         y[designed] - control_means.loc[cells.plate[designed]].to_numpy(float)),
        ("controls_excluded", fam.subset(designed), y[designed]),
        ("log10_factors", ModelFamily(cells, scale="log10"), y),
        ("normal_scores", fam, normal_scores(y)),
        ("cell_medians", fam, cells.y_median.to_numpy(float)),
    ]
    if (y > 0).all():
        fits.append(("log_response", fam, np.log(y)))
    else:
        notes.append(f"log_response skipped: {int((y <= 0).sum())} cell means are not positive")
    if positions:
        fits.append(("position_covariates", ModelFamily(cells, covariates=POSITION_COVARIATES), y))
    if exclude_wells is not None and exclude_wells.any():
        kept = build_cells(wells[~exclude_wells], balanced=False)
        dropped = sorted(set(cells.condition) - set(kept.condition))
        notes.append(f"fit_gate_excluded: {int(exclude_wells.sum())} wells removed; cells dropped: {dropped}")
        fits.append(("fit_gate_excluded", ModelFamily(kept, constants=fam.constants),
                      kept.y.to_numpy(float)))
    sens_coefs, sens_tests = [], []
    for name, f_fam, f_y in fits:
        c, t = _fit_rows(name, f_fam, f_y)
        sens_coefs.append(c)
        sens_tests.append(t)
    reml = reml_check(wells, cells, fam)
    notes.extend(reml_notes(reml))
    sens_coefs.append(pd.DataFrame({"fit": "reml", "term": fam.names("M3"), "estimate": reml["beta"],
                                    "se": reml["se"], "p": reml["p"], "df": np.nan,
                                    "n_cells": fam.n, "note": reml_row_note(reml)}))
    sensitivity = pd.concat(sens_coefs, ignore_index=True)
    sensitivity_tests = pd.concat(sens_tests, ignore_index=True)

    loco_table = loco(fam, y)
    full_fr = variance_fractions(fam, y)
    names = fam.names("M3")
    loco_rows = []
    for j, term in enumerate(names):
        col = loco_table[f"beta:{term}"]
        loco_rows.append(dict(term=term, estimate=fit.beta[j], loco_min=col.min(),
                              loco_max=col.max(),
                              sign_preserved=bool((np.sign(col) == np.sign(fit.beta[j])).all())))
    loco_summary = pd.DataFrame(loco_rows)
    loco_change = max(
        float(np.abs(loco_table[f"unique:{b}"] - full_fr[f"unique:{b}"]).max())
        for b in ("lin", "curv", "int")
    )

    infl = influence(fit)
    infl.insert(0, "condition", cells.condition)
    infl.insert(1, "plate", cells.plate)
    cooks_flag = 4 / (fit.X.shape[0] - fit.X.shape[1])
    flags = infl[(infl.cooks_d > cooks_flag) | (infl.studentized.abs() > STUDENTIZED_FLAG)
                 | (infl.leverage > LEVERAGE_FLAG)].assign(
        cooks_flag=lambda d: d.cooks_d > cooks_flag,
        studentized_flag=lambda d: d.studentized.abs() > STUDENTIZED_FLAG,
        leverage_flag=lambda d: d.leverage > LEVERAGE_FLAG,
    )

    corners = extrapolation_flags(cells, extrapolation_named).set_index("term")
    by_fit = sensitivity.set_index(["fit", "term"])
    scale_fit = "log_response" if "log_response" in set(sensitivity.fit) else "normal_scores"
    loco_ok = loco_summary.set_index("term").sign_preserved
    coef = coefficients.set_index("term")
    test_rows = tests.set_index(["family", "term"])

    def evidence(term: str, family: str, gate: bool) -> TermEvidence:
        row = test_rows.loc[(family, term)]
        alt_resp = by_fit.loc[(scale_fit, term)]
        alt_fac = by_fit.loc[("log10_factors", term)]
        return TermEvidence(
            term=term,
            estimate=float(coef.loc[term, "estimate"]),
            p=float(row.p),
            p_holm=float(row.p_holm),
            q_bh=float(row.q_bh),
            boot_low=float(coef.loc[term, f"boot_{boot_scheme}_low"]),
            boot_high=float(coef.loc[term, f"boot_{boot_scheme}_high"]),
            gate_passed=gate,
            sensitivity={f: float(by_fit.loc[(f, term), "estimate"]) for f in SIGN_FITS},
            loco_signs_preserved=bool(loco_ok.loc[term]),
            response_scale=(float(alt_resp.estimate), float(alt_resp.p)),
            factor_scale=(float(alt_fac.estimate), float(alt_fac.p)),
            extrapolation_limited=bool(corners.loc[term, "extrapolation_limited"])
            if term in corners.index else False,
        )

    p_int = float(global_tests.set_index("family").loc["H_int", "p"])
    p_curv = float(global_tests.set_index("family").loc["H_curv", "p"])
    pair_rows = []
    for term in INT:
        ev = evidence(term, "H_ab", p_int < ALPHA)
        pair_rows.append({**classify_term(ev), "estimate": ev.estimate, "p": ev.p,
                          "p_holm": ev.p_holm, "q_bh": ev.q_bh,
                          "mde_80": float(coef.loc[term, "mde_80"])})
    curv_rows = []
    for term in SQ:
        ev = evidence(term, "H_aa", p_curv < ALPHA)
        curv_rows.append({**classify_term(ev, evidence_label="curvature_evidence_exploratory"),
                          "estimate": ev.estimate, "p": ev.p, "p_holm": ev.p_holm,
                          "q_bh": ev.q_bh, "mde_80": float(coef.loc[term, "mde_80"])})
    label = global_non_additivity(p_int, paired["ci_low"])

    int_idx = [i for i, n in enumerate(names) if n.startswith("int:")]
    ratio = fit.robust_se(trigger_se)[int_idx] / fit.se[int_idx]
    triggers = fallback_triggers(infl.cooks_d.to_numpy(), ratio, loco_change)
    mq_fit = fam.fit("MQ", y)
    choice = choose_fallback(triggers, mq_cooks=influence(mq_fit).cooks_d.to_numpy())
    fallback_tables: dict[str, pd.DataFrame] = {}
    if choice == "F1":
        fallback_tables["F1_MQ_plate_coefficients"] = coefficient_table(mq_fit, {})
    elif choice == "F2":
        ref_fam = ModelFamily(cells[designed], plate=False, constants=fam.constants)
        ref_y = y[designed] - control_means.loc[cells.plate[designed]].to_numpy(float)
        m1 = ref_fam.fit("M1", ref_y)
        full = ref_fam.fit("M3", ref_y)
        f, p = nested_f(ref_fam.rss("M1", ref_y), full.rss, 21, full.ms_res, full.df_resid)
        fallback_tables["F2_M1_coefficients"] = coefficient_table(m1, {})
        fallback_tables["F2_omnibus"] = pd.DataFrame([dict(test="curvature+interactions",
                                                           df_num=21, df_den=full.df_resid,
                                                           F=f, p=p)])
    return EndpointResult(
        cells=cells, coefficients=coefficients, tests=tests, global_tests=global_tests,
        fractions=fractions, well_context=well_context(wells), cv_summary=summary,
        cv_paired=paired, cv_lambdas=cv.ridge_lambda, sensitivity=sensitivity,
        sensitivity_tests=sensitivity_tests, loco=loco_table, loco_summary=loco_summary,
        influence=infl, flags=flags, lack_of_fit=lack_of_fit(cells, fit), reml=reml,
        pairs=pd.DataFrame(pair_rows), curvature=pd.DataFrame(curv_rows), global_label=label,
        triggers=triggers, fallback=choice, fallback_tables=fallback_tables,
        corners=corners.reset_index(),
        settings=dict(B=B, seed=seed, cv_repeats=cv_repeats, cv_folds=CV_FOLDS,
                      cv_inner_folds=CV_INNER_FOLDS, ridge_grid=list(RIDGE_GRID),
                      boot_scheme_for_rules=boot_scheme, trigger_se=trigger_se,
                      response_scale_fit=scale_fit, max_loco_unique_change=loco_change,
                      cooks_flag_threshold=cooks_flag),
        notes=notes,
    )


def synthetic_wells(
    wells: pd.DataFrame,
    coef: Mapping[str, float],
    *,
    seed: int,
    cell_sd: float = 0.15,
    well_sd: float = 0.05,
    plate_shift: float = 0.05,
) -> pd.DataFrame:
    """Replace ``y`` with a known polynomial surface plus cell and well noise (canary)."""
    placeholder = wells.assign(y=0.0)
    cells = build_cells(placeholder)
    z = factor_scores(cells)
    mu = sum(beta * term_values(z, term) for term, beta in coef.items())
    rng = np.random.default_rng(seed)
    cell_y = np.asarray(mu) + plate_shift * cells.plate.to_numpy(float)
    cell_y = cell_y + rng.normal(0, cell_sd, len(cells))
    lookup = pd.Series(cell_y, index=pd.MultiIndex.from_frame(cells[["condition", "plate"]]))
    key = pd.MultiIndex.from_frame(wells[["condition", "plate"]])
    out = wells.copy()
    out["y"] = lookup.loc[key].to_numpy() + rng.normal(0, well_sd, len(wells))
    return out


# --- post hoc review supplements (after unblinding) -----------------------------------------
#
# Requested by the independent review of 2026-10-07. They qualify the pre-specified results
# and never replace them: nothing below feeds a decision rule, label or trigger.

ORIGINS: tuple[str, ...] = ("design_mean", "design_median", "range_midpoint", "control")


def robust_holm(coefficients: pd.DataFrame, terms: Sequence[str] = INT) -> pd.DataFrame:
    """Two-sided t p-values with Holm over ``terms`` for classical, HC2 and HC3 errors."""
    c = coefficients.set_index("term").loc[list(terms)]
    estimate = c.estimate.to_numpy(float)
    df = c.df.to_numpy(float)
    out = pd.DataFrame({"term": list(terms), "estimate": estimate})
    for label, column in (("classical", "se"), ("hc2", "se_hc2"), ("hc3", "se_hc3")):
        se = c[column].to_numpy(float)
        p = 2 * stats.t.sf(np.abs(estimate / se), df)
        out[f"se_ratio_{label}"] = se / c.se.to_numpy(float)
        out[f"p_{label}"] = p
        out[f"p_holm_{label}"] = holm(p)
    return out


def trigger_counterfactual(coefficients: pd.DataFrame) -> dict[str, Any]:
    """The standard-error trigger as frozen (HC3) and as amended (HC2), on real estimates."""
    c = coefficients.set_index("term").loc[list(INT)]
    out: dict[str, Any] = {}
    for kind, column in (("HC3", "se_hc3"), ("HC2", "se_hc2")):
        ratio = c[column] / c.se
        over = ratio.index[np.abs(ratio - 1) > SE_RATIO_TRIGGER]
        out[kind] = dict(terms_over_threshold=int(len(over)),
                         fires=bool(len(over) > SE_RATIO_TRIGGER_COUNT), terms=sorted(over))
    return out


def basic_intervals(fractions: pd.DataFrame, scheme: str = "hc2") -> pd.DataFrame:
    """Basic bootstrap limits 2*value - q from the tabulated percentile limits."""
    low, high, bias = f"boot_{scheme}_low", f"boot_{scheme}_high", f"boot_{scheme}_bias"
    out = fractions[["quantity", "value", low, high, bias]].copy()
    out["basic_low"] = 2 * out.value - out[high]
    out["basic_high"] = 2 * out.value - out[low]
    out["percentile_excludes_estimate"] = (out.value < out[low]) | (out.value > out[high])
    return out


def origin_constants(cells: pd.DataFrame, origin: str) -> pd.DataFrame:
    """The primary coding's SDs with another centre (design mean is the primary centre)."""
    base = standardization(cells)
    designed = cells[~cells.is_control.to_numpy(bool)][list(FACTORS)].astype(float)
    if origin == "design_mean":
        return base
    if origin == "design_median":
        centre = designed.median()
    elif origin == "range_midpoint":
        centre = (designed.min() + designed.max()) / 2
    elif origin == "control":
        centre = cells[cells.is_control.to_numpy(bool)][list(FACTORS)].astype(float).iloc[0]
    else:
        raise ValueError(f"Unknown coding origin {origin!r}")
    out = base.copy()
    out.loc["centre"] = centre.to_numpy(float)
    return out


def origin_sensitivity(cells: pd.DataFrame, y: np.ndarray) -> pd.DataFrame:
    """Every variance fraction under four coding origins, flagging those that move.

    Fractions that respect marginality (sequential blocks, unique curvature and interaction
    blocks, a factor's 7-df set) are invariant to the origin; dropping linear terms while
    their squares and products stay (the unique linear block, single linear terms, and the
    overlap built from them) is not.
    """
    rows = []
    for origin in ORIGINS:
        fam = ModelFamily(cells, constants=origin_constants(cells, origin))
        for key, value in variance_fractions(fam, np.asarray(y, float)).items():
            rows.append(dict(origin=origin, quantity=key, value=float(value)))
    table = pd.DataFrame(rows).pivot(index="quantity", columns="origin", values="value")
    table = table[list(ORIGINS)]
    spread = table.max(axis=1) - table.min(axis=1)
    scale = table.abs().max(axis=1).clip(lower=1e-12)
    table["range"] = spread
    table["origin_dependent"] = spread > 1e-8 * scale
    return table.reset_index()


def paired_differences(cv: CVResult, cells: pd.DataFrame, a: str = "MQ", b: str = "M3") -> pd.DataFrame:
    """Per-condition d_i = SE_a - SE_b averaged over repeats (as in ``cv_paired``)."""
    designed = ~cells.is_control.to_numpy(bool)
    y = cv.observed[designed]
    d_rep = (cv.predictions[a][:, designed] - y) ** 2 - (cv.predictions[b][:, designed] - y) ** 2
    return pd.DataFrame({"condition": cells.condition[designed].to_numpy(), "d": d_rep.mean(axis=0)})


def paired_fragility(
    d: pd.DataFrame, *, B: int = N_BOOT, seed: int = SEED, top: int = 3
) -> pd.DataFrame:
    """The paired-d bootstrap interval with each of the largest contributors left out."""
    rows = []
    total = float(d.d.sum())
    for dropped in [None, *d.sort_values("d", ascending=False).condition.head(top)]:
        sub = d if dropped is None else d[d.condition != dropped]
        values = sub.d.to_numpy(float)
        rng = np.random.default_rng(seed)
        boots = values[rng.integers(0, len(values), size=(B, len(values)))].mean(axis=1)
        low, high = np.percentile(boots, [2.5, 97.5])
        share = np.nan if dropped is None else float(d.set_index("condition").d[dropped] / total)
        rows.append(dict(left_out=dropped or "none", mean_d=float(values.mean()), ci_low=float(low),
                         ci_high=float(high), share_of_total_d=share))
    return pd.DataFrame(rows)
