"""Protect passive source/archive evidence for #1457 and comment boundaries #1475."""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import struct
import tarfile
from typing import Any

import pytest

from tests.test_agentic_run_registers_724 import _pinned_shas


SPEC = importlib.util.spec_from_file_location(
    "flang_sources", Path(__file__).parents[1] / "scripts/adhoc/inspect_flang_runtime_sources_20261019.py"
)
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def tar_bytes(rows: list[tuple[str, bytes | str]]) -> bytes:
    """Create real regular members or symlink fixtures."""
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as handle:
        for name, payload in rows:
            member = tarfile.TarInfo(name)
            if isinstance(payload, str):
                member.type = tarfile.SYMTYPE
                member.linkname = payload
                handle.addfile(member)
            else:
                member.size = len(payload)
                handle.addfile(member, io.BytesIO(payload))
    return output.getvalue()


def ar_bytes(rows: list[tuple[str, bytes]]) -> bytes:
    """BSD archive fixture preserves duplicate extended member names."""
    output = bytearray(b"!<arch>\n")
    for name, payload in rows:
        encoded = name.encode()
        body = encoded + payload
        header = f"#1/{len(encoded):<13}0           0     0     100644  {len(body):<10}`\n".encode()
        assert len(header) == 60
        output.extend(header + body + (b"\n" if len(body) % 2 else b""))
    return bytes(output)


def object_bytes(marker: bytes = b"payload") -> bytes:
    return struct.pack("<IiiIIIII", 0xFEEDFACF, 0x100000C, 0, 1, 0, 0, 0, 0) + marker


def test_source_pin_checked_before_any_selection_or_write(tmp_path: Path) -> None:
    archive = tmp_path / "source.tar.gz"
    archive.write_bytes(tar_bytes([("root/flang-rt/LICENSE.TXT", b"grant")]))
    with pytest.raises(ValueError, match="pin"):
        audit.select_sources(archive, "0" * 64, "root", ["flang-rt/"], [])


def test_source_selection_exact_safe_and_nonempty(tmp_path: Path) -> None:
    archive = tmp_path / "source.tar.gz"
    raw = tar_bytes([("root/flang-rt/runtime.cpp", b"// grant\r\nint x;"), ("root/unselected", b"other")])
    archive.write_bytes(raw)
    selected = audit.select_sources(archive, audit.sha(raw), "root", ["flang-rt/"], [])
    assert selected == {"flang-rt/runtime.cpp": b"// grant\r\nint x;"}
    cases: list[list[tuple[str, bytes | str]]] = [
        [("root/flang-rt/a", b"one"), ("root/flang-rt/a", b"two")],
        [("root/flang-rt/a", "../../outside")],
        [("root/flang-rt/../outside", b"payload")],
    ]
    for rows in cases:
        archive.write_bytes(tar_bytes(rows))
        with pytest.raises(ValueError, match="duplicate|regular|unsafe"):
            audit.select_sources(archive, audit.sha(archive.read_bytes()), "root", ["flang-rt/"], [])
    with pytest.raises(ValueError, match="missing|empty"):
        audit.select_sources(archive, audit.sha(archive.read_bytes()), "root", ["absent/"], [])


def test_source_selection_bounds_each_and_total_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archive = tmp_path / "source.tar.gz"
    raw = tar_bytes([("root/scoped/first", b"12345"), ("root/scoped/second", b"67890")])
    archive.write_bytes(raw)
    monkeypatch.setattr(audit, "MAX_MEMBER", 4)
    with pytest.raises(ValueError, match="bound"):
        audit.select_sources(archive, audit.sha(raw), "root", ["scoped/"], [])
    monkeypatch.setattr(audit, "MAX_MEMBER", 8)
    monkeypatch.setattr(audit, "MAX_TOTAL", 8)
    with pytest.raises(ValueError, match="bound"):
        audit.select_sources(archive, audit.sha(raw), "root", ["scoped/"], [])


def test_regular_archive_preserves_ordinal_duplicate_names_and_exact_payloads() -> None:
    first, second = object_bytes(b"one"), object_bytes(b"two")
    raw = ar_bytes([("__.SYMDEF SORTED", b"symbol table"), ("same.cpp.o", first), ("same.cpp.o", second)])
    rows = audit.ar_inventory(raw)
    objects = [row for row in rows if row["kind"] == "arm64-relocatable-object"]
    assert [row["name"] for row in objects] == ["same.cpp.o", "same.cpp.o"]
    assert [row["ordinal"] for row in objects] == [1, 2]
    assert [row["occurrence"] for row in objects] == [1, 2]
    assert [row["sha256"] for row in objects] == [audit.sha(first), audit.sha(second)]
    assert rows[0]["kind"] == "symbol-table"
    assert not any(row.get("linked_into_scipy") for row in rows)


@pytest.mark.parametrize("raw", [b"!<thin>\n", b"!<arch>\n", ar_bytes([("x.o", object_bytes())])[:-1]])
def test_archive_refuses_thin_empty_and_truncated(raw: bytes) -> None:
    with pytest.raises(ValueError):
        audit.ar_inventory(raw)


