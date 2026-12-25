"""Integration tests for MP_plus v10 generation with audit."""

import pytest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import yaml

# #985: these component tests use temporary inputs and run without downloaded data.
pytestmark = pytest.mark.usefixtures("isolated_working_directory")


@pytest.fixture
def audited_demo(tmp_path, monkeypatch):
    """Keep the real auditor and disk workflow; isolate only agent/database construction."""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "src"))
    from scripts import generate_mp_plus_v10_with_audit as demo
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

    auditor = ResearchAuditor(db_path=tmp_path / "audit.duckdb", enable_provenance=False)
    monkeypatch.setattr(demo, "ResearchAuditor", lambda **kwargs: auditor)

    def execute_kg(**kwargs):
        assert kwargs["organism"] == "Methylorubrum extorquens AM1"
        return {"success": True, "data": {"recommended_supplements": [
            {"name": "Fixture cofactor", "rationale": "Fixture evidence", "concentration": "1 µM"},
        ]}}

    monkeypatch.setattr(demo, "KGReasoningAgent", lambda **kwargs: SimpleNamespace(execute=execute_kg))
    return demo, auditor


@pytest.mark.integration
def test_pipeline_a_recommendations_with_audit(audited_demo):
    """Run the real demonstration entry point and inspect its persisted audit trail (#1028)."""
    demo, auditor = audited_demo
    result = demo.generate_mp_plus_v10_recommendations()
    output = result["output_dir"]
    state = auditor.workflow_monitor.get_workflow_state(result["workflow_id"])
    assert state["workflow_id"] == result["workflow_id"]
    assert state["total_steps"] == 5
    assert state["config"]["pipeline"] == "mp_plus_v10_recommendations"
    recommendations = yaml.safe_load((output / "recommendations_v10_audited.yaml").read_text())
    ingredients = recommendations["recommended_supplements"]
    assert [item["ingredient"] for item in ingredients] == [
        "Fixture cofactor", "Cobalamin (B12)", "Nicotinic acid", "Pantothenic acid", "Riboflavin",
    ]
    assert [item["source"] for item in ingredients] == [
        "knowledge_graph", "literature", "literature", "analogy", "analogy",
    ]
    assert ingredients[0]["rationale"] == "Fixture evidence"
    assert ingredients[0]["concentration_range"] == "1 µM"
    assert recommendations["validation_status"] == "passed"
    assert ingredients == result["recommendations"]["data"]["ingredients"]
    decision = json.loads((output / "decision_log_v10_audited.json").read_text())
    assert decision["workflow_id"] == result["workflow_id"]
    assert decision["recommendations_count"] == len(ingredients)
    assert [step["step"] for step in decision["steps"]] == [1, 2, 3, 4, 5]
    assert all(step["status"] == "completed" for step in decision["steps"])
    audit_dir = output / "audits" / result["workflow_id"]
    files = sorted((audit_dir / "checkpoints").glob("*.json"))
    assert [path.name for path in files] == [f"checkpoint_{step:03d}.json" for step in range(1, 5)]
    assert decision["checkpoints"] == len(files)
    for step, path in enumerate(files, 1):
        checkpoint = json.loads(path.read_text())
        assert checkpoint["workflow_id"] == result["workflow_id"]
        assert checkpoint["step_number"] == step
        assert checkpoint["verdict"] == "PASS"
        restored = auditor.checkpoint_manager.load_checkpoint(checkpoint["checkpoint_id"], audit_dir)
        assert restored.step_number == step
    audit = json.loads((audit_dir / "audit_report.json").read_text())
    assert audit["pipeline_id"] == f"mp_plus_v10_recommendations_{result['workflow_id']}"
    assert audit["verdict"] == result["audit"]["verdict"] == "PASS"
    assert "PASS" in (audit_dir / "AUDIT_REPORT.md").read_text()


