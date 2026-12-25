# ResearchAuditor: Continuous Workflow Monitoring and Multi-Scale Audit System

The ResearchAuditor provides real-time monitoring, incremental feedback, and multi-scale auditing for scientific workflows in the MicroGrowAgents system.

## Overview

**Purpose:** Ensure scientific accuracy, transparency, and reproducibility through systematic auditing at multiple scales.

**Key Features:**
- **Real-time monitoring:** Track agent execution as workflows progress
- **Incremental feedback:** Store audit snapshots continuously during execution
- **Multi-scale auditing:** Support tool → agent → workflow → pipeline auditing
- **Checkpoint system:** Enable pause/assess/apply pattern between workflow steps
- **Scientific provenance:** Track data, methods, logic, and reasoning quality

## Architecture

```
ResearchAuditor (inherits BaseAgent)
├── WorkflowMonitor        # Real-time workflow execution monitoring
├── FileAuditor            # File-level comparisons and validation
├── DataAuditor            # Statistical data analysis and comparisons
├── ProvenanceAuditor      # Session trace and decision analysis
├── CheckpointManager      # Pause/assess/apply workflow control
└── ReportGenerator        # JSON + Markdown audit reports
```

## Audit Scales

### 1. Tool-Level Audit

Validates individual skill/tool outputs.

**Checks:**
- File existence
- Schema validation (column names, data types)
- Checksum verification

**Usage:**
```bash
# Audit tool output
just audit-tool \
    analyze_plate_data \
    outputs/experimental_analysis/processed_data.tsv \
    "well_id condition replicate OD600"

# Or use Python directly
python scripts/run_research_audit.py \
    --scope tool \
    --tool-name analyze_plate_data \
    --output-path outputs/experimental_analysis/processed_data.tsv \
    --expected-columns well_id condition replicate OD600
```

**Example Output:**
```
Verdict: PASS
Message: Tool output validation passed: analyze_plate_data
```

### 2. Agent-Level Audit

Monitors single agent execution.

**Checks:**
- Expected output files exist
- Provenance trace analysis
- Session consistency

**Usage:**
```bash
# Audit agent execution
just audit-agent \
    session-abc123 \
    "result.tsv plot.png" \
    outputs/experimental_analysis

# Or use Python
python scripts/run_research_audit.py \
    --scope agent \
    --session-id session-abc123 \
    --expected-outputs result.tsv plot.png \
    --agent-output-dir outputs/experimental_analysis
```

### 3. Workflow-Level Audit

Tracks multi-agent sequences.

**Checks:**
- Checkpoint aggregation
- Session hierarchy analysis
- Multi-agent consistency

**Usage:**
```bash
# Audit multi-agent workflow
just audit-workflow \
    wf-2026-03-09 \
    session-root-001

# Or use Python
python scripts/run_research_audit.py \
    --scope workflow \
    --workflow-id wf-2026-03-09 \
    --root-session-id session-root-001
```

### 4. Pipeline-Level Audit

End-to-end validation (data → analysis → interpretation).

**Checks:**
- Input data checksums
- File structure integrity
- Data drift analysis
- Complete provenance chain

**Usage:**
```bash
# Audit complete pipeline
just audit-pipeline \
    pipeline-v10-analysis \
    data/experimental/plate_designs_v10_results

# Or audit experimental analysis pipeline specifically
just audit-experimental-pipeline plate_designs_v10_maxprooptblock_long__results
```

**Example Output:**
```
Verdict: PASS
Message: Pipeline input validation: PASS
Verified files: 3/3
```

## Checkpoint System

The checkpoint system enables incremental feedback and pause/assess/apply workflow control.

### Creating Checkpoints

Checkpoints are created automatically during workflow execution:

