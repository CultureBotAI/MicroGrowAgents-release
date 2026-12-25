"""Regression: a shared source culture is not a shared assay preparation (#96)."""

from __future__ import annotations

from pathlib import Path
import os
import subprocess
import sys

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from scripts import mc_pareto_round2 as mcp  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
PAIRED_LABEL = "600 nm, same source culture, separate preparations"
LEGACY_LABEL = "600 nm, same well as the Nd read"


def _run_cli(tmp_path: Path, *, name: str = "samewell.tsv", override: str | None = None,
             three_objectives: bool = False) -> Path:
    """Exercise the real CLI on two synthetic rows; no retained study data."""
    source = tmp_path / name
    prefix = "Abs740" if name == "biolog.tsv" else "OD600"
    pd.DataFrame({
        "Condition_ID": ["A", "B"],
        f"{prefix}_t2_absolute_mean": [0.1, 0.2],
        f"{prefix}_t2_absolute_std": [0.01, 0.02],
    }).to_csv(source, sep="\t", index=False)
    nd = tmp_path / "nd.tsv"
    pd.DataFrame({
        "Condition_ID": ["A", "B"],
        "Nd_uM_t2_absolute_mean": [2.0, 3.0],
        "Nd_uM_t2_absolute_std": [0.1, 0.2],
    }).to_csv(nd, sep="\t", index=False)
    output = tmp_path / "render"
    command = [sys.executable, str(ROOT / "scripts/mc_pareto_round2.py"),
               "--od600", str(source), "--nd", str(nd),
               "--n-samples", "2", "--output-dir", str(output)]
    if three_objectives:
        abs590 = tmp_path / "abs590.tsv"
        pd.DataFrame({
            "Condition_ID": ["A", "B"], "Abs590_t2_absolute_mean": [0.15, 0.25],
            "Abs590_t2_absolute_std": [0.01, 0.02],
        }).to_csv(abs590, sep="\t", index=False)
        command.extend(["--abs590", str(abs590)])
    else:
        command.append("--no-abs590")
    if override is not None:
        command.extend(["--biomass-label", override])
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                            env={**os.environ, "MPLBACKEND": "Agg"})
    assert result.returncode == 0, result.stdout + result.stderr
    return output


def test_cli_default_reports_same_source_culture_and_separate_preparations(tmp_path: Path) -> None:
    output = _run_cli(tmp_path)
    report = (output / "MC_PARETO_REPORT.md").read_text()
    assert PAIRED_LABEL in report
    assert "same well" not in report
    assert set(pd.read_csv(output / "mc_pareto_membership.tsv", sep="\t").Condition_ID) == {"A", "B"}


def test_cli_help_describes_preparation_pairing() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/mc_pareto_round2.py"), "--help"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    text = " ".join(result.stdout.split())
    assert "same source culture" in text
    assert "separate preparations" in text
    assert "same well" not in text


def test_explicit_legacy_label_is_preserved(tmp_path: Path) -> None:
    output = _run_cli(tmp_path, override=LEGACY_LABEL)
    assert LEGACY_LABEL in (output / "MC_PARETO_REPORT.md").read_text()


def test_biolog_default_keeps_740nm_label(tmp_path: Path) -> None:
    output = _run_cli(tmp_path, name="biolog.tsv")
    report = (output / "MC_PARETO_REPORT.md").read_text()
    assert "Abs740 biomass (740 nm)" in report
    assert PAIRED_LABEL not in report


@pytest.mark.parametrize("three_objectives", [False, True])
def test_report_qualifies_residual_nd_and_perturbation_frequencies(
    tmp_path: Path, three_objectives: bool,
) -> None:
    """Regression: a soluble-Nd assay and SD perturbations do not prove uptake/confidence."""
    output = _run_cli(tmp_path, three_objectives=three_objectives)
    report = (output / "MC_PARETO_REPORT.md").read_text()
    assert "residual soluble Nd" in report
    assert "does not establish cellular uptake" in report
    assert "not confidence in a biological winner" in report
    assert "perturbation sensitivity" in report
    assert "min Nd_uM remaining (lanthanide uptake)" not in report
    assert "min Nd_uM remaining (uptake)" not in report
    assert "high-confidence" not in str(mcp.__doc__)
    assert "doesn't bias Pareto membership materially" not in report
    assert "2 round-2 conditions" in report
    table = pd.read_csv(output / "mc_pareto_membership.tsv", sep="\t")
    assert {"pareto_frequency", "deterministic_pareto", "stability"} <= set(table)
    assert set(table.stability) <= {"stable", "borderline", "rare", "off-frontier"}


@pytest.mark.parametrize("combined", [False, True])
def test_paired_axis_label_stays_inside_rendered_canvas(combined: bool) -> None:
    frame = pd.DataFrame({
        "Condition_ID": ["A", "B"], "OD600_mean": [0.1, 0.2],
        "OD600_std": [0.01, 0.02], "Nd_uM_mean": [2.0, 3.0],
        "Nd_uM_std": [0.1, 0.2], "pareto_frequency": [0.2, 0.8],
    })
    fig = plt.figure(figsize=(12, 5) if combined else (7, 5.5))
    try:
        if combined:
            axes = fig.subplots(1, 2)
            mcp._draw_histogram(axes[0], frame, "t2")
            ax = axes[1]
        else:
            ax = fig.subplots()
        mcp._draw_scatter(fig, ax, frame, "t2", PAIRED_LABEL, bio="OD600")
        fig.tight_layout()
        fig.canvas.draw()
        bounds = ax.xaxis.label.get_window_extent(fig.canvas.get_renderer())
        assert fig.bbox.contains(bounds.x0, bounds.y0)
        assert fig.bbox.contains(bounds.x1, bounds.y1)
        assert "same source culture" in ax.get_xlabel()
        assert "separate preparations" in ax.get_xlabel()
    finally:
        plt.close(fig)
