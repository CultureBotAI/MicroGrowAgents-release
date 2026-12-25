# MP_plus v10 Generation with ResearchAuditor - Guide

Comprehensive guide to generating MP medium enhancement recommendations using multi-agent workflows with full audit trails.

**Version:** 1.0
**Last Updated:** 2026-03-12
**Target Organism:** *Methylorubrum extorquens* AM1

---

## Table of Contents

1. [Overview](#overview)
2. [Two-Pipeline Architecture](#two-pipeline-architecture)
3. [Agent Teams](#agent-teams)
4. [Checkpoint System](#checkpoint-system)
5. [Running the Generation](#running-the-generation)
6. [Output Files](#output-files)
7. [Audit Reports](#audit-reports)
8. [Troubleshooting](#troubleshooting)

---

## Overview

The MP_plus v10 generation system uses a multi-agent approach with integrated ResearchAuditor monitoring to create scientifically-grounded medium enhancement recommendations.

### Key Features

- **Multi-Agent Coordination:** 5 specialized agents working in sequence
- **Continuous Monitoring:** ResearchAuditor tracks each step
- **Checkpoint Validation:** Pause/assess/apply pattern ensures quality
- **Complete Audit Trails:** Full provenance and validation records
- **Reproducible Science:** SHA256 checksums and comprehensive reports

### Design Philosophy

**v10 vs v11:**
- **v10 (This version):** Demonstration of audit integration patterns
- **v11:** Full agentic orchestration with LLM-driven decisions

This v10 implementation focuses on demonstrating the audit infrastructure rather than production-ready recommendations.

---

## Two-Pipeline Architecture

### Pipeline A: Ingredient Recommendations

**Purpose:** Generate MP medium enhancement recommendations using multiple knowledge sources.

**Steps:**
1. **KG-Microbe Analysis** - Query knowledge graph for organism requirements
2. **Literature Discovery** - Search scientific literature for growth factors
3. **Analogy Reasoning** - Transfer knowledge from related organisms
4. **Chemistry Validation** - Verify ingredient compatibility
5. **Output Generation** - Write recommendations and decision logs

**Duration:** ~5-15 minutes (depending on database queries)

### Pipeline B: Experimental Design (Future)

**Purpose:** Generate MaxPro-optimized plate layouts for recommendations.

**Status:** Planned for future implementation

---

## Agent Teams

### Pipeline A Agents

#### 1. **KGReasoningAgent**
- **Role:** Knowledge graph analysis
- **Input:** Organism name, genome ID
- **Output:** Metabolic requirements, biosynthesis pathways
- **Audit:** Session tracking, expected outputs validation

#### 2. **LiteratureAgent**
- **Role:** Scientific literature discovery
- **Input:** Organism name, search query
- **Output:** Relevant papers, evidence snippets
- **Audit:** Source tracking, citation validation

#### 3. **AnalogyReasoningAgent**
- **Role:** Cross-organism knowledge transfer
- **Input:** Source and target organisms
- **Output:** Transferred growth factors, similarity justifications
- **Audit:** Transfer rationale, confidence scores

#### 4. **ChemistryAgent**
- **Role:** Chemical compatibility validation
- **Input:** Ingredient list
- **Output:** Compatible ingredients, pH effects, interaction warnings
- **Audit:** Compatibility checks, validation rules

### Agent Interactions

```
KGReasoningAgent
    ↓ (organism requirements)
LiteratureAgent
    ↓ (literature evidence)
AnalogyReasoningAgent
    ↓ (analogy knowledge)
    ↓
merge_recommendations()
    ↓ (merged list)
ChemistryAgent
    ↓ (validated ingredients)
write_recommendations_yaml()
    ↓
✅ Output Files
```

---

## Checkpoint System

### Pause/Assess/Apply Pattern

Each major step creates a checkpoint for validation:

**Step 1 Checkpoint:**
```python
checkpoint_1 = auditor.create_checkpoint(
    workflow_id=workflow_id,
    step_number=1,
    session_id=kg_result.get("session_id")
)

# Save checkpoint
auditor.checkpoint_manager.save_checkpoint(checkpoint_1, audit_dir)

# Assess whether to proceed
proceed, reason = auditor.checkpoint_manager.assess_proceed(
    checkpoint_1,
    rules={"halt_on_fail": True}
)

if not proceed:
    raise WorkflowHaltedError(f"Step 1 failed: {reason}")
```

### Checkpoint Structure

```json
{
  "checkpoint_id": "checkpoint_001",
  "workflow_id": "abc123...",
  "step_number": 1,
  "timestamp": "2026-03-12T10:30:45Z",
  "session_id": "kg-reasoning-session-xyz",
  "audit_results": {
    "verdict": "PASS",
    "message": "KG reasoning completed successfully"
  },
  "metadata": {
    "agent_type": "KGReasoningAgent",
    "query": "Methylorubrum AM1 requirements"
  }
}
```

### Assessment Rules

Default rules:
- `halt_on_fail: True` - Stop workflow on FAIL verdict
- `halt_on_warning: False` - Continue on WARNING verdict
- `require_human_approval: False` - Auto-proceed without manual review

Custom rules can be specified per-checkpoint.

---

## Running the Generation

### Quick Start

```bash
# Generate MP_plus v10 with full audit
just generate-mp-plus-v10-audited
```

### Advanced Usage

```bash
# Run the script directly
uv run python scripts/generate_mp_plus_v10_with_audit.py

# With custom Python environment
python scripts/generate_mp_plus_v10_with_audit.py
```

### Requirements

- **Database:** DuckDB with MP medium ingredient data
- **Knowledge Graph:** KG-Microbe access (optional, will gracefully degrade)
- **Literature Access:** PubMed API (optional)
- **Python:** 3.10+ with dependencies installed

### Expected Output

```
================================================================================
MP_plus v10 Generation with ResearchAuditor - DEMONSTRATION
================================================================================

▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶
Starting Pipeline A: Ingredient Recommendations
▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶▶

=== Step 1/5: Organism Requirements (KG-Microbe) ===
✅ Step 1 complete: True

=== Step 2/5: Literature Discovery ===
✅ Step 2 complete: True

=== Step 3/5: Analogy Reasoning ===
✅ Step 3 complete: True

=== Step 4/5: Merge & Validate ===
  Merged 12 ingredient recommendations
✅ Step 4 complete: Validated 10 compatible ingredients

=== Step 5/5: Generate Output Files ===
✅ Recommendations written to: data/designs/MP_plus/MP_plus_v10_audited/recommendations_v10_audited.yaml

=== Final Pipeline Audit ===
✅ Pipeline A Complete!
   Recommendations: data/designs/MP_plus/MP_plus_v10_audited/recommendations_v10_audited.yaml
   Decision log: data/designs/MP_plus/MP_plus_v10_audited/decision_log_v10_audited.json
   Audit report (JSON): data/designs/MP_plus/MP_plus_v10_audited/audits/{workflow_id}/audit_report.json
   Audit report (MD): data/designs/MP_plus/MP_plus_v10_audited/audits/{workflow_id}/AUDIT_REPORT.md
   Overall verdict: PASS

================================================================================
✅ MP_plus_v10 Generation Complete with Full Audit Trail
================================================================================
```

---

## Output Files

### Primary Outputs

#### 1. **recommendations_v10_audited.yaml**

Ingredient recommendations with validation status:

```yaml
version: v10_audited
generated_at: '2026-03-12T10:45:30Z'
organism: Methylorubrum extorquens AM1
base_medium: MP
recommended_supplements:
  - ingredient: Biotin
    source: literature
    rationale: Essential cofactor for carboxylase enzymes
    concentration_range: 0.1-1.0 µM
  - ingredient: Thiamine
    source: knowledge_graph
    rationale: Required for central carbon metabolism
    concentration_range: 1-10 µM
  # ... more ingredients
validation_status: passed
```

#### 2. **decision_log_v10_audited.json**

Complete decision trail:

```json
{
  "workflow_id": "abc123-def456-...",
  "generated_at": "2026-03-12T10:45:30Z",
  "steps": [
    {
      "step": 1,
      "agent": "KGReasoningAgent",
      "status": "completed"
    },
    {
      "step": 2,
      "agent": "LiteratureAgent",
      "status": "completed"
    }
    // ... more steps
  ],
  "checkpoints": 4,
  "recommendations_count": 10
}
```

### Audit Outputs

#### 3. **audit_report.json**

Machine-readable audit report:

```json
{
  "verdict": "PASS",
  "pipeline_id": "mp_plus_v10_recommendations_abc123...",
  "workflow_id": "abc123-def456-...",
  "timestamp": "2026-03-12T10:45:30Z",
  "file_audit": {
    "files_expected": [],
    "files_found": [],
    "validation_status": "PASS"
  },
  "verification": {
    "valid": true,
    "verified_files": []
  }
}
```

#### 4. **AUDIT_REPORT.md**

Human-readable audit report (example excerpt):

```markdown
# Audit Report: MP_plus v10 Recommendations

**Workflow ID:** abc123-def456-...
**Generated:** 2026-03-12 10:45:30 UTC
**Overall Verdict:** ✅ PASS

## Pipeline Summary

- **Type:** mp_plus_v10_recommendations
- **Steps:** 5
- **Checkpoints:** 4
- **Duration:** 12.3 minutes

## Checkpoint Results

### Checkpoint 1: KG-Microbe Analysis
- **Status:** ✅ PASS
- **Agent:** KGReasoningAgent
- **Timestamp:** 2026-03-12 10:32:15 UTC

### Checkpoint 2: Literature Discovery
- **Status:** ✅ PASS
- **Agent:** LiteratureAgent
- **Timestamp:** 2026-03-12 10:38:42 UTC

...
```

#### 5. **Checkpoints/**

Individual checkpoint files:

```
audits/{workflow_id}/checkpoints/
├── checkpoint_001.json  # KG-Microbe step
├── checkpoint_002.json  # Literature step
├── checkpoint_003.json  # Analogy step
└── checkpoint_004.json  # Validation step
```

---

## Audit Reports

### Report Types

1. **JSON Reports:** Machine-readable, suitable for automation
2. **Markdown Reports:** Human-readable, suitable for documentation
3. **Checkpoint Files:** Per-step validation records

### Using Audit Reports

**Verify workflow completed successfully:**
```bash
jq '.verdict' audits/*/audit_report.json
# Output: "PASS"
```

**Check individual checkpoints:**
```bash
jq '.verdict' audits/*/checkpoints/checkpoint_*.json
# Output: "PASS" (for each checkpoint)
```

**View human-readable summary:**
```bash
cat audits/*/AUDIT_REPORT.md
```

### Integration with Documentation

Audit reports can be directly included in scientific manuscripts or documentation:

```markdown
# Methods: MP Medium Enhancement

Medium enhancement recommendations were generated using a multi-agent
workflow with continuous audit monitoring (ResearchAuditor v1.0).

The workflow consisted of 5 steps with checkpoint validation at each stage
(see Audit Report: audits/{workflow_id}/AUDIT_REPORT.md).

All steps completed successfully (verdict: PASS), with full provenance
tracking enabled.
```

---

## Troubleshooting

### Common Issues

#### Issue: Workflow Halted at Step 1

**Error:**
```
❌ Workflow halted: Step 1 failed: KG-Microbe unavailable
```

**Solution:**
- Check KG-Microbe connection
- Verify database access
- Review checkpoint_001.json for detailed error

#### Issue: Missing Agent Dependencies

**Error:**
```
ModuleNotFoundError: No module named 'microgrowagents.agents.kg_reasoning_agent'
```

**Solution:**
```bash
# Reinstall dependencies
uv sync

# Verify installation
uv run python -c "from microgrowagents.agents.kg_reasoning_agent import KGReasoningAgent; print('OK')"
```

#### Issue: Audit Report Not Generated

**Error:**
```
FileNotFoundError: audit_report.json not found
```

**Solution:**
- Check if workflow completed (look for "Pipeline A Complete" message)
- Verify output directory: `data/designs/MP_plus/MP_plus_v10_audited/audits/`
- Check for WorkflowHaltedError in console output

### Debug Mode

Enable verbose logging:

```python
# In scripts/generate_mp_plus_v10_with_audit.py
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Support

- **Tests:** Run `uv run pytest tests/agents/test_research_auditor.py -v`
- **Documentation:** See `docs/AGENTS_SKILLS_TOOLS.md`
- **Issues:** Check `.claude/provenance/sessions/` for session logs

---

## Future Enhancements

### Pipeline B: Experimental Design

**Planned Features:**
- MaxPro-optimized plate layouts
- Blocking strategy for batch effects
- Concentration range optimization
- Pipetting protocol generation

**Integration Point:**
```python
# Future: Pipeline B
design_result = generate_mp_plus_v10_plate_design(
    recommendations=rec_result["recommendations"]
)
```

### Enhanced Validation

**Planned:**
- LinkML schema validation for recommendations
- Chemical compatibility scoring
- Cost optimization
- Literature citation verification

### Real-Time Monitoring

**Planned:**
- Live progress dashboard
- Email notifications on checkpoint failures
- Slack/Teams integration
- Workflow resumption after interruption

---

## See Also

- **ResearchAuditor Documentation:** `docs/RESEARCH_AUDITOR.md`
- **Agents Reference:** `docs/AGENTS_SKILLS_TOOLS.md`
- **Test Suite:** `tests/agents/test_research_auditor.py`
- **Checkpoint Manager:** `src/microgrowagents/utils/checkpoint_manager.py`
