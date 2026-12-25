#!/usr/bin/env python3
"""Retain exact Linux lineage outputs compactly (#1457/#1463, 2026-10-19).

Inputs: verified raw lineage reports, receipts and current helper source hashes.
Outputs: deterministic gzip reports, unchanged receipts and a final hash index.
No native execution, new analysis, network access or input modification occurs.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
from typing import Any


PACKAGES = {"numpy", "scipy", "scikit-learn"}
JOIN_HELPER = "join_linux_link_lineage_20261019.py"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def deterministic_gzip(data: bytes) -> bytes:
    """Omit time/name/platform variability from gzip metadata."""
    stream = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as compressed:
        compressed.write(data)
    return stream.getvalue()


def validate(raw: bytes, receipt_bytes: bytes, package: str, helpers: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Recheck source bytes and helper identities before retaining or indexing."""
    if package not in PACKAGES:
        raise ValueError("Unsupported lineage package")
    receipt = json.loads(receipt_bytes)
    if receipt["result"] != f"{package}-link-lineage.json" or receipt["sha256"] != sha(raw):
        raise ValueError("Raw result hash/name differs from receipt")
    report = json.loads(raw)
    if (report["package"], report["profile"], report["schema"]) != (package, "linux-aarch64-cp313", "mga-linux-link-lineage-v1"):
        raise ValueError("Unexpected lineage package/profile/schema")
    if (receipt["summary"] != report["summary"]
            or receipt["observed_files_unchanged_after_read"] != report["observed_files_unchanged_after_read"]
            or receipt["helper_sha256"] != report["helper_sha256"]):
        raise ValueError("Receipt/report metadata mismatch")
    fingerprints = {JOIN_HELPER: report["helper_sha256"], **report["helper_dependencies"]}
    for name, expected in fingerprints.items():
        if Path(name).name != name or name in {"", ".", ".."} or not (helpers / name).resolve().is_relative_to(helpers.resolve()):
            raise ValueError("Unsafe helper identity")
        if sha((helpers / name).read_bytes()) != expected:
            raise ValueError("Result helper fingerprint differs from current source")
    return report, fingerprints


def retain_package(source: Path, output: Path, package: str, helpers: Path) -> dict[str, Any]:
    """Canary or append one new package without overwriting any retained artifact."""
    destination = output / package
    if destination.exists():
        raise FileExistsError(destination)
    if (output / "index.json").exists():
        raise ValueError("Finalized retention cannot be appended")
    raw = (source / f"{package}-link-lineage.json").read_bytes()
    receipt = (source / "receipt.json").read_bytes()
    report, fingerprints = validate(raw, receipt, package, helpers)
    packed = deterministic_gzip(raw)
    if gzip.decompress(packed) != raw:
        raise ValueError("Compressed result does not round-trip exactly")
    destination.mkdir(parents=True, exist_ok=False)
    for name, payload in ((f"{package}-link-lineage.json.gz", packed), ("receipt.json", receipt)):
        with (destination / name).open("xb") as stream:
            stream.write(payload)
        if (destination / name).read_bytes() != payload:
            raise ValueError("Retained bytes differ after writing")
    return {"package": package, "compressed_sha256": sha(packed), "uncompressed_sha256": sha(raw),
            "receipt_sha256": sha(receipt), "summary": report["summary"], "helper_fingerprints": fingerprints}


def finalize(output: Path, helpers: Path) -> dict[str, Any]:
    """Verify all retained packages before exclusively writing their shared index."""
    actual = {path.name for path in output.iterdir() if path.is_dir()}
    if actual != PACKAGES:
        raise ValueError("Retained package set is incomplete or unexpected")
    packages: dict[str, Any] = {}
    common_fingerprints = None
    for package in sorted(PACKAGES):
        directory = output / package
        name = f"{package}-link-lineage.json.gz"
        if {path.name for path in directory.iterdir()} != {name, "receipt.json"}:
            raise ValueError("Unexpected retained package artifact set")
        packed = (directory / name).read_bytes()
        receipt = (directory / "receipt.json").read_bytes()
        raw = gzip.decompress(packed)
        report, fingerprints = validate(raw, receipt, package, helpers)
        if deterministic_gzip(raw) != packed:
            raise ValueError("Compression metadata is not deterministic")
        if common_fingerprints is None:
            common_fingerprints = fingerprints
        elif common_fingerprints != fingerprints:
            raise ValueError("Mixed helper revisions across retained package reports")
        packages[package] = {"file": f"{package}/{name}", "compressed_sha256": sha(packed),
                             "compressed_bytes": len(packed), "uncompressed_sha256": sha(raw), "uncompressed_bytes": len(raw),
                             "receipt": f"{package}/receipt.json", "receipt_sha256": sha(receipt),
                             "summary": report["summary"], "observed_files_unchanged_after_read": report["observed_files_unchanged_after_read"]}
    result = {"schema": "mga-retained-linux-link-lineage-v1", "date": "2026-10-19", "issues": [1457, 1463],
              "profile": "linux-aarch64-cp313", "packages": packages,
              "analysis_helper_fingerprints": common_fingerprints,
              "retention_helper_sha256": sha(Path(__file__).read_bytes()),
              "scope": "Exact raw JSON serialized bytes retained; no reserialization or scientific rerun.",
              "limits": "Historical recipe inputs are distinguished from prerequisites. Archive extraction, final section survival and original external-header byte equality remain unresolved."}
    with (output / "index.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--package", choices=sorted(PACKAGES))
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    if args.finalize:
        if args.source_dir is not None or args.package is not None:
            parser.error("finalize does not accept a source or package")
        result = finalize(args.output_root, Path(__file__).parent)
    else:
        if args.source_dir is None or args.package is None:
            parser.error("retention requires a source directory and package")
        result = retain_package(args.source_dir, args.output_root, args.package, Path(__file__).parent)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
