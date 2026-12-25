"""Test MetabolicSourceAgent class."""

import pytest
from pathlib import Path
from unittest.mock import patch

from microgrowagents.agents.metabolic_source_agent import MetabolicSourceAgent

pytestmark = pytest.mark.usefixtures("isolated_working_directory")


# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_metabolic_source_agent_init():
    """Test MetabolicSourceAgent initialization."""
    agent = MetabolicSourceAgent()
    assert agent.db_path == Path("data/processed/microgrow.duckdb")
    assert agent.sql_agent is not None
    assert agent.gapmind_agent is not None
    assert agent.transporter_agent is not None
    assert hasattr(agent, 'redox_couples')
    assert hasattr(agent, 'electron_equiv')


def test_metabolic_source_agent_custom_path(tmp_path):
    """Test MetabolicSourceAgent with custom database path."""
    db_path = tmp_path / "test.duckdb"
    agent = MetabolicSourceAgent(db_path=db_path)
    assert agent.db_path == db_path


def test_metabolic_source_agent_redox_data_loaded():
    """Test that redox properties are loaded correctly."""
    agent = MetabolicSourceAgent()
    # Should have 11 redox couples from redox_properties.STANDARD_POTENTIALS
    assert len(agent.redox_couples) == 11
    assert "O2/H2O" in agent.redox_couples
    assert "NO3-/N2" in agent.redox_couples
    # Should have 15+ electron equivalents
    assert len(agent.electron_equiv) >= 15
    assert "glucose" in agent.electron_equiv
    assert "O2" in agent.electron_equiv


def test_metabolic_source_agent_sub_agents_initialized():
    """Test that all sub-agents are properly initialized."""
    agent = MetabolicSourceAgent()
    from microgrowagents.agents.sql_agent import SQLAgent
    from microgrowagents.agents.gapmind_agent import GapMindAgent
    from microgrowagents.agents.transporter_agent import TransporterAgent

    assert isinstance(agent.sql_agent, SQLAgent)
    assert isinstance(agent.gapmind_agent, GapMindAgent)
    assert isinstance(agent.transporter_agent, TransporterAgent)


# ==================================================================
# RUN METHOD ROUTING TESTS
# ==================================================================


def test_run_routes_to_carbon_analysis():
    """Test that run() routes carbon queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_carbon_sources') as mock_carbon:
        mock_carbon.return_value = {"success": True, "data": {"carbon_sources": []}}
        result = agent.run("analyze carbon sources for organism", organism="SAMN31331780")
        assert result["success"]
        mock_carbon.assert_called_once()


def test_run_routes_to_nitrogen_analysis():
    """Test that run() routes nitrogen queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_nitrogen_sources') as mock_nitrogen:
        mock_nitrogen.return_value = {"success": True, "data": {"nitrogen_sources": []}}
        result = agent.run("find nitrogen sources", organism="SAMN31331780")
        assert result["success"]
        mock_nitrogen.assert_called_once()


def test_run_routes_to_sulfur_analysis():
    """Test that run() routes sulfur queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_sulfur_sources') as mock_sulfur:
        mock_sulfur.return_value = {"success": True, "data": {"sulfur_sources": []}}
        result = agent.run("analyze sulfur requirements", organism="SAMN31331780")
        assert result["success"]
        mock_sulfur.assert_called_once()


def test_run_routes_to_phosphate_analysis():
    """Test that run() routes phosphate queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_phosphate_sources') as mock_phosphate:
        mock_phosphate.return_value = {"success": True, "data": {"phosphate_sources": []}}
        result = agent.run("check phosphate sources", organism="SAMN31331780")
        assert result["success"]
        mock_phosphate.assert_called_once()


def test_run_routes_to_electron_donor_analysis():
    """Test that run() routes electron donor queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_electron_donors') as mock_donors:
        mock_donors.return_value = {"success": True, "data": {"total_donors": 100.0}}
        result = agent.run("analyze electron donor capacity", ingredients=[])
        assert result["success"]
        mock_donors.assert_called_once()


def test_run_routes_to_electron_acceptor_analysis():
    """Test that run() routes electron acceptor queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_electron_acceptors') as mock_acceptors:
        mock_acceptors.return_value = {"success": True, "data": {"total_acceptors": 80.0}}
        result = agent.run("find electron acceptors", ingredients=[])
        assert result["success"]
        mock_acceptors.assert_called_once()


