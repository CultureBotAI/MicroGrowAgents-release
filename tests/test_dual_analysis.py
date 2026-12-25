"""
Tests for dual analysis pipeline (absolute and relative modes).

Tests the refactored analysis system that supports both:
- Absolute analysis: raw OD600 values
- Relative analysis: variation vs baseline metrics
"""

import numpy as np
import pandas as pd
import pytest
from pathlib import Path

# Import functions from analyze_plate_replicates
# Note: We'll need to update these imports after refactoring
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from analyze_plate_replicates import (
    calculate_control_statistics,
    calculate_replicate_statistics,
)


@pytest.fixture
def sample_plate_data():
    """
    Create sample plate data for testing.

    Returns
    -------
    pd.DataFrame
        Sample plate data with control and experimental wells
    """
    data = {
        "Well": ["A1", "A2", "A3", "B1", "B2", "B3", "C1", "C2", "C3"],
        "Plate": ["Plate_1"] * 9,
        "Condition_ID": [
            "ctrl_media", "ctrl_media", "ctrl_media",  # Controls
            "MPOB_040", "MPOB_040", "MPOB_040",        # Experimental condition 1
            "MPOB_041", "MPOB_041", "MPOB_041",        # Experimental condition 2
        ],
        "Replicate": [1, 2, 3, 1, 2, 3, 1, 2, 3],
        # Control baseline: 0.100, 0.200, 0.330
        # MPOB_040 (2x better): 0.200, 0.400, 0.660
        # MPOB_041 (same): 0.100, 0.200, 0.330
        "OD600_t1": [0.100, 0.105, 0.095,  # Control mean: 0.100
                     0.200, 0.210, 0.190,  # MPOB_040 mean: 0.200 (2x)
                     0.100, 0.105, 0.095], # MPOB_041 mean: 0.100 (1x)
        "OD600_t2": [0.200, 0.210, 0.190,  # Control mean: 0.200
                     0.400, 0.420, 0.380,  # MPOB_040 mean: 0.400 (2x)
                     0.200, 0.210, 0.190], # MPOB_041 mean: 0.200 (1x)
        "OD600_t3": [0.330, 0.340, 0.320,  # Control mean: 0.330
                     0.660, 0.680, 0.640,  # MPOB_040 mean: 0.660 (2x)
                     0.330, 0.340, 0.320], # MPOB_041 mean: 0.330 (1x)
        # Add ingredient columns
        "Total_Phosphate_mM": [0.0] * 9,
        "(NH4)2SO4_mM": [0.0] * 9,
        "CoCl2": [0.0] * 9,
        "Succinate_mM": [0.0] * 9,
        "Methanol_mM": [0.0] * 9,
        "PQQ": [0.0] * 9,
    }
    return pd.DataFrame(data)


@pytest.fixture
def control_statistics(sample_plate_data):
    """Calculate control statistics from sample data."""
    return calculate_control_statistics(sample_plate_data)


