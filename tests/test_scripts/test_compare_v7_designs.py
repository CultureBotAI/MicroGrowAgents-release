"""Regression tests for MaxPro objective direction in scripts/compare_v7_designs.py (#1205)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from scripts import compare_v7_designs


def _write_design_fixture(
    base_dir: Path,
    *,
    random_criterion: float,
    long_criterion: float,
    random_converged: list[bool] | None = None,
    long_converged: list[bool] | None = None,
) -> Path:
    """Create minimal v7_random and v7_long design directories under base_dir."""
    if random_converged is None:
        random_converged = [False, False, False]
    if long_converged is None:
        long_converged = [True, True, True]

    designs_root = base_dir / "data/designs/MP_latinhypercube"
    random_dir = designs_root / "plate_designs_v7_random"
    long_dir = designs_root / "plate_designs_v7_long"
    random_dir.mkdir(parents=True, exist_ok=True)
    long_dir.mkdir(parents=True, exist_ok=True)

    def _metrics(criterion: float, converged: list[bool], n_iters: list[int], runtime: float) -> dict:
        return {
            "maxpro_criterion": criterion,
            "optimization_history": {
                "converged": converged,
                "n_iterations": n_iters,
            },
            "execution_time": runtime,
            "constraints": {
                "osmolarity": {"satisfied": True, "min": 120.0, "max": 780.0},
                "cn_ratio": {"satisfied": True, "min": 4.0, "max": 85.0},
            },
        }

    (random_dir / "quality_metrics_v7.json").write_text(
        json.dumps(_metrics(random_criterion, random_converged, [5, 5, 5], 60.0)),
        encoding="utf-8",
    )
    (long_dir / "quality_metrics_v7.json").write_text(
        json.dumps(_metrics(long_criterion, long_converged, [50, 50, 50], 600.0)),
        encoding="utf-8",
    )

    df = pd.DataFrame(
        {
            "condition_id": ["cond_1", "cond_2", "cond_3"],
            "block": [1, 2, 3],
            "Total_Phosphate": [10.0, 25.0, 40.0],
            "Methanol": [20.0, 80.0, 140.0],
        }
    )
    df.to_csv(random_dir / "design_matrix_v7.csv", index=False)
    df.to_csv(long_dir / "design_matrix_v7.csv", index=False)
    return base_dir


def test_lower_maxpro_criterion_is_reported_as_improvement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lower MaxPro criterion in v7_long is a positive reduction/improvement (#1205)."""
    _write_design_fixture(tmp_path, random_criterion=100.0, long_criterion=80.0)
    rc = compare_v7_designs.compare_designs(base_dir=tmp_path)
    assert rc == 0
    out = capsys.readouterr().out

    assert "Lower = Better Space-Filling" in out
    assert "Higher = Better" not in out
    assert "Objective reduction (improvement): +20.00%" in out
    assert "RECOMMENDATION: Use v7_long" in out
    # Must not claim statistical significance from arbitrary percentage thresholds (#1205).
    assert "Significant improvement" not in out


def test_higher_maxpro_criterion_is_reported_as_deterioration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A higher MaxPro criterion in v7_long is reported as a deterioration, never an improvement (#1205)."""
    _write_design_fixture(
        tmp_path,
        random_criterion=100.0,
        long_criterion=125.0,
        random_converged=[True, True, True],
        long_converged=[True, True, True],
    )
    rc = compare_v7_designs.compare_designs(base_dir=tmp_path)
    assert rc == 0
    out = capsys.readouterr().out

    assert "Objective reduction (improvement): -25.00%" in out
    assert "deteriorated" in out.lower()
    assert "RECOMMENDATION: Use v7_random" in out
    assert "Significant improvement" not in out


def test_v7_random_is_documented_as_short_maxpro_not_unoptimized_random(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Output clarifies that v7_random uses Sobol candidates + short MaxPro exchange (#1205)."""
    _write_design_fixture(tmp_path, random_criterion=100.0, long_criterion=95.0)
    rc = compare_v7_designs.compare_designs(base_dir=tmp_path)
    assert rc == 0
    out = capsys.readouterr().out
    assert "Sobol" in out and "not an unoptimized random" in out
