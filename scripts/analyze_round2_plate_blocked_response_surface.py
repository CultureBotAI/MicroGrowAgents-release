#!/usr/bin/env python3
"""Round-2 Nd: a plate-blocked response-surface regression, alongside the
within-plate contrast (#732).

WHY THIS EXISTS
----------------
`scripts/analyze_round2_nd_within_plate.py` established that every one of the 69
designed conditions sits on exactly ONE plate, so condition and plate are
perfectly confounded, and answered the only question that design supports: does
a condition beat the baseline medium run ON ITS OWN PLATE? That contrast uses
only one condition's 4 replicates and its own plate's 4 controls.

A reviewer proposed a Gaussian-process fix: an additive kernel
``k_factors(x, x') + sigma_b^2 delta_{pp'}``, anchored by ctrl_media (replicated
on all four plates). This script is the classical, non-GP equivalent: an OLS
response surface, ``abs660 ~ factors + C(Plate)``, fit on ALL 292 wells at once.

The additive linear model has a useful property the within-plate contrast
lacks: because it is additive in Plate, the model-implied contrast between a
condition and ctrl_media *on the same plate* is algebraically independent of
which plate that happens to be --

    predict(cond, plate=k) - predict(ctrl, plate=k)
        = (factor_effect(cond) + plate_offset(k)) - (factor_effect(ctrl) + plate_offset(k))
        = factor_effect(cond) - factor_effect(ctrl)

-- so the condition's estimated effect is informed by every OTHER condition's
wells too, on every plate, through the six shared factor coefficients. That is
the "borrow strength across plates" claim, delivered by a linear model instead
of a GP prior over factor space.

WHAT THIS DOES NOT FIX
-----------------------
This is a complementary analysis, not a resolution of the confound. The
factor-surface estimate is only as good as the additive, linear-in-factors
model is correct; if a condition's true effect depends on an interaction the
model omits, its "borrowed-strength" estimate is biased in a way the raw
within-plate contrast is not. Report both, and treat disagreement between them
as informative, not as a tiebreak in either direction. And regardless of
method: the design still cannot identify a condition-specific interaction with
plate, because no condition appears on more than one plate.

Per STATUS.md's hard constraint, this computes ALONGSIDE the existing frozen
`outputs/round2_nd_within_plate/` report -- it does not touch it.

Usage::

    uv run python scripts/analyze_round2_plate_blocked_response_surface.py
    uv run python scripts/analyze_round2_plate_blocked_response_surface.py --timepoint t3
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import analyze_round2_nd_within_plate as within_plate  # noqa: E402

PREDICTIONS = within_plate.PREDICTIONS
CONTROL = within_plate.CONTROL
DEFAULT_OUT = REPO_ROOT / "outputs" / "round2_plate_blocked_response_surface"

#: The six continuous design factors, in the master results file's own names.
FACTORS = ["Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]


def build_model_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Designed conditions + ctrl_media, with each factor z-scored.

    Excludes the Nd_*uM calibration standards (same subsetting as
    `analyze_round2_nd_within_plate.analyse`): they are not designed media and
    carry no factor-effect meaning. Z-scoring is purely numerical -- the six
    factors span very different native ranges (PQQ ~1e-4, Succinate ~1e2), and
    an unscaled fit has a condition number of 1.65e5, a red flag for
    coefficient stability that scaling clears.
    """
    sub = df[
        df.Condition_ID.astype(str).str.startswith("MPOB_") | (df.Condition_ID == CONTROL)
    ].copy()
    for factor in FACTORS:
        mean, sd = sub[factor].mean(), sub[factor].std()
        sub[f"{factor}_z"] = (sub[factor] - mean) / sd
    return sub


def fit_response_surface(frame: pd.DataFrame, response_col: str):
    """OLS: response ~ six z-scored factors + C(Plate)."""
    formula = f"{response_col} ~ " + " + ".join(f"{f}_z" for f in FACTORS) + " + C(Plate)"
    return smf.ols(formula, data=frame.dropna(subset=[response_col])).fit()


def plate_block_f_test(model) -> tuple[float, float]:
    """Joint F-test that all C(Plate) coefficients are zero.

    Answers "does Plate matter at all in this additive model?", separately
    from whether any single plate dummy's own p-value crosses 0.05.
    """
    plate_terms = [n for n in model.model.exog_names if n.startswith("C(Plate)")]
    if not plate_terms:
        return float("nan"), float("nan")
    r_matrix = np.zeros((len(plate_terms), len(model.params)))
    for i, name in enumerate(plate_terms):
        r_matrix[i, list(model.params.index).index(name)] = 1.0
    result = model.f_test(r_matrix)
    return float(np.ravel(result.fvalue)[0]), float(result.pvalue)


