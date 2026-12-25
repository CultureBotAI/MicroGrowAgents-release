"""#1411/#1419: the full-stage verifier reports every missing, mismatched or hidden entry."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.adhoc import verify_full_stage_1411 as verifier


@pytest.fixture
def stage(tmp_path: Path) -> dict:
    root = tmp_path / "stage"
    payloads = {"repository_files/a.csv": b"a\n", "repository_files/d/b.csv": b"bb\n"}
    items = []
    for path, payload in payloads.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(payload)
        items.append({"deposit_path": path, "sha256": hashlib.sha256(payload).hexdigest(),
                      "size_bytes": len(payload)})
    (root / ".deposit-binding.json").write_text("{}")
    (root / ".deposit-scratch").mkdir()
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"payload_items": items}))
    return {"root": root, "candidate": candidate, "items": items}


def test_clean_stage_is_clear(stage: dict) -> None:
    report = verifier.verify(stage["candidate"], stage["root"])
    assert report["clear"] and report["verified_count"] == 2


@pytest.mark.parametrize("damage", ["missing", "mismatch", "unlisted", "symlink", "scratch"])
def test_each_problem_is_reported(stage: dict, damage: str) -> None:
    root = stage["root"]
    if damage == "missing":
        (root / "repository_files/a.csv").unlink()
    elif damage == "mismatch":
        (root / "repository_files/a.csv").write_bytes(b"z\n")
    elif damage == "unlisted":
        (root / "repository_files/extra.csv").write_bytes(b"x")
    elif damage == "symlink":
        (root / "repository_files/link").symlink_to(root / "repository_files/a.csv")
    else:
        (root / ".deposit-scratch/leftover").write_bytes(b"x")
    report = verifier.verify(stage["candidate"], root)
    assert not report["clear"]


def test_unreadable_directory_is_not_silently_skipped(stage: dict) -> None:
    """os.walk errors must surface instead of yielding a false clear (#1419 F6)."""
    hidden = stage["root"] / "repository_files/hidden"
    hidden.mkdir()
    (hidden / "stray.csv").write_bytes(b"x")
    hidden.chmod(0)
    try:
        with pytest.raises(OSError):
            verifier.verify(stage["candidate"], stage["root"])
    finally:
        hidden.chmod(0o755)


def test_duplicate_candidate_paths_are_reported(stage: dict) -> None:
    """Duplicate deposit paths must not collapse into one entry (#1419 F6)."""
    items = stage["items"] + [stage["items"][0]]
    stage["candidate"].write_text(json.dumps({"payload_items": items}))
    report = verifier.verify(stage["candidate"], stage["root"])
    assert not report["clear"] and report["problems"]["duplicate"]
    assert report["candidate_count"] == 3
