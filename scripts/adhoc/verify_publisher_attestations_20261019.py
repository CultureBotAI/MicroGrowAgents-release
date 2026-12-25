#!/usr/bin/env python3
"""Verify retained publisher attestations for issue #1457 (2026-10-19).

Inputs: October 15 scope/wheel inventory, retained provenance objects and wheels.
Output: a new JSON receipt with independent repository/hash binding, official
verifier commands, exit codes, logs and resolved tool environment. This checks
publisher signatures only, not complete build inputs or licence eligibility.
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
from urllib.request import urlopen


TOOL_SPEC = "pypi-attestations==0.0.30"
EVIDENCE_DIR = Path("provenance/license_alternatives/20261015-upstream-review")
PUBLISHER_DOCUMENTS = (
    "https://raw.githubusercontent.com/matplotlib/matplotlib-release/"
    "59007f6735d837d8e343ac2c55cdb50f9a2490be/README.md",
    "https://raw.githubusercontent.com/matplotlib/matplotlib/"
    "d7a19fbf48918c1a99f771c954c49c14ea95fc5d/doc/devel/release_guide.rst",
)
PUBLISHER_DOCUMENT_HASHES = (
    "9b8ad1042dc895404ca749dd9077f8b1eb55c402cd6461483b3210709f069c1a",
    "3585fa76db3cf1c3cad563582fcb60ed60fd0e9fa78d9355cdcb62378e06a2d9",
)


def sha256(path: Path) -> str:
    """Hash a retained file without importing or executing its contents."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_hash(path: Path, expected: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", expected) or sha256(path) != expected:
        raise ValueError(f"sha256 mismatch: {path}")


def _repository_url(value: str) -> str:
    # The historical inventory contains one http URL; normalize the scheme only.
    match = re.fullmatch(r"https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/?", value)
    if not match:
        raise ValueError(f"Unsupported expected repository: {value}")
    return f"https://github.com/{match.group(1)}"


def _within(root: Path, relative: str) -> Path:
    path = root / relative
    if Path(relative).is_absolute() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Retained path escapes evidence directory: {relative}")
    return path


def publisher_repository(
    package: str, source_repository: str, evidence: dict[str, Any] | None,
) -> str:
    """Apply only the separately documented Matplotlib publisher/source distinction."""
    if package != "matplotlib" or evidence is None:
        return source_repository
    documents = evidence.get("documents", [])
    if source_repository != "https://github.com/matplotlib/matplotlib" or (
        [document["url"] for document in documents] != list(PUBLISHER_DOCUMENTS)
    ):
        raise ValueError("Missing independent publisher identity documents")
    for document, expected_hash in zip(documents, PUBLISHER_DOCUMENT_HASHES, strict=True):
        if hashlib.sha256(document["text"].encode()).hexdigest() != expected_hash or (
            document["sha256"] != expected_hash
        ):
            raise ValueError("Independent publisher identity document sha256 mismatch")
    if "official [Matplotlib releases" not in documents[0]["text"] or (
        "matplotlib/matplotlib-release" not in documents[1]["text"]
    ):
        raise ValueError("Independent publisher identity documents lack the reviewed mapping")
    return "https://github.com/matplotlib/matplotlib-release"


def record_publisher_identity(output: Path) -> None:
    """Retain primary documentation at fixed commits, without reading any attestation."""
    documents = []
    for url in PUBLISHER_DOCUMENTS:
        with urlopen(url, timeout=60) as response:
            content = response.read()
        documents.append({"url": url, "sha256": hashlib.sha256(content).hexdigest(), "text": content.decode()})
    evidence = {"documents": documents, "retrieved_utc": datetime.now(timezone.utc).isoformat()}
    publisher_repository("matplotlib", "https://github.com/matplotlib/matplotlib", evidence)
    write_new_report(output, evidence)
    for document in documents:
        print(f"{document['sha256']} {document['url']}")


