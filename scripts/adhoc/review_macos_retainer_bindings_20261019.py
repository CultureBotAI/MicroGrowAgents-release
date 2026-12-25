#!/usr/bin/env python3
"""Probe macOS retained patch-receipt binding for #1465; 2026-10-19.

Inputs: an existing raw evidence root, retainer, worktree and exact wheel root.
Outputs: a new owned fixture/packet/review JSON with one synthetic receipt field.
Original evidence is referenced read-only and never changed. No network, candidate
execution, installation, rebuild or source/binary substitution occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


def main() -> None:
    """Change only the derived patch digest and check whether retention refuses."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helper", type=Path, required=True)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    raw = args.output / "raw"
    raw.mkdir()
    for original in args.raw_root.iterdir():
        if original.name != "openmp-source-final":
            (raw / original.name).symlink_to(original.resolve(), target_is_directory=original.is_dir())
            continue
        destination = raw / original.name
        destination.mkdir()
        for child in original.iterdir():
            if child.name != "receipt.json":
                (destination / child.name).symlink_to(child.resolve(), target_is_directory=child.is_dir())
            else:
                receipt = json.loads(child.read_bytes())
                receipt["declared_patch"]["sha256"] = "0" * 64
                (destination / child.name).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    spec = importlib.util.spec_from_file_location("reviewed_retainer", args.helper)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = {
        "issue": 1465,
        "review_helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reviewed_helper_sha256": hashlib.sha256(args.helper.read_bytes()).hexdigest(),
        "mutation": "source receipt declared_patch.sha256 only",
        "network_performed": False,
        "candidate_executed": False,
    }
    packet = args.output / "packet"
    try:
        module.retain(raw, args.evidence_root, args.worktree, packet)
    except ValueError as error:
        report.update({"accepted": False, "refusal": str(error)})
    else:
        summary = json.loads((packet / "summary.json").read_bytes())
        actual_patch = (packet / "source-records/darwin_arm64.patch").read_bytes()
        report.update({"accepted": True,
                       "reported_patch_sha256": summary["source_identity"]["patch"]["sha256"],
                       "actual_patch_sha256": hashlib.sha256(actual_patch).hexdigest()})
    with (args.output / "review.json").open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
