#!/usr/bin/env python3
# Purpose: prepare explicit, source-bound selection for the four-package notice draft.
# Inputs: reviewed incorporation ledgers and authored Rust fragment; output: new selection JSON.
# Issues: #1462/#1471; date: 2026-10-19. No downloads, extraction, candidate execution or builds.
"""Author bounded Pillow/HiGHS notice scope using exact retained ledger locators."""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
from typing import Any

from build_remaining_native_notices_20261019 import DRAFT

Json = dict[str, Any]
LEDGER_ROOT = "provenance/license_audit/20261019/incorporation/"
R = "tmp/handoffs/codex-upstream-binary-source-20261019/incorporation-tmp/"
S = "tmp/publication-upstream-review-20261015/archives/"

PILLOW_SCOPE = {
    "pillow": "Core Pillow and Raqm notices. Complete original wheel aggregation also preserves Tcl/Tk and the shim notice context. Test fonts, ICC test assets and documentation notices are not selected as runtime material. The shim clarification is MIT-CMU; external FriBiDi remains separate. Pythoncapi's 0BSD declaration is source-specific; this collection does not reconstruct emitted inline code.",
    "freetype": "FreeType 2.14.3 alternatives FTL OR GPL-2.0-or-later remain unelected. Preserve selection text, both complete grants and source-specific exceptions. The previous audit's proposed FTL route is not distributor approval.",
    "brotli": "Brotli decoder/common source notices; exact linked functions remain unresolved. Other archive test/tool notices are retained only as source references.",
    "bzip2": "Linux FreeType has positive BZ2 decoder evidence; macOS uses external OS libbz2. This source notice does not assert that macOS bundles bzip2.",
    "harfbuzz": "HarfBuzz top-level MIT-Modern-Variant and separate src/ms-use MIT terms remain distinct. Full source-specific notices are preserved.",
    "jpeg": "libjpeg API IJG/Zlib terms are distinct from optional TurboJPEG wrapper terms. Preserve the complete combined notice; archive notice inclusion is not evidence that every wrapper is shipped.",
    "tiff": "Preserve full libtiff notices and source-specific exceptions. The recorded patch is a separate source-change reference; macOS disables webp/libdeflate/zstd in this dependency recipe.",
    "lcms2": "lcms2 MIT source; optional commercial or GPL plugins are not established as incorporated.",
    "libpng": "libpng source grant and applicable historical notices remain complete.",
    "zlibng": "macOS bundles zlib-ng 2.3.3 under Zlib terms; Linux libz.so.1 remains external. This is not a Linux static zlib identity claim.",
    "xz": "The relevant bundled liblzma scope is 0BSD. Additional source archive GPL/tool/build notices are preserved as source references, not assertions those tools ship in the wheel.",
    "zstd": "Linux-only bundled zstd preserves BSD-3-Clause OR GPL-2.0-only alternatives unelected; no macOS zstd incorporation claim.",
    "openjpeg": "OpenJPEG source notices; archive JPIP/tool notices do not establish that optional programs were shipped.",
    "webp": "WebP/SharpYuv source copyright, BSD grants and patent permissions remain together; exact source-object selection is unresolved.",
    "avif": "libavif notice and source-selected nested codecs remain distinct. Positive binary/recipe evidence is not exact nested link closure.",
    "aom": "AOM full copyright and patent notices. Nested archive tool/test/dependency notices are source-reference coverage, not proof those sources were compiled for ARM64.",
    "dav1d": "dav1d source grant; positive native references are recorded separately from exact object inclusion.",
    "libyuv": "Pinned libyuv source notice; exact linked functions and applicable patent conditions remain review matters.",
    "libxcb": "libxcb X11 notices include the name-use restriction. Preserve source-specific generated protocol terms rather than flattening to a package MIT label.",
    "xcb-proto": "xcb-proto X11 notices include the name-use restriction; generated protocol source contribution remains distinct from generator execution.",
    "xau": "macOS libXau 1.0.12 source notice only. Linux source correspondence is the separate libXau 1.0.9 RPM supplement.",
}


def whole(member: str, sha_pointer: str | None = None) -> Json:
    """Describe exact complete member selection with an optional reviewed digest."""
    return {"member": member, "selection": {"kind": "whole"}, **({"sha256_pointer": sha_pointer} if sha_pointer else {})}


