# Naming Conventions for MicroGrowAgents

**Date:** 2026-02-11
**Status:** ✅ STANDARD - Enforced by LinkML Schema
**Schema:** `src/microgrowagents/schema/experimental_design_schema.yaml`

---

## Overview

This document defines mandatory naming conventions for directories, files, and identifiers in the MicroGrowAgents project. These conventions are **enforced by LinkML schema validation** and must be followed by all agents and workflows.

---

## 1. Experimental Design Outputs

### Directory Structure

**Pattern:**
```
data/designs/{design_type}/plate_designs_{version}_{method}_long/
```

**Components:**
- `{design_type}`: Design family (e.g., `MP_latinhypercube`, `MP_plus`)
- `{version}`: Version number (e.g., `v10`, `v11`, `v12`)
- `{method}`: Design method (e.g., `maxprooptblock`, `lhs`)

**Examples:**
```
✅ data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long/
✅ data/designs/MP_plus/plate_designs_v10_lhs_long/
❌ outputs/plate_designs/v12/  (wrong path structure)
❌ data/designs/v12/  (missing design_type and method)
```

### Schema Validation

```yaml
output_directory:
  pattern: "^data/designs/[^/]+/plate_designs_v[0-9]+_[a-z]+_long$"
```

---

## 2. Analysis Outputs

### Directory Structure

**Pattern:**
```
outputs/{analysis_type}_{source_design_version}/
```

**Components:**
- `{analysis_type}`: Type of analysis (see AnalysisTypeEnum below)
- `{source_design_version}`: Version of source experimental data (e.g., `v10`, `v11`)

**Examples:**
```
✅ outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/
✅ outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering/
✅ outputs/optimization_v11/
✅ outputs/reconciliation_v12/
❌ outputs/experimental_analysis/  (missing version)
❌ outputs/clustering_v10_analysis/  (wrong order)
❌ outputs/v10_experimental/  (version in wrong position)
```

### Valid Analysis Types

From `AnalysisTypeEnum` in schema:
- `experimental_analysis` - General experimental data analysis
- `experimental_analysis_clustering` - Clustering analysis of experimental results
- `optimization` - Media optimization analysis
- `reconciliation` - Prediction vs experimental reconciliation
- `clustering` - General clustering analysis
- `sensitivity` - Sensitivity analysis
- `statistical` - Statistical analysis

### Schema Validation

```yaml
output_directory:
  pattern: "^outputs/[a-z_]+_v[0-9]+$"

source_design_version:
  pattern: "^v[0-9]+$"
```

### Source Data Path

**Pattern:**
```
data/experimental/{design_identifier}__results/
OR
data/designs/{design_type}/plate_designs_{version}_{method}_long/
```

**Examples:**
```
✅ data/experimental/plate_designs_v10_maxprooptblock_long__results/
✅ data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/
```

---

## 3. Condition Identifiers

### Format

**Pattern:** `{PREFIX}_{NUMBER}`

**Prefixes:**
- `MPOB` - MaxPro OptBlock designs
- `LHS` - Latin Hypercube Sampling designs
- `COND` - Generic condition

**Controls:** `ctrl_{type}`
- `ctrl_negative` - Negative control
- `ctrl_media` - Media-only control
- `ctrl_positive` - Positive control
- `ctrl_blank` - Blank control

**Examples:**
```
✅ MPOB_001, MPOB_069
✅ LHS_042
✅ COND_0123
✅ ctrl_negative, ctrl_media
❌ mpob_1  (lowercase, insufficient padding)
❌ MPOB1  (missing underscore)
❌ control_negative  (should be ctrl_negative)
```

### Schema Validation

```yaml
condition_id:
  pattern: "^((MPOB|LHS|COND)_[0-9]{3,4}|ctrl_(negative|media|positive|blank))$"
```

---

## 4. Plate and Well Identifiers

### Plate Format

**Pattern:** `Plate_{N}`

Where `N` is a positive integer (1, 2, 3, ...)

**Examples:**
```
✅ Plate_1, Plate_2, Plate_10
❌ plate_1  (lowercase)
❌ P1  (wrong format)
❌ Plate_0  (zero not allowed)
```

### Well Format

**Pattern:** `{ROW}{COL}`

Where:
- `{ROW}` = A-H (96-well plate rows)
- `{COL}` = 01-12 (zero-padded column numbers)

**Examples:**
```
✅ A01, H12, D05
❌ A1  (missing zero padding)
❌ I05  (row I doesn't exist in 96-well)
❌ A13  (column 13 doesn't exist)
```

### Schema Validation

```yaml
plate:
  pattern: "^Plate_[1-9][0-9]*$"

well:
  pattern: "^[A-H](0[1-9]|1[0-2])$"
```

---

## 5. Design Identifiers

### Format

**Pattern:** `{version}_{method}_{variant}`

**Examples:**
```
✅ v12_maxprooptblock_long
✅ v10_lhs_standard
✅ v11_revised
```

---

## 6. File Naming Conventions

### Design Files

```
design_matrix_{version}.csv
pipetting_protocol_{version}.csv
replicate_mapping_{version}.csv
control_mapping_{version}.csv
block_assignments_{version}.csv
complete_formulations_{version}.json
stock_solutions_{version}.tsv
validation_report_{version}.yaml
design_quality_metrics_{version}.yaml
factors_{version}.json
README_{version}.md
DESIGN_CRITERIA_{version}.md
```

