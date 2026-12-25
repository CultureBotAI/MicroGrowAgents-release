#!/usr/bin/env python3
"""Curate passive Rust incorporation evidence for #1457, 2026-10-19.

Inputs: retained inspection receipts, offline Cargo resolution, pinned upstream
source records. Outputs: new pydantic-core/rpds-py incorporation JSON ledgers.
No package code is executed, no source pins or prior records are overwritten.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any
import zipfile


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def parse_tree(text: str) -> dict[str, dict[str, Any]]:
    """Read non-dev Cargo tree selection without metadata's dev feature union."""
    selected: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        match = re.match(r"\d+([^ ]+) v([^ ]+).*? \| features=(.*?)(?: \(\*\))?$", line)
        if not match:
            raise ValueError(f"Unrecognized Cargo tree line: {line}")
        name, version, features = match.groups()
        item = {"version": version, "features": sorted(filter(None, features.split(",")))}
        if name in selected and selected[name] != item:
            raise ValueError(f"Ambiguous versions or feature variants for {name}")
        selected[name] = item
    if not selected:
        raise ValueError("Empty Cargo tree")
    return selected


def classify_graph(metadata: dict[str, Any], selected: set[str]) -> dict[str, set[str]]:
    """Separate target libraries from host build tools, macro tools and dev edges."""
    packages = {item["id"]: item for item in metadata["packages"]}
    nodes = {item["id"]: item for item in metadata["resolve"]["nodes"]}
    root = metadata["resolve"]["root"]
    if not selected or root not in packages or packages[root]["name"] not in selected:
        raise ValueError("Nonempty graph selection must contain the root package")
    roles: dict[str, set[str]] = defaultdict(set)
    pending = [(root, "target-library")]
    visited = set()
    while pending:
        identity, context = pending.pop()
        if (identity, context) in visited:
            continue
        visited.add((identity, context))
        package = packages[identity]
        if package["name"] not in selected:
            continue
        is_macro = any("proc-macro" in target["kind"] for target in package["targets"])
        if is_macro:
            context = "host-proc-macro"
        roles[package["name"]].add(context)
        for dependency in nodes[identity]["deps"]:
            for kind in dependency["dep_kinds"]:
                if kind["kind"] == "dev":
                    continue
                child_context = context
                if kind["kind"] == "build":
                    child_context = "host-build-dependency"
                elif context == "host-proc-macro":
                    child_context = "host-macro-dependency"
                pending.append((dependency["pkg"], child_context))
    return dict(roles)


def local_record(path: Path, worktree: Path, **extra: Any) -> dict[str, Any]:
    return {"retained_path": str(path.relative_to(worktree)), "sha256": digest(path.read_bytes()), **extra}


def remote_records(path: Path, worktree: Path) -> list[dict[str, Any]]:
    result = []
    for item in read(path).get("records", []):
        saved = Path(item["saved_path"])
        if digest(saved.read_bytes()) != item["sha256"]:
            raise ValueError(f"Changed retained source: {saved}")
        result.append(local_record(saved, worktree, url=item["url"]))
    return result


def observed_references(receipt: dict[str, Any], name: str, version: str) -> list[dict[str, Any]]:
    prefix = f"{name}-{version}/"
    observations = []
    for wheel in receipt["wheels"]:
        for native in wheel["native_members"]:
            matches = [item for item in native["rust_source_references"] if prefix in item["text"]]
            if matches:
                observations.append({"wheel_sha256": wheel["sha256"], "native_member": native["member"],
                                     "native_member_sha256": native["sha256"], "observed_references": matches})
    return observations


