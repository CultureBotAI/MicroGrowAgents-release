"""Tests for run_dual_analysis.py's measurement-name detection and command construction.

`analyze_plate_replicates.py` always writes stats-file columns as
``{measurement}_t{n}_{mode}_{stat}``; `postprocess_measurement_data.py` may later
rename the ``OD600`` prefix to the assay's real name. `run_dual_analysis.py` used to
hardcode "OD600"/"Nd_uM" for the response-surface and optimization-report steps
regardless of what a directory's stats file actually held (#639) -- these tests cover
the header-based detection and command construction that replaced it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_dual_analysis import (  # noqa: E402
    _optimization_report_cmd,
    _response_surfaces_cmd,
    detect_measurement_names,
)


def _write_stats_file(tmp_path, header_cols):
    stats_file = tmp_path / "replicate_statistics_absolute.tsv"
    stats_file.write_text(
        "\t".join(header_cols) + "\n" + "\t".join(["x"] * len(header_cols)) + "\n"
    )
    return stats_file


class TestDetectMeasurementNames:
    def test_detects_od600(self, tmp_path):
        stats_file = _write_stats_file(
            tmp_path, ["Condition_ID", "OD600_t1_absolute_mean", "OD600_t2_absolute_mean"]
        )
        assert detect_measurement_names(stats_file) == ["OD600"]

    def test_detects_nd_um_only_when_od600_was_renamed_away(self, tmp_path):
        # Round-1 asezuran case (#638/#639): postprocess_measurement_data.py already
        # renamed OD600_* to Nd_uM_*, so no OD600 column exists in this file at all.
        stats_file = _write_stats_file(
            tmp_path,
            ["Condition_ID", "Nd_uM_t1_absolute_mean", "Nd_uM_t2_absolute_mean", "max_Nd_uM_absolute"],
        )
        assert detect_measurement_names(stats_file) == ["Nd_uM"]

    def test_detects_abs740_only(self, tmp_path):
        # Round-2 growth case (#639 symptom 2): renamed from OD600 to Abs740.
        stats_file = _write_stats_file(tmp_path, ["Condition_ID", "Abs740_t1_absolute_mean"])
        assert detect_measurement_names(stats_file) == ["Abs740"]

    def test_detects_abs590_only(self, tmp_path):
        # Round-2 redox case: `mod:r2_od_590`'s modality *id* spells this "od_590",
        # but build_round2_replicate_statistics.py's growth-redox subcommand writes
        # real columns as "Abs590_t{n}_...", confirmed against a checked-in
        # outputs/.../round2_results_redox_.../replicate_statistics_absolute.tsv
        # header. An earlier version of this function listed "od_590" and silently
        # skipped every redox directory as a result (caught in PR review).
        stats_file = _write_stats_file(tmp_path, ["Condition_ID", "Abs590_t1_absolute_mean"])
        assert detect_measurement_names(stats_file) == ["Abs590"]

    def test_detects_both_when_genuinely_joint(self, tmp_path):
        stats_file = _write_stats_file(
            tmp_path, ["Condition_ID", "OD600_t1_absolute_mean", "Nd_uM_t1_absolute_mean"]
        )
        assert detect_measurement_names(stats_file) == ["OD600", "Nd_uM"]

    def test_no_recognized_measurement_returns_empty(self, tmp_path):
        stats_file = _write_stats_file(tmp_path, ["Condition_ID", "Total_Phosphate_mM_first"])
        assert detect_measurement_names(stats_file) == []

    def test_does_not_false_positive_on_ingredient_columns(self, tmp_path):
        # An ingredient column like "PQQ_first" must not be mistaken for a
        # measurement just because both contain an underscore.
        stats_file = _write_stats_file(
            tmp_path, ["Condition_ID", "Nd_uM_t1_absolute_mean", "Total_Phosphate_mM_first"]
        )
        assert detect_measurement_names(stats_file) == ["Nd_uM"]


class TestResponseSurfacesCmd:
    def test_single_measurement_gets_explicit_file_override(self, tmp_path):
        stats_file = tmp_path / "stats.tsv"
        analysis_dir = tmp_path / "analysis"
        cmd = _response_surfaces_cmd(analysis_dir, "absolute", stats_file, ["Nd_uM"])
        assert cmd == [
            "python", "scripts/analyze_response_surfaces.py",
            str(analysis_dir), "--mode", "absolute",
            "--measurements", "Nd_uM",
            "--measurement-files", f"Nd_uM:{stats_file}",
        ]

    def test_two_measurements_both_point_at_the_same_file(self, tmp_path):
        stats_file = tmp_path / "stats.tsv"
        analysis_dir = tmp_path / "analysis"
        cmd = _response_surfaces_cmd(analysis_dir, "absolute", stats_file, ["OD600", "Nd_uM"])
        assert cmd == [
            "python", "scripts/analyze_response_surfaces.py",
            str(analysis_dir), "--mode", "absolute",
            "--measurements", "OD600", "Nd_uM",
            "--measurement-files", f"OD600:{stats_file}", f"Nd_uM:{stats_file}",
        ]


class TestOptimizationReportCmd:
    def test_uses_detected_measurements(self, tmp_path):
        analysis_dir = tmp_path / "analysis"
        cmd = _optimization_report_cmd(analysis_dir, "absolute", ["Abs740"])
        assert cmd == [
            "python", "scripts/generate_optimization_report.py",
            str(analysis_dir), "--mode", "absolute",
            "--measurements", "Abs740",
        ]
