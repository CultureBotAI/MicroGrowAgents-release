# validate-linkml Integration Example

This example demonstrates how the `validate-linkml` skill integrates into the v13 experimental analysis workflow.

## Workflow Integration

### 1. Generate Recommendations (Steps 1-6)

The prompt generates multiple output files:
```
data/designs/MP_plus/MP_plus_v13_experimental/
├── recommendations_v13_experimental.yaml      ← Must validate
├── decision_log_v13_experimental.json         ← Must validate
├── top_performers_dual_objective_v13.tsv
├── ingredient_range_optimization_v13.tsv
└── ...
```

### 2. Validate Outputs (Step 7)

**Command:**
```bash
# Validate main recommendations
validate-linkml --target data/designs/MP_plus/MP_plus_v13_experimental/recommendations_v13_experimental.yaml
```

**Successful Output:**
```json
{
  "success": true,
  "data": {
    "files_validated": 1,
    "total_errors": 0,
    "validation_results": [{
      "file": "recommendations_v13_experimental.yaml",
      "valid": true,
      "error_count": 0
    }]
  }
}
```

### 3. Handle Validation Errors (If Any)

**Failed Output:**
```json
{
  "success": false,
  "data": {
    "files_validated": 1,
    "total_errors": 4,
    "validation_results": [{
      "file": "recommendations_v13_experimental.yaml",
      "valid": false,
      "error_count": 4,
      "errors": [
        {
          "field": "prompt_file",
          "constraint": "required",
          "message": "'prompt_file' is a required property in /metadata",
          "fix_suggestion": "Add missing required field: prompt_file"
        },
        {
          "field": "version",
          "constraint": "pattern",
          "message": "'v13_test' does not match '^v[0-9]+(_agentic|_experimental)?$'",
          "fix_suggestion": "Update value to match required pattern/format"
        }
      ]
    }]
  }
}
```

### 4. Apply Fixes Iteratively

**Iteration 1: Fix missing prompt_file**

Use Edit tool to add:
```yaml
metadata:
  version: v13_test  # Still wrong
  prompt_file: "SUGGEST_ADDITIONAL_INGREDIENTS__EXPERIMENTAL_ANALYSIS__ME_AM1_v13.md"  # Fixed!
```

Re-validate:
```bash
validate-linkml --target recommendations_v13_experimental.yaml
# Error count: 3 (down from 4)
```

**Iteration 2: Fix version pattern**

Use Edit tool to change:
```yaml
metadata:
  version: v13_experimental  # Fixed!
  prompt_file: "SUGGEST_ADDITIONAL_INGREDIENTS__EXPERIMENTAL_ANALYSIS__ME_AM1_v13.md"
```

Re-validate:
```bash
validate-linkml --target recommendations_v13_experimental.yaml
# Error count: 2 (down from 3)
```

**Iteration 3: Continue until success**

Repeat until:
```bash
validate-linkml --target recommendations_v13_experimental.yaml
# Success: true, total_errors: 0 ✅
```

## Real-World Example

### Scenario: Generated file has 3 errors

**Initial validation:**
```bash
validate-linkml --target recommendations_v13_experimental.yaml
```

**Output:**
```
❌ Validation failed:
  1. Missing required field: organism
  2. Missing required field: base_medium
  3. Pattern mismatch: version 'v13' should be 'v13_experimental'
```

**Fix 1: Add organism**
```yaml
# Before
metadata:
  version: v13

# After
metadata:
  version: v13
  organism: Methylorubrum extorquens AM-1
```

**Fix 2: Add base_medium**
```yaml
metadata:
  version: v13
  organism: Methylorubrum extorquens AM-1
  base_medium: ME_AM1
```

**Fix 3: Update version**
```yaml
metadata:
  version: v13_experimental  # Changed from v13
  organism: Methylorubrum extorquens AM-1
  base_medium: ME_AM1
```

**Final validation:**
```bash
validate-linkml --target recommendations_v13_experimental.yaml
# ✅ Success! All files valid.
```

## Batch Validation

Validate all files in directory:

```bash
validate-linkml --target data/designs/MP_plus/MP_plus_v13_experimental/
```