def component(identity: str, package: str, source_ids: list[str], ledger: str, role: str,
              applicability: str, facts: list[Json] | None = None) -> Json:
    """Keep authored applicability separate from mechanically bound source records."""
    return {"id": identity, "package_names": [package], "source_ids": source_ids,
            "role": role, "ledger": ledger, "facts": facts or [],
            "applicability": applicability,
            "evidence_locators": [ledger],
            "open_actions": ["Review source-specific attribution, changes, alternatives and notice placement for the actual delivery profile; exact historical incorporation remains incomplete."]}


def pillow(repo: Path) -> Json:
    """Describe exact Pillow wheel aggregation plus bounded dependency notices."""
    ledger = LEDGER_ROOT + "pillow.json"
    record = json.loads((repo / ledger).read_bytes())
    package: Json = {"name": "pillow", "version": record["version"], "ledger": ledger, "wheels": []}
    for platform, key in (("linux-aarch64-cp313", "linux-arm64"), ("macos-arm64-cp313", "macos-arm64")):
        package["wheels"].append({"platform": platform, "filename_pointer": f"/profiles/{key}/wheel", "sha256_pointer": f"/profiles/{key}/sha256", "required_notices": [record["profiles"][key]["notice"]["path"]]})
    sources, components, exclusions = [], [], []
    if set(record["source_archives"]) != set(PILLOW_SCOPE):
        raise ValueError("Pillow source archive scope changed; review each new source")
    for name, archive in record["source_archives"].items():
        identity = "pillow-source-" + name
        source: Json = {"id": identity, "package_names": ["pillow"], "root": "evidence", "kind": "tar", "ledger": ledger,
                        "path": S + "pillow-12.3.0.tar.gz" if name == "pillow" else R + "incorporation-pillow/" + archive["path"],
                        "sha256_pointer": f"/source_archives/{name}/sha256", "members": []}
        for index, notice in enumerate(archive["license_files"]):
            member = notice["path"]
            if name == "pillow" and ("/Tests/" in member or "/docs/" in member):
                exclusions.append({"member": member, "ledger": ledger, "sha256": notice["sha256"], "reason": "Pillow test asset or documentation notice; no runtime incorporation assertion."})
                continue
            if notice["sha256"] == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855":
                exclusions.append({"member": member, "ledger": ledger, "sha256": notice["sha256"], "reason": "Exact source file is empty and contains no notice text; full nonempty upstream alternatives remain selected."})
                continue
            source["members"].append(whole(member, f"/source_archives/{name}/license_files/{index}/sha256"))
        if not source["members"]:
            raise ValueError(f"no retained complete notices for {name}")
        sources.append(source)
        entry = component(identity, "pillow", [identity], ledger, "correlated-source", PILLOW_SCOPE[name])
        if name in {"xau", "zlibng"}:
            entry["platforms"] = ["macos-arm64-cp313"]
        elif name in {"zstd", "bzip2"}:
            entry["platforms"] = ["linux-aarch64-cp313"]
        components.append(entry)
    # The later Linux RPM correspondence supplement is authoritative over the old gap wording.
    packet_path = "provenance/license_audit/20261019/libxau-lineage/packet.json"
    packet = json.loads((repo / packet_path).read_bytes())
    xau_sources = []
    for index, file in enumerate(packet["files"]):
        path = file["path"]
        if (path.startswith("notices/") and path != "notices/Autest.c.notice") or path == "source/COPYING":
            identity = "pillow-linux-xau-" + path.replace("/", "--")
            sources.append({"id": identity, "package_names": ["pillow"], "root": "repo", "path": str(PurePosixPath(packet_path).parent / path),
                            "kind": "file", "ledger": packet_path, "sha256_pointer": f"/files/{index}/sha256", "members": [{"member": None, "selection": {"kind": "whole"}}]})
            xau_sources.append(identity)
    components.append(component("pillow-linux-xau-correspondence", "pillow", xau_sources, packet_path, "correlated-source",
                                "Linux libXau 1.0.9 RPM/source-package correspondence, not the macOS 1.0.12 source. Full package/per-file name-use conditions retained; Autest is excluded as test-only. Matching binary sections do not prove original build execution or RPM-signature verification."))
    components[-1]["platforms"] = ["linux-aarch64-cp313"]
    return {"packages": [package], "sources": sources, "source_components": components, "excluded_notice_records": exclusions}


