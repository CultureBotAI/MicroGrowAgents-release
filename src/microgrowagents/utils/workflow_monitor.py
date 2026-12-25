"""Real-time workflow execution monitor.

Tracks agent lifecycle events during workflow execution.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional


class WorkflowMonitor:
    """Real-time workflow execution monitor.

    Examples:
        >>> from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
        >>> from pathlib import Path
        >>> from tempfile import TemporaryDirectory
        >>> with TemporaryDirectory() as tmpdir:
        ...     db_path = Path(tmpdir) / "test.duckdb"
        ...     auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)
        ...     monitor = WorkflowMonitor(auditor)
        ...     monitor.register_workflow("wf-001", {"steps": 2})
        ...     state = monitor.get_workflow_state("wf-001")
        ...     state["workflow_id"]
        'wf-001'
    """

    def __init__(self, auditor: Any):
        """Initialize workflow monitor.

        Args:
            auditor: ResearchAuditor instance for logging and tracking
        """
        self.auditor = auditor
        self.workflows: Dict[str, Dict[str, Any]] = {}
        self._session_to_workflow: Dict[str, str] = {}

    def register_workflow(self, workflow_id: str, config: Dict[str, Any]) -> None:
        """Register workflow for monitoring.

        Args:
            workflow_id: Unique workflow identifier
            config: Workflow configuration (steps, type, etc.)

        Examples:
            >>> from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
            >>> from pathlib import Path
            >>> from tempfile import TemporaryDirectory
            >>> with TemporaryDirectory() as tmpdir:
            ...     db_path = Path(tmpdir) / "test.duckdb"
            ...     auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)
            ...     monitor = WorkflowMonitor(auditor)
            ...     monitor.register_workflow("wf-001", {"steps": 3, "workflow_type": "test"})
            ...     monitor.workflows["wf-001"]["total_steps"]
            3
        """
        self.workflows[workflow_id] = {
            "workflow_id": workflow_id,
            "config": config,
            "total_steps": config.get("steps", 0),
            "completed_steps": 0,
            "current_step": 0,
            "has_errors": False,
            "agent_events": [],
            "start_time": datetime.now(timezone.utc).isoformat(),
        }

    def _resolve_workflow(
        self, session_id: str, workflow_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Resolve the workflow for a session event.

        Uses explicit workflow_id if given, otherwise looks up the
        session→workflow mapping, falling back to the most recent
        workflow only for ``on_agent_start`` (which registers the mapping).

        Args:
            session_id: Session identifier
            workflow_id: Explicit workflow id (optional)

        Returns:
            Workflow state dict, or None if unresolvable.
        """
        if workflow_id and workflow_id in self.workflows:
            return self.workflows[workflow_id]

        if session_id in self._session_to_workflow:
            wf_id = self._session_to_workflow[session_id]
            if wf_id in self.workflows:
                return self.workflows[wf_id]

        return None

    def on_agent_start(
        self,
        session_id: str,
        agent_type: str,
        workflow_id: Optional[str] = None,
    ) -> None:
        """Callback when agent starts.

        Args:
            session_id: Session identifier
            agent_type: Type of agent being executed
            workflow_id: Explicit workflow to attribute this session to.
                         If omitted, the most recently registered workflow
                         is used and the session→workflow binding is recorded.

        Examples:
            >>> from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
            >>> from pathlib import Path
            >>> from tempfile import TemporaryDirectory
            >>> with TemporaryDirectory() as tmpdir:
            ...     db_path = Path(tmpdir) / "test.duckdb"
            ...     auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)
            ...     monitor = WorkflowMonitor(auditor)
            ...     monitor.register_workflow("wf-001", {"steps": 1})
            ...     monitor.on_agent_start("session-001", "TestAgent")
            ...     len(monitor.workflows["wf-001"]["agent_events"])
            1
        """
        workflow = self._resolve_workflow(session_id, workflow_id)

        # For start events, fall back to the most recent workflow
        # and register the session→workflow binding.
        if workflow is None and self.workflows:
            wf_id = list(self.workflows.keys())[-1]
            workflow = self.workflows[wf_id]
            self._session_to_workflow[session_id] = wf_id
        elif workflow is not None and session_id not in self._session_to_workflow:
            # Record the binding for future events
            self._session_to_workflow[session_id] = workflow["workflow_id"]

        if workflow is None:
            return

        event = {
            "type": "agent_start",
            "session_id": session_id,
            "agent_type": agent_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        workflow["agent_events"].append(event)
        workflow["current_step"] += 1

    def on_agent_complete(
        self,
        session_id: str,
        result: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> None:
        """Callback when agent completes.

        Args:
            session_id: Session identifier
            result: Agent execution result
            workflow_id: Explicit workflow id (optional)
        """
        workflow = self._resolve_workflow(session_id, workflow_id)
        if workflow is None:
            return

        event = {
            "type": "agent_complete",
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "success": result.get("success", True),
        }

        workflow["agent_events"].append(event)
        workflow["completed_steps"] += 1

    def on_agent_error(
        self,
        session_id: str,
        error: str,
        workflow_id: Optional[str] = None,
    ) -> None:
        """Callback when agent errors.

        Args:
            session_id: Session identifier
            error: Error message
            workflow_id: Explicit workflow id (optional)
        """
        workflow = self._resolve_workflow(session_id, workflow_id)
        if workflow is None:
            return

        event = {
            "type": "agent_error",
            "session_id": session_id,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        workflow["agent_events"].append(event)
        workflow["has_errors"] = True

    def get_workflow_state(self, workflow_id: str) -> Dict[str, Any]:
        """Get current workflow state.

        Args:
            workflow_id: Workflow identifier

        Returns:
            Dictionary with current workflow state

        Examples:
            >>> from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
            >>> from pathlib import Path
            >>> from tempfile import TemporaryDirectory
            >>> with TemporaryDirectory() as tmpdir:
            ...     db_path = Path(tmpdir) / "test.duckdb"
            ...     auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)
            ...     monitor = WorkflowMonitor(auditor)
            ...     monitor.register_workflow("wf-001", {"steps": 2})
            ...     state = monitor.get_workflow_state("wf-001")
            ...     state["total_steps"]
            2
        """
        if workflow_id not in self.workflows:
            return {"error": f"Workflow {workflow_id} not found"}

        return self.workflows[workflow_id].copy()
