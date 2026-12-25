"""Figure 6 is drawn from data now, and says which quantity it drew (#712).

The published panel A was a crop of a raster extracted from the document, and its Δ-slope
column matched no data path — it reported +16% for MPOB_045 where the 590 nm fits give
−2%, a sign flip. So the properties worth pinning are that the numbers come from the
declared estimator, that the comparison is own-plate, and that the header names the
quantity rather than saying "μ_max" (#683/#684/#691).
"""

from __future__ import annotations

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from scripts.figures import build_figure6 as f6


def _per_well():
    """Two plates; the control differs between them, so own-plate matters."""
    rows = []
    for well, (cond, plate, auc, mu) in enumerate(
        [
            ("ctrl_media", 1, 4.0, 0.0060),
            ("ctrl_media", 1, 4.0, 0.0060),
            ("MPOB_008", 1, 8.0, 0.0090),  # +100% AUC, +50% slope vs plate 1
            ("ctrl_media", 2, 2.0, 0.0100),
            ("MPOB_058", 2, 1.0, 0.0050),  # -50% AUC, -50% slope vs plate 2
        ]
    ):
        rows.append(
            {
                "Condition_ID": cond,
                "Plate": plate,
                "AUC_above_baseline": auc,
                "mu_max": mu,
                "fit_quality_ok": True,
                "Well": f"A{well}",
            }
        )
    return pd.DataFrame(rows)


def test_deltas_are_against_the_conditions_own_plate():
    """Cross-plate would measure condition and plate at once; this design cannot split them."""
    out = f6.condition_deltas(_per_well(), conditions=("MPOB_008", "MPOB_058")).set_index(
        "condition"
    )
    assert out.loc["MPOB_008", "auc_pct"] == pytest.approx(100.0)
    assert out.loc["MPOB_008", "slope_pct"] == pytest.approx(50.0)
    # Against plate 2's own control, not plate 1's — a cross-plate reading would give +100%.
    assert out.loc["MPOB_058", "auc_pct"] == pytest.approx(-50.0)
    assert out.loc["MPOB_058", "slope_pct"] == pytest.approx(-50.0)


def test_unacceptable_fits_are_excluded():
    pw = _per_well()
    pw.loc[pw["Condition_ID"] == "MPOB_008", "fit_quality_ok"] = False
    with pytest.raises(ValueError, match="no acceptable fits"):
        f6.condition_deltas(pw, conditions=("MPOB_008",))


def test_a_condition_on_a_plate_with_no_control_is_refused():
    pw = _per_well()
    pw.loc[pw["Condition_ID"] == "MPOB_008", "Plate"] = 9
    with pytest.raises(ValueError, match="carries no ctrl_media"):
        f6.condition_deltas(pw, conditions=("MPOB_008",))


def test_a_decrease_keeps_its_sign_and_gets_a_real_minus():
    """MPOB_045 is the whole point: published +16%, actual −2%."""
    assert f6._fmt(-2.4) == "−2 %"
    assert "-" not in f6._fmt(-2.4), "use U+2212, not a hyphen, in a figure"
    assert f6._fmt(31.6) == "+32 %"


def test_the_header_names_the_quantity_and_not_mu_max():
    """The published render's header read 'Δ μ_max' — the phrasing #683/#684 retired."""
    assert "OD h⁻¹" in f6.SLOPE_HEADER
    assert "maximum slope" in f6.SLOPE_HEADER
    for bad in ("μ_max", "mu_max", "growth rate"):
        assert bad not in f6.SLOPE_HEADER


def test_the_figure_builds_with_both_panels_and_no_clipped_header():
    nd = pd.DataFrame(
        {
            "timepoint": ["t2", "t3"],
            "MPOB_019_mean": [1.70, 2.99],
            "MPOB_019_std": [0.39, 0.36],
            "ctrl_media_mean": [2.52, 4.90],
            "ctrl_media_std": [0.70, 1.44],
        }
    )
    deltas = f6.condition_deltas(_per_well(), conditions=("MPOB_008", "MPOB_058"))
    fig = f6.build_figure(deltas, nd)
    try:
        assert len(fig.axes) == 2
        table = next(c for c in fig.axes[0].get_children() if isinstance(c, matplotlib.table.Table))
        cells = table.get_celld()
        header_h = cells[(0, 0)].get_height()
        body_h = cells[(1, 0)].get_height()
        assert header_h > body_h, "the 3-line header needs a taller row than the body"
    finally:
        plt.close(fig)


def _nd():
    return pd.DataFrame(
        {
            "timepoint": ["t2", "t3"],
            "MPOB_019_mean": [1.70, 2.99],
            "MPOB_019_std": [0.39, 0.36],
            "ctrl_media_mean": [2.52, 4.90],
            "ctrl_media_std": [0.70, 1.44],
        }
    )


class TestPanelBCarriesElapsedTimeAndWavelength:
    """B0: every figure carries wavelength AND elapsed time. Panel B said neither.

    The axis read bare t1/t2/t3, which means nothing to a reader, while the caption
    already said "at 6 h and 9 h" — so the figure and its caption used different
    vocabulary for the same instants.
    """

    def _fig(self):
        deltas = f6.condition_deltas(_per_well(), conditions=("MPOB_008", "MPOB_058"))
        return f6.build_figure(deltas, _nd())

    def test_ticks_are_elapsed_hours_not_timepoint_codes(self):
        fig = self._fig()
        try:
            labels = [t.get_text() for t in fig.axes[1].get_xticklabels()]
            assert labels == ["6 h", "9 h"]
            assert not any(lbl.startswith("t") for lbl in labels)
        finally:
            plt.close(fig)

    def test_the_title_follows_the_axis(self):
        """Leaving 't2/t3' in the title would move the meaningless label, not remove it."""
        fig = self._fig()
        try:
            title = fig.axes[1].get_title()
            assert "6 h" in title and "9 h" in title
            assert "t2" not in title and "t3" not in title
        finally:
            plt.close(fig)

    def test_the_readout_is_named_on_the_panel(self):
        fig = self._fig()
        try:
            ylabel = fig.axes[1].get_ylabel()
            assert "660" in ylabel and "arsenazo" in ylabel.lower()
        finally:
            plt.close(fig)

    def test_an_unrecognised_timepoint_is_passed_through_not_guessed(self):
        nd = _nd()
        nd.loc[1, "timepoint"] = "t9"
        deltas = f6.condition_deltas(_per_well(), conditions=("MPOB_008",))
        fig = f6.build_figure(deltas, nd)
        try:
            assert [t.get_text() for t in fig.axes[1].get_xticklabels()] == ["6 h", "t9"]
        finally:
            plt.close(fig)
