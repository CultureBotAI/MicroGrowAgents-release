"""Tests for ResearchAuditor agent and supporting audit components.

Following TDD: these tests define the expected behavior.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory


from microgrowagents.agents.analysis.research_auditor import (
    ResearchAuditor,
    _fold_checkpoint_verdicts,
)


class TestResearchAuditorCore:
    """Test core ResearchAuditor agent functionality."""

    def test_auditor_inherits_base_agent(self):
        """ResearchAuditor should inherit from BaseAgent."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Should have BaseAgent attributes
            assert hasattr(auditor, "db_path")
            assert hasattr(auditor, "execute")
            assert hasattr(auditor, "run")
            assert hasattr(auditor, "log")

    def test_auditor_has_required_components(self):
        """ResearchAuditor should initialize all required components."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Should have all audit components
            assert hasattr(auditor, "workflow_monitor")
            assert hasattr(auditor, "file_auditor")
            assert hasattr(auditor, "data_auditor")
            assert hasattr(auditor, "provenance_auditor")
            assert hasattr(auditor, "checkpoint_manager")
            assert hasattr(auditor, "report_generator")

    def test_auditor_accepts_custom_config(self):
        """ResearchAuditor should accept custom audit configuration."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            custom_config = {
                "halt_on_warning": True,
                "require_checksums": True,
                "min_consistency_score": 0.9,
            }

            auditor = ResearchAuditor(
                db_path=db_path,
                enable_provenance=False,
                audit_config=custom_config,
            )

            assert auditor.audit_config["halt_on_warning"] is True
            assert auditor.audit_config["require_checksums"] is True


