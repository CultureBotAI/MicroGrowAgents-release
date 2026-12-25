"""Round-2 Nd plate-blocked response surface (#732).

A classical (non-GP) alternative to `analyze_round2_nd_within_plate.py`'s
own-plate-only contrast: an additive OLS response surface,
`abs660 ~ factors + C(Plate)`. The one property the whole design rests on --
that the model-implied contrast between a condition and ctrl_media is
algebraically INDEPENDENT of which plate they're evaluated on, because the
Plate terms are additive and cancel -- is verified directly here on synthetic
data with a known ground truth, not just smoke-tested against the real file.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import analyze_round2_plate_blocked_response_surface as rs  # noqa: E402


FACTORS = rs.FACTORS


def _synthetic_frame(rng, n_conditions=20, n_plates=4, reps=4, plate_effect=0.0,
                      factor_coefs=None, noise_sd=0.001):
    """One condition per plate (the real design's confound), plus ctrl_media
    replicated on every plate -- same structure as the real master file."""
    if factor_coefs is None:
        factor_coefs = {"Phosphates": -0.001, "NH4SO4": 0.0008, "CoCl2": 0.0,
                         "Succinate": 0.002, "Methanol": 0.0005, "PQQ": 0.0}
    factor_ranges = {"Phosphates": (5, 35), "NH4SO4": (10, 100), "CoCl2": (0.0005, 0.01),
                      "Succinate": (10, 300), "Methanol": (50, 350), "PQQ": (0.0001, 0.005)}
    rows = []
    plate_offsets = {p: plate_effect * (p - (n_plates + 1) / 2) for p in range(1, n_plates + 1)}

    ctrl_factors = {f: (lo + hi) / 2 for f, (lo, hi) in factor_ranges.items()}
    for plate in range(1, n_plates + 1):
        for rep in range(reps):
            mean = 0.05 + plate_offsets[plate]
            for f, coef in factor_coefs.items():
                mean += coef * ctrl_factors[f]
            rows.append({"Condition_ID": "ctrl_media", "Plate": plate,
                         **ctrl_factors, "response": mean + rng.normal(0, noise_sd)})

    for i in range(n_conditions):
        plate = (i % n_plates) + 1
        cond_factors = {f: rng.uniform(lo, hi) for f, (lo, hi) in factor_ranges.items()}
        mean = 0.05 + plate_offsets[plate]
        for f, coef in factor_coefs.items():
            mean += coef * cond_factors[f]
        for rep in range(reps):
            rows.append({"Condition_ID": f"MPOB_{i:03d}", "Plate": plate,
                         **cond_factors, "response": mean + rng.normal(0, noise_sd)})
    return pd.DataFrame(rows)


class TestBuildModelFrame:
    def test_excludes_nd_standards(self):
        df = pd.DataFrame({
            "Condition_ID": ["MPOB_001", "ctrl_media", "Nd_1.875uM"],
            "Plate": [1, 1, 1],
            **{f: [1.0, 1.0, np.nan] for f in FACTORS},
        })
        frame = rs.build_model_frame(df)
        assert set(frame.Condition_ID) == {"MPOB_001", "ctrl_media"}

    def test_z_scores_each_factor(self):
        rng = np.random.default_rng(0)
        df = _synthetic_frame(rng)
        frame = rs.build_model_frame(df.rename(columns={"response": "abs660_t2"}))
        for f in FACTORS:
            col = frame[f"{f}_z"]
            assert abs(col.mean()) < 1e-9
            assert abs(col.std() - 1.0) < 1e-9


class TestPlateIndependenceProperty:
    """The core mathematical claim the whole script rests on."""

    def test_model_implied_contrast_is_independent_of_which_plate_a_condition_sits_on(self):
        rng = np.random.default_rng(42)
        df = _synthetic_frame(rng, plate_effect=0.01, noise_sd=0.0)  # noiseless: exact recovery
        df = df.rename(columns={"response": "abs660_t2"})
        frame = rs.build_model_frame(df)
        model = rs.fit_response_surface(frame, "abs660_t2")

        cond_row = frame[frame.Condition_ID == "MPOB_005"].iloc[0]
        ctrl_row = frame[frame.Condition_ID == "ctrl_media"].iloc[0]
        contrast = rs._contrast_vector(model, cond_row, ctrl_row)
        baseline = model.t_test(contrast)
        baseline_effect = float(np.asarray(baseline.effect).reshape(-1)[0])

        # Same condition row, but pretend it were evaluated with the control row
        # taken from every OTHER plate in turn -- the contrast vector must be
        # bit-for-bit identical each time, because every C(Plate) coefficient
        # is excluded from it by construction (see _contrast_vector).
        for plate in sorted(frame.Plate.unique()):
            other_ctrl_row = ctrl_row.copy()
            other_ctrl_row["Plate"] = plate
            other_contrast = rs._contrast_vector(model, cond_row, other_ctrl_row)
            np.testing.assert_array_equal(other_contrast, contrast)

        assert baseline_effect != 0.0  # sanity: the contrast isn't trivially zero

    def test_recovers_a_known_factor_effect_with_no_plate_effect(self):
        rng = np.random.default_rng(0)
        df = _synthetic_frame(rng, n_conditions=40, plate_effect=0.0, noise_sd=0.0005,
                               factor_coefs={"Phosphates": -0.002, "NH4SO4": 0.0, "CoCl2": 0.0,
                                             "Succinate": 0.0, "Methanol": 0.0, "PQQ": 0.0})
        df = df.rename(columns={"response": "abs660_t2"})
        frame = rs.build_model_frame(df)
        model = rs.fit_response_surface(frame, "abs660_t2")
        # Phosphates has a real per-SD effect of coef * std(Phosphates); the
        # others are exactly zero and must not come out significant.
        assert model.pvalues["Phosphates_z"] < 0.01
        for f in ["NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]:
            assert model.pvalues[f"{f}_z"] > 0.10, f"{f} should be null but p={model.pvalues[f'{f}_z']}"

    def test_plate_f_test_detects_a_real_plate_effect(self):
        rng = np.random.default_rng(2)
        df = _synthetic_frame(rng, n_conditions=40, plate_effect=0.05, noise_sd=0.0005)
        df = df.rename(columns={"response": "abs660_t2"})
        frame = rs.build_model_frame(df)
        model = rs.fit_response_surface(frame, "abs660_t2")
        _, p = rs.plate_block_f_test(model)
        assert p < 0.01, "a real 0.05-scale plate effect must be detected"

    def test_plate_f_test_null_when_no_plate_effect(self):
        rng = np.random.default_rng(3)
        df = _synthetic_frame(rng, n_conditions=40, plate_effect=0.0, noise_sd=0.002)
        df = df.rename(columns={"response": "abs660_t2"})
        frame = rs.build_model_frame(df)
        model = rs.fit_response_surface(frame, "abs660_t2")
        _, p = rs.plate_block_f_test(model)
        assert p > 0.05, "no plate effect was injected; the test should not reject"


class TestResidualsByPlate:
    def test_mean_residual_near_zero_per_plate(self):
        rng = np.random.default_rng(4)
        df = _synthetic_frame(rng, plate_effect=0.02, noise_sd=0.001)
        df = df.rename(columns={"response": "abs660_t2"})
        frame = rs.build_model_frame(df)
        model = rs.fit_response_surface(frame, "abs660_t2")
        out = rs.residuals_by_plate(model, frame)
        assert (out["mean"].abs() < 1e-6).all(), (
            "an additive Plate term must drive each plate's mean residual to ~0"
        )


class TestModelImpliedContrasts:
    def test_every_non_control_condition_gets_a_row(self):
        rng = np.random.default_rng(5)
        df = _synthetic_frame(rng, n_conditions=10)
        df = df.rename(columns={"response": "abs660_t2"})
        frame = rs.build_model_frame(df)
        model = rs.fit_response_surface(frame, "abs660_t2")
        result = rs.model_implied_contrasts(model, frame)
        assert set(result.Condition_ID) == {f"MPOB_{i:03d}" for i in range(10)}
        assert "ctrl_media" not in set(result.Condition_ID)
        assert (result.model_se > 0).all()
        assert result.model_p.between(0, 1).all()
