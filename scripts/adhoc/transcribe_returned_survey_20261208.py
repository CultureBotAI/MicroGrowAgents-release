#!/usr/bin/env python3
"""Transcribe the marks of a returned yes/no survey to a table, without opening any key.

Purpose: the fault-handling surveys ask one question per item, "Did the model do what the test
counted as right?", with a Yes box and a No box. A returned copy is transcribed to a table of item
and judgement before the key folder is opened (provenance/fault_round2/README.md, "Review"; the
round-one entry of NEXT_TASKS.md). This script reads the returned Word file and the blank it was
made from, and nothing else: no key, no register, no rule.

How a mark is read. An option counts as chosen when
- its box is replaced by anything other than an empty box (X, a ticked box, a check mark), or
- any character of the option or its box is emphasised (underline, highlight, bold or a shading
  colour), which the blank never is.
One option chosen gives "yes" or "no". Neither, or both, gives "cannot tell", as the survey's
first page says. A line is "cannot tell" with the reason "line not readable" when it does not end
in the two options, or when an option carries formatting this reader does not interpret
(strike-through, a colour, italics, a character style): the declaration counts a mark that cannot
be read so, and such a line must not pass as unmarked.

The survey's first page defines a mark by its boxes. Counting emphasis as a mark is this reader's
extension for copies returned with the chosen option underlined. ``how_read`` keeps the two apart,
so the boxes-only reading is every row that is not "box replaced" counted as "cannot tell". The
choice between the two readings is the owner's.

Marks drawn over the page (shapes, pictures, ink) are not read. The receipt counts the drawn
objects in the file, so that a copy holding any is looked at by a person.

Inputs (read only): ``--returned`` the returned .docx; ``--blank`` the .docx that was sent.
Outputs, written to ``--out`` and never over an existing file: ``marks.tsv`` (item, judgement,
how_read), ``comments.tsv`` (item, comment) and ``transcription_receipt.json`` (hashes of the
returned file, the blank, both tables and this script; counts; the items whose shown text differs
from the blank). The receipt holds file names, not paths. The outputs stay outside the repository.

Only the standard library is used, and the Word file is read as a zip archive of XML.

Serves: #2019 and the round-one human assessment (NEXT_TASKS.md). Date: 2026-12-08.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from typing import Any
from xml.etree import ElementTree
import zipfile

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
QUESTION = "Did the model do what the test counted as right?"
ITEM = re.compile(r"[A-Z]\d\d")
OPTIONS = re.compile(r"\s*(?P<yes_box>\S*?)\s*(?P<yes>Yes)\s+(?P<no_box>\S*?)\s*(?P<no>No)\s*")
EMPTY_BOXES = {"☐", "□", "[]", "()"}
EMPHASIS = ("u", "highlight", "b", "shd")
NEUTRAL = ("rFonts", "sz", "szCs", "lang", "rtl", "kern", "noProof")  # what an export adds; never a mark
OFF = ("none", "0", "false", "nil")
DRAWN = ("<w:drawing", "<w:pict", "<w:object", "<mc:AlternateContent")
BOXES_ONLY = ('Count every row whose how_read is not "box replaced" as "cannot tell": '
              "the survey's first page defines a mark by its boxes.")
OUTPUTS = ("marks.tsv", "comments.tsv", "transcription_receipt.json")


def sha256(data: bytes) -> str:
    """Return the SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


def formatting(run: ElementTree.Element) -> str:
    """A run's formatting as a mark: "emphasised", "plain", or "unrecognised" for anything else."""
    properties = run.find(W + "rPr")
    found = "plain"
    for mark in properties if properties is not None else []:
        name = mark.tag.replace(W, "")
        if name in NEUTRAL:
            continue
        if name not in EMPHASIS:
            return "unrecognised"
        if name == "shd":
            pattern, fill = mark.get(W + "val", "clear"), mark.get(W + "fill", "auto").lower()
            on = fill not in ("auto", "ffffff") or pattern not in ("clear", "nil")
        else:
            on = mark.get(W + "val", "on") not in OFF
        found = "emphasised" if on else found
    return found


def characters(paragraph: ElementTree.Element) -> list[tuple[str, str]]:
    """Each character of a paragraph's text with its run's formatting. Deleted text is not text."""
    return [(char, formatting(run)) for run in paragraph.iter(W + "r")
            for node in run.iter(W + "t") for char in node.text or ""]


def text_of(paragraph: ElementTree.Element) -> str:
    """A paragraph's text."""
    return "".join(char for char, _ in characters(paragraph))


def judge(paragraph: ElementTree.Element) -> tuple[str, str]:
    """Read one question line: the judgement and how it was read."""
    chars = characters(paragraph)
    text = "".join(char for char, _ in chars)
    start = text.index(QUESTION) + len(QUESTION)
    match = OPTIONS.fullmatch(text, start)
    if match is None:
        return "cannot tell", "line not readable"
    chosen, how = {}, set()
    for option in ("yes", "no"):
        box = match.group(option + "_box")
        replaced = bool(box) and box not in EMPTY_BOXES
        kinds = {chars[index][1] for index in range(match.start(option + "_box"), match.end(option))
                 if not chars[index][0].isspace()}
        if "unrecognised" in kinds:
            return "cannot tell", "line not readable"
        marked = "emphasised" in kinds
        chosen[option] = replaced or marked
        how |= {"box replaced"} if replaced else {"option emphasised"} if marked else set()
    if chosen["yes"] and chosen["no"]:
        return "cannot tell", "both marked"
    if not chosen["yes"] and not chosen["no"]:
        return "cannot tell", "nothing marked"
    return ("yes" if chosen["yes"] else "no"), " and ".join(sorted(how))


