"""
Tests for plate data visualization.

Test coverage:
- Plot generation functions
- File outputs
- Data integrity checks
"""

import tempfile
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pytest

# Use non-interactive backend for testing
matplotlib.use('Agg')

from scripts.visualize_plate_data import (
    plot_dose_response,
    plot_growth_curves,
    plot_heatmaps,
    plot_pca,
    plot_replicate_variability,
    plot_summary_statistics,
)


@pytest.fixture
def sample_analysis_data():
    """Create sample analysis data for visualization testing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Create processed_data_normalized.tsv
        normalized_data = []
        for cond_idx in range(3):
            for rep in range(4):
                normalized_data.append({
                    "Well": f"A{cond_idx*4 + rep + 1}",
                    "Condition_ID": f"cond{cond_idx+1}",
                    "Replicate": rep + 1,
                    "OD600_t1": 0.1 + cond_idx * 0.05,
                    "OD600_t2": 0.3 + cond_idx * 0.05,
                    "OD600_t3": 0.5 + cond_idx * 0.05,
                    "OD600_t1_norm": 0.05 + cond_idx * 0.05,
                    "OD600_t2_norm": 0.25 + cond_idx * 0.05,
                    "OD600_t3_norm": 0.45 + cond_idx * 0.05,
                    "Total_Phosphate_mM": 1.0 + cond_idx,
                    "(NH4)2SO4_mM": 2.0 + cond_idx,
                    "CoCl2": 0.001 * (cond_idx + 1),
                    "Succinate_mM": 5.0 + cond_idx,
                    "Methanol_mM": 10.0 + cond_idx,
                    "PQQ": 0.01 * (cond_idx + 1),
                })

        pd.DataFrame(normalized_data).to_csv(
            temp_path / "processed_data_normalized.tsv", sep="\t", index=False
        )

        # Create replicate_statistics.tsv
        summary_data = []
        for cond_idx in range(3):
            summary_data.append({
                "Condition_ID": f"cond{cond_idx+1}",
                "Replicate_count": 4,
                "OD600_t1_norm_mean": 0.05 + cond_idx * 0.05,
                "OD600_t1_norm_std": 0.005,
                "OD600_t2_norm_mean": 0.25 + cond_idx * 0.05,
                "OD600_t2_norm_std": 0.01,
                "OD600_t3_norm_mean": 0.45 + cond_idx * 0.05,
                "OD600_t3_norm_std": 0.015,
                "OD600_t1_norm_cv": 0.1,
                "OD600_t2_norm_cv": 0.04,
                "OD600_t3_norm_cv": 0.033,
                "max_OD600_norm": 0.45 + cond_idx * 0.05,
                "Total_Phosphate_mM_first": 1.0 + cond_idx,
                "(NH4)2SO4_mM_first": 2.0 + cond_idx,
                "CoCl2_first": 0.001 * (cond_idx + 1),
                "Succinate_mM_first": 5.0 + cond_idx,
                "Methanol_mM_first": 10.0 + cond_idx,
                "PQQ_first": 0.01 * (cond_idx + 1),
            })

        pd.DataFrame(summary_data).to_csv(
            temp_path / "replicate_statistics.tsv", sep="\t", index=False
        )

        yield temp_path


def test_plot_growth_curves(sample_analysis_data):
    """Test growth curves plotting."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    # Plot should not raise errors
    plot_growth_curves(df, sample_analysis_data)

    # Check files created
    assert (sample_analysis_data / "growth_curves.png").exists()
    assert (sample_analysis_data / "growth_curves.pdf").exists()

    # Check file sizes (should be non-empty)
    assert (sample_analysis_data / "growth_curves.png").stat().st_size > 1000
    assert (sample_analysis_data / "growth_curves.pdf").stat().st_size > 1000


def test_plot_dose_response(sample_analysis_data):
    """Test dose-response curves plotting."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    plot_dose_response(df, sample_analysis_data)

    # Check files created
    assert (sample_analysis_data / "dose_response_curves.png").exists()
    assert (sample_analysis_data / "dose_response_curves.pdf").exists()

    # Check file sizes
    assert (sample_analysis_data / "dose_response_curves.png").stat().st_size > 1000
    assert (sample_analysis_data / "dose_response_curves.pdf").stat().st_size > 1000


def test_plot_heatmaps(sample_analysis_data):
    """Test heatmap plotting."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    plot_heatmaps(df, sample_analysis_data)

    # Check files created
    assert (sample_analysis_data / "heatmaps.png").exists()
    assert (sample_analysis_data / "heatmaps.pdf").exists()

    # Check file sizes
    assert (sample_analysis_data / "heatmaps.png").stat().st_size > 1000
    assert (sample_analysis_data / "heatmaps.pdf").stat().st_size > 1000


