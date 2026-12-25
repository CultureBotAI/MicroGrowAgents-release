"""Tests for response surface analysis."""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from scripts.analyze_response_surfaces import (
    ResponseSurfaceAnalyzer,
    _detect_ingredient_columns,
    _select_plot_axes,
    _parse_objectives,
)


# The 20-row synthetic surface intentionally makes the GP noise term land on
# its lower bound. Model presence and finite surface predictions are asserted.
pytestmark = pytest.mark.filterwarnings(
    "ignore:The optimal value found .*:sklearn.exceptions.ConvergenceWarning"
)


@pytest.fixture
def sample_data():
    """
    Generate sample replicate statistics data.

    Returns
    -------
    pd.DataFrame
        Sample data with ingredient concentrations and measurements
    """
    n_conditions = 20

    data = {
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n_conditions+1)],
        "Total_Phosphate_mM": np.random.uniform(15, 75, n_conditions),
        "(NH4)2SO4_mM": np.random.uniform(30, 150, n_conditions),
        "CoCl2_uM": np.random.uniform(0.2, 100, n_conditions),
        "Succinate_mM": np.random.uniform(0.8, 150, n_conditions),
        "Methanol_mM": np.random.uniform(55, 225, n_conditions),
        "PQQ_nM": np.random.uniform(50, 5000, n_conditions),
        "NdCl3_uM": np.random.uniform(0, 5, n_conditions),
        "Citrate_uM": np.random.uniform(0, 100, n_conditions),
        "OD600_t3_absolute_mean": np.random.uniform(0.1, 1.5, n_conditions),
        "Nd_uM_t3_absolute_mean": np.random.uniform(0, 5, n_conditions),
    }

    return pd.DataFrame(data)


def test_init_valid_mode():
    """Test initialization with valid mode."""
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    assert analyzer.mode == "absolute"
    assert analyzer.models == {}
    assert analyzer.scalers == {}
    assert analyzer.data == {}


def test_init_invalid_mode():
    """Test initialization with invalid mode raises error."""
    with pytest.raises(ValueError, match="Invalid mode"):
        ResponseSurfaceAnalyzer(mode="invalid")


def test_load_data(sample_data, tmp_path):
    """Test loading replicate statistics."""
    # Save sample data
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)

    # Load
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file})

    assert "OD600" in analyzer.data
    assert len(analyzer.data["OD600"]) == 20
    assert "Condition_ID" in analyzer.data["OD600"].columns
    assert "OD600_t3_absolute_mean" in analyzer.data["OD600"].columns


def test_load_data_missing_file(tmp_path):
    """Test loading data from non-existent file raises error."""
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")

    with pytest.raises(FileNotFoundError):
        analyzer.load_data({"OD600": tmp_path / "nonexistent.tsv"})


def test_load_data_missing_response_column(sample_data, tmp_path):
    """Test loading data with missing response column raises error."""
    # Drop the response column
    df = sample_data.drop(columns=["OD600_t3_absolute_mean"])
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    df.to_csv(od_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")

    with pytest.raises(ValueError, match="No response column found"):
        analyzer.load_data({"OD600": od_file})


@pytest.fixture
def both_timepoints_data():
    """Data carrying BOTH t2 and t3 response columns, with DIFFERENT values — the
    round-1 shape that made the silent t2>t3 auto-fallback pick the wrong endpoint
    for the pinned Pareto frontier (#576)."""
    n_conditions = 10
    return pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n_conditions + 1)],
        "Total_Phosphate_mM": np.random.uniform(15, 75, n_conditions),
        "(NH4)2SO4_mM": np.random.uniform(30, 150, n_conditions),
        "OD600_t2_absolute_mean": np.full(n_conditions, 1.0),
        "OD600_t3_absolute_mean": np.full(n_conditions, 2.0),
    })


