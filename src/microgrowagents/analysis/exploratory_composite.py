"""Composite-variable follow-up to the exploratory ANOVA (post hoc, hypothesis-generating).

Implements the pre-specified plan ``provenance/exploratory/anova_composite_followup_v1.yaml``
(issue #1227). The question is whether shared composites of the medium reproduce the
non-additivity the parent analysis found in E1, instead of factor-specific two-factor
interactions. The composites are osmolarity, carbon to nitrogen, and nitrogen to phosphate.
The parent's unit (cell means), coding, plate fixed effect, inputs, seeds and folds are reused
from :mod:`microgrowagents.analysis.exploratory_anova`. File access, provenance gates and
plotting live in ``scripts/run_exploratory_composite.py``.
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from microgrowagents.analysis import exploratory_anova as ea

PLAN_RELPATH = "provenance/exploratory/anova_composite_followup_v1.yaml"
PLAN_SHA256 = "229ef7772f5cc30d349cc1bb1046fc65160e2e7d60c509350abecffd9cefe413"
COMPOSITE_TERMS: dict[str, tuple[str, ...]] = {
    "C1": ("comp:S2",),
    "C2": ("comp:logCN", "comp:logCN2"),
    "C3": ("comp:logNP", "comp:logNP2"),
}
ALL_TERMS: tuple[str, ...] = COMPOSITE_TERMS["C1"] + COMPOSITE_TERMS["C2"] + COMPOSITE_TERMS["C3"]
COMPOSITE_MODELS: dict[str, tuple[str, ...]] = {
    "MQ": (),
    "MQ_C1": COMPOSITE_TERMS["C1"],
    "MQ_C2": COMPOSITE_TERMS["C2"],
    "MQ_C3": COMPOSITE_TERMS["C3"],
    "MQ_C123": ALL_TERMS,
}
TESTED: tuple[str, ...] = ("MQ_C1", "MQ_C2", "MQ_C3", "MQ_C123")
CV_MODELS: tuple[str, ...] = ("P0", "MQ", *TESTED, "M3")
LABELS: tuple[str, ...] = (
    "accounts_for_non_additivity_exploratory",
    "partial",
    "not_supported",
)
CAPTURED_SHARE_RULE = 0.5
OUTLIER = "MPOB_009"
#: Below this fraction of the response's total sum of squares the interaction sum of squares
#: is treated as zero and the captured share is undefined (NaN).
SHARE_DENOMINATOR_TOLERANCE = 1e-12


# --- composites ----------------------------------------------------------------------------

#: (methanol, succinate) weights in the C2 numerator: the plan's molecule ratio.
MOLECULE_CARBON: tuple[float, float] = (1.0, 1.0)
#: Carbon atoms per molecule (methanol 1, succinate 4): the elemental C:N ratio, a post hoc
#: sensitivity only. A common factor on both weights shifts log10 C:N by a constant, which
#: the z-scoring removes, so only the ratio of the weights matters.
ELEMENTAL_CARBON: tuple[float, float] = (1.0, 4.0)


def composite_bases(
    cells: pd.DataFrame, *, carbon_weights: tuple[float, float] = MOLECULE_CARBON
) -> pd.DataFrame:
    """Osmolarity S (mM), log10 carbon-to-nitrogen and log10 nitrogen-to-phosphate per cell.

    ``carbon_weights`` weight methanol and succinate in the carbon-to-nitrogen numerator;
    the default is the plan's molecule ratio (Methanol + Succinate) / NH4.
    """
    s = 3 * cells.Phosphate + 3 * cells.NH4 + 3 * cells.Succinate + cells.Methanol
    w_methanol, w_succinate = carbon_weights
    cn = (w_methanol * cells.Methanol + w_succinate * cells.Succinate) / cells.NH4
    n_p = cells.NH4 / cells.Phosphate
    if (cn <= 0).any() or (n_p <= 0).any():
        raise ValueError("Composite ratios need strictly positive factor levels")
    if not (np.isfinite(s).all() and np.isfinite(cn).all() and np.isfinite(n_p).all()):
        raise ValueError("Composite bases must be finite (a zero NH4 or Phosphate level?)")
    return pd.DataFrame(
        {"S": s, "logCN": np.log10(cn), "logNP": np.log10(n_p)}, index=cells.index
    ).astype(float)


def composite_constants(
    cells: pd.DataFrame, *, carbon_weights: tuple[float, float] = MOLECULE_CARBON
) -> pd.DataFrame:
    """Centre and SD (ddof=1) of each base quantity over the designed conditions only."""
    bases = composite_bases(cells, carbon_weights=carbon_weights)[~cells.is_control.to_numpy(bool)]
    return pd.DataFrame({"centre": bases.mean(), "spread": bases.std(ddof=1)}).T


def with_composites(
    cells: pd.DataFrame, constants: pd.DataFrame | None = None, *,
    carbon_weights: tuple[float, float] = MOLECULE_CARBON,
) -> pd.DataFrame:
    """Cells plus the composite term columns: z-scored bases, squares not re-centred."""
    ref = composite_constants(cells, carbon_weights=carbon_weights) if constants is None else constants
    z = (composite_bases(cells, carbon_weights=carbon_weights) - ref.loc["centre"]) / ref.loc["spread"]
    out = cells.copy()
    out["comp:S2"] = z.S**2
    out["comp:logCN"] = z.logCN
    out["comp:logCN2"] = z.logCN**2
    out["comp:logNP"] = z.logNP
    out["comp:logNP2"] = z.logNP**2
    return out


@dataclass
class CompositeDesigns:
    """Every model of the plan for one set of cells, with the parent's coding."""

    cells: pd.DataFrame
    factor_constants: pd.DataFrame
    composite_constants: pd.DataFrame
    families: dict[str, ea.ModelFamily]

    def _family(self, model: str) -> tuple[ea.ModelFamily, str]:
        if model in COMPOSITE_MODELS:
            return self.families[model], "MQ"
        if model in ("M3", "P0"):
            return self.families["M3"], model
        raise ValueError(f"Unknown model {model!r}")

    def X(self, model: str) -> np.ndarray:
        fam, inner = self._family(model)
        return fam.X(inner)

    def names(self, model: str) -> tuple[str, ...]:
        fam, inner = self._family(model)
        return fam.names(inner)

    def p(self, model: str) -> int:
        return self.X(model).shape[1]

    def rss(self, model: str, Y: np.ndarray) -> Any:
        fam, inner = self._family(model)
        return fam.rss(inner, Y)

    def fit(self, model: str, y: np.ndarray) -> ea.OLSFit:
        return ea.ols(self.X(model), np.asarray(y, float), self.names(model))

    @property
    def n(self) -> int:
        return len(self.cells)


