#!/usr/bin/env python3
"""Compare regenerated prediction-error results with the ones tracked before (#1805).

Purpose: show what a regeneration changed in a results folder, and that the rows that were
    meant to stay are byte-identical. For each file of the folder it reports whether the
    bytes are equal. For a table it also reports the rows removed, per dataset, and whether
    the remaining rows are the old rows, byte for byte and in the old order. For a JSON file
    it lists the paths that were removed, added or changed. For a report it gives the
    number of lines removed and added, and prints the added lines only.
Inputs: --before-rev, a Git revision that holds the folder as it was; --folder, the tracked
    results folder (repository-relative); --after, the directory to compare with it
    (default: the folder in the working tree).
Output: one JSON document on stdout. Old row contents are not printed.
Serves: #1805. Date: 2026-11-25.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import io
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]


def _before(revision: str, folder: str) -> dict[str, bytes]:
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", f"{revision}:{folder}"],
                           capture_output=True, check=True, text=True).stdout.split()
    return {name: subprocess.run(["git", "-C", str(REPO), "show", f"{revision}:{folder}/{name}"],
                                 capture_output=True, check=True).stdout for name in names}


def _flat(node: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(node, dict):
        items = [(f"{prefix}.{key}" if prefix else str(key), value) for key, value in node.items()]
    elif isinstance(node, list):
        items = [(f"{prefix}[{index}]", value) for index, value in enumerate(node)]
    else:
        return {prefix: node}
    result: dict[str, Any] = {}
    for path, value in items:
        result.update(_flat(value, path))
    return result


def _top(path: str, depth: int) -> str:
    """The first ``depth`` levels of a path; a list index counts as a level."""
    return ".".join(re.findall(r"[^.\[\]]+", path)[:depth])


def compare_table(before: bytes, after: bytes) -> dict[str, Any]:
    old, new = before.decode().splitlines(keepends=True), after.decode().splitlines(keepends=True)
    kept = set(new)
    removed = [line for line in old if line not in kept]
    fields = next(csv.reader(io.StringIO(old[0]), delimiter="\t"))
    column = fields.index("dataset") if "dataset" in fields else 0
    per_dataset = Counter(line.split("\t")[column] for line in removed)
    return {
        "header_identical": old[0] == new[0],
        "rows_before": len(old) - 1, "rows_after": len(new) - 1,
        "rows_removed_per_dataset": dict(per_dataset),
        "rows_added": sum(1 for line in new if line not in set(old)),
        "remaining_rows_are_the_old_rows_byte_for_byte_in_order":
            [line for line in old if line in kept] == new,
    }


def compare_json(before: bytes, after: bytes, depth: int) -> dict[str, Any]:
    old, new = _flat(json.loads(before)), _flat(json.loads(after))
    return {
        "paths_removed": dict(Counter(_top(path, depth) for path in old if path not in new)),
        "paths_added": dict(Counter(_top(path, depth) for path in new if path not in old)),
        "paths_changed": sorted(path for path in old if path in new and old[path] != new[path]),
        "paths_unchanged": sum(1 for path in old if path in new and old[path] == new[path]),
    }


def compare_text(before: bytes, after: bytes) -> dict[str, Any]:
    old, new = before.decode().splitlines(), after.decode().splitlines()
    diff = list(difflib.unified_diff(old, new, lineterm="", n=0))
    removed = [line for line in diff if line.startswith("-") and not line.startswith("---")]
    added = [line[1:] for line in diff if line.startswith("+") and not line.startswith("+++")]
    return {"lines_before": len(old), "lines_after": len(new),
            "lines_removed": len(removed), "lines_added": len(added), "added_lines": added}


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--before-rev", required=True)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--after", type=Path)
    parser.add_argument("--json-depth", type=int, default=1,
                        help="how many path levels to group removed and added JSON paths by")
    args = parser.parse_args()
    before = _before(args.before_rev, args.folder)
    after_dir = args.after or REPO / args.folder
    after = {path.name: path.read_bytes() for path in sorted(after_dir.iterdir()) if path.is_file()}
    files: dict[str, Any] = {}
    for name in sorted(set(before) | set(after)):
        if name not in before or name not in after:
            files[name] = {"present_before": name in before, "present_after": name in after}
            continue
        entry: dict[str, Any] = {
            "byte_identical": before[name] == after[name],
            "sha256_before": hashlib.sha256(before[name]).hexdigest(),
            "sha256_after": hashlib.sha256(after[name]).hexdigest(),
        }
        if not entry["byte_identical"]:
            if name.endswith(".tsv"):
                entry.update(compare_table(before[name], after[name]))
            elif name.endswith(".json"):
                entry.update(compare_json(before[name], after[name], args.json_depth))
            else:
                entry.update(compare_text(before[name], after[name]))
        files[name] = entry
    print(json.dumps({"before_revision": args.before_rev, "folder": args.folder,
                      "after": str(after_dir.relative_to(REPO)) if after_dir.is_relative_to(REPO)
                      else after_dir.name, "files": files}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
