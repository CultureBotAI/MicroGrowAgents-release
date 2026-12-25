"""Contract tests for the design-only evaluation of the two executed designs (post hoc).

The plan of record is provenance/exploratory/v10_design_evaluation_v1.yaml; these tests pin
its ``tests.known_answers`` on synthetic designs only. None of them reads an executed matrix,
a pool file or a plate layout. Non-integer known answers are asserted within relative
tolerance 1e-12 (absolute 1e-12 when the answer is 0) and integer counts exactly, as the
plan's ``tests.tolerance`` requires.
"""

from __future__ import annotations

import hashlib
import itertools
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from scipy.stats import qmc
from statsmodels.stats.proportion import proportion_confint

from microgrowagents.analysis import design_evaluation as de
from microgrowagents.utils.design_constraints import create_mp_medium_filter
from microgrowagents.utils.maxpro_optblock import MaxProCriterion

REPO = Path(__file__).resolve().parents[1]
RTOL = 1e-12

#: A synthetic box (not either design's): positive bounds with a usable feasible region.
SYN_LO = np.array([0.6, 1.2, 0.0003, 0.5, 12.0, 6e-05])
SYN_HI = np.array([40.0, 80.0, 0.08, 120.0, 140.0, 0.004])
SYN_CTRL = np.array([25.0, 50.0, 0.001, 15.0, 125.0, 0.001])


def assert_close(actual: float, expected: float) -> None:
    """The plan's tolerance rule for a non-integer known answer."""
    if expected == 0:
        assert abs(actual) <= 1e-12, (actual, expected)
    else:
        assert abs(actual - expected) <= RTOL * abs(expected), (actual, expected)


def _ids(n: int) -> list[str]:
    return [f"MPOB_{k:03d}" for k in range(1, n + 1)]


def _feasible_design(seed: int, n: int = 69) -> np.ndarray:
    """A synthetic design of feasible points in the synthetic box (uniform, by rejection)."""
    return de.draw_baseline("uniform_feasible", SYN_LO, SYN_HI, n, seed).x


def _spec(lo: np.ndarray = SYN_LO, hi: np.ndarray = SYN_HI, log2_size: int = 8) -> de.MetricSpec:
    reference = de.reference_set(de.sobol_reference(log2_size, 11), lo, hi)
    return de.MetricSpec(lo=lo, hi=hi, ctrl=SYN_CTRL, reference=reference)


def _scalar(evaluation: de.DesignEvaluation, scaling: str, metric: str) -> pd.Series:
    rows = evaluation.scalar[(evaluation.scalar.scaling == scaling) & (evaluation.scalar.metric == metric)]
    assert len(rows) == 1, (scaling, metric)
    return rows.iloc[0]


# --- the plan and the library agree ---------------------------------------------------------


def test_the_library_pins_the_committed_plan() -> None:
    assert de.PLAN_RELPATH == "provenance/exploratory/v10_design_evaluation_v1.yaml"
    assert de.PLAN_SHA256 == "c0e5141bb491ebf403ba0a0cc3451d8a8dab32df6379884c4b7eeecd4e8c6c83"
    assert de.AMENDMENTS_RELPATH == "provenance/exploratory/v10_design_evaluation_v1_amendments.yaml"
    assert hashlib.sha256((REPO / de.PLAN_RELPATH).read_bytes()).hexdigest() == de.PLAN_SHA256
    assert hashlib.sha256((REPO / de.AMENDMENTS_RELPATH).read_bytes()).hexdigest() == de.AMENDMENTS_SHA256


def test_library_constants_restate_the_plan() -> None:
    plan = yaml.safe_load((REPO / de.PLAN_RELPATH).read_text(encoding="utf-8"))
    settings = plan["settings"]
    assert list(de.FACTORS) == plan["scalings"]["factor_order"]
    assert list(de.POOL_COLUMNS) == plan["inputs"]["v10_pool"]["columns_read"]
    assert list(de.FACTORS) == plan["inputs"]["v10_matrix"]["columns_read"]
    assert de.N_POINTS == settings["n_points"] == 69
    assert de.MAXPRO_EPSILON == settings["maxpro_epsilon"]
    assert list(plan["seeds"]["design_index"]) == list(de.DESIGNS)
    assert list(plan["seeds"]["baseline_index"]) == list(de.BASELINES)
    assert plan["seeds"]["pool"].startswith(str(de.POOL_SEED))
    call = " ".join(plan["optimiser_typicality"]["call_per_seed"].split())
    for token in ("max_iterations=50", "tolerance=1e-8", "candidate_sample_size=400",
                  "epsilon=1.0e-6", "size=69"):
        assert token in call
    opt = de.OptimiserSettings()
    assert (opt.max_iterations, opt.candidate_sample_size, opt.tolerance) == (50, 400, 1e-8)
    assert (opt.n_points, opt.multiplier, opt.pool_seed, opt.epsilon) == (69, 20, 42, 1e-6)
    recorded = plan["metrics"]["f_criterion_scale"]["values"]["recorded"]
    for design in de.DESIGNS:
        assert repr(de.RECORDED_CRITERION[design]) in recorded
    assert "1.0e-12" in plan["regeneration"]["gate"] and de.MEMBERSHIP_GATE_RTOL == 1e-12
    assert set(de.HEADLINE_METRICS) == {
        "maxpro", "maximin", "cd2_sq", "min_occupied_bins_69", "max_ks_uniform",
        "min_2d_min_distance", "min_2d_occupied_cells_8x8", "max_abs_r", "d_efficiency",
        "spv_mean_feasible", "max_vif", "nearest_distance",
    }


