---
name: predict-growth-cub
description: Predict maximal growth rate using Codon Usage Bias (gRodon2)
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Predict Growth CUB - Codon Usage Bias Analysis

Predict maximal growth rate potential using Codon Usage Bias (CUB) analysis via gRodon2. Estimates evolutionary-optimized growth capacity independent of media conditions.

## Overview

**gRodon2** analyzes codon usage patterns to predict maximal growth rate:
- **CUB-based prediction**: Uses highly expressed gene signatures
- **Temperature optimization**: Predicts temperature optimum
- **Consistency scoring**: Quality metric for prediction reliability
- **Media-independent**: Estimates maximal potential, not actual growth

## Key Features

- ✅ **Fast Prediction**: ~5 seconds per genome
- ✅ **No Experimental Data Required**: Sequence-only prediction
- ✅ **Temperature Optimization**: Predicts optimal growth temperature
- ✅ **Consistency Metrics**: Quality scores for prediction confidence
- ✅ **Cached Results**: Instant retrieval for repeated queries

## Usage

```python
from microgrowagents.skills.simple.predict_growth_cub import PredictGrowthCUBSkill

skill = PredictGrowthCUBSkill()
result = skill.run(
    query="Predict maximal growth for M. extorquens",
    organism="SAMN31331780",
    temperature=30.0
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language prediction query |
| `organism` | str | Yes | - | Organism genome ID or name |
| `temperature` | float | No | None | Temperature (°C) for prediction |
| `force_refresh` | bool | No | False | Skip cache and re-run analysis |

## Output Format

```json
{
  "success": true,
  "data": {
    "max_growth_rate": 0.45,
    "max_growth_rate_unit": "1/h",
    "doubling_time": 1.54,
    "doubling_time_unit": "hours",
    "temperature_optimum": 30.0,
    "temperature_unit": "°C",
    "consistency_score": 0.82,
    "method": "grodon2",
    "gc_bias_corrected": true
  },
  "genome_id": "SAMN31331780",
  "source": "analysis"
}
```

## Interpretation

**Maximal Growth Rate** represents evolutionary potential:
- **High (>0.8 1/h)**: Fast-growing copiotroph
- **Medium (0.3-0.8 1/h)**: Moderate grower
- **Low (<0.3 1/h)**: Slow-growing oligotroph

**Consistency Score** indicates prediction quality:
- **>0.8**: High confidence
- **0.6-0.8**: Moderate confidence
- **<0.6**: Low confidence, interpret with caution

## Integration

**Combined with:**
- **predict-growth-hybrid** - Compare CUB vs. FBA growth
- **analyze-limitations** - Identify growth bottlenecks
- **optimize-media** - Target growth toward CUB maximum

## Related Skills

- **predict-growth-hybrid** - Hybrid CUB+FBA prediction
- **analyze-limitations** - Growth bottleneck analysis
- **compare-gap-fba** - Cross-validate predictions

---

**Skill Type:** Simple
**Agent:** GrowthCodonAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-19
