"""Generate audit reports in multiple formats.

Provides JSON and Markdown report generation for audit results.
"""

import json
from pathlib import Path
from typing import Any, Dict


class ReportGenerator:
    """Generate audit reports in multiple formats.

    Examples:
        >>> from tempfile import TemporaryDirectory
        >>> generator = ReportGenerator()
        >>> audit_result = {
        ...     "workflow_id": "wf-001",
        ...     "overall_verdict": "PASS",
        ...     "checkpoints": []
        ... }
        >>> with TemporaryDirectory() as tmpdir:
        ...     output_path = Path(tmpdir) / "report.json"
        ...     report_path = generator.generate_json_report(audit_result, output_path)
        ...     report_path.exists()
        True
    """

    def generate_json_report(
        self, audit_result: Dict[str, Any], output_path: Path
    ) -> Path:
        """Generate JSON audit report.

        Args:
            audit_result: Audit result dictionary
            output_path: Path to output JSON file

        Returns:
            Path to generated report
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w") as f:
            json.dump(audit_result, f, indent=2, default=str)

        return output_path

    def generate_markdown_report(
        self, audit_result: Dict[str, Any], output_path: Path
    ) -> Path:
        """Generate Markdown audit report.

        Args:
            audit_result: Audit result dictionary
            output_path: Path to output Markdown file

        Returns:
            Path to generated report
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Build Markdown content
        lines = [
            "# Audit Report",
            "",
            f"**Workflow ID:** {audit_result.get('workflow_id', 'N/A')}",
            f"**Workflow Type:** {audit_result.get('workflow_type', 'N/A')}",
            f"**Overall Verdict:** {audit_result.get('overall_verdict', 'N/A')}",
            "",
            "## Summary",
            "",
        ]

        # Add start/end times if available
        if "start_time" in audit_result:
            lines.append(f"- **Start Time:** {audit_result['start_time']}")
        if "end_time" in audit_result:
            lines.append(f"- **End Time:** {audit_result['end_time']}")

        # Add checkpoint summary
        checkpoints = audit_result.get("checkpoints", [])
        lines.extend(
            [
                f"- **Total Checkpoints:** {len(checkpoints)}",
                "",
                "## Checkpoints",
                "",
            ]
        )

        for cp in checkpoints:
            lines.extend(
                [
                    f"### Step {cp.get('step_number', 'N/A')}",
                    "",
                    f"- **Agent Type:** {cp.get('agent_type', 'N/A')}",
                    f"- **Session ID:** {cp.get('session_id', 'N/A')}",
                    f"- **Verdict:** {cp.get('verdict', 'N/A')}",
                    f"- **Timestamp:** {cp.get('timestamp', 'N/A')}",
                    "",
                ]
            )

        # Add file audit section
        if "file_audit" in audit_result and audit_result["file_audit"]:
            file_audit = audit_result["file_audit"]
            lines.extend(
                [
                    "## File Audit",
                    "",
                    f"- **Validation Status:** {file_audit.get('validation_status', 'N/A')}",
                    f"- **Files Expected:** {len(file_audit.get('files_expected', []))}",
                    f"- **Files Found:** {len(file_audit.get('files_found', []))}",
                    f"- **Files Missing:** {len(file_audit.get('files_missing', []))}",
                    "",
                ]
            )

            if file_audit.get("files_missing"):
                lines.extend(["**Missing Files:**", ""])
                for f in file_audit["files_missing"]:
                    lines.append(f"- {f}")
                lines.append("")

        # Add data audit section
        if "data_audit" in audit_result and audit_result["data_audit"]:
            data_audit = audit_result["data_audit"]
            lines.extend(
                [
                    "## Data Audit",
                    "",
                    f"- **Validation Status:** {data_audit.get('validation_status', 'N/A')}",
                    f"- **Schema Valid:** {data_audit.get('schema_valid', 'N/A')}",
                    f"- **Row Count:** {data_audit.get('row_count', 'N/A')}",
                    f"- **Column Count:** {data_audit.get('column_count', 'N/A')}",
                    "",
                ]
            )

        # Add provenance audit section
        if "provenance_audit" in audit_result and audit_result["provenance_audit"]:
            prov_audit = audit_result["provenance_audit"]
            lines.extend(
                [
                    "## Provenance Audit",
                    "",
                    f"- **Session ID:** {prov_audit.get('session_id', 'N/A')}",
                    f"- **Agent Type:** {prov_audit.get('agent_type', 'N/A')}",
                    f"- **Duration (ms):** {prov_audit.get('duration_ms', 'N/A')}",
                    f"- **Event Count:** {prov_audit.get('event_count', 'N/A')}",
                    f"- **Consistency Score:** {prov_audit.get('consistency_score', 'N/A')}",
                    "",
                ]
            )

        # Add recommendations
        recommendations = audit_result.get("recommendations", [])
        if recommendations:
            lines.extend(["## Recommendations", ""])
            for rec in recommendations:
                lines.append(f"- {rec}")
            lines.append("")

        # Write to file
        with open(output_path, "w") as f:
            f.write("\n".join(lines))

        return output_path

    def generate_evidence_report(
        self, audit_result: Dict[str, Any], output_path: Path
    ) -> Path:
        """Generate evidence snippets report.

        Args:
            audit_result: Audit result dictionary
            output_path: Path to output evidence file

        Returns:
            Path to generated evidence report

        Note:
            This is a placeholder for future evidence extraction.
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        lines = [
            "# Audit Evidence",
            "",
            "This report contains evidence snippets from the audit.",
            "",
        ]

        with open(output_path, "w") as f:
            f.write("\n".join(lines))

        return output_path
