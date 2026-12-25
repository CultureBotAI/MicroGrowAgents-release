"""Separate sidecar and privacy-view bundles preserve authoritative pins (#984, #1072)."""

import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
from typing import Callable

import pytest
import yaml

from microgrowagents.utils import frozen_distribution as bundles
from scripts import setup_collaborator
from tests.release_tree import stripped_count


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(root: Path, mode: str) -> tuple[dict[str, bytes], Path, str]:
    root.mkdir(parents=True, exist_ok=True)
    base = root / "provenance/frozen_distribution"
    base.mkdir(parents=True)
    original = "data/experimental/round2_validation/48well/private.xlsx"
    (root / "frozen_baseline.json").write_text(json.dumps({"entities": {
        "ent:private": {"path": original, "sha256": _hash(b"private original")},
    }}))
    view = "data/redacted/frozen/view.xlsx"
    record = "data/redacted/frozen/derivation.json"
    public = {view: b"scientific view", record: b'{"redacted_keys": ["metadata.author"]}'}
    (base / "availability.json").write_text(json.dumps({"schema_version": 1, "files": {
        original: {"sha256": _hash(b"private original"), "status": "withheld",
                   "reason": "Privacy.", "derivative": {
                       "path": view, "sha256": _hash(public[view]),
                       "record_path": record, "record_sha256": _hash(public[record]),
                   }},
    }}))
    sidecars = {"data/experimental/round2_validation/48well/plate_map.csv": b"well,condition\nA1,1\n",
                "data/experimental/round2_validation/48well/.source_commit": b"recorded commit\n"}
    (root / "round2_primary_data_manifest.json").write_text(json.dumps({"checksums": {
        name: {"sha256": _hash(data), "size_bytes": len(data)}
        for name, data in {**sidecars, original: b"private original"}.items()
    }}))
    payload = sidecars if mode == "primary" else public
    metadata = base / ("round2_primary_manifest.json" if mode == "primary" else "redacted_manifest.json")
    metadata.write_text(json.dumps({"schema_version": 1, "archive": {}, "members":
        list(payload) if mode == "primary" else [
            {"path": name, "size_bytes": len(data)} for name, data in payload.items()]}))
    archive_name = "round2_primary_sidecars.tar.gz" if mode == "primary" else "frozen_redacted_views.tar.gz"
    return payload, metadata, archive_name


def _archive(root: Path, metadata: Path, name: str, payload: dict[str, bytes],
             extra: tarfile.TarInfo | None = None) -> Path:
    archive = root / "data/raw" / name
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as stream:
        for path, content in payload.items():
            entry = tarfile.TarInfo(path)
            entry.size = len(content)
            stream.addfile(entry, io.BytesIO(content))
        if extra is not None:
            stream.addfile(extra, io.BytesIO(b""))
    document = json.loads(metadata.read_text())
    document["archive"] = {"sha256": _hash(archive.read_bytes()), "size_bytes": archive.stat().st_size}
    metadata.write_text(json.dumps(document))
    return archive


def _installer(mode: str) -> Callable[[Path, Path], int]:
    return bundles.install_primary_sidecars if mode == "primary" else bundles.install_redacted_views


def _inventory(root: Path) -> dict[str, bytes | None]:
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
            for p in root.rglob("*")}


@pytest.mark.parametrize("mode", ["primary", "redacted"])
def test_install_and_repeat_keep_authoritative_pins_and_matching_mtimes(tmp_path: Path, mode: str) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    archive = _archive(tmp_path, metadata, name, payload)
    protected = {p: p.read_bytes() for p in (tmp_path / "frozen_baseline.json",
        tmp_path / "round2_primary_data_manifest.json", metadata.with_name("availability.json"))}
    assert _installer(mode)(archive, tmp_path) == 2
    assert all((tmp_path / p).read_bytes() == data for p, data in payload.items())
    times = {p: (tmp_path / p).stat().st_mtime_ns for p in payload}
    assert _installer(mode)(archive, tmp_path) == 0
    assert times == {p: (tmp_path / p).stat().st_mtime_ns for p in payload}
    assert all(p.read_bytes() == value for p, value in protected.items())
    assert not (tmp_path / "data/experimental/round2_validation/48well/private.xlsx").exists()


@pytest.mark.parametrize("mode", ["primary", "redacted"])
@pytest.mark.parametrize("kind", ["payload", "compressed", "missing", "duplicate", "unlisted",
                                 "symlink", "directory", "traversal"])
