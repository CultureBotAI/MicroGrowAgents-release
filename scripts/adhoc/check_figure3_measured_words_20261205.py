#!/usr/bin/env python3
"""Check that Figure 3's clearance measurement left out no text that the saved PDF shows.

Purpose: render_figure3_square_micromolar_20261204.py measures how close each drawn text comes
         to other text and to other panels. That measurement is only complete if it covers
         every text in the figure. This compares the words it measured, which the run records,
         with the words `pdftotext` reads from the saved PDF.
Inputs:  a run folder of that script, holding micromolar_axes.json, or with --record
         rule_areas.json a run folder of render_figure3_rule_areas_micromolar_20261205.py (its
         clearances_at_placed_width.words_measured) and the figure's PDF; `pdftotext` (Poppler)
         on the PATH.
Outputs: one JSON object on stdout: the two word totals and the words found on one side only.
         Exit status 1 when the two differ.
Serves:  PR #1940 (#1937). Date: 2026-12-05.
"""

from __future__ import annotations

import argparse
import collections
import json
import subprocess
from pathlib import Path

PDF_NAME = "figure3_round2_sampling_gap_contours.pdf"
MINUS = "\N{MINUS SIGN}"


def words_in_pdf(pdf: Path) -> collections.Counter[str]:
    """The words `pdftotext` reads from the PDF, with the minus sign written as a hyphen."""
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    return collections.Counter(word.replace(MINUS, "-") for word in text.split())


def compare(run: Path, record_name: str = "micromolar_axes.json") -> dict[str, object]:
    """Compare the words the run measured with the words in its PDF."""
    record = json.loads((run / record_name).read_text(encoding="utf-8"))
    measured: collections.Counter[str] = collections.Counter()
    for word, count in record["clearances_at_placed_width"]["words_measured"].items():
        measured[word.replace(MINUS, "-")] += count
    shown = words_in_pdf(run / PDF_NAME)
    return {
        "words_measured": sum(measured.values()),
        "words_in_pdf": sum(shown.values()),
        "in_pdf_but_not_measured": dict(sorted((shown - measured).items())),
        "measured_but_not_in_pdf": dict(sorted((measured - shown).items())),
    }


def main() -> int:
    """Parse the arguments, compare, and report."""
    parser = argparse.ArgumentParser(description="Compare the words Figure 3's clearance measurement covered with its PDF's.")
    parser.add_argument("run", type=Path, help="output folder of render_figure3_square_micromolar_20261204.py, or of "
                             "render_figure3_rule_areas_micromolar_20261205.py with --record rule_areas.json")
    parser.add_argument("--record", default="micromolar_axes.json",
                        help="the run's record; rule_areas.json for render_figure3_rule_areas_micromolar_20261205.py")
    args = parser.parse_args()
    result = compare(args.run.resolve(), args.record)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["in_pdf_but_not_measured"] or result["measured_but_not_in_pdf"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