def designs(
    cells: pd.DataFrame,
    *,
    factor_constants: pd.DataFrame | None = None,
    comp_constants: pd.DataFrame | None = None,
    carbon_weights: tuple[float, float] = MOLECULE_CARBON,
) -> CompositeDesigns:
    """Build the plan's models; pass the full design's constants when cells is a subset.

    ``carbon_weights`` other than the default give a post hoc variant of C2 (never a label).
    """
    k_f = ea.standardization(cells) if factor_constants is None else factor_constants
    k_c = (composite_constants(cells, carbon_weights=carbon_weights) if comp_constants is None
           else comp_constants)
    with_comp = with_composites(cells, k_c, carbon_weights=carbon_weights).reset_index(drop=True)
    families = {
        name: ea.ModelFamily(with_comp, covariates=terms, constants=k_f)
        for name, terms in COMPOSITE_MODELS.items()
    }
    families["M3"] = ea.ModelFamily(with_comp, constants=k_f)
    return CompositeDesigns(with_comp, k_f, k_c, families)


# --- tests ----------------------------------------------------------------------------------


def _information(rss: float, n: int, p: int) -> tuple[float, float]:
    loglik_core = n * np.log(rss / n)
    return float(loglik_core + 2 * (p + 1)), float(loglik_core + (p + 1) * np.log(n))


def captured_share(rss_mq: float, rss_x: float, rss_m3: float, *, scale: float | None = None) -> float:
    """(RSS(MQ) - RSS(x)) / (RSS(MQ) - RSS(M3)), or NaN when the denominator is ~zero.

    ``scale`` (default RSS(MQ)) sets what counts as zero: a denominator at or below
    ``SHARE_DENOMINATOR_TOLERANCE * scale`` leaves the share undefined.
    """
    den = rss_mq - rss_m3
    ref = rss_mq if scale is None else scale
    if not den > SHARE_DENOMINATOR_TOLERANCE * max(ref, 0.0):
        return float("nan")
    return float((rss_mq - rss_x) / den)


def composite_tests(d: CompositeDesigns, y: np.ndarray) -> pd.DataFrame:
    """Each composite model against MQ, its share of the interaction SS, AIC and BIC."""
    y = np.asarray(y, float)
    rss_mq, rss_m3 = d.rss("MQ", y), d.rss("M3", y)
    tss = float(((y - y.mean()) ** 2).sum())
    rows = []
    for model in TESTED:
        rss = d.rss(model, y)
        df_den = d.n - d.p(model)
        df_num = d.p(model) - d.p("MQ")
        f, p = ea.nested_f(rss_mq, rss, df_num, rss / df_den, df_den)
        aic, bic = _information(rss, d.n, d.p(model))
        rows.append(dict(model=model, df_num=df_num, df_den=df_den, F=f, p=p,
                         captured_share=captured_share(rss_mq, rss, rss_m3, scale=tss),
                         aic=aic, bic=bic))
    out = pd.DataFrame(rows)
    out["p_holm"] = ea.holm(out.p)
    return out


def reference_information(d: CompositeDesigns, y: np.ndarray) -> pd.DataFrame:
    """AIC and BIC of MQ and M3 for the non-nested comparisons (reported only)."""
    rows = []
    for model in ("MQ", "M3"):
        aic, bic = _information(d.rss(model, y), d.n, d.p(model))
        rows.append(dict(model=model, p=d.p(model), aic=aic, bic=bic))
    return pd.DataFrame(rows)


def residual_beyond_c1(d: CompositeDesigns, y: np.ndarray) -> dict[str, float]:
    """M3 against MQ_C1 (C1 is nested in M3): the non-additivity left after the composite."""
    y = np.asarray(y, float)
    rss_m3 = d.rss("M3", y)
    df_den = d.n - d.p("M3")
    df_num = d.p("M3") - d.p("MQ_C1")
    f, p = ea.nested_f(d.rss("MQ_C1", y), rss_m3, df_num, rss_m3 / df_den, df_den)
    return dict(df_num=df_num, df_den=df_den, F=f, p=p)


def robust_wald(d: CompositeDesigns, y: np.ndarray, model: str) -> dict[str, Any]:
    """HC2 Wald test of a model's composite terms, scaled as an F with (q, df_resid)."""
    fit = d.fit(model, y)
    idx = [i for i, name in enumerate(fit.names) if name.startswith("cov:comp:")]
    weights = fit.resid**2 / (1 - fit.leverage)
    a = fit.xtx_inv @ fit.X.T
    cov = (a * weights) @ a.T
    beta = fit.beta[idx]
    q = len(idx)
    f = float(beta @ np.linalg.solve(cov[np.ix_(idx, idx)], beta) / q)
    return dict(model=model, df_num=q, df_den=fit.df_resid, F=f,
                p=float(stats.f.sf(f, q, fit.df_resid)))


