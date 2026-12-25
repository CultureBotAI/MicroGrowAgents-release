"""
Tests for ReconcileAgent.

Test core reconciliation functionality.
Known regression (#1065): lazy-loading tests must work without installed BLAST.
"""

import pandas as pd
import pytest
from pathlib import Path

from microgrowagents.agents.reconcile_agent import ReconcileAgent


# These tests use placeholders or injected agents; default caches stay temporary.
pytestmark = pytest.mark.usefixtures(
    "isolated_working_directory", "reconcile_subagent_constructors",
)

@pytest.fixture
def test_experimental_data(tmp_path):
    """Create test experimental data."""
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


def test_reconcile_agent_initialization():
    """Test ReconcileAgent initialization."""
    agent = ReconcileAgent()

    assert agent is not None
    assert agent.experimental_data is None
    # Lazy initialization - agents should be None initially
    assert agent._genome_agent is None
    assert agent._fba_agent is None


def test_reconcile_agent_lazy_subagent_loading(reconcile_subagent_constructors):
    """Test lazy loading of sub-agents."""
    agent = ReconcileAgent()

    for attribute, constructor in reconcile_subagent_constructors.items():
        assert getattr(agent, attribute) is None
        constructor.assert_not_called()

    # Access genome_agent property - should trigger initialization
    genome = agent.genome_agent
    assert genome is not None
    assert agent._genome_agent is not None

    # All other agents should also be initialized
    assert agent._fba_agent is not None
    assert agent._gapmind_agent is not None

    for attribute, constructor in reconcile_subagent_constructors.items():
        constructor.assert_called_once_with(agent.db_path)
        assert getattr(agent, attribute) is constructor.return_value

    assert agent.genome_agent is genome
    for constructor in reconcile_subagent_constructors.values():
        constructor.assert_called_once_with(agent.db_path)


def test_load_experimental_data(test_experimental_data):
    """Test loading experimental data."""
    agent = ReconcileAgent()

    df = agent._load_experimental_data(str(test_experimental_data))

    assert len(df) == 3
    assert "Condition_ID" in df.columns
    assert df["Condition_ID"].iloc[0] == "MPOB_001"
    assert agent.experimental_data is not None


def test_load_experimental_data_caching(test_experimental_data):
    """Test experimental data is cached."""
    agent = ReconcileAgent()

    df1 = agent._load_experimental_data(str(test_experimental_data))
    df2 = agent._load_experimental_data(str(test_experimental_data))

    # Should return same cached instance
    assert df1 is df2


def test_extract_media_composition(test_experimental_data):
    """Test media composition extraction."""
    agent = ReconcileAgent()
    df = agent._load_experimental_data(str(test_experimental_data))

    row = df.iloc[0]
    composition = agent._extract_media_composition(row)

    assert "Total_Phosphate" in composition
    assert "(NH4)2SO4" in composition
    assert composition["Total_Phosphate"] == 40.0
    assert composition["Methanol"] == 132.0


def test_run_unknown_query():
    """Test run with unknown query type."""
    agent = ReconcileAgent()

    result = agent.run(query="unknown query type")

    assert result["success"] is False
    assert "Unknown reconciliation type" in result["error"]


