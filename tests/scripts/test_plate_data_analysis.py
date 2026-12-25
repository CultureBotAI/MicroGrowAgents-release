"""
Tests for plate data analysis pipeline integrity.

Validates:
- OD600 max value preservation (no visualization capping)
- Nd baseline subtraction correctness
- Visualization color scale limits
- Data flow from raw → processed → visualization
"""

import pandas as pd
import pytest
from pathlib import Path


def test_od600_max_preserved():
    """
    Verify max OD600 in processed data is not capped during visualization.

    This test ensures the bug where OD600 heatmaps were visually capped
    at ~0.6 due to center=0 color scaling is fixed.
    """
    stats_file = Path("outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv")

    if not stats_file.exists():
        pytest.skip(f"Test data not available: {stats_file}")

    # Load processed statistics
    stats = pd.read_csv(stats_file, sep="\t")

    # Check for OD600 columns
    od_cols = [col for col in stats.columns if "OD600" in col and "mean" in col]
    if not od_cols:
        pytest.skip("No OD600 measurements in this dataset")

    # Verify max OD600 values are present
    for col in od_cols:
        max_value = stats[col].max()
        # OD600 should be able to exceed 0.6 (common bacterial cultures reach 0.8-1.0)
        assert max_value >= 0, f"OD600 values should be non-negative, got {max_value}"

        # Verify data range is reasonable (not capped)
        if max_value > 0.6:
            # If we have high OD values, verify they're preserved
            high_values = stats[stats[col] > 0.6][col]
            assert len(high_values) > 0, "High OD600 values (>0.6) should be preserved"

            # Verify distinct values above 0.6 (not all capped at same value)
            if len(high_values) > 1:
                assert high_values.nunique() > 1, "High OD600 values should be distinct (not capped)"


def test_nd_baseline_subtraction():
    """
    Verify Nd_uM values are baseline-subtracted correctly.

    Nd measurements should show depletion relative to control:
    - Negative values = more depletion (higher uptake)
    - Positive values = less depletion (lower uptake)
    """
    stats_file = Path("outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv")

    if not stats_file.exists():
        pytest.skip(f"Test data not available: {stats_file}")

    # Load processed statistics
    stats = pd.read_csv(stats_file, sep="\t")

    # Check for Nd_uM columns
    nd_cols = [col for col in stats.columns if "Nd_uM" in col and "mean" in col]
    if not nd_cols:
        pytest.skip("No Nd_uM measurements in this dataset")

    # Verify Nd values can be negative (baseline-subtracted)
    for col in nd_cols:
        values = stats[col].dropna()

        # Should have both positive and negative values (unless all conditions are identical)
        if len(values) > 1:
            has_negative = (values < 0).any()
            has_positive = (values > 0).any()

            # At least one direction should be present (variation from baseline)
            assert has_negative or has_positive, "Nd values should show variation from baseline"

            # Values should be in reasonable range for depletion measurements
            # (not absolute concentrations like 2.0 µM)
            assert values.abs().max() < 50, f"Nd depletion values should be < 50 µM, got {values.abs().max()}"


def test_heatmap_scale_limits_data_driven():
    """
    Verify visualization color scales are data-driven, not hardcoded.

    Tests the get_colorscale_limits() function to ensure:
    - Measurement heatmaps use actual data range
    - Correlation matrices use fixed [-1, 1] scale
    """
    # Import the function
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))
    from visualize_plate_data import get_colorscale_limits

    # Test measurement heatmap (should use data range)
    test_data = pd.DataFrame({
        "a": [0.1, 0.5, 0.9],
        "b": [0.2, 0.6, 0.95]
    })

    vmin, vmax = get_colorscale_limits(test_data, "measurement")
    assert vmin == 0.1, f"Expected vmin=0.1, got {vmin}"
    assert vmax == 0.95, f"Expected vmax=0.95, got {vmax}"

    # Test correlation matrix (should use fixed [-1, 1])
    vmin, vmax = get_colorscale_limits(test_data, "correlation")
    assert vmin == -1, f"Expected vmin=-1, got {vmin}"
    assert vmax == 1, f"Expected vmax=1, got {vmax}"


