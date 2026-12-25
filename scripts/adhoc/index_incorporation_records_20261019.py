#!/usr/bin/env python3
"""Index bounded incorporated-source investigation records for #1457.

Purpose: check declared coverage and bind the package ledgers and compressed details.
Inputs: fixed set of 21 JSON ledgers and six gzip details in --records-dir.
Output: one new JSON inventory; investigation coverage is not source/legal completeness.
Date: 2026-10-19. No candidate execution, downloads or mutation of input records.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path
from typing import Any

LINUX = "linux-aarch64-cp313"
MACOS = "macos-arm64-cp313"
COMBINED = ("charset-normalizer", "contourpy", "duckdb", "fonttools", "highspy", "kiwisolver", "matplotlib", "pandas", "pillow", "pydantic-core", "pyyaml", "rapidfuzz", "rpds-py", "statsmodels", "wrapt")
NUMERICAL = ("numpy", "scipy", "scikit-learn")
EXPECTED = {f"{name}.json": (name, (LINUX, MACOS)) for name in COMBINED} | {
    f"{name}-{suffix}.json": (name, (profile,))
    for name in NUMERICAL for suffix, profile in (("linux", LINUX), ("macos", MACOS))
}
DETAILS = {f"{name}-linux.json": f"{name}-linux-build-details.json.gz" for name in NUMERICAL} | {
    f"{name}-macos.json": f"{name}-macos-details.json.gz" for name in NUMERICAL
}
ALIASES = {
    LINUX: LINUX, "linux-arm64": LINUX, "linux-arm64-cp313-candidate": LINUX,
    MACOS: MACOS, "macos-arm64": MACOS, "macos-arm64-cp313-candidate": MACOS,
}


def sha(data: bytes) -> str:
    """Hash exactly the retained bytes."""
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys rather than accepting the last conflicting value."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(data: bytes) -> dict[str, Any]:
    result = json.loads(data, object_pairs_hook=unique_object)
    if not isinstance(result, dict) or not result:
        raise ValueError("Expected nonempty JSON object")
    return result


def profile_names(record: dict[str, Any]) -> tuple[str, ...]:
    """Normalize the documented profile encodings, rejecting unknown or duplicate claims."""
    fields = [name for name in ("profile", "profiles", "binary_profiles") if name in record]
    if len(fields) != 1:
        raise ValueError("Missing or ambiguous profile field")
    value = record[fields[0]]
    names: list[Any]
    if isinstance(value, str):
        names = [value]
    elif isinstance(value, dict):
        names = list(value)
    elif isinstance(value, list):
        names = [item.get("profile") if isinstance(item, dict) else item for item in value]
    else:
        raise ValueError("Invalid profile representation")
    if not names or any(not isinstance(name, str) or name not in ALIASES for name in names):
        raise ValueError("Unknown or empty profile set")
    normalized = tuple(ALIASES[name] for name in names)
    if len(normalized) != len(set(normalized)):
        raise ValueError("Duplicate profile coverage")
    return normalized


def build_index(directory: Path) -> dict[str, Any]:
    """Verify a fixed investigation inventory without inferring evidence completeness."""
    expected_files = set(EXPECTED) | set(DETAILS.values())
    found = {str(path.relative_to(directory)) for path in directory.rglob("*") if path.is_file() and path.name.endswith((".json", ".json.gz"))}
    if found != expected_files:
        raise ValueError(f"Evidence file inventory mismatch: missing={sorted(expected_files-found)}; unexpected={sorted(found-expected_files)}")
    ledger_records, detail_records = [], []
    coverage: set[tuple[str, str]] = set()
    for filename, (package, profiles) in sorted(EXPECTED.items()):
        path = directory / filename
        if path.is_symlink():
            raise ValueError("Input record symlink refused")
        payload = path.read_bytes()
        record = read_json(payload)
        declared = record.get("package")
        if not isinstance(declared, str) or re.sub(r"[-_.]+", "-", declared.lower()) != package:
            raise ValueError(f"Wrong package in {filename}")
        actual_profiles = profile_names(record)
        if set(actual_profiles) != set(profiles):
            raise ValueError(f"Wrong profile coverage in {filename}")
        for profile in profiles:
            pair = (package, profile)
            if pair in coverage:
                raise ValueError("Duplicate package/profile coverage")
            coverage.add(pair)
        ledger_records.append({"file": filename, "package": package, "profiles": list(profiles), "sha256": sha(payload), "bytes": len(payload), "coverage_meaning": "covered by this investigation; remaining evidence gaps are recorded in the ledger"})
        if filename in DETAILS:
            detail_name = DETAILS[filename]
            declaration = record.get("details", {})
            if declaration.get("file") != detail_name:
                raise ValueError("Wrong compressed detail binding")
            detail_path = directory / detail_name
            if detail_path.is_symlink():
                raise ValueError("Detail symlink refused")
            compressed = detail_path.read_bytes()
            if sha(compressed) != declaration.get("sha256"):
                raise ValueError("Compressed detail checksum mismatch")
            unpacked = gzip.decompress(compressed)
            if sha(unpacked) != declaration.get("uncompressed_sha256"):
                raise ValueError("Uncompressed detail checksum mismatch")
            read_json(unpacked)
            detail_records.append({"file": detail_name, "owner": filename, "package": package, "profile": profiles[0], "sha256": sha(compressed), "bytes": len(compressed), "uncompressed_sha256": sha(unpacked)})
    return {
        "schema_version": 1, "issue": 1457, "date": "2026-10-19",
        "package_count": len({package for package, _ in coverage}), "investigated_profile_count": len(coverage),
        "coverage_definition": "One retained Linux ARM64 and one retained macOS ARM64 candidate profile for each compiled package. This counts investigation records, not complete incorporated-source closure.",
        "ledger_records": ledger_records, "detail_records": detail_records,
        "inventory_search": "Path.rglob over the complete records directory, including ignored and hidden files; unexpected JSON/gzip records fail.",
        "exact_static_source_completeness_asserted": False, "legal_clearance_asserted": False,
        "generator_sha256": sha(Path(__file__).read_bytes()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    result = build_index(args.records_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"Indexed {result['package_count']} packages / {result['investigated_profile_count']} investigated profiles")


if __name__ == "__main__":
    main()