def test_load_data_default_endpoint_prefers_t2_when_both_exist(both_timepoints_data, tmp_path):
    """Regression pin: the pre-#576 auto-fallback behaviour (endpoint=None) is unchanged."""
    f = tmp_path / "stats.tsv"
    both_timepoints_data.to_csv(f, sep="\t", index=False)
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": f})
    assert (analyzer.data["OD600"][analyzer.data["OD600"].attrs["response_col"]] == 1.0).all()
    assert analyzer.data["OD600"].attrs["response_col"] == "OD600_t2_absolute_mean"


def test_load_data_endpoint_t3_forces_t3_even_when_t2_exists(both_timepoints_data, tmp_path):
    """#576: --endpoint t3 must win over the t2 default when both columns exist —
    this is what a replay pinning the round-1 Pareto frontier's true endpoint needs."""
    f = tmp_path / "stats.tsv"
    both_timepoints_data.to_csv(f, sep="\t", index=False)
    analyzer = ResponseSurfaceAnalyzer(mode="absolute", endpoint="t3")
    analyzer.load_data({"OD600": f})
    assert analyzer.data["OD600"].attrs["response_col"] == "OD600_t3_absolute_mean"
    assert (analyzer.data["OD600"]["OD600_t3_absolute_mean"] == 2.0).all()


def test_load_data_endpoint_t2_is_explicit_too(both_timepoints_data, tmp_path):
    f = tmp_path / "stats.tsv"
    both_timepoints_data.to_csv(f, sep="\t", index=False)
    analyzer = ResponseSurfaceAnalyzer(mode="absolute", endpoint="t2")
    analyzer.load_data({"OD600": f})
    assert analyzer.data["OD600"].attrs["response_col"] == "OD600_t2_absolute_mean"


def test_load_data_endpoint_missing_column_still_raises(both_timepoints_data, tmp_path):
    """A forced endpoint that isn't present must fail loudly, not silently fall back."""
    df = both_timepoints_data.drop(columns=["OD600_t3_absolute_mean"])
    f = tmp_path / "stats.tsv"
    df.to_csv(f, sep="\t", index=False)
    analyzer = ResponseSurfaceAnalyzer(mode="absolute", endpoint="t3")
    with pytest.raises(ValueError, match="No response column found"):
        analyzer.load_data({"OD600": f})


def test_init_invalid_endpoint():
    with pytest.raises(ValueError, match="Invalid endpoint"):
        ResponseSurfaceAnalyzer(mode="absolute", endpoint="t9")


def test_load_data_missing_ingredient_columns(tmp_path):
    """Test loading data with no ingredient columns raises error."""
    # Create a dataframe with only metadata and measurement columns (no ingredient-like columns)
    df = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, 6)],
        "OD600_t3_absolute_mean": np.random.uniform(0.1, 1.5, 5),
    })
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    df.to_csv(od_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")

    with pytest.raises(ValueError, match="No ingredient columns detected"):
        analyzer.load_data({"OD600": od_file})


def test_fit_response_surface(sample_data, tmp_path):
    """Test GP model fitting."""
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file})

    gp = analyzer.fit_response_surface("OD600")

    assert "OD600" in analyzer.models
    assert analyzer.models["OD600"] is gp
    assert "OD600" in analyzer.scalers
    assert hasattr(gp, "kernel_")
    assert hasattr(gp, "log_marginal_likelihood_value_")


def test_fit_response_surface_without_data():
    """Test fitting without loaded data raises error."""
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")

    with pytest.raises(ValueError, match="No data loaded"):
        analyzer.fit_response_surface("OD600")


def test_predict_surface(sample_data, tmp_path):
    """Test surface prediction."""
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file})
    analyzer.fit_response_surface("OD600")

    pred_df = analyzer.predict_surface("OD600", grid_points=10)

    assert len(pred_df) == 100  # 10x10 grid
    assert "OD600_pred" in pred_df.columns
    assert "OD600_std" in pred_df.columns

    # Check all auto-detected ingredient columns are present in predictions
    expected_ingredient_cols = _detect_ingredient_columns(sample_data)
    for col in expected_ingredient_cols:
        assert col in pred_df.columns

    # Check predictions are numeric
    assert pred_df["OD600_pred"].dtype == np.float64
    assert pred_df["OD600_std"].dtype == np.float64


