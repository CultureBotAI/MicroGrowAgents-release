"""Frozen supporting-artifact installation preserves pins and local files (#984)."""

import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
from typing import BinaryIO

import pytest
import yaml

from microgrowagents.utils.frozen_distribution import install_frozen_bundle
from microgrowagents.utils import frozen_distribution
from scripts import setup_collaborator
from tests.release_tree import stripped_count


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(root: Path) -> dict[str, bytes]:
    """Use real tiny archive members and a separately trusted baseline."""
    payload = {"data/recovery/request.txt": b"retained request",
               "outputs/analysis/result.csv": b"x,y\n1,2\n"}
    root.mkdir(parents=True, exist_ok=True)
    entities = {f"ent:{i}": {"path": path, "sha256": _hash(value)}
                for i, (path, value) in enumerate(payload.items())}
    (root / "frozen_baseline.json").write_text(json.dumps({"entities": entities}))
    metadata = {"schema_version": 1, "archive": {}, "members": [
        {"entity_id": f"ent:{i}", "size_bytes": len(value)}
        for i, value in enumerate(payload.values())]}
    target = root / "provenance/frozen_distribution/manifest.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(metadata))
    target.with_name("notices.json").write_text(json.dumps({"schema_version": 1, "notices": []}))
    return payload


def _archive(root: Path, payload: dict[str, bytes], extra: tarfile.TarInfo | None = None) -> Path:
    archive = root / "data/raw/frozen_supporting_artifacts.tar.gz"
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as stream:
        for name, data in payload.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            stream.addfile(entry, io.BytesIO(data))
        if extra is not None:
            stream.addfile(extra, io.BytesIO(b""))
    manifest = root / "provenance/frozen_distribution/manifest.json"
    metadata = json.loads(manifest.read_text())
    metadata["archive"] = {"local_name": archive.name, "sha256": _hash(archive.read_bytes()),
                           "size_bytes": archive.stat().st_size}
    manifest.write_text(json.dumps(metadata))
    return archive


def _inventory(root: Path) -> dict[str, bytes | None]:
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
            for p in root.rglob("*")}


