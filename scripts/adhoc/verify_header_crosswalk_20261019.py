#!/usr/bin/env python3
# Purpose: verify committed header-crosswalk integrity and source-record joins offline.
# Inputs: #1457 tracked packet, producer, Debian receipts and Linux lineage bundles.
# Outputs: validation summary only; no source archive or candidate execution. Date: 2026-10-19.
"""Check the retained header packet without claiming historical header-byte equality."""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

SPEC = importlib.util.spec_from_file_location(
    "header_crosswalk_producer", Path(__file__).with_name("build_header_crosswalk_20261019.py")
)
assert SPEC is not None and SPEC.loader is not None
producer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(producer)

# This anchors the independently reviewed producer extraction records. It does
# not replace replaying extraction from recovered whole-header bytes.
REVIEWED_EXTRACTIONS_SHA256 = "08ccceb3155a08679a41840ff8721a1a6cedb527180824cbe121199258a753e2"


def extraction_fingerprint(record: dict[str, Any]) -> str:
    """Fingerprint whole-header identities and their reviewed literal extractions."""
    keys = ("path", "recovered_sha256", "historical_sha256", "recovered_file", "file_notice_evidence")
    extractions = [{key: row[key] for key in keys if key in row}
                   for row in sorted(record["headers"], key=lambda item: item["path"])]
    return producer.sha(json.dumps(extractions, sort_keys=True, separators=(",", ":")).encode())


def require(condition: bool, message: str) -> None:
    """Refuse inconsistent retained evidence with a clear validation error."""
    if not condition:
        raise ValueError(message)


def object_roles(name: str, record: dict[str, Any]) -> dict[str, Any]:
    """Reconcile a referenced object's distinct recorded link roles once."""
    unit = record["compiled_objects"][name]
    memberships = []
    for archive_name, archive in sorted(record["archives"].items()):
        if name in archive["submitted_objects"]:
            members = [
                {key: member[key] for key in ("ordinal", "name", "sha256")}
                for member in archive["members"]
                if record["package"] + "-build/" + name in member["possible_object_paths"]
            ]
            memberships.append({"archive": archive_name, "archive_sha256": archive["sha256"],
                                "member_candidates": members})
    return {
        "object": name, "source": unit["source"], "object_sha256": unit["output"]["sha256"],
        "source_input_record": record["inputs"][unit["source"]],
        "dependency_role": "recorded compilation dependency; not proof of surviving inline code",
        "direct_shared_targets": sorted(target_name for target_name, target in record["shared_targets"].items()
                                        if name in target["direct_object_inputs"]),
        "archive_link_candidates": [
            {"archive": archive_name, "target": target_name}
            for target_name, target in sorted(record["shared_targets"].items())
            for archive_name in target["submitted_static_archives"]
            if name in record["archives"][archive_name]["submitted_objects"]
        ],
        "archive_memberships": memberships,
        "separately_shipped_archives": [
            {"archive": item["target"], "raw_wheel_member": member}
            for member, item in sorted(record["build_to_raw_wheel"].items())
            if item["target"] in record["archives"]
            and name in record["archives"][item["target"]]["submitted_objects"]
        ],
        "final_shared_input_scope": unit["final_shared_input_scope"],
    }


def check_notices(row: dict[str, Any], payloads: dict[str, bytes]) -> set[str]:
    """Bind literal excerpts, ranges and observed markers; full headers stay external."""
    evidence = row["file_notice_evidence"]
    blocks = evidence["blocks"]
    names: set[str] = set()
    if "recovered_sha256" not in row:
        require(row["status"] == "package-symlink-unresolved" and not blocks,
                "Unresolved header notice classification differs")
        require(evidence["status"] == "package-symlink-unresolved; no header bytes classified",
                "Unresolved header status differs")
        return names
    expected_status = "file-comments-retained; review-required" if blocks else "no-file-notice-identified; unresolved"
    require(evidence["status"] == expected_status, "Header notice status differs")
    require(evidence["interpretation_status"] == "review-required; observed text only",
            "Header licence interpretation must remain unreviewed")
    last_end = 0
    expressions: list[str] = []
    for block in blocks:
        name = block["notice_file"]
        require(name in payloads and name == "notices/" + block["sha256"] + ".txt", "Missing bound notice")
        raw = payloads[name]
        start, end = block["start_byte"], block["end_byte_exclusive"]
        require(0 <= last_end <= start < end <= row["bytes"] and end - start == len(raw),
                "Notice byte range differs")
        require(block["bytes"] == len(raw) and producer.sha(raw) == block["sha256"], "Notice digest differs")
        require(1 <= block["start_line"] <= block["end_line"] and
                block["end_line"] - block["start_line"] == raw.count(b"\n"), "Notice line range differs")
        observed = producer.notice_evidence(raw)
        require(len(observed["blocks"]) == 1, "Retained excerpt is not one complete comment block")
        for key in ("observed_text_markers", "spdx_expressions_as_written"):
            require(block[key] == observed["blocks"][0][key], "Observed notice markers differ")
        expressions.extend(block["spdx_expressions_as_written"])
        last_end = end
        names.add(name)
    require(evidence["spdx_expressions_as_written"] == sorted(set(expressions)), "SPDX marker coverage differs")
    return names


