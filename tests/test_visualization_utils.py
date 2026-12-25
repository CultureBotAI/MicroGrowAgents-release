"""
Tests for visualization utilities.

Tests visualization generation for optimization reports.
"""

import numpy as np
import pandas as pd
from pathlib import Path
import tempfile
import sys

# Add scripts to path for imports
scripts_dir = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(scripts_dir))

from visualization_utils import (  # noqa: E402  # import after sys.path setup
    plot_pareto_frontier_comparison,
    plot_sobol_tornado,
    plot_acquisition_surface_2d,
    plot_uncertainty_heatmap,
    generate_all_visualizations
)


class TestParetoVisualization:
    """Test Pareto frontier comparison plot."""

    def test_pareto_plot_creates_files(self):
        """Test that Pareto plot creates PDF and PNG files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create mock experimental Pareto data
            exp_data = pd.DataFrame({
                'ingredient1': np.random.rand(10),
                'ingredient2': np.random.rand(10),
                'OD600': np.random.rand(10) * 0.5,
                'Nd_uM': np.random.rand(10) * 5,
            })
            exp_file = tmpdir / "pareto_experimental.csv"
            exp_data.to_csv(exp_file, index=False)

            # Create mock predicted Pareto data
            pred_data = pd.DataFrame({
                'ingredient1': np.random.rand(15),
                'ingredient2': np.random.rand(15),
                'OD600': np.random.rand(15) * 0.6,
                'Nd_uM': np.random.rand(15) * 6,
            })
            pred_file = tmpdir / "pareto_predicted.csv"
            pred_data.to_csv(pred_file, index=False)

            # Generate plot
            output_file = tmpdir / "pareto_comparison"
            measurement_columns = {'OD600': 'OD600', 'Nd_uM': 'Nd_uM'}

            plot_pareto_frontier_comparison(
                experimental_file=exp_file,
                predicted_file=pred_file,
                output_file=output_file,
                measurements=['OD600', 'Nd_uM'],
                measurement_columns=measurement_columns,
                mode='absolute'
            )

            # Check files created
            assert (tmpdir / "pareto_comparison.pdf").exists(), "PDF should be created"
            assert (tmpdir / "pareto_comparison.png").exists(), "PNG should be created"

            # Check file sizes (should be > 1KB)
            assert (tmpdir / "pareto_comparison.pdf").stat().st_size > 1000
            assert (tmpdir / "pareto_comparison.png").stat().st_size > 1000

    def test_pareto_plot_skipped_with_one_measurement(self):
        """Test that Pareto plot is skipped with only 1 measurement."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create mock data with 1 measurement
            exp_data = pd.DataFrame({
                'ingredient1': np.random.rand(10),
                'OD600': np.random.rand(10),
            })
            exp_file = tmpdir / "pareto_experimental.csv"
            exp_data.to_csv(exp_file, index=False)

            pred_data = pd.DataFrame({
                'ingredient1': np.random.rand(10),
                'OD600': np.random.rand(10),
            })
            pred_file = tmpdir / "pareto_predicted.csv"
            pred_data.to_csv(pred_file, index=False)

            output_file = tmpdir / "pareto_comparison"
            measurement_columns = {'OD600': 'OD600'}

            # Should not raise error, just skip
            plot_pareto_frontier_comparison(
                experimental_file=exp_file,
                predicted_file=pred_file,
                output_file=output_file,
                measurements=['OD600'],  # Only 1 measurement
                measurement_columns=measurement_columns,
                mode='absolute'
            )

            # Files should not be created
            assert not (tmpdir / "pareto_comparison.pdf").exists()


