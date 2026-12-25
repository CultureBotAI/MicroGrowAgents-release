"""Tests for BaseAgent audit support."""

import pytest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from microgrowagents.agents.base_agent import BaseAgent


class AuditTestAgent(BaseAgent):
    """Test agent with audit support."""

    def run(self, query: str, **kwargs):
        return {
            "success": True,
            "query": query,
            "data": {"test": "result"},
        }


def test_agent_audit_disabled_by_default():
    """Test that audit is disabled by default."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        agent = AuditTestAgent(db_path=db_path, enable_provenance=False, enable_audit=False)

        assert agent.enable_audit is False
        assert agent._auditor is None


def test_agent_audit_enabled():
    """Test that audit can be enabled."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        agent = AuditTestAgent(db_path=db_path, enable_provenance=False, enable_audit=True)

        assert agent.enable_audit is True


def test_agent_auditor_lazy_initialization():
    """Test that auditor is lazy-initialized when needed."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        agent = AuditTestAgent(db_path=db_path, enable_provenance=False, enable_audit=True)

        assert agent._auditor is None

        # Access auditor property
        with patch("microgrowagents.agents.analysis.research_auditor.ResearchAuditor"):
            _ = agent.auditor
            assert agent._auditor is not None


def test_agent_execute_without_audit():
    """Test agent execution without audit."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        agent = AuditTestAgent(db_path=db_path, enable_provenance=False, enable_audit=False)

        result = agent.execute(query="Test query")

        assert result["success"] is True
        assert "_audit" not in result


def test_agent_execute_with_audit_no_provenance():
    """Test agent execution with audit but no provenance."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        agent = AuditTestAgent(db_path=db_path, enable_provenance=False, enable_audit=True)

        # Mock the auditor
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "PASS",
            "message": "Audit passed",
        }
        agent._auditor = mock_auditor

        result = agent.execute(query="Test query", _expected_outputs=["output.txt"])

        assert result["success"] is True
        assert "_audit" in result
        assert result["_audit"]["verdict"] == "PASS"


def test_agent_audit_called_with_session_id(monkeypatch):
    """Test that audit is called with session ID when provenance enabled."""
    # The suite runs with MGA_PROVENANCE=off (#74 conftest guard); this test
    # deliberately opts back IN against a tmp db + mocked tracker.
    monkeypatch.delenv("MGA_PROVENANCE", raising=False)
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"

        # Mock provenance tracker
        mock_tracker = MagicMock()
        mock_tracker.start_session.return_value = "test-session-123"

        agent = AuditTestAgent(db_path=db_path, enable_provenance=True, enable_audit=True)
        agent._tracker = mock_tracker

        # Mock the auditor
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "PASS",
            "message": "Audit passed",
        }
        agent._auditor = mock_auditor

        agent.execute(query="Test query", _expected_outputs=["output.txt"])

        # Verify auditor was called
        mock_auditor.run.assert_called_once()
        call_kwargs = mock_auditor.run.call_args[1]
        assert call_kwargs["scope"] == "agent"
        assert call_kwargs["session_id"] == "test-session-123"
        assert call_kwargs["expected_outputs"] == ["output.txt"]


def test_agent_audit_on_exception():
    """Test that audit is NOT called when execution fails."""

    class FailingAgent(BaseAgent):
        def run(self, query: str, **kwargs):
            raise ValueError("Intentional failure")

    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"

        # Mock provenance tracker
        mock_tracker = MagicMock()
        mock_tracker.start_session.return_value = "test-session-123"

        agent = FailingAgent(db_path=db_path, enable_provenance=True, enable_audit=True)
        agent._tracker = mock_tracker

        # Mock the auditor
        mock_auditor = MagicMock()
        agent._auditor = mock_auditor

        # Execute should raise the exception
        with pytest.raises(ValueError, match="Intentional failure"):
            agent.execute(query="Test query")

        # Auditor should NOT be called (execution failed before audit)
        mock_auditor.run.assert_not_called()


def test_agent_audit_verdict_preserved():
    """Test that audit verdict is preserved in result."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        agent = AuditTestAgent(db_path=db_path, enable_provenance=False, enable_audit=True)

        # Mock the auditor with specific verdict
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "WARNING",
            "message": "Missing optional outputs",
            "details": {"missing_files": ["optional.txt"]},
        }
        agent._auditor = mock_auditor

        result = agent.execute(query="Test query")

        assert result["_audit"]["verdict"] == "WARNING"
        assert result["_audit"]["message"] == "Missing optional outputs"
        assert "details" in result["_audit"]


def test_agent_without_expected_outputs():
    """Test agent execution with audit but no expected outputs specified."""
    with TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"

        # Mock provenance tracker
        mock_tracker = MagicMock()
        mock_tracker.start_session.return_value = "test-session-123"

        agent = AuditTestAgent(db_path=db_path, enable_provenance=True, enable_audit=True)
        agent._tracker = mock_tracker

        # Mock the auditor
        mock_auditor = MagicMock()
        mock_auditor.run.return_value = {
            "verdict": "PASS",
            "message": "Audit passed",
        }
        agent._auditor = mock_auditor

        agent.execute(query="Test query")  # No _expected_outputs

        # Verify auditor was called with empty list
        call_kwargs = mock_auditor.run.call_args[1]
        assert call_kwargs["expected_outputs"] == []
