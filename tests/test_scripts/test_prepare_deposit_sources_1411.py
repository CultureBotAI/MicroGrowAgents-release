"""#1411/#1412: deterministic source locators, metadata joins and real race fixtures."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import prepare_deposit_sources_1411 as prepare

PREFIX = "data/experimental/dbtl2/"
TRAINING = "outputs/round3_recommendations/art_dbtl3/art_training_dbtl12.csv"


def write_json(path: Path, value: dict) -> Path:
    path.write_text(json.dumps(value, sort_keys=True) + "\n")
    return path


@pytest.fixture
def case(tmp_path: Path) -> dict:
    items = []
    for path, group, acquisition in [
        ("data/raw/graph.tsv", "kg_sources", "data/raw/download/graph.tsv"),
        ("data/cache/index.npz", "kg_caches", "data/cache/index.npz"),
        (PREFIX + "plate/read.csv", "round3_collection", PREFIX + "plate/read.csv"),
        ("data/round2/input.csv", "round2_collection", "data/round2/input.csv"),
        ("data/redacted/derivation.json", "redaction_records", "data/redacted/derivation.json"),
        ("outputs/art/result.csv", "art_artifacts", "outputs/art/result.csv"),
        (TRAINING, "art_artifacts", TRAINING),
    ]:
        items.append({"repository_path": path, "group": group, "acquisition_path": acquisition,
                      "sha256": hashlib.sha256(path.encode()).hexdigest(), "size_bytes": 12})
    candidate = write_json(tmp_path / "candidate.json", {
        "payload_items": items, "excluded_originals": [{"repository_path": "data/private.csv"}],
        "totals": {"file_count": len(items)},
    })
    locations = {
        name: {"root": str(tmp_path / name), "source_commit": "a" * 40 if name != "round3" else None,
               "ownership_evidence": f"receipt/{name}.json"}
        for name in ("acceptance", "tracked", "protected_cache", "round3")
    }
    manifest = {"checksums": {PREFIX + "plate/read.csv": {
        "sha256": items[2]["sha256"], "size_bytes": 12}}}
    receipt = {
        "root": {"id": "root", "title": "dbtl2"},
        "folders": [
            {"id": "root", "path": "", "tool_status": "fulfilled", "files": [
                {"id": "plate", "title": "plate", "file_or_folder": "folder"},
                {"id": "extra", "title": ".DS_Store", "file_or_folder": "file", "size": "6"}]},
            {"id": "plate", "path": "plate", "tool_status": "fulfilled", "files": [
                {"id": "file", "title": "read.csv", "file_or_folder": "file", "size": "12",
                 "mime_type": "text/csv"}]},
        ],
        "selected_files": [{
            "path": "plate/read.csv", "parent_id": "plate",
            "listed": {"id": "file", "title": "read.csv", "size": "12", "mime_type": "text/csv"},
            "metadata": {"id": "file", "title": "read.csv", "size": "12",
                         "mime_type": "text/csv", "parent_ids": ["plate"]},
            "revisions": {"fileId": "file", "currentRevisionId": "rev-1", "nextPageToken": None,
                          "revisions": [{"id": "rev-1", "size": "12", "originalFilename": "read.csv",
                                         "mimeType": "text/csv", "modifiedTime": "2026-10-13T00:00:00Z"}]},
        }],
    }
    return {"tmp": tmp_path, "candidate": candidate, "items": items, "locations": locations,
            "manifest": manifest, "receipt": receipt}


def test_source_map_routes_every_candidate_without_requiring_payloads(case: dict) -> None:
    result = prepare.build_source_map(case["candidate"], case["locations"])
    assert result["candidate_sha256"] == hashlib.sha256(case["candidate"].read_bytes()).hexdigest()
    assert set(result["files"]) == {item["repository_path"] for item in case["items"]}
    assert result["files"]["data/raw/graph.tsv"]["relative_path"] == "data/raw/download/graph.tsv"
    assert result["files"][TRAINING]["relative_path"] == (
        "provenance/prediction_error_supplement/inputs/art_training_740.csv")
    assert result["files"][TRAINING]["root"] == case["locations"]["tracked"]["root"]
    assert result["files"]["data/cache/index.npz"]["root"] == case["locations"]["protected_cache"]["root"]
    assert result["files"][PREFIX + "plate/read.csv"]["root"] == case["locations"]["round3"]["root"]
    assert result["files"][PREFIX + "plate/read.csv"]["source_commit"] is None
    assert not any(Path(x["root"]).exists() for x in result["files"].values())
    assert result == prepare.build_source_map(case["candidate"], case["locations"])


@pytest.mark.parametrize("change", ["duplicate", "unknown_group", "traversal", "excluded", "count"])
def test_bad_candidate_refuses_source_map(case: dict, change: str) -> None:
    data = json.loads(case["candidate"].read_text())
    if change == "duplicate":
        data["payload_items"].append(copy.deepcopy(data["payload_items"][0]))
        data["totals"]["file_count"] += 1
    elif change == "unknown_group":
        data["payload_items"][0]["group"] = "new_unreviewed_group"
    elif change == "traversal":
        data["payload_items"][0]["acquisition_path"] = "data/../private.csv"
    elif change == "excluded":
        data["payload_items"][0]["repository_path"] = "data/private.csv"
    else:
        data["totals"]["file_count"] += 1
    write_json(case["candidate"], data)
    with pytest.raises(ValueError):
        prepare.build_source_map(case["candidate"], case["locations"])


@pytest.mark.parametrize("field,value", [
    ("root", "relative"), ("root", "/tmp/root/../elsewhere"),
    ("source_commit", "abc"), ("ownership_evidence", ""),
])
def test_invalid_locations_refuse(case: dict, field: str, value: str) -> None:
    case["locations"]["acceptance"][field] = value
    with pytest.raises(ValueError):
        prepare.build_source_map(case["candidate"], case["locations"])


def test_drive_join_reports_locators_and_extra_file_without_claiming_hash_match(case: dict) -> None:
    result = prepare.join_drive_metadata(case["candidate"], case["manifest"], case["receipt"])
    assert result["metadata_complete"] is True
    assert result["payload_verification"] == "not_performed"
    assert result["matched_count"] == 1
    entry = result["files"][PREFIX + "plate/read.csv"]
    assert entry["file_id"] == "file"
    assert entry["revision_id"] == "rev-1"
    assert entry["expected_sha256"] == case["manifest"]["checksums"][PREFIX + "plate/read.csv"]["sha256"]
    assert result["unselected_paths"] == [".DS_Store"]
    assert result == prepare.join_drive_metadata(case["candidate"], case["manifest"], case["receipt"])


@pytest.mark.parametrize("change", [
    "missing", "duplicate_path", "size", "parent", "name", "revision", "revision_size",
    "pagination", "manifest_pin", "unbound_folder", "folder_failed", "listed_id", "unlisted_file",
])
def test_drive_join_refuses_ambiguous_or_conflicting_metadata(case: dict, change: str) -> None:
    receipt = case["receipt"]
    row = receipt["selected_files"][0]
    if change == "missing":
        receipt["selected_files"].clear()
    elif change == "duplicate_path":
        receipt["selected_files"].append(copy.deepcopy(row))
    elif change == "size":
        row["metadata"]["size"] = "13"
    elif change == "parent":
        row["metadata"]["parent_ids"] = ["sibling"]
    elif change == "name":
        row["metadata"]["title"] = "other.csv"
    elif change == "revision":
        row["revisions"]["currentRevisionId"] = "not-listed"
    elif change == "revision_size":
        row["revisions"]["revisions"][0]["size"] = "13"
    elif change == "pagination":
        row["revisions"]["nextPageToken"] = "more"
    elif change == "manifest_pin":
        case["manifest"]["checksums"][PREFIX + "plate/read.csv"]["sha256"] = "b" * 64
    elif change == "unbound_folder":
        receipt["folders"][0]["files"] = []
    elif change == "folder_failed":
        receipt["folders"][1]["tool_status"] = "rejected"
    elif change == "listed_id":
        row["listed"]["id"] = "other"
    else:
        receipt["folders"][1]["files"] = []
    with pytest.raises(ValueError):
        prepare.join_drive_metadata(case["candidate"], case["manifest"], receipt)


def test_cli_is_exclusive_and_keeps_pending_sources_in_full_map(case: dict) -> None:
    locations = write_json(case["tmp"] / "locations.json", case["locations"])
    output = case["tmp"] / "source-map.json"
    args = ["map", "--candidate", str(case["candidate"]), "--locations", str(locations),
            "--output", str(output)]
    assert prepare.main(args) == 0
    before = output.read_bytes()
    assert len(json.loads(before)["files"]) == len(case["items"])
    assert prepare.main(args) == 1
    assert output.read_bytes() == before


@pytest.mark.parametrize("read_method", ["read_text", "read_bytes"])
def test_candidate_identity_and_routing_use_same_read_buffer(
    case: dict, monkeypatch: pytest.MonkeyPatch, read_method: str,
) -> None:
    candidate = case["candidate"]
    original = candidate.read_bytes()
    changed = json.loads(original)
    changed["payload_items"][0]["group"] = "kg_caches"
    replacement = json.dumps(changed).encode()
    original_read = getattr(Path, read_method)
    replaced = False

    def replacing_read(path: Path, *args, **kwargs):
        nonlocal replaced
        result = original_read(path, *args, **kwargs)
        if path == candidate and not replaced:
            replaced = True
            candidate.write_bytes(replacement)
        return result

    monkeypatch.setattr(Path, read_method, replacing_read)
    result = prepare.build_source_map(candidate, case["locations"])
    assert result["candidate_sha256"] == hashlib.sha256(original).hexdigest()
    assert result["files"]["data/raw/graph.tsv"]["root"] == case["locations"]["acceptance"]["root"]


@pytest.mark.parametrize("change", ["directory", "selected", "empty", "missing"])
def test_drive_join_requires_consistent_nonempty_mime_types(case: dict, change: str) -> None:
    row = case["receipt"]["selected_files"][0]
    if change == "directory":
        case["receipt"]["folders"][1]["files"][0]["mime_type"] = "text/plain"
    elif change == "selected":
        row["listed"]["mime_type"] = "text/plain"
    elif change == "empty":
        row["metadata"]["mime_type"] = ""
        row["revisions"]["revisions"][0]["mimeType"] = ""
    else:
        del case["receipt"]["folders"][1]["files"][0]["mime_type"]
    with pytest.raises(ValueError):
        prepare.join_drive_metadata(case["candidate"], case["manifest"], case["receipt"])

