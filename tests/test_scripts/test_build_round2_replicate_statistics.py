"""Tests for the round-2 (DBTL2) adapter at scripts/build_round2_replicate_statistics.py.

These tests build a small synthetic fixture (5 conditions, 2 plates, plus row-B
Nd standards on the Nd path) and verify:

1. Row-B standards (Condition_ID like ``Nd_7.5uM``) are filtered before aggregation.
2. Replicate aggregation (mean/std/n) is correct for a hand-checked condition.
3. The output directory holds the schema-driven file set returned by
   ``EXPECTED_ANALYSIS_FILES["absolute"]`` for the four data files we emit
   (we do not generate plots in this test — plot generation lives in the
   existing ``scripts/visualize_plate_data.py`` and is integration-tested by
   the justfile recipe).
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from microgrowagents.validation import EXPECTED_ANALYSIS_FILES

# Path to the adapter under test.
SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "build_round2_replicate_statistics.py"
)


# ------------------------------ Nd fixture ------------------------------- #


def _write_nd_fixture(data_dir: Path) -> None:
    """Create a minimal round-2 Nd directory.

    - 3 sample conditions (MPOB_001..003) × 4 replicates → 12 wells
    - 1 ctrl_media × 4 replicates → 4 wells
    - 4 Nd calibration standards × 3 replicates each → 12 wells (must be filtered)
    Total: 28 wells.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    # Sample wells: known Nd_uM_remaining values so we can hand-check stats.
    # MPOB_001 t3 values: [5.0, 5.5, 5.0, 5.5]  -> mean 5.25, std 0.25 (ddof=0)
    sample_blueprint = {
        "MPOB_001": {"t1": [10, 10, 10, 10], "t2": [7, 7, 7, 7], "t3": [5.0, 5.5, 5.0, 5.5]},
        "MPOB_002": {"t1": [12, 11, 12, 11], "t2": [9, 8, 9, 8], "t3": [6, 6, 6, 6]},
        "MPOB_003": {"t1": [11, 11, 11, 11], "t2": [9, 9, 9, 9], "t3": [7, 7, 7, 7]},
    }
    plate = 1
    for cond, tps in sample_blueprint.items():
        for rep in range(4):
            rows.append(
                {
                    "Plate": plate,
                    "Well": f"A{rep + 1:02d}",
                    "Condition_ID": cond,
                    "Replicate": rep + 1,
                    "Phosphates": 25,
                    "NH4SO4": 50,
                    "CoCl2": 0.001,
                    "Succinate": 15,
                    "Methanol": 125,
                    "PQQ": 0.001,
                    "Nd_target_uM": 15,
                    "OD600_biotic_t1": 0.1,
                    "OD600_biotic_t2": 0.2,
                    "OD600_biotic_t3": 0.3,
                    "OD600_abiotic_t1": 0.05,
                    "OD600_abiotic_t2": 0.05,
                    "OD600_abiotic_t3": 0.05,
                    "OD600_net_t1": 0.05,
                    "OD600_net_t2": 0.15,
                    "OD600_net_t3": 0.25,
                    "abs660_t1": 0.10,
                    "abs660_t2": 0.07,
                    "abs660_t3": 0.05,
                    "Nd_uM_remaining_t1": tps["t1"][rep],
                    "Nd_uM_remaining_t2": tps["t2"][rep],
                    "Nd_uM_remaining_t3": tps["t3"][rep],
                    "Nd_sigma_uM_t1": 0.1,
                    "Nd_sigma_uM_t2": 0.1,
                    "Nd_sigma_uM_t3": 0.2,
                }
            )
    # ctrl_media wells
    for rep in range(4):
        rows.append(
            {
                "Plate": plate,
                "Well": f"C{rep + 1:02d}",
                "Condition_ID": "ctrl_media",
                "Replicate": rep + 1,
                "Phosphates": 25,
                "NH4SO4": 50,
                "CoCl2": 0.001,
                "Succinate": 15,
                "Methanol": 125,
                "PQQ": 0.001,
                "Nd_target_uM": 15,
                "OD600_biotic_t1": 0.1, "OD600_biotic_t2": 0.2, "OD600_biotic_t3": 0.3,
                "OD600_abiotic_t1": 0.05, "OD600_abiotic_t2": 0.05, "OD600_abiotic_t3": 0.05,
                "OD600_net_t1": 0.05, "OD600_net_t2": 0.15, "OD600_net_t3": 0.25,
                "abs660_t1": 0.10, "abs660_t2": 0.07, "abs660_t3": 0.05,
                "Nd_uM_remaining_t1": 11,
                "Nd_uM_remaining_t2": 8,
                "Nd_uM_remaining_t3": 6,
                "Nd_sigma_uM_t1": 0.15,
                "Nd_sigma_uM_t2": 0.15,
                "Nd_sigma_uM_t3": 0.25,
            }
        )
    # Row-B calibration standards (must be filtered out).
    for std_uM in (1.875, 3.75, 7.5, 15.0):
        for rep in range(3):
            rows.append(
                {
                    "Plate": plate,
                    "Well": f"B{rep + 1:02d}",
                    "Condition_ID": f"Nd_{std_uM}uM",
                    "Replicate": rep + 1,
                    "Phosphates": 0, "NH4SO4": 0, "CoCl2": 0,
                    "Succinate": 0, "Methanol": 0, "PQQ": 0,
                    "Nd_target_uM": std_uM,
                    "OD600_biotic_t1": 0, "OD600_biotic_t2": 0, "OD600_biotic_t3": 0,
                    "OD600_abiotic_t1": 0, "OD600_abiotic_t2": 0, "OD600_abiotic_t3": 0,
                    "OD600_net_t1": 0, "OD600_net_t2": 0, "OD600_net_t3": 0,
                    "abs660_t1": 0.0001 * std_uM,
                    "abs660_t2": 0.0001 * std_uM,
                    "abs660_t3": 0.0001 * std_uM,
                    "Nd_uM_remaining_t1": float("nan"),
                    "Nd_uM_remaining_t2": float("nan"),
                    "Nd_uM_remaining_t3": float("nan"),
                    "Nd_sigma_uM_t1": float("nan"),
                    "Nd_sigma_uM_t2": float("nan"),
                    "Nd_sigma_uM_t3": float("nan"),
                }
            )
    pd.DataFrame(rows).to_csv(data_dir / "master_wide_with_nd_predictions.csv", index=False)