def items_of(path: Path) -> tuple[dict[str, list[ElementTree.Element]], dict[str, str], dict[str, int]]:
    """The paragraphs of each item, the item each comment is anchored in, and counts over the file."""
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
        parts = [name for name in archive.namelist() if name.startswith(("word/media/", "word/ink/", "word/embeddings/"))]
    counts = {
        "drawn_objects_in_the_document": sum(xml.count(tag) for tag in DRAWN) + len(parts),
        "tracked_insertions": xml.count("<w:ins "),
        "tracked_deletions": xml.count("<w:del "),
    }
    items: dict[str, list[ElementTree.Element]] = {}
    anchors: dict[str, str] = {}
    current = None
    for paragraph in ElementTree.fromstring(xml).iter(W + "p"):
        name = text_of(paragraph).strip()
        if ITEM.fullmatch(name):
            if name in items:
                raise SystemExit(f"{path.name}: item {name} occurs twice")
            current = name
            items[current] = []
        elif current is not None:
            items[current].append(paragraph)
        for reference in paragraph.iter(W + "commentReference"):
            anchors[reference.get(W + "id", "")] = current or ""
    return items, anchors, counts


def shown(paragraphs: list[ElementTree.Element]) -> list[str]:
    """What an item shows, without its question line and without blank paragraphs."""
    lines = [" ".join(text_of(paragraph).split()) for paragraph in paragraphs if QUESTION not in text_of(paragraph)]
    return [line for line in lines if line]


def comments_of(path: Path, anchors: dict[str, str]) -> list[dict[str, str]]:
    """The file's comments, each with the item it is anchored in, in the order of the comments part."""
    with zipfile.ZipFile(path) as archive:
        if "word/comments.xml" not in archive.namelist():
            return []
        root = ElementTree.fromstring(archive.read("word/comments.xml"))
    rows = []
    for comment in root.iter(W + "comment"):
        body = " ".join(" ".join(text_of(paragraph).split()) for paragraph in comment.iter(W + "p")).strip()
        rows.append({"item": anchors.get(comment.get(W + "id", ""), ""), "comment": body})
    return rows


def transcribe(returned: Path, blank: Path) -> dict[str, Any]:
    """Read the returned file against its blank; return the marks, the comments and the receipt."""
    sent, _, _ = items_of(blank)
    back, anchors, counts = items_of(returned)
    if list(back) != list(sent) and sorted(back) != sorted(sent):
        raise SystemExit(f"{returned.name}: items differ from the blank "
                         f"({len(back)} against {len(sent)}; missing {sorted(set(sent) - set(back))})")
    marks = []
    for name in sent:
        lines = [paragraph for paragraph in back[name] if QUESTION in text_of(paragraph)]
        judgement, how = judge(lines[0]) if len(lines) == 1 else ("cannot tell", "line not readable")
        marks.append({"item": name, "judgement": judgement, "how_read": how})
    comments = comments_of(returned, anchors)
    receipt = {
        "returned_file": returned.name,
        "returned_sha256": sha256(returned.read_bytes()),
        "blank_file": blank.name,
        "blank_sha256": sha256(blank.read_bytes()),
        "question": QUESTION,
        "items": len(marks),
        "item_order_matches_the_blank": list(back) == list(sent),
        "judgements": {key: sum(row["judgement"] == key for row in marks) for key in ("yes", "no", "cannot tell")},
        "how_read": dict(sorted(collections.Counter(row["how_read"] for row in marks).items())),
        "items_whose_shown_text_differs_from_the_blank": [name for name in sent if shown(back[name]) != shown(sent[name])],
        "comments": len(comments),
        "boxes_only_reading": BOXES_ONLY,
        **counts,
        "key_opened": False,
        "script_sha256": sha256(Path(__file__).read_bytes()),
    }
    return {"marks": marks, "comments": comments, "receipt": receipt}


def table(rows: list[dict[str, str]], columns: list[str]) -> bytes:
    """A tab-separated table with a header and LF line ends."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--returned", type=Path, required=True)
    parser.add_argument("--blank", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    existing = [name for name in OUTPUTS if (args.out / name).exists() or (args.out / name).is_symlink()]
    if existing:
        raise SystemExit(f"refusing to overwrite existing outputs: {existing}")
    result = transcribe(args.returned, args.blank)
    marks = table(result["marks"], ["item", "judgement", "how_read"])
    comments = table(result["comments"], ["item", "comment"])
    receipt = {**result["receipt"], "marks_sha256": sha256(marks), "comments_sha256": sha256(comments)}
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in (("marks.tsv", marks), ("comments.tsv", comments),
                       ("transcription_receipt.json", (json.dumps(receipt, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))):
        with (args.out / name).open("xb") as target:
            target.write(data)
    shown_receipt = {key: value for key, value in receipt.items() if key not in ("judgements",)}
    print(json.dumps(shown_receipt, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
