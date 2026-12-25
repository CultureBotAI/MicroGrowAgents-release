"""Round-2 own-plate 590 nm screen: statistics, refusal paths and the reproduction record.

The record pins the generator's bytes, so an edit to the generator alone must run this
module (#1563). It does so because this module names the generator, and pull requests run
the modules that name a file they change (scripts/select_pr_tests.py, #1877).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests

from scripts.figures import round2_screen_own_plate_590 as screen

REPO_ROOT = Path(__file__).resolve().parents[1]
#: The port's first record (2026-11-16): the table and chart compared with the original outputs.
RECORD = REPO_ROOT / "provenance" / "reproduction" / "round2_screen_own_plate_590_2026-11-16.json"
#: The current record (2026-12-04): the chart redrawn with rank 1 as the highest medium.
CURRENT_RECORD = REPO_ROOT / "provenance" / "reproduction" / "round2_screen_own_plate_590_2026-12-04.json"
#: A checkout that holds the gitignored raw reads (MGA_DATA_ROOT), by default this one.
DATA_ROOT = Path(os.environ.get("MGA_DATA_ROOT", REPO_ROOT))
RAW_DIR = DATA_ROOT / screen.R2_REL


def _wells() -> pd.DataFrame:
    """Two plates, four control wells each, three designed media of four wells."""
    rng = np.random.default_rng(20261116)
    rows = []
    layout = {1: ["ctrl_media", "MPOB_001", "MPOB_002"], 2: ["ctrl_media", "MPOB_003"]}
    shift = {"ctrl_media": 4.0, "MPOB_001": 6.0, "MPOB_002": 4.1, "MPOB_003": 2.0}
    for plate, conditions in layout.items():
        for condition in conditions:
            for replicate in range(4):
                rows.append({
                    "Plate": plate,
                    "Well": f"{condition}-{replicate}",
                    "Condition_ID": condition,
                    "AUC_590": shift[condition] + 0.2 * plate + rng.normal(0, 0.3),
                    "window_end_h": 47.6658,
                })
    return pd.DataFrame(rows)


@pytest.mark.parametrize(
    "p_values",
    [
        [0.01, 0.04, 0.03, 0.005],
        [0.5, 0.5, 0.5],
        [0.0001, 0.9, 0.02, 0.02, 0.3],
        [1.0],
    ],
)
def test_holm_matches_statsmodels(p_values: list[float]) -> None:
    """The local Holm step-down equals the reference implementation, ties included."""
    expected = multipletests(p_values, method="holm")[1]
    np.testing.assert_allclose(screen.holm(np.array(p_values)), expected, rtol=0, atol=1e-15)


def test_contrasts_match_scipy_welch() -> None:
    """Each row is the Welch test against the control wells of the same plate only."""
    wells = _wells()
    table = screen.contrasts(wells).set_index("Condition_ID")
    assert list(table.index) == sorted(table.index, key=lambda c: table.loc[c, "percent_change"])
    for condition, row in table.iterrows():
        plate = int(row["Plate"])
        medium = wells[(wells["Condition_ID"] == condition)]["AUC_590"].to_numpy()
        control = wells[(wells["Condition_ID"] == "ctrl_media") & (wells["Plate"] == plate)]["AUC_590"].to_numpy()
        reference = stats.ttest_ind(medium, control, equal_var=False)
        interval = reference.confidence_interval(0.95)
        assert row["p_val"] == pytest.approx(reference.pvalue, rel=1e-12)
        assert row["t_stat"] == pytest.approx(reference.statistic, rel=1e-12)
        assert row["df"] == pytest.approx(reference.df, rel=1e-12)
        assert (row["ci_low"], row["ci_high"]) == pytest.approx((interval.low, interval.high), rel=1e-10)
        assert row["ctrl_mean"] == pytest.approx(control.mean())
        assert row["percent_change"] == pytest.approx(100 * (medium.mean() - control.mean()) / control.mean())
    np.testing.assert_allclose(
        table["p_holm"].to_numpy(), multipletests(table["p_val"].to_numpy(), method="holm")[1], atol=1e-15
    )


def test_contrasts_refuse_a_medium_without_four_wells() -> None:
    wells = _wells()
    short = wells.drop(wells[wells["Condition_ID"] == "MPOB_002"].index[0])
    with pytest.raises(SystemExit, match="expected four wells on one plate"):
        screen.contrasts(short)


def test_contrasts_refuse_a_plate_without_four_controls() -> None:
    wells = _wells()
    control = wells[(wells["Condition_ID"] == "ctrl_media") & (wells["Plate"] == 2)].index[0]
    with pytest.raises(SystemExit, match="expected four control wells"):
        screen.contrasts(wells.drop(control))


def test_contrasts_refuse_a_non_finite_auc() -> None:
    """#1567: a NaN well must stop the run, not receive a finite Holm-adjusted p."""
    wells = _wells()
    wells.loc[wells[wells["Condition_ID"] == "MPOB_001"].index[0], "AUC_590"] = np.nan
    with pytest.raises(SystemExit, match="non-finite AUC"):
        screen.contrasts(wells)


