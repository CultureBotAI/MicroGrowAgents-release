#!/usr/bin/env python3
# Purpose: join recovered Debian header notices to recorded Linux compilation/link roles.
# Inputs: retained #1457 package/header receipts and Linux source/link records.
# Outputs: exact notice excerpts, compressed crosswalk and integrity receipts. Date: 2026-10-19.
# No network, candidate execution, build, installation or licensing clearance.
"""Build a passive, explicitly correlated header-to-link-input crosswalk for #1457."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

BASE = "provenance/license_audit/20261019"
PACKAGES = ("numpy", "scipy", "scikit-learn")
DEBIAN_PACKAGES = {"libclang-common-19-dev": 26, "libc6-dev": 175,
                   "linux-libc-dev": 22, "libstdc++-14-dev": 251}
DEBIAN_INDEX_SHA = "b61cb6a2456dcb159a85af2c7c7c9b813d1a550552cb86d250af477c3f384b97"
LINEAGE_INDEX_SHA = "36535ffbbc0a225876a515a29a6312d4c560b4a6f7885bcfad39ae6e5818eb45"
HEX = re.compile(r"[0-9a-f]{64}")
NOTICE_TERMS = re.compile(rb"copyright|licen[cs]e|permission|redistribut|public domain|warranty|SPDX", re.I)
MARKERS = {
    "gnu-general-public-license": r"GNU\s+General\s+Public\s+License",
    "gnu-lesser-general-public-license": r"GNU\s+(?:Lesser|Library)\s+General\s+Public\s+License",
    "gcc-runtime-library-exception": r"GCC\s+Runtime\s+Library\s+Exception",
    "llvm-exception": r"LLVM(?:\s+Exceptions?|-exception)",
    "linux-syscall-note": r"Linux-syscall-note",
    "apache-license": r"Apache\s+License|Apache-2\.0",
    "or-later-language": r"any\s+later\s+version",
    "additional-permission": r"additional\s+permissions?|special\s+exception",
}


def sha(raw: bytes) -> str:
    """SHA256 of unmodified bytes."""
    return hashlib.sha256(raw).hexdigest()


def safe_path(root: Path, relative: str) -> Path:
    """Reject traversal and symlinks rather than following an evidence substitution."""
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        raise ValueError("Unsafe evidence path")
    current = root
    for part in pure.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Symlink evidence path")
    if not current.resolve().is_relative_to(root.resolve()):
        raise ValueError("Evidence path escapes its root")
    return current


def read_bound(path: Path, expected: str) -> bytes:
    """Read source bytes only after checking their independent recorded digest."""
    if path.is_symlink() or HEX.fullmatch(expected) is None:
        raise ValueError("Invalid evidence path or hash")
    raw = path.read_bytes()
    if sha(raw) != expected:
        raise ValueError(f"Evidence hash mismatch: {path.name}")
    return raw


def validate_header_rows(rows: list[dict[str, Any]]) -> None:
    """Require explicit, unique recovered header identities and known consumers."""
    if not rows:
        raise ValueError("Header inventory is empty")
    seen: set[str] = set()
    for row in rows:
        path = row["path"]
        if path in seen:
            raise ValueError("duplicate header identity")
        seen.add(path)
        if not path.startswith("/usr/") or ".." in PurePosixPath(path).parts:
            raise ValueError("Unexpected historical header path")
        consumers = row["consumers"]
        if not consumers or len(consumers) != len(set(consumers)) or not set(consumers).issubset(PACKAGES):
            raise ValueError("Invalid header consumer coverage")
        if row["historical_sha256"] is not None:
            raise ValueError("Unexpected historical equality in correlated input")
        if "recovered_sha256" in row and HEX.fullmatch(row["recovered_sha256"]) is None:
            raise ValueError("Invalid recovered header hash")


def validate_lineage(record: dict[str, Any]) -> None:
    """Reconcile exact recorded dependency, archive and shared-link identities."""
    units, archives, targets = (record[key] for key in ("compiled_objects", "archives", "shared_targets"))
    if not units or not targets:
        raise ValueError("Empty compiled object or target coverage")
    for unit in [*units.values(), *record["generated_compilation_outputs"]]:
        for path in [unit["source"], *unit["dependencies"]]:
            if path not in record["inputs"]:
                raise ValueError("Source/dependency missing from bound inputs")
    for archive in archives.values():
        names = archive["submitted_objects"]
        if not names or len(names) != len(set(names)) or not set(names).issubset(units):
            raise ValueError("Duplicate or missing archive object coverage")
        ordinals = [member["ordinal"] for member in archive["members"]]
        if len(ordinals) != len(set(ordinals)):
            raise ValueError("Duplicate archive member ordinal")
        for name in names:
            matching = [member for member in archive["members"]
                        if record["package"] + "-build/" + name in member["possible_object_paths"]]
            if not matching or any(member["sha256"] != units[name]["output"]["sha256"] for member in matching):
                raise ValueError("Archive member/object hash coverage mismatch")
    submitted: set[str] = set()
    for target in targets.values():
        direct, candidates = target["direct_object_inputs"], target["archive_object_candidates"]
        if any(len(values) != len(set(values)) for values in
               (direct, candidates, target["submitted_static_archives"], target["raw_wheel_members"])):
            raise ValueError("Duplicate shared target input or wheel coverage")
        if not set(direct).issubset(units) or not set(target["submitted_static_archives"]).issubset(archives):
            raise ValueError("Shared link references missing object/archive")
        expected = {name for archive in target["submitted_static_archives"] for name in archives[archive]["submitted_objects"]}
        if set(candidates) != expected:
            raise ValueError("Archive candidate coverage differs from submitted archives")
        submitted.update(direct)
        submitted.update(expected)
    outside = set(units) - submitted
    if set(record["compiled_objects_outside_final_shared_inputs"]) != outside:
        raise ValueError("Outside-shared-input coverage mismatch")
    for name, unit in units.items():
        expected_scope = "outside-final-shared-input-lists" if name in outside else "in-submitted-input-lists"
        if unit["final_shared_input_scope"] != expected_scope:
            raise ValueError("Object link-input scope mismatch")
    for member, binding in record["build_to_raw_wheel"].items():
        name = binding["target"]
        if name in targets:
            if member not in targets[name]["raw_wheel_members"]:
                raise ValueError("Shared target/raw-wheel identity mismatch")
            target_hash = targets[name]["sha256"]
        elif name in archives:
            target_hash = archives[name]["sha256"]
        else:
            raise ValueError("Unbound wheel target")
        if binding["raw_sha256"] != target_hash:
            raise ValueError("Raw wheel/target hash mismatch")


def join_header(path: str, record: dict[str, Any]) -> dict[str, Any]:
    """Preserve dependency observations without promoting archive candidates to inclusion."""
    validate_lineage(record)
    if path not in record["inputs"]:
        raise ValueError("Header consumer has no bound input record")
    dependencies = []
    for name, unit in record["compiled_objects"].items():
        if path not in [unit["source"], *unit["dependencies"]]:
            continue
        direct = sorted(target_name for target_name, target in record["shared_targets"].items()
                        if name in target["direct_object_inputs"])
        archive_candidates = [
            {"archive": archive, "target": target_name}
            for target_name, target in sorted(record["shared_targets"].items())
            for archive in target["submitted_static_archives"]
            if name in record["archives"][archive]["submitted_objects"]
        ]
        memberships = [
            {"archive": archive_name, "archive_sha256": archive["sha256"],
             "member_candidates": [{"ordinal": member["ordinal"], "name": member["name"], "sha256": member["sha256"]}
                                   for member in archive["members"]
                                   if record["package"] + "-build/" + name in member["possible_object_paths"]]}
            for archive_name, archive in sorted(record["archives"].items()) if name in archive["submitted_objects"]
        ]
        shipped = [{"archive": binding["target"], "raw_wheel_member": member}
                   for member, binding in sorted(record["build_to_raw_wheel"].items())
                   if binding["target"] in record["archives"]
                   and name in record["archives"][binding["target"]]["submitted_objects"]]
        dependencies.append({
            "object": name, "source": unit["source"], "object_sha256": unit["output"]["sha256"],
            "source_input_record": record["inputs"][unit["source"]],
            "dependency_role": "recorded compilation dependency; not proof of surviving inline code",
            "direct_shared_targets": direct, "archive_link_candidates": archive_candidates,
            "archive_memberships": memberships, "separately_shipped_archives": shipped,
            "final_shared_input_scope": unit["final_shared_input_scope"],
        })
    generated = [{"source": unit["source"], "output": unit["output"]}
                 for unit in record["generated_compilation_outputs"]
                 if path in [unit["source"], *unit["dependencies"]]]
    return {
        "package": record["package"], "header_input_record": record["inputs"][path],
        "compiled_object_dependencies": dependencies, "generated_output_dependencies": generated,
        "join_status": "recorded-unit-dependency" if dependencies or generated else "input-inventory-only; no unit dependency matched",
        "historical_header_byte_equality": "unverified", "final_machine_code_survival": "unverified",
        "archive_member_extraction": "unverified; memberships and submitted archives only",
    }


def comment_spans(raw: bytes) -> list[tuple[int, int]]:
    """Locate C comments while skipping quoted strings/chars; do not evaluate macros."""
    spans = []
    index = 0
    while index < len(raw):
        if raw[index:index + 1] in (b'"', b"'"):
            quote = raw[index:index + 1]
            index += 1
            while index < len(raw):
                if raw[index:index + 1] == b"\\":
                    index += 2
                elif raw[index:index + 1] == quote:
                    index += 1
                    break
                else:
                    index += 1
        elif raw[index:index + 2] == b"/*":
            end = raw.find(b"*/", index + 2)
            if end < 0:
                raise ValueError("Unterminated source comment")
            spans.append((index, end + 2))
            index = end + 2
        elif raw[index:index + 2] == b"//":
            end = raw.find(b"\n", index + 2)
            if end < 0:
                end = len(raw)
            # Retain consecutive line comments as one complete literal block.
            while end < len(raw):
                next_start = end + 1
                while next_start < len(raw) and raw[next_start:next_start + 1] in (b" ", b"\t"):
                    next_start += 1
                if raw[next_start:next_start + 2] != b"//":
                    break
                next_end = raw.find(b"\n", next_start + 2)
                end = len(raw) if next_end < 0 else next_end
            spans.append((index, end))
            index = end
        else:
            index += 1
    return spans


def notice_evidence(raw: bytes) -> dict[str, Any]:
    """Retain literal comment blocks and observed markers, never elect a licence."""
    blocks = []
    spdx: list[str] = []
    prior_end = 0
    leading = True
    for first, last in comment_spans(raw):
        leading = leading and not raw[prior_end:first].strip()
        content = raw[first:last]
        if leading or NOTICE_TERMS.search(content):
            text = content.decode("utf-8", errors="replace")
            # Normalization is used only for marker detection. The retained excerpt is literal.
            normalized = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*\* ?", "", text))
            declared = [value.strip().rstrip("*/ ") for value in re.findall(r"SPDX-License-Identifier:\s*([^\r\n]+)", text)]
            spdx.extend(declared)
            blocks.append({
                "start_byte": first, "end_byte_exclusive": last,
                "start_line": raw[:first].count(b"\n") + 1,
                "end_line": raw[:last].count(b"\n") + 1,
                "sha256": sha(content), "bytes": len(content), "leading_comment": leading,
                "spdx_expressions_as_written": declared,
                "observed_text_markers": [name for name, pattern in MARKERS.items() if re.search(pattern, normalized, re.I)],
                "notice_file": f"notices/{sha(content)}.txt",
            })
        prior_end = last
    return {
        "blocks": blocks,
        "spdx_expressions_as_written": sorted(set(spdx)),
        "status": "file-comments-retained; review-required" if blocks else "no-file-notice-identified; unresolved",
        "interpretation_status": "review-required; observed text only",
        "limit": "Comment-marker inspection is not a complete licence interpretation; package notices and file-specific cross-references remain authoritative.",
    }


def compact_records(rows: list[dict[str, Any]], lineages: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Store each object once while retaining every header edge and all unsubmitted units."""
    tables: dict[str, Any] = {
        package: {name: {"recorded_unit": unit, "link_roles": None}
                  for name, unit in record["compiled_objects"].items()}
        for package, record in lineages.items()
    }
    compact = []
    for row in rows:
        joins = []
        for join in row["joins"]:
            refs = []
            table = tables[join["package"]]
            for roles in join["compiled_object_dependencies"]:
                name = roles["object"]
                if name not in table:
                    raise ValueError("Header references an unbound object")
                bound = table[name]
                if roles["object_sha256"] != bound["recorded_unit"]["output"]["sha256"]:
                    raise ValueError("Object hashes differ during compaction")
                if bound["link_roles"] is not None and bound["link_roles"] != roles:
                    raise ValueError("Repeated object roles differ during compaction")
                bound["link_roles"] = roles
                refs.append(name)
            joins.append({**{key: value for key, value in join.items() if key != "compiled_object_dependencies"},
                          "compiled_object_refs": refs})
        compact.append({**row, "joins": joins})
    for table in tables.values():
        for bound in table.values():
            bound["recovered_header_scope"] = (
                "joined to recovered Debian header(s)" if bound["link_roles"] is not None
                else "no header from the four recovered Debian package inventories joined; unit preserved"
            )
    return compact, tables


