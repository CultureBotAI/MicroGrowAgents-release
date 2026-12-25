#!/usr/bin/env python3
"""Independently check recovered Debian receipt bytes (#1457, 2026-10-19).

Inputs: owned recovery receipts, retained inventory and committed Linux details.
Output: exclusive review JSON; no network, extraction, install or native execution.
This verifies present records, not the original installed /usr byte identities.
"""
from __future__ import annotations

import argparse
from email.parser import Parser
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
from typing import Any


def digest(data: bytes, algorithm: str = "sha256") -> str:
    return hashlib.new(algorithm, data).hexdigest()


def paragraphs(data: bytes) -> Any:
    text = data.decode()
    if text.startswith("-----BEGIN PGP SIGNED MESSAGE-----"):
        text = text.split("\n\n", 1)[1].split("-----BEGIN PGP SIGNATURE-----", 1)[0]
        text = "\n".join(line.removeprefix("- ") for line in text.splitlines())
    return Parser().parsestr(text)


def tar_payloads(data: bytes) -> dict[str, bytes | str]:
    result: dict[str, bytes | str] = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            if member.isdir():
                continue
            name = member.name.removeprefix("./")
            if name in result or name.startswith("/") or ".." in Path(name).parts:
                raise ValueError("Unsafe or duplicate review archive member")
            if member.isfile():
                stream = archive.extractfile(member)
                assert stream is not None
                result[name] = stream.read()
            elif member.issym() or member.islnk():
                result[name] = member.linkname
            else:
                raise ValueError("Unsupported review member")
    return result


def deb_members(data: bytes) -> dict[str, bytes]:
    assert data.startswith(b"!<arch>\n")
    result = {}
    offset = 8
    while offset < len(data):
        header = data[offset:offset + 60]
        assert len(header) == 60 and header[58:] == b"`\n"
        name = header[:16].decode().strip().removesuffix("/")
        size = int(header[48:58])
        start, end = offset + 60, offset + 60 + size
        assert size >= 0 and end <= len(data) and name not in result
        result[name] = data[start:end]
        offset = end + size % 2
    assert offset == len(data) and result["debian-binary"] == b"2.0\n"
    return result


