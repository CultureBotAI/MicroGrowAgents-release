#!/usr/bin/env python3
"""Describe what row B of the round-1 workbook holds, and how its Nd values relate to Abs660.

Purpose: on 2026-12-10 the operator answered the question of where round 1's Nd line came
    from by saying that row B holds Nd calibration standards and that these make the
    calibration curve. This script reports what the delivered round-1 workbook shows on
    both points:
    - which conditions the wells of row B carry, per plate, and whether any well, condition
      or column of the workbook is named as a standard or a calibration;
    - for each pair of an Abs660 column and its Nd column, how many rows lie on the line
      Nd_uM = (Abs660 - 0.0857) / 0.01, the largest departure from it, and the slope and
      intercept of a least-squares fit;
    - how many Nd cells hold the line itself as a spreadsheet formula, and which column
      each formula reads.
    Column names are matched after stripping surrounding spaces, because one of them ends
    in a space in the delivered file.
Input:  --workbook FILE   the round-1 workbook (every sheet is read; a sheet is described
        when it has the columns Condition_ID, Well and plate).
Output: JSON on stdout. Nothing is written.
Serves: the record of the operator's answers of 2026-12-10 (#2030, #1533).
Date:   2026-12-10
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

LINE_INTERCEPT = 0.0857
LINE_SLOPE = 0.01
ON_LINE_TOLERANCE_UM = 1e-6
STANDARD_NAME = re.compile(r"(?i)(?<![a-z])std(?![a-z])|standard|calib|curve|blank")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--workbook", type=Path, required=True)
    return parser.parse_args(argv)


def condition_kind(condition_id: str) -> str:
    """Sort a condition identifier into design, control or other."""
    if condition_id.startswith("MPOB"):
        return "design"
    if condition_id.startswith("ctrl"):
        return "control"
    return "other"


def row_b(sheet: pd.DataFrame) -> dict[str, object]:
    """Count the kinds of condition in row B of each plate."""
    wells = sheet[sheet["Well"].astype(str).str.match(r"^B\d+$")]
    per_plate: dict[str, dict[str, int]] = {}
    for plate, group in wells.groupby("plate"):
        kinds = Counter(condition_kind(str(c)) for c in group["Condition_ID"])
        per_plate[str(plate)] = dict(sorted(kinds.items()))
    others = sorted(
        {str(c) for c in wells["Condition_ID"].astype(str) if condition_kind(c) == "other"}
    )
    return {"wells": int(len(wells)), "per_plate": per_plate, "other_conditions": others}


def line_pairs(sheet: pd.DataFrame) -> list[dict[str, object]]:
    """Compare every Nd column with the Abs660 column of the same timepoint."""
    names = {str(c).strip(): c for c in sheet.columns}
    pairs: list[dict[str, object]] = []
    for name, column in names.items():
        match = re.fullmatch(r"Nd_uM_(t\d)", name)
        no_cells = re.fullmatch(r"Nd_uM_no_bacteria_Abs660_(t\d)", name)
        if match:
            source = f"Abs660_{match.group(1)}_arsenazo_assay"
        elif no_cells:
            source = f"no_bacteria_Abs660_{no_cells.group(1)}_arsenazo_assay"
        else:
            continue
        if source not in names:
            pairs.append({"nd_column": name, "abs660_column": None})
            continue
        both = sheet[[names[source], column]].apply(pd.to_numeric, errors="coerce").dropna()
        absorbance = both.iloc[:, 0].to_numpy(dtype=float)
        nd = both.iloc[:, 1].to_numpy(dtype=float)
        residual = nd - (absorbance - LINE_INTERCEPT) / LINE_SLOPE
        slope, intercept = np.polyfit(nd, absorbance, 1) if len(nd) > 1 else (None, None)
        pairs.append(
            {
                "nd_column": name,
                "abs660_column": source,
                "rows_with_both": int(len(nd)),
                "rows_on_the_line": int((np.abs(residual) <= ON_LINE_TOLERANCE_UM).sum()),
                "largest_departure_um": float(np.abs(residual).max()) if len(nd) else None,
                "fit_abs660_per_um": None if slope is None else round(float(slope), 8),
                "fit_abs660_at_zero_um": None if intercept is None else round(float(intercept), 8),
            }
        )
    return pairs


LINE_FORMULA = re.compile(r"^=\(\s*([A-Z]+)(\d+)\s*-\s*0\.0857\s*\)\s*/\s*0\.01$")


def nd_formulas(path: Path) -> dict[str, dict[str, object]]:
    """Count, per sheet and Nd column, the cells written as the line's formula.

    A cell counts when it holds `=(<cell>-0.0857)/0.01` and the cell it reads is in the
    same row. The column it reads is reported, so the pairing can be checked by name.
    """
    import openpyxl  # lazy: only this check needs the formulas rather than their values
    from openpyxl.utils import get_column_letter

    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    found: dict[str, dict[str, object]] = {}
    for sheet in book.worksheets:
        rows = sheet.iter_rows(values_only=True)
        header = [str(v).strip() if v is not None else "" for v in next(rows, ())]
        letters = [get_column_letter(i + 1) for i in range(len(header))]
        nd_columns = [name for name in header if name.startswith("Nd_uM")]
        cells = Counter[str]()
        on_line = Counter[str]()
        reads: dict[str, set[str]] = {name: set() for name in nd_columns}
        for row_number, values in enumerate(rows, start=2):
            for name, value in zip(header, values):
                if name not in reads or value is None:
                    continue
                cells[name] += 1
                match = LINE_FORMULA.match(str(value).strip())
                if match and int(match.group(2)) == row_number:
                    on_line[name] += 1
                    reads[name].add(header[letters.index(match.group(1))])
        if nd_columns:
            found[sheet.title] = {
                name: {
                    "cells": cells[name],
                    "line_formula": on_line[name],
                    "reads_columns": sorted(reads[name]),
                }
                for name in nd_columns
            }
    book.close()
    return found


def describe(path: Path) -> dict[str, object]:
    """Describe each sheet of the workbook that has wells and conditions."""
    sheets = pd.read_excel(path, sheet_name=None)
    described: dict[str, object] = {}
    report: dict[str, object] = {
        "workbook": path.name,
        "nd_cells_written_as_the_line_formula": nd_formulas(path),
        "sheets": described,
    }
    for title, sheet in sheets.items():
        columns = [str(c).strip() for c in sheet.columns]
        entry: dict[str, object] = {
            "rows": int(len(sheet)),
            "columns_named_as_standard_or_calibration": [
                c for c in columns if STANDARD_NAME.search(c)
            ],
        }
        if {"Condition_ID", "Well", "plate"} <= set(sheet.columns):
            kinds = Counter(condition_kind(str(c)) for c in sheet["Condition_ID"])
            entry["conditions_by_kind"] = dict(sorted(kinds.items()))
            entry["conditions_named_as_standard"] = sorted(
                {c for c in sheet["Condition_ID"].astype(str) if STANDARD_NAME.search(c)}
            )
            entry["row_b"] = row_b(sheet)
            entry["nd_against_abs660"] = line_pairs(sheet)
        described[str(title)] = entry
    return report


def main(argv: list[str] | None = None) -> int:
    """Print the description as JSON."""
    args = parse_args(argv)
    print(json.dumps(describe(args.workbook), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