class TestSobolTornado:
    """Test Sobol sensitivity tornado chart."""

    def test_tornado_chart_creates_files(self):
        """Test that tornado chart creates PDF and PNG."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create mock sensitivity data
            sensitivity_data = pd.DataFrame({
                'measurement': ['OD600'] * 6,
                'ingredient': ['ing1', 'ing2', 'ing3', 'ing4', 'ing5', 'ing6'],
                'S1': [0.1, 0.2, 0.05, 0.15, 0.08, 0.12],
                'ST': [0.3, 0.5, 0.15, 0.35, 0.25, 0.28],
            })
            sensitivity_file = tmpdir / "sensitivity_sobol.csv"
            sensitivity_data.to_csv(sensitivity_file, index=False)

            # Generate plot
            output_file = tmpdir / "sensitivity_tornado"

            plot_sobol_tornado(
                sensitivity_file=sensitivity_file,
                output_file=output_file,
                measurement='OD600',
                top_n=6,
                mode='absolute'
            )

            # Check files created
            assert (tmpdir / "sensitivity_tornado.pdf").exists()
            assert (tmpdir / "sensitivity_tornado.png").exists()

            # Check file sizes
            assert (tmpdir / "sensitivity_tornado.pdf").stat().st_size > 1000
            assert (tmpdir / "sensitivity_tornado.png").stat().st_size > 1000

    def test_tornado_respects_top_n(self):
        """Test that tornado chart limits to top N ingredients."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create data with 10 ingredients
            n_ingredients = 10
            sensitivity_data = pd.DataFrame({
                'measurement': ['OD600'] * n_ingredients,
                'ingredient': [f'ing{i}' for i in range(n_ingredients)],
                'S1': np.random.rand(n_ingredients),
                'ST': np.random.rand(n_ingredients),
            })
            sensitivity_file = tmpdir / "sensitivity_sobol.csv"
            sensitivity_data.to_csv(sensitivity_file, index=False)

            output_file = tmpdir / "sensitivity_tornado"

            # Request top 5
            plot_sobol_tornado(
                sensitivity_file=sensitivity_file,
                output_file=output_file,
                measurement='OD600',
                top_n=5,
                mode='absolute'
            )

            # Should create files (testing top_n logic implicitly through execution)
            assert (tmpdir / "sensitivity_tornado.pdf").exists()


class TestAcquisitionSurface:
    """Test Expected Improvement acquisition surface plot."""

    def test_acquisition_surface_creates_files(self):
        """Test that acquisition surface creates PDF and PNG."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create mock suggestions data
            n_suggestions = 20
            suggestions_data = pd.DataFrame({
                'ingredient1': np.random.rand(n_suggestions) * 100,
                'ingredient2': np.random.rand(n_suggestions) * 50,
                'ingredient3': np.random.rand(n_suggestions) * 10,
                'EI': np.random.rand(n_suggestions) * 0.01,
                'OD600_predicted': np.random.rand(n_suggestions) * 0.8,
                'OD600_std': np.random.rand(n_suggestions) * 0.2,
            })
            suggestions_file = tmpdir / "next_experiments_bayesian.csv"
            suggestions_data.to_csv(suggestions_file, index=False)

            # Generate plot
            output_file = tmpdir / "acquisition_surface"

            plot_acquisition_surface_2d(
                suggestions_file=suggestions_file,
                output_file=output_file,
                ingredient1='ingredient1',
                ingredient2='ingredient2',
                mode='absolute'
            )

            # Check files created
            assert (tmpdir / "acquisition_surface.pdf").exists()
            assert (tmpdir / "acquisition_surface.png").exists()

            # Check file sizes
            assert (tmpdir / "acquisition_surface.pdf").stat().st_size > 1000
            assert (tmpdir / "acquisition_surface.png").stat().st_size > 1000

    def test_acquisition_surface_auto_selects_ingredients(self):
        """Test that plot auto-selects ingredients if specified ones not found."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create data with different ingredient names
            suggestions_data = pd.DataFrame({
                'factorA': np.random.rand(20),
                'factorB': np.random.rand(20),
                'EI': np.random.rand(20) * 0.01,
                'OD600_predicted': np.random.rand(20),
                'OD600_std': np.random.rand(20) * 0.2,
            })
            suggestions_file = tmpdir / "next_experiments_bayesian.csv"
            suggestions_data.to_csv(suggestions_file, index=False)

            output_file = tmpdir / "acquisition_surface"

            # Request non-existent ingredients, should auto-select
            plot_acquisition_surface_2d(
                suggestions_file=suggestions_file,
                output_file=output_file,
                ingredient1='nonexistent1',
                ingredient2='nonexistent2',
                mode='absolute'
            )

            # Should still create files with auto-selected ingredients
            assert (tmpdir / "acquisition_surface.pdf").exists()


