"""Protect passive Flang package/runtime evidence bindings for #1457."""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import struct
import tarfile
from typing import Any
import zipfile

import pytest


SPEC = importlib.util.spec_from_file_location(
    "flang_lineage", Path(__file__).parents[1] / "scripts/adhoc/recover_flang_package_lineage_20261019.py"
)
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def archive_bytes(rows: list[tuple[str, bytes | str]]) -> bytes:
    """Build small real archives, with string bodies representing symlinks."""
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        for name, body in rows:
            member = tarfile.TarInfo(name)
            if isinstance(body, str):
                member.type = tarfile.SYMTYPE
                member.linkname = body
                archive.addfile(member)
            else:
                member.size = len(body)
                archive.addfile(member, io.BytesIO(body))
    return stream.getvalue()


def macho(body: bytes = b"instruction bytes", name: bytes = b"old-runtime") -> bytes:
    """Make one ARM64 section and a separate install-name command."""
    offset = 256
    segment = struct.pack("<II16sQQQQiiII", 0x19, 152, b"__TEXT", 0, 4096, 0, offset + len(body), 7, 5, 1, 0)
    section = struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT", offset, len(body), offset, 2, 0, 0, 0x80000400, 0, 0, 0)
    command = struct.pack("<IIIIII", 0xD, 56, 24, 0, 1, 1) + name.ljust(32, b"\0")
    header = struct.pack("<IiiIIIII", 0xFEEDFACF, 0x100000C, 0, 6, 2, len(segment + section + command), 0, 0)
    return (header + segment + section + command).ljust(offset, b"\0") + body


def test_selected_member_reads_exact_bytes_and_refuses_ambiguous_or_linked_member(tmp_path: Path) -> None:
    path = tmp_path / "source.tar.gz"
    path.write_bytes(archive_bytes([("safe/LICENSE", b"complete grant\r\n")]))
    assert audit.read_selected(path, "tar", "safe/LICENSE") == b"complete grant\r\n"
    cases: list[list[tuple[str, bytes | str]]] = [
        [("safe/LICENSE", b"first"), ("safe/LICENSE", b"second")],
        [("safe/LICENSE", "../../outside")],
    ]
    for rows in cases:
        path.write_bytes(archive_bytes(rows))
        with pytest.raises(ValueError, match="member"):
            audit.read_selected(path, "tar", "safe/LICENSE")
    path.write_bytes(archive_bytes([("../outside", b"unsafe")]))
    with pytest.raises(ValueError, match="relative|unsafe"):
        audit.read_selected(path, "tar", "../outside")


def test_selected_zip_member_refuses_duplicate_and_missing_member(tmp_path: Path) -> None:
    path = tmp_path / "wheel.whl"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("runtime", b"payload")
    assert audit.read_selected(path, "zip", "runtime") == b"payload"
    with pytest.raises(ValueError, match="member"):
        audit.read_selected(path, "zip", "absent")
    with pytest.warns(UserWarning, match="Duplicate name"), zipfile.ZipFile(path, "a") as archive:
        archive.writestr("runtime", b"different")
    with pytest.raises(ValueError, match="member"):
        audit.read_selected(path, "zip", "runtime")


def test_formula_keeps_exact_source_pin_as_declaration() -> None:
    body = f'  stable do\n    url "{audit.SOURCE_URL}"\n    sha256 "{audit.SOURCE_SHA}"\n  end\n'.encode()
    result = audit.source_declaration(body)
    assert result["sha256"] == audit.SOURCE_SHA
    assert result["status"] == "formula declaration; historical source consumption unverified"
    with pytest.raises(ValueError, match="source"):
        audit.source_declaration(body.replace(audit.SOURCE_SHA.encode(), b"0" * 64))
    with pytest.raises(ValueError, match="source"):
        audit.source_declaration(body + body)


def test_macho_comparison_preserves_changed_code_and_separate_metadata() -> None:
    before = macho()
    relocated = macho(name=b"new-runtime")
    result = audit.compare_runtime(before, relocated)
    assert result["all_file_backed_sections_identical"] is True
    assert result["whole_files_identical"] is False
    assert result["bytes_differing_outside_load_commands_and_signature_ranges"] == 0
    changed = audit.compare_runtime(before, macho(body=b"different payload"))
    assert changed["all_file_backed_sections_identical"] is False
    assert changed["bytes_differing_outside_load_commands_and_signature_ranges"] > 0
    with pytest.raises(ValueError, match="section"):
        audit.compare_runtime(before[:-1], relocated)


