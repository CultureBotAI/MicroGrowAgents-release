"""Test GrowthCodonAgent class."""

from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock

from microgrowagents.agents.growthcodon_agent import GrowthCodonAgent

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_growthcodon_agent_init():
    """Test GrowthCodonAgent initialization."""
    agent = GrowthCodonAgent()
    assert agent.db_path == Path("data/processed/microgrow.duckdb")
    assert agent.cache_dir == Path("data/cache/grodon")
    assert agent.conn is None


def test_growthcodon_agent_custom_paths(tmp_path):
    """Test GrowthCodonAgent with custom paths."""
    db_path = tmp_path / "test.duckdb"
    cache_dir = tmp_path / "cache"
    agent = GrowthCodonAgent(db_path, cache_dir)
    assert agent.db_path == db_path
    assert agent.cache_dir == cache_dir


def test_limitation_categories():
    """Test limitation categories are defined."""
    assert GrowthCodonAgent.LIMITATION_OPTIMAL == "optimal"
    assert GrowthCodonAgent.LIMITATION_MODERATE == "moderate"
    assert GrowthCodonAgent.LIMITATION_STRONG == "strong"
    assert GrowthCodonAgent.LIMITATION_SEVERE == "severe"


# ==================================================================
# RUN METHOD ROUTING TESTS
# ==================================================================


def test_run_cub_routing():
    """Test that run() routes to predict_growth_cub()."""
    agent = GrowthCodonAgent()

    with patch.object(agent, "predict_growth_cub") as mock_cub:
        mock_cub.return_value = {"success": True, "data": {}}
        result = agent.run(
            "predict CUB growth for SAMN31331780",
            organism="SAMN31331780"
        )
        assert result["success"]
        mock_cub.assert_called_once()


def test_run_hybrid_routing():
    """Test that run() routes to predict_growth_hybrid()."""
    agent = GrowthCodonAgent()

    with patch.object(agent, "predict_growth_hybrid") as mock_hybrid:
        mock_hybrid.return_value = {"success": True, "data": {}}
        result = agent.run(
            "hybrid CUB+FBA prediction",
            organism="SAMN31331780",
            media="MP"
        )
        assert result["success"]
        mock_hybrid.assert_called_once()


def test_run_analyze_ratio_routing():
    """Test that run() routes to analyze_cub_fba_ratio()."""
    agent = GrowthCodonAgent()

    with patch.object(agent, "analyze_cub_fba_ratio") as mock_analyze:
        mock_analyze.return_value = {"success": True, "data": {}}
        result = agent.run(
            "analyze CUB/FBA ratio",
            organism="SAMN31331780",
            media="MP"
        )
        assert result["success"]
        mock_analyze.assert_called_once()


def test_run_unknown_query():
    """Test that run() handles unknown query types."""
    agent = GrowthCodonAgent()
    result = agent.run("unknown query type")
    assert result["success"] is False
    assert "Unknown query type" in result["error"]


# ==================================================================
# CUB PREDICTION TESTS
# ==================================================================


