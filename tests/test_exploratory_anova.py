"""Contract tests for the exploratory ANOVA of ingredient effects on growth.

The plan of record is provenance/exploratory/anova_factor_decomposition_v1.yaml. These
tests pin the statistical machinery on synthetic designs only; none of them reads an
experimental response.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests

from microgrowagents.analysis import exploratory_anova as ea

CONTROL_LEVELS = (25.0, 50.0, 0.001, 15.0, 125.0, 0.001)
LOW = np.array([0.5, 1.0, 0.0002, 0.4, 15.0, 0.00005])
HIGH = np.array([50.0, 100.0, 0.1, 150.0, 500.0, 0.005])


def _design(seed: int = 0, plates: tuple[int, ...] = (18, 17, 17, 17)) -> pd.DataFrame:
    """A Latin-hypercube design on log-uniform factors, one control cell per plate."""
    rng = np.random.default_rng(seed)
    n = sum(plates)
    ranks = rng.random((n, 6)).argsort(axis=0).argsort(axis=0)
    u = (ranks + rng.random((n, 6))) / n
    x = LOW * (HIGH / LOW) ** u
    rows, k = [], 0
    for plate, size in enumerate(plates, start=1):
        for _ in range(size):
            rows.append({"condition": f"MPOB_{k + 1:03d}", "plate": plate, **dict(zip(ea.FACTORS, x[k]))})
            k += 1
        rows.append({"condition": ea.CONTROL, "plate": plate, **dict(zip(ea.FACTORS, CONTROL_LEVELS))})
    return pd.DataFrame(rows)


def _cell_signal(design: pd.DataFrame, coef: dict[str, float]) -> np.ndarray:
    z = ea.factor_scores(design.assign(is_control=design.condition == ea.CONTROL))
    out = np.zeros(len(design))
    for term, beta in coef.items():
        out += beta * ea.term_values(z, term)
    return out


def _wells(
    design: pd.DataFrame,
    coef: dict[str, float],
    *,
    cell_sd: float = 0.2,
    well_sd: float = 0.05,
    seed: int = 1,
    plate_shift: float = 0.1,
) -> pd.DataFrame:
    """Four wells per cell: polynomial signal + plate shift + cell error + well error."""
    rng = np.random.default_rng(seed)
    signal = _cell_signal(design, coef) + plate_shift * design.plate.to_numpy()
    signal = signal + rng.normal(0, cell_sd, len(design))
    rows = []
    for i, row in design.iterrows():
        for r in range(4):
            well = f"{'ABCDEFGH'[(i * 4 + r) % 8]}{(i * 4 + r) // 8 % 12 + 1:02d}"
            rows.append({**row.to_dict(), "well": well, "y": signal[i] + rng.normal(0, well_sd)})
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def planted() -> pd.DataFrame:
    coef = {"lin:Phosphate": 0.5, "lin:Methanol": -0.4, "sq:Methanol": -0.3, "int:Phosphate:NH4": 0.6}
    return _wells(_design(), coef)


# --- cells and coding -------------------------------------------------------------------


def test_cells_are_balanced_means_with_controls_on_every_plate(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    assert len(cells) == 73 and cells.is_control.sum() == 4
    assert (cells.n_wells == 4).all()
    first = planted[(planted.condition == "MPOB_001")]
    row = cells[cells.condition == "MPOB_001"].iloc[0]
    assert row.y == pytest.approx(first.y.mean())
    assert row.y_median == pytest.approx(first.y.median())
    assert row.within_var == pytest.approx(first.y.var(ddof=1))


def test_build_cells_rejects_split_or_inconsistent_conditions(planted: pd.DataFrame) -> None:
    split = planted.copy()
    split.loc[split.index[0], "plate"] = 2
    with pytest.raises(ValueError, match="one plate|wells"):
        ea.build_cells(split)
    drift = planted.copy()
    drift.loc[drift.index[0], "Phosphate"] *= 1.5
    with pytest.raises(ValueError, match="constant"):
        ea.build_cells(drift)
    no_ctrl = planted[~((planted.condition == ea.CONTROL) & (planted.plate == 3))]
    with pytest.raises(ValueError, match="control"):
        ea.build_cells(no_ctrl)


def test_factor_scores_use_only_designed_conditions(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    designed = ~cells.is_control.to_numpy()
    for scale, transform in (("linear", np.asarray), ("log10", np.log10)):
        z = ea.factor_scores(cells, scale)
        assert np.allclose(z[designed].mean(), 0, atol=1e-12)
        assert np.allclose(z[designed].std(ddof=1), 1)
        x = transform(cells.Phosphate.to_numpy())
        expect = (x - x[designed].mean()) / x[designed].std(ddof=1)
        assert np.allclose(z.Phosphate, expect)


def test_model_hierarchy_keeps_marginality_and_counts() -> None:
    assert len(ea.MODEL_TERMS["M3"]) == 27 and len(ea.INT) == 15
    models = ea.derived_models()
    for name, terms in models.items():
        if name.startswith("M3-tot:") or name.startswith("MQ-add:") or name in ea.MODEL_TERMS:
            for term in terms:
                if term.startswith("int:"):
                    _, a, b = term.split(":")
                    assert f"lin:{a}" in terms and f"lin:{b}" in terms, (name, term)
    dropped = set(ea.MODEL_TERMS["M3"]) - set(models["M3-tot:Phosphate"])
    assert dropped == {"lin:Phosphate", "sq:Phosphate"} | {t for t in ea.INT if "Phosphate" in t}
    assert len(dropped) == 7
    assert set(ea.MODEL_TERMS["MQ"]) - set(models["MQ-add:Co"]) == {"lin:Co", "sq:Co"}


def test_full_model_with_plate_has_31_columns_and_42_residual_df(planted: pd.DataFrame) -> None:
    fam = ea.ModelFamily(ea.build_cells(planted))
    assert fam.X("M3").shape == (73, 31)
    fit = fam.fit("M3", fam.cells.y.to_numpy())
    assert fit.df_resid == 42
    assert fam.names("M3")[:4] == ("intercept", "plate:2", "plate:3", "plate:4")


def _round2_tables(design: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A per-well table with six-decimal factor columns plus a full-precision rollup."""
    rollup = design.drop_duplicates("condition")[["condition", *ea.FACTORS]]
    rollup = rollup.rename(columns=ea.R2_COLUMNS)
    rows = []
    for i, row in design.reset_index(drop=True).iterrows():
        for r in range(4):
            rows.append({"Plate": row.plate, "Well": f"{'ABCDEFGH'[r]}{i % 12 + 1:02d}",
                         "Condition_ID": row.condition, "AUC_above_baseline": 1.0,
                         **{ea.R2_COLUMNS[f]: round(row[f], 6) for f in ea.FACTORS}})
    rows.append({"Plate": 1, "Well": "B05", "Condition_ID": "Nd_15uM", "AUC_above_baseline": 9.0,
                 **{ea.R2_COLUMNS[f]: 0.0 for f in ea.FACTORS}})
    return pd.DataFrame(rows), rollup


