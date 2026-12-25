# Directory Naming Update: Source-Prefixed Analysis Outputs

**Date:** 2026-02-12
**Status:** ✅ COMPLETED
**Impact:** Analysis directory naming now includes source data prefix

---

## Changes Made

### Directory Renames

**Old naming pattern:**
```
outputs/experimental_analysis_{version}/
outputs/experimental_analysis_clustering_{version}/
```

**New naming pattern:**
```
outputs/{source_design_id}_experimental_analysis/
outputs/{source_design_id}_experimental_analysis_clustering/
```

### Specific Changes for v10

**Before:**
- `outputs/experimental_analysis_v10/`
- `outputs/experimental_analysis_clustering_v10/`

**After:**
- `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/`
- `outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering/`

**Source data:**
- `data/experimental/plate_designs_v10_maxprooptblock_long__results/`

---

## Rationale

### Improved Traceability

The new naming makes it immediately clear which source data produced the analysis:

```
Source:   data/experimental/plate_designs_v10_maxprooptblock_long__results/
          ↓
Analysis: outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/
```

### Handles Multiple Designs per Version

If there are multiple experimental designs with the same version number but different methods:

```
v10_maxprooptblock_long  →  ..._maxprooptblock_long__results_experimental_analysis/
v10_lhs_standard        →  ..._lhs_standard__results_experimental_analysis/
v10_factorial           →  ..._factorial__results_experimental_analysis/
```

Each analysis directory clearly identifies its source.

---

## Code Updates

### 1. DesignRecommendationAgent (Updated)

**File:** `src/microgrowagents/agents/analysis/design_recommendation_agent.py`

**Changes:**
- Added glob-based directory discovery
- Searches for `*{version}*experimental_analysis` pattern
- Falls back to old naming pattern if new pattern not found

**New logic:**
```python
# Try new naming pattern (with source prefix) first
analysis_candidates = list((self.base_dir / "outputs").glob(f"*{source_version}*experimental_analysis"))
analysis_candidates = [d for d in analysis_candidates if d.is_dir() and not "clustering" in d.name]

if analysis_candidates:
    self.analysis_dir = analysis_candidates[0]  # Use first match
else:
    # Fall back to old naming pattern
    self.analysis_dir = self.base_dir / f"outputs/experimental_analysis_{source_version}"
```

**Backward compatibility:** ✅ Yes - falls back to old pattern if new pattern not found

### 2. Documentation Files (Updated)

Updated all references to old directory names:
- `docs/MP_PLUS_V12_SUMMARY.md`
- `docs/NAMING_CONVENTIONS.md`
- `docs/OD600_NORMALIZATION_EXPLAINED.md`
- `docs/SESSION_SUMMARY_2026-02-11.md`
- `docs/V12_DESIGN_RATIONALE.md`
- `docs/V12_GENERATION_SUMMARY.md`

### 3. Recommendation Files (Updated)

- `outputs/recommendations_for_v11.yaml` - Updated analysis_source and clustering_source paths
- `outputs/recommendations_for_v11.md` - No changes needed (uses relative descriptions)

---

## Testing

### Automatic Discovery Works

```bash
# Agent now automatically finds renamed directories
uv run python -c "
from microgrowagents.skills.analysis.statistical.recommend_next_design import RecommendNextDesignSkill
skill = RecommendNextDesignSkill()
result = skill.execute(source_version='v10')
print(result['metadata']['analysis_dir'])
"

# Output:
# .../outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis
```

### Manual Path Still Works

```python
# Can still provide explicit paths
skill.execute(
    source_version='v10',
    analysis_dir='outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis',
    clustering_dir='outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_clustering'
)
```

---

## Naming Convention Documentation

### Updated in NAMING_CONVENTIONS.md

**Pattern:**
```
outputs/{source_design_id}_{analysis_type}/
```

**Components:**
- `{source_design_id}`: From source experimental data directory name (without trailing `__results`)
- `{analysis_type}`: Type of analysis (experimental_analysis, experimental_analysis_clustering, etc.)

**Examples:**
```
✅ outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/
✅ outputs/plate_designs_v11_lhs_standard__results_experimental_analysis_clustering/
✅ outputs/plate_designs_v12_factorial__results_optimization/
```

---

## Benefits

### 1. Clear Provenance
Immediately see which source data produced each analysis without checking metadata files.

### 2. Multiple Analyses per Version
Support multiple experimental designs with the same version number but different methods.

### 3. Consistent Naming
Analysis directory names mirror their source data directory names.

### 4. Audit Trail
Directory name alone provides traceability back to source data.

### 5. Reduced Ambiguity
No confusion when multiple v10 (or v11, v12) analyses exist from different experimental runs.

---

## Migration Guide

### For Future Analyses

When generating new experimental analyses, the agent will automatically use the new naming pattern.

No action needed - just run the analysis as normal:

```python
# Agent automatically creates correctly-named directories
agent = ExperimentalAnalysisAgent(source_version="v10")
agent.run()
```

### For Existing Analyses

If you have existing analyses with the old naming pattern:

**Option 1: Rename manually**
```bash
# Identify source
source_id="plate_designs_v10_maxprooptblock_long__results"

# Rename
mv outputs/experimental_analysis_v10 outputs/${source_id}_experimental_analysis
mv outputs/experimental_analysis_clustering_v10 outputs/${source_id}_experimental_analysis_clustering
```

**Option 2: Leave as-is**
The agent's fallback logic will still find directories with the old naming pattern.

---

## Summary

✅ **Renamed v10 analysis directories** with source prefix  
✅ **Updated DesignRecommendationAgent** with automatic discovery  
✅ **Updated all documentation** with new paths  
✅ **Tested recommendation skill** - works automatically  
✅ **Backward compatible** - falls back to old pattern  

**New pattern:**
```
outputs/{source_design_id}_{analysis_type}/
```

**Example:**
```
data/experimental/plate_designs_v10_maxprooptblock_long__results/
                  ↓
outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/
```

---

**References:**
- NAMING_CONVENTIONS.md - Complete naming standards
- DesignRecommendationAgent - Automatic directory discovery
- SESSION_SUMMARY_2026-02-11.md - Complete workflow documentation
