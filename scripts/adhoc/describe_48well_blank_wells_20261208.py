#!/usr/bin/env python3
"""Describe the eight wells that the 48-well follow-up's cleaning script subtracts as blanks.

Purpose: on 2026-12-08 the operator answered a question on "the eight blank wells", which
    named no plate, with Nd standards for a calibration curve. On this plate the delivered
    cleaning script and its README label wells B1-E1 and B8-E8 "media only, no cells". This
    script reports what the readings themselves show: the level of each of the eight wells,
    the spread between them, their drift over the run, how far the subtracted mean moves
    from its first value and when one well is left out, and the same level figures for the
    wells the plate map calls unused and for the cultured wells. It stops if a listed well
    is not in the export.
Input:  --workbook FILE   the instrument export of the run (sheet "Sheet1": a "Time"
        column, a temperature column, one column per well), read as the delivered
        cleaning script reads it.
Output: JSON on stdout. Nothing is written.
Serves: the record of the operator's answers of 2026-12-08.
Date:   2026-12-08
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

BLANK_WELLS = ["B1", "C1", "D1", "E1", "B8", "C8", "D8", "E8"]
UNUSED_WELLS = [f"{r}{c}" for r in "AF" for c in range(1, 9)] + ["E5", "E6", "E7"]


def levels(frame: pd.DataFrame) -> dict[str, dict[str, float]]:
    """First, last, lowest and highest reading and the mean of each well."""
    return {
        w: {
            "first": round(float(frame[w].iloc[0]), 4),
            "last": round(float(frame[w].iloc[-1]), 4),
            "min": round(float(frame[w].min()), 4),
            "max": round(float(frame[w].max()), 4),
            "mean": round(float(frame[w].mean()), 4),
        }
        for w in frame.columns
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--workbook", type=Path, required=True)
    args = parser.parse_args()
    import openpyxl  # optional dependency, needed only here

    sheet = openpyxl.load_workbook(args.workbook, data_only=True)["Sheet1"]
    header = [c.value for c in sheet[1]]
    rows = list(sheet.iter_rows(min_row=2, values_only=True))
    wells = [h for h in header if h and h != "Time" and not str(h).startswith("T°")]
    od = pd.DataFrame({w: [r[header.index(w)] for r in rows] for w in wells}, dtype=float)
    missing = [w for w in BLANK_WELLS + UNUSED_WELLS if w not in od]
    if missing:
        raise ValueError(f"wells not in the export: {', '.join(missing)}")
    blank = od[BLANK_WELLS]
    unused = od[UNUSED_WELLS]
    cultured = od[[w for w in wells if w not in BLANK_WELLS and w not in UNUSED_WELLS]]
    mean_all = blank.mean(axis=1)
    spread = blank.max(axis=1) - blank.min(axis=1)
    print(json.dumps({
        "reads": int(len(od)),
        "well_columns_in_the_export": len(wells),
        "blank_wells": levels(blank),
        "spread_between_the_blank_wells": {
            "median": round(float(spread.median()), 4),
            "largest": round(float(spread.max()), 4),
        },
        "subtracted_mean": {
            "first": round(float(mean_all.iloc[0]), 4),
            "last": round(float(mean_all.iloc[-1]), 4),
            "min": round(float(mean_all.min()), 4),
            "max": round(float(mean_all.max()), 4),
            "largest_difference_from_its_first_value": round(
                float((mean_all - mean_all.iloc[0]).abs().max()), 4
            ),
        },
        "largest_change_of_the_subtracted_mean_with_one_well_left_out": {
            w: round(float((blank.drop(columns=w).mean(axis=1) - mean_all).abs().max()), 4)
            for w in blank.columns
        },
        "unused_wells": {
            "in_the_export": list(unused.columns),
            "mean_of_well_means": round(float(unused.mean().mean()), 4),
            "lowest_well_mean": round(float(unused.mean().min()), 4),
            "highest_well_mean": round(float(unused.mean().max()), 4),
        },
        "cultured_wells": {
            "count": int(cultured.shape[1]),
            "median_first_reading": round(float(cultured.iloc[0].median()), 4),
            "lowest_first_reading": round(float(cultured.iloc[0].min()), 4),
            "highest_reading": round(float(cultured.max().max()), 4),
        },
    }, indent=1))


if __name__ == "__main__":
    main()
