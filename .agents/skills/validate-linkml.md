# validate-linkml Skill

Validate YAML/JSON files against LinkML schemas with iterative error fixing.

## Overview

The `validate-linkml` skill wraps the `linkml-validate` command to provide:

- **Structured error reporting** - Parse validation errors into actionable dicts
- **Auto-detection** - Automatically detect target class from file content
- **Batch validation** - Validate single files, directories, or glob patterns
- **Iterative fixing** - Enable validate → fix → re-validate loops
- **Integration-ready** - Designed for use in prompts and workflows

## Usage

### Basic Validation

**Using just command (recommended):**
```bash
# Validate single file
just validate-linkml data/designs/MP_plus/MP_plus_v13/recommendations_v13.yaml

# Validate with verbose output
just validate-linkml data/designs/MP_plus/MP_plus_v13/recommendations_v13.yaml --verbose

# Validate directory (all YAML/JSON files)
just validate-linkml data/designs/MP_plus/MP_plus_v13/

# Validate decision log with target class
just validate-linkml decision_log.json --target_class ProvenanceMetadata
```

**Using Python script directly:**
```bash
# Validate single file
uv run python scripts/validate_linkml_cli.py --target recommendations_v13.yaml

# Validate directory
uv run python scripts/validate_linkml_cli.py --target data/designs/MP_plus/MP_plus_v13/

# Validate with glob pattern
uv run python scripts/validate_linkml_cli.py --target 'data/designs/*/recommendations_*.yaml'
```

**Using Python API:**
```python
from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill

skill = ValidateLinkMLSkill()
result = skill.execute(target="recommendations_v13.yaml")

if result["success"]:
    print("✅ Validation passed!")
else:
    print(f"❌ {result['data']['total_errors']} errors found")
```

### Advanced Options

```bash
# Specify target class explicitly
validate-linkml --target decision_log.json --target_class ProvenanceMetadata

# Use custom schema
validate-linkml --target file.yaml --schema_path custom_schema.yaml

# Strict mode (fail on warnings)
validate-linkml --target file.yaml --strict

# Disable additional context
validate-linkml --target file.yaml --include_context false
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `target` | str | Yes | - | File path, directory, or glob pattern to validate |
| `schema_path` | str | No | `src/microgrowagents/schema/mp_plus_schema.yaml` | Path to LinkML schema YAML file |
| `target_class` | str | No | `MPPlusRecommendationSet` | LinkML class to validate against |
| `strict` | bool | No | `False` | Fail on warnings (not just errors) |
| `include_context` | bool | No | `True` | Include additional context in error reports |

### Target Class Options

- `MPPlusRecommendationSet` - MP_plus recommendation files (auto-detected from `metadata:` + `additional_ingredients:`)
- `ProvenanceMetadata` - Decision logs and provenance files (auto-detected from `decisions:` + `skills_used:`)
- `Decision` - Individual decision objects

## Output Format

```json
{
  "success": true/false,
  "data": {
    "files_validated": 1,
    "total_errors": 0,
    "total_warnings": 0,
    "validation_results": [
      {
        "file": "recommendations_v13.yaml",
        "valid": true,
        "error_count": 0,
        "errors": []
      }
    ]
  },
  "metadata": {
    "schema_path": "src/microgrowagents/schema/mp_plus_schema.yaml",
    "target_class": "MPPlusRecommendationSet",
    "strict_mode": false
  }
}
```

### Error Structure

When validation fails, each error includes:

```json
{
  "file": "recommendations_v13.yaml",
  "line": 15,  // optional
  "field": "concentration_min",
  "constraint": "minimum_value",
  "message": "[ERROR] value -1.0 violates minimum_value constraint (0)",
  "fix_suggestion": "Increase value to meet minimum constraint"
}
```

### Constraint Types

| Constraint | Description | Fix Suggestion |
|------------|-------------|----------------|
| `required` | Missing required field | Add missing required field: {field_name} |
| `minimum_value` | Value below minimum | Increase value to meet minimum constraint |
| `maximum_value` | Value above maximum | Decrease value to meet maximum constraint |
| `pattern` | Value doesn't match regex | Update value to match required pattern/format |
| `permissible_values` | Value not in allowed set | Change value to one of the allowed options |
| `type` | Wrong data type | Change value to correct data type |
| `unique` | Duplicate value | Remove duplicate value or ensure uniqueness |

## Integration with Prompts

### Validation Checkpoint Pattern

Use in prompts after file generation:

```markdown
### Step 7: Validate Outputs

**CRITICAL: Validate all outputs against LinkML schema**

```bash
# Validate recommendations YAML
validate-linkml --target data/designs/MP_plus/MP_plus_v13_experimental/recommendations_v13_experimental.yaml

# Validate decision log
validate-linkml --target data/designs/MP_plus/MP_plus_v13_experimental/decision_log_v13_experimental.json --target_class ProvenanceMetadata
```

