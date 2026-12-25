"""
Tests for v14 recommendation generation.

Tests LinkML-validated v14 design recommendations from optimization reports.
"""

import numpy as np
import pandas as pd
import pytest
import yaml
from pathlib import Path
import tempfile
import sys
import subprocess

# Add scripts to path for imports
scripts_dir = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(scripts_dir))

from recommend_v14_design import V14DesignRecommender  # noqa: E402  # import after sys.path setup

# #1001: default constructor output paths must not affect later repository gates.
pytestmark = pytest.mark.usefixtures("isolated_working_directory")


class TestRangeAdjustments:
    """Test factor range adjustment logic."""

    def test_expand_upper_boundary(self):
        """Test EXPAND_UPPER when optima at upper bound."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        adjustment_type, new_min, new_max = recommender._determine_adjustment(
            ingredient="test",
            current_min=10.0,
            current_max=100.0,
            boundary_effect='UPPER',
            sobol_index=0.3,
            pareto_optimal=95.0
        )

        assert adjustment_type == 'EXPAND_UPPER'
        assert new_min == 10.0  # Unchanged
        assert new_max == 150.0  # Expanded by 50%

    def test_expand_lower_boundary(self):
        """Test EXPAND_LOWER when optima at lower bound."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        adjustment_type, new_min, new_max = recommender._determine_adjustment(
            ingredient="test",
            current_min=10.0,
            current_max=100.0,
            boundary_effect='LOWER',
            sobol_index=0.3,
            pareto_optimal=12.0
        )

        assert adjustment_type == 'EXPAND_LOWER'
        assert new_min == 5.0  # Expanded by 50%
        assert new_max == 100.0  # Unchanged

    def test_contract_low_sensitivity(self):
        """Test CONTRACT when Sobol index is low."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        adjustment_type, new_min, new_max = recommender._determine_adjustment(
            ingredient="test",
            current_min=0.0,
            current_max=100.0,
            boundary_effect='NONE',
            sobol_index=0.03,  # Very low
            pareto_optimal=50.0
        )

        assert adjustment_type == 'CONTRACT'
        # Range should be narrower
        assert new_max - new_min < 100.0 - 0.0

    def test_shift_interior_optimum(self):
        """Test SHIFT when Pareto optimal away from center."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        adjustment_type, new_min, new_max = recommender._determine_adjustment(
            ingredient="test",
            current_min=0.0,
            current_max=100.0,
            boundary_effect='NONE',
            sobol_index=0.3,
            pareto_optimal=85.0  # Far from center (50), clearly above 30% threshold
        )

        assert adjustment_type == 'SHIFT'
        # New center should be near Pareto optimal
        new_center = (new_min + new_max) / 2
        assert abs(new_center - 85.0) < 10.0  # Within tolerance

    def test_maintain_well_calibrated(self):
        """Test MAINTAIN when everything is well-calibrated."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        adjustment_type, new_min, new_max = recommender._determine_adjustment(
            ingredient="test",
            current_min=0.0,
            current_max=100.0,
            boundary_effect='NONE',
            sobol_index=0.2,  # Moderate
            pareto_optimal=55.0  # Near center
        )

        assert adjustment_type == 'MAINTAIN'
        assert new_min == 0.0  # Unchanged
        assert new_max == 100.0  # Unchanged


class TestPriorityRanking:
    """Test priority scoring and ranking."""

    def test_very_high_priority(self):
        """Test VERY HIGH priority for high Sobol + boundary effect."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        priority = recommender._compute_priority(
            sobol_index=0.8,  # Very high
            ei_rank=1,  # Top suggestion
            boundary_effect='UPPER'
        )

        assert priority == 'VERY HIGH'

    def test_high_priority(self):
        """Test HIGH priority for high Sobol."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        priority = recommender._compute_priority(
            sobol_index=0.5,
            ei_rank=5,
            boundary_effect='NONE'
        )

        assert priority == 'HIGH'

    def test_medium_priority(self):
        """Test MEDIUM priority for moderate Sobol."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        priority = recommender._compute_priority(
            sobol_index=0.25,
            ei_rank=10,
            boundary_effect='NONE'
        )

        assert priority == 'MEDIUM'

    def test_low_priority(self):
        """Test LOW priority for low Sobol."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        priority = recommender._compute_priority(
            sobol_index=0.05,
            ei_rank=20,
            boundary_effect='NONE'
        )

        assert priority == 'LOW'


class TestRationaleGeneration:
    """Test rationale text generation."""

    def test_rationale_includes_boundary(self):
        """Test rationale mentions boundary effect."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        rationale = recommender._generate_rationale(
            ingredient="test",
            adjustment_type='EXPAND_UPPER',
            sobol_index=0.4,
            boundary_effect='UPPER',
            pareto_optimal=None
        )

        assert 'upper boundary' in rationale.lower()
        assert 'UPPER' in rationale

    def test_rationale_includes_sensitivity(self):
        """Test rationale mentions Sobol index."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        rationale = recommender._generate_rationale(
            ingredient="test",
            adjustment_type='MAINTAIN',
            sobol_index=0.35,
            boundary_effect='NONE',
            pareto_optimal=None
        )

        assert 'ST=' in rationale  # Sobol total-order index
        assert '0.35' in rationale or '0.350' in rationale

    def test_rationale_includes_optimum(self):
        """Test rationale mentions Pareto optimum."""
        recommender = V14DesignRecommender(
            optimization_dir=Path("/tmp/dummy"),
            mode="absolute"
        )

        rationale = recommender._generate_rationale(
            ingredient="test",
            adjustment_type='SHIFT',
            sobol_index=0.2,
            boundary_effect='NONE',
            pareto_optimal=75.5
        )

        assert 'optimum' in rationale.lower()
        assert '75' in rationale  # Value mentioned


class TestYAMLGeneration:
    """Test YAML generation and LinkML validation."""

    def test_yaml_structure_correct(self):
        """Test that generated YAML has required structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            # Create mock optimization data
            self._create_mock_optimization_data(tmpdir)

            # Generate recommendations
            recommender = V14DesignRecommender(
                optimization_dir=tmpdir,
                mode="absolute",
                output_dir=tmpdir / "output"
            )

            recommender.load_optimization_results()
            recommendations_df = recommender.compute_factor_ranges()
            recommendation_set = recommender.create_recommendation_set(recommendations_df)

            # Check structure
            assert 'metadata' in recommendation_set
            assert 'optimization_recommendations' in recommendation_set

            # Check metadata fields
            metadata = recommendation_set['metadata']
            assert 'version' in metadata
            assert 'generation_date' in metadata
            assert 'provenance' in metadata

            # Check recommendations structure
            recs = recommendation_set['optimization_recommendations']
            assert len(recs) > 0

            first_rec = recs[0]
            assert 'ingredient' in first_rec
            assert 'current_range_min' in first_rec
            assert 'current_range_max' in first_rec
            assert 'recommended_range_min' in first_rec
            assert 'recommended_range_max' in first_rec
            assert 'adjustment_type' in first_rec
            assert 'priority' in first_rec
            assert 'rationale' in first_rec

    def test_yaml_is_valid_syntax(self):
        """Test that generated YAML parses correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            self._create_mock_optimization_data(tmpdir)

            recommender = V14DesignRecommender(
                optimization_dir=tmpdir,
                mode="absolute",
                output_dir=tmpdir / "output"
            )

            recommender.load_optimization_results()
            recommendations_df = recommender.compute_factor_ranges()
            recommendation_set = recommender.create_recommendation_set(recommendations_df)

            # Write YAML
            yaml_file = tmpdir / "test.yaml"
            with open(yaml_file, 'w') as f:
                yaml.dump(recommendation_set, f)

            # Try to parse it
            with open(yaml_file, 'r') as f:
                parsed = yaml.safe_load(f)

            assert parsed is not None
            assert 'metadata' in parsed

    def test_linkml_validation(self):
        """Test LinkML validation on generated YAML (integration test)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            self._create_mock_optimization_data(tmpdir)

            recommender = V14DesignRecommender(
                optimization_dir=tmpdir,
                mode="absolute",
                output_dir=tmpdir / "output"
            )

            recommender.load_optimization_results()
            recommendations_df = recommender.compute_factor_ranges()
            recommendation_set = recommender.create_recommendation_set(recommendations_df)

            # Write YAML
            yaml_file = tmpdir / "recommendations_v14.yaml"
            with open(yaml_file, 'w') as f:
                yaml.dump(recommendation_set, f)

            # The schema remains a real repository input after isolating outputs.
            schema_file = scripts_dir.parent / "src/microgrowagents/schema/mp_plus_schema.yaml"
            assert schema_file.is_file()
            result = subprocess.run(
                ["linkml-validate", "--schema", str(schema_file), str(yaml_file)],
                capture_output=True,
                text=True
            )

            assert result.returncode == 0, f"Validation failed: {result.stderr}"

    @staticmethod
    def _create_mock_optimization_data(tmpdir: Path):
        """Create mock optimization CSV files."""
        # Bayesian suggestions
        suggestions = pd.DataFrame({
            'ingredient1': np.random.rand(20) * 100,
            'ingredient2': np.random.rand(20) * 50,
            'ingredient3': np.random.rand(20) * 10,
            'EI': np.random.rand(20) * 0.01,
            'OD600_predicted': np.random.rand(20),
            'OD600_std': np.random.rand(20) * 0.2,
        })
        suggestions.to_csv(tmpdir / "next_experiments_bayesian_absolute.csv", index=False)

        # Sensitivity
        sensitivity = pd.DataFrame({
            'measurement': ['OD600'] * 3,
            'ingredient': ['ingredient1', 'ingredient2', 'ingredient3'],
            'S1': [0.2, 0.3, 0.05],
            'ST': [0.4, 0.6, 0.1],
        })
        sensitivity.to_csv(tmpdir / "sensitivity_sobol_absolute.csv", index=False)

        # Boundary effects
        boundary = pd.DataFrame({
            'ingredient': ['ingredient1', 'ingredient2', 'ingredient3'],
            'boundary_effect': ['UPPER', 'NONE', 'NONE'],
            'current_min': [0.0, 0.0, 0.0],
            'current_max': [100.0, 50.0, 10.0],
        })
        boundary.to_csv(tmpdir / "boundary_effects_absolute.csv", index=False)


class TestCSVGeneration:
    """Test CSV summary generation."""

    def test_csv_columns_correct(self):
        """Test CSV has expected columns."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            TestYAMLGeneration._create_mock_optimization_data(tmpdir)

            recommender = V14DesignRecommender(
                optimization_dir=tmpdir,
                mode="absolute",
                output_dir=tmpdir / "output"
            )

            recommender.load_optimization_results()
            recommendations_df = recommender.compute_factor_ranges()
            recommender.generate_csv_summary(recommendations_df)

            csv_file = tmpdir / "output" / "v14_factor_recommendations.csv"
            assert csv_file.exists()

            # Read and check columns
            df = pd.read_csv(csv_file)
            expected_cols = [
                'ingredient',
                'current_range_min',
                'current_range_max',
                'recommended_range_min',
                'recommended_range_max',
                'adjustment_type',
                'priority',
                'rationale'
            ]

            for col in expected_cols:
                assert col in df.columns, f"Missing column: {col}"


# Run tests with: uv run pytest tests/test_v14_recommendations.py -v