def verify_packet(worktree: Path, packet: Path) -> dict[str, Any]:
    """Verify retained bytes, numerical summaries and joins from committed evidence."""
    require(not packet.is_symlink(), "Symlink packet root")
    index = json.loads(producer.safe_path(packet, "index.json").read_bytes())
    require(index["schema"] == "mga-header-crosswalk-integrity-v1" and index["issue"] == 1457,
            "Unexpected packet schema/scope")
    producer_path = producer.safe_path(worktree, "scripts/adhoc/build_header_crosswalk_20261019.py")
    producer.read_bound(producer_path, index["helper_sha256"])
    expected_paths = [entry["path"] for entry in index["files"]]
    require(len(expected_paths) == len(set(expected_paths)) and bool(expected_paths), "Duplicate or empty payload inventory")
    # README is human-maintained explanatory text, explicitly outside generated payload hashes.
    all_paths = list(packet.rglob("*"))
    require(not any(path.is_symlink() for path in all_paths), "Symlink packet member")
    actual_paths = {path.relative_to(packet).as_posix() for path in all_paths if path.is_file()}
    require(actual_paths - {"index.json", "README.md"} == set(expected_paths), "Missing or unlisted packet file")
    payloads = {}
    for entry in index["files"]:
        raw = producer.read_bound(producer.safe_path(packet, entry["path"]), entry["sha256"])
        require(len(raw) == entry["bytes"], "Packet file size differs")
        payloads[entry["path"]] = raw
    expanded = gzip.decompress(payloads["crosswalk.json.gz"])
    require(producer.sha(expanded) == index["crosswalk_uncompressed_sha256"], "Expanded crosswalk digest differs")
    record = json.loads(expanded)
    summary = json.loads(payloads["summary.json"])
    require(record["schema"] == "mga-correlated-header-crosswalk-v1" and record["issue"] == 1457,
            "Unexpected crosswalk schema/scope")
    require(record["summary"] == summary, "Summary copies differ")
    require(record["historical_header_byte_equality_asserted"] is False and record["legal_clearance_asserted"] is False,
            "Unsupported historical equality or legal clearance")
    require(extraction_fingerprint(record) == REVIEWED_EXTRACTIONS_SHA256,
            "Header notice evidence differs from reviewed extraction records")
    packages = summary["selected_packages"]
    require(packages == list(producer.PACKAGES), "Committed packet must cover all three selected packages")
    evidence = producer.Evidence()
    lineages = producer.load_lineages(worktree, packages, evidence)
    debian = json.loads(evidence.read(worktree, f"{producer.BASE}/debian-headers/index.json", producer.DEBIAN_INDEX_SHA, "worktree"))
    require(set(debian["packages"]) == set(producer.DEBIAN_PACKAGES), "Debian package scope differs")
    expected_rows = {}
    expected_recovered_files = {}
    contexts = {}
    for package, count in producer.DEBIAN_PACKAGES.items():
        entry = debian["packages"][package]
        receipts = [item for item in entry["files"] if item["file"].endswith("/receipt.json")]
        require(len(receipts) == 1, "Missing or duplicate Debian receipt")
        receipt_entry = receipts[0]
        raw = evidence.read(worktree, f"{producer.BASE}/debian-headers/{receipt_entry['file']}", receipt_entry["sha256"], "worktree")
        receipt = json.loads(raw)
        require(len(receipt["matched_external_headers"]) == count, "Debian header count differs")
        evidence.bindings.append({"root": "recovered-root", "path": receipt_entry["source_relative_path"],
                                  "sha256": receipt_entry["sha256"], "bytes": len(raw)})
        notice_refs = []
        for notice in entry["files"]:
            if notice == receipt_entry:
                continue
            path = f"{producer.BASE}/debian-headers/{notice['file']}"
            evidence.read(worktree, path, notice["sha256"], "worktree")
            notice_refs.append({"path": path, "sha256": notice["sha256"], "bytes": notice["bytes"]})
        contexts[package] = {"version": entry["version"], "source_package": entry["source_package"],
                             "architecture": entry["architecture"], "retained_package_notices": notice_refs}
        for header in receipt["matched_external_headers"]:
            require(header["path"] not in expected_rows, "Duplicate recovered header identity")
            expected_rows[header["path"]] = {**header, "debian_package": package}
            if "recovered_sha256" in header:
                relative = str(PurePosixPath(receipt_entry["source_relative_path"]).parent) + "/matched-headers/" + header["path"].lstrip("/")
                expected_recovered_files[header["path"]] = {"root": "recovered-root", "path": relative,
                                                            "sha256": header["recovered_sha256"]}
                evidence.bindings.append({**expected_recovered_files[header["path"]], "bytes": header["bytes"]})
    producer.validate_header_rows(list(expected_rows.values()))
    require(record["debian_packages"] == contexts, "Package context differs")
    require(json.loads(payloads["input-bindings.json"]) == evidence.bindings, "Input binding coverage differs")
    rows = record["headers"]
    require(len(rows) == len(expected_rows) and {row["path"] for row in rows} == set(expected_rows), "Header coverage differs")
    refs_by_package: dict[str, set[str]] = {package: set() for package in packages}
    notices: set[str] = set()
    for row in rows:
        expected = expected_rows[row["path"]]
        require(all(row.get(key) == value for key, value in expected.items()), "Recovered header record differs")
        require(row.get("recovered_file") == expected_recovered_files.get(row["path"]), "Recovered file binding differs")
        expected_joins = []
        for package in packages:
            source = lineages[package]
            observed = row["path"] in source["inputs"]
            require(observed == (package in row["consumers"]), "Header consumer coverage differs")
            if not observed:
                continue
            refs = [name for name, unit in source["compiled_objects"].items()
                    if row["path"] in [unit["source"], *unit["dependencies"]]]
            generated = [{"source": unit["source"], "output": unit["output"]}
                         for unit in source["generated_compilation_outputs"]
                         if row["path"] in [unit["source"], *unit["dependencies"]]]
            expected_joins.append({
                "package": package, "header_input_record": source["inputs"][row["path"]],
                "compiled_object_refs": refs, "generated_output_dependencies": generated,
                "join_status": "recorded-unit-dependency" if refs or generated else "input-inventory-only; no unit dependency matched",
                "historical_header_byte_equality": "unverified", "final_machine_code_survival": "unverified",
                "archive_member_extraction": "unverified; memberships and submitted archives only",
            })
            refs_by_package[package].update(refs)
        require(row["joins"] == expected_joins, "Header-to-object join differs from retained lineage")
        notices.update(check_notices(row, payloads))
    require(set(record["objects"]) == set(packages), "Object package scope differs")
    for package, source in lineages.items():
        table = record["objects"][package]
        require(set(table) == set(source["compiled_objects"]), "Compiled object coverage differs")
        for name, unit in source["compiled_objects"].items():
            joined = name in refs_by_package[package]
            require(table[name] == {
                "recorded_unit": unit, "link_roles": object_roles(name, source) if joined else None,
                "recovered_header_scope": "joined to recovered Debian header(s)" if joined
                else "no header from the four recovered Debian package inventories joined; unit preserved",
            }, "Object/source/link-role binding differs")
    expected_wheels = {package: {key: source[key] for key in ("wheels", "build_to_raw_wheel", "wheel_payload_lineage")}
                       for package, source in lineages.items()}
    require(record["wheel_bindings"] == expected_wheels, "Candidate wheel binding differs")
    require(notices == {name for name in payloads if name.startswith("notices/")}, "Notice material coverage differs")
    expected_summary = {
        "selected_packages": packages, "profile": "linux-aarch64-cp313",
        "recovered_inventory_records": len(expected_rows), "selected_header_records": len(rows),
        "notice_status_counts": dict(Counter(row["file_notice_evidence"]["status"] for row in rows)),
        "unique_notice_excerpts": len(notices),
        "observed_files_unchanged_after_read": len({(item["root"], item["path"]) for item in evidence.bindings}),
        "compiled_objects_outside_shared_input_lists": {
            package: len(source["compiled_objects_outside_final_shared_inputs"]) for package, source in lineages.items()},
    }
    require(summary == expected_summary, "Summary counts differ from bound records")
    return expected_summary


def main() -> None:
    """Verify a committed packet without network or external raw source material."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--print-unverified-extraction-fingerprint", action="store_true",
                        help="Print a review aid only; does not validate or approve any packet")
    args = parser.parse_args()
    if args.print_unverified_extraction_fingerprint:
        raw = gzip.decompress(producer.safe_path(args.packet, "crosswalk.json.gz").read_bytes())
        print(json.dumps({"status": "unverified review aid; no packet validation performed",
                          "extraction_fingerprint": extraction_fingerprint(json.loads(raw))}, sort_keys=True))
        return
    print(json.dumps({
        "verification_scope": "committed packet bytes, reviewed extraction record, source-record joins and summary consistency; original recovered header bytes not reread",
        "recorded_producer_summary": verify_packet(args.worktree, args.packet),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
