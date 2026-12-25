#!/usr/bin/env python3
"""Inspect Rust source/build inputs and binary strings for #1457, 2026-10-19.

Inputs: retained, hash-verified pydantic-core/rpds-py sdists, crates and wheels;
fixed upstream GitHub release records. Outputs: exclusive evidence directory
with source/recipe fingerprints and byte-level observations. No candidate code,
build scripts or native modules are executed; this is not a historical build.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tomllib
from typing import Any
from urllib.request import urlopen
import zipfile


PRIOR = Path("provenance/license_alternatives/20261015-upstream-review")
PACKAGES = {
    "pydantic-core": ("2.41.5", "pydantic/pydantic-core", "v2.41.5"),
    "rpds-py": ("0.30.0", "crate-py/rpds", "v0.30.0"),
}


def digest(data: bytes) -> str:
    """Return the SHA256 of inspected bytes."""
    return hashlib.sha256(data).hexdigest()


def save(path: Path, data: bytes) -> None:
    """Create evidence exclusively, without replacing prior observations."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def save_json(path: Path, data: Any) -> None:
    save(path, (json.dumps(data, indent=2, sort_keys=True) + "\n").encode())


def checked(path: Path, expected: str) -> bytes:
    content = path.read_bytes()
    if digest(content) != expected:
        raise ValueError(f"SHA256 mismatch: {path}")
    return content


def source_members(path: Path) -> dict[str, bytes]:
    """Read archive members without extracting potentially unsafe paths."""
    result = {}
    with tarfile.open(path) as archive:
        for member in archive:
            if not member.isfile():
                continue
            parts = Path(member.name).parts
            if not parts or ".." in parts or Path(member.name).is_absolute():
                raise ValueError(f"Unsafe source member: {member.name}")
            relative = "/".join(parts[1:])
            if relative in result:
                raise ValueError(f"Duplicate source member: {relative}")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(member.name)
            result[relative] = stream.read()
    return result


def gh(endpoint: str, output: Path) -> dict[str, Any] | None:
    """Capture an authenticated read-only GitHub request and its result."""
    command = ["gh", "api", endpoint]
    completed = subprocess.run(command, capture_output=True, check=False)
    save_json(output.with_suffix(".request.json"), {
        "command": command, "exit_code": completed.returncode,
        "stderr": completed.stderr.decode(errors="replace"),
    })
    save(output, completed.stdout)
    if completed.returncode:
        return None
    payload = json.loads(completed.stdout)
    if not isinstance(payload, dict):
        raise ValueError(f"GitHub object endpoint returned a non-object: {endpoint}")
    return payload


def retain_remote(url: str, destination: Path) -> dict[str, Any]:
    with urlopen(url, timeout=60) as response:
        data = response.read()
    save(destination, data)
    return {"url": url, "sha256": digest(data), "saved_path": str(destination)}


def inspect_wheel(path: Path, expected: str, output: Path) -> dict[str, Any]:
    """Inspect archive bytes for positive Rust source/compiler references only."""
    checked(path, expected)
    result: dict[str, Any] = {"path": str(path), "sha256": expected, "native_members": [], "metadata": []}
    with zipfile.ZipFile(path) as archive:
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("Duplicate wheel members")
        for member in archive.namelist():
            if member.endswith(("/METADATA", "/WHEEL", "/LICENSE", "/LICENSE.md")):
                data = archive.read(member)
                save(output / "wheel-metadata" / member.replace("/", "__"), data)
                result["metadata"].append({"member": member, "sha256": digest(data)})
            if not member.endswith((".so", ".dylib")):
                continue
            data = archive.read(member)
            references = []
            patterns = (
                rb"/rustc/[0-9a-f]{40}/library/[A-Za-z0-9_./-]+",
                rb"(?:registry/src/[^/\x00\s]+/)?[A-Za-z0-9_-]+-[0-9]+\.[0-9]+\.[0-9]+/(?:src/)?[A-Za-z0-9_./-]+\.rs",
                rb"rustc version [^\x00\n]{1,160}",
            )
            for pattern in patterns:
                for match in re.finditer(pattern, data):
                    references.append({"offset": match.start(), "text": match.group().decode()})
            result["native_members"].append({
                "member": member, "sha256": digest(data),
                "rust_source_references": references,
                "compiler_source_commits": sorted({value.decode() for value in re.findall(rb"/rustc/([0-9a-f]{40})/", data)}),
                "interpretation": "Positive embedded strings identify referenced source paths; absence is not exclusion, and paths alone are not executed-command evidence.",
            })
    return result


