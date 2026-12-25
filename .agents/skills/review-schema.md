# review-schema

**Category:** meta
**Description:** Audit LinkML schemas for usage gaps and manual reimplementations

## Purpose

This skill scans the MicroGrowAgents codebase to identify:
- Orphaned schemas (defined but not used in code)
- Manual schema validation reimplementations (should use `linkml-validate`)
- Missing input/output validation
- Data I/O points without schema validation
- Schemas missing Python dataclasses

The skill generates both machine-readable (JSON) and human-readable (Markdown) reports with prioritized remediation recommendations.

## Usage

### Via justfile (recommended)

```bash
# Run schema review with default output location
just review-schema

# Run with custom output directory
just review-schema outputs/schema_review_2026-03-06
```

### Via Python

```python
from pathlib import Path
from microgrowagents.agents.analysis.schema_review_agent import SchemaReviewAgent

# Run review
agent = SchemaReviewAgent()
result = agent.run()

# Export reports
paths = agent.export_report(result, Path("outputs/schema_review"))

# Check summary
print(f"Total schemas: {result['summary']['total_schemas']}")
print(f"Total findings: {result['summary']['total_findings']}")
print(f"  Errors: {result['summary']['findings_by_severity']['error']}")
print(f"  Warnings: {result['summary']['findings_by_severity']['warning']}")
print(f"  Info: {result['summary']['findings_by_severity']['info']}")
```

### Via Skill API

```python
from microgrowagents.skills.meta.review_schema import SchemaReviewSkill

skill = SchemaReviewSkill()
result = skill.execute(
    project_root=".",
    strict=False,
)

if result["success"]:
    data = result["data"]
    print(f"Found {len(data['schemas'])} schemas")
    print(f"Found {len(data['findings'])} findings")
```

## Output Files

The agent generates three files in the output directory:

1. **schema_review_report.json** - Complete machine-readable results
   - All discovered schemas with metadata
   - All validation usages found
   - All data I/O points
   - All findings with evidence
   - Summary statistics

2. **SCHEMA_REVIEW_REPORT.md** - Human-readable remediation roadmap
   - Executive summary
   - Schema inventory table
   - Findings organized by severity (errors/warnings/info)
   - Prioritized recommended actions

3. **metadata.json** - Execution metadata
   - Agent version and timestamp
   - Project paths
   - Finding counts by severity

## Finding Categories

### Errors (Priority 1-2)
- **manual_reimplementation** - Manual schema validation code that should use `linkml-validate`
- **orphan_schema** - Schema defined but never used in code (may be obsolete)

### Warnings (Priority 2-3)
- **missing_validation** - Data read/write without schema validation
- **schema_gap** - Schema exists but code doesn't use it for validation

### Info (Priority 4-5)
- **missing_dataclasses** - Schema lacks generated Python dataclasses
- **ci_gap** - Schema validation not integrated into CI/CD pipeline

## Examples of Findings

### Manual Reimplementation (Error)

```
Priority 1: Manual schema validation at src/microgrowagents/utils/schema_validation.py:15
- Schema: experimental_design_schema
- Category: manual_reimplementation
- Recommendation: Replace with linkml-validate for consistency
- Effort: medium
```

**Action:** Replace manual validation functions with `ValidateLinkMLSkill`.

### Missing Input Validation (Warning)

```
Priority 2: Data read at src/microgrowagents/database/loader.py:140 without validation
- Schema: mp_medium_schema
- Category: missing_validation
- Recommendation: Add linkml-validate call before loading data
- Effort: low
```

**Action:** Add validation before loading CSV into DuckDB:

```python
from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill

# Validate before loading
validator = ValidateLinkMLSkill()
result = validator.execute(
    target="data/raw/mp_medium_ingredient_properties.csv",
    schema_path="src/microgrowagents/schema/mp_medium_schema.yaml",
    target_class="MPMediumDataset",
)

if not result["success"]:
    raise ValueError(f"Validation failed: {result['error']}")

# Now safe to load
df = pd.read_csv("data/raw/mp_medium_ingredient_properties.csv")
```

## Parameters

- **project_root** (str, optional) - Root directory of project (default: ".")
- **schema_dir** (str, optional) - Directory containing LinkML schemas (default: project_root/src/microgrowagents/schema)
- **src_dir** (str, optional) - Directory containing source code (default: project_root/src/microgrowagents)
- **scripts_dir** (str, optional) - Directory containing scripts (default: project_root/scripts)
- **strict** (bool, optional) - Strict mode: promote warnings to errors (default: False)

## Related Skills

- **validate-linkml** - Validate specific YAML/JSON files against LinkML schemas
- **validate-skill** - Validate skill implementations for compliance

## When to Use

Run schema review:
- After adding a new LinkML schema to ensure it gets used
- Before major refactoring to identify technical debt
- When suspecting schema drift (manual code diverging from schemas)
- As part of periodic codebase health checks
- After failed validation to understand coverage gaps

## Workflow Integration

### CI/CD Integration

Add to `.github/workflows/schema-review.yml`:

```yaml
name: Schema Review
on:
  pull_request:
  schedule:
    - cron: '0 0 * * 0'  # Weekly on Sunday

jobs:
  schema-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run schema review
        run: |
          just review-schema outputs/schema_review_ci
      - name: Upload report
        uses: actions/upload-artifact@v3
        with:
          name: schema-review-report
          path: outputs/schema_review_ci/
```

### Pre-commit Hook

Add to `.pre-commit-config.yaml`:

```yaml
- repo: local
  hooks:
    - id: schema-review
      name: Schema Review
      entry: just review-schema
      language: system
      pass_filenames: false
      files: '\.(yaml|py)$'
```

## Success Criteria

Good schema health means:
- ✅ All schemas have Python dataclasses (`gen-python` run)
- ✅ No manual reimplementations (use `linkml-validate` instead)
- ✅ Input data validated before loading into database
- ✅ Output data validated before writing files
- ✅ No orphaned schemas (all schemas actively used)
- ✅ Schema validation integrated into CI/CD

## Limitations

- **Static analysis only** - Uses AST inspection, doesn't execute code
- **Heuristic matching** - May miss indirect schema usage (e.g., via variables)
- **No runtime validation** - Can't detect schemas loaded dynamically
- **False positives possible** - May flag intentional manual validation for edge cases

## Notes

- The skill is **read-only** and makes no changes to code
- **No database required** - Pure static analysis
- **Fast execution** - Typically completes in <10 seconds
- **Safe to run frequently** - Ideal for CI/CD integration
