"""ResearchAuditor Agent - Continuous workflow monitoring and multi-scale audit system.

Provides real-time workflow monitoring, incremental feedback, and multi-scale auditing
from tool outputs to complete pipelines.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.provenance.auditor import ProvenanceAuditor
from microgrowagents.utils.audit_report_generator import ReportGenerator
from microgrowagents.utils.audit_structures import (
    AuditCheckpoint,
    FileAuditResult,
    WorkflowAuditResult,
)
from microgrowagents.utils.checkpoint_manager import CheckpointManager
from microgrowagents.utils.checksums import verify_checksums
from microgrowagents.utils.data_auditor import DataAuditor
from microgrowagents.utils.file_auditor import FileAuditor
from microgrowagents.utils.workflow_monitor import WorkflowMonitor

#: Ordered so "worse" always wins when folding checkpoint verdicts into an
#: overall one (#663). SKIPPED is intentionally as mild as PASS -- a step
#: correctly recognizing it has nothing to do is not a problem.
_VERDICT_SEVERITY = {"PASS": 0, "SKIPPED": 0, "WARNING": 1, "FAIL": 2}


def _fold_checkpoint_verdicts(base_verdict: str, checkpoints: List[Dict[str, Any]]) -> str:
    """Combine a checksum-based verdict with per-step checkpoint verdicts (#663).

    `_audit_pipeline`'s overall verdict used to come from input-checksum
    validity alone, so a checksum-valid pipeline containing a FAILed
    checkpoint still reported overall PASS -- the per-step audit trail #660
    fixed was invisible at the one level anyone actually checks (the printed
    verdict, the exit code). Returns whichever of base_verdict and every
    checkpoint's verdict is worst by `_VERDICT_SEVERITY`.
    """
    worst = base_verdict
    worst_rank = _VERDICT_SEVERITY.get(base_verdict, 0)
    for cp in checkpoints:
        v = cp.get("verdict", "PASS")
        rank = _VERDICT_SEVERITY.get(v, 0)
        if rank > worst_rank:
            worst, worst_rank = v, rank
    return worst


class ResearchAuditor(BaseAgent):
    """Real-time workflow monitoring and multi-scale audit system.

    Provides:
    - Continuous workflow monitoring with incremental feedback
    - Multi-scale auditing (tool, agent, workflow, pipeline)
    - Checkpoint-based pause/assess/apply pattern
    - File, data, and provenance audits
    - Scientific transparency and reproducibility tracking

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     db_path = Path(tmpdir) / "test.duckdb"
        ...     auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)
        ...     # Tool-level audit
        ...     output_path = Path(tmpdir) / "output.tsv"
        ...     output_path.write_text("col1\\tcol2\\n1\\t2\\n")
        ...     result = auditor.run(
        ...         query="Audit tool output",
        ...         scope="tool",
        ...         tool_name="test_tool",
        ...         output_path=output_path,
        ...         expected_columns=["col1", "col2"]
        ...     )
        ...     result["verdict"]
        'PASS'
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        enable_provenance: bool = True,
        audit_config: Optional[Dict[str, Any]] = None,
    ):
        """Initialize ResearchAuditor.

        Args:
            db_path: Path to DuckDB database
            enable_provenance: Enable automatic provenance tracking
            audit_config: Custom audit configuration
        """
        super().__init__(db_path=db_path, enable_provenance=enable_provenance)

        # Initialize components
        self.workflow_monitor = WorkflowMonitor(self)
        self.file_auditor = FileAuditor()
        self.data_auditor = DataAuditor()
        self.provenance_auditor = ProvenanceAuditor(self.db_path)
        self.checkpoint_manager = CheckpointManager()
        self.report_generator = ReportGenerator()

        # Audit configuration
        self.audit_config = audit_config or self._default_config()

    def _default_config(self) -> Dict[str, Any]:
        """Default audit configuration."""
        return {
            "halt_on_warning": False,
            "halt_on_fail": True,
            "require_checksums": True,
            "require_human_approval": False,
            "min_consistency_score": 0.8,
        }

    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """Execute audit based on query and scope.

        Args:
            query: Audit query/description
            scope: Audit scope (tool|agent|workflow|pipeline)
            **kwargs: Scope-specific parameters

        Returns:
            Dictionary with audit results

        Examples:
            >>> from tempfile import TemporaryDirectory
            >>> with TemporaryDirectory() as tmpdir:
            ...     db_path = Path(tmpdir) / "test.duckdb"
            ...     auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)
            ...     result = auditor.run(query="Test", scope="tool", tool_name="test", output_path=Path(tmpdir) / "fake.tsv")
            ...     result["verdict"]
            'FAIL'
        """
        scope = kwargs.get("scope", "workflow")

        if scope == "tool":
            return self._audit_tool_output(**kwargs)
        elif scope == "agent":
            return self._audit_agent_execution(**kwargs)
        elif scope == "workflow":
            return self._audit_workflow(**kwargs)
        elif scope == "pipeline":
            return self._audit_pipeline(**kwargs)
        else:
            return {
                "verdict": "FAIL",
                "message": f"Unknown audit scope: {scope}",
            }

    def _audit_tool_output(
        self,
        tool_name: str,
        output_path: Path,
        expected_schema: Optional[str] = None,
        expected_columns: Optional[List[str]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Audit single tool/skill output.

        Args:
            tool_name: Name of tool being audited
            output_path: Path to tool output file
            expected_schema: Optional LinkML schema name
            expected_columns: Optional expected column names
            **kwargs: Additional parameters

        Returns:
            Audit result dictionary
        """
        output_path = Path(output_path)

        # Check file exists
        if not output_path.exists():
            return {
                "verdict": "FAIL",
                "message": f"Tool output not found: {output_path}",
                "tool_name": tool_name,
            }

        # Validate schema if columns provided
        file_audit = None
        if expected_columns:
            schema_valid = self.data_auditor.validate_data_schema(
                output_path, expected_columns
            )

            file_audit = FileAuditResult(
                files_expected=[str(output_path)],
                files_found=[str(output_path)] if output_path.exists() else [],
                files_missing=[],
                files_unexpected=[],
                validation_status="PASS" if schema_valid else "FAIL",
            )

            if not schema_valid:
                return {
                    "verdict": "FAIL",
                    "message": f"Schema validation failed for {output_path}",
                    "tool_name": tool_name,
                    "file_audit": file_audit,
                }

        return {
            "verdict": "PASS",
            "message": f"Tool output validation passed: {tool_name}",
            "tool_name": tool_name,
            "file_audit": file_audit,
        }

    def _audit_agent_execution(
        self,
        session_id: Optional[str] = None,
        expected_outputs: Optional[List[str]] = None,
        output_dir: Optional[Path] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Audit single agent execution.

        Args:
            session_id: Agent session ID
            expected_outputs: List of expected output files
            output_dir: Output directory to check
            **kwargs: Additional parameters

        Returns:
            Audit result dictionary
        """
        if not session_id:
            return {
                "verdict": "FAIL",
                "message": "Session ID required for agent audit",
            }

        # Check expected outputs if provided
        file_audit = None
        if expected_outputs and output_dir:
            output_dir = Path(output_dir)
            actual_files = [f.name for f in output_dir.glob("*") if f.is_file()]

            file_audit = self.file_auditor.compare_file_structure(
                expected_outputs, actual_files
            )

            if file_audit.validation_status == "FAIL":
                return {
                    "verdict": "FAIL",
                    "message": "Agent output files missing",
                    "session_id": session_id,
                    "file_audit": file_audit,
                }

        return {
            "verdict": "PASS",
            "message": "Agent execution validation passed",
            "session_id": session_id,
            "file_audit": file_audit,
        }

    def _audit_workflow(
        self,
        workflow_id: str,
        root_session_id: str,
        **kwargs,
    ) -> Dict[str, Any]:
        """Audit multi-agent workflow.

        Args:
            workflow_id: Workflow identifier
            root_session_id: Root session ID
            **kwargs: Additional parameters

        Returns:
            Audit result dictionary
        """
        # Get workflow state if monitored
        workflow_state = self.workflow_monitor.get_workflow_state(workflow_id)

        # Analyze provenance hierarchy
        hierarchy_result = self.provenance_auditor.audit_workflow_hierarchy(
            root_session_id
        )

        # Determine overall verdict
        overall_verdict = "PASS"
        checkpoints: list = []

        if "error" in workflow_state:
            overall_verdict = "WARNING"

        return {
            "workflow_id": workflow_id,
            "root_session_id": root_session_id,
            "overall_verdict": overall_verdict,
            "checkpoints": checkpoints,
            "workflow_state": workflow_state,
            "hierarchy": hierarchy_result,
        }

    def _audit_pipeline(
        self,
        pipeline_id: str,
        input_checksums: Dict[str, Any],
        input_dir: Path,
        checkpoints: Optional[List[AuditCheckpoint]] = None,
        workflow_type: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Audit end-to-end pipeline.

        Args:
            pipeline_id: Pipeline identifier
            input_checksums: Expected input file checksums
            input_dir: Input data directory
            checkpoints: Optional per-step checkpoints collected by the caller
                (#660). `generate_markdown_report` already renders a
                "Checkpoints" section from this field; the pipeline scope
                previously never populated it, so a wrapper script's report
                showed input-checksum validity only, with no visibility into
                which steps actually ran, skipped, or failed.
            workflow_type: Optional WorkflowType enum value (#661). Unlike
                `workflow_id`/`overall_verdict`, there is no safe value to
                alias this from -- it is range-constrained in the LinkML
                schema, so a guessed value risks repeating #664's mistake
                (writing an out-of-enum value). Omitted from the result
                entirely when not supplied, so the report shows an honest
                "N/A" rather than a wrong guess. NOTE: the schema also marks
                this field `required: true`, so omission doesn't make the
                result fully schema-valid either -- it only avoids the
                definitely-wrong value. Nothing currently runs LinkML
                validation against this result dict; see #670.
            **kwargs: Additional parameters

        Returns:
            Audit result dictionary
        """
        input_dir = Path(input_dir)

        # Verify input checksums
        verification = verify_checksums(input_dir, input_checksums)

        checksum_verdict = "PASS" if verification["valid"] else "FAIL"

        file_audit = FileAuditResult(
            files_expected=list(input_checksums.keys()),
            files_found=verification["verified_files"],
            files_missing=[],
            files_unexpected=[],
            validation_status=checksum_verdict,
        )

        checkpoint_dicts = [
            {
                "checkpoint_id": cp.checkpoint_id,
                "workflow_id": cp.workflow_id,
                "step_number": cp.step_number,
                "agent_type": cp.agent_type,
                "session_id": cp.session_id,
                "verdict": cp.verdict,
                "timestamp": cp.timestamp,
            }
            for cp in (checkpoints or [])
        ]

        # #663: fold checkpoint outcomes in -- checksum validity alone can't
        # detect a step that ran and failed.
        verdict = _fold_checkpoint_verdicts(checksum_verdict, checkpoint_dicts)

        result = {
            "verdict": verdict,
            "message": f"Pipeline input validation: {checksum_verdict}",
            "pipeline_id": pipeline_id,
            "file_audit": file_audit,
            "verification": verification,
            "checkpoints": checkpoint_dicts,
            # #661: generate_markdown_report renders these directly off the
            # result dict (workflow_id/overall_verdict), matching the LinkML
            # WorkflowAuditResult schema's required fields. Both are safe to
            # populate unconditionally: workflow_id is an unconstrained
            # string (pipeline_id already is one) and overall_verdict reuses
            # the same already-schema-valid AuditVerdict value as "verdict".
            "workflow_id": pipeline_id,
            "overall_verdict": verdict,
        }
        if workflow_type is not None:
            result["workflow_type"] = workflow_type
        return result

    def create_checkpoint(
        self,
        workflow_id: str,
        step_number: int,
        session_id: str,
        **kwargs,
    ) -> AuditCheckpoint:
        """Create audit checkpoint at workflow step.

        Args:
            workflow_id: Workflow identifier
            step_number: Current step number
            session_id: Session ID for this step
            **kwargs: Additional audit parameters

        Returns:
            AuditCheckpoint instance
        """
        # Run audits for this step
        audit_results = {
            "session_id": session_id,
            "agent_type": kwargs.get("agent_type", "Unknown"),
            # #660: a caller reports what actually happened via `verdict`; a step
            # that never overrides it (steps that raise/halt on real failure
            # before reaching this call) keeps the "PASS" default.
            "verdict": kwargs.get("verdict", "PASS"),
        }

        # Create checkpoint
        checkpoint = self.checkpoint_manager.create_checkpoint(
            workflow_id=workflow_id,
            step_number=step_number,
            audit_results=audit_results,
        )

        return checkpoint

    def monitor_workflow(
        self, workflow_id: str, orchestrator_callback: Any
    ) -> WorkflowAuditResult:
        """Monitor workflow execution in real-time.

        Args:
            workflow_id: Workflow identifier
            orchestrator_callback: Callback function for workflow events

        Returns:
            WorkflowAuditResult

        Note:
            This is a placeholder for future workflow monitoring integration.
        """
        # Register workflow
        self.workflow_monitor.register_workflow(
            workflow_id, config={"steps": 0, "workflow_type": "unknown"}
        )

        # Would integrate with orchestrator here
        # For now, return minimal result
        return WorkflowAuditResult(
            workflow_id=workflow_id,
            workflow_type="unknown",
            start_time=datetime.now(timezone.utc).isoformat(),
            end_time=datetime.now(timezone.utc).isoformat(),
            checkpoints=[],
            file_audit=None,
            data_audit=None,
            provenance_audit=None,
            overall_verdict="PASS",
        )
