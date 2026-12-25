"""Test MediaMatchAgent class."""

from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock

from microgrowagents.agents.mediamatch_agent import MediaMatchAgent

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_mediamatch_agent_init():
    """Test MediaMatchAgent initialization."""
    agent = MediaMatchAgent()
    assert agent.db_path == Path("data/processed/microgrow.duckdb")
    assert agent.cache_dir == Path("data/cache/mediadive")
    assert agent.conn is None


def test_mediamatch_agent_custom_paths(tmp_path):
    """Test MediaMatchAgent with custom paths."""
    db_path = tmp_path / "test.duckdb"
    cache_dir = tmp_path / "cache"
    agent = MediaMatchAgent(db_path, cache_dir)
    assert agent.db_path == db_path
    assert agent.cache_dir == cache_dir


def test_mediamatch_agent_methods():
    """Test that methods are correctly defined."""
    assert MediaMatchAgent.METHOD_PHYLOGENY == "phylogeny"
    assert MediaMatchAgent.METHOD_KG_MICROBE == "kg_microbe"
    assert MediaMatchAgent.METHOD_COLLABORATIVE == "collaborative"
    assert MediaMatchAgent.METHOD_MEDIADIVE == "mediadive"


# ==================================================================
# RUN METHOD ROUTING TESTS
# ==================================================================


def test_run_recommend_media_routing():
    """Test that run() routes to recommend_media()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "recommend_media") as mock_recommend:
        mock_recommend.return_value = {"success": True, "data": {}}
        result = agent.run(
            "recommend media for SAMN31331780",
            organism="SAMN31331780"
        )
        assert result["success"]
        mock_recommend.assert_called_once()


def test_run_search_mediadive_routing():
    """Test that run() routes to search_mediadive()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "search_mediadive") as mock_search:
        mock_search.return_value = {"success": True, "data": {}}
        result = agent.run(
            "search mediadive for LB medium",
            medium_name="LB"
        )
        assert result["success"]
        mock_search.assert_called_once()


def test_run_phylogeny_match_routing():
    """Test that run() routes to phylogeny_based_match()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "phylogeny_based_match") as mock_phylo:
        mock_phylo.return_value = {"success": True, "data": {}}
        result = agent.run(
            "find phylogenetically similar media",
            organism="SAMN31331780"
        )
        assert result["success"]
        mock_phylo.assert_called_once()


def test_run_kg_microbe_routing(tmp_path):
    """Test that run() routes to kg_microbe_recommend()."""
    import duckdb

    database = tmp_path / "routing.duckdb"
    duckdb.connect(str(database)).close()
    agent = MediaMatchAgent(db_path=database)

    try:
        with patch.object(agent, "kg_microbe_recommend") as mock_kg:
            mock_kg.return_value = {"success": True, "data": {}}
            result = agent.run(
                "use KG-Microbe to recommend media",
                organism="SAMN31331780",
            )
            assert result["success"]
            mock_kg.assert_called_once_with("SAMN31331780")
    finally:
        agent._close()


def test_run_validate_media_routing():
    """Test that run() routes to validate_media()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "validate_media") as mock_validate:
        mock_validate.return_value = {"success": True, "data": {}}
        result = agent.run(
            "validate LB medium for organism",
            organism="SAMN31331780",
            medium_id="LB"
        )
        assert result["success"]
        mock_validate.assert_called_once()


def test_run_unknown_query():
    """Test that run() handles unknown query types."""
    agent = MediaMatchAgent()
    result = agent.run("unknown query type")
    assert result["success"] is False
    assert "Unknown query type" in result["error"]


# ==================================================================
# MEDIA RECOMMENDATION TESTS
# ==================================================================


def test_recommend_media_success():
    """Test media recommendation success case."""
    agent = MediaMatchAgent()

    recommendations = [
        {"medium_id": "LB", "match_score": 0.9, "method": "phylogeny"},
        {"medium_id": "TSB", "match_score": 0.85, "method": "kg_microbe"}
    ]

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "phylogeny_based_match") as mock_phylo:
                mock_phylo.return_value = {
                    "success": True,
                    "data": {"recommendations": recommendations}
                }
                with patch.object(agent, "_rank_recommendations", return_value=recommendations):
                    with patch.object(agent, "_store_recommendations"):
                        result = agent.recommend_media("SAMN31331780", top_n=5)
                        assert result["success"]
                        assert len(result["data"]["recommendations"]) == 2


