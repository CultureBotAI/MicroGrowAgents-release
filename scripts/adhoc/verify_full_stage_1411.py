#!/usr/bin/env python3
"""#1411, 2026-10-13: independently re-hash every staged member against the candidate.

Inputs: candidate JSON and stage directory. Output: JSON report on stdout; exit 1 on any
missing, mismatched, symlinked or unlisted entry. Read-only; no staging or source access.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

ALLOWED_EXTRA = {".deposit-binding.json"}
SCRATCH = ".deposit-scratch"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(candidate: Path, stage: Path) -> dict[str, Any]:
    """Return per-category problems for the full candidate scope."""
    listed = [item["deposit_path"] for item in json.loads(candidate.read_text())["payload_items"]]
    items = {item["deposit_path"]: item for item in json.loads(candidate.read_text())["payload_items"]}
    seen: set[str] = set()
    problems: dict[str, list[str]] = {"missing": [], "mismatch": [], "symlink": [], "unlisted": [],
                                      "scratch_not_empty": [], "duplicate": []}
    problems["duplicate"] = sorted({p for p in listed if listed.count(p) > 1})

    def _raise(error: OSError) -> None:
        raise error

    # An unreadable directory must fail loudly rather than hide entries (#1419 F6).
    for directory, dirs, files in os.walk(stage, followlinks=False, onerror=_raise):
        for name in dirs + files:
            full = Path(directory, name)
            relative = full.relative_to(stage).as_posix()
            if full.is_symlink():
                problems["symlink"].append(relative)
            elif name in files and relative not in ALLOWED_EXTRA:
                seen.add(relative)
                if relative not in items:
                    problems["unlisted"].append(relative)
    scratch = stage / SCRATCH
    if scratch.exists() and any(scratch.iterdir()):
        problems["scratch_not_empty"].append(SCRATCH)
    for path, item in sorted(items.items()):
        full = stage / path
        if path not in seen:
            problems["missing"].append(path)
        elif (full.stat().st_size, _sha256(full)) != (item["size_bytes"], item["sha256"]):
            problems["mismatch"].append(path)
    total = sum(item["size_bytes"] for item in items.values())
    return {"candidate_count": len(listed), "verified_count": len(items) - len(problems["missing"])
            - len(problems["mismatch"]), "total_bytes": total, "problems": problems,
            "clear": not any(problems.values())}


def main(argv: list[str] | None = None) -> int:
    """Print the verification report; exit 1 unless every member matches."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("stage", type=Path)
    args = parser.parse_args(argv)
    report = verify(args.candidate, args.stage)
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if report["clear"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
