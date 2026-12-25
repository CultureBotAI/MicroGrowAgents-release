#!/usr/bin/env python3
"""Recover exact macOS publication wheel identities without installing binaries.

Purpose/issue/date: upstream binary-source audit #1457, 2026-10-19.
Inputs: read-only retained macOS native audit, PyPI JSON, and preserved wheels.
Outputs: a NEW directory with wheels, metadata/notices, native comparisons and receipt.
Native identity does not establish exhaustive static-source or license clearance.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import ssl
import sys
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version


AUDIT_PATH = Path("provenance/license_alternatives/20261014-migration/candidate-environment-audit.json")
METADATA_DIR = Path("provenance/license_alternatives/20261015-upstream-review/pypi")
BUNDLE_MANIFEST = Path("provenance/license_alternatives/20261014-release-candidate/local-bundle.json")
RETAINED_WHEEL_DIRS = (
    Path("tmp/publication-upstream-review-20261015/wheels"),
    Path("tmp/publication-release-candidate-20261014/source/wheels"),
)
NATIVE_MAGIC = {
    b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe",
    b"\xbe\xba\xfe\xca", b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca",
}


def sha256(content: bytes) -> str:
    """Hash bytes actually inspected, rather than reopening a mutable input."""
    return hashlib.sha256(content).hexdigest()


def hash_file(path: Path) -> str:
    """Hash a retained artifact without interpreting or executing it."""
    with path.open("rb") as stream:
        hasher = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
        return hasher.hexdigest()


def native_member(path: str, prefix: bytes) -> bool:
    """Detect named native libraries and extensionless binary/archive members."""
    return (
        prefix[:4] in NATIVE_MAGIC or prefix.startswith((b"MZ", b"!<arch>\n", b"!<thin>\n"))
        or bool(re.search(r"\.(?:so(?:\.[^/]+)?|dylib|dll|pyd|a|o|obj|lib|exe)$", path.lower()))
    )


def installed_path(member: str) -> str:
    """Map wheel platlib/purelib relocation to the audited site-packages path."""
    path = PurePosixPath(member)
    if path.is_absolute() or ".." in path.parts or "\\" in member:
        raise ValueError(f"Unsafe wheel member: {member}")
    if len(path.parts) >= 3 and path.parts[0].endswith(".data") and path.parts[1] in {"platlib", "purelib"}:
        return str(PurePosixPath(*path.parts[2:]))
    return str(path)


def compare_wheel(wheel_path: Path, expected: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare the complete native membership, including extras absent from the audit."""
    required = {row["path"]: row["sha256"] for row in expected}
    if len(required) != len(expected) or not all(re.fullmatch(r"[0-9a-f]{64}", sha) for sha in required.values()):
        raise ValueError("Duplicate paths or invalid SHA256 in native audit")
    actual: dict[str, dict[str, str]] = {}
    notices: list[dict[str, str]] = []
    metadata: list[dict[str, str]] = []
    seen: set[str] = set()
    with zipfile.ZipFile(wheel_path) as wheel:
        for entry in wheel.infolist():
            if entry.is_dir():
                continue
            path = installed_path(entry.filename)
            if path in seen:
                raise ValueError(f"Duplicate installed path in wheel: {path}")
            seen.add(path)
            with wheel.open(entry) as stream:
                prefix = stream.read(8)
                is_native = native_member(path, prefix) or path in required
                base = PurePosixPath(path).name.lower()
                is_notice = any(word in base for word in ("license", "copying", "notice", "copyright"))
                is_metadata = ".dist-info/" in path and base in {"metadata", "wheel", "record"}
                if not (is_native or is_notice or is_metadata):
                    continue
                hasher = hashlib.sha256(prefix)
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(chunk)
                record = {"member": entry.filename, "path": path, "sha256": hasher.hexdigest()}
                if is_native:
                    actual[path] = record
                if is_notice:
                    notices.append(record)
                if is_metadata:
                    metadata.append(record)
    missing = sorted(set(required) - set(actual))
    extras = sorted(set(actual) - set(required))
    mismatches = [
        {"path": path, "expected_sha256": required[path], "actual_sha256": actual[path]["sha256"]}
        for path in sorted(set(required) & set(actual)) if actual[path]["sha256"] != required[path]
    ]
    return {
        "expected_native_count": len(required), "wheel_native_count": len(actual),
        "matched_native_files": sorted(path for path in required if path in actual and actual[path]["sha256"] == required[path]),
        "missing_native_files": missing, "extra_native_files": extras,
        "hash_mismatches": mismatches,
        "identity_matches": not (missing or extras or mismatches),
        "native_members": [actual[path] for path in sorted(actual)],
        "notices": notices, "metadata": metadata,
    }


