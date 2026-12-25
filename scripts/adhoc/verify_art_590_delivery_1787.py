#!/usr/bin/env python3
"""Check the delivered 590 nm ART run against this repository's own data (#1787).

Purpose: before any 590 nm ART number is recorded here, verify the two delivered files the
    release would keep (the cross-validated metrics and the training table):
    1. the training table's six factor columns equal the 740 nm training table's, row for
       row, and its wells are the 740 nm table's minus one excluded design;
    2. each well's AUC_590 equals a recalculation from this repository's own raw plate
       reads (deposit members), not from the delivered curves file; and the delivered
       well-to-design mapping that names the wells equals this repository's own
       well-assignment workbook (a deposit member too);
    3. the MAE, MSE and R2 the delivered metrics file states for each of its 16 models
       equal a recalculation from its prediction arrays and the training values.
Inputs (read-only): --delivery, the extracted archive (untrusted: only CSV text is parsed;
    no pickle is loaded and no delivered script is run); --data-root, the checkout that
    holds the Round-2 raw reads; the tracked 740 nm training table.
Output: one JSON document on stdout. Counts, maxima and identifiers only.
Serves: #1787. Date: 2026-11-24.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from microgrowagents.analysis.prediction_error_summary import point_metrics  # noqa: E402

TRAINING_740 = "provenance/prediction_error_supplement/inputs/art_training_740.csv"
RAW_DIR = "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results"
FACTORS = ("Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
WINDOW_HOURS = 48.0
WORKBOOK = "well_assignment.xlsx"


def workbook_mapping(path: Path) -> dict[tuple[str, str], str]:
    """{(plate label, well): design} from the repository's well-assignment workbook."""
    import openpyxl

    sheet = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(sheet.iter_rows(values_only=True))
    if tuple(rows[0][:4]) != ("Plate", "Well", "Condition_ID", "Replicate"):
        raise ValueError(f"unexpected workbook header: {rows[0][:4]}")
    return {(f"SN1_{int(plate)}c", f"{well[0]}{int(well[1:]):02d}"): str(design)
            for plate, well, design, _ in (row[:4] for row in rows[1:]) if plate is not None}


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


last_read_hours: list[float] = []


