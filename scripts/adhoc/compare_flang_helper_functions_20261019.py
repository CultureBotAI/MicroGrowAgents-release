#!/usr/bin/env python3
"""Passively compare retained ARM64 compiler-helper spans; issue #1457, 2026-10-19.

Inputs: pinned LLVM universal archive and package/wheel Flang dylibs. Outputs:
exclusive JSON evidence plus raw bounded spans in the requested scratch directory.
No binary execution, disassembly inference, instruction masking or source election.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
from typing import Any


PINS = {
    "archive": ("llvm-compiler-builtins.a", "7e86c7c2ae79f123e7eb640cb57d9ad094d06ebd5dbd68d96b1c791c06847f95"),
    "package": ("package-runtime.dylib", "2698356275a396448ad1025314e410284beff3bd65ea0fa17e607ad14adad2d5"),
    "wheel": ("wheel-runtime.dylib", "381b0819d71c5f5daa61c8b923d4f8a30f06e5544735ad5246791ae99fe2fb86"),
}
SYMBOLS = ("___divdc3", "___divsc3")
# Pin reviewed comparison records, excluding only this producer's self-fingerprint.
# Offline checks establish evidence integrity, not independent binary re-extraction.
REVIEWED_RESULT_DIGEST = "7d20cf35649c2065b5f96b6eca8b962af8c387129d78d32087b9214bfa4d5f23"
BASE_HELPER = Path(__file__).with_name("recover_macos_sklearn_publisher_20261019.py")
spec = importlib.util.spec_from_file_location("retained_macho_layout", BASE_HELPER)
assert spec and spec.loader
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def bounded(payload: bytes, offset: int, size: int, description: str) -> bytes:
    if offset < 0 or size < 0 or offset + size > len(payload):
        raise ValueError(f"Invalid {description} bounds")
    return payload[offset:offset + size]


def arm64_archive(payload: bytes) -> tuple[bytes, dict[str, Any]]:
    """Select CPU ARM64/subtype ALL uniquely; ARM64e is a separate architecture."""
    if len(payload) < 8 or payload[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("Expected 32-bit big-endian FAT architecture table")
    count = struct.unpack_from(">I", payload, 4)[0]
    if count > 32:
        raise ValueError("Excessive FAT architecture count")
    bounded(payload, 8, count * 20, "FAT architecture table")
    matches: list[tuple[bytes, dict[str, Any]]] = []
    inventory: list[dict[str, Any]] = []
    ranges: list[tuple[int, int]] = []
    for index in range(count):
        cpu, subtype, offset, size, alignment = struct.unpack_from(">IIIII", payload, 8 + index * 20)
        member = bounded(payload, offset, size, "FAT slice")
        if offset < 8 + count * 20 or alignment > 31 or offset % (1 << alignment):
            raise ValueError("Invalid FAT slice offset/alignment")
        if any(offset < end and offset + size > start for start, end in ranges):
            raise ValueError("Overlapping FAT slices")
        ranges.append((offset, offset + size))
        row = {"slice_index": index, "cpu": cpu, "subtype": subtype, "offset": offset,
               "bytes": size, "sha256": sha(member)}
        inventory.append(row)
        if cpu == 0x100000C and subtype == 0:
            matches.append((member, row))
    if len(matches) != 1:
        raise ValueError("Expected unique ARM64 subtype ALL slice")
    member, row = matches[0]
    return member, {**row, "all_slices": inventory}


def archive_members(payload: bytes) -> list[dict[str, Any]]:
    """Read regular BSD/GNU ar members without extracting or collapsing duplicates."""
    if not payload.startswith(b"!<arch>\n"):
        raise ValueError("Expected self-contained regular archive; thin archives refused")
    position, ordinal = 8, 0
    names: Counter[str] = Counter()
    rows: list[dict[str, Any]] = []
    string_table = b""
    while position < len(payload):
        header = bounded(payload, position, 60, "archive header")
        if header[58:] != b"`\n":
            raise ValueError("Invalid archive header trailer")
        try:
            size = int(header[48:58].strip())
            name = header[:16].decode("ascii").strip()
        except (ValueError, UnicodeError) as error:
            raise ValueError("Invalid archive size/name") from error
        start = position + 60
        data = bounded(payload, start, size, "archive member")
        name_size = 0
        if name.startswith("#1/"):
            name_size = int(name[3:])
            encoded = bounded(data, 0, name_size, "BSD archive name")
            name = encoded.rstrip(b"\0").decode("utf-8")
            data = data[name_size:]
        elif name == "//":
            string_table = data
        elif name.startswith("/") and name[1:].isdigit():
            offset = int(name[1:])
            if offset >= len(string_table):
                raise ValueError("GNU archive name outside string table")
            end = string_table.find(b"/\n", offset)
            if end < 0:
                raise ValueError("Unterminated GNU archive name")
            name = string_table[offset:end].decode("utf-8")
        elif name.endswith("/") and name not in {"/", "//"}:
            name = name[:-1]
        if not name or "\0" in name or "\n" in name:
            raise ValueError("Invalid archive member name")
        names[name] += 1
        rows.append({"ordinal": ordinal, "name": name, "occurrence": names[name],
                     "header_offset": position, "payload_offset": start + name_size,
                     "bytes": len(data), "sha256": sha(data), "payload": data})
        position = start + size
        if size % 2:
            if bounded(payload, position, 1, "archive alignment") != b"\n":
                raise ValueError("Invalid archive alignment byte")
            position += 1
        ordinal += 1
    return rows


def macho_details(payload: bytes) -> dict[str, Any]:
    layout: dict[str, Any] = base.macho_layout(payload)
    header = struct.unpack_from("<IiiIIIII", payload)
    if header[2] != 0 or header[3] not in {1, 6}:
        raise ValueError("Expected ARM64 subtype ALL object or dylib")
    symtabs = [row for row in layout["commands"] if row["type"] == 2]
    if len(symtabs) != 1 or symtabs[0]["size"] != 24:
        raise ValueError("Expected unique LC_SYMTAB")
    _, _, symoff, count, stroff, strsize = struct.unpack_from("<IIIIII", payload, symtabs[0]["offset"])
    if count > 1_000_000:
        raise ValueError("Excessive symbol count")
    symbols_data = bounded(payload, symoff, count * 16, "symbol table")
    strings = bounded(payload, stroff, strsize, "symbol strings")
    symbols = []
    for index in range(count):
        name_offset, kind, section, description, value = struct.unpack_from("<IBBHQ", symbols_data, index * 16)
        if name_offset >= len(strings) or (end := strings.find(b"\0", name_offset)) < 0:
            raise ValueError("Invalid symbol string")
        symbols.append({"index": index, "name": strings[name_offset:end].decode("utf-8"), "type": kind,
                        "section_index": section, "description": description, "address": value})
    sections: list[dict[str, Any]] = []
    text_base = None
    for command in layout["commands"]:
        if command["type"] != 0x19:
            continue
        values = struct.unpack_from("<II16sQQQQiiII", payload, command["offset"])
        if command["segment"] == "__TEXT":
            if text_base is not None:
                raise ValueError("Duplicate __TEXT segment")
            text_base = values[3]
        for index in range(values[9]):
            raw = struct.unpack_from("<16s16sQQIIIIIIII", payload, command["offset"] + 72 + index * 80)
            sections.append({**layout["sections"][len(sections)], "relocation_offset": raw[6],
                             "relocation_count": raw[7], "reserved1": raw[9], "reserved2": raw[10]})
    return {**layout, "file_type": header[3], "sections": sections, "symbols": symbols, "text_base": text_base}


def function_starts(payload: bytes, details: dict[str, Any]) -> list[int]:
    commands = [row for row in details["commands"] if row["type"] == 0x26]
    if len(commands) != 1 or commands[0]["size"] != 16 or details["text_base"] is None:
        raise ValueError("Expected unique bounded LC_FUNCTION_STARTS and __TEXT")
    offset, size = struct.unpack_from("<II", payload, commands[0]["offset"] + 8)
    raw = bounded(payload, offset, size, "function starts")
    starts: list[int] = []
    address, position = details["text_base"], 0
    while position < len(raw):
        delta, shift = 0, 0
        while True:
            if position >= len(raw) or shift > 63:
                raise ValueError("Unterminated or oversized function-start ULEB")
            byte = raw[position]
            position += 1
            delta |= (byte & 0x7F) << shift
            if not byte & 0x80:
                break
            shift += 7
        if delta == 0:
            if any(raw[position:]) or not starts:
                raise ValueError("Invalid function-start termination")
            return starts
        address += delta
        if address > (1 << 64) - 1 or address % 4:
            raise ValueError("Invalid function-start address")
        starts.append(address)
    raise ValueError("Function starts lack terminal zero")


def function_span(payload: bytes, name: str) -> tuple[dict[str, Any], bytes]:
    """Bound a recorded symbol span, without claiming padding/literals are code."""
    details = macho_details(payload)
    matching = [row for row in details["symbols"] if row["name"] == name and not row["type"] & 0xE0]
    if len(matching) != 1 or matching[0]["type"] & 0xE != 0xE:
        raise ValueError("Expected unique defined section symbol")
    symbol = matching[0]
    section_index = symbol["section_index"]
    if not 1 <= section_index <= len(details["sections"]):
        raise ValueError("Symbol section index invalid")
    section = details["sections"][section_index - 1]
    if (section["segment"], section["section"]) != ("__TEXT", "__text") or not section["file_backed"]:
        raise ValueError("Expected file-backed __TEXT,__text target")
    start, section_end = symbol["address"], section["address"] + section["size"]
    if start % 4 or not section["address"] <= start < section_end:
        raise ValueError("Target outside aligned text section")
    if details["file_type"] == 6:
        starts = function_starts(payload, details)
        if start not in starts:
            raise ValueError("Target missing from LC_FUNCTION_STARTS")
        subsequent = [value for value in starts if start < value < section_end]
        end = subsequent[0] if subsequent else section_end
        basis = "LC_FUNCTION_STARTS target to next start or text section end; padding/literals retained"
    else:
        others = [row for row in details["symbols"] if row["section_index"] == section_index
                  and not row["type"] & 0xE0 and row["name"] != name
                  and not (row["name"].startswith("ltmp") and row["address"] == section["address"])]
        if others or start != section["address"]:
            raise ValueError("Ambiguous object function extent")
        end = section_end
        basis = "sole named callable symbol spanning full text section; padding/literals retained"
    size = end - start
    if size <= 0 or size % 4:
        raise ValueError("Unaligned or empty function span")
    offset = section["offset"] + start - section["address"]
    raw = bounded(payload, offset, size, "function span")
    relocations = []
    relocation_data = bounded(payload, section["relocation_offset"], 8 * section["relocation_count"], "section relocations")
    for index in range(section["relocation_count"]):
        position, info = struct.unpack_from("<iI", relocation_data, index * 8)
        width = 1 << ((info >> 25) & 3)
        if position < 0 or position + width > section["size"]:
            raise ValueError("Relocation outside text section")
        at = section["address"] + position
        if not start <= at < end:
            continue
        external, symbol_index = bool(info & (1 << 27)), info & 0xFFFFFF
        if external and symbol_index >= len(details["symbols"]):
            raise ValueError("Relocation external symbol index invalid")
        relocations.append({"record_index": index, "offset_within_span": at - start, "width": width,
                            "type": info >> 28, "pc_relative": bool(info & (1 << 24)), "external": external,
                            "symbol_or_section_index": symbol_index,
                            "external_symbol": details["symbols"][symbol_index]["name"] if external else None})
    return {"symbol": name, "address": start, "end_address": end, "file_offset": offset, "size": size,
            "sha256": sha(raw), "extent_basis": basis, "section_index": section_index,
            "relocations": relocations, "file_type": details["file_type"]}, raw


def compare_spans(left: bytes, right: bytes) -> dict[str, Any]:
    """Report all raw differences; do not trim, normalize or mask instructions."""
    offsets = [index for index in range(max(len(left), len(right)))
               if left[index:index + 1] != right[index:index + 1]]
    word_offsets = sorted({index // 4 * 4 for index in offsets})
    return {"raw_equal": left == right, "left_size": len(left), "right_size": len(right),
            "left_sha256": sha(left), "right_sha256": sha(right), "different_byte_offsets": offsets,
            "different_words": [{"offset": index, "left_hex": left[index:index + 4].hex(),
                                 "right_hex": right[index:index + 4].hex()} for index in word_offsets]}


def run(input_dir: Path, output_dir: Path, requested: list[str]) -> dict[str, Any]:
    if not requested or len(set(requested)) != len(requested) or set(requested) - set(SYMBOLS):
        raise ValueError("Expected unique nonempty requested helper subset")
    payloads = {}
    for role, (filename, expected) in PINS.items():
        payload = (input_dir / filename).read_bytes()
        if sha(payload) != expected:
            raise ValueError(f"Retained {role} bytes differ from reviewed pin")
        payloads[role] = payload
    selected, architecture = arm64_archive(payloads["archive"])
    members = archive_members(selected)
    output_dir.mkdir(parents=True, exist_ok=False)
    comparisons = []
    for name in requested:
        wanted = name[3:] + ".c.o"
        candidates = [row for row in members if row["name"] == wanted]
        if len(candidates) != 1:
            raise ValueError("Expected unique archive member for requested helper")
        member = candidates[0]
        spans, records = {}, {}
        for role, payload in {"archive": member["payload"], "package": payloads["package"], "wheel": payloads["wheel"]}.items():
            record, span = function_span(payload, name)
            spans[role], records[role] = span, record
            (output_dir / f"{name[3:]}-{role}.span").write_bytes(span)
        raw_comparison = compare_spans(spans["archive"], spans["package"])
        fixup_offsets = {offset for row in records["archive"]["relocations"]
                         for offset in range(row["offset_within_span"], row["offset_within_span"] + row["width"])}
        comparisons.append({"symbol": name, "archive_member": {key: value for key, value in member.items() if key != "payload"},
                            "spans": records, "archive_vs_package": raw_comparison,
                            "package_vs_wheel": compare_spans(spans["package"], spans["wheel"]),
                            "object_relocation_observation": {
                                "recorded_fixups_in_span": len(records["archive"]["relocations"]),
                                "raw_difference_bytes_outside_recorded_fixups": len(set(raw_comparison["different_byte_offsets"]) - fixup_offsets),
                                "semantic_equivalence": "not evaluated; no masking or instruction rewriting",
                            }})
    for role, (filename, expected) in PINS.items():
        if sha((input_dir / filename).read_bytes()) != expected:
            raise ValueError(f"Observed {role} input changed during passive run")
    result = {"schema_version": 1, "issue": 1457, "scope": "passive bounded implementation-span correspondence only",
              "helper_sha256": sha(Path(__file__).read_bytes()), "parser_helper_sha256": sha(BASE_HELPER.read_bytes()),
              "inputs": {role: {"filename": filename, "sha256": expected, "bytes": len(payloads[role])}
                         for role, (filename, expected) in PINS.items()},
              "inputs_unchanged_after_read": True, "selected_architecture": architecture,
              "archive_member_inventory": [{key: value for key, value in row.items() if key != "payload"} for row in members],
              "comparisons": comparisons,
              "limits": ["Spans can contain alignment padding or literals; no trimming was performed.",
                         "Raw equality does not establish original source release, compiler or historical provider.",
                         "Different spans do not establish different source code: compilation, optimization and linking can differ.",
                         "Relocation records describe object fixups; semantic relocation comparison is not yet performed.",
                         "No binary was executed, imported, built or installed."]}
    (output_dir / "comparison.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def result_digest(result: dict[str, Any]) -> str:
    """Bind reviewed evidence independently of the producer's self-fingerprint."""
    content = {key: value for key, value in result.items() if key != "helper_sha256"}
    return sha(json.dumps(content, sort_keys=True, separators=(",", ":")).encode())