def test_round2_loader_takes_rollup_levels_and_refuses_real_disagreement() -> None:
    design = _design(seed=6)
    per_well, rollup = _round2_tables(design)
    wells = ea.wells_round2(per_well, rollup, "AUC_above_baseline")
    assert len(wells) == 4 * len(design) and "Nd_15uM" not in set(wells.condition)
    assert wells.loc[0, "PQQ"] == design.iloc[0].PQQ, "levels must come from the rollup, unrounded"
    swapped = per_well.rename(columns={"Methanol": "Succinate", "Succinate": "Methanol"})
    with pytest.raises(ValueError, match="disagree"):
        ea.wells_round2(swapped, rollup, "AUC_above_baseline")
    assert ea.wells_round2(per_well, rollup, None).y.isna().all()


# --- estimation and tests ---------------------------------------------------------------


def test_cell_mean_ols_equals_well_level_reml_fixed_effects(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    fit = fam.fit("M3", cells.y.to_numpy())
    reml = ea.reml_check(planted, cells, fam)
    assert reml["fitted"] and reml["attempts"][-1] == {"method": "lbfgs", "error": None}
    assert reml["max_abs_beta_difference"] < 1e-6
    assert np.allclose(reml["beta"], fit.beta, atol=1e-6)


def test_reml_check_falls_back_when_the_mixed_model_cannot_be_fitted(
    planted: pd.DataFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    # With no between-cell variance the optimizer can meet a singular matrix (seen on
    # Linux CI with pure-noise data). Both optimizers fail here; the check must record that
    # and fall back to the cell-mean OLS estimates, which equal the REML fixed effects for
    # balanced cells, instead of stopping the whole endpoint.
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)

    def singular(self: object, *args: object, **kwargs: object) -> None:
        raise np.linalg.LinAlgError("Singular matrix")

    monkeypatch.setattr(sm.MixedLM, "fit", singular)
    out = ea.reml_check(planted, cells, fam)
    assert out["fitted"] is False
    assert [a["method"] for a in out["attempts"]] == ["lbfgs", "powell"]
    assert all("Singular" in a["error"] for a in out["attempts"])
    reference = fam.fit("M3", cells.y.to_numpy())
    assert np.allclose(out["beta"], reference.beta) and np.allclose(out["se"], reference.se)
    assert np.isnan(out["max_abs_beta_difference"])


def test_nested_f_matches_statsmodels(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy()
    full = sm.OLS(y, fam.X("M3")).fit()
    reduced = sm.OLS(y, fam.X("MQ")).fit()
    f_sm, p_sm, df_sm = full.compare_f_test(reduced)
    tests = ea.term_tests(fam, y)
    row = tests[tests.family == "H_int"].iloc[0]
    assert row.df_num == df_sm == 15 and row.df_den == 42
    assert row.F == pytest.approx(f_sm) and row.p == pytest.approx(p_sm)


def test_single_df_tests_equal_squared_t_and_families_are_complete(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy()
    fit = fam.fit("M3", y)
    tests = ea.term_tests(fam, y)
    assert tests.groupby("family").size().to_dict() == {
        "H_aa": 6, "H_ab": 15, "H_add": 6, "H_curv": 1, "H_int": 1, "H_tot": 6
    }
    names = list(fam.names("M3"))
    for _, row in tests[tests.family.isin(["H_ab", "H_aa"])].iterrows():
        j = names.index(row.term)
        t = fit.beta[j] / fit.se[j]
        assert row.F == pytest.approx(t**2)
    tot = tests[tests.family == "H_tot"]
    assert (tot.df_num == 7).all()
    assert (tests[tests.family == "H_add"].df_num == 2).all()


def test_holm_and_bh_match_statsmodels() -> None:
    p = np.array([0.001, 0.02, 0.03, 0.2, 0.5, 0.04])
    assert np.allclose(ea.holm(p), multipletests(p, method="holm")[1])
    assert np.allclose(ea.bh(p), multipletests(p, method="fdr_bh")[1])


def test_robust_standard_errors_match_statsmodels(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy()
    fit = fam.fit("M3", y)
    ref = sm.OLS(y, fam.X("M3")).fit()
    assert np.allclose(fit.robust_se("HC3"), ref.get_robustcov_results("HC3").bse)
    assert np.allclose(fit.robust_se("HC2"), ref.get_robustcov_results("HC2").bse)
    assert np.allclose(fit.se, ref.bse)


# --- variance fractions -----------------------------------------------------------------


def test_sequential_fractions_sum_to_one_and_unique_overlap_identity(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    fr = ea.variance_fractions(fam, cells.y.to_numpy())
    total = fr["seq:lin"] + fr["seq:curv"] + fr["seq:int"] + fr["seq:res"]
    assert total == pytest.approx(1.0)
    assert fr["seq_alt:int"] + fr["seq_alt:curv"] == pytest.approx(fr["seq:curv"] + fr["seq:int"])
    unique = fr["unique:lin"] + fr["unique:curv"] + fr["unique:int"]
    assert fr["overlap"] == pytest.approx(fr["r2_plate_adjusted"] - unique)
    assert fr["unique:int"] == pytest.approx(fr["seq:int"])
    assert fr["unique:curv"] == pytest.approx(fr["seq_alt:curv"])


def test_fractions_are_not_clipped_or_renormalized() -> None:
    design = _design(seed=3)
    noise = _wells(design, {}, cell_sd=1.0, seed=5, plate_shift=0.0)
    cells = ea.build_cells(noise)
    fam = ea.ModelFamily(cells)
    fr = ea.variance_fractions(fam, cells.y.to_numpy())
    adjusted = [v for k, v in fr.items() if k.startswith("adj:")]
    assert min(adjusted) < 0, "pure noise must leave some adjusted fraction negative"


def test_fractions_vectorize_over_bootstrap_columns(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy()
    Y = np.column_stack([y, y[::-1], y * 2 + 1])
    many = ea.variance_fractions(fam, Y)
    for j in range(3):
        one = ea.variance_fractions(fam, Y[:, j])
        for key, value in one.items():
            assert many[key][j] == pytest.approx(value), key


# --- bootstrap --------------------------------------------------------------------------


def test_control_cells_share_one_wild_draw(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    clusters = ea.cluster_ids(cells)
    W = ea.wild_weights(clusters, 500, seed=7)
    ctrl = np.flatnonzero(cells.is_control.to_numpy())
    assert set(np.unique(W)) == {-1.0, 1.0}
    assert (W[ctrl] == W[ctrl[0]]).all()
    designed = np.flatnonzero(~cells.is_control.to_numpy())
    assert not (W[designed[0]] == W[designed[1]]).all()
    assert np.array_equal(W, ea.wild_weights(clusters, 500, seed=7))
    assert len(np.unique(clusters)) == 70


def test_hc2_bootstrap_residuals_are_leverage_adjusted(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    fit = fam.fit("M3", cells.y.to_numpy())
    assert np.allclose(ea.bootstrap_residuals(fit, "raw"), fit.resid)
    assert np.allclose(ea.bootstrap_residuals(fit, "hc2"), fit.resid / np.sqrt(1 - fit.leverage))


def test_global_bootstrap_p_value_is_deterministic_and_bounded(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy()
    a = ea.bootstrap_global_test(fam, y, reduced="MQ", B=199, seed=11)
    b = ea.bootstrap_global_test(fam, y, reduced="MQ", B=199, seed=11)
    assert a == b
    assert 1 / 200 <= a["p_boot"] <= 1
    # A strong planted interaction is rejected even with few draws.
    assert a["p_boot"] == pytest.approx(1 / 200)


# --- cross-validation -------------------------------------------------------------------


def test_cv_folds_are_plate_stratified_and_keep_controls_in_training(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    folds = ea.cv_folds(cells, 10, seed=20261007)
    assert (folds[cells.is_control.to_numpy()] == -1).all()
    designed = folds[~cells.is_control.to_numpy()]
    assert sorted(np.bincount(designed)) == [6] + [7] * 9
    for _, g in cells[~cells.is_control].groupby("plate"):
        counts = np.bincount(folds[g.index], minlength=10)
        assert counts.max() - counts.min() <= 1
    assert not np.array_equal(folds, ea.cv_folds(cells, 10, seed=20261008))
    assert np.array_equal(folds, ea.cv_folds(cells, 10, seed=20261007))


def test_cross_validation_scores_each_designed_condition_once_per_repeat(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    cv = ea.cross_validate(fam, cells.y.to_numpy(), repeats=3)
    designed = ~cells.is_control.to_numpy()
    for model in ea.CV_MODELS:
        pred = cv.predictions[model]
        assert pred.shape == (3, 73)
        assert np.isfinite(pred[:, designed]).all() and np.isnan(pred[:, ~designed]).all()
    summary = ea.cv_summary(cv, cells)
    assert set(summary.model) == set(ea.CV_MODELS)
    paired = ea.cv_paired(cv, cells, B=199, seed=3)
    assert paired["ci_low"] <= paired["mean_d"] <= paired["ci_high"]
    assert paired["mean_d"] > 0, "a planted interaction must favour M3 out of sample"


def test_ridge_penalizes_only_interactions() -> None:
    rng = np.random.default_rng(0)
    X = np.column_stack([np.ones(40), rng.normal(size=(40, 3))])
    y = X @ np.array([1.0, 2.0, -1.0, 3.0]) + rng.normal(0, 0.1, 40)
    mask = np.array([0.0, 0.0, 0.0, 1.0])
    ols = np.linalg.lstsq(X, y, rcond=None)[0]
    assert np.allclose(ea.ridge_beta(X, y, mask, 1e-9), ols)
    heavy = ea.ridge_beta(X, y, mask, 1e9)
    assert abs(heavy[3]) < 1e-5
    assert np.allclose(heavy[:3], np.linalg.lstsq(X[:, :3], y, rcond=None)[0], atol=1e-4)


@pytest.mark.parametrize("method", ["cv", "loco"])
def test_refits_refuse_rank_deficiency_created_by_holding_out_a_condition(
    planted: pd.DataFrame, method: str,
) -> None:
    """#1226: a full-rank design can lose a column's support in a training subset."""
    cells = ea.build_cells(planted)
    condition = (cells.loc[ea.cv_folds(cells, ea.CV_FOLDS, ea.SEED) == 0, "condition"].iloc[0]
                 if method == "cv" else "MPOB_001")
    cells["single_condition"] = (cells.condition == condition).astype(float)
    fam = ea.ModelFamily(cells, covariates=["single_condition"])
    assert np.linalg.matrix_rank(fam.X("M3")) == fam.X("M3").shape[1]
    context = "CV repeat 1, fold .*model P0" if method == "cv" else "LOCO condition MPOB_001.*model P0"
    with pytest.raises(ValueError, match=context + ".*rank deficient"):
        if method == "cv":
            ea.cross_validate(fam, cells.y.to_numpy(), repeats=1)
        else:
            ea.loco(fam, cells.y.to_numpy())


def test_full_rank_refits_keep_the_existing_least_squares_solution(planted: pd.DataFrame) -> None:
    """Rank validation must not change the numerical method for accepted designs."""
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy()
    cv = ea.cross_validate(fam, y, repeats=1)
    folds = ea.cv_folds(cells, ea.CV_FOLDS, ea.SEED)
    for model in ea.CV_MODELS[:-1]:
        X = fam.X(model)
        for k in range(ea.CV_FOLDS):
            held = folds == k
            expected = X[held] @ np.linalg.lstsq(X[~held], y[~held], rcond=None)[0]
            np.testing.assert_array_equal(cv.predictions[model][0, held], expected)
    row = ea.loco(fam, y).iloc[0]
    keep = cells.condition != row.left_out
    beta = np.linalg.lstsq(fam.X("M3")[keep], y[keep], rcond=None)[0]
    np.testing.assert_array_equal(row[[f"beta:{n}" for n in fam.names("M3")]].to_numpy(float), beta)


# --- design-only checks ------------------------------------------------------------------


def test_corner_counts_flag_empty_outer_quartile_corners() -> None:
    design = _design(seed=4)
    designed = design.condition != ea.CONTROL
    # Make Succinate high exactly where Methanol is low: the high/high corner empties.
    order = design.loc[designed, "Methanol"].rank().to_numpy()
    succ = np.sort(design.loc[designed, "Succinate"].to_numpy())[::-1]
    design.loc[designed, "Succinate"] = succ[(order - 1).astype(int)]
    cells = ea.build_cells(_wells(design, {}))
    corners = ea.corner_counts(cells).set_index("pair")
    assert corners.loc["Succinate:Methanol", "hi_hi"] == 0
    assert bool(corners.loc["Succinate:Methanol", "limited_by_rule"])
    flags = ea.extrapolation_flags(cells, ["Phosphate:NH4"]).set_index("pair")
    assert bool(flags.loc["Phosphate:NH4", "extrapolation_limited"])
    assert bool(flags.loc["Succinate:Methanol", "extrapolation_limited"])
    with pytest.raises(ValueError, match="Unknown factor pairs"):
        ea.extrapolation_flags(cells, ["Methanol:Succinate"])


def test_design_summary_reads_no_response(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted).drop(columns=["y", "y_median", "within_var"])
    summary = ea.design_summary(cells)
    assert summary["models"].set_index("model").loc["M3+plate", "df_resid"] == 42
    ratios = summary["expected_se_ratios"]
    assert np.allclose(ratios.hc2_over_classical, 1.0)
    assert (ratios.hc3_over_classical >= 1.0).all() and (ratios.raw_boot_over_classical <= 1.0).all()


# --- decision rules ---------------------------------------------------------------------


def _evidence(**overrides: object) -> ea.TermEvidence:
    base: dict[str, object] = dict(
        term="int:Phosphate:NH4",
        estimate=0.5,
        p=0.0005,
        p_holm=0.004,
        q_bh=0.004,
        boot_low=0.2,
        boot_high=0.8,
        gate_passed=True,
        sensitivity={"no_plate": 0.45, "controls_excluded": 0.5, "cell_medians": 0.4, "reml": 0.5},
        loco_signs_preserved=True,
        response_scale=(0.3, 0.01),
        factor_scale=(0.2, 0.02),
        extrapolation_limited=False,
    )
    base.update(overrides)
    return ea.TermEvidence(**base)  # type: ignore[arg-type]


def test_evidence_needs_every_criterion() -> None:
    assert ea.classify_term(_evidence())["label"] == "interaction_evidence_exploratory"
    failing: list[dict[str, object]] = [
        {"gate_passed": False},
        {"p_holm": 0.06},
        {"boot_low": -0.01},
        {"sensitivity": {"no_plate": -0.1, "controls_excluded": 0.5, "cell_medians": 0.4, "reml": 0.5}},
        {"sensitivity": {"no_plate": 0.2, "controls_excluded": 0.5, "cell_medians": 0.4, "reml": 0.5}},
        {"sensitivity": {"no_plate": math.nan, "controls_excluded": 0.5, "cell_medians": 0.4, "reml": 0.5}},
        {"loco_signs_preserved": False},
    ]
    for change in failing:
        assert ea.classify_term(_evidence(**change))["label"] == "suggestive", change


def test_suggestive_and_uncertain_labels_and_qualifiers() -> None:
    weak = _evidence(p=0.2, p_holm=1.0, q_bh=0.08, boot_low=-0.1)
    assert ea.classify_term(weak)["label"] == "suggestive"
    none = _evidence(p=0.3, p_holm=1.0, q_bh=0.5, boot_low=-0.3)
    out = ea.classify_term(none)
    assert out["label"] == "uncertain"
    flagged = ea.classify_term(
        _evidence(response_scale=(-0.1, 0.01), factor_scale=(0.2, 0.3), extrapolation_limited=True)
    )
    assert flagged["qualifiers"] == "scale_dependent;scale_ambiguous;extrapolation_limited"
    cases: list[dict[str, object]] = [{}, {"p_holm": 0.5}, {"p": 0.9, "q_bh": 0.9, "p_holm": 1.0}]
    labels = {ea.classify_term(_evidence(**c))["label"] for c in cases}
    assert labels <= set(ea.LABELS)
    for forbidden in ("no interaction", "small, if any"):
        assert all(forbidden not in label for label in ea.LABELS)


def test_global_non_additivity_labels() -> None:
    assert ea.global_non_additivity(0.01, 0.002) == "evidence"
    assert ea.global_non_additivity(0.01, -0.002) == "in_sample_only"
    assert ea.global_non_additivity(0.2, 0.002) == "predictive_only"
    assert ea.global_non_additivity(0.2, -0.002) == "uncertain"


def test_fallback_triggers_and_choice() -> None:
    quiet = ea.fallback_triggers(np.array([0.1] * 10), np.ones(15), 0.05)
    assert not any(quiet.values())
    assert ea.choose_fallback(quiet, mq_cooks=np.zeros(10)) == "none"
    cooks = ea.fallback_triggers(np.array([1.5, 1.2, 1.1, 0.2]), np.ones(15), 0.05)
    assert cooks["influential_cells"] and ea.choose_fallback(cooks, mq_cooks=np.zeros(4)) == "F1"
    assert ea.choose_fallback(cooks, mq_cooks=np.array([2.0, 2.0, 2.0, 0.1])) == "F2"
    se = ea.fallback_triggers(np.zeros(4), np.array([1.6, 1.7, 0.4, 1.9] + [1.0] * 11), 0.0)
    assert se["unstable_standard_errors"]
    assert ea.fallback_triggers(np.zeros(4), np.ones(15), 0.11)["unstable_fractions"]


# --- end to end on a planted response ----------------------------------------------------


def test_hc3_trigger_reacts_to_design_leverage_where_hc2_does_not(planted: pd.DataFrame) -> None:
    # Homoskedastic errors on a high-leverage design: HC3 inflates by ~1/(1-h) by
    # construction, so its ratio to the classical SE exceeds 1.5 for many terms even
    # though nothing is wrong with the data. HC2 is unbiased under homoskedasticity.
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    fit = fam.fit("M3", cells.y.to_numpy())
    idx = [i for i, n in enumerate(fam.names("M3")) if n.startswith("int:")]
    hc3 = ea.fallback_triggers(np.zeros(3), fit.robust_se("HC3")[idx] / fit.se[idx], 0.0)
    hc2 = ea.fallback_triggers(np.zeros(3), fit.robust_se("HC2")[idx] / fit.se[idx], 0.0)
    assert hc3["unstable_standard_errors"] and not hc2["unstable_standard_errors"]


def test_planted_interaction_is_recovered_end_to_end(planted: pd.DataFrame) -> None:
    result = ea.analyse_endpoint(
        planted, B=199, cv_repeats=2, seed=20261007, boot_scheme="hc2", trigger_se="HC2"
    )
    pairs = result.pairs.set_index("term")
    hit = pairs.loc["int:Phosphate:NH4"]
    assert hit.label == "interaction_evidence_exploratory" and hit.estimate > 0
    assert result.global_label in {"evidence", "in_sample_only"}
    assert set(pairs.label) <= set(ea.LABELS)
    assert result.fallback == "none"
    assert {"no_plate", "controls_excluded", "cell_medians", "reml"} <= set(result.sensitivity.fit)


# --- post hoc review supplements ---------------------------------------------------------


def _coefficients(planted: pd.DataFrame) -> tuple[ea.ModelFamily, ea.OLSFit, pd.DataFrame]:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    fit = fam.fit("M3", cells.y.to_numpy())
    return fam, fit, ea.coefficient_table(fit, {})


def test_robust_holm_classical_column_matches_the_type_ii_tests(planted: pd.DataFrame) -> None:
    fam, fit, coef = _coefficients(planted)
    robust = ea.robust_holm(coef).set_index("term")
    tests = ea.term_tests(fam, fam.cells.y.to_numpy())
    ab = tests[tests.family == "H_ab"].set_index("term").loc[robust.index]
    assert np.allclose(robust.p_classical, ab.p) and np.allclose(robust.p_holm_classical, ab.p_holm)
    assert np.allclose(robust.se_ratio_classical, 1.0)
    rows = coef.set_index("term").loc[list(ea.INT)]
    expect = 2 * stats.t.sf(np.abs(rows.estimate / rows.se_hc2), rows.df)
    assert np.allclose(robust.p_hc2, expect)


def test_trigger_counterfactual_agrees_with_the_trigger(planted: pd.DataFrame) -> None:
    fam, fit, coef = _coefficients(planted)
    counterfactual = ea.trigger_counterfactual(coef)
    idx = [i for i, n in enumerate(fam.names("M3")) if n.startswith("int:")]
    for kind in ("HC3", "HC2"):
        ratio = fit.robust_se(kind)[idx] / fit.se[idx]
        fired = ea.fallback_triggers(np.zeros(3), ratio, 0.0)["unstable_standard_errors"]
        assert counterfactual[kind]["fires"] == fired
    assert counterfactual["HC3"]["fires"] and not counterfactual["HC2"]["fires"]


def test_basic_intervals_reflect_the_percentile_limits() -> None:
    fractions = pd.DataFrame({"quantity": ["a", "b"], "value": [0.2, 0.05],
                              "boot_hc2_low": [0.1, 0.08], "boot_hc2_high": [0.35, 0.3],
                              "boot_hc2_bias": [0.02, 0.1]})
    out = ea.basic_intervals(fractions).set_index("quantity")
    assert out.loc["a", "basic_low"] == pytest.approx(0.05)
    assert out.loc["a", "basic_high"] == pytest.approx(0.3)
    assert bool(out.loc["b", "percentile_excludes_estimate"])
    assert not bool(out.loc["a", "percentile_excludes_estimate"])


def test_only_non_marginal_fractions_depend_on_the_coding_origin(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    table = ea.origin_sensitivity(cells, cells.y.to_numpy()).set_index("quantity")
    invariant = ["denominator", "seq:lin", "seq:curv", "seq:int", "seq:res", "seq_alt:int",
                 "seq_alt:curv", "unique:curv", "unique:int", "r2_plate_adjusted"]
    invariant += [f"unique:factor:{f}" for f in ea.FACTORS]
    invariant += [f"unique:term:{t}" for t in ea.SQ + ea.INT]
    assert not table.loc[invariant, "origin_dependent"].any()
    assert table.loc["unique:lin", "origin_dependent"] and table.loc["overlap", "origin_dependent"]
    assert table.loc[[f"unique:term:{t}" for t in ea.LIN], "origin_dependent"].any()
    with pytest.raises(ValueError, match="origin"):
        ea.origin_constants(cells, "zero")


def test_paired_fragility_reproduces_the_pre_specified_interval(planted: pd.DataFrame) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    cv = ea.cross_validate(fam, cells.y.to_numpy(), repeats=3)
    pre = ea.cv_paired(cv, cells, B=199, seed=5)
    frag = ea.paired_fragility(ea.paired_differences(cv, cells), B=199, seed=5, top=2)
    first = frag.iloc[0]
    assert first.left_out == "none" and first.mean_d == pytest.approx(pre["mean_d"])
    assert first.ci_low == pytest.approx(pre["ci_low"]) and first.ci_high == pytest.approx(pre["ci_high"])
    assert len(frag) == 3 and frag.share_of_total_d.iloc[1:].notna().all()


def _pure_noise_wells() -> pd.DataFrame:
    """The runner plotting test's fixture: no condition effect at all (seed 0)."""
    rng = np.random.default_rng(0)
    rows = []
    for plate in (1, 2, 3):
        cells = [(f"MPOB_{plate}{k:02d}", rng.uniform(1, 10, 6)) for k in range(23)]
        cells.append((ea.CONTROL, np.full(6, 5.0)))
        for k, (condition, levels) in enumerate(cells):
            for w in range(4):
                pos = 4 * k + w
                rows.append({"condition": condition, "plate": plate,
                             "well": f"{'ABCDEFGH'[pos // 12]}{pos % 12 + 1:02d}",
                             "y": rng.normal(), **dict(zip(ea.FACTORS, levels))})
    return pd.DataFrame(rows)


def test_reml_check_never_accepts_a_fit_that_disagrees_with_cell_mean_ols() -> None:
    # With no between-cell variance, L-BFGS can stop at a degenerate boundary optimum and
    # report convergence with every fixed effect at zero (macOS), or meet a singular matrix
    # (Linux). For balanced cells the REML fixed effects must equal the cell-mean OLS ones,
    # so any disagreement is a failed fit, never a sensitivity result.
    wells = _pure_noise_wells()
    cells = ea.build_cells(wells)
    fam = ea.ModelFamily(cells)
    out = ea.reml_check(wells, cells, fam)
    reference = fam.fit("M3", cells.y.to_numpy()).beta
    if out["fitted"]:
        assert out["max_abs_beta_difference"] <= ea.reml_tolerance(reference)
        assert np.allclose(out["beta"], reference, atol=ea.reml_tolerance(reference))
    else:
        assert out["degraded"]["operation"] == "exploratory_anova.reml_check"
    if len(out["attempts"]) > 1:
        assert out["attempts"][0]["error"]


def test_reml_rescue_and_fallback_are_reported(
    planted: pd.DataFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    cells = ea.build_cells(planted)
    fam = ea.ModelFamily(cells)
    original = sm.MixedLM.fit

    def lbfgs_fails(self: sm.MixedLM, *args: object, **kwargs: object) -> object:
        if kwargs.get("method") == ["lbfgs"]:
            raise np.linalg.LinAlgError("Singular matrix")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(sm.MixedLM, "fit", lbfgs_fails)
    rescued = ea.reml_check(planted, cells, fam)
    assert rescued["fitted"] and [a["method"] for a in rescued["attempts"]] == ["lbfgs", "powell"]
    assert any("rescued" in note for note in ea.reml_notes(rescued))

    def always_fails(self: object, *args: object, **kwargs: object) -> None:
        raise np.linalg.LinAlgError("Singular matrix")

    monkeypatch.setattr(sm.MixedLM, "fit", always_fails)
    failed = ea.reml_check(planted, cells, fam)
    assert failed["fitted"] is False and failed["degraded"]["status"] == "failed"
    assert any("stand in" in note for note in ea.reml_notes(failed))
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    from microgrowagents.failures import DegradedOperationError

    with pytest.raises(DegradedOperationError):
        ea.reml_check(planted, cells, fam)
