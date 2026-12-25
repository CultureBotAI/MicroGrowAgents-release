#!/usr/bin/env python3
"""Recover exact AlmaLinux libXau source/package evidence for #1457, 2026-10-19.

Inputs: explicit official URLs or retained RPMs, source metadata/spec and Pillow wheel.
Outputs: exclusive raw retrieval receipts, passive RPM/member/source/ELF comparisons.
Never installs, executes or builds candidate code. RPM signatures are not verified.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import ssl
import stat
import struct
import subprocess
import sys
import tarfile
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen
import zipfile

import certifi


MAX_BYTES = 30_000_000
WHEEL_SHA256 = "f7401aebd7f581d7f83a439d87d474999317ee099218e5ad25d125290990ba65"
WHEEL_MEMBER = "pillow.libs/libXau-7926f62a.so.6.0.0"
MEMBER_SHA256 = "c7088cf9b8e8043b951c8cdcef1c2a1707d7952546e8d142545d5db5abd5a92b"
SOURCE_RPM = "libXau-1.0.9-3.el8.src.rpm"
ALMA_REVISION = "8daf81a9a5d02cd0adc0c28850b84914bae771d2"
INPUT_SHA256 = {
    "binary_rpm": "dcfacfd8dd2efd427498e2142b07176002ea73675308346fcecdc5a9d3f5bb5a",
    "source_rpm": "f9e5775417473caa6b5699171eec64253ef90473f36f0efe81d020b52a5de49a",
    "git_metadata": "8b451c3e55a9462490a2f9bafb5201e65473a823d030e31d5a642f49423c8637",
    "git_spec": "a93c25410749f0c9eea78971e8753ac57ed9c48deaad1d9b0528c03125e34e03",
    "wheel": WHEEL_SHA256,
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def basename(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+~-]*", name):
        raise ValueError("unsafe metadata filename")
    return name


def member_name(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or "\\" in name:
        raise ValueError("unsafe archive member")
    return str(path)


def official_https(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and (parsed.hostname or "").endswith(".almalinux.org")


def fetch(url: str, filename: str, output: Path) -> dict[str, Any]:
    """Retain one bounded official HTTPS response or explicit failure receipt."""
    basename(filename)
    if not official_https(url):
        raise ValueError("only official AlmaLinux HTTPS URLs are accepted")
    target = output / filename
    if not target.resolve().is_relative_to(output.resolve()):
        raise ValueError("filename escapes output")
    if target.exists() or (output / "receipt.json").exists():
        raise FileExistsError(output)
    record: dict[str, Any] = {"url": url, "output": filename, "generator_sha256": sha(Path(__file__).read_bytes()),
                              "command": sys.argv, "status": "incomplete", "tls_ca": certifi.where()}
    try:
        with urlopen(url, context=ssl.create_default_context(cafile=certifi.where()), timeout=60) as response:
            record.update({"resolved_url": response.url, "status_code": response.status})
            if not official_https(response.url):
                raise ValueError("resolved URL is not official AlmaLinux HTTPS")
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("response exceeds byte limit")
        write_new(target, data)
        record.update({"status": "retrieved", "sha256": sha(data), "bytes": len(data)})
    except (HTTPError, URLError, OSError, ValueError) as error:
        record["failure"] = {"type": type(error).__name__, "message": str(error)}
    write_new(output / "receipt.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    return record


def read_header(data: bytes, start: int) -> tuple[dict[int, Any], int]:
    """Read bounded RPM header entries without importing or executing package code."""
    if start + 16 > len(data):
        raise ValueError("truncated RPM header")
    if data[start:start + 8] != b"\x8e\xad\xe8\x01\0\0\0\0":
        raise ValueError("invalid RPM header magic/version")
    count, size = struct.unpack_from(">II", data, start + 8)
    store_start = start + 16 + count * 16
    end = store_start + size
    if count > 100_000 or end > len(data):
        raise ValueError("truncated RPM index/store")
    store = data[store_start:end]
    tags: dict[int, Any] = {}
    for index in range(count):
        tag, kind, offset, length = struct.unpack_from(">IIII", data, start + 16 + index * 16)
        if tag in tags:
            raise ValueError("duplicate RPM tag")
        if offset > len(store) or length > MAX_BYTES:
            raise ValueError("truncated RPM entry")
        if kind in (6, 8, 9):
            values = []
            cursor = offset
            for _ in range(length):
                finish = store.find(b"\0", cursor)
                if finish == -1:
                    raise ValueError("truncated RPM string")
                values.append(store[cursor:finish].decode("utf-8"))
                cursor = finish + 1
            if kind == 6 and length != 1:
                raise ValueError("RPM scalar string count differs")
            tags[tag] = values[0] if kind == 6 else values
        elif kind in (1, 2, 3, 4, 5, 7):
            width = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1}[kind]
            if offset + length * width > len(store):
                raise ValueError("truncated RPM numeric/binary field")
            part = store[offset:offset + length * width]
            tags[tag] = part if kind == 7 else [int.from_bytes(part[n:n + width], "big") for n in range(0, len(part), width)]
        elif kind == 0 and length == 0:
            tags[tag] = None
        else:
            raise ValueError("unsupported RPM header type")
    return tags, end


def rpm_headers(data: bytes) -> dict[int, Any]:
    if len(data) < 112 or data[:6] != b"\xed\xab\xee\xdb\x03\x00":
        raise ValueError("truncated or unsupported RPM lead")
    _, end = read_header(data, 96)
    tags, _ = read_header(data, (end + 7) // 8 * 8)
    lead_type = struct.unpack_from(">H", data, 6)[0]
    if lead_type not in (0, 1) or (lead_type == 1) != (tags.get(1106) == [1]):
        raise ValueError("RPM source/binary markers disagree")
    return tags


def verify_identity(tags: dict[int, Any], arch: str) -> None:
    if tuple(tags.get(tag) for tag in (1000, 1001, 1002)) != ("libXau", "1.0.9", "3.el8"):
        raise ValueError("RPM package identity differs from retained candidate")
    if arch == "src":
        if tags.get(1106) != [1] or tags.get(1044) is not None:
            raise ValueError("RPM source identity markers differ")
    elif arch != "aarch64" or tags.get(1022) != arch or tags.get(1106) == [1]:
        raise ValueError("RPM binary architecture/identity differs")
    elif tags.get(1044) != SOURCE_RPM:
        raise ValueError("RPM source identity differs from expected source RPM")


def rpm_members(path: Path, tags: dict[int, Any]) -> dict[str, bytes]:
    """Read regular RPM members with system libarchive and verify RPM file digests."""
    listing = subprocess.run(["/usr/bin/tar", "-tf", str(path)], check=True, capture_output=True).stdout.decode().splitlines()
    archive_names: dict[str, str] = {}
    for name in listing:
        normalized = member_name(name)
        if normalized in archive_names:
            raise ValueError("duplicate RPM payload member")
        archive_names[normalized] = name
    names, dirs, indices = tags[1117], tags[1118], tags[1116]
    modes, digests, sizes = tags[1030], tags[1035], tags.get(5008, tags.get(1028))
    if not isinstance(sizes, list):
        raise ValueError("RPM size inventory absent")
    if not names or len({len(items) for items in (names, indices, modes, digests, sizes)}) != 1:
        raise ValueError("incomplete RPM file inventory")
    expected = [member_name((dirs[index] + name).lstrip("/")) for name, index in zip(names, indices, strict=True)]
    if len(set(expected)) != len(expected) or set(expected) != set(archive_names):
        raise ValueError("RPM header and payload member inventories differ")
    algorithm = tags.get(5011, [1])[0]
    if algorithm not in (1, 2, 8):
        raise ValueError("unsupported RPM file digest algorithm")
    algorithm_name = {1: "md5", 2: "sha1", 8: "sha256"}[algorithm]
    files = {}
    for name, mode, digest, size in zip(expected, modes, digests, sizes, strict=True):
        if stat.S_ISREG(mode):
            content = subprocess.run(["/usr/bin/tar", "-xOf", str(path), archive_names[name]],
                                     check=True, capture_output=True).stdout
            if len(content) != size or not digest or hashlib.new(algorithm_name, content).hexdigest() != digest:
                raise ValueError("RPM member size/digest differs from header")
            files[name] = content
        elif not (stat.S_ISDIR(mode) or stat.S_ISLNK(mode)):
            raise ValueError("unexpected RPM special member")
    return files


def verify_spec(files: dict[str, bytes]) -> dict[str, Any]:
    """Bind package identity and every declared source/patch without interpreting RPM macros."""
    text = files["libXau.spec"].decode()
    fields: dict[str, str] = {}
    for line in text.split("%changelog", 1)[0].splitlines():
        match = re.match(r"^(Name|Version|Release|Source\d*|Patch\d*):\s*(.+)$", line)
        if match:
            if match[1] in fields:
                raise ValueError("duplicate spec identity/source field")
            fields[match[1]] = match[2].strip()
    if (fields.get("Name"), fields.get("Version"), fields.get("Release")) != ("libXau", "1.0.9", "3%{?dist}"):
        raise ValueError("source spec identity differs")
    sources: list[str] = []
    patches: list[str] = []
    for key, value in fields.items():
        if key.startswith(("Source", "Patch")):
            value = value.replace("%{version}", "1.0.9").replace("%{name}", "libXau")
            if "%" in value:
                raise ValueError("unsupported spec source macro")
            filename = basename(value.rsplit("/", 1)[-1])
            if filename not in files:
                raise ValueError("declared source or patch absent from source RPM")
            (sources if key.startswith("Source") else patches).append(filename)
    if sources != ["libXau-1.0.9.tar.bz2"]:
        raise ValueError("unexpected source archive selection")
    extra = set(files) - {"libXau.spec", *sources, *patches}
    if extra:
        raise ValueError("unclassified source RPM members")
    return {"sources": sources, "patches": patches, "spec_sha256": sha(files["libXau.spec"]),
            "scope": "Declared exact source-RPM/spec inputs; build commands are not executed."}


def elf_sections(data: bytes) -> dict[str, dict[str, Any]]:
    """Hash exact ELF section bytes without normalizing repair-induced differences."""
    if len(data) < 64 or data[:6] != b"\x7fELF\x02\x01":
        raise ValueError("expected ELF64 little-endian payload")
    if struct.unpack_from("<H", data, 18)[0] != 183:
        raise ValueError("expected AArch64 ELF")
    offset = struct.unpack_from("<Q", data, 40)[0]
    width, count, names_index = struct.unpack_from("<HHH", data, 58)
    if width != 64 or count == 0 or names_index >= count or offset + width * count > len(data):
        raise ValueError("truncated or unsupported ELF sections")
    rows = [struct.unpack_from("<IIQQQQIIQQ", data, offset + width * n) for n in range(count)]
    strings_row = rows[names_index]
    start, size = strings_row[4:6]
    if start + size > len(data):
        raise ValueError("truncated ELF section names")
    strings = data[start:start + size]
    result = {}
    for row in rows[1:]:
        name_start = row[0]
        name_end = strings.find(b"\0", name_start)
        if name_end < 0:
            raise ValueError("truncated ELF section name")
        name = strings[name_start:name_end].decode()
        if not name or name in result:
            raise ValueError("empty or duplicate ELF section name")
        start, size = row[4:6]
        if row[1] != 8 and start + size > len(data):
            raise ValueError("truncated ELF section payload")
        result[name] = {"type": row[1], "flags": row[2], "size": size,
                        "sha256": None if row[1] == 8 else sha(data[start:start + size])}
    if ".text" not in result:
        raise ValueError("required ELF text section absent")
    return result


def inspect(args: argparse.Namespace) -> dict[str, Any]:
    """Join exact package/source/payload observations while preserving attribution limits."""
    bound = {name: getattr(args, name).read_bytes() for name in INPUT_SHA256}
    for name, data in bound.items():
        if sha(data) != INPUT_SHA256[name]:
            raise ValueError(f"{name} input hash differs from retained acquisition")
    args.output.mkdir(parents=True, exist_ok=False)
    record: dict[str, Any] = {"issue": 1457, "date": "2026-10-19", "generator_sha256": sha(Path(__file__).read_bytes()),
        "command": sys.argv, "rpm_signatures_verified": False, "candidate_executed": False,
        "rebuild_performed": False, "legal_clearance_asserted": False,
        "libarchive_version": subprocess.run(["/usr/bin/tar", "--version"], check=True, capture_output=True, text=True).stdout.strip()}
    packages = {}
    contents = {}
    for label, path, arch in (("binary", args.binary_rpm, "aarch64"), ("source", args.source_rpm, "src")):
        data = bound[label + "_rpm"]
        tags = rpm_headers(data)
        verify_identity(tags, arch)
        files = rpm_members(path, tags)
        packages[label] = {"path": str(path), "sha256": sha(data), "bytes": len(data),
                           "identity": {str(tag): tags.get(tag) for tag in (1000, 1001, 1002, 1014, 1022, 1044, 1106)},
                           "regular_members": [{"path": name, "sha256": sha(value), "bytes": len(value)} for name, value in sorted(files.items())]}
        contents[label] = files
        for name, value in files.items():
            write_new(args.output / label / name, value)
    selection = verify_spec(contents["source"])
    source_archive = contents["source"][selection["sources"][0]]
    metadata = bound["git_metadata"].decode().strip().split()
    if len(metadata) != 2 or metadata[1] != "SOURCES/libXau-1.0.9.tar.bz2" or hashlib.sha1(source_archive).hexdigest() != metadata[0]:
        raise ValueError("source archive differs from exact AlmaLinux git metadata")
    git_spec = bound["git_spec"]
    if git_spec != contents["source"]["libXau.spec"]:
        raise ValueError("source RPM spec differs from immutable AlmaLinux source record")
    source_files = []
    with tarfile.open(fileobj=io.BytesIO(source_archive), mode="r:bz2") as archive:
        seen = set()
        for item in archive:
            name = member_name(item.name)
            if name in seen:
                raise ValueError("duplicate upstream source member")
            seen.add(name)
            if not item.isfile():
                continue
            stream = archive.extractfile(item)
            assert stream is not None
            value = stream.read()
            source_files.append({"path": name, "sha256": sha(value), "bytes": len(value)})
            if name.endswith((".c", ".h", "/COPYING", "/Makefile.am")):
                write_new(args.output / "upstream-selected" / name, value)
    notice = args.output / "upstream-selected/libXau-1.0.9/COPYING"
    if not notice.is_file() or not notice.read_bytes().strip():
        raise ValueError("upstream source notice absent")
    wheel_data = bound["wheel"]
    if sha(wheel_data) != WHEEL_SHA256:
        raise ValueError("wheel hash differs from retained candidate")
    with zipfile.ZipFile(io.BytesIO(wheel_data)) as wheel:
        if wheel.namelist().count(WHEEL_MEMBER) != 1:
            raise ValueError("wheel member absent or duplicate")
        wheel_member = wheel.read(WHEEL_MEMBER)
    if sha(wheel_member) != MEMBER_SHA256:
        raise ValueError("wheel member differs from retained candidate")
    rpm_member = contents["binary"]["usr/lib64/libXau.so.6.0.0"]
    rpm_sections, wheel_sections = elf_sections(rpm_member), elf_sections(wheel_member)
    comparison = [{"name": name, "rpm": rpm_sections.get(name), "wheel": wheel_sections.get(name),
                   "equal": rpm_sections.get(name) == wheel_sections.get(name)}
                  for name in sorted(rpm_sections.keys() | wheel_sections.keys())]
    record.update({"input_sha256": INPUT_SHA256, "packages": packages, "source_selection": selection,
        "git_binding": {"revision": ALMA_REVISION, "metadata_path": str(args.git_metadata), "metadata_sha256": sha(args.git_metadata.read_bytes()),
                        "spec_path": str(args.git_spec), "spec_sha256": sha(git_spec), "source_archive_sha1": metadata[0]},
        "upstream_source_inventory": source_files,
        "wheel": {"path": str(args.wheel), "sha256": WHEEL_SHA256, "member": WHEEL_MEMBER, "member_sha256": MEMBER_SHA256},
        "payload_comparison": {"whole_member_equal": rpm_member == wheel_member, "rpm_member_sha256": sha(rpm_member),
                               "sections": comparison,
                               "equal_byte_sections": [name for name, row in rpm_sections.items() if row == wheel_sections.get(name) and row["type"] != 8],
                               "equal_nobits_sections": [name for name, row in rpm_sections.items() if row == wheel_sections.get(name) and row["type"] == 8]},
        "status": "exact-package/source-binding; wheel-section-comparison-recorded",
        "limits": ["Recovered RPM/spec/source notices identify a correlated build source. Original Pillow image consumption and full compiler inputs are not proved.",
                   "Auditwheel repairs can change ELF metadata. Section hashes are exact comparisons, not a simulated repair or complete semantic-equivalence proof.",
                   "RPM signing keys/signatures are not verified; HTTPS and local hashes are distinct from publisher authentication."]})
    write_new(args.output / "receipt.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    if getattr(args, "publication", None) is not None:
        publish(args, record, contents)
    return record


def publish(args: argparse.Namespace, record: dict[str, Any], contents: dict[str, dict[str, bytes]]) -> None:
    """Retain a small immutable-source/notice packet from the verified inspection."""
    files = {
        "receipt.json": (json.dumps(record, indent=2, sort_keys=True) + "\n").encode(),
        "source/libXau.spec": contents["source"]["libXau.spec"],
        "source/libXau.metadata": args.git_metadata.read_bytes(),
    }
    if sha(files["source/libXau.metadata"]) != INPUT_SHA256["git_metadata"]:
        raise ValueError("source metadata changed before publication")
    for name in ("binary_rpm", "source_rpm", "git_metadata", "git_spec"):
        path = getattr(args, name)
        data = (path.parent / "receipt.json").read_bytes()
        receipt = json.loads(data)
        if (receipt.get("status") != "retrieved" or receipt.get("sha256") != INPUT_SHA256[name]
                or receipt.get("output") != path.name
                or not official_https(receipt.get("url", ""))
                or not official_https(receipt.get("resolved_url", ""))):
            raise ValueError("acquisition receipt does not bind published input")
        files["acquisition/" + name + ".json"] = data
    selected = args.output / "upstream-selected/libXau-1.0.9"
    for name in ("COPYING", "Makefile.am", "man/Makefile.am"):
        files["source/" + name] = (selected / name).read_bytes()
    for name, value in contents["binary"].items():
        if name.endswith("/COPYING"):
            files["notices/binary-package-COPYING"] = value
    if "notices/binary-package-COPYING" not in files:
        raise ValueError("binary package notice missing")
    for path in sorted(selected.rglob("*")):
        if path.suffix not in (".c", ".h"):
            continue
        data = path.read_bytes()
        start, end = data.find(b"/*"), data.find(b"*/")
        if start < 0 or end < start or b"Permission" not in data[start:end]:
            raise ValueError("source file notice structure differs")
        relative = path.relative_to(selected).as_posix()
        files["notices/" + relative + ".notice"] = data[start:end + 2]
    packet = {"generator_sha256": sha(Path(__file__).read_bytes()), "inspection_receipt_sha256": sha(files["receipt.json"]),
              "files": [{"path": name, "sha256": sha(data), "bytes": len(data)} for name, data in sorted(files.items())],
              "notice_policy": "Exact notice bytes; .c/.h excerpts include the complete first comment. Autest is test-only; man/Makefile.am is build/documentation-only."}
    args.publication.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        write_new(args.publication / name, data)
    write_new(args.publication / "packet.json", (json.dumps(packet, indent=2, sort_keys=True) + "\n").encode())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    download = sub.add_parser("fetch")
    download.add_argument("--url", required=True)
    download.add_argument("--filename", required=True)
    download.add_argument("--output", type=Path, required=True)
    inspection = sub.add_parser("inspect")
    for name in ("binary-rpm", "source-rpm", "git-metadata", "git-spec", "wheel", "output"):
        inspection.add_argument("--" + name, type=Path, required=True)
    inspection.add_argument("--publication", type=Path)
    metadata = sub.add_parser("headers")
    metadata.add_argument("--rpm", type=Path, required=True)
    metadata.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.operation == "headers":
        data = args.rpm.read_bytes()
        tags = rpm_headers(data)
        record = {"path": str(args.rpm), "sha256": sha(data), "lead_type": struct.unpack_from(">H", data, 6)[0],
                  "header_fields": {str(tag): tags.get(tag) for tag in (1000, 1001, 1002, 1014, 1022, 1044, 1106)},
                  "generator_sha256": sha(Path(__file__).read_bytes())}
        write_new(args.output, (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    else:
        record = fetch(args.url, args.filename, args.output) if args.operation == "fetch" else inspect(args)
    print(json.dumps({key: record[key] for key in ("status", "failure", "sha256", "bytes") if key in record}))
    if "failure" in record:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
