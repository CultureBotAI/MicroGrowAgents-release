#!/usr/bin/env python3
"""Probe macOS OpenMP package substitution refusal for #1465; 2026-10-19.

Inputs: the local audit helper and retained exact wheel/evidence root. Outputs:
a new owned directory with a synthetic package/receipt and review JSON. The
synthetic package contains only the retained runtime, not its original package
metadata. No network, native execution, installation or real-source overwrite.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import zipfile


def main() -> None:
    """Check whether a replacement receipt alone can name a fabricated package."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helper", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("reviewed_mac_helper", args.helper)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    wheel = args.evidence_root / module.WHEEL_DIRECTORY / module.WHEEL
    assert hashlib.sha256(wheel.read_bytes()).hexdigest() == module.WHEEL_SHA256
    with zipfile.ZipFile(wheel) as archive:
        runtime = archive.read(module.LIBOMP)
    assert hashlib.sha256(runtime).hexdigest() == module.LIBOMP_SHA256
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:bz2") as archive:
        member = tarfile.TarInfo("lib/libomp.dylib")
        member.size = len(runtime)
        archive.addfile(member, io.BytesIO(runtime))
    payload = buffer.getvalue()
    (args.output / PurePosixPath(module.OPENMP_PACKAGE).name).write_bytes(payload)
    receipt = {"package_identity": {"md5": hashlib.md5(payload).hexdigest(),
                                    "sha256": hashlib.sha256(payload).hexdigest(),
                                    "bytes": len(payload)}}
    receipt_path = args.output / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n")
    comparison_dir = args.output / "comparison"
    comparison_dir.mkdir()
    report = {
        "issue": 1465,
        "review_helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reviewed_helper_sha256": hashlib.sha256(args.helper.read_bytes()).hexdigest(),
        "synthetic_package_sha256": hashlib.sha256(payload).hexdigest(),
        "synthetic_package_members": ["lib/libomp.dylib"],
        "network_performed": False,
        "candidate_executed": False,
    }
    try:
        result = module.compare_recovered_runtime(
            receipt_path, args.evidence_root, args.worktree, comparison_dir
        )
    except ValueError as error:
        report.update({"accepted": False, "refusal": str(error)})
    else:
        report.update({"accepted": True,
                       "whole_files_identical": result["comparison"]["whole_files_identical"]})
    with (args.output / "review.json").open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
