"""Contract tests for the composite-variable follow-up to the exploratory ANOVA.

The plan of record is provenance/exploratory/anova_composite_followup_v1.yaml. These tests
use synthetic designs only; none of them reads an experimental response.
"""

from __future__ import annotations

import io
import itertools
from typing import Any

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from microgrowagents.analysis import exploratory_anova as ea
from microgrowagents.analysis import exploratory_composite as ec

LOW = np.array([0.5, 1.0, 0.0002, 0.4, 15.0, 0.00005])
HIGH = np.array([50.0, 100.0, 0.1, 150.0, 500.0, 0.005])
CONTROL_LEVELS = (25.0, 50.0, 0.001, 15.0, 125.0, 0.001)


def _design(seed: int = 0, plates: tuple[int, ...] = (18, 17, 17, 17)) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = sum(plates)
    ranks = rng.random((n, 6)).argsort(axis=0).argsort(axis=0)
    x = LOW * (HIGH / LOW) ** ((ranks + rng.random((n, 6))) / n)
    rows, k = [], 0
    for plate, size in enumerate(plates, start=1):
        for _ in range(size):
            rows.append({"condition": f"MPOB_{k + 1:03d}", "plate": plate, **dict(zip(ea.FACTORS, x[k]))})
            k += 1
        rows.append({"condition": ea.CONTROL, "plate": plate, **dict(zip(ea.FACTORS, CONTROL_LEVELS))})
    return pd.DataFrame(rows)


def _wells(design: pd.DataFrame, cell_y: np.ndarray, *, seed: int = 1, well_sd: float = 0.05) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for i, row in design.reset_index(drop=True).iterrows():
        for w in range(4):
            pos = 4 * (i % 19) + w
            rows.append({**row.to_dict(), "well": f"{'ABCDEFGH'[pos // 12]}{pos % 12 + 1:02d}",
                         "y": cell_y[i] + rng.normal(0, well_sd)})
    return pd.DataFrame(rows)


def _planted(kind: str, seed: int = 2) -> pd.DataFrame:
    """Additive-plus-quadratic surface with a planted composite or product term."""
    design = _design()
    cells = design.assign(is_control=design.condition == ea.CONTROL)
    z = ea.factor_scores(cells)
    comp = ec.with_composites(cells)
    rng = np.random.default_rng(seed)
    y = 0.4 * z.Phosphate - 0.3 * z.Methanol - 0.2 * z.Methanol**2 + 0.05 * design.plate.to_numpy()
    if kind == "C2":
        y = y + 0.5 * comp["comp:logCN"] - 0.35 * comp["comp:logCN2"]
    elif kind == "product":
        y = y + 0.5 * z.Phosphate * z.NH4
    y = np.asarray(y, float) + rng.normal(0, 0.12, len(design))
    return _wells(design, y)


def _zs(v: np.ndarray, designed: np.ndarray) -> np.ndarray:
    v = np.asarray(v, float)
    return (v - v[designed].mean()) / v[designed].std(ddof=1)


def _independent(cells: pd.DataFrame) -> dict[str, np.ndarray]:
    """MQ, M3, the 15 products and the five composite columns, built here from scratch."""
    designed = ~cells.is_control.to_numpy(bool)
    z = np.column_stack([_zs(cells[f].to_numpy(float), designed) for f in ea.FACTORS])
    base = [np.ones(len(cells))] + [(cells.plate == p).to_numpy(float)
                                    for p in sorted(cells.plate.unique())[1:]]
    mq = np.column_stack([*base, z, z**2])
    ints = np.column_stack([z[:, i] * z[:, j] for i, j in itertools.combinations(range(6), 2)])
    P, N, S, M = (cells[f].to_numpy(float) for f in ("Phosphate", "NH4", "Succinate", "Methanol"))
    z_s = _zs(3 * P + 3 * N + 3 * S + M, designed)
    z_cn = _zs(np.log10((M + S) / N), designed)
    z_np = _zs(np.log10(N / P), designed)
    comp = {"comp:S2": z_s**2, "comp:logCN": z_cn, "comp:logCN2": z_cn**2,
            "comp:logNP": z_np, "comp:logNP2": z_np**2}
    return {"MQ": mq, "M3": np.hstack([mq, ints]), "ints": ints, **comp}


def _hat(A: np.ndarray) -> np.ndarray:
    return np.asarray(A @ np.linalg.pinv(A))


def _rss(A: np.ndarray, y: np.ndarray) -> float:
    r = y - _hat(A) @ y
    return float(r @ r)


# --- composites ------------------------------------------------------------------------------


def test_composite_definitions_and_coding() -> None:
    design = _design()
    cells = design.assign(is_control=design.condition == ea.CONTROL)
    bases = ec.composite_bases(cells)
    row = cells.iloc[0]
    assert bases.S.iloc[0] == pytest.approx(3 * row.Phosphate + 3 * row.NH4 + 3 * row.Succinate + row.Methanol)
    assert bases.logCN.iloc[0] == pytest.approx(np.log10((row.Methanol + row.Succinate) / row.NH4))
    assert bases.logNP.iloc[0] == pytest.approx(np.log10(row.NH4 / row.Phosphate))
    comp = ec.with_composites(cells)
    designed = ~cells.is_control.to_numpy()
    z_cn = comp["comp:logCN"].to_numpy()
    assert z_cn[designed].mean() == pytest.approx(0, abs=1e-12)
    assert z_cn[designed].std(ddof=1) == pytest.approx(1)
    assert np.allclose(comp["comp:logCN2"], z_cn**2), "squares are not re-centred"