class TestUncertaintyHeatmap:
    """Test GP uncertainty heatmap."""

    def test_uncertainty_heatmap_creates_files(self):
        """Test that uncertainty heatmap creates PDF and PNG."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create mock uncertainty grid
            n_points = 500
            uncertainty_data = pd.DataFrame({
                'ingredient1': np.random.rand(n_points) * 100,
                'ingredient2': np.random.rand(n_points) * 50,
                'OD600_std': np.random.rand(n_points) * 0.3,
            })
            uncertainty_file = tmpdir / "uncertainty_grid.csv"
            uncertainty_data.to_csv(uncertainty_file, index=False)

            # Create mock experimental data (for overlay)
            exp_data = pd.DataFrame({
                'ingredient1': np.random.rand(10) * 100,
                'ingredient2': np.random.rand(10) * 50,
                'OD600': np.random.rand(10),
            })
            exp_file = tmpdir / "experimental.csv"
            exp_data.to_csv(exp_file, index=False)

            # Generate plot
            output_file = tmpdir / "uncertainty_heatmap"

            plot_uncertainty_heatmap(
                uncertainty_file=uncertainty_file,
                experimental_file=exp_file,
                output_file=output_file,
                measurement='OD600',
                ingredient1='ingredient1',
                ingredient2='ingredient2',
                mode='absolute'
            )

            # Check files created
            assert (tmpdir / "uncertainty_heatmap.pdf").exists()
            assert (tmpdir / "uncertainty_heatmap.png").exists()

            # Check file sizes
            assert (tmpdir / "uncertainty_heatmap.pdf").stat().st_size > 1000
            assert (tmpdir / "uncertainty_heatmap.png").stat().st_size > 1000

    def test_uncertainty_heatmap_without_experimental_overlay(self):
        """Test that heatmap works without experimental data overlay."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create uncertainty grid only
            uncertainty_data = pd.DataFrame({
                'ingredient1': np.random.rand(500) * 100,
                'ingredient2': np.random.rand(500) * 50,
                'OD600_std': np.random.rand(500) * 0.3,
            })
            uncertainty_file = tmpdir / "uncertainty_grid.csv"
            uncertainty_data.to_csv(uncertainty_file, index=False)

            # No experimental file
            exp_file = tmpdir / "nonexistent.csv"

            output_file = tmpdir / "uncertainty_heatmap"

            # Should still work without experimental overlay
            plot_uncertainty_heatmap(
                uncertainty_file=uncertainty_file,
                experimental_file=exp_file,
                output_file=output_file,
                measurement='OD600',
                ingredient1='ingredient1',
                ingredient2='ingredient2',
                mode='absolute'
            )

            # Files should be created
            assert (tmpdir / "uncertainty_heatmap.pdf").exists()