def test_predict_growth_cub():
    """Test CUB-based growth prediction."""
    agent = GrowthCodonAgent()

    prediction_data = {
        "max_growth_rate": 0.5,
        "doubling_time": 1.4,
        "temperature_optimum": 37.0,
        "consistency_score": 0.8,
        "method": "grodon2"
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_cub_prediction", return_value=None):
                with patch.object(agent, "_run_grodon2", return_value=prediction_data):
                    with patch.object(agent, "_store_cub_prediction"):
                        result = agent.predict_growth_cub("SAMN31331780")
                        assert result["success"]
                        assert result["data"]["max_growth_rate"] == 0.5


def test_predict_growth_cub_uses_cache():
    """Test that cached CUB predictions are returned."""
    agent = GrowthCodonAgent()

    cached_data = {
        "max_growth_rate": 0.6,
        "doubling_time": 1.15,
        "temperature_optimum": 30.0,
        "method": "grodon2"
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_cub_prediction", return_value=cached_data):
                result = agent.predict_growth_cub("SAMN31331780")
                assert result["success"]
                assert result["source"] == "cache"
                assert result["data"] == cached_data


def test_predict_growth_cub_force_refresh():
    """Test force refresh skips cache."""
    agent = GrowthCodonAgent()

    prediction_data = {"max_growth_rate": 0.5}

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_cub_prediction") as mock_cache:
                with patch.object(agent, "_run_grodon2", return_value=prediction_data):
                    with patch.object(agent, "_store_cub_prediction"):
                        agent.predict_growth_cub("SAMN31331780", force_refresh=True)
                        mock_cache.assert_not_called()


def test_predict_growth_cub_with_temperature():
    """Test CUB prediction with custom temperature."""
    agent = GrowthCodonAgent()

    prediction_data = {
        "max_growth_rate": 0.55,
        "temperature_optimum": 42.0
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_cub_prediction", return_value=None):
                with patch.object(agent, "_run_grodon2", return_value=prediction_data) as mock_grodon:
                    with patch.object(agent, "_store_cub_prediction"):
                        result = agent.predict_growth_cub("SAMN31331780", temperature=42.0)
                        assert result["success"]
                        mock_grodon.assert_called_once()


# ==================================================================
# FBA PREDICTION TESTS
# ==================================================================


def test_predict_growth_fba():
    """Test FBA-based growth prediction (placeholder)."""
    agent = GrowthCodonAgent()
    result = agent.predict_growth_fba("SAMN31331780", "MP")
    assert result["success"]
    assert result["data"]["growth_rate"] == 0.0  # Placeholder value
    assert "FBA integration pending" in result["note"]


# ==================================================================
# HYBRID PREDICTION TESTS
# ==================================================================


def test_predict_growth_hybrid():
    """Test hybrid CUB+FBA prediction."""
    agent = GrowthCodonAgent()

    cub_result = {
        "success": True,
        "data": {"max_growth_rate": 0.5}
    }

    fba_result = {
        "success": True,
        "data": {"growth_rate": 0.4}
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "predict_growth_cub", return_value=cub_result):
                with patch.object(agent, "predict_growth_fba", return_value=fba_result):
                    with patch.object(agent, "_store_hybrid_prediction"):
                        result = agent.predict_growth_hybrid("SAMN31331780", "MP")
                        assert result["success"]
                        assert result["data"]["cub_fba_ratio"] == 0.8  # 0.4 / 0.5


def test_predict_growth_hybrid_cub_failure():
    """Test hybrid prediction when CUB fails."""
    agent = GrowthCodonAgent()

    cub_result = {
        "success": False,
        "error": "CUB prediction failed"
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "predict_growth_cub", return_value=cub_result):
                result = agent.predict_growth_hybrid("SAMN31331780", "MP")
                assert result["success"] is False


def test_predict_growth_hybrid_fba_failure():
    """Test hybrid prediction when FBA fails."""
    agent = GrowthCodonAgent()

    cub_result = {
        "success": True,
        "data": {"max_growth_rate": 0.5}
    }

    fba_result = {
        "success": False,
        "error": "FBA prediction failed"
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "predict_growth_cub", return_value=cub_result):
                with patch.object(agent, "predict_growth_fba", return_value=fba_result):
                    result = agent.predict_growth_hybrid("SAMN31331780", "MP")
                    assert result["success"] is False


def test_predict_growth_hybrid_zero_cub():
    """Test hybrid prediction with zero CUB rate."""
    agent = GrowthCodonAgent()

    cub_result = {
        "success": True,
        "data": {"max_growth_rate": 0.0}
    }

    fba_result = {
        "success": True,
        "data": {"growth_rate": 0.2}
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "predict_growth_cub", return_value=cub_result):
                with patch.object(agent, "predict_growth_fba", return_value=fba_result):
                    with patch.object(agent, "_store_hybrid_prediction"):
                        result = agent.predict_growth_hybrid("SAMN31331780", "MP")
                        assert result["success"]
                        assert result["data"]["cub_fba_ratio"] == 0.0


# ==================================================================
# RATIO ANALYSIS TESTS
# ==================================================================


def test_analyze_cub_fba_ratio():
    """Test CUB/FBA ratio analysis."""
    agent = GrowthCodonAgent()

    hybrid_result = {
        "success": True,
        "data": {
            "cub_max_rate": 0.5,
            "fba_actual_rate": 0.4,
            "cub_fba_ratio": 0.8,
            "limitation_category": "optimal",
            "interpretation": "CUB and FBA agree on high growth potential",
        }
    }

    with patch.object(agent, "predict_growth_hybrid", return_value=hybrid_result):
        result = agent.analyze_cub_fba_ratio("SAMN31331780", "MP")
        assert result["success"]
        assert result["data"]["cub_fba_ratio"] == 0.8


# ==================================================================
# CATEGORIZATION & INTERPRETATION TESTS
# ==================================================================


def test_categorize_limitation():
    """Test limitation categorization."""
    agent = GrowthCodonAgent()

    assert agent._categorize_limitation(0.9) == "optimal"
    assert agent._categorize_limitation(0.6) == "moderate"
    assert agent._categorize_limitation(0.3) == "strong"
    assert agent._categorize_limitation(0.1) == "severe"


def test_categorize_limitation_boundary_cases():
    """Test limitation categorization at boundaries."""
    agent = GrowthCodonAgent()

    assert agent._categorize_limitation(0.8) == "optimal"  # 0.8 is the boundary
    assert agent._categorize_limitation(0.79) == "moderate"
    assert agent._categorize_limitation(0.5) == "moderate"  # 0.5 is the boundary
    assert agent._categorize_limitation(0.49) == "strong"
    assert agent._categorize_limitation(0.2) == "strong"  # 0.2 is the boundary
    assert agent._categorize_limitation(0.19) == "severe"


def test_interpret_growth_limitation():
    """Test growth limitation interpretation."""
    agent = GrowthCodonAgent()

    interpretation = agent.interpret_growth_limitation(0.5, 0.4)
    assert "optimal" in interpretation.lower() or "moderate" in interpretation.lower()

    interpretation = agent.interpret_growth_limitation(0.5, 0.1)
    assert "strong" in interpretation.lower() or "severe" in interpretation.lower()


def test_interpret_growth_limitation_zero_cub():
    """Test interpretation with zero CUB prediction."""
    agent = GrowthCodonAgent()

    interpretation = agent.interpret_growth_limitation(0.0, 0.2)
    assert "cannot determine" in interpretation.lower()


# ==================================================================
# BOTTLENECK IDENTIFICATION TESTS
# ==================================================================


def test_identify_bottlenecks():
    """Test bottleneck identification."""
    agent = GrowthCodonAgent()

    bottlenecks = agent._identify_bottlenecks(0.9, "optimal")
    assert "No major bottlenecks" in bottlenecks[0]

    bottlenecks = agent._identify_bottlenecks(0.1, "severe")
    assert any("Critical" in b for b in bottlenecks)
    assert any("GapMind" in b for b in bottlenecks)


def test_identify_bottlenecks_moderate():
    """Test bottleneck identification for moderate limitations."""
    agent = GrowthCodonAgent()

    bottlenecks = agent._identify_bottlenecks(0.6, "moderate")
    assert len(bottlenecks) > 0
    assert any("nutrient" in b.lower() for b in bottlenecks)


def test_identify_bottlenecks_strong():
    """Test bottleneck identification for strong limitations."""
    agent = GrowthCodonAgent()

    bottlenecks = agent._identify_bottlenecks(0.3, "strong")
    assert len(bottlenecks) >= 2
    assert any("auxotroph" in b.lower() or "transporter" in b.lower() for b in bottlenecks)


# ==================================================================
# UTILITY METHOD TESTS
# ==================================================================


def test_resolve_genome_id_direct():
    """Test _resolve_genome_id with direct genome ID."""
    agent = GrowthCodonAgent()

    mock_conn = MagicMock()
    agent.conn = mock_conn

    result = agent._resolve_genome_id("SAMN31331780")
    assert result == "SAMN31331780"


def test_resolve_genome_id_by_name():
    """Test _resolve_genome_id with organism name."""
    agent = GrowthCodonAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = ("SAMN31331780",)
    agent.conn = mock_conn

    result = agent._resolve_genome_id("E. coli")
    assert result == "SAMN31331780"


def test_resolve_genome_id_not_found():
    """Test _resolve_genome_id when organism not found."""
    agent = GrowthCodonAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = None
    agent.conn = mock_conn

    result = agent._resolve_genome_id("nonexistent")
    assert result is None


# ==================================================================
# ERROR HANDLING TESTS
# ==================================================================


def test_predict_growth_cub_exception_handling():
    """Test exception handling in predict_growth_cub()."""
    agent = GrowthCodonAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Database error")):
        result = agent.predict_growth_cub("SAMN31331780")
        assert result["success"] is False
        assert "error" in result


def test_predict_growth_hybrid_exception_handling():
    """Test exception handling in predict_growth_hybrid()."""
    agent = GrowthCodonAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Connection failed")):
        result = agent.predict_growth_hybrid("SAMN31331780", "MP")
        assert result["success"] is False


def test_analyze_cub_fba_ratio_exception_handling():
    """Test exception handling in analyze_cub_fba_ratio()."""
    agent = GrowthCodonAgent()

    with patch.object(agent, "predict_growth_hybrid", side_effect=Exception("Error")):
        result = agent.analyze_cub_fba_ratio("SAMN31331780", "MP")
        assert result["success"] is False