### Stock Recipe Files

```
citrate_stock_recipe.tsv
ndcl3_stock_recipe.tsv
trace_metal_stock_recipe.tsv
pipes_buffer_stock_recipe.tsv
phosphate_stock_recipe.tsv
```

### Analysis Files

```
{analysis_type}_results_{version}.csv
{analysis_type}_summary_{version}.yaml
{analysis_type}_plots_{version}/
recommendations_{version}.yaml
```

---

## 7. Tarball Naming

### Format

**Pattern:** `{design_type}_{version}_{method}_long_{YYYYMMDD}.tar.gz`

**Examples:**
```
✅ MP_latinhypercube_v12_maxprooptblock_long_20260211.tar.gz
✅ MP_plus_v10_lhs_long_20260125.tar.gz
```

---

## 8. Agent Workflow Integration

### Validation Required

All agents that create outputs MUST:

1. **Validate output paths** against schema patterns
2. **Use schema-compliant naming** for all directories and files
3. **Include metadata** with output_directory field
4. **Generate validation reports** on completion

### Example Validation

```python
from microgrowagents.utils.schema_validation import validate_analysis_output

metadata = {
    "analysis_id": "exp_analysis_001",
    "analysis_type": "experimental_analysis",
    "source_design_version": "v10",
    "source_design_path": "data/experimental/plate_designs_v10_maxprooptblock_long__results",
    "output_directory": "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis",
    "analysis_date": "2026-02-11",
    "agent_name": "ExperimentalAnalysisAgent"
}

result = validate_analysis_output(metadata)
if result['status'] != 'PASS':
    print(f"Validation failed: {result['errors']}")
```

---

## 9. Migration Guide

### Renaming Existing Outputs

If you have existing analysis outputs without version suffixes:

**Step 1: Identify source design version**
```bash
# Check source data path
ls data/experimental/*__results/
# Example: plate_designs_v10_maxprooptblock_long__results
```

**Step 2: Rename analysis directory**
```bash
mv outputs/experimental_analysis outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis
mv outputs/clustering outputs/clustering_v10
```

**Step 3: Update references**
Update any code, documentation, or metadata files that reference the old path.

**Step 4: Validate**
```bash
# Run schema validation on updated paths
uv run python -m microgrowagents.utils.schema_validation --check-analysis
```

---

## 10. Enforcement

### Schema Files

- **Experimental Design:** `src/microgrowagents/schema/experimental_design_schema.yaml`
- **MP Plus:** `src/microgrowagents/schema/mp_plus_schema.yaml`

### Validation Tools

- **Design Output:** `validate_design_output()` in `schema_validation.py`
- **Analysis Output:** `validate_analysis_output()` (to be implemented)

### Pre-commit Hooks

Consider adding pre-commit validation:
```yaml
# .pre-commit-config.yaml
- repo: local
  hooks:
    - id: validate-naming
      name: Validate naming conventions
      entry: python -m microgrowagents.utils.validate_naming
      language: python
      pass_filenames: false
```

---

## 11. Examples by Workflow

### Creating a New Design

```python
# v12 MaxPro design
OUTPUT_DIR = BASE_DIR / "data/designs/MP_latinhypercube/plate_designs_v12_maxprooptblock_long"

metadata = {
    "design_id": "v12_maxprooptblock_long",
    "output_directory": str(OUTPUT_DIR),
    ...
}

validate_design_output(protocol_df, metadata)
```

### Running Analysis on Experimental Data

```python
# Analyze v10 experimental results
SOURCE_DATA = "data/experimental/plate_designs_v10_maxprooptblock_long__results"
OUTPUT_DIR = "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis"

metadata = {
    "analysis_type": "experimental_analysis",
    "source_design_version": "v10",
    "source_design_path": SOURCE_DATA,
    "output_directory": OUTPUT_DIR,
    ...
}

validate_analysis_output(metadata)
```

### Agent-Based Workflow

```python
class ExperimentalAnalysisAgent:
    def __init__(self, source_design_version: str):
        self.version = source_design_version
        self.output_dir = f"outputs/experimental_analysis_{self.version}"

    def run(self):
        # Perform analysis
        results = self.analyze_data()

        # Validate output path
        metadata = {
            "analysis_type": "experimental_analysis",
            "source_design_version": self.version,
            "output_directory": self.output_dir,
            ...
        }
        validation = validate_analysis_output(metadata)

        if validation['status'] != 'PASS':
            raise ValueError(f"Invalid output structure: {validation['errors']}")

        # Save results
        self.save_results(results, self.output_dir)
```

---

## 12. Benefits

1. **Traceability:** Clear mapping between analysis outputs and source data
2. **Reproducibility:** Version tracking enables exact recreation of analyses
3. **Automation:** Agents can programmatically construct correct paths
4. **Validation:** Schema enforcement catches errors early
5. **Organization:** Systematic structure scales to many versions/analyses
6. **Collaboration:** Standard naming eliminates ambiguity

---

## 13. References

- **LinkML Schema:** `src/microgrowagents/schema/experimental_design_schema.yaml`
- **Validation Module:** `src/microgrowagents/utils/schema_validation.py`
- **Example v12 Script:** `scripts/generate_v12_maxpro_design_long.py`

---

**Document Version:** 1.0
**Last Updated:** 2026-02-11
**Status:** ✅ MANDATORY - Enforced by schema validation
**Next Review:** Before v13 generation