# --- metrics.b: space filling ----------------------------------------------------------------


def test_maximin_of_the_three_by_three_grid_is_one_half() -> None:
    grid = np.array(list(itertools.product([0.0, 0.5, 1.0], repeat=2)))
    assert_close(de.maximin(grid), 0.5)


def test_maxpro_without_epsilon_of_two_diagonal_points_is_one() -> None:
    points = np.array([[0.0, 0.0], [1.0, 1.0]])
    assert_close(de.maxpro(points, epsilon=0.0), 1.0)
    assert_close(de.maxpro_reference(points, epsilon=0.0), 1.0)


def test_maxpro_without_epsilon_is_infinite_when_a_coordinate_ties() -> None:
    points = np.array([[0.1, 0.2], [0.1, 0.9], [0.7, 0.4]])
    assert de.maxpro(points, epsilon=0.0) == np.inf
    assert np.isfinite(de.maxpro(points, epsilon=1e-6))


@pytest.mark.parametrize("epsilon", [1e-6, 0.0])
def test_vectorised_maxpro_equals_the_repository_criterion_on_twenty_designs(epsilon: float) -> None:
    rng = np.random.default_rng(20261008)
    for k in range(20):
        n, d = int(rng.integers(5, 40)), int(rng.integers(2, 7))
        design = rng.random((n, d)) * (1 + k)
        expected = MaxProCriterion(p=None, epsilon=epsilon).calculate(design)
        assert_close(de.maxpro(design, epsilon=epsilon), expected)


def test_centred_discrepancy_matches_scipy_and_ignores_reflection_and_column_order() -> None:
    u = np.random.default_rng(3).random((69, 6))
    expected = qmc.discrepancy(u, method="CD", iterative=False, workers=1)
    assert de.cd2_sq(u) == expected
    assert_close(de.cd2_sq(1.0 - u), expected)
    assert_close(de.cd2_sq(u[:, [5, 2, 0, 4, 1, 3]]), expected)


# --- metrics.c: projections ------------------------------------------------------------------


def test_one_dimensional_projection_known_answers() -> None:
    assert de.occupied_bins(np.full(69, 0.43), 10) == 1
    assert de.occupied_bins(np.array([0.0, 1.0]), 10) == 2  # the last bin is closed
    midpoints = (np.arange(69) + 0.5) / 69
    assert de.occupied_bins(midpoints, 69) == 69
    assert_close(de.ks_uniform(midpoints), 0.5 / 69)
    assert_close(de.min_gap(midpoints), 1 / 69)
    table = de.projections_1d(np.column_stack([midpoints] * 6), bins=(10, 69))
    assert list(table.columns) == ["factor", "occupied_bins_10", "occupied_bins_69", "ks_uniform", "min_gap"]
    assert table.factor.tolist() == list(de.FACTORS)
    assert (table.occupied_bins_69 == 69).all() and (table.occupied_bins_10 == 10).all()


def test_two_dimensional_projection_known_answers() -> None:
    coincident = np.array([[0.2, 0.3], [0.2, 0.3], [0.9, 0.1]])
    assert de.min_distance(coincident) == 0.0
    centres = (np.array(list(itertools.product(range(8), repeat=2))) + 0.5) / 8
    assert de.occupied_cells(centres, 8) == 64
    assert de.occupied_cells(np.array([[1.0, 1.0], [0.99, 0.99]]), 8) == 1
    table = de.projections_2d(np.random.default_rng(4).random((69, 6)), grid=8)
    assert list(table.columns) == ["pair", "min_distance", "occupied_cells_8x8", "pearson_r"]
    assert table.pair.tolist() == [f"{de.FACTORS[a]}:{de.FACTORS[b]}"
                                   for a, b in itertools.combinations(range(6), 2)]


# --- metrics.d: estimability ------------------------------------------------------------------


