"""Manage workflow checkpoints and pause/assess/apply logic.

Provides checkpoint creation, storage, and assessment capabilities.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

from microgrowagents.utils.audit_structures import AuditCheckpoint


class CheckpointManager:
    """Manage workflow checkpoints and pause/assess/apply logic.

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> manager = CheckpointManager()
        >>> checkpoint = AuditCheckpoint(
        ...     checkpoint_id="ckpt-001",
        ...     workflow_id="wf-001",
        ...     step_number=1,
        ...     timestamp=datetime.now(timezone.utc).isoformat(),
        ...     agent_type="TestAgent",
        ...     session_id="session-001",
        ...     audit_results={},
        ...     verdict="PASS"
        ... )
        >>> with TemporaryDirectory() as tmpdir:
        ...     output_dir = Path(tmpdir)
        ...     saved_path = manager.save_checkpoint(checkpoint, output_dir)
        ...     saved_path.exists()
        True
    """

    def create_checkpoint(
        self,
        workflow_id: str,
        step_number: int,
        audit_results: Dict[str, Any],
    ) -> AuditCheckpoint:
        """Create checkpoint snapshot.

        Args:
            workflow_id: Workflow identifier
            step_number: Current step number
            audit_results: Audit results for this step

        Returns:
            AuditCheckpoint instance
        """
        checkpoint_id = f"ckpt-{workflow_id}-{step_number:03d}"
        timestamp = datetime.now(timezone.utc).isoformat()

        # Determine verdict from audit results
        verdict = audit_results.get("verdict", "PASS")

        checkpoint = AuditCheckpoint(
            checkpoint_id=checkpoint_id,
            workflow_id=workflow_id,
            step_number=step_number,
            timestamp=timestamp,
            agent_type=audit_results.get("agent_type", "Unknown"),
            session_id=audit_results.get("session_id", ""),
            audit_results=audit_results,
            verdict=verdict,
            requires_human_review=verdict == "WARNING",
        )

        return checkpoint

    def save_checkpoint(
        self, checkpoint: AuditCheckpoint, output_dir: Path
    ) -> Path:
        """Save checkpoint to disk.

        Args:
            checkpoint: Checkpoint to save
            output_dir: Directory to save checkpoint

        Returns:
            Path to saved checkpoint file
        """
        output_dir = Path(output_dir)
        checkpoint_dir = output_dir / "checkpoints"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

        filename = f"checkpoint_{checkpoint.step_number:03d}.json"
        checkpoint_path = checkpoint_dir / filename

        checkpoint_data = {
            "checkpoint_id": checkpoint.checkpoint_id,
            "workflow_id": checkpoint.workflow_id,
            "step_number": checkpoint.step_number,
            "timestamp": checkpoint.timestamp,
            "agent_type": checkpoint.agent_type,
            "session_id": checkpoint.session_id,
            "verdict": checkpoint.verdict,
            "requires_human_review": checkpoint.requires_human_review,
            "audit_results": checkpoint.audit_results,
        }

        with open(checkpoint_path, "w") as f:
            json.dump(checkpoint_data, f, indent=2)

        return checkpoint_path

    def load_checkpoint(
        self, checkpoint_id: str, output_dir: Path | None = None
    ) -> AuditCheckpoint:
        """Load checkpoint from disk.

        Args:
            checkpoint_id: Checkpoint identifier
            output_dir: Directory containing checkpoints (optional)

        Returns:
            AuditCheckpoint instance

        Note:
            This is a simplified implementation that searches for checkpoint files.
        """
        # Try to find checkpoint file
        if output_dir:
            checkpoint_dir = Path(output_dir) / "checkpoints"
            if checkpoint_dir.exists():
                for checkpoint_file in checkpoint_dir.glob("checkpoint_*.json"):
                    with open(checkpoint_file) as f:
                        data = json.load(f)
                        if data.get("checkpoint_id") == checkpoint_id:
                            return AuditCheckpoint(**data)

        raise FileNotFoundError(
            f"Checkpoint '{checkpoint_id}' not found"
            + (f" in {output_dir}/checkpoints" if output_dir else "")
        )

    def assess_proceed(
        self, checkpoint: AuditCheckpoint, rules: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """Determine if workflow should proceed.

        Args:
            checkpoint: Checkpoint to assess
            rules: Assessment rules configuration

        Returns:
            Tuple of (proceed: bool, reason: str)

        Examples:
            >>> manager = CheckpointManager()
            >>> checkpoint = AuditCheckpoint(
            ...     checkpoint_id="ckpt-001",
            ...     workflow_id="wf-001",
            ...     step_number=1,
            ...     timestamp=datetime.now(timezone.utc).isoformat(),
            ...     agent_type="TestAgent",
            ...     session_id="session-001",
            ...     audit_results={},
            ...     verdict="FAIL"
            ... )
            >>> proceed, reason = manager.assess_proceed(checkpoint, {"halt_on_fail": True})
            >>> proceed
            False
        """
        # Check for critical failures
        if checkpoint.verdict == "FAIL" and rules.get("halt_on_fail", True):
            return False, f"Checkpoint failed at step {checkpoint.step_number}"

        # Check for warnings
        if checkpoint.verdict == "WARNING" and rules.get("halt_on_warning", False):
            return (
                False,
                f"Warning at step {checkpoint.step_number}, review required",
            )

        # Check if human review required
        if checkpoint.requires_human_review and rules.get(
            "require_human_approval", False
        ):
            return False, f"Human review required at step {checkpoint.step_number}"

        return True, "Checkpoint assessment passed"