class TestAbsoluteAnalysis:
    """Tests for absolute analysis mode (raw OD600 values)."""

    def test_absolute_no_subtraction(self, sample_plate_data, control_statistics):
        """
        Test that absolute analysis preserves raw OD600 values.

        Absolute mode should NOT subtract control mean.
        """
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="absolute"
        )

        # Check that absolute columns exist
        assert "OD600_t1_absolute" in df_processed.columns
        assert "OD600_t2_absolute" in df_processed.columns
        assert "OD600_t3_absolute" in df_processed.columns

        # Check that values match raw OD600 (no subtraction)
        np.testing.assert_array_almost_equal(
            df_processed["OD600_t1_absolute"].values,
            sample_plate_data["OD600_t1"].values
        )
        np.testing.assert_array_almost_equal(
            df_processed["OD600_t2_absolute"].values,
            sample_plate_data["OD600_t2"].values
        )
        np.testing.assert_array_almost_equal(
            df_processed["OD600_t3_absolute"].values,
            sample_plate_data["OD600_t3"].values
        )

    def test_absolute_column_naming(self, sample_plate_data, control_statistics):
        """Test that absolute mode uses correct column naming convention."""
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="absolute"
        )

        # All processed columns should end with "_absolute"
        absolute_cols = [col for col in df_processed.columns if "_absolute" in col]
        assert len(absolute_cols) == 3  # t1, t2, t3
        assert all("absolute" in col for col in absolute_cols)

    def test_absolute_preserves_experimental_values(self, sample_plate_data, control_statistics):
        """
        Test that experimental wells retain their actual OD600 values.

        For MPOB_040 (2x better than control):
        - t1: 0.200 (not 0.100 after subtraction)
        - t2: 0.400 (not 0.200)
        - t3: 0.660 (not 0.330)
        """
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="absolute"
        )

        # Get MPOB_040 data
        mpob_040 = df_processed[df_processed["Condition_ID"] == "MPOB_040"]

        # Check that values are actual OD600, not subtracted
        assert mpob_040["OD600_t1_absolute"].mean() == pytest.approx(0.200, rel=0.01)
        assert mpob_040["OD600_t2_absolute"].mean() == pytest.approx(0.400, rel=0.01)
        assert mpob_040["OD600_t3_absolute"].mean() == pytest.approx(0.660, rel=0.01)

        # Not the subtracted values
        assert mpob_040["OD600_t3_absolute"].mean() != pytest.approx(0.330, rel=0.01)


