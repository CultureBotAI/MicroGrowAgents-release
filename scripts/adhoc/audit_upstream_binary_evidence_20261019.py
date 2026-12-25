#!/usr/bin/env python3
"""Recheck retained upstream binary/source evidence without executing binaries.

Purpose: independent archive/member integrity and inventory check for issue #1457.
Inputs: retained 2026-10-15 Linux ARM64 review and 2026-10-14 candidate archives.
Outputs: new-directory verification manifest, summary, and consumed-input receipt.
Date: 2026-10-19. This checks evidence integrity, not exhaustive static incorporation
or legal eligibility. No downloads, imports of inspected packages, or database use.
"""

from __future__ import annotations

import argparse
from collections import Counter
import configparser
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
from typing import Any
from urllib.parse import urlparse
import zipfile


REVIEW = "provenance/license_alternatives/20261015-upstream-review"
CACHE = "tmp/publication-upstream-review-20261015"
BUNDLE = "provenance/license_alternatives/20261014-release-candidate/local-bundle.json"
NATIVE_SUFFIXES = {".so", ".dylib", ".pyd", ".dll", ".a", ".o", ".obj", ".lib", ".exe"}
MACH_MAGICS = {
    b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca", b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca",
}


def sha256_file(path: Path) -> str:
    """Hash retained bytes using a bounded buffer."""
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def evidence_path(root: Path, relative: str) -> Path:
    """Refuse absolute paths and references escaping the explicitly selected root."""
    if Path(relative).is_absolute():
        raise ValueError(f"Evidence path must be relative: {relative}")
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Evidence path outside root: {relative}")
    return path


def is_native_member(name: str, prefix: bytes) -> bool:
    """Recognize common native magic and suffixes, conservatively including objects."""
    return (
        prefix.startswith((b"\x7fELF", b"!<arch>\n", b"!<thin>\n", b"MZ"))
        or prefix[:4] in MACH_MAGICS
        or PurePosixPath(name).suffix.lower() in NATIVE_SUFFIXES
        or ".so." in PurePosixPath(name).name.lower()
    )


