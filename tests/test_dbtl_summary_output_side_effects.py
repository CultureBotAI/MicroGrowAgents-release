"""DBTL summary output-directory creation belongs to generation, not import/help (#1158)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from typing import Any

import pytest


SCRIPT = Path("scripts/figures/dbtl_summary_figure.py")
REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = Path("outputs/round3_summary_figure")
MC_INPUT = Path("outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv")
SOBOL_INPUT = Path(
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results"
    "_experimental_analysis_absolute/optimization/sensitivity_sobol_absolute.csv"
)
FILENAMES = {"figure_s3_dbtl_summary.png", "figure_s3_dbtl_summary.pdf"}


def _inventory(root: Path) -> dict[str, dict[str, Any]]:
    """Include hidden/ignored files, symlinks and empty directories without following links."""
    result: dict[str, dict[str, Any]] = {}
    for path in [root, *sorted(root.rglob("*"))]:
        info = path.lstat()
        record: dict[str, Any] = {
            "mode": info.st_mode, "size": info.st_size, "mtime_ns": info.st_mtime_ns,
            "inode": info.st_ino, "device": info.st_dev,
        }
        if stat.S_ISLNK(info.st_mode):
            record["target"] = os.readlink(path)
        elif stat.S_ISREG(info.st_mode):
            record["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        result[str(path.relative_to(root))] = record
    return result


def _runtime_environment(runtime: Path, git_ceiling: Path) -> dict[str, str]:
    """Use the same private cache and temporary directory for setup and timed children."""
    return {
        **os.environ, "PYTHONDONTWRITEBYTECODE": "1", "MPLBACKEND": "Agg",
        "MPLCONFIGDIR": str(runtime / "mpl"), "TMPDIR": str(runtime),
        "GIT_CEILING_DIRECTORIES": str(git_ceiling), "PYTHONPATH": "",
    }


@pytest.fixture(scope="module")
def figure_runtime(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Prepare a private font cache outside the producer's 45-second budget (#1276)."""
    runtime = tmp_path_factory.mktemp("dbtl-runtime")
    (runtime / "mpl").mkdir()
    subprocess.run(
        [sys.executable, "-B", "-m", "matplotlib.font_manager"],
        cwd=runtime, env=_runtime_environment(runtime, runtime.parent),
        capture_output=True, check=True, timeout=180,
    )
    return runtime


@pytest.fixture
def source_export(tmp_path: Path, figure_runtime: Path) -> tuple[Path, dict[str, str]]:
    """Use exact producer bytes in a data-less export outside the tested checkout."""
    root = tmp_path / "source"
    target = root / SCRIPT
    target.parent.mkdir(parents=True)
    shutil.copyfile(REPO / SCRIPT, target)
    (root / ".gitignore").write_text("outputs/\n.hidden-keep\nempty-keep/\n")
    (root / ".hidden-keep").write_bytes(b"synthetic preservation sentinel\n")
    (root / "empty-keep").mkdir()
    environment = _runtime_environment(figure_runtime, tmp_path)
    probe = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, env=environment,
        capture_output=True, check=False, timeout=10,
    )
    if probe.returncode == 0:
        raise AssertionError("Source export inherited an enclosing Git checkout")
    assert target.read_bytes() == (REPO / SCRIPT).read_bytes()
    return root, environment


def _run(root: Path, environment: dict[str, str], args: list[str], expected_code: int = 0) -> None:
    """Keep producer/help text in memory; report only technical failure diagnostics."""
    result = subprocess.run(
        [sys.executable, "-B", *args], cwd=root, env=environment,
        capture_output=True, check=False, timeout=45,
    )
    diagnostics = {
        "returncode": result.returncode,
        "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
        "stdout_bytes": len(result.stdout), "stderr_bytes": len(result.stderr),
    }
    (root.parent / "command-result.json").write_text(json.dumps(diagnostics, indent=2) + "\n")
    if result.returncode != expected_code:
        raise AssertionError(f"Producer command failed: {json.dumps(diagnostics)}")