def test_invalid_bundle_changes_no_destination(tmp_path: Path, mode: str, kind: str) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    extra = None
    first = next(iter(payload))
    if kind == "payload":
        payload[first] = b"x" * len(payload[first])
    elif kind == "missing":
        payload.pop(first)
    elif kind in {"duplicate", "symlink", "directory"}:
        extra = tarfile.TarInfo(first)
        extra.type = {"duplicate": tarfile.REGTYPE, "symlink": tarfile.SYMTYPE,
                      "directory": tarfile.DIRTYPE}[kind]
        extra.linkname = "elsewhere"
        if kind != "duplicate":
            payload.pop(first)
    elif kind in {"unlisted", "traversal"}:
        payload["data/unlisted" if kind == "unlisted" else "../escape"] = b"unexpected"
    archive = _archive(tmp_path, metadata, name, payload, extra)
    if kind == "compressed":
        archive.write_bytes(archive.read_bytes() + b"changed")
    before = _inventory(tmp_path)
    with pytest.raises(ValueError):
        _installer(mode)(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("mode", ["primary", "redacted"])
def test_conflicting_existing_member_refuses_before_install(tmp_path: Path, mode: str) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    archive = _archive(tmp_path, metadata, name, payload)
    target = tmp_path / list(payload)[-1]
    target.parent.mkdir(parents=True)
    target.write_bytes(b"local bytes")
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError):
        _installer(mode)(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("mode", ["primary", "redacted"])
def test_symlink_destination_is_not_followed(tmp_path: Path, mode: str) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    archive = _archive(tmp_path, metadata, name, payload)
    target = tmp_path / next(iter(payload))
    target.parent.mkdir(parents=True)
    target.symlink_to(tmp_path / "absent")
    with pytest.raises(FileExistsError):
        _installer(mode)(archive, tmp_path)
    assert target.is_symlink()
    assert not (tmp_path / "absent").exists()


@pytest.mark.parametrize("mode", ["primary", "redacted"])
def test_late_concurrent_target_is_preserved(tmp_path: Path, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    archive = _archive(tmp_path, metadata, name, payload)
    target = tmp_path / list(payload)[-1]
    original_link = os.link
    calls = 0

    def concurrent(source: str, destination: str, **kwargs: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            target.write_bytes(b"concurrent user content")
        original_link(source, destination, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", concurrent)
    with pytest.raises(FileExistsError):
        _installer(mode)(archive, tmp_path)
    assert target.read_bytes() == b"concurrent user content"
    assert (tmp_path / next(iter(payload))).read_bytes() == next(iter(payload.values()))


@pytest.mark.parametrize("mode", ["primary", "redacted"])
@pytest.mark.parametrize("kind", ["unknown", "duplicate", "private", "bad_pin"])
def test_invalid_selection_cannot_publish_originals(tmp_path: Path, mode: str, kind: str) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    archive = _archive(tmp_path, metadata, name, payload)
    document = json.loads(metadata.read_text())
    private = "data/experimental/round2_validation/48well/private.xlsx"
    if kind == "bad_pin":
        pinpath = tmp_path / ("round2_primary_data_manifest.json" if mode == "primary" else "frozen_baseline.json")
        pins = json.loads(pinpath.read_text())
        if mode == "primary":
            pins["checksums"][next(iter(payload))]["sha256"] = "0" * 64
        else:
            pins["entities"]["ent:private"]["sha256"] = "0" * 64
        pinpath.write_text(json.dumps(pins))
    elif kind == "duplicate":
        document["members"].append(document["members"][0])
    elif mode == "primary":
        document["members"].append(private if kind == "private" else "data/unrecorded")
    else:
        document["members"].append({"path": private if kind == "private" else "data/redacted/frozen/unknown",
                                    "size_bytes": 0})
    metadata.write_text(json.dumps(document))
    before = _inventory(tmp_path)
    with pytest.raises(ValueError):
        _installer(mode)(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("mode", ["primary", "redacted"])
def test_project_extraction_uses_guarded_installers(tmp_path: Path, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    payload, metadata, name = _fixture(tmp_path, mode)
    _archive(tmp_path, metadata, name, payload)
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", tmp_path / "data/raw")
    assert setup_collaborator.extract_tarballs() == 1
    assert all((tmp_path / p).read_bytes() == data for p, data in payload.items())
    assert setup_collaborator.extract_tarballs() == 0


def test_real_contracts_bind_only_recorded_public_members() -> None:
    root = Path(__file__).resolve().parents[1]
    _, primary = bundles.primary_contract(root)
    _, views = bundles.redacted_contract(root)
    assert len(primary) == 7
    # The public clean tree ships the views manifest without the redacted index (#1759).
    removed = stripped_count("provenance/frozen_distribution/redacted_manifest.json", root)
    assert removed in (0, 1)
    assert len(views) == 4 - removed
    assert all(name.startswith("data/experimental/round2_validation/48well/") for name in primary)
    assert all(name.startswith("data/redacted/frozen/") for name in views)
    policy = json.loads((root / "provenance/frozen_distribution/availability.json").read_text())
    assert not (set(primary) | set(views)) & set(policy["files"])
    assert "data/redacted/frozen/derivation.json" in views


def test_uploaded_sidecar_entry_matches_the_pinned_archive() -> None:
    root = Path(__file__).resolve().parents[1]
    entries = yaml.safe_load((root / "download_ber_cmm_am1.yaml").read_text())
    matches = [entry for entry in entries if entry.get("local_name") == "round2_primary_sidecars.tar.gz"]
    assert matches == [{"url": "gdrive:withheld-1602-25-not-public",
                        "local_name": "round2_primary_sidecars.tar.gz"}]
    pin = json.loads((root / "provenance/frozen_distribution/round2_primary_manifest.json").read_text())["archive"]
    assert pin == {"sha256": "2df6c0b5f6529c56baa2819df387faf677d5e276351390a2dc68c8c44e6ecbe3",
                   "size_bytes": 34823}


def test_uploaded_redacted_entry_matches_separate_view_archive() -> None:
    root = Path(__file__).resolve().parents[1]
    entries = yaml.safe_load((root / "download_ber_cmm_am1.yaml").read_text())
    matches = [entry for entry in entries if entry.get("local_name") == "frozen_redacted_views.tar.gz"]
    assert matches == [{"url": "gdrive:withheld-1602-33-not-public",
                        "local_name": "frozen_redacted_views.tar.gz"}]
    pin = json.loads((root / "provenance/frozen_distribution/redacted_manifest.json").read_text())["archive"]
    assert pin == {"sha256": "50ac863c74ceb3f6e644f5c48db46b7d0def3c470d815433523169356ba33c0e",
                   "size_bytes": 311737}
