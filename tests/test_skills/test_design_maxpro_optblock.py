"""Tests for DesignMaxProOptBlockSkill.

Tests the skill wrapper for MaxPro optimal design generation.
"""

import json
import tempfile
from pathlib import Path


from microgrowagents.skills.simple import DesignMaxProOptBlockSkill


class TestDesignMaxProOptBlockSkillInitialization:
    """Test skill initialization."""

    def test_skill_initialization(self):
        """Test that skill can be initialized."""
        skill = DesignMaxProOptBlockSkill()
        assert skill is not None

    def test_get_metadata(self):
        """Test that metadata is properly defined."""
        skill = DesignMaxProOptBlockSkill()
        metadata = skill.get_metadata()

        assert metadata.name == "design-maxpro-optblock"
        assert metadata.category == "simple"
        assert len(metadata.parameters) > 0
        assert len(metadata.examples) > 0
        assert metadata.requires_database is False


class TestSkillExecution:
    """Test skill execution."""

    def test_execute_simple_design(self):
        """Test executing simple unblocked design."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([
            {"name": "Factor_A", "min": 0, "max": 10},
            {"name": "Factor_B", "min": 5, "max": 15}
        ])

        result = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            seed=42
        )

        assert result["success"] is True
        assert "data" in result
        assert "design" in result["data"]
        assert result["data"]["design"].shape == (10, 2)

    def test_execute_blocked_design(self):
        """Test executing blocked design."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([
            {"name": "X", "min": 0, "max": 1},
            {"name": "Y", "min": 0, "max": 1}
        ])

        result = skill.execute(
            n_samples=20,
            factors_json=factors_json,
            block_sizes="10,10",
            seed=42
        )

        assert result["success"] is True
        assert "block_labels" in result["data"]
        assert len(result["data"]["block_labels"]) == 20

    def test_execute_with_formulations(self):
        """Test that formulations are included when requested."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result = skill.execute(
            n_samples=5,
            factors_json=factors_json,
            include_formulations=True,
            seed=42
        )

        assert result["success"] is True
        assert "formulations" in result["data"]
        assert len(result["data"]["formulations"]) == 5
        assert "run_id" in result["data"]["formulations"][0]

    def test_execute_with_provenance_on_does_not_crash_on_dataframe_result(
        self, tmp_path, monkeypatch
    ):
        """#627: execute() crashed with `TypeError: Object of type DataFrame
        is not JSON serializable` -- not from anything in this skill, but
        from BaseAgent.execute()'s provenance write-path, which
        json.dumps()'d the raw result (containing result['data']['design'],
        a DataFrame) with no serialization fallback. conftest.py sets
        MGA_PROVENANCE=off for the whole suite specifically because this
        write-path is real in production, so it must be re-enabled here to
        reproduce and pin the fix at the point the issue actually reported
        it: a direct execute() call, exactly as documented in the skill's
        own metadata example."""
        import duckdb

        from microgrowagents.database.schema import create_schema

        monkeypatch.delenv("MGA_PROVENANCE", raising=False)
        db_path = tmp_path / "test.duckdb"
        conn = duckdb.connect(str(db_path))
        create_schema(conn)
        conn.close()

        skill = DesignMaxProOptBlockSkill(db_path=db_path)
        result = skill.execute(
            n_samples=24,
            factors_json=json.dumps([{"name": "pH", "min": 6, "max": 8}]),
            seed=42,
        )

        assert result["success"] is True
        assert result.get("error") is None


class TestParameterValidation:
    """Test parameter validation."""

    def test_invalid_n_samples(self):
        """Test error when n_samples is invalid."""
        skill = DesignMaxProOptBlockSkill()

        result = skill.execute(
            n_samples=-5,
            factors_json='[{"name":"X","min":0,"max":1}]'
        )

        assert result["success"] is False
        assert "error" in result

    def test_missing_factors(self):
        """Test error when factors are missing."""
        skill = DesignMaxProOptBlockSkill()

        result = skill.execute(
            n_samples=10,
            factors_json=""
        )

        assert result["success"] is False
        assert "error" in result

    def test_invalid_factors_json(self):
        """Test error when factors JSON is invalid."""
        skill = DesignMaxProOptBlockSkill()

        result = skill.execute(
            n_samples=10,
            factors_json="not valid json"
        )

        assert result["success"] is False
        assert "error" in result


class TestCandidateMethods:
    """Test different candidate generation methods."""

    def test_sobol_candidates(self):
        """Test design with Sobol candidates."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            candidate_method="sobol",
            seed=42
        )

        assert result["success"] is True
        assert result["metadata"]["candidate_method"] == "sobol"

    def test_lhs_candidates(self):
        """Test design with LHS candidates."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            candidate_method="lhs",
            seed=42
        )

        assert result["success"] is True
        assert result["metadata"]["candidate_method"] == "lhs"

    def test_random_candidates(self):
        """Test design with random candidates."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            candidate_method="random",
            seed=42
        )

        assert result["success"] is True
        assert result["metadata"]["candidate_method"] == "random"


class TestOutputFormatting:
    """Test output formatting."""

    def test_format_output_success(self):
        """Test formatting successful result."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            seed=42
        )

        formatted = skill.format_output(result)

        assert isinstance(formatted, str)
        assert "MaxPro Optimal Design" in formatted
        assert "Design Summary" in formatted
        assert "Quality Metrics" in formatted

    def test_format_output_error(self):
        """Test formatting error result."""
        skill = DesignMaxProOptBlockSkill()

        result = {
            "success": False,
            "error": "Test error message"
        }

        formatted = skill.format_output(result)

        assert isinstance(formatted, str)
        assert "Error" in formatted
        assert "Test error message" in formatted


class TestFileOutput:
    """Test file output functionality."""

    def test_save_outputs(self):
        """Test saving outputs to directory."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([
            {"name": "X", "min": 0, "max": 1},
            {"name": "Y", "min": 0, "max": 1}
        ])

        with tempfile.TemporaryDirectory() as tmpdir:
            result = skill.execute(
                n_samples=10,
                factors_json=factors_json,
                output_dir=tmpdir,
                seed=42
            )

            assert result["success"] is True

            # Check files were created
            output_path = Path(tmpdir)
            assert (output_path / "design_matrix.csv").exists()
            assert (output_path / "formulations.json").exists()
            assert (output_path / "metadata.json").exists()
            assert (output_path / "quality_metrics.json").exists()

    def test_save_blocked_design_outputs(self):
        """Test saving blocked design with block assignments."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        with tempfile.TemporaryDirectory() as tmpdir:
            result = skill.execute(
                n_samples=12,
                factors_json=factors_json,
                block_sizes="6,6",
                output_dir=tmpdir,
                seed=42
            )

            assert result["success"] is True

            # Check block assignments file
            output_path = Path(tmpdir)
            assert (output_path / "block_assignments.csv").exists()


class TestReproducibility:
    """Test reproducibility with seeds."""

    def test_same_seed_same_result(self):
        """Test that same seed produces same design."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result1 = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            seed=123
        )

        result2 = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            seed=123
        )

        # Designs should be identical
        import pandas as pd
        pd.testing.assert_frame_equal(
            result1["data"]["design"],
            result2["data"]["design"]
        )

    def test_different_seed_different_result(self):
        """Test that different seeds produce different designs."""
        skill = DesignMaxProOptBlockSkill()

        factors_json = json.dumps([{"name": "X", "min": 0, "max": 1}])

        result1 = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            seed=123
        )

        result2 = skill.execute(
            n_samples=10,
            factors_json=factors_json,
            seed=456
        )

        # Designs should be different
        import numpy as np
        assert not np.allclose(
            result1["data"]["design"].values,
            result2["data"]["design"].values
        )
