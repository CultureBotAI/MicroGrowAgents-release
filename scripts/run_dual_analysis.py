#!/usr/bin/env python3
"""
Run dual experimental analysis pipeline (absolute + relative).

This script coordinates both analysis modes:
1. Absolute analysis: Raw OD600 values (no control subtraction)
2. Relative analysis: Variation vs baseline (fold-change, etc.)

Each mode generates:
- Processed data files
- Replicate statistics
- Clustered heatmaps
- Growth metrics

Usage:
    uv run python scripts/run_dual_analysis.py <source_data_dir> [--output-base <dir>]

Example:
    uv run python scripts/run_dual_analysis.py \\
        data/experimental/plate_designs_v10_maxprooptblock_long__results \\
        --output-base outputs/
"""

import argparse
import subprocess
import sys
from pathlib import Path

# Known stats-file measurement prefixes, in the order `analyze_plate_replicates.py`
# has historically produced them (OD600) or `postprocess_measurement_data.py` has
# renamed them to (Abs740, Nd_uM, Abs660, Abs590). A candidate not in this list is
# simply not detected -- the same "not found" outcome as today, not a new failure mode.
# "Abs590", not "od_590": `mod:r2_od_590`'s modality *id* uses that spelling, but
# `build_round2_replicate_statistics.py`'s growth-redox subcommand writes real columns
# as `Abs590_t{n}_{mode}_{stat}` -- confirmed against a checked-in
# outputs/.../round2_results_redox_.../replicate_statistics_absolute.tsv header.
_KNOWN_MEASUREMENT_PREFIXES = ["OD600", "Nd_uM", "Abs740", "Abs660", "Abs590"]


def detect_measurement_names(stats_file: Path) -> list[str]:
    """Return which known measurement prefixes actually have columns in stats_file.

    `analyze_plate_replicates.py` always writes timepoint columns as
    ``{measurement}_t{n}_{mode}_{stat}``, but `postprocess_measurement_data.py` may
    rename the ``OD600`` prefix to the assay's real name afterward (#639). The prefix
    a given directory's stats file actually holds cannot be inferred from a fixed
    default or from the source directory's name -- only the file's own header says.
    """
    with stats_file.open() as f:
        header = f.readline().rstrip("\n").split("\t")

    found = []
    for prefix in _KNOWN_MEASUREMENT_PREFIXES:
        if any(col.startswith(f"{prefix}_t") for col in header):
            found.append(prefix)
    return found


def _response_surfaces_cmd(
    analysis_dir: Path, mode: str, stats_file: Path, measurement_names: list[str]
) -> list[str]:
    """Build the analyze_response_surfaces.py invocation for detected measurements.

    Passes ``--measurement-files`` explicitly, pointing every detected measurement at
    the SAME stats file this orchestrator already located -- this bypasses
    analyze_response_surfaces.py's own glob-based file discovery, which treats
    "OD600" as a stand-in for "the base-named file with no measurement infix" and so
    mismatches a renamed (e.g. Nd_uM-only) file against the wrong measurement key.
    """
    cmd = [
        "python", "scripts/analyze_response_surfaces.py",
        str(analysis_dir),
        "--mode", mode,
        "--measurements", *measurement_names,
        "--measurement-files", *[f"{name}:{stats_file}" for name in measurement_names],
    ]
    return cmd


def _optimization_report_cmd(
    analysis_dir: Path, mode: str, measurement_names: list[str]
) -> list[str]:
    """Build the generate_optimization_report.py invocation for detected measurements."""
    return [
        "python", "scripts/generate_optimization_report.py",
        str(analysis_dir),
        "--mode", mode,
        "--measurements", *measurement_names,
    ]


