"""A distributed retired output keeps its exact warning beside it (#1119)."""

from contextlib import ExitStack
import errno
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile

import pytest
import yaml

from microgrowagents.utils.frozen_distribution import install_frozen_bundle
from microgrowagents.utils import frozen_distribution
from scripts import check_advertised_outputs, setup_collaborator


NOTICE = "outputs/round2_recommendations/RETRACTED_PAIRING.md"
SOURCE = "provenance/frozen_distribution/notices/round2_recommendations/RETRACTED_PAIRING.md"
METADATA = "provenance/frozen_distribution/notices.json"
PAYLOAD = "outputs/round2_recommendations/result.csv"


def _hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


@pytest.fixture
def bundle(tmp_path: Path) -> tuple[Path, dict[str, bytes]]:
    """Use real archive bytes, an independent pin, and a tracked-style notice."""
    payload = {PAYLOAD: b"x,y\n1,2\n", "data/recovery/input.csv": b"x\n3\n"}
    source = tmp_path / SOURCE
    source.parent.mkdir(parents=True)
    source.write_bytes(b"# Retraction notice\nKeep the qualified result separate.\n")
    (tmp_path / METADATA).write_text(json.dumps({"schema_version": 1, "notices": [
        {"path": NOTICE, "source_path": SOURCE, "sha256": _hash(source.read_bytes()),
         "size_bytes": source.stat().st_size}]}))
    (tmp_path / "frozen_baseline.json").write_text(json.dumps({"entities": {
        f"ent:{i}": {"path": path, "sha256": _hash(value)}
        for i, (path, value) in enumerate(payload.items())}}))
    archive = tmp_path / "data/raw/frozen_supporting_artifacts.tar.gz"
    archive.parent.mkdir(parents=True)
    with tarfile.open(archive, "w:gz") as stream:
        for name, value in payload.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(value)
            stream.addfile(entry, io.BytesIO(value))
    (tmp_path / "provenance/frozen_distribution/manifest.json").write_text(json.dumps({
        "schema_version": 1,
        "archive": {"sha256": _hash(archive.read_bytes()), "size_bytes": archive.stat().st_size},
        "members": [{"entity_id": f"ent:{i}", "size_bytes": len(value)}
                    for i, value in enumerate(payload.values())]}))
    return archive, payload


def _inventory(root: Path) -> dict[str, tuple[int, int, int, bytes | str | None]]:
    """Include empty directories and symlinks without following their targets."""
    result = {}
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            path = Path(parent) / name
            state = path.lstat()
            content = (os.readlink(path) if path.is_symlink()
                       else path.read_bytes() if path.is_file() else None)
            result[path.relative_to(root).as_posix()] = (
                state.st_mode, state.st_ino, state.st_mtime_ns, content)
    return result


def test_notice_installs_before_payload_and_repeat_preserves_every_file(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]], monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive, payload = bundle
    link = os.link
    published = []

    def observed_link(source: str, target: str, **kwargs: object) -> None:
        if target != "RETRACTED_PAIRING.md":
            assert (tmp_path / NOTICE).read_bytes() == (tmp_path / SOURCE).read_bytes()
        link(source, target, **kwargs)  # type: ignore[arg-type]
        published.append(target)

    monkeypatch.setattr(os, "link", observed_link)
    assert install_frozen_bundle(archive, tmp_path) == len(payload) + 1
    assert published[0] == "RETRACTED_PAIRING.md"
    before = _inventory(tmp_path)
    assert install_frozen_bundle(archive, tmp_path) == 0
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("kind", ["different", "symlink", "parent_symlink"])
def test_notice_conflict_refuses_all_payload_writes(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]], kind: str,
) -> None:
    archive, payload = bundle
    target = tmp_path / NOTICE
    target.parent.mkdir(parents=True)
    if kind == "different":
        target.write_bytes(b"local warning must survive")
    elif kind == "symlink":
        target.symlink_to(tmp_path / SOURCE)
    else:
        target.parent.rmdir()
        target.parent.symlink_to(tmp_path / "provenance", target_is_directory=True)
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError):
        install_frozen_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before
    assert not (tmp_path / next(iter(payload))).exists()


def test_payload_conflict_also_prevents_publishing_a_missing_notice(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]],
) -> None:
    archive, payload = bundle
    destination = tmp_path / list(payload)[-1]
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"local input")
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError):
        install_frozen_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before
    assert not (tmp_path / NOTICE).exists()


