"""Curated archive adoption preserves frozen and local bytes (#966)."""

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile

import pytest

from microgrowagents.utils.curated_inputs import install_curated_bundle
from scripts import setup_collaborator


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(root: Path) -> dict[str, bytes]:
    original = {
        "data/references/cofactors_metals_v1.txt": b"pinned historical table",
        "data/corrections/doi_corrections.yaml": b"pinned correction record",
    }
    private = "data/references/nd_pqq_precipitation_reference.yaml"
    derivative = "data/references/redacted/nd_pqq_precipitation_reference.redacted.yaml"
    record = "data/references/redacted/redaction.json"
    metadata = {"schema_version": 1, "public_originals": list(original), "notices": {
        "data/references/NOTICE.md": {
            "source_path": "provenance/curated_inputs/NOTICE.md",
            "sha256": _hash(b"per-file notices"), "size_bytes": len(b"per-file notices"),
        },
        "data/references/ERRATA.json": {
            "source_path": "provenance/curated_inputs/ERRATA.json",
            "sha256": _hash(b"[]"), "size_bytes": 2,
        },
    }, "files": {
        private: {"sha256": _hash(b"withheld original"), "status": "withheld",
                  "reason": "privacy", "derivative": {
                      "path": derivative, "sha256": _hash(b"redacted reference"),
                      "record_path": record, "record_sha256": _hash(b"hashes and keys"),
                  }},
    }}
    pins = {path: {"sha256": _hash(data), "size_bytes": len(data)} for path, data in original.items()}
    pins[private] = {"sha256": _hash(b"withheld original"), "size_bytes": len(b"withheld original")}
    root.mkdir(parents=True, exist_ok=True)
    (root / "input_data_manifest.json").write_text(json.dumps({"checksums": pins}))
    templates = root / "provenance/curated_inputs"
    templates.mkdir(parents=True)
    (root / "provenance/input_availability.json").write_text(json.dumps(metadata))
    (templates / "NOTICE.md").write_bytes(b"per-file notices")
    (templates / "ERRATA.json").write_bytes(b"[]")
    return {**original, derivative: b"redacted reference", record: b"hashes and keys",
            "data/references/NOTICE.md": b"per-file notices", "data/references/ERRATA.json": b"[]"}


def _archive(root: Path, payload: dict[str, bytes], extra: tarfile.TarInfo | None = None) -> Path:
    archive = root / "data/raw/curated_inputs.tar.gz"
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as stream:
        for name, data in payload.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            stream.addfile(entry, io.BytesIO(data))
        if extra is not None:
            stream.addfile(extra, io.BytesIO(b""))
    return archive


