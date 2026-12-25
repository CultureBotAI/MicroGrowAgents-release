"""Tests for the kinetic-fit quality flag — issue #89.

`scripts/fit_kinetic_curves.py` has claimed in its own docstring, since it was written,
that one of its purposes is to

    Catch wells where the Gompertz / logistic model fits poorly (R² < 0.9)

but nothing ever filtered on that threshold. Ten of 292 round-2 wells sit below it, one
at R² = 0.074, and every one of them carried `fit_ok=True` into condition aggregates.

The consequence was not cosmetic. The bad wells concentrate in three conditions —
MPOB_009 (4 of 4 replicates), MPOB_001 and MPOB_024 (3 of 4 each) — and before the fix
those three held **three of the top five places** on the max-slope ranking, because a
curve that fits badly produces a spuriously steep slope.

The fix keeps two flags rather than one, and these tests defend that distinction:

* `fit_ok` — the optimiser converged on a curve with signal.
* `fit_quality_ok` — the fitted curve actually describes the data.

They answer different questions, and collapsing them would either discard sound
measurements (a well with a meaningless fit still has a valid measured curve, so
`AUC_above_baseline` remains correct) or launder bad parameters into a ranking.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import fit_kinetic_curves as fkc  # noqa: E402

TIMES = np.linspace(0.0, 47.7, 144)


def _clean_curve(a: float = 0.6, mu: float = 0.02, lag: float = 5.0, y0: float = 0.1):
    return y0 + fkc.gompertz(TIMES, a, mu, lag)


def _noise_curve(seed: int = 0, y0: float = 0.1):
    """No growth, only noise — the model has nothing to fit."""
    rng = np.random.default_rng(seed)
    return y0 + rng.normal(0.0, 0.25, size=TIMES.size)


# --------------------------------------------------------------------------
# The threshold is now enforced rather than merely documented
# --------------------------------------------------------------------------


def test_threshold_constant_matches_the_documented_value():
    assert fkc.R2_THRESHOLD == 0.9


def test_a_good_fit_passes_both_flags():
    out = fkc.fit_one_well(TIMES, _clean_curve())
    assert out["fit_ok"] is True
    assert out["fit_quality_ok"] is True
    assert out["R2"] >= fkc.R2_THRESHOLD


def test_a_converged_but_poor_fit_is_flagged_without_being_called_a_failure():
    """The exact case that slipped through: fit_ok True, quality bad."""
    out = fkc.fit_one_well(TIMES, _noise_curve())
    if not out["fit_ok"]:
        pytest.skip("this synthetic curve failed the signal gate, not the quality gate")
    assert out["R2"] < fkc.R2_THRESHOLD, out["R2"]
    assert out["fit_quality_ok"] is False
    assert out["fit_ok"] is True, "convergence and quality must stay distinguishable"


def test_failed_fits_report_quality_false_rather_than_omitting_the_key():
    """A missing key reads as 'not measured'; the answer here is 'no'."""
    flat = np.full(TIMES.size, 0.1)  # no signal at all
    out = fkc.fit_one_well(TIMES, flat)
    assert out["fit_ok"] is False
    assert out["fit_quality_ok"] is False


# --------------------------------------------------------------------------
# The two AUCs, which is why fit quality does not gate everything
# --------------------------------------------------------------------------


def test_auc_above_baseline_is_independent_of_the_fit():
    """It is a trapezoid over the measured curve, so a bad fit cannot corrupt it.

    This is the whole reason `requires_good_fit` is per-metric.
    """
    od = _noise_curve(seed=3)
    out = fkc.fit_one_well(TIMES, od)
    trapezoid = getattr(np, "trapezoid", np.trapz)
    assert out["AUC_above_baseline"] == pytest.approx(
        float(trapezoid(od - od[0], TIMES))
    )


def test_raw_auc_carries_the_baseline_and_the_corrected_one_does_not():
    """The PR #88 defect: `AUC` integrates unblanked OD, so it measures the inoculum."""
    high = fkc.fit_one_well(TIMES, _clean_curve(y0=0.5))
    low = fkc.fit_one_well(TIMES, _clean_curve(y0=0.1))
    assert high["AUC"] > low["AUC"], "raw AUC must differ on baseline alone"
    assert high["AUC_above_baseline"] == pytest.approx(
        low["AUC_above_baseline"], rel=1e-6
    ), "blank-corrected AUC must not"


def test_inverse_max_slope_is_named_for_what_it_is():
    """`doubling_time_h` is ln(2)/mu_max, which is h/OD and not a time."""
    out = fkc.fit_one_well(TIMES, _clean_curve())
    assert out["inverse_max_slope_h_per_OD"] == pytest.approx(out["doubling_time_h"])


@pytest.mark.parametrize("scale", [2.0, 4.0])
def test_mu_max_scales_with_the_y_axis_so_it_cannot_be_a_specific_rate(scale):
    """The dimensional argument, as an experiment on the fitter itself.

    A specific growth rate has units of 1/time and is therefore INVARIANT when the
    y-axis is rescaled — doubling every OD reading doubles the biomass and doubles the
    absolute slope, leaving the per-unit-biomass rate unchanged. An absolute slope has
    units of OD/time and scales with it.

    Measured: rescaling the curve by k multiplies the fitted `mu_max` by exactly k
    (0.0202 -> 0.0404 -> 0.0808 for k = 1, 2, 4, R² = 0.9999 throughout). So `mu_max` is
    a slope, this module's docstring calling it a "maximum specific growth rate" was
    wrong, and `ln(2)/mu_max` has units of hours-per-OD rather than hours.
    """
    baseline = 0.1
    unscaled = _clean_curve(y0=baseline)
    scaled = baseline + scale * (unscaled - baseline)

    a = fkc.fit_one_well(TIMES, unscaled)
    b = fkc.fit_one_well(TIMES, scaled)
    assert a["R2"] > 0.99 and b["R2"] > 0.99, (a["R2"], b["R2"])
    assert b["mu_max"] == pytest.approx(scale * a["mu_max"], rel=1e-3)
