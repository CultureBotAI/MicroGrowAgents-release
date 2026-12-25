"""Regression tests for observable degraded-operation handling (#606)."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest
import requests

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent
from microgrowagents.chemistry.api_clients.pubchem_client import PubChemClient
from microgrowagents.database.schema import create_schema
from microgrowagents.failures import (
    DegradedOperationError,
    capture_degraded_operations,
    report_degraded_operation,
)
from microgrowagents.provenance.tracker import ProvenanceTracker
from microgrowagents.utils.analysis_output_validator import ExperimentalAnalysisValidator


def _real_tracker(tmp_path: Path) -> ProvenanceTracker:
    """A tracker against a real, schema-initialized temp DuckDB — needed to test what
    actually lands in persisted provenance, not just what a stub records (#623)."""
    db_path = tmp_path / "provenance.duckdb"
    connection = duckdb.connect(str(db_path))
    create_schema(connection)
    connection.close()
    return ProvenanceTracker(
        db_path=db_path, manifest_dir=tmp_path / "manifests", enable_file_based=False
    )


def _persisted_result_summary(tracker: ProvenanceTracker) -> dict:
    """The lone persisted session row's result_summary — each test here uses its own
    fresh temp DB with exactly one session."""
    connection = duckdb.connect(str(tracker.db_path), read_only=True)
    try:
        rows = connection.execute("SELECT result_summary FROM provenance_sessions").fetchall()
    finally:
        connection.close()
    assert len(rows) == 1, f"expected exactly one persisted session, found {len(rows)}"
    return json.loads(rows[0][0])


class _WidePayloadAgent(BaseAgent):
    """A result with >=10 ordinary keys, so the summary's 10-key cap is exercised for real."""

    def run(self, query: str, **kwargs) -> dict:
        try:
            raise ValueError("wide result degraded")
        except ValueError as error:
            report_degraded_operation("probe.wide", error)
        return {f"metric_{i}": i for i in range(12)} | {"success": True}


class _DegradedProbeAgent(BaseAgent):
    def run(self, query: str, **kwargs) -> dict:
        try:
            raise ValueError("upstream response was malformed")
        except ValueError as error:
            report_degraded_operation("probe.lookup", error, source="test-service")
            return {"success": True, "items": []}


def test_agent_result_distinguishes_degradation_from_no_result(monkeypatch):
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    result = _DegradedProbeAgent().execute("probe")

    assert result["success"] is True
    assert result["items"] == []
    assert result["_degraded_operations"] == [
        {
            "operation": "probe.lookup",
            "status": "failed",
            "exception_type": "ValueError",
            "message": "upstream response was malformed",
            "context": {"source": "test-service"},
        }
    ]


def test_nested_agent_degradations_reach_the_parent_once(monkeypatch):
    """#976: a child result must not be the only place its failure is visible."""
    monkeypatch.setenv("MGA_PROVENANCE", "off")

    class ParentAgent(BaseAgent):
        def run(self, query, **kwargs):
            child = _DegradedProbeAgent().execute(query)
            return {"success": True, "child": child}

    with capture_degraded_operations() as outer:
        result = ParentAgent().execute("probe")
    assert result["_degraded_operations"] == result["child"]["_degraded_operations"]
    assert len(result["_degraded_operations"]) == 1
    assert [failure.operation for failure in outer] == ["probe.lookup"]


def test_strict_failure_mode_raises_with_original_cause(monkeypatch):
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")

    with pytest.raises(DegradedOperationError) as caught:
        _DegradedProbeAgent().execute("probe")

    assert caught.value.operation == "probe.lookup"
    assert isinstance(caught.value.__cause__, ValueError)


def test_real_api_client_fallback_is_captured_without_network(monkeypatch):
    class FailedSession:
        def get(self, *args, **kwargs):
            raise requests.Timeout("transport adapter failed")

    client = object.__new__(PubChemClient)
    client.session = FailedSession()
    client.last_request_time = 0.0
    monkeypatch.setattr(client, "_rate_limit", lambda: None)

    with capture_degraded_operations() as failures:
        result = client.name_to_cid("glucose")

    assert result is None
    assert [failure.operation for failure in failures] == ["pubchem.name_to_cid"]


def test_real_api_client_obeys_strict_failure_mode(monkeypatch):
    class FailedSession:
        def get(self, *args, **kwargs):
            raise requests.Timeout("transport adapter failed")

    client = object.__new__(PubChemClient)
    client.session = FailedSession()
    client.last_request_time = 0.0
    monkeypatch.setattr(client, "_rate_limit", lambda: None)
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")

    with pytest.raises(DegradedOperationError) as caught:
        client.name_to_cid("glucose")

    assert isinstance(caught.value.__cause__, requests.Timeout)


def test_provenance_receives_degradation_before_session_is_persisted(monkeypatch):
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    agent = _DegradedProbeAgent()

    class Tracker:
        persisted_result = None

        def start_session(self, **kwargs):
            return "session"

        def end_session(self, success, result=None, error=None):
            self.persisted_result = result

    tracker = Tracker()
    agent.enable_provenance = True
    agent._tracker = tracker

    result = agent.execute("probe")

    assert tracker.persisted_result == result
    assert tracker.persisted_result["_degraded_operations"][0]["status"] == "failed"


def test_persisted_summary_keeps_degradation_after_payload_limit(monkeypatch, tmp_path):
    """Reserved operational metadata must not be truncated away with ordinary payload (#623).

    _summarize_result() capped storage at the first ten dict keys with no notion of a
    reserved key — a degradation record landing after the 10th ordinary key silently never
    reached the persisted `result_summary`, making a failed fallback indistinguishable from
    a genuine result once it was written.
    """
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    tracker = _real_tracker(tmp_path)
    agent = _WidePayloadAgent()
    agent.enable_provenance = True
    agent._tracker = tracker

    result = agent.execute("probe")

    persisted = _persisted_result_summary(tracker)
    assert "_degraded_operations" in persisted
    operations = [item["operation"] for item in persisted["_degraded_operations"]]
    assert "probe.wide" in operations
    assert result["_degraded_operations"] == persisted["_degraded_operations"]
    # The ordinary-payload cap still applies -- only to ordinary keys, not the reserved one.
    ordinary_keys = [k for k in persisted if k != "_degraded_operations"]
    assert len(ordinary_keys) <= 10


def test_manifest_write_failure_is_reflected_in_the_returned_result(monkeypatch, tmp_path):
    """A manifest-write failure during end_session() must reach the caller's result (#623).

    attach_degradations() ran BEFORE end_session() was called, so a NEW degradation that
    end_session() itself reports (e.g. a manifest-write failure) was invisible in the
    already-built `result` dict returned to the original caller — even though it was
    correctly logged and appended to the active degraded-operations list internally.
    """
    monkeypatch.delenv("MGA_STRICT_FAILURES", raising=False)
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    tracker = _real_tracker(tmp_path)
    # Force the manifest write to fail: point manifest_dir at a path that collides with an
    # existing FILE, so `manifest_dir / f"{session_id}.json"` cannot be opened for writing.
    blocker = tmp_path / "manifest_dir_is_actually_a_file"
    blocker.write_text("not a directory")
    tracker.manifest_dir = blocker

    class _SuccessfulAgent(BaseAgent):
        def run(self, query: str, **kwargs) -> dict:
            return {"success": True}

    agent = _SuccessfulAgent()
    agent.enable_provenance = True
    agent._tracker = tracker

    result = agent.execute("probe")

    assert result["success"] is True
    degraded = result.get("_degraded_operations") or []
    operations = [item["operation"] for item in degraded]
    assert "provenance.write_manifest" in operations, (
        f"the manifest-write failure must be visible in the returned result, got {operations}"
    )

    # The DB row (written BEFORE the manifest-write step) still exists and was not
    # corrupted or double-written by any finalize-again attempt.
    connection = duckdb.connect(str(tracker.db_path), read_only=True)
    try:
        rows = connection.execute(
            "SELECT success FROM provenance_sessions"
        ).fetchall()
    finally:
        connection.close()
    assert len(rows) == 1


def test_end_session_is_not_retried_when_it_raises_under_strict_mode(monkeypatch, tmp_path):
    """A persistence failure inside end_session() must not trigger a second end_session()
    call on the same session (#623).

    Under MGA_STRICT_FAILURES, report_degraded_operation() raises instead of quietly
    recording, so a manifest-write failure now raises OUT of end_session() itself. Calling
    end_session(success=False, ...) again on the same still-active session would attempt a
    second INSERT of the same session_id — a duplicate-key error that would mask the real
    failure behind a confusing, unrelated one.
    """
    monkeypatch.setenv("MGA_PROVENANCE", "off")
    tracker = _real_tracker(tmp_path)

    boom = ValueError("manifest write exploded")

    def _raise_under_strict(self, session):
        # Same shape as the real _write_manifest's except branch, isolated from this test
        # venv's unrelated _capture_environment gap (missing pkg_resources) so this test
        # exercises exactly the finalize-once property, nothing else.
        report_degraded_operation(
            "provenance.write_manifest", boom, session_id=session["session_id"]
        )

    monkeypatch.setattr(ProvenanceTracker, "_write_manifest", _raise_under_strict)
    # This test venv is missing pkg_resources, an unrelated gap this test must not depend
    # on: under strict mode _capture_environment() would raise first and never reach the
    # monkeypatched _write_manifest above.
    monkeypatch.setattr(
        ProvenanceTracker,
        "_capture_environment",
        lambda self: {
            "python_version": "test", "platform": "test", "hostname": "test",
            "dependencies": {},
        },
    )
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")

    class _SuccessfulAgent(BaseAgent):
        def run(self, query: str, **kwargs) -> dict:
            return {"success": True}

    agent = _SuccessfulAgent()
    agent.enable_provenance = True
    agent._tracker = tracker

    with pytest.raises(DegradedOperationError) as caught:
        agent.execute("probe")

    # The ORIGINAL manifest-write failure, not a duplicate-key error from a retried
    # end_session() call.
    assert caught.value.operation == "provenance.write_manifest"
    assert caught.value.__cause__ is boom

    connection = duckdb.connect(str(tracker.db_path), read_only=True)
    try:
        rows = connection.execute("SELECT success FROM provenance_sessions").fetchall()
    finally:
        connection.close()
    # end_session(success=True, ...) reached _persist_session_to_db before the manifest
    # write failed, so exactly one row exists -- and it must NOT have been overwritten by
    # a retried end_session(success=False, ...) call.
    assert len(rows) == 1
    assert rows[0][0] is True
    assert rows[0][0] is True


def test_destructor_tolerates_partial_initialization():
    agent = object.__new__(AnalogyReasoningAgent)
    agent.__del__()


def test_malformed_table_is_a_validation_failure_not_an_empty_success(
    monkeypatch, tmp_path: Path
):
    table = tmp_path / "broken.tsv"
    table.write_text("not\ta\tvalid\ttable\n")
    validator = ExperimentalAnalysisValidator()

    def fail_read(*args, **kwargs):
        raise pd.errors.ParserError("broken row")

    monkeypatch.setattr(pd, "read_csv", fail_read)
    result = validator._validate_file(table, "TSV", expected=True)

    assert result.validation_passed is False
    assert result.n_rows is None
    assert result.n_columns is None
    assert "broken row" in result.validation_message