def prepare_trial(
    evidence_root: Path,
    wheel_directory: Path,
    package: str,
    trial: dict[str, Any],
    expected_repository: str,
) -> dict[str, Any]:
    """Bind bytes, statement subject and publisher to independent inventory inputs."""
    expected_repository = _repository_url(expected_repository)
    filename = trial["filename"]
    if Path(filename).name != filename:
        raise ValueError("Wheel filename must be a basename")
    wheel = _within(wheel_directory, filename)
    _check_hash(wheel, trial["sha256"])
    result: dict[str, Any] = {
        "package": package,
        "wheel_path": str(wheel),
        "wheel_sha256": trial["sha256"],
        "expected_repository": expected_repository,
        "expected_repository_source": str(EVIDENCE_DIR / "scope.json"),
        "signature_independently_verified": False,
    }
    retained = trial["publisher_provenance"]
    if "path" not in retained:
        result.update(status="unavailable", reason=retained["status"])
        return result
    provenance_path = _within(evidence_root, retained["path"])
    _check_hash(provenance_path, retained["sha256"])
    result.update(
        provenance_path=str(provenance_path),
        provenance_sha256=retained["sha256"],
    )
    provenance = json.loads(provenance_path.read_bytes())
    bundles = provenance["attestation_bundles"]
    if not bundles:
        raise ValueError("empty attestation bundles")
    for bundle in bundles:
        publisher = bundle["publisher"]
        if publisher.get("kind") != "GitHub" or (
            f"https://github.com/{publisher['repository']}" != expected_repository
        ):
            raise ValueError(
                f"publisher repository does not match independent scope: {package}; "
                f"expected {expected_repository}, claimed {publisher.get('repository')}"
            )
        if not bundle["attestations"]:
            raise ValueError("empty attestations")
        for attestation in bundle["attestations"]:
            statement = json.loads(base64.b64decode(attestation["envelope"]["statement"], validate=True))
            expected_subject = [{"name": filename, "digest": {"sha256": trial["sha256"]}}]
            if statement.get("subject") != expected_subject:
                raise ValueError(f"attestation subject does not bind retained wheel: {package}")
    result["status"] = "ready_for_verification"
    return result


def verification_command(row: dict[str, Any]) -> list[str]:
    """Build the pinned official CLI command without accepting publisher-supplied trust."""
    return [
        "uv", "tool", "run", "--from", TOOL_SPEC,
        "pypi-attestations", "verify", "pypi",
        "--repository", row["expected_repository"],
        "--provenance-file", row["provenance_path"], row["wheel_path"],
    ]


def _capture(command: list[str], cache: Path) -> dict[str, Any]:
    environment = os.environ.copy()
    overrides = {
        "UV_CACHE_DIR": str(cache),
        "XDG_CACHE_HOME": str(cache / "xdg-cache"),
        "XDG_DATA_HOME": str(cache / "xdg-data"),
    }
    environment.update(overrides)
    completed = subprocess.run(command, capture_output=True, text=True, env=environment, check=False)
    return {
        "command": command,
        "exit_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "environment_overrides": overrides,
    }


def run_verifier(row: dict[str, Any], cache: Path) -> dict[str, Any]:
    """Run official signature validation only after a final byte-identity check."""
    if row["status"] != "ready_for_verification":
        raise ValueError("Only independently preflighted input may reach the verifier")
    _check_hash(Path(row["wheel_path"]), row["wheel_sha256"])
    _check_hash(Path(row["provenance_path"]), row["provenance_sha256"])
    captured = _capture(verification_command(row), cache)
    # Inputs are rechecked after the subprocess as well, before success is recorded.
    _check_hash(Path(row["wheel_path"]), row["wheel_sha256"])
    _check_hash(Path(row["provenance_path"]), row["provenance_sha256"])
    verified = captured["exit_code"] == 0
    return {
        **row,
        **captured,
        "status": "verified" if verified else "verification_failed",
        "signature_independently_verified": verified,
    }


def write_new_report(output: Path, report: dict[str, Any]) -> None:
    """Exclusively create a receipt, including refusal of dangling symlinks."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")


def describe_environment() -> dict[str, Any]:
    """Describe the actual verification tool environment without importing audited wheels."""
    distributions = []
    for distribution in metadata.distributions():
        files = distribution.files or []
        metadata_files = [path for path in files if str(path).endswith(".dist-info/METADATA")]
        distributions.append({
            "name": distribution.metadata["Name"],
            "version": distribution.version,
            "metadata": [{
                "path": str(distribution.locate_file(path)),
                "sha256": sha256(Path(str(distribution.locate_file(path)))),
            } for path in metadata_files],
        })
    return {
        "python_executable": sys.executable,
        "python_version": sys.version,
        "distributions": sorted(distributions, key=lambda item: item["name"].lower()),
    }


def select_inventory(
    scope: dict[str, Any], inventory: list[dict[str, Any]], requested: list[str] | None,
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Reject empty, incomplete or ambiguous inventory before any external command."""
    packages = scope["packages"]
    if not packages or not inventory:
        raise ValueError("Both scope and wheel inventory must be nonempty")
    names = [package["name"] for package in packages]
    inventoried = [package["name"] for package in inventory]
    if len(set(names)) != len(names) or len(set(inventoried)) != len(inventoried):
        raise ValueError("Duplicate names in scope or wheel inventory")
    if set(names) != set(inventoried):
        raise ValueError("scope and wheel inventory do not cover the same packages")
    selected = [package for package in inventory if not requested or package["name"] in requested]
    if not selected or (requested and set(requested) != {package["name"] for package in selected}):
        raise ValueError("Selected package is absent from retained inventory")
    custom_builds = {package["name"]: package.get("custom_build") for package in packages}
    for package in inventory:
        name = package["name"]
        custom_build = custom_builds[name]
        if type(custom_build) is not bool:
            raise ValueError(f"scope custom_build must be an explicit boolean: {name}")
        trials = package.get("trials")
        if not custom_build and (not isinstance(trials, list) or not trials):
            raise ValueError(f"Upstream package lacks retained wheel trials: {name}")
        if trials is not None and not isinstance(trials, list):
            raise ValueError(f"Invalid wheel inventory trials for {name}")
    return {package["name"]: package["repository"] for package in packages}, selected


