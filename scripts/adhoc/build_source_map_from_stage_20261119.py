#!/usr/bin/env python3
"""Build a staging source map for a deposit candidate whose bytes sit in an earlier, verified stage.

Purpose: the 2026-10-15 source map names roots that mostly no longer exist (a fresh-clone
snapshot under ``tmp/handoffs/`` and a removed worktree). The 2026-10-15 stage still holds every
payload byte. This script maps each member of a newer candidate to that stage's copy, so
``stage_deposit_candidate_1411.py`` can build a stage bound to the newer candidate.

Before writing, it requires:
- the earlier source map to be the one the earlier stage is bound to (``source_map_sha256``);
- a saved, clear ``verify_full_stage_1411.py`` report of the earlier stage whose counts and
  bytes equal the newer candidate's totals;
- each ``renamed_from_previous`` row's sha256 to equal the candidate member's;
- each staged copy to be a regular file of the pinned size.

The staging helper hashes every source again before and after copying. Each entry keeps the
earlier map's ``source_commit`` and ``ownership_evidence``, prefixed with where the bytes are
now read from, the report that verified them, and whether the original source still exists.

Inputs:  the newer candidate JSON; the earlier source map; the earlier stage directory; the
         saved verification report of that stage.
Output:  a schema-1 source map, written only to an absent path.
Serves:  #1411 (deposit), #1702/#1703, pull request #1700. Date: 2026-11-19.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _check_report(report_path: Path, spec: dict[str, Any]) -> dict[str, Any]:
    report = _load(report_path)
    expected = len(spec["payload_items"])
    if not (report.get("clear") is True and report.get("candidate_count") == expected
            and report.get("verified_count") == expected
            and report.get("total_bytes") == spec["totals"]["uncompressed_size_bytes"]):
        raise ValueError(f"{report_path}: not a clear {expected}-member verification of these bytes")
    return report


def build(candidate: Path, previous_map: Path, previous_stage: Path, verify_report: Path) -> dict[str, Any]:
    """Return the source map for ``candidate`` that reads every member from ``previous_stage``."""
    spec = _load(candidate)
    earlier = _load(previous_map)
    stage_root = previous_stage.resolve(strict=True)
    binding = _load(stage_root / ".deposit-binding.json")["binding"]
    if binding["source_map_sha256"] != _sha256(previous_map):
        raise ValueError(f"{previous_map} is not the source map {stage_root} is bound to")
    report = _check_report(verify_report, spec)
    pins = {item["repository_path"]: item for item in spec["payload_items"]}
    renamed: dict[str, str] = {}
    for row in spec.get("renamed_from_previous", []):
        after, before = row["after"]["repository_path"], row["before"]["repository_path"]
        if after not in pins or row.get("sha256") != pins[after]["sha256"]:
            raise ValueError(f"rename {before} -> {after} does not match the candidate member")
        renamed[after] = before
    verified = (f"verified clear {report['verified_count']}/{report['candidate_count']} by "
                f"verify_full_stage_1411.py, report {verify_report.resolve()} (sha256 {_sha256(verify_report)})")
    files: dict[str, dict[str, Any]] = {}
    for name, item in pins.items():
        before = renamed.get(name, name)
        if before not in earlier["files"]:
            raise ValueError(f"{name}: no entry {before!r} in the earlier source map")
        relative = "repository_files/" + before
        try:
            status = os.lstat(stage_root / relative)
        except FileNotFoundError as error:
            raise ValueError(f"{name}: staged copy {relative} is missing") from error
        if not stat.S_ISREG(status.st_mode):
            raise ValueError(f"{name}: staged copy {relative} is not a regular file")
        if status.st_size != item["size_bytes"]:
            raise ValueError(f"{name}: staged copy has {status.st_size} bytes, candidate pins {item['size_bytes']}")
        old = earlier["files"][before]
        original = Path(old["root"]) / old["relative_path"]
        presence = "still present" if os.path.lexists(original) else "no longer present"
        files[name] = {
            "root": str(stage_root),
            "relative_path": relative,
            "source_commit": old["source_commit"],
            "ownership_evidence": (
                f"Bytes read from the local stage built for {binding['candidate_id']} ({verified}); "
                f"that stage copied them from {original} ({presence} when this map was built). "
                f"Earlier evidence: {old['ownership_evidence']}"
            ),
        }
    return {
        "schema_version": 1,
        "candidate_sha256": _sha256(candidate),
        "files": dict(sorted(files.items())),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--previous-map", type=Path, required=True)
    parser.add_argument("--previous-stage", type=Path, required=True)
    parser.add_argument("--verify-report", type=Path, required=True,
                        help="Saved JSON output of verify_full_stage_1411.py for the earlier stage.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = build(args.candidate, args.previous_map, args.previous_stage, args.verify_report)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"wrote {args.output} ({len(result['files'])} members)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
