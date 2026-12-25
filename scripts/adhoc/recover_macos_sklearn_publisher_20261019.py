#!/usr/bin/env python3
"""Recover macOS scikit-learn publisher/source lineage (#1457, 2026-10-19).

Inputs: retained exact wheel/ledger, primary PyPI/GitHub/source-package metadata.
Outputs: new raw metadata/source-text files and hash-bound inspection receipts.
No candidate installation, native execution or rebuild. The separately approved
fixed OpenMP conda package is downloaded only for passive metadata/byte inspection.
Publisher metadata and source recipes do not by themselves prove consumed bytes.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import re
import ssl
import struct
import tarfile
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile

import certifi


WHEEL = "scikit_learn-1.8.0-cp313-cp313-macosx_12_0_arm64.whl"
WHEEL_SHA256 = "edec98c5e7c128328124a029bceb09eda2d526997780fef8d65e9a69eead963e"
LIBOMP = "sklearn/.dylibs/libomp.dylib"
LIBOMP_SHA256 = "7fe04d06d824817d39e4c99ec44e837fd6b5f0f75f2cc3e77a384c298f3f1709"
OPENMP_PACKAGE = "osx-arm64/llvm-openmp-11.1.0-hf3c4609_1.tar.bz2"
OPENMP_PACKAGE_SHA256 = "29763e493e46801c416f2e75f20e9183719bde3b727d8983b1917a480b4076fe"
OPENMP_SOURCE_URL = "https://github.com/llvm/llvm-project/releases/download/llvmorg-11.1.0/openmp-11.1.0.src.tar.xz"
OPENMP_SOURCE_SHA256 = "d187483b75b39acb3ff8ea1b7d98524d95322e3cb148842957e9b0fbb866052e"
REPOSITORY = "https://github.com/scikit-learn/scikit-learn"
LEDGER = Path("provenance/license_audit/20261019/incorporation/scikit-learn-macos.json")
WHEEL_DIRECTORY = Path("tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels")
HOSTS = {"pypi.org", "api.github.com", "raw.githubusercontent.com", "api.anaconda.org", "conda.anaconda.org"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in HOSTS or parsed.username or parsed.password or parsed.port not in {None, 443}:
        raise ValueError("Primary-source URL is outside the approved credential-free HTTPS scope")
    if parsed.path.lower().endswith((".whl", ".deb", ".conda", ".tar.gz", ".tar.bz2", ".tar.xz", ".zip")):
        raise ValueError("Binary/archive download is outside this source-text lookup")


def preflight(provenance: dict[str, Any]) -> dict[str, Any]:
    """Bind subject and independently selected repository before signature checks."""
    bundles = provenance.get("attestation_bundles", [])
    if not bundles:
        raise ValueError("No attestation bundles")
    statements = []
    for bundle in bundles:
        publisher = bundle["publisher"]
        if publisher.get("kind") != "GitHub" or publisher.get("repository") != "scikit-learn/scikit-learn":
            raise ValueError("Publisher differs from independently selected source repository")
        if not bundle.get("attestations"):
            raise ValueError("No attestations in publisher bundle")
        for attestation in bundle["attestations"]:
            statement = json.loads(base64.b64decode(attestation["envelope"]["statement"], validate=True))
            if statement.get("subject") != [{"name": WHEEL, "digest": {"sha256": WHEEL_SHA256}}]:
                raise ValueError("Attestation subject does not bind exact retained wheel")
            statements.append(statement)
    return {"expected_repository": REPOSITORY, "statement_subject_verified": True,
            "signature_independently_verified": False, "statements": statements,
            "publishers": [bundle["publisher"] for bundle in bundles]}


def write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)


def retrieve(url: str, destination: Path, maximum: int = 5_000_000) -> dict[str, Any]:
    """Capture one primary text request without treating HTTP absence as success."""
    validate_url(url)
    context = ssl.create_default_context(cafile=certifi.where())
    request = Request(url, headers={"User-Agent": "MGA-passive-source-audit/20261019", "Accept": "application/json, text/plain"})
    try:
        response = urlopen(request, context=context, timeout=60)
    except HTTPError as error:
        response = error
    with response:
        validate_url(response.url)
        content_type = response.headers.get("Content-Type", "")
        if not any(kind in content_type for kind in ("json", "text/")):
            raise ValueError(f"Refusing non-text response: {content_type}")
        data = response.read(maximum + 1)
        if len(data) > maximum:
            raise ValueError("Primary-source response exceeds bounded size")
        record = {"url": url, "resolved_url": response.url, "http_status": response.status,
                  "content_type": content_type, "sha256": sha(data), "bytes": len(data),
                  "retrieved_utc": datetime.now(timezone.utc).isoformat(), "file": destination.name}
    write_new(destination, data)
    return record


def bind_inputs(evidence: Path, worktree: Path) -> dict[str, Any]:
    """Check retained wheel, bundled runtime and ledger without importing code."""
    ledger_bytes = (worktree / LEDGER).read_bytes()
    ledger = json.loads(ledger_bytes)
    if ledger["wheel"] != {"filename": WHEEL, "sha256": WHEEL_SHA256} or ledger["profile"] != "macos-arm64-cp313":
        raise ValueError("Unexpected macOS ledger identity")
    wheel_path = evidence / WHEEL_DIRECTORY / WHEEL
    wheel_bytes = wheel_path.read_bytes()
    if sha(wheel_bytes) != WHEEL_SHA256:
        raise ValueError("Retained wheel SHA256 mismatch")
    with zipfile.ZipFile(wheel_path) as archive:
        if sum(info.filename == LIBOMP for info in archive.infolist()) != 1:
            raise ValueError("Duplicate or missing bundled runtime")
        if sha(archive.read(LIBOMP)) != LIBOMP_SHA256:
            raise ValueError("Retained OpenMP runtime SHA256 mismatch")
    return {"ledger": str(LEDGER), "ledger_sha256": sha(ledger_bytes),
            "wheel": {"path": str(WHEEL_DIRECTORY / WHEEL), "sha256": WHEEL_SHA256},
            "runtime": {"member": LIBOMP, "sha256": LIBOMP_SHA256},
            "expected_repository": REPOSITORY,
            "expected_repository_basis": "Independently chosen official project repository; not accepted from attestation claims."}


def decode_claim(value: bytes) -> str:
    """Decode only plain UTF8 or an exactly sized DER UTF8/IA5 string."""
    if value[:1] not in {b"\x0c", b"\x16"}:
        return value.decode("utf-8")
    if len(value) < 2:
        raise ValueError("Truncated certificate string")
    length, start = value[1], 2
    if length & 128:
        count = length & 127
        if count == 0 or count > 4 or len(value) < 2 + count:
            raise ValueError("Unsupported certificate string length")
        length = int.from_bytes(value[2:2 + count], "big")
        start += count
    if start + length != len(value):
        raise ValueError("Certificate string length mismatch")
    return value[start:].decode("utf-8")


def certificate_claims(provenance: dict[str, Any]) -> list[dict[str, Any]]:
    """Expose signed certificate extension values by OID, without guessing labels."""
    from cryptography import x509

    records = []
    for bundle in provenance["attestation_bundles"]:
        for attestation in bundle["attestations"]:
            der = base64.b64decode(attestation["verification_material"]["certificate"], validate=True)
            certificate = x509.load_der_x509_certificate(der)
            claims = {}
            for extension in certificate.extensions:
                if extension.oid.dotted_string.startswith("1.3.6.1.4.1.57264."):
                    if not isinstance(extension.value, x509.UnrecognizedExtension):
                        raise ValueError("Unexpected certificate claim representation")
                    claims[extension.oid.dotted_string] = decode_claim(extension.value.value)
            records.append({"certificate_der_sha256": sha(der), "extension_values_by_oid": claims,
                            "scope": "Certificate fields; semantic labels not inferred from OID numbers."})
    return records


def select_distribution(value: dict[str, Any], basename: str) -> dict[str, Any]:
    """Require the exact registry path once, preserving missing checksum fields."""
    selected = [row for row in value["distributions"] if row["basename"] == basename]
    if len(selected) != 1:
        raise ValueError("Expected exactly one package distribution")
    return selected[0]


def verify_package_payload(payload: bytes, md5: str, size: int) -> dict[str, Any]:
    """Compare legacy registry identity and compute a new strong content digest."""
    if len(payload) != size:
        raise ValueError("Conda package size differs from registry")
    actual_md5 = hashlib.md5(payload).hexdigest()
    if actual_md5 != md5:
        raise ValueError("Conda package MD5 differs from registry")
    return {"md5": actual_md5, "sha256": sha(payload), "bytes": len(payload),
            "authenticity_limit": "Legacy registry MD5 checked over verified HTTPS; new SHA256 identifies recovered bytes, not an independently published historical SHA256."}


def archive_members(payload: bytes) -> dict[str, bytes]:
    """Read bounded regular members in memory; never extract or follow links."""
    result: dict[str, bytes] = {}
    names: set[str] = set()
    total = 0
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:*") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or "\\" in member.name or str(path) != member.name.rstrip("/"):
                raise ValueError("Unsafe archive member path")
            if str(path) in names:
                raise ValueError("Duplicate archive member path")
            names.add(str(path))
            if not member.isfile():
                if not (member.isdir() or member.issym() or member.islnk()):
                    raise ValueError("Unsafe archive member type")
                continue
            total += member.size
            if member.size > 5_000_000 or total > 20_000_000:
                raise ValueError("Archive uncompressed size exceeds bounded scope")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("Archive regular member unavailable")
            with stream:
                result[member.name] = stream.read()
    return result


def validate_openmp_package(payload: bytes) -> dict[str, bytes]:
    """Bind every later operation to the independently recovered fixed package."""
    if sha(payload) != OPENMP_PACKAGE_SHA256:
        raise ValueError("Conda archive differs from independently pinned OpenMP package")
    files = archive_members(payload)
    index = json.loads(files["info/index.json"])
    if any(index.get(key) != expected for key, expected in {"name": "llvm-openmp", "version": "11.1.0", "build": "hf3c4609_1", "subdir": "osx-arm64"}.items()):
        raise ValueError("Embedded package index differs from fixed OpenMP identity")
    return files


def source_recipe_identity(recipe: bytes) -> dict[str, Any]:
    """Validate the rendered package recipe's exact source release and patch."""
    import yaml

    source = yaml.safe_load(recipe)["source"]
    expected = {"url": OPENMP_SOURCE_URL, "sha256": OPENMP_SOURCE_SHA256, "patches": ["darwin_arm64.patch"]}
    if source != expected:
        raise ValueError("Unexpected pinned source identity or patch set")
    return source