class TestToolAudit:
    """Test tool-level auditing."""

    def test_audit_tool_output_validates_file_exists(self):
        """Tool audit should verify output file exists."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            output_path = Path(tmpdir) / "output.tsv"

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Audit non-existent file
            result = auditor.run(
                query="Audit tool output",
                scope="tool",
                tool_name="test_tool",
                output_path=output_path,
            )

            assert result["verdict"] == "FAIL"
            assert "not found" in result["message"].lower()

    def test_audit_tool_output_validates_schema(self):
        """Tool audit should validate file against schema."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            output_path = Path(tmpdir) / "output.tsv"

            # Create test file
            output_path.write_text("col1\tcol2\n1\t2\n3\t4\n")

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Audit with expected columns
            result = auditor.run(
                query="Audit tool output",
                scope="tool",
                tool_name="test_tool",
                output_path=output_path,
                expected_columns=["col1", "col2"],
            )

            assert result["verdict"] == "PASS"
            assert result["file_audit"].validation_status == "PASS"

    def test_audit_tool_output_detects_schema_mismatch(self):
        """Tool audit should detect schema mismatches."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            output_path = Path(tmpdir) / "output.tsv"

            # Create test file
            output_path.write_text("col1\tcol2\n1\t2\n")

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Audit with wrong expected columns
            result = auditor.run(
                query="Audit tool output",
                scope="tool",
                tool_name="test_tool",
                output_path=output_path,
                expected_columns=["col1", "col3"],  # col3 doesn't exist
            )

            assert result["verdict"] == "FAIL"
            assert "schema" in result["message"].lower()


class TestAgentAudit:
    """Test agent-level auditing."""

    def test_audit_agent_execution_requires_session_id(self):
        """Agent audit should require a valid session ID."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Audit without session_id should fail gracefully
            result = auditor.run(
                query="Audit agent execution",
                scope="agent",
            )

            assert result["verdict"] == "FAIL"
            assert "session" in result["message"].lower() and "id" in result["message"].lower()

    def test_audit_agent_checks_expected_outputs(self):
        """Agent audit should verify expected output files exist."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            output_dir = Path(tmpdir) / "outputs"
            output_dir.mkdir()

            # Create some expected files
            (output_dir / "result.tsv").write_text("data")
            (output_dir / "plot.png").write_bytes(b"fake png")

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            result = auditor.run(
                query="Audit agent execution",
                scope="agent",
                session_id="test-session-123",
                expected_outputs=["result.tsv", "plot.png"],
                output_dir=output_dir,
            )

            # Should pass since both files exist
            assert result["file_audit"].files_missing == []


class TestWorkflowAudit:
    """Test workflow-level auditing."""

    def test_audit_workflow_creates_checkpoints(self):
        """Workflow audit should create checkpoints at each step."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            workflow_id = "test-workflow-001"

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Register workflow with multiple steps
            auditor.workflow_monitor.register_workflow(
                workflow_id=workflow_id,
                config={
                    "steps": 3,
                    "workflow_type": "experimental_analysis",
                },
            )

            # Create checkpoints manually for testing
            checkpoint1 = auditor.create_checkpoint(
                workflow_id=workflow_id,
                step_number=1,
                session_id="session-001",
            )

            checkpoint2 = auditor.create_checkpoint(
                workflow_id=workflow_id,
                step_number=2,
                session_id="session-002",
            )

            assert checkpoint1.checkpoint_id is not None
            assert checkpoint1.step_number == 1
            assert checkpoint2.step_number == 2

    def test_workflow_audit_aggregates_checkpoints(self):
        """Workflow audit should aggregate results from all checkpoints."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            workflow_id = "test-workflow-002"

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Run full workflow audit
            result = auditor.run(
                query="Audit workflow",
                scope="workflow",
                workflow_id=workflow_id,
                root_session_id="root-session-001",
            )

            assert "checkpoints" in result
            assert "overall_verdict" in result
            assert result["overall_verdict"] in ["PASS", "WARNING", "FAIL"]


class TestFoldCheckpointVerdicts:
    """#663: `_audit_pipeline`'s overall verdict used to come from input
    checksums alone, so a checksum-valid pipeline with a FAILed checkpoint
    still reported overall PASS. `_fold_checkpoint_verdicts` computes the
    worst of the checksum-based verdict and every checkpoint's verdict.
    FAIL beats everything; WARNING beats PASS; SKIPPED is a benign "nothing
    to do here" outcome and never demotes the verdict.
    """

    def test_no_checkpoints_returns_base_verdict_unchanged(self):
        assert _fold_checkpoint_verdicts("PASS", []) == "PASS"

    def test_a_failed_checkpoint_overrides_a_passing_base(self):
        assert _fold_checkpoint_verdicts(
            "PASS", [{"verdict": "PASS"}, {"verdict": "FAIL"}]
        ) == "FAIL"

    def test_a_warning_checkpoint_overrides_a_passing_base(self):
        assert _fold_checkpoint_verdicts(
            "PASS", [{"verdict": "WARNING"}]
        ) == "WARNING"

    def test_skipped_checkpoints_never_change_a_passing_base(self):
        assert _fold_checkpoint_verdicts(
            "PASS", [{"verdict": "SKIPPED"}, {"verdict": "SKIPPED"}]
        ) == "PASS"

    def test_a_failed_base_is_not_downgraded_by_a_milder_checkpoint(self):
        assert _fold_checkpoint_verdicts(
            "FAIL", [{"verdict": "WARNING"}, {"verdict": "PASS"}]
        ) == "FAIL"


class TestPipelineAudit:
    """Test pipeline-level auditing."""

    def test_audit_pipeline_end_to_end(self):
        """Pipeline audit should validate entire data flow."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Create mock input data
            input_dir = Path(tmpdir) / "input"
            input_dir.mkdir()
            (input_dir / "data.tsv").write_text("col1\tcol2\n1\t2\n")

            # Compute checksums
            from microgrowagents.utils.checksums import compute_directory_checksums

            checksums_manifest = compute_directory_checksums(input_dir)

            result = auditor.run(
                query="Audit pipeline",
                scope="pipeline",
                pipeline_id="pipeline-001",
                input_checksums=checksums_manifest["checksums"],
                input_dir=input_dir,
            )

            assert result["verdict"] in ["PASS", "WARNING", "FAIL"]
            assert "file_audit" in result

    def test_audit_pipeline_reports_passed_checkpoints_for_the_record(self):
        """#660: the final pipeline audit report must show real step-level
        verdicts, not omit them -- callers pass their own checkpoints in."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            input_dir = Path(tmpdir) / "input"
            input_dir.mkdir()
            (input_dir / "data.tsv").write_text("col1\tcol2\n1\t2\n")

            from microgrowagents.utils.checksums import compute_directory_checksums

            checksums_manifest = compute_directory_checksums(input_dir)

            checkpoint_a = auditor.create_checkpoint(
                workflow_id="wf-checkpoints", step_number=1, session_id="a",
                verdict="PASS",
            )
            checkpoint_b = auditor.create_checkpoint(
                workflow_id="wf-checkpoints", step_number=2, session_id="b",
                verdict="FAIL",
            )

            result = auditor.run(
                query="Audit pipeline",
                scope="pipeline",
                pipeline_id="pipeline-checkpoints",
                input_checksums=checksums_manifest["checksums"],
                input_dir=input_dir,
                checkpoints=[checkpoint_a, checkpoint_b],
            )

            assert [cp["verdict"] for cp in result["checkpoints"]] == ["PASS", "FAIL"]
            assert [cp["step_number"] for cp in result["checkpoints"]] == [1, 2]
            # #663: a failed checkpoint must be visible in the overall verdict,
            # not just the per-checkpoint list -- checksums alone were valid,
            # so before this fix `verdict` stayed "PASS" despite the FAIL above.
            assert result["verdict"] == "FAIL"

    def test_audit_pipeline_without_checkpoints_still_works(self):
        """Backward compatibility: every existing caller omits `checkpoints`."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            input_dir = Path(tmpdir) / "input"
            input_dir.mkdir()
            (input_dir / "data.tsv").write_text("col1\tcol2\n1\t2\n")

            from microgrowagents.utils.checksums import compute_directory_checksums

            checksums_manifest = compute_directory_checksums(input_dir)

            result = auditor.run(
                query="Audit pipeline",
                scope="pipeline",
                pipeline_id="pipeline-no-checkpoints",
                input_checksums=checksums_manifest["checksums"],
                input_dir=input_dir,
            )

            assert result["checkpoints"] == []

    def test_audit_pipeline_populates_workflow_id_and_overall_verdict(self):
        """#661: generate_markdown_report's header reads `workflow_id` and
        `overall_verdict`, but _audit_pipeline only ever set `pipeline_id`
        and `verdict` -- so the header always showed N/A even when the body
        (Checkpoints, File Audit) was fully populated and correct. Both are
        safe unconstrained aliases (workflow_id: string, no enum; overall_verdict:
        already-validated AuditVerdict), so they're always populated.
        """
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            input_dir = Path(tmpdir) / "input"
            input_dir.mkdir()
            (input_dir / "data.tsv").write_text("col1\tcol2\n1\t2\n")

            from microgrowagents.utils.checksums import compute_directory_checksums

            checksums_manifest = compute_directory_checksums(input_dir)

            result = auditor.run(
                query="Audit pipeline",
                scope="pipeline",
                pipeline_id="pipeline-header-fields",
                input_checksums=checksums_manifest["checksums"],
                input_dir=input_dir,
            )

            assert result["workflow_id"] == "pipeline-header-fields"
            assert result["overall_verdict"] == result["verdict"]

    def test_audit_pipeline_workflow_type_is_opt_in_not_guessed(self):
        """#661: workflow_type is range-constrained to the WorkflowType enum
        (experimental_analysis/design_generation/optimization/interpretation/
        validation) in the LinkML schema -- unlike workflow_id and
        overall_verdict, there is no safe value to alias it from, so
        guessing one would repeat #664's mistake (writing a value the
        schema doesn't actually permit). Omitted unless the caller supplies
        a real one; the key is absent, not a guessed or None value, so the
        report's `.get('workflow_type', 'N/A')` still shows N/A honestly
        rather than a wrong guess."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            input_dir = Path(tmpdir) / "input"
            input_dir.mkdir()
            (input_dir / "data.tsv").write_text("col1\tcol2\n1\t2\n")

            from microgrowagents.utils.checksums import compute_directory_checksums

            checksums_manifest = compute_directory_checksums(input_dir)

            omitted = auditor.run(
                query="Audit pipeline", scope="pipeline",
                pipeline_id="p1", input_checksums=checksums_manifest["checksums"],
                input_dir=input_dir,
            )
            assert "workflow_type" not in omitted

            supplied = auditor.run(
                query="Audit pipeline", scope="pipeline",
                pipeline_id="p2", input_checksums=checksums_manifest["checksums"],
                input_dir=input_dir, workflow_type="experimental_analysis",
            )
            assert supplied["workflow_type"] == "experimental_analysis"


class TestCheckpointManagement:
    """Test checkpoint creation and assessment."""

    def test_create_checkpoint_stores_snapshot(self):
        """Checkpoint should store complete audit snapshot."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            checkpoint = auditor.create_checkpoint(
                workflow_id="wf-001",
                step_number=1,
                session_id="session-001",
            )

            assert checkpoint.workflow_id == "wf-001"
            assert checkpoint.step_number == 1
            assert checkpoint.session_id == "session-001"
            assert checkpoint.timestamp is not None
            assert checkpoint.verdict in ["PASS", "WARNING", "FAIL"]

    def test_create_checkpoint_defaults_to_pass_when_omitted(self):
        """Backward compatibility: every existing caller omits `verdict`."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            checkpoint = auditor.create_checkpoint(
                workflow_id="wf-default", step_number=1, session_id="s",
            )

            assert checkpoint.verdict == "PASS"

    def test_create_checkpoint_honors_a_real_verdict(self):
        """#660: a caller must be able to record what actually happened --
        create_checkpoint used to hardcode "PASS" regardless of the verdict
        passed in, so a wrapper script's audit trail always claimed success
        even when a step failed or was skipped."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            failed = auditor.create_checkpoint(
                workflow_id="wf-verdict", step_number=1, session_id="s",
                verdict="FAIL",
            )
            skipped = auditor.create_checkpoint(
                workflow_id="wf-verdict", step_number=2, session_id="s",
                verdict="SKIPPED",
            )

            assert failed.verdict == "FAIL"
            assert skipped.verdict == "SKIPPED"

    def test_checkpoint_assessment_halts_on_failure(self):
        """Checkpoint assessment should return False for critical failures."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Create failing checkpoint
            checkpoint = auditor.create_checkpoint(
                workflow_id="wf-002",
                step_number=1,
                session_id="session-002",
            )

            # Override verdict to simulate failure
            checkpoint.verdict = "FAIL"

            # Assessment should halt workflow
            proceed, reason = auditor.checkpoint_manager.assess_proceed(
                checkpoint,
                rules={"halt_on_fail": True},
            )

            assert proceed is False
            assert "fail" in reason.lower()

    def test_checkpoint_saves_to_disk(self):
        """Checkpoint should be saved to disk for incremental feedback."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            output_dir = Path(tmpdir) / "audits"

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            checkpoint = auditor.create_checkpoint(
                workflow_id="wf-003",
                step_number=1,
                session_id="session-003",
            )

            # Save checkpoint
            saved_path = auditor.checkpoint_manager.save_checkpoint(
                checkpoint, output_dir
            )

            assert saved_path.exists()
            assert saved_path.suffix == ".json"

            # Verify contents
            with open(saved_path) as f:
                data = json.load(f)

            assert data["workflow_id"] == "wf-003"
            assert data["step_number"] == 1