def highspy(repo: Path) -> Json:
    """Separate HiGHS core, conditional libraries and optional extras source notices."""
    ledger = LEDGER_ROOT + "highspy.json"
    record = json.loads((repo / ledger).read_bytes())
    package: Json = {"name": "highspy", "version": record["version"], "ledger": ledger, "wheels": []}
    for index, profile in enumerate(record["binary_profiles"]):
        package["wheels"].append({"platform": profile["profile"], "filename_pointer": f"/binary_profiles/{index}/wheel", "sha256_pointer": f"/binary_profiles/{index}/wheel_sha256",
                                  "required_notices": ["highspy-1.15.1.dist-info/licenses/" + name for name in ("LICENSE.txt", "THIRD_PARTY_NOTICES.md")]})
    sources, components = [], []
    for index, group in enumerate(record["components"]):
        notices = group.get("notice_evidence", [])
        if not notices:
            continue
        identity = f"highspy-source-{index}"
        source: Json = {"id": identity, "package_names": ["highspy"], "root": "evidence", "path": S + "highspy-1.15.1.tar.gz", "kind": "tar", "ledger": ledger,
                        "sha256_pointer": "/source_archive/sha256", "members": [whole("highspy-1.15.1/" + n["member"], f"/components/{index}/notice_evidence/{j}/sha256") for j, n in enumerate(notices)]}
        sources.append(source)
        role = "optional-source" if group["name"].startswith("Optional") else "correlated-source"
        facts = [{"pointer": f"/components/{index}/terms", "value": group["terms"]}, {"pointer": f"/components/{index}/status", "value": group["status"]}]
        components.append(component(identity, "highspy", [identity], ledger, role,
                                    group["name"] + ": " + group["terms"] + ". " + group["selection"] + ". " + group["status"] + ". Whole source headers, where retained, preserve per-file notice context; this does not identify exact emitted machine instructions.", facts))
    if not any("pdqsort" in c["applicability"].lower() for c in components):
        raise ValueError("#1471 pdqsort component correction must precede canonical selection")
    # METIS' retained license file refers to Apache 2.0 but is not the full text.
    # Reuse an independently pinned complete standard text without attributing
    # that source component or its copyright holders to HiGHS.
    reference_ledger = LEDGER_ROOT + "rpds-py.json"
    reference = json.loads((repo / reference_ledger).read_bytes())
    index, entry = next((i, value) for i, value in enumerate(reference["source_records"])
                        if value["retained_path"].endswith("rpds-runtime-extra-final/backtrace/LICENSE-APACHE"))
    identity = "highspy-apache20-standard-reference"
    sources.append({"id": identity, "package_names": ["highspy"], "root": "evidence", "kind": "file",
                    "path": R + entry["retained_path"].removeprefix("tmp/"), "ledger": reference_ledger,
                    "sha256_pointer": f"/source_records/{index}/sha256", "members": [{"member": None, "selection": {"kind": "whole"}}]})
    components.append(component(identity, "highspy", [identity], reference_ledger, "source-policy-reference",
                                "Complete Apache 2.0 standard text referenced by optional METIS' source grant. The text comes from a separately pinned backtrace notice only as a standard-license reference; this does not attribute backtrace source or its copyright holders to HiGHS. Preserve METIS and GKlib per-file notices separately."))
    return {"packages": [package], "sources": sources, "source_components": components}


def main() -> None:
    """Write one exclusive authored selection, optionally with reviewed Rust fragments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--rust-selection", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result: Json = {**DRAFT, "packages": [], "sources": [], "source_components": [], "excluded_notice_records": [], "excluded_cargo_entries": []}
    fragments = [pillow(args.repo_root), highspy(args.repo_root)]
    if args.rust_selection:
        fragments.append(json.loads(args.rust_selection.read_bytes()))
    for fragment in fragments:
        for key in ("packages", "sources", "source_components"):
            result[key].extend(fragment[key])
        result["excluded_notice_records"].extend(fragment.get("excluded_notice_records", []))
        result["excluded_cargo_entries"].extend(fragment.get("excluded_cargo_entries", []))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