def test_macho_comparison_refuses_vacuous_sections_and_metadata_overlap() -> None:
    payload = bytearray(macho())
    # A zerofill section alone cannot establish any code-byte comparison.
    struct.pack_into("<I", payload, 32 + 72 + 64, 1)
    with pytest.raises(ValueError, match="file-backed"):
        audit.compare_runtime(bytes(payload), bytes(payload))
    payload = bytearray(macho())
    struct.pack_into("<I", payload, 32 + 72 + 48, 40)
    with pytest.raises(ValueError, match="overlap"):
        audit.compare_runtime(bytes(payload), bytes(payload))


def fixture_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    """Bind synthetic artifacts independently of authored receipt metadata."""
    repo = tmp_path / "repo"
    ledger = repo / audit.LEDGER
    ledger.parent.mkdir(parents=True)
    notice = b"all upstream notice terms\r\n"
    formula = f'  stable do\n    url "{audit.SOURCE_URL}"\n    sha256 "{audit.SOURCE_SHA}"\n  end\n'.encode()
    before, after = macho(), macho(name=b"new-runtime")
    bottle = tmp_path / "bottle.tar.gz"
    bottle.write_bytes(archive_bytes([
        (audit.PACKAGE_NOTICE, notice), (audit.FORMULA, formula),
        (audit.PACKAGE_RUNTIME, before), (audit.PACKAGE_STATIC, b"!<arch>\nfixture"),
    ]))
    wheel = tmp_path / audit.WHEEL
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(audit.WHEEL_RUNTIME, after)
        archive.writestr(audit.WHEEL_NOTICE, notice)
    row: dict[str, Any] = {
        "compiler_runtime_components": [{
            "member": audit.WHEEL_RUNTIME, "sha256": audit.sha(after),
            "notice": {"member": audit.WHEEL_NOTICE, "sha256": audit.sha(notice)},
            "compiler_acquisition_receipt": {"sha256": audit.sha(bottle.read_bytes()), "url": audit.BOTTLE_URL},
        }],
        "historical_build_provenance": {"scipy-wheel-provenance.json": {"sha256": audit.sha(wheel.read_bytes())}},
    }
    ledger.write_text(json.dumps(row))
    for key, payload in [("BOTTLE_SHA", bottle.read_bytes()), ("WHEEL_SHA", wheel.read_bytes()),
                         ("LEDGER_SHA", ledger.read_bytes()), ("RUNTIME_SHA", after), ("NOTICE_SHA", notice)]:
        monkeypatch.setattr(audit, key, audit.sha(payload))
    return repo, bottle, wheel


def test_canary_and_full_path_preserve_inputs_and_portable_packet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, bottle, wheel = fixture_inputs(tmp_path, monkeypatch)
    before = {path: path.read_bytes() for path in (bottle, wheel, repo / audit.LEDGER)}
    canary = audit.inspect(repo, bottle, wheel, tmp_path / "canary", None, canary=True)
    assert len(canary["package_members"]) == 1
    assert canary["runtime_comparison"] is None
    packet = tmp_path / "packet"
    result = audit.inspect(repo, bottle, wheel, tmp_path / "full", packet)
    assert len(result["package_members"]) == 4
    assert result["notice_byte_identical"] is True
    assert result["source_declaration"]["sha256"] == audit.SOURCE_SHA
    assert result["candidate_executed"] is False
    assert result["historical_build_inputs_complete"] is False
    assert result["all_inputs_unchanged"] is True
    assert (packet / "receipt.json").read_bytes() == (tmp_path / "full/receipt.json").read_bytes()
    assert (packet / "LICENSE.TXT").read_bytes() == b"all upstream notice terms\r\n"
    assert not list(packet.rglob("*.dylib")) and not list(packet.rglob("*.a"))
    assert {path: path.read_bytes() for path in before} == before


def test_changed_bottle_refuses_before_output_even_if_ledger_is_replaced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, bottle, wheel = fixture_inputs(tmp_path, monkeypatch)
    bottle.write_bytes(archive_bytes([(audit.PACKAGE_NOTICE, b"replaced grant")]))
    ledger = repo / audit.LEDGER
    record = json.loads(ledger.read_bytes())
    record["compiler_runtime_components"][0]["compiler_acquisition_receipt"]["sha256"] = audit.sha(bottle.read_bytes())
    ledger.write_text(json.dumps(record))
    monkeypatch.setattr(audit, "LEDGER_SHA", audit.sha(ledger.read_bytes()))
    with pytest.raises(ValueError, match="hash|pin"):
        audit.inspect(repo, bottle, wheel, tmp_path / "refused", None)
    assert not (tmp_path / "refused").exists()


def test_changed_wheel_and_ledger_refuse_before_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, bottle, wheel = fixture_inputs(tmp_path, monkeypatch)
    wheel.write_bytes(wheel.read_bytes() + b"unexpected trailing bytes")
    with pytest.raises(ValueError, match="hash|pin"):
        audit.inspect(repo, bottle, wheel, tmp_path / "refused", None)
    assert not (tmp_path / "refused").exists()


