"""
Tests for plate data statistical analysis.

Test coverage:
- Data loading and harmonization
- Control statistics calculation
- Normalization methods
- Outlier detection
- Replicate statistics
- Growth metrics
- Export functionality
"""

import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.analyze_plate_replicates import (
    calculate_control_statistics,
    calculate_growth_metrics,
    calculate_replicate_statistics,
    detect_outliers,
    export_results,
    load_plate_data,
    normalize_by_controls,
)


@pytest.fixture
def sample_plate_data():
    """Create sample plate data for testing."""
    data = {
        "Well": ["A1", "A2", "A3", "A4", "B1", "B2"],
        "Condition_ID": ["cond1", "cond1", "cond1", "cond1", "ctrl_media", "ctrl_media"],
        "Replicate": [1, 2, 3, 4, 0, 0],
        "OD600_t1": [0.10, 0.12, 0.11, 0.13, 0.05, 0.06],
        "OD600_t2": [0.30, 0.32, 0.31, 0.33, 0.05, 0.06],
        "OD600_t3": [0.50, 0.52, 0.51, 0.53, 0.05, 0.06],
        "Total_Phosphate_mM": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
        "(NH4)2SO4_mM": [2.0, 2.0, 2.0, 2.0, 2.0, 2.0],
        "CoCl2": [0.001, 0.001, 0.001, 0.001, 0.001, 0.001],
        "Succinate_mM": [5.0, 5.0, 5.0, 5.0, 5.0, 5.0],
        "Methanol_mM": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0],
        "PQQ": [0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
    }
    return pd.DataFrame(data)


@pytest.fixture
def temp_plate_files():
    """Create temporary plate files for testing load_plate_data."""
    temp_dir = tempfile.mkdtemp()
    temp_path = Path(temp_dir)

    # Plate 1 and 2 with standard naming
    plate1_data = {
        "Well": ["A1", "A2"],
        "Condition_ID": ["cond1", "cond1"],
        "Replicate": [1, 2],
        "OD600_t1": [0.10, 0.12],
        "OD600_t2": [0.30, 0.32],
        "OD600_t3": [0.50, 0.52],
        "Total_Phosphate_mM": [1.0, 1.0],
        "(NH4)2SO4_mM": [2.0, 2.0],
        "CoCl2": [0.001, 0.001],
        "Succinate_mM": [5.0, 5.0],
        "Methanol_mM": [10.0, 10.0],
        "PQQ": [0.01, 0.01],
        "Unnamed: 12": [np.nan, np.nan],
    }

    # Plate 3 with different timepoint naming
    plate3_data = {
        "Well": ["B1", "B2"],
        "Condition_ID": ["cond2", "cond2"],
        "Replicate": [1, 2],
        "OD600_17hrs": [0.15, 0.17],
        "OD600_30hrs": [0.35, 0.37],
        "OD600_46hrs": [0.55, 0.57],
        "Total_Phosphate_mM": [1.5, 1.5],
        "(NH4)2SO4_mM": [2.5, 2.5],
        "CoCl2": [0.002, 0.002],
        "Succinate_mM": [6.0, 6.0],
        "Methanol_mM": [12.0, 12.0],
        "PQQ": [0.02, 0.02],
    }

    pd.DataFrame(plate1_data).to_csv(temp_path / "plate1.tsv", sep="\t", index=False)
    pd.DataFrame(plate1_data).to_csv(temp_path / "plate2.tsv", sep="\t", index=False)
    pd.DataFrame(plate3_data).to_csv(temp_path / "plate3.tsv", sep="\t", index=False)

    yield temp_path


