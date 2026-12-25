---
name: compare-gap-fba
description: Cross-validate GapMind predictions with FBA-based auxotrophy detection
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Compare Gap-FBA - Cross-Validation Workflow

Cross-validate metabolic gap predictions from GapMind with FBA-based auxotrophy detection from GEMsemblerAgent. Identifies discrepancies and provides unified auxotrophy predictions.

## Overview

This skill compares two complementary approaches to auxotrophy prediction:
- **GapMind**: Sequence-based pathway gap analysis (95% accuracy)
- **FBA**: Flux Balance Analysis using genome-scale metabolic models

Cross-validation improves confidence by identifying agreements and resolving conflicts.

## Key Features

- ✅ **Dual Validation**: Compare two independent methods
- ✅ **Confidence Scoring**: Agreement increases confidence
- ✅ **Conflict Resolution**: Identify and explain discrepancies
- ✅ **Comprehensive Output**: Unified auxotrophy list
- ✅ **Evidence-Based**: Provides rationale for predictions

## Usage

```python
from microgrowagents.skills.simple.compare_gap_fba import CompareGapFBASkill

skill = CompareGapFBASkill()
result = skill.run(
    query="Compare GapMind and FBA predictions",
    organism="SAMN31331780",
    media="MP"
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language query |
| `organism` | str | Yes | - | Organism genome ID or name |
| `media` | str | No | "minimal" | Media condition for FBA |

## Output Format

```json
{
  "success": true,
  "data": {
    "gapmind_gaps": ["L-arginine", "L-lysine", "L-histidine"],
    "fba_essential": ["L-arginine", "L-lysine", "biotin"],
    "agreements": ["L-arginine", "L-lysine"],
    "gapmind_only": ["L-histidine"],
    "fba_only": ["biotin"],
    "unified_auxotrophies": ["L-arginine", "L-lysine", "L-histidine", "biotin"],
    "confidence": {
      "L-arginine": "high",
      "L-lysine": "high",
      "L-histidine": "medium",
      "biotin": "medium"
    }
  }
}
```

## Integration

**Prerequisites:**
- **GapMindAgent**: Must have amino acid analysis results
- **GEMsemblerAgent**: Must have metabolic model reconstructed

**Workflow:**
1. Run GapMind amino acid analysis
2. Reconstruct metabolic model (if not cached)
3. Run FBA auxotrophy detection
4. Compare and unify predictions

## Related Skills

- **analyze-gaps** - GapMind amino acid biosynthesis analysis
- **predict-growth-hybrid** - Hybrid growth predictions
- **optimize-media** - Optimize media based on auxotrophies

---

**Skill Type:** Simple
**Agent:** GapMindAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-19