def test_existing_and_symlink_output_refused_without_replacing_anything(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, bottle, wheel = fixture_inputs(tmp_path, monkeypatch)
    existing = tmp_path / "existing"
    existing.mkdir()
    (existing / "keep").write_text("keep")
    with pytest.raises(FileExistsError):
        audit.inspect(repo, bottle, wheel, existing, None)
    linked = tmp_path / "linked"
    linked.symlink_to(existing, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        audit.inspect(repo, bottle, wheel, linked / "new", None)
    assert list(existing.iterdir()) == [existing / "keep"]


def test_packet_verification_rejects_rewritten_receipt_and_changed_notice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, bottle, wheel = fixture_inputs(tmp_path, monkeypatch)
    packet = tmp_path / "packet"
    audit.inspect(repo, bottle, wheel, tmp_path / "raw", packet)
    pin = audit.sha((packet / "receipt.json").read_bytes())
    result = audit.verify_packet(packet, pin)
    assert result["original_archives_reopened"] is False
    assert result["historical_build_inputs_complete"] is False
    receipt = (packet / "receipt.json").read_bytes()
    record = json.loads(receipt)
    record["legal_clearance"] = True
    (packet / "receipt.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="reviewed receipt"):
        audit.verify_packet(packet, pin)
    (packet / "receipt.json").write_bytes(receipt)
    (packet / "LICENSE.TXT").write_text("substitute")
    with pytest.raises(ValueError, match="material"):
        audit.verify_packet(packet, pin)


def test_packet_verification_refuses_unlisted_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, bottle, wheel = fixture_inputs(tmp_path, monkeypatch)
    packet = tmp_path / "packet"
    audit.inspect(repo, bottle, wheel, tmp_path / "raw", packet)
    pin = audit.sha((packet / "receipt.json").read_bytes())
    (packet / "runtime.dylib").write_bytes(b"not part of the portable packet")
    with pytest.raises(ValueError, match="payload"):
        audit.verify_packet(packet, pin)


def test_compiler_records_bind_members_but_never_promote_host_to_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "host.tar.gz"
    formula, notice = b"literal formula", b"full host notice"
    path.write_bytes(archive_bytes([("host/.brew/host.rb", formula), ("host/LICENSE", notice)]))
    expected = {"host": {"version": "1", "sha256": audit.sha(path.read_bytes()),
                         "formula": "host/.brew/host.rb", "formula_sha256": audit.sha(formula),
                         "notice": "host/LICENSE", "notice_sha256": audit.sha(notice)}}
    monkeypatch.setattr(audit, "COMPILER_PACKAGES", expected)
    rows = [{"name": "host", "version": "1", "sha256": audit.sha(path.read_bytes()), "url": "recorded"}]
    records, materials = audit.compiler_records({"host": path}, rows)
    assert records[0]["role"] == "compiler-dependency acquisition evidence; target incorporation unverified"
    assert records[0]["selected_scipy_c_cxx_compiler"] is False
    assert materials["compiler-dependencies/host/NOTICE.txt"] == notice
    path.write_bytes(archive_bytes([("host/.brew/host.rb", formula), ("host/LICENSE", b"different")]))
    rows[0]["sha256"] = audit.sha(path.read_bytes())
    with pytest.raises(ValueError, match="pin"):
        audit.compiler_records({"host": path}, rows)


def test_compiler_records_refuse_incomplete_scope_and_conflicting_acquisition(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audit, "COMPILER_PACKAGES", {"llvm": {}, "z3": {}})
    with pytest.raises(ValueError, match="scope"):
        audit.compiler_records({"llvm": tmp_path / "unopened"}, [])


def test_committed_packet_keeps_reviewed_bytes_and_old_ledger_binding() -> None:
    root = Path(__file__).parents[1]
    packet = root / "provenance/license_audit/20261019/flang-package-lineage"
    pin = "6065973d8ec6ee72a412619cd0bbb13f5c13792f0e45f8d29ac2309377e41f48"
    audit.verify_packet(packet, pin)
    receipt = json.loads((packet / "receipt.json").read_bytes())
    assert audit.sha((root / audit.LEDGER).read_bytes()) == receipt["source_record"]["sha256"] == audit.LEDGER_SHA
    assert receipt["input_hashes_before"] == receipt["input_hashes_after"]
    assert {item["name"] for item in receipt["compiler_dependencies"]} == {"llvm", "z3"}
    assert all(item["selected_scipy_c_cxx_compiler"] is False for item in receipt["compiler_dependencies"])
