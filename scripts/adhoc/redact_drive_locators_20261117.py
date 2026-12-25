#!/usr/bin/env python3
"""Withhold the operator's Drive folder/document identifiers and a shared Google Doc link (#1602).

Purpose: owner decision of 2026-11-17 on #1602: private Drive locators are redacted in
this repository before the release commit. This covers prose and messages that name the
collaborating operator's folders and documents, and the link to the shared request
document. Identifiers are found by their shape, so none is written in this script.

Not covered, and listed for the owner instead: Drive identifiers that are working
configuration (download configurations, the bench-snapshot verifier), and identifiers in
records the freeze pins (gap records, the provenance builder, hash manifests).

Input:  the tracked files in RULES (rewritten in place).
Output: the rewritten files. Each rule must match exactly its expected count, or nothing
        is written.
Serves: #1602. Date: 2026-11-17.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[2]
WITHHELD = "withheld from public copies (#1602)"
# A Drive id: starts with 1, 25 to 50 URL-safe characters, mixed case with a digit, and not
# part of a file name or a longer token.
DRIVE_ID = (
    r"(?<![\w./-])(?=1[A-Za-z0-9_-]{24,49}(?![\w.-]))"
    r"(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])"
    r"1[A-Za-z0-9_-]{24,49}(?![\w.-])"
)
SYNTHETIC = "1SyntheticDriveFolderIdForTests0"

# (path, pattern, replacement, expected count)
RULES: list[tuple[str, str, str, int]] = [
    (
        "docs/Qs_FOR_EXPERIMENTALISTS.md",
        r"\[([^\]]+)\]\(https://docs\.google\.com/document/d/[A-Za-z0-9_-]+/edit\)",
        r"*\1* (a shared Google Doc; its address is " + WITHHELD + ")",
        1,
    ),
    ("docs/EXPERIMENTALIST_QS_RESOLVED.md", DRIVE_ID, WITHHELD, 5),
    ("scripts/hash_input_data.py", r"\(folder ID " + DRIVE_ID + r"\)", "(folder ID " + WITHHELD + ")", 1),
    # A privacy test needs an id-shaped string, not the operator's real one.
    ("tests/test_scripts/test_deposit_candidate_1440.py", DRIVE_ID, SYNTHETIC, 4),
]


def apply(rules: list[tuple[str, str, str, int]]) -> dict[str, str]:
    """Return the new text of every file; refuse if any rule matches an unexpected count."""
    texts: dict[str, str] = {}
    for name, pattern, replacement, expected in rules:
        text = texts.get(name) or (REPO / name).read_text(encoding="utf-8")
        new, count = re.subn(pattern, replacement, text)
        if count != expected:
            raise ValueError(f"{name}: pattern matched {count} time(s), expected {expected}")
        texts[name] = new
    for name, text in texts.items():
        if re.search(DRIVE_ID, text.replace(SYNTHETIC, "")) or "docs.google.com/document/d/" in text:
            raise ValueError(f"{name}: a Drive identifier remains")
    return texts


def main() -> int:
    """Rewrite the files only after every rule has matched as expected."""
    texts = apply(RULES)
    for name, text in texts.items():
        (REPO / name).write_text(text, encoding="utf-8")
    print(f"rewrote {len(texts)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
