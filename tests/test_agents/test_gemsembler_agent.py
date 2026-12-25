"""Test GEMsemblerAgent class."""

import pytest
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


# ==================================================================
# PHASE 1 FOUNDATION TESTS
# ==================================================================


def test_gemsembler_agent_init(tmp_path):
    """Test GEMsemblerAgent initialization."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        assert agent.db_path == Path("data/processed/microgrow.duckdb")
        assert agent.model_cache is not None
        assert agent.fasta_extractor is not None
        assert agent.media_converter is not None
        # #983: constructing defaults must put generated files in this test's sandbox.
        assert agent.model_cache.models_dir.resolve().is_relative_to(tmp_path.resolve())


def test_gemsembler_agent_custom_db_path(tmp_path):
    """Test GEMsemblerAgent with custom database path."""
    db_path = tmp_path / "test.duckdb"
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent(db_path)
        assert agent.db_path == db_path


def test_gemsembler_agent_blast_check_success():
    """Test BLAST installation check - success case."""
    mock_result = Mock()
    mock_result.returncode = 0
    mock_result.stdout = "blastp: 2.12.0+\n Package: blast 2.12.0"

    with patch("subprocess.run", return_value=mock_result):
        agent = GEMsemblerAgent()
        assert agent is not None


def test_gemsembler_agent_blast_check_failure():
    """Test BLAST installation check - failure case."""
    with patch("subprocess.run", side_effect=FileNotFoundError):
        with pytest.raises(RuntimeError) as exc_info:
            GEMsemblerAgent()
        assert "BLAST is required" in str(exc_info.value)
        assert "brew install blast" in str(exc_info.value)


def test_gemsembler_agent_supported_tools():
    """Test that supported tools are correctly defined."""
    assert GEMsemblerAgent.SUPPORTED_TOOLS == ["carveme", "modelseed", "gapseq"]


# ==================================================================
# RUN METHOD ROUTING TESTS
# ==================================================================


def test_gemsembler_agent_run_reconstruct_routing():
    """Test that run() routes to reconstruct_model()."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Mock reconstruct_model to test routing
        mock_result = {"success": True, "data": {"model_id": "test"}}
        with patch.object(agent, "reconstruct_model", return_value=mock_result):
            result = agent.run(
                "reconstruct metabolic model for SAMN31331780",
                organism="SAMN31331780",
                tool="carveme"
            )
            assert "success" in result
            assert result["success"] is True
            # Verify reconstruct_model was called
            agent.reconstruct_model.assert_called_once()


def test_gemsembler_agent_run_predict_growth_routing():
    """Test that run() routes to predict_growth()."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.run(
            "predict growth for SAMN31331780 on MP medium",
            organism="SAMN31331780",
            media="MP"
        )
        assert "success" in result
        # Phase 1: Expect not implemented error
        assert result["success"] is False


def test_gemsembler_agent_run_consensus_routing():
    """Test that run() routes to assemble_consensus()."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.run(
            "assemble consensus model for SAMN31331780",
            organism="SAMN31331780"
        )
        assert "success" in result
        assert result["success"] is False


def test_gemsembler_agent_run_auxotrophy_routing():
    """Test that run() routes to detect_auxotrophies()."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.run(
            "detect auxotrophies for SAMN31331780",
            organism="SAMN31331780"
        )
        assert "success" in result
        assert result["success"] is False


def test_gemsembler_agent_run_compare_routing():
    """Test that run() routes to compare_models()."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.run(
            "compare models",
            model_ids=["model1", "model2"]
        )
        assert "success" in result
        assert result["success"] is False


def test_gemsembler_agent_run_optimize_routing():
    """Test that run() routes to optimize_media()."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.run(
            "optimize media for SAMN31331780",
            organism="SAMN31331780"
        )
        assert "success" in result
        assert result["success"] is False


def test_gemsembler_agent_run_unknown_query():
    """Test that run() handles unknown query types."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.run("some random unknown query")
        assert result["success"] is False
        assert "Unknown query type" in result["error"]


# ==================================================================
# PLACEHOLDER METHOD TESTS (Phase 1 - verify structure)
# ==================================================================
# Note: test_reconstruct_model_placeholder removed - Phase 2 implementation complete


