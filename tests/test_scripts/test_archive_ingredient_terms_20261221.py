"""The archive of the ingredient tables' terms: tracked files, the same bytes each time."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import zipfile
from pathlib import Path

import pytest

from scripts.adhoc import archive_ingredient_terms_20261221 as archive

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    """A copy of the tracked members under another root."""
    for name in archive.MEMBERS:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / name, tmp_path / name)
    return tmp_path


def test_the_members_are_the_licence_record_the_label_and_the_citation_updates() -> None:
    assert archive.LICENCE in archive.MEMBERS and archive.LABEL in archive.MEMBERS
    updates = sorted(
        path.relative_to(REPO_ROOT).as_posix() for path in (REPO_ROOT / archive.UPDATES).iterdir()
    )
    assert len(updates) == 5
    assert sorted(archive.MEMBERS) == sorted([archive.LICENCE, archive.LABEL, *updates])


def test_the_same_files_give_the_same_bytes(copy: Path) -> None:
    first = archive.pack(REPO_ROOT)
    for name in archive.MEMBERS:
        os.utime(copy / name, (1, 1))
        (copy / name).chmod(0o600)
    assert archive.pack(copy) == first


def test_the_archive_is_stored_uncompressed_under_repository_paths() -> None:
    """Uncompressed, so that a scan of the archive's bytes also reads its files."""
    data = archive.pack(REPO_ROOT)
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        assert {info.compress_type for info in packed.infolist()} == {zipfile.ZIP_STORED}
        assert packed.namelist() == [archive.README_NAME, *sorted(archive.MEMBERS)]
        for name in archive.MEMBERS:
            assert packed.read(name) == (REPO_ROOT / name).read_bytes()
        readme = packed.read(archive.README_NAME).decode("utf-8")
    assert "CC BY 4.0" in readme and "drafted by an AI model" in readme
    for name in archive.MEMBERS:
        assert name in readme


def test_the_readme_repeats_what_the_licence_record_decides() -> None:
    licence = json.loads((REPO_ROOT / archive.LICENCE).read_text(encoding="utf-8"))
    assert licence["licence"] == "CC-BY-4.0" and licence["decided_on"] in archive.README
    assert licence["label"] == archive.LABEL
    for row in licence["applies_to"]:
        if row["deposit_member"]:
            assert row["deposit_member"] in archive.README


def test_a_changed_or_a_missing_member_is_reported(copy: Path) -> None:
    data = archive.pack(REPO_ROOT)
    assert archive.differs(data, copy) == []
    (copy / archive.LICENCE).write_text("{}", encoding="utf-8")
    assert archive.differs(data, copy) == [archive.LICENCE]
    (copy / archive.LABEL).unlink()
    with pytest.raises(FileNotFoundError):
        archive.pack(copy)


def test_main_writes_only_to_an_absent_path_and_checks(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "out/terms.zip"
    assert archive.main(["pack", "--output", str(output)]) == 0
    data = output.read_bytes()
    assert hashlib.sha256(data).hexdigest() in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        archive.main(["pack", "--output", str(output)])
    assert archive.main(["check", "--archive", str(output)]) == 0
    output.write_bytes(data + b"x")
    assert archive.main(["check", "--archive", str(output)]) == 1
