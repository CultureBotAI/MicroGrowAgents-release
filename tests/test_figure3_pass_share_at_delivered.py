"""The rule pass share at delivered conditions (Figure 3 rule-areas request of 2026-12-05).

``scripts/adhoc/figure3_pass_share_at_delivered_conditions_20261205.py`` samples the other
factors and applies MGA's own rule filter. These tests need no data: they use the bounds the
design archive declares and points chosen so the answer is known.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adhoc"))

import figure3_pass_share_at_delivered_conditions_20261205 as shares  # noqa: E402

LOWER = np.array([0.5, 1.0, 0.0002, 0.4, 15.0, 5e-05])
UPPER = np.array([50.0, 100.0, 0.1, 150.0, 500.0, 0.005])
MIDDLE = (LOWER + UPPER) / 2


def test_two_factors_outside_the_rules_give_the_share_of_the_whole_box() -> None:
    """CoCl2 and PQQ are in neither rule; the pool keeps 1,147 of 2,048 points, 0.560."""
    settings = shares.sampled_settings(LOWER, UPPER)
    assert settings.shape == (2 ** 14, 6) and (settings >= LOWER).all() and (settings <= UPPER).all()
    assert shares.sampled_share(MIDDLE, 2, 5, settings) == pytest.approx(0.56, abs=0.01)


def test_a_pair_no_setting_allows_has_share_zero() -> None:
    """Succinate 150 mM and methanol 500 mM alone give an osmolarity of 950, over 800."""
    settings = shares.sampled_settings(LOWER, UPPER)
    assert shares.sampled_share(UPPER, 3, 4, settings) == 0.0


def test_a_pair_every_setting_allows_has_share_one() -> None:
    """(NH4)2SO4 20 mM with methanol 60 mM: the ratio is between 3 and 10.5 and the osmolarity at most 720."""
    point = MIDDLE.copy()
    point[1], point[4] = 20.0, 60.0
    settings = shares.sampled_settings(LOWER, UPPER)
    assert shares.sampled_share(point, 1, 4, settings) == 1.0


def test_the_lowest_share_names_its_condition() -> None:
    assert shares.lowest(np.array([0.4, 0.0626, 0.3]), ["a", "b", "c"]) == {"lowest_share": 0.0626, "condition": "b"}


def test_the_table_has_15_panels_and_agrees_with_an_exact_function() -> None:
    design = np.vstack([MIDDLE, LOWER, UPPER])

    def whole_box(fixed: dict[int, np.ndarray], lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
        return np.full(3, 0.5)

    panels, _ = shares.shares_by_panel(design, ["mid", "low", "high"], LOWER, UPPER, exact=whole_box)
    assert len(panels) == 15 and panels["pair_3_4"]["panel"] == "Succinate / Methanol"
    assert panels["pair_3_4"]["sampled_with_the_mga_filter"] == {"lowest_share": 0.0, "condition": "high"}
    assert panels["pair_3_4"]["renderer_function"]["lowest_share"] == 0.5
    assert panels["pair_3_4"]["largest_difference_between_methods"] == 0.5
    assert panels["pair_3_4"]["conditions_under_the_pass_share"] == 0


def test_the_lowest_share_keeps_six_decimals() -> None:
    """#1960."""
    assert shares.lowest(np.array([0.4, 0.06243219, 0.3]), ["a", "b", "c"]) == {"lowest_share": 0.062432, "condition": "b"}


def test_the_lowest_of_all_is_picked_before_rounding_and_the_count_uses_the_given_share() -> None:
    """#1960."""
    design = np.vstack([MIDDLE, LOWER, UPPER])

    def by_panel(fixed: dict[int, np.ndarray], lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
        return np.array([0.3, 0.2, 0.10000004 if set(fixed) == {0, 1} else 0.1000004])

    panels, raw = shares.shares_by_panel(design, ["mid", "low", "high"], LOWER, UPPER, exact=by_panel, min_pass_share=0.25)
    assert panels["pair_0_1"]["renderer_function"]["lowest_share"] == panels["pair_3_4"]["renderer_function"]["lowest_share"] == 0.1
    assert min(raw, key=lambda key: raw[key]["renderer_function"]) == "pair_0_1"
    assert panels["pair_0_1"]["conditions_under_the_pass_share"] == 2


def test_the_real_delivered_conditions_give_the_recorded_lowest_share() -> None:
    """#1960: with the pinned inputs present (MGA_DATA_ROOT), read them and recompute the Succinate / Methanol panel."""
    import os

    import render_figure3_rule_areas_micromolar_20261205 as wrapper

    root = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
    if wrapper.changed_inputs(root):
        pytest.skip("the pinned inputs of Figure 3 are not present")
    design, ids, lower, upper = shares.load_inputs(root)
    assert design.shape == (69, 6) and len(set(ids)) == 69
    np.testing.assert_array_equal(lower, LOWER)
    np.testing.assert_array_equal(upper, UPPER)
    settings = shares.sampled_settings(lower, upper)
    sampled = np.array([shares.sampled_share(point, 3, 4, settings) for point in design])
    assert ids[int(np.argmin(sampled))] == "MPOB_039"
    assert sampled.min() == pytest.approx(0.0624, abs=0.002) and sampled.min() > 0.05
