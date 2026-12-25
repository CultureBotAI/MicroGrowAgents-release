"""Independently compare the #1462 shard-format delta; 2026-10-19.

Inputs: previously reviewed logical JSON, new packet and producer source.
Output: a new scratch review JSON with exact hashes and scoped differences.
No candidate execution, source modification, network access or licence election.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

OLD_SHA256 = "c3555d94af7201e267bd7e7f0e6db7649636c4b29ba57f8c9304ec08afc08e30"


def digest(raw: bytes) -> str:
    """Hash exact bytes without platform-dependent normalization."""
    return hashlib.sha256(raw).hexdigest()


def serialized(value: Any) -> bytes:
    """Match the declared reviewed logical-JSON serialization."""
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode()


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Refuse duplicate object keys rather than silently selecting one."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def read_regular(path: Path) -> bytes:
    """Read a regular file without following any symlink ancestor."""
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError("symlink input refused")
    if not path.is_file():
        raise ValueError("regular input required")
    return path.read_bytes()


def object_from(raw: bytes) -> dict[str, Any]:
    """Parse a JSON object with duplicate-key rejection."""
    result = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(result, dict):
        raise ValueError("JSON object required")
    return result


def compare(old: Path, packet: Path, producer: Path) -> dict[str, Any]:
    """Reconstruct independently and allow only the producer fingerprint delta."""
    old_raw = read_regular(old)
    if digest(old_raw) != OLD_SHA256:
        raise ValueError("old matrix differs from reviewed logical artifact")
    previous = object_from(old_raw)
    index_raw = read_regular(packet / "matrix.json")
    index = object_from(index_raw)
    if (
        index.get("schema_version") != 1
        or index.get("encoding") != "component-material-matrix-json-shards-v1"
        or set(index) != {"schema_version", "encoding", "logical_matrix_sha256", "fields"}
    ):
        raise ValueError("unexpected shard index contract")
    rebuilt: dict[str, Any] = {}
    payloads = {"matrix.json": index_raw, "MATRIX.md": read_regular(packet / "MATRIX.md")}
    for key, encoding in index["fields"].items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key):
            raise ValueError("invalid logical field name")
        if set(encoding) == {"inline"}:
            rebuilt[key] = encoding["inline"]
            continue
        if set(encoding) != {"rows", "shards"}:
            raise ValueError("invalid field descriptor")
        rows = []
        for ordinal, entry in enumerate(encoding["shards"], 1):
            name = f"shards/{key}-{ordinal:04d}.json"
            if entry["path"] != name or name in payloads:
                raise ValueError("noncanonical or duplicate shard")
            raw = read_regular(packet / name)
            if len(raw) > 1024 * 1024 or (
                digest(raw) != entry["sha256"] or len(raw) != entry["bytes"]
            ):
                raise ValueError("shard size/hash mismatch")
            value = object_from(raw)
            if set(value) != {"rows"} or not isinstance(value["rows"], list):
                raise ValueError("invalid shard rows")
            if len(value["rows"]) != entry["rows"]:
                raise ValueError("shard row count mismatch")
            rows.extend(value["rows"])
            payloads[name] = raw
        if len(rows) != encoding["rows"]:
            raise ValueError("field row count mismatch")
        rebuilt[key] = rows
    logical_raw = serialized(rebuilt)
    if digest(logical_raw) != index["logical_matrix_sha256"]:
        raise ValueError("reconstructed logical hash mismatch")
    producer_sha = digest(read_regular(producer))
    if rebuilt.get("generator_sha256") != producer_sha:
        raise ValueError("producer fingerprint mismatch")
    differences = sorted(
        key for key in previous.keys() | rebuilt.keys()
        if previous.get(key) != rebuilt.get(key)
    )
    if differences != ["generator_sha256"] or previous.keys() != rebuilt.keys():
        raise ValueError(f"unexpected logical changes: {differences}")
    receipt_raw = read_regular(packet / "receipt.json")
    receipt = object_from(receipt_raw)
    expected_files = {
        name: {"bytes": len(raw), "sha256": digest(raw)}
        for name, raw in payloads.items()
    }
    if receipt["files"] != expected_files or receipt["generator_sha256"] != producer_sha:
        raise ValueError("receipt does not bind exact packet")
    actual_files = set()
    for path in packet.rglob("*"):
        if path.is_symlink():
            raise ValueError("packet symlink refused")
        if path.is_file():
            actual_files.add(path.relative_to(packet).as_posix())
    if actual_files != set(payloads) | {"receipt.json"}:
        raise ValueError("unexpected packet file inventory")
    return {
        "issue": 1462,
        "scope": "Independent storage-format comparison; source/grant review not repeated.",
        "old_logical_sha256": OLD_SHA256,
        "new_logical_sha256": digest(logical_raw),
        "new_index_sha256": digest(index_raw),
        "new_receipt_sha256": digest(receipt_raw),
        "new_generator_sha256": producer_sha,
        "reviewer_sha256": digest(Path(__file__).read_bytes()),
        "allowed_changed_logical_fields": differences,
        "all_other_logical_fields_equal": True,
        "verified_packet_files": len(actual_files),
        "verified_shards": len(payloads) - 2,
        "largest_shard_bytes": max(
            len(raw) for name, raw in payloads.items() if name.startswith("shards/")
        ),
        "candidate_executed": False,
    }


def main() -> None:
    """Save a new review result after checking the entire fixed-format delta."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", required=True, type=Path)
    parser.add_argument("--packet", required=True, type=Path)
    parser.add_argument("--producer", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = compare(args.old, args.packet, args.producer)
    for component in (args.output, *args.output.parents):
        if component.is_symlink():
            raise ValueError("output symlink refused")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as output:
        output.write(serialized(result))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