class TestRelativeAnalysis:
    """Tests for relative analysis mode (variation vs baseline)."""

    def test_relative_fold_change(self, sample_plate_data, control_statistics):
        """
        Test fold-change calculation.

        Fold-change = OD_variation / OD_baseline

        Expected for MPOB_040 (2x better):
        - t1: 0.200 / 0.100 = 2.0
        - t2: 0.400 / 0.200 = 2.0
        - t3: 0.660 / 0.330 = 2.0
        """
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="relative"
        )

        # Check fold-change columns exist
        assert "OD600_t1_fold_change" in df_processed.columns
        assert "OD600_t2_fold_change" in df_processed.columns
        assert "OD600_t3_fold_change" in df_processed.columns

        # Get MPOB_040 data (2x better than baseline)
        mpob_040 = df_processed[df_processed["Condition_ID"] == "MPOB_040"]

        assert mpob_040["OD600_t1_fold_change"].mean() == pytest.approx(2.0, rel=0.01)
        assert mpob_040["OD600_t2_fold_change"].mean() == pytest.approx(2.0, rel=0.01)
        assert mpob_040["OD600_t3_fold_change"].mean() == pytest.approx(2.0, rel=0.01)

        # Get MPOB_041 data (same as baseline)
        mpob_041 = df_processed[df_processed["Condition_ID"] == "MPOB_041"]

        assert mpob_041["OD600_t1_fold_change"].mean() == pytest.approx(1.0, rel=0.01)
        assert mpob_041["OD600_t2_fold_change"].mean() == pytest.approx(1.0, rel=0.01)
        assert mpob_041["OD600_t3_fold_change"].mean() == pytest.approx(1.0, rel=0.01)

    def test_relative_difference(self, sample_plate_data, control_statistics):
        """
        Test difference calculation.

        Difference = OD_variation - OD_baseline

        Expected for MPOB_040:
        - t1: 0.200 - 0.100 = 0.100
        - t2: 0.400 - 0.200 = 0.200
        - t3: 0.660 - 0.330 = 0.330
        """
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="relative"
        )

        # Check difference columns exist
        assert "OD600_t1_difference" in df_processed.columns
        assert "OD600_t2_difference" in df_processed.columns
        assert "OD600_t3_difference" in df_processed.columns

        # Get MPOB_040 data
        mpob_040 = df_processed[df_processed["Condition_ID"] == "MPOB_040"]

        assert mpob_040["OD600_t1_difference"].mean() == pytest.approx(0.100, rel=0.01)
        assert mpob_040["OD600_t2_difference"].mean() == pytest.approx(0.200, rel=0.01)
        assert mpob_040["OD600_t3_difference"].mean() == pytest.approx(0.330, rel=0.01)

        # Get MPOB_041 data (same as baseline, difference should be ~0)
        mpob_041 = df_processed[df_processed["Condition_ID"] == "MPOB_041"]

        assert mpob_041["OD600_t1_difference"].mean() == pytest.approx(0.0, abs=0.01)
        assert mpob_041["OD600_t2_difference"].mean() == pytest.approx(0.0, abs=0.01)
        assert mpob_041["OD600_t3_difference"].mean() == pytest.approx(0.0, abs=0.01)

    def test_relative_percent_change(self, sample_plate_data, control_statistics):
        """
        Test percent change calculation.

        Percent change = (OD_variation - OD_baseline) / OD_baseline * 100

        Expected for MPOB_040 (2x = 100% improvement):
        - t1: (0.200 - 0.100) / 0.100 * 100 = 100%
        - t2: (0.400 - 0.200) / 0.200 * 100 = 100%
        - t3: (0.660 - 0.330) / 0.330 * 100 = 100%
        """
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="relative"
        )

        # Check percent change columns exist
        assert "OD600_t1_pct_change" in df_processed.columns
        assert "OD600_t2_pct_change" in df_processed.columns
        assert "OD600_t3_pct_change" in df_processed.columns

        # Get MPOB_040 data
        mpob_040 = df_processed[df_processed["Condition_ID"] == "MPOB_040"]

        assert mpob_040["OD600_t1_pct_change"].mean() == pytest.approx(100.0, rel=0.01)
        assert mpob_040["OD600_t2_pct_change"].mean() == pytest.approx(100.0, rel=0.01)
        assert mpob_040["OD600_t3_pct_change"].mean() == pytest.approx(100.0, rel=0.01)

        # Get MPOB_041 data (same as baseline, 0% change)
        mpob_041 = df_processed[df_processed["Condition_ID"] == "MPOB_041"]

        assert mpob_041["OD600_t1_pct_change"].mean() == pytest.approx(0.0, abs=1.0)
        assert mpob_041["OD600_t2_pct_change"].mean() == pytest.approx(0.0, abs=1.0)
        assert mpob_041["OD600_t3_pct_change"].mean() == pytest.approx(0.0, abs=1.0)

    def test_relative_all_metrics_consistent(self, sample_plate_data, control_statistics):
        """
        Test that all relative metrics are mathematically consistent.

        For a 2x fold-change:
        - fold_change should be 2.0
        - pct_change should be 100%
        - difference should equal baseline value
        """
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="relative"
        )

        # Get MPOB_040 data (2x better)
        mpob_040 = df_processed[df_processed["Condition_ID"] == "MPOB_040"]

        # At t3: fold_change=2.0, pct_change=100%, difference=0.330
        fc_t3 = mpob_040["OD600_t3_fold_change"].mean()
        pc_t3 = mpob_040["OD600_t3_pct_change"].mean()
        diff_t3 = mpob_040["OD600_t3_difference"].mean()

        # Verify consistency
        assert fc_t3 == pytest.approx(2.0, rel=0.01)
        assert pc_t3 == pytest.approx((fc_t3 - 1) * 100, rel=0.01)
        assert diff_t3 == pytest.approx(control_statistics["OD600_t3"]["mean"], rel=0.01)


class TestReplicateStatistics:
    """Tests for replicate statistics with both modes."""

    def test_replicate_stats_absolute_mode(self, sample_plate_data, control_statistics):
        """Test replicate statistics calculation for absolute mode."""
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="absolute"
        )

        # Calculate replicate statistics
        stats = calculate_replicate_statistics(df_processed, mode="absolute")

        # Check that statistics are calculated for experimental conditions
        assert len(stats) == 2  # MPOB_040, MPOB_041 (controls excluded)
        assert "MPOB_040" in stats["Condition_ID"].values
        assert "MPOB_041" in stats["Condition_ID"].values

        # Check column naming convention
        absolute_cols = [col for col in stats.columns if "_absolute" in col]
        assert len(absolute_cols) > 0

    def test_replicate_stats_relative_mode(self, sample_plate_data, control_statistics):
        """Test replicate statistics calculation for relative mode."""
        from analyze_plate_replicates import process_by_controls

        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="relative"
        )

        # Calculate replicate statistics
        stats = calculate_replicate_statistics(df_processed, mode="relative")

        # Check that statistics are calculated
        assert len(stats) == 2

        # Check that relative metric columns are present
        fold_change_cols = [col for col in stats.columns if "fold_change" in col]
        assert len(fold_change_cols) > 0