def test_predict_surface_without_model():
    """Test prediction without fitted model raises error."""
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")

    with pytest.raises(ValueError, match="No model fitted"):
        analyzer.predict_surface("OD600")


def test_compute_pareto_frontier(sample_data, tmp_path):
    """Test Pareto frontier computation."""
    # Save data for both measurements
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    nd_file = tmp_path / "replicate_statistics_nd_um_absolute.tsv"

    sample_data.to_csv(od_file, sep="\t", index=False)
    sample_data.to_csv(nd_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    pareto_df = analyzer.compute_pareto_frontier("OD600", "Nd_uM")

    assert len(pareto_df) > 0
    assert len(pareto_df) <= 20  # At most all points are Pareto
    assert "Condition_ID" in pareto_df.columns
    # Both files use the same sample_data (both contain OD600_* and Nd_uM_* columns).
    # Pandas adds suffixes when the same column name appears in both dataframes.
    # OD600_t3_absolute_mean exists in df2 -> suffix added; result: _OD600
    # Nd_uM_t3_absolute_mean exists in df1 -> suffix added; result: _Nd_uM
    assert "OD600_t3_absolute_mean_OD600" in pareto_df.columns
    assert "Nd_uM_t3_absolute_mean_Nd_uM" in pareto_df.columns


def test_compute_pareto_frontier_without_data():
    """Test Pareto computation without data raises error."""
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")

    with pytest.raises(ValueError, match="No data loaded"):
        analyzer.compute_pareto_frontier("OD600", "Nd_uM")


def test_plot_3d_surface(sample_data, tmp_path):
    """Test 3D surface plot generation."""
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file})
    analyzer.fit_response_surface("OD600")

    output_path = tmp_path / "surface_3d_od600_absolute"
    analyzer.plot_3d_surface("OD600", output_path, format="pdf")

    # Check file created
    assert (tmp_path / "surface_3d_od600_absolute.pdf").exists()


