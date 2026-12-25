"""
Tests for PredictGrowthSkill.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from microgrowagents.skills.simple import PredictGrowthSkill


@pytest.fixture
def db_path():
    """Fixture providing database path."""
    return Path("data/processed/microgrow.duckdb")


def test_predict_growth_skill_metadata():
    """Test PredictGrowthSkill metadata."""
    skill = PredictGrowthSkill()
    metadata = skill.get_metadata()

    assert metadata.name == "predict-growth"
    assert metadata.category == "simple"
    assert metadata.description == "Predict growth rate using FBA (Phase 3)"
    assert len(metadata.parameters) == 4  # query, organism, media, model_id
    assert len(metadata.examples) >= 3


def test_predict_growth_skill_missing_parameters():
    """Test that skill returns error when both organism and model_id are missing."""
    skill = PredictGrowthSkill()
    result = skill.run(query="test", organism=None, model_id=None)

    assert isinstance(result, str)
    assert "Error" in result or "error" in result.lower()


def test_predict_growth_skill_structure():
    """Test PredictGrowthSkill basic structure with mocks."""
    skill = PredictGrowthSkill()

    # Mock the agent's predict_growth method
    mock_result = {
        "success": True,
        "data": {
            "growth_rate": 0.5,
            "growth_feasible": True,
            "essential_nutrients": ["EX_glc__D_e", "EX_o2_e"],
            "model_id": "SAMN31331780_carveme_v1",
            "media": "MP",
            "num_medium_components": 10
        }
    }

    with patch.object(skill, "_agent", None):
        with patch("microgrowagents.skills.core.modeling.predict_growth.GEMsemblerAgent") as MockAgent:
            mock_agent_instance = Mock()
            mock_agent_instance.predict_growth.return_value = mock_result
            MockAgent.return_value = mock_agent_instance

            result = skill.run(
                query="Predict growth",
                organism="SAMN31331780",
                media="MP"
            )

            assert isinstance(result, str)
            # Should contain growth information
            assert len(result) > 0


def test_predict_growth_skill_formatting():
    """Test PredictGrowthSkill output formatting."""
    skill = PredictGrowthSkill()

    mock_result = {
        "success": True,
        "data": {
            "growth_rate": 0.5,
            "growth_feasible": True,
            "essential_nutrients": ["EX_glc__D_e"],
            "model_id": "SAMN31331780_carveme_v1",
            "media": "MP",
            "num_medium_components": 5
        }
    }

    # Mock database validation
    with patch.object(skill, "_validate_database", return_value=True):
        with patch.object(skill, "_agent", None):
            with patch("microgrowagents.skills.core.modeling.predict_growth.GEMsemblerAgent") as MockAgent:
                mock_agent_instance = Mock()
                mock_agent_instance.predict_growth.return_value = mock_result
                MockAgent.return_value = mock_agent_instance

                # Test markdown formatting (default)
                result_md = skill.run(
                    query="Predict growth",
                    organism="SAMN31331780",
                    media="MP",
                    output_format="markdown"
                )

                assert isinstance(result_md, str)
                assert len(result_md) > 0

                # Test JSON formatting
                result_json = skill.run(
                    query="Predict growth",
                    organism="SAMN31331780",
                    media="MP",
                    output_format="json"
                )

                assert isinstance(result_json, str)
                assert "{" in result_json  # Valid JSON structure


def test_predict_growth_skill_error_handling():
    """Test PredictGrowthSkill error handling."""
    skill = PredictGrowthSkill()

    # Mock the agent to return an error
    mock_result = {
        "success": False,
        "error": "Model NONEXISTENT not found in cache"
    }

    with patch.object(skill, "_agent", None):
        with patch("microgrowagents.skills.core.modeling.predict_growth.GEMsemblerAgent") as MockAgent:
            mock_agent_instance = Mock()
            mock_agent_instance.predict_growth.return_value = mock_result
            MockAgent.return_value = mock_agent_instance

            result = skill.run(
                query="Predict growth",
                model_id="NONEXISTENT"
            )

            assert isinstance(result, str)
            assert "Error" in result or "error" in result.lower()


def test_predict_growth_skill_with_model_id():
    """Test PredictGrowthSkill using model_id parameter."""
    skill = PredictGrowthSkill()

    mock_result = {
        "success": True,
        "data": {
            "growth_rate": 0.6,
            "growth_feasible": True,
            "essential_nutrients": ["EX_glc__D_e", "EX_o2_e", "EX_nh4_e"],
            "model_id": "SAMN31331780_carveme_v1",
            "media": "MP",
            "num_medium_components": 8
        }
    }

    # Mock database validation
    with patch.object(skill, "_validate_database", return_value=True):
        with patch.object(skill, "_agent", None):
            with patch("microgrowagents.skills.core.modeling.predict_growth.GEMsemblerAgent") as MockAgent:
                mock_agent_instance = Mock()
                mock_agent_instance.predict_growth.return_value = mock_result
                MockAgent.return_value = mock_agent_instance

                result = skill.run(
                    query="Predict growth",
                    model_id="SAMN31331780_carveme_v1",
                    media="MP"
                )

                assert isinstance(result, str)
                # Verify model_id parameter was passed
                mock_agent_instance.predict_growth.assert_called_once()
                call_kwargs = mock_agent_instance.predict_growth.call_args[1]
                assert call_kwargs.get("model_id") == "SAMN31331780_carveme_v1"


def test_predict_growth_skill_infeasible_growth():
    """Test PredictGrowthSkill with infeasible growth result."""
    skill = PredictGrowthSkill()

    mock_result = {
        "success": True,
        "data": {
            "growth_rate": 0.0,
            "growth_feasible": False,
            "essential_nutrients": [],
            "model_id": "SAMN31331780_carveme_v1",
            "media": "MINIMAL",
            "num_medium_components": 2
        }
    }

    # Mock database validation
    with patch.object(skill, "_validate_database", return_value=True):
        with patch.object(skill, "_agent", None):
            with patch("microgrowagents.skills.core.modeling.predict_growth.GEMsemblerAgent") as MockAgent:
                mock_agent_instance = Mock()
                mock_agent_instance.predict_growth.return_value = mock_result
                MockAgent.return_value = mock_agent_instance

                result = skill.run(
                    query="Predict growth",
                    organism="SAMN31331780",
                    media="MINIMAL"
                )

                assert isinstance(result, str)
                assert len(result) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