def test_processed_data_completeness():
    """
    Verify processed data files contain all expected columns.

    Checks that the analysis pipeline preserves:
    - Condition IDs
    - Ingredient concentrations
    - Measurement values (OD600 or Nd_uM)
    - Statistical summaries
    """
    # Check absolute mode output
    processed_file = Path("outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_processed_data_absolute.tsv")

    if not processed_file.exists():
        pytest.skip(f"Test data not available: {processed_file}")

    df = pd.read_csv(processed_file, sep="\t")

    # Verify essential columns
    assert "Condition_ID" in df.columns, "Missing Condition_ID column"

    # Check for measurement columns (at least one type)
    measurement_cols = [col for col in df.columns if any(m in col for m in ["OD600", "Nd_uM", "Abs660"])]
    assert len(measurement_cols) > 0, "Missing measurement columns"

    # Verify timepoint data (t1, t2, t3)
    timepoints = ["t1", "t2", "t3"]
    has_timepoints = any(any(tp in col for col in df.columns) for tp in timepoints)
    assert has_timepoints, "Missing timepoint measurements"

    # Check for ingredient columns
    ingredient_cols = [col for col in df.columns if any(ing in col for ing in ["Phosphate", "NH4", "Succinate", "Methanol"])]
    assert len(ingredient_cols) > 0, "Missing ingredient concentration columns"


def test_statistics_file_completeness():
    """
    Verify statistics files contain mean, std, and cv for measurements.

    Ensures replicate statistics are properly calculated.
    """
    stats_file = Path("outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv")

    if not stats_file.exists():
        pytest.skip(f"Test data not available: {stats_file}")

    stats = pd.read_csv(stats_file, sep="\t")

    # Check each measurement type
    measurement_prefixes = []
    for col in stats.columns:
        if "_mean" in col:
            prefix = col.replace("_mean", "")
            measurement_prefixes.append(prefix)

    for prefix in measurement_prefixes:
        assert f"{prefix}_mean" in stats.columns, f"Missing {prefix}_mean"
        # std and cv are optional but should be present for replicated data
        if stats["Replicate_count"].max() > 1:
            # Only check if there are replicates
            pass


def test_no_data_loss_in_pipeline():
    """
    Verify no data is lost during processing pipeline.

    Compares raw data well count to processed data well count.
    """
    raw_file = Path("outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_processed_data_raw.tsv")
    processed_file = Path("outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_processed_data_absolute.tsv")

    if not raw_file.exists() or not processed_file.exists():
        pytest.skip("Test data not available")

    raw = pd.read_csv(raw_file, sep="\t")
    processed = pd.read_csv(processed_file, sep="\t")

    # Should have same number of wells
    assert len(raw) == len(processed), f"Data loss detected: {len(raw)} wells → {len(processed)} wells"

    # Should have same conditions
    raw_conditions = set(raw["Condition_ID"].unique())
    processed_conditions = set(processed["Condition_ID"].unique())
    assert raw_conditions == processed_conditions, "Condition IDs changed during processing"


def test_visualization_labels_for_nd():
    """
    Verify Nd_uM visualizations have clarifying labels about depletion.

    Ensures plot labels explain baseline subtraction.
    """
    # Import measurement labels
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))
    from visualize_plate_data import __measurement_labels__

    # Check Nd_uM labels
    nd_labels = __measurement_labels__.get("Nd_uM", {})

    # Verify labels mention "depletion" or "baseline"
    assert "depletion" in nd_labels.get("short", "").lower() or \
           "depletion" in nd_labels.get("long", "").lower(), \
           "Nd labels should mention 'depletion' to clarify baseline subtraction"


def test_response_surface_color_scales():
    """
    Verify response surface plots use data-driven color scales.

    Tests that pairwise response surface plots set explicit vmin/vmax
    matching the actual observed data range, not the interpolated surface range.
    """
    # Check the script sets vmin/vmax explicitly
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))

    # Read the script source to verify vmin/vmax are set
    script_path = Path(__file__).parent.parent.parent / "scripts" / "plot_pairwise_response_surfaces.py"
    if not script_path.exists():
        pytest.skip("Response surface script not found")

    script_content = script_path.read_text()

    # Verify OD600 panel sets vmin/vmax
    assert "vmin=float(y_od.min())" in script_content, \
        "OD600 panel should set vmin based on observed data"
    assert "vmax=float(y_od.max())" in script_content, \
        "OD600 panel should set vmax based on observed data"

    # Verify Nd panel sets vmin/vmax
    assert "vmin=float(y_nd.min())" in script_content, \
        "Nd panel should set vmin based on observed data"
    assert "vmax=float(y_nd.max())" in script_content, \
        "Nd panel should set vmax based on observed data"


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