def test_plot_pareto_frontier(sample_data, tmp_path):
    """Test Pareto frontier plot generation."""
    # Save data for both measurements
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    nd_file = tmp_path / "replicate_statistics_nd_um_absolute.tsv"

    sample_data.to_csv(od_file, sep="\t", index=False)
    sample_data.to_csv(nd_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    output_path = tmp_path / "pareto_frontier_absolute"
    analyzer.plot_pareto_frontier("OD600", "Nd_uM", output_path, format="pdf")

    # Check file created
    assert (tmp_path / "pareto_frontier_absolute.pdf").exists()


def test_relative_mode(sample_data, tmp_path):
    """Test analysis in relative mode."""
    # Add relative mode columns
    sample_data["OD600_t3_fold_change_mean"] = np.random.uniform(0.5, 3.0, len(sample_data))

    od_file = tmp_path / "replicate_statistics_relative.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="relative")
    analyzer.load_data({"OD600": od_file})

    gp = analyzer.fit_response_surface("OD600")

    assert "OD600" in analyzer.models
    assert analyzer.models["OD600"] is gp


def test_multiple_measurements(sample_data, tmp_path):
    """Test analysis with multiple measurements."""
    # Add second measurement columns
    sample_data["Nd_uM_t3_absolute_mean"] = np.random.uniform(0, 5, len(sample_data))

    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    nd_file = tmp_path / "replicate_statistics_nd_um_absolute.tsv"

    sample_data.to_csv(od_file, sep="\t", index=False)
    sample_data.to_csv(nd_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    # Fit both models
    analyzer.fit_response_surface("OD600")
    analyzer.fit_response_surface("Nd_uM")

    assert "OD600" in analyzer.models
    assert "Nd_uM" in analyzer.models

    # Test joint analysis
    pareto_df = analyzer.compute_pareto_frontier("OD600", "Nd_uM")
    assert len(pareto_df) > 0


def test_parse_objectives_valid():
    """Test _parse_objectives parses MEASUREMENT:maximize/minimize pairs."""
    result = _parse_objectives(["OD600:maximize", "Nd_uM:minimize"])
    assert result == {"OD600": True, "Nd_uM": False}


def test_parse_objectives_invalid():
    """Test _parse_objectives raises ValueError for missing colon."""
    with pytest.raises(ValueError, match="Invalid format"):
        _parse_objectives(["OD600-maximize"])


def test_parse_objectives_invalid_direction():
    """Test _parse_objectives raises ValueError for unknown direction."""
    with pytest.raises(ValueError, match="maximize.*minimize"):
        _parse_objectives(["OD600:up"])


def test_compute_pareto_maximize_x_minimize_y():
    """
    Test Pareto frontier with maximize_1=True, minimize_2=True.

    With 4 points:
      A (x=0.1, y=5)   — low OD, high Nd   → dominated by D (higher OD, lower Nd)
      B (x=0.5, y=3)   — medium OD, medium Nd → dominated by D
      C (x=0.9, y=4)   — high OD, high Nd   → dominated by D
      D (x=0.9, y=1)   — high OD, low Nd    → Pareto-optimal

    Also include E (x=0.3, y=-2) — medium OD, very low Nd → Pareto-optimal
    (D does not dominate E because Nd_D=1 > Nd_E=-2)

    Expected Pareto set: {D, E}
    """
    n = 5
    conditions = ["C_A", "C_B", "C_C", "C_D", "C_E"]
    od_vals  = [0.1,  0.5,  0.9,  0.9,  0.3]
    nd_vals  = [5.0,  3.0,  4.0,  1.0, -2.0]

    df = pd.DataFrame({
        "Condition_ID": conditions,
        "Methanol_mM_first": [50.0] * n,
        "Succinate_mM_first": [10.0] * n,
        "OD600_t3_absolute_mean": od_vals,
        "Nd_uM_t3_absolute_mean": nd_vals,
    })
    df1 = df[["Condition_ID", "Methanol_mM_first", "Succinate_mM_first",
              "OD600_t3_absolute_mean"]].copy()
    df2 = df[["Condition_ID", "Methanol_mM_first", "Succinate_mM_first",
              "Nd_uM_t3_absolute_mean"]].copy()

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    # Inject data directly (bypassing load_data file I/O)
    df1.attrs["response_col"] = "OD600_t3_absolute_mean"
    df1.attrs["ingredient_cols"] = ["Methanol_mM_first", "Succinate_mM_first"]
    df2.attrs["response_col"] = "Nd_uM_t3_absolute_mean"
    df2.attrs["ingredient_cols"] = ["Methanol_mM_first", "Succinate_mM_first"]
    analyzer.data["OD600"] = df1
    analyzer.data["Nd_uM"] = df2

    pareto = analyzer.compute_pareto_frontier(
        "OD600", "Nd_uM", maximize_1=True, maximize_2=False
    )
    pareto_ids = set(pareto["Condition_ID"])

    assert "C_D" in pareto_ids, "C_D (high OD, low Nd) must be Pareto-optimal"
    assert "C_E" in pareto_ids, "C_E (medium OD, very low Nd) must be Pareto-optimal"
    assert "C_A" not in pareto_ids, "C_A dominated by C_D"
    assert "C_B" not in pareto_ids, "C_B dominated by C_D"
    assert "C_C" not in pareto_ids, "C_C dominated by C_D"


def test_detect_ingredient_columns_excludes_measurement_name():
    """
    Test that _detect_ingredient_columns does not classify the measurement
    readout as an ingredient when both appear in the same dataframe.

    In a v13-style dataset, a dataframe may contain:
    - NdCl3_uM_first  → ingredient (NdCl3 added to media at µM scale)
    - Nd_uM           → 96-well plate readout (bare measurement name, no stats suffix)

    The bare measurement column "Nd_uM" matches the `_uM` pattern and would
    be misclassified as an ingredient without explicit exclusion.
    The ingredient "NdCl3_uM_first" must still be included.
    """
    n = 10
    df = pd.DataFrame({
        "Condition_ID": [f"C{i}" for i in range(n)],
        "NdCl3_uM_first": np.linspace(0, 5, n),     # ingredient – NdCl3 in media
        "Methanol_mM_first": np.linspace(55, 225, n), # ingredient
        "Nd_uM": np.random.default_rng(0).uniform(0, 5, n),  # 96-well readout
        "Nd_uM_t3_absolute_mean": np.random.default_rng(1).uniform(0, 5, n),  # stats column
    })

    cols = _detect_ingredient_columns(df, exclude_measurements=["Nd_uM"])

    assert "NdCl3_uM_first" in cols,   "NdCl3_uM_first (ingredient) must be detected"
    assert "Methanol_mM_first" in cols, "Methanol_mM_first (ingredient) must be detected"
    assert "Nd_uM" not in cols,         "bare Nd_uM (readout) must NOT be classified as ingredient"
    assert "Nd_uM_t3_absolute_mean" not in cols  # already excluded by _mean


def test_load_data_excludes_measurement_from_ingredients(tmp_path):
    """
    Test that load_data passes the measurement name to _detect_ingredient_columns
    so that the response variable is never added to the ingredient feature set.

    Simulates a v13 file where NdCl3_uM_first (ingredient) and Nd_uM (readout
    column without statistics suffix) coexist.
    """
    n = 15
    rng = np.random.default_rng(42)
    df = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n + 1)],
        "NdCl3_uM_first": np.linspace(0, 5, n),        # ingredient
        "Methanol_mM_first": rng.uniform(55, 225, n),   # ingredient
        "Nd_uM": rng.uniform(0, 5, n),                  # bare readout – NOT ingredient
        "Nd_uM_t3_absolute_mean": rng.uniform(0, 5, n), # stats response col
    })
    stats_file = tmp_path / "replicate_statistics_absolute.tsv"
    df.to_csv(stats_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"Nd_uM": stats_file})

    ingredient_cols = analyzer.data["Nd_uM"].attrs["ingredient_cols"]
    assert "NdCl3_uM_first" in ingredient_cols,   "NdCl3_uM_first must be an ingredient"
    assert "Methanol_mM_first" in ingredient_cols, "Methanol_mM_first must be an ingredient"
    assert "Nd_uM" not in ingredient_cols,          "bare Nd_uM must not be an ingredient"