```python
from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

auditor = ResearchAuditor(enable_provenance=True)

# Register workflow
auditor.workflow_monitor.register_workflow(
    workflow_id="wf-001",
    config={"steps": 3, "workflow_type": "experimental_analysis"}
)

# Create checkpoint at step 1
checkpoint = auditor.create_checkpoint(
    workflow_id="wf-001",
    step_number=1,
    session_id="session-001"
)

# Assess checkpoint
proceed, reason = auditor.checkpoint_manager.assess_proceed(
    checkpoint,
    rules={"halt_on_fail": True}
)

if not proceed:
    print(f"Workflow halted: {reason}")
```

### Checkpoint Structure

Checkpoints are stored as JSON:

```json
{
  "checkpoint_id": "ckpt-wf-001-001",
  "workflow_id": "wf-001",
  "step_number": 1,
  "timestamp": "2026-03-09T12:00:00Z",
  "agent_type": "DataAnalysisAgent",
  "session_id": "session-001",
  "verdict": "PASS",
  "requires_human_review": false,
  "audit_results": {
    "file_audit": {...},
    "data_audit": {...}
  }
}
```

### Verdicts

- **PASS:** All checks passed, proceed to next step
- **WARNING:** Issues found but can proceed with caution
- **FAIL:** Critical issues, halt workflow for review

## Output Directory Structure

Audit outputs are stored in `.claude/audits/`:

```
.claude/audits/{workflow_id}/
├── audit_metadata.json           # Workflow info, config
├── checkpoints/
│   ├── checkpoint_001.json       # Step 1 audit state
│   ├── checkpoint_002.json       # Step 2 audit state
│   └── checkpoint_003.json       # Step 3 audit state
├── file_audits/
│   ├── checksums_step_001.json
│   └── file_structure_final.json
├── data_audits/
│   ├── statistics_step_001.json
│   └── outliers_step_002.json
├── provenance_audits/
│   ├── session_trace_step_001.json
│   └── hierarchy_final.json
└── reports/
    ├── AUDIT_REPORT.md           # Human-readable summary
    ├── AUDIT_EVIDENCE.md         # Evidence snippets
    └── audit_report.json         # Machine-readable complete result
```

## Integration with Workflows

To integrate auditing into workflow orchestration:

```python
from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

class MyWorkflowOrchestrator:
    def __init__(self, enable_audit=True):
        self.auditor = ResearchAuditor() if enable_audit else None

    def execute_workflow(self, config):
        if self.auditor:
            workflow_id = str(uuid.uuid4())
            self.auditor.workflow_monitor.register_workflow(workflow_id, config)

        for step in workflow_steps:
            # Execute agent
            result = agent.execute(query, **kwargs)

            # Create checkpoint
            if self.auditor:
                checkpoint = self.auditor.create_checkpoint(
                    workflow_id=workflow_id,
                    step_number=step.number,
                    session_id=result["session_id"]
                )

                # Assess checkpoint
                proceed, reason = self.auditor.checkpoint_manager.assess_proceed(
                    checkpoint,
                    rules={"halt_on_fail": True}
                )

                if not proceed:
                    return {"error": f"Audit failed: {reason}"}

        return {"result": result}
```

## Comparison Capabilities

### File Checksums (Required)
- SHA256 verification of all input/output files
- Structure comparison (expected vs actual files)
- Size and modification time tracking

### Statistical Data Validation (High Priority)
- Schema validation (column names, types)
- Summary statistics (mean, std, min, max, percentiles)
- Outlier detection (IQR method)
- Distribution comparison (future: KS test, correlation)

### Provenance Trace Analysis (Medium Priority)
- Session hierarchy tracking
- Tool call frequency analysis
- Decision pattern logging
- Anomaly detection (future enhancement)

### Semantic Interpretation (Future Enhancement)
- Result interpretation comparison
- Reasoning quality assessment
- Recommendation validation

## Schema

Audit outputs follow the LinkML schema defined in:
`src/microgrowagents/schema/audit_outputs_schema.yaml`

Key classes:
- `WorkflowAuditResult` - Complete workflow audit
- `AuditCheckpoint` - Step-level snapshot
- `FileAuditResult` - File-level findings
- `DataAuditResult` - Statistical findings
- `ProvenanceAuditResult` - Provenance findings