def test_contrasts_refuse_a_non_positive_control_mean() -> None:
    """#1567: percentages divide by the control mean, so it must be positive."""
    wells = _wells()
    wells.loc[(wells["Condition_ID"] == "ctrl_media") & (wells["Plate"] == 2), "AUC_590"] -= 10.0
    with pytest.raises(SystemExit, match="control mean is not positive"):
        screen.contrasts(wells)


def test_contrasts_refuse_zero_variance_in_both_groups() -> None:
    """#1567: the Welch test is undefined; a bare ZeroDivisionError is not an explanation."""
    wells = _wells()
    wells.loc[(wells["Condition_ID"] == "ctrl_media") & (wells["Plate"] == 2), "AUC_590"] = 4.0
    wells.loc[wells["Condition_ID"] == "MPOB_003", "AUC_590"] = 2.0
    with pytest.raises(SystemExit, match="zero variance in both groups"):
        screen.contrasts(wells)


def _write_plate_fixture(root: Path, *, reads: int = screen.N_READS) -> None:
    """A real, small Round-2 layout: 4 plates, 4 controls each, 69 media, Nd_ wells, 144 reads."""
    folder = root / screen.R2_REL
    folder.mkdir(parents=True)
    rng = np.random.default_rng(1554)
    per_plate = {1: 18, 2: 17, 3: 17, 4: 17}
    letters = "ABCDEFGH"
    all_wells = [f"{row}{column}" for row in letters for column in range(1, 13)]
    assignment, medium = [], 0
    for plate, n_media in per_plate.items():
        conditions = ["ctrl_media"] * 4 + [f"Nd_{i}" for i in range(4)]
        for _ in range(n_media):
            medium += 1
            conditions += [f"MPOB_{medium:03d}"] * 4
        for well, condition in zip(all_wells, conditions):
            assignment.append({"Plate": plate, "Well": well, "Condition_ID": condition})
        start = pd.Timestamp("2026-05-01T00:00:00Z")
        rows = []
        for wavelength in (590, 740):
            for read in range(reads):
                row = {"Read At": (start + pd.Timedelta(minutes=20 * read)).isoformat(), "Wavelength": wavelength}
                for index, well in enumerate(all_wells):
                    name = f"{well[0]}{int(well[1:]):02d}"
                    row[name] = 0.1 + 0.001 * plate + (0.002 + 0.00001 * index) * read + rng.normal(0, 0.002)
                rows.append(row)
        token = screen.PLATE_TOKENS[plate]
        pd.DataFrame(rows).to_csv(folder / f"SN1_PM08_custom{token}fixture_RawReads.csv", index=False)
    pd.DataFrame(assignment).to_excel(folder / "well_assignment.xlsx", index=False)


def test_run_on_a_synthetic_layout_writes_table_chart_and_summary(tmp_path: Path) -> None:
    """#1566: the read path, the well-name normalisation and the chart run without the real data."""
    _write_plate_fixture(tmp_path / "root")
    wells, inputs = screen.well_aucs(tmp_path / "root")
    assert len(wells) == 4 * 4 + 69 * 4
    assert not wells["Condition_ID"].str.startswith("Nd_").any()
    assert set(wells["Well"].str.len()) == {3}  # A1 was normalised to A01
    assert len(inputs) == 5
    assert wells["window_end_h"].round(4).unique().tolist() == [round(143 * 20 / 60, 4)]

    summary = screen.run(tmp_path / "root", tmp_path / "out")
    assert (tmp_path / "out" / screen.FIGURE_NAME).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (tmp_path / "out" / screen.FIGURE_NAME.replace(".png", ".pdf")).read_bytes().startswith(b"%PDF-")
    table = pd.read_csv(tmp_path / "out" / screen.TABLE_NAME, sep="\t")
    assert len(table) == 69
    assert summary["counts"]["media_per_plate"] == {"1": 18, "2": 17, "3": 17, "4": 17}
    assert sorted(summary["outputs_sha256"]) == [screen.FIGURE_NAME, screen.TABLE_NAME]
    generator = REPO_ROOT / "scripts" / "figures" / "round2_screen_own_plate_590.py"
    assert summary["generator_sha256"] == hashlib.sha256(generator.read_bytes()).hexdigest()
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        screen.run(tmp_path / "root", tmp_path / "out")


def test_wrong_read_count_is_refused(tmp_path: Path) -> None:
    """#1566: a plate without exactly 144 reads at 590 nm stops the run."""
    _write_plate_fixture(tmp_path / "root", reads=143)
    with pytest.raises(SystemExit, match="143 reads at 590 nm, expected 144"):
        screen.well_aucs(tmp_path / "root")