def test_predict_growth_placeholder():
    """Test predict_growth() placeholder returns proper structure."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.predict_growth(
            organism="SAMN31331780",
            media="MP"
        )
        assert isinstance(result, dict)
        assert "success" in result
        assert "error" in result


def test_assemble_consensus_placeholder():
    """Test assemble_consensus() placeholder returns proper structure."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.assemble_consensus(
            organism="SAMN31331780",
            tools=["carveme", "modelseed"]
        )
        assert isinstance(result, dict)
        assert "success" in result


def test_detect_auxotrophies_placeholder():
    """Test detect_auxotrophies() placeholder returns proper structure."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.detect_auxotrophies(organism="SAMN31331780")
        assert isinstance(result, dict)
        assert "success" in result


def test_compare_models_placeholder():
    """Test compare_models() placeholder returns proper structure."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.compare_models(
            model_ids=["model1", "model2"]
        )
        assert isinstance(result, dict)
        assert "success" in result


def test_optimize_media_placeholder():
    """Test optimize_media() placeholder returns proper structure."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.optimize_media(
            organism="SAMN31331780",
            goals=["minimal"]
        )
        assert isinstance(result, dict)
        assert "success" in result


# ==================================================================
# UTILITY INTEGRATION TESTS (Phase 1)
# ==================================================================


def test_gemsembler_agent_has_model_cache():
    """Test that agent has model_cache utility."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        assert hasattr(agent, "model_cache")
        from microgrowagents.utils.model_cache import ModelCache
        assert isinstance(agent.model_cache, ModelCache)


def test_gemsembler_agent_has_fasta_extractor():
    """Test that agent has fasta_extractor utility."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        assert hasattr(agent, "fasta_extractor")
        from microgrowagents.utils.fasta_extraction import FastaExtractor
        assert isinstance(agent.fasta_extractor, FastaExtractor)


def test_gemsembler_agent_has_media_converter():
    """Test that agent has media_converter utility."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        assert hasattr(agent, "media_converter")
        from microgrowagents.utils.media_conversion import MediaConverter
        assert isinstance(agent.media_converter, MediaConverter)


# ==================================================================
# LOGGING TESTS
# ==================================================================


def test_gemsembler_agent_logging(capsys):
    """Test that agent logging works."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        agent.log("Test message")
        captured = capsys.readouterr()
        assert "GEMsemblerAgent" in captured.out
        assert "Test message" in captured.out


# ==================================================================
# PHASE 2: reconstruct_model() TESTS
# ==================================================================


def test_reconstruct_model_missing_organism():
    """Test reconstruct_model with missing organism parameter."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.reconstruct_model(query="test", organism=None)
        assert result["success"] is False
        assert "organism parameter is required" in result["error"]


def test_reconstruct_model_unsupported_tool():
    """Test reconstruct_model with unsupported tool."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.reconstruct_model(
            organism="SAMN31331780",
            tool="unsupported_tool"
        )
        assert result["success"] is False
        assert "Unsupported tool" in result["error"]


def test_reconstruct_model_modelseed_not_implemented():
    """Test that modelseed is not yet implemented in Phase 2."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.reconstruct_model(
            organism="SAMN31331780",
            tool="modelseed"
        )
        assert result["success"] is False
        assert "not yet implemented" in result["error"]
        assert "Phase 2 supports only CarveMe" in result["error"]


def test_reconstruct_model_uses_cache():
    """Test that cached models are returned when available."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Mock cache to return existing model
        mock_metadata = {
            "model_id": "SAMN31331780_carveme_v1",
            "file_path": "/path/to/model.xml",
            "num_reactions": 1500,
            "num_metabolites": 1200,
            "num_genes": 800,
            "fba_feasible": True,
            "max_growth_rate": 0.5
        }

        with patch.object(agent.model_cache, "model_exists", return_value=True):
            with patch.object(agent.model_cache, "get_model_metadata", return_value=mock_metadata):
                result = agent.reconstruct_model(organism="SAMN31331780")

        assert result["success"] is True
        assert result["data"]["cached"] is True
        assert result["data"]["model_id"] == "SAMN31331780_carveme_v1"
        assert result["data"]["num_reactions"] == 1500


def test_reconstruct_model_force_bypasses_cache():
    """Test that force=True bypasses cache."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Mock cache exists but should be bypassed
        with patch.object(agent.model_cache, "model_exists", return_value=True):
            with patch.object(agent.fasta_extractor, "extract_genome_fasta") as mock_extract:
                mock_extract.side_effect = FileNotFoundError("Genome not found")

                result = agent.reconstruct_model(
                    organism="SAMN31331780",
                    force=True
                )

        # Should attempt reconstruction, not use cache
        assert result["success"] is False
        assert "Genome not found" in result["error"]
        mock_extract.assert_called_once()