**Output:**
```json
{
  "success": true,
  "data": {
    "files_validated": 5,
    "total_errors": 0,
    "validation_results": [
      {"file": "recommendations_v13_experimental.yaml", "valid": true},
      {"file": "decision_log_v13_experimental.json", "valid": true},
      {"file": "skills_usage_v13.tsv", "valid": false, "error_count": 2},
      ...
    ]
  }
}
```

## Provenance Validation

Validate decision log with explicit target class:

```bash
validate-linkml --target decision_log_v13_experimental.json --target_class ProvenanceMetadata
```

**Expected Structure:**
```json
{
  "version": "v13_experimental",
  "generated": "2026-02-14T10:30:00",
  "total_decisions": 12,
  "decisions": [
    {
      "timestamp": "2026-02-14T10:31:00",
      "phase": "pareto_optimization",
      "decision_type": "weight_selection",
      "decision": {"growth_weight": 0.5, "ree_weight": 0.5},
      "rationale": "Equal weighting for dual objectives"
    }
  ],
  "skills_used": [
    {
      "skill_name": "GapMindAgent",
      "invocation_count": 1,
      "success": true
    }
  ]
}
```

## Common Patterns

### Pattern 1: Validate then Proceed

```python
# In prompt execution
result = validate_linkml(target="recommendations_v13_experimental.yaml")

if result["success"]:
    print("✅ Validation passed - proceeding to next step")
    # Continue with workflow
else:
    print(f"❌ Found {result['data']['total_errors']} errors")
    # Apply fixes and retry
```

### Pattern 2: Iterative Fix Loop (Max 3 iterations)

```python
max_iterations = 3

for i in range(max_iterations):
    result = validate_linkml(target="recommendations_v13_experimental.yaml")

    if result["success"]:
        print(f"✅ Validation passed on iteration {i+1}")
        break

    # Parse errors and apply fixes
    for error in result["data"]["validation_results"][0]["errors"]:
        print(f"Fixing: {error['field']} - {error['constraint']}")
        apply_fix(error)  # Use Edit tool

    if i == max_iterations - 1:
        print("❌ Validation failed after 3 iterations - reporting to user")
        report_errors(result)
```

### Pattern 3: Comprehensive Validation

```python
# Validate all critical files
files_to_validate = [
    "recommendations_v13_experimental.yaml",
    "decision_log_v13_experimental.json"
]

all_valid = True
for file in files_to_validate:
    result = validate_linkml(target=f"data/designs/MP_plus/MP_plus_v13_experimental/{file}")
    if not result["success"]:
        all_valid = False
        print(f"❌ {file}: {result['data']['total_errors']} errors")

if all_valid:
    print("✅ All files validated successfully!")
```

## Success Metrics

After validation completes:

```
✅ Validation Summary:
  - Files validated: 5
  - Total errors: 0
  - Schema violations: 0
  - Required fields: All present
  - Pattern compliance: 100%
  - Type correctness: 100%

✅ Ready for:
  - Provenance tracking
  - Version control commit
  - Downstream analysis
  - Publication/sharing
```

## Troubleshooting

### Issue: "No files found"
**Solution:** Check that target path exists and uses absolute path

### Issue: "Schema not found"
**Solution:** Provide explicit schema_path parameter:
```bash
validate-linkml --target file.yaml --schema_path /absolute/path/to/schema.yaml
```

### Issue: "Validation timeout"
**Solution:** File may be too large or have circular references - check file size and structure

### Issue: Auto-detection fails
**Solution:** Specify target class explicitly:
```bash
validate-linkml --target file.yaml --target_class MPPlusRecommendationSet
```

## Best Practices

1. **Validate early and often** - Don't wait until the end
2. **Fix errors incrementally** - One fix at a time, re-validate after each
3. **Use auto-detection** - Let the skill infer target class when possible
4. **Check all files** - Validate both YAML and JSON outputs
5. **Document fixes** - Note what was changed in provenance log
6. **Version control** - Commit only validated files

## Integration Checklist

- [ ] Step 7 added to workflow (after file generation)
- [ ] Validation commands included in prompt
- [ ] Iterative fix loop documented
- [ ] Success criteria updated to require validation
- [ ] Common errors listed with fixes
- [ ] Validation added to CI/CD pipeline (optional)
- [ ] Team trained on validation workflow
