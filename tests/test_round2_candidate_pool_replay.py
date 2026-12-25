"""Replay of Round 2's candidate pool (Figure 3 rule-areas request of 2026-12-05).

``scripts/adhoc/replay_round2_candidate_pool_20261205.py`` replays the pool with MGA's generator
and filter. The replay itself needs no data. The comparison with the archived pool needs the
untracked design archive and skips without it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adhoc"))

import replay_round2_candidate_pool_20261205 as replay  # noqa: E402

#: The bounds the archive's factors_v10.json declares, in mM.
BOUNDS = [(0.5, 50.0), (1.0, 100.0), (0.0002, 0.1), (0.4, 150.0), (15.0, 500.0), (5e-05, 0.005)]
ARCHIVE = Path(os.environ.get("MGA_DATA_ROOT", ROOT)) / "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz"


def test_the_replay_keeps_1147_of_2048_sobol_points() -> None:
    points, kept, masks = replay.replay_pool(BOUNDS)
    assert points.shape == (2048, 6) and kept.shape == (1147, 6)
    lower, upper = np.array(BOUNDS).T
    assert (points >= lower).all() and (points <= upper).all()
    removed = masks["osmolarity_over_800"] | masks["ratio_at_or_under_2"] | masks["ratio_at_or_over_100"]
    assert int(removed.sum()) == 2048 - 1147
    np.testing.assert_array_equal(points[~removed], kept)  # the filter keeps the rows in their order


def test_each_rule_removes_the_counts_the_manuscript_session_recorded() -> None:
    """708, 159 and 48 are in that session's counts.json; the two overlaps are this replay's own."""
    _, _, masks = replay.replay_pool(BOUNDS)
    assert {name: int(mask.sum()) for name, mask in masks.items()} == {
        "osmolarity_over_800": 708, "ratio_at_or_under_2": 159, "ratio_at_or_over_100": 48}
    assert int((masks["osmolarity_over_800"] & masks["ratio_at_or_under_2"]).sum()) == 1
    assert int((masks["osmolarity_over_800"] & masks["ratio_at_or_over_100"]).sum()) == 13
    assert not (masks["ratio_at_or_under_2"] & masks["ratio_at_or_over_100"]).any()


def test_the_methanol_bound_matters() -> None:
    """The tracked generator script now declares 150 mM; with it the pool is another one."""
    bounds = [*BOUNDS[:4], (15.0, 150.0), BOUNDS[5]]
    assert len(replay.replay_pool(bounds)[1]) == 1402


@pytest.mark.skipif(not ARCHIVE.is_file(), reason="the untracked design archive is not present")
def test_the_replay_is_the_archived_pool_row_by_row() -> None:
    result = replay.compare(ARCHIVE)
    assert result["replayed_pool_rows"] == result["archived_pool_rows"] == 1147
    assert result["same_rows_in_the_same_order"] is True  # bit for bit
    assert result["rows_with_any_difference"] == 0 and result["largest_absolute_difference"] == 0.0
    assert result["values_differing_with_the_default_parser"] > 0  # why the exact parser is used
    assert result["largest_relative_difference_with_the_default_parser"] < 1e-11
    assert result["declared_bounds_mM"]["Methanol"] == [15.0, 500.0]


def test_masks_that_remove_other_points_than_the_filter_stop_the_replay() -> None:
    """#1953: the same number of removed points is not enough."""
    points, kept, masks = replay.replay_pool(BOUNDS)
    assert replay.removed_points(points, kept, masks) == 2048 - 1147
    removed = masks["osmolarity_over_800"] | masks["ratio_at_or_under_2"] | masks["ratio_at_or_over_100"]
    only_osmolarity = masks["osmolarity_over_800"] & ~masks["ratio_at_or_under_2"] & ~masks["ratio_at_or_over_100"]
    swapped = {name: mask.copy() for name, mask in masks.items()}
    swapped["osmolarity_over_800"][np.flatnonzero(~removed)[0]] = True  # a kept point marked removed,
    swapped["osmolarity_over_800"][np.flatnonzero(only_osmolarity)[-1]] = False  # and a removed one marked kept
    still = swapped["osmolarity_over_800"] | swapped["ratio_at_or_under_2"] | swapped["ratio_at_or_over_100"]
    assert int(still.sum()) == int(removed.sum())  # the count alone would not notice
    with pytest.raises(SystemExit, match="rows"):
        replay.removed_points(points, kept, swapped)


def test_the_ratio_constant_changes_no_replayed_point() -> None:
    """The filter divides by (NH4)2SO4 + 1e-10; the figure's renderer uses the rules without it."""
    points, _, masks = replay.replay_pool(BOUNDS)
    assert replay.changed_by_the_ratio_constant(points, masks) == 0
    wrong = {name: mask.copy() for name, mask in masks.items()}
    wrong["ratio_at_or_over_100"][:3] = ~wrong["ratio_at_or_over_100"][:3]
    assert replay.changed_by_the_ratio_constant(points, wrong) > 0
