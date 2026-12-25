#!/usr/bin/env python3
"""Verify the bounded HiGHS pdqsort grant correction (#1471; 2026-10-19).

Inputs: retained before-ledger/index and owned worktree's regenerated records.
Output: exclusive JSON integrity receipt; no candidate execution or legal clearance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(worktree: Path, before: Path) -> dict[str, Any]:
    """Refuse changes to candidate identities, source records or unrelated ledgers."""
    directory = worktree / "provenance/license_audit/20261019"
    old_bytes = (before / "highspy.json").read_bytes()
    new_bytes = (directory / "incorporation/highspy.json").read_bytes()
    old, new = json.loads(old_bytes), json.loads(new_bytes)
    allowed = {"components", "notice_actions", "generator_sha256", "helper_sha256"}
    if {k: v for k, v in old.items() if k not in allowed} != {k: v for k, v in new.items() if k not in allowed}:
        raise ValueError("HiGHS change exceeds source-grant correction")
    components = [row for row in new["components"] if row["name"] != "pdqsort"]
    pdqsort = [row for row in new["components"] if row["name"] == "pdqsort"]
    if components != old["components"] or len(pdqsort) != 1:
        raise ValueError("Existing components changed or pdqsort mapping missing/duplicated")
    component = pdqsort[0]
    if component["terms"] != "Zlib" or component["exact_historical_incorporation_asserted"] is not False:
        raise ValueError("Wrong pdqsort grant or incorporation assertion")
    retained = {row["path"].split("/source/highspy-1.15.1/", 1)[1]: row["sha256"]
                for row in old["consumed_evidence"] if "/source/highspy-1.15.1/" in row["path"]}
    for row in component["source_evidence"] + component["notice_evidence"]:
        if retained.get(row["member"]) != row["sha256"]:
            raise ValueError("New component is not bound to unchanged source evidence")
    if [line for line in new["notice_actions"] if "pdqsort" not in line] != old["notice_actions"]:
        raise ValueError("Unrelated notice action changed")
    scripts = worktree / "scripts/adhoc"
    if new["generator_sha256"] != sha((scripts / "build_optional_cpp_source_ledgers_20261019.py").read_bytes()):
        raise ValueError("Producer hash mismatch")
    if set(old["helper_sha256"]) != set(new["helper_sha256"]):
        raise ValueError("Helper inventory changed")
    for name, value in new["helper_sha256"].items():
        if value != sha((scripts / name).read_bytes()):
            raise ValueError("Helper hash mismatch")
        if name != "build_small_native_source_ledgers_20261019.py" and value != old["helper_sha256"][name]:
            raise ValueError("Unrelated helper changed")
    old_index_bytes = (before / "incorporation-index.json").read_bytes()
    new_index_bytes = (directory / "incorporation-index.json").read_bytes()
    old_index, new_index = json.loads(old_index_bytes), json.loads(new_index_bytes)
    if {k: v for k, v in old_index.items() if k != "ledger_records"} != {k: v for k, v in new_index.items() if k != "ledger_records"}:
        raise ValueError("Index metadata changed")
    old_rows = {row["file"]: row for row in old_index["ledger_records"]}
    new_rows = {row["file"]: row for row in new_index["ledger_records"]}
    if set(old_rows) != set(new_rows):
        raise ValueError("Ledger inventory changed")
    for name, row in old_rows.items():
        if name != "highspy.json" and row != new_rows[name]:
            raise ValueError("Unrelated ledger changed")
        if name == "highspy.json" and {k: v for k, v in row.items() if k not in {"sha256", "bytes"}} != {k: v for k, v in new_rows[name].items() if k not in {"sha256", "bytes"}}:
            raise ValueError("HiGHS index scope changed")
    for row in new_index["ledger_records"] + new_index["detail_records"]:
        data = (directory / "incorporation" / row["file"]).read_bytes()
        if sha(data) != row["sha256"] or len(data) != row["bytes"]:
            raise ValueError("Indexed evidence changed")
    return {
        "issue": 1471, "date": "2026-10-19", "status": "verified bounded source-grant correction",
        "before_ledger_sha256": sha(old_bytes), "after_ledger_sha256": sha(new_bytes),
        "before_index_sha256": sha(old_index_bytes), "after_index_sha256": sha(new_index_bytes),
        "unchanged_other_ledger_count": len(old_rows) - 1,
        "unchanged_detail_file_count": len(new_index["detail_records"]),
        "source_archive_unchanged": new["source_archive"]["sha256"],
        "binary_profiles_unchanged": True, "native_definition_evidence_unchanged": True,
        "consumed_evidence_unchanged": True,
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
