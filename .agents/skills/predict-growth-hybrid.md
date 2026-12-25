---
name: predict-growth-hybrid
description: Hybrid CUB+FBA growth prediction combining codon usage bias and flux balance analysis
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Predict Growth Hybrid - CUB+FBA Combined Analysis

Predict growth rates using **hybrid analysis** that combines:
1. **CUB-based maximal growth potential** (gRodon2 codon usage bias)
2. **FBA-based medium-specific growth** (flux balance analysis)
3. **CUB/FBA ratio analysis** for growth limitation identification

## Overview

This skill provides the most comprehensive growth prediction by integrating two orthogonal approaches:

- **CUB (Codon Usage Bias)**: Evolutionary signature in genome predicting maximal growth **potential**
- **FBA (Flux Balance Analysis)**: Metabolic model predicting **actual** growth on specific medium

**Key Innovation**: The **CUB/FBA ratio** reveals growth limitations:
- Ratio > 0.8 → Near optimal (medium suits organism)
- Ratio 0.5-0.8 → Moderate limitations
- Ratio 0.2-0.5 → Strong limitations (major auxotrophies)
- Ratio < 0.2 → Severe limitations (medium unsuitable)

## Key Features

- ✅ **Two-Method Prediction**: CUB maximal potential + FBA actual growth
- ✅ **Limitation Analysis**: Identifies growth bottlenecks
- ✅ **Temperature-Aware**: CUB prediction includes temperature optim um
- ✅ **Medium-Specific**: FBA predicts growth on specific media
- ✅ **Actionable Insights**: Suggests optimization strategies

## Usage

```python
from microgrowagents.skills.simple.predict_growth_hybrid import PredictGrowthHybridSkill

skill = PredictGrowthHybridSkill()
result = skill.run(
    query="Hybrid growth prediction for M. extorquens on MP",
    organism="SAMN31331780",
    media="MP",
    temperature=30.0
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language query |
| `organism` | str | Yes | - | Organism genome ID or name |
| `media` | str | No | "MP" | Medium for FBA prediction |
| `temperature` | float | No | None | Temperature (°C) for CUB prediction |

## Output Format

```json
{
  "success": true,
  "data": {
    "cub_max_rate": 0.693,
    "fba_actual_rate": 0.420,
    "cub_fba_ratio": 0.606,
    "limitation_category": "moderate",
    "interpretation": "Moderate limitations - Some nutritional constraints present. Medium could be optimized, but growth is reasonable.",
    "temperature": 30.0
  },
  "genome_id": "SAMN31331780"
}
```

## Interpretation Guide

### CUB/FBA Ratio Categories

#### Optimal (>0.8)
```
CUB: 0.5 1/h  →  FBA: 0.45 1/h  →  Ratio: 0.90
✅ Near maximal potential - medium is well-suited
```

#### Moderate (0.5-0.8)
```
CUB: 0.5 1/h  →  FBA: 0.30 1/h  →  Ratio: 0.60
⚠️  Some limitations - check transporters, minor auxotrophies
```

#### Strong (0.2-0.5)
```
CUB: 0.5 1/h  →  FBA: 0.15 1/h  →  Ratio: 0.30
❌ Major limitations - likely auxotrophies
   → Run analyze-gaps to identify missing pathways
```

#### Severe (<0.2)
```
CUB: 0.5 1/h  →  FBA: 0.05 1/h  →  Ratio: 0.10
🚫 Critical limitations - medium unsuitable
   → Use recommend-media to find better alternatives
```

## Examples

### Basic Hybrid Prediction

```bash
uv run microgrowagents predict-growth-hybrid \
  "Growth prediction for M. extorquens on MP" \
  SAMN31331780 \
  --media MP
```

### With Temperature

```bash
uv run microgrowagents predict-growth-hybrid \
  "Combined CUB+FBA analysis" \
  --organism "Escherichia coli" \
  --temperature 37
```

### Compare Media

```python
# Compare growth on different media
media_types = ["MP", "LB", "M9"]
results = {}

for medium in media_types:
    result = skill.run(
        query=f"Hybrid prediction on {medium}",
        organism="SAMN31331780",
        media=medium
    )
    results[medium] = result["data"]["cub_fba_ratio"]

# Find best medium
best_medium = max(results, key=results.get)
print(f"Best medium: {best_medium} (ratio: {results[best_medium]:.2f})")
```

## Workflow Integration

### 1. Rapid Screening Workflow

```python
# Step 1: CUB-screen 1000 genomes (fast)
for genome in genome_list:
    cub_result = predict_growth_cub(genome)
    if cub_result["max_growth_rate"] > 0.3:  # Filter fast growers
        # Step 2: FBA-validate top 100 (slower)
        hybrid = predict_growth_hybrid(genome, media="MP")
        if hybrid["cub_fba_ratio"] > 0.7:  # Good match
            candidates.append(genome)
```

### 2. Media Optimization Workflow

```python
# Step 1: Hybrid prediction
hybrid = predict_growth_hybrid("SAMN31331780", media="MP")

if hybrid["cub_fba_ratio"] < 0.5:  # Strong limitations
    # Step 2: Identify gaps
    gaps = analyze_gaps("SAMN31331780")

    # Step 3: Optimize medium
    # Add missing amino acids from gap analysis
    # Re-test with FBA
```

### 3. Auxotrophy Hypothesis Testing

```python
# If CUB/FBA ratio is low, hypothesis: auxotrophies present
hybrid = predict_growth_hybrid(organism, media)

if hybrid["cub_fba_ratio"] < 0.5:
    print("⚠️  Low ratio suggests auxotrophies")
    # Trigger GapMind analysis
    gaps = analyze_gaps(organism)
    print(f"Detected gaps: {gaps['data']['gaps']}")
```

## Performance

- **CUB Prediction**: ~5 seconds per genome (gRodon2)
- **FBA Prediction**: ~10 seconds (cached model)
- **Total**: ~15 seconds for complete hybrid analysis
- **Accuracy**: CUB ±0.5 1/h, FBA ±20% (empirical)

## Requirements

### For CUB Prediction (gRodon2)

**Option 1: rpy2 (Recommended)**
```bash
# Install R package
R -e "devtools::install_github('jlw-ecoevo/gRodon2')"

# Install Python interface
pip install rpy2
```

**Option 2: Docker**
```bash
docker pull shengwei/grodon2:latest
```

### For FBA Prediction

Requires metabolic model (see `reconstruct-model` skill):
```bash
uv run microgrowagents reconstruct-model \
  "Reconstruct model for organism" \
  SAMN31331780 \
  --tool carveme
```

## Related Skills

- **predict-growth-cub** - CUB-only maximal growth prediction
- **predict-growth** - FBA-only medium-specific prediction
- **analyze-limitations** - Detailed bottleneck analysis
- **analyze-gaps** - Identify metabolic pathway gaps
- **recommend-media** - Find better media alternatives

---

**Skill Type:** Simple
**Agent:** GrowthCodonAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-18
