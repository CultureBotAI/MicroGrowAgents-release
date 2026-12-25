"""Runner pieces of the WP8 exploratory attribution, on synthetic inputs only (no real response).

Pins the Shapley path through a fitted model (efficiency against the model's own predictions),
the "not assessed" rows of the A2 tables, and the A4 labelling and date gate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from microgrowagents.analysis import exploratory_anova as ea
from microgrowagents.analysis import knowledge_layer_attribution as kla
from scripts import run_knowledge_layer_attribution as runner
from tests.development_history import requires_development_history

MP = {"Phosphate": 3.33, "NH4": 8.0, "Co": 0.002, "Succinate": 1.0, "Methanol": 150.0, "PQQ": 0.0001}
MPP = {"Phosphate": 25.0, "NH4": 50.0, "Co": 0.001, "Succinate": 15.0, "Methanol": 125.0, "PQQ": 0.001}


def _cells() -> pd.DataFrame:
    rng = np.random.default_rng(1670)
    lo = {"Phosphate": 0.5, "NH4": 2, "Co": 0.0009, "Succinate": 0.9, "Methanol": 16, "PQQ": 0.00007}
    hi = {"Phosphate": 50, "NH4": 99, "Co": 0.1, "Succinate": 149, "Methanol": 500, "PQQ": 0.005}
    rows = [{"condition": f"MPOB_{i:03d}", "plate": 1 + i % 4, "is_control": False,
             **{f: float(rng.uniform(lo[f], hi[f])) for f in ea.FACTORS}} for i in range(69)]
    rows += [{"condition": ea.CONTROL, "plate": p, "is_control": True, **MPP} for p in range(1, 5)]
    c = pd.DataFrame(rows)
    z = ea.factor_scores(c)
    c["y"] = 3 + 1.2 * z.Phosphate + 0.6 * z.NH4 + 0.3 * z.Phosphate * z.NH4 + rng.normal(0, 0.1, len(c))
    return c


def test_linear_decomposition_is_efficient_and_has_intervals() -> None:
    c = _cells()
    fam = ea.ModelFamily(c)
    res = runner.a1_linear(fam, c.y.to_numpy(float), "M3", MP, MPP, B=300, seed=5)
    phi = sum(r["shapley"] for r in res["factors"])
    assert phi == pytest.approx(res["total"], abs=1e-9)
    assert res["total"] == pytest.approx(res["f_end"] - res["f_start"], abs=1e-12)
    for r in res["factors"]:
        assert r["shapley_low"] <= r["shapley_high"]
    big = {r["factor"]: r["shapley"] for r in res["factors"]}
    assert big["Phosphate"] > 0 and abs(big["Co"]) < abs(big["Phosphate"])


def test_a2_tables_keep_not_assessed_rows_and_never_score_them() -> None:
    measures = {"m": {"Phosphate": 0.5, "NH4": 0.3, "Co": 0.04, "Succinate": 0.15, "Methanol": 0.05, "PQQ": 0.03}}
    plan = {"A2": {"factor_sets": {
        "Det-MD-B_chemical_identity": {"phosphate": "Phosphate", "methanol": "Methanol", "NH4Cl": None,
                                       "na2s x 9 h2o": None, "nacl": None, "nahco3": None},
        "source": "ignored"}}}
    rows, captured = runner.a2_tables(measures, plan)
    na = rows[rows.varied_as.isna()]
    assert set(na.ingredient) == {"NH4Cl", "na2s x 9 h2o", "nacl", "nahco3"}
    assert set(na.value) == {kla.NOT_ASSESSED}
    assert captured.iloc[0].captured == pytest.approx(0.55)
    assert captured.iloc[0].not_assessed == "NH4Cl,na2s x 9 h2o,nacl,nahco3"


def _a1_stub(low: float, high: float) -> dict:
    factors = [{"factor": f, "shapley": (low + high) / 2, "shapley_low": low, "shapley_high": high} for f in ea.FACTORS]
    one = {"M3": {"primary": {"factors": factors}}, "GP": {"primary": {"factors": factors}}}
    return {"E1": one, "s1": one, "s2": one, "s3": one}


def test_a4_labels_apply_the_date_gate_and_the_signs() -> None:
    plan = {"A1": {"points": {"mp_primary": MP, "mp_plus": MPP}}}
    tests = pd.DataFrame({"family": ["H_tot"] * 6, "term": list(ea.FACTORS),
                          "p_holm": [1e-10, 1e-8, 0.09, 1e-5, 0.06, 0.09]})
    statements = [
        {"id": "s1", "rule": "directional", "factor": "Methanol", "raise_sign": 1, "date_gate": "prior"},
        {"id": "s2", "rule": "importance", "factor": "PQQ", "raise_sign": None, "date_gate": "prior"},
        {"id": "s3", "rule": "directional", "factor": "PQQ", "raise_sign": 1, "date_gate": "recorded_later"},
        {"id": "s4", "rule": "not_testable", "factor": None, "raise_sign": None, "date_gate": "prior"},
    ]
    out = runner.a4_labels(statements, _a1_stub(-2.0, -1.0), tests, plan).set_index("id")
    # Methanol falls from MP to MP_plus, so "raising methanol helps" expects a negative Shapley value.
    assert out.loc["s1", "expected_sign"] == -1 and out.loc["s1", "label"] == kla.SUPPORTED
    assert out.loc["s1", "sensitivity_agreement"] == "M3 3/3, GP 4/4"
    assert out.loc["s2", "label"] == kla.NOT_SUPPORTED and out.loc["s2", "sensitivity_agreement"] == "not available"
    assert out.loc["s3", "label"].startswith("not scored as a prior")
    assert out.loc["s4", "label"] == kla.NOT_TESTABLE


def test_linear_decomposition_reports_hc2_intervals_beside_raw() -> None:
    """AM1: HC2 intervals are added beside the raw ones (here: present, ordered, and at least
    90% of the raw width; HC2 is usually wider but need not be on every factor)."""
    c = _cells()
    fam = ea.ModelFamily(c)
    res = runner.a1_linear(fam, c.y.to_numpy(float), "M3", MP, MPP, B=300, seed=5)
    for r in res["factors"]:
        assert r["shapley_low_hc2"] <= r["shapley_high_hc2"]
        width_raw = r["shapley_high"] - r["shapley_low"]
        width_hc2 = r["shapley_high_hc2"] - r["shapley_low_hc2"]
        assert width_hc2 >= width_raw * 0.9
    assert "total_ci_hc2" in res


def test_post_hoc_reclassification_is_reported_beside_the_registered_label() -> None:
    plan = {"A1": {"points": {"mp_primary": MP, "mp_plus": MPP}}}
    tests = pd.DataFrame({"family": ["H_tot"] * 6, "term": list(ea.FACTORS), "p_holm": [0.5] * 6})
    statements = [{"id": "P2", "rule": "directional", "factor": "PQQ", "raise_sign": 1, "date_gate": "prior"}]
    out = runner.a4_labels(statements, _a1_stub(-1.0, 1.0), tests, plan).set_index("id")
    assert out.loc["P2", "label"] == kla.NOT_SUPPORTED
    assert out.loc["P2", "post_hoc_reclassification_AM3"].startswith("NOT TESTABLE (AM3")


def test_sobol_table_reads_the_tracked_named_response_matrix() -> None:
    table = runner.sobol_table()
    assert set(table) == set(runner.SOBOL_COLUMNS)
    assert table["740 peak"]["Phosphate"] == pytest.approx(0.665)
    assert table["600 peak"]["NH4"] == pytest.approx(0.515)
    assert table["740 AUC"]["PQQ"] == pytest.approx(0.058)


def test_added_statements_file_is_marked_after_results_and_scored_separately() -> None:
    import yaml

    added = yaml.safe_load((runner.REPO / runner.ADDED_STATEMENTS).read_text(encoding="utf-8"))
    assert added["decided"] == "after_results"
    registered = yaml.safe_load((runner.REPO / "provenance/exploratory/"
                                 "knowledge_layer_attribution_v1_round0_statements.yaml").read_text(encoding="utf-8"))
    assert not {s["id"] for s in added["statements"]} & {s["id"] for s in registered["statements"]}


@requires_development_history
def test_changed_tracked_input_check_flags_files_that_differ_from_the_plan_commit() -> None:
    """AM4 (#1690, #1698): the plan file did not exist at the base commit, so it differs; at the
    plan commit itself nothing differs."""
    plan = runner.PLAN
    assert runner.changed_tracked_inputs(runner.PLAN_COMMIT, [plan]) == []
    assert runner.changed_tracked_inputs("b7f9640347007b6ac8833e6baf78788abc0c0107", [plan]) == [plan]


def test_a2_share_is_reported_only_for_measures_that_partition() -> None:
    """AM8 (#1706): a share of the six-factor total means something only when the six values sum
    to 1. The registered ``share_of_six`` stays beside the amended column."""
    six = ("Phosphate", "NH4", "Co", "Succinate", "Methanol", "PQQ")
    measures = {
        "partitions": dict(zip(six, (0.4, 0.3, 0.1, 0.1, 0.05, 0.05))),
        "overlaps": dict(zip(six, (0.5, 0.4, 0.1, 0.2, 0.05, 0.05))),   # sums to 1.3, like Sobol ST
    }
    plan = {"A2": {"factor_sets": {"set": {"phosphate": "Phosphate", "nh4": "NH4"}}}}
    _, captured = runner.a2_tables(measures, plan)
    by = captured.set_index("measure")
    assert by.loc["partitions", "measure_partitions_AM8"]
    assert by.loc["partitions", "share_of_six_AM8"] == pytest.approx(0.7)
    assert not by.loc["overlaps", "measure_partitions_AM8"]
    assert pd.isna(by.loc["overlaps", "share_of_six_AM8"])
    assert by.loc["overlaps", "share_of_six"] == pytest.approx(0.9 / 1.3)   # registered, kept


def test_changed_input_check_refuses_clearly_without_the_plan_commit() -> None:
    """#1708: a public clean tree or a shallow clone lacks the plan commit; refuse with a reason
    instead of an uncaught CalledProcessError."""
    with pytest.raises(SystemExit, match="history"):
        runner.changed_tracked_inputs("0" * 40, [runner.PLAN])


# --- AM10 (#2280): start points recorded in the amendments file ------------------------------

PLATED = {**MP, "Methanol": 50.0}
PLATED_ZERO = {**PLATED, "Succinate": 0.0, "PQQ": 0.0}


def _amendments(points: dict) -> dict:
    return {"amendments": [{"id": "AM1"}, {"id": "AM10", "start_points": points}]}


def test_amended_start_points_come_from_the_amendments_file_with_both_variants() -> None:
    found = runner.amended_start_points(_amendments(
        {"mp_plated": {"basis": "operator's answer", "primary": PLATED, "zero_level_extrapolation": PLATED_ZERO}}))
    assert list(found) == ["mp_plated"]
    assert found["mp_plated"]["amendment"] == "AM10"
    assert found["mp_plated"]["basis"] == "operator's answer"
    assert found["mp_plated"]["points"] == {"primary": PLATED, "zero_level_extrapolation": PLATED_ZERO}
    assert runner.amended_start_points({"amendments": [{"id": "AM1"}]}) == {}


@pytest.mark.parametrize(
    "points, message",
    [
        ({"mp_plated": {"basis": "b", "primary": PLATED}}, "zero_level_extrapolation"),
        ({"mp_plated": {"basis": "b", "primary": {k: v for k, v in PLATED.items() if k != "Co"},
                        "zero_level_extrapolation": PLATED_ZERO}}, "Co"),
        ({"mp_primary": {"basis": "b", "primary": PLATED, "zero_level_extrapolation": PLATED_ZERO}}, "registered"),
        ({"mp_plated": {"primary": PLATED, "zero_level_extrapolation": PLATED_ZERO}}, "basis"),
        ({"mp_plated": {"basis": "b", "primary": PLATED,
                        "zero_level_extrapolation": {**PLATED_ZERO, "Succinate": 1.0}}}, "zero"),
        ({"mp_plated": {"basis": "b", "primary": PLATED,
                        "zero_level_extrapolation": {**PLATED_ZERO, "Methanol": 60.0}}}, "differs"),
        # #2284: a level must be a finite, non-negative number
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Succinate": float("nan")},
                        "zero_level_extrapolation": PLATED_ZERO}}, "finite"),
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Methanol": float("inf")},
                        "zero_level_extrapolation": {**PLATED_ZERO, "Methanol": float("inf")}}}, "finite"),
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Methanol": -50.0},
                        "zero_level_extrapolation": {**PLATED_ZERO, "Methanol": -50.0}}}, "non-negative"),
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Methanol": "fifty"},
                        "zero_level_extrapolation": PLATED_ZERO}}, "not numbers"),
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Methanol": "50.0"},
                        "zero_level_extrapolation": PLATED_ZERO}}, "not numbers"),
        # #2285: YAML reads yes/true as a boolean, which float() would turn into 1.0
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Methanol": True},
                        "zero_level_extrapolation": {**PLATED_ZERO, "Methanol": True}}}, "not numbers"),
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Co": False},
                        "zero_level_extrapolation": {**PLATED_ZERO, "Co": False}}}, "not numbers"),
        ({"mp_plated": {"basis": "b", "primary": {**PLATED, "Co": None},
                        "zero_level_extrapolation": PLATED_ZERO}}, "not numbers"),
        # the record's shape
        (["mp_plated"], "must be a mapping"),
        ({"mp_plated": "as plated"}, "named mapping"),
        ({"mp_plated": {"basis": True, "primary": PLATED, "zero_level_extrapolation": PLATED_ZERO}}, "basis"),
        ({"mp_plated": {"basis": "b", "primary": list(PLATED), "zero_level_extrapolation": PLATED_ZERO}},
         "not a mapping"),
    ],
)
def test_amended_start_points_refuse_an_incomplete_or_inconsistent_record(points: dict, message: str) -> None:
    with pytest.raises(SystemExit, match=message):
        runner.amended_start_points(_amendments(points))


def test_tracked_am10_points_differ_from_the_registered_point_only_as_the_record_says() -> None:
    """The plated point is the registered MP point with the operator's methanol; the second start
    point also carries the phosphate value of the operator's table, which is not confirmed."""
    import yaml

    plan = yaml.safe_load((runner.REPO / runner.PLAN).read_text(encoding="utf-8"))["A1"]["points"]
    amendments = yaml.safe_load((runner.REPO / runner.AMENDMENTS).read_text(encoding="utf-8"))
    am10 = next(a for a in amendments["amendments"] if a["id"] == "AM10")
    assert am10["decided"] == "after_results"
    found = runner.amended_start_points(amendments)
    assert list(found) == ["mp_plated", "mp_plated_phosphate30"]
    registered = {"primary": plan["mp_primary"], "zero_level_extrapolation": plan["mp_zero_sensitivity"]}
    for variant, point in found["mp_plated"]["points"].items():
        assert point == {**registered[variant], "Methanol": 50.0}
    for variant, point in found["mp_plated_phosphate30"]["points"].items():
        assert point == {**registered[variant], "Methanol": 50.0, "Phosphate": 30.0}
    assert "not confirmed" in found["mp_plated_phosphate30"]["basis"].lower()


def test_am11_records_which_start_point_the_operators_answer_selects_and_adds_none() -> None:
    """AM10 ran both phosphate levels so that the answer would select one without a new run.

    The operator answered 3.33 mM on 2026-12-22 and called the 30 a typo, which selects
    ``mp_plated``. AM11 records that selection only: it adds no start point, so the run and
    every registered value stay as they are, and AM10's own text is left as it was written.
    """
    import yaml

    amendments = yaml.safe_load((runner.REPO / runner.AMENDMENTS).read_text(encoding="utf-8"))["amendments"]
    am11 = next(a for a in amendments if a["id"] == "AM11")
    ids = [a["id"] for a in amendments]
    assert ids.index("AM11") > ids.index("AM10"), "an amendment is appended, never inserted"
    assert "start_points" not in am11 and am11["decided"] == "after_results"
    assert "mp_plated" in am11["change"] and "2026-12-22" in am11["reason"]
    assert "no new run" in am11["change"].lower()
    # the selection changes nothing the runner computes
    assert list(runner.amended_start_points({"amendments": amendments})) == ["mp_plated", "mp_plated_phosphate30"]


def test_a4_labels_take_the_expected_sign_from_the_given_start_point() -> None:
    """From the plated 50 mM the move to MP_plus raises methanol, so "raising methanol helps"
    expects a positive Shapley value; from the registered 150 mM it expects a negative one."""
    plan = {"A1": {"points": {"mp_primary": MP, "mp_plus": MPP}}}
    tests = pd.DataFrame({"family": ["H_tot"] * 6, "term": list(ea.FACTORS), "p_holm": [0.5] * 6})
    statements = [{"id": "s1", "rule": "directional", "factor": "Methanol", "raise_sign": 1, "date_gate": "prior"}]
    registered = runner.a4_labels(statements, _a1_stub(-2.0, -1.0), tests, plan).set_index("id")
    plated = runner.a4_labels(statements, _a1_stub(-2.0, -1.0), tests, plan, mp=PLATED).set_index("id")
    assert registered.loc["s1", "expected_sign"] == -1 and registered.loc["s1", "label"] == kla.SUPPORTED
    assert plated.loc["s1", "expected_sign"] == 1 and plated.loc["s1", "label"] == kla.CONTRADICTED


def test_directional_labels_at_a_start_point_sit_beside_the_registered_labels() -> None:
    plan = {"A1": {"points": {"mp_primary": MP, "mp_plus": MPP}}}
    tests = pd.DataFrame({"family": ["H_tot"] * 6, "term": list(ea.FACTORS), "p_holm": [0.5] * 6})
    statements = [
        {"id": "s1", "rule": "directional", "factor": "Methanol", "raise_sign": 1, "date_gate": "prior"},
        {"id": "s2", "rule": "importance", "factor": "PQQ", "raise_sign": None, "date_gate": "prior"},
        {"id": "s3", "rule": "directional", "factor": "PQQ", "raise_sign": 1, "date_gate": "recorded_later"},
    ]
    registered = runner.a4_labels(statements, _a1_stub(-2.0, -1.0), tests, plan)
    out = runner.a4_directional_at("mp_plated", PLATED, statements, _a1_stub(-2.0, -1.0), tests, plan, registered)
    assert list(out.id) == ["s1"]          # only statements the directional rule scores as priors
    row = out.iloc[0]
    assert row.start_point == "mp_plated"
    assert row.registered_expected_sign == -1 and row.registered_label == kla.SUPPORTED
    assert row.expected_sign == 1 and row.label == kla.CONTRADICTED
    assert row.start_level == 50.0 and row.mp_plus_level == 125.0


# The GP is fitted here to a small synthetic design, and what is asserted is the shape of the
# result and the M3 values, not the GP's. The optimizer's convergence notice for that design
# appears on Linux and not on macOS; it stays an error everywhere else.
@pytest.mark.filterwarnings("ignore:lbfgs failed to converge .*:sklearn.exceptions.ConvergenceWarning")
def test_a1_results_hold_every_model_and_variant_and_match_a_direct_call() -> None:
    c = _cells()
    cells = {"E1": c}
    plan = {"seeds": {"gp_fit": 0, "gp_posterior": 7}}
    starts = {"primary": PLATED, "zero_level_extrapolation": PLATED_ZERO}
    res = runner.a1_results(cells, starts, MPP, plan, B=200, seed=5)
    assert set(res["E1"]) == {"M3", "MQ", "M1", "GP"}
    assert set(res["E1"]["M3"]) == {"primary", "zero_level_extrapolation"}
    direct = runner.a1_linear(ea.ModelFamily(c), c.y.to_numpy(float), "M3", PLATED, MPP, B=200, seed=5)
    assert res["E1"]["M3"]["primary"] == direct


def test_directional_labels_at_a_start_point_are_empty_when_no_statement_is_directional() -> None:
    plan = {"A1": {"points": {"mp_primary": MP, "mp_plus": MPP}}}
    tests = pd.DataFrame({"family": ["H_tot"] * 6, "term": list(ea.FACTORS), "p_holm": [0.5] * 6})
    statements = [{"id": "s2", "rule": "importance", "factor": "PQQ", "raise_sign": None, "date_gate": "prior"}]
    registered = runner.a4_labels(statements, _a1_stub(-2.0, -1.0), tests, plan)
    out = runner.a4_directional_at("mp_plated", PLATED, statements, _a1_stub(-2.0, -1.0), tests, plan, registered)
    assert out.empty
    assert {"start_point", "registered_label", "start_level"} <= set(out.columns)


def test_a_start_point_is_refused_before_any_fit_when_a_scored_directional_factor_does_not_move() -> None:
    """#2282, #2283: the directional rule needs the direction of the factors it scores, and only
    of those. A start point may leave any other factor at its MP_plus level."""
    statements = [
        {"id": "s1", "rule": "directional", "factor": "Methanol", "raise_sign": 1, "date_gate": "prior"},
        {"id": "s2", "rule": "importance", "factor": "Co", "raise_sign": None, "date_gate": "prior"},
        {"id": "s3", "rule": "directional", "factor": "PQQ", "raise_sign": 1, "date_gate": "recorded_later"},
    ]
    assert runner.directional_prior_factors(statements) == ["Methanol"]

    def at_mp_plus(factor: str) -> dict:
        return runner.amended_start_points(_amendments(
            {"mp_plated": {"basis": "b", "primary": {**PLATED, factor: MPP[factor]},
                           "zero_level_extrapolation": {**PLATED_ZERO, factor: MPP[factor]}}}))

    with pytest.raises(SystemExit, match="Methanol"):
        runner.check_start_points_move(at_mp_plus("Methanol"), MPP, ["Methanol"])
    # Phosphate at MP_plus's level is a valid start point: no scored statement concerns it.
    runner.check_start_points_move(at_mp_plus("Phosphate"), MPP, ["Methanol"])
    runner.check_start_points_move(at_mp_plus("Co"), MPP, ["Methanol"])


def test_directional_labels_at_a_start_point_are_empty_for_an_empty_statement_list() -> None:
    """#2283: an added-statements file with no statement must not stop the run."""
    plan = {"A1": {"points": {"mp_primary": MP, "mp_plus": MPP}}}
    tests = pd.DataFrame({"family": ["H_tot"] * 6, "term": list(ea.FACTORS), "p_holm": [0.5] * 6})
    registered = runner.a4_labels([], _a1_stub(-2.0, -1.0), tests, plan)
    out = runner.a4_directional_at("mp_plated", PLATED, [], _a1_stub(-2.0, -1.0), tests, plan, registered)
    assert out.empty
    assert {"start_point", "id", "factor", "registered_label", "start_level"} <= set(out.columns)


def test_design_minimum_check_refuses_a_point_whose_level_is_not_a_number() -> None:
    """#2284: NaN compares false with everything, so the check must not be written as "> tolerance"."""
    c = _cells()
    designed = c[~c.is_control]
    on_minimum = {**MP, "Succinate": float(designed.Succinate.min()), "PQQ": float(designed.PQQ.min())}
    plan = {"A1": {"points": {"mp_primary": on_minimum}}}
    assert runner.check_design_minima(c, plan)["Succinate"] == on_minimum["Succinate"]
    with pytest.raises(SystemExit, match="Succinate"):
        runner.check_design_minima(c, {"A1": {"points": {"mp_primary": {**on_minimum, "Succinate": float("nan")}}}})


def test_amended_start_points_accept_an_integer_level() -> None:
    """A level written without a decimal point (YAML integer) is a number."""
    found = runner.amended_start_points(_amendments(
        {"mp_plated": {"basis": "b", "primary": {**PLATED, "Methanol": 50},
                       "zero_level_extrapolation": {**PLATED_ZERO, "Methanol": 50, "Succinate": 0, "PQQ": 0}}}))
    assert found["mp_plated"]["points"]["primary"]["Methanol"] == 50.0
    assert isinstance(found["mp_plated"]["points"]["zero_level_extrapolation"]["PQQ"], float)
