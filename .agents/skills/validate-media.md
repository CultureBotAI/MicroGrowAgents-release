---
name: validate-media
description: Validate culture media formulations using FBA growth predictions
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Validate Media - FBA-Based Media Validation

Validate culture media formulations using Flux Balance Analysis (FBA) to predict whether an organism can grow on a given medium. Provides quantitative growth predictions and identifies missing nutrients.

## Overview

This skill uses **GEMsemblerAgent** to validate media formulations:
- **FBA-based growth prediction**: Quantitative growth rate estimates
- **Essential nutrient identification**: Determines which ingredients are required
- **Auxotrophy detection**: Identifies missing biosynthetic capabilities
- **Alternative suggestion**: Recommends supplements if growth is infeasible

## Key Features

- ✅ **Quantitative Predictions**: Growth rate in 1/h
- ✅ **Nutrient Analysis**: Identifies essential vs. non-essential ingredients
- ✅ **Fast Validation**: Uses cached models when available
- ✅ **Evidence-Based**: Grounded in metabolic network analysis
- ✅ **Actionable Output**: Suggests improvements if needed

## Usage

```python
from microgrowagents.skills.simple.validate_media import ValidateMediaSkill

skill = ValidateMediaSkill()
result = skill.run(
    query="Validate LB medium for E. coli",
    organism="SAMN31331780",
    medium_id="LB"
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language validation query |
| `organism` | str | Yes | - | Organism genome ID or name |
| `medium_id` | str | Yes | - | Medium identifier from MediaDive |

## Output Format

```json
{
  "success": true,
  "data": {
    "growth_feasible": true,
    "growth_rate": 0.65,
    "growth_rate_unit": "1/h",
    "doubling_time": 1.07,
    "doubling_time_unit": "hours",
    "essential_nutrients": [
      "glucose",
      "NH4+",
      "PO4-",
      "SO4-"
    ],
    "non_essential": [
      "yeast_extract",
      "tryptone"
    ],
    "missing_nutrients": [],
    "validation": "passed"
  },
  "note": "FBA integration pending (BLAST required)"
}
```

## Integration

**Prerequisites:**
- **GEMsemblerAgent**: Requires BLAST installed
- **MediaDive**: Medium composition data

**Workflow:**
1. Query MediaDive for medium composition
2. Convert composition to FBA exchange constraints
3. Reconstruct metabolic model (if needed)
4. Run FBA to predict growth
5. Return validation result

## Related Skills

- **recommend-media** - Find suitable media first
- **search-mediadive** - Query available media
- **optimize-media** - Optimize validated media

---

**Skill Type:** Simple
**Agent:** MediaMatchAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-19