def test_reconstruct_model_genome_not_found():
    """Test reconstruction when genome is not in database."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        with patch.object(agent.model_cache, "model_exists", return_value=False):
            with patch.object(agent.fasta_extractor, "extract_genome_fasta") as mock_extract:
                mock_extract.side_effect = FileNotFoundError("Genome NONEXISTENT not found")

                result = agent.reconstruct_model(organism="NONEXISTENT")

        assert result["success"] is False
        assert "Genome not found" in result["error"]


def test_reconstruct_model_carveme_failure():
    """Test reconstruction when CarveMe fails."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        with patch.object(agent.model_cache, "model_exists", return_value=False):
            with patch.object(agent.fasta_extractor, "extract_genome_fasta", return_value=Path("/tmp/test.fna")):
                with patch.object(agent, "_run_carveme") as mock_carveme:
                    mock_carveme.return_value = {
                        "success": False,
                        "error": "CarveMe failed with return code 1"
                    }

                    result = agent.reconstruct_model(organism="SAMN31331780")

        assert result["success"] is False
        assert "CarveMe reconstruction failed" in result["error"]


def test_reconstruct_model_success_mock(tmp_path):
    """Test successful reconstruction with mocked components."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Create a mock SBML file
        mock_model_path = tmp_path / "model.xml"
        mock_model_path.write_text("<?xml version='1.0'?><sbml><model></model></sbml>")

        # Mock model object
        mock_model = Mock()
        mock_model.reactions = [Mock()] * 1500
        mock_model.metabolites = [Mock()] * 1200
        mock_model.genes = [Mock()] * 800

        with patch.object(agent.model_cache, "model_exists", return_value=False):
            with patch.object(agent.fasta_extractor, "extract_genome_fasta", return_value=Path("/tmp/test.fna")):
                with patch.object(agent.model_cache, "get_model_path", return_value=mock_model_path):
                    with patch.object(agent, "_run_carveme", return_value={"success": True}):
                        with patch("cobra.io.read_sbml_model", return_value=mock_model):
                            with patch.object(agent, "_validate_model_fba") as mock_fba:
                                mock_fba.return_value = {"feasible": True, "growth_rate": 0.5}

                                with patch.object(agent.model_cache, "save_model_metadata") as mock_save:
                                    mock_save.return_value = "SAMN31331780_carveme_v1"

                                    result = agent.reconstruct_model(organism="SAMN31331780")

        assert result["success"] is True
        assert result["data"]["cached"] is False
        assert result["data"]["model_id"] == "SAMN31331780_carveme_v1"
        assert result["data"]["num_reactions"] == 1500
        assert result["data"]["num_metabolites"] == 1200
        assert result["data"]["num_genes"] == 800
        assert result["data"]["fba_feasible"] is True
        assert result["data"]["max_growth_rate"] == 0.5


# ==================================================================
# HELPER METHOD TESTS (Phase 2)
# ==================================================================


def test_run_carveme_success(tmp_path):
    """Test _run_carveme with successful execution."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        fasta_path = tmp_path / "test.fna"
        fasta_path.write_text(">gene1\nATCG\n")
        output_path = tmp_path / "model.xml"

        # Mock successful subprocess
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stderr = ""

        with patch("subprocess.run", return_value=mock_result):
            # Create output file to simulate CarveMe success
            output_path.write_text("<?xml version='1.0'?><sbml></sbml>")

            result = agent._run_carveme(fasta_path, output_path)

        assert result["success"] is True


def test_run_carveme_not_found():
    """Test _run_carveme when CarveMe is not installed."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        with patch("subprocess.run", side_effect=FileNotFoundError):
            result = agent._run_carveme(Path("/tmp/test.fna"), Path("/tmp/out.xml"))

        assert result["success"] is False
        assert "CarveMe not found" in result["error"]


def test_run_carveme_timeout():
    """Test _run_carveme with timeout."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("carve", 1800)):
            result = agent._run_carveme(Path("/tmp/test.fna"), Path("/tmp/out.xml"))

        assert result["success"] is False
        assert "timed out" in result["error"]


