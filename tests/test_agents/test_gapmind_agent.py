"""Test GapMindAgent class."""

from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock

from microgrowagents.agents.gapmind_agent import GapMindAgent

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_gapmind_agent_init():
    """Test GapMindAgent initialization."""
    agent = GapMindAgent()
    assert agent.db_path == Path("data/processed/microgrow.duckdb")
    assert agent.cache_dir == Path("data/cache/gapmind")
    assert agent.conn is None


def test_gapmind_agent_custom_paths(tmp_path):
    """Test GapMindAgent with custom paths."""
    db_path = tmp_path / "test.duckdb"
    cache_dir = tmp_path / "cache"
    agent = GapMindAgent(db_path, cache_dir)
    assert agent.db_path == db_path
    assert agent.cache_dir == cache_dir


def test_gapmind_agent_confidence_levels():
    """Test that confidence levels are correctly defined."""
    assert GapMindAgent.CONFIDENCE_HIGH == "high"
    assert GapMindAgent.CONFIDENCE_MEDIUM == "medium"
    assert GapMindAgent.CONFIDENCE_LOW == "low"
    assert GapMindAgent.CONFIDENCE_GAP == "gap"


def test_gapmind_agent_amino_acids_list():
    """Test that amino acids list is complete."""
    GapMindAgent()
    assert len(GapMindAgent.AMINO_ACIDS) == 21  # 20 amino acids + chorismate
    assert "L-arginine" in GapMindAgent.AMINO_ACIDS
    assert "L-lysine" in GapMindAgent.AMINO_ACIDS
    assert "chorismate" in GapMindAgent.AMINO_ACIDS


# ==================================================================
# RUN METHOD ROUTING TESTS
# ==================================================================


def test_gapmind_agent_run_amino_acid_routing():
    """Test that run() routes to analyze_amino_acid_pathways()."""
    agent = GapMindAgent()

    with patch.object(agent, "analyze_amino_acid_pathways") as mock_analyze:
        mock_analyze.return_value = {"success": True, "data": {}}
        result = agent.run(
            "analyze amino acid biosynthesis for SAMN31331780",
            organism="SAMN31331780"
        )
        assert result["success"]
        mock_analyze.assert_called_once()


def test_gapmind_agent_run_carbon_source_routing():
    """Test that run() routes to analyze_carbon_sources()."""
    agent = GapMindAgent()

    with patch.object(agent, "analyze_carbon_sources") as mock_analyze:
        mock_analyze.return_value = {"success": True, "data": {}}
        result = agent.run(
            "analyze carbon source utilization",
            organism="SAMN31331780"
        )
        assert result["success"]
        mock_analyze.assert_called_once()


def test_gapmind_agent_run_compare_fba_routing():
    """Test that run() routes to compare_with_fba()."""
    agent = GapMindAgent()

    with patch.object(agent, "compare_with_fba") as mock_compare:
        mock_compare.return_value = {"success": True, "data": {}}
        result = agent.run(
            "compare GapMind with FBA predictions",
            organism="SAMN31331780"
        )
        assert result["success"]
        mock_compare.assert_called_once()


def test_gapmind_agent_run_pathway_confidence_routing():
    """Test that run() routes to get_pathway_confidence()."""
    agent = GapMindAgent()

    with patch.object(agent, "get_pathway_confidence") as mock_get:
        mock_get.return_value = {"success": True, "data": {}}
        result = agent.run(
            "get pathway confidence for L-arginine",
            organism="SAMN31331780",
            pathway="L-arginine"
        )
        assert result["success"]
        mock_get.assert_called_once()


def test_gapmind_agent_run_unknown_query():
    """Test that run() handles unknown query types."""
    agent = GapMindAgent()
    result = agent.run("unknown query type")
    assert result["success"] is False
    assert "Unknown query type" in result["error"]


# ==================================================================
# AMINO ACID PATHWAY ANALYSIS TESTS
# ==================================================================


def test_analyze_amino_acid_pathways_organism_not_found():
    """Test amino acid analysis with nonexistent organism."""
    agent = GapMindAgent()

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value=None):
            with patch.object(agent, "_close"):
                result = agent.analyze_amino_acid_pathways("nonexistent")
                assert result["success"] is False
                assert "not found" in result["error"]


