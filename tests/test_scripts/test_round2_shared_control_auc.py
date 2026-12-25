"""Input-contract regression tests for supplementary analysis #1253."""

import numpy as np
import pandas as pd
import pytest
import subprocess
import sys
import warnings
from pathlib import Path

from scripts.analyze_round2_shared_control_auc import (
    analyze,
    check_pin,
    prepare_output,
    validate_screen,
    verify_measured_auc,
    write_report,
)


def screen():
    rows = []
    for medium in range(69):
        for rep in range(4):
            rows.append((medium % 4 + 1, f"W{medium}_{rep}", f"MPOB_{medium + 1:03d}", 1.0))
    for plate in range(1, 5):
        rows.extend((plate, f"C{i}", "ctrl_media", 1.0) for i in range(4))
    return pd.DataFrame(rows, columns=["plate", "well", "condition", "auc"])


def test_complete_screen_and_split_candidate():
    wells = screen()
    validate_screen(wells)
    wells.loc[0, "plate"] = 2
    with pytest.raises(ValueError, match="one plate"):
        validate_screen(wells)


def test_missing_control_and_duplicate_identity():
    wells = screen()
    with pytest.raises(ValueError, match="292"):
        validate_screen(wells.iloc[:-1])
    wells.loc[1, "well"] = wells.loc[0, "well"]
    with pytest.raises(ValueError, match="duplicate"):
        validate_screen(wells)


def test_measured_auc_keeps_signed_area_and_checks_reference():
    time = np.array([0.0, 1.0, 2.0])
    signal = np.array([3.0, 2.0, 5.0])
    assert verify_measured_auc(time, signal, 0.0) == 0.0
    with pytest.raises(ValueError, match="AUC mismatch"):
        verify_measured_auc(time, signal, 1.0)
    with pytest.raises(ValueError, match="strictly increasing"):
        verify_measured_auc(time[::-1], signal, 0.0)


def test_pin_mismatch_leaves_input_unchanged(tmp_path):
    source = tmp_path / "source.tsv"
    source.write_bytes(b"retained scientific data")
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        check_pin(source, "0" * 64)
    assert source.read_bytes() == b"retained scientific data"


def test_output_directory_must_be_new_even_if_empty(tmp_path):
    with pytest.raises(FileExistsError):
        prepare_output(tmp_path)
    output = tmp_path / "new"
    prepare_output(output)
    assert output.is_dir()


def test_direct_cli_help_from_outside_checkout(tmp_path):
    script = Path(__file__).resolve().parents[2] / "scripts/analyze_round2_shared_control_auc.py"
    result = subprocess.run([sys.executable, str(script), "--help"], cwd=tmp_path,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "--input-root" in result.stdout


def test_constant_candidate_values_have_undefined_correlations():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tables = analyze(screen(), seed=1, iterations=100)
    agreement = tables["rank_agreement"]
    assert agreement[["spearman", "kendall_tau_b"]].isna().all().all()
    np.testing.assert_allclose(agreement.top5_shared_weight, 5.0)
    np.testing.assert_allclose(agreement.top5_jaccard, 1.0)
    np.testing.assert_array_equal(agreement.max_absolute_rank_shift, 0.0)
    np.testing.assert_array_equal(tables["candidate_estimates"]["rank"], 35.0)


@pytest.mark.parametrize("all_controls_zero", [False, True])
def test_zero_control_mean_report_is_explicitly_undefined(tmp_path, all_controls_zero):
    wells = screen()
    candidates = wells.condition != "ctrl_media"
    wells.loc[candidates, "auc"] = (
        wells.loc[candidates, "condition"].str.removeprefix("MPOB_").astype(float)
    )
    controls = ~candidates
    wells.loc[controls & ((wells.plate == 1) | all_controls_zero), "auc"] = 0.0
    diagnostics = {"plates": [{"end_h": 47.665833}], "poor_fit_wells_retained": 0}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tables = analyze(wells, seed=1, iterations=100)
        write_report(tables, diagnostics, tmp_path, seed=1, iterations=100)
    report = (tmp_path / "REPORT.md").read_text()
    assert "largest/smallest mean ratio: undefined (minimum control mean is zero)" in report
    ratio = tables["candidate_estimates"].query("method == 'ratio'")
    assert ratio["rank"].isna().all()
    assert (ratio.valid_ranking_iterations == 0).all()