def composite_coefficients(d: CompositeDesigns, y: np.ndarray) -> pd.DataFrame:
    """Composite-term estimates with t and HC2 intervals in every composite model."""
    rows = []
    for model in TESTED:
        fit = d.fit(model, y)
        hc2 = fit.robust_se("HC2")
        tcrit = stats.t.ppf(0.975, fit.df_resid)
        for j, name in enumerate(fit.names):
            if name.startswith("cov:comp:"):
                rows.append(dict(model=model, term=name[4:], estimate=fit.beta[j], se=fit.se[j],
                                 ci_low=fit.beta[j] - tcrit * fit.se[j],
                                 ci_high=fit.beta[j] + tcrit * fit.se[j], se_hc2=hc2[j],
                                 ci_hc2_low=fit.beta[j] - tcrit * hc2[j],
                                 ci_hc2_high=fit.beta[j] + tcrit * hc2[j], df=fit.df_resid))
    return pd.DataFrame(rows)


# --- cross-validation -----------------------------------------------------------------------


def cross_validate(
    d: CompositeDesigns, y: np.ndarray, *, repeats: int = ea.CV_REPEATS,
    n_folds: int = ea.CV_FOLDS, seed_base: int = ea.SEED,
) -> ea.CVResult:
    """The parent's grouped CV (same folds and seeds) over the plan's models."""
    y = np.asarray(y, float)
    preds = {m: np.full((repeats, d.n), np.nan) for m in CV_MODELS}
    for r in range(repeats):
        folds = ea.cv_folds(d.cells, n_folds, seed_base + r)
        for k in range(n_folds):
            test = folds == k
            train = ~test
            for model in CV_MODELS:
                X = d.X(model)
                beta = np.linalg.lstsq(X[train], y[train], rcond=None)[0]
                preds[model][r, test] = X[test] @ beta
    return ea.CVResult(preds, y.copy(), np.empty((0, 0)), tuple(seed_base + r for r in range(repeats)))


def cv_table(cv: ea.CVResult, cells: pd.DataFrame) -> pd.DataFrame:
    """Out-of-fold RMSE and Q2 (against plate only) per model, over repeats."""
    designed = ~cells.is_control.to_numpy(bool)
    y = cv.observed[designed]
    base = ((cv.predictions["P0"][:, designed] - y) ** 2).sum(axis=1)
    rows = []
    for model in CV_MODELS:
        se = (cv.predictions[model][:, designed] - y) ** 2
        rmse = np.sqrt(se.mean(axis=1))
        q2 = 1 - se.sum(axis=1) / base
        rows.append(dict(model=model, rmse_mean=rmse.mean(), rmse_min=rmse.min(),
                         rmse_max=rmse.max(), q2_mean=q2.mean(), q2_min=q2.min(), q2_max=q2.max()))
    return pd.DataFrame(rows)


# --- labels and the whole endpoint ------------------------------------------------------------


def label(row: Mapping[str, Any], *, cv_ci_low: float, survives_outlier: bool | None) -> str:
    """The plan's decision rule; ``survives_outlier=None`` where the sensitivity does not apply."""
    if not row["p_holm"] < ea.ALPHA:
        return "not_supported"
    ok = (
        row["captured_share"] >= CAPTURED_SHARE_RULE
        and cv_ci_low <= 0
        and survives_outlier is not False
    )
    return "accounts_for_non_additivity_exploratory" if ok else "partial"


@dataclass
class CompositeResult:
    """Everything the plan asks for, for one endpoint."""

    cells: pd.DataFrame
    tests: pd.DataFrame
    residual_c1: dict[str, float]
    robust: pd.DataFrame
    coefficients: pd.DataFrame
    information: pd.DataFrame
    cv: pd.DataFrame
    paired: pd.DataFrame
    sensitivity: pd.DataFrame
    labels: pd.DataFrame
    notes: list[str] = field(default_factory=list)


def _sensitivity_tests(name: str, cells: pd.DataFrame, d: CompositeDesigns) -> pd.DataFrame:
    sub = designs(cells, factor_constants=d.factor_constants, comp_constants=d.composite_constants)
    return composite_tests(sub, sub.cells.y.to_numpy(float)).assign(fit=name, n_cells=sub.n)


def analyse(
    wells: pd.DataFrame,
    *,
    B: int = ea.N_BOOT,
    cv_repeats: int = ea.CV_REPEATS,
    seed: int = ea.SEED,
    outlier: str | None = OUTLIER,
    exclude_wells: np.ndarray | None = None,
) -> CompositeResult:
    """The whole pre-specified follow-up for one endpoint's wells.

    ``outlier`` names the condition whose exclusion the decision rule checks, or None
    where the plan runs no such sensitivity (round 1).
    """
    notes: list[str] = []
    cells = ea.build_cells(wells)
    d = designs(cells)
    y = cells.y.to_numpy(float)
    tests = composite_tests(d, y)
    cv = cross_validate(d, y, repeats=cv_repeats)
    paired_rows = []
    for model in TESTED:
        for ref in ("M3", "MQ"):
            paired_rows.append(ea.cv_paired(cv, cells, B=B, seed=seed, a=model, b=ref))
    paired = pd.DataFrame(paired_rows)
    sens = []
    survives: dict[str, bool | None] = {m: None for m in TESTED}
    if outlier is not None:
        if outlier not in set(cells.condition):
            raise ValueError(f"Outlier condition {outlier} is not in these cells")
        kept = cells[cells.condition != outlier]
        table = _sensitivity_tests(f"{outlier}_excluded", kept, d)
        sens.append(table)
        survives = {row.model: bool(row.p < ea.ALPHA) for row in table.itertuples()}
    else:
        notes.append("outlier sensitivity not applicable; the decision rule omits it here")
    if exclude_wells is not None and exclude_wells.any():
        kept_cells = ea.build_cells(wells[~exclude_wells], balanced=False)
        sens.append(_sensitivity_tests("fit_gate_excluded", kept_cells, d))
    robust = pd.DataFrame([robust_wald(d, y, m) for m in TESTED])
    robust["p_holm"] = ea.holm(robust.p)
    rows = []
    by_pair = paired.set_index("comparison")
    for row in tests.to_dict("records"):
        ci_low = float(by_pair.loc[f"{row['model']} minus M3", "ci_low"])
        rows.append(dict(model=row["model"], label=label(row, cv_ci_low=ci_low,
                                                         survives_outlier=survives[row["model"]]),
                         p_holm=row["p_holm"], captured_share=row["captured_share"],
                         cv_d_vs_m3_ci_low=ci_low, survives_outlier=survives[row["model"]]))
    return CompositeResult(
        cells=d.cells, tests=tests, residual_c1=residual_beyond_c1(d, y), robust=robust,
        coefficients=composite_coefficients(d, y),
        information=pd.concat([reference_information(d, y),
                               tests[["model", "aic", "bic"]].assign(p=[d.p(m) for m in TESTED])],
                              ignore_index=True),
        cv=cv_table(cv, cells), paired=paired,
        sensitivity=pd.concat(sens, ignore_index=True) if sens else pd.DataFrame(),
        labels=pd.DataFrame(rows), notes=notes,
    )