def test_load_plate_data(temp_plate_files):
    """Test loading and harmonization of plate data."""
    df = load_plate_data(temp_plate_files)

    # Check total rows (2 + 2 + 2 = 6)
    assert len(df) == 6

    # Check Plate column added
    assert "Plate" in df.columns
    assert set(df["Plate"]) == {"Plate_1", "Plate_2", "Plate_3"}

    # Check timepoint harmonization
    assert "OD600_t1" in df.columns
    assert "OD600_t2" in df.columns
    assert "OD600_t3" in df.columns
    assert "OD600_17hrs" not in df.columns
    assert "OD600_30hrs" not in df.columns
    assert "OD600_46hrs" not in df.columns

    # Check Unnamed column removed
    assert "Unnamed: 12" not in df.columns

    # Check Plate 3 data properly renamed
    plate3_data = df[df["Plate"] == "Plate_3"]
    assert not plate3_data.empty
    assert plate3_data["OD600_t1"].iloc[0] == 0.15


def test_calculate_control_statistics(sample_plate_data):
    """Test control well statistics calculation."""
    stats = calculate_control_statistics(sample_plate_data)

    # Check structure
    assert "OD600_t1" in stats
    assert "OD600_t2" in stats
    assert "OD600_t3" in stats

    # Check t1 statistics
    assert stats["OD600_t1"]["mean"] == pytest.approx(0.055, abs=0.001)
    assert stats["OD600_t1"]["std"] == pytest.approx(0.007, abs=0.001)
    assert stats["OD600_t1"]["n"] == 2
    assert stats["OD600_t1"]["min"] == 0.05
    assert stats["OD600_t1"]["max"] == 0.06

    # Check all timepoints present
    for tp in ["OD600_t1", "OD600_t2", "OD600_t3"]:
        assert "mean" in stats[tp]
        assert "std" in stats[tp]
        assert "median" in stats[tp]
        assert "min" in stats[tp]
        assert "max" in stats[tp]
        assert "n" in stats[tp]


def test_normalize_by_controls_subtract_mean(sample_plate_data):
    """Test subtract_mean normalization method."""
    control_stats = calculate_control_statistics(sample_plate_data)
    df_norm = normalize_by_controls(sample_plate_data, control_stats, method="subtract_mean")

    # Check normalized columns added
    assert "OD600_t1_norm" in df_norm.columns
    assert "OD600_t2_norm" in df_norm.columns
    assert "OD600_t3_norm" in df_norm.columns

    # Check normalization calculation
    # First experimental well: OD600_t1 = 0.10, control_mean = 0.055
    expected_t1 = 0.10 - 0.055
    assert df_norm.loc[0, "OD600_t1_norm"] == pytest.approx(expected_t1, abs=0.001)


def test_normalize_by_controls_divide_mean(sample_plate_data):
    """Test divide_mean normalization method."""
    control_stats = calculate_control_statistics(sample_plate_data)
    df_norm = normalize_by_controls(sample_plate_data, control_stats, method="divide_mean")

    # Check normalization calculation
    # First experimental well: OD600_t1 = 0.10, control_mean = 0.055
    expected_t1 = 0.10 / 0.055
    assert df_norm.loc[0, "OD600_t1_norm"] == pytest.approx(expected_t1, abs=0.01)


def test_normalize_by_controls_zscore(sample_plate_data):
    """Test zscore normalization method."""
    control_stats = calculate_control_statistics(sample_plate_data)
    df_norm = normalize_by_controls(sample_plate_data, control_stats, method="zscore")

    # Check normalization calculation
    # First experimental well: OD600_t1 = 0.10, control_mean = 0.055, control_std ≈ 0.007
    expected_t1 = (0.10 - 0.055) / control_stats["OD600_t1"]["std"]
    assert df_norm.loc[0, "OD600_t1_norm"] == pytest.approx(expected_t1, abs=0.1)


def test_normalize_by_controls_invalid_method(sample_plate_data):
    """Test that invalid normalization method raises error."""
    control_stats = calculate_control_statistics(sample_plate_data)

    with pytest.raises(ValueError, match="Unknown normalization method"):
        normalize_by_controls(sample_plate_data, control_stats, method="invalid")


