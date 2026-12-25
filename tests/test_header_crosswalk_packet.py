"""Offline integrity and semantic coverage of the retained #1457 header packet."""

from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[1]
PACKET = ROOT / "provenance/license_audit/20261019/header-crosswalk"
SPEC = importlib.util.spec_from_file_location(
    "verify_header_crosswalk", ROOT / "scripts/adhoc/verify_header_crosswalk_20261019.py"
)
assert SPEC is not None and SPEC.loader is not None
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def rebind(packet: Path, name: str, raw: bytes) -> None:
    """Update transport hashes so semantic tampering cannot hide behind a checksum test."""
    (packet / name).write_bytes(raw)
    index_path = packet / "index.json"
    index = json.loads(index_path.read_text())
    for entry in index["files"]:
        if entry["path"] == name:
            entry.update(sha256=digest(raw), bytes=len(raw))
    if name == "crosswalk.json.gz":
        index["crosswalk_uncompressed_sha256"] = digest(gzip.decompress(raw))
    index_path.write_text(json.dumps(index))


def replace_record(packet: Path, record: dict[str, Any]) -> None:
    rebind(packet, "crosswalk.json.gz", gzip.compress(json.dumps(record).encode(), mtime=0))


def test_committed_header_packet_verifies_without_recovered_source_archives() -> None:
    result = verifier.verify_packet(ROOT, PACKET)
    assert result["selected_header_records"] == 474
    assert result["compiled_objects_outside_shared_input_lists"]["scipy"] == 175


@pytest.mark.parametrize("mutation", ["missing", "unlisted", "bytes", "helper"])
def test_packet_integrity_rejects_missing_unlisted_or_altered_material(
    tmp_path: Path, mutation: str,
) -> None:
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    if mutation == "missing":
        next((packet / "notices").iterdir()).unlink()
    elif mutation == "unlisted":
        (packet / "notices/unlisted.txt").write_text("unreviewed material")
    elif mutation == "bytes":
        (packet / "summary.json").write_text("{}")
    else:
        index = json.loads((packet / "index.json").read_text())
        index["helper_sha256"] = "0" * 64
        (packet / "index.json").write_text(json.dumps(index))
    with pytest.raises(ValueError):
        verifier.verify_packet(ROOT, packet)


@pytest.mark.parametrize("mutation", ["summary", "header_join", "object_coverage", "notice_range"])
def test_self_consistent_transport_hashes_do_not_hide_semantic_tampering(
    tmp_path: Path, mutation: str,
) -> None:
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    record = json.loads(gzip.decompress((packet / "crosswalk.json.gz").read_bytes()))
    if mutation == "summary":
        record["summary"]["selected_header_records"] -= 1
        rebind(packet, "summary.json", json.dumps(record["summary"]).encode())
    elif mutation == "header_join":
        record["headers"][0]["joins"][0]["compiled_object_refs"].pop()
    elif mutation == "object_coverage":
        record["objects"]["scipy"].pop(next(iter(record["objects"]["scipy"])))
    else:
        record["headers"][0]["file_notice_evidence"]["blocks"][0]["end_byte_exclusive"] += 1
    replace_record(packet, record)
    with pytest.raises(ValueError):
        verifier.verify_packet(ROOT, packet)


def test_invented_notice_cannot_replace_reviewed_extraction_from_same_header(tmp_path: Path) -> None:
    packet = tmp_path / "packet"
    shutil.copytree(PACKET, packet)
    record = json.loads(gzip.decompress((packet / "crosswalk.json.gz").read_bytes()))
    original_header_hash = record["headers"][0]["recovered_sha256"]
    invented = b"/* SPDX-License-Identifier: MIT\nPermission fabricated for a negative test. */"
    fabricated = verifier.producer.notice_evidence(invented)
    record["headers"][0]["file_notice_evidence"] = fabricated
    notice = fabricated["blocks"][0]["notice_file"]
    (packet / notice).write_bytes(invented)
    index = json.loads((packet / "index.json").read_text())
    index["files"].append({"path": notice, "bytes": len(invented), "sha256": digest(invented)})
    used = {block["notice_file"] for row in record["headers"] for block in row["file_notice_evidence"]["blocks"]}
    removed = [entry for entry in index["files"] if entry["path"].startswith("notices/") and entry["path"] not in used]
    for entry in removed:
        (packet / entry["path"]).unlink()
        index["files"].remove(entry)
    (packet / "index.json").write_text(json.dumps(index))
    record["summary"]["unique_notice_excerpts"] = len(used)
    rebind(packet, "summary.json", json.dumps(record["summary"]).encode())
    replace_record(packet, record)
    assert record["headers"][0]["recovered_sha256"] == original_header_hash
    with pytest.raises(ValueError, match="reviewed extraction"):
        verifier.verify_packet(ROOT, packet)
