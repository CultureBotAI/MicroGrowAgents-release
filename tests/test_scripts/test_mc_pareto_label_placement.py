"""Winner labels must stay inside the axes on the MC Pareto scatter (#709).

The published Figure 9 render showed "MPOB_0" and "MPOB_00": every label was offset 5 pt to
the RIGHT of its point unconditionally, and this axis MAXIMISES biomass, so the flagged
winners are by definition at the right edge and their labels always overflowed. Structural,
not unlucky — which is why it is worth a test rather than a look.
"""

from __future__ import annotations

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from scripts import mc_pareto_round2 as mcp  # noqa: E402

BIO = "OD600"


def _frame():
    """Two flagged winners at the extreme right, one flagged point at the left."""
    return pd.DataFrame(
        {
            "Condition_ID": ["MPOB_LEFT", "MPOB_MID", "MPOB_020", "MPOB_008"],
            f"{BIO}_mean": [0.02, 0.06, 0.119, 0.115],
            f"{BIO}_std": [0.001] * 4,
            "Nd_uM_mean": [3.0, 3.0, 2.3, 2.1],
            "Nd_uM_std": [0.1] * 4,
            "pareto_frequency": [0.9, 0.1, 0.871, 0.667],
        }
    )


def _annotations(ax):
    return {a.get_text(): a for a in ax.texts}


def test_right_edge_labels_are_flipped_inward():
    fig, ax = plt.subplots()
    try:
        mcp._draw_scatter(fig, ax, _frame(), "t2", "600 nm, same well", bio=BIO)
        ann = _annotations(ax)
        for name in ("MPOB_020", "MPOB_008"):
            assert name in ann, f"{name} has frequency >= 0.5 and must be labelled"
            a = ann[name]
            assert a.get_ha() == "right", f"{name} sits at the right edge; label must go left"
            assert a.xyann[0] < 0, f"{name} must be offset leftward, got {a.xyann}"
    finally:
        plt.close(fig)


def test_left_side_labels_keep_the_outward_offset():
    """The flip must be conditional, not a blanket reversal."""
    fig, ax = plt.subplots()
    try:
        mcp._draw_scatter(fig, ax, _frame(), "t2", "600 nm, same well", bio=BIO)
        a = _annotations(ax)["MPOB_LEFT"]
        assert a.get_ha() == "left"
        assert a.xyann[0] > 0
    finally:
        plt.close(fig)


def test_only_conditions_at_or_above_the_flag_threshold_are_labelled():
    fig, ax = plt.subplots()
    try:
        mcp._draw_scatter(fig, ax, _frame(), "t2", "600 nm, same well", bio=BIO)
        assert "MPOB_MID" not in _annotations(ax)  # frequency 0.1
    finally:
        plt.close(fig)


def test_a_degenerate_x_range_does_not_divide_by_zero():
    """One condition, or all at one x, must not raise."""
    df = _frame()
    df[f"{BIO}_mean"] = 0.05
    fig, ax = plt.subplots()
    try:
        mcp._draw_scatter(fig, ax, df, "t2", "600 nm, same well", bio=BIO)
    finally:
        plt.close(fig)


def test_the_axis_label_carries_the_biomass_provenance():
    """The same-well run must not be able to call itself Biolog 740 nm again."""
    fig, ax = plt.subplots()
    try:
        mcp._draw_scatter(fig, ax, _frame(), "t2", "600 nm, same well as the Nd read", bio=BIO)
        assert "600 nm, same well as the Nd read" in ax.get_xlabel()
        assert "740" not in ax.get_xlabel()
    finally:
        plt.close(fig)
