"""The trial records' archive: the same bytes each time, labelled, and nowhere in the public tree."""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
from typing import Any
import zipfile

import pytest

from scripts.adhoc import archive_trial_records_20261204 as archive
from tests import test_trial_record

record = test_trial_record.record  # The fixture: an invented record that passes the record check.


@pytest.fixture
def records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, record: dict[str, Any]) -> Path:
    """The invented record, under three names."""
    monkeypatch.setattr(archive, "FOLDERS", {"codex_fault_trials": 3})
    folder = tmp_path / "records/codex_fault_trials"
    folder.mkdir(parents=True)
    for number in range(3):
        (folder / f"trial_{number}.json").write_text(json.dumps(record), encoding="utf-8")
    return tmp_path / "records"


def test_the_same_records_give_the_same_bytes(records: Path) -> None:
    first = archive.pack(archive.members(records))
    for path in records.rglob("*.json"):
        os.utime(path, (1, 1))
        path.chmod(0o600)
    assert archive.pack(dict(reversed(archive.members(records).items()))) == first


def test_the_archive_is_stored_uncompressed_and_says_what_it_holds(records: Path) -> None:
    """Uncompressed, so that a scan of the archive's bytes also reads the records."""
    data = archive.pack(archive.members(records))
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        assert {info.compress_type for info in packed.infolist()} == {zipfile.ZIP_STORED}
        assert len(packed.namelist()) == 4
        readme = packed.read("README.txt").decode("utf-8")
    assert "written by an AI model" in readme and "not covered by the project's CC BY 4.0 data licence" in readme
    assert next(records.rglob("*.json")).read_bytes() in data


def test_a_missing_or_a_failing_record_is_refused(records: Path, record: dict[str, Any]) -> None:
    path = next(records.rglob("*.json"))
    path.write_text(json.dumps({**record, "input": {**record["input"], "task": "another task"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="fail"):
        archive.members(records)
    path.unlink()
    with pytest.raises(ValueError, match="expected"):
        archive.members(records)


def test_a_record_in_a_tree_is_found_by_name_and_by_content(records: Path, tmp_path: Path) -> None:
    held = archive.pack(archive.members(records))
    tree = tmp_path / "tree"
    (tree / "sub").mkdir(parents=True)
    (tree / "sub" / "unrelated.txt").write_text("text", encoding="utf-8")
    assert archive.found_in(tree, held) == []
    (tree / "renamed.txt").write_bytes((records / "codex_fault_trials/trial_1.json").read_bytes())
    (tree / "trial_0.json").write_text("other content", encoding="utf-8")
    (tree / "copy.bin").write_bytes(held)
    assert archive.found_in(tree, held) == ["copy.bin", "renamed.txt", "trial_0.json"]
    assert hashlib.sha256(held).hexdigest() == hashlib.sha256((tree / "copy.bin").read_bytes()).hexdigest()
