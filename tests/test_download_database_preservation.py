"""Downloaded databases must never replace installed state (#1020)."""

from pathlib import Path
import errno
import hashlib
import os
import shutil
import subprocess
import sys

import duckdb
import pytest

from scripts import setup_collaborator


def pin_download(source: Path) -> None:
    """Pin a fixture's bytes in its disposable checkout before testing adoption."""
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    (source.parents[2] / "download.yaml").write_text(
        f"- local_name: microgrow.duckdb\n  sha256: {digest}\n"
    )


@pytest.fixture
def download_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Give the real extractor a disposable checkout containing no other downloads."""
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", tmp_path / "data/raw")
    source = tmp_path / "data/raw/microgrow.duckdb"
    destination = tmp_path / "data/processed/microgrow.duckdb"
    source.parent.mkdir(parents=True)
    destination.parent.mkdir(parents=True)
    return source, destination


@pytest.mark.parametrize("installed,downloaded,verdict", [
    (b"retained production database", b"download", "different"),
    (b"old data", b"new data", "different"),
    (b"same data", b"same data", "identical"),
    (b"new build", b"backup parked in data/raw", "different"),
])
def test_existing_database_and_download_are_both_retained(
    download_paths: tuple[Path, Path], installed: bytes, downloaded: bytes,
    verdict: str, capsys: pytest.CaptureFixture[str],
) -> None:
    """Size equality, a new prebuilt, and a parked backup never authorize replacement."""
    source, destination = download_paths
    source.write_bytes(downloaded)
    destination.write_bytes(installed)
    wal = destination.with_name(destination.name + ".wal")
    wal.write_bytes(b"uncheckpointed local transactions")

    assert setup_collaborator.extract_tarballs() == 0

    assert destination.read_bytes() == installed
    assert source.read_bytes() == downloaded
    assert wal.read_bytes() == b"uncheckpointed local transactions"
    message = capsys.readouterr().out
    assert verdict in message
    assert "sha256" in message.lower()
    assert "microgrow.duckdb.wal" in message
    assert "data/raw" in message
    assert "Keep the backup" in message


@pytest.mark.parametrize("obstacle", ["wal", "wal_symlink", "database_symlink", "directory"])
def test_database_path_obstacles_are_preserved(
    download_paths: tuple[Path, Path], obstacle: str,
) -> None:
    """Neither an orphan WAL nor a dangling link is an empty installation slot."""
    source, destination = download_paths
    source.write_bytes(b"downloaded prebuilt")
    wal = destination.with_name(destination.name + ".wal")
    if obstacle == "wal":
        wal.write_bytes(b"retained WAL")
    elif obstacle == "wal_symlink":
        wal.symlink_to(destination.parent / "missing.wal")
    elif obstacle == "database_symlink":
        destination.symlink_to(destination.parent / "missing.duckdb")
    else:
        destination.mkdir()

    assert setup_collaborator.extract_tarballs() == 0

    assert source.read_bytes() == b"downloaded prebuilt"
    if obstacle == "wal":
        assert wal.read_bytes() == b"retained WAL"
        assert not destination.exists()
    elif obstacle == "wal_symlink":
        assert wal.is_symlink() and not destination.exists()
    elif obstacle == "database_symlink":
        assert destination.is_symlink() and not destination.exists()
    else:
        assert destination.is_dir()


def test_fresh_install_adopts_a_real_database(download_paths: tuple[Path, Path]) -> None:
    """The ordinary first install remains usable and preserves every downloaded byte."""
    source, destination = download_paths
    with duckdb.connect(str(source)) as connection:
        connection.execute("CREATE TABLE preserved AS SELECT 17 AS value")
    original = source.read_bytes()
    pin_download(source)

    assert setup_collaborator.extract_tarballs() == 1

    assert destination.read_bytes() == original
    assert not source.exists()
    with duckdb.connect(str(destination), read_only=True) as connection:
        assert connection.execute("SELECT value FROM preserved").fetchall() == [(17,)]


def test_extract_only_command_preserves_both_real_databases(
    download_paths: tuple[Path, Path], tmp_path: Path,
) -> None:
    """The command used by just download keeps the installed and staged contents."""
    source, destination = download_paths
    for path, value in ((source, 20), (destination, 17)):
        with duckdb.connect(str(path)) as connection:
            connection.execute(f"CREATE TABLE preserved AS SELECT {value} AS value")
    before = {path: path.read_bytes() for path in (source, destination)}
    script = tmp_path / "scripts/setup_collaborator.py"
    script.parent.mkdir()
    shutil.copy2(setup_collaborator.__file__, script)
    root = Path(setup_collaborator.__file__).resolve().parents[1]
    shutil.copytree(root / "provenance/ingredient_cofactor_mapping",
                    tmp_path / "provenance/ingredient_cofactor_mapping")
    result = subprocess.run([sys.executable, str(script), "--extract-only"],
                            cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SHA256 different" in result.stdout
    for path, original in before.items():
        assert path.read_bytes() == original


def test_first_install_across_filesystems(
    download_paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An EXDEV boundary retains first-install support without replacing a destination."""
    source, destination = download_paths
    source.write_bytes(b"complete prebuilt")
    pin_download(source)
    real_link = os.link

    def cross_device_link(src: Path, dst: Path) -> None:
        if Path(src) == source:
            raise OSError(errno.EXDEV, "cross-device link")
        real_link(src, dst)

    monkeypatch.setattr(os, "link", cross_device_link)
    assert setup_collaborator.extract_tarballs() == 1
    assert destination.read_bytes() == b"complete prebuilt"
    assert not source.exists()
    assert sorted(p.name for p in destination.parent.iterdir()) == [destination.name]


def test_concurrent_install_is_preserved(
    download_paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A destination created after the initial check must also survive."""
    source, destination = download_paths
    source.write_bytes(b"new download")
    pin_download(source)
    real_link = os.link

    def another_installer_wins(src: Path, dst: Path) -> None:
        destination.write_bytes(b"concurrent installed database")
        real_link(src, dst)

    monkeypatch.setattr(os, "link", another_installer_wins)
    assert setup_collaborator.extract_tarballs() == 0
    assert destination.read_bytes() == b"concurrent installed database"
    assert source.read_bytes() == b"new download"


def test_download_symlink_is_never_installed(download_paths: tuple[Path, Path]) -> None:
    """A raw symlink must not make an unrelated database the installed writable target."""
    source, destination = download_paths
    target = source.parent / "retained.duckdb"
    target.write_bytes(b"retained state")
    source.symlink_to(target)
    with pytest.raises(FileExistsError, match="symlink"):
        setup_collaborator.extract_tarballs()
    assert target.read_bytes() == b"retained state"
    assert source.is_symlink()
    assert not destination.exists()