def residuals_by_plate(model, frame: pd.DataFrame) -> pd.DataFrame:
    """Mean/SD of residuals per plate -- near zero confirms Plate is absorbed."""
    resid = pd.Series(model.resid.to_numpy(), index=model.resid.index)
    out = frame.loc[resid.index].assign(resid=resid.to_numpy())
    return out.groupby("Plate")["resid"].agg(["mean", "std", "count"]).reset_index()


def _contrast_vector(model, cond_row: pd.Series, ctrl_row: pd.Series) -> np.ndarray:
    """Design-row difference (condition vs control) with EVERY Plate term
    zeroed -- both rows evaluated "at the reference plate" -- so only the six
    factor coefficients contribute. This is what makes the resulting contrast
    plate-independent (see module docstring)."""
    names = model.model.exog_names
    diff = np.zeros(len(names))
    for i, name in enumerate(names):
        if name == "Intercept" or name.startswith("C(Plate)"):
            continue
        diff[i] = cond_row[name] - ctrl_row[name]
    return diff


def model_implied_contrasts(model, frame: pd.DataFrame) -> pd.DataFrame:
    """Per condition: the plate-independent, factor-only contrast against
    ctrl_media, with its proper (delta-method) SE and p-value."""
    ctrl_row = frame[frame.Condition_ID == CONTROL].iloc[0]
    rows = []
    for cond, group in frame[frame.Condition_ID != CONTROL].groupby("Condition_ID"):
        cond_row = group.iloc[0]
        contrast = _contrast_vector(model, cond_row, ctrl_row)
        test = model.t_test(contrast)
        rows.append({
            "Condition_ID": cond,
            "Plate": int(cond_row["Plate"]),
            "model_delta_abs660": float(np.asarray(test.effect).reshape(-1)[0]),
            "model_se": float(np.asarray(test.sd).reshape(-1)[0]),
            "model_p": float(test.pvalue),
        })
    return pd.DataFrame(rows)


def compare_to_within_plate(model_res: pd.DataFrame, timepoint: str) -> pd.DataFrame:
    """Join the model-implied contrasts against the existing within-plate
    contrast report (imported, not re-derived, so the two are guaranteed to
    agree on everything except the estimator)."""
    df = pd.read_csv(PREDICTIONS)
    wp_res, _ = within_plate.analyse(df, timepoint)
    merged = model_res.merge(
        wp_res[["Condition_ID", "delta_abs660", "p_plate_local", "q_plate_local_bh",
                "beats_control_primary"]],
        on="Condition_ID", how="inner",
    )
    _, q_model, _, _ = multipletests(merged.model_p, alpha=0.10, method="fdr_bh")
    merged["q_model_bh"] = q_model
    merged["beats_control_model"] = (merged.model_delta_abs660 < 0) & (merged.q_model_bh < 0.10)
    merged["agrees_with_within_plate"] = (
        merged.beats_control_model == merged.beats_control_primary
    )
    return merged.sort_values("model_delta_abs660").reset_index(drop=True)