def test_the_quadratic_model_has_28_columns_in_the_stated_order() -> None:
    names = de.model_terms("quadratic")
    assert len(names) == 28
    f = de.FACTORS
    expected = (["intercept"] + [f"lin:{a}" for a in f] + [f"sq:{a}" for a in f]
                + [f"int:{f[a]}:{f[b]}" for a, b in itertools.combinations(range(6), 2)])
    assert list(names) == expected
    z = np.random.default_rng(5).uniform(-1, 1, (10, 6))
    F = de.model_matrix(z, "quadratic")
    assert F.shape == (10, 28)
    np.testing.assert_array_equal(F[:, 0], 1.0)
    np.testing.assert_array_equal(F[:, 1:7], z)
    np.testing.assert_array_equal(F[:, 7:13], z**2)
    np.testing.assert_array_equal(F[:, 13], z[:, 0] * z[:, 1])
    np.testing.assert_array_equal(F[:, 27], z[:, 4] * z[:, 5])


def test_full_factorial_main_effects_model_known_answers() -> None:
    z = np.array(list(itertools.product([-1.0, 1.0], repeat=6)))
    F = de.model_matrix(z, "main")
    assert F.shape == (64, 7) and list(de.model_terms("main"))[1:] == [f"lin:{a}" for a in de.FACTORS]
    assert_close(de.d_efficiency(F), 100.0)
    centre = de.model_matrix(np.zeros((1, 6)), "main")
    assert_close(float(de.spv(F, centre)[0]), 1.0)
    vif = de.vif(F[:, 1:], de.model_terms("main")[1:])
    for value in vif:
        assert_close(float(value), 1.0)


def test_centring_leaves_d_efficiency_and_spv_unchanged_but_not_vif() -> None:
    # Points crowding the low end of each range make box-centred squares collinear.
    u = np.random.default_rng(6).random((69, 6)) ** 2
    w = de.sobol_reference(10, 7)
    box = 2 * u - 1
    centre = box.mean(axis=0)
    sample = box - centre
    F_box, F_sample = de.model_matrix(box), de.model_matrix(sample)
    assert_close(de.d_efficiency(F_sample), de.d_efficiency(F_box))
    spv_box = de.spv(F_box, de.model_matrix(2 * w - 1))
    spv_sample = de.spv(F_sample, de.model_matrix(2 * w - 1 - centre))
    for a, b in zip(spv_sample, spv_box):
        assert_close(float(a), float(b))
    names = de.model_terms()[1:]
    vif_box, vif_sample = de.vif(F_box[:, 1:], names), de.vif(F_sample[:, 1:], names)
    assert np.max(np.abs(vif_box.to_numpy() / vif_sample.to_numpy() - 1)) > 1e-3


def test_a_perfectly_correlated_design_is_reported_without_an_exception() -> None:
    lo, hi = SYN_LO.copy(), SYN_HI.copy()
    lo[4], hi[4] = lo[3], hi[3]  # Methanol takes Succinate's box ...
    x = _feasible_design(8)
    x[:, 4] = x[:, 3]  # ... and copies its column
    evaluation = de.evaluate_design(x, _spec(lo, hi), _ids(69))
    for scaling in de.SCALINGS:
        assert_close(float(_scalar(evaluation, scaling, "max_abs_r").value), 1.0)
        assert _scalar(evaluation, scaling, "max_vif").value == np.inf
        assert _scalar(evaluation, scaling, "d_efficiency").value == 0.0
        assert _scalar(evaluation, scaling, "spv_mean_feasible").value == np.inf


# --- metrics.a: bounds and constraints ---------------------------------------------------------


def test_bounds_and_constraints_flag_exactly_the_violating_rows() -> None:
    lo = np.array([0.5, 1.0, 0.0002, 0.4, 15.0, 5e-05])
    hi = np.array([50.0, 100.0, 0.1, 150.0, 150.0, 0.005])
    feasible = [10.0, 10.0, 0.01, 20.0, 50.0, 0.001]
    above = [10.0, 10.0, 0.11, 20.0, 50.0, 0.001]  # CoCl2 above hi
    osmolar = [40.0, 80.0, 0.01, 97.0, 150.0, 0.001]  # 3 P + 3 N + 3 S + M = 801
    # (M + S) / (N + 1e-10) = 2 exactly, so only the strict inequality rejects it
    cn_two = [1.0, 20.0, 0.01, 10.0, 2 * (20.0 + 1e-10) - 10.0, 0.001]
    x = np.array([feasible, above, osmolar, cn_two])
    assert de.cn_ratio(x)[3] == 2.0
    table, counts = de.bounds_constraints(x, lo, hi, ["r1", "r2", "r3", "r4"])
    bounds = table[[f"in_bounds:{f}" for f in de.FACTORS]].to_numpy()
    assert bounds.sum() == 4 * 6 - 1 and not bounds[1, 2]
    assert table.osmolarity.tolist()[2] == 801.0
    assert table.osmolarity_ok.tolist() == [True, True, False, True]
    assert table.cn_ratio_ok.tolist() == [True, True, True, False]
    assert table.feasible.tolist() == [True, False, False, False]
    assert counts == {**{f"bounds:{f}": int(f == "CoCl2") for f in de.FACTORS},
                      "osmolarity": 1, "cn_ratio": 1, "infeasible_rows": 3, "rows": 4}
    masks = de.constraint_masks(x)
    assert list(masks) == ["osmolarity", "cn_ratio"]
    valid, stats = create_mp_medium_filter().filter_candidates(x)
    np.testing.assert_array_equal(valid, x[masks["osmolarity"] & masks["cn_ratio"]])
    assert stats["valid"] == 2
    assert de.feasible(x, lo, hi).tolist() == [True, False, False, False]


