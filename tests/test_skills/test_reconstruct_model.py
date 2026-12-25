"""
Tests for ReconstructModelSkill.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from microgrowagents.skills.simple import ReconstructModelSkill


@pytest.fixture
def db_path():
    """Fixture providing database path."""
    return Path("data/processed/microgrow.duckdb")


def test_reconstruct_model_skill_metadata():
    """Test ReconstructModelSkill metadata."""
    skill = ReconstructModelSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "reconstruct-model"
    assert metadata.category == "simple"
    assert metadata.description == "Reconstruct genome-scale metabolic model using CarveMe (Phase 2)"
    assert len(metadata.parameters) == 6  # query, organism, tool, universe, gapfill, force
    assert len(metadata.examples) >= 3


def test_reconstruct_model_skill_missing_organism():
    """Test that skill returns error when organism is missing."""
    skill = ReconstructModelSkill()
    result = skill.run(query="test", organism=None)

    assert isinstance(result, str)
    assert "Error" in result or "error" in result.lower()


def test_reconstruct_model_skill_structure():
    """Test ReconstructModelSkill basic structure with mocks."""
    skill = ReconstructModelSkill()

    # Mock the agent's reconstruct_model method
    mock_result = {
        "success": True,
        "data": {
            "model_id": "SAMN31331780_carveme_v1",
            "model_path": "/path/to/model.xml",
            "num_reactions": 1500,
            "num_metabolites": 1200,
            "num_genes": 800,
            "fba_feasible": True,
            "max_growth_rate": 0.5,
            "cached": False
        }
    }

    with patch.object(skill, "_agent", None):  # Ensure agent is None initially
        with patch("microgrowagents.skills.core.modeling.reconstruct_model.GEMsemblerAgent") as MockAgent:
            mock_agent_instance = Mock()
            mock_agent_instance.reconstruct_model.return_value = mock_result
            MockAgent.return_value = mock_agent_instance

            result = skill.run(
                query="Reconstruct model",
                organism="SAMN31331780",
                tool="carveme"
            )

            assert isinstance(result, str)
            # Should contain model information
            assert "SAMN31331780" in result or "model" in result.lower()


def test_reconstruct_model_skill_formatting():
    """Test ReconstructModelSkill output formatting."""
    skill = ReconstructModelSkill()

    # Mock the agent's reconstruct_model method
    mock_result = {
        "success": True,
        "data": {
            "model_id": "SAMN31331780_carveme_v1",
            "model_path": "/path/to/model.xml",
            "num_reactions": 1500,
            "num_metabolites": 1200,
            "num_genes": 800,
            "fba_feasible": True,
            "max_growth_rate": 0.5,
            "cached": False
        }
    }

    # Mock database validation
    with patch.object(skill, "_validate_database", return_value=True):
        with patch.object(skill, "_agent", None):
            with patch("microgrowagents.skills.core.modeling.reconstruct_model.GEMsemblerAgent") as MockAgent:
                mock_agent_instance = Mock()
                mock_agent_instance.reconstruct_model.return_value = mock_result
                MockAgent.return_value = mock_agent_instance

                # Test markdown formatting (default)
                result_md = skill.run(
                    query="Reconstruct model",
                    organism="SAMN31331780",
                    output_format="markdown"
                )

                assert isinstance(result_md, str)
                # Markdown should contain model data
                assert len(result_md) > 0

                # Test JSON formatting
                result_json = skill.run(
                    query="Reconstruct model",
                    organism="SAMN31331780",
                    output_format="json"
                )

                assert isinstance(result_json, str)
                assert "{" in result_json  # Valid JSON structure


def test_reconstruct_model_skill_error_handling():
    """Test ReconstructModelSkill error handling."""
    skill = ReconstructModelSkill()

    # Mock the agent to return an error
    mock_result = {
        "success": False,
        "error": "Genome NONEXISTENT not found in database"
    }

    with patch.object(skill, "_agent", None):
        with patch("microgrowagents.skills.core.modeling.reconstruct_model.GEMsemblerAgent") as MockAgent:
            mock_agent_instance = Mock()
            mock_agent_instance.reconstruct_model.return_value = mock_result
            MockAgent.return_value = mock_agent_instance

            result = skill.run(
                query="Reconstruct model",
                organism="NONEXISTENT"
            )

            assert isinstance(result, str)
            assert "Error" in result or "error" in result.lower()


def test_reconstruct_model_skill_force_reconstruction():
    """Test ReconstructModelSkill with force=True."""
    skill = ReconstructModelSkill()

    mock_result = {
        "success": True,
        "data": {
            "model_id": "SAMN31331780_carveme_v1",
            "model_path": "/path/to/model.xml",
            "num_reactions": 1500,
            "num_metabolites": 1200,
            "num_genes": 800,
            "fba_feasible": True,
            "max_growth_rate": 0.5,
            "cached": False
        }
    }

    # Mock database validation
    with patch.object(skill, "_validate_database", return_value=True):
        with patch.object(skill, "_agent", None):
            with patch("microgrowagents.skills.core.modeling.reconstruct_model.GEMsemblerAgent") as MockAgent:
                mock_agent_instance = Mock()
                mock_agent_instance.reconstruct_model.return_value = mock_result
                MockAgent.return_value = mock_agent_instance

                result = skill.run(
                    query="Reconstruct model",
                    organism="SAMN31331780",
                    force=True
                )

                assert isinstance(result, str)
                # Verify force=True was passed to agent
                mock_agent_instance.reconstruct_model.assert_called_once()
                call_kwargs = mock_agent_instance.reconstruct_model.call_args[1]
                assert call_kwargs.get("force") is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