def inspect(receipt_path: Path, worktree: Path, inventory: Path) -> dict[str, Any]:
    raw_receipt = receipt_path.read_bytes()
    receipt = json.loads(raw_receipt)
    base = receipt_path.parent
    assert receipt["historical_header_byte_equality_asserted"] is False
    assert receipt["legal_clearance_asserted"] is False
    assert receipt["status"] == "correlated-package-and-source-records; historical-byte-equality-unverified"
    inventory_bytes = inventory.read_bytes()
    assert digest(inventory_bytes) == receipt["package_inventory_sha256"]
    package, version, arch = receipt["package"], receipt["retained_version"], receipt["architecture"]
    key = package + (":arm64" if arch == "arm64" else "")
    assert f"{key}\t{version}" in inventory_bytes.decode().splitlines()
    external: dict[str, set[str]] = {}
    for entry in receipt["input_details"]:
        data = (worktree / entry["path"]).read_bytes()
        assert digest(data) == entry["sha256"]
        name = Path(entry["path"]).name.removesuffix("-linux-build-details.json.gz")
        ledger = json.loads((worktree / Path(entry["path"]).parent / f"{name}-linux.json").read_bytes())
        expanded = gzip.decompress(data)
        assert digest(data) == ledger["details"]["sha256"]
        assert digest(expanded) == ledger["details"]["uncompressed_sha256"]
        for row in json.loads(expanded)["inputs.json"]:
            if row["status"].startswith("external-"):
                external.setdefault(row["historical_path"], set()).add(name)
    for entry in receipt["downloads"]:
        path = base / entry["file"]
        assert path.resolve().is_relative_to(base.resolve())
        data = path.read_bytes()
        assert len(data) == entry["bytes"] and digest(data) == entry["sha256"]
        assert entry["url"].startswith("https://snapshot.debian.org/")
        assert entry["resolved_url"].startswith("https://")
        if entry["url"].startswith("https://snapshot.debian.org/file/"):
            assert digest(data, "sha1") == entry["url"].rsplit("/", 1)[1]
    binary = receipt["binary"]
    payload = (base / "downloads" / binary["file"]).read_bytes()
    assert len(payload) == binary["bytes"] and digest(payload) == binary["sha256"]
    assert digest(payload, "sha1") == binary["snapshot_sha1"]
    members = deb_members(payload)
    control_name, = [name for name in members if name.startswith("control.tar")]
    data_name, = [name for name in members if name.startswith("data.tar")]
    control = tar_payloads(members[control_name])["control"]
    assert isinstance(control, bytes) and control == (base / "control.txt").read_bytes()
    fields = paragraphs(control)
    assert (fields["Package"], fields["Version"], fields["Architecture"]) == (package, version, arch)
    source = re.fullmatch(r"([a-z0-9+.-]+)(?: \(([^)]+)\))?", fields.get("Source", package))
    assert source is not None
    assert {"name": source[1], "version": source[2] or version} == receipt["source_package"]
    data_members = tar_payloads(members[data_name])
    for row in receipt["matched_external_headers"]:
        assert external[row["path"]] == set(row["consumers"])
        assert row["historical_sha256"] is None
        member = row["path"].removeprefix("/")
        actual = data_members[member]
        if isinstance(actual, bytes):
            assert actual == (base / "matched-headers" / member).read_bytes()
            assert digest(actual) == row["recovered_sha256"] and len(actual) == row["bytes"]
        else:
            assert row["status"] == "package-symlink-unresolved" and actual == row["link_target"]
    for row in receipt["binary_copyright_files"]:
        actual = data_members[row["path"]]
        assert isinstance(actual, bytes) and actual == (base / "notices" / row["path"]).read_bytes()
        assert digest(actual) == row["sha256"] and len(actual) == row["bytes"]
    metadata = json.loads((base / "downloads/source-files.json").read_bytes())
    assert metadata["package"] == source[1] and metadata["version"] == (source[2] or version)
    assert {row["hash"] for row in metadata["result"]} == {row["snapshot_sha1"] for row in receipt["source_files"]}
    dsc_entry, = [row for row in receipt["source_files"] if row["name"].endswith(".dsc")]
    dsc = paragraphs((base / "downloads" / dsc_entry["name"]).read_bytes())
    assert (dsc["Source"], dsc["Version"]) == (source[1], source[2] or version)
    sha256_rows = {name: (value, int(size)) for value, size, name in
                   (line.split() for line in dsc["Checksums-Sha256"].splitlines() if line.strip())}
    sha1_rows = {name: value for value, _, name in
                 (line.split() for line in dsc["Checksums-Sha1"].splitlines() if line.strip())}
    assert set(sha256_rows) == {row["name"] for row in receipt["source_files"] if row is not dsc_entry}
    for row in receipt["source_files"]:
        if row is dsc_entry:
            continue
        assert sha256_rows[row["name"]][1] == row["bytes"] and sha1_rows[row["name"]] == row["snapshot_sha1"]
        if not row["downloaded"]:
            continue
        data = (base / "downloads" / row["name"]).read_bytes()
        assert len(data) == row["bytes"] and digest(data) == row["sha256"] == sha256_rows[row["name"]][0]
        for notice in row.get("notice_files", []):
            member = tar_payloads(data)[notice["path"]]
            assert isinstance(member, bytes) and member == (base / "source-notices" / notice["path"]).read_bytes()
            assert digest(member) == notice["sha256"] and len(member) == notice["bytes"]
    return {"package": package, "version": version, "architecture": arch,
            "receipt_sha256": digest(raw_receipt), "matched_headers": len(receipt["matched_external_headers"]),
            "source_package": receipt["source_package"], "downloads_verified": len(receipt["downloads"]),
            "downloaded_bytes": sum(row["bytes"] for row in receipt["downloads"]),
            "result": "all current retained byte, control and DSC bindings passed",
            "historical_installed_header_equality": "not-established", "PGP_signature_verified": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts-root", type=Path, required=True)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipts = sorted(args.receipts_root.glob("*/receipt.json"))
    assert len(receipts) == 4
    result = {"helper_sha256": digest(Path(__file__).read_bytes()),
              "records": [inspect(path, args.worktree, args.inventory) for path in receipts]}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
