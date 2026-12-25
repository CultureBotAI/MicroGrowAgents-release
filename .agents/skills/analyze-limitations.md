---
name: analyze-limitations
description: Identify growth bottlenecks using CUB/FBA ratio analysis
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Analyze Limitations - Growth Bottleneck Identification

Identify growth limitations and bottlenecks by comparing CUB-based maximal potential with FBA-based actual growth. Provides actionable insights for media optimization.

## Overview

This skill analyzes the **CUB/FBA ratio** to categorize growth limitations:
- **CUB**: Maximal growth potential (evolutionary optimum)
- **FBA**: Actual growth on specific medium
- **Ratio**: Indicates how close organism is to maximum potential

## Key Features

- ✅ **Bottleneck Identification**: Pinpoints limiting factors
- ✅ **Categorized Limitations**: Optimal/Moderate/Strong/Severe
- ✅ **Actionable Insights**: Suggests specific improvements
- ✅ **Cross-Agent Integration**: Combines GapMind + FBA data
- ✅ **Quantitative Metrics**: CUB/FBA ratio for comparison

## Limitation Categories

| Ratio | Category | Interpretation | Action |
|-------|----------|----------------|--------|
| >0.8 | **Optimal** | Near maximal potential | No changes needed |
| 0.5-0.8 | **Moderate** | Some nutritional constraints | Minor optimization |
| 0.2-0.5 | **Strong** | Major auxotrophies or missing transporters | Add supplements |
| <0.2 | **Severe** | Critical limitations | Use GapMind analysis |

## Usage

```python
from microgrowagents.skills.simple.analyze_limitations import AnalyzeLimitationsSkill

skill = AnalyzeLimitationsSkill()
result = skill.run(
    query="Analyze growth limitations for M. extorquens on MP medium",
    organism="SAMN31331780",
    media="MP"
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language analysis query |
| `organism` | str | Yes | - | Organism genome ID or name |
| `media` | str | Yes | - | Media condition for comparison |
| `temperature` | float | No | None | Temperature (°C) for CUB prediction |

## Output Format

```json
{
  "success": true,
  "data": {
    "cub_max_rate": 0.50,
    "fba_actual_rate": 0.30,
    "cub_fba_ratio": 0.60,
    "limitation_category": "moderate",
    "interpretation": "Organism shows moderate nutritional limitations (60% of maximal potential)",
    "bottlenecks": [
      "Possible nutrient limitation",
      "Check transporter availability for key substrates"
    ],
    "recommendations": [
      "Run GapMind analysis to identify specific auxotrophies",
      "Check transporter genes for medium ingredients",
      "Consider adding vitamin supplements"
    ]
  }
}
```

## Bottleneck Categories

**Optimal (>0.8 ratio):**
- No major bottlenecks detected
- Medium is well-suited for organism

**Moderate (0.5-0.8 ratio):**
- Possible nutrient limitations
- Check transporter availability
- Minor metabolic constraints

**Strong (0.2-0.5 ratio):**
- Likely auxotrophies present
- Missing transporters for key substrates
- Consider alternative carbon/nitrogen sources

**Severe (<0.2 ratio):**
- Critical auxotrophies (use GapMind)
- Major pathway gaps
- Medium may be unsuitable
- Significant missing transporters

## Integration

**Prerequisites:**
- **GrowthCodonAgent**: CUB prediction
- **GEMsemblerAgent**: FBA growth prediction

**Workflow:**
1. Predict maximal growth (CUB)
2. Predict actual growth on medium (FBA)
3. Calculate ratio and categorize
4. Identify specific bottlenecks
5. Provide optimization recommendations

**Follow-up Actions:**
- Run **analyze-gaps** if ratio <0.5
- Run **optimize-media** to improve formulation
- Check **transporter** genes for missing uptake systems

## Related Skills

- **predict-growth-hybrid** - Underlying CUB+FBA prediction
- **analyze-gaps** - Identify specific auxotrophies
- **optimize-media** - Improve media based on limitations

---

**Skill Type:** Simple
**Agent:** GrowthCodonAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-19
