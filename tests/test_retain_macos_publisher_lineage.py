"""Fail closed when retaining macOS publisher and OpenMP source evidence."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location("retain_mac", Path(__file__).parents[1] / "scripts/adhoc/retain_macos_publisher_lineage_20261019.py")
assert SPEC is not None and SPEC.loader is not None
retain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(retain)


def test_retrieval_retention_checks_actual_payload_status_and_url(tmp_path: Path) -> None:
    payload = b"primary evidence"
    (tmp_path / "payload.txt").write_bytes(payload)
    row = {"url": "https://example.invalid/source", "http_status": 200, "file": "payload.txt", "sha256": retain.sha(payload), "bytes": len(payload)}
    (tmp_path / "receipt.json").write_text(json.dumps({"retrieval": row}))
    assert retain.retrieved(tmp_path, "payload.txt", row["url"])[0] == payload
    with pytest.raises(ValueError, match="URL"):
        retain.retrieved(tmp_path, "payload.txt", "https://different.invalid/source")
    (tmp_path / "payload.txt").write_bytes(b"changed")
    with pytest.raises(ValueError, match="payload"):
        retain.retrieved(tmp_path, "payload.txt", row["url"])


def test_portable_records_reject_private_paths_instead_of_rewriting_evidence() -> None:
    with pytest.raises(ValueError, match="private"):
        retain.portable_json({"command": "/Users/private/example"})
    assert b'"runtime"' in retain.portable_json({"runtime": "/usr/lib/libSystem.B.dylib"})


def test_source_claims_are_bound_to_actual_patch_and_license_bytes() -> None:
    package = {"info/recipe/parent/darwin_arm64.patch": b"actual patch", "info/licenses/LICENSE.txt": b"source terms"}
    source = {retain.SOURCE_ROOT + "LICENSE.txt": b"source terms"}
    record = {"declared_patch": {"path": "info/recipe/parent/darwin_arm64.patch", "sha256": "0" * 64},
              "license_binding": {}}
    with pytest.raises(ValueError, match="patch"):
        retain.check_source_claims(record, source, package)
    record["declared_patch"]["sha256"] = retain.sha(b"actual patch")
    with pytest.raises(ValueError, match="license"):
        retain.check_source_claims(record, source, package)
