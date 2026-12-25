"""Refuse stale cached snapshots before installation (#1234)."""

import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

from scripts import setup_collaborator as setup


@pytest.fixture
def snapshot_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    """Use a tiny published fixture and a disposable installation root."""
    monkeypatch.setattr(setup, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup, "RAW_DIR", tmp_path / "data/raw")
    source = tmp_path / "data/raw/microgrow.duckdb"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"published snapshot")
    manifest = tmp_path / "download.yaml"
    manifest.write_text(yaml.safe_dump([{
        "url": "https://example.invalid/snapshot.duckdb",
        "local_name": "microgrow.duckdb",
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }]))
    return source, tmp_path / "data/processed/microgrow.duckdb", manifest


def test_matching_snapshot_installs(snapshot_paths: tuple[Path, Path, Path]) -> None:
    source, destination, _ = snapshot_paths
    before = source.read_bytes()
    assert setup.extract_tarballs() == 1
    assert destination.read_bytes() == before
    assert not source.exists()


def test_same_size_stale_cache_is_refused(snapshot_paths: tuple[Path, Path, Path]) -> None:
    source, destination, _ = snapshot_paths
    stale = b"older cached bytes"
    assert len(stale) == source.stat().st_size
    source.write_bytes(stale)
    before = source.stat()

    with pytest.raises(ValueError, match="SHA256 mismatch") as error:
        setup.extract_tarballs()

    assert "download.yaml" in str(error.value)
    assert "move" in str(error.value).lower()
    assert "data/raw" in str(error.value)
    assert source.read_bytes() == stale
    assert source.stat().st_mtime_ns == before.st_mtime_ns
    assert not destination.exists()


@pytest.mark.parametrize("pin", [None, "", "not-a-hash", "a" * 63, 123])
def test_missing_or_invalid_pin_refuses_install(
    snapshot_paths: tuple[Path, Path, Path], pin: object,
) -> None:
    source, destination, manifest = snapshot_paths
    entries = yaml.safe_load(manifest.read_text())
    if pin is None:
        del entries[0]["sha256"]
    else:
        entries[0]["sha256"] = pin
    manifest.write_text(yaml.safe_dump(entries))
    with pytest.raises(ValueError, match="sha256"):
        setup.extract_tarballs()
    assert source.read_bytes() == b"published snapshot"
    assert not destination.exists()


@pytest.mark.parametrize("entries", [[], None, {}, ["invalid"]])
def test_invalid_manifest_refuses_install(
    snapshot_paths: tuple[Path, Path, Path], entries: object,
) -> None:
    source, destination, manifest = snapshot_paths
    manifest.write_text(yaml.safe_dump(entries))
    with pytest.raises(ValueError, match="download.yaml"):
        setup.extract_tarballs()
    assert source.exists() and not destination.exists()


def test_duplicate_snapshot_entry_refuses_install(snapshot_paths: tuple[Path, Path, Path]) -> None:
    source, destination, manifest = snapshot_paths
    entries = yaml.safe_load(manifest.read_text())
    manifest.write_text(yaml.safe_dump(entries * 2))
    with pytest.raises(ValueError, match="exactly one"):
        setup.extract_tarballs()
    assert source.exists() and not destination.exists()


def test_published_download_has_a_machine_readable_pin() -> None:
    """The installer and the download URL use the same entry; no source changes here."""
    root = Path(__file__).resolve().parents[1]
    entries = yaml.safe_load((root / "download.yaml").read_text())
    entry, = [item for item in entries if item.get("local_name") == "microgrow.duckdb"]
    assert entry["url"] == "gdrive:withheld-1602-32-not-public"
    assert entry["sha256"] == "673248c026312efbf9442d72d9fcc4223d420c795a5eb42bbdb8698077282805"


@pytest.mark.parametrize("stale", [False, True])
def test_extract_command_enforces_snapshot_pin(
    snapshot_paths: tuple[Path, Path, Path], stale: bool,
) -> None:
    """The real CLI exits unsuccessfully on stale cache and preserves the download."""
    source, destination, manifest = snapshot_paths
    root = manifest.parent
    installed_source = Path(setup.__file__).resolve().parents[1]
    script = root / "scripts/setup_collaborator.py"
    script.parent.mkdir()
    shutil.copy2(setup.__file__, script)
    shutil.copytree(installed_source / "provenance/ingredient_cofactor_mapping",
                    root / "provenance/ingredient_cofactor_mapping")
    if stale:
        source.write_bytes(b"older cached bytes")
    original = source.read_bytes()

    result = subprocess.run([sys.executable, str(script), "--extract-only"], cwd=root,
                            capture_output=True, text=True, check=False)

    if stale:
        assert result.returncode != 0
        assert "Snapshot SHA256 mismatch" in result.stderr
        assert source.read_bytes() == original
        assert not destination.exists()
    else:
        assert result.returncode == 0, result.stdout + result.stderr
        assert destination.read_bytes() == original
        assert not source.exists()


def test_downloader_accepts_the_pinned_resource() -> None:
    """The optional transport accepts the extra adapter-owned checksum field."""
    from tests.optional_runtime_requirements import import_test_extra

    import_test_extra("kghub_downloader")
    from kghub_downloader.model import DownloadableResource

    root = Path(__file__).resolve().parents[1]
    entries = yaml.safe_load((root / "download.yaml").read_text())
    entry, = [item for item in entries if item.get("local_name") == "microgrow.duckdb"]
    resource = DownloadableResource(**entry)
    assert resource.local_name == "microgrow.duckdb"
    assert resource.url == entry["url"]
