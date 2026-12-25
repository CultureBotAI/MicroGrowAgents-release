#!/usr/bin/env python3
# Purpose: test whether offline header verification independently binds notice text.
# Inputs: retained #1457 header packet and its offline verifier in an owned worktree.
# Outputs: new copied packet and JSON mutation receipt. Issue #1468; date 2026-10-19.
"""Read original evidence and mutate only a new review copy; execute no candidate code."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path
from typing import Any


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def review(worktree: Path, output: Path, recovered_root: Path | None = None) -> dict[str, Any]:
    """Replace one notice while preserving all external source-record identities."""
    output.mkdir(parents=True, exist_ok=False)
    original = worktree / "provenance/license_audit/20261019/header-crosswalk"
    copied = output / "packet"
    shutil.copytree(original, copied)
    source = worktree / "scripts/adhoc/verify_header_crosswalk_20261019.py"
    spec = importlib.util.spec_from_file_location("header_verifier_review", source)
    assert spec is not None and spec.loader is not None
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    record_path = copied / "crosswalk.json.gz"
    record = json.loads(gzip.decompress(record_path.read_bytes()))
    source_check: dict[str, Any] | None = None
    if recovered_root is not None:
        module.verify_packet(worktree, original)
        checked_headers = 0
        checked_blocks = 0
        for row in record["headers"]:
            if "recovered_file" not in row:
                assert row["status"] == "package-symlink-unresolved"
                continue
            location = row["recovered_file"]
            source_file = module.producer.safe_path(recovered_root, location["path"])
            full = module.producer.read_bound(source_file, row["recovered_sha256"])
            assert len(full) == row["bytes"]
            assert module.producer.notice_evidence(full) == row["file_notice_evidence"]
            for block in row["file_notice_evidence"]["blocks"]:
                excerpt = full[block["start_byte"]:block["end_byte_exclusive"]]
                assert excerpt == (original / block["notice_file"]).read_bytes()
                assert digest(excerpt) == block["sha256"]
                checked_blocks += 1
            checked_headers += 1
        fields = ("path", "recovered_sha256", "historical_sha256", "recovered_file", "file_notice_evidence")
        extracts = [{key: row[key] for key in fields if key in row}
                    for row in sorted(record["headers"], key=lambda item: item["path"])]
        fingerprint = digest(json.dumps(extracts, sort_keys=True, separators=(",", ":")).encode())
        assert fingerprint == module.REVIEWED_EXTRACTIONS_SHA256
        source_check = {
            "recovered_headers_rehashed": checked_headers,
            "literal_excerpt_occurrences_rechecked": checked_blocks,
            "whole_header_classification_matches": True,
            "reviewed_extraction_fingerprint": fingerprint,
        }
    usages: dict[str, int] = {}
    for row in record["headers"]:
        for block in row["file_notice_evidence"]["blocks"]:
            name = block["notice_file"]
            usages[name] = usages.get(name, 0) + 1
    selected = next(row for row in record["headers"]
                    if len(row["file_notice_evidence"]["blocks"]) == 1
                    and row["file_notice_evidence"]["blocks"][0]["bytes"] >= 80
                    and usages[row["file_notice_evidence"]["blocks"][0]["notice_file"]] == 1)
    block = selected["file_notice_evidence"]["blocks"][0]
    old_name = block["notice_file"]
    old_bytes = (copied / old_name).read_bytes()
    prefix = b"/* SPDX-License-Identifier: MIT"
    suffix = b"*/"
    newlines = old_bytes.count(b"\n")
    padding = len(old_bytes) - len(prefix) - len(suffix) - newlines
    assert padding >= 0
    fake = prefix + b"\n" * newlines + b" " * padding + suffix
    fake_sha = digest(fake)
    new_name = "notices/" + fake_sha + ".txt"
    (copied / new_name).write_bytes(fake)
    (copied / old_name).unlink()
    classification = module.producer.notice_evidence(fake)
    block.update(sha256=fake_sha, notice_file=new_name)
    for key in ("spdx_expressions_as_written", "observed_text_markers"):
        block[key] = classification["blocks"][0][key]
    selected["file_notice_evidence"]["spdx_expressions_as_written"] = classification["spdx_expressions_as_written"]
    expanded = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
    compressed = gzip.compress(expanded, mtime=0)
    record_path.write_bytes(compressed)
    index_path = copied / "index.json"
    index = json.loads(index_path.read_text())
    for entry in index["files"]:
        if entry["path"] == old_name:
            entry.update(path=new_name, sha256=fake_sha, bytes=len(fake))
        elif entry["path"] == "crosswalk.json.gz":
            entry.update(sha256=digest(compressed), bytes=len(compressed))
    index["crosswalk_uncompressed_sha256"] = digest(expanded)
    index_path.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    result: dict[str, Any] = {
        "helper_sha256": digest(source.read_bytes()),
        "original_index_sha256": digest((original / "index.json").read_bytes()),
        "historical_header_path": selected["path"],
        "unchanged_recovered_header_sha256": selected["recovered_sha256"],
        "original_notice_sha256": digest(old_bytes),
        "mutated_notice_sha256": fake_sha,
        "mutation": "replace literal notice with invented SPDX statement; rehash packet-local transport records only",
        "source_record_files_changed": False,
        "canonical_source_byte_review": source_check,
    }
    try:
        result["verifier_summary"] = module.verify_packet(worktree, copied)
        result["accepted"] = True
    except (ValueError, KeyError, AssertionError) as exc:
        result.update(accepted=False, error_type=type(exc).__name__, error=str(exc))
    (output / "review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--recovered-root", type=Path)
    args = parser.parse_args()
    print(json.dumps(review(args.worktree, args.output, args.recovered_root), sort_keys=True))


if __name__ == "__main__":
    main()