# --- design-only ----------------------------------------------------------------------------


def design_only(cells: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Rank, VIF of composite terms, and how far each composite reaches beyond the span."""
    d = designs(cells)
    models = pd.DataFrame(
        [dict(model=m, p=d.p(m), rank=int(np.linalg.matrix_rank(d.X(m))), df_resid=d.n - d.p(m))
         for m in ("MQ", *TESTED, "M3")]
    )
    vif_rows = []
    for model in TESTED:
        names = d.names(model)
        vif = ea._vif(d.X(model), names)
        for term in names:
            if term.startswith("cov:comp:"):
                vif_rows.append(dict(model=model, term=term[4:], vif=float(vif[term]),
                                     over_10=bool(vif[term] > 10)))
    span_rows = []
    for term in ALL_TERMS:
        col = d.cells[term].to_numpy(float)
        tss = float(((col - col.mean()) ** 2).sum())
        r2 = {}
        for ref in ("MQ", "M3"):
            X = d.X(ref)
            resid = col - X @ np.linalg.lstsq(X, col, rcond=None)[0]
            r2[ref] = 1 - float(resid @ resid) / tss
        span_rows.append(dict(term=term, r2_on_MQ=r2["MQ"], r2_on_M3=r2["M3"]))
    return {"models": models, "vif": pd.DataFrame(vif_rows), "span": pd.DataFrame(span_rows)}


def synthetic_wells(
    wells: pd.DataFrame, *, seed: int, effect: Mapping[str, float] | None = None
) -> pd.DataFrame:
    """Replace ``y`` with an additive surface plus a planted carbon-to-nitrogen composite."""
    placeholder = ea.build_cells(wells.assign(y=0.0))
    comp = with_composites(placeholder)
    z = ea.factor_scores(placeholder)
    coef = effect or {"comp:logCN": 0.5, "comp:logCN2": -0.35}
    mu = 0.4 * z.Phosphate - 0.3 * z.Methanol - 0.2 * z.Methanol**2
    for term, beta in coef.items():
        mu = mu + beta * comp[term]
    rng = np.random.default_rng(seed)
    cell_y = np.asarray(mu, float) + 0.05 * placeholder.plate.to_numpy(float)
    cell_y = cell_y + rng.normal(0, 0.12, len(placeholder))
    lookup = pd.Series(cell_y, index=pd.MultiIndex.from_frame(placeholder[["condition", "plate"]]))
    out = wells.copy()
    out["y"] = lookup.loc[pd.MultiIndex.from_frame(wells[["condition", "plate"]])].to_numpy()
    out["y"] = out["y"] + rng.normal(0, 0.05, len(wells))
    return out


# --- post hoc review supplement (after unblinding) ----------------------------------------
#
# Not in the plan: a baseline for the captured share. It asks how much of the interaction sum
# of squares random composite sets of the same structural form reproduce on the same design
# and response. It qualifies, and never changes, a pre-specified label.

#: Weights of the osmolarity form, permuted over a random four-factor subset.
_OSMOLARITY_WEIGHTS = (3.0, 3.0, 3.0, 1.0)


#: The four factors of the design constraint (osmolarity and carbon-to-nitrogen ratio).
CONSTRAINT_FACTORS: tuple[str, ...] = ("Phosphate", "NH4", "Succinate", "Methanol")


#: Relative residual below which a random set's columns count as lying in the span of MQ + C123.
SAME_SPAN_TOLERANCE = 1e-8


def random_composite_baseline(
    cells: pd.DataFrame, y: np.ndarray, *, n_sets: int = 2000, seed: int = ea.SEED,
    factors: tuple[str, ...] = ea.FACTORS, flag_same_span: bool = False,
) -> pd.DataFrame:
    """Captured share of random five-term composite sets shaped like C1 + C2 + C3.

    Each set has the square of a weighted sum over four random factors, then the log ratio
    of a random two-factor sum to a third factor and its square, then the log ratio of two
    random factors and its square. Every base is z-scored over the designed conditions.
    ``factors`` restricts the draws (all six by default, which reproduces the recorded run;
    :data:`CONSTRAINT_FACTORS` gives the restricted post hoc variant). ``flag_same_span``
    adds ``same_span_as_C123``: True for a draw whose columns, with MQ, span the same space
    as MQ + C123 (a copy of the real set, up to sign); the default output is unchanged.
    """
    if len(factors) < 4 or len(set(factors)) != len(factors) or not set(factors) <= set(ea.FACTORS):
        raise ValueError("The baseline needs at least four distinct design factors")
    y = np.asarray(y, float)
    tss = float(((y - y.mean()) ** 2).sum())
    base = cells.reset_index(drop=True)
    fam = ea.ModelFamily(base)
    rss_mq, rss_m3 = fam.rss("MQ", y), fam.rss("M3", y)
    designed = ~base.is_control.to_numpy(bool)
    x = base[list(factors)].to_numpy(float)
    m = len(factors)
    q_real = None
    if flag_same_span:
        real = with_composites(base)[list(ALL_TERMS)].to_numpy(float)
        q_real = _projector_q(np.hstack([fam.X("MQ"), real]))

    def z(v: np.ndarray) -> np.ndarray:
        return np.asarray((v - v[designed].mean()) / v[designed].std(ddof=1))

    rng = np.random.default_rng(seed)
    rows = []
    for k in range(n_sets):
        subset = rng.choice(m, 4, replace=False)
        weights = rng.permutation(_OSMOLARITY_WEIGHTS)
        a, b, c = rng.choice(m, 3, replace=False)
        d_, e = rng.choice(m, 2, replace=False)
        s = z(x[:, subset] @ weights)
        r1 = z(np.log10((x[:, a] + x[:, b]) / x[:, c]))
        r2 = z(np.log10(x[:, d_] / x[:, e]))
        X = np.hstack([fam.X("MQ"), np.column_stack([s**2, r1, r1**2, r2, r2**2])])
        if np.linalg.matrix_rank(X) < X.shape[1]:
            continue
        q = np.linalg.qr(X)[0]
        resid = y - q @ (q.T @ y)
        row: dict[str, Any] = dict(set=k, captured_share=captured_share(
            rss_mq, float(resid @ resid), rss_m3, scale=tss))
        if q_real is not None:
            off = X - q_real @ (q_real.T @ X)
            row["same_span_as_C123"] = bool(
                np.linalg.norm(off) <= SAME_SPAN_TOLERANCE * np.linalg.norm(X))
        rows.append(row)
    return pd.DataFrame(rows)


#: How the specificity stages compare random shares with the real one.
TIE_RULE = (
    "draws whose columns span the same space as C123 (together with MQ) are copies of the "
    "real set and are excluded; a remaining draw counts as at or above the real share when "
    "its share >= the real share, both computed in memory from the same cells (no tolerance); "
    "undefined (NaN) shares are excluded and counted"
)


def baseline_summary(table: pd.DataFrame, real: float) -> dict[str, Any]:
    """The reference distribution of random shares against the real C123 share."""
    flags = (table["same_span_as_C123"].to_numpy(bool) if "same_span_as_C123" in table
             else np.zeros(len(table), bool))
    shares = table.captured_share.to_numpy(float)[~flags]
    undefined = int(np.isnan(shares).sum())
    shares = shares[~np.isnan(shares)]
    return dict(
        sets=int(len(shares)), excluded_same_span_as_C123=int(flags.sum()),
        undefined_shares=undefined, real_C123_share=float(real),
        at_or_above_real=float((shares >= real).mean()),
        at_or_above_rule=float((shares >= CAPTURED_SHARE_RULE).mean()),
        percentile_of_real=float(100 * (shares < real).mean()),
        median=float(np.median(shares)),
        quantiles={str(q): float(np.quantile(shares, q)) for q in (0.05, 0.5, 0.95)},
        **{"near_ties_rtol_1e-9": int(np.isclose(shares, real, rtol=1e-9, atol=0).sum())},
        tie_rule=TIE_RULE,
    )


def added_column_share(x_mq: np.ndarray, column: np.ndarray, y: np.ndarray,
                       rss_mq: float, rss_m3: float, tss: float) -> float:
    """Captured share of one column added to MQ, or NaN when it adds no rank.

    #1252: a QR of a rank-deficient matrix still returns one direction per column, and the
    invented direction removes residual it has no claim to (the artifact behind the review's
    F = 1.19). random_composite_baseline skips such draws for the same reason.
    """
    X = np.column_stack([x_mq, column])
    if np.linalg.matrix_rank(X) < X.shape[1]:
        return float("nan")
    q = np.linalg.qr(X)[0]
    resid = y - q @ (q.T @ y)
    return captured_share(rss_mq, float(resid @ resid), rss_m3, scale=tss)


def osmolarity_forms(cells: pd.DataFrame, y: np.ndarray) -> pd.DataFrame:
    """Captured share of every osmolarity-shaped square on MQ: four of the six factors with
    weights 3, 3, 3 and 1, each factor of the four in turn weighted 1 (60 forms; C1 is one).
    A form whose square adds no rank to MQ gets NaN."""
    y = np.asarray(y, float)
    tss = float(((y - y.mean()) ** 2).sum())
    base = cells.reset_index(drop=True)
    fam = ea.ModelFamily(base)
    rss_mq, rss_m3 = fam.rss("MQ", y), fam.rss("M3", y)
    designed = ~base.is_control.to_numpy(bool)
    x_mq = fam.X("MQ")
    rows = []
    for subset in itertools.combinations(ea.FACTORS, 4):
        for one in subset:
            total = np.zeros(len(base))
            for f in subset:
                total = total + (1.0 if f == one else 3.0) * base[f].to_numpy(float)
            z = (total - total[designed].mean()) / total[designed].std(ddof=1)
            rows.append(dict(
                factors="+".join(subset), weight_one=one,
                captured_share=added_column_share(x_mq, z**2, y, rss_mq, rss_m3, tss),
                is_C1=bool(set(subset) == set(CONSTRAINT_FACTORS) and one == "Methanol"),
            ))
    return pd.DataFrame(rows)


def osmolarity_summary(table: pd.DataFrame) -> dict[str, Any]:
    """C1's place among the osmolarity-shaped forms (rank 1 = largest share; ties share
    the better rank, and a tying form counts as at or above C1). Rank-deficient forms
    (NaN shares) are counted and left out of the comparison."""
    c1 = float(table.loc[table.is_C1, "captured_share"].iloc[0])
    others = table.loc[~table.is_C1, "captured_share"].to_numpy(float)
    shares = table.captured_share.to_numpy(float)
    others = others[np.isfinite(others)]
    return dict(
        forms=int(len(table)), rank_deficient_forms=int((~np.isfinite(shares)).sum()),
        C1_share=c1, C1_rank=int((others > c1).sum()) + 1,
        other_forms_at_or_above_C1=int((others >= c1).sum()),
        median_form_share=float(np.median(shares[np.isfinite(shares)])),
    )


# --- post hoc specificity supplement (after unblinding; issue #1241) -----------------------
#
# Not in the plan. It asks whether the pre-specified label tells shared composites apart from
# factor-specific interactions on this design: where the composites' gain lies relative to the
# 15-column interaction span, and how often the decision rule labels each composite when the
# truth is known. It qualifies, and never changes, a pre-specified label.


def _projector_q(X: np.ndarray) -> np.ndarray:
    """Orthonormal basis of the column space of X (rank-revealing via SVD)."""
    u, sv, _ = np.linalg.svd(X, full_matrices=False)
    keep = sv > sv.max() * max(X.shape) * np.finfo(float).eps
    return np.asarray(u[:, keep])


def union_diagnostic(d: CompositeDesigns, y: np.ndarray) -> pd.DataFrame:
    """Each composite model's gain over MQ, split inside and outside the interaction span.

    ``union_*``: nested F of M3 against M3 plus the composite's terms (the terms already
    inside the span add no df). ``gain_share_inside_span``: of the composite's fitted gain
    over MQ, the share of its squared length that lies in the span of M3 (equivalently, in
    the interaction columns after MQ, since the gain is orthogonal to MQ); NaN when the gain
    is at or below ``SHARE_DENOMINATOR_TOLERANCE`` times the response's total sum of squares.
    """
    y = np.asarray(y, float)
    tss = float(((y - y.mean()) ** 2).sum())
    q_mq, q_m3 = _projector_q(d.X("MQ")), _projector_q(d.X("M3"))
    rss_m3 = d.rss("M3", y)
    rows = []
    for model in TESTED:
        cols = d.cells[list(COMPOSITE_MODELS[model])].to_numpy(float)
        q_u = _projector_q(np.hstack([d.X("M3"), cols]))
        df_num = q_u.shape[1] - q_m3.shape[1]
        df_den = d.n - q_u.shape[1]
        resid_u = y - q_u @ (q_u.T @ y)
        rss_u = float(resid_u @ resid_u)
        if df_num > 0:
            f, p = ea.nested_f(rss_m3, rss_u, df_num, rss_u / df_den, df_den)
        else:
            f, p = float("nan"), float("nan")
        q_x = _projector_q(d.X(model))
        gain = q_x @ (q_x.T @ y) - q_mq @ (q_mq.T @ y)
        gain_ss = float(gain @ gain)
        inside = q_m3.T @ gain
        zero = gain_ss <= SHARE_DENOMINATOR_TOLERANCE * tss
        share = float("nan") if zero else float(inside @ inside) / gain_ss
        rows.append(dict(model=model, gain_ss=gain_ss, interaction_ss=d.rss("MQ", y) - rss_m3,
                         gain_share_inside_span=share, gain_share_outside_span=1 - share,
                         union_df_num=df_num, union_df_den=df_den, union_F=f, union_p=p,
                         union_gain_beyond_M3_ss=rss_m3 - rss_u))
    return pd.DataFrame(rows)


def span_inside_interactions(cells: pd.DataFrame) -> pd.DataFrame:
    """Design-only: of each composite term's variance not explained by MQ, the share inside
    the interaction columns, (R2_M3 - R2_MQ) / (1 - R2_MQ), as the plan's design check asks."""
    span = design_only(cells)["span"].copy()
    beyond = 1 - span.r2_on_MQ
    span["share_beyond_MQ_inside_interactions"] = np.where(
        beyond > 1e-12, (span.r2_on_M3 - span.r2_on_MQ) / beyond.where(beyond > 1e-12, 1.0), np.nan)
    return span


