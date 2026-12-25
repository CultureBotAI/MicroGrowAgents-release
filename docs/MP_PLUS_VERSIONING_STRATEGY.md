# MP_plus Versioning and Reproducibility Strategy

**Date:** 2026-02-11
**Purpose:** Ensure consistent output formats across versions

---

## Current Status: Reproducibility Analysis

### ✅ What IS Reproducible

**1. File Names (Standard Schema)**
- Core 10 files follow fixed schema pattern
- Pattern: `{base_name}_v{N}.{ext}` or `{base_name}_v{N}_{variant}.{ext}`
- Examples:
  - `recommendations_v10.yaml` → `recommendations_v11_agentic.yaml`
  - `recommendations_additional.tsv` (no version suffix - consistent)
  - `prioritization_ranking.tsv` (no version suffix - consistent)

**2. File Formats**
- YAML: LinkML schema-compliant (`mp_plus_schema.yaml`)
- TSV: Tab-separated, consistent headers
- CSV: Comma-separated, consistent columns
- JSON: Structured with `version` field
- MD: Markdown with consistent sections

**3. Directory Structure**
```
data/designs/MP_plus/
├── MP_plus_v10/              # Deterministic
├── MP_plus_v11_agentic/      # Agentic
└── MP_plus_v{N}_{approach}/  # Future versions
```

**4. Content Structure**
- All versions follow `mp_plus_schema.yaml` v1.2.1
- Required fields remain consistent
- Additional fields are additive (backward compatible)

### ⚠️ What Is NOT Fully Reproducible

**1. Agentic Decision Variability**
- LLM may make different decisions on each run
- Query generation could vary
- Threshold selection might differ
- **Solution:** Decision log provides audit trail

**2. Version-Specific Naming**
- Some files include version in name: `recommendations_v11_agentic.yaml`
- Some files don't: `recommendations_additional.tsv`
- **Issue:** Inconsistent versioning pattern

**3. Agentic-Specific Files**
- `decision_log_v11_agentic.json` - unique to agentic approach
- `comparison_v10_v11.tsv` - specific to comparing versions
- `skills_usage_v11.tsv` - unique to agentic approach
- **Issue:** Not in standard schema

---

## Proposed Versioning Strategy

### Version Numbering Convention

```
MP_plus_v{MAJOR}_{approach}/
```

**Examples:**
- `MP_plus_v10/` - Deterministic (no suffix needed, default)
- `MP_plus_v11_agentic/` - Agentic approach
- `MP_plus_v12_hybrid/` - Hybrid approach (future)
- `MP_plus_v13/` - Deterministic v2

**Rules:**
1. Major version increments with significant changes
2. Approach suffix when using non-default method
3. Default (deterministic) doesn't need suffix

### File Naming Convention

#### Standard Schema Files (Always Consistent)

**Core Files (3) - NO version suffix:**
```
recommendations_additional.tsv
recommendations_summary_table.csv
tier_2d_toxicity_flagging_report.tsv
```

**Category Files (2) - NO version suffix:**
```
recommendations_alternates.tsv
analogy_discovery_details.tsv
```

**Analysis Files (2) - NO version suffix:**
```
prioritization_ranking.tsv
discovery_method_summary.tsv
```

**Literature Files (2) - NO version suffix:**
```
recommendations_literature_discovered.tsv
literature_search_log.json
```

**Documentation (3) - NO version suffix:**
```
README.md
GENERATION_SUMMARY.md
FILE_MANIFEST.md
```

#### Version-Specific Files (Include version)

**Main YAML - ALWAYS includes version:**
```
recommendations_v10.yaml          # Deterministic
recommendations_v11_agentic.yaml  # Agentic
recommendations_v12_hybrid.yaml   # Hybrid (future)
```

**Rationale:** Main file serves as version identifier

#### Approach-Specific Files (Optional, include approach)

**Agentic-specific:**
```
decision_log_v11_agentic.json     # Only for agentic
comparison_v10_v11.tsv             # Only for comparisons
skills_usage_v11.tsv               # Only for agentic
```

**Deterministic-specific:**
```
(none currently - deterministic is baseline)
```

**Future approach-specific:**
```
reinforcement_log_v12_hybrid.json  # Only for RL-based
multi_agent_consensus_v13.json     # Only for multi-agent
```