class TestFileAuditor:
    """Test file-level audit capabilities."""

    def test_file_auditor_compares_structure(self):
        """FileAuditor should compare expected vs actual files."""
        from microgrowagents.utils.file_auditor import FileAuditor

        auditor = FileAuditor()

        expected = ["file1.tsv", "file2.csv", "file3.tsv"]
        actual = ["file1.tsv", "file3.tsv", "file4.csv"]

        result = auditor.compare_file_structure(expected, actual)

        assert "file2.csv" in result.files_missing
        assert "file4.csv" in result.files_unexpected
        assert result.validation_status == "FAIL"

    def test_file_auditor_computes_checksums(self):
        """FileAuditor should compute SHA256 checksums."""
        from microgrowagents.utils.file_auditor import FileAuditor

        with TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            file1 = tmp_path / "test1.tsv"
            file2 = tmp_path / "test2.tsv"

            file1.write_text("data1")
            file2.write_text("data2")

            auditor = FileAuditor()
            checksums = auditor.compute_checksums([file1, file2])

            assert len(checksums) == 2
            assert all(len(h) == 64 for h in checksums.values())  # SHA256 length


class TestDataAuditor:
    """Test statistical data audit capabilities."""

    def test_data_auditor_validates_schema(self):
        """DataAuditor should validate TSV/CSV schema."""
        from microgrowagents.utils.data_auditor import DataAuditor

        with TemporaryDirectory() as tmpdir:
            data_file = Path(tmpdir) / "test.tsv"
            data_file.write_text("col1\tcol2\tcol3\n1\t2\t3\n4\t5\t6\n")

            auditor = DataAuditor()

            # Valid schema
            assert auditor.validate_data_schema(
                data_file, expected_columns=["col1", "col2", "col3"]
            )

            # Invalid schema
            assert not auditor.validate_data_schema(
                data_file, expected_columns=["col1", "col4"]
            )

    def test_data_auditor_computes_statistics(self):
        """DataAuditor should compute summary statistics."""
        from microgrowagents.utils.data_auditor import DataAuditor

        with TemporaryDirectory() as tmpdir:
            data_file = Path(tmpdir) / "test.tsv"
            data_file.write_text("value\n1.0\n2.0\n3.0\n4.0\n5.0\n")

            auditor = DataAuditor()
            stats = auditor.compute_statistics(data_file)

            assert "mean" in stats
            assert "std" in stats
            assert abs(stats["mean"] - 3.0) < 0.01

    def test_data_auditor_detects_outliers(self):
        """DataAuditor should detect outliers."""
        from microgrowagents.utils.data_auditor import DataAuditor

        with TemporaryDirectory() as tmpdir:
            data_file = Path(tmpdir) / "test.tsv"
            # Normal values + outlier
            data_file.write_text("value\n1.0\n2.0\n3.0\n100.0\n")

            auditor = DataAuditor()
            outliers = auditor.detect_outliers(data_file, method="iqr")

            assert len(outliers) > 0
            assert any(row["value"] == 100.0 for row in outliers)


