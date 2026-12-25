#!/usr/bin/env python3
"""Reproduce Debian source-record selection gaps for #1457, 2026-10-19.

Inputs: repository recovery helper and local synthetic package/API fixtures only.
Outputs: exclusive owned fixture receipts and a review summary. No network access,
candidate execution, installation, or retained-source changes occur.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
from typing import Any


def tar_bytes(files: dict[str, bytes]) -> bytes:
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:xz") as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return data.getvalue()


def ar_bytes(files: dict[str, bytes]) -> bytes:
    data = b"!<arch>\n"
    for name, content in files.items():
        data += f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(content):<10}`\n".encode()
        data += content + (b"\n" if len(content) % 2 else b"")
    return data


class Response:
    def __init__(self, url: str, data: bytes) -> None:
        self.url = url
        self.data = data
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def read(self, limit: int) -> bytes:
        return self.data[:limit]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[2]
    script = root / "scripts/adhoc/recover_debian_header_records_20261019.py"
    spec = importlib.util.spec_from_file_location("review_debian_recovery", script)
    if spec is None or spec.loader is None:
        raise ValueError("Cannot load recovery helper")
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    inventory = args.output / "package-inventory.txt"
    inventory.write_text("libc6-dev:arm64\t2.41-12+deb13u4\n")
    control = b"Package: libc6-dev\nVersion: 2.41-12+deb13u4\nArchitecture: arm64\nSource: glibc (2.41-12+deb13u4)\n"
    package = ar_bytes({"debian-binary": b"2.0\n", "control.tar.xz": tar_bytes({"control": control}),
                        "data.tar.xz": tar_bytes({"usr/include/stdio.h": b"synthetic header\n",
                                                  "usr/share/doc/libc6-dev/copyright": b"synthetic notice\n"})})
    digest = hashlib.sha1(package).hexdigest()
    summary: dict[str, Any] = {"target_helper_sha256": hashlib.sha256(script.read_bytes()).hexdigest(), "scenarios": {}}
    original_argv = sys.argv
    for scenario in ("empty-source-files", "wrong-source-identity"):
        routes = {
            module.API + "/mr/binary/libc6-dev/2.41-12%2Bdeb13u4/binfiles": json.dumps({"result": [{"architecture": "arm64", "hash": digest}]}).encode(),
            module.API + f"/mr/file/{digest}/info": json.dumps({"result": [{"name": "libc6-dev_2.41-12+deb13u4_arm64.deb"}]}).encode(),
            module.API + f"/file/{digest}": package,
        }
        sources = {}
        if scenario == "wrong-source-identity":
            sources = {"unrelated_9.9.dsc": b"Format: 3.0 (quilt)\nSource: unrelated\nVersion: 9.9\n",
                       "unrelated_9.9.debian.tar.xz": tar_bytes({"debian/copyright": b"unrelated source notice\n"})}
        source_records = []
        for name, content in sources.items():
            source_digest = hashlib.sha1(content).hexdigest()
            source_records.append({"hash": source_digest})
            routes[module.API + f"/mr/file/{source_digest}/info"] = json.dumps({"result": [{"name": name, "size": len(content)}]}).encode()
            routes[module.API + f"/file/{source_digest}"] = content
        routes[module.API + "/mr/package/glibc/2.41-12%2Bdeb13u4/srcfiles"] = json.dumps({"result": source_records}).encode()

        def fake_open(url: str, **kwargs: Any) -> Response:
            return Response(url, routes[url])

        module.urlopen = fake_open
        output = args.output / scenario
        sys.argv = [str(script), "--package", "libc6-dev", "--worktree", str(root),
                    "--package-inventory", str(inventory), "--output", str(output)]
        exit_code: int | str | None
        try:
            module.main()
            exit_code = 0
        except SystemExit as error:
            exit_code = error.code
        finally:
            sys.argv = original_argv
        receipt = json.loads((output / "receipt.json").read_bytes())
        summary["scenarios"][scenario] = {"exit_code": exit_code, "status": receipt["status"],
                                          "source_files": receipt.get("source_files"),
                                          "failure": receipt.get("failure")}
    traversal = args.output / "filename-traversal"
    traversal.mkdir()
    module.urlopen = lambda url, **kwargs: Response(url, b"synthetic downloaded metadata filename\n")
    downloader = module.Downloads(traversal)
    try:
        downloader.fetch(module.API + "/file/fixture", "../../escaped-file.txt")
        refused = False
    except (ValueError, OSError):
        refused = True
    summary["scenarios"]["metadata-filename-traversal"] = {
        "refused": refused,
        "wrote_outside_selected_output": (args.output / "escaped-file.txt").exists(),
        "scope": "Synthetic write remains inside this owned review directory",
    }
    with (args.output / "review.json").open("x") as stream:
        json.dump(summary, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
