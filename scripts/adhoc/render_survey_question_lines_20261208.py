#!/usr/bin/env python3
"""Render only the question lines of a returned yes/no survey, stacked in one picture.

Purpose: a visual check of scripts/adhoc/transcribe_returned_survey_20261208.py. That reader takes
marks from the Word file's text and run formatting and cannot see a mark drawn over the page. This
script renders the file with LibreOffice, finds each line that holds the survey's question, cuts a
strip around it and stacks the strips, so a person can compare every strip with the table of marks.
No key, register or rule is read.

Inputs (read only): ``--returned`` the returned .docx; ``--marks`` the reader's marks.tsv, used
only for the number of items and their names.
Outputs, written to ``--out`` (outside the repository): ``question_lines.png`` and the rendered
PDF. Needs ``soffice``, ``pdftotext`` and ``pdftoppm`` on the path, and Pillow.

Serves: #2019 and the round-one human assessment (NEXT_TASKS.md). Date: 2026-12-08.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re
import subprocess
import tempfile

LAST_WORD = "right?"  # the last word of the survey's question
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
DPI = 110


def question_lines(pdf: Path) -> list[tuple[int, float, float]]:
    """Each line that ends the question with an option after it: page, top and bottom in points."""
    boxes = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    found = []
    for number, page in enumerate(boxes.split("<page ")[1:], start=1):
        words = [(float(top), float(bottom), text) for _, top, _, bottom, text in WORD.findall(page)]
        for top, bottom, text in words:
            same_line = [other for other_top, _, other in words if abs(other_top - top) < 3]
            # a renderer may join an option to its box or split it, so one option on the line is enough;
            # the question quoted on the first page has neither
            if text == LAST_WORD and any(option in other for other in same_line for option in ("Yes", "No")):
                found.append((number, top, bottom))
    return found


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    from PIL import Image, ImageDraw

    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--returned", type=Path, required=True)
    parser.add_argument("--marks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    with args.marks.open(encoding="utf-8") as handle:
        names = [row["item"] for row in csv.DictReader(handle, delimiter="\t")]
    args.out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(args.out), str(args.returned)],
                   check=True, capture_output=True)
    pdf = args.out / (args.returned.stem + ".pdf")
    lines = question_lines(pdf)
    if len(lines) != len(names):
        raise SystemExit(f"{len(lines)} question lines rendered against {len(names)} items in the table")
    scale = DPI / 72
    strips = []
    with tempfile.TemporaryDirectory() as scratch:
        for page in sorted({page for page, _, _ in lines}):
            subprocess.run(["pdftoppm", "-png", "-r", str(DPI), "-f", str(page), "-l", str(page), "-singlefile",
                            str(pdf), str(Path(scratch) / f"page{page}")], check=True)
        for page, top, bottom in lines:
            with Image.open(Path(scratch) / f"page{page}.png") as image:
                strips.append(image.crop((0, int((top - 4) * scale), int(image.width * 0.72), int((bottom + 5) * scale))).copy())
    label, height = 60, max(strip.height for strip in strips)
    sheet = Image.new("RGB", (label + max(strip.width for strip in strips), height * len(strips)), "white")
    draw = ImageDraw.Draw(sheet)
    for row, (name, strip) in enumerate(zip(names, strips, strict=True)):
        draw.text((6, row * height + 6), name, fill="black")
        sheet.paste(strip, (label, row * height))
    sheet.save(args.out / "question_lines.png")
    print(f"{len(strips)} question lines on {len({page for page, _, _ in lines})} pages -> question_lines.png "
          f"({sheet.width} x {sheet.height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