---

## Schema Versioning Strategy

### Current Schema: v1.2.1

Location: `src/microgrowagents/schema/mp_plus_schema.yaml`

**Core Structure (DO NOT CHANGE):**
```yaml
# Required fields (v1.0+)
recommendations:
  - ingredient: string
    chebi_id: string (optional)
    category: string
    discovery_method: string

# Extended fields (v1.2+)
metadata:
  version: string
  generated: datetime
  organism: string
```

**Adding Fields (Backward Compatible):**
```yaml
# v1.3 could add:
metadata:
  decision_count: integer      # NEW (agentic-specific)
  skills_used: array[string]   # NEW (agentic-specific)
  # Old fields still present
```

### Schema Compatibility Matrix

| Schema Version | v10 | v11_agentic | v12 (future) |
|---------------|-----|-------------|--------------|
| v1.0 (core) | ✅ | ✅ | ✅ |
| v1.2 (extended) | ✅ | ✅ | ✅ |
| v1.3 (agentic) | ⚠️ Optional | ✅ | ✅ |

**Rules:**
1. Never remove required fields
2. New fields are optional (backward compatible)
3. Schema version in all YAML files
4. Validate against schema on generation

---

## Ensuring Reproducibility

### 1. Deterministic Reproducibility (v10-style)

**Guaranteed Same Output:**
```python
# Fixed seed
SEED = 42

# Fixed parameters
factors = [
    {"name": "Methanol", "min": 15.0, "max": 750.0, ...}
]

# Deterministic algorithm
result = agent.run(seed=SEED, factors=factors)
# → Same input → Same output
```

**File Output:** Identical every time

### 2. Agentic Reproducibility (v11-style)

**Variable Output BUT Logged:**
```python
# Variable decisions (LLM-based)
queries = llm_generate_queries(context)

# LOG DECISION
self.log_decision(
    decision=queries,
    rationale="Why this decision was made"
)

# Output varies, but decisions are logged
```

**File Output:**
- Content may vary (LLM decisions)
- Decision log provides audit trail
- Can analyze why decisions were made

### 3. Hybrid Reproducibility (v12-future)

**Best of Both:**
```python
# Phase 1: Agentic discovery (variable)
optimal_params = agentic_discovery(context)
log_decisions(optimal_params)

# Phase 2: Deterministic execution (reproducible)
result = deterministic_run(params=optimal_params, seed=SEED)
# → Same params → Same output
```

**File Output:**
- Deterministic results (reproducible)
- Agentic decision log (explains parameter choice)

---

## File Format Standards

### YAML Files

**Required Structure:**
```yaml
version: "v{N}_{approach}"     # REQUIRED
generated: "ISO-8601-datetime"  # REQUIRED
organism: "string"              # REQUIRED
approach: "deterministic|agentic|hybrid"  # REQUIRED
recommendations: [...]          # REQUIRED
metadata: {...}                 # OPTIONAL
```

**Example:**
```yaml
version: "v11_agentic"
generated: "2026-02-11T20:46:10.215323"
organism: "Methylorubrum extorquens AM-1"
approach: "agentic_skills_framework"
recommendations:
  - ingredient: "Lanthanum"
    # ...
metadata:
  decision_count: 3
  skills_used: ["recommend-media", "predict-growth"]
```

### TSV Files

**Standard Headers (DO NOT CHANGE ORDER):**
```tsv
Ingredient\tCHEBI_ID\tCategory\tDiscovery_Method\tNotes
```

**Adding Columns (Backward Compatible):**
```tsv
# v10
Ingredient\tCHEBI_ID\tCategory\tDiscovery_Method\tNotes

# v11 (add to end)
Ingredient\tCHEBI_ID\tCategory\tDiscovery_Method\tNotes\tDecision_Rationale
```

**Rules:**
1. Never reorder existing columns
2. Never remove existing columns
3. Add new columns to end
4. Document in FILE_MANIFEST.md

### JSON Files

**Required Structure:**
```json
{
  "version": "v{N}_{approach}",
  "generated": "ISO-8601-datetime",
  "total_*": 0,
  "data": [...]
}
```