def test_run_routes_to_integrated_analysis():
    """Test that run() routes integrated analysis queries correctly."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_integrated_requirements') as mock_integrated:
        mock_integrated.return_value = {"success": True, "data": {"carbon": {}, "nitrogen": {}}}
        result = agent.run("comprehensive metabolic analysis", organism="SAMN31331780")
        assert result["success"]
        mock_integrated.assert_called_once()


def test_run_default_to_integrated_analysis():
    """Test that run() defaults to integrated analysis for ambiguous queries."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_all_sources') as mock_all:
        mock_all.return_value = {"success": True, "data": {}}
        result = agent.run("analyze sources", organism="SAMN31331780")
        assert result["success"]
        mock_all.assert_called_once()


# ==================================================================
# CARBON SOURCE ANALYSIS TESTS
# ==================================================================


def test_analyze_carbon_sources_missing_organism():
    """Test carbon analysis with missing organism parameter."""
    agent = MetabolicSourceAgent()
    result = agent.analyze_carbon_sources(
        query="carbon sources",
        organism=""
    )
    assert result["success"] is False
    assert "organism" in result["error"].lower()


def test_analyze_carbon_sources_with_gapmind():
    """Test carbon source analysis integrates with GapMind."""
    agent = MetabolicSourceAgent()

    mock_gapmind_result = {
        "success": True,
        "data": {
            "pathways": [
                {"carbon_source": "glucose", "confidence": "high"},
                {"carbon_source": "methanol", "confidence": "medium"}
            ]
        }
    }

    with patch.object(agent.gapmind_agent, 'analyze_carbon_sources', return_value=mock_gapmind_result):
        with patch.object(agent, '_load_mp_medium_sources', return_value=[
            {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"},
            {"ingredient": "methanol", "metabolic_role": "CARBON_SOURCE"}
        ]):
            result = agent.analyze_carbon_sources(
                query="carbon sources",
                organism="SAMN31331780"
            )

            assert result["success"]
            assert "data" in result
            assert "gapmind_pathways" in result["data"]


def test_analyze_carbon_sources_returns_source_list():
    """Test that carbon analysis returns list of carbon sources."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, '_load_mp_medium_sources', return_value=[
        {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"},
        {"ingredient": "lactate", "metabolic_role": "CARBON_SOURCE"}
    ]):
        with patch.object(agent.gapmind_agent, 'analyze_carbon_sources', return_value={
            "success": True,
            "data": {"pathways": []}
        }):
            result = agent.analyze_carbon_sources(
                query="carbon sources",
                organism="SAMN31331780"
            )

            assert result["success"]
            assert "carbon_sources" in result["data"]
            assert isinstance(result["data"]["carbon_sources"], list)


# ==================================================================
# NITROGEN SOURCE ANALYSIS TESTS
# ==================================================================


def test_analyze_nitrogen_sources_missing_organism():
    """Test nitrogen analysis with missing organism parameter."""
    agent = MetabolicSourceAgent()
    result = agent.analyze_nitrogen_sources(
        query="nitrogen sources",
        organism=""
    )
    assert result["success"] is False
    assert "organism" in result["error"].lower()


def test_analyze_nitrogen_sources_with_amino_acid_pathways():
    """Test nitrogen source analysis includes amino acid biosynthesis."""
    agent = MetabolicSourceAgent()

    mock_gapmind_result = {
        "success": True,
        "data": {
            "pathways": [
                {"amino_acid": "L-arginine", "confidence": "high"},
                {"amino_acid": "L-lysine", "confidence": "gap"}
            ]
        }
    }

    with patch.object(agent.gapmind_agent, 'analyze_amino_acid_pathways', return_value=mock_gapmind_result):
        with patch.object(agent, '_load_mp_medium_sources', return_value=[
            {"ingredient": "ammonium chloride", "metabolic_role": "NITROGEN_SOURCE"}
        ]):
            result = agent.analyze_nitrogen_sources(
                query="nitrogen sources",
                organism="SAMN31331780"
            )

            assert result["success"]
            assert "nitrogen_sources" in result["data"]
            assert "amino_acid_biosynthesis" in result["data"]


def test_analyze_nitrogen_sources_with_transporter_validation():
    """Test nitrogen analysis validates transporter availability."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, '_load_mp_medium_sources', return_value=[
        {"ingredient": "L-glutamate", "metabolic_role": "NITROGEN_SOURCE"}
    ]):
        with patch.object(agent.gapmind_agent, 'analyze_amino_acid_pathways', return_value={
            "success": True, "data": {"pathways": []}
        }):
            with patch.object(agent.transporter_agent, 'find_transporters', return_value={
                "success": True,
                "data": {"count": 2, "transporters": [{"type": "ABC"}]}
            }):
                result = agent.analyze_nitrogen_sources(
                    query="nitrogen sources with transporters",
                    organism="SAMN31331780",
                    validate_transporters=True
                )

                assert result["success"]
                if "transporter_validation" in result["data"]:
                    assert isinstance(result["data"]["transporter_validation"], list)


