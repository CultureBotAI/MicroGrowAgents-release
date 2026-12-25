#!/usr/bin/env python3
"""Copy the 590 nm ART run's three saved model objects out of the run's archive, as bytes.

Purpose: the owner decided on 2026-11-30 (#1852) that the next dated candidate carries the
run's saved model objects, and on 2026-12-01 that they go under CC BY 4.0 by the owner's
decision, as an open item, with the run's checkpoints folder left out. This repository never
loads them: they are pickles, and loading one runs code. This script only reads the three
archive members as bytes and writes them unchanged.

Checks: each member is present, has the size #1852 gives (--expect-size), and has the same
bytes as the same member of the earlier copy of the archive (--earlier-copy, an extracted
folder). If any check fails, nothing is written. The record names each member by its path
inside the archive and gives its SHA-256 and size; it holds no path, hash or size of either
copy of the archive itself (#1677).

Inputs:  --archive (the later copy of the run's archive, a zip; read only, never extracted),
         --earlier-copy (the earlier copy, extracted; read only), --expect-size NAME=BYTES
         for each of the three objects.
Outputs: --output-dir (under --root; must not exist): the three files; --record (under
         --root; must not exist): JSON. Paths in the record are relative to --root.
Serves: #1852 (deposit #1411). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

GENERATOR = "scripts/adhoc/extract_art_590_model_objects_1852.py"
MEMBER_PREFIX = "ART_590nm/results/dbtl3_590/art_output/"
NAMES = ("art.cpkl", "art_exploitation.cpkl", "art_exploration.cpkl")


class Refused(ValueError):
    """A member is missing, of another size or other bytes; nothing is written."""


def _under(root: Path, value: str) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise Refused(f"{value} is not under --root")
    return path


def _sizes(values: list[str]) -> dict[str, int]:
    sizes: dict[str, int] = {}
    for value in values:
        name, _, size = value.partition("=")
        sizes[name] = int(size)
    if sorted(sizes) != sorted(NAMES):
        raise Refused(f"--expect-size must name exactly {', '.join(NAMES)}")
    return sizes


def read_members(archive: Path, earlier: Path, sizes: dict[str, int]) -> dict[str, bytes]:
    """The three members' bytes, after every check; never unpickled."""
    found: dict[str, bytes] = {}
    with zipfile.ZipFile(archive) as reader:
        listed = set(reader.namelist())
        for name in NAMES:
            member = MEMBER_PREFIX + name
            if member not in listed:
                raise Refused(f"the archive has no {member}")
            data = reader.read(member)
            if len(data) != sizes[name]:
                raise Refused(f"{name} is {len(data)} bytes, not {sizes[name]}")
            if (earlier / member).read_bytes() != data:
                raise Refused(f"{name} differs from the earlier copy of the archive")
            found[name] = data
    return found


def main(argv: list[str] | None = None) -> int:
    """Check, copy and record; exit 1 and write nothing if any check fails."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--earlier-copy", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--record", required=True)
    parser.add_argument("--expect-size", action="append", default=[])
    args = parser.parse_args(argv)
    root = args.root.resolve()
    made: list[Path] = []
    written: list[Path] = []
    try:
        sizes = _sizes(args.expect_size)
        output, record = _under(root, args.output_dir), _under(root, args.record)
        for path in (output, record):
            if path.exists():
                raise Refused(f"{path.relative_to(root)} exists; nothing is overwritten")
        data = read_members(args.archive, args.earlier_copy, sizes)
        for folder in sorted({output, record.parent}, key=lambda p: len(p.parts)):
            for parent in reversed([folder, *folder.parents]):
                if not parent.exists():
                    parent.mkdir()
                    made.append(parent)
        members: list[dict[str, Any]] = []
        for name in NAMES:
            target = output / name
            written.append(target)
            with target.open("xb") as handle:
                handle.write(data[name])
            members.append(
                {
                    "archive_member": MEMBER_PREFIX + name,
                    "path": str(target.relative_to(root)),
                    "sha256": hashlib.sha256(data[name]).hexdigest(),
                    "size_bytes": len(data[name]),
                    "same_bytes_as_the_earlier_copy": True,
                }
            )
        receipt = {
            "schema_version": 1,
            "issue": "#1852",
            "decisions": [
                "2026-11-30, owner: the next dated candidate carries the 590 nm run's saved "
                "model objects (#1852).",
                "2026-11-30 (US Pacific), owner: they go under CC BY 4.0 by the owner's "
                "decision, as an open item (the person who ran ART gave no terms for them, and "
                "ART's academic licence does not mention trained models, #1439); the "
                "checkpoints folder is left out.",
                "2026-12-01, owner: the 2026-12-01 candidate carries them, as a signed-off "
                "exception to keeping ART's files out of the release (#1670).",
            ],
            "generator": GENERATOR,
            "safety": (
                "Pickles: loading one runs code and needs ART. This repository never loads "
                "them; they were read from the archive as bytes and are carried by SHA-256 "
                "and size only."
            ),
            "sources": (
                "Read from the later copy of the run's archive (received 2026-11-29) and "
                "compared with the earlier copy (received 2026-11-24); both are kept outside "
                "this repository, and neither copy's identity is recorded here (#1677)."
            ),
            "members": members,
        }
        written.append(record)
        with record.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, indent=2) + "\n")
    except (Refused, OSError, ValueError, zipfile.BadZipFile) as error:
        for path in written:
            if path.exists():
                path.unlink()
        for folder in reversed(made):
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
        print(f"refused: {error}", file=sys.stderr)
        return 1
    print(json.dumps({m["archive_member"]: m["size_bytes"] for m in members}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