**Iterative Fix Loop:**
1. Call validate-linkml
2. If errors found:
   - Read error details (file, line, field, constraint, fix suggestion)
   - Use Edit tool to apply fixes
   - Re-call validate-linkml
3. Repeat until validation passes (max 3 iterations)
4. If still failing after 3 iterations, report to user

**Success Criteria:**
- ✅ All YAML files validate successfully
- ✅ All JSON files validate successfully
- ✅ No schema constraint violations
```

### Iterative Fix Loop Example

```python
# Pseudo-code for prompt workflow
max_iterations = 3
for attempt in range(max_iterations):
    result = validate_linkml(target="recommendations_v13.yaml")

    if result["success"]:
        break

    # Parse errors and apply fixes
    for error in result["data"]["validation_results"][0]["errors"]:
        field = error["field"]
        fix = error["fix_suggestion"]

        # Use Edit tool to apply fix based on suggestion
        if error["constraint"] == "required":
            # Add missing field
            edit_file(add_field=field)
        elif error["constraint"] == "minimum_value":
            # Update value
            edit_file(update_field=field, new_value=0.0)
        # ... handle other constraints

    if attempt == max_iterations - 1:
        report_to_user("Validation failed after 3 attempts")
```

## Auto-Detection Logic

The skill automatically detects the target class from file content:

### MPPlusRecommendationSet (YAML)
```yaml
metadata:
  version: v13
  prompt_file: test.md
  organism: AM1
additional_ingredients:
  - id: ADD_001
    ...
```

### ProvenanceMetadata (YAML)
```yaml
decisions:
  - decision_id: D1
    ...
skills_used:
  - skill_name: design-maxpro-optblock
    ...
```

### ProvenanceMetadata (JSON)
```json
{
  "decisions": [...],
  "total_decisions": 5,
  "skills_used": [...]
}
```

## Common Use Cases

### 1. Validate After Generation

```bash
# In v13 experimental analysis prompt
validate-linkml --target recommendations_v13_experimental.yaml
validate-linkml --target decision_log_v13_experimental.json --target_class ProvenanceMetadata
```

### 2. Batch Validation

```bash
# Validate all v13 files
validate-linkml --target 'data/designs/MP_plus/MP_plus_v13*/recommendations_*.yaml'

# Validate all decision logs
validate-linkml --target 'data/designs/MP_plus/*/decision_log_*.json' --target_class ProvenanceMetadata
```

### 3. Pre-Commit Validation

```bash
# Validate changed files before commit
validate-linkml --target data/designs/MP_plus/MP_plus_v13_experimental/
```

### 4. Schema Migration Testing

```bash
# Test old files against new schema
validate-linkml --target data/designs/MP_plus/MP_plus_v9/recommendations_v9.yaml \\
  --schema_path src/microgrowagents/schema/mp_plus_schema_v2.yaml
```

## Error Handling

### File Not Found
```json
{
  "success": false,
  "error": "No files found: /nonexistent/path/*.yaml"
}
```

### Schema Not Found
```json
{
  "success": false,
  "error": "Schema not found: custom_schema.yaml"
}
```

### linkml-validate Not Installed
```json
{
  "success": false,
  "data": {
    "validation_results": [{
      "errors": [{
        "constraint": "tool_missing",
        "message": "linkml-validate not installed",
        "fix_suggestion": "Install linkml: uv add linkml"
      }]
    }]
  }
}
```

### Validation Timeout
```json
{
  "success": false,
  "data": {
    "validation_results": [{
      "errors": [{
        "constraint": "timeout",
        "message": "Validation timed out (>30s)",
        "fix_suggestion": "Check for circular references or very large file size"
      }]
    }]
  }
}
```

## Best Practices

1. **Always validate after generation** - Catch schema violations early
2. **Use auto-detection** - Let the skill infer target class when possible
3. **Fix iteratively** - Apply fixes one at a time and re-validate
4. **Check all files** - Validate both main YAML and decision logs
5. **Use in CI/CD** - Integrate into automated testing pipelines

## Limitations

- **30-second timeout** - Very large files may timeout
- **Pattern matching** - Error parsing relies on linkml-validate output format
- **Single schema** - Each invocation validates against one schema
- **No auto-fix** - Skill reports errors but doesn't modify files

## Related Commands

- `linkml-validate` - Underlying validation tool
- `scripts/validate_mp_plus_with_provenance.py` - Batch validation script
- `just validate-experimental` - Project-specific validation command

## Version History

- **v1.0.0** (2026-02-14) - Initial release
  - Validates MPPlusRecommendationSet and ProvenanceMetadata
  - Auto-detects target class from file content
  - Supports file, directory, and glob pattern validation
  - Provides actionable fix suggestions for 7 constraint types
  - Enables iterative validation loops in prompts