def test_pipeline_halts_at_a_real_failed_checkpoint_before_outputs(audited_demo, monkeypatch):
    """A failed checkpoint uses the real assessment and public error-handling path."""
    demo, auditor = audited_demo
    create_checkpoint = auditor.create_checkpoint

    def fail_second_checkpoint(**kwargs):
        return create_checkpoint(**kwargs, verdict="FAIL" if kwargs["step_number"] == 2 else "PASS")

    monkeypatch.setattr(auditor, "create_checkpoint", fail_second_checkpoint)
    assert demo.main() == 1
    output = Path("data/designs/MP_plus/MP_plus_v10_audited")
    files = sorted(output.glob("audits/*/checkpoints/*.json"))
    assert [path.name for path in files] == ["checkpoint_001.json", "checkpoint_002.json"]
    assert json.loads(files[1].read_text())["verdict"] == "FAIL"
    assert not (output / "recommendations_v10_audited.yaml").exists()
    assert not (output / "decision_log_v10_audited.json").exists()
    assert not list(output.glob("audits/*/audit_report.json"))


@pytest.mark.integration
def test_audit_checkpoint_creation():
    """Test that checkpoints are created correctly."""
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

        workflow_id = "test-workflow-123"
        auditor.workflow_monitor.register_workflow(
            workflow_id=workflow_id,
            config={"pipeline": "test", "steps": 2}
        )

        # Create checkpoint
        checkpoint = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=1,
            session_id="test-session-1"
        )

        assert checkpoint is not None
        assert checkpoint.workflow_id == workflow_id
        assert checkpoint.step_number == 1


@pytest.mark.integration
def test_checkpoint_save_and_load():
    """Test checkpoint persistence."""
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        audit_dir = Path(tmpdir) / "audits"
        audit_dir.mkdir()

        auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

        workflow_id = "test-workflow-123"
        auditor.workflow_monitor.register_workflow(
            workflow_id=workflow_id,
            config={"pipeline": "test", "steps": 1}
        )

        # Create and save a verdict that must not reset to the PASS default.
        checkpoint = auditor.create_checkpoint(
            workflow_id=workflow_id,
            step_number=1,
            session_id="test-session-1",
            verdict="WARNING",
        )

        saved_path = auditor.checkpoint_manager.save_checkpoint(checkpoint, audit_dir)

        # Verify checkpoint file exists
        assert saved_path == audit_dir / "checkpoints" / "checkpoint_001.json"
        assert saved_path.is_file()

        # Verify checkpoint can be loaded
        with open(saved_path) as f:
            loaded_checkpoint = json.load(f)

        assert loaded_checkpoint["workflow_id"] == workflow_id
        assert loaded_checkpoint["step_number"] == 1
        restored = auditor.checkpoint_manager.load_checkpoint(checkpoint.checkpoint_id, audit_dir)
        assert restored == checkpoint
        assert restored.verdict == "WARNING"
        assert restored.requires_human_review is True


@pytest.mark.integration
def test_checkpoint_assessment_pass():
    """Test checkpoint assessment with PASS verdict."""
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
    from microgrowagents.utils.audit_structures import AuditCheckpoint

    auditor = ResearchAuditor(enable_provenance=False)

    checkpoint = AuditCheckpoint(
        checkpoint_id="test-checkpoint-1",
        workflow_id="test-workflow",
        step_number=1,
        timestamp="2026-03-12T10:00:00Z",
        agent_type="TestAgent",
        session_id="test-session",
        audit_results={"verdict": "PASS", "message": "All good"},
        verdict="PASS",
    )

    proceed, reason = auditor.checkpoint_manager.assess_proceed(
        checkpoint,
        rules={"halt_on_fail": True}
    )

    assert proceed is True
    assert reason == "Checkpoint assessment passed"


@pytest.mark.integration
def test_checkpoint_assessment_fail_halts():
    """Test that FAIL verdict halts workflow."""
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
    from microgrowagents.utils.audit_structures import AuditCheckpoint

    auditor = ResearchAuditor(enable_provenance=False)

    checkpoint = AuditCheckpoint(
        checkpoint_id="test-checkpoint-1",
        workflow_id="test-workflow",
        step_number=1,
        timestamp="2026-03-12T10:00:00Z",
        agent_type="TestAgent",
        session_id="test-session",
        audit_results={"verdict": "FAIL", "message": "Critical error"},
        verdict="FAIL",
    )

    proceed, reason = auditor.checkpoint_manager.assess_proceed(
        checkpoint,
        rules={"halt_on_fail": True}
    )

    assert proceed is False
    assert reason == "Checkpoint failed at step 1"


