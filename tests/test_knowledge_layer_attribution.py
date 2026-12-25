"""Exploratory knowledge-layer attribution (WP8): Shapley arithmetic and the not-assessed rule.

The decomposition is pinned on toy functions whose Shapley values are known in closed form,
and the factor-set scoring must label factors the screen never varied "not assessed", never
zero (plan: provenance/exploratory/knowledge_layer_attribution_v1.yaml).
"""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest

from microgrowagents.analysis import exploratory_anova as ea
from microgrowagents.analysis import knowledge_layer_attribution as kla


def _values(fn, n: int) -> np.ndarray:
    return np.array([fn([(m >> j) & 1 for j in range(n)]) for m in range(2**n)], float)


def test_additive_function_gives_each_factor_its_own_effect() -> None:
    effects = [3.0, -1.0, 0.5, 0.0, 2.0, -4.0]
    v = _values(lambda s: 10 + sum(e * x for e, x in zip(effects, s)), 6)
    phi = kla.shapley_values(v, 6)
    np.testing.assert_allclose(phi, effects, atol=1e-12)
    start, end = kla.one_at_a_time(v, 6)
    np.testing.assert_allclose(start, effects, atol=1e-12)
    np.testing.assert_allclose(end, effects, atol=1e-12)


def test_pure_interaction_is_split_equally_and_one_at_a_time_disagrees() -> None:
    v = _values(lambda s: 6.0 * s[0] * s[1], 3)
    phi = kla.shapley_values(v, 3)
    np.testing.assert_allclose(phi, [3.0, 3.0, 0.0], atol=1e-12)
    start, end = kla.one_at_a_time(v, 3)
    np.testing.assert_allclose(start, [0.0, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(end, [6.0, 6.0, 0.0], atol=1e-12)


def test_shapley_matches_brute_force_permutations_and_is_efficient() -> None:
    rng = np.random.default_rng(1670)
    v = rng.normal(size=2**4)
    phi = kla.shapley_values(v, 4)
    brute = np.zeros(4)
    perms = list(itertools.permutations(range(4)))
    for order in perms:
        mask = 0
        for j in order:
            brute[j] += v[mask | (1 << j)] - v[mask]
            mask |= 1 << j
    np.testing.assert_allclose(phi, brute / len(perms), atol=1e-12)
    assert phi.sum() == pytest.approx(v[-1] - v[0], abs=1e-12)


def test_shapley_is_vectorized_over_draws() -> None:
    rng = np.random.default_rng(7)
    v = rng.normal(size=(2**3, 5))
    phi = kla.shapley_values(v, 3)
    assert phi.shape == (3, 5)
    for b in range(5):
        np.testing.assert_allclose(phi[:, b], kla.shapley_values(v[:, b], 3), atol=1e-12)


def test_subset_points_order_matches_bit_masks() -> None:
    pts = kla.subset_points({"a": 0.0, "b": 0.0}, {"a": 1.0, "b": 2.0}, ["a", "b"])
    assert pts.to_dict("records") == [{"a": 0.0, "b": 0.0}, {"a": 1.0, "b": 0.0},
                                      {"a": 0.0, "b": 2.0}, {"a": 1.0, "b": 2.0}]


def _toy_cells() -> pd.DataFrame:
    rng = np.random.default_rng(20261119)
    rows = []
    for i in range(40):
        levels = {f: float(rng.uniform(1, 10)) for f in ea.FACTORS}
        rows.append({"condition": f"MPOB_{i:03d}", "plate": 1 + i % 4, "is_control": False, **levels})
    for plate in range(1, 5):
        rows.append({"condition": ea.CONTROL, "plate": plate, "is_control": True,
                     **{f: 5.0 for f in ea.FACTORS}})
    cells = pd.DataFrame(rows)
    z = ea.factor_scores(cells)
    cells["y"] = 2.0 + 1.5 * z["Phosphate"] - 0.7 * z["NH4"] + 0.4 * z["Phosphate"] * z["Succinate"]
    return cells


def test_design_rows_reproduce_fitted_differences_and_cancel_plates() -> None:
    cells = _toy_cells()
    fam = ea.ModelFamily(cells)
    fit = fam.fit("M3", cells.y.to_numpy(float))
    pts = cells.loc[[0, 1], list(ea.FACTORS)].reset_index(drop=True)
    rows = kla.design_rows(fam, "M3", pts)
    # A noise-free quadratic surface is reproduced exactly, so differences match the truth.
    diff = (rows[1] - rows[0]) @ fit.beta
    assert diff == pytest.approx(cells.y[1] - cells.y[0], abs=1e-9)


def test_mahalanobis_of_the_design_centre_is_zero() -> None:
    cells = _toy_cells()
    fam = ea.ModelFamily(cells)
    designed = cells[~cells.is_control]
    centre = {f: float(designed[f].mean()) for f in ea.FACTORS}
    d = kla.mahalanobis_from_design(fam, centre)
    assert d["mahalanobis"] == pytest.approx(0.0, abs=1e-9)
    assert d["design_max_mahalanobis"] > 0


MEASURES = {"m": {"Phosphate": 0.6, "NH4": 0.3, "Co": 0.1, "Succinate": 0.2, "Methanol": 0.15, "PQQ": 0.05}}


def test_unvaried_ingredients_are_not_assessed_never_zero() -> None:
    mapping = {"phosphate": "Phosphate", "NaCl": None, "glucose": None, "methanol": "Methanol"}
    scores = kla.score_factor_set("Det-MD-A", ["phosphate", "NaCl", "glucose", "methanol"], mapping, MEASURES)
    by = {s.ingredient: s for s in scores}
    assert by["NaCl"].value == kla.NOT_ASSESSED and by["NaCl"].rank == kla.NOT_ASSESSED
    assert by["glucose"].value == kla.NOT_ASSESSED
    assert by["phosphate"].value == 0.6 and by["phosphate"].rank == 1
    assert by["methanol"].rank == 4
    captured = kla.captured_importance(scores, "m")
    assert captured["captured"] == pytest.approx(0.75)
    assert captured["not_assessed"] == ["NaCl", "glucose"]
    assert all(isinstance(s.value, (float, str)) for s in scores)
    assert not [s for s in scores if s.varied_as is None and s.value == 0]


def test_two_ingredients_on_one_factor_are_captured_once() -> None:
    mapping = {"(NH4)2SO4": "NH4", "NH4Cl": "NH4"}
    scores = kla.score_factor_set("grouped", ["(NH4)2SO4", "NH4Cl"], mapping, MEASURES)
    assert kla.captured_importance(scores, "m")["captured"] == pytest.approx(0.3)


def test_scoring_refuses_unknown_ingredients_and_incomplete_measures() -> None:
    with pytest.raises(ValueError, match="no mapping"):
        kla.score_factor_set("x", ["NaCl"], {}, MEASURES)
    with pytest.raises(ValueError, match="lacks"):
        kla.score_factor_set("x", ["phosphate"], {"phosphate": "Phosphate"}, {"m": {"Phosphate": 1.0}})


@pytest.mark.parametrize(
    ("raise_sign", "mp", "mp_plus", "expected"),
    [(1, 3.33, 25.0, 1), (1, 0.002, 0.001, -1), (-1, 150.0, 125.0, 1), (-1, 8.0, 50.0, -1)],
)
def test_expected_sign_follows_the_direction_of_the_move(raise_sign, mp, mp_plus, expected) -> None:
    """MP_plus lowers Co and methanol, so 'raising helps' must expect a negative Shapley value there."""
    assert kla.expected_sign(raise_sign, mp, mp_plus) == expected


def test_expected_sign_refuses_an_unmoved_factor_and_a_bad_sign() -> None:
    with pytest.raises(ValueError, match="does not move"):
        kla.expected_sign(1, 5.0, 5.0)
    with pytest.raises(ValueError, match="must be"):
        kla.expected_sign(0, 1.0, 2.0)


@pytest.mark.parametrize(
    ("low", "high", "sign", "label"),
    [(0.1, 2.0, 1, kla.SUPPORTED), (-2.0, -0.1, 1, kla.CONTRADICTED), (-0.5, 0.5, 1, kla.NOT_SUPPORTED),
     (-2.0, -0.1, -1, kla.SUPPORTED), (0.1, 2.0, -1, kla.CONTRADICTED), (0.0, 1.0, 1, kla.NOT_SUPPORTED)],
)
def test_directional_labels(low, high, sign, label) -> None:
    assert kla.label_directional(low, high, sign) == label


def test_importance_labels_never_contradict() -> None:
    assert kla.label_importance(0.01) == kla.SUPPORTED
    assert kla.label_importance(0.5) == kla.NOT_SUPPORTED
    assert kla.label_importance(1.0) != kla.CONTRADICTED


def test_bootstrap_betas_are_reproducible_and_centred() -> None:
    cells = _toy_cells()
    fam = ea.ModelFamily(cells)
    y = cells.y.to_numpy(float) + np.random.default_rng(3).normal(0, 0.05, len(cells))
    fit, b1 = kla.bootstrap_betas(fam, "M1", y, B=200, seed=11)
    _, b2 = kla.bootstrap_betas(fam, "M1", y, B=200, seed=11)
    np.testing.assert_array_equal(b1, b2)
    assert b1.shape == (200, fam.p("M1"))
    np.testing.assert_allclose(b1.mean(axis=0), fit.beta, atol=0.05)