**Agentic-Specific (decision_log):**
```json
{
  "version": "v11_agentic",
  "generated": "2026-02-11T20:46:10.215323",
  "total_decisions": 3,
  "decisions": [
    {
      "timestamp": "ISO-8601",
      "phase": "string",
      "decision_type": "string",
      "decision": "any",
      "rationale": "string"
    }
  ]
}
```

---

## Version Migration Guide

### Upgrading from v10 → v11

**Automatically Compatible:**
- All 10 standard schema files have same structure
- Can read v10 files with v11 code
- Can compare v10 and v11 outputs

**New in v11:**
- 3 agentic-specific files (additive, not breaking)
- Enhanced metadata in YAML (optional fields)
- Decision log (new feature)

**Migration Script:**
```python
# Read v10 YAML
with open("MP_plus_v10/recommendations_v10.yaml") as f:
    v10_data = yaml.safe_load(f)

# Convert to v11 format (add agentic fields)
v11_data = {
    **v10_data,
    "version": "v11_agentic",
    "approach": "agentic_skills_framework",
    "metadata": {
        **v10_data.get("metadata", {}),
        "decision_count": 0,  # No decisions in v10
        "skills_used": []      # No skills in v10
    }
}

# Write v11 YAML
with open("MP_plus_v11/recommendations_v11_agentic.yaml", "w") as f:
    yaml.dump(v11_data, f)
```

### Creating v12 (Future)

**Copy and Modify:**
```bash
# 1. Copy v11 agentic script
cp scripts/generate_mp_plus_v11_agentic.py \
   scripts/generate_mp_plus_v12_hybrid.py

# 2. Update version references
sed -i 's/v11/v12/g' scripts/generate_mp_plus_v12_hybrid.py
sed -i 's/agentic/hybrid/g' scripts/generate_mp_plus_v12_hybrid.py

# 3. Modify approach-specific code
# (Add hybrid-specific features)

# 4. Test
uv run python scripts/generate_mp_plus_v12_hybrid.py

# 5. Verify file structure matches pattern
ls data/designs/MP_plus/MP_plus_v12_hybrid/
```

---

## Validation Strategy

### Schema Validation (Every Version)

```python
from microgrowagents.utils.mp_plus_validator import MPPlusValidator

validator = MPPlusValidator()

# Validate YAML against schema
result = validator.validate_yaml(
    "data/designs/MP_plus/MP_plus_v11_agentic/recommendations_v11_agentic.yaml",
    schema_version="1.2.1"
)

assert result["valid"], f"Schema validation failed: {result['errors']}"
```

### File Count Validation

```python
import os
from pathlib import Path

def validate_mp_plus_output(version_dir: Path, approach: str = "deterministic"):
    """Validate MP_plus output completeness."""

    # Standard files (required for ALL approaches)
    required_files = [
        "recommendations_additional.tsv",
        "recommendations_summary_table.csv",
        "recommendations_alternates.tsv",
        "analogy_discovery_details.tsv",
        "tier_2d_toxicity_flagging_report.tsv",
        "prioritization_ranking.tsv",
        "discovery_method_summary.tsv",
        "recommendations_literature_discovered.tsv",
        "literature_search_log.json",
        "README.md",
        "GENERATION_SUMMARY.md",
        "FILE_MANIFEST.md"
    ]

    # Version-specific main YAML
    yaml_pattern = version_dir / "recommendations_*.yaml"
    yaml_files = list(version_dir.glob("recommendations_*.yaml"))
    assert len(yaml_files) == 1, f"Expected 1 YAML, found {len(yaml_files)}"

    # Approach-specific files
    if approach == "agentic":
        required_files.extend([
            "decision_log_*_agentic.json",
            "skills_usage_*.tsv"
        ])

    # Check all required files exist
    missing = []
    for fname in required_files:
        if "*" in fname:
            # Glob pattern
            if not list(version_dir.glob(fname)):
                missing.append(fname)
        else:
            if not (version_dir / fname).exists():
                missing.append(fname)

    assert not missing, f"Missing files: {missing}"

    return True
```

### Format Validation