def main(argv: list[str] | None = None) -> int:
    """Verify selected retained inputs and record both successes and explicit limitations."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--wheel-directory", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--package", action="append", help="Select one package for the canary")
    parser.add_argument("--describe-environment", action="store_true")
    parser.add_argument("--record-publisher-identity", type=Path)
    parser.add_argument("--publisher-identity-evidence", type=Path)
    args = parser.parse_args(argv)
    if args.record_publisher_identity:
        record_publisher_identity(args.record_publisher_identity)
        return 0
    if args.describe_environment:
        print(json.dumps(describe_environment(), indent=2, sort_keys=True))
        return 0
    if any(value is None for value in (args.evidence_root, args.wheel_directory, args.output, args.cache)):
        parser.error("--evidence-root, --wheel-directory, --output and --cache are required")
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    evidence_root = args.evidence_root.resolve()
    wheel_directory = args.wheel_directory.resolve()
    scope_path = evidence_root / EVIDENCE_DIR / "scope.json"
    inventory_path = evidence_root / EVIDENCE_DIR / "wheel-summary.json"
    scope_bytes = scope_path.read_bytes()
    inventory_bytes = inventory_path.read_bytes()
    scope = json.loads(scope_bytes)
    inventory = json.loads(inventory_bytes)["results"]
    expected, selected = select_inventory(scope, inventory, args.package)
    publisher_evidence = None
    if args.publisher_identity_evidence:
        publisher_evidence = json.loads(args.publisher_identity_evidence.read_bytes())
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    prefix = ["uv", "tool", "run", "--from", TOOL_SPEC]
    help_receipt = _capture(prefix + ["pypi-attestations", "verify", "pypi", "--help"], cache)
    environment_receipt = _capture(
        prefix + ["python", str(Path(__file__).resolve()), "--describe-environment"], cache,
    )
    if help_receipt["exit_code"] or environment_receipt["exit_code"]:
        raise RuntimeError(f"Official verifier setup failed: {help_receipt}; {environment_receipt}")
    results = []
    for package in selected:
        name = package["name"]
        if not package.get("trials"):
            results.append({
                "package": name, "status": "not_applicable_custom_build",
                "reason": "Independent scope identifies a custom build without upstream wheel trials",
                "exclusion_source": str(scope_path), "scope_custom_build": True,
                "signature_independently_verified": False,
            })
            continue
        for trial in package["trials"]:
            try:
                repository = publisher_repository(name, expected[name], publisher_evidence)
                row = prepare_trial(evidence_root, wheel_directory, name, trial, repository)
                row["source_repository"] = expected[name]
                if repository != expected[name]:
                    row["expected_repository_source"] = str(args.publisher_identity_evidence)
                    row["publisher_identity_evidence_sha256"] = sha256(args.publisher_identity_evidence)
                if row["status"] == "ready_for_verification":
                    row = run_verifier(row, cache)
            except (OSError, ValueError, KeyError) as error:
                row = {
                    "package": name, "status": "preflight_or_integrity_failed",
                    "reason": str(error), "signature_independently_verified": False,
                    "retained_trial": trial,
                    "expected_repository": expected.get(name),
                }
            results.append(row)
    report = {
        "issue": 1457,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tool_spec": TOOL_SPEC,
        "script_sha256": sha256(Path(__file__)),
        "invocation": sys.argv,
        "input_metadata": [
            {"path": str(scope_path), "sha256": hashlib.sha256(scope_bytes).hexdigest()},
            {"path": str(inventory_path), "sha256": hashlib.sha256(inventory_bytes).hexdigest()},
        ],
        "tool_help": help_receipt,
        "tool_environment": environment_receipt,
        "publisher_identity_evidence": publisher_evidence,
        "trust_cache_files": [
            {"path": str(path.relative_to(cache)), "sha256": sha256(path)}
            for subdir in (cache / "xdg-cache", cache / "xdg-data")
            for path in sorted(subdir.rglob("*")) if path.is_file()
        ],
        "results": results,
        "limits": [
            "Successful publisher validation does not establish exhaustive incorporated-source identity.",
            "No build reproduction or legal licence-eligibility conclusion is made.",
            "Unavailable provenance is the prior retrieval state; this script does not claim it is absent today.",
        ],
    }
    write_new_report(args.output, report)
    print(f"Recorded {len(results)} scoped results in {args.output}")
    return 1 if any(row["status"].endswith("failed") for row in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
