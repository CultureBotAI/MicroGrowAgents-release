#!/usr/bin/env python3
"""Draft the retained custom-wheel acquisition contract for #1457, 2026-10-19.

Inputs: pinned candidate inventory/profile/owner plan and five local wheel archives.
Outputs: exclusive draft manifest and receipt, with no URLs or release authority.
Only passive archive reads: no network, candidate imports, installation or builds.
"""
from __future__ import annotations

import argparse
from email import policy
from email.parser import BytesParser
import json
from pathlib import Path, PurePosixPath
import stat
import tomllib
from typing import Any, NoReturn
from zipfile import ZipFile

from packaging.specifiers import SpecifierSet
from packaging.tags import parse_tag
from packaging.utils import canonicalize_name, parse_wheel_filename

from scripts.adhoc.assemble_notice_collection_1462 import digest, file_digest, safe_path

Json = dict[str, Any]
BUNDLE_PATH = Path("provenance/license_audit/20261019/records/binary-audit-prior/local-bundle.json")
BUNDLE_SHA = "f561fb1e8a82fd36b1461471bbcdee7e5b34ce2906c45c2e295b1c8edcf9ae55"
PLAN_SHA = "b37aebb7dbdab0800bce90b6639d99602821b1b17f8f0a5e069dc8736b9e35c6"
CANDIDATE_COMMIT = "8a85667ce82e3a4648c2dc5c525bcfd51d0b5702"
SOURCE_PREFIX = "tmp/publication-release-candidate-20261014/source/"
LINUX = "linux-aarch64-cp313"
MACOS = "macos-arm64-cp313"
ARTIFACTS: dict[str, Json] = {
    "requests": {"distribution": "requests", "version": "2.34.2+mga.truststore1", "filename": "requests-2.34.2+mga.truststore1-py3-none-any.whl", "profiles": [LINUX, MACOS], "sha256": "a3dd5186f6490ce4cfb5d82c243a073f4dbed3e6ee15f9950781ed2b2b40134f", "bytes": 73918},
    "numpy-linux": {"distribution": "numpy", "version": "2.2.6+mgallvm1", "filename": "numpy-2.2.6+mgallvm1-cp313-cp313-manylinux_2_38_aarch64.manylinux_2_41_aarch64.whl", "profiles": [LINUX], "sha256": "3610786c1a37149a4ad8cb4d53d16a5e25b76be9482f969c135a420832f1bca8", "bytes": 10898435},
    "scipy-linux": {"distribution": "scipy", "version": "1.16.3+mga.flang1", "filename": "scipy-1.16.3+mga.flang1-cp313-cp313-manylinux_2_39_aarch64.manylinux_2_41_aarch64.whl", "profiles": [LINUX], "sha256": "a91758a1eddd8a246b3c718ef3448f9abc95d96fc3d1b79f823b0c282af7dd3a", "bytes": 28387404},
    "scikit-learn-linux": {"distribution": "scikit-learn", "version": "1.8.0+mga.llvm1", "filename": "scikit_learn-1.8.0+mga.llvm1-cp313-cp313-manylinux_2_38_aarch64.manylinux_2_41_aarch64.whl", "profiles": [LINUX], "sha256": "d4cd07fa746c0eec17114b138a20da79054210db25a31a416fe5f9f4762c730f", "bytes": 9406025},
    "scipy-macos": {"distribution": "scipy", "version": "1.16.3+mga.flang1", "filename": "scipy-1.16.3+mga.flang1-cp313-cp313-macosx_26_0_arm64.whl", "profiles": [MACOS], "sha256": "b6ad6cc2eb76041f5b080f3b5e0f67f22e40016439db02e29741cb2a162466cd", "bytes": 21002218},
}
PROFILES: dict[str, Json] = {
    LINUX: {"implementation": "cpython", "python_major_minor": [3, 13], "abi": "cp313", "system": "linux", "machine": "aarch64", "libc_family": "glibc", "minimum_libc": [2, 39]},
    MACOS: {"implementation": "cpython", "python_major_minor": [3, 13], "abi": "cp313", "system": "darwin", "machine": "arm64", "minimum_macos": [26, 0]},
}
REFUSALS = {key: "refuse" for key in ("unsupported_profile", "unresolved_release", "missing_artifact", "hash_or_size_mismatch", "wheel_metadata_mismatch", "mixed_profile", "upstream_substitution", "source_build_fallback")}
PUBLICATION = {key: None for key in ("hosting_service", "publisher", "manifest_trust_anchor", "access_policy", "retention_owner", "release_approval", "approved_notice_source_collection", "revocation_owner")}
LIMITS = [
    "This is a draft data contract for five retained custom artifacts, not an installer or a complete dependency manifest.",
    "Platform floors express retained wheel compatibility and selected profile scope; no new environment or hosted installation has been tested.",
    "The recorded candidate lock is preserved as evidence. A future executable installation specification must bind all accepted upstream artifacts too, not just versions or all wheel hashes admitted by that lock.",
    "The current full development environment is not this publication candidate. Optional extras, reconstruction, embedding training and data provisioning remain outside this profile.",
    "Exact wheel identity does not establish complete incorporated source, applicable licence dispositions or publication authority.",
]


