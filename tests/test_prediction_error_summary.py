"""Error summaries reuse complete retained predictions without fitting (#1358)."""

import numpy as np
import pytest

from microgrowagents.analysis.prediction_error_summary import (
    paired_error_bootstrap,
    point_metrics,
)


def test_closed_form_metrics_use_pooled_squared_error():
    result = point_metrics([1, 2, 3, 4], [1, 2, 3, 8], k=2)
    assert result["n"] == 4
    assert result["rmse"] == pytest.approx(2)
    assert result["mae"] == pytest.approx(1)
    assert result["r2"] == pytest.approx(1 - 16 / 5)
    assert result["spearman"] == pytest.approx(1)
    assert result["precision_at_k"] == pytest.approx(1)
    assert result["precision_at_k_reason"] is None


def test_rmse_and_r2_order_models_identically_on_the_same_observations():
    observed = np.array([0, 1, 2, 3, 4, 5])
    better = point_metrics(observed, observed + 0.5)
    worse = point_metrics(observed, observed + 1)
    assert better["rmse"] < worse["rmse"]
    assert better["r2"] > worse["r2"]
    assert better["r2"] == pytest.approx(
        1 - better["n"] * better["rmse"] ** 2 / np.sum((observed - observed.mean()) ** 2)
    )


def test_mae_and_rmse_distinguish_isolated_large_misses_from_uniform_errors():
    observed = np.arange(6, dtype=float)
    isolated = point_metrics(observed, observed + [0, 0, 0, 0, 0, 6])
    uniform = point_metrics(observed, observed + 1.5)
    assert isolated["mae"] < uniform["mae"]
    assert isolated["rmse"] > uniform["rmse"]


def test_rank_metrics_use_descending_top_k_and_average_tied_ranks():
    result = point_metrics([1, 2, 3, 4], [2, 1, 4, 3], k=1)
    assert result["spearman"] == pytest.approx(0.6)
    assert result["precision_at_k"] == 0
    result = point_metrics([1, 1, 3, 4], [1, 1, 3, 4], k=2)
    assert result["spearman"] == pytest.approx(1)
    assert result["precision_at_k"] == 1


@pytest.mark.parametrize(
    ("observed", "predicted", "reason"),
    [
        ([1, 3, 3], [1, 2, 3], "observed"),
        ([1, 2, 3], [1, 3, 3], "predicted"),
        ([1, 3, 3], [1, 3, 3], "observed and predicted"),
    ],
)
def test_top_k_boundary_ties_are_explicitly_undefined(observed, predicted, reason):
    result = point_metrics(observed, predicted, k=1)
    assert result["precision_at_k"] is None
    assert reason in result["precision_at_k_reason"]
    assert "boundary" in result["precision_at_k_reason"]


def test_constant_observations_have_undefined_r2_and_spearman():
    result = point_metrics([2, 2, 2], [1, 2, 3], k=3)
    assert result["r2"] is None
    assert result["spearman"] is None
    assert result["rmse"] == pytest.approx(np.sqrt(2 / 3))
    assert result["precision_at_k"] == 1


@pytest.mark.parametrize("prediction", [[2, 2, 2], [2, 2 + 1e-10, 2 + 2e-10]])
def test_constant_or_near_constant_predictions_do_not_report_spearman(prediction):
    assert point_metrics([1, 2, 3], prediction, k=3)["spearman"] is None


@pytest.mark.parametrize(
    ("observed", "predicted"),
    [
        ([], []),
        ([1], [1]),
        ([[1, 2]], [1, 2]),
        ([1, 2], [[1, 2]]),
        ([1, 2], [1, 2, 3]),
        ([1, float("nan")], [1, 2]),
        ([1, 2], [float("inf"), 2]),
        ([1, 2], [1, "bad"]),
    ],
)
def test_invalid_arrays_are_refused_for_both_helpers(observed, predicted):
    with pytest.raises(ValueError):
        point_metrics(observed, predicted, k=1)
    with pytest.raises(ValueError):
        paired_error_bootstrap(observed, {"model": predicted}, iterations=2, seed=1)


@pytest.mark.parametrize("k", [True, False, 0, -1, 3, 1.5, "1"])
def test_top_k_must_be_an_integer_within_observation_count(k):
    with pytest.raises(ValueError, match="k"):
        point_metrics([1, 2], [1, 2], k=k)


def test_bootstrap_uses_shared_condition_draws_for_every_model():
    observed = np.array([1, 2, 4, 8], dtype=float)
    residuals = np.array([1, 2, 3, 4], dtype=float)
    predictions = {"a": observed + residuals, "b": observed + 2 * residuals}
    draws = paired_error_bootstrap(observed, predictions, iterations=17, seed=42)
    indices = np.random.default_rng(42).integers(0, 4, size=(17, 4))
    expected_rmse = np.sqrt(np.mean(residuals[indices] ** 2, axis=1))
    expected_mae = np.mean(residuals[indices], axis=1)
    np.testing.assert_allclose(draws["a"]["rmse"], expected_rmse)
    np.testing.assert_allclose(draws["a"]["mae"], expected_mae)
    np.testing.assert_allclose(draws["b"]["rmse"] - draws["a"]["rmse"], expected_rmse)
    np.testing.assert_allclose(draws["b"]["mae"] - draws["a"]["mae"], expected_mae)
    assert not np.allclose(draws["a"]["rmse"], draws["a"]["mae"])