#: Truths of the first specificity stage, in the order in which they share one random stream
#: (``default_rng(seed)``), so that its recorded runs stay reproducible. ``zero_surface`` was
#: called ``null`` there; the old name is a pandas NA token and read back as NaN.
SHARED_STREAM_TRUTHS: tuple[str, ...] = (
    "fitted_M3", "additive_log_NP", "product_Succinate_Methanol", "product_Phosphate_NH4",
    "zero_surface",
)
#: Truths added later, each with its own stream ``default_rng([seed, key])``, so that adding
#: one cannot shift the draws of any other truth.
OWN_STREAM_TRUTHS: dict[str, int] = {"product_Co_PQQ": 1}
#: Known truths for the operating characteristics, on the real design's cells.
TRUTHS: tuple[str, ...] = SHARED_STREAM_TRUTHS + tuple(OWN_STREAM_TRUTHS)
#: Coefficient of the additive log surface, 0.6 * (z log10 NH4 - z log10 Phosphate).
ADDITIVE_LOG_COEF = 0.6
#: Coefficient of each single planted product of two z-scored factors.
PRODUCT_COEF = 0.4


def truth_surfaces(cells: pd.DataFrame) -> dict[str, np.ndarray]:
    """Cell-level mean surfaces, aligned with ``cells`` (whose ``y`` the fitted M3 uses).

    ``zero_surface`` is zero, which is equivalent to any surface inside MQ: every model
    contains MQ.
    """
    base = cells.reset_index(drop=True)
    z = ea.factor_scores(base)
    zlog = ea.factor_scores(base, "log10")
    fitted = ea.ModelFamily(base).fit("M3", base.y.to_numpy(float)).fitted
    return {
        "fitted_M3": np.asarray(fitted, float),
        "additive_log_NP": ADDITIVE_LOG_COEF * (zlog.NH4 - zlog.Phosphate).to_numpy(float),
        "product_Succinate_Methanol": PRODUCT_COEF * (z.Succinate * z.Methanol).to_numpy(float),
        "product_Phosphate_NH4": PRODUCT_COEF * (z.Phosphate * z.NH4).to_numpy(float),
        "zero_surface": np.zeros(len(base)),
        "product_Co_PQQ": PRODUCT_COEF * (z.Co * z.PQQ).to_numpy(float),
    }