def test_current_record_names_the_current_generator_and_keeps_the_table() -> None:
    """The current record's generator hash is this file's hash; it changed the chart only, and
    names the record it supersedes by path and hash."""
    current = json.loads(CURRENT_RECORD.read_text(encoding="utf-8"))
    previous = json.loads(RECORD.read_text(encoding="utf-8"))
    generator = REPO_ROOT / current["generator"]["path"]
    assert hashlib.sha256(generator.read_bytes()).hexdigest() == current["generator"]["sha256"]
    assert current["generator"]["sha256"] != previous["generator"]["sha256"]
    assert current["supersedes"]["path"] == RECORD.relative_to(REPO_ROOT).as_posix()
    assert current["supersedes"]["sha256"] == hashlib.sha256(RECORD.read_bytes()).hexdigest()
    assert current["inputs"] == previous["inputs"] and current["counts"] == previous["counts"]
    table = current["outputs"][screen.TABLE_NAME]
    assert table["sha256"] == previous["outputs"][screen.TABLE_NAME]["sha256"] and table["byte_identical_to_previous_record"] is True
    chart = current["outputs"][screen.FIGURE_NAME]
    assert chart["previous_sha256"] == previous["outputs"][screen.FIGURE_NAME]["sha256"] != chart["sha256"]
    assert "/Users/" not in CURRENT_RECORD.read_text(encoding="utf-8")


def test_first_record_keeps_its_comparison_with_the_original_outputs() -> None:
    """The 2026-11-16 record is history: its inputs are the manifest pins and its comparison stands."""
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    manifest = json.loads((REPO_ROOT / "round2_primary_data_manifest.json").read_text(encoding="utf-8"))
    assert len(record["inputs"]["sha256"]) == 5
    for name, digest in record["inputs"]["sha256"].items():
        assert manifest["checksums"][record["inputs"]["directory"] + name]["sha256"] == digest
    table = record["outputs"][screen.TABLE_NAME]
    assert table["byte_identical"] is True
    assert table["sha256"] == table["original_sha256"]
    assert table["sha256"] == "6be7e553beaf300b50406b3998bc3b20b111b8c7c81ec4818f6697a170d6fb7d"
    chart = record["outputs"][screen.FIGURE_NAME]
    assert chart["byte_identical"] is True
    assert chart["sha256"] == "423436e2404d38fed2040ad7c44acd2d2a062f4f9cece513831071e858453e57"
    assert chart["original_name"] == "figure_round2_screen_no_reference.png"
    assert record["original_generator"]["sha256"] == (
        "8911f79c77ed4b934be59c5248fe44268c555422d8034c96ccc4e9aae3be18a6"
    )
    assert record["generator"]["wrote_the_recorded_run"] is True
    counts = record["counts"]
    assert (counts["media"], counts["mean_above_control"]) == (69, 37)
    assert (counts["holm_lt_0.05"], counts["holm_higher"], counts["holm_lower"]) == (13, 10, 3)
    assert counts["percent_range"] == [-63.7, 76.4]
    assert counts["plate_control_means"] == {"1": 4.1371, "2": 3.896, "3": 3.4993, "4": 3.9394}
    assert "/Users/" not in RECORD.read_text(encoding="utf-8")


@pytest.mark.skipif(not RAW_DIR.is_dir(), reason="raw Round-2 reads are gitignored; absent on a fresh clone")
def test_raw_reads_reproduce_the_recorded_table(tmp_path: Path) -> None:
    """From the raw reads, the table's bytes hash to the recorded value; reruns are refused."""
    record = json.loads(CURRENT_RECORD.read_text(encoding="utf-8"))
    summary = screen.run(DATA_ROOT, tmp_path / "out", figure=False)
    assert summary["outputs_sha256"][screen.TABLE_NAME] == record["outputs"][screen.TABLE_NAME]["sha256"]
    assert summary["inputs_sha256"] == record["inputs"]["sha256"]
    assert summary["counts"] == record["counts"]
    with pytest.raises(SystemExit, match="refusing to overwrite"):
        screen.run(DATA_ROOT, tmp_path / "out", figure=False)


def test_chart_ranks_the_highest_medium_first_and_the_table_keeps_its_order() -> None:
    """Review of 2026-12-04: rank 1 on the chart is the highest medium, as in the ranked tables.

    The written table stays in ascending order, so its bytes still match the original's.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    table = screen.contrasts(_wells())
    assert table["percent_change"].is_monotonic_increasing  # the table's own order is unchanged
    figure = screen.build_chart(table)
    try:
        ax = figure.axes[0]
        points = np.vstack([c.get_offsets() for c in ax.collections if len(c.get_offsets()) == 1 and c.get_sizes()[0] == 11])
        drawn = points[np.argsort(points[:, 0])]
        np.testing.assert_array_equal(drawn[:, 0], np.arange(1, len(table) + 1))
        np.testing.assert_allclose(drawn[:, 1], np.sort(table["percent_change"].to_numpy())[::-1])
        assert "1 = highest" in ax.get_xlabel()
    finally:
        plt.close(figure)
