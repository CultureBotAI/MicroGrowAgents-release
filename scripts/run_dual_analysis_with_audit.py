#!/usr/bin/env python3
"""
Run dual experimental analysis pipeline with ResearchAuditor monitoring.

This script wraps the existing run_dual_analysis.py and adds audit checkpoints:
1. Input data validation
2. Absolute analysis checkpoint
3. Relative analysis checkpoint
4. Response surfaces checkpoint
5. Optimization report checkpoint
6. Final pipeline audit with comprehensive report

Usage:
    uv run python scripts/run_dual_analysis_with_audit.py <source_data_dir> [options]

Example:
    uv run python scripts/run_dual_analysis_with_audit.py \\
        data/experimental/plate_designs_v10_maxprooptblock_long__results \\
        --output-base outputs/
"""

import argparse
import dataclasses
import subprocess
import sys
import uuid
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
from microgrowagents.utils.checksums import compute_directory_checksums

# Add scripts directory to path if needed (#659): the sibling import below relies
# on scripts/ being importable, which only happens automatically for direct
# execution, not for `import scripts.run_dual_analysis_with_audit` or
# `python -m scripts.run_dual_analysis_with_audit`.
scripts_dir = Path(__file__).parent
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

from run_dual_analysis import (
    _response_surfaces_cmd,
    _optimization_report_cmd,
    detect_measurement_names,
)


class WorkflowHaltedError(Exception):
    """Raised when workflow halts due to failed checkpoint."""
    pass


def _step4_response_surfaces_cmds(
    output_base: Path, source_data_id: str
) -> dict:
    """Build the analyze_response_surfaces.py command for each mode, or None to skip.

    Reuses run_dual_analysis.py's detect_measurement_names/_response_surfaces_cmd
    instead of the hardcoded `--measurements OD600 Nd_uM` this script used to pass
    independently of run_dual_analysis.py's own #639 fix (#642). A mode is skipped
    -- same as before -- when its stats file is missing or has no recognized
    measurement columns.
    """
    cmds: dict = {}
    for mode in ["absolute", "relative"]:
        analysis_dir = output_base / f"{source_data_id}_experimental_analysis_{mode}"
        stats_files = list(analysis_dir.glob(f"*replicate_statistics_{mode}.tsv"))
        if not stats_files:
            cmds[mode] = None
            continue
        stats_file = stats_files[0]
        measurement_names = detect_measurement_names(stats_file)
        if not measurement_names:
            cmds[mode] = None
            continue
        cmds[mode] = _response_surfaces_cmd(analysis_dir, mode, stats_file, measurement_names)
    return cmds


def _step5_optimization_report_cmd(output_base: Path, source_data_id: str):
    """Build the generate_optimization_report.py command for absolute mode, or None.

    Previously passed `--source-data-id`, which is not a recognized argument of
    generate_optimization_report.py -- argparse rejected it and this step always
    silently skipped, independent of the separate hardcoded-`--measurements` bug
    (#642). Returns None when the absolute-mode stats file is missing or has no
    recognized measurement columns.
    """
    mode = "absolute"
    analysis_dir = output_base / f"{source_data_id}_experimental_analysis_{mode}"
    stats_files = list(analysis_dir.glob(f"*replicate_statistics_{mode}.tsv"))
    if not stats_files:
        return None
    measurement_names = detect_measurement_names(stats_files[0])
    if not measurement_names:
        return None
    return _optimization_report_cmd(analysis_dir, mode, measurement_names)


def _step_verdict(returncodes: list) -> str:
    """Compute a checkpoint verdict from a list of per-mode step outcomes (#660).

    Each element is a subprocess returncode for a mode that actually ran, or
    None for a mode that was skipped (no stats file / no recognized
    measurement columns). Previously the wrapper always recorded "PASS"
    regardless of outcome; this makes the checkpoint say what happened:
    SKIPPED if every mode was skipped, FAIL if any mode that ran failed,
    otherwise PASS.
    """
    ran = [rc for rc in returncodes if rc is not None]
    if not ran:
        return "SKIPPED"
    if any(rc != 0 for rc in ran):
        return "FAIL"
    return "PASS"