def test_recommend_media_organism_not_found():
    """Test recommendation when organism not found."""
    agent = MediaMatchAgent()

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value=None):
            result = agent.recommend_media("nonexistent")
            assert result["success"] is False
            assert "not found" in result["error"]


def test_recommend_media_top_n_limit():
    """Test that top_n limits results."""
    agent = MediaMatchAgent()

    recommendations = [
        {"medium_id": f"M{i}", "match_score": 0.9 - i*0.1, "method": "phylogeny"}
        for i in range(10)
    ]

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "phylogeny_based_match") as mock_phylo:
                mock_phylo.return_value = {
                    "success": True,
                    "data": {"recommendations": recommendations}
                }
                with patch.object(agent, "_rank_recommendations", return_value=recommendations[:3]):
                    with patch.object(agent, "_store_recommendations"):
                        result = agent.recommend_media("SAMN31331780", top_n=3)
                        assert result["success"]
                        assert len(result["data"]["recommendations"]) == 3


# ==================================================================
# MEDIADIVE SEARCH TESTS
# ==================================================================


def test_search_mediadive_success():
    """Test MediaDive search."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchall.return_value = [
        ("LB", "Luria-Bertani", "complex", '{"ingredients": ["tryptone", "yeast extract"]}', "7.0", "37°C")
    ]

    with patch.object(agent, "_connect"):
        agent.conn = mock_conn
        result = agent.search_mediadive(medium_name="LB")
        assert result["success"]
        assert len(result["data"]["media"]) == 1
        assert result["data"]["media"][0]["medium_id"] == "LB"


def test_search_mediadive_by_type():
    """Test MediaDive search by medium type."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchall.return_value = [
        ("LB", "Luria-Bertani", "complex", '{}', "7.0", "37°C"),
        ("TSB", "Tryptic Soy Broth", "complex", '{}', "7.3", "35°C")
    ]

    with patch.object(agent, "_connect"):
        agent.conn = mock_conn
        result = agent.search_mediadive(medium_type="complex")
        assert result["success"]
        assert len(result["data"]["media"]) == 2


def test_search_mediadive_no_results():
    """Test MediaDive search with no results."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchall.return_value = []

    with patch.object(agent, "_connect"):
        agent.conn = mock_conn
        result = agent.search_mediadive(medium_name="nonexistent")
        assert result["success"]
        assert len(result["data"]["media"]) == 0


# ==================================================================
# PHYLOGENY-BASED MATCHING TESTS
# ==================================================================


def test_phylogeny_based_match():
    """Test phylogeny-based matching.

    The method resolves the genome's NCBITaxon id and finds taxonomically
    similar organisms before scoring their media. Both steps hit the DB, so we
    mock the helpers (no similar organisms → empty, well-formed result) to
    exercise the method's end-to-end envelope deterministically.
    """
    agent = MediaMatchAgent()

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_ncbitaxon_id", return_value="NCBITaxon:272630"):
                with patch.object(agent, "_find_similar_organisms_by_taxonomy", return_value=[]):
                    result = agent.phylogeny_based_match("SAMN31331780")
                    assert result["success"]
                    assert result["data"]["method"] == MediaMatchAgent.METHOD_PHYLOGENY


def test_phylogeny_based_match_with_distance_cutoff():
    """Test phylogeny matching with custom distance cutoff."""
    agent = MediaMatchAgent()

    with patch.object(agent, "_connect"):
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_ncbitaxon_id", return_value="NCBITaxon:272630"):
                with patch.object(agent, "_find_similar_organisms_by_taxonomy", return_value=[]):
                    result = agent.phylogeny_based_match("SAMN31331780", distance_cutoff=0.1)
                    assert result["success"]


# ==================================================================
# KG-MICROBE RECOMMENDATION TESTS
# ==================================================================


def test_kg_microbe_recommend_success():
    """Test KG-Microbe based recommendations."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchall.return_value = []
    with patch.object(agent, "_connect"):
        agent.conn = mock_conn
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_ncbitaxon_id", return_value="NCBITaxon:272630"):
                result = agent.kg_microbe_recommend("SAMN31331780", traits={"methylotroph": True})
                assert result["success"]
                assert result["data"]["method"] == MediaMatchAgent.METHOD_KG_MICROBE