def validate_wheel_observations(wheels: list[dict[str, Any]]) -> None:
    """Recompute every marker from exact native bytes before trusting derived JSON."""
    if not wheels or len({item["path"] for item in wheels}) != len(wheels):
        raise ValueError("Empty or duplicate wheel observations")
    patterns = (
        rb"/rustc/[0-9a-f]{40}/library/[A-Za-z0-9_./-]+",
        rb"(?:registry/src/[^/\x00\s]+/)?[A-Za-z0-9_-]+-[0-9]+\.[0-9]+\.[0-9]+/(?:src/)?[A-Za-z0-9_./-]+\.rs",
        rb"rustc version [^\x00\n]{1,160}",
    )
    for wheel in wheels:
        path = Path(wheel["path"])
        if digest(path.read_bytes()) != wheel["sha256"]:
            raise ValueError(f"Retained wheel changed: {path}")
        expected = {row["member"]: row for row in wheel["native_members"]}
        if not expected or len(expected) != len(wheel["native_members"]):
            raise ValueError("Empty or duplicate native observations")
        seen = set()
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError("Duplicate archive members")
            for member in names:
                if member.endswith("/"):
                    continue
                data = archive.read(member)
                native = member.endswith((".so", ".dylib", ".a")) or ".so." in member or data.startswith(
                    (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe", b"!<arch>\n", b"!<thin>\n")
                )
                if not native:
                    continue
                if member not in expected or digest(data) != expected[member]["sha256"]:
                    raise ValueError(f"Unrecorded or changed native member: {member}")
                seen.add(member)
                references = [{"offset": match.start(), "text": match.group().decode()}
                              for pattern in patterns for match in re.finditer(pattern, data)]
                commits = sorted({value.decode() for value in re.findall(rb"/rustc/([0-9a-f]{40})/", data)})
                if references != expected[member]["rust_source_references"] or commits != expected[member]["compiler_source_commits"]:
                    raise ValueError(f"Derived source observations differ from binary: {member}")
            if seen != set(expected):
                raise ValueError("Missing native member")
            for item in wheel["metadata"]:
                if digest(archive.read(item["member"])) != item["sha256"]:
                    raise ValueError("Wheel metadata checksum mismatch")


def build_ledger(worktree: Path, package: str, destination: Path) -> None:
    """Bind all classifications to raw receipts and keep unresolved fields explicit."""
    short = "pydantic" if package == "pydantic-core" else "rpds"
    raw = worktree / "tmp/incorporation-rust"
    initial = raw / ("pydantic-evidence" if short == "pydantic" else "rpds-canary")
    receipt = read(initial / "summary.json")
    validate_wheel_observations(receipt["wheels"])
    offline = raw / f"{short}-offline"
    followup = raw / f"{short}-followup"
    runtime = raw / f"{short}-runtime"
    driver = raw / f"{short}-driver"
    runtime_extra = raw / f"{short}-runtime-extra-final"
    resolution = read(offline / "resolution.json")
    if not all(item["success"] for item in resolution["commands"]):
        raise ValueError("Cargo inspection did not complete")
    if resolution["lock_sha256_before"] != resolution["lock_sha256_after"]:
        raise ValueError("Cargo inspection changed its lock")
    roles_by_target = {}
    selected_by_target = {}
    evidence_records = [local_record(initial / "summary.json", worktree), local_record(offline / "resolution.json", worktree)]
    for target in ("aarch64-unknown-linux-gnu", "aarch64-apple-darwin"):
        tree_record = read(offline / f"tree-{target}.json")
        selected = parse_tree(tree_record["stdout"])
        metadata_record = read(offline / f"metadata-{target}.json")
        metadata = json.loads(metadata_record["stdout"])
        roles_by_target[target] = classify_graph(metadata, set(selected))
        selected_by_target[target] = selected
        evidence_records.extend(local_record(offline / f"{kind}-{target}.json", worktree)
                                for kind in ("tree", "metadata", "features"))
    evidence_records.extend(local_record(offline / f"{tool}-version.json", worktree) for tool in ("cargo", "rustc"))
    components = []
    for crate in receipt["crates"]:
        name, version = crate["name"], crate["version"]
        observations = observed_references(receipt, name, version)
        selections = {}
        for target, selection in selected_by_target.items():
            if name in selection:
                selections[target] = {"version": selection[name]["version"], "features": selection[name]["features"],
                                      "roles": sorted(roles_by_target[target].get(name, set()))}
        licenses = [item for item in crate["source_files"] if re.search(r"(^|/)(LICENSE|COPYING|NOTICE|COPYRIGHT)", item["member"], re.I)]
        components.append({"name": name, "version": version, "source_archive_url": crate["source_url"],
                           "source_archive_sha256": crate["archive_sha256"], "license_expression": crate["license_expression"],
                           "notice_sources": licenses, "selected_for_targets": selections,
                           "binary_source_references": observations,
                           "status": "verified-binary-source-reference" if observations else ("correlated-selected-source" if selections else "excluded-from-current-target-resolution"),
                           "incorporation_limit": "A retained source-path reference is positive evidence; exact surviving functions/object bytes remain unresolved without build/link records.",
                           "source_records": crate["source_files"], "build_script_candidates": crate["build_scripts"],
                           "generated_source_sites": crate["generated_source_markers"],
                           "licence_choice": "Preserve the declared expression and notice texts; no distributor election or legal clearance is made by this audit."})
    runtime_receipt = read(runtime / "sources.json")
    runtime_components = []
    for crate in runtime_receipt["runtime_crates"]:
        observations = observed_references(receipt, crate["name"], crate["version"])
        runtime_components.append({"name": crate["name"], "version": crate["version"], "archive_url": crate["url"],
                                   "archive_sha256": crate["sha256"], "compiler_library_lock_checksum": crate["lock_checksum"],
                                   "license_expression": crate["license_expression"], "source_records": crate["sources"],
                                   "binary_source_references": observations,
                                   "status": "verified-binary-source-reference" if observations else "correlated-compiler-library-dependency",
                                   "limit": "Part of the compiler library dependency assessment, independent of the package Cargo.lock; not a complete linker map."})
    revision = receipt["upstream"]["release_commit"]
    repository = "pydantic/pydantic-core" if short == "pydantic" else "crate-py/rpds"
    source_records = []
    for item in receipt["upstream"]["files"]:
        path = Path(item["saved_path"])
        if digest(path.read_bytes()) != item["sha256"]:
            raise ValueError(f"Changed source record: {path}")
        source_records.append(local_record(path, worktree, url=item["url"]))
    for directory in (followup, runtime, driver, runtime_extra):
        source_records.extend(remote_records(directory / "sources.json", worktree))
        evidence_records.append(local_record(directory / "sources.json", worktree))
    run_paths = ([followup / "release-runs.json", followup / "run-19068921290-jobs.json"]
                 if short == "pydantic" else [initial / "upstream/publisher-run.json", initial / "upstream/publisher-jobs.json"])
    evidence_records.extend(local_record(path, worktree) for path in run_paths)
    evidence_records.extend(local_record(path, worktree) for path in sorted(driver.glob("*logs-retrieval.json")))
    archive_comparison = []
    for item in receipt["sources"]:
        upstream_path = initial / "upstream/source" / item["member"]
        if upstream_path.is_file():
            archive_comparison.append({"member": item["member"], "archive_member_sha256": item["sha256"],
                                       "release_file_sha256": digest(upstream_path.read_bytes()),
                                       "matches": item["sha256"] == digest(upstream_path.read_bytes())})
    if not archive_comparison or not all(item["matches"] for item in archive_comparison):
        raise ValueError("Release recipe source files do not match the checked sdist")
    pyo3_version = "0.26.0" if short == "pydantic" else "0.27.2"
    generator_sources = []
    for name in ("build.rs", "src/impl_.rs", "src/import_lib.rs", "src/lib.rs"):
        path = offline / "vendor" / f"pyo3-build-config-{pyo3_version}" / name
        generator_sources.append(local_record(path, worktree, archive_member=name,
            archive_url=f"https://static.crates.io/crates/pyo3-build-config/pyo3-build-config-{pyo3_version}.crate"))
    compiler = {"source_revision": runtime_receipt["revision"],
                "version_in_linux_binary": "1.91.0" if short == "pydantic" else "1.91.1",
                "scope": "Both retained platform native members reference this exact Rust commit; Linux also includes the compiler version string.",
                "standard_library": {"core_alloc_std": "MIT OR Apache-2.0", "status": "verified-binary-source-reference",
                    "per_file_exceptions": [{"path": "library/core/src/unicode/unicode_data.rs", "licence": "Unicode-3.0",
                                             "status": "correlated-in-tree-generated-source", "evidence": "Pinned REUSE.toml and generated table source; this overrides the blanket core licence for this file."}],
                    "inlined_source_components": [
                        {"name": "backtrace", "version": "0.3.75", "revision": read(runtime_extra / "sources.json")["backtrace_revision"],
                         "licence": "MIT OR Apache-2.0", "status": "correlated-in-tree-source-inclusion",
                         "locator": "library/std/src/lib.rs lines 702-704 includes ../../backtrace/src/lib.rs; exact submodule source and notices retained."},
                        {"name": "libm", "version": "0.2.15", "licence": "MIT", "status": "correlated-in-tree-source-inclusion",
                         "locator": "library/compiler-builtins/compiler-builtins/src/math/mod.rs imports the in-tree libm math module; build.rs configure_libm configures it. Exact linked functions remain unresolved."}],
                    "compiler_builtins": {"version": "0.1.160", "license_expression": "MIT AND Apache-2.0 WITH LLVM-exception AND (MIT OR Apache-2.0)",
                                          "status": "correlated-compiler-library-dependency", "locator": "library/alloc/Cargo.toml [dependencies]; library/compiler-builtins/compiler-builtins/Cargo.toml [package]"},
                    "notice_sources": "Pinned Rust COPYRIGHT, LICENSE-MIT, LICENSE-APACHE, REUSE.toml, license-metadata.json and compiler-builtins/LICENSE.txt are in source_records.",
                    "generated_notice_report": read(runtime / "copyright-retrieval.json") if (runtime / "copyright-retrieval.json").exists() else "retained"},
                "additional_components": runtime_components,
                "runtime_linking_limit": "Rust's Linux GNU unwind source ordinarily selects gcc_s dynamically without crt-static; this source-level selection does not identify the historical GCC runtime/compiler-rt objects or all linker-added startup code. Apple system-library implementation versions are external to these wheels."}
    if short == "pydantic":
        recipe = {"workflow_url": f"https://github.com/{repository}/blob/{revision}/.github/workflows/ci.yml",
                  "workflow_locator": "build-pgo at lines 518-567; CPython 3.13 linux_aarch64 and macos matrix",
                  "status": "correlated-release-recipe-and-successful-job-records",
                  "run_id": 19068921290, "jobs": {"linux_arm64_cp313": 54466425449, "macos_arm64_cp313": 54466425515},
                  "recipe": "Build a release wheel with profile-generate, run tests/benchmarks, merge profdata with LLVM tools, then release-build using profile-use. Exact action source is retained.",
                  "maturin_version_from_both_wheels": "1.9.6", "rust_selector": "stable; concrete compiler commit recovered from wheel bytes",
                  "target_configuration": "aarch64-unknown-linux-gnu and aarch64-apple-darwin; release lto=fat, codegen-units=1, strip=true from Cargo.toml; macOS dynamic_lookup flags in .cargo/config.toml",
                  "limits": "Workflow source and successful jobs do not cryptographically bind these wheels to the job; PyPI publisher attestation unavailable in the retained retrieval. Exact historical PGO training output, action v1 resolution, runner image and executed command logs are unresolved."}
    else:
        recipe = {"workflow_url": f"https://github.com/{repository}/blob/{revision}/.github/workflows/CI.yml",
                  "workflow_locator": "manylinux and macos jobs; target aarch64; PyO3/maturin-action commit 86b9d133d34bc1b40018696f782949dac11bd380",
                  "status": "verified-publisher-source-claim-plus-correlated-release-recipe",
                  "run_id": 19804221287, "maturin_version_from_both_wheels": "1.10.2",
                  "recipe": "maturin release build, CPython 3.13 among the interpreter list, Linux manylinux:auto, macOS aarch64; publication receives built dist artifacts.",
                  "rust_selector": "Linux action resolves absent explicit toolchain to stable; native action can retain runner Rust. Binary source paths identify 1.91.1 commit on both platforms.",
                  "container_recipe": "On an x64 runner the pinned action maps aarch64/manylinux:auto to ghcr.io/rust-cross/manylinux2014-cross:aarch64; floating container digest remains unresolved.",
                  "signature_receipt": "provenance/license_audit/20261019/records/publisher-signature-new-final-v2.json",
                  "limits": "Verified Linux publisher provenance binds subject wheel/source claim, not all materials. macOS signature was not independently verified in that receipt. Exact runner/container digest and executed build logs remain unresolved."}
    notice_findings = [
        "Package wheels' licence inventory must be assessed alongside statically incorporated dependency and compiler-library notices; the root package licence is not a complete component notice list.",
        "Rust compiler-builtins has conjunctive MIT and Apache-2.0 WITH LLVM-exception terms; do not collapse that expression into the core/std MIT OR Apache-2.0 choice.",
        "The Rust core Unicode table is Unicode-3.0 under its per-file REUSE annotation; the blanket core licence does not replace this exception. Inlined backtrace and libm source are also retained separately.",
        "Host-only build libraries do not imply their entire implementation is linked, but procedural macros and generated source can contribute target code; retain their source and licences pending generated-output review.",
        "For MIT-selected alternatives preserve copyright and permission text; for Apache-selected components preserve licence and applicable NOTICE/change notices; source-specific Unicode, BSD, Zlib and LLVM exceptions must remain attached. Exact distributor obligations require the selected delivery contract and legal review.",
    ]
    ledger = {
        "schema_version": 1, "issue": 1457, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "package": package, "version": receipt["version"], "profiles": ["linux-arm64-cp313-candidate", "macos-arm64-cp313-candidate"],
        "scope": "Exact retained upstream wheels, unchanged in the chosen custom-variant profile; passive inspection only.",
        "audit_status": "source-and-recipe-recovered-with-explicit-historical-build-gaps", "complete_incorporation_inventory": False,
        "status_definitions": {"verified-binary-source-reference": "Hash-bound native member contains the recorded source path at the recorded byte offset; no execution claim.",
                               "correlated-selected-source": "Checked archive is selected by an offline non-dev target graph and release recipe; exact linked portions remain unproved.",
                               "excluded-from-current-target-resolution": "Not selected by the stated target non-dev graph, rather than presumed absent because no string was found."},
        "wheels": [{"filename": Path(wheel["path"]).name, "sha256": wheel["sha256"], "native_members": wheel["native_members"], "wheel_metadata": wheel["metadata"]}
                   for wheel in receipt["wheels"]],
        "source": {"archive_url": receipt["source_archive"]["archive_url"], "archive_sha256": receipt["source_archive"]["archive_sha256"],
                   "declared_root_license_expression": receipt["source_archive"]["upstream_license_expression"],
                   "repository": repository, "release_revision": revision, "archive_records": receipt["sources"],
                   "release_sdist_comparison": archive_comparison},
        "release_build": recipe,
        "graph_resolution": {"method": "Concrete installed Cargo 1.91.1; offline, locked, checksum-verified vendored crates; target-filtered metadata plus normal/build Cargo tree. No build.rs or compilation.",
                             "target_scope": "Requested ARM64 targets on the current macOS audit host. Host-dependent build-tool target conditions are therefore not a reconstruction of the historical Linux host.",
                             "feature_source": "Cargo tree --edges normal,build; metadata includes dev feature unification and is used only for dependency edge kinds.",
                             "lock_sha256_unchanged": resolution["lock_sha256_before"],
                             "selected_counts_including_root": {target: len(items) for target, items in selected_by_target.items()},
                             "build_only_limit": "Exclusion from target-library roles does not exclude code emitted by macros or generators."},
        "package_components": components, "compiler_and_runtime": compiler,
        "generated_source_review": {
            "root_build_script": "Pydantic build.rs emits PyO3 cfgs, profile/use cfg and build-profile env; no root file output is declared." if short == "pydantic" else "No root build.rs exists in the complete retained sdist member inventory.",
            "pyo3_build_configuration": "Version-specific PyO3 build.rs creates pyo3-build-config-file.txt and pyo3-build-config.txt in OUT_DIR and embeds them; exact generated configuration bytes were not retained in published wheels.",
            "pyo3_generator_sources": generator_sources,
            "extension_module_configuration": "Exact wheel-recorded Maturin source compile.rs sets PYO3_BUILD_EXTENSION_MODULE=1, then selects PYO3_PYTHON or creates a cross-target PYO3_CONFIG_FILE. That source explains Pydantic's lack of an explicit extension-module Cargo feature; it does not recover the executed configuration bytes.",
            "windows_import_library": "generate-import-lib is selected as a host build dependency, but the generator's source gates creation on a Windows target. Linux/macOS do not acquire a Windows import library merely from that feature name.",
            "proc_macros": "Selected proc-macro crates and their host dependencies are separately classified. Expanded target Rust source was not published in these records.",
            "compiled_data": "Pydantic selects ICU compiled_data and regex Unicode table features; their checked crate sources are runtime data/code candidates, not optional build-only entries." if short == "pydantic" else "rpds selects archery's triomphe implementation; optional rayon/serde are not selected by the retained non-dev graph.",
        },
        "notice_findings": notice_findings,
        "remaining_evidence_needed": [
            "Historical Cargo/rustc invocation and target feature/cfg output, with exact generated OUT_DIR/proc-macro source or a build SBOM covering emitted code.",
            "Link map or equivalent object/source membership record, covering compiler-builtins, Rust std dependencies, C startup/runtime objects and link-time elimination.",
            "Immutable Linux container and macOS SDK/runner identities and linker/CC versions; dynamic runtime requirements are distinct from bundled bytes.",
            "A distributable third-party notice bundle scoped to confirmed and conservatively included components, with the selected licence alternatives reviewed.",
        ] + (["Original merged PGO profile and exact v1 maturin-action resolution for the successful Pydantic jobs."] if short == "pydantic" else []),
        "source_records": source_records, "local_evidence_records": evidence_records,
        "canary": "rpds offline graph completed first, hashes unchanged and no cargo-target build directory; Pydantic followed the same metadata-only path. Runtime notice retrieval was canaried on Pydantic before rpds.",
        "generator": {"path": str(Path(__file__).relative_to(worktree)), "sha256": digest(Path(__file__).read_bytes())},
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as stream:
        json.dump(ledger, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(f"{package}: {len(components)} locked crates classified; {len(runtime_components)} additional runtime source records; {destination}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, default=Path.cwd())
    parser.add_argument("--package", choices=("pydantic-core", "rpds-py"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build_ledger(args.worktree.resolve(), args.package, args.output.resolve())


if __name__ == "__main__":
    main()