class TestGenerateAllVisualizations:
    """Test integrated visualization generation."""

    def test_generate_all_creates_expected_files(self):
        """Test that generate_all_visualizations creates all expected files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create all required mock data files
            n_points = 20
            ingredients = ['ing1', 'ing2', 'ing3']

            # Experimental Pareto
            exp_pareto = pd.DataFrame({
                ing: np.random.rand(n_points) for ing in ingredients
            })
            exp_pareto['OD600'] = np.random.rand(n_points)
            exp_pareto['Nd_uM'] = np.random.rand(n_points) * 5
            (tmpdir / "pareto_experimental_absolute.csv").write_text(
                exp_pareto.to_csv(index=False)
            )

            # Predicted Pareto
            pred_pareto = pd.DataFrame({
                ing: np.random.rand(n_points) for ing in ingredients
            })
            pred_pareto['OD600'] = np.random.rand(n_points)
            pred_pareto['Nd_uM'] = np.random.rand(n_points) * 5
            (tmpdir / "pareto_predicted_absolute.csv").write_text(
                pred_pareto.to_csv(index=False)
            )

            # Sensitivity
            sensitivity = pd.DataFrame({
                'measurement': ['OD600'] * len(ingredients),
                'ingredient': ingredients,
                'S1': np.random.rand(len(ingredients)),
                'ST': np.random.rand(len(ingredients)),
            })
            (tmpdir / "sensitivity_sobol_absolute.csv").write_text(
                sensitivity.to_csv(index=False)
            )

            # Suggestions
            suggestions = pd.DataFrame({
                ing: np.random.rand(n_points) for ing in ingredients
            })
            suggestions['EI'] = np.random.rand(n_points) * 0.01
            suggestions['OD600_predicted'] = np.random.rand(n_points)
            suggestions['OD600_std'] = np.random.rand(n_points) * 0.2
            (tmpdir / "next_experiments_bayesian_absolute.csv").write_text(
                suggestions.to_csv(index=False)
            )

            # Uncertainty grid
            uncertainty = pd.DataFrame({
                ing: np.random.rand(100) for ing in ingredients
            })
            uncertainty['OD600_std'] = np.random.rand(100) * 0.3
            (tmpdir / "uncertainty_grid_absolute.csv").write_text(
                uncertainty.to_csv(index=False)
            )

            # Generate all visualizations
            measurement_columns = {'OD600': 'OD600', 'Nd_uM': 'Nd_uM'}

            generate_all_visualizations(
                output_dir=tmpdir,
                mode='absolute',
                measurements=['OD600', 'Nd_uM'],
                measurement_columns=measurement_columns,
                ingredient_names=ingredients
            )

            # Check expected files created (4 visualizations × 2 formats = 8 files)
            expected_files = [
                'pareto_comparison_absolute.pdf',
                'pareto_comparison_absolute.png',
                'sensitivity_tornado_absolute.pdf',
                'sensitivity_tornado_absolute.png',
                'acquisition_surface_absolute.pdf',
                'acquisition_surface_absolute.png',
                'uncertainty_heatmap_absolute.pdf',
                'uncertainty_heatmap_absolute.png',
            ]

            for filename in expected_files:
                filepath = tmpdir / filename
                assert filepath.exists(), f"Expected file {filename} was not created"
                assert filepath.stat().st_size > 500, f"{filename} is too small"


# Run tests with: uv run pytest tests/test_visualization_utils.py -v


class TestHouseStyleIsScopedNotGlobal:
    """#755: the style used to be applied at import, so importing this module changed how
    every later figure in the process rendered (Arial first -> missing-glyph boxes for the
    subscripts other figures use). It is now applied per call and undone afterwards."""

    def test_importing_the_module_leaves_rcparams_alone(self):
        import matplotlib

        # The module is already imported at the top of this file; if import had mutated
        # the process, the first sans-serif entry would be Arial here.
        assert matplotlib.rcParams["font.sans-serif"][0] != "Arial"

    def test_a_decorated_function_sees_the_style_and_restores_it(self):
        import matplotlib

        from visualization_utils import HOUSE_STYLE, house_style

        seen = {}

        @house_style
        def probe():
            seen["font"] = matplotlib.rcParams["font.sans-serif"][0]
            seen["size"] = matplotlib.rcParams["font.size"]

        before = (matplotlib.rcParams["font.sans-serif"][0], matplotlib.rcParams["font.size"])
        probe()
        after = (matplotlib.rcParams["font.sans-serif"][0], matplotlib.rcParams["font.size"])
        assert seen == {"font": HOUSE_STYLE["font.sans-serif"][0], "size": HOUSE_STYLE["font.size"]}
        assert after == before, "the house style leaked out of the call"

    def test_every_public_plotting_function_is_decorated(self):
        import visualization_utils as vu

        for name in ("plot_pareto_frontier_comparison", "plot_sobol_tornado",
                     "plot_acquisition_surface_2d", "plot_uncertainty_heatmap",
                     "generate_all_visualizations"):
            fn = getattr(vu, name)
            assert getattr(fn, "__wrapped__", None) is not None, f"{name} is not wrapped in house_style"
