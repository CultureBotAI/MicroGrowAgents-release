"""Fail-closed identities and passive archive parsing for the #1457 libXau recovery."""
import importlib.util
from argparse import Namespace
import hashlib
from pathlib import Path
import struct

import pytest


def helper():
    path = Path(__file__).resolve().parents[1] / "scripts/adhoc/recover_almalinux_libxau_20261019.py"
    spec = importlib.util.spec_from_file_location("libxau_recovery", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def header(tags):
    entries, store = [], b""
    for tag, value in tags:
        entries.append(struct.pack(">IIII", tag, 6, len(store), 1))
        store += value.encode() + b"\0"
    return b"\x8e\xad\xe8\x01" + b"\0" * 4 + struct.pack(">II", len(entries), len(store)) + b"".join(entries) + store


def rpm_bytes():
    lead = b"\xed\xab\xee\xdb\x03\x00" + b"\0" * 90
    signature = header([])
    signature += b"\0" * (-len(signature) % 8)
    package = header([(1000, "libXau"), (1001, "1.0.9"), (1002, "3.el8"), (1022, "aarch64"),
                      (1044, "libXau-1.0.9-3.el8.src.rpm")])
    return lead + signature + package + b"payload"


def test_rpm_headers_require_exact_identity_and_complete_bounds():
    audit = helper()
    fields = audit.rpm_headers(rpm_bytes())
    assert fields[1000] == "libXau"
    audit.verify_identity(fields, "aarch64")
    wrong = dict(fields, **{})
    wrong[1002] = "4.el8"
    with pytest.raises(ValueError, match="identity"):
        audit.verify_identity(wrong, "aarch64")
    with pytest.raises(ValueError, match="truncated"):
        audit.rpm_headers(rpm_bytes()[:125])
    with pytest.raises(ValueError, match="duplicate"):
        audit.read_header(header([(1000, "libXau"), (1000, "other")]), 0)


@pytest.mark.parametrize("name", ["../escape", "/absolute", "x/y", "x\\y", ".", ".."])
def test_metadata_filename_refused_before_network_or_write(tmp_path, monkeypatch, name):
    audit = helper()
    def network(*args, **kwargs):
        pytest.fail("unsafe path reached network")
    monkeypatch.setattr(audit, "urlopen", network)
    with pytest.raises(ValueError, match="filename"):
        audit.fetch("https://git.almalinux.org/fixture", name, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_source_spec_must_match_expected_package_and_every_declared_input():
    audit = helper()
    spec = b"Name: libXau\nVersion: 1.0.9\nRelease: 3%{?dist}\nSource0: libXau-%{version}.tar.bz2\n%prep\n%setup -q\n"
    files = {"libXau.spec": spec, "libXau-1.0.9.tar.bz2": b"archive"}
    assert audit.verify_spec(files)["patches"] == []
    with pytest.raises(ValueError, match="identity"):
        audit.verify_spec({**files, "libXau.spec": spec.replace(b"1.0.9", b"1.0.10")})
    with pytest.raises(ValueError, match="source"):
        audit.verify_spec({"libXau.spec": spec})
    with pytest.raises(ValueError, match="patch"):
        audit.verify_spec({**files, "libXau.spec": spec.replace(b"%prep", b"Patch0: missing.patch\n%prep")})


def test_source_rpm_uses_source_marker_not_build_architecture():
    audit = helper()
    tags = {1000: "libXau", 1001: "1.0.9", 1002: "3.el8", 1022: "i686", 1106: [1]}
    audit.verify_identity(tags, "src")
    with pytest.raises(ValueError, match="source"):
        audit.verify_identity({**tags, 1106: [0]}, "src")
    with pytest.raises(ValueError, match="identity"):
        audit.verify_identity({**tags, 1001: "1.0.12"}, "src")
    # Changing only the binary lead to type=source must not disguise a binary header.
    data = bytearray(rpm_bytes())
    struct.pack_into(">H", data, 6, 1)
    with pytest.raises(ValueError, match="source"):
        audit.rpm_headers(bytes(data))


def test_elf_comparison_refuses_non_aarch64_and_duplicate_section_names():
    audit = helper()
    with pytest.raises(ValueError, match="ELF"):
        audit.elf_sections(b"not an ELF")
    payload = bytearray(64)
    payload[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", payload, 18, 62)
    with pytest.raises(ValueError, match="AArch64"):
        audit.elf_sections(bytes(payload))
    # Four section entries: null, names, text and an intentionally repeated text.
    names = b"\0.shstrtab\0.text\0"
    payload = bytearray(64 + 4 * 64 + len(names) + 4)
    payload[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", payload, 18, 183)
    struct.pack_into("<Q", payload, 40, 64)
    struct.pack_into("<HHH", payload, 58, 64, 4, 1)
    struct.pack_into("<IIQQQQIIQQ", payload, 128, 1, 3, 0, 0, 320, len(names), 0, 0, 1, 0)
    for offset in (192, 256):
        struct.pack_into("<IIQQQQIIQQ", payload, offset, 11, 1, 6, 0, 320 + len(names), 4, 0, 0, 4, 0)
    payload[320:320 + len(names)] = names
    payload[-4:] = b"code"
    with pytest.raises(ValueError, match="duplicate ELF"):
        audit.elf_sections(bytes(payload))


def test_inspection_binds_all_retained_inputs_before_parsing_or_writing(tmp_path, monkeypatch):
    audit = helper()
    values = {}
    for name in ("binary_rpm", "source_rpm", "git_metadata", "git_spec", "wheel"):
        path = tmp_path / name
        path.write_bytes(name.encode())
        values[name] = path
    pins = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in values.items()}
    monkeypatch.setattr(audit, "INPUT_SHA256", pins, raising=False)
    values["git_metadata"].write_bytes(b"altered source metadata")
    output = tmp_path / "never-created"
    with pytest.raises(ValueError, match="git_metadata.*hash"):
        audit.inspect(Namespace(**values, output=output))
    assert not output.exists()


@pytest.mark.parametrize("resolved", ["https://unrelated.invalid/a.rpm", "http://repo.almalinux.org/a.rpm"])
def test_fetch_refuses_nonofficial_or_insecure_final_response(tmp_path, monkeypatch, resolved):
    audit = helper()
    class Response:
        url = resolved
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self, count):
            pytest.fail("untrusted response body was read")
    monkeypatch.setattr(audit, "urlopen", lambda *args, **kwargs: Response())
    receipt = audit.fetch("https://repo.almalinux.org/a.rpm", "a.rpm", tmp_path)
    assert receipt["status"] == "incomplete"
    assert "resolved URL" in receipt["failure"]["message"]
    assert not (tmp_path / "a.rpm").exists()
