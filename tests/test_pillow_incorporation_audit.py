"""Read-only binary/source evidence helpers must distinguish definitions from imports."""
import importlib.util
import json
import struct
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adhoc/summarize_pillow_incorporation_20261019.py"
SPEC = importlib.util.spec_from_file_location("pillow_incorporation", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
with pytest.MonkeyPatch.context() as import_patch:
    import_patch.syspath_prepend(str(SCRIPT.parent))
    SPEC.loader.exec_module(audit)


def test_elf_defined_symbol_is_distinct_from_undefined_import():
    data = bytearray(512)
    data[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<Q", data, 40, 256)
    struct.pack_into("<HH", data, 58, 64, 3)
    names = b"\0BZ2_bzDecompress\0external_call\0"
    data[64:64 + len(names)] = names
    struct.pack_into("<IIQQQQIIQQ", data, 320, 0, 3, 0, 0, 64, len(names), 0, 0, 1, 0)
    struct.pack_into("<IIQQQQIIQQ", data, 384, 0, 11, 0, 0, 128, 48, 1, 0, 8, 24)
    struct.pack_into("<IBBHQQ", data, 128, 1, 0x12, 0, 1, 1024, 10)
    struct.pack_into("<IBBHQQ", data, 152, 18, 0x12, 0, 0, 0, 0)
    assert audit.defined_symbols(bytes(data)) == {"BZ2_bzDecompress"}


def test_macho_defined_symbol_is_distinct_from_undefined_import():
    data = bytearray(256)
    data[:4] = b"\xcf\xfa\xed\xfe"
    struct.pack_into("<II", data, 16, 1, 24)
    names = b"\0_BZ2_bzDecompress\0_external_call\0"
    data[128:128 + len(names)] = names
    struct.pack_into("<IIIIII", data, 32, 2, 24, 64, 2, 128, len(names))
    struct.pack_into("<IBBHQ", data, 64, 1, 0x0F, 1, 0, 1024)
    struct.pack_into("<IBBHQ", data, 80, 19, 0x01, 0, 0, 0)
    assert audit.defined_symbols(bytes(data)) == {"_BZ2_bzDecompress"}


def test_unknown_binary_is_not_reported_as_a_successful_empty_scan():
    with pytest.raises(ValueError, match="unsupported"):
        audit.defined_symbols(b"this is not a binary")


def test_truncated_known_binary_is_not_reported_as_empty():
    with pytest.raises(ValueError, match="truncated"):
        audit.defined_symbols(b"\x7fELF\x02\x01")


def test_macho_invalid_command_bounds_are_rejected():
    data = bytearray(64)
    data[:4] = b"\xcf\xfa\xed\xfe"
    struct.pack_into("<II", data, 16, 1, 8)
    struct.pack_into("<II", data, 32, 2, 24)
    with pytest.raises(ValueError, match="command size"):
        audit.defined_symbols(bytes(data))


def test_bundled_macos_zlib_has_an_explicit_source_license_mapping():
    root = Path(__file__).resolve().parents[1]
    ledger = json.loads((root / "provenance/license_audit/20261019/incorporation/pillow.json").read_text())
    native = ledger["profiles"]["macos-arm64"]["native_members_verified"]
    assert any(item["path"].endswith("libz.1.3.1.zlib-ng.dylib") for item in native)
    mapping = [item for item in ledger["component_license_and_incorporation_map"] if item["source"] == "zlibng"]
    assert len(mapping) == 1, "bundled macOS zlib-ng needs explicit source and licence coverage"
    assert mapping[0]["expression"] == "Zlib"
    assert mapping[0]["profiles"] == ["macos-arm64"]
    assert mapping[0]["linux_boundary"] == "external libz.so.1"
    assert ledger["source_archives"]["zlibng"]["license_files"]


def test_freetype_alternative_matches_source_grant_and_preserves_ftl_route():
    root = Path(__file__).resolve().parents[1]
    ledger = json.loads((root / "provenance/license_audit/20261019/incorporation/pillow.json").read_text())
    component, = [item for item in ledger["component_license_and_incorporation_map"] if item["component"] == "FreeType"]
    assert component["expression"] == "FTL OR GPL-2.0-or-later"
    assert component["selected_route"] == "FTL"
    source_notice, = [item for item in ledger["source_archives"]["freetype"]["license_files"]
                     if item["path"] == "freetype-2.14.3/LICENSE.TXT"]
    assert component["license_alternative_source_grant"]["sha256"] == source_notice["sha256"]
    assert component["license_alternative_source_grant"]["path"] == source_notice["path"]
    assert component["license_alternative_source_grant"]["locator"] == "lines 23-25"


def test_freetype_source_grant_accepts_later_versions_with_original_spacing():
    grant = (b"The FreeType License `docs/FTL.TXT`\n"
             b"The GNU General Public License version 2, found in\n"
             b"`docs/GPLv2.TXT` (any  later  version  can  be  used  also)")
    assert audit.freetype_license_expression(grant) == "FTL OR GPL-2.0-or-later"


def test_freetype_source_grant_does_not_infer_unstated_later_versions():
    grant = b"The FreeType License docs/FTL.TXT. GNU General Public License version 2."
    with pytest.raises(ValueError, match="FreeType licence alternatives"):
        audit.freetype_license_expression(grant)


def test_harfbuzz_names_the_retained_old_mit_variant():
    root = Path(__file__).resolve().parents[1]
    ledger = json.loads((root / "provenance/license_audit/20261019/incorporation/pillow.json").read_text())
    component, = [item for item in ledger["component_license_and_incorporation_map"] if item["component"] == "HarfBuzz"]
    assert component["expression"] == "MIT-Modern-Variant"
    source_notice, = [item for item in ledger["source_archives"]["harfbuzz"]["license_files"]
                     if item["path"] == "harfbuzz-14.2.1/COPYING"]
    assert component["license_source_grant"]["sha256"] == source_notice["sha256"]
    assert component["license_source_grant"]["path"] == source_notice["path"]
    assert component["source_specific_licenses"][0]["expression"] == "MIT"
    assert component["source_specific_licenses"][0]["path"] == "harfbuzz-14.2.1/src/ms-use/COPYING"


def test_xcb_library_and_protocol_keep_the_x11_name_restriction():
    root = Path(__file__).resolve().parents[1]
    ledger = json.loads((root / "provenance/license_audit/20261019/incorporation/pillow.json").read_text())
    component, = [item for item in ledger["component_license_and_incorporation_map"]
                  if item["component"] == "libxcb and generated protocol code"]
    assert component["expression"] == "X11"
    assert "prior written authorization" in component["obligation"]
    for key, path in (("libxcb", "libxcb-1.17.0/COPYING"), ("xcb-proto", "xcb-proto-1.17.0/COPYING")):
        source_notice, = [item for item in ledger["source_archives"][key]["license_files"] if item["path"] == path]
        grant, = [item for item in component["license_source_grants"] if item["path"] == path]
        assert grant["sha256"] == source_notice["sha256"]


@pytest.mark.parametrize("mutation", ["empty", "omitted", "duplicate", "digest", "phantom"])
def test_native_inventory_cannot_silently_omit_or_misidentify_wheel_payloads(tmp_path, mutation):
    payloads = {"module.so": b"\x7fELF\x02\x01module", "extensionless": b"\x7fELF\x02\x01helper"}
    wheel = tmp_path / "test.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name, data in payloads.items():
            archive.writestr(name, data)
    expected = [{"path": name, "sha256": audit.sha(data)} for name, data in payloads.items()]
    if mutation == "empty":
        expected = []
    elif mutation == "omitted":
        expected.pop()
    elif mutation == "duplicate":
        expected.append(expected[0])
    elif mutation == "digest":
        expected[0]["sha256"] = "0" * 64
    else:
        expected.append({"path": "absent.so", "sha256": "0" * 64})
    with pytest.raises(ValueError, match="native inventory"):
        audit.require_native_inventory(wheel, expected)


def test_complete_native_inventory_includes_extensionless_binaries(tmp_path):
    wheel = tmp_path / "test.whl"
    payload = b"\x7fELF\x02\x01payload"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("extensionless", payload)
        archive.writestr("LICENSE", b"notice")
    result = audit.require_native_inventory(wheel, [{"path": "extensionless", "sha256": audit.sha(payload)}])
    assert result["status"] == "pass"
    assert result["verified_members"] == 1
