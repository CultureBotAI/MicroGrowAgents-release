"""Regression #1161: replay the fixed Sobol input without changing the default."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
PRODUCER = ROOT / "scripts/figures/dbtl_summary_figure.py"
DEFAULT_INPUT = (
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute"
    "/optimization/sensitivity_sobol_absolute.csv"
)
REFERENCE = ROOT / "provenance/reproduction/references/sensitivity_sobol_absolute.csv"
FIXTURE = "measurement,ingredient,ST\nOD600,PQQ,0.25\nother,PQQ,0.9\n"


@pytest.fixture(scope="session", autouse=True)
def mpl_config_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the matplotlib font cache once per session outside timed CLI calls (#1536, #1547)."""
    config_dir = tmp_path_factory.mktemp("mpl-cache")
    warmup = subprocess.run(
        [sys.executable, "-B", "-c", "import matplotlib.font_manager"],
        capture_output=True,
        text=True,
        timeout=180,
        env=dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(config_dir)),
    )
    assert warmup.returncode == 0, warmup.stderr
    assert _font_cache_state(config_dir)
    os.environ.setdefault("MPLCONFIGDIR", str(config_dir))
    return config_dir


def _font_cache_state(config_dir: Path) -> list[tuple[str, int]]:
    """Return the warmed font-cache filenames and mtimes (#1543)."""
    return sorted((p.name, p.stat().st_mtime_ns) for p in config_dir.glob("fontlist-*.json"))


def _isolated_script(tmp_path: Path) -> Path:
    """Copy the standalone producer so its import-time output stays isolated."""
    script = tmp_path / "checkout/scripts/figures/dbtl_summary_figure.py"
    script.parent.mkdir(parents=True)
    script.write_bytes(PRODUCER.read_bytes())
    return script


def _module(script: Path) -> ModuleType:
    """Load only the isolated copy of the actual producer."""
    spec = importlib.util.spec_from_file_location("dbtl_replay_fixture", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _membership(checkout: Path) -> None:
    """Provide a minimal real input table for the unchanged rendering code."""
    path = checkout / "outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv"
    path.parent.mkdir(parents=True)
    path.write_text(
        "Condition_ID\tOD600_mean\tNd_uM_mean\tpareto_frequency\n"
        "fixture_1\t0.1\t1.0\t0.3\nfixture_2\t0.2\t2.0\t0.6\n"
    )


def test_tracked_sobol_reference_matches_existing_source_pin() -> None:
    """The distributed reference retains the existing source bytes."""
    pin = json.loads((ROOT / "docs/pinned_figures_baseline.json").read_text())["figures"][
        "sobol_pqq_st_round2"
    ]
    payload = REFERENCE.read_bytes()
    assert pin["source"] == DEFAULT_INPUT
    assert hashlib.sha256(payload).hexdigest() == pin["source_sha256"]
    assert len(payload) == 405


def test_explicit_sobol_loader_reads_selected_real_file(tmp_path: Path) -> None:
    """Explicit selection must consume the supplied file, with existing filtering."""
    module = _module(_isolated_script(tmp_path))
    chosen = tmp_path / "chosen.csv"
    chosen.write_text(FIXTURE)
    before = chosen.read_bytes(), chosen.stat().st_mtime_ns
    assert not module.SOBOL.exists()
    assert module.load_sobol(chosen) == {"PQQ": 0.25}
    assert (chosen.read_bytes(), chosen.stat().st_mtime_ns) == before


def test_sobol_loader_default_remains_original_path(tmp_path: Path) -> None:
    """Omitting the new option retains the original source path and values."""
    script = _isolated_script(tmp_path)
    module = _module(script)
    expected = script.parents[2] / DEFAULT_INPUT
    assert module.SOBOL == expected
    expected.parent.mkdir(parents=True)
    expected.write_text(FIXTURE)
    assert module.load_sobol() == {"PQQ": 0.25}


@pytest.mark.parametrize("explicit", [False, True])
def test_cli_renders_from_selected_sobol_input(
    tmp_path: Path, mpl_config_dir: Path, explicit: bool,
) -> None:
    """Both default and explicit CLI paths render using real minimal inputs."""
    script = _isolated_script(tmp_path)
    checkout = script.parents[2]
    _membership(checkout)
    chosen = tmp_path / "chosen.csv" if explicit else checkout / DEFAULT_INPUT
    chosen.parent.mkdir(parents=True, exist_ok=True)
    chosen.write_text(FIXTURE)
    before = chosen.read_bytes(), chosen.stat().st_mtime_ns
    out = tmp_path / "rendered"
    command = [sys.executable, "-B", str(script), "--output-dir", str(out)]
    if explicit:
        assert not (checkout / DEFAULT_INPUT).exists()
        command.extend(["--sobol-file", str(chosen)])
    cache_before = _font_cache_state(mpl_config_dir)
    result = subprocess.run(
        command, cwd=checkout, capture_output=True, text=True, timeout=60,
        env=dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(mpl_config_dir)),
    )
    assert result.returncode == 0, result.stderr
    assert "building the font cache" not in result.stderr.lower()
    assert _font_cache_state(mpl_config_dir) == cache_before
    assert {path.name for path in out.iterdir()} == {
        "figure_s3_dbtl_summary.png", "figure_s3_dbtl_summary.pdf",
    }
    assert (out / "figure_s3_dbtl_summary.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (out / "figure_s3_dbtl_summary.pdf").read_bytes().startswith(b"%PDF-")
    assert (chosen.read_bytes(), chosen.stat().st_mtime_ns) == before


def test_missing_explicit_sobol_does_not_fall_back(
    tmp_path: Path, mpl_config_dir: Path,
) -> None:
    """An invalid explicit path must fail even when the old default exists."""
    script = _isolated_script(tmp_path)
    checkout = script.parents[2]
    _membership(checkout)
    default = checkout / DEFAULT_INPUT
    default.parent.mkdir(parents=True)
    default.write_text(FIXTURE)
    chosen = tmp_path / "missing-choice.csv"
    cache_before = _font_cache_state(mpl_config_dir)
    result = subprocess.run(
        [sys.executable, "-B", str(script), "--sobol-file", str(chosen)],
        cwd=checkout, capture_output=True, text=True, timeout=60,
        env=dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(mpl_config_dir)),
    )
    assert result.returncode != 0
    assert "building the font cache" not in result.stderr.lower()
    assert _font_cache_state(mpl_config_dir) == cache_before
    assert "FileNotFoundError" in result.stderr and str(chosen) in result.stderr
    output = checkout / "outputs/round3_summary_figure"
    assert not output.exists() or not list(output.iterdir())
