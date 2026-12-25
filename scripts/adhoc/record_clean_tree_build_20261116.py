#!/usr/bin/env python3
"""Write the tracked record of one local clean-tree build and its verification gates.

Purpose: release work package 2. ``build_public_clean_tree_20261116.py`` writes a tree and
its ``RELEASE_MANIFEST.json`` under gitignored ``.temp/``. This script condenses that
manifest, a second build of the same commit, and a table of gate results into
``provenance/deposit/clean_tree_build_2026-11-16.json``, so the pull request can show what
was built without tracking the tree.

Both trees are verified against their manifests with the builder's own ``verify`` (tree
hash and totals recomputed, every file re-hashed, modes checked), and the two manifests
must be byte-identical. Only then is the second build recorded as identical (#1622).

Inputs (read only):
  --tree         the built tree (holds RELEASE_MANIFEST.json)
  --second-tree  a second build of the same commit
  --gates        a TSV with a header and the columns:
                 gate, command, exit_status, expected_exit, result, explanation
Output: the record JSON, written only to an absent path. Absolute paths are refused (#1610).

Serves: release work package 2 (#83, #722, #972; review fixes #1610, #1611, #1622);
--record-date added 2026-11-17 for the rebuild after the publication decisions.
Date: 2026-11-16.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_public_clean_tree_20261116 as builder  # noqa: E402

MANIFEST = builder.MANIFEST
COLUMNS = ("gate", "command", "exit_status", "expected_exit", "result", "explanation")
ABSOLUTE_PATH = re.compile(r"(^|[\s=:'\"])(/Users/|/home/|/private/|/tmp/|/var/folders/)")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_gates(path: Path) -> list[dict[str, Any]]:
    """Read the gate table; refuse incomplete rows and absolute paths."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    gates = []
    for row in rows:
        if any(row.get(key) in (None, "") for key in COLUMNS if key != "explanation"):
            raise ValueError(f"incomplete gate row: {row.get('gate')}")
        for key in COLUMNS:
            if ABSOLUTE_PATH.search(row.get(key) or ""):
                raise ValueError(f"absolute path in gate {row['gate']!r}, column {key!r}")
        status, expected = int(row["exit_status"]), int(row["expected_exit"])
        gates.append({
            "gate": row["gate"],
            "command": row["command"],
            "exit_status": status,
            "expected_exit": expected,
            "as_expected": status == expected,
            "result": row["result"],
            "explanation": row["explanation"],
        })
    if not gates:
        raise ValueError("the gate table is empty")
    return gates


def build_record(tree: Path, second_tree: Path, gates: list[dict[str, Any]], note: str,
                 record_date: str) -> dict[str, Any]:
    """Assemble the record; refuse two builds that are not verified and identical."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", record_date):
        raise ValueError(f"record date must be YYYY-MM-DD: {record_date!r}")
    manifest = json.loads((tree / MANIFEST).read_text(encoding="utf-8"))
    if (tree / MANIFEST).read_bytes() != (second_tree / MANIFEST).read_bytes():
        raise ValueError("the two builds wrote different manifests; the build does not repeat")
    for candidate in (tree, second_tree):
        report = builder.verify(candidate, manifest["tree_sha256"])
        if not report["clear"]:
            raise ValueError(f"a build does not verify against its manifest: {report['problems']}")
    left_out: dict[str, list[str]] = {}
    for item in manifest["left_out"]:
        left_out.setdefault(item["reason"], []).append(item["path"])
    return {
        "schema_version": 2,
        "record_date": record_date,
        "status": "local rehearsal; nothing was pushed, tagged or published",
        "note": note,
        "source_commit": manifest["source_commit"],
        "generator": manifest["generator"],
        "release_manifest": {"name": MANIFEST, "sha256": _sha256(tree / MANIFEST)},
        "tree_sha256": manifest["tree_sha256"],
        "tree_sha256_listing": manifest.get("tree_sha256_listing"),
        "second_build": "verified against its manifest; manifests byte-identical",
        "totals": manifest["totals"],
        "licence": manifest["licence"],
        "left_out": {reason: sorted(paths) for reason, paths in sorted(left_out.items())},
        "filtered": manifest["filtered"],
        "added_from_outside_git": manifest["added_from_outside_git"],
        "gates_all_as_expected": all(gate["as_expected"] for gate in gates),
        "gates": gates,
    }


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--second-tree", type=Path, required=True)
    parser.add_argument("--gates", type=Path, required=True)
    parser.add_argument("--note", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--record-date", required=True, help="YYYY-MM-DD of the build being recorded")
    args = parser.parse_args(argv)
    record = build_record(args.tree, args.second_tree, read_gates(args.gates), args.note, args.record_date)
    with args.output.open("x", encoding="utf-8") as destination:
        destination.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