def test_interrupted_payload_publication_keeps_the_notice(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]], monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive, payload = bundle
    link = os.link

    def interrupt(source: str, target: str, **kwargs: object) -> None:
        if target != "RETRACTED_PAIRING.md":
            raise OSError(errno.ENOSPC, "simulated publication failure")
        link(source, target, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", interrupt)
    with pytest.raises(OSError, match="simulated publication failure"):
        install_frozen_bundle(archive, tmp_path)
    assert (tmp_path / NOTICE).read_bytes() == (tmp_path / SOURCE).read_bytes()
    assert not any((tmp_path / name).exists() for name in payload)
    assert not list(tmp_path.rglob(".frozen-*"))


def test_notice_reader_refuses_metadata_that_grows_after_stat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real append between stat and read cannot evade the byte limit."""
    source = tmp_path / "metadata.json"
    source.write_bytes(b"{}")
    identity = source.stat().st_ino
    original_stat = os.fstat
    grew = False

    def grow_after_stat(descriptor: int) -> os.stat_result:
        nonlocal grew
        observed = original_stat(descriptor)
        if observed.st_ino == identity and not grew:
            grew = True
            with source.open("ab") as stream:
                stream.write(b" " * 63)
        return observed

    monkeypatch.setattr(frozen_distribution, "_MAX_BYTES", 64)
    monkeypatch.setattr(os, "fstat", grow_after_stat)
    with ExitStack() as handles:
        root_fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
        handles.callback(os.close, root_fd)
        with pytest.raises(ValueError, match="bounded|limit"):
            frozen_distribution._tracked_notice_bytes(
                tmp_path, root_fd, PurePosixPath("metadata.json"), handles)
    assert grew and source.stat().st_size == 65


@pytest.mark.parametrize("kind", ["different", "symlink", "parent_symlink", "escape", "missing_metadata"])
def test_invalid_notice_source_refuses_before_any_output(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]], kind: str,
) -> None:
    archive, _ = bundle
    source = tmp_path / SOURCE
    if kind == "different":
        source.write_bytes(b"altered source")
    elif kind == "symlink":
        source.rename(source.with_suffix(".saved"))
        source.symlink_to(source.with_suffix(".saved"))
    elif kind == "parent_symlink":
        directory = source.parent
        retained = directory.with_name("retained")
        directory.rename(retained)
        directory.symlink_to(retained, target_is_directory=True)
    elif kind == "escape":
        path = tmp_path / METADATA
        data = json.loads(path.read_text())
        data["notices"][0]["source_path"] = "../outside.md"
        path.write_text(json.dumps(data))
    else:
        (tmp_path / METADATA).unlink()
    before = _inventory(tmp_path)
    with pytest.raises((ValueError, FileExistsError, FileNotFoundError)):
        install_frozen_bundle(archive, tmp_path)
    assert _inventory(tmp_path) == before
    assert not (tmp_path / "outputs").exists()


def test_existing_payload_and_extraction_marker_repair_missing_notice_via_setup(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    archive, payload = bundle
    for name, value in payload.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
    marker = tmp_path / "outputs" / (".extracted_" + archive.name)
    marker.write_text(_hash(archive.read_bytes()))
    mapping = tmp_path / "provenance/ingredient_cofactor_mapping"
    mapping.mkdir(parents=True)
    mapping_bytes = b"Component,Cofactors_Provided\nFeSO4,iron_ion\n"
    (mapping / "ingredient_cofactor_mapping.csv").write_bytes(mapping_bytes)
    (mapping / "manifest.json").write_text(json.dumps({"schema_version": 1, "artifact": {
        "source_path": "provenance/ingredient_cofactor_mapping/ingredient_cofactor_mapping.csv",
        "destination": "data/processed/ingredient_cofactor_mapping.csv",
        "sha256": _hash(mapping_bytes), "size_bytes": len(mapping_bytes)}}))
    protected = {p: _inventory(tmp_path)[p] for p in payload}
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", tmp_path / "data/raw")
    monkeypatch.setattr(sys, "argv", ["setup_collaborator.py", "--extract-only"])
    setup_collaborator.main()
    assert "Extracted 1 archive(s)." in capsys.readouterr().out
    assert (tmp_path / NOTICE).read_bytes() == (tmp_path / SOURCE).read_bytes()
    assert {p: _inventory(tmp_path)[p] for p in payload} == protected
    assert marker.read_text() == _hash(archive.read_bytes())
    before = _inventory(tmp_path)
    setup_collaborator.main()
    assert "Extracted 0 archive(s)." in capsys.readouterr().out
    assert _inventory(tmp_path) == before


def test_installed_notice_satisfies_actual_registry_entry(
    tmp_path: Path, bundle: tuple[Path, dict[str, bytes]],
) -> None:
    archive, _ = bundle
    install_frozen_bundle(archive, tmp_path)
    entries, _ = check_advertised_outputs.load_registry()
    selected = [entry for entry in entries if entry.directory == "outputs/round2_recommendations"]
    assert len(selected) == 1
    assert check_advertised_outputs.registry_vs_disk(selected, tmp_path) == ([], True)


def test_tracked_notice_contract_covers_distributed_registered_markers() -> None:
    root = Path(__file__).resolve().parents[1]
    distribution = json.loads((root / "provenance/frozen_distribution/manifest.json").read_text())
    baseline = json.loads((root / "frozen_baseline.json").read_text())
    members = [Path(baseline["entities"][item["entity_id"]]["path"])
               for item in distribution["members"]]
    entries = yaml.safe_load((root / "provenance/retracted_outputs.yaml").read_text())["retracted"]
    required = {str(Path(entry["directory"]) / marker)
                for entry in entries if any(Path(entry["directory"]) in p.parents for p in members)
                for marker in entry["markers"]}
    notices = json.loads((root / METADATA).read_text())["notices"]
    assert {item["path"] for item in notices} == required == {NOTICE}
    for item in notices:
        data = (root / item["source_path"]).read_bytes()
        assert _hash(data) == item["sha256"]
        assert len(data) == item["size_bytes"]
