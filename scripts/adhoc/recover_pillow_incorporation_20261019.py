#!/usr/bin/env python3
"""Inspect Pillow upstream incorporation evidence without executing package code.

Purpose: recover source/build and exact wheel evidence for issue #1457 (2026-10-19).
Inputs: explicit retained wheels or HTTPS upstream URLs; optional expected SHA256.
Outputs: new raw evidence and SHA256 receipts under an explicitly provided directory.
Never installs/imports Pillow, extracts executable files, or overwrites a destination.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import tarfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def json_new(path: Path, value: object) -> None:
    write_new(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--url", required=True)
    fetch.add_argument("--name", required=True)
    fetch.add_argument("--sha256")
    fetch.add_argument("--git-blob-sha1")
    wheels = sub.add_parser("wheel")
    wheels.add_argument("--path", type=Path, required=True)
    wheels.add_argument("--sha256", required=True)
    source = sub.add_parser("source")
    source.add_argument("--path", type=Path, required=True)
    source.add_argument("--sha256", required=True)
    args = parser.parse_args()
    output = args.output_dir
    if output.exists() or output.is_symlink():
        parser.error(f"refusing existing output: {output}")
    output.mkdir(parents=True)
    receipt: dict[str, object] = {
        "created_utc": datetime.now(timezone.utc).isoformat(), "issue": 1457,
        "script_sha256": digest(Path(__file__).read_bytes()), "action": args.action,
    }
    if args.action == "fetch":
        if not args.url.startswith("https://") or Path(args.name).name != args.name:
            parser.error("HTTPS URL and a plain output filename required")
        request = urllib.request.Request(args.url, headers={"User-Agent": "MGA-source-audit-1457"})
        with urllib.request.urlopen(request, context=ssl.create_default_context(), timeout=90) as response:
            if not response.url.startswith("https://"):
                raise ValueError("refusing non-HTTPS redirect")
            data = response.read()
            receipt.update({"url": args.url, "final_url": response.url, "status": response.status})
        actual = digest(data)
        if args.sha256 and actual != args.sha256:
            raise ValueError(f"SHA256 mismatch: expected {args.sha256}, received {actual}")
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if args.git_blob_sha1 and blob != args.git_blob_sha1:
            raise ValueError("Git blob identity mismatch")
        write_new(output / args.name, data)
        receipt.update({"path": args.name, "sha256": actual, "size": len(data),
                        "expected_sha256": args.sha256, "expected_verified": bool(args.sha256),
                        "git_blob_sha1": blob, "expected_git_blob_sha1": args.git_blob_sha1})
    elif args.action == "wheel":
        data = args.path.read_bytes()
        if digest(data) != args.sha256:
            raise ValueError("wheel SHA256 mismatch")
        members = []
        binary_markers = []
        with zipfile.ZipFile(args.path) as archive:
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("duplicate wheel members")
            for entry in archive.infolist():
                if entry.is_dir():
                    continue
                payload = archive.read(entry)
                item = {"path": entry.filename, "sha256": digest(payload), "size": len(payload)}
                members.append(item)
                if entry.filename.endswith((".so", ".dylib")) or ".so." in entry.filename:
                    strings = re.findall(rb"[ -~]{6,}", payload)
                    needles = (b"dav1d", b"aom_codec", b"libyuv", b"SharpYuv", b"load_fribidi",
                               b"fribidi_get_par_embedding_levels", b"raqm_create", b"3.14.1", b"1.5.3",
                               b"ZLIB_NG_VERSION", b"2.3.3", b"libimagequant", b"liq_quantize")
                    binary_markers.append({**item, "markers": {
                        needle.decode(): sum(needle in value for value in strings) for needle in needles}})
                if "/sboms/" in entry.filename or "/licenses/" in entry.filename:
                    name = entry.filename.replace("/", "__")
                    write_new(output / name, payload)
        json_new(output / "members.json", members)
        json_new(output / "binary-markers.json", binary_markers)
        receipt.update({"input_filename": args.path.name, "input_sha256": digest(data),
                        "members_count": len(members)})
    else:
        data = args.path.read_bytes()
        if digest(data) != args.sha256:
            raise ValueError("source SHA256 mismatch")
        members = []
        with tarfile.open(args.path) as archive:
            for tar_entry in archive:
                if not tar_entry.isfile():
                    continue
                stream = archive.extractfile(tar_entry)
                assert stream is not None
                payload = stream.read()
                members.append({"path": tar_entry.name, "sha256": digest(payload), "size": len(payload)})
                basename = Path(tar_entry.name).name.lower()
                if (basename.startswith(("license", "copying", "copyright", "patents"))
                        or basename in ("cmakelists.txt", "meson.build", "dependencies.json")):
                    write_new(output / tar_entry.name.replace("/", "__"), payload)
        json_new(output / "members.json", members)
        receipt.update({"input_filename": args.path.name, "input_sha256": digest(data),
                        "members_count": len(members)})
    receipt["outputs"] = [{"path": p.name, "sha256": digest(p.read_bytes())}
                          for p in sorted(output.iterdir()) if p.is_file()]
    json_new(output / "receipt.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