class TestWorkflowMonitoring:
    """Test real-time workflow monitoring."""

    def test_workflow_monitor_registers_workflow(self):
        """WorkflowMonitor should register workflows."""
        from microgrowagents.utils.workflow_monitor import WorkflowMonitor

        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            monitor = WorkflowMonitor(auditor)
            monitor.register_workflow(
                workflow_id="wf-001",
                config={"steps": 3, "workflow_type": "experimental_analysis"},
            )

            state = monitor.get_workflow_state("wf-001")
            assert state["workflow_id"] == "wf-001"
            assert state["total_steps"] == 3

    def test_workflow_monitor_tracks_agent_lifecycle(self):
        """WorkflowMonitor should track agent start/complete/error events."""
        from microgrowagents.utils.workflow_monitor import WorkflowMonitor

        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            monitor = WorkflowMonitor(auditor)
            monitor.register_workflow("wf-002", config={"steps": 2})

            # Track lifecycle
            monitor.on_agent_start("session-001", "TestAgent")
            monitor.on_agent_complete("session-001", {"status": "success"})

            state = monitor.get_workflow_state("wf-002")
            assert state["completed_steps"] >= 0

    def test_workflow_monitor_detects_errors(self):
        """WorkflowMonitor should detect and record agent errors."""
        from microgrowagents.utils.workflow_monitor import WorkflowMonitor

        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            monitor = WorkflowMonitor(auditor)
            monitor.register_workflow("wf-003", config={"steps": 2})

            monitor.on_agent_start("session-002", "FailingAgent")
            monitor.on_agent_error("session-002", "Test error message")

            state = monitor.get_workflow_state("wf-003")
            assert state["has_errors"] is True