def noise_scale(cells: pd.DataFrame, *, exclude: str | None = None) -> tuple[float, float]:
    """(cell_sd, well_sd): well noise from the pooled within-cell variance; cell noise so that
    a cell mean's residual variance equals the observed M3 residual mean square.

    ``exclude`` names a condition left out of both estimates (a post hoc calibration).
    """
    base = cells.reset_index(drop=True)
    if exclude is not None:
        if exclude not in set(base.condition):
            raise ValueError(f"Condition {exclude} is not in these cells")
        base = base[base.condition != exclude].reset_index(drop=True)
    within = ea.pooled_within_variance(base)
    ms = ea.ModelFamily(base).fit("M3", base.y.to_numpy(float)).ms_res
    return float(np.sqrt(max(ms - within / ea.WELLS_PER_CELL, 0.0))), float(np.sqrt(within))


def outlier_residual(cells: pd.DataFrame, condition: str) -> dict[str, Any]:
    """One condition's place in the M3 fit: residual, leverage, internally standardized
    residual, and the residual sum of squares with and without it."""
    base = cells.reset_index(drop=True)
    mask = (base.condition == condition).to_numpy()
    if mask.sum() != 1:
        raise ValueError(f"Condition {condition} must occupy exactly one cell")
    fam = ea.ModelFamily(base)
    y = base.y.to_numpy(float)
    fit = fam.fit("M3", y)
    i = int(np.flatnonzero(mask)[0])
    kept = fam.subset(~mask)
    rss_without = kept.rss("M3", y[~mask])
    return dict(
        condition=condition, residual=float(fit.resid[i]), leverage=float(fit.leverage[i]),
        standardized_residual=float(fit.resid[i] / np.sqrt(fit.ms_res * (1 - fit.leverage[i]))),
        rss=float(fit.rss), df_resid=int(fit.df_resid), ms=float(fit.ms_res),
        rss_without=float(rss_without), df_without=int(kept.df_resid("M3")),
        ms_without=float(rss_without / kept.df_resid("M3")),
        share_of_rss=float((fit.rss - rss_without) / fit.rss),
    )


