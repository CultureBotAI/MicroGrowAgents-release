#!/usr/bin/env python3
"""Compare the 590 nm ART training table's factors with the 590 nm condition table (#1805).

Purpose: measure what the factor check of ``scripts/summarize_art_590_prediction_errors.py``
    relies on, before that check takes the condition table as its reference: which
    conditions each table has, how many wells each condition has, which factor columns are
    equal as written, and the unit scale and largest relative deviation of the others.
Inputs (tracked, read-only):
    provenance/art_590_prediction_errors/inputs/art_training_590.csv
    provenance/prediction_error_supplement/inputs/surface_raw_conditions_590.tsv
Output: one JSON document on stdout. Counts, ratios and condition names only.
Serves: #1805. Date: 2026-11-25.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TRAINING = REPO / "provenance/art_590_prediction_errors/inputs/art_training_590.csv"
CONDITIONS = REPO / "provenance/prediction_error_supplement/inputs/surface_raw_conditions_590.tsv"
FACTORS = ("Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ")


def main() -> int:
    with TRAINING.open(newline="") as handle:
        wells = list(csv.DictReader(handle))
    with CONDITIONS.open(newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    table = {row["condition"]: row for row in rows}
    design = [row["Line Name"].rsplit("-r", 1)[0] for row in wells]
    replicate = [row["Line Name"].rsplit("-r", 1)[1] for row in wells]
    sizes = Counter(design)
    numbered = {name: sorted(int(r) for d, r in zip(design, replicate) if d == name)
                for name in sizes}
    per_factor: dict[str, dict[str, float | int]] = {}
    for factor in FACTORS:
        ratios = [float(table[d][factor]) / float(row[factor])
                  for d, row in zip(design, wells) if float(row[factor]) != 0.0]
        zero_pairs = sum(1 for d, row in zip(design, wells)
                         if float(row[factor]) == 0.0 and float(table[d][factor]) == 0.0)
        equal = sum(1 for d, row in zip(design, wells)
                    if float(row[factor]) == float(table[d][factor]))
        scale = round(sum(ratios) / len(ratios))
        deviation = max(abs(float(row[factor]) * scale - float(table[d][factor]))
                        / abs(float(table[d][factor]))
                        for d, row in zip(design, wells) if float(table[d][factor]) != 0.0)
        per_factor[factor] = {
            "wells_equal_as_written": equal, "wells_both_zero": zero_pairs,
            "smallest_ratio_table_over_art": min(ratios),
            "largest_ratio_table_over_art": max(ratios),
            "nearest_whole_scale": scale,
            "largest_relative_deviation_at_that_scale": deviation,
        }
    print(json.dumps({
        "wells_in_the_art_table": len(wells),
        "conditions_in_the_art_table": len(sizes),
        "rows_in_the_condition_table": len(rows),
        "conditions_in_the_condition_table": len(table),
        "art_conditions_absent_from_the_condition_table": sorted(set(sizes) - set(table)),
        "conditions_of_the_table_absent_from_art": sorted(set(table) - set(sizes)),
        "conditions_whose_well_count_differs_from_n_wells": sorted(
            name for name, size in sizes.items() if size != int(table[name]["n_wells"])),
        "conditions_whose_replicates_are_not_numbered_from_one": sorted(
            name for name, numbers in numbered.items()
            if numbers != list(range(1, len(numbers) + 1))),
        "distinct_well_counts": sorted(set(sizes.values())),
        "factors": per_factor,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
