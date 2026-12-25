"""Passive ARM64 helper-span parsing and comparison regressions for issue #1457."""

import importlib.util
import json
from pathlib import Path
import shutil
import struct
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adhoc/compare_flang_helper_functions_20261019.py"
spec = importlib.util.spec_from_file_location("flang_helper_correspondence", SCRIPT)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audit
spec.loader.exec_module(audit)


def archive(entries: list[tuple[str, bytes]]) -> bytes:
    result = b"!<arch>\n"
    for name, payload in entries:
        encoded = name.encode()
        member = encoded + payload
        header = f"{'#1/' + str(len(encoded)):<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(member):<10}`\n".encode()
        result += header + member + (b"\n" if len(member) % 2 else b"")
    return result


def fat(slices: list[tuple[int, int, bytes]]) -> bytes:
    offset = 8 + 20 * len(slices)
    headers, bodies = b"", b""
    for cpu, subtype, payload in slices:
        headers += struct.pack(">IIIII", cpu, subtype, offset, len(payload), 0)
        bodies += payload
        offset += len(payload)
    return struct.pack(">II", 0xCAFEBABE, len(slices)) + headers + bodies


def macho(code: bytes, *, dylib: bool = False, duplicate: bool = False,
          extra_symbol: bool = False, starts: bytes = b"\x80\x20\x08\0",
          reloc: bool = False) -> bytes:
    """Small actual Mach-O file: two 4-byte instructions per bounded function."""
    commands_size = 152 + 24 + (16 if dylib else 0)
    text_offset = 32 + commands_size
    address = 0x1000 if dylib else 0
    names = ["___divdc3"] + (["___divdc3"] if duplicate else []) + (["_other"] if extra_symbol else [])
    if reloc:
        names.append("_callee")
    strings = b"\0"
    records = b""
    for index, name in enumerate(names):
        external = name == "_callee"
        records += struct.pack("<IBBHQ", len(strings), 1 if external else 0xF, 0 if external else 1,
                               0, 0 if external else address + (4 if name == "_other" else 0))
        strings += name.encode() + b"\0"
    reloc_data = struct.pack("<II", 0, (len(names) - 1) | (1 << 24) | (2 << 25) | (1 << 27) | (2 << 28)) if reloc else b""
    reloc_offset = text_offset + len(code)
    symoff = reloc_offset + len(reloc_data)
    stroff = symoff + len(records)
    funcoff = stroff + len(strings)
    segment = struct.pack("<II16sQQQQiiII", 0x19, 152, b"__TEXT", 0, address + len(code), 0,
                          text_offset + len(code), 7, 5, 1, 0)
    section = struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT", address, len(code), text_offset,
                          2, reloc_offset if reloc else 0, 1 if reloc else 0, 0x80000400, 0, 0, 0)
    symtab = struct.pack("<IIIIII", 2, 24, symoff, len(names), stroff, len(strings))
    functions = struct.pack("<IIII", 0x26, 16, funcoff, len(starts)) if dylib else b""
    header = struct.pack("<IiiIIIII", 0xFEEDFACF, 0x100000C, 0, 6 if dylib else 1,
                         3 if dylib else 2, commands_size, 0, 0)
    return header + segment + section + symtab + functions + code + reloc_data + records + strings + (starts if dylib else b"")


def test_fat_selects_arm64_all_and_preserves_duplicate_member_ordinals():
    ordinary = archive([("same.o", b"first"), ("same.o", b"second")])
    raw = fat([(0x100000C, 2, b"arm64e"), (0x100000C, 0, ordinary)])
    selected, descriptor = audit.arm64_archive(raw)
    assert selected == ordinary
    assert descriptor["slice_index"] == 1
    rows = audit.archive_members(selected)
    assert [(row["name"], row["occurrence"], row["ordinal"]) for row in rows] == [("same.o", 1, 0), ("same.o", 2, 1)]
    assert rows[0]["payload"] != rows[1]["payload"]


@pytest.mark.parametrize("slices", [[], [(0x100000C, 2, b"a")], [(0x100000C, 0, b"a"), (0x100000C, 0, b"b")]])
def test_fat_refuses_missing_or_ambiguous_arm64(slices):
    with pytest.raises(ValueError, match="unique ARM64"):
        audit.arm64_archive(fat(slices))