def inspect_wheel(path: Path, expected: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare every native member with the retained installed inventory, read-only."""
    expected_by_path = {row["path"]: row["sha256"] for row in expected}
    if len(expected_by_path) != len(expected):
        raise ValueError("Duplicate expected native paths")
    actual: dict[str, str] = {}
    native: dict[str, str] = {}
    unsafe: list[str] = []
    with zipfile.ZipFile(path) as wheel:
        names = [member.filename for member in wheel.infolist() if not member.is_dir()]
        duplicates = sorted(name for name, count in Counter(names).items() if count > 1)
        for member in wheel.infolist():
            if member.is_dir():
                continue
            name = member.filename
            if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts:
                unsafe.append(name)
            with wheel.open(member) as stream:
                prefix = stream.read(8)
                if name not in expected_by_path and not is_native_member(name, prefix):
                    continue
                digest = hashlib.sha256(prefix)
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            actual[name] = digest.hexdigest()
            if is_native_member(name, prefix):
                native[name] = actual[name]
    missing = sorted(set(expected_by_path) - set(actual))
    extra = sorted(set(native) - set(expected_by_path))
    mismatched = sorted(name for name in set(expected_by_path) & set(actual)
                        if expected_by_path[name] != actual[name])
    result = {
        "native_members": [{"path": name, "sha256": value} for name, value in sorted(native.items())],
        "expected_members": len(expected_by_path),
        "verified_members": len(expected_by_path) - len(missing) - len(mismatched),
        "missing_members": missing, "mismatched_members": mismatched,
        "extra_native_members": extra, "duplicate_members": duplicates, "unsafe_members": unsafe,
    }
    result["status"] = "fail" if any((missing, extra, mismatched, duplicates, unsafe)) else "pass"
    return result


class EvidenceReader:
    """Track exact metadata bytes used to construct the verification manifest."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.consumed: dict[str, dict[str, Any]] = {}

    def read(self, relative: str) -> Any:
        """Load metadata while retaining its own integrity receipt."""
        return json.loads(self.read_payload(relative))

    def read_payload(self, relative: str) -> bytes:
        """Retain a hash of the exact metadata bytes parsed by the verifier."""
        payload = evidence_path(self.root, relative).read_bytes()
        self.consumed[relative] = {
            "path": relative, "sha256": hashlib.sha256(payload).hexdigest(), "size": len(payload),
        }
        return payload


def single(items: list[Any], description: str) -> Any:
    """Require an unambiguous retained artifact rather than silently choosing one."""
    if len(items) != 1:
        raise ValueError(f"Expected one {description}; found {len(items)}")
    return items[0]


def build_manifest(reader: EvidenceReader, package_filter: str | None) -> dict[str, Any]:
    """Resolve minimal artifact expectations without trusting prior verification flags."""
    scope = reader.read(f"{REVIEW}/scope.json")
    packages = scope["packages"]
    if len(packages) != scope["python_native_distributions"]:
        raise ValueError("Scope package count mismatch")
    if len({package["name"] for package in packages}) != len(packages):
        raise ValueError("Duplicate scope package names")
    if sum(len(package["native_files"]) for package in packages) != scope["native_files"]:
        raise ValueError("Scope native count mismatch")
    selected = [package for package in packages if package_filter is None or package["name"] == package_filter]
    if not selected:
        raise ValueError(f"Unknown canary package: {package_filter}")
    artifacts: list[dict[str, Any]] = []
    for package in selected:
        name = package["name"]
        native = package["native_files"]
        if len(native) != package["native_file_count"]:
            raise ValueError(f"Native member count mismatch: {name}")
        if any(row.get("distribution", name) != name for row in native):
            raise ValueError(f"Native distribution mismatch: {name}")
        source = reader.read(f"{REVIEW}/sources/{name}.json")
        artifacts.append({"kind": "package_source", "package": name,
                          "path": source["archive_path"], "sha256": source["archive_sha256"]})
        if package["custom_build"]:
            bundle = reader.read(BUNDLE)
            prefix = name.replace("-", "_") + "-" + package["version"] + "-"
            match = single([row for row in bundle
                            if "/linux/aarch64/wheels/" in row["path"]
                            and Path(row["path"]).name.startswith(prefix)
                            and row["path"].endswith(".whl")], f"custom wheel for {name}")
            wheel_path, wheel_hash = match["path"], match["sha256"]
        else:
            match = single(reader.read(f"{REVIEW}/wheel-matches/{name}.json")["trials"],
                           f"retained upstream wheel for {name}")
            wheel_path, wheel_hash = f"{CACHE}/wheels/{match['filename']}", match["sha256"]
        artifacts.append({"kind": "custom_wheel" if package["custom_build"] else "upstream_wheel",
                          "package": name, "path": wheel_path, "sha256": wheel_hash,
                          "native_members": [{"path": row["path"], "sha256": row["sha256"]} for row in native]})
    components = reader.read(f"{REVIEW}/native-source-components.json")
    for component in components:
        parents = [value.strip() for value in component["parent"].split(";")]
        if package_filter is not None and package_filter not in parents:
            continue
        if component["name"] == "openblas-0.3.30":
            archive_path = f"tmp/license-linux-20261014/sources/OpenBLAS-{component['commit']}.tar.gz"
        elif component["parent"] == "matplotlib":
            config = configparser.ConfigParser()
            config.read_string(reader.read_payload(
                f"{REVIEW}/source-evidence/matplotlib/subprojects/{component['name']}.wrap"
            ).decode())
            values = config["wrap-file"]
            if values["source_hash"] != component["sha256"]:
                raise ValueError(f"Source wrap hash disagrees with component: {component['name']}")
            archive_path = f"{CACHE}/archives/{values['source_filename']}"
        else:
            archive_path = f"{CACHE}/archives/{Path(urlparse(component['url']).path).name}"
        artifacts.append({"kind": "native_source", "package": component["name"], "path": archive_path,
                          "sha256": component["sha256"],
                          "historical_input_proven": bool(component.get("pinned_hash_verified")),
                          "identity_limit": component.get("limit")})
    crate_summary = reader.read(f"{REVIEW}/crate-summary.json")
    crate_paths = sorted(evidence_path(reader.root, f"{REVIEW}/crates").glob("*.json"))
    if len(crate_paths) != crate_summary["locked_crate_versions"]:
        raise ValueError("Retained crate metadata count differs from locked union")
    for path in crate_paths:
        crate = reader.read(str(path.relative_to(reader.root)))
        if package_filter is not None and package_filter not in crate["parents"]:
            continue
        artifacts.append({"kind": "crate_source", "package": f"{crate['name']}-{crate['version']}",
                          "path": f"{CACHE}/crates/{crate['name']}-{crate['version']}.crate",
                          "sha256": crate["sha256"]})
    return {
        "scope": "Retained Linux ARM64 publication candidate evidence only",
        "package_filter": package_filter,
        "expected_packages": len(selected), "artifacts": artifacts,
        "expected_native_members": sum(package["native_file_count"] for package in selected),
        "original_scope_counts": {"packages": scope["python_native_distributions"], "native_members": scope["native_files"]},
    }


def check_artifact(root: Path, record: dict[str, Any]) -> dict[str, Any]:
    """Rehash archive bytes and inspect wheels, retaining a failure instead of hiding it."""
    result: dict[str, Any] = {key: record[key] for key in ("kind", "package", "path")}
    result["expected_sha256"] = record["sha256"]
    try:
        path = evidence_path(root, record["path"])
        result["sha256"] = sha256_file(path)
        result["size"] = path.stat().st_size
        result["status"] = "pass" if result["sha256"] == record["sha256"] else "fail"
        if result["status"] == "fail":
            result["error"] = "Archive SHA256 differs from retained record"
        if "native_members" in record:
            result["member_check"] = inspect_wheel(path, record["native_members"])
            if result["member_check"]["status"] != "pass":
                result["status"] = "fail"
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
        result.update(status="fail", error=f"{type(error).__name__}: {error}")
    return result


def write_json(path: Path, value: Any) -> None:
    """Write only within the newly created output directory."""
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main(argv: list[str] | None = None) -> int:
    """Run the bounded check; any missing or mismatched evidence returns nonzero."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--package", help="Canary: verify one compiled package and its recorded sources")
    args = parser.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    root = args.evidence_root.resolve()
    reader = EvidenceReader(root)
    results: list[dict[str, Any]] = []
    manifest: dict[str, Any] = {}
    errors: list[str] = []
    try:
        manifest = build_manifest(reader, args.package)
        results = [check_artifact(root, record) for record in manifest["artifacts"]]
    except (OSError, ValueError, KeyError, TypeError, configparser.Error) as error:
        errors.append(f"{type(error).__name__}: {error}")
    passed = not errors and all(result["status"] == "pass" for result in results)
    kinds = Counter(result["kind"] for result in results)
    passed_kinds = Counter(result["kind"] for result in results if result["status"] == "pass")
    summary = {
        "status": "pass" if passed else "fail", "package_filter": args.package,
        "errors": errors, "results": results,
        "passed_artifacts_by_kind": dict(passed_kinds),
        "counts": {**dict(kinds), "artifacts_checked": len(results),
                   "artifacts_failed": sum(result["status"] != "pass" for result in results),
                   "archive_hashes_verified": sum(result.get("sha256") == result["expected_sha256"] for result in results),
                   "native_members_verified": sum(result.get("member_check", {}).get("verified_members", 0) for result in results),
                   "native_members_detected": sum(len(result.get("member_check", {}).get("native_members", [])) for result in results),
                   "extra_native_members_detected": sum(len(result.get("member_check", {}).get("extra_native_members", [])) for result in results)},
        "static_source_completeness_established": False, "legal_clearance_asserted": False,
        "limits": [
            "Matches retained expectations; metadata is fingerprinted, not independently authenticated.",
            "Native magic/suffix screening is conservative, not a proof that all embedded native code is identified.",
            "No rebuild, compiler/header inclusion trace, signature verification, or legal determination.",
            "Matching version-correlated LibYAML bytes does not recover its historical wheel build inputs.",
        ],
    }
    write_json(args.output_dir / "verification-manifest.json", manifest)
    write_json(args.output_dir / "summary.json", summary)
    receipt = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(), "issue": 1457,
        "script": {"path": "scripts/adhoc/audit_upstream_binary_evidence_20261019.py", "sha256": sha256_file(Path(__file__))},
        "python": sys.version, "argv": argv if argv is not None else sys.argv[1:],
        "consumed_metadata": sorted(reader.consumed.values(), key=lambda row: row["path"]),
        "output_hashes": {name: sha256_file(args.output_dir / name)
                          for name in ("verification-manifest.json", "summary.json")},
    }
    write_json(args.output_dir / "receipt.json", receipt)
    print(json.dumps({"status": summary["status"], "counts": summary["counts"], "errors": errors}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
