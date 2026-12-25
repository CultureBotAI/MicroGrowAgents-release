"""Database setup regression coverage preserves existing state (#1030)."""

from pathlib import Path
import os
import shutil
import subprocess
import sys

import pytest

from scripts import setup_collaborator


def test_check_database_rejects_dangling_symlink(tmp_path, monkeypatch, capsys):
    """A dangling link is a problem to resolve, not a missing install to build."""
    monkeypatch.setattr(setup_collaborator, "DATA_DIR", tmp_path / "data")
    database = tmp_path / "data/processed/microgrow.duckdb"
    database.parent.mkdir(parents=True)
    target = tmp_path / "retained.duckdb"
    database.symlink_to(target)

    with pytest.raises(FileExistsError, match="symlink"):
        setup_collaborator.check_database()

    assert "[MISSING]" not in capsys.readouterr().out
    assert database.is_symlink()
    assert not target.exists()


def test_setup_stops_before_later_writers_when_fresh_build_is_refused(tmp_path):
    """The real setup script must retain a stray WAL and never reach KGLoader."""
    if shutil.which("uv") is None:
        pytest.skip("collaborator setup requires uv on PATH")
    root = Path(__file__).resolve().parents[1]
    script = tmp_path / "scripts/setup_collaborator.py"
    script.parent.mkdir()
    shutil.copy2(root / "scripts/setup_collaborator.py", script)
    shutil.copy2(root / "scripts/build_database.py", script.parent / "build_database.py")
    shutil.copytree(root / "provenance/ingredient_cofactor_mapping",
                    tmp_path / "provenance/ingredient_cofactor_mapping")
    # The setup environment check uses directory presence; uv itself uses the
    # already-running test environment explicitly, never this fixture directory.
    (tmp_path / ".venv").mkdir()
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    (raw / "mp_medium_ingredient_properties.csv").write_text("Ingredient,ChEBI_ID\n")
    database = tmp_path / "data/processed/microgrow.duckdb"
    database.parent.mkdir()
    wal = database.with_name(database.name + ".wal")
    original = b"retained uncheckpointed transactions"
    wal.write_bytes(original)

    result = subprocess.run(
        [sys.executable, str(script), "--skip-download"],
        cwd=tmp_path,
        env={**os.environ, "UV_PROJECT": str(root), "UV_NO_SYNC": "1",
             "UV_PROJECT_ENVIRONMENT": sys.prefix, "PYTHONPATH": str(root / "src"),
             "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, check=False,
    )

    assert result.returncode != 0, result.stdout + result.stderr
    assert "FileExistsError" in result.stderr and ".wal" in result.stderr
    assert "5. Verification" not in result.stdout
    assert not database.exists()
    assert wal.read_bytes() == original
