#!/usr/bin/env python3
"""Reproduce incomplete CPP inventory acceptance for #1457/#1461, 2026-10-19.

Inputs: exact retained CPP receipts/wheels and committed package ledgers.
Outputs: new owned scratch copies, generator stdout/stderr, and a review receipt.
Only receipt copies are altered; no candidate binary is executed or imported.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from audit_upstream_binary_evidence_20261019 import inspect_wheel


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: Any) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def wheel_path(root: Path, profile: str, filename: str) -> Path:
    directory = ("tmp/publication-upstream-review-20261015/wheels" if profile.startswith("linux")
                 else "tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels")
    return root / directory / filename


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expect-rejection", action="store_true",
                        help="Require every altered inventory to fail without writing a ledger")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    generator = args.worktree / "scripts/adhoc/summarize_cpp_component_selection_20261019.py"
    committed_checks = []
    for package in ("duckdb", "matplotlib", "pillow"):
        ledger_path = args.worktree / f"provenance/license_audit/20261019/incorporation/{package}.json"
        ledger = json.loads(ledger_path.read_bytes())
        profile_items = (list(ledger["profiles"].items()) if package == "pillow"
                         else [(item["profile"], item) for item in ledger["profiles"]])
        for name, profile in profile_items:
            wheel = wheel_path(args.evidence_root, name, profile["wheel"])
            expected_hash = profile["sha256"] if package == "pillow" else profile["wheel_sha256"]
            if sha(wheel) != expected_hash:
                raise ValueError("committed wheel hash mismatch")
            expected = (profile["native_members_verified"] if package == "pillow"
                        else [{"path": item["member"], "sha256": item["sha256"]}
                              for item in profile["native_members"]])
            check = inspect_wheel(wheel, expected)
            if check["status"] != "pass":
                raise ValueError(f"committed native inventory incomplete: {package}/{name}")
            committed_checks.append({"package": package, "profile": name,
                                     "ledger_sha256": sha(ledger_path), "wheel_sha256": sha(wheel), **check})

    raw = args.worktree / "tmp/incorporation-cpp/matplotlib-v1"
    original = json.loads((raw / "receipt.json").read_bytes())
    mutations = {}
    mutations["empty-profiles"] = deepcopy(original)
    mutations["empty-profiles"]["binary_profiles"] = []
    mutations["one-profile"] = deepcopy(original)
    mutations["one-profile"]["binary_profiles"] = original["binary_profiles"][:1]
    mutations["empty-native-members"] = deepcopy(original)
    mutations["empty-native-members"]["binary_profiles"][0]["native_members"] = []
    mutations["missing-native-member"] = deepcopy(original)
    mutations["missing-native-member"]["binary_profiles"][0]["native_members"].pop()
    cases = []
    for case, receipt in mutations.items():
        destination = args.output_dir / case
        destination.mkdir()
        copied_raw = destination / "raw"
        copied_raw.mkdir()
        for path in raw.iterdir():
            if path.name != "receipt.json":
                (copied_raw / path.name).symlink_to(path.resolve(), target_is_directory=path.is_dir())
        write_new(copied_raw / "receipt.json", receipt)
        command = [sys.executable, str(generator), "--evidence-root", str(args.evidence_root),
                   "--raw", str(copied_raw), "--package", "matplotlib",
                   "--output", str(destination / "ledger.json"),
                   "--derived-dir", str(destination / "derived")]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        (destination / "stdout.txt").write_text(result.stdout)
        (destination / "stderr.txt").write_text(result.stderr)
        output = json.loads((destination / "ledger.json").read_bytes()) if (destination / "ledger.json").exists() else None
        cases.append({"case": case, "command": command, "returncode": result.returncode,
                      "emitted_scope": output["scope"] if output else None,
                      "emitted_profiles": {p["profile"]: len(p["native_members"]) for p in output["profiles"]} if output else None})
        if args.expect_rejection and (result.returncode == 0 or output is not None):
            raise ValueError(f"altered inventory was not refused without a ledger: {case}")
        if not args.expect_rejection and case == "empty-profiles" and result.returncode != 0:
            raise ValueError("canary did not reproduce; stop rather than continue the batch")
    report = {"reviewed_generator_sha256": sha(generator), "script_sha256": sha(Path(__file__)),
              "retained_receipt_sha256": sha(raw / "receipt.json"),
              "expected_rejection": args.expect_rejection,
              "committed_native_inventory_checks": committed_checks, "mutation_cases": cases}
    write_new(args.output_dir / "review.json", report)
    print(json.dumps({"committed_native_counts": [{"package": row["package"], "profile": row["profile"], "verified": row["verified_members"]} for row in committed_checks], "cases": cases}, indent=2))


if __name__ == "__main__":
    main()
