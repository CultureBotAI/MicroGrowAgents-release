#!/usr/bin/env python3
"""Build an evidence-bound, non-installable dependency acquisition draft.

Purpose/date/issue: passive acquisition inventory, 2026-10-19, #1457.
Inputs: pinned candidate lock/profile, installed audits, reviewed native receipts,
custom acquisition contract and retained wheel/installed-metadata bytes.
Outputs: a new deterministic JSON packet; never resolves, imports, installs,
executes, rebuilds or downloads candidate code.
"""

from __future__ import annotations

import argparse
import email.parser
import hashlib
import json
import re
import tomllib
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import unquote, urlparse

from packaging.markers import Marker
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from scripts.adhoc.assemble_notice_collection_1462 import file_digest, relative, safe_path
from scripts.adhoc.build_custom_acquisition_contract_20261019 import (
    LINUX,
    MACOS,
    PROFILES,
    SOURCE_PREFIX,
    validate_contract,
)

Json = dict[str, Any]
BASE = Path("provenance/license_audit/20261019")
LOCK_SHA = "baa74863f647a7afb92ad887bd1cec9cf4ab993bae90bf8815ce267044f8555f"
PROFILE_SHA = "219a77345eaac0e39078175389dedf2f62973d20a1a002d2e80f61ee5ef3450a"
CUSTOM_SHA = "c9a73e5f575bb4452358768e204e97cb09e86125c2919a64ac49e5cea0486a79"
NATIVE_PINS = {
    "records/upstream-audit-linux-full-v3/summary.json": "6b31640d67d16f24347f68da85c4b548ce6265c648cbc0f1dbbaabe1b4e09dbe",
    "records/mac-native-audit-final/summary.json": "6a114b9550449989ff5424248962e3e874a2f85a4f322447ce20ab3dcbcb57ad",
    "incorporation/numpy-macos.json": "dce8b9e6041ef9c26e40e3856caae9360492b16b51175ea2ff9b403ebb28d3be",
}
AUDITS = {
    LINUX: ("provenance/license_alternatives/20261014-release-candidate/linux/aarch64/candidate-audit.json", "60b17b95b157d402d04be9be7ab58addfd8782ca5dc2c16f36f6d18f07f714d6"),
    MACOS: ("provenance/license_alternatives/20261014-migration/candidate-environment-audit.json", "f33c3c6acd1b9153f5e6cb69ef19162e019d8fdb002b73c2b5589a06cf577ff3"),
}
SITE = Path("tmp/license-linux-20261014/candidate-env/lib/python3.13/site-packages")
MAC_WHEELS = Path("tmp/handoffs/codex-upstream-binary-source-20261019/audit-tmp/mac-native-audit-final/wheels")
LOGGING_WHEELS = {
    "tmp/license-linux-20261014/uv-cache/sdists-v9/pypi/pytest-logging/2015.11.4/vglJNOpS4QSkJBy2-YAPn/pytest_logging-2015.11.4-py3-none-any.whl": "db65d9ba917aa168067b72a9052510671e56714e71a8ec7de12d8717f9315f2d",
    "tmp/license-linux-20261014/uv-cache/sdists-v9/pypi/pytest-logging/2015.11.4/t6P_ovSW_YZ4zxXrd7LtL/pytest_logging-2015.11.4-py3-none-any.whl": "76a8bceadcd109de711058d9580730b4915f3af99e4fe36ba16f0422f4aa4f7a",
}
# Filled only after the full producer run and independently reviewed thereafter.
# This anchors retained observations; offline replay does not reopen original inputs.
OBSERVATIONS_SHA = "248f0eb7385ab3d7de9ba1c3e93c8cdae0176244d10a38b31156db6c5ab16c9e"
LIMITS = [
    "This is a draft inventory of the retained candidate's locked runtime dependency closure, not an installable release.",
    "A compatible or unique locked wheel is a proposal, not proof of the original installed archive.",
    "Recorded installed metadata and reviewed native-member matches have narrower scope than whole installed-distribution equality.",
    "pytest-logging has two retained built ZIPs with equal member payloads; neither is selected as the historical or future release archive.",
    "macOS Multiprocess's installed version is recorded, but its original wheel tag/archive remains unresolved.",
    "The two macOS NumPy static archives were absent from the original installed audit; the recorded environment is no longer retained at its named location.",
    "No source-incorporation completeness, licensing clearance, release approval or publication is asserted.",
]


