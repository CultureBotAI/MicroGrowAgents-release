"""Regression tests for shared-control bootstrap and tie-aware ranking (#1253)."""

import numpy as np
import pandas as pd
import pytest

from microgrowagents.analysis.plate_control_sensitivity import (
    bootstrap_means,
    rank_candidates,
)


def wells() -> pd.DataFrame:
    """Return distinct plate controls and two candidates sharing plate one."""
    return pd.DataFrame(
        [
            (1, "A1", "ctrl_media", 1.0),
            (1, "A2", "ctrl_media", 5.0),
            (1, "B1", "candidate_b", 11.0),
            (1, "B2", "candidate_b", 15.0),
            (1, "C1", "candidate_a", 20.0),
            (1, "C2", "candidate_a", 28.0),
            (2, "A1", "ctrl_media", 100.0),
            (2, "A2", "ctrl_media", 200.0),
            (2, "B1", "candidate_c", 300.0),
            (2, "B2", "candidate_c", 400.0),
        ],
        columns=["plate", "well", "condition", "auc"],
    )


def test_shared_control_draw_is_reused_across_candidates_and_methods() -> None:
    result = bootstrap_means(wells(), seed=13, n_bootstrap=200)
    assert result.candidate_ids == ("candidate_a", "candidate_b", "candidate_c")
    assert result.candidate_plates == (1, 1, 2)
    assert result.plate_ids == (1, 2)
    assert result.candidate_means.shape == (200, 3)
    assert result.control_means.shape == (200, 2)
    expected_control = result.control_means[:, [0, 0, 1]]
    np.testing.assert_array_equal(result.raw, result.candidate_means)
    np.testing.assert_array_equal(result.subtracted, result.raw - expected_control)
    np.testing.assert_array_equal(result.ratio, result.raw / expected_control)
    np.testing.assert_array_equal(result.raw - result.subtracted, expected_control)
    assert len(np.unique(result.control_means[:, 0])) == 3
    assert not result.zero_control_mask.any()


def test_plate_controls_are_not_pooled_and_candidates_resample_independently() -> None:
    result = bootstrap_means(wells(), seed=29, n_bootstrap=200)
    assert set(result.control_means[:, 0]) == {1.0, 3.0, 5.0}
    assert set(result.control_means[:, 1]) == {100.0, 150.0, 200.0}
    # Independently sampled candidate groups do not share a replicate draw.
    a_draw = (result.raw[:, 0] - 20) / 4
    b_draw = (result.raw[:, 1] - 11) / 2
    assert np.any(a_draw != b_draw)
    assert set(a_draw) == {0.0, 1.0, 2.0}
    assert set(b_draw) == {0.0, 1.0, 2.0}


def test_bootstrap_is_seeded_order_invariant_and_does_not_mutate_input() -> None:
    frame = wells()
    before = frame.copy(deep=True)
    first = bootstrap_means(frame, seed=3, n_bootstrap=100)
    reordered = bootstrap_means(
        frame.sample(frac=1, random_state=9), seed=3, n_bootstrap=100
    )
    different = bootstrap_means(frame, seed=4, n_bootstrap=100)
    np.testing.assert_array_equal(first.candidate_means, reordered.candidate_means)
    np.testing.assert_array_equal(first.control_means, reordered.control_means)
    assert not np.array_equal(first.candidate_means, different.candidate_means)
    pd.testing.assert_frame_equal(frame, before)


@pytest.mark.parametrize("control", [-2.0, 0.0])
def test_zero_and_negative_controls_preserve_ratio_semantics(control: float) -> None:
    frame = wells()
    frame.loc[(frame["plate"] == 1) & (frame["condition"] == "ctrl_media"), "auc"] = control
    result = bootstrap_means(frame, seed=7, n_bootstrap=25)
    np.testing.assert_array_equal(result.zero_control_mask[:, :2], control == 0)
    assert not result.zero_control_mask[:, 2].any()
    if control == 0:
        assert np.isnan(result.ratio[:, :2]).all()
        np.testing.assert_array_equal(result.subtracted[:, :2], result.raw[:, :2])
    else:
        np.testing.assert_array_equal(result.ratio[:, :2], result.raw[:, :2] / control)
        assert (result.ratio[:, :2] < 0).all()
    assert np.isfinite(result.ratio[:, 2]).all()