# --------------------------------- tests --------------------------------- #


def _run_adapter(cmd: str, data_dir: Path, output_base: Path, *extra_args: str) -> None:
    """Invoke the adapter script as a subprocess (matches the justfile recipe path)."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT), cmd, str(data_dir), "--output-base", str(output_base), *extra_args],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"Adapter failed: {result.stderr}"


@pytest.fixture
def nd_outputs(tmp_path):
    """Build a round-2 Nd fixture, run the adapter, return the output directory."""
    source_id = "plate_designs_v10_maxprooptblock_long__round2_results_asezuran_TEST"
    data_dir = tmp_path / source_id
    _write_nd_fixture(data_dir)
    output_base = tmp_path / "outputs"
    _run_adapter("nd", data_dir, output_base)
    return output_base / f"{source_id}_experimental_analysis_absolute"


def test_row_B_standards_are_filtered(nd_outputs):
    """Nd_<x>uM rows must not survive into the replicate-statistics output."""
    stats = pd.read_csv(
        next(nd_outputs.glob("*replicate_statistics_absolute.tsv")), sep="\t"
    )
    standards = stats["Condition_ID"].astype(str).str.match(r"^Nd_[\d.]+uM$")
    assert not standards.any(), (
        "Row-B Nd standards leaked into per-condition stats: "
        f"{stats.loc[standards, 'Condition_ID'].tolist()}"
    )
    # Sanity: 3 MPOB conditions + ctrl_media should remain.
    assert set(stats["Condition_ID"]) == {"MPOB_001", "MPOB_002", "MPOB_003", "ctrl_media"}


def test_replicate_aggregation_matches_hand_check(nd_outputs):
    """MPOB_001 t3 values [5.0, 5.5, 5.0, 5.5] -> mean=5.25, std=0.25 (ddof=0)."""
    # Postprocess hasn't run inside the adapter test, so columns are still OD600_*.
    # That's fine — we're checking the aggregation, not the column rename.
    stats = pd.read_csv(
        next(nd_outputs.glob("*replicate_statistics_absolute.tsv")), sep="\t"
    )
    row = stats[stats["Condition_ID"] == "MPOB_001"].iloc[0]
    assert row["Replicate_count"] == 4
    assert math.isclose(row["OD600_t3_absolute_mean"], 5.25, abs_tol=1e-9)
    assert math.isclose(row["OD600_t3_absolute_std"], 0.25, abs_tol=1e-9)
    # σ propagation: per-well sigma = 0.2, so the per-condition mean of σ is 0.2.
    assert "Nd_sigma_uM_t3_mean" in stats.columns
    assert math.isclose(row["Nd_sigma_uM_t3_mean"], 0.2, abs_tol=1e-9)


def test_output_dir_contains_all_data_files(nd_outputs):
    """The 4 data files in EXPECTED_ANALYSIS_FILES must be present.

    Plots (the other 14 entries) are produced by visualize_plate_data.py, not
    by the adapter; we check only the schema's data-file subset.
    """
    expected_data_suffixes = [
        "_control_statistics.tsv",
        "_processed_data_absolute.tsv",
        "_processed_data_raw.tsv",
        "_replicate_statistics_absolute.tsv",
    ]
    for suffix in expected_data_suffixes:
        matches = list(nd_outputs.glob(f"*{suffix}"))
        assert len(matches) == 1, f"Expected exactly one *{suffix} file; found {matches}"


def test_measurement_type_marker_written(nd_outputs):
    """Adapter writes .measurement_type=Nd_uM so postprocess can rename columns."""
    marker = nd_outputs / ".measurement_type"
    assert marker.exists()
    assert marker.read_text().strip() == "Nd_uM"


def test_t1_nd_is_masked_by_default(nd_outputs):
    """Default behavior masks Nd_uM_remaining_t1 (and σ_t1) — round-2 README §"data-quality caveat".

    Per-well t1 values are NaN'd before aggregation, so per-condition t1
    mean/std/cv come back NaN. t2/t3 are unaffected.
    """
    stats = pd.read_csv(
        next(nd_outputs.glob("*replicate_statistics_absolute.tsv")), sep="\t"
    )
    row = stats[stats["Condition_ID"] == "MPOB_001"].iloc[0]
    assert math.isnan(row["OD600_t1_absolute_mean"]), "t1 mean should be NaN by default"
    assert math.isnan(row["OD600_t1_absolute_std"])
    assert math.isnan(row["Nd_sigma_uM_t1_mean"])
    # t3 still populated:
    assert math.isclose(row["OD600_t3_absolute_mean"], 5.25, abs_tol=1e-9)


def test_keep_t1_flag_retains_raw_values(tmp_path):
    """--keep-t1 disables the bias guard so method-development queries see raw values."""
    source_id = "round2_nd_keep_t1"
    data_dir = tmp_path / source_id
    _write_nd_fixture(data_dir)
    output_base = tmp_path / "outputs"
    _run_adapter("nd", data_dir, output_base, "--keep-t1")

    stats = pd.read_csv(
        next((output_base / f"{source_id}_experimental_analysis_absolute").glob(
            "*replicate_statistics_absolute.tsv"
        )),
        sep="\t",
    )
    row = stats[stats["Condition_ID"] == "MPOB_001"].iloc[0]
    # Fixture: t1 = [10, 10, 10, 10] -> mean 10, std 0.
    assert math.isclose(row["OD600_t1_absolute_mean"], 10.0, abs_tol=1e-9)
    assert math.isclose(row["OD600_t1_absolute_std"], 0.0, abs_tol=1e-9)


def test_ingredient_columns_use_first_suffix(nd_outputs):
    """Response-surface code detects ingredients via the `_first` suffix
    (scripts/analyze_response_surfaces.py:159-205) — confirm the schema matches."""
    stats = pd.read_csv(
        next(nd_outputs.glob("*replicate_statistics_absolute.tsv")), sep="\t"
    )
    for expected in (
        "Total_Phosphate_mM_first",
        "(NH4)2SO4_mM_first",
        "CoCl2_first",
        "Succinate_mM_first",
        "Methanol_mM_first",
        "PQQ_first",
    ):
        assert expected in stats.columns, f"Missing ingredient column: {expected}"


def test_validator_recognises_data_subset(nd_outputs):
    """Confirm the schema-derived expected-file list still includes all 4 data files."""
    expected = set(EXPECTED_ANALYSIS_FILES["absolute"])
    data_files = {f for f in expected if not f.endswith((".pdf", ".png"))}
    assert len(data_files) == 4, (
        "Schema changed — adapter coverage needs updating. "
        f"Current data files: {sorted(data_files)}"
    )
