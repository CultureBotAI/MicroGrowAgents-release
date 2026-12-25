"""
Compare plate files with pipetting protocol to identify differences.

Generates a comprehensive report of discrepancies between:
- plate1/2/3.tsv (OD600 measurement files — AUTHORITATIVE for factor levels)
- pipetting_protocol_v10.tsv (a generated suggestion that never reached the
  bench, with Methanol and Succinate transposed — superseded;
  see gap:r1_factor_identity_unresolved, CLOSED, and README_FACTOR_IDENTITY.md)

Usage:
    uv run python scripts/compare_plate_vs_protocol.py data/experimental/v1/
"""

import argparse
import sys
from pathlib import Path

import pandas as pd


def normalize_well(well: str) -> str:
    """
    Normalize well format to A01, B05, etc.

    Parameters
    ----------
    well : str
        Well position (e.g., "A1", "A01", "B5")

    Returns
    -------
    str
        Normalized well position (e.g., "A01", "B05")

    Examples
    --------
    >>> normalize_well("A1")
    'A01'
    >>> normalize_well("B12")
    'B12'
    >>> normalize_well("A01")
    'A01'
    """
    row = well[0]
    col = int(well[1:])
    return f"{row}{col:02d}"


def compare_plate_to_protocol(
    plate_file: Path,
    protocol_file: Path,
    plate_name: str,
    output_dir: Path,
) -> dict:
    """
    Compare a single plate file with the pipetting protocol.

    Parameters
    ----------
    plate_file : Path
        Path to plate TSV file
    protocol_file : Path
        Path to pipetting protocol TSV file
    plate_name : str
        Plate identifier (e.g., "Plate_1")
    output_dir : Path
        Directory for output report

    Returns
    -------
    dict
        Summary statistics of comparison
    """
    # Load data
    plate = pd.read_csv(plate_file, sep="\t")
    protocol = pd.read_csv(protocol_file, sep="\t")

    # Normalize well formats
    plate["Well_norm"] = plate["Well"].apply(normalize_well)
    protocol["Well_norm"] = protocol["Well"].apply(normalize_well)

    # Filter protocol to this plate
    protocol_plate = protocol[protocol["Plate"] == plate_name].copy()

    print(f"\n{'='*80}")
    print(f"Comparing {plate_file.name} vs {protocol_file.name} ({plate_name})")
    print(f"{'='*80}\n")

    # Basic stats
    print(f"Plate file rows: {len(plate)}")
    print(f"Protocol rows for {plate_name}: {len(protocol_plate)}")
    print()

    # Merge on normalized well
    merged = plate.merge(
        protocol_plate,
        on="Well_norm",
        how="outer",
        suffixes=("_plate", "_protocol"),
        indicator=True,
    )

    # Check well coverage
    both = merged[merged["_merge"] == "both"]
    plate_only = merged[merged["_merge"] == "left_only"]
    protocol_only = merged[merged["_merge"] == "right_only"]

    print("Well Position Comparison:")
    print(f"  ✓ Matched wells: {len(both)}")
    print(f"  ⚠ Only in plate file: {len(plate_only)}")
    print(f"  ⚠ Only in protocol: {len(protocol_only)}")
    print()

    if len(both) == 0:
        print("❌ ERROR: No wells matched! Cannot compare data.")
        return {}

    # Compare fields for matched wells
    results = {
        "plate_file": plate_file.name,
        "plate_name": plate_name,
        "total_wells": len(both),
        "condition_matches": 0,
        "replicate_matches": 0,
        "concentration_matches": {},
    }

    # Compare Condition_ID
    condition_match = (
        both["Condition_ID_plate"] == both["Condition_ID_protocol"]
    ).sum()
    results["condition_matches"] = condition_match
    print("Condition_ID Comparison:")
    print(f"  Matches: {condition_match}/{len(both)} ({condition_match/len(both)*100:.1f}%)")
    print(
        f"  Mismatches: {len(both) - condition_match}/{len(both)} ({(len(both) - condition_match)/len(both)*100:.1f}%)"
    )
    print()

    # Compare Replicate
    replicate_match = (both["Replicate_plate"] == both["Replicate_protocol"]).sum()
    results["replicate_matches"] = replicate_match
    print("Replicate Comparison:")
    print(f"  Matches: {replicate_match}/{len(both)} ({replicate_match/len(both)*100:.1f}%)")
    print(
        f"  Mismatches: {len(both) - replicate_match}/{len(both)} ({(len(both) - replicate_match)/len(both)*100:.1f}%)"
    )
    print()

    # Compare concentrations
    print("Concentration Comparisons:")

    concentration_cols = {
        "Total_Phosphate_mM": "Total_Phosphate_mM",
        "(NH4)2SO4_mM": "(NH4)2SO4_mM",
        "Succinate_mM": "Succinate_mM",
        "Methanol_mM": "Methanol_mM",
    }

    for col_plate, col_protocol in concentration_cols.items():
        if col_plate in both.columns and col_protocol in both.columns:
            # Check for exact matches
            exact_match = (both[col_plate] == both[col_protocol]).sum()

            # Check for close matches (within 0.01%)
            close_match = (
                (both[col_plate] - both[col_protocol]).abs() / both[col_protocol]
                < 0.0001
            ).sum()

            results["concentration_matches"][col_plate] = exact_match

            print(f"  {col_plate}:")
            print(f"    Exact matches: {exact_match}/{len(both)} ({exact_match/len(both)*100:.1f}%)")
            print(f"    Close matches (±0.01%): {close_match}/{len(both)} ({close_match/len(both)*100:.1f}%)")

    print()

    # Generate detailed mismatch report
    mismatch_file = output_dir / f"{plate_file.stem}_vs_protocol_mismatches.tsv"

    mismatches = both[
        (both["Condition_ID_plate"] != both["Condition_ID_protocol"])
        | (both["Replicate_plate"] != both["Replicate_protocol"])
    ].copy()

    if len(mismatches) > 0:
        # Select key columns for report
        report_cols = [
            "Well_norm",
            "Condition_ID_plate",
            "Condition_ID_protocol",
            "Replicate_plate",
            "Replicate_protocol",
            "Total_Phosphate_mM_plate",
            "Total_Phosphate_mM_protocol",
            "(NH4)2SO4_mM_plate",
            "(NH4)2SO4_mM_protocol",
            "Methanol_mM_plate",
            "Methanol_mM_protocol",
        ]

        # Only include columns that exist
        report_cols = [c for c in report_cols if c in mismatches.columns]

        mismatches[report_cols].to_csv(mismatch_file, sep="\t", index=False)
        print(f"Detailed mismatch report: {mismatch_file}")
        print(f"  {len(mismatches)} rows with mismatches")
        print()

    return results