def test_detect_outliers_zscore():
    """Test Z-score outlier detection."""
    values = np.array([1.0, 2.0, 2.1, 1.9, 10.0])  # Last value is outlier

    outliers = detect_outliers(values, method="zscore", threshold=1.5)

    assert len(outliers) == 5
    assert outliers[-1]  # Last value is outlier
    assert np.sum(outliers) >= 1  # At least one outlier


def test_detect_outliers_iqr():
    """Test IQR outlier detection."""
    values = np.array([1.0, 2.0, 2.1, 1.9, 2.2, 10.0])  # Last value is outlier

    outliers = detect_outliers(values, method="iqr", threshold=1.5)

    assert len(outliers) == 6
    assert outliers[-1]  # Last value is outlier


def test_detect_outliers_invalid_method():
    """Test that invalid outlier method raises error."""
    values = np.array([1.0, 2.0, 3.0])

    with pytest.raises(ValueError, match="Unknown outlier method"):
        detect_outliers(values, method="invalid")


def test_calculate_replicate_statistics(sample_plate_data):
    """Test replicate statistics calculation."""
    # Add normalized columns
    control_stats = calculate_control_statistics(sample_plate_data)
    df_norm = normalize_by_controls(sample_plate_data, control_stats, method="subtract_mean")

    summary = calculate_replicate_statistics(df_norm, use_normalized=True, mode="normalized")

    # Check structure
    assert "Condition_ID" in summary.columns
    assert "Replicate_count" in summary.columns
    assert "OD600_t1_norm_mean" in summary.columns
    assert "OD600_t1_norm_std" in summary.columns
    assert "OD600_t1_norm_cv" in summary.columns
    assert "max_OD600_norm" in summary.columns

    # Check only experimental conditions included (not controls)
    assert len(summary) == 1  # Only cond1
    assert summary["Condition_ID"].iloc[0] == "cond1"

    # Check replicate count
    assert summary["Replicate_count"].iloc[0] == 4

    # Check mean calculation
    # cond1 OD600_t1 values: [0.10, 0.12, 0.11, 0.13]
    # After normalization (subtract 0.055): [0.045, 0.065, 0.055, 0.075]
    expected_mean = np.mean([0.045, 0.065, 0.055, 0.075])
    assert summary["OD600_t1_norm_mean"].iloc[0] == pytest.approx(expected_mean, abs=0.001)

    # Check CV calculation (cv = std / mean)
    expected_std = np.std([0.045, 0.065, 0.055, 0.075], ddof=1)
    expected_cv = expected_std / expected_mean
    assert summary["OD600_t1_norm_cv"].iloc[0] == pytest.approx(expected_cv, abs=0.01)

    # Check max_OD calculation
    assert "max_OD600_norm" in summary.columns


def test_calculate_growth_metrics(sample_plate_data):
    """Test growth metrics calculation."""
    df_metrics = calculate_growth_metrics(sample_plate_data)

    # Check new columns added
    assert "max_OD" in df_metrics.columns
    assert "final_OD" in df_metrics.columns
    assert "delta_OD" in df_metrics.columns
    assert "growth_rate" in df_metrics.columns

    # Check max_OD calculation (first row)
    expected_max = max(0.10, 0.30, 0.50)
    assert df_metrics.loc[0, "max_OD"] == expected_max

    # Check final_OD
    assert df_metrics.loc[0, "final_OD"] == 0.50

    # Check delta_OD
    expected_delta = 0.50 - 0.10
    assert df_metrics.loc[0, "delta_OD"] == pytest.approx(expected_delta, abs=0.001)

    # Check growth_rate (log ratio)
    expected_rate = np.log(0.50 / 0.10)
    assert df_metrics.loc[0, "growth_rate"] == pytest.approx(expected_rate, abs=0.01)


