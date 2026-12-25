"""Measure a review survey: items, question lines and words per item (#2027, PR #2021; 2026-12-07).

Input: a survey written by ``scripts/fault_round2/build_review_survey.py`` or by the round-one converter
(``--survey``); an item starts at a first-level heading that is a letter and two digits. Output: one JSON
object on stdout with the number of items, the number of yes/no lines, and the words per item (total, least,
median, most). No text of the survey is printed. Nothing is written.

Usage (python-docx is not a project dependency)::

    uv run --with python-docx python scripts/adhoc/measure_review_survey_20261207.py --survey FILE.docx
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

ITEM = re.compile(r"[A-Z]\d\d")


def main() -> int:
    import docx

    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--survey", type=Path, required=True)
    args = ap.parse_args()
    words: list[int] = []
    questions = 0
    for paragraph in docx.Document(str(args.survey)).paragraphs:
        if paragraph.style.name == "Heading 1" and ITEM.fullmatch(paragraph.text.strip()):
            words.append(0)
        elif words:
            words[-1] += len(paragraph.text.split())
            questions += "☐ Yes" in paragraph.text and "☐ No" in paragraph.text
    if not words:
        ap.error("no item found")
    print(json.dumps({
        "items": len(words), "yes_no_lines": questions,
        "words": {"total": sum(words), "least": min(words), "median": statistics.median(words), "most": max(words)},
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