# --- metrics.e: the reference medium --------------------------------------------------------------


def test_a_one_decade_range_is_flagged_degenerate_and_low_counts_are_exact() -> None:
    lo = np.array([0.5, 1.0, 0.0002, 0.4, 15.0, 5e-05])
    hi = np.array([50.0, 100.0, 0.1, 150.0, 150.0, 0.005])
    assert de.low_decade_degenerate(lo, hi).tolist() == [False, False, False, False, True, False]
    x = np.array([
        [4.9, 9.99, 0.001, 3.0, 20.0, 1e-4],
        [5.0, 10.0, 0.0019, 3.9, 149.0, 4.9e-4],
        [6.0, 50.0, 0.05, 100.0, 100.0, 0.004],
    ])
    assert de.low_decade_counts(x, lo).tolist() == [1, 1, 2, 2, 3, 2]
    v = de.scale_log(x, lo, hi)
    expected = (v < 0.1).sum(axis=0)
    assert de.low_log_tenth_counts(v).tolist() == expected.tolist()


def test_a_design_containing_the_control_point_has_nearest_distance_zero() -> None:
    x = _feasible_design(9, n=10)
    x[3] = SYN_CTRL
    for scaling in de.SCALINGS:
        s = de.scale(x, SYN_LO, SYN_HI, scaling)
        c = de.scale(SYN_CTRL[None, :], SYN_LO, SYN_HI, scaling)[0]
        distance, nearest = de.nearest_distance(s, c, _ids(10))
        assert distance == 0.0 and nearest == "MPOB_004"


# --- metrics.f: the generator's raw-mM criterion ------------------------------------------------


def test_the_unit_dependence_identity_holds_for_a_synthetic_design_and_box() -> None:
    u = np.random.default_rng(12).random((30, 6))
    x = de.unscale_unit(u, SYN_LO, SYN_HI)
    s = de.scale_unit(x, SYN_LO, SYN_HI)
    raw = de.maxpro_reference(x, epsilon=0.0)
    ranges = np.prod((SYN_HI - SYN_LO) ** (2 / 6))
    assert_close(raw * ranges, de.maxpro(s, epsilon=0.0))
    side = {"unit.maxpro": de.maxpro(s), "unit.maxpro_eps0": de.maxpro(s, epsilon=0.0),
            "log.maxpro": 1.0, "log.maxpro_eps0": 1.0}
    out = de.criterion_scale(x, SYN_LO, SYN_HI, side_by_side=side, recorded=de.maxpro_reference(x, 1e-6))
    assert out["identity_ok"] and out["recorded_ok"]
    assert_close(out["maxpro_raw_mM_eps0"], raw)
    wrong = de.criterion_scale(x, SYN_LO, SYN_HI, side_by_side=side, recorded=out["recorded"],
                               exponent=1 / 6)
    assert not wrong["identity_ok"]
    shares = out["eps_dominated_pair_share"]
    assert list(shares) == list(de.FACTORS)
    diffs = (x[:, None, 5] - x[None, :, 5]) ** 2
    pairs = diffs[np.triu_indices(30, 1)]
    assert_close(shares["PQQ"], float((pairs < 1e-6).mean()))


# --- metrics.g: layouts ------------------------------------------------------------------------


def test_kruskal_wallis_of_three_ordered_groups_is_seven_point_two() -> None:
    values = np.arange(1.0, 10.0)
    plates = np.repeat([1, 2, 3], 3)
    statistic, p, df = de.kruskal_h(values, plates)
    assert_close(statistic, 7.2)
    assert df == 2 and 0 < p < 1


@pytest.mark.parametrize("label,edge", [("A1", True), ("H12", True), ("A06", True), ("D12", True),
                                        ("B02", False), ("G11", False)])
def test_edge_wells(label: str, edge: bool) -> None:
    assert de.is_edge_well(label) is edge


def test_well_labels_normalise_to_a_letter_and_two_digits() -> None:
    assert de.normalise_well("G2") == "G02"
    assert de.normalise_well("A01") == "A01"
    assert de.normalise_well(" h12 ") == "H12"
    for bad in ("I1", "A13", "A0", "", "A1B"):
        with pytest.raises(ValueError):
            de.normalise_well(bad)