def test_bootstrap_identical_predictions_have_zero_paired_difference():
    draws = paired_error_bootstrap(
        [1, 2, 3], {"a": [2, 4, 8], "b": [2, 4, 8]}, iterations=20, seed=2
    )
    for metric in ("rmse", "mae"):
        np.testing.assert_array_equal(draws["a"][metric], draws["b"][metric])


def test_bootstrap_is_reproducible_independent_of_model_mapping_order():
    observed = [1, 2, 3]
    predictions = {"a": [2, 4, 8], "b": [3, 7, 9]}
    first = paired_error_bootstrap(observed, predictions, iterations=20, seed=2)
    second = paired_error_bootstrap(
        observed, dict(reversed(list(predictions.items()))), iterations=20, seed=2
    )
    other_seed = paired_error_bootstrap(observed, predictions, iterations=20, seed=3)
    for label in predictions:
        for metric in ("rmse", "mae"):
            np.testing.assert_array_equal(first[label][metric], second[label][metric])
    assert not np.array_equal(first["a"]["rmse"], other_seed["a"]["rmse"])


def test_zero_seed_is_valid_and_reproduces_numpy_draws():
    observed = np.array([1, 2, 3], dtype=float)
    residuals = np.array([1, 2, 4], dtype=float)
    result = paired_error_bootstrap(observed, {"a": observed + residuals}, iterations=9, seed=0)
    indices = np.random.default_rng(0).integers(0, 3, size=(9, 3))
    np.testing.assert_allclose(result["a"]["rmse"], np.sqrt(np.mean(residuals[indices] ** 2, axis=1)))
    np.testing.assert_allclose(result["a"]["mae"], np.mean(residuals[indices], axis=1))


@pytest.mark.parametrize("argument", [True, False, -1, 1.5, "3"])
@pytest.mark.parametrize("field", ["iterations", "seed"])
def test_bootstrap_parameters_refuse_boolean_noninteger_and_negative_values(argument, field):
    kwargs = {"iterations": 3, "seed": 2}
    kwargs[field] = argument
    with pytest.raises(ValueError, match=field):
        paired_error_bootstrap([1, 2], {"a": [2, 3]}, **kwargs)


def test_bootstrap_iterations_must_be_positive():
    with pytest.raises(ValueError, match="iterations"):
        paired_error_bootstrap([1, 2], {"a": [2, 3]}, iterations=0, seed=0)


@pytest.mark.parametrize("predictions", [{}, {"": [1, 2]}, {" ": [1, 2]}, {1: [1, 2]}])
def test_bootstrap_requires_named_prediction_models(predictions):
    with pytest.raises(ValueError, match="model"):
        paired_error_bootstrap([1, 2], predictions, iterations=2, seed=1)


def test_group_bootstrap_retains_all_rows_and_uses_pooled_row_weighting():
    observed = np.array([10, 20, 30, 40], dtype=float)
    errors = np.array([1, 2, 4, 8], dtype=float)
    # A has three rows, B one. An A+B draw must weight all four rows equally.
    groups = ["B", "A", "A", "A"]
    result = paired_error_bootstrap(
        observed,
        {"model": observed + errors, "twice": observed + 2 * errors},
        iterations=30,
        seed=19,
        groups=groups,
    )
    group_draws = np.random.default_rng(19).integers(0, 2, size=(30, 2))
    members = [np.array([1, 2, 3]), np.array([0])]
    expected_rmse, expected_mae = [], []
    for draw in group_draws:
        sampled_errors = errors[np.concatenate([members[index] for index in draw])]
        expected_rmse.append(np.sqrt(np.mean(sampled_errors**2)))
        expected_mae.append(np.mean(np.abs(sampled_errors)))
    np.testing.assert_allclose(result["model"]["rmse"], expected_rmse)
    np.testing.assert_allclose(result["model"]["mae"], expected_mae)
    np.testing.assert_allclose(result["twice"]["rmse"], 2 * np.array(expected_rmse))
    np.testing.assert_allclose(result["twice"]["mae"], 2 * np.array(expected_mae))
    mixed = np.flatnonzero(group_draws[:, 0] != group_draws[:, 1])
    assert len(mixed) > 0
    assert result["model"]["mae"][mixed[0]] == pytest.approx(15 / 4)
    assert result["model"]["mae"][mixed[0]] != pytest.approx((1 + 14 / 3) / 2)


def test_group_bootstrap_is_invariant_to_input_row_permutation():
    observed = np.array([10, 20, 30, 40], dtype=float)
    predicted = observed + [1, 2, 4, 8]
    groups = np.array(["B", "A", "A", "A"])
    order = [3, 1, 0, 2]
    first = paired_error_bootstrap(observed, {"a": predicted}, 10, 5, groups=groups)
    second = paired_error_bootstrap(
        observed[order], {"a": predicted[order]}, 10, 5, groups=groups[order]
    )
    for metric in ("rmse", "mae"):
        np.testing.assert_allclose(first["a"][metric], second["a"][metric])


@pytest.mark.parametrize(
    "groups", [[], ["a"], ["a", "b", "c"], ["a", ""], ["a", 1], [["a", "b"]], ["a", "a"]]
)
def test_group_bootstrap_refuses_malformed_or_single_group_inputs(groups):
    with pytest.raises(ValueError, match="groups"):
        paired_error_bootstrap([1, 2], {"a": [2, 3]}, 10, 5, groups=groups)