def _json_default(obj):
    """`json.dump(..., default=_json_default)` hook for dataclass audit results.

    `final_audit["file_audit"]` is a `FileAuditResult` dataclass instance
    (other ResearchAuditor callers rely on getting the dataclass back, not a
    dict, so this is a local serialization-time conversion, not a change to
    what `_audit_pipeline` returns). Plain `json.dump` raised TypeError on it
    unconditionally -- confirmed pre-existing, not introduced fixing #660 --
    which meant Step 6 never actually finished writing an audit report.
    """
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def run_dual_analysis_with_audit(
    source_data_dir: Path,
    output_base: Path,
    source_data_id: str = None,
    enable_response_surfaces: bool = True,
    enable_optimization_report: bool = True,
    checksum_manifest: Path | None = None,
) -> dict:
    """
    Run dual analysis with ResearchAuditor checkpoints.

    Args:
        source_data_dir: Input experimental data directory
        output_base: Base output directory
        source_data_id: Optional source data identifier
        enable_response_surfaces: Enable response surface analysis
        enable_optimization_report: Enable optimization report generation
        checksum_manifest: Optional central checksum destination for both analyses

    Returns:
        Dictionary with audit results
    """
    workflow_id = str(uuid.uuid4())
    auditor = ResearchAuditor(enable_provenance=True)

    # Auto-detect source_data_id if not provided
    if not source_data_id:
        source_data_id = source_data_dir.name

    # Register workflow
    auditor.workflow_monitor.register_workflow(
        workflow_id=workflow_id,
        config={
            "pipeline": "experimental_analysis",
            "modes": ["absolute", "relative"],
            "steps": 6,
            "source_data_id": source_data_id,
            "enable_response_surfaces": enable_response_surfaces,
            "enable_optimization_report": enable_optimization_report
        }
    )

    # Create audit directory
    audit_dir = output_base / ".claude" / "audits" / workflow_id
    audit_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 80)
    print("Experimental Analysis with ResearchAuditor")
    print("=" * 80)
    print(f"  Workflow ID: {workflow_id}")
    print(f"  Source data: {source_data_dir}")
    print(f"  Output base: {output_base}")
    print(f"  Source ID: {source_data_id}")
    print("=" * 80 + "\n")

    # Collected as each step's checkpoint is created (#660), so the final
    # pipeline audit report can show real per-step verdicts instead of none.
    all_checkpoints = []

    # ========================================================================
    # Step 0: Input Data Validation
    # ========================================================================
    print("\n=== Step 0/6: Input Data Validation ===")

    # Compute input checksums
    print("  Computing input data checksums...")
    checksums_result = compute_directory_checksums(source_data_dir)
    input_checksums = checksums_result["checksums"]

    # Save input checksums
    checksums_file = audit_dir / "input_checksums.json"
    with open(checksums_file, "w") as f:
        json.dump(checksums_result, f, indent=2)

    print(f"  ✓ Computed checksums for {len(input_checksums)} files")
    print(f"  ✓ Checksums saved to: {checksums_file}")

    # Validate input data exists
    if not source_data_dir.exists():
        raise ValueError(f"Source data directory not found: {source_data_dir}")

    # Check for expected data files
    csv_files = list(source_data_dir.glob("*.csv"))
    if not csv_files:
        print(f"  ⚠️  Warning: No CSV files found in {source_data_dir}")

    checkpoint_0 = auditor.create_checkpoint(
        workflow_id=workflow_id,
        step_number=0,
        session_id="input_validation"
    )

    auditor.checkpoint_manager.save_checkpoint(checkpoint_0, audit_dir)
    all_checkpoints.append(checkpoint_0)
    print("✅ Step 0 complete: Input validation passed\n")

    # ========================================================================
    # Step 1: Absolute Analysis
    # ========================================================================
    print("\n=== Step 1/6: Absolute Analysis ===")

    try:
        # Run existing dual analysis script for absolute mode only
        # We'll call the underlying scripts directly for better control
        absolute_dir = output_base / f"{source_data_id}_experimental_analysis_absolute"

        cmd = [
            "python", "scripts/analyze_plate_replicates.py",
            str(source_data_dir),
            "--output-dir", str(absolute_dir),
            "--mode", "absolute",
            "--source-data-id", source_data_id
        ]
        if checksum_manifest is not None:
            cmd.extend(["--checksum-manifest", str(checksum_manifest)])

        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)

        checkpoint_1 = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=1,
            session_id="absolute_analysis"
        )

        auditor.checkpoint_manager.save_checkpoint(checkpoint_1, audit_dir)
        all_checkpoints.append(checkpoint_1)

        proceed, reason = auditor.checkpoint_manager.assess_proceed(
            checkpoint_1,
            rules={"halt_on_fail": True}
        )

        if not proceed:
            raise WorkflowHaltedError(f"Absolute analysis failed: {reason}")

        print("✅ Step 1 complete: Absolute analysis passed\n")

    except subprocess.CalledProcessError as e:
        print(f"❌ Absolute analysis failed: {e}")
        print(e.stderr)
        raise WorkflowHaltedError("Absolute analysis subprocess failed")

    # ========================================================================
    # Step 2: Relative Analysis
    # ========================================================================
    print("\n=== Step 2/6: Relative Analysis ===")

    try:
        relative_dir = output_base / f"{source_data_id}_experimental_analysis_relative"

        cmd = [
            "python", "scripts/analyze_plate_replicates.py",
            str(source_data_dir),
            "--output-dir", str(relative_dir),
            "--mode", "relative",
            "--source-data-id", source_data_id
        ]
        if checksum_manifest is not None:
            cmd.extend(["--checksum-manifest", str(checksum_manifest)])

        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)

        checkpoint_2 = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=2,
            session_id="relative_analysis"
        )

        auditor.checkpoint_manager.save_checkpoint(checkpoint_2, audit_dir)
        all_checkpoints.append(checkpoint_2)

        proceed, reason = auditor.checkpoint_manager.assess_proceed(
            checkpoint_2,
            rules={"halt_on_fail": True}
        )

        if not proceed:
            raise WorkflowHaltedError(f"Relative analysis failed: {reason}")

        print("✅ Step 2 complete: Relative analysis passed\n")

    except subprocess.CalledProcessError as e:
        print(f"❌ Relative analysis failed: {e}")
        print(e.stderr)
        raise WorkflowHaltedError("Relative analysis subprocess failed")

    # ========================================================================
    # Step 3: Clustering (both modes)
    # ========================================================================
    print("\n=== Step 3/6: Clustering Analysis ===")

    step3_returncodes: list[int | None] = []
    for mode in ["absolute", "relative"]:
        print(f"  Running {mode} clustering...")

        analysis_dir = output_base / f"{source_data_id}_experimental_analysis_{mode}"
        clustering_dir = output_base / f"{source_data_id}_experimental_analysis_clustering_{mode}"

        stats_files = list(analysis_dir.glob(f"*replicate_statistics_{mode}.tsv"))
        if not stats_files:
            step3_returncodes.append(None)
            print(f"  ⚠️  Warning: No statistics file for {mode} mode")
            continue

        stats_file = stats_files[0]

        cmd = [
            "python", "scripts/cluster_heatmap_replicates.py",
            str(stats_file),
            "--output-dir", str(clustering_dir),
            "--mode", mode,
            "--source-data-id", source_data_id
        ]

        # check=True: a real failure raises CalledProcessError and halts the
        # script before any checkpoint is created, so a returncode reaching
        # this line is always 0 -- only "skipped" (None, above) vs "ran" needs
        # tracking here (#665).
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        step3_returncodes.append(result.returncode)
        print(result.stdout)

    step3_verdict = _step_verdict(step3_returncodes)

    checkpoint_3 = auditor.create_checkpoint(
        workflow_id=workflow_id,
        step_number=3,
        session_id="clustering_analysis",
        verdict=step3_verdict,
    )

    auditor.checkpoint_manager.save_checkpoint(checkpoint_3, audit_dir)
    all_checkpoints.append(checkpoint_3)
    if step3_verdict == "PASS":
        print("✅ Step 3 complete: Clustering passed\n")
    elif step3_verdict == "SKIPPED":
        print("⏭️  Step 3 complete: Clustering skipped (no mode had usable data)\n")
    else:
        print("❌ Step 3 complete: Clustering failed for at least one mode\n")

    # ========================================================================
    # Step 4: Response Surfaces (optional)
    # ========================================================================
    if enable_response_surfaces:
        print("\n=== Step 4/6: Response Surface Analysis ===")

        step4_cmds = _step4_response_surfaces_cmds(output_base, source_data_id)
        step4_returncodes: list[int | None] = []
        for mode, cmd in step4_cmds.items():
            print(f"  Running {mode} response surfaces...")

            if cmd is None:
                step4_returncodes.append(None)
                print(f"  ⚠️  Response surfaces skipped for {mode} "
                      f"(no stats file or no recognized measurement columns)")
                continue

            result = subprocess.run(cmd, capture_output=True, text=True)
            step4_returncodes.append(result.returncode)
            if result.returncode == 0:
                print(result.stdout)
            else:
                print(f"  ⚠️  Response surfaces failed for {mode}: {result.stderr[:200]}")

        step4_verdict = _step_verdict(step4_returncodes)

        checkpoint_4 = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=4,
            session_id="response_surfaces",
            verdict=step4_verdict,
        )

        auditor.checkpoint_manager.save_checkpoint(checkpoint_4, audit_dir)
        all_checkpoints.append(checkpoint_4)
        if step4_verdict == "PASS":
            print("✅ Step 4 complete: Response surfaces passed\n")
        elif step4_verdict == "SKIPPED":
            print("⏭️  Step 4 complete: Response surfaces skipped (no mode had usable data)\n")
        else:
            print("❌ Step 4 complete: Response surfaces failed for at least one mode\n")
    else:
        print("\n⏭️  Step 4: Response surfaces disabled\n")
        checkpoint_4 = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=4,
            session_id="response_surfaces",
            verdict="SKIPPED",
        )
        auditor.checkpoint_manager.save_checkpoint(checkpoint_4, audit_dir)
        all_checkpoints.append(checkpoint_4)

    # ========================================================================
    # Step 5: Optimization Report (optional)
    # ========================================================================
    if enable_optimization_report:
        print("\n=== Step 5/6: Optimization Report ===")

        # Generate v14 recommendations based on v10 results
        cmd = _step5_optimization_report_cmd(output_base, source_data_id)

        if cmd is None:
            step5_returncode = None
            print("  ⚠️  Optimization report skipped "
                  "(no stats file or no recognized measurement columns)")
        else:
            result = subprocess.run(cmd, capture_output=True, text=True)
            step5_returncode = result.returncode
            if result.returncode == 0:
                print(result.stdout)
            else:
                print(f"  ⚠️  Optimization report failed: {result.stderr[:200]}")

        step5_verdict = _step_verdict([step5_returncode])

        checkpoint_5 = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=5,
            session_id="optimization_report",
            verdict=step5_verdict,
        )

        auditor.checkpoint_manager.save_checkpoint(checkpoint_5, audit_dir)
        all_checkpoints.append(checkpoint_5)
        if step5_verdict == "PASS":
            print("✅ Step 5 complete: Optimization report passed\n")
        elif step5_verdict == "SKIPPED":
            print("⏭️  Step 5 complete: Optimization report skipped (no usable data)\n")
        else:
            print("❌ Step 5 complete: Optimization report failed\n")
    else:
        print("\n⏭️  Step 5: Optimization report disabled\n")
        checkpoint_5 = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=5,
            session_id="optimization_report",
            verdict="SKIPPED",
        )
        auditor.checkpoint_manager.save_checkpoint(checkpoint_5, audit_dir)
        all_checkpoints.append(checkpoint_5)

    # ========================================================================
    # Final Pipeline Audit
    # ========================================================================
    print("\n=== Step 6/6: Final Pipeline Audit ===")

    final_audit = auditor.run(
        query="Audit complete experimental analysis pipeline",
        scope="pipeline",
        pipeline_id=f"experimental_analysis_{source_data_id}",
        input_dir=source_data_dir,
        input_checksums=input_checksums,
        checkpoints=all_checkpoints,
        workflow_type="experimental_analysis",
    )

    # Normalize once: `final_audit["file_audit"]` is a FileAuditResult dataclass,
    # not a dict, and both json.dump and generate_markdown_report's `.get()`-based
    # rendering need a plain dict. Round-tripping through JSON (via _json_default)
    # converts every dataclass, nested or not, the same way checkpoint_manager
    # already does by hand for individual checkpoints.
    final_audit = json.loads(json.dumps(final_audit, default=_json_default))

    # Generate audit reports
    audit_report_json = audit_dir / "audit_report.json"
    audit_report_md = audit_dir / "AUDIT_REPORT.md"

    with open(audit_report_json, "w") as f:
        json.dump(final_audit, f, indent=2)

    auditor.report_generator.generate_markdown_report(
        final_audit,
        audit_report_md
    )

    print("\n✅ Final audit complete")
    print(f"   Verdict: {final_audit.get('verdict', 'N/A')}")
    print(f"   Audit report (JSON): {audit_report_json}")
    print(f"   Audit report (MD): {audit_report_md}")

    return final_audit


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run dual experimental analysis with audit monitoring"
    )
    parser.add_argument(
        "source_data_dir",
        type=Path,
        help="Source experimental data directory"
    )
    parser.add_argument(
        "--output-base",
        type=Path,
        default=Path("outputs"),
        help="Base output directory (default: outputs/)"
    )
    parser.add_argument(
        "--source-data-id",
        type=str,
        help="Source data identifier (auto-detected from directory name if not provided)"
    )
    parser.add_argument(
        "--checksum-manifest",
        type=Path,
        help="Optional central checksum destination for both analyses"
    )
    parser.add_argument(
        "--disable-response-surfaces",
        action="store_true",
        help="Disable response surface analysis"
    )
    parser.add_argument(
        "--disable-optimization-report",
        action="store_true",
        help="Disable optimization report generation"
    )

    args = parser.parse_args()

    try:
        audit_result = run_dual_analysis_with_audit(
            source_data_dir=args.source_data_dir,
            output_base=args.output_base,
            source_data_id=args.source_data_id,
            enable_response_surfaces=not args.disable_response_surfaces,
            enable_optimization_report=not args.disable_optimization_report,
            checksum_manifest=args.checksum_manifest,
        )

        if audit_result["verdict"] in ["PASS", "WARNING"]:
            print("\n" + "=" * 80)
            print("✅ Experimental Analysis Complete with Audit")
            print("=" * 80)
            return 0
        else:
            print("\n" + "=" * 80)
            print(f"❌ Experimental Analysis Failed: {audit_result['verdict']}")
            print("=" * 80)
            return 1

    except WorkflowHaltedError as e:
        print(f"\n❌ Workflow halted: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