def test_random_partitions_have_the_plate_sizes_are_seeded_and_nest() -> None:
    seed = de.layout_null_seed(20261008, 1)
    assert seed == 20261008 + 10000 * 301
    assert de.layout_null_seed(20261008, 2) == 20261008 + 10000 * 302
    perms = de.random_partitions(69, 10000, seed)
    assert perms.shape == (10000, 69)
    rng = np.random.default_rng(seed)
    np.testing.assert_array_equal(perms[0], rng.permutation(69))
    np.testing.assert_array_equal(perms[1], rng.permutation(69))
    np.testing.assert_array_equal(de.random_partitions(69, 10000, seed), perms)
    np.testing.assert_array_equal(de.random_partitions(69, 200, seed), perms[:200])
    for sizes in ((23, 23, 23), (18, 17, 17, 17)):
        for perm in perms[:50]:
            labels = de.partition_labels(perm, sizes)
            assert np.bincount(labels, minlength=len(sizes) + 1)[1:].tolist() == list(sizes)
        labels = de.partition_labels(perms[0], sizes)
        assert set(np.flatnonzero(labels == 1)) == set(perms[0][: sizes[0]].tolist())


def test_partition_objectives_sum_plate_criteria_and_kruskal_statistics() -> None:
    x = _feasible_design(13)
    unit, log = de.scale_unit(x, SYN_LO, SYN_HI), de.scale_log(x, SYN_LO, SYN_HI)
    labels = de.partition_labels(np.arange(69), (23, 23, 23))
    out = de.partition_objectives(unit, log, x, labels, 1e-6)
    expected = sum(de.maxpro(unit[labels == p]) for p in (1, 2, 3))
    assert_close(out["J_maxpro_unit"], expected)
    h = [de.kruskal_h(x[:, j], labels)[0] for j in range(6)]
    assert_close(out["H_sum"], float(sum(h)))
    assert_close(out[f"H:{de.FACTORS[0]}"], h[0])
    null = de.layout_null(unit, log, x, (23, 23, 23), 99, 5, 1e-6)
    assert list(null.columns) == (["permutation", "J_maxpro_unit", "J_maxpro_log", "H_sum"]
                                  + [f"H:{f}" for f in de.FACTORS])
    assert null.permutation.tolist() == [0, 1, 2, 3, 4]


def test_edge_well_summary_counts_designed_and_control_wells() -> None:
    rows = []
    for k, wells in enumerate((["A01", "A02", "A03", "A04"], ["B02", "B03", "B04", "B05"]), start=1):
        rows += [dict(plate=1, well=w, condition=f"MPOB_{k:03d}", role="designed") for w in wells]
    rows += [dict(plate=1, well=w, condition=de.CONTROL, role="ctrl_media") for w in ("H01", "C05")]
    layout = pd.DataFrame(rows)
    levels = pd.DataFrame([[1.0] * 6, [2.0] * 6], columns=list(de.FACTORS), index=["MPOB_001", "MPOB_002"])
    table = de.edge_well_summary(layout, levels)
    assert table.columns.tolist() == ["plate", "quantity", "factor", "value"]
    value = {(r.plate, r.quantity): r.value for r in table.itertuples() if r.factor == ""}
    assert value[("1", "designed_edge_wells")] == 4 and value[("1", "designed_wells")] == 8
    assert value[("all", "conditions_with_edge_well")] == 1
    assert value[("all", "conditions_with_4_edge_wells")] == 1
    assert value[("all", "conditions_with_0_edge_wells")] == 1
    assert value[("1", "ctrl_media_edge_wells")] == 1
    membership = de.plate_membership(layout)
    assert membership.columns.tolist() == ["condition_id", "plate", "wells", "n_edge_wells"]
    assert membership.n_edge_wells.tolist() == [4, 0]


# --- percentiles -------------------------------------------------------------------------------


def test_percentiles_use_mid_ranks_in_both_directions() -> None:
    reference = np.array([1.0, 2.0, 2.0, 3.0])
    for direction in ("lower", "higher"):
        row = de.percentile(2.0, reference, direction)
        assert_close(row["pct_asc"], 50.0)
        assert_close(row["share_beaten"], 0.5)
    high = de.percentile(3.0, np.array([1.0, 2.0]), "higher")
    assert_close(high["pct_asc"], 100.0)
    assert_close(high["share_beaten"], 1.0)
    low = de.percentile(3.0, np.array([1.0, 2.0]), "lower")
    assert_close(low["share_beaten"], 0.0)
    descriptive = de.percentile(3.0, np.array([1.0, 2.0]), "descriptive")
    assert_close(descriptive["pct_asc"], 100.0)
    assert np.isnan(descriptive["share_beaten"])
    q = de.percentile(0.0, np.arange(10.0), "lower")
    assert_close(q["median"], float(np.quantile(np.arange(10.0), 0.5, method="linear")))
    assert_close(q["q025"], float(np.quantile(np.arange(10.0), 0.025, method="linear")))
    assert_close(q["q975"], float(np.quantile(np.arange(10.0), 0.975, method="linear")))


