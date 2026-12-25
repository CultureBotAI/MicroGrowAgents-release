"""The round-1 row-B description must report standards, the Nd line and its formulas as they are."""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pytest

from scripts.adhoc import describe_round1_row_b_and_nd_line_20261210 as describe

HEADER = ["Condition_ID", "Well", "plate", "Abs660_t1_arsenazo_assay", "Nd_uM_t1 "]


def _workbook(path: Path, rows: list[list[object]]) -> Path:
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "Sheet2"
    sheet.append(HEADER)
    for row in rows:
        sheet.append(row)
    book.save(path)
    return path


def test_row_b_reports_a_standard_named_condition_and_counts_kinds_per_plate(tmp_path: Path) -> None:
    path = _workbook(
        tmp_path / "w.xlsx",
        [
            ["MPOB_001", "B1", 1, 0.1, 1.43],
            ["ctrl_media_1", "B2", 1, 0.1, 1.43],
            ["Nd_std_2uM", "B3", 2, 0.1057, 2.0],
            ["MPOB_002", "A1", 2, 0.1, 1.43],
        ],
    )

    sheet = describe.describe(path)["sheets"]["Sheet2"]

    assert sheet["row_b"]["per_plate"] == {"1": {"control": 1, "design": 1}, "2": {"other": 1}}
    assert sheet["row_b"]["other_conditions"] == ["Nd_std_2uM"]
    assert sheet["conditions_named_as_standard"] == ["Nd_std_2uM"]


def test_values_off_the_line_are_not_counted_on_it(tmp_path: Path) -> None:
    path = _workbook(
        tmp_path / "w.xlsx",
        [
            ["MPOB_001", "B1", 1, 0.1857, 10.0],
            ["MPOB_002", "B2", 1, 0.0857, 0.0],
            ["MPOB_003", "B3", 1, 0.1857, 9.5],
        ],
    )

    (pair,) = describe.describe(path)["sheets"]["Sheet2"]["nd_against_abs660"]

    assert pair["nd_column"] == "Nd_uM_t1"
    assert pair["abs660_column"] == "Abs660_t1_arsenazo_assay"
    assert pair["rows_with_both"] == 3
    assert pair["rows_on_the_line"] == 2
    assert pair["largest_departure_um"] == pytest.approx(0.5)


def test_formula_cells_count_only_the_line_read_from_their_own_row(tmp_path: Path) -> None:
    path = _workbook(
        tmp_path / "w.xlsx",
        [
            ["MPOB_001", "B1", 1, 0.1857, "=(D2-0.0857)/0.01"],
            ["MPOB_002", "B2", 1, 0.0857, "=(D2-0.0857)/0.01"],
            ["MPOB_003", "B3", 1, 0.1857, "=(D4-0.09)/0.01"],
            ["MPOB_004", "B4", 1, 0.1857, 10.0],
        ],
    )

    formulas = describe.nd_formulas(path)

    assert formulas == {
        "Sheet2": {
            "Nd_uM_t1": {
                "cells": 4,
                "line_formula": 1,
                "reads_columns": ["Abs660_t1_arsenazo_assay"],
            }
        }
    }


def test_main_prints_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _workbook(tmp_path / "w.xlsx", [["MPOB_001", "B1", 1, 0.1857, 10.0]])

    assert describe.main(["--workbook", str(path)]) == 0

    printed = json.loads(capsys.readouterr().out)
    assert printed["workbook"] == "w.xlsx"
    assert printed["sheets"]["Sheet2"]["columns_named_as_standard_or_calibration"] == []