@pytest.mark.integration
def test_audit_report_generation():
    """Test audit report generation."""
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

        # Create a simple audit result
        audit_result = {
            "overall_verdict": "PASS",
            "workflow_id": "test-pipeline-123",
            "workflow_type": "experimental_analysis",
            "message": "Test audit passed"
        }

        # Generate markdown report
        report_path = Path(tmpdir) / "AUDIT_REPORT.md"
        auditor.report_generator.generate_markdown_report(
            audit_result,
            report_path
        )

        assert report_path.exists()

        # Verify report contains key information
        with open(report_path) as f:
            content = f.read()

        assert "PASS" in content
        assert "test-pipeline-123" in content


@pytest.mark.integration
def test_workflow_monitor_registration():
    """Test workflow registration and tracking."""
    from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

    auditor = ResearchAuditor(enable_provenance=False)

    workflow_id = "test-workflow-789"
    config = {
        "pipeline": "mp_plus_generation",
        "steps": 5,
        "workflow_type": "design"
    }

    # Register workflow
    auditor.workflow_monitor.register_workflow(
        workflow_id=workflow_id,
        config=config
    )

    # Get workflow state
    state = auditor.workflow_monitor.get_workflow_state(workflow_id)

    assert state is not None
    assert state.get("workflow_id") == workflow_id or "workflow_id" not in state


@pytest.mark.integration
def test_merge_recommendations(monkeypatch):
    """Exercise the real merge helper and its complete source-order contract (#1028)."""
    monkeypatch.syspath_prepend(str(Path(__file__).parent.parent.parent))

    from scripts import generate_mp_plus_v10_with_audit as demo

    # Minimal input results for the unchanged demonstration helper.
    kg_result = {
        "success": True,
        "data": {
            "recommended_supplements": [
                {"name": "Biotin", "rationale": "KG requirement", "concentration": "0.1 µM"}
            ]
        }
    }

    lit_result = {
        "success": True,
        "data": {
            "discovered_factors": [
                {"name": "Thiamine", "evidence": "Literature", "concentration": "1 µM"}
            ]
        }
    }

    analogy_result = {
        "success": True,
        "data": {
            "transferred_factors": [
                {"name": "Cobalamin", "justification": "Analogy", "concentration": "0.01 µM"}
            ]
        }
    }

    assert demo.merge_recommendations(kg_result, lit_result, analogy_result) == [
        {"ingredient": "Biotin", "source": "knowledge_graph", "rationale": "KG requirement",
         "concentration_range": "0.1 µM"},
        {"ingredient": "Thiamine", "source": "literature", "rationale": "Literature",
         "concentration_range": "1 µM"},
        {"ingredient": "Cobalamin", "source": "analogy", "rationale": "Analogy",
         "concentration_range": "0.01 µM"},
    ]


def test_merge_preserves_defaults_and_duplicate_source_entries(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "src"))
    from scripts import generate_mp_plus_v10_with_audit as demo

    assert demo.merge_recommendations(
        {"success": True, "data": {"recommended_supplements": [{"name": "same"}, {"name": "same"}]}},
        {"success": True, "data": {"discovered_factors": [{}]}},
        {"success": True, "data": {"transferred_factors": [{}]}},
    ) == [
        {"ingredient": "same", "source": "knowledge_graph", "rationale": "KG-based requirement",
         "concentration_range": "TBD"},
        {"ingredient": "same", "source": "knowledge_graph", "rationale": "KG-based requirement",
         "concentration_range": "TBD"},
        {"ingredient": "Unknown", "source": "literature", "rationale": "Literature-supported",
         "concentration_range": "TBD"},
        {"ingredient": "Unknown", "source": "analogy", "rationale": "Analogy-based transfer",
         "concentration_range": "TBD"},
    ]


def test_merge_ignores_unsuccessful_results_and_accepts_empty_successes(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "src"))
    from scripts import generate_mp_plus_v10_with_audit as demo

    assert demo.merge_recommendations(
        {"success": False, "data": {"recommended_supplements": [{"name": "excluded"}]}},
        {"data": {"discovered_factors": [{"name": "also excluded"}]}},
        {"success": True},
    ) == []