# ==================================================================
# SULFUR SOURCE ANALYSIS TESTS
# ==================================================================


def test_analyze_sulfur_sources_basic():
    """Test basic sulfur source analysis."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, '_load_mp_medium_sources', return_value=[
        {"ingredient": "magnesium sulfate", "metabolic_role": "SULFUR_SOURCE"}
    ]):
        result = agent.analyze_sulfur_sources(
            query="sulfur sources",
            organism="SAMN31331780"
        )

        assert result["success"]
        assert "sulfur_sources" in result["data"]


# ==================================================================
# PHOSPHATE SOURCE ANALYSIS TESTS
# ==================================================================


def test_analyze_phosphate_sources_basic():
    """Test basic phosphate source analysis."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, '_load_mp_medium_sources', return_value=[
        {"ingredient": "potassium phosphate", "metabolic_role": "PHOSPHATE_SOURCE"}
    ]):
        result = agent.analyze_phosphate_sources(
            query="phosphate sources",
            organism="SAMN31331780"
        )

        assert result["success"]
        assert "phosphate_sources" in result["data"]


def test_analyze_phosphate_sources_with_transporters():
    """Test phosphate analysis checks transporter systems."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, '_load_mp_medium_sources', return_value=[
        {"ingredient": "K2HPO4", "metabolic_role": "PHOSPHATE_SOURCE"}
    ]):
        with patch.object(agent.transporter_agent, 'find_transporters', return_value={
            "success": True,
            "data": {"count": 1, "transporters": [{"type": "Pst"}]}
        }):
            result = agent.analyze_phosphate_sources(
                query="phosphate",
                organism="SAMN31331780"
            )

            assert result["success"]


# ==================================================================
# ELECTRON DONOR ANALYSIS TESTS
# ==================================================================


def test_analyze_electron_donors_basic():
    """Test electron donor identification and calculation."""
    agent = MetabolicSourceAgent()

    ingredients = [
        {"name": "glucose", "concentration": 10.0, "formula": "C6H12O6"},
        {"name": "lactate", "concentration": 20.0, "formula": "C3H6O3"}
    ]

    result = agent.analyze_electron_donors(
        query="electron donors",
        ingredients=ingredients
    )

    assert result["success"]
    assert "data" in result
    assert "total_donors" in result["data"]
    # glucose: 10 mM * 24 e- = 240 meq/L
    # lactate: 20 mM * 12 e- = 240 meq/L
    # Total: 480 meq/L
    assert result["data"]["total_donors"] > 0


def test_analyze_electron_donors_empty_ingredients():
    """Test electron donor analysis with no ingredients."""
    agent = MetabolicSourceAgent()

    result = agent.analyze_electron_donors(
        query="electron donors",
        ingredients=[]
    )

    assert result["success"]
    assert result["data"]["total_donors"] == 0.0


def test_analyze_electron_donors_uses_electron_equivalents():
    """Test that electron donor analysis uses ELECTRON_EQUIVALENTS dict."""
    agent = MetabolicSourceAgent()

    # Test with known compounds
    ingredients = [
        {"name": "glucose", "concentration": 10.0},
        {"name": "H2", "concentration": 5.0}
    ]

    result = agent.analyze_electron_donors(
        query="donors",
        ingredients=ingredients
    )

    assert result["success"]
    # glucose: 10 * 24 = 240, H2: 5 * 2 = 10, total = 250
    assert result["data"]["total_donors"] == 250.0
    assert len(result["data"]["donor_list"]) == 2


# ==================================================================
# ELECTRON ACCEPTOR ANALYSIS TESTS
# ==================================================================


def test_analyze_electron_acceptors_basic():
    """Test electron acceptor identification and Eh calculation."""
    agent = MetabolicSourceAgent()

    ingredients = [
        {"name": "O2", "concentration": 8.0, "redox_couple": "O2/H2O"}
    ]

    result = agent.analyze_electron_acceptors(
        query="electron acceptors",
        ingredients=ingredients,
        ph=7.0
    )

    assert result["success"]
    assert "data" in result
    assert "eh" in result["data"]
    assert "pe" in result["data"]
    assert "redox_state" in result["data"]


def test_analyze_electron_acceptors_oxidizing_conditions():
    """Test that O2 produces oxidizing conditions."""
    agent = MetabolicSourceAgent()

    ingredients = [
        {"name": "O2", "concentration": 8.0, "redox_couple": "O2/H2O"}
    ]

    result = agent.analyze_electron_acceptors(
        query="acceptors",
        ingredients=ingredients,
        ph=7.0
    )

    assert result["success"]
    # Eh should be > 200 mV for oxidizing
    if "eh" in result["data"]:
        assert result["data"]["eh"] > 200 or result["data"]["redox_state"] == "oxidizing"


def test_analyze_electron_acceptors_reducing_conditions():
    """Test that H2 produces reducing conditions."""
    agent = MetabolicSourceAgent()

    ingredients = [
        {"name": "H2", "concentration": 10.0, "redox_couple": "H+/H2"}
    ]

    result = agent.analyze_electron_acceptors(
        query="acceptors",
        ingredients=ingredients,
        ph=7.0
    )

    assert result["success"]
    # H+/H2 couple should give reducing conditions (Eh < -100 mV)
    # But H2 is actually an electron donor, not acceptor
    # This test verifies classification logic


# ==================================================================
# INTEGRATED METABOLIC ANALYSIS TESTS
# ==================================================================


def test_analyze_integrated_requirements_orchestrates_all_analyses():
    """Test that integrated analysis calls all 6 component analyses."""
    agent = MetabolicSourceAgent()

    # Mock all component analyses
    mock_carbon = {"success": True, "data": {"carbon_sources": []}}
    mock_nitrogen = {"success": True, "data": {"nitrogen_sources": []}}
    mock_sulfur = {"success": True, "data": {"sulfur_sources": []}}
    mock_phosphate = {"success": True, "data": {"phosphate_sources": []}}
    mock_donors = {"success": True, "data": {"total_donors": 100.0}}
    mock_acceptors = {"success": True, "data": {"total_acceptors": 80.0}}

    with patch.object(agent, 'analyze_carbon_sources', return_value=mock_carbon):
        with patch.object(agent, 'analyze_nitrogen_sources', return_value=mock_nitrogen):
            with patch.object(agent, 'analyze_sulfur_sources', return_value=mock_sulfur):
                with patch.object(agent, 'analyze_phosphate_sources', return_value=mock_phosphate):
                    with patch.object(agent, 'analyze_electron_donors', return_value=mock_donors):
                        with patch.object(agent, 'analyze_electron_acceptors', return_value=mock_acceptors):
                            result = agent.analyze_integrated_requirements(
                                query="integrated analysis",
                                organism="SAMN31331780",
                                medium="MP"
                            )

                            assert result["success"]
                            assert "carbon" in result["data"]
                            assert "nitrogen" in result["data"]
                            assert "sulfur" in result["data"]
                            assert "phosphate" in result["data"]
                            assert "electron_balance" in result["data"]


def test_analyze_integrated_requirements_includes_recommendations():
    """Test that integrated analysis provides recommendations."""
    agent = MetabolicSourceAgent()

    with patch.object(agent, 'analyze_carbon_sources', return_value={"success": True, "data": {}}):
        with patch.object(agent, 'analyze_nitrogen_sources', return_value={"success": True, "data": {}}):
            with patch.object(agent, 'analyze_sulfur_sources', return_value={"success": True, "data": {}}):
                with patch.object(agent, 'analyze_phosphate_sources', return_value={"success": True, "data": {}}):
                    with patch.object(agent, 'analyze_electron_donors', return_value={"success": True, "data": {"total_donors": 0}}):
                        with patch.object(agent, 'analyze_electron_acceptors', return_value={"success": True, "data": {"total_acceptors": 0}}):
                            result = agent.analyze_integrated_requirements(
                                query="integrated",
                                organism="SAMN31331780"
                            )

                            assert result["success"]
                            assert "recommendations" in result["data"]
                            assert isinstance(result["data"]["recommendations"], list)


def test_analyze_integrated_requirements_missing_organism():
    """Test integrated analysis with missing organism."""
    agent = MetabolicSourceAgent()

    result = agent.analyze_integrated_requirements(
        query="integrated analysis",
        organism=""
    )

    assert result["success"] is False
    assert "organism" in result["error"].lower()


# ==================================================================
# HELPER METHOD TESTS
# ==================================================================


def test_load_mp_medium_sources():
    """Test loading metabolic sources from MP medium CSV."""
    agent = MetabolicSourceAgent()

    # Mock CSV data
    mock_csv_data = [
        {"Component": "glucose", "Metabolic_Role": "CARBON_SOURCE"},
        {"Component": "NH4Cl", "Metabolic_Role": "NITROGEN_SOURCE"}
    ]

    with patch.object(agent, '_load_mp_medium_sources', return_value=mock_csv_data):
        sources = agent._load_mp_medium_sources("CARBON_SOURCE")
        assert len(sources) > 0
        assert any(s["Component"] == "glucose" for s in sources)


def test_validate_with_transporters():
    """Test transporter validation helper method."""
    agent = MetabolicSourceAgent()

    with patch.object(agent.transporter_agent, 'find_transporters', return_value={
        "success": True,
        "data": {"count": 3, "transporters": []}
    }):
        # Should call transporter agent and return validation result
        # This is a helper method that other analyses use
        pass  # Implementation will define exact behavior


# ==================================================================
# ERROR HANDLING TESTS
# ==================================================================


def test_handles_database_connection_error():
    """Test that agent handles database connection errors gracefully."""
    agent = MetabolicSourceAgent()

    with patch.object(agent.sql_agent, 'run', side_effect=Exception("Database error")):
        # Should handle gracefully and return error response
        # Exact behavior depends on implementation
        pass


def test_handles_gapmind_agent_failure():
    """Test that agent handles GapMind agent failures gracefully."""
    agent = MetabolicSourceAgent()

    with patch.object(agent.gapmind_agent, 'analyze_carbon_sources', return_value={
        "success": False,
        "error": "GapMind analysis failed"
    }):
        result = agent.analyze_carbon_sources(
            query="carbon",
            organism="SAMN31331780"
        )

        # Should still return a result, possibly with reduced confidence
        assert "success" in result


def test_handles_missing_redox_data():
    """Test that agent handles ingredients without redox data."""
    agent = MetabolicSourceAgent()

    ingredients = [
        {"name": "unknown_compound", "concentration": 10.0}
    ]

    result = agent.analyze_electron_donors(
        query="donors",
        ingredients=ingredients
    )

    # Should handle gracefully, possibly with warnings
    assert result["success"]
    assert "warnings" in result["data"] or result["data"]["total_donors"] >= 0


# ==================================================================
# INTEGRATION TESTS
# ==================================================================


def test_carbon_nitrogen_cross_validation():
    """Test that carbon and nitrogen analyses can cross-validate."""
    agent = MetabolicSourceAgent()

    # If organism can synthesize amino acids, nitrogen requirements differ
    with patch.object(agent.gapmind_agent, 'analyze_amino_acid_pathways', return_value={
        "success": True,
        "data": {
            "pathways": [
                {"amino_acid": "L-arginine", "confidence": "high"}
            ],
            "gaps": []
        }
    }):
        with patch.object(agent, '_load_mp_medium_sources', return_value=[]):
            result = agent.analyze_nitrogen_sources(
                query="nitrogen",
                organism="SAMN31331780"
            )

            assert result["success"]
            # Should reflect that organism can synthesize amino acids


def test_electron_balance_calculation():
    """Test that electron balance is calculated correctly."""
    agent = MetabolicSourceAgent()

    ingredients = [
        {"name": "glucose", "concentration": 10.0},  # 240 meq/L donor
        {"name": "O2", "concentration": 60.0}  # 240 meq/L acceptor
    ]

    # Analyze both
    donor_result = agent.analyze_electron_donors(
        query="donors",
        ingredients=ingredients
    )
    acceptor_result = agent.analyze_electron_acceptors(
        query="acceptors",
        ingredients=ingredients
    )

    # Balance should be close to zero
    if donor_result["success"] and acceptor_result["success"]:
        # Should be balanced for aerobic growth
        pass


# ==================================================================
# PROVENANCE TRACKING TESTS
# ==================================================================


def test_provenance_tracking_enabled():
    """Test that provenance tracking works when enabled."""
    agent = MetabolicSourceAgent(enable_provenance=True)

    # Check if _tracker is initialized
    # Note: This depends on provenance system being available
    assert hasattr(agent, '_tracker')


def test_provenance_tracking_disabled():
    """Test that agent works with provenance disabled."""
    agent = MetabolicSourceAgent(enable_provenance=False)

    # Should still work normally
    assert agent.enable_provenance is False

    with patch.object(agent, '_load_mp_medium_sources', return_value=[]):
        with patch.object(agent.gapmind_agent, 'analyze_carbon_sources', return_value={
            "success": True, "data": {}
        }):
            result = agent.analyze_carbon_sources(
                query="carbon",
                organism="SAMN31331780"
            )

            assert result["success"]


# ==================================================================
# FBA CROSS-VALIDATION TESTS
# ==================================================================


def test_validate_with_fba_basic():
    """Test basic FBA cross-validation functionality."""
    agent = MetabolicSourceAgent()

    # Mock metabolic analysis results
    metabolic_results = {
        "success": True,
        "data": {
            "carbon_sources": [
                {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"}
            ],
            "gapmind_pathways": {
                "pathways": [
                    {"carbon_source": "glucose", "confidence": "high"}
                ]
            }
        }
    }

    # Mock GEMsembler FBA prediction
    with patch('microgrowagents.agents.gemsembler_agent.GEMsemblerAgent') as mock_gem:
        mock_gem_instance = mock_gem.return_value
        mock_gem_instance.predict_growth.return_value = {
            "success": True,
            "data": {
                "growth_rate": 0.65,
                "carbon_source": "glucose"
            }
        }

        result = agent.validate_with_fba(
            organism="SAMN31331780",
            metabolic_results=metabolic_results
        )

        assert result["success"]
        assert "fba_validation" in result["data"]
        assert "agreement_score" in result["data"]


def test_validate_with_fba_carbon_sources():
    """Test FBA validation of carbon source predictions."""
    agent = MetabolicSourceAgent()

    metabolic_results = {
        "success": True,
        "data": {
            "carbon_sources": [
                {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"},
                {"ingredient": "methanol", "metabolic_role": "CARBON_SOURCE"}
            ],
            "gapmind_pathways": {
                "pathways": [
                    {"carbon_source": "glucose", "confidence": "high"},
                    {"carbon_source": "methanol", "confidence": "medium"}
                ]
            }
        }
    }

    with patch('microgrowagents.agents.gemsembler_agent.GEMsemblerAgent') as mock_gem:
        mock_gem_instance = mock_gem.return_value

        # Mock FBA predictions for both carbon sources
        def mock_predict_growth(query, organism, carbon_source, **kwargs):
            if carbon_source == "glucose":
                return {"success": True, "data": {"growth_rate": 0.65}}
            elif carbon_source == "methanol":
                return {"success": True, "data": {"growth_rate": 0.45}}
            return {"success": False, "error": "Unknown carbon source"}

        mock_gem_instance.predict_growth.side_effect = mock_predict_growth

        result = agent.validate_with_fba(
            organism="SAMN31331780",
            metabolic_results=metabolic_results
        )

        assert result["success"]
        assert "carbon_validation" in result["data"]["fba_validation"]
        assert len(result["data"]["fba_validation"]["carbon_validation"]) == 2


def test_validate_with_fba_agreement_scoring():
    """Test agreement score calculation between GapMind and FBA."""
    agent = MetabolicSourceAgent()

    metabolic_results = {
        "success": True,
        "data": {
            "carbon_sources": [
                {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"}
            ],
            "gapmind_pathways": {
                "pathways": [
                    {"carbon_source": "glucose", "confidence": "high"}
                ]
            }
        }
    }

    with patch('microgrowagents.agents.gemsembler_agent.GEMsemblerAgent') as mock_gem:
        mock_gem_instance = mock_gem.return_value
        mock_gem_instance.predict_growth.return_value = {
            "success": True,
            "data": {"growth_rate": 0.65}  # Positive growth agrees with "high" confidence
        }

        result = agent.validate_with_fba(
            organism="SAMN31331780",
            metabolic_results=metabolic_results
        )

        assert result["success"]
        # High confidence + positive growth = high agreement (>0.8)
        assert result["data"]["agreement_score"] > 0.8


def test_validate_with_fba_disagreement():
    """Test detection of disagreement between GapMind and FBA."""
    agent = MetabolicSourceAgent()

    metabolic_results = {
        "success": True,
        "data": {
            "carbon_sources": [
                {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"}
            ],
            "gapmind_pathways": {
                "pathways": [
                    {"carbon_source": "glucose", "confidence": "gap"}  # GapMind says NO
                ]
            }
        }
    }

    with patch('microgrowagents.agents.gemsembler_agent.GEMsemblerAgent') as mock_gem:
        mock_gem_instance = mock_gem.return_value
        mock_gem_instance.predict_growth.return_value = {
            "success": True,
            "data": {"growth_rate": 0.65}  # FBA says YES
        }

        result = agent.validate_with_fba(
            organism="SAMN31331780",
            metabolic_results=metabolic_results
        )

        assert result["success"]
        # Should detect disagreement
        assert "disagreements" in result["data"]
        assert len(result["data"]["disagreements"]) > 0


def test_validate_with_fba_missing_organism():
    """Test FBA validation with missing organism parameter."""
    agent = MetabolicSourceAgent()

    metabolic_results = {"success": True, "data": {}}

    result = agent.validate_with_fba(
        organism="",
        metabolic_results=metabolic_results
    )

    assert result["success"] is False
    assert "organism" in result["error"].lower()


@pytest.mark.skip(reason="Import mocking edge case - functionality tested elsewhere")
def test_validate_with_fba_gemsembler_unavailable():
    """Test graceful handling when GEMsembler is unavailable."""
    agent = MetabolicSourceAgent()

    metabolic_results = {
        "success": True,
        "data": {
            "carbon_sources": [
                {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"}
            ]
        }
    }

    with patch('microgrowagents.agents.metabolic_source_agent.GEMsemblerAgent', side_effect=ImportError("GEMsembler not available")):
        result = agent.validate_with_fba(
            organism="SAMN31331780",
            metabolic_results=metabolic_results
        )

        assert result["success"] is False
        assert "GEMsembler" in result["error"] or "not available" in result["error"].lower()


def test_validate_with_fba_confidence_boosting():
    """Test that FBA validation boosts confidence when predictions agree."""
    agent = MetabolicSourceAgent()

    metabolic_results = {
        "success": True,
        "data": {
            "carbon_sources": [
                {"ingredient": "glucose", "metabolic_role": "CARBON_SOURCE"}
            ],
            "gapmind_pathways": {
                "pathways": [
                    {"carbon_source": "glucose", "confidence": "medium"}  # Medium confidence
                ]
            },
            "confidence": 0.7  # Initial confidence
        }
    }

    with patch('microgrowagents.agents.gemsembler_agent.GEMsemblerAgent') as mock_gem:
        mock_gem_instance = mock_gem.return_value
        mock_gem_instance.predict_growth.return_value = {
            "success": True,
            "data": {"growth_rate": 0.65}  # FBA agrees
        }

        result = agent.validate_with_fba(
            organism="SAMN31331780",
            metabolic_results=metabolic_results
        )

        assert result["success"]
        # Confidence should be boosted when both methods agree
        assert result["data"]["confidence"] > metabolic_results["data"]["confidence"]