def raw_auc(raw_dir: Path, wavelength: str) -> dict[tuple[str, str], float]:
    """{(plate label, well): net AUC over the window} from the raw-read files."""
    found: dict[tuple[str, str], float] = {}
    last_read_hours.clear()
    for path in sorted(raw_dir.glob("*RawReads.csv")):
        label = "_".join(path.name.split("_")[3:5])  # e.g. SN1_1c
        reads = [r for r in rows(path) if r["Wavelength"] == wavelength]
        times = [datetime.fromisoformat(r["Read At"].replace("Z", "+00:00")) for r in reads]
        order = sorted(range(len(times)), key=times.__getitem__)
        hours = np.array([(times[i] - times[order[0]]).total_seconds() / 3600 for i in order])
        keep = hours <= WINDOW_HOURS + 1e-9
        last_read_hours.append(float(hours[-1]))
        wells = [key for key in reads[0] if len(key) == 3 and key[0] in "ABCDEFGH"]
        for well in wells:
            values = np.array([float(reads[i][well]) for i in order])
            net = values - values[0]
            found[(label, well)] = float(np.trapezoid(net[keep], hours[keep]))
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--delivery", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=REPO)
    args = parser.parse_args()

    train590 = rows(args.delivery / "training/art_training_590.csv")
    train740 = rows(REPO / TRAINING_740)
    excluded = rows(args.delivery / "training/excluded_wells.csv")
    features = [r for r in rows(args.delivery / "input/replicate_features.csv")
                if r["wavelength"] == "590"]

    # 1. factors and coverage against the 740 nm table
    by_name_740 = {r["Line Name"]: r for r in train740}
    names_590 = [r["Line Name"] for r in train590]
    factor_differences = sum(
        1 for r in train590 for f in FACTORS
        if r["Line Name"] not in by_name_740 or float(r[f]) != float(by_name_740[r["Line Name"]][f]))
    absent = sorted(set(by_name_740) - set(names_590))
    designs = Counter(name.rsplit("-r", 1)[0] for name in names_590)

    # 2. well mapping as the delivered build script states it: sort by condition, plate,
    #    well; number the replicates within a condition
    ordered = sorted(features, key=lambda r: (r["condition"], r["plate"], r["well"]))
    seen: dict[str, int] = defaultdict(int)
    well_of: dict[str, tuple[str, str]] = {}
    for r in ordered:
        seen[r["condition"]] += 1
        well_of[f"{r['condition']}-r{seen[r['condition']]}"] = (r["plate"], r["well"])
    recalculated = raw_auc(args.data_root / RAW_DIR, "590")
    own_mapping = workbook_mapping(args.data_root / RAW_DIR / WORKBOOK)
    mapping_differences = sum(
        1 for r in features if own_mapping.get((r["plate"], r["well"])) != r["condition"])
    differences = [abs(float(r["AUC_590"]) - recalculated[well_of[r["Line Name"]]])
                   for r in train590]
    excluded_differences = [abs(float(r["AUC_590"]) - recalculated[(r["plate"], r["well"])])
                            for r in excluded]

    # 3. the stated metrics against the prediction arrays
    y = np.array([float(r["AUC_590"]) for r in train590])
    metrics = rows(args.delivery / "results/dbtl3_590/art_output/cv_metric_AUC_590.csv")
    worst = {"MAE": 0.0, "MSE": 0.0, "$R^2$": 0.0}
    lengths = set()
    ensemble = {}
    for row in metrics:
        text = row["Predictions"].strip()
        if not (text.startswith("[") and text.endswith("]")):
            raise ValueError(f"malformed prediction array: {row['Name']}")
        prediction = np.array([float(value) for value in text[1:-1].split()])
        lengths.add(len(prediction))
        if len(prediction) != len(y):
            raise ValueError(f"{row['Name']}: {len(prediction)} predictions for {len(y)} rows")
        computed = point_metrics(y, prediction)
        for value, field in ((computed["mae"], "MAE"), (computed["rmse"] ** 2, "MSE"),
                             (computed["r2"], "$R^2$")):
            worst[field] = max(worst[field], abs(float(value) - float(row[field])))
        if row["Name"] == "Ensemble Model (L1)":
            ensemble = {"r2": round(float(computed["r2"]), 6),
                        "rmse": round(float(computed["rmse"]), 6),
                        "mae": round(float(computed["mae"]), 6)}
            groups = [name.rsplit("-r", 1)[0] for name in names_590]
            spread = defaultdict(set)
            for group, value in zip(groups, prediction):
                spread[group].add(round(float(value), 10))
            ensemble["designs_whose_replicates_share_one_prediction"] = sum(
                1 for values in spread.values() if len(values) == 1)
            ensemble["designs"] = len(spread)

    print(json.dumps({
        "training_table": {
            "rows": len(train590), "designs": len(designs),
            "replicates_per_design": dict(sorted(Counter(designs.values()).items())),
            "factor_values_that_differ_from_the_740_table": factor_differences,
            "rows_of_the_740_table_absent_here": absent,
            "excluded_wells_file": sorted(r["Line Name"] for r in excluded),
        },
        "auc_recalculated_from_our_raw_reads": {
            "window_hours": WINDOW_HOURS, "last_read_hours": sorted(set(round(h, 2) for h in last_read_hours)),
            "window_cuts_any_read": any(h > WINDOW_HOURS for h in last_read_hours),
            "delivered_well_mapping_rows": len(features),
            "rows_that_differ_from_our_well_assignment_workbook": mapping_differences,
            "wells_compared": len(differences),
            "max_absolute_difference": max(differences),
            "excluded_wells_max_absolute_difference": max(excluded_differences),
            "wells_in_raw_reads": len(recalculated),
        },
        "stated_metrics_against_prediction_arrays": {
            "models": len(metrics), "prediction_lengths": sorted(lengths),
            "max_absolute_difference": worst, "ensemble_recomputed": ensemble,
        },
    }, indent=2))
    failures = []
    if factor_differences or absent != sorted(r["Line Name"] for r in excluded):
        failures.append("the training table is not the 740 nm table minus the excluded wells")
    if mapping_differences:
        failures.append("the delivered well mapping differs from the well-assignment workbook")
    if max(differences) > 1e-9 or max(excluded_differences) > 1e-9:
        failures.append("AUC_590 differs from the recalculation")
    if max(worst.values()) > 1e-8:
        failures.append("a stated metric differs from its prediction array")
    for failure in failures:
        print(f"FAILED: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
