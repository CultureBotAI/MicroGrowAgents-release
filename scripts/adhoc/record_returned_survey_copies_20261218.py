#!/usr/bin/env python3
"""Collect what identifies the returned survey copies and their scoring into one record, without names.

Purpose: the two human reviews of fault-handling answers came back as four filled Word files. Each was transcribed
         by transcribe_returned_survey_20261208.py and compared with its survey's key by
         score_returned_surveys_against_keys_20261209.py. Those files stay outside the repository, and their file
         names carry the assessors' initials. This script reads the receipts those two scripts wrote and prints one
         record that can be tracked: hashes, counts and dates, under role labels given on the command line. It holds
         no file name, no path, no comment text and no item's judgement. It reads no key and changes nothing.
         Each folder is checked against its own receipt first, so a table or summary changed after it was written is
         refused. A scoring is matched to its copies by the returned file's hash, and is refused unless each copy it
         names was given here with the same table of marks.
Inputs:  --copy LABEL TRANSCRIBED_DIR RETURNED_DOCX, once per returned copy: the reader's folder (marks.tsv,
         comments.tsv, transcription_receipt.json) and the returned Word file, which is read only for its hash and
         for the dates of its comments.
         --scoring LABEL SCORING_DIR, once per scoring: a folder the scoring script wrote (scoring_receipt.json,
         summary.json, items.tsv).
Outputs: the record as JSON, printed, or written to --out (never over an existing file).
Serves:  #2019 (the second fault round's review) and the first round's human assessment (PR #1904). Date: 2026-12-18.
Usage:   uv run python scripts/adhoc/record_returned_survey_copies_20261218.py \
             --copy round_two_second_copy DIR/transcribed DIR/returned.docx --scoring round_two_both_copies SCORED \
             --out provenance/fault_review/returned_copies.json
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
from typing import Any
import zipfile

JUDGEMENTS = ["yes", "no", "cannot tell"]
COMMENT_DATE = re.compile(r'<w:comment\b[^>]*\bw:date="([^"]+)"')
#: Receipt fields of the reader that are copied as they are. None of them is a file name.
COPIED_FROM_THE_READER = ["returned_sha256", "blank_sha256", "marks_sha256", "comments_sha256", "items",
                          "item_order_matches_the_blank", "judgements", "how_read", "comments",
                          "drawn_objects_in_the_document", "tracked_insertions", "tracked_deletions"]
#: Receipt fields of the scoring script that are copied as they are.
COPIED_FROM_THE_SCORING = ["round", "script_sha256", "reader_sha256", "key_sha256", "items_sha256",
                           "summary_sha256", "slots_sha256", "faults_sha256"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def comment_dates(returned: Path) -> dict[str, str] | None:
    """The earliest and latest date the Word file gives its comments, as written there; None without comments."""
    with zipfile.ZipFile(returned) as archive:
        if "word/comments.xml" not in archive.namelist():
            return None
        dates = COMMENT_DATE.findall(archive.read("word/comments.xml").decode("utf-8"))
    return {"first": min(dates), "last": max(dates)} if dates else None


def describe_copy(transcribed: Path, returned: Path) -> dict[str, Any]:
    """Hashes, counts and comment dates of one returned copy, after checking the folder against its receipt."""
    receipt = json.loads((transcribed / "transcription_receipt.json").read_text(encoding="utf-8"))
    for name, field in (("marks.tsv", "marks_sha256"), ("comments.tsv", "comments_sha256")):
        if sha256(transcribed / name) != receipt[field]:
            raise SystemExit(f"{transcribed.name}/{name} is not the table its transcription receipt describes")
    if sha256(returned) != receipt["returned_sha256"]:
        raise SystemExit("the returned file given is not the one that was transcribed into this folder")
    judgement = {row["item"]: row["judgement"] for row in read_tsv(transcribed / "marks.tsv")}
    on_items = [row["item"] for row in read_tsv(transcribed / "comments.tsv")]
    outside = sum(1 for item in on_items if not item)  # the reader writes a comment outside the items with no item
    commented = {item for item in on_items if item}
    unknown = sorted(commented - set(judgement))
    if unknown:
        raise SystemExit(f"comments.tsv has a comment on {', '.join(unknown)}, which the table of marks does not list")
    by_judgement = Counter(judgement[item] for item in commented)
    record = {field: receipt[field] for field in COPIED_FROM_THE_READER}
    record["reader_sha256"] = receipt["script_sha256"]
    record["items_whose_shown_text_differs_from_the_blank"] = len(receipt["items_whose_shown_text_differs_from_the_blank"])
    record["comments_outside_any_item"] = outside
    record["items_with_a_comment"] = len(commented)
    record["items_with_a_comment_by_judgement"] = {name: by_judgement[name] for name in JUDGEMENTS}
    record["comment_dates_in_the_returned_file"] = comment_dates(returned)
    return record


def describe_scoring(folder: Path, copies: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Hashes of one scoring and the copies it scored, after checking the folder against its receipt."""
    receipt = json.loads((folder / "scoring_receipt.json").read_text(encoding="utf-8"))
    for name, field in (("summary.json", "summary_sha256"), ("items.tsv", "items_sha256")):
        if sha256(folder / name) != receipt[field]:
            raise SystemExit(f"{folder.name}/{name} is not the file its scoring receipt describes")
    label_of_returned = {record["returned_sha256"]: label for label, record in copies.items()}
    scored = []
    for name, returned in receipt["returned_sha256"].items():
        if returned not in label_of_returned:
            raise SystemExit(f"{folder.name} scored a returned file that no recorded copy has")
        label = label_of_returned[returned]
        if receipt["marks_sha256"][name] != copies[label]["marks_sha256"]:
            raise SystemExit(f"{folder.name} scored another table of marks than the one recorded for {label}")
        scored.append(label)
    record = {field: receipt[field] for field in COPIED_FROM_THE_SCORING if field in receipt}
    record["copies"] = scored
    return record