def _inventory(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_first_install_and_repeat_preserve_every_byte(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    before = _inventory(tmp_path)
    assert install_curated_bundle(archive, tmp_path) == len(payload)
    for relative, data in payload.items():
        assert (tmp_path / relative).read_bytes() == data
    for relative, data in before.items():
        assert (tmp_path / relative).read_bytes() == data
    times = {p: (tmp_path / p).stat().st_mtime_ns for p in payload}
    assert install_curated_bundle(archive, tmp_path) == 0
    assert times == {p: (tmp_path / p).stat().st_mtime_ns for p in payload}


def test_conflicting_existing_file_prevents_all_installation(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    target = tmp_path / "data/references/ERRATA.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"XX")  # Same size as the expected JSON; hashes must decide.
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError, match="differing"):
        install_curated_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


def test_drifted_archive_fails_before_writes(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    payload["data/references/ERRATA.json"] = b"!!"  # Same size, different hash.
    archive = _archive(tmp_path, payload)
    before = _inventory(tmp_path)
    with pytest.raises(ValueError, match="hash"):
        install_curated_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


def test_unknown_or_private_members_are_refused(tmp_path: Path) -> None:
    for index, name in enumerate(("data/references/nd_pqq_precipitation_reference.yaml",
                                  "data/references/ko_to_ec_map.tsv", "../outside", "/absolute")):
        root = tmp_path / str(index)
        payload = _fixture(root)
        payload[name] = b"not distributable"
        archive = _archive(root, payload)
        before = _inventory(root)
        with pytest.raises(ValueError, match="unexpected|unsafe"):
            install_curated_bundle(archive, root)
        assert _inventory(root) == before


def test_missing_and_duplicate_members_are_refused(tmp_path: Path) -> None:
    root = tmp_path / "missing"
    payload = _fixture(root)
    payload.pop("data/references/ERRATA.json")
    archive = _archive(root, payload)
    with pytest.raises(ValueError, match="missing"):
        install_curated_bundle(archive, root)
    root = tmp_path / "duplicate"
    payload = _fixture(root)
    duplicate = tarfile.TarInfo("data/references/ERRATA.json")
    archive = _archive(root, payload, duplicate)
    before = _inventory(root)
    with pytest.raises(ValueError, match="duplicate"):
        install_curated_bundle(archive, root)
    assert _inventory(root) == before


def test_links_and_directories_are_not_archive_payloads(tmp_path: Path) -> None:
    for index, kind in enumerate((tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE)):
        root = tmp_path / str(index)
        payload = _fixture(root)
        payload.pop("data/references/ERRATA.json")
        entry = tarfile.TarInfo("data/references/ERRATA.json")
        entry.type = kind
        entry.linkname = "retained-local-target"
        archive = _archive(root, payload, entry)
        before = _inventory(root)
        with pytest.raises(ValueError, match="regular"):
            install_curated_bundle(archive, root)
        assert _inventory(root) == before


def test_symlinked_destination_parent_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "install"
    payload = _fixture(root)
    archive = _archive(root, payload)
    retained = tmp_path / "retained"
    retained.mkdir()
    (root / "data/references").symlink_to(retained, target_is_directory=True)
    with pytest.raises(FileExistsError, match="symlink"):
        install_curated_bundle(archive, root)
    assert list(retained.iterdir()) == []


def test_concurrent_destination_is_not_overwritten(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    real_link = os.link
    created: list[Path] = []

    def concurrent_write(source: Path, target: Path) -> None:
        target.write_bytes(b"concurrent retained data")
        created.append(target)
        real_link(source, target)

    monkeypatch.setattr(os, "link", concurrent_write)
    with pytest.raises(FileExistsError):
        install_curated_bundle(archive, tmp_path)
    assert len(created) == 1
    assert created[0].read_bytes() == b"concurrent retained data"
    assert not list(tmp_path.rglob(".curated-input-*"))


def test_private_original_cannot_be_selected_for_installation(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    metadata_path = tmp_path / "provenance/input_availability.json"
    metadata = json.loads(metadata_path.read_text())
    metadata["public_originals"].append("data/references/nd_pqq_precipitation_reference.yaml")
    metadata_path.write_text(json.dumps(metadata))
    archive = _archive(tmp_path, payload)
    with pytest.raises(ValueError, match="unavailable|withheld"):
        install_curated_bundle(archive, tmp_path)


def test_changed_tracked_notice_requires_explicit_distribution_pin(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    changed = b"changed terms"
    (tmp_path / "provenance/curated_inputs/NOTICE.md").write_bytes(changed)
    payload["data/references/NOTICE.md"] = changed
    archive = _archive(tmp_path, payload)
    before = _inventory(tmp_path)
    with pytest.raises(ValueError, match="template hash"):
        install_curated_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


def test_oversized_member_is_refused_before_reading_payload(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    payload.pop("data/references/ERRATA.json")
    entry = tarfile.TarInfo("data/references/ERRATA.json")
    entry.size = 1024 * 1024 * 1024
    archive = tmp_path / "data/raw/curated_inputs.tar.gz"
    archive.parent.mkdir(parents=True)
    with gzip.open(archive, "wb") as stream:
        # A real tar header claiming a large payload must be rejected before
        # attempting to read it; no large allocation is needed for this fixture.
        stream.write(entry.tobuf() + b"\0" * 1024)
    before = _inventory(tmp_path)
    with pytest.raises(ValueError, match="size bound"):
        install_curated_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


def test_setup_extractor_uses_the_guarded_curated_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", archive.parent)
    monkeypatch.setattr(setup_collaborator, "TARBALL_DESTINATIONS", {})
    monkeypatch.setattr(setup_collaborator, "SINGLE_FILE_DESTINATIONS", {})
    assert setup_collaborator.extract_tarballs() == 1
    assert setup_collaborator.extract_tarballs() == 0
    assert all((tmp_path / path).read_bytes() == data for path, data in payload.items())