def test_kg_microbe_recommend_with_traits():
    """Test KG-Microbe recommendations with organism traits."""
    agent = MediaMatchAgent()

    traits = {
        "methylotroph": True,
        "aerobe": True,
        "mesophile": True
    }

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchall.return_value = []
    with patch.object(agent, "_connect"):
        agent.conn = mock_conn
        with patch.object(agent, "_resolve_genome_id", return_value="SAMN31331780"):
            with patch.object(agent, "_get_ncbitaxon_id", return_value="NCBITaxon:272630"):
                result = agent.kg_microbe_recommend("SAMN31331780", traits=traits)
                assert result["success"]


# ==================================================================
# RANKING TESTS
# ==================================================================


def test_rank_recommendations_by_score():
    """Test that recommendations are ranked by match score."""
    agent = MediaMatchAgent()

    candidates = [
        {"medium_id": "M1", "match_score": 0.7},
        {"medium_id": "M2", "match_score": 0.9},
        {"medium_id": "M3", "match_score": 0.8}
    ]

    ranked = agent._rank_recommendations(candidates)
    assert ranked[0]["medium_id"] == "M2"  # Highest score
    assert ranked[1]["medium_id"] == "M3"
    assert ranked[2]["medium_id"] == "M1"  # Lowest score


def test_rank_recommendations_removes_duplicates():
    """Test that duplicate media are removed."""
    agent = MediaMatchAgent()

    candidates = [
        {"medium_id": "LB", "match_score": 0.9, "method": "phylogeny"},
        {"medium_id": "LB", "match_score": 0.85, "method": "kg_microbe"},
        {"medium_id": "TSB", "match_score": 0.8}
    ]

    ranked = agent._rank_recommendations(candidates)
    medium_ids = [r["medium_id"] for r in ranked]
    assert len(medium_ids) == len(set(medium_ids))  # No duplicates


# ==================================================================
# VALIDATION TESTS
# ==================================================================


def test_validate_media():
    """Test media validation."""
    agent = MediaMatchAgent()
    result = agent.validate_media("SAMN31331780", "LB")
    assert result["success"]
    assert "note" in result  # FBA integration pending


def test_validate_media_with_fba():
    """Test media validation with FBA integration (future)."""
    agent = MediaMatchAgent()
    # Placeholder test for when FBA validation is implemented
    result = agent.validate_media("SAMN31331780", "LB")
    assert result["success"]


# ==================================================================
# UTILITY METHOD TESTS
# ==================================================================


def test_resolve_genome_id_direct():
    """Test _resolve_genome_id with direct genome ID."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    agent.conn = mock_conn

    result = agent._resolve_genome_id("SAMN31331780")
    assert result == "SAMN31331780"


def test_resolve_genome_id_by_name():
    """Test _resolve_genome_id with organism name."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = ("SAMN31331780",)
    agent.conn = mock_conn

    result = agent._resolve_genome_id("E. coli")
    assert result == "SAMN31331780"


def test_resolve_genome_id_not_found():
    """Test _resolve_genome_id when organism not found."""
    agent = MediaMatchAgent()

    mock_conn = MagicMock()
    mock_conn.execute.return_value.fetchone.return_value = None
    agent.conn = mock_conn

    result = agent._resolve_genome_id("nonexistent")
    assert result is None


# ==================================================================
# ERROR HANDLING TESTS
# ==================================================================


def test_recommend_media_exception_handling():
    """Test exception handling in recommend_media()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Database error")):
        result = agent.recommend_media("SAMN31331780")
        assert result["success"] is False
        assert "error" in result


def test_search_mediadive_exception_handling():
    """Test exception handling in search_mediadive()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Connection failed")):
        result = agent.search_mediadive(medium_name="LB")
        assert result["success"] is False


def test_phylogeny_based_match_exception_handling():
    """Test exception handling in phylogeny_based_match()."""
    agent = MediaMatchAgent()

    with patch.object(agent, "_connect", side_effect=Exception("Error")):
        result = agent.phylogeny_based_match("SAMN31331780")
        assert result["success"] is False
