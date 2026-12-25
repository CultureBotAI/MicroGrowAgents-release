"""The two quantities named mu_max, and the guard between them (#691).

The collision already produced two different published PQQ spreads — 42x from the
collaborator's specific growth rate, 35x from this repository's fitted maximum slope,
both correct, neither naming its estimator. These tests hold the registry to describing
the right quantity for each column and to refusing a frame that carries both silently.
"""

from __future__ import annotations

import pandas as pd
import pytest

from microgrowagents.analysis import mu_max_estimators as mm


def test_the_two_estimators_are_not_described_as_the_same_quantity():
    assert mm.INHOUSE_MAX_SLOPE.unit == "OD/h"
    assert mm.COLLABORATOR_SPECIFIC_RATE.unit == "1/h"
    assert mm.INHOUSE_MAX_SLOPE.quantity != mm.COLLABORATOR_SPECIFIC_RATE.quantity
    assert "specific growth rate" not in mm.INHOUSE_MAX_SLOPE.quantity


@pytest.mark.parametrize(
    "column",
    ["mu_max_740_mean_per_h", "mu_max_590_mean_per_h"],
)
def test_collaborator_columns_are_recognised_by_suffix_not_by_a_fixed_list(column):
    """A new wavelength must classify the same way, not fall through as unknown."""
    assert mm.collaborator_columns([column]) == (column,)
    assert mm.describe_columns([column])[column] is mm.COLLABORATOR_SPECIFIC_RATE


def test_inhouse_columns_cover_the_legacy_name_and_its_sibling():
    found = mm.describe_columns(["mu_max", mm.INHOUSE_SIBLING_COLUMN])
    assert set(found) == {"mu_max", mm.INHOUSE_SIBLING_COLUMN}
    assert all(e is mm.INHOUSE_MAX_SLOPE for e in found.values())


def test_a_frame_carrying_only_one_estimator_is_fine():
    mm.assert_single_estimator(pd.DataFrame({"mu_max": [0.01]}))
    mm.assert_single_estimator(pd.DataFrame({"mu_max_740_mean_per_h": [0.25]}))
    mm.assert_single_estimator(pd.DataFrame({"Condition_ID": ["MPOB_001"]}))


def test_a_join_carrying_both_raises_and_names_both():
    """The failure mode: ranking or differencing one column that is really two."""
    joined = pd.DataFrame({"mu_max": [0.0098], "mu_max_590_mean_per_h": [0.296]})
    with pytest.raises(ValueError) as excinfo:
        mm.assert_single_estimator(joined, context="joined per-condition frame")
    message = str(excinfo.value)
    assert "joined per-condition frame" in message
    assert "mu_max_590_mean_per_h" in message
    assert "OD/h" in message and "1/h" in message


def test_the_data_dictionary_names_both_quantities_and_forbids_differencing():
    text = mm.data_dictionary_markdown()
    assert "mu_max" in text and mm.INHOUSE_SIBLING_COLUMN in text
    assert "OD/h" in text and "1/h" in text
    flat = " ".join(text.replace("*", "").split())
    assert "Do not difference the two." in flat


def test_the_guard_reaches_the_aggregate_names_the_join_actually_uses():
    """The columns fit_kinetic_curves.py joins on, not the raw per-well names.

    The first version of this guard matched only the literals ``mu_max`` and
    ``max_slope_od_per_h``, so it stayed silent on the one frame it exists for: the
    per-condition comparison, where the aggregate has already been renamed. Found by
    running the generator against the real round-2 data, not by reading the guard.
    """
    comparison_columns = [
        "Condition_ID",
        "mu_max_inhouse",
        "mu_max_inhouse_std",
        "max_slope_inhouse_od_per_h",
        "AUC_inhouse",
        "mu_max_740_mean_per_h",
        "AUC_740_mean",
    ]
    described = mm.describe_columns(comparison_columns)
    assert described["mu_max_inhouse"] is mm.INHOUSE_MAX_SLOPE
    assert described["max_slope_inhouse_od_per_h"] is mm.INHOUSE_MAX_SLOPE
    assert described["mu_max_740_mean_per_h"] is mm.COLLABORATOR_SPECIFIC_RATE
    assert "AUC_inhouse" not in described

    frame = pd.DataFrame({c: [1.0] for c in comparison_columns})
    with pytest.raises(ValueError, match="two DIFFERENT quantities"):
        mm.assert_single_estimator(frame)


def test_the_collaborator_column_is_not_swept_into_the_inhouse_family():
    """The two patterns must not overlap, or the guard can never fire."""
    assert mm.inhouse_columns(["mu_max_740_mean_per_h"]) == ()
    assert mm.collaborator_columns(["mu_max", "max_slope_od_per_h", "mu_max_inhouse"]) == ()
