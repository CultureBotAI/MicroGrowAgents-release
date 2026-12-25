#!/usr/bin/env python3
"""Demonstration of ResearchAuditor multi-scale audit capabilities.

This script shows how to use ResearchAuditor for:
1. Tool-level auditing
2. Agent-level auditing
3. Workflow-level auditing
4. Checkpoint management

Run with:
    python scripts/demo_research_audit.py
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from microgrowagents.agents.analysis.research_auditor import ResearchAuditor


def demo_tool_audit():
    """Demonstrate tool-level auditing."""
    print("\n" + "=" * 80)
    print("DEMO 1: Tool-Level Audit")
    print("=" * 80)

    with TemporaryDirectory() as tmpdir:
        # Create a mock tool output
        output_file = Path(tmpdir) / "tool_output.tsv"
        output_file.write_text("col1\tcol2\tcol3\n1\t2\t3\n4\t5\t6\n")

        # Initialize auditor
        auditor = ResearchAuditor(
            db_path=Path(tmpdir) / "test.duckdb", enable_provenance=False
        )

        # Audit tool output
        result = auditor.run(
            query="Audit tool output",
            scope="tool",
            tool_name="mock_tool",
            output_path=output_file,
            expected_columns=["col1", "col2", "col3"],
        )

        print("\n✅ Tool Audit Result:")
        print(f"   Verdict: {result['verdict']}")
        print(f"   Message: {result['message']}")
        if result.get("file_audit"):
            print(f"   Validation: {result['file_audit'].validation_status}")


def demo_agent_audit():
    """Demonstrate agent-level auditing."""
    print("\n" + "=" * 80)
    print("DEMO 2: Agent-Level Audit")
    print("=" * 80)

    with TemporaryDirectory() as tmpdir:
        # Create mock agent outputs
        output_dir = Path(tmpdir) / "agent_outputs"
        output_dir.mkdir()

        (output_dir / "result.tsv").write_text("data")
        (output_dir / "plot.png").write_bytes(b"fake png data")

        # Initialize auditor
        auditor = ResearchAuditor(
            db_path=Path(tmpdir) / "test.duckdb", enable_provenance=False
        )

        # Audit agent execution
        result = auditor.run(
            query="Audit agent execution",
            scope="agent",
            session_id="demo-session-001",
            expected_outputs=["result.tsv", "plot.png"],
            output_dir=output_dir,
        )

        print("\n✅ Agent Audit Result:")
        print(f"   Verdict: {result['verdict']}")
        print(f"   Session: {result['session_id']}")
        if result.get("file_audit"):
            print(f"   Files found: {len(result['file_audit'].files_found)}/{len(result['file_audit'].files_expected)}")
            print(f"   Missing: {result['file_audit'].files_missing}")


def demo_workflow_checkpoints():
    """Demonstrate workflow monitoring with checkpoints."""
    print("\n" + "=" * 80)
    print("DEMO 3: Workflow Monitoring with Checkpoints")
    print("=" * 80)

    with TemporaryDirectory() as tmpdir:
        # Initialize auditor
        auditor = ResearchAuditor(
            db_path=Path(tmpdir) / "test.duckdb", enable_provenance=False
        )

        workflow_id = "demo-workflow-001"

        # Register workflow
        auditor.workflow_monitor.register_workflow(
            workflow_id=workflow_id,
            config={"steps": 3, "workflow_type": "experimental_analysis"},
        )

        print(f"\n📋 Workflow registered: {workflow_id}")
        print("   Steps: 3")
        print("   Type: experimental_analysis")

        # Simulate workflow execution with checkpoints
        for step in range(1, 4):
            print(f"\n   Step {step}: Executing agent...")

            # Create checkpoint
            checkpoint = auditor.create_checkpoint(
                workflow_id=workflow_id,
                step_number=step,
                session_id=f"session-{step:03d}",
            )

            # Save checkpoint
            checkpoint_dir = Path(tmpdir) / "audits" / workflow_id
            saved_path = auditor.checkpoint_manager.save_checkpoint(
                checkpoint, checkpoint_dir
            )

            print(f"   ✓ Checkpoint created: {checkpoint.checkpoint_id}")
            print(f"   ✓ Verdict: {checkpoint.verdict}")
            print(f"   ✓ Saved to: {saved_path.name}")

            # Assess checkpoint
            proceed, reason = auditor.checkpoint_manager.assess_proceed(
                checkpoint, rules={"halt_on_fail": True}
            )

            if not proceed:
                print(f"\n   ❌ Workflow halted: {reason}")
                break

        print(f"\n✅ Workflow complete: {workflow_id}")
        print("   Total checkpoints: 3")


def demo_checkpoint_assessment():
    """Demonstrate checkpoint assessment with different verdicts."""
    print("\n" + "=" * 80)
    print("DEMO 4: Checkpoint Assessment (PASS, WARNING, FAIL)")
    print("=" * 80)

    with TemporaryDirectory() as tmpdir:
        auditor = ResearchAuditor(
            db_path=Path(tmpdir) / "test.duckdb", enable_provenance=False
        )

        verdicts = ["PASS", "WARNING", "FAIL"]

        for verdict in verdicts:
            # Create checkpoint with specific verdict
            checkpoint = auditor.create_checkpoint(
                workflow_id="demo-wf-002",
                step_number=1,
                session_id="session-test",
            )

            # Override verdict for demonstration
            checkpoint.verdict = verdict

            # Assess with different rules
            for halt_on_warning in [False, True]:
                proceed, reason = auditor.checkpoint_manager.assess_proceed(
                    checkpoint,
                    rules={
                        "halt_on_fail": True,
                        "halt_on_warning": halt_on_warning,
                    },
                )

                status = "✓ Proceed" if proceed else "✗ Halt"
                print(
                    f"\n   Verdict: {verdict:8s} | halt_on_warning={halt_on_warning} → {status}"
                )
                if not proceed:
                    print(f"   Reason: {reason}")


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 80)
    print("ResearchAuditor: Multi-Scale Audit System Demo")
    print("=" * 80)

    demo_tool_audit()
    demo_agent_audit()
    demo_workflow_checkpoints()
    demo_checkpoint_assessment()

    print("\n" + "=" * 80)
    print("✅ Demo Complete!")
    print("=" * 80)
    print("\nFor more information:")
    print("  - Documentation: docs/RESEARCH_AUDITOR.md")
    print("  - Tests: tests/agents/test_research_auditor.py")
    print("  - Schema: src/microgrowagents/schema/audit_outputs_schema.yaml")
    print()


if __name__ == "__main__":
    main()