def test_plot_replicate_variability(sample_analysis_data):
    """Test replicate variability plotting."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    plot_replicate_variability(df, sample_analysis_data)

    # Check files created
    assert (sample_analysis_data / "replicate_variability.png").exists()
    assert (sample_analysis_data / "replicate_variability.pdf").exists()

    # Check file sizes
    assert (sample_analysis_data / "replicate_variability.png").stat().st_size > 1000
    assert (sample_analysis_data / "replicate_variability.pdf").stat().st_size > 1000


def test_plot_pca(sample_analysis_data):
    """Test PCA plotting."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    plot_pca(df, sample_analysis_data)

    # Check files created
    assert (sample_analysis_data / "pca_ingredient_space.png").exists()
    assert (sample_analysis_data / "pca_ingredient_space.pdf").exists()

    # Check file sizes
    assert (sample_analysis_data / "pca_ingredient_space.png").stat().st_size > 1000
    assert (sample_analysis_data / "pca_ingredient_space.pdf").stat().st_size > 1000


def test_plot_summary_statistics(sample_analysis_data):
    """Test summary statistics plotting."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    plot_summary_statistics(df, sample_analysis_data)

    # Check files created
    assert (sample_analysis_data / "summary_statistics.png").exists()
    assert (sample_analysis_data / "summary_statistics.pdf").exists()

    # Check file sizes
    assert (sample_analysis_data / "summary_statistics.png").stat().st_size > 1000
    assert (sample_analysis_data / "summary_statistics.pdf").stat().st_size > 1000


def test_all_plots_generate_without_errors(sample_analysis_data):
    """Test that all plotting functions complete without errors."""
    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    # Run all plotting functions
    plot_growth_curves(df, sample_analysis_data)
    plot_dose_response(df, sample_analysis_data)
    plot_heatmaps(df, sample_analysis_data)
    plot_replicate_variability(df, sample_analysis_data)
    plot_pca(df, sample_analysis_data)
    plot_summary_statistics(df, sample_analysis_data)

    # Check all expected files exist
    expected_files = [
        "growth_curves.png",
        "growth_curves.pdf",
        "dose_response_curves.png",
        "dose_response_curves.pdf",
        "heatmaps.png",
        "heatmaps.pdf",
        "replicate_variability.png",
        "replicate_variability.pdf",
        "pca_ingredient_space.png",
        "pca_ingredient_space.pdf",
        "summary_statistics.png",
        "summary_statistics.pdf",
    ]

    for fname in expected_files:
        assert (sample_analysis_data / fname).exists(), f"Missing file: {fname}"


def test_plot_with_larger_dataset(sample_analysis_data):
    """Test plotting with a larger dataset (more conditions)."""
    # Create larger dataset
    normalized_data = []
    summary_data = []

    for cond_idx in range(50):  # 50 conditions
        for rep in range(4):
            normalized_data.append({
                "Well": f"Well{cond_idx*4 + rep}",
                "Condition_ID": f"cond{cond_idx+1}",
                "Replicate": rep + 1,
                "OD600_t1_norm": 0.05 + np.random.normal(0, 0.01),
                "OD600_t2_norm": 0.25 + np.random.normal(0, 0.02),
                "OD600_t3_norm": 0.45 + np.random.normal(0, 0.03),
                "Total_Phosphate_mM": 1.0 + cond_idx * 0.5,
                "(NH4)2SO4_mM": 2.0 + cond_idx * 0.1,
                "CoCl2": 0.001 * (cond_idx + 1),
                "Succinate_mM": 5.0 + cond_idx * 0.2,
                "Methanol_mM": 10.0 + cond_idx * 0.3,
                "PQQ": 0.01 * (cond_idx + 1),
            })

        summary_data.append({
            "Condition_ID": f"cond{cond_idx+1}",
            "Replicate_count": 4,
            "OD600_t1_norm_mean": 0.05 + np.random.normal(0, 0.01),
            "OD600_t1_norm_std": 0.005,
            "OD600_t2_norm_mean": 0.25 + np.random.normal(0, 0.02),
            "OD600_t2_norm_std": 0.01,
            "OD600_t3_norm_mean": 0.45 + np.random.normal(0, 0.03),
            "OD600_t3_norm_std": 0.015,
            "OD600_t1_norm_cv": 0.1,
            "OD600_t2_norm_cv": 0.04,
            "OD600_t3_norm_cv": 0.033,
            "max_OD600_norm": 0.45 + np.random.normal(0, 0.03),
            "Total_Phosphate_mM_first": 1.0 + cond_idx * 0.5,
            "(NH4)2SO4_mM_first": 2.0 + cond_idx * 0.1,
            "CoCl2_first": 0.001 * (cond_idx + 1),
            "Succinate_mM_first": 5.0 + cond_idx * 0.2,
            "Methanol_mM_first": 10.0 + cond_idx * 0.3,
            "PQQ_first": 0.01 * (cond_idx + 1),
        })

    pd.DataFrame(normalized_data).to_csv(
        sample_analysis_data / "processed_data_normalized.tsv", sep="\t", index=False
    )
    pd.DataFrame(summary_data).to_csv(
        sample_analysis_data / "replicate_statistics.tsv", sep="\t", index=False
    )

    df = pd.read_csv(sample_analysis_data / "processed_data_normalized.tsv", sep="\t")

    # Should handle larger dataset without errors
    plot_growth_curves(df, sample_analysis_data)
    plot_dose_response(df, sample_analysis_data)
    plot_pca(df, sample_analysis_data)

    # Verify files created
    assert (sample_analysis_data / "growth_curves.png").exists()
    assert (sample_analysis_data / "dose_response_curves.png").exists()
    assert (sample_analysis_data / "pca_ingredient_space.png").exists()
