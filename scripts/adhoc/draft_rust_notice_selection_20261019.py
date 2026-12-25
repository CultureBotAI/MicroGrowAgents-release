#!/usr/bin/env python3
"""Draft source-bound Rust notice selections for #1462 (2026-10-19).

Inputs: the retained rpds-py/Pydantic incorporation ledgers. Output: new selection
JSON for the passive notice adapter. No downloads, candidate execution or licence election.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

Json = dict[str, Any]
PREFIX = "provenance/license_audit/20261019/incorporation/"
RETAINED = "tmp/handoffs/codex-upstream-binary-source-20261019/incorporation-tmp/"
TARGETS = {"aarch64-apple-darwin", "aarch64-unknown-linux-gnu"}
COMMON_ACTIONS = [
    "Retain all recorded alternatives unelected; review applicable grant and delivery conditions.",
    "A reconstructed dependency graph or source reference does not establish exact historical linked-byte inclusion.",
]


def notice(name: str) -> bool:
    """Use names only to select already recorded full notice members."""
    return bool(re.search(r"(^|[_ .-])(licen[sc]e|copying|copyrights?|notices?)([_. -]|$)", Path(name).name, re.I))


def safe_id(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "-", name)


def build(root: Path) -> Json:
    """Preserve Cargo target/host scopes and exact ledger pointers for each material."""
    out: Json = {"schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending",
                 "delivery_route": "undecided", "incorporation_complete": False,
                 "packages": [], "sources": [], "source_components": [], "excluded_cargo_entries": []}
    for package, short in (("rpds-py", "rpds"), ("pydantic-core", "pydantic")):
        ledger = PREFIX + package + ".json"
        record = json.loads((root / ledger).read_bytes())
        package_spec: Json = {"name": package, "version": record["version"], "ledger": ledger, "wheels": []}
        for index, wheel in enumerate(record["wheels"]):
            platform = "macos-arm64-cp313" if "macosx" in wheel["filename"] else "linux-aarch64-cp313"
            required = [item["member"] for item in wheel["wheel_metadata"] if notice(item["member"])]
            if not required:
                raise ValueError("Missing original wheel notice")
            package_spec["wheels"].append({"platform": platform, "filename_pointer": f"/wheels/{index}/filename",
                                           "sha256_pointer": f"/wheels/{index}/sha256", "required_notices": required})
        out["packages"].append(package_spec)

        def component(identity: str, refs: list[str], role: str, expression: str,
                      applicability: str, facts: list[Json], locators: list[str]) -> Json:
            row = {"id": identity, "package_names": [package], "source_ids": refs,
                   "ledger": ledger, "role": role, "license_expression": expression,
                   "facts": facts, "evidence_locators": locators,
                   "applicability": applicability, "open_actions": COMMON_ACTIONS.copy()}
            out["source_components"].append(row)
            return row

        def archive(identity: str, path: str, pointer: str, prefix: str,
                    records: list[Json], records_pointer: str) -> str:
            selected = [{"member": prefix + "/" + row["member"],
                         "sha256_pointer": f"{records_pointer}/{index}/sha256", "selection": {"kind": "whole"}}
                        for index, row in enumerate(records) if notice(row["member"])]
            if not selected:
                raise ValueError(f"No recorded notice members: {identity}")
            out["sources"].append({"id": identity, "package_names": [package], "root": "evidence",
                                   "path": path, "kind": "tar", "ledger": ledger,
                                   "sha256_pointer": pointer, "members": selected})
            return identity

        root_name = Path(urlparse(record["source"]["archive_url"]).path).name
        root_id = archive(short + "-root-source", "tmp/publication-upstream-review-20261015/archives/" + root_name,
                          "/source/archive_sha256", root_name.removesuffix(".tar.gz"),
                          record["source"]["archive_records"], "/source/archive_records")
        component(short + "-root-grant", [root_id], "correlated-source", record["source"]["declared_root_license_expression"],
                  "Full root-package source notice, additional to unchanged wheel notices; source-to-original-binary closure remains separate.",
                  [{"pointer": "/source/declared_root_license_expression", "value": record["source"]["declared_root_license_expression"]}],
                  [ledger + ":/source"])

        for index, entry in enumerate(record["package_components"]):
            base = f"/package_components/{index}"
            selected = entry["selected_for_targets"]
            if not selected:
                out["excluded_cargo_entries"].append({"package": package, "name": entry["name"], "version": entry["version"],
                                                        "ledger": ledger, "pointer": base,
                                                        "reason": "Not selected for either retained target; Cargo.lock membership alone is not a binary inclusion claim."})
                continue
            if set(selected) != TARGETS:
                raise ValueError("Target-specific scope requires an explicit per-platform selection")
            roles = {role for target in selected.values() for role in target["roles"]}
            if not roles:
                raise ValueError("Selected component has no recorded role")
            role = "selected-source-graph" if "target-library" in roles else "host-generator-source"
            name = f"{entry['name']}-{entry['version']}"
            identity = short + "-cargo-" + safe_id(name)
            archive(identity, "tmp/publication-upstream-review-20261015/crates/" + name + ".crate",
                    base + "/source_archive_sha256", name, entry["notice_sources"], base + "/notice_sources")
            row = component(identity + "-grant", [identity], role, entry["license_expression"],
                            "Full notices from the selected reconstructed Cargo graph. Target-library and host build/proc-macro roles remain recorded separately; host code is not asserted part of the shipped target runtime. Generated target output remains a separate attribution question.",
                            [{"pointer": base + "/license_expression", "value": entry["license_expression"]},
                             {"pointer": base + "/selected_for_targets", "value": selected}], [ledger + ":" + base])
            row["scope_binding"] = {"kind": "cargo-selected-targets", "pointer": base + "/selected_for_targets"}

        for index, entry in enumerate(record["compiler_and_runtime"]["additional_components"]):
            base = f"/compiler_and_runtime/additional_components/{index}"
            name = f"{entry['name']}-{entry['version']}"
            identity = short + "-compiler-crate-" + safe_id(name)
            archive(identity, RETAINED + f"incorporation-rust/{short}-runtime/crates/" + name + ".crate",
                    base + "/archive_sha256", name, entry["source_records"], base + "/source_records")
            component(identity + "-grant", [identity], "correlated-source", entry["license_expression"],
                      "Full additional compiler-library crate notices; binary source references and compiler-library dependency correlation are distinct from exact linked functions and from the package Cargo graph.",
                      [{"pointer": base + "/license_expression", "value": entry["license_expression"]},
                       {"pointer": base + "/status", "value": entry["status"]}], [ledger + ":" + base])

        groups: dict[str, list[str]] = {}
        for index, entry in enumerate(record["source_records"]):
            original = entry["retained_path"]
            if not notice(original) or Path(original).name == "license-metadata.json":
                continue
            if not original.startswith("tmp/incorporation-rust/"):
                raise ValueError("Unexpected retained Rust source path")
            identity = short + "-compiler-file-" + safe_id(original.removeprefix("tmp/incorporation-rust/"))
            path = RETAINED + original.removeprefix("tmp/")
            out["sources"].append({"id": identity, "package_names": [package], "root": "evidence", "path": path,
                                   "kind": "file", "ledger": ledger, "sha256_pointer": f"/source_records/{index}/sha256",
                                   "members": [{"member": None, "selection": {"kind": "whole"}}]})
            if "/maturin-action/" in original:
                group = "host-action"
            elif "/compiler-builtins/" in original:
                group = "compiler-builtins"
            elif "/portable-simd/" in original:
                group = "portable-simd"
            elif "/stdarch/" in original:
                group = "stdarch"
            elif "/backtrace/" in original:
                group = "backtrace"
            elif original.rsplit("/", 1)[-1] in {"COPYRIGHT", "LICENSE-MIT", "LICENSE-APACHE"}:
                group = "rust-core"
            else:
                raise ValueError(f"Unclassified retained notice: {original}")
            groups.setdefault(group, []).append(identity)
        for group, refs in groups.items():
            expression = {"compiler-builtins": record["compiler_and_runtime"]["standard_library"]["compiler_builtins"]["license_expression"],
                          "host-action": "MIT"}.get(group, "MIT OR Apache-2.0")
            component(short + "-" + group + "-grant", refs,
                      "build-only-source" if group == "host-action" else "correlated-source", expression,
                      "Complete retained notice files at the recorded source revision. Source-specific compiler-builtins/libm grants and LLVM exception remain intact; no original object/section inclusion is inferred. Build-action material is not promoted to target runtime.",
                      [], [ledger + ":/source_records", ledger + ":/compiler_and_runtime/standard_library"])

    # The Rust generated Unicode table's grant is source-specific. Retain the full
    # Unicode-3.0 text from a separately bound existing crate as reference material;
    # do not claim that the compiler consumed that crate or that it is a Rust notice.
    rpds_ledger = PREFIX + "rpds-py.json"
    rpds = json.loads((root / rpds_ledger).read_bytes())
    index, entry = next((i, e) for i, e in enumerate(rpds["package_components"]) if e["name"] == "unicode-ident")
    notice_index, _ = next((i, n) for i, n in enumerate(entry["notice_sources"]) if n["member"] == "LICENSE-UNICODE")
    identity = "rust-unicode3-reference"
    out["sources"].append({"id": identity, "package_names": ["rpds-py", "pydantic-core"], "root": "evidence",
                           "path": f"tmp/publication-upstream-review-20261015/crates/unicode-ident-{entry['version']}.crate",
                           "kind": "tar", "ledger": rpds_ledger, "sha256_pointer": f"/package_components/{index}/source_archive_sha256",
                           "members": [{"member": f"unicode-ident-{entry['version']}/LICENSE-UNICODE",
                                        "sha256_pointer": f"/package_components/{index}/notice_sources/{notice_index}/sha256",
                                        "selection": {"kind": "whole"}}]})
    for package in ("rpds-py", "pydantic-core"):
        ledger = PREFIX + package + ".json"
        record = json.loads((root / ledger).read_bytes())
        facts = record["compiler_and_runtime"]["standard_library"]["per_file_exceptions"]
        out["source_components"].append({"id": package + "-compiler-unicode-reference", "package_names": [package],
                                          "source_ids": [identity], "ledger": ledger, "role": "source-policy-reference",
                                          "license_expression": "Unicode-3.0",
                                          "facts": [{"pointer": "/compiler_and_runtime/standard_library/per_file_exceptions", "value": facts}],
                                          "evidence_locators": [ledger + ":/compiler_and_runtime/standard_library/per_file_exceptions", rpds_ledger + f":/package_components/{index}/notice_sources/{notice_index}"],
                                          "applicability": "The Rust table has a recorded Unicode-3.0 per-file exception. Full Unicode-3.0 terms here come from an independently pinned unicode-ident notice as reference material; this is not evidence that Rust used that crate or a complete Rust release notice collection.",
                                          "open_actions": COMMON_ACTIONS + ["Review the Rust generated-table attribution and the unavailable original COPYRIGHT-library.html before approving a final notice set."]})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    result = build(args.repo_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(f"Drafted {len(result['sources'])} source selections; {len(result['excluded_cargo_entries'])} unselected Cargo entries remain excluded")


if __name__ == "__main__":
    main()