def test_run_condition_level_routing(test_experimental_data):
    """Test query routing for condition-level reconciliation."""
    agent = ReconcileAgent()

    result = agent.run(
        query="condition level reconciliation",
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "discrepancies" in result
    assert "agreement_scores" in result


def test_run_comprehensive_routing(test_experimental_data):
    """Test query routing for comprehensive reconciliation."""
    agent = ReconcileAgent()

    result = agent.run(
        query="comprehensive reconciliation",
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "condition_analysis" in result
    assert "organism_analysis" in result
    assert "reliability_scores" in result


def test_reconcile_conditions(test_experimental_data):
    """Test condition-level reconciliation."""
    agent = ReconcileAgent()
    output_dir = test_experimental_data.parent / "output"

    result = agent._reconcile_conditions(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(output_dir)
    )

    assert result["success"] is True
    assert "discrepancies" in result
    assert "agreement_scores" in result
    assert "FBA" in result["agreement_scores"]
    assert "Genome" in result["agreement_scores"]
    assert "GapMind" in result["agreement_scores"]


def test_reconcile_conditions_creates_output_files(test_experimental_data):
    """Test condition reconciliation creates output files."""
    agent = ReconcileAgent()
    output_dir = test_experimental_data.parent / "output"

    result = agent._reconcile_conditions(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        source_data_id="test_data",
        output_dir=str(output_dir)
    )

    assert result["success"] is True
    assert "output_files" in result

    # Check output file exists
    disc_file = Path(result["output_files"]["condition_discrepancies"])
    if result["discrepancy_count"] > 0:
        assert disc_file.exists()


def test_reconcile_ingredient_effects(test_experimental_data):
    """Test ingredient effects reconciliation."""
    agent = ReconcileAgent()

    result = agent._reconcile_ingredient_effects(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        ingredient="Methanol_mM_first",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "ingredient" in result
    assert "dose_response" in result


def test_reconcile_ingredient_effects_invalid_ingredient(test_experimental_data):
    """Test ingredient effects with invalid ingredient."""
    agent = ReconcileAgent()

    result = agent._reconcile_ingredient_effects(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        ingredient="NonexistentIngredient",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is False
    assert "not found" in result["error"]


def test_reconcile_organism_requirements(test_experimental_data):
    """Test organism requirements reconciliation."""
    agent = ReconcileAgent()

    result = agent._reconcile_organism_requirements(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "organism" in result
    assert result["organism"] == "SAMN31331780"
    assert "confirmed_auxotrophies" in result
    assert "refuted_auxotrophies" in result


def test_comprehensive_reconciliation(test_experimental_data):
    """Test comprehensive reconciliation."""
    agent = ReconcileAgent()

    result = agent._comprehensive_reconciliation(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "condition_analysis" in result
    assert "organism_analysis" in result
    assert "reliability_scores" in result

    # Check reliability scores structure
    reliability = result["reliability_scores"]
    for source in ["FBA", "Genome", "GapMind"]:
        assert source in reliability
        assert "agreement_rate" in reliability[source]
        assert "confidence_score" in reliability[source]
        assert "reliability" in reliability[source]


def test_classify_reliability():
    """Test reliability classification."""
    agent = ReconcileAgent()

    assert agent._classify_reliability(0.85) == "High"
    assert agent._classify_reliability(0.65) == "Medium"
    assert agent._classify_reliability(0.45) == "Low"


def test_fba_prediction_placeholder():
    """Test FBA prediction placeholder logic."""
    agent = ReconcileAgent()

    # Should predict growth with carbon source
    pred1 = agent._get_fba_prediction("SAMN31331780", {"Methanol": 50})
    assert pred1 is True

    pred2 = agent._get_fba_prediction("SAMN31331780", {"Succinate": 50})
    assert pred2 is True

    # Should predict no growth without carbon
    pred3 = agent._get_fba_prediction("SAMN31331780", {})
    assert pred3 is False


def test_genome_prediction_placeholder():
    """Test genome prediction placeholder logic."""
    agent = ReconcileAgent()

    # Currently assumes prototroph - always predicts growth
    pred = agent._get_genome_prediction("SAMN31331780", {})
    assert pred is True


def test_gapmind_prediction_placeholder():
    """Test GapMind prediction placeholder logic."""
    agent = ReconcileAgent()

    # Currently assumes complete pathways - always predicts growth
    pred = agent._get_gapmind_prediction("SAMN31331780", {})
    assert pred is True


def test_reconcile_conditions_agreement_scores(test_experimental_data):
    """Test agreement score calculation in condition reconciliation."""
    agent = ReconcileAgent()

    result = agent._reconcile_conditions(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True

    # Check agreement scores structure
    for source in ["FBA", "Genome", "GapMind"]:
        scores = result["agreement_scores"][source]
        assert "agreement_rate" in scores
        assert "precision" in scores
        assert "recall" in scores
        assert "f1_score" in scores
        assert 0.0 <= scores["agreement_rate"] <= 1.0


def test_reconcile_conditions_discrepancy_count(test_experimental_data):
    """Test discrepancy counting in condition reconciliation."""
    agent = ReconcileAgent()

    result = agent._reconcile_conditions(
        experimental_data_path=str(test_experimental_data),
        organism="SAMN31331780",
        output_dir=str(test_experimental_data.parent / "output")
    )

    assert result["success"] is True
    assert "discrepancy_count" in result
    assert result["discrepancy_count"] >= 0
    assert result["discrepancy_count"] == len(result["discrepancies"])
