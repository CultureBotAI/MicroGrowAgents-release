"""
Tests for ReconcileAgent prediction integration.

Test integration with actual prediction sources (FBA, Genome, GapMind).
Known regression (#1065): injected prediction tests must run without ambient BLAST.
"""

import pandas as pd
import pytest
from unittest.mock import Mock

from microgrowagents.agents.reconcile_agent import ReconcileAgent


# These tests use placeholders or injected agents; default caches stay temporary.
pytestmark = pytest.mark.usefixtures(
    "isolated_working_directory", "reconcile_subagent_constructors",
)

@pytest.fixture
def mock_genome_agent():
    """Create mock GenomeFunctionAgent with realistic responses."""
    mock = Mock()

    # Mock detect_auxotrophies response
    mock.execute.return_value = {
        "success": True,
        "data": {
            "auxotrophies": [
                {
                    "nutrients": ["L-methionine"],
                    "pathway": "ko00270",
                    "completeness": 0.65,
                    "confidence": "medium"
                }
            ],
            "prototrophic_pathways": ["ko00750"],
            "summary": {
                "auxotrophies_detected": 1,
                "prototrophic_pathways": 1
            }
        }
    }

    return mock


@pytest.fixture
def mock_fba_agent():
    """Create mock GEMsemblerAgent with realistic responses."""
    mock = Mock()

    # Mock predict_growth response
    mock.execute.return_value = {
        "success": True,
        "data": {
            "growth_rate": 0.35,
            "growth_feasible": True,
            "essential_nutrients": ["EX_glc_e", "EX_nh4_e"],
            "model_id": "SAMN31331780_carveme",
            "media": "MP"
        }
    }

    return mock


@pytest.fixture
def mock_gapmind_agent():
    """Create mock GapMindAgent with realistic responses."""
    mock = Mock()

    # Mock analyze_amino_acid_pathways response (direct method call)
    mock.analyze_amino_acid_pathways.return_value = {
        "success": True,
        "data": {
            "pathways": [
                {
                    "name": "L-lysine",
                    "confidence": "gap",
                    "steps_complete": 2,
                    "steps_total": 8,
                    "completeness": 0.25
                },
                {
                    "name": "L-alanine",
                    "confidence": "high",
                    "steps_complete": 3,
                    "steps_total": 3,
                    "completeness": 1.0
                }
            ],
            "gaps": ["L-lysine"],
            "summary": {
                "total_pathways": 2,
                "complete": 1,
                "gaps": 1
            }
        },
        "genome_id": "SAMN31331780",
        "source": "cache"
    }

    return mock


@pytest.fixture
def test_experimental_data(tmp_path):
    """Create test experimental data with realistic values."""
    data = pd.DataFrame({
        "Condition_ID": ["MPOB_001", "MPOB_002", "MPOB_003"],
        "max_OD600_norm": [0.05, 0.95, 0.15],
        "Total_Phosphate_mM_first": [40.0, 20.0, 30.0],
        "(NH4)2SO4_mM_first": [98.0, 62.0, 76.0],
        "CoCl2_first": [0.01, 0.08, 0.08],
        "Succinate_mM_first": [82.0, 117.0, 90.0],
        "Methanol_mM_first": [132.0, 139.0, 73.0],
        "PQQ_first": [0.0008, 0.0016, 0.0001]
    })

    file_path = tmp_path / "test_replicate_statistics.tsv"
    data.to_csv(file_path, sep="\t", index=False)

    return file_path