def test_export_results(sample_plate_data):
    """Test export functionality."""
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Prepare data
        control_stats = calculate_control_statistics(sample_plate_data)
        df_norm = normalize_by_controls(sample_plate_data, control_stats, method="subtract_mean")
        df_raw = calculate_growth_metrics(sample_plate_data)
        summary = calculate_replicate_statistics(df_norm, use_normalized=True, mode="normalized")

        # Export (mode-suffixed filenames; use the normalized mode matching df_norm)
        export_results(df_raw, df_norm, summary, control_stats, temp_path, mode="normalized")

        # Check files created
        assert (temp_path / "processed_data_raw.tsv").exists()
        assert (temp_path / "processed_data_normalized.tsv").exists()
        assert (temp_path / "replicate_statistics_normalized.tsv").exists()
        assert (temp_path / "control_statistics.tsv").exists()

        # Check file contents
        exported_raw = pd.read_csv(temp_path / "processed_data_raw.tsv", sep="\t")
        assert len(exported_raw) == len(df_raw)
        assert "max_OD" in exported_raw.columns

        exported_norm = pd.read_csv(temp_path / "processed_data_normalized.tsv", sep="\t")
        assert "OD600_t1_norm" in exported_norm.columns

        exported_summary = pd.read_csv(temp_path / "replicate_statistics_normalized.tsv", sep="\t")
        assert "Condition_ID" in exported_summary.columns

        exported_controls = pd.read_csv(temp_path / "control_statistics.tsv", sep="\t")
        assert len(exported_controls) == 3  # Three timepoints


def test_calculate_replicate_statistics_raw(sample_plate_data):
    """Test replicate statistics with raw (non-normalized) data."""
    summary = calculate_replicate_statistics(sample_plate_data, use_normalized=False, mode="raw")

    # Check raw OD columns used
    assert "OD600_t1_mean" in summary.columns
    assert "OD600_t1_std" in summary.columns
    assert "OD600_t1_cv" in summary.columns
    assert "max_OD600" in summary.columns

    # Check mean calculation
    expected_mean = np.mean([0.10, 0.12, 0.11, 0.13])
    assert summary["OD600_t1_mean"].iloc[0] == pytest.approx(expected_mean, abs=0.001)


def test_calculate_replicate_statistics_ingredient_columns(sample_plate_data):
    """Test that ingredient columns are preserved in summary."""
    control_stats = calculate_control_statistics(sample_plate_data)
    df_norm = normalize_by_controls(sample_plate_data, control_stats, method="subtract_mean")

    summary = calculate_replicate_statistics(df_norm, use_normalized=True, mode="normalized")

    # Check ingredient columns present (with _first suffix from aggregation)
    ingredient_cols = [
        "Total_Phosphate_mM_first",
        "(NH4)2SO4_mM_first",
        "CoCl2_first",
        "Succinate_mM_first",
        "Methanol_mM_first",
        "PQQ_first",
    ]
    for col in ingredient_cols:
        assert col in summary.columns
        # Verify values match original data
        orig_col = col.replace("_first", "")
        assert summary[col].iloc[0] == sample_plate_data[orig_col].iloc[0]


def test_calculate_replicate_statistics_cv_zero_division():
    """Test that CV handles zero mean gracefully."""
    data = {
        "Well": ["A1", "A2"],
        "Condition_ID": ["cond1", "cond1"],
        "Replicate": [1, 2],
        "OD600_t1_norm": [0.0, 0.0],  # Zero mean
        "OD600_t2_norm": [0.1, 0.1],
        "OD600_t3_norm": [0.2, 0.2],
        "Total_Phosphate_mM": [1.0, 1.0],
        "(NH4)2SO4_mM": [2.0, 2.0],
        "CoCl2": [0.001, 0.001],
        "Succinate_mM": [5.0, 5.0],
        "Methanol_mM": [10.0, 10.0],
        "PQQ": [0.01, 0.01],
    }
    df = pd.DataFrame(data)

    summary = calculate_replicate_statistics(df, use_normalized=True, mode="normalized")

    # CV should be NaN when mean is zero
    assert pd.isna(summary["OD600_t1_norm_cv"].iloc[0])
