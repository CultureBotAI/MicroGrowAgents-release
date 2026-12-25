"""Count, per prereg protocol inventory, membership of given files and drift at git refs.

Purpose: #2170 (PR #2151's body misstated the inventory counts). For each
``provenance/prereg/protocol_manifest_*.json`` it reports whether each named path is a
member, and how many of the inventory's files differ (by sha256) from the file at each
given ref, or are absent there. A registered run requires byte-identical files
(``scripts/prereg/run_program.py::check_frozen_protocol``), so drift on main means such a
run must use its tagged checkout anyway.

Inputs: a repository root, refs to compare (for example the PR's base and head), and
paths to test for membership. Read only; uses ``git cat-file --batch``.
Output: one line per inventory and a min-max summary per ref, on stdout. Exit 2 when a
ref does not resolve to a commit.
Usage: python count_prereg_inventory_drift_20261213.py ROOT --refs BASE HEAD
       --paths src/microgrowagents/provenance/modality.py ...
Date: 2026-12-13.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def _blob_sha256s(root: Path, ref: str, paths: list[str]) -> dict[str, str | None]:
    """sha256 of each path's content at ``ref``; None where the path is absent."""
    proc = subprocess.run(
        ["git", "-C", str(root), "cat-file", "--batch"],
        input="".join(f"{ref}:{p}\n" for p in paths).encode(),
        capture_output=True,
        check=True,
    )
    out, pos = proc.stdout, 0
    result: dict[str, str | None] = {}
    for p in paths:
        end = out.index(b"\n", pos)
        header = out[pos:end].decode()
        pos = end + 1
        if header.endswith(" missing"):
            result[p] = None
            continue
        size = int(header.split()[2])
        result[p] = hashlib.sha256(out[pos : pos + size]).hexdigest()
        pos += size + 1
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("root", type=Path)
    ap.add_argument("--refs", nargs="+", required=True)
    ap.add_argument("--paths", nargs="*", default=[])
    args = ap.parse_args()
    args.paths = list(dict.fromkeys(args.paths))  # a path given twice counts once (#2197)
    for ref in args.refs:
        # An unresolvable ref would read as every file absent (#2190).
        check = subprocess.run(
            ["git", "-C", str(args.root), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
            capture_output=True,
        )
        if check.returncode:
            print(f"NOT COUNTED: {ref!r} does not resolve to a commit")
            return 2
    inventories = sorted((args.root / "provenance" / "prereg").glob("protocol_manifest_*.json"))
    drift: dict[str, list[int]] = {ref: [] for ref in args.refs}
    members = {p: 0 for p in args.paths}
    for inv in inventories:
        rows = json.loads(inv.read_text())["files"]
        listed = {row["path"] for row in rows}
        cells = [f"{inv.name}: {len(rows)} files"]
        for p in args.paths:
            members[p] += p in listed
            cells.append(f"{Path(p).name}={'yes' if p in listed else 'no'}")
        for ref in args.refs:
            current = _blob_sha256s(args.root, ref, [row["path"] for row in rows])
            n = sum(current[row["path"]] != row["sha256"] for row in rows)
            drift[ref].append(n)
            cells.append(f"drift@{ref[:8]}={n}")
        print("; ".join(cells))
    print(f"{len(inventories)} inventories")
    for p, n in members.items():
        print(f"{p}: member of {n}")
    for ref, counts in drift.items():
        print(f"drift at {ref[:8]}: min {min(counts)}, max {max(counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
