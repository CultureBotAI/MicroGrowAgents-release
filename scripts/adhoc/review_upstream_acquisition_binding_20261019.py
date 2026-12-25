#!/usr/bin/env python3
"""Probe acquisition receipt guards; #1457, 2026-10-19.

Inputs: current passive verifier and a complete retained inventory packet.
Outputs: exclusive review directory with copied/mutated packets and review.json.
No source packet changes, network access or candidate execution.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

from scripts.adhoc import build_upstream_acquisition_inventory_20261019 as audit


def main() -> int:
    """Check real verifier refusals without changing implementation or source evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_receipt_hash = audit.file_digest(args.packet / "receipt.json")
    baseline = audit.verify_packet(args.repo_root, args.packet)
    audit.fresh_output(args.output)
    cases: list[dict[str, object]] = []
    for kind in (
        "receipt_symlink",
        "consumed_hash",
        "input_check_claim",
        "execution_claim",
        "network_claim",
        "partial_mode",
    ):
        packet = args.output / kind
        shutil.copytree(args.packet, packet)
        path = packet / "receipt.json"
        receipt = json.loads(path.read_bytes())
        if kind == "receipt_symlink":
            external = args.output / "outside-packet-receipt.json"
            path.rename(external)
            path.symlink_to(external.resolve())
        else:
            if kind == "consumed_hash":
                first = next(iter(receipt["consumed_inputs"]))
                receipt["consumed_inputs"][first] = "0" * 64
            elif kind == "input_check_claim":
                receipt["input_hashes_unchanged_after_inspection"] = False
            elif kind == "execution_claim":
                receipt["candidate_code_executed"] = True
            elif kind == "network_claim":
                receipt["network_accessed"] = True
            else:
                receipt["mode"] = "canary"
            path.write_bytes(audit.encoded(receipt))
        try:
            result = audit.verify_packet(args.repo_root, packet)
        except (ValueError, OSError) as error:
            cases.append({"case": kind, "refused": True, "error": str(error)})
        else:
            cases.append({"case": kind, "refused": False, "result": result})
    report = {
        "issue": 1457,
        "helper_sha256": audit.file_digest(Path(audit.__file__)),
        "review_helper_sha256": audit.file_digest(Path(__file__)),
        "source_receipt_sha256": source_receipt_hash,
        "source_receipt_unchanged": audit.file_digest(args.packet / "receipt.json")
        == source_receipt_hash,
        "baseline": baseline,
        "cases": cases,
    }
    (args.output / "review.json").write_bytes(audit.encoded(report))
    print(json.dumps({item["case"]: item["refused"] for item in cases}, sort_keys=True))
    return 0 if all(item["refused"] for item in cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
