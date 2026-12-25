#!/usr/bin/env python3
# Purpose: verify the bounded FontTools grant correction and unchanged artifact identities.
# Inputs: retained before-ledger/index, owned worktree's regenerated ledger/index.
# Output: new JSON integrity receipt. Issue #1469; date 2026-10-19.
"""Check audit-record changes without importing candidates or claiming legal clearance."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(worktree: Path, before: Path) -> dict[str, Any]:
    """Fail on any changed input, wheel, unrelated ledger or index metadata."""
    directory = worktree / "provenance/license_audit/20261019"
    old_bytes = (before / "fonttools.json").read_bytes()
    new_bytes = (directory / "incorporation/fonttools.json").read_bytes()
    old, new = json.loads(old_bytes), json.loads(new_bytes)
    allowed = {"components", "generator_sha256"}
    if {key: value for key, value in old.items() if key not in allowed} != {
        key: value for key, value in new.items() if key not in allowed
    }:
        raise ValueError("FontTools change exceeds component/grant correction")
    if old["components"][0] != new["components"][0]:
        raise ValueError("Cython component changed")
    helper = worktree / "scripts/adhoc/build_small_native_source_ledgers_20261019.py"
    if new["generator_sha256"] != sha(helper.read_bytes()):
        raise ValueError("Regenerated ledger does not bind current producer")
    old_index_bytes = (before / "incorporation-index.json").read_bytes()
    new_index_bytes = (directory / "incorporation-index.json").read_bytes()
    old_index, new_index = json.loads(old_index_bytes), json.loads(new_index_bytes)
    if {key: value for key, value in old_index.items() if key != "ledger_records"} != {
        key: value for key, value in new_index.items() if key != "ledger_records"
    }:
        raise ValueError("Index change exceeds ledger-record correction")
    old_rows = {row["file"]: row for row in old_index["ledger_records"]}
    new_rows = {row["file"]: row for row in new_index["ledger_records"]}
    if set(old_rows) != set(new_rows):
        raise ValueError("Ledger inventory changed")
    for name, row in old_rows.items():
        if name != "fonttools.json" and new_rows[name] != row:
            raise ValueError(f"Unrelated ledger changed: {name}")
        if name == "fonttools.json" and {
            key: value for key, value in row.items() if key not in {"bytes", "sha256"}
        } != {key: value for key, value in new_rows[name].items() if key not in {"bytes", "sha256"}}:
            raise ValueError("FontTools index scope changed")
    entries = new_index["ledger_records"] + new_index["detail_records"]
    for entry in entries:
        raw = (directory / "incorporation" / entry["file"]).read_bytes()
        if sha(raw) != entry["sha256"] or len(raw) != entry["bytes"]:
            raise ValueError(f"Indexed bytes differ: {entry['file']}")
    return {
        "issue": 1469, "date": "2026-10-19", "status": "verified bounded audit-record correction",
        "before_ledger_sha256": sha(old_bytes), "after_ledger_sha256": sha(new_bytes),
        "before_index_sha256": sha(old_index_bytes), "after_index_sha256": sha(new_index_bytes),
        "unchanged_other_ledger_count": len(old_rows) - 1,
        "unchanged_detail_file_count": len(new_index["detail_records"]),
        "fonttools_source_archive_sha256_unchanged": new["source_archive"]["sha256"],
        "fonttools_source_selection_unchanged": True,
        "fonttools_consumed_evidence_unchanged": True,
        "fonttools_wheels_unchanged": [{"profile": row["profile"], "sha256": row["wheel_sha256"]}
                                      for row in new["binary_profiles"]],
        "generator_sha256": new["generator_sha256"],
        "verification_helper_sha256": sha(Path(__file__).read_bytes()),
        "candidate_code_executed": False, "legal_clearance_asserted": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    result = verify(args.worktree, args.before)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
