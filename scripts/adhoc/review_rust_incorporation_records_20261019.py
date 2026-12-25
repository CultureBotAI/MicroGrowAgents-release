#!/usr/bin/env python3
"""Independent read-only review of Rust ledger bindings for #1457, 2026-10-19.

Inputs: owned worktree Rust ledgers, raw receipts, retained exact wheel archives.
Output: new JSON review checks. Does not execute/import audited packages or edit inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checks = []
    for package, folder in (("pydantic-core", "pydantic-evidence"), ("rpds-py", "rpds-canary")):
        ledger_path = args.worktree / f"provenance/license_audit/20261019/incorporation/{package}.json"
        ledger = json.loads(ledger_path.read_bytes())
        raw = json.loads((args.worktree / "tmp/incorporation-rust" / folder / "summary.json").read_bytes())
        raw_wheels = {Path(item["path"]).name: item for item in raw["wheels"]}
        refs = 0
        native_count = 0
        for wheel in ledger["wheels"]:
            raw_wheel = raw_wheels[wheel["filename"]]
            wheel_path = Path(raw_wheel["path"])
            assert sha(wheel_path.read_bytes()) == wheel["sha256"] == raw_wheel["sha256"]
            with zipfile.ZipFile(wheel_path) as archive:
                for native in wheel["native_members"]:
                    data = archive.read(native["member"])
                    assert sha(data) == native["sha256"]
                    native_count += 1
                    assert ledger["compiler_and_runtime"]["source_revision"] in native["compiler_source_commits"]
                    for reference in native["rust_source_references"]:
                        text = reference["text"].encode()
                        start = reference["offset"]
                        assert data[start:start + len(text)] == text
                        refs += 1
        for record in ledger["source_records"] + ledger["local_evidence_records"]:
            assert sha((args.worktree / record["retained_path"]).read_bytes()) == record["sha256"]
        raw_crates = {(item["name"], item["version"]): item for item in raw["crates"]}
        for component in ledger["package_components"]:
            crate = raw_crates[(component["name"], component["version"])]
            assert component["source_archive_sha256"] == crate["archive_sha256"]
            for target in component["selected_for_targets"].values():
                assert target["version"] == component["version"]
                assert target["roles"], f"selected crate without graph role: {component['name']}"
        checks.append({"package": package, "ledger_sha256": sha(ledger_path.read_bytes()),
                       "native_hashes_verified": native_count, "embedded_reference_offsets_verified": refs,
                       "source_and_local_records_verified": len(ledger["source_records"]) + len(ledger["local_evidence_records"]),
                       "crate_version_graph_parity_verified": len(raw_crates), "status": "pass"})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump({"checks": checks, "reviewer_script_sha256": sha(Path(__file__).read_bytes())}, stream, indent=2)
        stream.write("\n")
    print(json.dumps(checks))


if __name__ == "__main__":
    main()