def recover_source(package_receipt: Path, output: Path, retained_archive: Path | None = None) -> dict[str, Any]:
    """Recover only the fixed source archive named by the inspected conda recipe."""
    receipt_raw = package_receipt.read_bytes()
    payload = (package_receipt.parent / PurePosixPath(OPENMP_PACKAGE).name).read_bytes()
    files = validate_openmp_package(payload)
    recipe = files["info/recipe/meta.yaml"]
    source = source_recipe_identity(recipe)
    final_host = None
    if retained_archive is None:
        context = ssl.create_default_context(cafile=certifi.where())
        request = Request(source["url"], headers={"User-Agent": "MGA-passive-source-audit/20261019"})
        with urlopen(request, context=context, timeout=60) as response:
            final = urlparse(response.url)
            if response.status != 200 or final.scheme != "https" or final.hostname not in {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}:
                raise ValueError("Unexpected source archive redirect/status")
            source_payload = response.read(5_000_001)
            final_host = final.hostname
    else:
        with retained_archive.open("rb") as stream:
            source_payload = stream.read(5_000_001)
    if len(source_payload) > 5_000_000 or sha(source_payload) != OPENMP_SOURCE_SHA256:
        raise ValueError("Source archive size/hash differs from pinned recipe")
    members = archive_members(source_payload)
    root = "openmp-11.1.0.src/"
    if any(not path.startswith(root) for path in members):
        raise ValueError("Unexpected source archive root")
    write_new(output / "openmp-11.1.0.src.tar.xz", source_payload)
    inventory = []
    runtime_license_declarations = []
    for name, body in sorted(members.items()):
        destination = output / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        write_new(destination, body)
        inventory.append({"path": name, "sha256": sha(body), "bytes": len(body)})
        if name.startswith(root + "runtime/src/"):
            declarations = re.findall(rb"SPDX-License-Identifier:\s*([^\r\n]+)", body)
            runtime_license_declarations.append({"path": name, "sha256": sha(body),
                                                 "spdx_identifiers": [value.decode("ascii").strip() for value in declarations]})
    package_license = files["info/licenses/LICENSE.txt"]
    source_license = members[root + "LICENSE.txt"]
    result = {"issue": 1457, "helper_sha256": sha(Path(__file__).read_bytes()), "package_receipt_sha256": sha(receipt_raw),
              "package_sha256": sha(payload), "rendered_recipe_sha256": sha(recipe), "source": source,
              "verified_utc": datetime.now(timezone.utc).isoformat(), "resolved_host": final_host,
              "retrieval_mode": "network" if retained_archive is None else "retained_archive_reverification",
              "retained_archive_input": str(retained_archive) if retained_archive is not None else None,
              "resolved_query_retained": False, "source_archive_sha256": sha(source_payload), "source_archive_bytes": len(source_payload),
              "regular_source_members": inventory,
              "runtime_source_license_declarations": runtime_license_declarations,
              "declared_patch": {"path": "info/recipe/parent/darwin_arm64.patch", "sha256": sha(files["info/recipe/parent/darwin_arm64.patch"])},
              "license_binding": {"package_member": "info/licenses/LICENSE.txt", "package_sha256": sha(package_license),
                                  "source_member": root + "LICENSE.txt", "source_sha256": sha(source_license), "byte_identical": package_license == source_license},
              "scope": "Verified source archive declared by exact package recipe; no rebuild, original compiler invocation or full source-selection attestation."}
    write_new(output / "receipt.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    return result


def recover_package(metadata: Path, evidence: Path, worktree: Path, output: Path) -> dict[str, Any]:
    """Passively inspect the exact approved OpenMP package, without installation."""
    inputs = bind_inputs(evidence, worktree)
    registry = metadata.read_bytes()
    package = select_distribution(json.loads(registry), OPENMP_PACKAGE)
    if package["version"] != "11.1.0" or package["attrs"]["build"] != "hf3c4609_1" or package["attrs"]["subdir"] != "osx-arm64":
        raise ValueError("Unexpected OpenMP package identity")
    url = "https://conda.anaconda.org/conda-forge/" + OPENMP_PACKAGE
    context = ssl.create_default_context(cafile=certifi.where())
    request = Request(url, headers={"User-Agent": "MGA-passive-source-audit/20261019"})
    with urlopen(request, context=context, timeout=60) as response:
        if response.status != 200 or response.url != url:
            raise ValueError("Exact package URL/status changed")
        payload = response.read(1_000_001)
    if len(payload) > 1_000_000:
        raise ValueError("Conda package exceeds approved bounded size")
    identity = verify_package_payload(payload, package["md5"], package["size"])
    files = validate_openmp_package(payload)
    for required in ("info/index.json", "info/about.json", "info/recipe/meta.yaml", "info/licenses/LICENSE.txt", "lib/libomp.dylib"):
        if required not in files:
            raise ValueError("Required package member missing: " + required)
    index = json.loads(files["info/index.json"])
    if any(index.get(key) != expected for key, expected in {"name": "llvm-openmp", "version": "11.1.0", "build": "hf3c4609_1", "subdir": "osx-arm64"}.items()):
        raise ValueError("Embedded package index differs from registry identity")
    write_new(output / PurePosixPath(OPENMP_PACKAGE).name, payload)
    member_records = []
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:bz2") as archive:
        for member in archive:
            row: dict[str, Any] = {"path": member.name, "type": member.type.decode("ascii"), "size": member.size}
            if member.isfile():
                row["sha256"] = sha(files[member.name])
                if member.name.startswith("info/"):
                    path = output / "source-metadata" / member.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    write_new(path, files[member.name])
                    row["retained_path"] = str(path.relative_to(output))
            elif member.issym() or member.islnk():
                row["linkname"] = member.linkname
                row["link_followed"] = False
            member_records.append(row)
    result = {"issue": 1457, "inputs": inputs, "registry_path": str(metadata), "registry_sha256": sha(registry),
              "source_url": url, "retrieved_utc": datetime.now(timezone.utc).isoformat(),
              "helper_sha256": sha(Path(__file__).read_bytes()), "package_identity": identity,
              "registry_distribution": {key: package[key] for key in ("basename", "md5", "sha256", "size", "upload_time")},
              "index_identity": {key: index[key] for key in ("name", "version", "build", "subdir")}, "members": member_records,
              "runtime_comparison": {"package_member": "lib/libomp.dylib", "package_sha256": sha(files["lib/libomp.dylib"]),
                                     "wheel_member": LIBOMP, "wheel_sha256": LIBOMP_SHA256,
                                     "byte_identical": sha(files["lib/libomp.dylib"]) == LIBOMP_SHA256},
              "candidate_code_executed": False, "installed": False, "rebuild_performed": False}
    write_new(output / "receipt.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    return result


def macho_layout(payload: bytes) -> dict[str, Any]:
    """Inspect bounded ARM64 Mach-O commands/sections without loading the dylib."""
    if len(payload) < 32 or payload[:4] != b"\xcf\xfa\xed\xfe":
        raise ValueError("Expected little-endian 64-bit Mach-O")
    header = struct.unpack_from("<IiiIIIII", payload)
    if header[1] != 0x100000C:
        raise ValueError("Expected ARM64 Mach-O")
    command_end = 32 + header[5]
    if command_end > len(payload):
        raise ValueError("Mach-O load commands exceed file")
    commands, sections, signatures = [], [], []
    position = 32
    section_names: set[tuple[str, str]] = set()
    for _ in range(header[4]):
        if position + 8 > command_end:
            raise ValueError("Mach-O load command header truncated")
        kind, length = struct.unpack_from("<II", payload, position)
        if length < 8 or position + length > command_end:
            raise ValueError("Mach-O load command size invalid")
        command: dict[str, Any] = {"type": kind, "offset": position, "size": length, "sha256": sha(payload[position:position + length])}
        if kind == 0x19:
            if length < 72:
                raise ValueError("Mach-O segment truncated")
            segment = struct.unpack_from("<II16sQQQQiiII", payload, position)
            count = segment[9]
            if 72 + count * 80 != length:
                raise ValueError("Mach-O section count differs from command size")
            command["segment"] = segment[2].split(b"\0", 1)[0].decode("ascii")
            command["file_offset"] = segment[5]
            command["file_size"] = segment[6]
            for index in range(count):
                row = struct.unpack_from("<16s16sQQIIIIIIII", payload, position + 72 + index * 80)
                name, parent = (value.split(b"\0", 1)[0].decode("ascii") for value in row[:2])
                key = (parent, name)
                if key in section_names:
                    raise ValueError("Duplicate Mach-O section")
                section_names.add(key)
                size, offset, flags = row[3], row[4], row[8]
                backed = flags & 0xFF not in {1, 12, 18}
                if backed and offset + size > len(payload):
                    raise ValueError("Mach-O section extends beyond file")
                sections.append({"segment": parent, "section": name, "address": row[2], "size": size, "offset": offset,
                                 "flags": flags, "file_backed": backed, "sha256": sha(payload[offset:offset + size]) if backed else None})
        elif kind in {0xD, 0xC, 0x80000018, 0x8000001F}:
            if length < 24:
                raise ValueError("Mach-O dylib command truncated")
            name_offset = struct.unpack_from("<I", payload, position + 8)[0]
            if name_offset < 24 or name_offset >= length:
                raise ValueError("Mach-O dylib name offset invalid")
            raw_name = payload[position + name_offset:position + length]
            if b"\0" not in raw_name:
                raise ValueError("Mach-O dylib name not terminated")
            command["name"] = raw_name.split(b"\0", 1)[0].decode("utf-8")
        elif kind == 0x1D:
            if length != 16:
                raise ValueError("Mach-O code signature command invalid")
            offset, size = struct.unpack_from("<II", payload, position + 8)
            if offset + size > len(payload):
                raise ValueError("Mach-O signature extends beyond file")
            signatures.append({"offset": offset, "size": size, "sha256": sha(payload[offset:offset + size])})
        commands.append(command)
        position += length
    if position != command_end or not sections:
        raise ValueError("Mach-O commands incomplete or no sections")
    return {"sha256": sha(payload), "bytes": len(payload), "load_command_region_end": command_end,
            "commands": commands, "sections": sections, "code_signatures": signatures}


def compare_macho(before: bytes, after: bytes) -> dict[str, Any]:
    """Compare all file-backed sections, leaving exact whole-file identity separate."""
    left, right = macho_layout(before), macho_layout(after)
    def file_sections(value: dict[str, Any]) -> list[dict[str, Any]]:
        return [row for row in value["sections"] if row["file_backed"]]

    old_commands, new_commands = left["commands"], right["commands"]
    command_types = {row["type"] for row in old_commands + new_commands}
    different = {kind for kind in command_types
                 if [row["sha256"] for row in old_commands if row["type"] == kind]
                 != [row["sha256"] for row in new_commands if row["type"] == kind]}
    ignored_ranges = [(0, max(left["load_command_region_end"], right["load_command_region_end"]))]
    ignored_ranges.extend((row["offset"], row["offset"] + row["size"]) for value in (left, right) for row in value["code_signatures"])
    differing_outside = [index for index in range(max(len(before), len(after)))
                         if (before[index:index + 1] != after[index:index + 1])
                         and not any(start <= index < end for start, end in ignored_ranges)]
    return {"package_layout": left, "wheel_layout": right,
            "whole_files_identical": before == after,
            "file_backed_section_count": {"package": len(file_sections(left)), "wheel": len(file_sections(right))},
            "all_file_backed_sections_identical": file_sections(left) == file_sections(right),
            "different_load_command_types": sorted(different),
            "bytes_differing_outside_load_commands_and_signature_ranges": len(differing_outside),
            "first_differing_offsets_outside_those_ranges": differing_outside[:40],
            "scope": "Passive byte comparison. Equal sections are not a historical build attestation or proof of original source execution."}


def compare_recovered_runtime(receipt_path: Path, evidence: Path, worktree: Path, output: Path) -> dict[str, Any]:
    inputs = bind_inputs(evidence, worktree)
    receipt_raw = receipt_path.read_bytes()
    receipt = json.loads(receipt_raw)
    payload = (receipt_path.parent / PurePosixPath(OPENMP_PACKAGE).name).read_bytes()
    identity = verify_package_payload(payload, receipt["package_identity"]["md5"], receipt["package_identity"]["bytes"])
    if identity["sha256"] != receipt["package_identity"]["sha256"]:
        raise ValueError("Recovered package differs from canary receipt")
    files = validate_openmp_package(payload)
    with zipfile.ZipFile(evidence / WHEEL_DIRECTORY / WHEEL) as archive:
        wheel_runtime = archive.read(LIBOMP)
    result = {"inputs": inputs, "package_receipt_sha256": sha(receipt_raw), "helper_sha256": sha(Path(__file__).read_bytes()),
              "comparison": compare_macho(files["lib/libomp.dylib"], wheel_runtime)}
    write_new(output / "comparison.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    return result


def metadata_summary(value: dict[str, Any]) -> dict[str, Any]:
    """Select technical fields without reprinting account or commit-author fields."""
    fields = {"id", "name", "head_sha", "head_branch", "path", "event", "status", "conclusion",
              "workflow_id", "run_attempt", "created_at", "updated_at", "jobs_url", "artifacts_url",
              "html_url", "started_at", "completed_at", "runner_name", "runner_group_name", "labels",
              "size_in_bytes", "expired", "digest", "node_id"}
    if "tree" in value:
        if value.get("truncated"):
            raise ValueError("Source tree is truncated")
        return {"sha": value.get("sha"), "truncated": False,
                "scope": "Workflow and wheel build paths, plus paths named openmp",
                "tree": [{key: item[key] for key in ("path", "type", "sha", "size") if key in item}
                         for item in value["tree"] if item["path"].startswith((".github/workflows/", "build_tools/wheels/")) or "openmp" in item["path"]]}
    for plural in ("workflow_runs", "jobs", "artifacts"):
        if plural in value:
            return {"total_count": value.get("total_count"), plural: [metadata_summary(item) for item in value[plural]]}
    if "distributions" in value:
        paths = {row["basename"] for row in value["distributions"]}
        selected = select_distribution(value, OPENMP_PACKAGE if OPENMP_PACKAGE in paths else WHEEL)
        keys = {"basename", "full_name", "version", "attrs", "md5", "sha256", "size", "upload_time", "download_url", "distribution_type"}
        return {"selected_distribution": {key: selected[key] for key in sorted(keys) if key in selected},
                "scope": "Registry metadata identifies package; unfilled SHA256 fields remain unfilled, not a byte-identity proof."}
    if "id" in value:
        return {key: value[key] for key in sorted(fields) if key in value}
    raise ValueError("Unrecognized primary-source metadata shape")


def verify_provenance(path: Path, evidence: Path, worktree: Path, output: Path) -> dict[str, Any]:
    """Reuse the pinned official verifier after explicit macOS preflight."""
    inputs = bind_inputs(evidence, worktree)
    raw = path.read_bytes()
    provenance = json.loads(raw)
    subject = preflight(provenance)
    helper_path = Path(__file__).with_name("verify_publisher_attestations_20261019.py")
    spec = importlib.util.spec_from_file_location("existing_publisher_verifier", helper_path)
    if spec is None or spec.loader is None:
        raise ValueError("Publisher verifier helper unavailable")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    row = {"package": "scikit-learn", "status": "ready_for_verification", "profile": "macos-arm64-cp313",
           "wheel_path": str(evidence / WHEEL_DIRECTORY / WHEEL), "wheel_sha256": WHEEL_SHA256,
           "provenance_path": str(path.resolve()), "provenance_sha256": sha(raw),
           "expected_repository": REPOSITORY, "expected_repository_source": str(LEDGER),
           "signature_independently_verified": False}
    result = helper.run_verifier(row, output / "verifier-cache")
    result["inputs"] = inputs
    result["subject_preflight"] = subject
    result["certificate_claims"] = certificate_claims(provenance)
    result["verifier_helper_sha256"] = sha(helper_path.read_bytes())
    result["lookup_helper_sha256"] = sha(Path(__file__).read_bytes())
    result["limits"] = "Publisher signature is not a complete build attestation or proof of OpenMP source consumption."
    write_new(output / "verification.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--worktree", type=Path, default=Path("."))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--url")
    modes.add_argument("--verify-provenance", type=Path)
    modes.add_argument("--inspect-metadata", type=Path)
    modes.add_argument("--recover-openmp-package", type=Path, help="Exact release metadata for approved passive package inspection")
    modes.add_argument("--compare-openmp-package", type=Path, help="Recovered package receipt; passive Mach-O comparison")
    modes.add_argument("--recover-openmp-source", type=Path, help="Package receipt whose pinned recipe identifies source archive")
    parser.add_argument("--retained-source-archive", type=Path, help="Reverify a previously downloaded exact source archive offline")
    parser.add_argument("--name", default="primary-source.txt")
    args = parser.parse_args()
    if Path(args.name).name != args.name:
        parser.error("name must be a basename")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    if args.retained_source_archive is not None and args.recover_openmp_source is None:
        parser.error("retained-source-archive requires recover-openmp-source")
    if args.recover_openmp_source is not None:
        source_record = recover_source(args.recover_openmp_source, args.output_dir, args.retained_source_archive)
        print(json.dumps({key: source_record[key] for key in ("source_archive_sha256", "source_archive_bytes", "license_binding")}, indent=2))
        return
    if args.compare_openmp_package is not None:
        if args.evidence_root is None:
            parser.error("runtime comparison requires evidence-root")
        comparison = compare_recovered_runtime(args.compare_openmp_package, args.evidence_root, args.worktree, args.output_dir)
        print(json.dumps({key: value for key, value in comparison["comparison"].items() if not key.endswith("_layout")}, indent=2))
        return
    if args.recover_openmp_package is not None:
        if args.evidence_root is None or args.url is not None or args.verify_provenance is not None or args.inspect_metadata is not None:
            parser.error("package inspection requires evidence-root and a separate mode")
        recovered = recover_package(args.recover_openmp_package, args.evidence_root, args.worktree, args.output_dir)
        print(json.dumps({"package_identity": recovered["package_identity"], "runtime_comparison": recovered["runtime_comparison"]}, indent=2))
        return
    if args.inspect_metadata is not None:
        if args.url is not None or args.verify_provenance is not None:
            parser.error("metadata inspection is a separate mode")
        raw = args.inspect_metadata.read_bytes()
        summary = {"source_path": str(args.inspect_metadata), "source_sha256": sha(raw),
                   "helper_sha256": sha(Path(__file__).read_bytes()), "selected_metadata": metadata_summary(json.loads(raw))}
        write_new(args.output_dir / "summary.json", (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode())
        print(json.dumps(summary, indent=2, sort_keys=True))
        return
    if args.verify_provenance is not None:
        if args.evidence_root is None or args.url is not None:
            parser.error("verification requires evidence-root and does not accept URL")
        verified = verify_provenance(args.verify_provenance, args.evidence_root, args.worktree, args.output_dir)
        print(json.dumps({"status": verified["status"], "signature_independently_verified": verified["signature_independently_verified"]}))
        if not verified["signature_independently_verified"]:
            raise SystemExit(1)
        return
    record: dict[str, Any] = {"issue": 1457, "date": "2026-10-19", "helper_sha256": sha(Path(__file__).read_bytes()),
                              "candidate_code_executed": False, "rebuild_performed": False,
                              "exact_source_consumption_asserted": False, "signature_independently_verified": False}
    if args.url is not None:
        record["retrieval"] = retrieve(args.url, args.output_dir / args.name)
    else:
        if args.evidence_root is None:
            parser.error("exact-wheel provenance lookup requires evidence-root")
        record["inputs"] = bind_inputs(args.evidence_root, args.worktree)
        url = f"https://pypi.org/integrity/scikit-learn/1.8.0/{WHEEL}/provenance"
        path = args.output_dir / "provenance.json"
        record["retrieval"] = retrieve(url, path)
        if record["retrieval"]["http_status"] == 200:
            record["subject_preflight"] = preflight(json.loads(path.read_bytes()))
        else:
            record["status"] = "exact-wheel provenance unavailable at recorded request; no signature claim"
    write_new(args.output_dir / "receipt.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps({"output": str(args.output_dir), "http_status": record["retrieval"]["http_status"],
                      "bytes": record["retrieval"]["bytes"], "sha256": record["retrieval"]["sha256"],
                      "subject_preflight": "subject_preflight" in record}, indent=2))


if __name__ == "__main__":
    main()