def test_validate_model_fba_optimal():
    """Test _validate_model_fba with optimal solution."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "optimal"
        mock_solution.objective_value = 0.75
        mock_model.optimize.return_value = mock_solution

        result = agent._validate_model_fba(mock_model)

        assert result["feasible"] is True
        assert result["growth_rate"] == 0.75


def test_validate_model_fba_infeasible():
    """Test _validate_model_fba with infeasible solution."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "infeasible"
        mock_model.optimize.return_value = mock_solution

        result = agent._validate_model_fba(mock_model)

        assert result["feasible"] is False
        assert result["growth_rate"] == 0.0


def test_validate_model_fba_error():
    """Test _validate_model_fba with exception."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_model = Mock()
        mock_model.optimize.side_effect = Exception("FBA failed")

        result = agent._validate_model_fba(mock_model)

        assert result["feasible"] is False
        assert result["growth_rate"] == 0.0


# ==================================================================
# PHASE 3: predict_growth() TESTS
# ==================================================================


def test_predict_growth_missing_parameters():
    """Test predict_growth with missing organism and model_id."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()
        result = agent.predict_growth(query="test", organism=None, model_id=None)
        assert result["success"] is False
        assert "organism or model_id parameter is required" in result["error"]


def test_predict_growth_with_model_id():
    """Test predict_growth using specific model_id."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Mock model cache and COBRA model
        mock_metadata = {
            "model_id": "SAMN31331780_carveme_v1",
            "file_path": "/path/to/model.xml"
        }

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "optimal"
        mock_solution.objective_value = 0.5
        mock_model.optimize.return_value = mock_solution

        with patch.object(agent.model_cache, "get_model_metadata_by_id", return_value=mock_metadata):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("cobra.io.read_sbml_model", return_value=mock_model):
                    with patch.object(agent.media_converter, "get_exchange_constraints", return_value={"EX_glc__D_e": -10.0}):
                        with patch.object(agent, "_identify_essential_nutrients", return_value=["EX_glc__D_e"]):
                            result = agent.predict_growth(
                                organism=None,
                                model_id="SAMN31331780_carveme_v1",
                                media="MP"
                            )

                            assert result["success"] is True
                            assert result["data"]["growth_rate"] == 0.5
                            assert result["data"]["growth_feasible"] is True
                            assert "EX_glc__D_e" in result["data"]["essential_nutrients"]


def test_predict_growth_model_not_found():
    """Test predict_growth when model_id doesn't exist."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        with patch.object(agent.model_cache, "get_model_metadata_by_id", return_value=None):
            result = agent.predict_growth(
                organism=None,
                model_id="NONEXISTENT",
                media="MP"
            )

            assert result["success"] is False
            assert "not found in cache" in result["error"]


def test_predict_growth_with_organism_cached_model():
    """Test predict_growth using organism with cached model."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_metadata = {
            "model_id": "SAMN31331780_carveme_v1",
            "file_path": "/path/to/model.xml"
        }

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "optimal"
        mock_solution.objective_value = 0.4
        mock_model.optimize.return_value = mock_solution

        with patch.object(agent.model_cache, "model_exists", return_value=True):
            with patch.object(agent.model_cache, "get_model_metadata", return_value=mock_metadata):
                with patch("pathlib.Path.exists", return_value=True):
                    with patch("cobra.io.read_sbml_model", return_value=mock_model):
                        with patch.object(agent.media_converter, "get_exchange_constraints", return_value={"EX_o2_e": -20.0}):
                            with patch.object(agent, "_identify_essential_nutrients", return_value=["EX_o2_e"]):
                                result = agent.predict_growth(
                                    organism="SAMN31331780",
                                    media="MP"
                                )

                                assert result["success"] is True
                                assert result["data"]["growth_rate"] == 0.4
                                assert result["data"]["model_id"] == "SAMN31331780_carveme_v1"


def test_predict_growth_with_reconstruction():
    """Test predict_growth that triggers model reconstruction."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Mock reconstruction result
        mock_reconstruct_result = {
            "success": True,
            "data": {
                "model_id": "SAMN31331780_carveme_v1",
                "model_path": Path("/path/to/model.xml"),
                "num_reactions": 1500
            }
        }

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "optimal"
        mock_solution.objective_value = 0.3
        mock_model.optimize.return_value = mock_solution

        with patch.object(agent.model_cache, "model_exists", return_value=False):
            with patch.object(agent, "reconstruct_model", return_value=mock_reconstruct_result):
                with patch("cobra.io.read_sbml_model", return_value=mock_model):
                    with patch.object(agent.media_converter, "get_exchange_constraints", return_value={}):
                        with patch.object(agent, "_identify_essential_nutrients", return_value=[]):
                            result = agent.predict_growth(
                                organism="SAMN31331780",
                                media="MP"
                            )

                            assert result["success"] is True
                            assert result["data"]["growth_rate"] == 0.3


