#!/usr/bin/env python3
"""Run research audit on workflow, agent, tool, or pipeline.

Examples:
    # Audit tool output
    python scripts/run_research_audit.py \\
        --scope tool \\
        --tool-name analyze_plate_data \\
        --output-path outputs/experimental_analysis/processed_data.tsv

    # Audit agent execution
    python scripts/run_research_audit.py \\
        --scope agent \\
        --session-id session-abc123 \\
        --expected-outputs result.tsv plot.png

    # Audit workflow
    python scripts/run_research_audit.py \\
        --scope workflow \\
        --workflow-id wf-2026-03-09 \\
        --root-session-id session-root-001

    # Audit pipeline
    python scripts/run_research_audit.py \\
        --scope pipeline \\
        --pipeline-id pipeline-v10-analysis \\
        --input-dir data/experimental/plate_designs_v10_results
"""

import argparse
import json
from pathlib import Path

from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
from microgrowagents.utils.checksums import compute_directory_checksums


def main():
    parser = argparse.ArgumentParser(
        description="Run research audit on workflow, agent, tool, or pipeline"
    )

    parser.add_argument(
        "--scope",
        type=str,
        required=True,
        choices=["tool", "agent", "workflow", "pipeline"],
        help="Audit scope level",
    )

    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/processed/microgrow.duckdb"),
        help="Path to provenance database",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(".claude/audits"),
        help="Directory for audit outputs",
    )

    # Tool-level arguments
    parser.add_argument("--tool-name", type=str, help="Name of tool to audit")
    parser.add_argument(
        "--output-path", type=Path, help="Path to tool output file"
    )
    parser.add_argument(
        "--expected-columns",
        nargs="+",
        help="Expected column names for schema validation",
    )

    # Agent-level arguments
    parser.add_argument("--session-id", type=str, help="Agent session ID")
    parser.add_argument(
        "--expected-outputs",
        nargs="+",
        help="Expected output file names",
    )
    parser.add_argument(
        "--agent-output-dir",
        type=Path,
        help="Directory containing agent outputs",
    )

    # Workflow-level arguments
    parser.add_argument("--workflow-id", type=str, help="Workflow identifier")
    parser.add_argument(
        "--root-session-id", type=str, help="Root provenance session ID"
    )

    # Pipeline-level arguments
    parser.add_argument("--pipeline-id", type=str, help="Pipeline identifier")
    parser.add_argument(
        "--input-dir",
        type=Path,
        help="Input data directory for pipeline",
    )

    args = parser.parse_args()

    # Initialize auditor
    auditor = ResearchAuditor(db_path=args.db_path, enable_provenance=True)

    # Run audit based on scope
    if args.scope == "tool":
        if not args.tool_name or not args.output_path:
            parser.error("--tool-name and --output-path required for tool audit")

        result = auditor.run(
            query=f"Audit {args.tool_name} output",
            scope="tool",
            tool_name=args.tool_name,
            output_path=args.output_path,
            expected_columns=args.expected_columns,
        )

    elif args.scope == "agent":
        if not args.session_id:
            parser.error("--session-id required for agent audit")

        result = auditor.run(
            query=f"Audit agent execution {args.session_id}",
            scope="agent",
            session_id=args.session_id,
            expected_outputs=args.expected_outputs,
            output_dir=args.agent_output_dir,
        )

    elif args.scope == "workflow":
        if not args.workflow_id or not args.root_session_id:
            parser.error(
                "--workflow-id and --root-session-id required for workflow audit"
            )

        result = auditor.run(
            query=f"Audit workflow {args.workflow_id}",
            scope="workflow",
            workflow_id=args.workflow_id,
            root_session_id=args.root_session_id,
        )

    elif args.scope == "pipeline":
        if not args.pipeline_id or not args.input_dir:
            parser.error(
                "--pipeline-id and --input-dir required for pipeline audit"
            )

        # Compute input checksums
        checksums_manifest = compute_directory_checksums(args.input_dir)

        result = auditor.run(
            query=f"Audit pipeline {args.pipeline_id}",
            scope="pipeline",
            pipeline_id=args.pipeline_id,
            input_checksums=checksums_manifest["checksums"],
            input_dir=args.input_dir,
        )

    # Print results
    print(f"\n{'='*80}")
    print(f"Audit Scope: {args.scope}")
    print(f"Verdict: {result.get('verdict', 'N/A')}")
    print(f"{'='*80}")

    if "message" in result:
        print(f"\nMessage: {result['message']}")

    # Save detailed results
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_file = args.output_dir / f"audit_{args.scope}_{result.get('verdict', 'UNKNOWN')}.json"

    with open(output_file, "w") as f:
        json.dump(result, f, indent=2, default=str)

    print(f"\nDetailed results saved to: {output_file}")

    # Generate Markdown report if workflow/pipeline audit
    if args.scope in ["workflow", "pipeline"]:
        report_file = args.output_dir / "AUDIT_REPORT.md"
        report_path = auditor.report_generator.generate_markdown_report(
            result, report_file
        )
        print(f"Markdown report saved to: {report_path}")

    # Exit with appropriate code
    verdict = result.get("verdict", "FAIL")
    if verdict == "PASS":
        return 0
    elif verdict == "WARNING":
        return 1
    else:
        return 2


if __name__ == "__main__":
    exit(main())