def test_analyze_amino_acid_pathways_uses_cache():
    """Test that cached results are returned when available."""
    agent = GapMindAgent()

    cached_data = {
        "pathways": [{"name": "L-arginine", "confidence": "high"}],
        "gaps": [],
        "summary": {"total_pathways": 1}
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_results", return_value=cached_data):
                with patch.object(agent, "_close"):
                    result = agent.analyze_amino_acid_pathways("SAMN31331780")
                    assert result["success"]
                    assert result["source"] == "cache"
                    assert result["data"] == cached_data


def test_analyze_amino_acid_pathways_runs_analysis():
    """Test that GapMind analysis runs when no cache."""
    agent = GapMindAgent()

    analysis_data = {
        "pathways": [
            {"name": "L-arginine", "confidence": "high", "completeness": 1.0},
            {"name": "L-lysine", "confidence": "gap", "completeness": 0.3}
        ],
        "gaps": ["L-lysine"],
        "summary": {"total_pathways": 2, "gaps": 1}
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_results", return_value=None):
                with patch.object(agent, "_run_gapmind_amino_acids", return_value=analysis_data):
                    with patch.object(agent, "_store_results"):
                        with patch.object(agent, "_cache_results"):
                            with patch.object(agent, "_close"):
                                result = agent.analyze_amino_acid_pathways("SAMN31331780")
                                assert result["success"]
                                assert result["source"] == "analysis"
                                assert len(result["data"]["gaps"]) == 1
                                assert "L-lysine" in result["data"]["gaps"]


def test_analyze_amino_acid_pathways_force_refresh():
    """Test force refresh skips cache."""
    agent = GapMindAgent()

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_results") as mock_cache:
                with patch.object(agent, "_run_gapmind_amino_acids", return_value={"pathways": []}):
                    with patch.object(agent, "_store_results"):
                        with patch.object(agent, "_cache_results"):
                            with patch.object(agent, "_close"):
                                agent.analyze_amino_acid_pathways("SAMN31331780", force_refresh=True)
                                mock_cache.assert_not_called()


# ==================================================================
# CARBON SOURCE ANALYSIS TESTS
# ==================================================================


def test_analyze_carbon_sources_success():
    """Test carbon source analysis success case."""
    agent = GapMindAgent()

    carbon_data = {
        "carbon_sources": [
            {"name": "D-glucose", "can_use": True, "confidence": "high"},
            {"name": "D-xylose", "can_use": False, "confidence": "gap"}
        ],
        "summary": {"total_carbon_sources": 62, "can_use": 1}
    }

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_cached_results", return_value=None):
                with patch.object(agent, "_run_gapmind_carbon_sources", return_value=carbon_data):
                    with patch.object(agent, "_store_results"):
                        with patch.object(agent, "_cache_results"):
                            with patch.object(agent, "_close"):
                                result = agent.analyze_carbon_sources("SAMN31331780")
                                assert result["success"]
                                assert "carbon_sources" in result["data"]


# ==================================================================
# FBA COMPARISON TESTS
# ==================================================================


def test_compare_with_fba_success():
    """Test GapMind/FBA comparison."""
    agent = GapMindAgent()

    gapmind_result = {
        "success": True,
        "data": {
            "gaps": ["L-arginine", "L-lysine"],
            "pathways": []
        }
    }

    with patch.object(agent, "analyze_amino_acid_pathways", return_value=gapmind_result):
        result = agent.compare_with_fba("SAMN31331780", "MP")
        assert result["success"]
        assert "gapmind_gaps" in result["data"]
        assert len(result["data"]["gapmind_gaps"]) == 2


def test_compare_with_fba_gapmind_failure():
    """Test comparison when GapMind analysis fails."""
    agent = GapMindAgent()

    gapmind_result = {
        "success": False,
        "error": "Analysis failed"
    }

    with patch.object(agent, "analyze_amino_acid_pathways", return_value=gapmind_result):
        result = agent.compare_with_fba("SAMN31331780", "MP")
        assert result["success"] is False


# ==================================================================
# PATHWAY CONFIDENCE TESTS
# ==================================================================


def test_get_pathway_confidence_success():
    """Test getting pathway confidence from database."""
    agent = GapMindAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = (
        "L-arginine",  # pathway_name
        "high",        # confidence_level
        7,             # num_steps_total
        7,             # num_steps_complete
        1.0            # completeness_score
    )

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            agent.conn = mock_conn
            with patch.object(agent, "_close"):
                result = agent.get_pathway_confidence("SAMN31331780", "L-arginine")
                assert result["success"]
                assert result["data"]["pathway"] == "L-arginine"
                assert result["data"]["confidence"] == "high"
                assert result["data"]["completeness"] == 1.0


def test_get_pathway_confidence_not_found():
    """Test pathway confidence when no results found."""
    agent = GapMindAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = None

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            agent.conn = mock_conn
            with patch.object(agent, "_close"):
                result = agent.get_pathway_confidence("SAMN31331780", "L-arginine")
                assert result["success"] is False
                assert "No GapMind results found" in result["error"]


# ==================================================================
# UTILITY METHOD TESTS
# ==================================================================


def test_resolve_genome_id_direct():
    """Test _resolve_genome_id with direct genome ID."""
    agent = GapMindAgent()

    mock_conn = MagicMock()
    agent.conn = mock_conn

    # Test SAMN ID
    result = agent._resolve_genome_id("SAMN31331780")
    assert result == "SAMN31331780"

    # Test GCA ID
    result = agent._resolve_genome_id("GCA_000001234")
    assert result == "GCA_000001234"

    # Test GCF ID
    result = agent._resolve_genome_id("GCF_000001234")
    assert result == "GCF_000001234"


def test_resolve_genome_id_by_name():
    """Test _resolve_genome_id with organism name."""
    agent = GapMindAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = ("SAMN31331780",)
    agent.conn = mock_conn

    result = agent._resolve_genome_id("E. coli")
    assert result == "SAMN31331780"


def test_resolve_genome_id_not_found():
    """Test _resolve_genome_id when organism not found."""
    agent = GapMindAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = None
    agent.conn = mock_conn

    result = agent._resolve_genome_id("nonexistent")
    assert result is None


def test_generate_result_id():
    """Test result ID generation."""
    agent = GapMindAgent()

    result_id = agent._generate_result_id("SAMN31331780", "amino_acids", "L-arginine")
    assert result_id.startswith("gapmind_SAMN31331780_amino_acids_")
    assert len(result_id) > 30  # Has hash suffix


# ==================================================================
# ERROR HANDLING TESTS
# ==================================================================


def test_analyze_amino_acid_pathways_exception_handling():
    """Test that exceptions are caught and returned as errors."""
    agent = GapMindAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Database error")):
        result = agent.analyze_amino_acid_pathways("SAMN31331780")
        assert result["success"] is False
        assert "error" in result


def test_analyze_carbon_sources_exception_handling():
    """Test exception handling in carbon source analysis."""
    agent = GapMindAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Connection failed")):
        result = agent.analyze_carbon_sources("SAMN31331780")
        assert result["success"] is False
        assert "error" in result
