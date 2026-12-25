"""Schema review agent for orchestrating schema audits.

This agent orchestrates the complete schema review workflow:
1. Runs SchemaReviewSkill to discover and scan
2. Runs ValidateLinkMLSkill on each schema file
3. Merges results and generates reports

Example:
    >>> from microgrowagents.agents.analysis.schema_review_agent import SchemaReviewAgent
    >>> agent = SchemaReviewAgent()
    >>> result = agent.run()
    >>> print(f"Reviewed {result['summary']['total_schemas']} schemas")
    >>> agent.export_report(result, Path("outputs/schema_review"))
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from microgrowagents.skills.meta.review_schema import SchemaReviewSkill
from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill


class SchemaReviewAgent:
    """Orchestrates schema review workflow.

    This agent does NOT inherit BaseAgent since it's standalone analysis
    that doesn't require database access.

    Attributes:
        project_root: Root directory of the project
        schema_dir: Directory containing LinkML schemas
        src_dir: Directory containing source code
        scripts_dir: Directory containing scripts
        output_dir: Directory for output reports
        strict: Strict mode flag
    """

    def __init__(
        self,
        project_root: Optional[Path] = None,
        schema_dir: Optional[Path] = None,
        src_dir: Optional[Path] = None,
        scripts_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
        strict: bool = False,
    ):
        """Initialize the schema review agent.

        Args:
            project_root: Root directory of the project (default: current directory)
            schema_dir: Directory containing LinkML schemas
            src_dir: Directory containing source code
            scripts_dir: Directory containing scripts
            output_dir: Directory for output reports (default: outputs/schema_review)
            strict: Strict mode - promote warnings to errors
        """
        self.project_root = project_root or Path.cwd()
        self.schema_dir = schema_dir or self.project_root / "src/microgrowagents/schema"
        self.src_dir = src_dir or self.project_root / "src/microgrowagents"
        self.scripts_dir = scripts_dir or self.project_root / "scripts"
        self.output_dir = output_dir or self.project_root / "outputs/schema_review"
        self.strict = strict

    def run(self) -> Dict[str, Any]:
        """Execute complete workflow.

        Steps:
        1. Run SchemaReviewSkill to discover and scan
        2. Run ValidateLinkMLSkill on each schema file
        3. Merge schema-level findings
        4. Return structured result

        Returns:
            Dict with review results, schema lint, summary, and metadata

        Raises:
            Exception: If project root doesn't exist in strict mode

        Example:
            >>> agent = SchemaReviewAgent()
            >>> result = agent.run()
            >>> print(result['summary']['total_findings'])
        """
        # Validate project root exists
        if self.strict and not self.project_root.exists():
            raise Exception(f"Project root does not exist: {self.project_root}")

        # Step 1: Run SchemaReviewSkill
        review_skill = SchemaReviewSkill()
        review_result = review_skill.execute(
            project_root=str(self.project_root),
            schema_dir=str(self.schema_dir),
            src_dir=str(self.src_dir),
            scripts_dir=str(self.scripts_dir),
            strict=self.strict,
        )

        # Step 2: Validate each schema file
        linkml_skill = ValidateLinkMLSkill()
        schema_lint = {}

        if review_result["success"]:
            for schema in review_result["data"]["schemas"]:
                try:
                    # Determine target class
                    target_class = schema.get("tree_root_class") or "auto"

                    # Run validation
                    # Note: ValidateLinkMLSkill.execute() expects 'target' as first arg (the data file to validate)
                    # For schema self-validation, we pass the schema path as the target
                    lint_result = linkml_skill.execute(
                        target=str(schema["path"]),
                        schema_path=str(schema["path"]),
                        target_class=target_class,
                    )

                    schema_lint[schema["name"]] = lint_result

                except Exception as e:
                    # Record error but continue
                    schema_lint[schema["name"]] = {
                        "success": False,
                        "error": str(e),
                    }

        # Step 3: Build merged summary
        summary = self._build_summary(review_result, schema_lint)

        # Step 4: Return complete result
        return {
            "success": review_result["success"],
            "review": review_result["data"],
            "schema_lint": schema_lint,
            "summary": summary,
            "metadata": {
                "agent": "SchemaReviewAgent",
                "version": "1.0.0",
                "timestamp": datetime.now().isoformat(),
                "project_root": str(self.project_root),
                "schema_dir": str(self.schema_dir),
                "src_dir": str(self.src_dir),
                "scripts_dir": str(self.scripts_dir),
                "strict": self.strict,
            },
        }

    def export_report(self, result: Dict[str, Any], output_dir: Path) -> Dict[str, Path]:
        """Write JSON and Markdown reports.

        Args:
            result: Result from run()
            output_dir: Directory to write reports

        Returns:
            Dict mapping report type to file path

        Example:
            >>> agent = SchemaReviewAgent()
            >>> result = agent.run()
            >>> paths = agent.export_report(result, Path("outputs/schema_review"))
            >>> print(f"JSON report: {paths['json_report']}")
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        # JSON report
        json_path = output_dir / "schema_review_report.json"
        with open(json_path, "w") as f:
            json.dump(result, f, indent=2, default=str)

        # Markdown report
        markdown_path = output_dir / "SCHEMA_REVIEW_REPORT.md"
        markdown_content = self._generate_markdown_report(result)
        markdown_path.write_text(markdown_content)

        # Metadata
        self._save_metadata(result, output_dir)

        return {
            "json_report": json_path,
            "markdown_report": markdown_path,
        }

    def _build_summary(
        self, review_result: Dict[str, Any], schema_lint: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build merged summary statistics.

        Args:
            review_result: Result from SchemaReviewSkill
            schema_lint: Schema lint results

        Returns:
            Summary dict
        """
        review_summary = review_result.get("data", {}).get("summary", {})

        # Count lint issues
        total_lint_errors = 0
        total_lint_warnings = 0

        for lint_result in schema_lint.values():
            if isinstance(lint_result, dict):
                if "errors" in lint_result:
                    total_lint_errors += len(lint_result.get("errors", []))
                if "warnings" in lint_result:
                    total_lint_warnings += len(lint_result.get("warnings", []))

        return {
            "total_schemas": review_summary.get("total_schemas", 0),
            "total_findings": review_summary.get("total_findings", 0),
            "findings_by_severity": review_summary.get("findings_by_severity", {}),
            "findings_by_category": review_summary.get("findings_by_category", {}),
            "schemas_with_dataclasses": review_summary.get("schemas_with_dataclasses", 0),
            "unvalidated_io_points": review_summary.get("unvalidated_io_points", 0),
            "lint_errors": total_lint_errors,
            "lint_warnings": total_lint_warnings,
        }

    def _generate_markdown_report(self, result: Dict[str, Any]) -> str:
        """Generate human-readable remediation roadmap.

        Args:
            result: Complete result from run()

        Returns:
            Markdown-formatted report

        Example:
            >>> markdown = agent._generate_markdown_report(result)
            >>> print(markdown[:100])
        """
        lines = []

        # Header
        lines.append("# Schema Review Report")
        lines.append("")
        lines.append(f"**Generated:** {result['metadata']['timestamp']}")
        lines.append(f"**Agent:** {result['metadata']['agent']} v{result['metadata']['version']}")
        lines.append(f"**Project Root:** {result['metadata']['project_root']}")
        lines.append("")

        # Executive Summary
        lines.append("## Executive Summary")
        lines.append("")
        summary = result["summary"]
        lines.append(f"- **Total Schemas:** {summary['total_schemas']}")
        lines.append(f"- **Total Findings:** {summary['total_findings']}")
        lines.append(f"  - Errors: {summary['findings_by_severity'].get('error', 0)}")
        lines.append(f"  - Warnings: {summary['findings_by_severity'].get('warning', 0)}")
        lines.append(f"  - Info: {summary['findings_by_severity'].get('info', 0)}")
        lines.append(f"- **Schemas with Dataclasses:** {summary['schemas_with_dataclasses']}")
        lines.append(f"- **Unvalidated I/O Points:** {summary['unvalidated_io_points']}")
        lines.append(f"- **Lint Errors:** {summary.get('lint_errors', 0)}")
        lines.append(f"- **Lint Warnings:** {summary.get('lint_warnings', 0)}")
        lines.append("")

        # Schema Inventory
        lines.append("## Schema Inventory")
        lines.append("")
        lines.append("| Schema | Classes | Dataclasses | Tree Root |")
        lines.append("|--------|---------|-------------|-----------|")

        for schema in result["review"]["schemas"]:
            name = schema["name"]
            num_classes = len(schema.get("classes", []))
            has_dataclasses = "✅" if schema["has_dataclasses"] else "❌"
            tree_root = schema.get("tree_root_class") or "—"

            lines.append(f"| {name} | {num_classes} | {has_dataclasses} | {tree_root} |")

        lines.append("")

        # Findings by Severity
        lines.append("## Findings")
        lines.append("")

        # Group findings by severity
        findings = result["review"]["findings"]
        errors = [f for f in findings if f["severity"] == "error"]
        warnings = [f for f in findings if f["severity"] == "warning"]
        infos = [f for f in findings if f["severity"] == "info"]

        # Errors
        if errors:
            lines.append("### 🔴 Critical Issues (Errors)")
            lines.append("")
            for finding in sorted(errors, key=lambda f: f["priority"]):
                lines.append(f"**Priority {finding['priority']}:** {finding['description']}")
                lines.append(f"- **Schema:** {finding['schema_name']}")
                lines.append(f"- **Category:** {finding['category']}")
                lines.append(f"- **Recommendation:** {finding['recommendation']}")
                lines.append(f"- **Effort:** {finding['effort']}")
                lines.append("")

        # Warnings
        if warnings:
            lines.append("### ⚠️ Warnings")
            lines.append("")
            for finding in sorted(warnings, key=lambda f: f["priority"]):
                lines.append(f"**Priority {finding['priority']}:** {finding['description']}")
                lines.append(f"- **Schema:** {finding['schema_name']}")
                lines.append(f"- **Category:** {finding['category']}")
                lines.append(f"- **Recommendation:** {finding['recommendation']}")
                lines.append(f"- **Effort:** {finding['effort']}")
                lines.append("")

        # Info
        if infos:
            lines.append("### ℹ️ Informational")
            lines.append("")
            for finding in sorted(infos, key=lambda f: f["priority"]):
                lines.append(f"**Priority {finding['priority']}:** {finding['description']}")
                lines.append(f"- **Schema:** {finding['schema_name']}")
                lines.append(f"- **Recommendation:** {finding['recommendation']}")
                lines.append("")

        # Recommended Actions
        lines.append("## Recommended Actions")
        lines.append("")
        lines.append("Based on the findings, here are the recommended next steps:")
        lines.append("")

        # Generate action items from high-priority findings
        action_num = 1
        for finding in sorted(findings, key=lambda f: (f["priority"], f["severity"])):
            if finding["priority"] <= 2:  # Only high-priority items
                lines.append(f"{action_num}. **{finding['description']}**")
                lines.append(f"   - {finding['recommendation']}")
                lines.append(f"   - Effort: {finding['effort']}")
                lines.append("")
                action_num += 1

        return "\n".join(lines)

    def _save_metadata(self, result: Dict[str, Any], output_dir: Path):
        """Save execution metadata JSON.

        Args:
            result: Complete result from run()
            output_dir: Directory to save metadata
        """
        metadata_path = output_dir / "metadata.json"

        metadata = {
            "agent": result["metadata"]["agent"],
            "version": result["metadata"]["version"],
            "timestamp": result["metadata"]["timestamp"],
            "project_root": result["metadata"]["project_root"],
            "schemas_reviewed": len(result["review"]["schemas"]),
            "total_findings": result["summary"]["total_findings"],
            "findings_by_severity": {
                "error": result["summary"]["findings_by_severity"].get("error", 0),
                "warning": result["summary"]["findings_by_severity"].get("warning", 0),
                "info": result["summary"]["findings_by_severity"].get("info", 0),
            },
        }

        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)
