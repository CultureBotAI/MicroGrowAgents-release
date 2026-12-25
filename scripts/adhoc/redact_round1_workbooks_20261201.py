#!/usr/bin/env python3
"""Copy a Round-1 workbook without a person's name in it, and record both identities.

Purpose: owner decisions of 2026-12-01 for the next dated candidate. The arsenazo workbook's
`cp:lastModifiedBy` holds a person's name, and both Round-1 workbooks store the folder they
were last saved in as a home path in `xl/workbook.xml` (Excel's `x15ac:absPath`). The deposit
carries copies: the arsenazo one with its last editor emptied and both with the home path's
user name replaced by `<user>`, the placeholder the release writes (#1732; as for the masked
RESULTS.json, #1778). The identity of each original (its frozen pin) and of each copy is
recorded.

Rule: the workbook is read as a zip archive.
  --empty-last-editor  in `docProps/core.xml` the one `cp:lastModifiedBy` element is emptied;
  --mask-home-path     in `xl/workbook.xml` the user segment of the one `x15ac:absPath` url
                       (`/Users/NAME/` or `/home/NAME/`) becomes `<user>`, written
                       `&lt;user&gt;` because an XML attribute may not hold a bare `<` (#1862).
Nothing else in either part changes. Afterwards every author field left (`dc:creator`,
`cp:lastModifiedBy`) must be empty or the spreadsheet program's default user name, no home
path with a name may remain, and every changed part must parse as XML; otherwise, or if a
part holds other than exactly one element to change, or if the source is not --expect-sha256,
nothing is written. Every other member is written with the same name, order, timestamp,
compression and content, so the copy is the same bytes on every run with the same Python. The
record holds no name.

Revised 2026-12-01 (#1862): the first copies held a literal `<user>` in the attribute, so no
XML reader, spreadsheet program or library could open them.

Inputs:  --root DIR (default: the current folder); --source, a path under it;
         --expect-sha256, the source's frozen pin; --empty-last-editor; --mask-home-path.
Outputs: --output (the copy) and --record (JSON: both identities, the members, what changed),
         under --root, both absent beforehand; paths in the record are relative to --root.
Serves: the owner's decisions of 2026-12-01 for the next dated candidate (deposit #1411).
Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

GENERATOR = "scripts/adhoc/redact_round1_workbooks_20261201.py"
CORE = "docProps/core.xml"
BOOK = "xl/workbook.xml"
FIELD = "cp:lastModifiedBy"
#: The release's placeholder `<user>` (#1732) as an XML attribute must spell it (#1862).
PLACEHOLDER = b"&lt;user&gt;"
DEFAULT_AUTHOR = b"Microsoft Office User"
MASKED = (
    "the user name in xl/workbook.xml's x15ac:absPath, as <user> (written &lt;user&gt;, "
    "as XML requires)"
)
EDITOR = re.compile(rb"<cp:lastModifiedBy>([^<]*)</cp:lastModifiedBy>")
AUTHORS = re.compile(rb"<(?:dc:creator|cp:lastModifiedBy)>([^<]*)</")
ABSPATH = re.compile(rb'(<x15ac:absPath\b[^>]*\burl=")(/(?:Users|home)/)([^/"]+)(/)')


class Refused(ValueError):
    """The copy would not be what the rule says; nothing is written."""


def _under(root: Path, value: str) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise Refused(f"{value} is not under --root")
    return path


def _core(data: bytes, empty_editor: bool) -> bytes:
    if empty_editor:
        if len(EDITOR.findall(data)) != 1:
            raise Refused(f"{CORE} does not hold exactly one {FIELD}")
        data = EDITOR.sub(b"<cp:lastModifiedBy></cp:lastModifiedBy>", data)
    if any(value not in (b"", DEFAULT_AUTHOR) for value in AUTHORS.findall(data)):
        raise Refused(f"{CORE} would keep an author field that holds a name")
    return data


def _book(data: bytes, mask: bool) -> bytes:
    found = ABSPATH.findall(data)
    if mask:
        if len(found) != 1 or data.count(b"absPath") != 1:
            raise Refused(f"{BOOK} does not hold exactly one home path to mask")
        data = ABSPATH.sub(lambda m: m.group(1) + m.group(2) + PLACEHOLDER + m.group(4), data)
    if any(name != PLACEHOLDER for _, _, name, _ in ABSPATH.findall(data)):
        raise Refused(f"{BOOK} would keep a home path with a name")
    return data


def _well_formed(name: str, data: bytes) -> None:
    """Refuse a part the copy would carry that no XML reader accepts (#1862).

    The parts are the pinned workbooks' own, so the standard-library parser is enough.
    """
    try:
        ElementTree.fromstring(data)  # noqa: S314 - a pinned, project-held workbook part
    except ElementTree.ParseError as error:
        raise Refused(f"{name} would not parse as XML: {error}") from error


def redact(source: Path, output: Path, empty_editor: bool, mask: bool) -> tuple[int, list[str]]:
    """Write the copy; return the member count and the members that changed."""
    with zipfile.ZipFile(source) as reader, zipfile.ZipFile(output, "x") as writer:
        infos = reader.infolist()
        names = [info.filename for info in infos]
        if CORE not in names or BOOK not in names:
            raise Refused(f"the workbook lacks {CORE} or {BOOK}")
        for info in infos:
            data = reader.read(info)
            if info.filename == CORE:
                data = _core(data, empty_editor)
            elif info.filename == BOOK:
                data = _book(data, mask)
            if info.filename in (CORE, BOOK):
                _well_formed(info.filename, data)
            clone = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            clone.compress_type = info.compress_type
            clone.external_attr = info.external_attr
            clone.create_system = info.create_system
            writer.writestr(clone, data)
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(output) as after:
        if before.namelist() != after.namelist():
            raise Refused("the copy's members differ from the original's")
        changed = [n for n in before.namelist() if before.read(n) != after.read(n)]
    expected = [n for n, asked in ((CORE, empty_editor), (BOOK, mask)) if asked]
    if not changed or sorted(changed) != sorted(expected):
        raise Refused(f"the copy changes {changed}, not {expected}")
    return len(infos), changed


def _identity(path: Path, root: Path) -> dict[str, Any]:
    data = path.read_bytes()
    return {
        "path": str(path.relative_to(root)),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
    }


def main(argv: list[str] | None = None) -> int:
    """Check, redact and record; exit 1 and write nothing if any check fails."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", required=True)
    parser.add_argument("--expect-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--record", required=True)
    parser.add_argument("--empty-last-editor", action="store_true")
    parser.add_argument("--mask-home-path", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    made: list[Path] = []
    written: list[Path] = []
    try:
        if not (args.empty_last_editor or args.mask_home_path):
            raise Refused("nothing to do: give --empty-last-editor, --mask-home-path or both")
        source = _under(root, args.source)
        output, record = _under(root, args.output), _under(root, args.record)
        for path in (output, record):
            if path.exists():
                raise Refused(f"{path.relative_to(root)} exists; nothing is overwritten")
        if hashlib.sha256(source.read_bytes()).hexdigest() != args.expect_sha256:
            raise Refused("the source's SHA-256 is not the pinned one")
        for folder in sorted({output.parent, record.parent}, key=lambda p: len(p.parts)):
            for parent in reversed([folder, *folder.parents]):
                if not parent.exists():
                    parent.mkdir()
                    made.append(parent)
        written.append(output)
        members, changed = redact(source, output, args.empty_last_editor, args.mask_home_path)
        receipt: dict[str, Any] = {
            "schema_version": 1,
            "decision": (
                "Owner decisions of 2026-12-01: the next dated candidate ships copies of the "
                "Round-1 workbooks without a person's name (the arsenazo workbook's last editor "
                "emptied; the user name of both workbooks' saved-folder path masked as <user>), "
                "recording the identity of each original and each copy."
            ),
            "generator": GENERATOR,
            "source": _identity(source, root),
            "copy": _identity(output, root),
            "members": members,
            "changed_members": changed,
            "emptied": FIELD if args.empty_last_editor else None,
            "masked": MASKED if args.mask_home_path else None,
            "kept": (
                "dc:creator and any non-emptied cp:lastModifiedBy hold the spreadsheet "
                "program's default user name; every other member's content is unchanged."
            ),
        }
        written.append(record)
        with record.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, indent=2) + "\n")
    except (Refused, OSError, zipfile.BadZipFile) as error:
        for path in written:
            if path.exists():
                path.unlink()
        for folder in reversed(made):
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
        print(f"refused: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"members": members, "changed": changed}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