class TestReportGeneration:
    """Test audit report generation."""

    def test_report_generator_creates_json(self):
        """ReportGenerator should create JSON reports."""
        from microgrowagents.utils.audit_report_generator import ReportGenerator

        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "audit_report.json"

            generator = ReportGenerator()

            # Mock audit result
            audit_result = {
                "workflow_id": "wf-001",
                "overall_verdict": "PASS",
                "checkpoints": [],
            }

            report_path = generator.generate_json_report(audit_result, output_path)

            assert report_path.exists()
            with open(report_path) as f:
                data = json.load(f)
            assert data["workflow_id"] == "wf-001"

    def test_report_generator_creates_markdown(self):
        """ReportGenerator should create Markdown reports."""
        from microgrowagents.utils.audit_report_generator import ReportGenerator

        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "AUDIT_REPORT.md"

            generator = ReportGenerator()

            audit_result = {
                "workflow_id": "wf-001",
                "overall_verdict": "PASS",
                "checkpoints": [],
                "recommendations": ["Continue with next phase"],
            }

            report_path = generator.generate_markdown_report(audit_result, output_path)

            assert report_path.exists()
            content = report_path.read_text()
            assert "# Audit Report" in content
            assert "wf-001" in content


class TestIncrementalFeedback:
    """Test incremental feedback storage during workflow execution."""

    def test_incremental_checkpoint_storage(self):
        """Checkpoints should be stored incrementally."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            audit_dir = Path(tmpdir) / ".claude" / "audits"

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            workflow_id = "wf-incremental-001"

            # Create multiple checkpoints
            for step in range(1, 4):
                checkpoint = auditor.create_checkpoint(
                    workflow_id=workflow_id,
                    step_number=step,
                    session_id=f"session-{step:03d}",
                )

                # Save immediately
                auditor.checkpoint_manager.save_checkpoint(
                    checkpoint, audit_dir / workflow_id
                )

            # Verify all checkpoints exist
            checkpoint_dir = audit_dir / workflow_id / "checkpoints"
            checkpoint_files = list(checkpoint_dir.glob("checkpoint_*.json"))

            assert len(checkpoint_files) == 3

    def test_incremental_feedback_supports_resume(self):
        """Incremental feedback should support workflow resume."""
        with TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"
            audit_dir = Path(tmpdir) / ".claude" / "audits"
            workflow_id = "wf-resume-001"

            auditor = ResearchAuditor(db_path=db_path, enable_provenance=False)

            # Create and save checkpoint
            checkpoint = auditor.create_checkpoint(
                workflow_id=workflow_id,
                step_number=1,
                session_id="session-001",
            )

            auditor.checkpoint_manager.save_checkpoint(
                checkpoint, audit_dir / workflow_id
            )

            # Load checkpoint
            loaded = auditor.checkpoint_manager.load_checkpoint(
                checkpoint.checkpoint_id, audit_dir / workflow_id
            )

            assert loaded.workflow_id == workflow_id
            assert loaded.step_number == 1