def encoded(value: object) -> bytes:
    """Canonical bytes for deterministic records."""
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def pinned_bytes(path: Path, expected: str) -> bytes:
    """Read a regular source and fail on hash drift or symlink traversal."""
    safe_path(path)
    if not path.is_file():
        raise ValueError(f"regular input file required: {path.name}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"input hash differs: {path.name}")
    return data


def fresh_output(path: Path) -> None:
    """Refuse existing outputs and any symlink ancestor before writing."""
    safe_path(path)
    path.mkdir(parents=True, exist_ok=False)


def environment(profile: str) -> dict[str, str]:
    """Use an explicit retained target; never take marker values from this host."""
    if profile not in (LINUX, MACOS):
        raise ValueError("unknown target profile")
    return {
        "implementation_name": "cpython", "implementation_version": "3.13.12",
        "os_name": "posix", "platform_machine": "aarch64" if profile == LINUX else "arm64",
        "platform_python_implementation": "CPython",
        "platform_system": "Linux" if profile == LINUX else "Darwin",
        "python_full_version": "3.13.12", "python_version": "3.13",
        "sys_platform": "linux" if profile == LINUX else "darwin", "extra": "",
    }


def active(marker: str | None, profile: str) -> bool:
    """Evaluate supported runtime markers with no selected extras or host defaults."""
    if not marker:
        return True
    if re.search(r"\b(platform_release|platform_version|extras|dependency_groups)\b", marker):
        raise ValueError("unsupported marker needs an explicit retained target value")
    return Marker(marker).evaluate(environment(profile))


def dependency_closure(lock: Json, profile: str) -> tuple[list[Json], list[Json]]:
    """Join each active dependency to exactly one lock node, including source forks."""
    environment(profile)
    packages = lock.get("package", [])
    identities = [(canonicalize_name(p["name"]), str(Version(p["version"])), json.dumps(p["source"], sort_keys=True)) for p in packages]
    if len(identities) != len(set(identities)):
        raise ValueError("duplicate lock package identity")
    roots = [p for p in packages if canonicalize_name(p["name"]) == "microgrowagents"]
    if len(roots) != 1:
        raise ValueError("one candidate project root required")
    selected: dict[str, Json] = {}
    edges: list[Json] = []
    queue = [roots[0]]
    visited: set[str] = set()
    while queue:
        parent = queue.pop(0)
        parent_name = canonicalize_name(parent["name"])
        if parent_name in visited:
            continue
        visited.add(parent_name)
        for dependency in parent.get("dependencies", []):
            if not active(dependency.get("marker"), profile):
                continue
            if dependency.get("extra") or dependency.get("extras"):
                raise ValueError("selected extras are outside this retained profile")
            name = canonicalize_name(dependency["name"])
            candidates = [
                p for p in packages
                if canonicalize_name(p["name"]) == name
                and ("version" not in dependency or Version(p["version"]) == Version(dependency["version"]))
                and ("source" not in dependency or p["source"] == dependency["source"])
                and (not p.get("resolution-markers") or any(active(m, profile) for m in p["resolution-markers"]))
            ]
            if len(candidates) != 1:
                raise ValueError(f"missing or ambiguous dependency: {name}")
            node = candidates[0]
            if name in selected and selected[name] != node:
                raise ValueError(f"conflicting dependency forks: {name}")
            selected[name] = node
            edges.append({"from": parent_name, "to": name, "marker": dependency.get("marker"), "version": str(Version(node["version"]))})
            queue.append(node)
    if not selected:
        raise ValueError("empty dependency closure")
    return [selected[k] for k in sorted(selected)], sorted(edges, key=lambda e: (e["from"], e["to"]))


def check_installed(packages: list[Json], installed: dict[str, str]) -> None:
    """Require exact version/name coverage, excluding the project wheel itself."""
    expected = {canonicalize_name(p["name"]): str(Version(p["version"])) for p in packages}
    actual = {canonicalize_name(n): str(Version(v)) for n, v in installed.items() if canonicalize_name(n) != "microgrowagents"}
    if expected != actual:
        raise ValueError(f"installed inventory differs: missing={sorted(expected.keys()-actual.keys())}, extra={sorted(actual.keys()-expected.keys())}, versions={sorted(n for n in expected.keys() & actual.keys() if expected[n] != actual[n])}")


def locked_wheels(package: Json) -> list[Json]:
    """Preserve every registry wheel alternative; validate declared identity."""
    result = []
    for row in package.get("wheels", []):
        if "url" not in row:
            continue
        url = row["url"]
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc != "files.pythonhosted.org":
            raise ValueError("unexpected locked artifact URL")
        filename = unquote(Path(parsed.path).name)
        name, version, _, tags = parse_wheel_filename(filename)
        if name != canonicalize_name(package["name"]) or version != Version(package["version"]):
            raise ValueError("wheel name/version differs from lock node")
        checksum = row["hash"].removeprefix("sha256:")
        if not re.fullmatch("[0-9a-f]{64}", checksum):
            raise ValueError("invalid locked wheel hash")
        result.append({"filename": filename, "url": url, "sha256": checksum, "bytes": row["size"], "tags": sorted(map(str, tags))})
    if len({r["filename"] for r in result}) != len(result):
        raise ValueError("duplicate locked wheel filename")
    return result


def choose_artifact(package: Json, profile: str, installed: Json | None, native: Json | None, custom: Json) -> Json:
    """Separate proposals, retained bytes and historical identity without auto-selection."""
    name = canonicalize_name(package["name"])
    row: Json = {"name": name, "version": str(Version(package["version"])), "source": package["source"],
                 "installed_metadata": installed, "proposal": None, "retained_archive": None,
                 "historical_identity": {"status": "version_metadata_only", "whole_archive_verified": False}}
    if "path" in package["source"]:
        matches = [a for a in custom.get("artifacts", []) if a["distribution"] == name and a["version"] == package["version"] and profile in a["profiles"] and package["source"]["path"] == "wheels/" + a["filename"]]
        if len(matches) != 1:
            raise ValueError(f"custom artifact binding missing: {name}")
        artifact = matches[0]
        row["proposal"] = {"basis": "reviewed_custom_contract", "custom_artifact_id": artifact["id"], "filename": artifact["filename"], "sha256": artifact["sha256"], "bytes": artifact["bytes"], "url": None}
        row["historical_identity"]["status"] = "reviewed_retained_custom_artifact"
        return row
    wheels = locked_wheels(package)
    row["locked_wheel_alternatives"] = wheels
    row["locked_sdist"] = package.get("sdist")
    if native is not None:
        matches = [w for w in wheels if w["filename"] == native["filename"] and w["sha256"] == native["sha256"]]
        if len(matches) != 1:
            raise ValueError(f"reviewed native wheel is not exactly in lock: {name}")
        row["proposal"] = {"basis": "reviewed_native_artifact", **matches[0]}
        row["historical_identity"] = {"status": "reviewed_native_member_scope", "whole_archive_verified": False, "native_evidence": native}
    elif not wheels:
        row["historical_identity"]["status"] = "source_build_archive_unresolved"
    else:
        pure = [w for w in wheels if all(t.endswith("-none-any") for t in w["tags"])]
        matches = [w for w in pure if installed and set(w["tags"]) == set(installed["tags"])]
        if len(matches) == 1:
            row["proposal"] = {"basis": "installed_wheel_tag_and_lock", **matches[0]}
            row["historical_identity"]["status"] = "installed_tag_not_archive_identity"
        elif installed:
            row["historical_identity"]["status"] = "installed_tag_conflicts_locked_wheel"
        elif len(wheels) == 1 and len(pure) == 1:
            row["proposal"] = {"basis": "unique_locked_pure_wheel", **pure[0]}
        else:
            row["historical_identity"]["status"] = "unresolved_wheel_choice"
    return row


def archive_inventory(path: Path) -> Json:
    """Hash all ZIP payloads without extracting or running them; retain duplicate safety."""
    before = file_digest(path)
    members: dict[str, Json] = {}
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            relative(info.filename)
            if info.filename in members:
                raise ValueError("duplicate wheel member")
            if (info.external_attr >> 16) & 0o170000 == 0o120000 or info.file_size > 300_000_000:
                raise ValueError("unsafe wheel member")
            data = archive.read(info)
            members[info.filename] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    if not members or file_digest(path) != before:
        raise ValueError("empty or changed wheel")
    return {"sha256": before, "bytes": path.stat().st_size, "members": members}


def compare_installed_payload(site: Path, members: dict[str, Json]) -> Json:
    """Compare retained payloads, keeping installer-rewritten RECORD explicitly separate."""
    compared = []
    excluded = []
    for member, expected in sorted(members.items()):
        relative(member)
        if member.endswith(".dist-info/RECORD"):
            excluded.append(member)
            continue
        path = site / member
        safe_path(path)
        observed = file_digest(path) if path.is_file() else None
        size = path.stat().st_size if path.is_file() else None
        compared.append({"member": member, "sha256": observed, "bytes": size,
                         "matches": observed == expected["sha256"] and size == expected["bytes"]})
    if not compared:
        raise ValueError("no installed payload comparison")
    return {"compared": compared, "record_excluded": excluded,
            "all_non_record_payloads_match": all(row["matches"] for row in compared),
            "scope": "member payload comparison only; original wheel ZIP identity is not recovered"}


def native_selections(repo: Path) -> dict[str, dict[str, Json]]:
    """Reuse reviewed identities, preserving the NumPy static-member exception."""
    records = {name: json.loads(pinned_bytes(repo / BASE / name, pin)) for name, pin in NATIVE_PINS.items()}
    result: dict[str, dict[str, Json]] = {LINUX: {}, MACOS: {}}
    for row in records["records/upstream-audit-linux-full-v3/summary.json"]["results"]:
        if row["kind"] == "upstream_wheel":
            result[LINUX][row["package"]] = {"filename": Path(row["path"]).name, "sha256": row["sha256"], "bytes": row["size"], "retained_path": row["path"], "source_record": str(BASE / "records/upstream-audit-linux-full-v3/summary.json"), "scope": "reviewed native-member comparison; not all installed Python payloads"}
    numpy = records["incorporation/numpy-macos.json"]
    for package in records["records/mac-native-audit-final/summary.json"]["packages"]:
        if package["custom_build"]:
            continue
        trials = [t for t in package["trials"] if t["identity_matches"] or (package["name"] == "numpy" and t["wheel_sha256"] == numpy["wheel"]["sha256"])]
        if len(trials) != 1:
            raise ValueError("nonunique reviewed macOS native selection")
        trial = trials[0]
        result[MACOS][package["name"]] = {"filename": trial["filename"], "sha256": trial["wheel_sha256"], "bytes": trial["wheel_size"], "retained_path": str(MAC_WHEELS / trial["filename"]), "source_record": str(BASE / "records/mac-native-audit-final/summary.json"), "scope": "reviewed native-member comparison; not all installed Python payloads",
                                              "matched_native_count": len(trial["matched_native_files"]), "extra_native_files": trial["extra_native_files"]}
        if package["name"] == "numpy":
            result[MACOS]["numpy"]["unbound_static_members"] = [m for m in numpy["native_members"] if not m["candidate_identity_verified"]]
    return result


def installed_metadata(root: Path, package: Json) -> Json:
    """Read retained Linux dist-info bytes without importing the installed package."""
    folder = root / SITE / f"{canonicalize_name(package['name']).replace('-', '_')}-{package['version']}.dist-info"
    records = {}
    for member in ("WHEEL", "METADATA", "RECORD"):
        path = folder / member
        safe_path(path)
        data = path.read_bytes()
        records[member] = {"path": str(path.relative_to(root)), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    wheel_data = (folder / "WHEEL").read_text()
    metadata = email.parser.Parser().parsestr((folder / "METADATA").read_text())
    if canonicalize_name(metadata["Name"]) != canonicalize_name(package["name"]) or Version(metadata["Version"]) != Version(package["version"]):
        raise ValueError("installed metadata package identity differs")
    tags = re.findall(r"^Tag: (.+)$", wheel_data, re.MULTILINE)
    if not tags:
        raise ValueError("installed WHEEL lacks tags")
    return {"tags": sorted(tags), "records": records, "basis": "retained Linux candidate dist-info"}


def render(lock: Json, profile_metadata: Json, observations: Json, repo: Path) -> Json:
    """Deterministically reconstruct proposals using pinned records and retained observations."""
    custom = json.loads(pinned_bytes(repo / BASE / "custom-acquisition-contract/manifest.json", CUSTOM_SHA))
    validate_contract(custom)
    native = native_selections(repo)
    profiles = {}
    for profile in (LINUX, MACOS):
        packages, edges = dependency_closure(lock, profile)
        check_installed(packages, observations["installed_versions"][profile])
        rows = []
        for package in packages:
            name = canonicalize_name(package["name"])
            if observations["canary_package"] and name != observations["canary_package"]:
                continue
            metadata = observations["installed_metadata"].get(name) if profile == LINUX else None
            row = choose_artifact(package, profile, metadata, native[profile].get(name), custom)
            row["retained_archive"] = observations["archives"].get(profile, {}).get(name)
            rows.append(row)
        if not rows:
            raise ValueError("empty selected package scope")
        profiles[profile] = {"target": PROFILES[profile], "marker_environment": environment(profile), "extras": [],
                             "complete_dependency_count": len(packages), "rows": rows, "dependency_edges": edges}
    return {"schema_version": 1, "issue": 1457, "status": "draft", "installable": False,
            "complete_installation_manifest": False,
            "complete_locked_dependency_inventory": observations["canary_package"] is None,
            "scope": "locked runtime dependencies; project archive and host installer/build tools separately scoped",
            "candidate_project": {"name": profile_metadata["project"]["name"], "version": profile_metadata["project"]["version"]},
            "build_system_declared_requirements": profile_metadata.get("build-system", {}).get("requires", []),
            "build_system_scope": "declared project build requirements, not proof of original installed build environment",
            "custom_contract": {"path": str(BASE / "custom-acquisition-contract/manifest.json"), "sha256": CUSTOM_SHA},
            "publication": custom["publication"], "profiles": profiles, "limits": LIMITS,
            "pytest_logging_comparison": observations.get("pytest_logging_comparison"),
            "macos_retained_environment_search": observations["macos_retained_environment_search"]}


def require_installable(_: Json) -> NoReturn:
    """No caller-controlled field can turn this inventory into an installer."""
    raise ValueError("draft inventory is non-installable; artifact and release decisions remain open")


def repository_bindings(repo: Path) -> dict[str, str]:
    """Bind reused records and the exact passive-reader/contract implementations."""
    bindings = {str(BASE / name): pin for name, pin in NATIVE_PINS.items()}
    bindings[str(BASE / "custom-acquisition-contract/manifest.json")] = CUSTOM_SHA
    for name in ("assemble_notice_collection_1462.py", "build_custom_acquisition_contract_20261019.py"):
        path = Path("scripts/adhoc") / name
        bindings[str(path)] = file_digest(repo / path)
    for binding_path, pin in bindings.items():
        pinned_bytes(repo / binding_path, pin)
    return bindings


def check_summary(manifest: Json, receipt: Json) -> None:
    """Require reported counts to agree with the reconstructed entry-level evidence."""
    counts = {p: len(v["rows"]) for p, v in manifest["profiles"].items()}
    states = {p: dict(sorted(Counter(r["historical_identity"]["status"] for r in v["rows"]).items())) for p, v in manifest["profiles"].items()}
    if receipt["profile_row_counts"] != counts or receipt["identity_status_counts"] != states:
        raise ValueError("retained summary differs from reconstructed inventory")


def consumed_from_observations(observations: Json) -> dict[str, str]:
    """Rebind the raw-input receipt to pinned observation fields, not editable assertions."""
    expected = {SOURCE_PREFIX + "uv.lock": LOCK_SHA, SOURCE_PREFIX + "pyproject.toml": PROFILE_SHA}
    if set(observations["source_audits"]) != set(AUDITS):
        raise ValueError("source audit coverage differs")
    for profile, (path, pin) in AUDITS.items():
        record = observations["source_audits"][profile]
        if record["path"] != path or record["sha256"] != pin:
            raise ValueError("source audit binding differs")
        expected[path] = pin
    records = [r for metadata in observations["installed_metadata"].values() for r in metadata["records"].values()]
    records += [r for profile in observations["archives"].values() for r in profile.values()]
    comparison = observations.get("pytest_logging_comparison")
    if comparison is not None:
        records += comparison["archives"]
        records += [{"path": str(SITE / row["member"]), "sha256": row["sha256"]}
                    for row in comparison["retained_linux_installed_payload"]["compared"] if row["sha256"] is not None]
    for row in records:
        path, pin = relative(row["path"]), row["sha256"]
        if path in expected and expected[path] != pin:
            raise ValueError("contradictory consumed input hash")
        expected[path] = pin
    return expected


def collect(repo: Path, evidence: Path, output: Path, canary: str | None) -> Json:
    """Inspect exact retained bytes, then write a fresh packet and recheck consumed inputs."""
    lock_bytes = pinned_bytes(evidence / SOURCE_PREFIX / "uv.lock", LOCK_SHA)
    profile_bytes = pinned_bytes(evidence / SOURCE_PREFIX / "pyproject.toml", PROFILE_SHA)
    lock = tomllib.loads(lock_bytes.decode())
    metadata = tomllib.loads(profile_bytes.decode())
    mac_roots = [
        "tmp/license-replacements-20261014/wheels/env",
        "tmp/publication-release-candidate-20261014/source/.venv",
        "tmp/publication-release-candidate-20261014/wheel-env-linux-final",
    ]
    observations: Json = {"canary_package": canary, "installed_versions": {}, "installed_metadata": {}, "archives": {LINUX: {}, MACOS: {}},
                         "source_audits": {}, "macos_retained_environment_search": {
                             "method": "explicit recorded-root existence checks, including ignored paths, read-only",
                             "checked_roots": [{"path": path, "directory_present": (evidence / path).is_dir()} for path in mac_roots],
                             "limits": "not a whole-filesystem absence claim; no original static-member hashes are inferred from the selected wheel"}}
    if any(r["directory_present"] for r in observations["macos_retained_environment_search"]["checked_roots"]):
        raise ValueError("a recorded macOS environment is now present; inspect it before retaining the previous identity limit")
    consumed: dict[str, str] = {SOURCE_PREFIX + "uv.lock": LOCK_SHA, SOURCE_PREFIX + "pyproject.toml": PROFILE_SHA}
    native = native_selections(repo)
    custom = json.loads(pinned_bytes(repo / BASE / "custom-acquisition-contract/manifest.json", CUSTOM_SHA))
    for profile, (path, pin) in AUDITS.items():
        installed = json.loads(pinned_bytes(evidence / path, pin))
        names = [canonicalize_name(p["name"]) for p in installed["packages"]]
        if len(names) != len(set(names)):
            raise ValueError("duplicate installed package names")
        observations["installed_versions"][profile] = {canonicalize_name(p["name"]): p["version"] for p in installed["packages"]}
        observations["source_audits"][profile] = {"path": path, "sha256": pin, "package_count": len(names)}
        consumed[path] = pin
        packages, _ = dependency_closure(lock, profile)
        check_installed(packages, observations["installed_versions"][profile])
        for package in packages:
            name = canonicalize_name(package["name"])
            if canary and name != canary:
                continue
            if profile == LINUX:
                installed_record = installed_metadata(evidence, package)
                observations["installed_metadata"][name] = installed_record
                consumed.update({r["path"]: r["sha256"] for r in installed_record["records"].values()})
            selected = choose_artifact(package, profile, observations["installed_metadata"].get(name) if profile == LINUX else None, native[profile].get(name), custom)
            archive_path: str | None = None
            if name in native[profile]:
                archive_path = native[profile][name]["retained_path"]
            elif "path" in package["source"]:
                archive_path = SOURCE_PREFIX + package["source"]["path"]
            if archive_path is not None:
                archive = archive_inventory(evidence / archive_path)
                proposal = selected["proposal"]
                if archive["sha256"] != proposal["sha256"] or archive["bytes"] != proposal["bytes"]:
                    raise ValueError("retained archive differs from reviewed selection")
                observations["archives"][profile][name] = {"path": archive_path, "sha256": archive["sha256"], "bytes": archive["bytes"],
                    "member_count": len(archive["members"]), "basis": "whole retained wheel hash and passive member read; not whole installed-distribution equality"}
                consumed[archive_path] = archive["sha256"]
    if canary is None or canary == "pytest-logging":
        built = []
        for path, pin in LOGGING_WHEELS.items():
            pinned_bytes(evidence / path, pin)
            archive = archive_inventory(evidence / path)
            built.append({"path": path, **archive})
            consumed[path] = pin
        observations["pytest_logging_comparison"] = {
            "archives": built, "whole_archives_equal": built[0]["sha256"] == built[1]["sha256"],
            "member_payloads_equal": built[0]["members"] == built[1]["members"],
            "historical_archive_selected": None, "release_archive_selected": None,
            "scope": "retained upstream-sdist builds, not a sixth modified custom variant"}
        installed_comparison = compare_installed_payload(evidence / SITE, built[0]["members"])
        observations["pytest_logging_comparison"]["retained_linux_installed_payload"] = installed_comparison
        observations["pytest_logging_comparison"]["installed_root"] = str(SITE)
        for row in installed_comparison["compared"]:
            if row["sha256"] is not None:
                consumed[str(SITE / row["member"])] = row["sha256"]
    for path, pin in consumed.items():
        if file_digest(evidence / path) != pin:
            raise ValueError("input changed during passive inspection")
    if consumed != consumed_from_observations(observations):
        raise ValueError("consumed input coverage differs from observed sources")
    manifest = render(lock, metadata, observations, repo)
    fresh_output(output)
    (output / "candidate.lock").write_bytes(lock_bytes)
    (output / "candidate-profile.toml").write_bytes(profile_bytes)
    (output / "observations.json").write_bytes(encoded(observations))
    (output / "inventory.json").write_bytes(encoded(manifest))
    receipt = {"schema_version": 1, "issue": 1457, "mode": "canary" if canary else "full",
               "helper_sha256": file_digest(Path(__file__)), "candidate_code_executed": False,
               "network_accessed": False, "input_hashes_unchanged_after_inspection": True,
               "repository_inputs": repository_bindings(repo),
               "consumed_inputs": consumed, "profile_row_counts": {p: len(v["rows"]) for p, v in manifest["profiles"].items()},
               "identity_status_counts": {p: dict(sorted(Counter(r["historical_identity"]["status"] for r in v["rows"]).items())) for p, v in manifest["profiles"].items()}}
    receipt["files"] = {p.name: {"sha256": file_digest(p), "bytes": p.stat().st_size} for p in sorted(output.iterdir())}
    (output / "receipt.json").write_bytes(encoded(receipt))
    return receipt


def verify_packet(repo: Path, packet: Path) -> Json:
    """Recompute the committed draft offline from the reviewed extraction and exact lock."""
    safe_path(packet)
    receipt_path = packet / "receipt.json"
    safe_path(receipt_path)
    if not receipt_path.is_file():
        raise ValueError("packet receipt must be a regular file")
    receipt = json.loads(receipt_path.read_bytes())
    expected = {"receipt.json", *receipt["files"]}
    actual = {p.name for p in packet.iterdir() if p.name != "README.md"}
    if actual != expected or receipt["helper_sha256"] != file_digest(Path(__file__)):
        raise ValueError("packet file set or producer fingerprint differs")
    if receipt["repository_inputs"] != repository_bindings(repo):
        raise ValueError("reused repository evidence differs")
    for filename, record in receipt["files"].items():
        relative(filename)
        data = pinned_bytes(packet / filename, record["sha256"])
        if len(data) != record["bytes"]:
            raise ValueError("packet size differs")
    lock = tomllib.loads(pinned_bytes(packet / "candidate.lock", LOCK_SHA).decode())
    metadata = tomllib.loads(pinned_bytes(packet / "candidate-profile.toml", PROFILE_SHA).decode())
    observations = json.loads(pinned_bytes(packet / "observations.json", OBSERVATIONS_SHA))
    if observations["canary_package"] is not None:
        raise ValueError("canonical packet must cover the full closure")
    if receipt["consumed_inputs"] != consumed_from_observations(observations):
        raise ValueError("consumed source receipt differs from pinned observations")
    if (receipt.get("mode") != "full" or receipt.get("candidate_code_executed") is not False
            or receipt.get("network_accessed") is not False
            or receipt.get("input_hashes_unchanged_after_inspection") is not True):
        raise ValueError("recorded producer scope differs")
    regenerated = render(lock, metadata, observations, repo)
    if encoded(regenerated) != (packet / "inventory.json").read_bytes():
        raise ValueError("inventory differs from recomputed draft")
    check_summary(regenerated, receipt)
    return {"status": "verified", "scope": "offline packet integrity and deterministic proposal replay; raw installed/archive bytes were not reopened",
            "recorded_producer_observations": {"input_hashes_unchanged_after_inspection": receipt["input_hashes_unchanged_after_inspection"], "profile_row_counts": receipt["profile_row_counts"]},
            "installable": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--canary", metavar="PACKAGE")
    parser.add_argument("--verify-packet", type=Path)
    args = parser.parse_args()
    if args.verify_packet:
        result = verify_packet(args.repo_root, args.verify_packet)
    else:
        if args.evidence_root is None or args.output is None:
            parser.error("--evidence-root and --output required for passive collection")
        result = collect(args.repo_root, args.evidence_root, args.output, args.canary)
    print(json.dumps({k: v for k, v in result.items() if k not in ("consumed_inputs", "files")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