```python
def validate_tsv_format(file_path: Path, expected_headers: list[str]):
    """Validate TSV file format."""
    with open(file_path) as f:
        headers = f.readline().strip().split('\t')

    # Check headers match (order matters)
    assert headers == expected_headers, \
        f"Headers mismatch: expected {expected_headers}, got {headers}"

    return True

# Example usage
validate_tsv_format(
    Path("data/designs/MP_plus/MP_plus_v11_agentic/recommendations_additional.tsv"),
    expected_headers=["Ingredient", "CHEBI_ID", "Type", "Source", "Confidence", "Notes"]
)
```

---

## Reproducibility Checklist

### For Each New Version (v12, v13, ...)

**Schema Compliance:**
- [ ] Validates against `mp_plus_schema.yaml`
- [ ] Includes `version` field in all YAML/JSON
- [ ] Uses ISO-8601 timestamps
- [ ] Follows naming conventions

**File Structure:**
- [ ] 10 standard schema files (same names as v10/v11)
- [ ] 1 main YAML with version suffix
- [ ] Approach-specific files (if applicable)
- [ ] 3 documentation files (README, SUMMARY, MANIFEST)

**Backward Compatibility:**
- [ ] Can read previous version YAMLs
- [ ] New fields are optional (not required)
- [ ] Column order unchanged in TSV files
- [ ] File names follow conventions

**Testing:**
- [ ] Schema validation passes
- [ ] File count matches expected
- [ ] Format validation passes
- [ ] Can compare with previous versions

**Documentation:**
- [ ] README includes version and approach
- [ ] GENERATION_SUMMARY explains changes
- [ ] FILE_MANIFEST lists all files
- [ ] Comparison file (if applicable)

---

## Summary: Reproducibility Guarantees

### ✅ Guaranteed Reproducible

1. **File Names** - Standard schema files have fixed names
2. **File Formats** - TSV/CSV/JSON/YAML structures consistent
3. **Schema Compliance** - All versions follow `mp_plus_schema.yaml`
4. **Directory Structure** - `MP_plus_v{N}_{approach}/` pattern
5. **Required Fields** - Core fields never removed
6. **Backward Compatibility** - Can read older versions

### ⚠️ Approach-Dependent

1. **Deterministic (v10):** Perfect reproducibility (same seed → same output)
2. **Agentic (v11):** Variable output, but decision log provides audit trail
3. **Hybrid (future):** Deterministic results with agentic decision log

### 📋 Best Practices for Future Versions

1. **Always validate against schema** before committing
2. **Never remove required fields** from outputs
3. **Add new fields as optional** (backward compatible)
4. **Follow naming conventions** consistently
5. **Include version in main YAML** for tracking
6. **Document changes** in GENERATION_SUMMARY
7. **Log agentic decisions** for reproducibility analysis
8. **Test backward compatibility** with previous versions

---

## Example: Creating v12 (Step by Step)

```bash
# 1. Copy v11 script as template
cp scripts/generate_mp_plus_v11_agentic.py scripts/generate_mp_plus_v12_hybrid.py

# 2. Update all version references
sed -i 's/v11/v12/g' scripts/generate_mp_plus_v12_hybrid.py
sed -i 's/agentic/hybrid/g' scripts/generate_mp_plus_v12_hybrid.py

# 3. Run generation
uv run python scripts/generate_mp_plus_v12_hybrid.py

# 4. Validate output
uv run python -c "
from pathlib import Path
from scripts.validate_mp_plus_output import validate_mp_plus_output

validate_mp_plus_output(
    Path('data/designs/MP_plus/MP_plus_v12_hybrid'),
    approach='hybrid'
)
print('✅ Validation passed')
"

# 5. Compare with v11
cat data/designs/MP_plus/MP_plus_v12_hybrid/comparison_v11_v12.tsv
```

---

**Conclusion:**

✅ **YES**, the output format is reproducible with:
- Consistent file naming conventions
- Schema-validated structures
- Backward-compatible additions
- Clear versioning strategy
- Validation tooling

⚠️ **BUT** with caveats:
- Deterministic approach: perfect reproducibility
- Agentic approach: decision variability (logged for audit)
- Hybrid approach: best of both (future)

**Recommendation:** Follow this versioning strategy for v12+ to maintain consistency! 🎯

---

**Last Updated:** 2026-02-11
**Schema Version:** v1.2.1
**Maintainer:** MicroGrowAgents Team
