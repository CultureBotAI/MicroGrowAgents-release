"""Validate an explicitly chosen shared-drive upload parent before writes (#1037)."""

from pathlib import Path
import sys
from typing import Any

import pytest

from scripts import upload_to_gdrive as uploader


PARENT = "requested-parent"
DRIVE = "intended-shared-drive"
FOLDER_MIME = "application/vnd.google-apps.folder"


class Reply:
    def __init__(self, response: dict[str, Any] | Exception):
        self.response = response

    def execute(self) -> dict[str, Any]:
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class DriveStub:
    """The external API boundary; exercise the actual uploader orchestration."""

    def __init__(self):
        self.parent: dict[str, Any] | Exception = {
            "id": PARENT, "mimeType": FOLDER_MIME, "driveId": DRIVE,
            "trashed": False, "capabilities": {"canAddChildren": True},
        }
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def files(self):
        return self

    def get(self, **kwargs):
        self.calls.append(("get", kwargs))
        return Reply(self.parent)

    def list(self, **kwargs):
        self.calls.append(("list", kwargs))
        return Reply({"files": []})

    def create(self, **kwargs):
        self.calls.append(("create", kwargs))
        return Reply({"id": f"new-folder-{len(self.calls)}"})


@pytest.fixture
def harness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = tmp_path / "repository"
    root.mkdir()
    drive = DriveStub()

    def authenticate():
        drive.calls.append(("authenticate", {}))
        return drive

    monkeypatch.setattr(uploader, "REPO_ROOT", root)
    monkeypatch.setattr(uploader, "get_drive_service", authenticate)
    return root, drive


def _argv(monkeypatch: pytest.MonkeyPatch, *args: str) -> None:
    monkeypatch.setattr(sys, "argv", ["upload_to_gdrive.py", *args])


def test_wrong_drive_refuses_before_folder_or_local_output_creation(harness, monkeypatch):
    root, drive = harness
    drive.parent["driveId"] = "wrong-drive"
    _argv(monkeypatch, "--parent-folder-id", PARENT, "--shared-drive-id", DRIVE)

    with pytest.raises(ValueError, match="shared drive"):
        uploader.main()

    assert [name for name, _ in drive.calls] == ["authenticate", "get"]
    assert not list(root.iterdir())


@pytest.mark.parametrize("args", [
    [], ["--parent-folder-id", PARENT], ["--shared-drive-id", DRIVE],
    ["--parent-folder-id", " ", "--shared-drive-id", DRIVE],
    ["--parent-folder-id", PARENT, "--shared-drive-id", " "],
])
def test_explicit_nonempty_destination_is_required_before_authentication(
    harness, monkeypatch, args,
):
    root, drive = harness
    _argv(monkeypatch, *args)
    with pytest.raises(SystemExit) as raised:
        uploader.main()
    assert raised.value.code == 2
    assert drive.calls == []
    assert not list(root.iterdir())


@pytest.mark.parametrize("changes", [
    {"id": "another-parent"},
    {"mimeType": "application/octet-stream"},
    {"driveId": None},
    {"trashed": True},
    {"capabilities": {"canAddChildren": False}},
    {"capabilities": {}},
])
def test_invalid_parent_metadata_refuses_before_any_write(harness, monkeypatch, changes):
    root, drive = harness
    drive.parent.update(changes)
    _argv(monkeypatch, "--parent-folder-id", PARENT, "--shared-drive-id", DRIVE)
    with pytest.raises((ValueError, PermissionError)):
        uploader.main()
    assert [name for name, _ in drive.calls] == ["authenticate", "get"]
    assert not list(root.iterdir())


def test_parent_metadata_failure_never_falls_through_to_upload(harness, monkeypatch):
    root, drive = harness
    drive.parent = RuntimeError("metadata unavailable")
    _argv(monkeypatch, "--parent-folder-id", PARENT, "--shared-drive-id", DRIVE)
    with pytest.raises(RuntimeError, match="metadata unavailable"):
        uploader.main()
    assert [name for name, _ in drive.calls] == ["authenticate", "get"]
    assert not list(root.iterdir())


def test_validated_parent_is_the_parent_used_by_the_real_folder_workflow(harness, monkeypatch):
    root, drive = harness
    _argv(monkeypatch, "--parent-folder-id", PARENT, "--shared-drive-id", DRIVE)
    assert uploader.main() == {}
    assert [name for name, _ in drive.calls[:2]] == ["authenticate", "get"]
    query = drive.calls[1][1]
    assert query["fileId"] == PARENT
    assert query["supportsAllDrives"] is True
    assert all(field in query["fields"] for field in ("driveId", "mimeType", "trashed", "canAddChildren"))
    creates = [kwargs for name, kwargs in drive.calls if name == "create"]
    assert len(creates) == 7
    assert creates[0]["body"]["parents"] == [PARENT]
    assert all(kwargs["supportsAllDrives"] is True for kwargs in creates)
    assert (root / "outputs/recommendations/gdrive_file_ids.json").read_text() == "{}"
