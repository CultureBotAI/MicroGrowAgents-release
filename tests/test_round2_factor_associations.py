"""The Round-2 factor associations, bin counts and feasibility rules, recomputed from tracked tables."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from scipy import stats

from scripts.adhoc import record_round2_factor_associations_20261203 as recorder

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "provenance/reproduction/round2_factor_associations_2026-12-03.json").read_text(encoding="utf-8"))
FACTORS = {"Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ"}


def assert_close(found: Any, expected: Any) -> None:
    """Equal, allowing for the last digit of a number computed on another platform."""
    if isinstance(expected, dict):
        assert found.keys() == expected.keys()
        for key, value in expected.items():
            assert_close(found[key], value)
    elif isinstance(expected, list):
        assert len(found) == len(expected)
        for pair in zip(found, expected):
            assert_close(*pair)
    else:
        assert found == (pytest.approx(expected, rel=2e-5) if isinstance(expected, float) else expected)


def test_record_recomputes_from_tracked_tables() -> None:
    assert_close(recorder.record(), RECORD)


@pytest.mark.parametrize("version", ["raw", "plate_adjusted"])
def test_rank_correlations_are_pearson_on_ranks(version: str) -> None:
    table = pd.read_csv(ROOT / RECORD["inputs"][version]["path"], sep="\t").query("condition != 'ctrl_media'")
    assert len(table) == 69 and set(RECORD["rank_correlation_with_growth_area"][version]) == FACTORS
    for factor, row in RECORD["rank_correlation_with_growth_area"][version].items():
        ranks = [stats.rankdata(table[column]) for column in (recorder.COLUMNS[factor], "auc_above_baseline")]
        assert row["rho"] == pytest.approx(stats.pearsonr(*ranks)[0], abs=1e-4)


def test_bins_cover_every_design_and_the_carried_media_are_designs() -> None:
    for counts in RECORD["designs_per_tenth_of_range"].values():
        assert len(counts) == 10 and sum(counts) == 69
    assert set(RECORD["media_carried_forward"]) == {"MPOB_008", "MPOB_041", "MPOB_045", "MPOB_058", "MPOB_068"}
    assert all(set(levels) == FACTORS for levels in RECORD["media_carried_forward"].values())


def test_every_delivered_design_meets_both_feasibility_rules() -> None:
    rules = RECORD["feasibility_rules"]
    assert rules["designs_meeting_both"] == 69
    assert rules["largest_osmolarity_proxy_mM"] <= 800 and 2 < rules["smallest_ratio"] < rules["largest_ratio"] < 100


def test_the_plate_adjustment_subtracts_one_value_per_plate() -> None:
    offsets = RECORD["growth_area_subtracted_by_the_plate_adjustment"]
    assert len(offsets) == 4 and sum(row["designs"] for row in offsets) == 69