def test_install_and_repeat_preserve_pins_and_mtime(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    baseline = (tmp_path / "frozen_baseline.json").read_bytes()
    assert install_frozen_bundle(archive, tmp_path) == 2
    assert all((tmp_path / path).read_bytes() == value for path, value in payload.items())
    times = {path: (tmp_path / path).stat().st_mtime_ns for path in payload}
    assert install_frozen_bundle(archive, tmp_path) == 0
    assert times == {path: (tmp_path / path).stat().st_mtime_ns for path in payload}
    assert (tmp_path / "frozen_baseline.json").read_bytes() == baseline


def test_conflicting_file_refuses_entire_install_before_writes(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    target = tmp_path / list(payload)[-1]
    target.parent.mkdir(parents=True)
    target.write_bytes(b"different bytes")
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError, match="differing"):
        install_frozen_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("kind", ["payload", "compressed", "missing", "duplicate", "unlisted",
                                "traversal", "absolute", "directory", "symlink", "hardlink"])
def test_malformed_archive_creates_no_outputs(tmp_path: Path, kind: str) -> None:
    payload = _fixture(tmp_path)
    extra = None
    if kind == "payload":
        payload[next(iter(payload))] = b"x" * len(next(iter(payload.values())))
    elif kind == "missing":
        payload.pop(next(iter(payload)))
    elif kind in {"duplicate", "directory", "symlink", "hardlink"}:
        extra = tarfile.TarInfo(next(iter(payload)))
        extra.type = {"duplicate": tarfile.REGTYPE, "directory": tarfile.DIRTYPE,
                      "symlink": tarfile.SYMTYPE, "hardlink": tarfile.LNKTYPE}[kind]
        extra.linkname = "elsewhere"
        if kind != "duplicate":
            payload.pop(extra.name)
    elif kind in {"unlisted", "traversal", "absolute"}:
        payload[{"unlisted": "outputs/unlisted", "traversal": "../escape",
                 "absolute": "/escape"}[kind]] = b"not selected"
    archive = _archive(tmp_path, payload, extra)
    if kind == "compressed":
        archive.write_bytes(archive.read_bytes() + b"drift")
    before = _inventory(tmp_path)
    with pytest.raises(ValueError):
        install_frozen_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("kind", ["parent", "target", "root", "archive"])
def test_symlinks_are_refused_without_external_writes(tmp_path: Path, kind: str) -> None:
    root = tmp_path / "root"
    payload = _fixture(root)
    archive = _archive(root, payload)
    outside = tmp_path / "outside"
    outside.mkdir()
    if kind == "parent":
        (root / "outputs").symlink_to(outside, target_is_directory=True)
    elif kind == "target":
        target = root / list(payload)[-1]
        target.parent.mkdir(parents=True)
        target.symlink_to(outside / "absent")
    elif kind == "root":
        alias = tmp_path / "alias"
        alias.symlink_to(root, target_is_directory=True)
        root = alias
    else:
        alias = archive.with_name("alias.tar.gz")
        alias.symlink_to(archive)
        archive = alias
    with pytest.raises(FileExistsError, match="symlink"):
        install_frozen_bundle(archive, root)
    assert not list(outside.iterdir())


def test_concurrent_target_and_already_published_prefix_are_retained(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    original_link = os.link
    calls = 0

    def race(source: str, target: str, **kwargs: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            (tmp_path / list(payload)[-1]).write_bytes(b"concurrent edit")
        original_link(source, target, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", race)
    with pytest.raises(FileExistsError):
        install_frozen_bundle(archive, tmp_path)
    assert (tmp_path / list(payload)[-1]).read_bytes() == b"concurrent edit"
    assert (tmp_path / next(iter(payload))).read_bytes() == next(iter(payload.values()))


def test_parent_swap_cannot_write_outside_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "root"
    payload = _fixture(root)
    archive = _archive(root, payload)
    outside = tmp_path / "outside"
    outside.mkdir()
    original_link = os.link

    def race(source: str, target: str, **kwargs: object) -> None:
        parent = root / "data/recovery"
        parent.rename(root / "data/retained")
        parent.symlink_to(outside, target_is_directory=True)
        original_link(source, target, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", race)
    with pytest.raises(FileExistsError, match="symlink|changed"):
        install_frozen_bundle(archive, root)
    assert not list(outside.iterdir())
    assert (root / "data/retained/request.txt").read_bytes() == next(iter(payload.values()))


def test_project_extraction_dispatches_exact_archive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _fixture(tmp_path)
    _archive(tmp_path, payload)
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", tmp_path / "data/raw")
    assert setup_collaborator.extract_tarballs() == 1
    assert setup_collaborator.extract_tarballs() == 0
    assert all((tmp_path / path).read_bytes() == value for path, value in payload.items())


@pytest.mark.parametrize("kind", ["unknown", "duplicate", "wrong_pin", "unsafe", "parent_conflict",
                                "shape", "oversized"])
def test_bad_trusted_contract_fails_before_outputs(tmp_path: Path, kind: str) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    manifest = tmp_path / "provenance/frozen_distribution/manifest.json"
    metadata = json.loads(manifest.read_text())
    baseline = tmp_path / "frozen_baseline.json"
    frozen = json.loads(baseline.read_text())
    if kind == "unknown":
        metadata["members"][0]["entity_id"] = "ent:missing"
    elif kind == "duplicate":
        metadata["members"].append(metadata["members"][0])
    elif kind == "wrong_pin":
        frozen["entities"]["ent:0"]["sha256"] = "0" * 64
    elif kind == "unsafe":
        frozen["entities"]["ent:0"]["path"] = "frozen_baseline.json"
    elif kind == "parent_conflict":
        frozen["entities"]["ent:1"]["path"] = "data/recovery/request.txt/child"
    elif kind == "shape":
        metadata["members"] = None
    else:
        metadata["members"][0]["size_bytes"] = 100 * 1024 * 1024
    manifest.write_text(json.dumps(metadata))
    baseline.write_text(json.dumps(frozen))
    before = _inventory(tmp_path)
    with pytest.raises(ValueError):
        install_frozen_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before


def test_late_failure_preserves_concurrent_edit_of_installed_prefix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    original_link = os.link
    calls = 0

    def race(source: str, target: str, **kwargs: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            (tmp_path / next(iter(payload))).write_bytes(b"new user bytes")
        original_link(source, target, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", race)
    with pytest.raises(FileExistsError, match="differing"):
        install_frozen_bundle(archive, tmp_path)
    assert (tmp_path / next(iter(payload))).read_bytes() == b"new user bytes"
    assert (tmp_path / list(payload)[-1]).read_bytes() == list(payload.values())[-1]


def test_selected_entity_pins_are_derived_from_unmodified_baseline() -> None:
    from microgrowagents.utils.frozen_distribution import _contract

    root = Path(__file__).resolve().parents[1]
    original = (root / "frozen_baseline.json").read_bytes()
    _, members = _contract(root)
    # The public clean tree ships this manifest without the ART members whose files are not in
    # the release, and records how many it removed (#1759): four since the earlier ART run's
    # cross-validated metrics left the release (#1805), three before.
    removed = stripped_count("provenance/frozen_distribution/manifest.json", root)
    assert removed in (0, 4)
    assert len(members) == 20 - removed
    assert "data/references/nd_pqq_precipitation_reference.yaml" not in members
    assert "data/experimental/round2_validation/48well/05222026_top5_media_dbtl1.xlsx" not in members
    assert "outputs/round3_recommendations/art_dbtl3/ARTIFACTS_INDEX.md" not in members
    assert "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz" not in members
    assert (root / "frozen_baseline.json").read_bytes() == original


def test_project_download_uses_the_pinned_supporting_archive() -> None:
    root = Path(__file__).resolve().parents[1]
    metadata = json.loads((root / frozen_distribution.MANIFEST).read_text())
    entries = yaml.safe_load((root / "download_ber_cmm_am1.yaml").read_text())
    matches = [entry for entry in entries
               if entry.get("local_name") == metadata["archive"]["local_name"]]
    assert matches == [{"url": "gdrive:withheld-1602-23-not-public",
                        "local_name": "frozen_supporting_artifacts.tar.gz"}]
    assert metadata["archive"]["sha256"] == "153977e1ababdb31374ce83fb7e1f62480400c4cf6b23080ee0bb9cd05a25f6f"
    assert metadata["archive"]["size_bytes"] == 13122681


@pytest.mark.parametrize("kind", ["leaf", "parent", "inplace"])
def test_hashing_open_file_cannot_hide_concurrent_canonical_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    for relative, data in payload.items():
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    target = tmp_path / next(iter(payload))
    inode = target.stat().st_ino
    digest = frozen_distribution._digest
    calls = 0

    def replace_after_hash(stream: BinaryIO) -> str:
        nonlocal calls
        value = digest(stream)
        if os.fstat(stream.fileno()).st_ino == inode:
            calls += 1
            if calls == 2:
                if kind == "leaf":
                    target.rename(target.with_name("retained.txt"))
                    target.write_bytes(b"concurrent user data")
                elif kind == "parent":
                    target.parent.rename(target.parent.with_name("retained"))
                    target.parent.mkdir()
                else:
                    target.write_bytes(b"changed in place")
        return value

    monkeypatch.setattr(frozen_distribution, "_digest", replace_after_hash)
    with pytest.raises(FileExistsError, match="changed"):
        install_frozen_bundle(archive, tmp_path)
    assert calls == 2


def test_late_failure_never_unlinks_a_published_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    link, unlink = os.link, os.unlink
    calls = 0
    published_unlinks: list[str] = []

    def fail_second(source: str, target: str, **kwargs: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("publication interrupted")
        link(source, target, **kwargs)  # type: ignore[arg-type]

    def watch_unlink(path: str, **kwargs: object) -> None:
        if path == Path(next(iter(payload))).name:
            published_unlinks.append(path)
            (tmp_path / next(iter(payload))).write_bytes(b"concurrent bytes before unlink")
        unlink(path, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", fail_second)
    monkeypatch.setattr(os, "unlink", watch_unlink)
    with pytest.raises(OSError, match="publication interrupted"):
        install_frozen_bundle(archive, tmp_path)
    assert published_unlinks == []
    assert (tmp_path / next(iter(payload))).read_bytes() == next(iter(payload.values()))