def test_get_genome_prediction_with_real_agent(
    test_experimental_data,
    mock_genome_agent
):
    """Test genome prediction with mocked real agent response."""
    agent = ReconcileAgent(use_real_predictions=True)
    agent._genome_agent = mock_genome_agent

    # Test with media lacking methionine (auxotroph should predict no growth)
    media_composition = {
        "Methanol": 100,
        "Succinate": 50,
        # No methionine
    }

    prediction = agent._get_genome_prediction_real(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should predict no growth due to methionine auxotrophy
    assert prediction is False
    mock_genome_agent.execute.assert_called_once()


def test_get_genome_prediction_prototroph(
    test_experimental_data,
    mock_genome_agent
):
    """Test genome prediction for prototroph."""
    agent = ReconcileAgent(use_real_predictions=True)

    # Mock prototroph (no auxotrophies)
    mock_genome_agent.execute.return_value = {
        "success": True,
        "data": {
            "auxotrophies": [],
            "prototrophic_pathways": ["ko00750", "ko00270"],
            "summary": {
                "auxotrophies_detected": 0,
                "prototrophic_pathways": 2
            }
        }
    }
    agent._genome_agent = mock_genome_agent

    media_composition = {"Methanol": 100}

    prediction = agent._get_genome_prediction_real(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should predict growth (no auxotrophies)
    assert prediction is True
    mock_genome_agent.execute.assert_called_once()


def test_get_fba_prediction_with_real_agent(
    test_experimental_data,
    mock_fba_agent
):
    """Test FBA prediction with mocked real agent response."""
    agent = ReconcileAgent(use_real_predictions=True)
    agent._fba_agent = mock_fba_agent

    media_composition = {
        "Methanol": 100,
        "Succinate": 50
    }

    prediction = agent._get_fba_prediction_real(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should predict growth (growth_rate = 0.35 > threshold)
    assert prediction is True
    mock_fba_agent.execute.assert_called_once()


def test_get_fba_prediction_no_growth(
    test_experimental_data,
    mock_fba_agent
):
    """Test FBA prediction with zero growth rate."""
    agent = ReconcileAgent(use_real_predictions=True)

    # Mock no growth response
    mock_fba_agent.execute.return_value = {
        "success": True,
        "data": {
            "growth_rate": 0.0,
            "growth_feasible": False,
            "essential_nutrients": [],
            "model_id": "SAMN31331780_carveme",
            "media": "MP"
        }
    }
    agent._fba_agent = mock_fba_agent

    media_composition = {}

    prediction = agent._get_fba_prediction_real(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should predict no growth (growth_rate = 0.0)
    assert prediction is False
    mock_fba_agent.execute.assert_called_once()


def test_get_gapmind_prediction_with_real_agent(
    test_experimental_data,
    mock_gapmind_agent
):
    """Test GapMind prediction with mocked real agent response."""
    agent = ReconcileAgent(use_real_predictions=True)
    agent._gapmind_agent = mock_gapmind_agent

    media_composition = {
        "L-lysine": 1.0,  # Provide gap nutrient
        "Methanol": 100
    }

    prediction = agent._get_gapmind_prediction_real(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should predict growth (gap nutrient provided)
    assert prediction is True
    mock_gapmind_agent.analyze_amino_acid_pathways.assert_called_once()


def test_get_gapmind_prediction_missing_gap(
    test_experimental_data,
    mock_gapmind_agent
):
    """Test GapMind prediction with missing gap nutrient."""
    agent = ReconcileAgent(use_real_predictions=True)
    agent._gapmind_agent = mock_gapmind_agent

    media_composition = {
        "Methanol": 100
        # No L-lysine (gap nutrient)
    }

    prediction = agent._get_gapmind_prediction_real(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should predict no growth (gap nutrient missing)
    assert prediction is False
    mock_gapmind_agent.analyze_amino_acid_pathways.assert_called_once()


def test_reconcile_conditions_with_real_predictions(
    test_experimental_data,
    mock_genome_agent,
    mock_fba_agent,
    mock_gapmind_agent
):
    """Test condition-level reconciliation with real prediction integration."""
    agent = ReconcileAgent(use_real_predictions=True)
    agent._genome_agent = mock_genome_agent
    agent._fba_agent = mock_fba_agent
    agent._gapmind_agent = mock_gapmind_agent

    result = agent._reconcile_conditions(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "discrepancies" in result
    assert "agreement_scores" in result

    # Verify agents were called
    # Note: genome_agent.run() for auxotrophy detection
    assert mock_genome_agent.execute.call_count > 0
    # FBA agent.run() for growth prediction
    assert mock_fba_agent.execute.call_count > 0
    # GapMind uses analyze_amino_acid_pathways() directly
    assert mock_gapmind_agent.analyze_amino_acid_pathways.call_count > 0


def test_fallback_to_placeholder_on_error(test_experimental_data):
    """Exercise the actual failing prediction before its fallback (#1067)."""
    agent = ReconcileAgent(use_real_predictions=True)

    # Mock agent that raises exception
    mock_genome = Mock()
    mock_genome.execute.side_effect = Exception("Prediction failed")
    agent._genome_agent = mock_genome

    # Should fall back to placeholder without crashing
    media_composition = {"Methanol": 100}

    prediction = agent._get_genome_prediction_with_fallback(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should return placeholder prediction (not crash)
    assert isinstance(prediction, bool)
    assert prediction is True
    mock_genome.execute.assert_called_once()


def test_enable_real_predictions_flag(test_experimental_data):
    """Test that use_real_predictions flag controls prediction method."""
    agent = ReconcileAgent()

    # With flag disabled (default)
    agent.use_real_predictions = False

    media_composition = {"Methanol": 100}
    pred1 = agent._get_genome_prediction(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should use placeholder (always True)
    assert pred1 is True

    # With flag enabled
    agent.use_real_predictions = True

    # Mock genome agent
    mock_genome = Mock()
    mock_genome.execute.return_value = {
        "success": True,
        "data": {"auxotrophies": [], "prototrophic_pathways": []}
    }
    agent._genome_agent = mock_genome

    pred2 = agent._get_genome_prediction(
        organism="SAMN31331780",
        media_composition=media_composition
    )

    # Should use real prediction
    assert pred2 is True
    mock_genome.execute.assert_called_once()