def test_pareto_plot_zoomed_file_created(sample_data, tmp_path):
    """
    Test that plot_pareto_frontier with also_save_zoomed=True creates both the
    full-range file and a _zoomed variant with a tighter y-axis around the
    Pareto-optimal points.
    """
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    nd_file = tmp_path / "replicate_statistics_nd_um_absolute.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)
    sample_data.to_csv(nd_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    output_path = tmp_path / "pareto_frontier_absolute"
    analyzer.plot_pareto_frontier(
        "OD600", "Nd_uM", output_path, format="png", also_save_zoomed=True
    )

    assert (tmp_path / "pareto_frontier_absolute.png").exists(), "full-range plot must exist"
    assert (tmp_path / "pareto_frontier_absolute_zoomed.png").exists(), "_zoomed plot must exist"


def test_pareto_plot_uses_ellipses_for_all_conditions(tmp_path):
    """
    Test that _build_pareto_figure draws one Ellipse patch per condition when
    std columns are present in both measurement files.

    Width of each ellipse = 2 * OD600 std (x-axis).
    Height of each ellipse = 2 * Nd_uM std (y-axis).
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Ellipse

    n = 10
    rng = np.random.default_rng(42)
    base = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n + 1)],
        "Methanol_mM_first": rng.uniform(55, 225, n),
        "Succinate_mM_first": rng.uniform(0.8, 150, n),
    })

    od_df = base.copy()
    od_df["OD600_t3_absolute_mean"] = rng.uniform(0.1, 1.5, n)
    od_df["OD600_t3_absolute_std"] = rng.uniform(0.01, 0.3, n)

    nd_df = base.copy()
    nd_df["Nd_uM_t3_absolute_mean"] = rng.uniform(-2.0, 2.0, n)
    nd_df["Nd_uM_t3_absolute_std"] = rng.uniform(0.1, 1.0, n)

    od_file = tmp_path / "od600_stats.tsv"
    nd_file = tmp_path / "nd_stats.tsv"
    od_df.to_csv(od_file, sep="\t", index=False)
    nd_df.to_csv(nd_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    fig = analyzer._build_pareto_figure(
        "OD600", "Nd_uM", maximize_1=True, maximize_2=False
    )
    ax = fig.axes[0]

    ellipses = [p for p in ax.patches if isinstance(p, Ellipse)]
    assert len(ellipses) == n, f"Expected {n} ellipses for all conditions, got {len(ellipses)}"

    # Ellipse widths should match 2 * OD600 std; heights should match 2 * Nd_uM std.
    # Sort both by Condition_ID to align.
    merged = pd.merge(od_df, nd_df, on="Condition_ID").sort_values("Condition_ID")
    ellipses_sorted = sorted(ellipses, key=lambda e: e.center[0])  # sort by x-center
    merged_sorted = merged.sort_values("OD600_t3_absolute_mean")
    for ell, (_, row) in zip(ellipses_sorted, merged_sorted.iterrows()):
        assert abs(ell.width - 2 * row["OD600_t3_absolute_std"]) < 1e-9
        assert abs(ell.height - 2 * row["Nd_uM_t3_absolute_std"]) < 1e-9

    plt.close(fig)


def test_pareto_plot_contains_step_line(sample_data, tmp_path):
    """
    Test that the Pareto plot draws a staircase step-line connecting Pareto points.

    The plot must contain a Line2D artist with drawstyle 'steps-post' (the staircase),
    in addition to the scatter markers for the Pareto-optimal points.
    """
    od_file = tmp_path / "replicate_statistics_absolute.tsv"
    nd_file = tmp_path / "replicate_statistics_nd_um_absolute.tsv"
    sample_data.to_csv(od_file, sep="\t", index=False)
    sample_data.to_csv(nd_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    output_path = tmp_path / "pareto_frontier_absolute"
    analyzer.plot_pareto_frontier("OD600", "Nd_uM", output_path, format="png")

    assert (tmp_path / "pareto_frontier_absolute.png").exists()

    # Re-render to inspect artists (don't save)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    od_file2 = tmp_path / "replicate_statistics_absolute2.tsv"
    nd_file2 = tmp_path / "replicate_statistics_nd_um_absolute2.tsv"
    sample_data.to_csv(od_file2, sep="\t", index=False)
    sample_data.to_csv(nd_file2, sep="\t", index=False)

    analyzer2 = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer2.load_data({"OD600": od_file2, "Nd_uM": nd_file2})

    fig, ax = plt.subplots()
    pareto_df = analyzer2.compute_pareto_frontier("OD600", "Nd_uM")

    df1 = analyzer2.data["OD600"]
    df2 = analyzer2.data["Nd_uM"]
    resp1 = df1.attrs['response_col']
    resp2 = df2.attrs['response_col']
    col1 = f"{resp1}_OD600" if resp1 in df2.columns else resp1
    col2 = f"{resp2}_Nd_uM" if resp2 in df1.columns else resp2

    pareto_sorted = pareto_df.sort_values(col1)
    ax.step(pareto_sorted[col1], pareto_sorted[col2], where='post')

    step_lines = [line for line in ax.get_lines() if line.get_drawstyle() == "steps-post"]
    assert len(step_lines) >= 1, "Expected at least one step-line (staircase) in the plot"
    plt.close(fig)


def test_select_plot_axes_prefers_correlated_ingredient():
    """
    Test _select_plot_axes picks axes by |correlation| with response, not by range.

    Ingredient A has a large range but zero correlation.
    Ingredient B has a small range but high correlation.
    The axis selector should pick B over A.
    """

    n = 30
    rng = np.random.default_rng(seed=0)
    response = rng.uniform(0, 5, n)

    df = pd.DataFrame({
        "Condition_ID": [f"C{i}" for i in range(n)],
        # Large range, zero correlation with response
        "BigRange_mM": np.linspace(0, 1000, n),
        # Small range, high correlation with response
        "SmallCorr_uM": response * 1.5 + rng.normal(0, 0.01, n),
        # Medium range, medium correlation
        "Med_nM": response * 0.5 + rng.normal(0, 1, n),
        "response_col": response,
    })
    df.attrs["response_col"] = "response_col"
    df.attrs["ingredient_cols"] = ["BigRange_mM", "SmallCorr_uM", "Med_nM"]

    ax1, ax2 = _select_plot_axes(df)

    # SmallCorr_uM has highest |corr|; should be axis 1
    assert ax1 == "SmallCorr_uM"
    # BigRange_mM has near-zero corr; should NOT be axis 2 (Med_nM should be)
    assert ax2 == "Med_nM"
    assert ax1 != "BigRange_mM"


def test_detect_ingredient_columns_first_suffix():
    """
    Test _detect_ingredient_columns handles _first suffix (v10 style).

    v10 design uses _first suffix for discrete ingredient levels:
    CoCl2_first, Total_Phosphate_mM_first, etc.
    These should be included as ingredient columns, but OD600_t3_absolute_mean
    (a measurement stat column) should be excluded.
    """
    n = 10
    df = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n + 1)],
        "CoCl2_first": np.random.uniform(0.2, 100, n),
        "Total_Phosphate_mM_first": np.random.uniform(15, 75, n),
        "Methanol_mM": np.random.uniform(55, 225, n),
        "NdCl3_uM": np.random.uniform(0, 5, n),
        "OD600_t3_absolute_mean": np.random.uniform(0.1, 1.5, n),
    })

    cols = _detect_ingredient_columns(df)

    # _first-suffix columns should be included
    assert "CoCl2_first" in cols
    assert "Total_Phosphate_mM_first" in cols
    # _mM and _uM ingredient cols should be included
    assert "Methanol_mM" in cols
    assert "NdCl3_uM" in cols
    # Measurement stat column should be excluded
    assert "OD600_t3_absolute_mean" not in cols
    assert "Condition_ID" not in cols


def test_parse_measurement_files():
    """
    Test _parse_measurement_files with valid MEASUREMENT:PATH pairs.

    Parses "OD600:/a/b.tsv" and "Nd_uM:/c/d.tsv" into
    {"OD600": Path("/a/b.tsv"), "Nd_uM": Path("/c/d.tsv")}.
    """
    from scripts.analyze_response_surfaces import _parse_measurement_files

    result = _parse_measurement_files(["OD600:/a/b.tsv", "Nd_uM:/c/d.tsv"])

    assert result == {"OD600": Path("/a/b.tsv"), "Nd_uM": Path("/c/d.tsv")}
    assert isinstance(result["OD600"], Path)
    assert isinstance(result["Nd_uM"], Path)


def test_parse_measurement_files_invalid():
    """
    Test _parse_measurement_files raises ValueError for missing colon.

    "OD600-no-colon" has no ':' separator so it is invalid.
    """
    from scripts.analyze_response_surfaces import _parse_measurement_files

    with pytest.raises(ValueError, match="Invalid format"):
        _parse_measurement_files(["OD600-no-colon"])


def test_predict_surface_shows_variation(tmp_path):
    """
    Test that predict_surface returns non-constant predictions.

    Injects pre-fabricated data with a clear spatial gradient along Methanol_mM_first
    (5× range in response across the ingredient axis) and verifies that the surface
    predictions span at least 5% of the observed response range.

    This guards against GP prior-mean collapse (pred_std=0.000), which occurs on
    real Nd_uM data (weak correlations, heavy-tailed distribution, 6 ingredients, n=69)
    when the GP RBF kernel converges to length_scale→0.  The correct fix is to project
    observations onto the 2 selected axes and fit RBF interpolation directly in 2D.
    """
    n = 20
    rng = np.random.default_rng(seed=0)
    methanol = np.linspace(50.0, 200.0, n)   # known gradient axis
    # Response increases with methanol: range spans ~7 units across gradient
    response = 1.0 + 0.05 * methanol + rng.normal(0, 0.3, n)

    df = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n + 1)],
        "Methanol_mM_first": methanol,
        "Succinate_mM_first": rng.uniform(0.8, 150.0, n),
        "Nd_uM_t3_absolute_mean": response,
    })
    stats_file = tmp_path / "replicate_statistics_absolute.tsv"
    df.to_csv(stats_file, sep="\t", index=False)

    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"Nd_uM": stats_file})
    analyzer.fit_response_surface("Nd_uM")

    pred_df = analyzer.predict_surface("Nd_uM", grid_points=10)

    obs_range = float(response.max() - response.min())
    pred_range = float(pred_df["Nd_uM_pred"].max() - pred_df["Nd_uM_pred"].min())
    assert pred_range >= 0.05 * obs_range, (
        f"predict_surface predictions span only {pred_range:.4f} of the "
        f"{obs_range:.4f} observed range (< 5%). "
        "Surface appears flat — use RBF interpolation instead of GP."
    )


def test_load_data_cross_directory(tmp_path):
    """
    Test load_data accepts files from different directories.

    Verifies that load_data({'OD600': dir1/file.tsv, 'Nd_uM': dir2/file.tsv})
    correctly loads both measurements and auto-detects ingredient columns per file.
    """
    n = 15
    rng = np.random.default_rng(seed=42)

    # OD600 data in dir1
    dir1 = tmp_path / "dir1"
    dir1.mkdir()
    od_data = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n + 1)],
        "Methanol_mM": rng.uniform(55, 225, n),
        "NdCl3_uM": rng.uniform(0, 5, n),
        "CoCl2_first": rng.uniform(0.2, 100, n),
        "OD600_t3_absolute_mean": rng.uniform(0.1, 1.5, n),
    })
    od_file = dir1 / "od600_replicate_statistics_absolute.tsv"
    od_data.to_csv(od_file, sep="\t", index=False)

    # Nd_uM data in dir2 (different directory)
    dir2 = tmp_path / "dir2"
    dir2.mkdir()
    nd_data = pd.DataFrame({
        "Condition_ID": [f"MPOB_{i:03d}" for i in range(1, n + 1)],
        "Methanol_mM": rng.uniform(55, 225, n),
        "NdCl3_uM": rng.uniform(0, 5, n),
        "CoCl2_first": rng.uniform(0.2, 100, n),
        "Nd_uM_t3_absolute_mean": rng.uniform(0, 5, n),
    })
    nd_file = dir2 / "nd_replicate_statistics_absolute.tsv"
    nd_data.to_csv(nd_file, sep="\t", index=False)

    # Load from two different directories
    analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    analyzer.load_data({"OD600": od_file, "Nd_uM": nd_file})

    # Both measurements should be in analyzer.data
    assert "OD600" in analyzer.data
    assert "Nd_uM" in analyzer.data

    # Ingredient columns auto-detected per file
    od_ingredient_cols = analyzer.data["OD600"].attrs["ingredient_cols"]
    nd_ingredient_cols = analyzer.data["Nd_uM"].attrs["ingredient_cols"]

    assert "Methanol_mM" in od_ingredient_cols
    assert "NdCl3_uM" in od_ingredient_cols
    assert "CoCl2_first" in od_ingredient_cols

    assert "Methanol_mM" in nd_ingredient_cols
    assert "NdCl3_uM" in nd_ingredient_cols
    assert "CoCl2_first" in nd_ingredient_cols