def _record_inventory(root: Path, label: str) -> dict[str, dict[str, Any]]:
    snapshot = _inventory(root)
    (root.parent / f"{label}-inventory.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    return snapshot


def test_font_cache_is_ready_before_timed_commands(source_export, figure_runtime: Path) -> None:
    """Fixture setup owns cold-cache work; timed children reuse its real cache (#1276)."""
    root, environment = source_export
    cache = figure_runtime / "mpl"
    font_lists = list(cache.glob("fontlist-v*.json"))
    assert len(font_lists) == 1, "Prepare the private font cache before timing producer commands"
    cached = json.loads(font_lists[0].read_text())
    assert cached["__class__"] == "FontManager"
    assert cached["ttflist"], "The cache must contain actual font entries"
    before = _inventory(cache)
    _run(root, environment, ["-m", "matplotlib.font_manager"])
    assert _inventory(cache) == before


@pytest.mark.parametrize("operation", ["import", "help", "help-explicit", "invalid-argument"])
def test_import_and_argument_only_commands_preserve_export(source_export, operation: str) -> None:
    root, environment = source_export
    if operation == "import":
        args = [
            "-c",
            "import importlib.util; "
            f"spec = importlib.util.spec_from_file_location('dbtl_summary_fixture', {str(SCRIPT)!r}); "
            "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)",
        ]
    else:
        args = [str(SCRIPT)]
        if operation == "help-explicit":
            args += ["--output-dir", "explicit/help-only"]
        args += ["--not-a-real-option"] if operation == "invalid-argument" else ["--help"]
    before = _record_inventory(root, "before")
    _run(root, environment, args, expected_code=2 if operation == "invalid-argument" else 0)
    after = _record_inventory(root, "after")
    assert after == before
    assert not (root / DEFAULT_OUTPUT).exists()
    assert not (root / "explicit").exists()


def _write_minimal_inputs(root: Path) -> None:
    for relative, text in (
        (MC_INPUT, "Condition_ID\tOD600_mean\tNd_uM_mean\tpareto_frequency\n"
         "synthetic_a\t0.10\t1.0\t0.2\nsynthetic_b\t0.20\t2.0\t0.5\n"
         "synthetic_c\t0.30\t3.0\t0.8\n"),
        (SOBOL_INPUT, "measurement,ingredient,ST\nOD600,Total_Phosphate_mM_first,0.4\n"),
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


@pytest.mark.parametrize("destination", ["default", "relative", "absolute-existing"])
def test_generation_creates_only_selected_destination(source_export, destination: str) -> None:
    root, environment = source_export
    _write_minimal_inputs(root)
    args = [str(SCRIPT)]
    if destination == "default":
        output = root / DEFAULT_OUTPUT
        inventory_root = root
    elif destination == "relative":
        output = root / "explicit/nested"
        inventory_root = root
        args += ["--output-dir", "explicit/nested"]
    else:
        output = root.parent / "explicit-existing"
        output.mkdir()
        (output / ".keep").write_bytes(b"synthetic existing file\n")
        (output / "empty-keep").mkdir()
        inventory_root = output
        args += ["--output-dir", str(output)]

    before = _record_inventory(root, "before")
    output_before = _record_inventory(inventory_root, "destination-before")
    _run(root, environment, args)
    after = _record_inventory(root, "after")
    output_after = _record_inventory(inventory_root, "destination-after")
    for path, record in before.items():
        if not stat.S_ISDIR(record["mode"]):
            assert after[path] == record, path
    expected_paths = {str((output / name).relative_to(inventory_root)) for name in FILENAMES}
    added = set(output_after) - set(output_before)
    added_files = {path for path in added if stat.S_ISREG(output_after[path]["mode"])}
    assert added_files == expected_paths
    added_directories = {path for path in added if stat.S_ISDIR(output_after[path]["mode"])}
    if destination == "default":
        assert added_directories == {str(DEFAULT_OUTPUT)}
    elif destination == "relative":
        assert added_directories == {"explicit", "explicit/nested"}
    else:
        assert added_directories == set()
        assert after == before
        for path, record in output_before.items():
            if path != ".":
                assert output_after[path] == record, path
    if destination != "default":
        assert not (root / DEFAULT_OUTPUT).exists()
    assert (output / "figure_s3_dbtl_summary.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (output / "figure_s3_dbtl_summary.pdf").read_bytes().startswith(b"%PDF-")