def test_percentiles_order_infinity_as_worst_and_drop_nan() -> None:
    lower = de.percentile(1.0, np.array([np.inf, 2.0]), "lower")
    assert_close(lower["pct_asc"], 0.0)
    assert_close(lower["share_beaten"], 1.0)
    assert lower["n_inf"] == 1
    higher = de.percentile(1.0, np.array([np.inf, 0.5]), "higher")
    assert_close(higher["pct_asc"], 100.0)
    assert_close(higher["share_beaten"], 1.0)
    worst = de.percentile(np.inf, np.array([1.0, 2.0]), "lower")
    assert_close(worst["share_beaten"], 0.0)
    tied = de.percentile(np.inf, np.array([np.inf, 1.0]), "lower")
    assert_close(tied["pct_asc"], 75.0)
    assert tied["median"] == np.inf and tied["q975"] == np.inf
    dropped = de.percentile(2.0, np.array([np.nan, 1.0, 3.0]), "lower")
    assert dropped["B"] == 3 and dropped["n_nan"] == 1 and dropped["B_eff"] == 2
    assert_close(dropped["pct_asc"], 50.0)


def test_wilson_interval_matches_statsmodels() -> None:
    for share, n in ((0.5, 49), (0.0, 49), (1.0, 10), (0.3, 37)):
        low, high = de.wilson_interval(share, n)
        ref_low, ref_high = proportion_confint(share * n, n, alpha=0.05, method="wilson")
        assert abs(low - ref_low) <= 1e-9 and abs(high - ref_high) <= 1e-9


# --- baselines and seeds ------------------------------------------------------------------------


def test_baseline_seeds_follow_the_formula_and_never_collide() -> None:
    base = 20261008
    assert de.baseline_seed(base, 1, 1, 0) == base + 10000 * 101
    assert de.baseline_seed(base, 2, 4, 999) == base + 10000 * 204 + 999
    seeds = [de.baseline_seed(base, d, k, b) for d in (1, 2) for k in (1, 2, 3, 4) for b in range(1000)]
    others = [de.layout_null_seed(base, 1), de.layout_null_seed(base, 2), de.reference_set_seed(base)]
    assert len(set(seeds)) == len(seeds) and not set(seeds) & set(others)
    assert de.reference_set_seed(base) == base + 4000000


@pytest.mark.parametrize("kind", ["pool_subset", "sobol_filtered", "lhs_filtered", "uniform_feasible"])
def test_every_baseline_returns_69_feasible_points_deterministically(kind: str) -> None:
    pool = None
    if kind == "pool_subset":
        _, pool, _ = de.regenerate_pool(list(zip(SYN_LO, SYN_HI)), de.OptimiserSettings())
    draw = de.draw_baseline(kind, SYN_LO, SYN_HI, 69, 31, pool=pool)
    assert draw.x.shape == (69, 6)
    assert de.feasible(draw.x, SYN_LO, SYN_HI).all()
    assert ((draw.x >= SYN_LO) & (draw.x <= SYN_HI)).all()
    again = de.draw_baseline(kind, SYN_LO, SYN_HI, 69, 31, pool=pool)
    np.testing.assert_array_equal(draw.x, again.x)
    assert (draw.n_drawn, draw.n_generated) == (again.n_drawn, again.n_generated)
    other = de.draw_baseline(kind, SYN_LO, SYN_HI, 69, 32, pool=pool)
    assert not np.array_equal(draw.x, other.x)
    if kind == "pool_subset":
        assert pool is not None
        assert draw.n_drawn == draw.n_generated == 69
        index = np.random.default_rng(31).choice(len(pool), size=69, replace=False)
        np.testing.assert_array_equal(draw.x, pool[index])
    else:
        assert 69 <= draw.n_drawn <= draw.n_generated


def test_the_filtered_sobol_baseline_keeps_the_first_feasible_points_of_power_of_two_draws() -> None:
    draw = de.draw_baseline("sobol_filtered", SYN_LO, SYN_HI, 69, 41, first_block=128)
    assert draw.n_generated in (128, 256, 512, 1024)
    sampler = qmc.Sobol(d=6, scramble=True, rng=41)
    unit = sampler.random(128)
    while de.feasible(SYN_LO + unit * (SYN_HI - SYN_LO), SYN_LO, SYN_HI).sum() < 69:
        unit = np.vstack([unit, sampler.random(len(unit))])
    x = SYN_LO + unit * (SYN_HI - SYN_LO)
    keep = np.flatnonzero(de.feasible(x, SYN_LO, SYN_HI))[:69]
    np.testing.assert_array_equal(draw.x, x[keep])
    assert draw.n_drawn == keep[-1] + 1 and draw.n_generated == len(unit)


