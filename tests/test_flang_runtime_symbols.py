"""Bound passive Flang symbol observations without inferring source selection."""

import hashlib
import json
from pathlib import Path
import shutil

import pytest

from scripts.adhoc.inspect_flang_runtime_symbols_20261019 import (
    bind_input,
    parse_dependencies,
    parse_symbols,
    selected_symbols,
    verify_packet,
)

PACKET = Path(__file__).resolve().parents[1] / "provenance/license_audit/20261019/flang-runtime-symbols"
RECEIPT_SHA = "3f62633b5f8e0f76ea70c01460b69f5a51d61ac3736f293037662230e495d7f2"


def test_symbol_parser_preserves_definition_import_and_archive_member_roles() -> None:
    raw = (
        "complex-powi.cpp.o:\n"
        "                 (undefined) external ___divdc3\n"
        "                 (undefined) external ___muldc3 (from libSystem)\n"
        "\ndivdc3.c.o:\n"
        "0000000000000000 (__TEXT,__text) non-external (was a private external) ___divdc3\n"
    )
    records = parse_symbols(raw, archive=True)
    assert [(row["symbol"], row["defined"], row["member"]) for row in records] == [
        ("___divdc3", False, "complex-powi.cpp.o"),
        ("___muldc3", False, "complex-powi.cpp.o"),
        ("___divdc3", True, "divdc3.c.o"),
    ]
    assert records[1]["provider"] == "libSystem"
    assert records[2]["line"] == 6
    assert records[2]["address_hex"] == "0000000000000000"
    assert len(selected_symbols(records, ("___divdc3",))["___divdc3"]) == 2


@pytest.mark.parametrize("text,archive", [
    ("", False), ("unexpected diagnostic\n", False),
    ("file.o:\n", True),
    ("file.o:\n0000000000000000 (__TEXT,__text) external _x\n", False),
    ("                 (undefined) external _x\n", True),
    ("0000000000000000 (undefined) external _x\n", False),
    ("                 (__TEXT,__text) external _x\n", False),
])
def test_symbol_parser_refuses_empty_or_ambiguous_scope(text: str, archive: bool) -> None:
    with pytest.raises(ValueError):
        parse_symbols(text, archive=archive)


def test_absent_symbol_is_an_observation_not_an_exclusion_claim() -> None:
    records = parse_symbols("0000000000000000 (__TEXT,__text) external _x\n")
    assert selected_symbols(records, ("___divdc3",)) == {"___divdc3": []}


def test_universal_archive_heading_retains_member_not_archive_path() -> None:
    records = parse_symbols(
        "selected/llvm-compiler-builtins.a(divdc3.c.o):\n"
        "0000000000000000 (__TEXT,__text) private external ___divdc3\n",
        archive=True,
    )
    assert records[0]["member"] == "divdc3.c.o"
    assert records[0]["defined"] is True


def test_otool_identity_line_is_not_a_dependency() -> None:
    raw = (
        "/owned/runtime.dylib:\n"
        "\t/own/runtime.dylib (compatibility version 0.0.0, current version 0.0.0)\n"
        "\t/usr/lib/libSystem.B.dylib (compatibility version 1.0.0, current version 1356.0.0)\n"
    )
    parsed = parse_dependencies(raw)
    assert parsed["install_name"] == "/own/runtime.dylib"
    assert [row["name"] for row in parsed["dependencies"]] == ["/usr/lib/libSystem.B.dylib"]
    with pytest.raises(ValueError):
        parse_dependencies("runtime.dylib:\n")


def test_input_identity_refuses_changed_bytes_and_symlink(tmp_path: Path) -> None:
    path = tmp_path / "runtime"
    path.write_bytes(b"exact passive bytes")
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    assert bind_input(path, expected)["sha256"] == expected
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="identity"):
        bind_input(path, expected)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(ValueError, match="symlink"):
        bind_input(link, hashlib.sha256(path.read_bytes()).hexdigest())


def test_committed_packet_replays_complete_native_streams_without_original_binaries() -> None:
    result = verify_packet(PACKET, RECEIPT_SHA)
    assert result["source_incorporation_complete"] is False
    record = json.loads((PACKET / "receipt.json").read_bytes())
    assert set(record["observations"]) == {"package-runtime", "wheel-runtime", "package-static", "llvm-compiler-builtins"}
    assert record["package_and_wheel_nm_outputs_identical"] is True
    for name in ("___divdc3", "___divsc3"):
        assert all(row["defined"] for row in record["observations"]["wheel-runtime"]["selected_symbols"][name])
        assert all(not row["defined"] for row in record["observations"]["package-static"]["selected_symbols"][name])
    assert record["limits"]


@pytest.mark.parametrize("damage", ["missing", "changed", "invented-observation"])
def test_offline_packet_refuses_damage_and_rebinds_observations(tmp_path: Path, damage: str) -> None:
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    pin = RECEIPT_SHA
    stream = packet / "wheel-runtime-nm.stdout.gz"
    if damage == "missing":
        stream.unlink()
    elif damage == "changed":
        stream.write_bytes(stream.read_bytes() + b"altered")
    else:
        path = packet / "receipt.json"
        record = json.loads(path.read_bytes())
        record["observations"]["wheel-runtime"]["selected_symbols"]["___divdc3"][0]["defined"] = False
        path.write_text(json.dumps(record))
        pin = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises((ValueError, FileNotFoundError)):
        verify_packet(packet, pin)