def write_json(path: Path, value: Any) -> None:
    safe_path(path)
    with path.open("xb") as stream:
        stream.write((json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def load_bundle(path: Path) -> dict[str, Json]:
    """Require the independently retained inventory before accepting any source path/pin."""
    if file_digest(path) != BUNDLE_SHA:
        raise ValueError("candidate bundle receipt differs from independent pin")
    rows = json.loads(path.read_bytes())
    if not isinstance(rows, list) or not rows:
        raise ValueError("candidate bundle must be nonempty")
    indexed: dict[str, Json] = {}
    for row in rows:
        name = row["path"]
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name or name in indexed:
            raise ValueError("unsafe or duplicate bundle member")
        indexed[name] = row
    return indexed


def bound_file(path: Path, row: Json) -> Json:
    """Read/hash only an expected local regular file, never a symlink alias."""
    observed = file_digest(path)
    if observed != row["sha256"] or path.stat().st_size != row["size"]:
        raise ValueError("retained file identity differs from independent source record")
    return {"sha256": observed, "bytes": path.stat().st_size}


def inspect_wheel(path: Path, row: Json, specification: Json) -> Json:
    """Bind exact bytes and inspect wheel identity metadata without importing its code."""
    identity = bound_file(path, row)
    if path.name != specification["filename"]:
        raise ValueError("retained wheel filename differs")
    filename_name, filename_version, _, filename_tags = parse_wheel_filename(path.name)
    if canonicalize_name(filename_name) != specification["distribution"] or str(filename_version) != specification["version"]:
        raise ValueError("filename distribution/version differs")
    with ZipFile(path) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive members")
        selected: dict[str, Any] = {}
        for kind in ("METADATA", "WHEEL"):
            candidates = [entry for entry in entries if entry.filename.endswith(".dist-info/" + kind)]
            if len(candidates) != 1:
                raise ValueError("exactly one distribution metadata pair required")
            entry = candidates[0]
            member = PurePosixPath(entry.filename)
            if (len(member.parts) != 2 or member.is_absolute() or ".." in member.parts
                    or stat.S_ISLNK(entry.external_attr >> 16) or entry.file_size > 1_000_000):
                raise ValueError("unsafe or oversized wheel metadata")
            selected[kind] = {"member": entry.filename, "raw": archive.read(entry)}
        if PurePosixPath(selected["METADATA"]["member"]).parent != PurePosixPath(selected["WHEEL"]["member"]).parent:
            raise ValueError("metadata belongs to different distributions")
    metadata = BytesParser(policy=policy.compat32).parsebytes(selected["METADATA"]["raw"])
    wheel = BytesParser(policy=policy.compat32).parsebytes(selected["WHEEL"]["raw"])
    for name in ("Name", "Version", "Requires-Python"):
        if len(metadata.get_all(name, [])) != 1:
            raise ValueError("missing or duplicate identity metadata")
    if canonicalize_name(str(metadata["Name"])) != specification["distribution"] or str(metadata["Version"]) != specification["version"]:
        raise ValueError("embedded distribution/version differs")
    requires_python = str(metadata["Requires-Python"])
    if not SpecifierSet(requires_python).contains("3.13.12"):
        raise ValueError("wheel does not support retained Python version")
    tags = wheel.get_all("Tag", [])
    expanded = set().union(*(parse_tag(str(tag)) for tag in tags)) if tags else set()
    if expanded != filename_tags:
        raise ValueError("filename and embedded wheel tags differ")
    if bound_file(path, row) != identity:
        raise ValueError("wheel changed during metadata inspection")
    return {"distribution": specification["distribution"], "version": specification["version"], **identity,
            "wheel_tags": sorted(str(tag) for tag in expanded), "requires_python": requires_python,
            "requires_dist": sorted(str(value) for value in metadata.get_all("Requires-Dist", [])),
            "metadata_members": {kind: {"member": item["member"], "sha256": digest(item["raw"]), "bytes": len(item["raw"])} for kind, item in selected.items()}}


def version_pair(value: Any) -> tuple[int, int]:
    if not isinstance(value, list) or len(value) != 2 or any(type(part) is not int or part < 0 for part in value):
        raise ValueError("explicit nonnegative major/minor version pair required")
    return value[0], value[1]


def check_profile(environment: Json) -> str:
    """Check a declared environment against compatibility scope; this never installs."""
    if environment.get("implementation") != "cpython" or environment.get("abi") != "cp313" or environment.get("python") != [3, 13]:
        raise ValueError("unsupported Python implementation/version/ABI")
    if environment.get("system") == "linux" and environment.get("machine") == "aarch64":
        if environment.get("libc_family") != "glibc" or version_pair(environment.get("libc_version")) < (2, 39):
            raise ValueError("unsupported libc")
        return LINUX
    if environment.get("system") == "darwin" and environment.get("machine") == "arm64":
        if version_pair(environment.get("macos_version")) < (26, 0):
            raise ValueError("unsupported macOS version")
        return MACOS
    raise ValueError("unsupported operating system/architecture")


def validate_contract(contract: Json) -> None:
    """Reject changes to reviewed scope, exact identities or explicitly unresolved release fields."""
    if (contract.get("schema_version") != 1 or contract.get("status") != "draft" or contract.get("installable") is not False
            or contract.get("candidate_commit") != CANDIDATE_COMMIT or contract.get("complete_installation_manifest") is not False
            or contract.get("publication") != PUBLICATION or contract.get("profiles") != PROFILES
            or contract.get("refusal_policy") != REFUSALS):
        raise ValueError("draft scope or unresolved release contract differs")
    rows = contract.get("artifacts", [])
    if not isinstance(rows, list) or len(rows) != len(ARTIFACTS):
        raise ValueError("exact five custom-artifact set required")
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(ARTIFACTS):
        raise ValueError("duplicate, missing or unexpected artifact identity")
    for row in rows:
        if row.get("download_url") is not None or row.get("licensing_disposition") != "pending-review":
            raise ValueError("unresolved artifact publication fields must remain pending")
        if any(row.get(key) != value for key, value in ARTIFACTS[row["id"]].items()):
            raise ValueError("artifact identity or profile membership differs")


def require_installable(contract: Json) -> NoReturn:
    """There is deliberately no installation path in this planning-only helper."""
    validate_contract(contract)
    raise ValueError("draft acquisition contract is non-installable; release authority and complete dependency selection unresolved")


def build(repo: Path, evidence: Path, plan: Path, output: Path, *, canary: bool) -> Json:
    """Read fixed candidate inputs and emit new draft evidence without executing packages."""
    bundle_path = repo / BUNDLE_PATH
    bundle = load_bundle(bundle_path)
    if file_digest(plan) != PLAN_SHA:
        raise ValueError("owner-selected acquisition plan differs from reviewed source")
    consumed: dict[str, Json] = {str(BUNDLE_PATH): {"sha256": BUNDLE_SHA, "bytes": bundle_path.stat().st_size},
                               "provenance/license_audit/20261019/custom-acquisition-plan.md": {"sha256": PLAN_SHA, "bytes": plan.stat().st_size}}
    for name in ("README.md", "pyproject.toml", "uv.lock"):
        relative = SOURCE_PREFIX + name
        consumed[relative] = bound_file(evidence / relative, bundle[relative])
    profile = tomllib.loads((evidence / (SOURCE_PREFIX + "pyproject.toml")).read_text())
    if profile["project"]["name"] != "microgrowagents" or profile["project"]["version"] != "0.0.0+publication.20261014":
        raise ValueError("unexpected candidate project identity")
    identifiers = ["requests"] if canary else list(ARTIFACTS)
    rows = []
    for identifier in identifiers:
        expected = ARTIFACTS[identifier]
        relative = SOURCE_PREFIX + "wheels/" + expected["filename"]
        inventory = bundle[relative]
        if inventory["sha256"] != expected["sha256"] or inventory["size"] != expected["bytes"]:
            raise ValueError("independent custom artifact specifications disagree")
        observed = inspect_wheel(evidence / relative, inventory, expected)
        consumed[relative] = {"sha256": observed["sha256"], "bytes": observed["bytes"]}
        rows.append({"id": identifier, **expected, **observed, "source_record": str(BUNDLE_PATH),
                     "source_member": relative, "download_url": None, "licensing_disposition": "pending-review"})
    manifest = {"schema_version": 1, "issue": 1457, "status": "draft", "installable": False,
                "scope": "one-artifact-canary" if canary else "five-retained-custom-artifacts",
                "complete_installation_manifest": False, "candidate_commit": CANDIDATE_COMMIT,
                "candidate_project_version": profile["project"]["version"], "candidate_requires_python": profile["project"]["requires-python"],
                "candidate_lock": {"path": SOURCE_PREFIX + "uv.lock", **consumed[SOURCE_PREFIX + "uv.lock"]},
                "candidate_source_profile": {"path": SOURCE_PREFIX + "pyproject.toml", **consumed[SOURCE_PREFIX + "pyproject.toml"]},
                "delivery_route": "separate-project-hosted-hash-pinned-downloads", "profiles": PROFILES,
                "publication": PUBLICATION, "refusal_policy": REFUSALS, "artifacts": rows, "limits": LIMITS}
    if not canary:
        validate_contract(manifest)
    for relative, expected in consumed.items():
        path = (bundle_path if relative == str(BUNDLE_PATH) else plan if relative.endswith("custom-acquisition-plan.md") else evidence / relative)
        if file_digest(path) != expected["sha256"] or path.stat().st_size != expected["bytes"]:
            raise ValueError("input changed during draft generation")
    safe_path(output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "manifest.json", manifest)
    receipt = {"schema_version": 1, "issue": 1457, "mode": "canary" if canary else "full",
               "helper_sha256": file_digest(Path(__file__)),
               "reader_sha256": file_digest(Path(__file__).with_name("assemble_notice_collection_1462.py")),
               "manifest_sha256": file_digest(output / "manifest.json"), "inputs": consumed,
               "input_hashes_unchanged_after_inspection": True, "artifact_count": len(rows),
               "candidate_code_executed": False, "network_accessed": False, "installable": False}
    write_json(output / "receipt.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--owner-plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--canary", action="store_true")
    args = parser.parse_args()
    result = build(args.repo_root, args.evidence_root, args.owner_plan, args.output, canary=args.canary)
    print(json.dumps({"mode": result["mode"], "artifact_count": result["artifact_count"], "installable": False,
                      "manifest_sha256": result["manifest_sha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