def test_archive_refuses_truncated_or_external_members():
    with pytest.raises(ValueError):
        audit.archive_members(archive([("one.o", b"data")])[:-1])
    with pytest.raises(ValueError):
        audit.archive_members(b"!<thin>\n")


def test_object_span_preserves_all_section_bytes_including_padding():
    code = b"\x1f\x20\x03\xd5\xc0\x03\x5f\xd6" + b"\0" * 4
    row, span = audit.function_span(macho(code), "___divdc3")
    assert span == code
    assert row["size"] == 12
    assert "section" in row["extent_basis"]


@pytest.mark.parametrize("kwargs", [{"duplicate": True}, {"extra_symbol": True}])
def test_object_refuses_ambiguous_function_extent(kwargs):
    with pytest.raises(ValueError):
        audit.function_span(macho(b"\0" * 12, **kwargs), "___divdc3")


def test_dylib_function_starts_bounds_span_before_next_function():
    code = b"abcdefgh" + b"next"
    row, span = audit.function_span(macho(code, dylib=True), "___divdc3")
    assert span == b"abcdefgh"
    assert row["size"] == 8
    assert "LC_FUNCTION_STARTS" in row["extent_basis"]


def test_dylib_refuses_missing_start_and_unterminated_uleb():
    for starts in (b"\x84\x20\0", b"\x80"):
        with pytest.raises(ValueError):
            audit.function_span(macho(b"\0" * 12, dylib=True, starts=starts), "___divdc3")


def test_differences_are_preserved_not_masked_or_trimmed():
    row = audit.compare_spans(b"abcd\0\0\0\0", b"abce")
    assert not row["raw_equal"]
    assert row["different_byte_offsets"] == [3, 4, 5, 6, 7]
    assert row["left_size"] == 8 and row["right_size"] == 4


def test_relocation_records_are_bound_to_actual_external_symbol():
    row, _ = audit.function_span(macho(b"\0\0\0\x94\xc0\x03\x5f\xd6", reloc=True), "___divdc3")
    assert row["relocations"][0]["external_symbol"] == "_callee"
    assert row["relocations"][0]["type"] == 2
    assert row["relocations"][0]["offset_within_span"] == 0


def test_bad_pinned_input_refuses_before_output_directory(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / audit.PINS["archive"][0]).write_bytes(b"wrong archive")
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="reviewed pin"):
        audit.run(inputs, output, ["___divdc3"])
    assert not output.exists()


def test_overlapping_fat_slices_refused():
    raw = bytearray(fat([(0x100000C, 0, b"abcd"), (0x100000C, 2, b"efgh")]))
    struct.pack_into(">I", raw, 8 + 20 + 8, 48)
    with pytest.raises(ValueError, match="Overlapping"):
        audit.arm64_archive(bytes(raw))


def test_reviewed_packet_contract_and_self_consistent_mutation(tmp_path):
    packet = SCRIPT.parents[2] / "provenance/license_audit/20261019/flang-helper-correspondence"
    verified = audit.verify_packet(packet)
    assert verified["comparisons"] == 2
    assert verified["verification_scope"] == "committed evidence integrity; original binaries not reopened"
    copied = tmp_path / "packet"
    shutil.copytree(packet, copied)
    result = json.loads((copied / "comparison.json").read_text())
    result["comparisons"][0]["archive_vs_package"]["raw_equal"] = True
    altered = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    (copied / "comparison.json").write_bytes(altered)
    index = json.loads((copied / "index.json").read_text())
    index["comparison_sha256"] = audit.sha(altered)
    index["comparison_bytes"] = len(altered)
    (copied / "index.json").write_text(json.dumps(index))
    with pytest.raises(ValueError, match="reviewed result"):
        audit.verify_packet(copied)


def test_packet_missing_or_unlisted_file_refused(tmp_path):
    packet = SCRIPT.parents[2] / "provenance/license_audit/20261019/flang-helper-correspondence"
    copied = tmp_path / "packet"
    shutil.copytree(packet, copied)
    (copied / "unlisted.txt").write_text("extra")
    with pytest.raises(ValueError, match="file set"):
        audit.verify_packet(copied)
    (copied / "unlisted.txt").unlink()
    (copied / "comparison.json").unlink()
    with pytest.raises(ValueError, match="file set"):
        audit.verify_packet(copied)
