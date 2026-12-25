"""Tests for the native logistic / Gompertz curve fitter.

We synthesise a clean Gompertz curve with known parameters, add a small
amount of measurement noise, and verify the fitter recovers them within
loose tolerances. Also covers the "no-growth" guard that returns NaN
parameters when the OD span is below the activity threshold.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from scripts.fit_kinetic_curves import fit_one_well, gompertz, logistic


def _make_curve(model, *, A=0.5, mu_max=0.25, lag=4.0, t_end=48.0, n=144, noise=0.003,
                seed=42):
    rng = np.random.default_rng(seed)
    t = np.linspace(0.0, t_end, n)
    y0 = 0.1
    y = y0 + model(t, A, mu_max, lag) + rng.normal(0.0, noise, size=n)
    return t, y


@pytest.mark.parametrize("model_name,model_fn", [("gompertz", gompertz), ("logistic", logistic)])
def test_recover_known_parameters(model_name, model_fn):
    """Fitter recovers Gompertz/logistic parameters within ~10% of truth."""
    t, y = _make_curve(model_fn, A=0.5, mu_max=0.25, lag=4.0)
    params = fit_one_well(t, y, model=model_name)
    assert params["fit_ok"]
    assert params["R2"] > 0.99, f"Low R²: {params['R2']}"
    assert math.isclose(params["A"], 0.5, rel_tol=0.10)
    assert math.isclose(params["mu_max"], 0.25, rel_tol=0.15)
    assert abs(params["lag"] - 4.0) < 1.0  # absolute hours, ~quarter of t-range


def test_no_growth_well_returns_nan():
    """A flat OD trace (no growth) should bail out and report fit_ok=False."""
    t = np.linspace(0.0, 48.0, 144)
    y = 0.08 + np.random.default_rng(1).normal(0.0, 0.002, size=144)
    params = fit_one_well(t, y, model="gompertz")
    assert not params["fit_ok"]
    assert math.isnan(params["mu_max"])
    assert math.isnan(params["doubling_time_h"])
    # AUC is still meaningful (trapezoidal integral of the flat trace).
    assert params["AUC"] > 0


def test_doubling_time_matches_mu_max():
    """doubling_time_h = ln(2) / mu_max for any successful fit."""
    t, y = _make_curve(gompertz, A=0.4, mu_max=0.4, lag=2.0)
    params = fit_one_well(t, y, model="gompertz")
    assert params["fit_ok"]
    assert math.isclose(
        params["doubling_time_h"],
        math.log(2.0) / params["mu_max"],
        rel_tol=1e-9,
    )
