#!/usr/bin/env python3
# Purpose: resolve seven correlated Debian header links inside pinned package bytes.
# Inputs: header crosswalk, Debian receipt, retained .deb; outputs: owned JSON/bytes.
# Serves #1457, 2026-10-19; no host-link traversal or historical-equality inference.
"""Independently recover archive-contained targets without filesystem extraction."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path, PurePosixPath
from typing import Any

from recover_debian_header_records_20261019 import ar_members, check_identity, control_fields


EXPECTED = {
    "/usr/include/aarch64-linux-gnu/asm/" + name
    for name in (
        "bitsperlong.h", "errno.h", "hwcap.h", "posix_types.h",
        "sigcontext.h", "sve_context.h", "types.h",
    )
}
PACKAGE_SHA = "b9055566f71a6fa2e818174dcc3622aa0fb5d16cdff1bc5346e52492ba27b57c"
RECEIPT_SHA = "c3a2c2857e76e8606a476d22f196e0dad3fa3591f0b2384fa559056188dde976"


def sha(content: bytes) -> str:
    """Return SHA256 of exact bytes."""
    return hashlib.sha256(content).hexdigest()


def lexical(name: str, base: str = "") -> str:
    """Resolve archive-root-relative text, rejecting escape and foreign separators."""
    if "\\" in name or "\x00" in name:
        raise ValueError("unsafe archive path")
    parts = [] if name.startswith("/") else list(PurePosixPath(base).parts)
    for item in name.split("/"):
        if item in {"", "."}:
            continue
        if item == "..":
            if not parts:
                raise ValueError("link escapes archive root")
            parts.pop()
        else:
            parts.append(item)
    if not parts:
        raise ValueError("empty archive path")
    return "/".join(parts)


def resolve(
    members: dict[str, tarfile.TarInfo], name: str,
) -> tuple[str, list[dict[str, str]]]:
    """Follow only the archive member graph, recording each symbolic/hard link."""
    chain: list[dict[str, str]] = []

    def walk(path: str, base: list[str], active: frozenset[str]) -> list[str]:
        if "\\" in path or "\x00" in path:
            raise ValueError("unsafe archive path")
        current = [] if path.startswith("/") else base.copy()
        for part in path.split("/"):
            if part in {"", "."}:
                continue
            if part == "..":
                if not current:
                    raise ValueError("link escapes archive root")
                current.pop()
                continue
            candidate = "/".join([*current, part])
            item = members.get(candidate)
            if item is not None and (item.issym() or item.islnk()):
                if candidate in active or len(chain) >= 40:
                    raise ValueError("archive link cycle or excessive link depth")
                entry = {"member": candidate, "kind": "symlink" if item.issym() else "hardlink",
                         "target": item.linkname, "resolved": ""}
                chain.append(entry)
                current = walk(item.linkname, current if item.issym() else [], active | {candidate})
                entry["resolved"] = "/".join(current)
            else:
                current.append(part)
        return current

    target = "/".join(walk(name, [], frozenset()))
    if target not in members or not members[target].isfile():
        raise ValueError(f"target is not an archive regular member: {target}")
    return target, chain


def self_test() -> None:
    """Exercise link chains, directory aliases, cycles, and root-escape refusal."""
    data = tarfile.TarInfo("usr/lib/target.h")
    link = tarfile.TarInfo("usr/include/alias.h")
    link.type, link.linkname = tarfile.SYMTYPE, "../lib/target.h"
    members = {data.name: data, link.name: link}
    assert resolve(members, link.name)[0] == data.name
    directory = tarfile.TarInfo("usr/alias")
    directory.type, directory.linkname = tarfile.SYMTYPE, "lib"
    members[directory.name] = directory
    assert resolve(members, "usr/alias/target.h")[0] == data.name
    link.linkname = "alias.h"
    try:
        resolve(members, link.name)
    except ValueError as error:
        assert "cycle" in str(error)
    else:
        raise AssertionError("cycle accepted")
    link.linkname = "../../../outside.h"
    try:
        resolve(members, link.name)
    except ValueError as error:
        assert "escapes" in str(error)
    else:
        raise AssertionError("root escape accepted")


def main() -> None:
    """Write a bounded, correlated-target report using retained archives only."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crosswalk", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--deb", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        print("archive-only link resolver self-tests passed")
        return
    if not all((args.crosswalk, args.receipt, args.deb, args.output)):
        parser.error("--crosswalk, --receipt, --deb and --output are required")
    if args.output.exists() or args.output.is_symlink():
        raise ValueError("output must not exist")
    for path in (args.crosswalk, args.receipt, args.deb):
        if path.is_symlink() or not path.is_file():
            raise ValueError("inputs must be regular retained files")
    crosswalk_raw = args.crosswalk.read_bytes()
    receipt_raw = args.receipt.read_bytes()
    package_raw = args.deb.read_bytes()
    if sha(receipt_raw) != RECEIPT_SHA:
        raise ValueError("retained recovery receipt identity mismatch")
    crosswalk = json.loads(gzip.decompress(crosswalk_raw))
    receipt = json.loads(receipt_raw)
    if (sha(package_raw) != PACKAGE_SHA or receipt["binary"]["sha256"] != PACKAGE_SHA
            or args.deb.name != receipt["binary"]["file"]
            or len(package_raw) != receipt["binary"]["bytes"]):
        raise ValueError("retained package identity mismatch")
    rows = [row for row in crosswalk["headers"] if row["status"] == "package-symlink-unresolved"]
    if len(rows) != len(EXPECTED) or {row["path"] for row in rows} != EXPECTED:
        raise ValueError("unexpected unresolved link scope")
    receipt_links = {row["path"]: row for row in receipt["matched_external_headers"]
                     if row["status"] == "package-symlink-unresolved"}
    if set(receipt_links) != EXPECTED:
        raise ValueError("receipt link scope mismatch")
    payloads = ar_members(package_raw)
    control_keys = [name for name in payloads if name.startswith("control.tar.")]
    data_keys = [name for name in payloads if name.startswith("data.tar.")]
    if len(control_keys) != 1 or len(data_keys) != 1:
        raise ValueError("ambiguous package members")
    with tarfile.open(fileobj=io.BytesIO(payloads[control_keys[0]])) as archive:
        controls = [item for item in archive if not item.isdir() and lexical(item.name) == "control"]
        if len(controls) != 1 or not controls[0].isfile():
            raise ValueError("invalid package control")
        stream = archive.extractfile(controls[0])
        assert stream is not None
        source_identity = check_identity(control_fields(stream.read()), "linux-libc-dev", "6.12.111-1", "all")
    results: list[dict[str, Any]] = []
    output_bytes: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(payloads[data_keys[0]])) as archive:
        members: dict[str, tarfile.TarInfo] = {}
        for item in archive:
            if item.name in {".", "./"} and item.isdir():
                continue
            key = lexical(item.name)
            if key in members:
                raise ValueError("duplicate normalized tar member")
            members[key] = item
        for row in sorted(rows, key=lambda item: item["path"])[:1 if args.canary else None]:
            key = lexical(row["path"])
            entry = members[key]
            if (row["debian_package"] != "linux-libc-dev" or not entry.issym()
                    or entry.linkname != row["link_target"]
                    or receipt_links[row["path"]]["link_target"] != entry.linkname):
                raise ValueError("recorded link differs from pinned archive")
            if (row["consumers"] != receipt_links[row["path"]]["consumers"]
                    or len(set(row["consumers"])) != len(row["consumers"])):
                raise ValueError("crosswalk consumers differ from pinned receipt")
            target, chain = resolve(members, key)
            stream = archive.extractfile(members[target])
            assert stream is not None
            content = stream.read()
            filename = PurePosixPath(key).name
            output_bytes[filename] = content
            results.append({"path": row["path"], "consumers": row["consumers"],
                            "chain": chain, "target_member": target, "target_sha256": sha(content),
                            "bytes": len(content), "saved_as": "targets/" + filename,
                            "historical_installed_byte_equality": "unverified",
                            "final_machine_code_survival": "unverified"})
    report = {"issue": 1457, "date": "2026-10-19", "helper_sha256": sha(Path(__file__).read_bytes()),
              "inputs": {"crosswalk_sha256": sha(crosswalk_raw), "receipt_sha256": sha(receipt_raw),
                         "deb_sha256": sha(package_raw), "deb_filename": args.deb.name},
              "binary_package": "linux-libc-dev", "binary_version": "6.12.111-1", "architecture": "all",
              "declared_source": list(source_identity), "canary": args.canary, "resolved_count": len(results),
              "classification": "correlated package target bytes; no historical installed-byte equality asserted",
              "archive_resolution_only": True, "host_filesystem_link_following": False, "results": results}
    args.output.mkdir(parents=True)
    (args.output / "targets").mkdir()
    for name, data in output_bytes.items():
        with (args.output / "targets" / name).open("xb") as stream:
            stream.write(data)
    with (args.output / "review.json").open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"resolved_count": len(results), "output": str(args.output), "canary": args.canary}))


if __name__ == "__main__":
    main()
