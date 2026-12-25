"""Data structures for research audit system.

Defines core dataclasses used throughout the audit system.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class FileAuditResult:
    """File-level audit findings.

    Examples:
        >>> result = FileAuditResult(
        ...     files_expected=["file1.tsv", "file2.csv"],
        ...     files_found=["file1.tsv"],
        ...     files_missing=["file2.csv"],
        ...     files_unexpected=[],
        ...     checksums={"file1.tsv": "abc123"},
        ...     size_bytes={"file1.tsv": 100},
        ...     validation_status="FAIL"
        ... )
        >>> result.validation_status
        'FAIL'
        >>> len(result.files_missing)
        1
    """

    files_expected: List[str]
    files_found: List[str]
    files_missing: List[str]
    files_unexpected: List[str]
    checksums: Dict[str, str] = field(default_factory=dict)
    size_bytes: Dict[str, int] = field(default_factory=dict)
    validation_status: str = "PASS"


@dataclass
class DataAuditResult:
    """Statistical data audit findings.

    Examples:
        >>> result = DataAuditResult(
        ...     dataset_path="/path/to/data.tsv",
        ...     schema_valid=True,
        ...     row_count=100,
        ...     column_count=5,
        ...     statistical_summary={"mean": 3.0, "std": 1.5},
        ...     distribution_tests={},
        ...     outliers=[],
        ...     data_drift_score=0.05,
        ...     validation_status="PASS"
        ... )
        >>> result.schema_valid
        True
        >>> result.row_count
        100
    """

    dataset_path: str
    schema_valid: bool
    row_count: int
    column_count: int
    statistical_summary: Dict[str, float] = field(default_factory=dict)
    distribution_tests: Dict[str, float] = field(default_factory=dict)
    outliers: List[Dict[str, Any]] = field(default_factory=list)
    data_drift_score: float = 0.0
    validation_status: str = "PASS"


@dataclass
class ProvenanceAuditResult:
    """Provenance trace audit findings.

    Examples:
        >>> result = ProvenanceAuditResult(
        ...     session_id="session-123",
        ...     agent_type="TestAgent",
        ...     duration_ms=1500,
        ...     event_count=10,
        ...     tool_calls={"read": 3, "write": 2},
        ...     decisions=[],
        ...     transformations=[],
        ...     consistency_score=0.95,
        ...     anomalies=[]
        ... )
        >>> result.agent_type
        'TestAgent'
        >>> result.consistency_score
        0.95
    """

    session_id: str
    agent_type: str
    duration_ms: int
    event_count: int
    tool_calls: Dict[str, int] = field(default_factory=dict)
    decisions: List[Dict[str, Any]] = field(default_factory=list)
    transformations: List[Dict[str, Any]] = field(default_factory=list)
    consistency_score: float = 1.0
    anomalies: List[str] = field(default_factory=list)


@dataclass
class AuditCheckpoint:
    """Audit state at a workflow step.

    Examples:
        >>> checkpoint = AuditCheckpoint(
        ...     checkpoint_id="ckpt-001",
        ...     workflow_id="wf-123",
        ...     step_number=1,
        ...     timestamp="2026-03-09T12:00:00Z",
        ...     agent_type="DataAnalysisAgent",
        ...     session_id="session-456",
        ...     audit_results={},
        ...     verdict="PASS",
        ...     requires_human_review=False
        ... )
        >>> checkpoint.verdict
        'PASS'
        >>> checkpoint.step_number
        1
    """

    checkpoint_id: str
    workflow_id: str
    step_number: int
    timestamp: str
    agent_type: str
    session_id: str
    audit_results: Dict[str, Any]
    verdict: str = "PASS"
    requires_human_review: bool = False


@dataclass
class WorkflowAuditResult:
    """Complete workflow audit result.

    Examples:
        >>> result = WorkflowAuditResult(
        ...     workflow_id="wf-001",
        ...     workflow_type="experimental_analysis",
        ...     start_time="2026-03-09T10:00:00Z",
        ...     end_time="2026-03-09T11:00:00Z",
        ...     checkpoints=[],
        ...     file_audit=None,
        ...     data_audit=None,
        ...     provenance_audit=None,
        ...     overall_verdict="PASS",
        ...     recommendations=["Continue with next phase"]
        ... )
        >>> result.workflow_type
        'experimental_analysis'
        >>> result.overall_verdict
        'PASS'
    """

    workflow_id: str
    workflow_type: str
    start_time: str
    end_time: str
    checkpoints: List[AuditCheckpoint]
    file_audit: FileAuditResult | None
    data_audit: DataAuditResult | None
    provenance_audit: ProvenanceAuditResult | None
    overall_verdict: str = "PASS"
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "workflow_id": self.workflow_id,
            "workflow_type": self.workflow_type,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "checkpoints": [
                {
                    "checkpoint_id": cp.checkpoint_id,
                    "workflow_id": cp.workflow_id,
                    "step_number": cp.step_number,
                    "timestamp": cp.timestamp,
                    "agent_type": cp.agent_type,
                    "session_id": cp.session_id,
                    "verdict": cp.verdict,
                    "requires_human_review": cp.requires_human_review,
                    "audit_results": cp.audit_results,
                }
                for cp in self.checkpoints
            ],
            "file_audit": (
                {
                    "files_expected": self.file_audit.files_expected,
                    "files_found": self.file_audit.files_found,
                    "files_missing": self.file_audit.files_missing,
                    "files_unexpected": self.file_audit.files_unexpected,
                    "validation_status": self.file_audit.validation_status,
                }
                if self.file_audit
                else None
            ),
            "data_audit": (
                {
                    "dataset_path": self.data_audit.dataset_path,
                    "schema_valid": self.data_audit.schema_valid,
                    "row_count": self.data_audit.row_count,
                    "column_count": self.data_audit.column_count,
                    "validation_status": self.data_audit.validation_status,
                }
                if self.data_audit
                else None
            ),
            "provenance_audit": (
                {
                    "session_id": self.provenance_audit.session_id,
                    "agent_type": self.provenance_audit.agent_type,
                    "duration_ms": self.provenance_audit.duration_ms,
                    "event_count": self.provenance_audit.event_count,
                    "consistency_score": self.provenance_audit.consistency_score,
                }
                if self.provenance_audit
                else None
            ),
            "overall_verdict": self.overall_verdict,
            "recommendations": self.recommendations,
        }
