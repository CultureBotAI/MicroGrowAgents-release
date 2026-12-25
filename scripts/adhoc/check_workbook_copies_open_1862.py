#!/usr/bin/env python3
"""Check that a workbook copy opens and holds its original's values (#1862).

Purpose: the first copies of the two Round-1 workbooks (2026-12-01) held a literal `<user>`
inside an XML attribute, so no reader could open them (#1862). This script checks a copy
against its original in the ways a reader opens it:
  - every XML part of the copy parses (standard library);
  - openpyxl opens both, with the same sheet names and the same value in every cell;
  - pandas reads every sheet of both, and the frames are equal;
  - with --libreoffice, LibreOffice converts every sheet of each to CSV, and the CSVs are the
    same bytes (every sheet since #1863; the first sheet before);
  - the copy's saved-folder path, as an XML reader decodes it, holds the placeholder `<user>`.
It prints no cell value, no name and no path with a user name: only file names, counts and
verdicts.

Inputs:  pairs of --original PATH --copy PATH (in that order, repeated); --libreoffice to add
         the LibreOffice check (needs `soffice` on PATH).
Output:  JSON on stdout; exit 1 unless every check passes for every pair. Nothing is written
         beside the inputs: LibreOffice works on copies in a temporary folder.
Serves:  #1862 (the review of #1861, the 2026-12-01 candidate). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

SAVED_FOLDER = re.compile(r"^/(?:Users|home)/<user>/")


def _parts_parse(path: Path) -> dict[str, Any]:
    """How many XML parts the workbook has, and which do not parse."""
    bad, count = [], 0
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if name.endswith((".xml", ".rels")):
                count += 1
                try:
                    ElementTree.fromstring(archive.read(name))  # noqa: S314 - project-held parts
                except ElementTree.ParseError:
                    bad.append(name)
    return {"xml_parts": count, "not_parsing": bad}


def _saved_folder_masked(path: Path) -> bool | None:
    """Whether the saved-folder path holds the placeholder; None if the workbook has none.

    A workbook part that does not parse cannot show it: that is False, not an error.
    """
    with zipfile.ZipFile(path) as archive:
        try:
            root = ElementTree.fromstring(archive.read("xl/workbook.xml"))  # noqa: S314
        except ElementTree.ParseError:
            return False
    urls = [e.attrib.get("url", "") for e in root.iter() if e.tag.endswith("}absPath")]
    if not urls:
        return None
    return all(SAVED_FOLDER.match(url) for url in urls)


def _openpyxl_values(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    import openpyxl

    book = openpyxl.load_workbook(path)
    return {
        name: [tuple(row) for row in book[name].iter_rows(values_only=True)]
        for name in book.sheetnames
    }


def _pandas_frames(path: Path) -> dict[str, Any]:
    import pandas as pd

    return pd.read_excel(path, sheet_name=None, header=None)


#: LibreOffice's CSV filter with every sheet exported, one file per sheet (token 12 = -1;
#: LibreOffice 7.2 or later). Comma, double quote, UTF-8 (#1863, finding 3).
EVERY_SHEET = "csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false,false,-1"


def _libreoffice_csv(path: Path, scratch: Path, label: str) -> dict[str, bytes]:
    """Every sheet as LibreOffice converts it, from a copy of the file in ``scratch``."""
    folder = scratch / label
    folder.mkdir()
    staged = folder / "book.xlsx"
    shutil.copyfile(path, staged)
    profile = (scratch / "profile").as_uri()
    subprocess.run(
        ["soffice", f"-env:UserInstallation={profile}", "--headless", "--convert-to", EVERY_SHEET,
         "--outdir", str(folder), str(staged)],
        check=True, capture_output=True, timeout=300,
    )  # fmt: skip
    sheets = {csv.name: csv.read_bytes() for csv in sorted(folder.glob("*.csv"))}
    if not sheets:
        raise FileNotFoundError(f"LibreOffice wrote no CSV for {label}")
    return sheets


def check_pair(original: Path, copy: Path, libreoffice: bool) -> dict[str, Any]:
    """Every check for one original and its copy."""
    result: dict[str, Any] = {"original": original.name, "copy": copy.name}
    result["copy_parts"] = _parts_parse(copy)
    result["original_parts"] = _parts_parse(original)
    result["saved_folder_masked"] = _saved_folder_masked(copy)
    try:
        before, after = _openpyxl_values(original), _openpyxl_values(copy)
        result["openpyxl"] = {
            "opens": True,
            "sheets": len(after),
            "cells": sum(len(row) for rows in after.values() for row in rows),
            "same_sheets": list(before) == list(after),
            "same_values": before == after,
        }
    except Exception as error:  # noqa: BLE001 - a reader's failure is the finding
        result["openpyxl"] = {"opens": False, "error": type(error).__name__}
    try:
        before_frames, after_frames = _pandas_frames(original), _pandas_frames(copy)
        result["pandas"] = {
            "reads": True,
            "same_sheets": list(before_frames) == list(after_frames),
            "same_frames": all(
                before_frames[name].equals(after_frames[name]) for name in before_frames
            )
            and list(before_frames) == list(after_frames),
        }
    except Exception as error:  # noqa: BLE001 - a reader's failure is the finding
        result["pandas"] = {"reads": False, "error": type(error).__name__}
    if libreoffice:
        with tempfile.TemporaryDirectory() as scratch:
            try:
                before_csv = _libreoffice_csv(original, Path(scratch), "original")
                after_csv = _libreoffice_csv(copy, Path(scratch), "copy")
                result["libreoffice"] = {
                    "converts": True,
                    "sheets": len(after_csv),
                    "same_csv": before_csv == after_csv,
                }
            except (subprocess.SubprocessError, OSError) as error:
                result["libreoffice"] = {"converts": False, "error": type(error).__name__}
    checks = [
        not result["copy_parts"]["not_parsing"],
        result["saved_folder_masked"] is not False,
        result["openpyxl"].get("same_values") is True and result["openpyxl"].get("same_sheets"),
        result["pandas"].get("same_frames") is True,
    ]
    if libreoffice:
        checks.append(result["libreoffice"].get("same_csv") is True)
    result["passed"] = all(checks)
    return result


def main(argv: list[str] | None = None) -> int:
    """Check each pair; exit 1 unless all pass."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--original", type=Path, action="append", required=True)
    parser.add_argument("--copy", type=Path, action="append", required=True)
    parser.add_argument("--libreoffice", action="store_true")
    args = parser.parse_args(argv)
    if len(args.original) != len(args.copy):
        parser.error("give one --copy for each --original")
    if args.libreoffice and shutil.which("soffice") is None:
        parser.error("--libreoffice needs soffice on PATH")
    results = [
        check_pair(o, c, args.libreoffice) for o, c in zip(args.original, args.copy, strict=True)
    ]
    print(json.dumps({"pairs": results, "passed": all(r["passed"] for r in results)}, indent=2))
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
