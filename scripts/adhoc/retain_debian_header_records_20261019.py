#!/usr/bin/env python3
"""Retain Debian correlation receipts and exact notices (#1457, 2026-10-19).

Inputs: independently checked v2 recovery receipts and their notice text copies.
Outputs: new package directories and a final SHA256 index; excludes header data,
binary packages and source archives. Does not alter third-party notice bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any


PACKAGES = {"libc6-dev": "libc6-dev", "libclang-common-19-dev": "libclang-common-19-dev",
            "linux-libc-dev": "linux-libc-dev", "libstdc++-14-dev": "libstdcxx-14-dev"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def notice_path(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Unsafe notice path")
    target = root.joinpath(*path.parts)
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Notice escapes source directory")
    return target


def payloads(raw_root: Path, package: str, review: dict[str, Any]) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Check every selected copy before writing any output for a package."""
    directory = raw_root / PACKAGES[package]
    receipt_bytes = (directory / "receipt.json").read_bytes()
    receipt = json.loads(receipt_bytes)
    review_row, = [row for row in review["records"] if row["package"] == package]
    if (review_row["receipt_sha256"] != sha(receipt_bytes) or receipt["package"] != package
            or receipt["historical_header_byte_equality_asserted"] is not False
            or receipt["legal_clearance_asserted"] is not False):
        raise ValueError("Receipt differs from independently checked package")
    files = {"receipt.json": receipt_bytes}
    notices = [("notices/" + row["path"], row) for row in receipt["binary_copyright_files"]]
    notices.extend(("source-notices/" + row["path"], row) for source in receipt["source_files"]
                   for row in source.get("notice_files", []))
    if not notices:
        raise ValueError("No bound copyright notices")
    for relative, record in notices:
        data = notice_path(directory, relative).read_bytes()
        if sha(data) != record["sha256"] or len(data) != record["bytes"]:
            raise ValueError("Notice copy hash/size mismatch")
        if relative in files:
            raise ValueError("Duplicate notice identity")
        files[relative] = data
    return files, receipt


def retain(raw_root: Path, output: Path, package: str, review_path: Path) -> dict[str, Any]:
    """Append one new verified package, refusing overwrite and unverified notices."""
    if package not in PACKAGES:
        raise ValueError("Unsupported package")
    destination = output / package
    if destination.exists():
        raise FileExistsError(destination)
    if (output / "index.json").exists():
        raise ValueError("Retention already finalized")
    files, receipt = payloads(raw_root, package, json.loads(review_path.read_bytes()))
    for relative, data in files.items():
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        if path.read_bytes() != data:
            raise ValueError("Retained notice bytes differ after writing")
    return {"package": package, "files": len(files), "receipt_sha256": sha(files["receipt.json"]),
            "source_package": receipt["source_package"]}


def finalize(raw_root: Path, output: Path, review_path: Path, worktree: Path) -> dict[str, Any]:
    """Recheck all four complete retained sets before creating their index."""
    if {path.name for path in output.iterdir() if path.is_dir()} != set(PACKAGES):
        raise ValueError("Incomplete or unexpected package set")
    source_root = str(raw_root.resolve().relative_to(worktree.resolve()))
    review_bytes = review_path.read_bytes()
    review = json.loads(review_bytes)
    packages = {}
    for package, directory in PACKAGES.items():
        files, receipt = payloads(raw_root, package, review)
        present = {str(path.relative_to(output / package)) for path in (output / package).rglob("*") if path.is_file()}
        if present != set(files):
            raise ValueError("Retained file set differs from exact receipt/notice allowlist")
        records = []
        for relative, data in files.items():
            retained_path = output / package / relative
            if retained_path.read_bytes() != data:
                raise ValueError("Retained file hash mismatch")
            records.append({"file": f"{package}/{relative}", "source_relative_path": f"{directory}/{relative}",
                            "sha256": sha(data), "bytes": len(data)})
        packages[package] = {"version": receipt["retained_version"], "architecture": receipt["architecture"],
                             "source_package": receipt["source_package"], "files": records,
                             "matched_external_headers_count": len(receipt["matched_external_headers"])}
    result = {"schema": "mga-debian-header-record-retention-v1", "issue": 1457, "date": "2026-10-19",
              "source_root": source_root, "packages": packages,
              "independent_review": {"source": str(review_path.resolve().relative_to(worktree.resolve())),
                                     "sha256": sha(review_bytes), "helper_sha256": review["helper_sha256"]},
              "retention_helper_sha256": sha(Path(__file__).read_bytes()),
              "scope": "Exact recovery receipts and unmodified binary/source copyright text; no header payload or package/source archive copied.",
              "limits": "Package/version correlation only. Original installed header bytes and final compiled inclusion are unverified; original upstream source archives were not downloaded; PGP signatures were not verified."}
    with (output / "index.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, default=Path("."))
    parser.add_argument("--package", choices=sorted(PACKAGES))
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    if args.finalize:
        if args.package is not None:
            parser.error("finalize does not accept a package")
        result = finalize(args.raw_root, args.output_root, args.review, args.worktree)
    else:
        if args.package is None:
            parser.error("retention requires a package")
        result = retain(args.raw_root, args.output_root, args.package, args.review)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