def single_product_shares(cells: pd.DataFrame) -> pd.DataFrame:
    """Noise-free: each composite model's captured share of every single product z_a * z_b.

    A product lies in span(M3), so the share is the fraction of its sum of squares beyond MQ
    that the composite model removes.
    """
    base = cells.reset_index(drop=True)
    d = designs(base)
    z = ea.factor_scores(base)
    rows = []
    for a, b in ea.PAIRS:
        t = (z[a] * z[b]).to_numpy(float)
        tss = float(((t - t.mean()) ** 2).sum())
        rss_mq, rss_m3 = d.rss("MQ", t), d.rss("M3", t)
        row: dict[str, Any] = dict(product=f"{a}:{b}", ss_beyond_MQ=rss_mq)
        for model in TESTED:
            row[f"share_{model}"] = captured_share(rss_mq, d.rss(model, t), rss_m3, scale=tss)
        rows.append(row)
    return pd.DataFrame(rows)


def direction_averaged_share(cells: pd.DataFrame) -> dict[str, Any]:
    """Noise-free: C123's captured share averaged over every direction of the interaction
    space after MQ, ||Q_int' Q_comp||_F^2 / dim, with the principal cosines squared."""
    base = cells.reset_index(drop=True)
    d = designs(base)
    q_mq = _projector_q(d.X("MQ"))
    names = d.names("M3")
    ints = d.X("M3")[:, [i for i, n in enumerate(names) if n.startswith("int:")]]
    comp = d.cells[list(ALL_TERMS)].to_numpy(float)
    q_int = _projector_q(ints - q_mq @ (q_mq.T @ ints))
    q_comp = _projector_q(comp - q_mq @ (q_mq.T @ comp))
    g = q_int.T @ q_comp
    return dict(
        interaction_dim=int(q_int.shape[1]), composite_dim=int(q_comp.shape[1]),
        mean_share=float((g**2).sum() / q_int.shape[1]),
        principal_cosines_squared=[float(v) for v in np.linalg.svd(g, compute_uv=False) ** 2],
    )


def truth_decomposition(cells: pd.DataFrame) -> pd.DataFrame:
    """Noise-free: of each truth's sum of squares beyond MQ, the fraction M3 and each
    composite model remove; the plan's captured share of C123; correlation with log N:P."""
    base = cells.reset_index(drop=True)
    d = designs(base)
    lognp = d.cells["comp:logNP"].to_numpy(float)
    rows = []
    for name, t in truth_surfaces(base).items():
        tss = float(((t - t.mean()) ** 2).sum())
        rss_mq = d.rss("MQ", t)
        zero = not rss_mq > SHARE_DENOMINATOR_TOLERANCE * tss

        def removed(model: str, t: np.ndarray = t, rss_mq: float = rss_mq, zero: bool = zero) -> float:
            return float("nan") if zero else float((rss_mq - d.rss(model, t)) / rss_mq)

        rows.append(dict(
            truth=name, ss_beyond_MQ=rss_mq, removed_by_M3=removed("M3"),
            **{f"removed_by_{m}": removed(m) for m in TESTED},
            captured_share_C123=captured_share(rss_mq, d.rss("MQ_C123", t), d.rss("M3", t), scale=tss),
            corr_with_logNP=float(np.corrcoef(t, lognp)[0, 1]) if t.std() > 0 else float("nan"),
        ))
    return pd.DataFrame(rows)