def inspect_crates(root: Path, lock: dict[str, Any], output: Path) -> list[dict[str, Any]]:
    """Retain per-crate dependency roles, generated-code hooks and selected licences."""
    rows = []
    for package in lock["package"]:
        if "checksum" not in package:
            continue
        identity = f"{package['name']}-{package['version']}"
        archive = root / "tmp/publication-upstream-review-20261015/crates" / f"{identity}.crate"
        checked(archive, package["checksum"])
        members = source_members(archive)
        manifest = tomllib.loads(members["Cargo.toml"].decode())
        selected = {
            name: data for name, data in members.items()
            if name in {"Cargo.toml", "Cargo.toml.orig", "build.rs", ".cargo_vcs_info.json"}
            or re.search(r"(^|/)(LICENSE|COPYING|NOTICE|COPYRIGHT)", name, re.I)
        }
        files = []
        for name, data in selected.items():
            save(output / "crates" / identity / name, data)
            files.append({"member": name, "sha256": digest(data)})
        rows.append({
            "name": package["name"], "version": package["version"],
            "archive_sha256": package["checksum"],
            "source_url": f"https://static.crates.io/crates/{package['name']}/{identity}.crate",
            "license_expression": manifest["package"].get("license"),
            "license_file": manifest["package"].get("license-file"),
            "manifest": manifest,
            "source_files": files,
            "build_scripts": sorted(name for name in members if name.endswith("build.rs")),
            "generated_source_markers": [{"member": name, "line": index + 1, "text": line.strip()}
                for name, data in members.items() if name.endswith(".rs")
                for index, line in enumerate(data.decode(errors="replace").splitlines())
                if any(marker in line for marker in ("OUT_DIR", "include!(", "include_str!(", "include_bytes!(", "cargo:rustc-link", "cargo::rustc-link"))],
        })
    return rows


def inspect_package(root: Path, package: str, output: Path, network: bool) -> None:
    """Gather new evidence for one package while preserving original retained bytes."""
    output.mkdir(parents=True, exist_ok=False)
    version, repository, tag = PACKAGES[package]
    record_path = root / PRIOR / "sources" / f"{package}.json"
    record = json.loads(record_path.read_bytes())
    archive = root / record["archive_path"]
    checked(archive, record["archive_sha256"])
    members = source_members(archive)
    selected = {name: data for name, data in members.items() if name in {
        "Cargo.toml", "Cargo.lock", "pyproject.toml", "build.rs", "rust-toolchain", "rust-toolchain.toml", "LICENSE",
    } or name.startswith((".cargo/", ".github/workflows/"))}
    sources = []
    for name, data in selected.items():
        save(output / "source" / name, data)
        sources.append({"member": name, "sha256": digest(data), "url": record["archive_url"]})
    wheels = []
    linux = record["compatible_wheel_candidates"][0]
    wheel_path = root / "tmp/publication-upstream-review-20261015/wheels" / linux["filename"]
    wheels.append(inspect_wheel(wheel_path, linux["sha256"], output / "linux"))
    metadata_path = root / PRIOR / "pypi" / f"{package}-{version}.json"
    metadata = json.loads(checked(metadata_path, record["metadata_sha256"]))
    mac_name = package.replace("-", "_") + f"-{version}-cp313-cp313-macosx_11_0_arm64.whl"
    mac_entry, = [item for item in metadata["urls"] if item["filename"] == mac_name]
    mac_path = root / "tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels" / mac_name
    wheels.append(inspect_wheel(mac_path, mac_entry["digests"]["sha256"], output / "macos"))
    crates = inspect_crates(root, tomllib.loads(members["Cargo.lock"].decode()), output)
    upstream: dict[str, Any] = {}
    if network:
        commit = gh(f"repos/{repository}/commits/{tag}", output / "upstream/release-commit.json")
        if commit:
            sha = commit["sha"]
            upstream["release_commit"] = sha
            tree = gh(f"repos/{repository}/git/trees/{sha}?recursive=1", output / "upstream/tree.json")
            if tree:
                files = [item["path"] for item in tree["tree"] if item["type"] == "blob" and (
                    item["path"].startswith(".github/workflows/") or item["path"] in {
                        "Cargo.toml", "Cargo.lock", "build.rs", "rust-toolchain", "rust-toolchain.toml", "pyproject.toml",
                    })]
                upstream["files"] = [retain_remote(
                    f"https://raw.githubusercontent.com/{repository}/{sha}/{name}", output / "upstream/source" / name,
                ) for name in files]
        if package == "rpds-py":
            gh("repos/crate-py/rpds/actions/runs/19804221287", output / "upstream/publisher-run.json")
            gh("repos/crate-py/rpds/actions/runs/19804221287/jobs?per_page=100", output / "upstream/publisher-jobs.json")
        else:
            gh(f"repos/{repository}/actions/runs?event=release&per_page=100", output / "upstream/release-runs.json")
    summary = {
        "issue": 1457, "package": package, "version": version,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "script_sha256": digest(Path(__file__).read_bytes()),
        "source_archive": record, "sources": sources, "wheels": wheels,
        "root_manifest": tomllib.loads(members["Cargo.toml"].decode()),
        "crates": crates, "upstream": upstream,
        "limits": ["Manifest declarations and embedded strings are distinguished from historical execution evidence.",
                   "Crate graph entries include optional, host-build and other-target possibilities until individually resolved."],
    }
    save_json(output / "summary.json", summary)
    print(f"{package}: retained {len(crates)} crate records, {len(wheels)} wheels, {len(sources)} source records in {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--package", choices=list(PACKAGES), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--network", action="store_true")
    args = parser.parse_args()
    inspect_package(args.root.resolve(), args.package, args.output.resolve(), args.network)


if __name__ == "__main__":
    main()