def test_osmolarity_square_lies_inside_the_interaction_span_and_ratios_do_not() -> None:
    cells = ea.build_cells(_planted("C2"))
    span = ec.design_only(cells)["span"].set_index("term")
    assert span.loc["comp:S2", "r2_on_M3"] == pytest.approx(1.0)
    assert span.loc["comp:S2", "r2_on_MQ"] < 1.0
    assert span.loc["comp:logCN", "r2_on_M3"] < 0.999


def test_models_nest_where_the_plan_says(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    assert d.p("MQ_C1") == d.p("MQ") + 1 and d.p("MQ_C2") == d.p("MQ") + 2
    assert d.p("MQ_C123") == d.p("MQ") + 5 and d.p("M3") == d.p("MQ") + 15
    y = cells.y.to_numpy()
    assert d.rss("MQ_C1", y) >= d.rss("M3", y) - 1e-9


# --- tests and labels ---------------------------------------------------------------------


@pytest.fixture(scope="module")
def planted_c2() -> pd.DataFrame:
    return _planted("C2")


def test_composite_f_test_matches_statsmodels(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    y = cells.y.to_numpy()
    table = ec.composite_tests(d, y).set_index("model")
    full = sm.OLS(y, d.X("MQ_C2")).fit()
    f, p, df = full.compare_f_test(sm.OLS(y, d.X("MQ")).fit())
    assert table.loc["MQ_C2", "F"] == pytest.approx(f) and table.loc["MQ_C2", "p"] == pytest.approx(p)
    assert table.loc["MQ_C2", "df_num"] == df == 2
    assert np.allclose(table.p_holm, ea.holm(table.p))
    share = (d.rss("MQ", y) - d.rss("MQ_C2", y)) / (d.rss("MQ", y) - d.rss("M3", y))
    assert table.loc["MQ_C2", "captured_share"] == pytest.approx(share)
    resid = ec.residual_beyond_c1(d, y)
    assert resid["df_num"] == 14


def test_planted_carbon_to_nitrogen_composite_is_recovered(planted_c2: pd.DataFrame) -> None:
    result = ec.analyse(planted_c2, B=199, cv_repeats=3, outlier=None)
    labels = result.labels.set_index("model").label
    assert labels.loc["MQ_C2"] == "accounts_for_non_additivity_exploratory"
    assert set(labels) <= set(ec.LABELS)


def test_a_planted_product_is_not_credited_to_carbon_to_nitrogen() -> None:
    result = ec.analyse(_planted("product"), B=199, cv_repeats=3, outlier=None)
    labels = result.labels.set_index("model").label
    assert labels.loc["MQ_C2"] != "accounts_for_non_additivity_exploratory"


def test_decision_rule() -> None:
    row = {"p_holm": 0.01, "captured_share": 0.7}
    assert ec.label(row, cv_ci_low=-0.01, survives_outlier=True) == "accounts_for_non_additivity_exploratory"
    assert ec.label(row, cv_ci_low=0.02, survives_outlier=True) == "partial"
    assert ec.label(row, cv_ci_low=-0.01, survives_outlier=False) == "partial"
    assert ec.label({"p_holm": 0.01, "captured_share": 0.4}, cv_ci_low=-1, survives_outlier=True) == "partial"
    assert ec.label({"p_holm": 0.2, "captured_share": 0.9}, cv_ci_low=-1, survives_outlier=True) == "not_supported"
    assert ec.label(row, cv_ci_low=-0.01, survives_outlier=None) == "accounts_for_non_additivity_exploratory"
    for forbidden in ("no effect", "no interaction", "small, if any"):
        assert all(forbidden not in name for name in ec.LABELS)


def test_robust_wald_matches_hc2_for_one_term(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    y = cells.y.to_numpy()
    wald = ec.robust_wald(d, y, "MQ_C1")
    fit = d.fit("MQ_C1", y)
    j = list(fit.names).index("cov:comp:S2")
    assert wald["F"] == pytest.approx((fit.beta[j] / fit.robust_se("HC2")[j]) ** 2)


def test_cv_reuses_the_parent_folds(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    y = cells.y.to_numpy()
    cv = ec.cross_validate(d, y, repeats=2)
    parent = ea.cross_validate(ea.ModelFamily(cells), y, repeats=2)
    for model in ("MQ", "M3"):
        assert np.allclose(cv.predictions[model], parent.predictions[model], equal_nan=True)


def test_random_composite_baseline_is_deterministic_and_bounded(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    y = cells.y.to_numpy()
    a = ec.random_composite_baseline(cells, y, n_sets=50, seed=3)
    b = ec.random_composite_baseline(cells, y, n_sets=50, seed=3)
    assert a.equals(b) and len(a) > 40
    assert (a.captured_share > -1e-9).all()
    # the planted composite itself must beat most random composite sets
    d = ec.designs(cells)
    real = ec.composite_tests(d, y).set_index("model").loc["MQ_C123", "captured_share"]
    assert (a.captured_share < real).mean() > 0.8


# --- review findings (#1241, #1243) ----------------------------------------------------------


def test_composite_bases_refuse_non_finite_ratios() -> None:
    design = _design()
    cells = design.assign(is_control=design.condition == ea.CONTROL)
    cells.loc[0, "Phosphate"] = 0.0
    with pytest.raises(ValueError, match="finite"):
        ec.composite_bases(cells)


def test_captured_share_is_nan_when_there_is_no_interaction_sum_of_squares() -> None:
    design = _design()
    cells = ea.build_cells(_wells(design, np.zeros(len(design)), well_sd=0.0).assign(y=0.0))
    d = ec.designs(cells)
    y = 0.3 * d.X("MQ")[:, -1] + 1.0  # inside the MQ span, so RSS(MQ) = RSS(M3) = 0
    table = ec.composite_tests(d, y)
    assert table.captured_share.isna().all()
    assert ec.captured_share(1.0, 1.0, 1.0) != ec.captured_share(1.0, 1.0, 1.0)  # NaN
    assert ec.captured_share(2.0, 1.0, 0.0) == pytest.approx(0.5)


def test_residual_beyond_c1_matches_statsmodels(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    y = cells.y.to_numpy()
    resid = ec.residual_beyond_c1(d, y)
    f, p, df = sm.OLS(y, d.X("M3")).fit().compare_f_test(sm.OLS(y, d.X("MQ_C1")).fit())
    assert resid["F"] == pytest.approx(f) and resid["p"] == pytest.approx(p)
    assert resid["df_num"] == df == 14 and resid["df_den"] == d.n - d.p("M3")


def test_robust_wald_matches_statsmodels_hc2_for_several_terms(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    y = cells.y.to_numpy()
    for model, q in (("MQ_C2", 2), ("MQ_C123", 5)):
        wald = ec.robust_wald(d, y, model)
        names = d.names(model)
        R = np.zeros((q, len(names)))
        for row, j in enumerate(i for i, n in enumerate(names) if n.startswith("cov:comp:")):
            R[row, j] = 1.0
        ref = sm.OLS(y, d.X(model)).fit(cov_type="HC2").wald_test(R, use_f=True, scalar=True)
        assert wald["df_num"] == q
        assert wald["F"] == pytest.approx(float(ref.statistic))
        assert wald["df_den"] == d.n - d.p(model)
        assert wald["p"] == pytest.approx(float(ref.pvalue))


def test_label_uses_the_interval_against_m3(
    planted_c2: pd.DataFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = ec.analyse(planted_c2, B=199, cv_repeats=3, outlier=None)
    paired = result.paired.set_index("comparison")
    for row in result.labels.itertuples():
        assert row.cv_d_vs_m3_ci_low == paired.loc[f"{row.model} minus M3", "ci_low"]
    real = ea.cv_paired

    def intervals(m3_low: float, mq_low: float) -> Any:
        def cv_paired(cv: ea.CVResult, cells: pd.DataFrame, *, B: int, seed: int, a: str, b: str) -> Any:
            return {**real(cv, cells, B=B, seed=seed, a=a, b=b),
                    "ci_low": m3_low if b == "M3" else mq_low}
        return cv_paired

    # only the interval against M3 crosses 0: the label must follow it, not the one against MQ
    monkeypatch.setattr(ea, "cv_paired", intervals(m3_low=0.1, mq_low=-0.1))
    labels = ec.analyse(planted_c2, B=99, cv_repeats=1, outlier=None).labels.set_index("model")
    assert labels.loc["MQ_C2", "label"] == "partial"
    monkeypatch.setattr(ea, "cv_paired", intervals(m3_low=-0.1, mq_low=0.1))
    labels = ec.analyse(planted_c2, B=99, cv_repeats=1, outlier=None).labels.set_index("model")
    assert labels.loc["MQ_C2", "label"] == "accounts_for_non_additivity_exploratory"


def test_outlier_sensitivity_is_run_and_feeds_the_label(
    planted_c2: pd.DataFrame, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = ec.analyse(planted_c2, B=199, cv_repeats=3, outlier="MPOB_009")
    sens = result.sensitivity
    assert set(sens.fit) == {"MPOB_009_excluded"}
    assert (sens.n_cells == len(result.cells) - 1).all()
    labels = result.labels.set_index("model")
    assert bool(labels.loc["MQ_C2", "survives_outlier"]) is True
    assert labels.loc["MQ_C2", "label"] == "accounts_for_non_additivity_exploratory"
    with pytest.raises(ValueError, match="not in these cells"):
        ec.analyse(planted_c2, B=99, cv_repeats=1, outlier="MPOB_999")

    real = ec._sensitivity_tests

    def lost(name: str, cells: pd.DataFrame, d: ec.CompositeDesigns) -> pd.DataFrame:
        return real(name, cells, d).assign(p=0.5)

    monkeypatch.setattr(ec, "_sensitivity_tests", lost)
    labels = ec.analyse(planted_c2, B=199, cv_repeats=3, outlier="MPOB_009").labels.set_index("model")
    assert labels.loc["MQ_C2", "label"] == "partial"
    assert not labels.loc["MQ_C2", "survives_outlier"]


def test_canary_leaves_unplanted_composites_unlabelled(planted_c2: pd.DataFrame) -> None:
    labels = ec.analyse(planted_c2, B=199, cv_repeats=3, outlier="MPOB_009").labels.set_index("model").label
    assert labels.loc["MQ_C2"] == "accounts_for_non_additivity_exploratory"
    for unplanted in ("MQ_C1", "MQ_C3"):
        assert labels.loc[unplanted] != "accounts_for_non_additivity_exploratory"


def test_union_diagnostic_splits_the_gain_by_the_interaction_span(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    y = cells.y.to_numpy()
    table = ec.union_diagnostic(d, y).set_index("model")
    # S^2 lies inside the interaction span: no union df, all of its gain inside
    assert table.loc["MQ_C1", "union_df_num"] == 0 and np.isnan(table.loc["MQ_C1", "union_F"])
    assert table.loc["MQ_C1", "gain_share_inside_span"] == pytest.approx(1.0)
    assert table.loc["MQ_C123", "union_df_num"] == 4
    assert table.loc["MQ_C123", "union_df_den"] == d.n - d.p("M3") - 4
    # the planted carbon-to-nitrogen effect reaches beyond the 15 products
    assert table.loc["MQ_C2", "union_p"] < 0.05
    assert 0 <= table.loc["MQ_C2", "gain_share_inside_span"] < 1
    ind = _independent(cells)
    for model in ec.TESTED:
        X = np.hstack([ind["MQ"], np.column_stack([ind[t] for t in ec.COMPOSITE_MODELS[model]])])
        gain = (_hat(X) - _hat(ind["MQ"])) @ y
        inside = _hat(ind["M3"]) @ gain
        expected = float(inside @ inside) / float(gain @ gain)
        assert table.loc[model, "gain_share_inside_span"] == pytest.approx(expected, rel=1e-7)
        assert table.loc[model, "gain_ss"] == pytest.approx(float(gain @ gain), rel=1e-7)
    full = sm.OLS(y, np.hstack([d.X("M3"), d.cells[list(ec.COMPOSITE_TERMS["C2"])].to_numpy()])).fit()
    f, p, _ = full.compare_f_test(sm.OLS(y, d.X("M3")).fit())
    assert table.loc["MQ_C2", "union_F"] == pytest.approx(f)


def test_span_share_inside_the_interactions() -> None:
    cells = ea.build_cells(_planted("C2"))
    table = ec.span_inside_interactions(cells).set_index("term")
    assert table.loc["comp:S2", "share_beyond_MQ_inside_interactions"] == pytest.approx(1.0)
    ind = _independent(cells)
    resid_mq = np.eye(len(cells)) - _hat(ind["MQ"])
    ints = resid_mq @ ind["ints"]           # the 15 products after MQ
    for term in ec.ALL_TERMS:
        r = resid_mq @ ind[term]            # the term after MQ
        fitted = _hat(ints) @ r             # regress it on the products after MQ
        expected = float(fitted @ fitted) / float(r @ r)
        assert table.loc[term, "share_beyond_MQ_inside_interactions"] == pytest.approx(expected, rel=1e-7)
    assert table.loc["comp:logCN", "share_beyond_MQ_inside_interactions"] < 1


#: random_composite_baseline(cells, y, n_sets=50, seed=3) on _planted("C2"), computed with the
#: 0e2ee2a implementation of the module and of its parent (exported with `git archive`).
GOLDEN_DEFAULT_SHARES = (
    0.32268560399256, 0.22484063119520295, 0.10554845193074427, 0.17458245640768544,
    0.32447946056398713, 1.1355756324406188, 0.2217611393630574, 1.110265574904196,
    0.2201451137804399, 0.1506097875979835, 0.5686373436060345, 0.1431118121516618,
    0.23321951584815748, 0.07513260100398415, 1.1246164911814758, 0.31791188189650055,
    0.4936041069146687, 0.09148846032311117, 0.10834944752773548, 0.41653031541168634,
    0.3954260897630911, 0.7268348453846455, 0.1944898645391685, 1.1267895644295165,
    0.24462053034462025, 0.3745827196378099, 0.40462460014904644, 0.18627888135717272,
    0.3054766615190844, 0.7676318130802239, 0.2656194689587904, 0.2363232940266179,
    1.16928082028651, 0.13280221497691763, 0.6294727304091228, 0.4323484022586806,
    1.1470629688358902, 0.6742037469186588, 0.30212166829346065, 0.15656620879563724,
    1.116826891500116, 0.39574249581765647, 0.1577391188521904, 0.19628295107508303,
    0.3630063223882159, 0.244021419452109, 1.110100834689569, 0.13322242136045778,
    0.32797608532884187, 0.14778806837459998,
)


def test_random_baseline_can_be_restricted_to_the_constraint_factors(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    y = cells.y.to_numpy()
    default = ec.random_composite_baseline(cells, y, n_sets=50, seed=3)
    # golden values: the 0e2ee2a implementation (the one that wrote the recorded all-factor
    # baseline) on this design, n_sets=50, seed=3
    assert default.set.tolist() == list(range(50))
    assert np.allclose(default.captured_share, GOLDEN_DEFAULT_SHARES, rtol=1e-10, atol=0)
    explicit = ec.random_composite_baseline(cells, y, n_sets=50, seed=3, factors=ea.FACTORS)
    assert default.equals(explicit)
    restricted = ec.random_composite_baseline(cells, y, n_sets=30, seed=3, factors=ec.CONSTRAINT_FACTORS)
    assert not restricted.equals(default)
    assert set(ec.CONSTRAINT_FACTORS) == {"Phosphate", "NH4", "Succinate", "Methanol"}
    with pytest.raises(ValueError):
        ec.random_composite_baseline(cells, y, n_sets=3, factors=("Phosphate", "NH4", "Co"))


def test_operating_characteristics_are_deterministic_and_complete(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    truths = ec.truth_surfaces(cells)
    assert set(truths) == set(ec.TRUTHS)
    assert "null" not in ec.TRUTHS, "a pandas NA token would read back as NaN"
    assert np.allclose(truths["zero_surface"], 0)
    run = dict(n_sims=2, seed=5, B=99, cv_repeats=1, outlier="MPOB_009")
    a = ec.operating_characteristics(planted_c2, cells, **run)
    b = ec.operating_characteristics(planted_c2, cells, **run)
    pd.testing.assert_frame_equal(a, b)
    assert len(a) == len(ec.TRUTHS) * 2 * len(ec.TESTED)
    assert set(a.label) <= set(ec.LABELS)
    assert {"truth", "sim", "model", "p_holm", "captured_share", "parent_interaction_p"} <= set(a.columns)
    rates = ec.label_rates(a)
    assert set(rates.truth) == set(ec.TRUTHS) and (rates.n_sims == 2).all()
    assert np.allclose(rates[[f"rate_{lab}" for lab in ec.LABELS]].sum(axis=1), 1.0)
    back = pd.read_csv(io.StringIO(rates.to_csv(sep="\t", index=False)), sep="\t")
    assert set(back.truth) == set(ec.TRUTHS), "truth labels must survive a default read_csv"


def test_truth_surfaces_have_the_structure_they_claim(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    truths = ec.truth_surfaces(cells)
    ind = _independent(cells)
    y = cells.y.to_numpy(float)
    fitted = sm.OLS(y, ind["M3"]).fit().fittedvalues
    assert np.allclose(truths["fitted_M3"], fitted, atol=1e-9)
    for name in ("product_Succinate_Methanol", "product_Phosphate_NH4", "product_Co_PQQ"):
        t = truths[name]
        assert _rss(ind["M3"], t) < 1e-20 * float(t @ t), f"{name} lies in span(M3)"
        assert _rss(ind["MQ"], t) > 0.05 * float(t @ t), f"{name} is not additive"
    # the additive truth is exactly additive on the log scale: no log-scale interaction SS
    designed = ~cells.is_control.to_numpy(bool)
    zlog = np.column_stack([_zs(np.log10(cells[f].to_numpy(float)), designed) for f in ea.FACTORS])
    log_additive = np.column_stack([ind["MQ"][:, : ind["MQ"].shape[1] - 12], zlog])
    t = truths["additive_log_NP"]
    assert _rss(log_additive, t) < 1e-20 * float(t @ t)
    assert _rss(ind["MQ"], t) > 1e-4 * float(t @ t), "but not inside the linear-scale MQ"


def test_zero_surface_is_rarely_labelled(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    cell_sd, well_sd = ec.noise_scale(cells)
    rows = ec.simulate_labels(planted_c2, cells, np.zeros(len(cells)), n_sims=20,
                              rng=np.random.default_rng(11), cell_sd=cell_sd, well_sd=well_sd,
                              B=99, cv_repeats=2, outlier=None)
    runs = pd.DataFrame(rows)
    c123 = runs[runs.model == "MQ_C123"]
    assert len(c123) == 20
    assert (c123.label == "accounts_for_non_additivity_exploratory").mean() <= 0.1
    assert (c123.parent_interaction_p < ea.ALPHA).mean() <= 0.2


def test_noise_scale_matches_a_hand_computation(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    groups = planted_c2.groupby(["condition", "plate"]).y
    within = float((groups.transform("mean").rsub(planted_c2.y) ** 2).sum()
                   / (groups.size() - 1).sum())
    ind = _independent(cells)
    ms = sm.OLS(cells.y.to_numpy(float), ind["M3"]).fit().mse_resid
    cell_sd, well_sd = ec.noise_scale(cells)
    assert well_sd == pytest.approx(np.sqrt(within), rel=1e-9)
    assert cell_sd == pytest.approx(np.sqrt(ms - within / 4), rel=1e-9)
    # the simulated wells reproduce both noise components
    rng = np.random.default_rng(4)
    resid_within, cell_dev = [], []
    for _ in range(100):
        sim = ec.simulate_wells(planted_c2, cells, np.zeros(len(cells)), cell_sd=cell_sd,
                                well_sd=well_sd, rng=rng)
        g = sim.groupby(["condition", "plate"]).y
        resid_within.append((sim.y - g.transform("mean")).to_numpy())
        cell_dev.append(g.mean().to_numpy())
    w = np.concatenate(resid_within)
    dof = 100 * len(cells) * 3
    assert np.sqrt((w**2).sum() / dof) == pytest.approx(well_sd, rel=0.03)
    assert np.concatenate(cell_dev).std() == pytest.approx(np.sqrt(cell_sd**2 + well_sd**2 / 4), rel=0.04)


def test_simulated_wells_keep_the_design_and_noise_scale(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    mu = np.zeros(len(cells))
    sim = ec.simulate_wells(planted_c2, cells, mu, cell_sd=0.0, well_sd=0.0, rng=np.random.default_rng(0))
    assert sim.drop(columns="y").equals(planted_c2.drop(columns="y")) and (sim.y == 0).all()
    mu = np.arange(len(cells), dtype=float)
    sim = ec.simulate_wells(planted_c2, cells, mu, cell_sd=0.0, well_sd=0.0, rng=np.random.default_rng(0))
    assert np.allclose(ea.build_cells(sim).y, mu)


def test_agreement_is_not_applicable_without_a_sign() -> None:
    table = pd.DataFrame(
        [dict(endpoint=e, model=m, label="not_supported", sign=s)
         for e in ("E1", "E4") for m, s in (("MQ_C1", 1.0), ("MQ_C123", np.nan))]
    )
    out = ec.agreement_with_e1(table).set_index(["endpoint", "model"])
    assert out.loc[("E4", "MQ_C1"), "agrees_with_E1"] == "yes"
    assert out.loc[("E4", "MQ_C123"), "agrees_with_E1"] == "not_applicable"
    assert out.loc[("E4", "MQ_C123"), "label_agrees_with_E1"] == "yes"
    assert out.loc[("E1", "MQ_C1"), "agrees_with_E1"] == "reference"


@pytest.mark.parametrize(
    ("e1", "e4", "expected"),
    [
        (("accounts_for_non_additivity_exploratory", np.nan), ("not_supported", np.nan), "no"),
        (("partial", 1.0), ("not_supported", 1.0), "no"),
        (("partial", 1.0), ("not_supported", np.nan), "no"),
        (("not_supported", 1.0), ("not_supported", -1.0), "no"),
        (("not_supported", 1.0), ("not_supported", 1.0), "yes"),
        (("not_supported", np.nan), ("not_supported", np.nan), "not_applicable"),
    ],
)
def test_agreement_is_no_whenever_the_labels_differ(
    e1: tuple[str, float], e4: tuple[str, float], expected: str
) -> None:
    table = pd.DataFrame([dict(endpoint="E1", model="MQ_C123", label=e1[0], sign=e1[1]),
                          dict(endpoint="E4", model="MQ_C123", label=e4[0], sign=e4[1])])
    out = ec.agreement_with_e1(table).set_index("endpoint")
    assert out.loc["E4", "agrees_with_E1"] == expected


# --- m6: zero-denominator guards in every share ---------------------------------------------


def _inside_mq(cells: pd.DataFrame, k: int) -> list[np.ndarray]:
    X = ec.designs(cells).X("MQ")
    rng = np.random.default_rng(0)
    return [X @ rng.normal(size=X.shape[1]) for _ in range(k)]


def test_random_baseline_share_is_nan_for_responses_inside_the_mq_span(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    for y in _inside_mq(cells, 20):
        shares = ec.random_composite_baseline(cells, y, n_sets=3, seed=1).captured_share
        assert shares.isna().all(), shares.tolist()


def test_union_gain_share_is_nan_for_responses_inside_the_mq_span(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    d = ec.designs(cells)
    for y in _inside_mq(cells, 5):
        table = ec.union_diagnostic(d, y)
        assert table.gain_share_inside_span.isna().all(), table.gain_share_inside_span.tolist()
        assert table.gain_share_outside_span.isna().all()


# --- second specificity review (#1248, #1249, #1250) --------------------------------------


def test_noise_scale_can_exclude_a_condition(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    keep_wells = planted_c2[planted_c2.condition != "MPOB_009"]
    groups = keep_wells.groupby(["condition", "plate"]).y
    within = float((groups.transform("mean").rsub(keep_wells.y) ** 2).sum() / (groups.size() - 1).sum())
    kept = cells[cells.condition != "MPOB_009"].reset_index(drop=True)
    ms = sm.OLS(kept.y.to_numpy(float), _independent(kept)["M3"]).fit().mse_resid
    cell_sd, well_sd = ec.noise_scale(cells, exclude="MPOB_009")
    assert well_sd == pytest.approx(np.sqrt(within), rel=1e-9)
    assert cell_sd == pytest.approx(np.sqrt(ms - within / 4), rel=1e-9)
    assert ec.noise_scale(cells, exclude=None) == ec.noise_scale(cells)
    with pytest.raises(ValueError, match="not in these cells"):
        ec.noise_scale(cells, exclude="MPOB_999")


def test_outlier_residual_decomposition(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    y = cells.y.to_numpy(float)
    X = _independent(cells)["M3"]
    fit = sm.OLS(y, X).fit()
    infl = fit.get_influence()
    i = int(np.flatnonzero(cells.condition == "MPOB_009")[0])
    keep = (cells.condition != "MPOB_009").to_numpy()
    rss_without = sm.OLS(y[keep], X[keep]).fit().ssr
    out = ec.outlier_residual(cells, "MPOB_009")
    assert out["residual"] == pytest.approx(fit.resid[i])
    assert out["leverage"] == pytest.approx(infl.hat_matrix_diag[i])
    assert out["standardized_residual"] == pytest.approx(infl.resid_studentized_internal[i])
    assert out["rss"] == pytest.approx(fit.ssr) and out["rss_without"] == pytest.approx(rss_without)
    assert out["share_of_rss"] == pytest.approx((fit.ssr - rss_without) / fit.ssr)
    assert out["ms_without"] == pytest.approx(rss_without / (keep.sum() - X.shape[1]))


def test_single_product_shares_against_independent_fits(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    table = ec.single_product_shares(cells).set_index("product")
    assert len(table) == 15 and set(table.index) == {f"{a}:{b}" for a, b in ea.PAIRS}
    ind = _independent(cells)
    designed = ~cells.is_control.to_numpy(bool)
    comps = {m: np.column_stack([ind[t] for t in ec.COMPOSITE_MODELS[m]]) for m in ec.TESTED}
    for a, b in ea.PAIRS:
        t = _zs(cells[a].to_numpy(float), designed) * _zs(cells[b].to_numpy(float), designed)
        base = _rss(ind["MQ"], t)
        for model in ec.TESTED:
            expected = (base - _rss(np.hstack([ind["MQ"], comps[model]]), t)) / base
            assert table.loc[f"{a}:{b}", f"share_{model}"] == pytest.approx(expected, rel=1e-7, abs=1e-10)
    assert ((table.share_MQ_C123 >= -1e-12) & (table.share_MQ_C123 <= 1 + 1e-12)).all()


def test_direction_averaged_share_matches_random_directions(planted_c2: pd.DataFrame) -> None:
    from scipy.linalg import orth

    cells = ea.build_cells(planted_c2)
    out = ec.direction_averaged_share(cells)
    assert out["interaction_dim"] == 15 and out["composite_dim"] == 5
    assert len(out["principal_cosines_squared"]) == 5
    ind = _independent(cells)
    resid_mq = np.eye(len(cells)) - _hat(ind["MQ"])
    basis = orth(resid_mq @ ind["ints"])
    comp = resid_mq @ np.column_stack([ind[t] for t in ec.ALL_TERMS])
    h = _hat(comp)
    rng = np.random.default_rng(8)
    u = basis @ rng.normal(size=(15, 4000))
    shares = np.einsum("ij,ij->j", u, h @ u) / np.einsum("ij,ij->j", u, u)
    assert out["mean_share"] == pytest.approx(shares.mean(), abs=0.01)


def test_truth_decomposition_against_independent_fits(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    table = ec.truth_decomposition(cells).set_index("truth")
    assert set(table.index) == set(ec.TRUTHS)
    truths = ec.truth_surfaces(cells)
    ind = _independent(cells)
    for name in ("product_Phosphate_NH4", "product_Co_PQQ", "fitted_M3"):
        assert table.loc[name, "removed_by_M3"] == pytest.approx(1.0)
    assert np.isnan(table.loc["zero_surface", "removed_by_MQ_C123"])
    t = truths["additive_log_NP"]
    base = _rss(ind["MQ"], t)
    c3 = np.column_stack([ind["comp:logNP"], ind["comp:logNP2"]])
    assert table.loc["additive_log_NP", "removed_by_MQ_C3"] == pytest.approx(
        (base - _rss(np.hstack([ind["MQ"], c3]), t)) / base, rel=1e-7)
    assert table.loc["additive_log_NP", "removed_by_M3"] == pytest.approx((base - _rss(ind["M3"], t)) / base, rel=1e-7)
    assert table.loc["additive_log_NP", "corr_with_logNP"] == pytest.approx(np.corrcoef(t, ind["comp:logNP"])[0, 1])
    assert table.loc["additive_log_NP", "ss_beyond_MQ"] == pytest.approx(base, rel=1e-7)


def test_osmolarity_forms(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    y = cells.y.to_numpy(float)
    table = ec.osmolarity_forms(cells, y)
    assert len(table) == 60 and not table.duplicated(["factors", "weight_one"]).any()
    assert table.is_C1.sum() == 1
    c1 = table[table.is_C1].iloc[0]
    assert c1.factors == "Phosphate+NH4+Succinate+Methanol" and c1.weight_one == "Methanol"
    real = ec.composite_tests(ec.designs(cells), y).set_index("model").loc["MQ_C1", "captured_share"]
    assert c1.captured_share == pytest.approx(real, rel=1e-9)
    ind = _independent(cells)
    designed = ~cells.is_control.to_numpy(bool)
    row = table[(table.factors == "NH4+Co+Methanol+PQQ") & (table.weight_one == "Co")].iloc[0]
    s = 3 * cells.NH4 + cells.Co + 3 * cells.Methanol + 3 * cells.PQQ
    sq: np.ndarray = _zs(s.to_numpy(float), designed) ** 2
    rss_mq, rss_m3 = _rss(ind["MQ"], y), _rss(ind["M3"], y)
    expected = (rss_mq - _rss(np.column_stack([ind["MQ"], sq]), y)) / (rss_mq - rss_m3)
    assert row.captured_share == pytest.approx(expected, rel=1e-7)


def _c123_form_draws(n_sets: int, seed: int) -> set[int]:
    """Replays the restricted baseline's draws and returns the ids that rebuild C123's form."""
    f = ec.CONSTRAINT_FACTORS
    rng = np.random.default_rng(seed)
    hits = set()
    for k in range(n_sets):
        subset = rng.choice(4, 4, replace=False)
        weights = rng.permutation((3.0, 3.0, 3.0, 1.0))
        a, b, c = rng.choice(4, 3, replace=False)
        d_, e = rng.choice(4, 2, replace=False)
        one = f[int(subset[int(np.flatnonzero(weights == 1.0)[0])])]
        cn = {f[a], f[b]} == {"Methanol", "Succinate"} and f[c] == "NH4"
        n_p = {f[d_], f[e]} == {"NH4", "Phosphate"}
        if one == "Methanol" and cn and n_p:
            hits.add(k)
    return hits


def test_same_span_draws_are_flagged_and_tie_with_the_real_set(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    y = cells.y.to_numpy(float)
    plain = ec.random_composite_baseline(cells, y, n_sets=20, seed=3)
    assert list(plain.columns) == ["set", "captured_share"], "the recorded format is unchanged"
    table = ec.random_composite_baseline(cells, y, n_sets=900, seed=7, factors=ec.CONSTRAINT_FACTORS,
                                         flag_same_span=True)
    flagged = set(table.set[table.same_span_as_C123])
    assert flagged == _c123_form_draws(900, 7) and len(flagged) > 0
    real = ec.composite_tests(ec.designs(cells), y).set_index("model").loc["MQ_C123", "captured_share"]
    assert np.allclose(table.captured_share[table.same_span_as_C123], real, rtol=1e-9)
    others = table.captured_share[~table.same_span_as_C123]
    assert not np.isclose(others, real, rtol=1e-6).any()


def test_baseline_summary_excludes_copies_and_states_the_tie_rule() -> None:
    table = pd.DataFrame({
        "set": range(8),
        "captured_share": [0.1, 0.5, 0.75, 0.9, 0.75, 0.3, 0.75 * (1 + 1e-12), 0.6],
        "same_span_as_C123": [False, False, False, False, True, False, False, False],
    })
    out = ec.baseline_summary(table, real=0.75)
    assert out["sets"] == 7 and out["excluded_same_span_as_C123"] == 1
    assert out["at_or_above_real"] == pytest.approx(3 / 7)      # 0.75, 0.9 and 0.75(1+1e-12)
    assert out["at_or_above_rule"] == pytest.approx(5 / 7)      # >= 0.5
    assert out["near_ties_rtol_1e-9"] == 2
    assert out["percentile_of_real"] == pytest.approx(100 * 4 / 7)
    assert out["median"] == pytest.approx(0.6)
    assert "tie_rule" in out
    plain = ec.baseline_summary(table.drop(columns="same_span_as_C123"), real=0.75)
    assert plain["sets"] == 8 and plain["excluded_same_span_as_C123"] == 0


def test_elemental_carbon_ratio_and_constant_factors(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    bases = ec.composite_bases(cells, carbon_weights=ec.ELEMENTAL_CARBON)
    row = cells.iloc[3]
    assert bases.logCN.iloc[3] == pytest.approx(np.log10((row.Methanol + 4 * row.Succinate) / row.NH4))
    default = ec.with_composites(cells)
    scaled = ec.with_composites(cells, carbon_weights=(2.5, 2.5))   # a constant factor
    for term in ec.ALL_TERMS:
        assert np.allclose(default[term], scaled[term], rtol=0, atol=1e-12)
    elemental = ec.designs(cells, carbon_weights=ec.ELEMENTAL_CARBON).cells
    assert not np.allclose(elemental["comp:logCN"], default["comp:logCN"])
    assert np.allclose(elemental["comp:logNP"], default["comp:logNP"])


def test_a_form_that_adds_no_rank_gets_no_share(planted_c2: pd.DataFrame) -> None:
    """#1252 N5: a rank-blind QR invents a direction for a column already in span(MQ), the
    artifact behind the review's F = 1.19, so such a form must get NaN rather than a share."""
    cells = ea.build_cells(planted_c2).reset_index(drop=True)
    y = cells.y.to_numpy(float)
    fam = ea.ModelFamily(cells)
    x_mq = fam.X("MQ")
    tss = float(((y - y.mean()) ** 2).sum())
    fit = (fam.rss("MQ", y), fam.rss("M3", y), tss)
    inside = x_mq[:, 3] + 0.5 * x_mq[:, -1]
    assert np.isnan(ec.added_column_share(x_mq, inside, y, *fit))
    outside = inside + np.random.default_rng(0).normal(size=len(y))
    sq = np.column_stack([x_mq, outside])
    expected = (fit[0] - _rss(sq, y)) / (fit[0] - fit[1])
    assert ec.added_column_share(x_mq, outside, y, *fit) == pytest.approx(expected, rel=1e-9)


def test_osmolarity_summary_skips_rank_deficient_forms() -> None:
    table = pd.DataFrame({
        "factors": ["a", "b", "c", "d", "e"], "weight_one": ["x"] * 5,
        "captured_share": [0.2, np.nan, 0.33, 0.5, 0.1], "is_C1": [False, False, True, False, False],
    })
    out = ec.osmolarity_summary(table)
    assert out["rank_deficient_forms"] == 1
    assert out["C1_rank"] == 2 and out["other_forms_at_or_above_C1"] == 1
    assert out["median_form_share"] == pytest.approx(np.median([0.2, 0.33, 0.5, 0.1]))


def test_osmolarity_summary_ranks_c1_among_the_forms() -> None:
    table = pd.DataFrame({
        "factors": ["a", "b", "c", "d", "e"], "weight_one": ["x"] * 5,
        "captured_share": [0.2, 0.4, 0.33, 0.5, 0.33], "is_C1": [False, False, True, False, False],
    })
    out = ec.osmolarity_summary(table)
    assert out["forms"] == 5 and out["C1_share"] == pytest.approx(0.33)
    assert out["C1_rank"] == 3                     # two forms strictly above
    assert out["other_forms_at_or_above_C1"] == 3  # 0.4, 0.5 and the tie at 0.33


def test_an_added_truth_cannot_shift_the_shared_stream(planted_c2: pd.DataFrame) -> None:
    cells = ea.build_cells(planted_c2)
    run = dict(n_sims=2, seed=5, B=99, cv_repeats=1, outlier=None, noise=(0.2, 0.1))
    full = ec.operating_characteristics(planted_c2, cells, **run)
    shared = ec.operating_characteristics(planted_c2, cells, own_stream=False, **run)
    assert list(dict.fromkeys(shared.truth)) == list(ec.SHARED_STREAM_TRUTHS)
    pd.testing.assert_frame_equal(full[full.truth.isin(ec.SHARED_STREAM_TRUTHS)].reset_index(drop=True), shared)
    # an own-stream truth replays from its own generator, whatever else runs
    truths = ec.truth_surfaces(cells)
    for truth, key in ec.OWN_STREAM_TRUTHS.items():
        rows = ec.simulate_labels(planted_c2, cells, truths[truth], n_sims=2,
                                  rng=np.random.default_rng([5, key]), cell_sd=0.2, well_sd=0.1,
                                  B=99, cv_repeats=1, outlier=None)
        expected = pd.DataFrame([{"truth": truth, **r} for r in rows])
        got = full[full.truth == truth].reset_index(drop=True)
        pd.testing.assert_frame_equal(got, expected)
    # the explicit noise is the one used: zero noise reproduces the truth's cell means
    sim = ec.simulate_wells(planted_c2, cells, truths["product_Co_PQQ"], cell_sd=0.0, well_sd=0.0,
                            rng=np.random.default_rng(0))
    assert np.allclose(ea.build_cells(sim).y, truths["product_Co_PQQ"])