def test_header_records_preserve_literal_comments_without_project_license_inference() -> None:
    body = b'// file\n// SPDX-License-Identifier: BSD-3-Clause\n// Copyright (c) example\n\nconst char* x = "GPL string";\n'
    record, excerpts = audit.source_record("scope/file.cpp", body)
    assert record["sha256"] == audit.sha(body)
    assert record["leading_comment"]["sha256"] == audit.sha(body.split(b"\n\n")[0] + b"\n")
    assert list(excerpts.values()) == [body.split(b"\n\n")[0] + b"\n"]
    assert record["grant_assignment"] == "literal source evidence; no project-wide grant inferred"
    assert "license_expression" not in record
    directive, blocks = audit.source_record("scope/header.h", b'#define NOTICE "SPDX-License-Identifier: MIT"\n')
    assert directive["leading_comment"] is None
    assert blocks == {}


def test_source_object_association_keeps_ambiguous_paths_and_nonmatching_objects() -> None:
    objects: list[dict[str, Any]] = [{"name": "same.cpp.o", "kind": "arm64-relocatable-object"},
                                    {"name": "missing.cpp.o", "kind": "arm64-relocatable-object"}]
    result = audit.source_candidates(objects, ["a/same.cpp", "b/same.cpp", "x/other.cpp"])
    assert result[0]["source_name_candidates"] == ["a/same.cpp", "b/same.cpp"]
    assert result[1]["source_name_candidates"] == []
    assert all(row["association"] == "filename correlation only; historical compilation unverified" for row in result)


def test_new_destination_refuses_existing_and_symlink(tmp_path: Path) -> None:
    existing = tmp_path / "exists"
    existing.mkdir()
    with pytest.raises(FileExistsError):
        audit.new_destination(existing)
    link = tmp_path / "link"
    link.symlink_to(existing)
    with pytest.raises(ValueError, match="symlink"):
        audit.new_destination(link / "child")


def test_fortran_notice_and_cmake_declarations_remain_literal_not_configured() -> None:
    notice = b"! runtime module\n! SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception\n"
    record, excerpts = audit.source_record("module.f90", notice + b"module example\n")
    assert record["leading_comment"]["sha256"] == audit.sha(notice)
    assert list(excerpts.values()) == [notice]
    cmake = b"""set(supported_sources
      ${FLANG_SOURCE_DIR}/lib/Decimal/binary-to-decimal.cpp
      same.cpp
    )
    set(host_sources same.cpp host.cpp)
    set(gpu_sources same.cpp gpu.cpp)
    """
    sets = audit.cmake_source_sets(cmake)
    assert sets["supported_sources"]["paths"] == ["flang/lib/Decimal/binary-to-decimal.cpp", "flang-rt/lib/runtime/same.cpp"]
    assert sets["host_sources"]["paths"] == ["flang-rt/lib/runtime/same.cpp", "flang-rt/lib/runtime/host.cpp"]
    assert all(row["status"] == "literal source-list declaration; configured selection unverified" for row in sets.values())
    with pytest.raises(ValueError, match="duplicate|ambiguous"):
        audit.cmake_source_sets(cmake + b"set(host_sources changed.cpp)")
    with pytest.raises(ValueError, match="unsupported"):
        audit.cmake_source_sets(cmake.replace(b"host.cpp", b"${UNKNOWN}"))


def test_incorporation_record_is_not_classified_as_an_agent_run_register() -> None:
    """#1479: audit source attribution must not declare an unrelated agent call log."""
    receipt = Path(__file__).parents[1] / "provenance/license_audit/20261019/flang-runtime-sources/receipt.json"
    assert _pinned_shas(receipt) == {}


def test_committed_packet_preserves_reviewed_receipt_and_every_retained_material() -> None:
    """Offline integrity uses a reviewed receipt pin, not a replacement's own claim."""
    root = Path(__file__).parents[1]
    packet = root / "provenance/license_audit/20261019/flang-runtime-sources"
    receipt_bytes = (packet / "receipt.json").read_bytes()
    assert audit.sha(receipt_bytes) == "60ef6eeacd01340a563175cfec55ddc3732d5fe975ee242437e9b42e8795fa4c"
    receipt = json.loads(receipt_bytes)
    assert receipt["inputs_before"] == receipt["inputs_after"]
    assert receipt["source"]["sha256"] == audit.SOURCE_SHA
    assert receipt["bottle"]["sha256"] == audit.BOTTLE_SHA
    assert audit.file_sha(root / audit.LEDGER) == receipt["incorporation_record"]["sha256"] == audit.LEDGER_SHA
    assert audit.file_sha(root / receipt["producer"]["path"]) == receipt["producer"]["sha256"]
    observed = {str(path.relative_to(packet)) for path in packet.rglob("*") if path.is_file()}
    assert observed - {"receipt.json", "README.md"} == set(receipt["materials"])
    for name, binding in receipt["materials"].items():
        audit.relative(name)
        path = packet / name
        audit.safe_path(path)
        raw = path.read_bytes()
        assert {"sha256": audit.sha(raw), "bytes": len(raw)} == binding
    assert receipt["counts"]["archive_arm64_objects"] == 88
    assert receipt["counts"]["archive_entries"] == 89
    sources = json.loads((packet / "source-inventory.json").read_bytes())
    assert all(row["source_role"] == "correlated compiler-helper candidate; historical contribution unverified"
               for row in sources if row["path"] in audit.COMPILER_RT_CANDIDATES)
    assert all(row["source_role"] == "conditional quadmath source; configured inclusion unverified"
               for row in sources if row["path"].startswith("flang-rt/lib/quadmath/"))