class Evidence:
    """Track unchanged source files and portable input bindings."""

    def __init__(self) -> None:
        self.seen: dict[Path, str] = {}
        self.bindings: list[dict[str, Any]] = []

    def read(self, root: Path, relative: str, expected: str, kind: str) -> bytes:
        path = safe_path(root, relative)
        raw = read_bound(path, expected)
        self.seen[path] = expected
        self.bindings.append({"root": kind, "path": relative, "sha256": expected, "bytes": len(raw)})
        return raw

    def unchanged(self) -> None:
        for path, expected in self.seen.items():
            read_bound(path, expected)


def load_lineages(worktree: Path, packages: list[str], evidence: Evidence) -> dict[str, Any]:
    """Load exact indexed lineage bytes and independently bound compilation details."""
    index = json.loads(evidence.read(worktree, f"{BASE}/link-lineage/index.json", LINEAGE_INDEX_SHA, "worktree"))
    result = {}
    for package in packages:
        entry = index["packages"][package]
        raw = evidence.read(worktree, f"{BASE}/link-lineage/{entry['file']}", entry["compressed_sha256"], "worktree")
        expanded = gzip.decompress(raw)
        if sha(expanded) != entry["uncompressed_sha256"]:
            raise ValueError("Expanded lineage hash mismatch")
        record = json.loads(expanded)
        if record["package"] != package or record["profile"] != "linux-aarch64-cp313":
            raise ValueError("Lineage package/profile mismatch")
        detail = record["prior_details"]
        detail_raw = evidence.read(worktree, f"{BASE}/incorporation/{detail['file']}", detail["sha256"], "worktree")
        detail_expanded = gzip.decompress(detail_raw)
        if sha(detail_expanded) != detail["uncompressed_sha256"]:
            raise ValueError("Expanded compilation detail hash mismatch")
        details = json.loads(detail_expanded)
        expected_units = details["compilation_database_entries.json"]
        units = list(record["compiled_objects"].values()) + record["generated_compilation_outputs"]
        actual_units = {unit["output"]["path"]: unit for unit in units}
        if len(actual_units) != len(units) or len(expected_units) != len(actual_units):
            raise ValueError("Compilation identity coverage mismatch")
        for unit in expected_units:
            current = actual_units.get(unit["output"]["path"])
            if current is None or any(current[key] != value for key, value in unit.items()):
                raise ValueError("Compilation detail/lineage semantic mismatch")
        validate_lineage(record)
        result[package] = record
    return result


