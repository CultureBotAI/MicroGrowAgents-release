#!/usr/bin/env python3
"""Retain macOS publisher/OpenMP evidence for #1457/#1465 (2026-10-19).

Inputs: hash-bound raw lookup, signature, package, source and comparison receipts.
Outputs: portable technical summary, notices, exact comparison/source records/index.
Raw source documents and identity-bearing API responses remain local, bound by hash.
No network, candidate execution, installation or rebuild.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from typing import Any
import zipfile


COMMIT = "646da0f072a8afef6a980aa427a710311e67eb9d"
RAW_BASE = "https://raw.githubusercontent.com/scikit-learn/scikit-learn/" + COMMIT
SOURCE_ROOT = "openmp-11.1.0.src/"
VERIFICATION_RECEIPT_SHA256 = "28c6bc05aeff0050e463c516b6982a67a4f419fd50ef1e62509eb897c639e7f8"
PROVENANCE_SHA256 = "262e284fc872f995b3991993fbed153080a5ff2d54221ae97ef51f8d0fd94a5e"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def portable_json(value: Any) -> bytes:
    """Refuse private absolute paths instead of silently rewriting primary evidence."""
    encoded = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    if any(marker in encoded for marker in (b"/Users/", b"/private/", b"/home/", b"X-Amz-Signature=", b"ghp_")):
        raise ValueError("Portable record contains private path or credential-shaped material")
    return encoded


def retrieved(directory: Path, filename: str, expected_url: str) -> tuple[bytes, dict[str, Any]]:
    """Recheck every source payload against its retained retrieval receipt."""
    receipt_bytes = (directory / "receipt.json").read_bytes()
    receipt = json.loads(receipt_bytes)
    record = receipt["retrieval"]
    if record["url"] != expected_url or record["http_status"] != 200 or record["file"] != filename:
        raise ValueError("Retrieval URL, status or filename differs from expected source")
    payload = (directory / filename).read_bytes()
    if record["sha256"] != sha(payload) or record["bytes"] != len(payload):
        raise ValueError("Retrieved payload differs from receipt")
    return payload, {"url": expected_url, "sha256": sha(payload), "bytes": len(payload),
                     "raw_relative_path": directory.name + "/" + filename, "retrieval_receipt_sha256": sha(receipt_bytes),
                     "retrieved_utc": record.get("retrieved_utc")}


def load_auditor() -> Any:
    path = Path(__file__).with_name("recover_macos_sklearn_publisher_20261019.py")
    spec = importlib.util.spec_from_file_location("mac_publisher_auditor", path)
    if spec is None or spec.loader is None:
        raise ValueError("Recovery helper unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_source_claims(record: dict[str, Any], source: dict[str, bytes], package: dict[str, bytes]) -> None:
    """Recompute derived patch and notice claims from exact package/source bytes."""
    patch_path = "info/recipe/parent/darwin_arm64.patch"
    expected_patch = {"path": patch_path, "sha256": sha(package[patch_path])}
    if record["declared_patch"] != expected_patch:
        raise ValueError("Source receipt patch claim differs from package bytes")
    source_license = source[SOURCE_ROOT + "LICENSE.txt"]
    package_license = package["info/licenses/LICENSE.txt"]
    expected_license = {"package_member": "info/licenses/LICENSE.txt", "package_sha256": sha(package_license),
                        "source_member": SOURCE_ROOT + "LICENSE.txt", "source_sha256": sha(source_license),
                        "byte_identical": package_license == source_license}
    if record["license_binding"] != expected_license:
        raise ValueError("Source receipt license claim differs from source/package bytes")
    expected_declarations = []
    for name, body in sorted(source.items()):
        if name.startswith(SOURCE_ROOT + "runtime/src/"):
            expected_declarations.append({"path": name, "sha256": sha(body),
                                          "spdx_identifiers": [value.decode("ascii").strip() for value in re.findall(rb"SPDX-License-Identifier:\s*([^\r\n]+)", body)]})
    if record["runtime_source_license_declarations"] != expected_declarations:
        raise ValueError("Source receipt license declarations differ from actual source headers")


def retain(raw: Path, evidence: Path, worktree: Path, output: Path) -> dict[str, Any]:
    """Verify canonical raw evidence before creating a new portable packet."""
    audit = load_auditor()
    helper_sha = sha(Path(audit.__file__).read_bytes())
    inputs = audit.bind_inputs(evidence, worktree)
    locations = [
        ("pypi-canary", "provenance.json", f"https://pypi.org/integrity/scikit-learn/1.8.0/{audit.WHEEL}/provenance"),
        ("publisher-workflow", "publish_pypi.yml", RAW_BASE + "/.github/workflows/publish_pypi.yml"),
        ("publisher-run", "publisher-run.json", "https://api.github.com/repos/scikit-learn/scikit-learn/actions/runs/20090307137"),
        ("wheel-workflow", "wheels.yml", RAW_BASE + "/.github/workflows/wheels.yml"),
        ("build-wheels-source", "build_wheels.sh", RAW_BASE + "/build_tools/wheels/build_wheels.sh"),
        ("before-build-source", "cibw_before_build.sh", RAW_BASE + "/build_tools/wheels/cibw_before_build.sh"),
        ("wheel-runs", "wheel-runs.json", "https://api.github.com/repos/scikit-learn/scikit-learn/actions/workflows/wheels.yml/runs?head_sha=" + COMMIT + "&per_page=100"),
        ("wheel-job", "job.json", "https://api.github.com/repos/scikit-learn/scikit-learn/actions/jobs/57570488968"),
        ("wheel-artifacts", "wheel-artifacts.json", "https://api.github.com/repos/scikit-learn/scikit-learn/actions/runs/20070376948/artifacts?per_page=100"),
        ("staging-release", "staging-release.json", "https://api.anaconda.org/release/scikit-learn-wheels-staging/scikit-learn/1.8.0"),
        ("openmp-release", "release.json", "https://api.anaconda.org/release/conda-forge/llvm-openmp/11.1.0"),
        ("macos-notice-source", "LICENSE_macos.txt", RAW_BASE + "/build_tools/wheels/LICENSE_macos.txt"),
    ]
    documents: dict[str, bytes] = {}
    sources = []
    for directory, name, url in locations:
        body, row = retrieved(raw / directory, name, url)
        documents[directory] = body
        sources.append(row)
    provenance = json.loads(documents["pypi-canary"])
    if sha(documents["pypi-canary"]) != PROVENANCE_SHA256:
        raise ValueError("Publisher provenance differs from independently verified canary")
    audit.preflight(provenance)
    verification_raw = (raw / "verified-canary/verification.json").read_bytes()
    if sha(verification_raw) != VERIFICATION_RECEIPT_SHA256:
        raise ValueError("Official signature verification receipt differs from retained successful run")
    verification = json.loads(verification_raw)
    if not (verification["signature_independently_verified"] is True and verification["exit_code"] == 0
            and verification["wheel_sha256"] == audit.WHEEL_SHA256
            and verification["provenance_sha256"] == sha(documents["pypi-canary"])
            and verification["expected_repository"] == audit.REPOSITORY
            and "pypi-attestations==0.0.30" in verification["command"]):
        raise ValueError("Signature verification record does not bind the expected wheel and repository")
    certificate_claims = audit.certificate_claims(provenance)
    if certificate_claims != verification["certificate_claims"]:
        raise ValueError("Derived certificate claims differ from retained signed certificate")
    claims = certificate_claims[0]["extension_values_by_oid"]
    if claims["1.3.6.1.4.1.57264.1.13"] != COMMIT or claims["1.3.6.1.4.1.57264.1.21"] != "https://github.com/scikit-learn/scikit-learn/actions/runs/20090307137/attempts/1":
        raise ValueError("Verified certificate commit/run differs from expected publisher")
    publisher = json.loads(documents["publisher-run"])
    runs = json.loads(documents["wheel-runs"])
    selected_runs = [row for row in runs["workflow_runs"] if row["id"] == 20070376948]
    job = json.loads(documents["wheel-job"])
    if len(selected_runs) != 1:
        raise ValueError("Exact wheel build run absent or ambiguous")
    wheel_run = selected_runs[0]
    for record in (publisher, wheel_run, job):
        if record["head_sha"] != COMMIT or record["conclusion"] != "success":
            raise ValueError("Build/publication record does not match successful source commit")
    if job["id"] != 57570488968 or job["name"] != "Build wheel for cp313-macosx_arm64-":
        raise ValueError("Unexpected platform-specific build job")
    staging = audit.select_distribution(json.loads(documents["staging-release"]), audit.WHEEL)
    if staging["sha256"] != audit.WHEEL_SHA256 or staging["size"] != (evidence / audit.WHEEL_DIRECTORY / audit.WHEEL).stat().st_size:
        raise ValueError("Staging registry does not match exact wheel identity")
    package = audit.select_distribution(json.loads(documents["openmp-release"]), audit.OPENMP_PACKAGE)
    expected_package_url = "https://anaconda.org/conda-forge/llvm-openmp/11.1.0/download/" + audit.OPENMP_PACKAGE
    if expected_package_url.encode() not in documents["build-wheels-source"]:
        raise ValueError("Build script no longer pins the exact OpenMP package")
    package_payload = (raw / "openmp-package-canary" / Path(audit.OPENMP_PACKAGE).name).read_bytes()
    audit.verify_package_payload(package_payload, package["md5"], package["size"])
    package_members = audit.validate_openmp_package(package_payload)
    rendered_source = audit.source_recipe_identity(package_members["info/recipe/meta.yaml"])
    source_raw = (raw / "openmp-source-final/receipt.json").read_bytes()
    source_record = json.loads(source_raw)
    source_payload = (raw / "openmp-source-final/openmp-11.1.0.src.tar.xz").read_bytes()
    if sha(source_payload) != audit.OPENMP_SOURCE_SHA256 or source_record["source_archive_sha256"] != audit.OPENMP_SOURCE_SHA256 or source_record["helper_sha256"] != helper_sha:
        raise ValueError("Source archive/receipt/helper identity mismatch")
    source_members = audit.archive_members(source_payload)
    expected_inventory = [{"path": name, "sha256": sha(body), "bytes": len(body)} for name, body in sorted(source_members.items())]
    if source_record["regular_source_members"] != expected_inventory:
        raise ValueError("Source member inventory differs from retained archive")
    if source_record["source"] != rendered_source or source_record["package_sha256"] != sha(package_payload) or source_record["rendered_recipe_sha256"] != sha(package_members["info/recipe/meta.yaml"]):
        raise ValueError("Derived source identity differs from exact package recipe")
    check_source_claims(source_record, source_members, package_members)
    source_license = source_members[SOURCE_ROOT + "LICENSE.txt"]
    if source_license != package_members["info/licenses/LICENSE.txt"]:
        raise ValueError("Source and package license bytes differ")
    comparison_raw = (raw / "openmp-runtime-final-v2/comparison.json").read_bytes()
    comparison_record = json.loads(comparison_raw)
    with zipfile.ZipFile(evidence / audit.WHEEL_DIRECTORY / audit.WHEEL) as archive:
        runtime = archive.read(audit.LIBOMP)
        wheel_notice = archive.read("scikit_learn-1.8.0.dist-info/licenses/COPYING")
    comparison = audit.compare_macho(package_members["lib/libomp.dylib"], runtime)
    if comparison_record["comparison"] != comparison or comparison_record["helper_sha256"] != helper_sha:
        raise ValueError("Runtime comparison or helper differs from recomputed receipt")
    if not comparison["all_file_backed_sections_identical"] or comparison["bytes_differing_outside_load_commands_and_signature_ranges"]:
        raise ValueError("Runtime source-package correspondence no longer matches observed payload")
    examples = []
    for name in ("runtime/src/kmp_runtime.cpp", "runtime/src/thirdparty/ittnotify/ittnotify_static.cpp", "runtime/src/thirdparty/ittnotify/legacy/ittnotify.h"):
        body = source_members[SOURCE_ROOT + name]
        if b"SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception" not in body:
            raise ValueError("Expected source-specific license declaration missing")
        examples.append({"path": SOURCE_ROOT + name, "sha256": sha(body), "declared_expression": "Apache-2.0 WITH LLVM-exception"})
    package_record = json.loads((raw / "openmp-package-canary/receipt.json").read_bytes())
    if package_record["package_identity"]["sha256"] != sha(package_payload):
        raise ValueError("Package canary receipt mismatch")
    summary = {
        "issue": 1457, "review_issue": 1465, "scope": "Exact retained macOS ARM64 CPython 3.13 scikit-learn 1.8.0 wheel and its bundled OpenMP runtime",
        "inputs": inputs, "helper_sha256": helper_sha, "retainer_sha256": sha(Path(__file__).read_bytes()),
        "raw_root_relative_to_worktree": str(raw.relative_to(worktree)) if raw.is_absolute() else str(raw),
        "sources": sources,
        "publisher_verification": {"status": "verified", "signature_independently_verified": True, "exit_code": 0,
                                   "tool": "pypi-attestations==0.0.30", "expected_repository": audit.REPOSITORY,
                                   "raw_verification_sha256": sha(verification_raw), "lookup_helper_at_verification_sha256": verification["lookup_helper_sha256"],
                                   "verification_helper_sha256": verification["verifier_helper_sha256"],
                                   "certificate_der_sha256": verification["certificate_claims"][0]["certificate_der_sha256"],
                                   "source_commit": COMMIT, "publish_run": audit.metadata_summary(publisher),
                                   "scope_limit": "Publication attestation: workflow fetched existing staging wheels; not a build attestation."},
        "wheel_build_metadata": {"status": "correlated", "run": audit.metadata_summary(wheel_run), "job": audit.metadata_summary(job),
                                 "artifact_inventory": audit.metadata_summary(json.loads(documents["wheel-artifacts"])),
                                 "scope_limit": "Successful matching source/platform job; missing job artifact prevents direct artifact-to-job digest proof."},
        "staging_artifact_identity": {"status": "verified", "filename": audit.WHEEL, "sha256": staging["sha256"], "bytes": staging["size"],
                                      "upload_time": staging["upload_time"], "matches_retained_and_pypi_wheel": True,
                                      "scope_limit": "Current staging metadata reports the exact artifact hash; historical job consumption is not separately attested."},
        "openmp_package_identity": {"status": "verified", "basename": audit.OPENMP_PACKAGE, "sha256": sha(package_payload), "md5": package["md5"],
                                    "bytes": len(package_payload), "registry_sha256": package["sha256"], "upload_time": package["upload_time"],
                                    "registry_label": package["attrs"]["license"], "source_metadata_member": "info/recipe/meta.yaml",
                                    "rendered_recipe_sha256": sha(package_members["info/recipe/meta.yaml"]),
                                    "authenticity_limit": package_record["package_identity"]["authenticity_limit"]},
        "source_identity": {"status": "verified_declared_source", "recipe": rendered_source,
                            "archive_sha256": sha(source_payload), "archive_bytes": len(source_payload),
                            "patch": source_record["declared_patch"], "source_receipt_sha256": sha(source_raw)},
        "runtime_correspondence": {"status": "verified_byte_comparison_correlated_lineage", "comparison_record_sha256": sha(comparison_raw),
                                   **{key: value for key, value in comparison.items() if not key.endswith("_layout")}},
        "licensing": {"source_expression": "Apache-2.0 WITH LLVM-exception", "source_notice_sha256": sha(source_license),
                      "source_and_package_notice_identical": True, "source_notice_contains_legacy_terms": "NCSA OR MIT and Intel patent grant, retained in full; not inferred as blanket alternatives for every later source file.",
                      "source_file_examples": examples, "wheel_notice_sha256": sha(wheel_notice),
                      "generic_upstream_llvm_notice_is_wheel_suffix": wheel_notice.endswith(documents["macos-notice-source"]),
                      "full_specific_openmp_notice_occurs_in_wheel": source_license in wheel_notice,
                      "disposition": "Retain actual OpenMP and feedstock notices for release-notice aggregation under #1462; registry NCSA shorthand does not replace source-specific terms. No blanket CSS clearance."},
        "remaining_limits": [
            "No original build log, signed wheel-build material list, compiler invocation or package installation receipt was recovered for this macOS job.",
            "Package and wheel whole-file hashes differ; all 13 file-backed sections match and remaining differing bytes are confined to Mach-O headers/load commands and signature ranges.",
            "Embedded conda recipe declares the source archive, patch and build dependencies; it is not an independent source-to-object or linker-selection attestation.",
            "Exact source selection, compiler/SDK/header incorporation and any linker-dead-section survival are not exhaustively proven by this packet.",
            "Anaconda's older OpenMP entry has no historical SHA256; verified HTTPS, registry MD5, new SHA256 and exact byte comparison provide the recorded authentication boundary.",
        ],
        "candidate_code_executed": False, "installed": False, "rebuild_performed": False,
    }
    artifacts = {
        "summary.json": portable_json(summary),
        "pypi-provenance.json": documents["pypi-canary"],
        "runtime-comparison.json": comparison_raw,
        "source-receipt.json": source_raw,
        "package-receipt.json": portable_json(package_record),
        "notices/openmp-11.1.0-LICENSE.txt": source_license,
        "notices/openmp-feedstock-LICENSE.txt": package_members["info/recipe/parent/LICENSE"],
        "notices/scikit-learn-wheel-COPYING.txt": wheel_notice,
        "source-records/darwin_arm64.patch": package_members["info/recipe/parent/darwin_arm64.patch"],
        "source-records/build-llvm-openmp.sh": package_members["info/recipe/build-llvm-openmp.sh"],
    }
    for name, body in artifacts.items():
        if name.endswith(".json"):
            portable_json(json.loads(body))
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for name, body in artifacts.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(body)
        if destination.read_bytes() != body:
            raise ValueError("Retention copy differs")
        records.append({"path": name, "sha256": sha(body), "bytes": len(body)})
    index = {"issue": 1457, "retainer_sha256": sha(Path(__file__).read_bytes()), "recovery_helper_sha256": helper_sha,
             "files": records, "raw_document_policy": "Full upstream workflows/API bodies/source archives remain local and are referenced by original URL and SHA256. Exact notices and passive comparison records retained here."}
    with (output / "index.json").open("xb") as stream:
        stream.write(portable_json(index))
    return index


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, default=Path("."))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    index = retain(args.raw_root, args.evidence_root, args.worktree, args.output_dir)
    print(json.dumps({"output": str(args.output_dir), "files": len(index["files"]), "recovery_helper_sha256": index["recovery_helper_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