def retain_packet(raw_result: Path, packet: Path) -> None:
    """Retain only the reviewed comparison records; raw bounded spans stay local."""
    payload = raw_result.read_bytes()
    result = json.loads(payload)
    if result_digest(result) != REVIEWED_RESULT_DIGEST:
        raise ValueError("Comparison differs from reviewed result")
    if result["helper_sha256"] != sha(Path(__file__).read_bytes()) or result["parser_helper_sha256"] != sha(BASE_HELPER.read_bytes()):
        raise ValueError("Comparison helper fingerprint differs")
    packet.mkdir(parents=True, exist_ok=False)
    (packet / "comparison.json").write_bytes(payload)
    index = {"schema_version": 1, "comparison_sha256": sha(payload), "comparison_bytes": len(payload),
             "reviewed_result_digest": REVIEWED_RESULT_DIGEST, "helper_sha256": result["helper_sha256"],
             "parser_helper_sha256": result["parser_helper_sha256"],
             "scope": "reviewed comparison integrity; raw original binaries not included",
             "allowed_unindexed_file": "README.md"}
    (packet / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    verify_packet(packet)


def verify_packet(packet: Path) -> dict[str, Any]:
    """Check retained integrity without claiming to reopen source binary inputs."""
    files = {str(path.relative_to(packet)) for path in packet.rglob("*") if path.is_file()}
    if files not in ({"index.json", "comparison.json"}, {"index.json", "comparison.json", "README.md"}) or any(path.is_symlink() for path in packet.rglob("*")):
        raise ValueError("Retained packet file set differs")
    index = json.loads((packet / "index.json").read_text())
    payload = (packet / "comparison.json").read_bytes()
    result = json.loads(payload)
    if index["comparison_sha256"] != sha(payload) or index["comparison_bytes"] != len(payload):
        raise ValueError("Retained comparison bytes differ")
    if result_digest(result) != REVIEWED_RESULT_DIGEST or index["reviewed_result_digest"] != REVIEWED_RESULT_DIGEST:
        raise ValueError("Retained evidence differs from reviewed result")
    if index["helper_sha256"] != sha(Path(__file__).read_bytes()) or result["helper_sha256"] != index["helper_sha256"]:
        raise ValueError("Retained producer fingerprint differs")
    if index["parser_helper_sha256"] != sha(BASE_HELPER.read_bytes()) or result["parser_helper_sha256"] != index["parser_helper_sha256"]:
        raise ValueError("Retained parser fingerprint differs")
    return {"comparisons": len(result["comparisons"]),
            "verification_scope": "committed evidence integrity; original binaries not reopened",
            "comparison_sha256": sha(payload), "reviewed_result_digest": REVIEWED_RESULT_DIGEST}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--symbol", choices=SYMBOLS, action="append")
    parser.add_argument("--digest-result", type=Path)
    parser.add_argument("--retain-result", type=Path)
    parser.add_argument("--verify-packet", type=Path)
    args = parser.parse_args()
    if args.digest_result:
        print(result_digest(json.loads(args.digest_result.read_text())))
        return
    if args.verify_packet:
        print(json.dumps(verify_packet(args.verify_packet), sort_keys=True))
        return
    if args.retain_result:
        if not args.output_dir:
            parser.error("--retain-result requires --output-dir")
        retain_packet(args.retain_result, args.output_dir)
        return
    if not args.input_dir or not args.output_dir:
        parser.error("comparison requires --input-dir and --output-dir")
    result = run(args.input_dir, args.output_dir, args.symbol or list(SYMBOLS))
    print(json.dumps({"comparisons": len(result["comparisons"]), "inputs_unchanged": result["inputs_unchanged_after_read"]}))


if __name__ == "__main__":
    main()
