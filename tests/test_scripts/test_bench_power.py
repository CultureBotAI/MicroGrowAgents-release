"""#730: replicate noise, complete blocks, and honest bench preparation."""

from __future__ import annotations

import math

import pytest

from scripts.prereg import bench_power


def measurements():
    """Two different means with equal, known within-condition variation."""
    return [
        {"condition": condition, "replicate": rep, "well": f"{row}{rep}", "peak": value}
        for condition, row, values in (
            ("ctrl_media", "A", (9.0, 10.0, 11.0)),
            ("candidate", "B", (99.0, 100.0, 101.0)),
        )
        for rep, value in enumerate(values, 1)
    ]


def test_repeatability_excludes_between_recipe_differences():
    estimate = bench_power.estimate_repeatability(measurements(), "peak")
    assert estimate.pooled_sd == pytest.approx(1.0)
    assert estimate.residual_df == 4
    assert estimate.control_mean == 10.0
    assert estimate.well_count == 6


def test_repeatability_weights_unequal_replication_by_residual_degrees_of_freedom():
    rows = measurements() + [
        {"condition": "candidate", "replicate": 4, "well": "B4", "peak": 102.0}
    ]
    estimate = bench_power.estimate_repeatability(rows, "peak")
    assert estimate.pooled_sd == pytest.approx(math.sqrt(7 / 5))
    assert estimate.residual_df == 5


def test_plate_offsets_do_not_inflate_within_condition_noise():
    rows = [
        {**row, "plate": plate, "peak": row["peak"] + 1000 * plate}
        for plate in (1, 2)
        for row in measurements()
    ]
    estimate = bench_power.estimate_repeatability(rows, "peak")
    assert estimate.pooled_sd == pytest.approx(1.0)
    assert estimate.condition_count == 2
    assert estimate.residual_df == 8


@pytest.mark.parametrize(
    "change", ["duplicate_well", "duplicate_replicate", "nan", "missing_control", "singleton"]
)
def test_invalid_repeatability_inputs_are_rejected(change):
    rows = measurements()
    if change == "duplicate_well":
        rows[-1]["well"] = rows[0]["well"]
    elif change == "duplicate_replicate":
        rows[-1]["replicate"] = 1
    elif change == "nan":
        rows[0]["peak"] = float("nan")
    elif change == "missing_control":
        rows = [r for r in rows if r["condition"] != "ctrl_media"]
    else:
        rows = rows[:3] + rows[3:4]
    with pytest.raises(ValueError):
        bench_power.estimate_repeatability(rows, "peak")


def test_single_recipe_power_matches_independent_statsmodels_calculation():
    from statsmodels.stats.power import TTestIndPower

    effect = bench_power.minimum_detectable_difference(1.0, k=1, replicates=4)
    achieved = TTestIndPower().power(effect_size=effect, nobs1=4, alpha=0.05)
    assert achieved == pytest.approx(0.8, abs=1e-9)


def test_precision_improves_with_replication_and_scales_with_assumed_noise():
    one = bench_power.minimum_detectable_difference(1.0, k=2, replicates=4)
    two = bench_power.minimum_detectable_difference(1.0, k=2, replicates=4, plates=2)
    assert two < one
    assert bench_power.minimum_detectable_difference(2.0, k=2, replicates=4) == pytest.approx(
        2 * one
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"sd": 0.0},
        {"k": 0},
        {"replicates": 1},
        {"plates": 0},
        {"target_power": 0.01},
        {"alpha": 1.0},
        {"sd": float("nan")},
    ],
)
def test_invalid_power_assumptions_are_rejected(kwargs):
    args = {"sd": 1.0, "k": 2, "replicates": 4, **kwargs}
    with pytest.raises(ValueError):
        bench_power.minimum_detectable_difference(**args)


def test_every_plate_is_a_complete_block_including_controls_and_blanks():
    rows = bench_power.make_slot_layout(k=4, plates=2, seed=730)
    for plate in (1, 2):
        block = [r for r in rows if r["plate"] == plate]
        assert len(block) == 48
        assert len({r["well"] for r in block}) == len(block)
        assert sum(r["arm"] == "D1" for r in block) == 16
        assert sum(r["arm"] == "L3" for r in block) == 16
        assert sum(r["arm"] == "ctrl_media" for r in block) == 4
        assert sum(r["arm"] == "published_MP" for r in block) == 4
        assert sum(r["arm"] == "blank" for r in block) == 8
        assert all(r["status"] == "UNBOUND_SLOT" for r in block)
    assert {r["condition_slot"] for r in rows if r["plate"] == 1} == {
        r["condition_slot"] for r in rows if r["plate"] == 2
    }


def test_layout_is_reproducible_but_randomized_per_plate():
    first = bench_power.make_slot_layout(k=4, plates=2, seed=730)
    assert first == bench_power.make_slot_layout(k=4, plates=2, seed=730)
    assert first != bench_power.make_slot_layout(k=4, plates=2, seed=731)
    mappings = [
        {(r["condition_slot"], r["replicate"]): r["well"] for r in first if r["plate"] == p}
        for p in (1, 2)
    ]
    assert mappings[0] != mappings[1]


def test_capacity_is_enforced_per_plate_not_spread_into_incomplete_blocks():
    with pytest.raises(ValueError, match="capacity"):
        bench_power.make_slot_layout(k=11, plates=2)
    with pytest.raises(ValueError, match="capacity"):
        bench_power.make_slot_layout(k=4, include_l1=True, rows=6, columns=8)


def test_optional_l1_receives_the_same_number_of_condition_slots():
    rows = bench_power.make_slot_layout(k=2, include_l1=True)
    assert sum(r["arm"] == "L1" for r in rows) == 8


def test_cli_keeps_preparation_distinct_from_an_executed_or_frozen_design(tmp_path):
    import csv
    import json

    source = tmp_path / "metrics.csv"
    with source.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(measurements()[0]))
        writer.writeheader()
        writer.writerows(measurements())
    destination = tmp_path / "plan"
    assert (
        bench_power.main(
            ["--metrics", str(source), "--metric", "peak", "--output", str(destination)]
        )
        == 0
    )
    report = json.loads((destination / "planning.json").read_text())
    assert report["status"] == "PREPARATION_ONLY"
    assert report["selected_k"] is None
    assert report["source_wavelength_nm"] == 600
    assert report["prospective_wavelength_nm"] == 590
    assert report["dispensing_ready"] is False
    assert len(report["source_sha256"]) == 64
    original = (destination / "planning.json").read_bytes()
    with pytest.raises(FileExistsError):
        bench_power.main(
            ["--metrics", str(source), "--metric", "peak", "--output", str(destination)]
        )
    assert (destination / "planning.json").read_bytes() == original


def test_alternate_source_metadata_is_recorded_without_relabeling_the_input(tmp_path):
    import csv
    import json

    source = tmp_path / "different_assay.csv"
    with source.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(measurements()[0]))
        writer.writeheader()
        writer.writerows(measurements())
    destination = tmp_path / "alternate"
    assert (
        bench_power.main(
            [
                "--metrics",
                str(source),
                "--metric",
                "peak",
                "--output",
                str(destination),
                "--source-wavelength-nm",
                "590",
                "--source-plate-format",
                "96",
            ]
        )
        == 0
    )
    report = json.loads((destination / "planning.json").read_text())
    assert report["source_wavelength_nm"] == 590
    assert report["source_plate_format"] == 96
    assert report["source_metadata_basis"] == "operator-declared; not inferred from metric names"
