#!/usr/bin/env python3
"""#1411/#1412, 2026-10-13: join candidate pins to Drive metadata and local locators.

Inputs are the reviewed candidate, explicit source-location receipts, Round-3 manifest,
and saved Drive metadata. Outputs are exclusive JSON metadata files. No payload is read,
hashed, acquired, altered, or certified by this helper.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any

PREFIX = "data/experimental/dbtl2/"
TRAINING = "outputs/round3_recommendations/art_dbtl3/art_training_dbtl12.csv"
TRAINING_COPY = "provenance/prediction_error_supplement/inputs/art_training_740.csv"
ACCEPTANCE_GROUPS = {"kg_sources", "round2_collection", "redaction_records", "art_artifacts"}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _parse_json(raw: bytes, path: Path) -> dict[str, Any]:
    result = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(result, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return result


def read_json(path: Path) -> dict[str, Any]:
    """Read metadata only and reject ambiguous duplicate keys."""
    return _parse_json(path.read_bytes(), path)


def _path(value: Any) -> str:
    if (not isinstance(value, str) or not value or "\\" in value
            or value.startswith("/") or any(p in {"", ".", ".."} for p in value.split("/"))):
        raise ValueError(f"Noncanonical relative path: {value!r}")
    return value


def _nonempty(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing {label}")
    return value


def _size(value: Any) -> int:
    if isinstance(value, bool) or not re.fullmatch(r"\d+", str(value)):
        raise ValueError(f"Invalid byte size: {value!r}")
    return int(value)


def _candidate(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    data = _parse_json(raw, path)
    items = data.get("payload_items")
    if not isinstance(items, list) or not items:
        raise ValueError("Candidate has no payload items")
    seen: set[str] = set()
    excluded = {item["repository_path"] for item in data.get("excluded_originals", [])}
    for item in items:
        name = _path(item.get("repository_path"))
        _path(item.get("acquisition_path"))
        if name in seen or name in excluded:
            raise ValueError(f"Duplicate or excluded candidate path: {name}")
        seen.add(name)
        if not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))):
            raise ValueError(f"Invalid SHA256 pin: {name}")
        _size(item.get("size_bytes"))
    if data.get("totals", {}).get("file_count") != len(items):
        raise ValueError("Candidate file count disagrees with its items")
    return data, hashlib.sha256(raw).hexdigest()


def _location(value: dict[str, Any]) -> dict[str, Any]:
    root = _nonempty(value.get("root"), "source root")
    if not Path(root).is_absolute() or str(Path(root)) != root or any(
        part in {".", ".."} for part in root.split("/")[1:]
    ):
        raise ValueError(f"Source root must be canonical and absolute: {root}")
    commit = value.get("source_commit")
    if commit is not None and not re.fullmatch(r"[0-9a-f]{40}", str(commit)):
        raise ValueError("Source commit must be a full lowercase Git SHA or null")
    return {"root": root, "source_commit": commit,
            "ownership_evidence": _nonempty(value.get("ownership_evidence"), "ownership evidence")}


def build_source_map(candidate_path: Path, locations: dict[str, Any]) -> dict[str, Any]:
    """Predeclare every source, including pending acquisition, without reading payloads."""
    candidate, digest = _candidate(candidate_path)
    required = {"acceptance", "tracked", "protected_cache", "round3"}
    if set(locations) != required:
        raise ValueError(f"Source locations must be exactly {sorted(required)}")
    checked = {name: _location(locations[name]) for name in sorted(required)}
    files: dict[str, Any] = {}
    for item in candidate["payload_items"]:
        name, group = item["repository_path"], item["group"]
        relative = item["acquisition_path"]
        if name == TRAINING:
            if group != "art_artifacts":
                raise ValueError("Tracked training-copy exception has an unexpected group")
            location, relative = "tracked", TRAINING_COPY
        elif group == "kg_caches":
            location = "protected_cache"
        elif group == "round3_collection":
            if not name.startswith(PREFIX) or relative != name:
                raise ValueError(f"Unexpected Round-3 path: {name}")
            location = "round3"
        elif group in ACCEPTANCE_GROUPS:
            location = "acceptance"
        else:
            raise ValueError(f"Unreviewed source group: {group}")
        files[name] = {**checked[location], "relative_path": relative}
    return {"schema_version": 1, "candidate_sha256": digest, "files": dict(sorted(files.items()))}


def _folder_index(receipt: dict[str, Any]) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    folders = receipt.get("folders", [])
    by_path: dict[str, dict[str, Any]] = {}
    ids: set[str] = set()
    for folder in folders:
        path = folder["path"]
        if path:
            _path(path)
        if path in by_path or folder["id"] in ids or folder.get("tool_status") != "fulfilled":
            raise ValueError("Duplicate or unsuccessful folder listing")
        by_path[path] = folder
        ids.add(folder["id"])
    if "" not in by_path or by_path[""]["id"] != receipt["root"]["id"]:
        raise ValueError("Root folder is not bound to the receipt")
    listed: dict[str, dict[str, Any]] = {}
    listed_ids: set[str] = set()
    for path, folder in by_path.items():
        for item in folder["files"]:
            title = _path(item["title"])
            if "/" in title:
                raise ValueError("Drive item name contains a path separator")
            full = f"{path}/{title}" if path else title
            if full in listed or item["id"] in listed_ids:
                raise ValueError(f"Duplicate Drive path or ID: {full}")
            listed[full] = item
            listed_ids.add(item["id"])
            if item.get("file_or_folder") == "folder" and (
                full not in by_path or by_path[full]["id"] != item["id"]
            ):
                raise ValueError(f"Untraversed child folder: {full}")
    for path, folder in by_path.items():
        if path and (path not in listed or listed[path]["id"] != folder["id"]
                     or listed[path].get("file_or_folder") != "folder"):
            raise ValueError(f"Folder has no matching parent listing: {path}")
    return {path: folder["id"] for path, folder in by_path.items()}, listed


def join_drive_metadata(
    candidate_path: Path, manifest: dict[str, Any], receipt: dict[str, Any],
) -> dict[str, Any]:
    """Bind exact paths, sizes, parent chains and revisions; do not claim byte identity."""
    candidate, digest = _candidate(candidate_path)
    expected = {item["repository_path"]: item for item in candidate["payload_items"]
                if item["group"] == "round3_collection"}
    pins = manifest.get("checksums", {})
    if not expected or set(expected) != set(pins):
        raise ValueError("Candidate and Round-3 manifest scopes differ")
    folder_ids, listed = _folder_index(receipt)
    observed: dict[str, dict[str, Any]] = {}
    file_ids: set[str] = set()
    for row in receipt.get("selected_files", []):
        relative = _path(row["path"])
        name = PREFIX + relative
        file_id = _nonempty(row["metadata"].get("id"), "file ID")
        if name in observed or file_id in file_ids:
            raise ValueError(f"Duplicate selected path or ID: {name}")
        observed[name] = row
        file_ids.add(file_id)
    if set(observed) != set(expected):
        raise ValueError("Selected Drive paths do not match the complete candidate scope")
    matched: dict[str, Any] = {}
    for name, item in sorted(expected.items()):
        pin, row = pins[name], observed[name]
        if (pin["sha256"], _size(pin["size_bytes"])) != (item["sha256"], _size(item["size_bytes"])):
            raise ValueError(f"Candidate and manifest pins differ: {name}")
        relative = name.removeprefix(PREFIX)
        path = PurePosixPath(relative)
        parent_path = "" if str(path.parent) == "." else str(path.parent)
        parent = folder_ids.get(parent_path)
        meta, revs = row["metadata"], row["revisions"]
        file_id = meta["id"]
        mime_type = _nonempty(meta.get("mime_type"), "file MIME type")
        directory_entry = listed.get(relative, {})
        if (not parent or row["parent_id"] != parent or meta.get("parent_ids") != [parent]
                or directory_entry.get("file_or_folder") != "file"):
            raise ValueError(f"File parent chain is not bound: {name}")
        for entry in (directory_entry, row["listed"], meta):
            if (entry.get("id") != file_id or entry.get("title") != path.name
                    or _size(entry.get("size")) != _size(pin["size_bytes"])
                    or _nonempty(entry.get("mime_type"), "listing MIME type") != mime_type):
                raise ValueError(f"Conflicting file identity, name, size or type: {name}")
        if revs.get("fileId") != file_id or revs.get("nextPageToken"):
            raise ValueError(f"Incomplete revision metadata: {name}")
        revision_id = _nonempty(revs.get("currentRevisionId"), "current revision ID")
        revisions = revs.get("revisions", [])
        revision_ids = [rev.get("id") for rev in revisions]
        if len(set(revision_ids)) != len(revision_ids):
            raise ValueError(f"Duplicate revision: {name}")
        current = [rev for rev in revisions if rev.get("id") == revision_id]
        if len(current) != 1:
            raise ValueError(f"Current revision is not recorded: {name}")
        revision = current[0]
        if (_size(revision.get("size")) != _size(pin["size_bytes"])
                or revision.get("originalFilename") != path.name
                or revision.get("mimeType") != mime_type):
            raise ValueError(f"Revision name, size or type differs: {name}")
        matched[name] = {
            "file_id": file_id, "revision_id": revision_id, "parent_id": parent,
            "relative_drive_path": relative, "mime_type": meta["mime_type"],
            "observed_size_bytes": _size(meta["size"]), "expected_size_bytes": _size(pin["size_bytes"]),
            "expected_sha256": pin["sha256"], "modified_time": meta.get("modified_time"),
            "revision_modified_time": revision.get("modifiedTime"),
        }
    extra = sorted(path for path, entry in listed.items()
                   if entry.get("file_or_folder") == "file" and PREFIX + path not in expected)
    return {"schema_version": 1, "candidate_sha256": digest,
            "authorized_root_id": receipt["root"]["id"], "metadata_complete": True,
            "matched_count": len(matched), "payload_verification": "not_performed",
            "files": matched, "unselected_paths": extra}


def main(argv: list[str] | None = None) -> int:
    """Write a new source map or metadata join, refusing any existing output."""
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    mapping = subs.add_parser("map")
    mapping.add_argument("--locations", type=Path, required=True)
    joining = subs.add_parser("join")
    joining.add_argument("--manifest", type=Path, required=True)
    joining.add_argument("--metadata", type=Path, required=True)
    for sub in (mapping, joining):
        sub.add_argument("--candidate", type=Path, required=True)
        sub.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "map":
            result = build_source_map(args.candidate, read_json(args.locations))
        else:
            result = join_drive_metadata(args.candidate, read_json(args.manifest), read_json(args.metadata))
        with args.output.open("x") as stream:
            stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Source preparation refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

