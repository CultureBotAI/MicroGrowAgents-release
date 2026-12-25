---
name: check-carbon-sources
description: Analyze carbon source utilization pathways using GapMind
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Check Carbon Sources - GapMind Carbon Utilization Analysis

Analyze carbon source utilization pathways using LBNL's GapMind tool. Provides experimentally-validated predictions for 62 carbon sources based on pathway completeness.

## Overview

**GapMind** analyzes catabolic pathways to predict which carbon sources an organism can utilize. This skill examines:
- **62 carbon sources** (sugars, organic acids, amino acids, alcohols)
- **Pathway completeness scoring** for each carbon source
- **Confidence levels** (high/medium/low/gap)

## Key Features

- ✅ **Comprehensive Coverage**: 62 carbon sources analyzed
- ✅ **High Accuracy**: Experimentally validated predictions
- ✅ **Pathway-Level Detail**: Identifies missing enzymes
- ✅ **Integration with Genome Data**: Uses Bakta annotations
- ✅ **Fast Results**: Cached for repeated queries

## Usage

```python
from microgrowagents.skills.simple.check_carbon_sources import CheckCarbonSourcesSkill

skill = CheckCarbonSourcesSkill()
result = skill.run(
    query="Check carbon source utilization for M. extorquens",
    organism="SAMN31331780"
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language query describing analysis |
| `organism` | str | Yes | - | Organism genome ID (SAMN/GCA/GCF) or name |
| `force_refresh` | bool | No | False | Skip cache and re-run analysis |

## Output Format

```json
{
  "success": true,
  "data": {
    "carbon_sources": [
      {
        "name": "D-glucose",
        "can_use": true,
        "confidence": "high",
        "completeness": 1.0,
        "missing_steps": []
      },
      {
        "name": "D-xylose",
        "can_use": false,
        "confidence": "gap",
        "completeness": 0.3,
        "missing_steps": ["XylA", "XylB"]
      }
    ],
    "summary": {
      "total_carbon_sources": 62,
      "can_use": 15,
      "cannot_use": 47
    }
  },
  "genome_id": "SAMN31331780"
}
```

## Integration

Complements other skills:
- **analyze-gaps** - Compare auxotrophy predictions
- **recommend-media** - Suggest media based on utilization profile
- **predict-growth-hybrid** - Validate growth predictions

## Related Skills

- **analyze-gaps** - Amino acid biosynthesis gap analysis
- **compare-gap-fba** - Cross-validate with FBA predictions
- **recommend-media** - Medium recommendation based on traits

---

**Skill Type:** Simple
**Agent:** GapMindAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-19