def test_the_lhs_and_uniform_baselines_draw_in_blocks_of_69() -> None:
    lhs = de.draw_baseline("lhs_filtered", SYN_LO, SYN_HI, 69, 43)
    sampler = qmc.LatinHypercube(d=6, scramble=True, strength=1, optimization=None, rng=43)
    blocks = [SYN_LO + sampler.random(69) * (SYN_HI - SYN_LO) for _ in range(lhs.n_generated // 69)]
    x = np.vstack(blocks)
    keep = np.flatnonzero(de.feasible(x, SYN_LO, SYN_HI))[:69]
    np.testing.assert_array_equal(lhs.x, x[keep])
    uniform = de.draw_baseline("uniform_feasible", SYN_LO, SYN_HI, 69, 44)
    rng = np.random.default_rng(44)
    x = np.vstack([SYN_LO + rng.random((69, 6)) * (SYN_HI - SYN_LO)
                   for _ in range(uniform.n_generated // 69)])
    keep = np.flatnonzero(de.feasible(x, SYN_LO, SYN_HI))[:69]
    np.testing.assert_array_equal(uniform.x, x[keep])
    assert uniform.n_generated % 69 == 0 and lhs.n_generated % 69 == 0


def test_reference_sets_use_the_rng_keyword_and_both_scalings() -> None:
    w = de.sobol_reference(8, 5)
    np.testing.assert_array_equal(w, qmc.Sobol(d=6, scramble=True, rng=5).random(256))
    ref = de.reference_set(w, SYN_LO, SYN_HI)
    unit_x = SYN_LO + w * (SYN_HI - SYN_LO)
    log_x = SYN_LO * (SYN_HI / SYN_LO) ** w
    np.testing.assert_array_equal(ref.feasible["unit"], de.feasible(unit_x, SYN_LO, SYN_HI))
    np.testing.assert_array_equal(ref.feasible["log"], de.feasible(log_x, SYN_LO, SYN_HI))
    np.testing.assert_array_equal(ref.F, de.model_matrix(2 * w - 1))
    assert ref.F_feasible["log"].shape == (int(ref.feasible["log"].sum()), 28)


# --- the evaluation of one design ----------------------------------------------------------------


def test_every_scalar_metric_is_reported_on_both_scalings_with_its_direction() -> None:
    x = _feasible_design(14)
    evaluation = de.evaluate_design(x, _spec(), _ids(69))
    scalar = evaluation.scalar
    assert list(scalar.columns) == ["scaling", "metric", "value", "direction", "detail"]
    for scaling in de.SCALINGS:
        names = set(scalar[scalar.scaling == scaling].metric)
        assert set(de.HEADLINE_METRICS) <= names
        for metric, direction in (("maxpro", "lower"), ("maxpro_eps0", "lower"),
                                  ("maximin", "higher"), ("cd2_sq", "lower"),
                                  ("min_occupied_bins_69", "higher"), ("max_ks_uniform", "lower"),
                                  ("min_min_gap", "higher"), ("min_2d_min_distance", "higher"),
                                  ("min_2d_occupied_cells_8x8", "higher"), ("max_abs_r", "lower"),
                                  ("d_efficiency", "higher"), ("spv_mean_feasible", "lower"),
                                  ("spv_max_box", "lower"), ("max_vif", "lower"),
                                  ("nearest_distance", "descriptive"),
                                  ("occupied_bins_10:PQQ", "higher"), ("ks_uniform:PQQ", "lower"),
                                  ("pearson_r:Succinate:Methanol", "descriptive")):
            assert _scalar(evaluation, scaling, metric).direction == direction
    assert {f"low_log_tenth_count:{f}" for f in de.FACTORS} <= set(scalar[scalar.scaling == "log"].metric)
    raw = scalar[scalar.scaling == "raw"]
    assert raw.metric.tolist() == [f"low_decade_count:{f}" for f in de.FACTORS]
    assert set(raw.direction) == {"descriptive"}
    unit = de.scale_unit(x, SYN_LO, SYN_HI)
    assert _scalar(evaluation, "unit", "maxpro").value == de.maxpro(unit)
    bins = evaluation.projections_1d[evaluation.projections_1d.scaling == "unit"].set_index("factor")
    weakest = bins.occupied_bins_69[bins.occupied_bins_69 == bins.occupied_bins_69.min()].index
    assert _scalar(evaluation, "unit", "min_occupied_bins_69").detail == ";".join(weakest)
    assert evaluation.estimability.columns.tolist() == [
        "scaling", "reference_set", "n_reference", "rank", "d_efficiency", "spv_mean", "spv_max",
        "max_vif", "term"]
    assert evaluation.estimability.reference_set.tolist() == ["feasible", "box", "feasible", "box"]
    assert (evaluation.estimability["rank"] == 28).all()
    assert evaluation.vif.columns.tolist() == ["scaling", "term", "vif", "vif_box_centred"]
    assert len(evaluation.vif) == 2 * 27
    assert len(evaluation.projections_1d) == 12 and len(evaluation.projections_2d) == 30
    nearest = evaluation.ctrl_media[evaluation.ctrl_media.metric == "nearest_distance"]
    assert nearest.scaling.tolist() == ["unit", "log"] and nearest.nearest_condition.str.startswith("MPOB_").all()


def test_metric_directions_cover_every_scalar_name() -> None:
    assert de.metric_direction("occupied_bins_69:PQQ") == "higher"
    assert de.metric_direction("min_2d_occupied_cells_8x8") == "higher"
    assert de.metric_direction("spv_max_feasible") == "lower"
    assert de.metric_direction("low_decade_count:Methanol") == "descriptive"
    assert de.metric_direction("criterion_raw_mM") == "lower"
    with pytest.raises(KeyError):
        de.metric_direction("not_a_metric")


# --- regeneration and the seed sweep --------------------------------------------------------------


def test_pool_identity_and_membership_helpers() -> None:
    pool = np.random.default_rng(15).random((50, 6)) + 1.0
    assert de.pool_identity(pool.copy(), pool, 1e-9)["ok"]
    reordered = pool[[1, 0, *range(2, 50)]]
    assert not de.pool_identity(reordered, pool, 1e-9)["ok"]
    perturbed = pool.copy()
    perturbed[3, 2] *= 1 + 1e-6
    assert not de.pool_identity(perturbed, pool, 1e-9)["ok"]
    assert not de.pool_identity(pool[:49], pool, 1e-9)["ok"]
    hits = de.pool_membership(pool[[4, 9, 9]], pool, 1e-12)
    assert hits["ok"] and hits["indices"] == [[4], [9], [9]]
    assert not de.pool_membership(pool[[4]] * (1 + 1e-9), pool, 1e-12)["ok"]
    assert de.float64_sha256(pool) == hashlib.sha256(pool.astype("<f8").tobytes()).hexdigest()


def test_half_unit_allowance_comes_from_the_reported_token() -> None:
    assert de.half_unit("0.1234568") == Decimal("0.00000005")
    assert de.half_unit("5.0e-05") == Decimal("5E-7")
    assert de.half_unit("125") == Decimal("0.5")
    ok, difference, half = de.within_half_unit("0.1234568", "0.12345675")
    assert ok and difference == half == Decimal("0.00000005")
    assert not de.within_half_unit("0.1234568", "0.1234566999")[0]
    with pytest.raises(ValueError):
        de.half_unit("nan")


def test_the_sweep_call_reproduces_the_agents_generate_design(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    monkeypatch.chdir(tmp_path)
    from microgrowagents.agents.maxpro_optblock_agent import MaxProOptBlockAgent

    bounds = [(float(lo), float(hi)) for lo, hi in zip(SYN_LO, SYN_HI)]
    factors = [{"name": f, "min": lo, "max": hi} for f, (lo, hi) in zip(de.FACTORS, bounds)]
    opt = de.OptimiserSettings(n_points=8, multiplier=20, pool_seed=7, max_iterations=3,
                               candidate_sample_size=25)
    agent = MaxProOptBlockAgent()
    assert agent.enable_provenance is False
    result = agent._generate_design(
        n_samples=8, factors=factors, candidate_method="sobol", n_candidates_multiplier=20,
        max_iterations=3, seed=7, candidate_sample_size=25,
        constraint_filter=create_mp_medium_filter(),
    )
    _, pool, _ = de.regenerate_pool(bounds, opt)
    ours = de.sweep_call(pool, 7, opt)
    np.testing.assert_array_equal(result["data"]["design"].to_numpy(), ours["design"])
    assert result["data"]["maxpro_criterion"] == ours["criterion_value"]
    assert result["data"]["optimization_history"]["n_iterations"] == ours["n_iterations"]
    assert list(tmp_path.iterdir()) == []


def test_the_sweep_worker_returns_the_call_with_its_timing() -> None:
    _, pool, _ = de.regenerate_pool(list(zip(SYN_LO, SYN_HI)), de.OptimiserSettings())
    opt = de.OptimiserSettings(max_iterations=1, candidate_sample_size=4)
    record = de.run_sweep_seed(pool, 3, opt)
    direct = de.sweep_call(pool, 3, opt)
    np.testing.assert_array_equal(record["design"], direct["design"])
    assert record["criterion_raw_mM"] == direct["criterion_value"]
    assert record["seed"] == 3 and record["wall_seconds"] >= 0 and record["pid"] > 0
    assert record["iterations"] == direct["n_iterations"] and record["converged"] == direct["converged"]