## CLI Reference

```bash
# Tool audit
just audit-tool TOOL_NAME OUTPUT_PATH [EXPECTED_COLUMNS]

# Agent audit
just audit-agent SESSION_ID [EXPECTED_OUTPUTS] [OUTPUT_DIR]

# Workflow audit
just audit-workflow WORKFLOW_ID ROOT_SESSION_ID

# Pipeline audit
just audit-pipeline PIPELINE_ID INPUT_DIR

# Experimental pipeline audit
just audit-experimental-pipeline SOURCE_DATA_ID
```

## Configuration

Audit behavior can be customized via configuration:

```python
auditor = ResearchAuditor(
    audit_config={
        "halt_on_warning": False,       # Continue on warnings
        "halt_on_fail": True,           # Halt on failures
        "require_checksums": True,      # Require checksum verification
        "require_human_approval": False, # Auto-proceed without human review
        "min_consistency_score": 0.8,   # Minimum provenance consistency
    }
)
```

## Examples

### Example 1: Audit Experimental Analysis Tool

```bash
# Validate processed data output
just audit-tool \
    analyze_plate_data \
    outputs/plate_designs_v10_experimental_analysis_absolute/v10_processed_data_absolute.tsv \
    "well_id condition replicate time_h OD600"
```

### Example 2: Audit Complete Experimental Pipeline

```bash
# End-to-end validation
just audit-experimental-pipeline plate_designs_v10_maxprooptblock_long__results

# Output:
# ✅ Pipeline audit complete
# Checksums verified: 3/3 files
# Data integrity: PASS
# Provenance chain: Complete
```

### Example 3: Custom Python Audit

```python
from pathlib import Path
from microgrowagents.agents.analysis.research_auditor import ResearchAuditor

auditor = ResearchAuditor(enable_provenance=True)

# Audit specific tool output
result = auditor.run(
    query="Validate clustering output",
    scope="tool",
    tool_name="cluster_heatmap_replicates",
    output_path=Path("outputs/clustering/clustered_heatmap_growth.pdf"),
)

print(f"Verdict: {result['verdict']}")
print(f"Message: {result['message']}")
```

## Testing

Run comprehensive test suite:

```bash
# Run all audit tests
uv run pytest tests/agents/test_research_auditor.py -v

# Run specific test class
uv run pytest tests/agents/test_research_auditor.py::TestToolAudit -v

# Run with coverage
uv run pytest tests/agents/test_research_auditor.py --cov=src/microgrowagents
```

## Implementation Status

**✅ Implemented (v1.0):**
- Core ResearchAuditor agent
- Multi-scale auditing (tool/agent/workflow/pipeline)
- Checkpoint system
- File auditing (checksums, structure)
- Data auditing (schema, statistics, outliers)
- Provenance auditing (session analysis, hierarchy)
- Report generation (JSON, Markdown)
- CLI utilities
- Comprehensive test suite (26 tests)

**🚧 Future Enhancements:**
- Workflow orchestrator integration hooks
- Advanced statistical testing (KS test, drift detection)
- Pattern-based anomaly detection
- Semantic interpretation comparison
- Real-time monitoring UI
- Automated cleanup policies

## References

- **BaseAgent Pattern:** `src/microgrowagents/agents/base_agent.py`
- **Provenance Queries:** `src/microgrowagents/provenance/queries.py`
- **Checksum Utilities:** `src/microgrowagents/utils/checksums.py`
- **bbop-skills Compliance:** `docs/AUDIT_REPORT_BBOP_SKILLS.md`

## See Also

- [Agents, Skills & Tools Reference](AGENTS_SKILLS_TOOLS.md)
- [Provenance Tracking](PROVENANCE_MANIFEST.md)
- [Artifact Cleanup Policy](ARTIFACT_CLEANUP_POLICY.md)