def generate_summary_report(all_results: list, output_file: Path):
    """
    Generate summary report across all plates.

    Parameters
    ----------
    all_results : list
        List of comparison results for each plate
    output_file : Path
        Path to output summary file
    """
    with open(output_file, "w") as f:
        f.write("# Plate Files vs Pipetting Protocol Comparison Report\n\n")
        f.write(f"**Generated:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("---\n\n")

        f.write("## Summary Statistics\n\n")
        f.write("| Plate File | Plate ID | Wells | Condition Match | Replicate Match |\n")
        f.write("|------------|----------|-------|-----------------|------------------|\n")

        for result in all_results:
            if result:
                cond_pct = (
                    result["condition_matches"] / result["total_wells"] * 100
                    if result["total_wells"] > 0
                    else 0
                )
                rep_pct = (
                    result["replicate_matches"] / result["total_wells"] * 100
                    if result["total_wells"] > 0
                    else 0
                )

                f.write(
                    f"| {result['plate_file']} | {result['plate_name']} | "
                    f"{result['total_wells']} | "
                    f"{result['condition_matches']}/{result['total_wells']} ({cond_pct:.1f}%) | "
                    f"{result['replicate_matches']}/{result['total_wells']} ({rep_pct:.1f}%) |\n"
                )

        f.write("\n---\n\n")

        f.write("## Interpretation\n\n")

        # Calculate totals
        total_wells = sum(r.get("total_wells", 0) for r in all_results if r)
        total_cond_match = sum(r.get("condition_matches", 0) for r in all_results if r)
        total_rep_match = sum(r.get("replicate_matches", 0) for r in all_results if r)

        if total_wells > 0:
            cond_match_pct = total_cond_match / total_wells * 100
            rep_match_pct = total_rep_match / total_wells * 100

            if cond_match_pct < 10:
                f.write(
                    f"❌ **CRITICAL:** Only {cond_match_pct:.1f}% of Condition_IDs match. "
                    f"The plate files appear to have a different experimental layout than "
                    f"the pipetting protocol.\n\n"
                )
            elif cond_match_pct < 50:
                f.write(
                    f"⚠️ **WARNING:** Only {cond_match_pct:.1f}% of Condition_IDs match. "
                    f"Significant discrepancies exist between plate files and protocol.\n\n"
                )
            else:
                f.write(
                    f"✓ **OK:** {cond_match_pct:.1f}% of Condition_IDs match.\n\n"
                )

            if rep_match_pct < 50:
                f.write(
                    f"⚠️ **WARNING:** Only {rep_match_pct:.1f}% of Replicates match.\n\n"
                )

        f.write("### Recommended Action\n\n")
        f.write(
            "The **plate files are authoritative** for round-1 factor levels "
            "(`gap:r1_factor_identity_unresolved`, CLOSED):\n\n"
        )
        f.write(
            "- **plate1/2/3.tsv**: authoritative — use for OD600 measurements, their "
            "metadata, AND factor levels\n"
        )
        f.write(
            "- **pipetting_protocol_v10.tsv**: a generated suggestion that never reached "
            "the bench, with Methanol and Succinate transposed; do not take factor "
            "levels from it\n\n"
        )
        f.write(
            "**Note on what THIS report's tables show (#374):** the low per-well "
            "match rates above are driven by a PLATE-ALLOCATION difference, not by "
            "the transposition — the plate files block 24 conditions x 4 replicates "
            "per plate while the protocol spreads all 70 rows (69 designed + "
            "ctrl_media) across every plate, so a join on well position mismatches "
            "almost everywhere regardless of column naming. That layout difference "
            "is real and remains unexplained; the CRITICAL interpretation above is "
            "the accurate reading of these tables. The Methanol/Succinate "
            "TRANSPOSITION is a separate, settled finding measured in the "
            "Condition_ID frame (protocol `Succinate_mM` = plate `Methanol_mM` for "
            "all 70 rows; `Methanol_mM`, 0 of 70), which this well-position join "
            "does not exhibit. Resolution of record: `README_FACTOR_IDENTITY.md` "
            "beside the plate files.\n\n"
        )

    print(f"\n{'='*80}")
    print(f"Summary report: {output_file}")
    print(f"{'='*80}\n")


def main():
    """Command-line interface for comparing plate files with protocol."""
    parser = argparse.ArgumentParser(
        description="Compare plate files with pipetting protocol",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "data_dir",
        help="Directory containing TSV files (e.g., data/experimental/v1/)",
    )

    args = parser.parse_args()

    data_dir = Path(args.data_dir)

    if not data_dir.exists():
        print(f"Error: Directory not found: {data_dir}", file=sys.stderr)
        return 1

    # Find files
    protocol_file = data_dir / "pipetting_protocol_v10.tsv"
    plate_files = {
        "plate1.tsv": "Plate_1",
        "plate2.tsv": "Plate_2",
        "plate3.tsv": "Plate_3",
    }

    if not protocol_file.exists():
        print(f"Error: Protocol file not found: {protocol_file}", file=sys.stderr)
        return 1

    # Compare each plate
    all_results = []

    for plate_file_name, plate_id in plate_files.items():
        plate_file = data_dir / plate_file_name

        if not plate_file.exists():
            print(f"Warning: {plate_file_name} not found, skipping")
            continue

        result = compare_plate_to_protocol(
            plate_file=plate_file,
            protocol_file=protocol_file,
            plate_name=plate_id,
            output_dir=data_dir,
        )

        all_results.append(result)

    # Generate summary report
    summary_file = data_dir / "PLATE_PROTOCOL_COMPARISON_REPORT.md"
    generate_summary_report(all_results, summary_file)

    print("✓ Comparison complete")

    return 0


if __name__ == "__main__":
    sys.exit(main())