def simulate_wells(
    wells: pd.DataFrame, cells: pd.DataFrame, mu: np.ndarray, *, cell_sd: float, well_sd: float,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Replace ``y`` with ``mu`` per (condition, plate) cell plus cell and well noise."""
    base = cells.reset_index(drop=True)
    cell_y = np.asarray(mu, float) + rng.normal(0, cell_sd, len(base))
    lookup = pd.Series(cell_y, index=pd.MultiIndex.from_frame(base[["condition", "plate"]]))
    out = wells.copy()
    out["y"] = lookup.loc[pd.MultiIndex.from_frame(wells[["condition", "plate"]])].to_numpy()
    out["y"] = out["y"] + rng.normal(0, well_sd, len(wells))
    return out


def simulate_labels(
    wells: pd.DataFrame, cells: pd.DataFrame, mu: np.ndarray, *, n_sims: int,
    rng: np.random.Generator, cell_sd: float, well_sd: float, B: int = ea.N_BOOT,
    cv_repeats: int = ea.CV_REPEATS, outlier: str | None = OUTLIER,
) -> list[dict[str, Any]]:
    """The decision rule's labels for ``n_sims`` simulations of one known surface ``mu``,
    with the parent's interaction test (M3 against MQ) of each simulated response."""
    rows = []
    for sim in range(n_sims):
        synthetic = simulate_wells(wells, cells, mu, cell_sd=cell_sd, well_sd=well_sd, rng=rng)
        result = analyse(synthetic, B=B, cv_repeats=cv_repeats, outlier=outlier)
        fam = ea.ModelFamily(ea.build_cells(synthetic))
        y = fam.cells.y.to_numpy(float)
        rss_m3 = fam.rss("M3", y)
        df_den = fam.df_resid("M3")
        _, p_int = ea.nested_f(fam.rss("MQ", y), rss_m3, fam.p("M3") - fam.p("MQ"),
                               rss_m3 / df_den, df_den)
        for row in result.labels.to_dict("records"):
            rows.append(dict(sim=sim, model=row["model"], label=row["label"],
                             p_holm=row["p_holm"], captured_share=row["captured_share"],
                             parent_interaction_p=p_int))
    return rows


def operating_characteristics(
    wells: pd.DataFrame, cells: pd.DataFrame, *, n_sims: int, seed: int,
    B: int = ea.N_BOOT, cv_repeats: int = ea.CV_REPEATS, outlier: str | None = OUTLIER,
    noise: tuple[float, float] | None = None, own_stream: bool = True,
) -> pd.DataFrame:
    """Labels the plan's decision rule gives on the real design when the truth is known.

    ``cells`` carries the real response (for the fitted-M3 truth and, unless ``noise`` gives
    ``(cell_sd, well_sd)``, the noise scale); ``wells`` gives the design. The truths in
    :data:`SHARED_STREAM_TRUTHS` share one stream, ``default_rng(seed)``, in that order;
    each truth in :data:`OWN_STREAM_TRUTHS` has its own (``own_stream=False`` runs only the
    shared five, as the first specificity stage did). The analysis itself keeps the plan's
    bootstrap and CV seeds.
    """
    truths = truth_surfaces(cells)
    cell_sd, well_sd = noise_scale(cells) if noise is None else noise
    shared = np.random.default_rng(seed)
    rows = []
    for truth in TRUTHS if own_stream else SHARED_STREAM_TRUTHS:
        rng = shared if truth in SHARED_STREAM_TRUTHS else np.random.default_rng(
            [seed, OWN_STREAM_TRUTHS[truth]])
        for row in simulate_labels(wells, cells, truths[truth], n_sims=n_sims, rng=rng,
                                   cell_sd=cell_sd, well_sd=well_sd, B=B,
                                   cv_repeats=cv_repeats, outlier=outlier):
            rows.append({"truth": truth, **row})
    return pd.DataFrame(rows)


def label_rates(runs: pd.DataFrame) -> pd.DataFrame:
    """Per truth and composite: the rate of each label, the median captured share and how
    often the parent's interaction test (M3 against MQ) reaches p < 0.05."""
    rows = []
    for (truth, model), g in runs.groupby(["truth", "model"], sort=False):
        rows.append(dict(
            truth=truth, model=model, n_sims=int(g.sim.nunique()),
            **{f"rate_{lab}": float((g.label == lab).mean()) for lab in LABELS},
            median_captured_share=float(g.captured_share.median()),
            parent_interaction_rate=float((g.parent_interaction_p < ea.ALPHA).mean()),
        ))
    return pd.DataFrame(rows)


def agreement_with_e1(table: pd.DataFrame) -> pd.DataFrame:
    """The plan's agreement check: same label and same sign as E1.

    ``agrees_with_E1`` is "no" whenever the labels differ; with the same label it is
    "not_applicable" where a sign is undefined (as for C123) and otherwise "yes" or "no" by
    the signs; "reference" for E1 itself. ``label_agrees_with_E1`` compares labels only.
    """
    out = table.copy()
    e1 = out[out.endpoint == "E1"].set_index("model")
    both, labels = [], []
    for r in out.itertuples():
        if r.endpoint == "E1":
            both.append("reference")
            labels.append("reference")
            continue
        same_label = r.label == e1.loc[r.model, "label"]
        labels.append("yes" if same_label else "no")
        ref_sign = e1.loc[r.model, "sign"]
        if not same_label:
            both.append("no")
        elif pd.isna(r.sign) or pd.isna(ref_sign):
            both.append("not_applicable")
        else:
            both.append("yes" if r.sign == ref_sign else "no")
    out["label_agrees_with_E1"] = labels
    out["agrees_with_E1"] = both
    return out