def build(copies: dict[str, tuple[Path, Path]], scorings: dict[str, Path]) -> dict[str, Any]:
    """The whole record: every copy, then every scoring."""
    described = {label: describe_copy(transcribed, returned) for label, (transcribed, returned) in copies.items()}
    returned = [record["returned_sha256"] for record in described.values()]
    if len(set(returned)) != len(returned):
        raise SystemExit("two copies were given the same returned file")
    return {
        "what": ("Hashes, counts and comment dates of the returned copies of the two fault-review surveys, and the "
                 "hashes of their scoring. Written by scripts/adhoc/record_returned_survey_copies_20261218.py from "
                 "the receipts of the reader and of the scoring script. The files themselves are not in the repository."),
        "copies": described,
        "scorings": {label: describe_scoring(folder, described) for label, folder in scorings.items()},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--copy", action="append", nargs=3, required=True, metavar=("LABEL", "TRANSCRIBED_DIR", "RETURNED_DOCX"))
    ap.add_argument("--scoring", action="append", nargs=2, default=[], metavar=("LABEL", "SCORING_DIR"))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    copies: dict[str, tuple[Path, Path]] = {}
    for label, transcribed, returned in args.copy:
        if label in copies:
            raise SystemExit(f"--copy {label}: one label per copy")
        copies[label] = (Path(transcribed), Path(returned))
    scorings: dict[str, Path] = {}
    for label, folder in args.scoring:
        if label in scorings:
            raise SystemExit(f"--scoring {label}: one label per scoring")
        scorings[label] = Path(folder)
    text = json.dumps(build(copies, scorings), indent=1, ensure_ascii=False) + "\n"
    if args.out is None:
        print(text, end="")
    else:
        if args.out.exists() or args.out.is_symlink():
            raise SystemExit(f"{args.out} exists; nothing is overwritten")
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
