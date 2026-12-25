#!/usr/bin/env python3
"""Copy a KG edge file without the stray carriage returns that #1842 found in it.

Purpose: the two KG-Microbe edge files the deposit carries hold a carriage return inside a
field, in the header and in every Rhea edge row (#1842), so a reader that treats a lone
carriage return as a line end splits those rows. The owner decided on 2026-12-01 (recorded on
#1842) that the next dated candidate carries cleaned copies and records the identity of each
original and each copy; kg_artifacts_manifest.json keeps pinning the originals.

Rule: lines are split on LF only. A carriage return is removed only where #1842 found them:
inside a line, directly before a TAB. The header must hold exactly one; a data row may hold at
most one; and the number of data rows that hold one must equal --expect-rows. A carriage return
anywhere else (at a line end, or a second one in a line), a count that differs, or a source
whose SHA-256 is not --expect-sha256 is refused, and then nothing is written. Every other byte
is copied unchanged, so the copy is the source less the removed bytes.

Inputs:  --root DIR (default: the current folder); --source, a path under it;
         --expect-sha256, the source's pinned SHA-256 (kg_artifacts_manifest.json);
         --expect-rows, the data rows #1842 counted with a carriage return.
Outputs: --output, the copy, and --record, a JSON record of both identities, the counts and
         the rule; both paths under --root, both must not exist. Paths in the record are
         relative to --root. The copy is written to a temporary file beside it and renamed
         only after every check has passed.
Serves: #1842 (deposit #1411). Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

GENERATOR = "scripts/adhoc/clean_kg_edge_carriage_returns_1842.py"
RULE = (
    "Lines split on LF only; a carriage return is removed only inside a line, directly before "
    "a TAB; exactly one in the header, at most one in a data row, and the count of data rows "
    "with one equals the count #1842 gives; every other byte is unchanged."
)
CR, TAB = b"\r", b"\t"


class Refused(ValueError):
    """The source is not what #1842 describes; nothing is written."""


def _under(root: Path, value: str) -> Path:
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise Refused(f"{value} is not under --root")
    return path


def clean(source: Path, copy: Path) -> dict[str, Any]:
    """Write the cleaned copy of ``source`` to ``copy`` and return the identities and counts."""
    source_hash, copy_hash = hashlib.sha256(), hashlib.sha256()
    source_size = copy_size = lines = header_crs = rows_with_cr = 0
    with source.open("rb") as reader, copy.open("xb") as writer:
        for line in reader:  # binary iteration splits on LF only
            source_hash.update(line)
            source_size += len(line)
            count = line.count(CR)
            if count > 1:
                raise Refused(f"line {lines + 1} holds {count} carriage returns")
            if count == 1:
                at = line.index(CR)
                if line[at + 1 : at + 2] != TAB:
                    raise Refused(f"line {lines + 1}: a carriage return not directly before a TAB")
                line = line[:at] + line[at + 1 :]
            if lines == 0:
                header_crs = count
            else:
                rows_with_cr += count
            writer.write(line)
            copy_hash.update(line)
            copy_size += len(line)
            lines += 1
    if header_crs != 1:
        raise Refused(f"the header holds {header_crs} carriage returns, not 1")
    return {
        "source_sha256": source_hash.hexdigest(),
        "source_size": source_size,
        "copy_sha256": copy_hash.hexdigest(),
        "copy_size": copy_size,
        "counts": {
            "lines": lines,
            "header_carriage_returns": header_crs,
            "data_rows_with_a_carriage_return": rows_with_cr,
            "carriage_returns_removed": header_crs + rows_with_cr,
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Check, clean and record; exit 1 and write nothing if any check fails."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", required=True)
    parser.add_argument("--expect-sha256", required=True)
    parser.add_argument("--expect-rows", type=int, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--record", required=True)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    made: list[Path] = []
    partial: Path | None = None
    try:
        source = _under(root, args.source)
        output, record = _under(root, args.output), _under(root, args.record)
        for path in (output, record):
            if path.exists():
                raise Refused(f"{path.relative_to(root)} exists; nothing is overwritten")
        for folder in sorted({output.parent, record.parent}, key=lambda p: len(p.parts)):
            for parent in reversed([folder, *folder.parents]):
                if not parent.exists():
                    parent.mkdir()
                    made.append(parent)
        # A partial file this run did not write is refused and left as it is (#1862): only
        # once the name is known to be free does the error path below remove it.
        target = output.with_name(output.name + ".partial")
        if target.exists():
            raise Refused(f"{target.relative_to(root)} exists; nothing is overwritten")
        partial = target
        result = clean(source, partial)
        if result["source_sha256"] != args.expect_sha256:
            raise Refused("the source's SHA-256 is not the pinned one")
        found = result["counts"]["data_rows_with_a_carriage_return"]
        if found != args.expect_rows:
            raise Refused(f"{found} data rows hold a carriage return, not {args.expect_rows}")
        partial.rename(output)
        partial = None
        receipt = {
            "schema_version": 1,
            "issue": "#1842",
            "decision": (
                "The owner decided on 2026-12-01 (recorded on #1842) that the next dated "
                "candidate carries cleaned copies of the two KG edge files and records the "
                "identity of each original and each copy."
            ),
            "generator": GENERATOR,
            "rule": RULE,
            "source": {
                "path": str(source.relative_to(root)),
                "sha256": result["source_sha256"],
                "size_bytes": result["source_size"],
            },
            "copy": {
                "path": str(output.relative_to(root)),
                "sha256": result["copy_sha256"],
                "size_bytes": result["copy_size"],
            },
            "counts": result["counts"],
        }
        with record.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, indent=2) + "\n")
    except (Refused, OSError) as error:
        if partial is not None and partial.exists():
            partial.unlink()
        for folder in reversed(made):
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
        print(f"refused: {error}", file=sys.stderr)
        return 1
    print(json.dumps(receipt["counts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