def test_predict_growth_infeasible():
    """Test predict_growth with infeasible FBA result."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_metadata = {
            "model_id": "SAMN31331780_carveme_v1",
            "file_path": "/path/to/model.xml"
        }

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "infeasible"
        mock_solution.objective_value = 0.0
        mock_model.optimize.return_value = mock_solution

        with patch.object(agent.model_cache, "get_model_metadata_by_id", return_value=mock_metadata):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("cobra.io.read_sbml_model", return_value=mock_model):
                    with patch.object(agent.media_converter, "get_exchange_constraints", return_value={}):
                        with patch.object(agent, "_identify_essential_nutrients", return_value=[]):
                            result = agent.predict_growth(
                                model_id="SAMN31331780_carveme_v1",
                                media="MP"
                            )

                            assert result["success"] is True
                            assert result["data"]["growth_rate"] == 0.0
                            assert result["data"]["growth_feasible"] is False


def test_predict_growth_medium_conversion_error():
    """Test predict_growth when medium conversion fails."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_metadata = {
            "model_id": "SAMN31331780_carveme_v1",
            "file_path": "/path/to/model.xml"
        }

        mock_model = Mock()

        with patch.object(agent.model_cache, "get_model_metadata_by_id", return_value=mock_metadata):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("cobra.io.read_sbml_model", return_value=mock_model):
                    with patch.object(agent.media_converter, "get_exchange_constraints", side_effect=Exception("Medium conversion failed")):
                        result = agent.predict_growth(
                            model_id="SAMN31331780_carveme_v1",
                            media="INVALID"
                        )

                        assert result["success"] is False
                        assert "Failed to convert medium" in result["error"]


def test_identify_essential_nutrients():
    """Test _identify_essential_nutrients helper method."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        # Create mock model
        mock_model = Mock()

        # Baseline solution (optimal growth)
        baseline_solution = Mock()
        baseline_solution.status = "optimal"
        baseline_solution.objective_value = 0.5

        # Test solutions without each nutrient
        essential_solution = Mock()
        essential_solution.status = "infeasible"  # Growth fails without this nutrient
        essential_solution.objective_value = 0.0

        non_essential_solution = Mock()
        non_essential_solution.status = "optimal"  # Growth still possible
        non_essential_solution.objective_value = 0.4

        # Mock optimize to return different solutions
        optimize_calls = [baseline_solution, essential_solution, non_essential_solution]
        mock_model.optimize.side_effect = optimize_calls

        # Mock context manager
        mock_model.__enter__ = Mock(return_value=mock_model)
        mock_model.__exit__ = Mock(return_value=False)

        medium = {
            "EX_glc__D_e": -10.0,
            "EX_o2_e": -20.0
        }

        # Run test
        essential = agent._identify_essential_nutrients(mock_model, medium)

        # First nutrient (glucose) is essential (causes infeasible)
        assert "EX_glc__D_e" in essential
        # Second nutrient (oxygen) is not essential (growth still okay)
        assert "EX_o2_e" not in essential


def test_identify_essential_nutrients_baseline_infeasible():
    """Test _identify_essential_nutrients when baseline is infeasible."""
    with patch.object(GEMsemblerAgent, "_check_blast_installed", return_value=True):
        agent = GEMsemblerAgent()

        mock_model = Mock()
        mock_solution = Mock()
        mock_solution.status = "infeasible"
        mock_model.optimize.return_value = mock_solution

        result = agent._identify_essential_nutrients(mock_model, {})

        assert result == []


# ==================================================================
# NOTES FOR FUTURE PHASES
# ==================================================================
# Phase 4: Add tests for assemble_consensus() and compare_models()
# Phase 5: Add tests for detect_auxotrophies() and optimize_media()
# Phase 6: Add integration tests with full workflow
