"""The build-db recipe regression must not provision a checkout environment (#1030)."""

from pathlib import Path
import os
import shutil
import subprocess
import sys

import pytest


def _run_recipe_test(snapshot: Path, tool_path: str) -> subprocess.CompletedProcess[str]:
    """Run the real recipe regression in a checkout without a project environment."""
    root = Path(__file__).resolve().parents[2]
    test_file = snapshot / "tests/test_database/test_loader.py"
    test_file.parent.mkdir(parents=True)
    shutil.copy2(root / "tests/test_database/test_loader.py", test_file)
    for name in ("justfile", "pyproject.toml", "uv.lock"):
        shutil.copy2(root / name, snapshot / name)
    env = {
        **os.environ,
        "PATH": tool_path,
        "PYTHONPATH": str(root / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTEST_ADDOPTS": "",
        "UV_NO_SYNC": "1",
        "UV_PYTHON": sys.executable,
        "UV_PYTHON_DOWNLOADS": "never",
    }
    env.pop("UV_PROJECT_ENVIRONMENT", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-c", os.devnull, "--noconftest",
         "-p", "no:cacheprovider", "--basetemp", str(snapshot / "pytest-tmp"),
         f"{test_file}::test_build_db_recipe_preserves_downloaded_database"],
        cwd=snapshot, env=env, capture_output=True, text=True, check=False,
    )


def test_recipe_skips_without_a_project_environment(tmp_path):
    """A standalone interpreter must not make uv create a checkout .venv."""
    result = _run_recipe_test(tmp_path / "snapshot", os.environ["PATH"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 skipped" in result.stdout
    assert not (tmp_path / "snapshot/.venv").exists()


def test_recipe_skips_when_a_required_tool_is_missing(tmp_path):
    """Each missing external command is an explicit skip, not an execution error."""
    for missing, retained in (("just", "uv"), ("uv", "just")):
        tool = shutil.which(retained)
        if tool is None:
            pytest.skip(f"this subprocess regression requires {retained} on PATH")
        tool_dir = tmp_path / f"without-{missing}"
        tool_dir.mkdir()
        (tool_dir / retained).symlink_to(tool)
        snapshot = tmp_path / f"snapshot-{missing}"
        result = _run_recipe_test(snapshot, str(tool_dir))
        assert result.returncode == 0, result.stdout + result.stderr
        assert "1 skipped" in result.stdout
        assert not (snapshot / ".venv").exists()


def test_recipe_child_ignores_outer_pytest_destinations(tmp_path, monkeypatch):
    """Outer pytest options must not reject child cwd or replace its report (#1087)."""
    report = tmp_path / "outer-report.xml"
    report.write_text("outer report retained")
    monkeypatch.setenv("PYTEST_ADDOPTS", f"--basetemp={tmp_path} --junitxml={report}")
    snapshot = tmp_path / "snapshot"
    result = _run_recipe_test(snapshot, os.environ["PATH"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 skipped" in result.stdout
    assert report.read_text() == "outer report retained"
    assert not (snapshot / ".venv").exists()