def matches_target(filename: str, name: str, version: str) -> bool:
    """Select CPython 3.13 macOS ARM64/universal2 artifacts by parsed tags."""
    parsed_name, parsed_version, _, tags = parse_wheel_filename(filename)
    return parsed_name == canonicalize_name(name) and parsed_version == Version(version) and any(
        tag.interpreter == "cp313" and tag.abi in {"cp313", "abi3"}
        and tag.platform.startswith("macosx_")
        and tag.platform.endswith(("_arm64", "_universal2")) for tag in tags
    )


def matching_candidates(metadata: dict[str, Any], name: str, version: str) -> list[dict[str, Any]]:
    """Require exact metadata identity before selecting platform candidates."""
    info = metadata["info"]
    if canonicalize_name(info["name"]) != canonicalize_name(name) or Version(info["version"]) != Version(version):
        raise ValueError(f"PyPI metadata identity does not match {name} {version}")
    return sorted(
        [row for row in metadata["urls"] if row["packagetype"] == "bdist_wheel" and matches_target(row["filename"], name, version)],
        key=lambda row: ("universal2" in row["filename"], row["filename"]),
    )


def https_download(url: str) -> bytes:
    """Fetch only verified HTTPS; fail without a downgraded TLS fallback."""
    if urlparse(url).scheme != "https":
        raise ValueError(f"Refusing non-HTTPS URL: {url}")
    request = Request(url, headers={"User-Agent": "MGA-publication-binary-audit/20261019"})
    with urlopen(request, timeout=120, context=ssl.create_default_context()) as response:
        if urlparse(response.geturl()).scheme != "https":
            raise ValueError("Refusing download redirected away from HTTPS")
        return response.read()


def write_json(path: Path, value: Any) -> None:
    """Write one new evidence file; existing paths are never replaced."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def write_bytes(path: Path, content: bytes) -> None:
    """Save newly acquired bytes without overwriting any prior artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)