def build(worktree: Path, recovered_root: Path, packages: list[str], output: Path) -> dict[str, Any]:
    """Generate a new crosswalk after all source and coverage checks pass."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if not packages or len(set(packages)) != len(packages) or not set(packages).issubset(PACKAGES):
        raise ValueError("Invalid package scope")
    evidence = Evidence()
    lineages = load_lineages(worktree, packages, evidence)
    index = json.loads(evidence.read(worktree, f"{BASE}/debian-headers/index.json", DEBIAN_INDEX_SHA, "worktree"))
    if set(index["packages"]) != set(DEBIAN_PACKAGES):
        raise ValueError("Debian package coverage differs from selected records")
    all_rows = []
    output_rows = []
    notices: dict[str, bytes] = {}
    package_context = {}
    for package, expected_count in DEBIAN_PACKAGES.items():
        entry = index["packages"][package]
        receipt_entries = [item for item in entry["files"] if item["file"].endswith("/receipt.json")]
        if len(receipt_entries) != 1:
            raise ValueError("Missing or duplicate package receipt")
        receipt_entry = receipt_entries[0]
        receipt = json.loads(evidence.read(worktree, f"{BASE}/debian-headers/{receipt_entry['file']}", receipt_entry["sha256"], "worktree"))
        if len(receipt["matched_external_headers"]) != expected_count or entry["matched_external_headers_count"] != expected_count:
            raise ValueError("Recovered header coverage mismatch")
        original_receipt = evidence.read(recovered_root, receipt_entry["source_relative_path"], receipt_entry["sha256"], "recovered-root")
        if json.loads(original_receipt) != receipt:
            raise ValueError("Raw receipt differs from tracked receipt")
        notice_refs = []
        for notice in entry["files"]:
            if notice is receipt_entry:
                continue
            evidence.read(worktree, f"{BASE}/debian-headers/{notice['file']}", notice["sha256"], "worktree")
            notice_refs.append({"path": f"{BASE}/debian-headers/{notice['file']}", "sha256": notice["sha256"], "bytes": notice["bytes"]})
        package_context[package] = {"version": entry["version"], "source_package": entry["source_package"],
                                    "architecture": entry["architecture"], "retained_package_notices": notice_refs}
        raw_directory = str(PurePosixPath(receipt_entry["source_relative_path"]).parent)
        for header in receipt["matched_external_headers"]:
            all_rows.append(header)
            selected_consumers = sorted(set(header["consumers"]).intersection(packages))
            if not selected_consumers:
                continue
            row = {**header, "debian_package": package, "joins": []}
            for consumer in packages:
                observed = header["path"] in lineages[consumer]["inputs"]
                if observed != (consumer in selected_consumers):
                    raise ValueError("Header consumer/input inventory coverage mismatch")
                if observed:
                    row["joins"].append(join_header(header["path"], lineages[consumer]))
            if "recovered_sha256" in header:
                relative = raw_directory + "/matched-headers/" + header["path"].lstrip("/")
                content = evidence.read(recovered_root, relative, header["recovered_sha256"], "recovered-root")
                if len(content) != header["bytes"]:
                    raise ValueError("Recovered header size mismatch")
                row["recovered_file"] = {"root": "recovered-root", "path": relative, "sha256": sha(content)}
                row["file_notice_evidence"] = notice_evidence(content)
                for block in row["file_notice_evidence"]["blocks"]:
                    part = content[block["start_byte"]:block["end_byte_exclusive"]]
                    notices[block["notice_file"]] = part
            elif header["status"] == "package-symlink-unresolved":
                row["file_notice_evidence"] = {"status": "package-symlink-unresolved; no header bytes classified", "blocks": []}
            else:
                raise ValueError("Missing recovered header byte coverage")
            output_rows.append(row)
    validate_header_rows(all_rows)
    evidence.unchanged()
    output_rows, object_tables = compact_records(output_rows, lineages)
    summary = {
        "selected_packages": packages, "profile": "linux-aarch64-cp313",
        "recovered_inventory_records": len(all_rows), "selected_header_records": len(output_rows),
        "notice_status_counts": dict(Counter(row["file_notice_evidence"]["status"] for row in output_rows)),
        "unique_notice_excerpts": len(notices), "observed_files_unchanged_after_read": len(evidence.seen),
        "compiled_objects_outside_shared_input_lists": {package: len(record["compiled_objects_outside_final_shared_inputs"]) for package, record in lineages.items()},
    }
    record = {
        "schema": "mga-correlated-header-crosswalk-v1", "issue": 1457, "date": "2026-10-19",
        "summary": summary, "debian_packages": package_context, "headers": output_rows,
        "objects": object_tables,
        "wheel_bindings": {package: {"wheels": record["wheels"], "build_to_raw_wheel": record["build_to_raw_wheel"],
                                     "wheel_payload_lineage": record["wheel_payload_lineage"]} for package, record in lineages.items()},
        "historical_header_byte_equality_asserted": False, "legal_clearance_asserted": False,
        "limits": ["Recovered package members are correlated with historical dependency paths, not original installed-header equality.",
                   "Direct objects and submitted archive members do not establish final section survival or archive extraction.",
                   "Observed file notice markers are not licence elections or a complete interpretation; ambiguous or unmarked files remain unresolved.",
                   "This is the four recovered Debian package scope only; CPython, other external inputs and macOS SDK/header closure remain separate."],
    }
    serialized = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
    compressed = gzip.compress(serialized, mtime=0)
    payloads = {"crosswalk.json.gz": compressed, "summary.json": (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode(),
                "input-bindings.json": (json.dumps(evidence.bindings, indent=2, sort_keys=True) + "\n").encode(), **notices}
    output.mkdir(parents=True, exist_ok=False)
    for relative, content in payloads.items():
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(content)
    manifest = {"schema": "mga-header-crosswalk-integrity-v1", "issue": 1457, "date": "2026-10-19",
                "helper_sha256": sha(Path(__file__).read_bytes()), "crosswalk_uncompressed_sha256": sha(serialized),
                "files": [{"path": path, "sha256": sha(content), "bytes": len(content)} for path, content in sorted(payloads.items())]}
    (output / "index.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return summary


def main() -> None:
    """Build a canary or full three-package crosswalk without changing inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", required=True, type=Path)
    parser.add_argument("--recovered-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--package", choices=PACKAGES, action="append")
    args = parser.parse_args()
    print(json.dumps(build(args.worktree, args.recovered_root, args.package or list(PACKAGES), args.output), sort_keys=True))


if __name__ == "__main__":
    main()