@pytest.mark.parametrize("bad_auc", [np.nan, np.inf, -np.inf])
def test_nonfinite_auc_is_rejected(bad_auc: float) -> None:
    frame = wells()
    frame.loc[0, "auc"] = bad_auc
    with pytest.raises(ValueError, match="finite"):
        bootstrap_means(frame, seed=1, n_bootstrap=10)


def test_duplicate_plate_well_is_rejected() -> None:
    frame = pd.concat([wells(), wells().iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="plate.*well"):
        bootstrap_means(frame, seed=1, n_bootstrap=10)


def test_candidate_on_multiple_plates_is_rejected() -> None:
    frame = wells()
    frame.loc[frame["condition"] == "candidate_c", "condition"] = "candidate_a"
    with pytest.raises(ValueError, match="one plate"):
        bootstrap_means(frame, seed=1, n_bootstrap=10)


@pytest.mark.parametrize("remove_index", [[6, 7], [0], [2]])
def test_controls_and_two_wells_per_group_are_required(remove_index: list[int]) -> None:
    frame = wells().drop(index=remove_index)
    with pytest.raises(ValueError, match="control|two wells"):
        bootstrap_means(frame, seed=1, n_bootstrap=10)


@pytest.mark.parametrize("column", ["plate", "well", "condition", "auc"])
def test_missing_columns_are_rejected(column: str) -> None:
    with pytest.raises(ValueError, match="columns"):
        bootstrap_means(wells().drop(columns=column), seed=1, n_bootstrap=10)


@pytest.mark.parametrize("n_bootstrap", [0, -1, 1.5, True])
def test_invalid_bootstrap_count_is_rejected(n_bootstrap: int) -> None:
    with pytest.raises(ValueError, match="n_bootstrap"):
        bootstrap_means(wells(), seed=1, n_bootstrap=n_bootstrap)


def test_average_descending_ranks_and_fractional_top_k_ties() -> None:
    result = rank_candidates(np.array([[10, 9, 9, 1], [5, 5, 5, 5]], dtype=float), top_k=2)
    np.testing.assert_array_equal(result.average_ranks, [[1, 2.5, 2.5, 4], [2.5] * 4])
    np.testing.assert_array_equal(result.top_k_membership, [[1, 0.5, 0.5, 0], [0.5] * 4])
    np.testing.assert_array_equal(result.top_k_membership.sum(axis=1), [2, 2])
    np.testing.assert_array_equal(result.valid_rows, [True, True])
    assert result.invalid_row_count == 0


@pytest.mark.parametrize("bad_value", [np.nan, np.inf, -np.inf])
def test_nonfinite_candidate_invalidates_the_whole_ranking_row(bad_value: float) -> None:
    result = rank_candidates(np.array([[3, bad_value, 1], [3, 2, 1]]), top_k=1)
    assert np.isnan(result.average_ranks[0]).all()
    assert np.isnan(result.top_k_membership[0]).all()
    np.testing.assert_array_equal(result.average_ranks[1], [1, 2, 3])
    np.testing.assert_array_equal(result.top_k_membership[1], [1, 0, 0])
    np.testing.assert_array_equal(result.valid_rows, [False, True])
    assert result.invalid_row_count == 1


@pytest.mark.parametrize("top_k", [0, 4, 1.5, True])
def test_invalid_top_k_is_rejected(top_k: int) -> None:
    with pytest.raises(ValueError, match="top_k"):
        rank_candidates(np.array([[3, 2, 1]], dtype=float), top_k=top_k)


def test_ranking_requires_two_dimensional_nonempty_candidate_array() -> None:
    for values in (np.array([3.0, 2.0]), np.empty((2, 0))):
        with pytest.raises(ValueError, match="two-dimensional|candidate"):
            rank_candidates(values, top_k=1)