def run(evidence_root: Path, output_dir: Path, *, selected: str | None = None, offline: bool = False,
        wheel_cache: Path | None = None) -> dict[str, Any]:
    """Recover exact binary identities from retained evidence into a new directory."""
    evidence_root = evidence_root.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    inputs: dict[str, str] = {}

    def read_input(path: Path) -> bytes:
        content = path.read_bytes()
        inputs[str(path)] = sha256(content)
        return content

    audit = json.loads(read_input(evidence_root / AUDIT_PATH))
    if not audit["packages"] or not audit["native"]:
        raise ValueError("Refusing empty package or native audit")
    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for native in audit["native"]:
        by_name[canonicalize_name(native["distribution"])].append(native)
    versions: dict[str, str] = {canonicalize_name(row["name"]): row["version"] for row in audit["packages"]}
    names: list[str] = [canonicalize_name(selected)] if selected else sorted(by_name)
    if any(name not in by_name or name not in versions for name in names):
        raise ValueError("Selected package is not present in both package and native audits")
    results: list[dict[str, Any]] = []
    for name in names:
        version = versions[name]
        custom = Version(version).local is not None
        metadata_record: dict[str, Any]
        if custom:
            manifest = json.loads(read_input(evidence_root / BUNDLE_MANIFEST))
            candidates = [{"filename": Path(row["path"]).name, "retained_path": row["path"],
                           "digests": {"sha256": row["sha256"]}}
                          for row in manifest if row["path"].endswith(".whl")
                          and matches_target(Path(row["path"]).name, name, version)]
            metadata_record = {"source": str(BUNDLE_MANIFEST), "custom_build": True}
        else:
            prior = evidence_root / METADATA_DIR / f"{name}-{version}.json"
            metadata_url = f"https://pypi.org/pypi/{name}/{version}/json"
            if prior.is_file():
                content = read_input(prior)
                source = str(prior)
            elif offline:
                raise FileNotFoundError(f"No retained PyPI metadata for {name} {version}")
            else:
                content = https_download(metadata_url)
                source = metadata_url
            write_bytes(output_dir / "pypi" / f"{name}-{version}.json", content)
            candidates = matching_candidates(json.loads(content), name, version)
            metadata_record = {"source": source, "url": metadata_url, "sha256": sha256(content)}
        trials: list[dict[str, Any]] = []
        for candidate in candidates:
            filename = candidate["filename"]
            if Path(filename).name != filename:
                raise ValueError(f"Unsafe wheel filename: {filename}")
            retained_paths = [evidence_root / candidate["retained_path"]] if custom else [evidence_root / path / filename for path in RETAINED_WHEEL_DIRS]
            if wheel_cache is not None:
                retained_paths.append(wheel_cache.resolve() / filename)
            retained = next((path for path in retained_paths if path.is_file()), None)
            if retained is not None:
                wheel_bytes = read_input(retained)
                acquisition = "retained exact filename and SHA256"
            elif offline:
                raise FileNotFoundError(f"No retained compatible wheel: {filename}")
            else:
                wheel_bytes = https_download(candidate["url"])
                acquisition = "HTTPS download, expected SHA256 verified"
            actual_sha = sha256(wheel_bytes)
            if actual_sha != candidate["digests"]["sha256"]:
                raise ValueError(f"Wheel SHA256 mismatch: {filename}")
            wheel_path = output_dir / "wheels" / filename
            write_bytes(wheel_path, wheel_bytes)
            trial = compare_wheel(wheel_path, by_name[name])
            trial.update({"filename": filename, "wheel_sha256": actual_sha, "wheel_size": len(wheel_bytes),
                          "url": candidate.get("url"), "retained_path": str(retained) if retained else None,
                          "acquisition": acquisition, "wheel_path": str(wheel_path.resolve())})
            with zipfile.ZipFile(wheel_path) as wheel:
                for category in ("notices", "metadata"):
                    for index, record in enumerate(trial[category]):
                        target = Path(category) / name / f"{len(trials)}-{index}-{record['sha256'][:16]}.txt"
                        write_bytes(output_dir / target, wheel.read(record["member"]))
                        record["saved_path"] = str(target)
            trials.append(trial)
            if trial["identity_matches"]:
                break
        result = {"name": name, "version": version, "custom_build": custom, "metadata": metadata_record,
                  "compatible_candidates": [row["filename"] for row in candidates], "trials": trials,
                  "identity_matches": any(trial["identity_matches"] for trial in trials)}
        results.append(result)
        print(f"{name} {version}: exact native identity={result['identity_matches']}; trials={len(trials)}", flush=True)
    summary = {"issue": 1457, "scope": "Retained macOS CPython 3.13 ARM64 publication candidate",
               "packages": results, "all_selected_native_identities_matched": all(row["identity_matches"] for row in results),
               "native_files_audited": sum(len(by_name[name]) for name in names),
               "installed_or_executed": False, "static_source_completeness_asserted": False,
               "limits": ["Native identity is relative to the retained macOS installed-file audit.",
                          "Candidate wheel filenames select downloads; all native membership is checked by path, bytes and binary magic.",
                          "A match does not establish upstream static-source completeness or verify publisher signatures.",
                          "Search stops at the first exact native-membership match for each package."]}
    write_json(output_dir / "summary.json", summary)
    write_json(output_dir / "receipt.json", {
        "created_utc": datetime.now(timezone.utc).isoformat(), "python": sys.version,
        "command": sys.argv, "script": str(Path(__file__).resolve()), "script_sha256": hash_file(Path(__file__)),
        "inputs": inputs, "selected_package": selected, "offline": offline,
        "wheel_cache": str(wheel_cache.resolve()) if wheel_cache is not None else None,
        "outputs": {str(path.relative_to(output_dir)): hash_file(path)
                    for path in sorted(output_dir.rglob("*")) if path.is_file()},
    })
    return summary


def main() -> int:
    """Run one-package canaries or the complete audit without modifying prior evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--package")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--wheel-cache", type=Path, help="Read-only prior download directory; all hashes are rechecked")
    arguments = parser.parse_args()
    result = run(arguments.evidence_root, arguments.output_dir, selected=arguments.package,
                 offline=arguments.offline, wheel_cache=arguments.wheel_cache)
    return 0 if result["all_selected_native_identities_matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
