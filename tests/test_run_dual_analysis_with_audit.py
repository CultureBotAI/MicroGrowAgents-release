"""Tests for run_dual_analysis_with_audit.py's Step 4/5 command construction (#642).

This script independently duplicated run_dual_analysis.py's #639 hardcoding
(`--measurements OD600 Nd_uM`) rather than delegating to it. Step 5 also passed an
invalid `--source-data-id` argument to generate_optimization_report.py, which has
no such flag -- argparse rejects it and the step has always silently skipped,
regardless of the measurement-name bug. These tests cover the replacement
functions, which detect real measurement names (reusing run_dual_analysis.py's
already-tested helpers) and build valid commands, or skip cleanly when a mode
has no stats file or no recognized measurement columns.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_dual_analysis_with_audit import (  # noqa: E402
    _json_default,
    _step4_response_surfaces_cmds,
    _step5_optimization_report_cmd,
    _step_verdict,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_module_style_import_does_not_require_sys_path_hacks():
    """The sibling import of run_dual_analysis must not depend on scripts/ already
    being on sys.path (#659) -- that only happens automatically for direct
    execution (`python scripts/run_dual_analysis_with_audit.py`), not for
    `import scripts.run_dual_analysis_with_audit` or `python -m
    scripts.run_dual_analysis_with_audit`. A fresh subprocess, run from the repo
    root with no sys.path hack of its own, is the only way to catch this.
    """
    result = subprocess.run(
        [sys.executable, "-c", "import scripts.run_dual_analysis_with_audit"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def _write_stats_file(output_base, source_data_id, mode, header_cols):
    analysis_dir = output_base / f"{source_data_id}_experimental_analysis_{mode}"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    stats_file = analysis_dir / f"{source_data_id}_replicate_statistics_{mode}.tsv"
    stats_file.write_text(
        "\t".join(header_cols) + "\n" + "\t".join(["x"] * len(header_cols)) + "\n"
    )
    return stats_file


class TestStep4ResponseSurfacesCmds:
    def test_detects_real_measurement_and_points_at_the_located_file(self, tmp_path):
        stats_file = _write_stats_file(
            tmp_path, "src", "absolute", ["Condition_ID", "Nd_uM_t1_absolute_mean"]
        )
        cmds = _step4_response_surfaces_cmds(tmp_path, "src")
        assert cmds["absolute"] == [
            "python", "scripts/analyze_response_surfaces.py",
            str(tmp_path / "src_experimental_analysis_absolute"),
            "--mode", "absolute",
            "--measurements", "Nd_uM",
            "--measurement-files", f"Nd_uM:{stats_file}",
        ]

    def test_missing_stats_file_skips_that_mode(self, tmp_path):
        cmds = _step4_response_surfaces_cmds(tmp_path, "src")
        assert cmds["absolute"] is None
        assert cmds["relative"] is None

    def test_no_recognized_measurement_skips_that_mode(self, tmp_path):
        _write_stats_file(tmp_path, "src", "absolute", ["Condition_ID", "Total_Phosphate_mM_first"])
        cmds = _step4_response_surfaces_cmds(tmp_path, "src")
        assert cmds["absolute"] is None

    def test_modes_are_independent(self, tmp_path):
        _write_stats_file(tmp_path, "src", "absolute", ["Condition_ID", "OD600_t1_absolute_mean"])
        cmds = _step4_response_surfaces_cmds(tmp_path, "src")
        assert cmds["absolute"] is not None
        assert cmds["relative"] is None


class TestStep5OptimizationReportCmd:
    def test_detects_real_measurement_no_invalid_flag(self, tmp_path):
        _write_stats_file(tmp_path, "src", "absolute", ["Condition_ID", "Abs740_t1_absolute_mean"])
        cmd = _step5_optimization_report_cmd(tmp_path, "src")
        assert cmd == [
            "python", "scripts/generate_optimization_report.py",
            str(tmp_path / "src_experimental_analysis_absolute"),
            "--mode", "absolute",
            "--measurements", "Abs740",
        ]
        assert "--source-data-id" not in cmd

    def test_missing_stats_file_returns_none(self, tmp_path):
        assert _step5_optimization_report_cmd(tmp_path, "src") is None

    def test_no_recognized_measurement_returns_none(self, tmp_path):
        _write_stats_file(tmp_path, "src", "absolute", ["Condition_ID", "PQQ_nM_first"])
        assert _step5_optimization_report_cmd(tmp_path, "src") is None


class TestStepVerdict:
    """#660: an audit checkpoint must reflect what a step actually did, not
    always claim PASS. `_step_verdict` computes a checkpoint verdict from a
    list of per-mode outcomes, where None means "that mode was skipped"
    (no stats file / no recognized measurement columns) and an int is the
    subprocess returncode for a mode that actually ran.
    """

    def test_all_skipped_is_skipped(self):
        assert _step_verdict([None, None]) == "SKIPPED"

    def test_all_succeeded_is_pass(self):
        assert _step_verdict([0, 0]) == "PASS"

    def test_one_mode_run_one_skipped_still_passes_if_the_run_succeeded(self):
        assert _step_verdict([0, None]) == "PASS"

    def test_any_nonzero_returncode_is_fail(self):
        assert _step_verdict([0, 1]) == "FAIL"

    def test_single_failure_is_fail(self):
        assert _step_verdict([1]) == "FAIL"

    def test_empty_list_is_skipped(self):
        assert _step_verdict([]) == "SKIPPED"


class TestJsonDefault:
    """`json.dump(final_audit, ...)` always raised TypeError: Object of type
    FileAuditResult is not JSON serializable -- pre-existing (confirmed via
    git blame, not introduced fixing #660), but it meant Step 6 has never
    successfully written an audit report, blocking verification that
    checkpoints now actually reach it. `_json_default` is a `default=` hook
    for `FileAuditResult` (and any other dataclass) without changing what
    other ResearchAuditor callers get back -- only this script's own
    serialization step is affected.
    """

    def test_serializes_a_dataclass(self):
        import json

        from microgrowagents.utils.audit_structures import FileAuditResult

        fa = FileAuditResult(
            files_expected=["a.tsv"], files_found=["a.tsv"],
            files_missing=[], files_unexpected=[], validation_status="PASS",
        )
        serialized = json.dumps({"file_audit": fa}, default=_json_default)
        assert json.loads(serialized)["file_audit"]["validation_status"] == "PASS"

    def test_raises_on_a_genuinely_unserializable_object(self):
        import json

        class NotSerializable:
            pass

        with pytest.raises(TypeError):
            json.dumps({"x": NotSerializable()}, default=_json_default)


class TestRunDualAnalysisWithAuditEndToEnd:
    """#667: no automated test previously invoked run_dual_analysis_with_audit()
    itself or checked a generated AUDIT_REPORT.md/audit_report.json for real,
    non-empty checkpoints and a working overall-verdict header -- verification
    for #660/#661 relied on manual canaries only, which is exactly why the
    overall-verdict aggregation bug (#663), the SKIPPED schema violation
    (#664), and Step 3's residual false-PASS pattern (#665) all survived that
    PR's own tests. This runs the real script end-to-end (mirroring
    test_output_directory_naming.py's real-subprocess pattern) against small
    synthetic plate data, with the optional response-surfaces/optimization-report
    steps disabled for determinism -- their own SKIPPED-verdict behavior is
    already covered by TestStep4ResponseSurfacesCmds/TestStep5OptimizationReportCmd.
    """

    def test_audit_report_has_real_checkpoints_and_matching_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            test_data_dir = tmpdir_path / "plate_designs_e2e_audit_results"
            test_data_dir.mkdir()

            for i in [1, 2, 3]:
                plate_file = test_data_dir / f"plate{i}.tsv"
                with open(plate_file, "w") as f:
                    f.write(
                        "Condition_ID\tWell\tReplicate\tOD600_t1\tOD600_t2\tOD600_t3\t"
                        "Total_Phosphate_mM\t(NH4)2SO4_mM\tCoCl2\tSuccinate_mM\t"
                        "Methanol_mM\tPQQ\tPlate\n"
                    )
                    for j in range(4):
                        f.write(
                            f"ctrl_media\tA{j+1}\t{j}\t0.1\t0.2\t0.3\t"
                            f"0.0\t0.0\t0.0\t0.0\t0.0\t0.0\tPlate_{i}\n"
                        )
                    for j in range(2):
                        f.write(
                            f"TEST_001\tB{j+1}\t{j+1}\t0.2\t0.4\t0.6\t"
                            f"1.0\t2.0\t0.001\t5.0\t10.0\t0.001\tPlate_{i}\n"
                        )
                    for j in range(2):
                        f.write(
                            f"TEST_002\tC{j+1}\t{j+1}\t0.15\t0.35\t0.55\t"
                            f"2.0\t1.0\t0.002\t10.0\t5.0\t0.002\tPlate_{i}\n"
                        )

            output_base = tmpdir_path / "outputs"
            cmd = [
                "uv", "run", "python",
                str(REPO_ROOT / "scripts" / "run_dual_analysis_with_audit.py"),
                str(test_data_dir),
                "--output-base", str(output_base),
                "--checksum-manifest", str(tmpdir_path / "checksums.txt"),
                "--disable-response-surfaces",
                "--disable-optimization-report",
            ]
            result = subprocess.run(
                cmd, cwd=REPO_ROOT, capture_output=True, text=True
            )
            assert result.returncode == 0, result.stderr
            # #983: both analysis subprocesses must use the temporary manifest.
            assert (tmpdir_path / "checksums.txt").read_text().count("Data Directory:") == 2

            audit_dirs = list((output_base / ".claude" / "audits").glob("*"))
            assert len(audit_dirs) == 1, audit_dirs
            audit_dir = audit_dirs[0]

            report_json = json.loads((audit_dir / "audit_report.json").read_text())

            # Header fields (#661): must reflect the actual pipeline, not "N/A".
            source_data_id = test_data_dir.name
            assert report_json["workflow_id"] == f"experimental_analysis_{source_data_id}"
            assert report_json["overall_verdict"] == report_json["verdict"]
            assert report_json["workflow_type"] == "experimental_analysis"

            # Checkpoints (#660/#665): one real entry per step (0-5), not empty
            # and not all silently defaulted to PASS regardless of what ran.
            checkpoints = report_json["checkpoints"]
            assert len(checkpoints) == 6
            by_step = {cp["step_number"]: cp["verdict"] for cp in checkpoints}
            assert by_step[0] == "PASS"  # input validation
            assert by_step[1] == "PASS"  # absolute analysis
            assert by_step[2] == "PASS"  # relative analysis
            assert by_step[3] in ("PASS", "SKIPPED")  # clustering, real outcome
            assert by_step[4] == "SKIPPED"  # response surfaces, disabled
            assert by_step[5] == "SKIPPED"  # optimization report, disabled

            # Overall verdict aggregation (#663): every checkpoint here is
            # PASS/SKIPPED, so the fold must not report anything worse.
            assert report_json["overall_verdict"] == "PASS"

            report_md = (audit_dir / "AUDIT_REPORT.md").read_text()
            assert report_json["workflow_id"] in report_md
            assert "N/A" not in report_md.split("Checkpoints")[0]
            assert "Checkpoints" in report_md