def run_analysis_mode(
    source_data_dir: Path,
    output_base: Path,
    mode: str,
    source_data_id: str = None,
    enable_response_surfaces: bool = True,
    enable_optimization_report: bool = True,
    enable_v14_recommendations: bool = True,
    enable_euclidean_distance: bool = False,
    checksum_manifest: Path | None = None,
) -> tuple[Path, Path]:
    """
    Run analysis pipeline for a specific mode.

    Args:
        source_data_dir: Input experimental data directory
        output_base: Base output directory
        mode: Analysis mode ("absolute" or "relative")
        source_data_id: Optional source data identifier
        checksum_manifest: Optional central checksum destination for this analysis.

    Returns:
        Tuple of (analysis_output_dir, clustering_output_dir)
    """
    # Construct output directory with source_data_id prefix and mode suffix
    # Pattern: {output_base}/{source_data_id}_experimental_analysis_{mode}/
    analysis_dir = output_base / f"{source_data_id}_experimental_analysis_{mode}"
    clustering_dir = output_base / f"{source_data_id}_experimental_analysis_clustering_{mode}"

    print(f"\n{'='*80}")
    print(f"Running {mode.upper()} Analysis Pipeline")
    print(f"{'='*80}\n")

    # Step 1: Run main analysis
    print(f"[1/3] Running {mode} analysis...")
    cmd = [
        "python", "scripts/analyze_plate_replicates.py",
        str(source_data_dir),
        "--output-dir", str(analysis_dir),
        "--mode", mode
    ]
    if source_data_id:
        cmd.extend(["--source-data-id", source_data_id])
    if checksum_manifest is not None:
        cmd.extend(["--checksum-manifest", str(checksum_manifest)])

    result = subprocess.run(cmd, check=True)
    print(f"✓ {mode.capitalize()} analysis complete\n")

    # Link the output to the environment the recipe captured moments earlier
    # (#92 gap 2): without this, associating a run with its environment record
    # relied on timestamp proximity. Loudly absent when no capture ran.
    from capture_execution_environment import emit_environment_ref

    emit_environment_ref(analysis_dir)

    # Step 2: Run clustering
    print(f"[2/3] Running {mode} clustering...")

    # Find the statistics file
    stats_files = list(analysis_dir.glob(f"*replicate_statistics_{mode}.tsv"))
    if not stats_files:
        print(f"⚠️  Warning: No statistics file found for {mode} mode")
        return analysis_dir, clustering_dir

    stats_file = stats_files[0]

    cmd = [
        "python", "scripts/cluster_heatmap_replicates.py",
        str(stats_file),
        "--output-dir", str(clustering_dir),
        "--mode", mode
    ]
    if source_data_id:
        cmd.extend(["--source-data-id", source_data_id])

    result = subprocess.run(cmd, check=True)
    print(f"✓ {mode.capitalize()} clustering complete\n")

    # Step 2.5: Run Euclidean distance analysis (optional)
    if enable_euclidean_distance:
        print(f"[2.5/6] Running {mode} Euclidean distance analysis...")

        euclidean_dir = analysis_dir / "euclidean_distance"
        cmd = [
            "python", "scripts/analyze_euclidean_distance.py",
            str(stats_file),
            "--output-dir", str(euclidean_dir),
            "--mode", mode,
            "--k-neighbors", "5"
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print(f"✗ {mode.capitalize()} Euclidean distance analysis failed:")
            print(result.stderr)
            sys.exit(1)

        print(result.stdout)
        print(f"✓ {mode.capitalize()} Euclidean distance analysis complete\n")
    else:
        print("⏭️  Skipping Euclidean distance analysis (disabled)\n")

    # Step 3: Run visualizations
    print(f"[3/6] Running {mode} visualizations...")
    cmd = [
        "python", "scripts/visualize_plate_data.py",
        str(analysis_dir),
        "--mode", mode
    ]
    if source_data_id:
        cmd.extend(["--source-data-id", source_data_id])

    result = subprocess.run(cmd, check=True)
    print(f"✓ {mode.capitalize()} visualizations complete\n")

    # Step 4: Run response surface analysis (if enabled)
    response_surfaces_generated = False
    measurement_names = detect_measurement_names(stats_file)
    if enable_response_surfaces and measurement_names:
        print(f"[4/6] Running {mode} response surface analysis...")

        cmd = _response_surfaces_cmd(analysis_dir, mode, stats_file, measurement_names)

        # Response surfaces are optional - don't fail if they can't be generated
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✓ {mode.capitalize()} response surfaces complete\n")
            response_surfaces_generated = True
        else:
            print("⚠️  Response surface analysis skipped (may not have all measurements)\n")
    elif enable_response_surfaces and not measurement_names:
        print(f"⏭️  Skipping response surface analysis ({stats_file.name} has no recognized measurement columns)\n")
    else:
        print("⏭️  Skipping response surface analysis (disabled)\n")

    # Step 5: Generate optimization report (if enabled and response surfaces generated)
    optimization_dir = None
    if enable_optimization_report and response_surfaces_generated:
        print(f"[5/6] Generating {mode} optimization report...")

        optimization_dir = analysis_dir / "optimization"

        cmd = _optimization_report_cmd(analysis_dir, mode, measurement_names)

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✓ {mode.capitalize()} optimization report complete\n")
        else:
            print(f"⚠️  Optimization report failed (skipping): {result.stderr[:200]}\n")
            optimization_dir = None
    elif enable_optimization_report and not response_surfaces_generated:
        print("⏭️  Skipping optimization report (requires response surfaces)\n")
    else:
        print("⏭️  Skipping optimization report (disabled)\n")

    # Step 6: Generate v14 recommendations (only for absolute mode)
    if enable_v14_recommendations and mode == "absolute" and optimization_dir and optimization_dir.exists():
        print("[6/6] Generating v14 design recommendations...")

        recommendations_dir = output_base / "recommendations"

        cmd = [
            "python", "scripts/recommend_v14_design.py",
            str(optimization_dir),
            "--mode", mode,
            "--output-dir", str(recommendations_dir)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print("✓ v14 recommendations generated\n")
            print(f"  📄 YAML: {recommendations_dir}/recommendations_v14.yaml")
        else:
            print(f"⚠️  v14 recommendations failed: {result.stderr[:200]}\n")
    elif enable_v14_recommendations and mode == "relative":
        print("⏭️  Skipping v14 recommendations (only generated for absolute mode)\n")
    elif not optimization_dir or not optimization_dir.exists():
        print("⏭️  Skipping v14 recommendations (requires optimization report)\n")
    else:
        print("⏭️  Skipping v14 recommendations (disabled)\n")

    return analysis_dir, clustering_dir


def print_summary(
    source_data_dir: Path,
    output_base: Path,
    absolute_dirs: tuple[Path, Path],
    relative_dirs: tuple[Path, Path]
):
    """
    Print summary of dual analysis results.

    Args:
        source_data_dir: Input data directory
        output_base: Base output directory
        absolute_dirs: (analysis_dir, clustering_dir) for absolute mode
        relative_dirs: (analysis_dir, clustering_dir) for relative mode
    """
    abs_analysis, abs_cluster = absolute_dirs
    rel_analysis, rel_cluster = relative_dirs

    print("\n" + "="*80)
    print("DUAL ANALYSIS COMPLETE")
    print("="*80)
    print()
    print(f"📁 Source Data: {source_data_dir}")
    print(f"📁 Output Base: {output_base}")
    print()

    print("📊 ABSOLUTE ANALYSIS (Raw OD600):")
    print(f"   Analysis:   {abs_analysis}")
    print(f"   Clustering: {abs_cluster}")
    print()

    print("📊 RELATIVE ANALYSIS (Variation vs Baseline):")
    print(f"   Analysis:   {rel_analysis}")
    print(f"   Clustering: {rel_cluster}")
    print()

    print("Key Outputs:")
    print("  Absolute mode:")
    print(f"    - {abs_analysis}/processed_data_absolute.tsv")
    print(f"    - {abs_analysis}/replicate_statistics_absolute.tsv")
    print(f"    - {abs_cluster}/clustered_heatmap_growth.pdf")

    # Check for optimization outputs
    opt_dir = abs_analysis / "optimization"
    if opt_dir.exists():
        print(f"    - {opt_dir}/OPTIMIZATION_REPORT_absolute.md")
        print(f"    - {opt_dir}/sensitivity_tornado_absolute.pdf")

    # Check for recommendations
    rec_dir = output_base / "recommendations"
    if rec_dir.exists() and (rec_dir / "recommendations_v14.yaml").exists():
        print(f"    - {rec_dir}/recommendations_v14.yaml")

    print()
    print("  Relative mode:")
    print(f"    - {rel_analysis}/processed_data_relative.tsv")
    print(f"    - {rel_analysis}/replicate_statistics_relative.tsv")
    print(f"    - {rel_cluster}/clustered_heatmap_growth.pdf")

    # Check for optimization outputs
    opt_dir_rel = rel_analysis / "optimization"
    if opt_dir_rel.exists():
        print(f"    - {opt_dir_rel}/OPTIMIZATION_REPORT_relative.md")

    print()

    print("Next Steps:")
    print("  1. Review absolute analysis to identify highest-performing conditions")
    print("  2. Review relative analysis to identify best improvements over baseline")
    print("  3. Compare clustering results between modes")
    if opt_dir.exists():
        print("  4. Review optimization reports for Pareto frontier and sensitivity analysis")
    if rec_dir.exists() and (rec_dir / "recommendations_v14.yaml").exists():
        print("  5. Use v14 recommendations for next experimental design iteration")
    print()


def main():
    """Main entry point for dual analysis pipeline."""
    parser = argparse.ArgumentParser(
        description="Run dual experimental analysis pipeline (absolute + relative)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run dual analysis on v10 experimental data
  python scripts/run_dual_analysis.py \\
      data/experimental/plate_designs_v10_maxprooptblock_long__results

  # Specify custom output directory
  python scripts/run_dual_analysis.py \\
      data/experimental/plate_designs_v10_maxprooptblock_long__results \\
      --output-base outputs/v10_dual/

  # Override source data ID
  python scripts/run_dual_analysis.py \\
      data/experimental/plate_designs_v10_maxprooptblock_long__results \\
      --source-data-id plate_designs_v10_custom
        """
    )

    parser.add_argument(
        "source_data_dir",
        type=str,
        help="Directory containing experimental plate data (plate1.tsv, plate2.tsv, plate3.tsv)"
    )

    parser.add_argument(
        "--output-base",
        type=str,
        default="outputs/",
        help="Base output directory (default: outputs/)"
    )

    parser.add_argument(
        "--source-data-id",
        type=str,
        default=None,
        help="Source data identifier for output file prefixing (auto-detected if not provided)"
    )

    parser.add_argument(
        "--checksum-manifest", type=Path, default=None,
        help="Central checksum destination passed to both analysis modes"
    )

    parser.add_argument(
        "--skip-absolute",
        action="store_true",
        help="Skip absolute analysis (only run relative)"
    )

    parser.add_argument(
        "--skip-relative",
        action="store_true",
        help="Skip relative analysis (only run absolute)"
    )

    parser.add_argument(
        "--enable-response-surfaces",
        action="store_true",
        default=True,
        help="Enable response surface analysis (default: True)"
    )

    parser.add_argument(
        "--disable-response-surfaces",
        action="store_true",
        help="Disable response surface analysis"
    )

    parser.add_argument(
        "--enable-optimization-report",
        action="store_true",
        default=True,
        help="Enable optimization report generation (default: True)"
    )

    parser.add_argument(
        "--disable-optimization-report",
        action="store_true",
        help="Disable optimization report generation"
    )

    parser.add_argument(
        "--enable-v14-recommendations",
        action="store_true",
        default=True,
        help="Enable v14 design recommendations (default: True, absolute mode only)"
    )

    parser.add_argument(
        "--disable-v14-recommendations",
        action="store_true",
        help="Disable v14 design recommendations"
    )

    parser.add_argument(
        "--enable-euclidean-distance",
        action="store_true",
        default=False,
        help="Enable Euclidean distance exploratory analysis"
    )

    args = parser.parse_args()

    # Validate inputs
    source_data_dir = Path(args.source_data_dir)
    if not source_data_dir.exists():
        print(f"❌ Error: Source data directory not found: {source_data_dir}")
        sys.exit(1)

    output_base = Path(args.output_base)

    # Auto-detect source_data_id if not provided
    source_data_id = args.source_data_id
    if source_data_id is None:
        source_data_id = source_data_dir.name

    # Print header
    print("="*80)
    print("DUAL EXPERIMENTAL ANALYSIS PIPELINE")
    print("="*80)
    print()
    print(f"🔬 Source Data: {source_data_dir}")
    print(f"🏷️  Source ID:   {source_data_id}")
    print(f"📁 Output Base: {output_base}")
    print()

    if args.skip_absolute and args.skip_relative:
        print("❌ Error: Cannot skip both absolute and relative analyses")
        sys.exit(1)

    # Determine feature flags
    enable_response_surfaces = not args.disable_response_surfaces
    enable_optimization_report = not args.disable_optimization_report
    enable_v14_recommendations = not args.disable_v14_recommendations
    enable_euclidean_distance = args.enable_euclidean_distance

    # Run absolute analysis
    if not args.skip_absolute:
        abs_dirs = run_analysis_mode(
            source_data_dir, output_base, "absolute", source_data_id,
            enable_response_surfaces=enable_response_surfaces,
            enable_optimization_report=enable_optimization_report,
            enable_v14_recommendations=enable_v14_recommendations,
            enable_euclidean_distance=enable_euclidean_distance,
            checksum_manifest=args.checksum_manifest,
        )
    else:
        print("\n⏭️  Skipping absolute analysis\n")
        abs_dirs = (None, None)

    # Run relative analysis
    if not args.skip_relative:
        rel_dirs = run_analysis_mode(
            source_data_dir, output_base, "relative", source_data_id,
            enable_response_surfaces=enable_response_surfaces,
            enable_optimization_report=enable_optimization_report,
            enable_v14_recommendations=enable_v14_recommendations,
            enable_euclidean_distance=enable_euclidean_distance,
            checksum_manifest=args.checksum_manifest,
        )
    else:
        print("\n⏭️  Skipping relative analysis\n")
        rel_dirs = (None, None)

    # Validate outputs
    if abs_dirs[0] or rel_dirs[0]:
        print("\n" + "="*80)
        print("Validating Outputs")
        print("="*80 + "\n")

        from microgrowagents.validation import validate_dual_analysis_outputs

        validation_results = validate_dual_analysis_outputs(output_base, source_data_id)

        all_valid = all(r.valid for r in validation_results.values())
        if all_valid:
            print(f"✓ All {len(validation_results)} output directories validated successfully\n")
        else:
            print("⚠️  Some output directories have validation issues:\n")
            for key, result in validation_results.items():
                if not result.valid:
                    print(f"  {key}: Missing {len(result.missing_files)} files")
            print()

    # Print summary
    if abs_dirs[0] and rel_dirs[0]:
        print_summary(source_data_dir, output_base, abs_dirs, rel_dirs)
    else:
        print("\n" + "="*80)
        print("ANALYSIS COMPLETE")
        print("="*80)
        print()
        if abs_dirs[0]:
            print(f"📊 Absolute Analysis: {abs_dirs[0]}")
        if rel_dirs[0]:
            print(f"📊 Relative Analysis: {rel_dirs[0]}")
        print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