def render_report(model, f_stat: float, f_p: float, resid_by_plate: pd.DataFrame,
                   comparison: pd.DataFrame, timepoint: str) -> str:
    n_disagree = int((~comparison.agrees_with_within_plate).sum())
    factor_rows = "\n".join(
        f"| {f} | {model.params[f'{f}_z']:.5f} | {model.bse[f'{f}_z']:.5f} | "
        f"{model.pvalues[f'{f}_z']:.3g} |"
        for f in FACTORS
    )
    disagree_rows = "\n".join(
        f"| {r.Condition_ID} | {r.Plate} | {r.delta_abs660:+.5f} | {r.q_plate_local_bh:.3f} | "
        f"{r.model_delta_abs660:+.5f} | {r.q_model_bh:.3f} |"
        for r in comparison[~comparison.agrees_with_within_plate].itertuples()
    )
    resid_rows = "\n".join(
        f"| {int(r.Plate)} | {r.mean:+.5f} | {r.std:.5f} | {int(r.count)} |"
        for r in resid_by_plate.itertuples()
    )
    return "\n".join([
        f"# Round-2 Nd: plate-blocked response surface ({timepoint}) — #732",
        "",
        "Generated by `scripts/analyze_round2_plate_blocked_response_surface.py`, "
        "alongside (not replacing) `outputs/round2_nd_within_plate/`.",
        "",
        "## Model",
        "",
        f"`abs660_{timepoint} ~ Phosphates_z + NH4SO4_z + CoCl2_z + Succinate_z + "
        "Methanol_z + PQQ_z + C(Plate)`, OLS, all 292 designed + ctrl_media wells "
        "at once (factors z-scored per-factor; unscaled condition number was 1.65e5).",
        "",
        f"- R-squared: **{model.rsquared:.3f}**, adj. **{model.rsquared_adj:.3f}** "
        f"({int(model.nobs)} wells, {int(model.df_resid)} residual df)",
        f"- Joint F-test that Plate matters at all: F = {f_stat:.3f}, p = {f_p:.3f}"
        + (" — plate absorbs real signal." if f_p < 0.05 else
           " — no detectable plate effect once factors are in the model, consistent "
           "with the within-plate script's own finding that ctrl_media's between-plate "
           "spread is a calibration artefact, not a plate effect."),
        "",
        "## Factor coefficients (z-scored; one SD of that factor's design range)",
        "",
        "| Factor | coef (delta abs660 / 1 SD) | SE | p |",
        "|---|---|---|---|",
        factor_rows,
        "",
        "## Residual diagnostic by plate",
        "",
        "Near-zero mean residual per plate confirms the additive Plate term has "
        "absorbed whatever offset the raw data carried; a nonzero pattern would mean "
        "the linear factor surface is missing something plate-correlated.",
        "",
        "| Plate | mean resid | SD resid | n |",
        "|---|---|---|---|",
        resid_rows,
        "",
        "## Agreement with the within-plate contrast",
        "",
        f"Comparing this model's plate-independent, factor-only contrast against "
        f"`ctrl_media` to the existing script's own-plate-only contrast, across all "
        f"{len(comparison)} conditions: **{len(comparison) - n_disagree} agree, "
        f"{n_disagree} disagree** on the beats-control-at-q<0.10 call.",
        "",
        "A disagreement does not mean one estimator is wrong -- it means that "
        "condition's own plate differs from what the shared factor surface predicts "
        "for it, which is exactly the information a single-plate design cannot get "
        "any other way.",
        "",
        ("### Conditions where the two estimators disagree\n\n"
         "| Condition | Plate | within-plate delta | within-plate q | model delta "
         "(plate-independent) | model q |\n|---|---|---|---|---|---|\n" + disagree_rows
         if n_disagree else "No disagreements at q < 0.10."),
        "",
        "## Caveats",
        "",
        "- Linear-in-factors, no interactions: a condition whose true effect depends on "
        "a factor interaction the model omits gets a biased borrowed-strength estimate.",
        "- This does not identify a condition-specific plate interaction; no condition "
        "sits on more than one plate.",
        "- Complementary to, not a replacement for, the within-plate contrast.",
        "",
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--timepoint", default="t2", choices=["t1", "t2", "t3"])
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    df = pd.read_csv(PREDICTIONS)
    frame = build_model_frame(df)
    response_col = f"abs660_{args.timepoint}"
    model = fit_response_surface(frame, response_col)
    f_stat, f_p = plate_block_f_test(model)
    resid_by_plate = residuals_by_plate(model, frame)
    model_res = model_implied_contrasts(model, frame)
    comparison = compare_to_within_plate(model_res, args.timepoint)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    comparison.to_csv(
        args.output_dir / f"plate_blocked_response_surface_{args.timepoint}.tsv",
        sep="\t", index=False,
    )
    report = render_report(model, f_stat, f_p, resid_by_plate, comparison, args.timepoint)
    (args.output_dir / f"PLATE_BLOCKED_RESPONSE_SURFACE_REPORT_{args.timepoint}.md").write_text(report)

    n_disagree = int((~comparison.agrees_with_within_plate).sum())
    print(f"  timepoint {args.timepoint}: R2={model.rsquared:.3f}, "
          f"plate F-test p={f_p:.3f}")
    print(f"  agreement with within-plate contrast: "
          f"{len(comparison) - n_disagree}/{len(comparison)}")
    print(f"  -> {args.output_dir.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