class TestDualPipeline:
    """Tests for dual-pipeline operation (both modes running together)."""

    def test_both_modes_no_conflict(self, sample_plate_data, control_statistics):
        """
        Test that both modes can run without conflicts.

        Both should process the same input data and produce separate outputs.
        """
        from analyze_plate_replicates import process_by_controls

        # Run absolute mode
        df_absolute = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="absolute"
        )

        # Run relative mode
        df_relative = process_by_controls(
            sample_plate_data,
            control_statistics,
            mode="relative"
        )

        # Both should have the same number of rows
        assert len(df_absolute) == len(df_relative)

        # Both should preserve original columns
        assert all(col in df_absolute.columns for col in sample_plate_data.columns)
        assert all(col in df_relative.columns for col in sample_plate_data.columns)

        # Column sets should be distinct
        absolute_cols = set(col for col in df_absolute.columns if "_absolute" in col)
        relative_cols = set(col for col in df_relative.columns if "fold_change" in col or "difference" in col or "pct_change" in col)

        assert len(absolute_cols.intersection(relative_cols)) == 0  # No overlap

    def test_control_statistics_identical(self, sample_plate_data):
        """
        Test that control statistics are identical for both modes.

        Control statistics calculation should be independent of mode.
        """
        # Calculate control statistics
        stats = calculate_control_statistics(sample_plate_data)

        # Should have statistics for all timepoints
        assert "OD600_t1" in stats
        assert "OD600_t2" in stats
        assert "OD600_t3" in stats

        # Control means should match expected values
        assert stats["OD600_t1"]["mean"] == pytest.approx(0.100, rel=0.01)
        assert stats["OD600_t2"]["mean"] == pytest.approx(0.200, rel=0.01)
        assert stats["OD600_t3"]["mean"] == pytest.approx(0.330, rel=0.01)


class TestModeParameter:
    """Tests for mode parameter validation and error handling."""

    def test_invalid_mode_raises_error(self, sample_plate_data, control_statistics):
        """Test that invalid mode parameter raises appropriate error."""
        from analyze_plate_replicates import process_by_controls

        with pytest.raises(ValueError, match="Unknown analysis mode"):
            process_by_controls(
                sample_plate_data,
                control_statistics,
                mode="invalid_mode"
            )

    def test_mode_case_sensitive(self, sample_plate_data, control_statistics):
        """Test that mode parameter is case-sensitive."""
        from analyze_plate_replicates import process_by_controls

        # These should fail
        with pytest.raises(ValueError):
            process_by_controls(sample_plate_data, control_statistics, mode="ABSOLUTE")

        with pytest.raises(ValueError):
            process_by_controls(sample_plate_data, control_statistics, mode="Relative")


class TestBackwardCompatibility:
    """Tests for backward compatibility with existing code."""

    def test_default_mode_is_absolute(self, sample_plate_data, control_statistics):
        """
        Test that default mode is absolute (preserves existing behavior).

        This ensures existing scripts continue to work without modification.
        """
        from analyze_plate_replicates import process_by_controls

        # Call without mode parameter (should default to absolute)
        df_processed = process_by_controls(
            sample_plate_data,
            control_statistics
        )

        # Should have absolute columns
        assert "OD600_t1_absolute" in df_processed.columns

        # Values should match raw OD600
        np.testing.assert_array_almost_equal(
            df_processed["OD600_t1_absolute"].values,
            sample_plate_data["OD600_t1"].values
        )
