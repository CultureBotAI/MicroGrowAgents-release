#!/usr/bin/env python3
"""Create a separate, lossless view of the historical checksum log (#1026).

Default operation is read-only. Only records rooted in recognized temporary
locations are excluded. Retained records are not proof of a production run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

BOUNDARY = b"=" * 80
RULE_VERSION = "temporary-roots-v1"


def _identity(info: os.stat_result) -> tuple[int, int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def read_snapshot(source: Path) -> bytes:
    """Read a regular, non-symlink source without changing it."""
    descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Source must be a regular file")
        data = stream.read()
        after = os.fstat(stream.fileno())
    current = source.stat(follow_symlinks=False)
    if _identity(before) != _identity(after) or _identity(after) != _identity(current):
        raise ValueError("Source changed during the read; no derivative was published")
    return data


def classify_directory(raw: bytes) -> tuple[str, str]:
    """Classify lexical roots conservatively without accessing record paths."""
    try:
        directory = raw.decode("utf-8")
    except UnicodeDecodeError:
        return "retained_for_review", "non-utf8-directory"
    if (
        not directory.startswith("/")
        or directory.startswith("//")
        or any(ord(char) < 32 or ord(char) == 127 for char in directory)
    ):
        return "retained_for_review", "ambiguous-directory"
    normalized = posixpath.normpath(directory)
    for root in ("/tmp", "/private/tmp"):
        if normalized == root or normalized.startswith(root + "/"):
            return "excluded_temporary", "posix-temporary-root"
    if re.match(r"^/(?:private/)?var/folders/[^/]+/[^/]+/T(?:/|$)", normalized):
        return "excluded_temporary", "macos-temporary-root"
    return "retained", "outside-recognized-temporary-roots"


def build_derivative(data: bytes) -> tuple[bytes, dict[str, Any]]:
    """Preserve kept blocks verbatim and index every source record."""
    lines = data.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    values = [line.removesuffix(b"\n").removesuffix(b"\r") for line in lines]
    records: list[dict[str, Any]] = []
    kept: list[bytes] = []
    output_offset = 0
    cursor = 0
    while cursor < len(lines):
        first = cursor
        number = len(records) + 1
        if (
            cursor + 6 >= len(lines)
            or values[cursor] != BOUNDARY
            or not values[cursor + 1].startswith(b"Timestamp: ")
            or not values[cursor + 2].startswith(b"Data Directory: ")
            or re.fullmatch(rb"Total Files: [0-9]+", values[cursor + 3]) is None
            or re.fullmatch(rb"Total Size: [0-9]+ bytes", values[cursor + 4]) is None
            or values[cursor + 5] != b"-" * 80
        ):
            raise ValueError(f"Malformed checksum-log framing at record {number}")
        directory = values[cursor + 2][len(b"Data Directory: "):]
        cursor += 6
        body_start = cursor
        while cursor < len(lines) and values[cursor] != BOUNDARY:
            cursor += 1
        if cursor == len(lines):
            raise ValueError(f"Truncated checksum-log record {number}")
        body = values[body_start:cursor]
        file_count = int(values[first + 3][len(b"Total Files: "):])
        if len(body) != file_count * 2 or any(
            re.fullmatch(rb".+ \([0-9]+ bytes\):", body[index]) is None
            or not body[index + 1].startswith(b"  SHA256: ")
            or len(body[index + 1]) <= len(b"  SHA256: ")
            for index in range(0, len(body), 2)
        ):
            raise ValueError(f"Incomplete checksum entries at record {number}")
        cursor += 1
        while cursor < len(lines) and values[cursor] == b"":
            cursor += 1
        start, end = offsets[first], offsets[cursor]
        block = data[start:end]
        disposition, rule = classify_directory(directory)
        output_range = None
        if disposition != "excluded_temporary":
            kept.append(block)
            output_range = [output_offset, output_offset + len(block)]
            output_offset += len(block)
        records.append({
            "record": number,
            "source_byte_range": [start, end],
            "source_line_range": [first + 1, cursor],
            "sha256": hashlib.sha256(block).hexdigest(),
            "disposition": disposition,
            "rule": rule,
            "output_byte_range": output_range,
        })
    derivative = b"".join(kept)
    excluded = sum(entry["disposition"] == "excluded_temporary" for entry in records)
    review = sum(entry["disposition"] == "retained_for_review" for entry in records)
    provenance = {
        "schema_version": 1,
        "rule_version": RULE_VERSION,
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "source_size_bytes": len(data),
        "derivative_sha256": hashlib.sha256(derivative).hexdigest(),
        "derivative_size_bytes": len(derivative),
        "range_convention": "byte ranges zero-based/end-exclusive; line ranges one-based/inclusive",
        "interpretation": "Retained records do not establish production-run provenance.",
        "counts": {
            "total": len(records),
            "excluded_temporary": excluded,
            "retained": len(records) - excluded,
            "retained_for_review": review,
        },
        "records": records,
    }
    return derivative, provenance


def publish_derivative(output: Path, data: bytes, provenance: dict[str, Any]) -> None:
    """Publish complete files exclusively; never replace an existing path.

    The pair is not an atomic transaction. If a concurrent creator wins after
    preflight, complete files already published are retained for inspection.
    """
    sidecar = output.with_name(output.name + ".provenance.json")
    if os.path.lexists(output) or os.path.lexists(sidecar):
        raise FileExistsError("Refusing existing derivative or provenance destination")
    with tempfile.TemporaryDirectory(prefix=".checksum-filter-", dir=output.parent) as staging:
        stage = Path(staging)
        staged_output = stage / "derivative"
        staged_provenance = stage / "provenance"
        staged_output.write_bytes(data)
        staged_provenance.write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n")
        # Hard-link publication is exclusive even if another writer creates a
        # destination after the preflight. Do not unlink published files on error.
        os.link(staged_provenance, sidecar)
        try:
            os.link(staged_output, output)
        except OSError as error:
            raise OSError(
                "Derivative publication failed; already published provenance was retained"
            ) from error


def main(argv: list[str] | None = None) -> int:
    """Print a read-only summary, or explicitly publish a new derivative pair."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, help="New derivative path; also creates .provenance.json")
    args = parser.parse_args(argv)
    try:
        data = read_snapshot(args.source)
        derivative, provenance = build_derivative(data)
        if args.output is not None:
            publish_derivative(args.output, derivative, provenance)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    summary = {key: value for key, value in provenance.items() if key != "records"}
    summary["published"] = args.output is not None
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
