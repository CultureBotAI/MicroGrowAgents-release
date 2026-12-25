"""
Base agent class following kg-microbe Transform pattern.

All agents inherit from BaseAgent and implement run() method.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar, Dict, Optional

from microgrowagents.failures import DegradedOperation, capture_degraded_operations


class BaseAgent(ABC):
    """
    Base class for all MicroGrowAgents agents.

    Follows the Transform pattern from kg-microbe for consistency.
    All agents must implement the run() method to execute their tasks.
    """

    #: Held back from the v1.0.0 manuscript-release capability set (#792). Skills have
    #: carried ``experimental=True`` in their metadata since the release audit; agents
    #: carried only a grep-able ``# EXPERIMENTAL:`` comment, so the inventory's release
    #: status keyed on a comment. Both are kept -- the comment for a reader, this flag for
    #: a machine -- and ``scripts/build_agent_inventory.py`` fails when they disagree.
    EXPERIMENTAL: ClassVar[bool] = False

    def __init__(
        self,
        db_path: Optional[Path] = None,
        enable_provenance: bool = True,
        enable_audit: bool = False
    ):
        """
        Initialize base agent.

        Args:
            db_path: Path to DuckDB database. If None, uses default path.
            enable_provenance: Enable automatic provenance tracking
            enable_audit: Enable ResearchAuditor integration for execution validation
        """
        self.db_path = db_path or Path("data/processed/microgrow.duckdb")
        self.results: Dict[str, Any] = {}
        # MGA_PROVENANCE=off (#74 root cause A guard): with the skill call
        # sites wired through execute(), every skill test would otherwise
        # start REAL sessions against this default db_path — the production
        # database. conftest sets it for the whole suite; production runs
        # never set it, so the wired write-path is on by default there.
        import os

        if os.environ.get("MGA_PROVENANCE", "").strip().lower() == "off":
            enable_provenance = False
        self.enable_provenance = enable_provenance
        self.enable_audit = enable_audit
        self._tracker = None
        self._auditor = None

        # Initialize provenance tracker
        if enable_provenance:
            try:
                from microgrowagents.provenance.tracker import get_tracker
                self._tracker = get_tracker(db_path=self.db_path)
            except Exception as e:
                print(f"Warning: Provenance tracking disabled: {e}")
                self.enable_provenance = False

    @property
    def auditor(self):
        """Lazy-initialize ResearchAuditor when needed.

        Returns:
            ResearchAuditor instance or None if audit disabled
        """
        if self._auditor is None and self.enable_audit:
            from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
            self._auditor = ResearchAuditor(db_path=self.db_path, enable_provenance=False)
        return self._auditor

    def execute(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Public entry point with provenance tracking.

        Args:
            query: Query or task description
            **kwargs: Additional arguments specific to agent

        Returns:
            Dictionary with results and metadata
        """
        with capture_degraded_operations() as degraded_operations:
            return self._run_with_provenance(
                query, _degraded_operations=degraded_operations, **kwargs
            )

    def _run_with_provenance(
        self,
        query: str,
        _degraded_operations: list[DegradedOperation] | None = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Wrapper for run() with automatic provenance and audit tracking.

        Args:
            query: Query or task description
            **kwargs: Additional arguments specific to agent
                _expected_outputs: Optional list of expected output files for audit

        Returns:
            Dictionary with results and metadata
        """
        # Extract audit-specific parameters
        expected_outputs = kwargs.pop("_expected_outputs", [])

        def attach_degradations(result: Dict[str, Any]) -> Dict[str, Any]:
            if _degraded_operations:
                result["_degraded_operations"] = [
                    operation.as_dict() for operation in _degraded_operations
                ]
            return result

        if not self.enable_provenance or not self._tracker:
            result = self.run(query, **kwargs)

            # Add audit if enabled (without provenance)
            if self.enable_audit:
                audit_result = self._audit_execution(
                    session_id="no-session",
                    expected_outputs=expected_outputs,
                    result=result
                )
                result["_audit"] = audit_result

            return attach_degradations(result)

        parent_session_id = kwargs.pop("_parent_session_id", None)
        session_id = self._tracker.start_session(
            agent_type=self.__class__.__name__,
            query=query,
            kwargs=kwargs,
            parent_session_id=parent_session_id,
        )

        # Whether end_session() has already been attempted for this session (#623) — once
        # true, the except branch below must NOT call it again. A persistence failure
        # inside end_session() (e.g. the JSON manifest write) can raise under strict mode;
        # retrying finalization on the same session risks a duplicate DB write and, worse,
        # masks the original failure behind a confusing second one from that retry.
        session_finalized = False
        try:
            result = self.run(query, **kwargs)

            # Add audit if enabled
            if self.enable_audit:
                audit_result = self._audit_execution(
                    session_id=session_id,
                    expected_outputs=expected_outputs,
                    result=result
                )
                result["_audit"] = audit_result

            result = attach_degradations(result)
            session_finalized = True
            self._tracker.end_session(success=True, result=result)
            # end_session() can itself report a degradation (e.g. a manifest-write
            # failure) via report_degraded_operation() AFTER the line above already
            # snapshotted `_degraded_operations` into `result` — re-attach so any such
            # persistence-time degradation reaches the caller too (#623).
            return attach_degradations(result)
        except Exception as e:
            if not session_finalized:
                self._tracker.end_session(success=False, error=str(e))
            raise

    @abstractmethod
    def run(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        Execute agent task. Implement in subclass.

        Args:
            query: Query or task description
            **kwargs: Additional arguments specific to agent

        Returns:
            Dictionary with results and metadata
        """
        pass

    def _audit_execution(
        self,
        session_id: str,
        expected_outputs: list,
        result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Audit agent execution results using ResearchAuditor.

        Args:
            session_id: Agent session ID
            expected_outputs: List of expected output files
            result: Agent execution result dictionary

        Returns:
            Audit result dictionary with verdict and details
        """
        if not self.auditor:
            return {"verdict": "SKIP", "message": "Audit disabled"}

        # Build audit parameters
        audit_params: Dict[str, Any] = {
            "query": f"Audit {self.__class__.__name__} execution",
            "scope": "agent",
            "session_id": session_id,
            "expected_outputs": expected_outputs,
        }

        # Add output directory if available in result
        if "output_dir" in result:
            from pathlib import Path
            output_dir = result["output_dir"]
            audit_params["output_dir"] = Path(output_dir)

        # Run audit
        return self.auditor.run(**audit_params)

    def log(self, message: str, level: str = "INFO") -> None:
        """
        Log agent activity with provenance tracking.

        Args:
            message: Log message
            level: Log level (INFO, WARNING, ERROR)
        """
        print(f"[{self.__class__.__name__}] [{level}] {message}")

        # Record to provenance if enabled
        if self.enable_provenance and self._tracker:
            self._tracker.record_event(
                "log",
                f"log_{level.lower()}",
                {"message": message, "level": level}
            )

    def validate_database(self) -> bool:
        """
        Check if database exists.

        Returns:
            True if database exists, False otherwise
        """
        if not self.db_path.exists():
            self.log(
                f"Database not found at {self.db_path}. Run 'python run.py load-data' first.",
                level="ERROR",
            )
            return False
        return True
