#!/usr/bin/env python3
"""#1411/#1415/#1416/#1417, 2026-10-13: acquire a pin through descriptor-bound publication.

Inputs: destination/private directory, SHA256, size and a transfer URL on stdin.
HTTPS only; ``--allow-file-uri`` admits a local ``file://`` source (tests, local mirrors).
Output: verification TSV; all transfer links remain for review. No sharing or uploads.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
from uuid import uuid4

from scripts.adhoc import stage_deposit_candidate_1411 as staging


class AcquisitionError(ValueError):
    """A transfer or identity failure with retained private evidence."""


def _identity(value: os.stat_result) -> tuple[int, int]:
    return value.st_dev, value.st_ino


def curl_argv(*, expected_size: int, allow_file: bool) -> list[str]:
    """Return the bounded transport argv; the URL itself is supplied on config stdin."""
    # --disable must be first: inherited .curlrc tracing must never see a bearer.
    # --globoff stops brace/bracket expansion into several concatenated requests.
    # --max-filesize and the stall/connect limits bound disk use and hangs (#1417).
    return ["curl", "--disable", "--globoff", "--fail", "--location", "--silent",
            "--show-error", "--max-filesize", str(max(expected_size, 1)),
            "--connect-timeout", "30", "--speed-limit", "1024", "--speed-time", "120",
            # Total bound assuming at least ~100 KB/s, so a slow trickle cannot hold a batch.
            "--max-time", str(600 + expected_size // 100_000),
            "--proto", "=https,file" if allow_file else "=https", "--proto-redir", "=https",
            "--config", "-"]


def materialize(
    destination: Path, private: Path, expected_sha256: str, expected_size: int, uri: str,
    *, allow_file: bool = False,
) -> dict[str, Any]:
    """Verify private bytes and publish through held descriptors without overwriting."""
    schemes = ("https://", "file://") if allow_file else ("https://",)
    staging._require(
        uri.startswith(schemes) and len(uri) <= 65536
        and not any(char in uri for char in ('"', "\\", "\r", "\n", "\0")),
        "Unsupported or unsafe transfer URL",
    )
    staging._require(re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None,
                     "Malformed expected SHA256")
    staging._require(type(expected_size) is int and expected_size >= 0,
                     "Malformed expected byte size")
    destination, private = staging._absolute(destination), staging._absolute(private)
    pin = {"sha256": expected_sha256, "size_bytes": expected_size}
    with ExitStack() as handles:
        parent = staging._directories(destination.parent, handles)
        scratch = staging._directories(private, handles)
        staging._canonical(destination.parent, parent)
        staging._canonical(private, scratch)
        try:
            os.stat(destination.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError(f"Destination already exists: {destination}")
        temporary = "transfer-" + uuid4().hex
        descriptor = os.open(temporary, staging.WRITE_FLAGS, 0o600, dir_fd=scratch)
        stream = handles.enter_context(os.fdopen(descriptor, "w+b"))
        owned_identity = _identity(os.fstat(descriptor))
        published = False
        try:
            # Config stdin keeps the URL out of argv; stdout is an already-open private FD.
            result = subprocess.run(
                curl_argv(expected_size=expected_size, allow_file=allow_file),
                input=('url = "' + uri + '"\n').encode(),
                stdout=stream, stderr=subprocess.PIPE, check=False,
            )
            if result.returncode:
                raise AcquisitionError(f"Transfer failed (curl exit {result.returncode})")
            stream.flush()
            os.fsync(descriptor)
            before = staging._verify_open(stream, scratch, temporary, pin)
            staging._canonical(destination.parent, parent)
            staging._canonical(private, scratch)
            staging._require(
                staging._fields(os.fstat(descriptor)) == before["metadata"],
                "Private transfer changed before publication",
            )
            os.link(temporary, destination.name, src_dir_fd=scratch,
                    dst_dir_fd=parent, follow_symlinks=False)
            published = True
            verified = staging._verify_open(stream, parent, destination.name, pin)
            staging._canonical(destination.parent, parent)
            staging._canonical(private, scratch)
            staging._require(
                _identity(os.stat(temporary, dir_fd=scratch, follow_symlinks=False)) == owned_identity,
                "Private transfer entry changed before completion",
            )
            # Keep the private hard link. A stat followed by unlink cannot atomically
            # bind deletion to the checked inode (#1416); failure paths retain links too.
            return {"sha256": verified["sha256"], "size_bytes": verified["size_bytes"],
                    "destination": str(destination), "private_transfer": str(private / temporary)}
        except (OSError, ValueError) as exc:
            published_note = (
                f"; published entry retained (initial locator {destination})" if published else ""
            )
            raise AcquisitionError(
                f"{exc}; private transfer retained (initial locator {private / temporary})"
                + published_note
            ) from exc


def main(argv: list[str] | None = None) -> int:
    """Read a bounded private transfer URL and return only sanitized verification output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("size", type=int)
    parser.add_argument("--allow-file-uri", action="store_true",
                        help="also accept a local file:// source")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.buffer.read(65538)
        staging._require(len(raw) <= 65537, "Transfer URL exceeds input bound")
        uri = raw.decode().removesuffix("\n")
        result = materialize(args.destination, args.private, args.sha256, args.size, uri,
                             allow_file=args.allow_file_uri)
    except (OSError, ValueError) as exc:
        print(f"Acquisition refused: {exc}", file=sys.stderr)
        return 1
    print(f"verified\t{result['sha256']}\t{result['size_bytes']}\t{result['destination']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
