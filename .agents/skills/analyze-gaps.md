---
name: analyze-gaps
description: Analyze amino acid biosynthesis gaps using LBNL's GapMind tool
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Analyze Gaps - GapMind Amino Acid Analysis

Analyze metabolic pathway gaps for amino acid biosynthesis using Lawrence Berkeley National Laboratory's GapMind tool. Provides high-confidence predictions (95% accuracy) for 17 amino acids + chorismate pathway completeness.

## Overview

**GapMind** is a PERL-based tool developed at LBNL that uses sequence similarity and pathway analysis to predict metabolic capabilities. It identifies gaps in biosynthetic pathways with experimentally-validated accuracy.

This skill wraps the **GapMindAgent** to analyze:
- **17 amino acid biosynthesis pathways** (all proteinogenic amino acids except asparagine, cysteine, glutamine)
- **Chorismate biosynthesis** (precursor for aromatic amino acids)
- **Pathway completeness scoring** (high/medium/low/gap confidence levels)

## Key Features

- ✅ **95% Accuracy**: Experimentally validated against literature data
- ✅ **Pathway-Level Analysis**: Step-by-step enzyme presence detection
- ✅ **Confidence Scoring**: High/Medium/Low/Gap categories based on completeness
- ✅ **Genome Annotation Integration**: Uses existing Bakta annotations
- ✅ **Caching**: Results cached for fast retrieval

## Usage

```python
from microgrowagents.skills.simple.analyze_gaps import AnalyzeGapsSkill

skill = AnalyzeGapsSkill()
result = skill.run(
    query="Analyze amino acid biosynthesis gaps for M. extorquens",
    organism="SAMN31331780"
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language query describing analysis task |
| `organism` | str | Yes | - | Organism genome ID (SAMN/GCA/GCF) or name |
| `force_refresh` | bool | No | False | Skip cache and re-run analysis |

## Output Format

```json
{
  "success": true,
  "data": {
    "pathways": [
      {
        "name": "L-arginine",
        "confidence": "high",
        "steps_total": 7,
        "steps_complete": 7,
        "completeness": 1.0
      },
      {
        "name": "L-lysine",
        "confidence": "gap",
        "steps_total": 8,
        "steps_complete": 3,
        "completeness": 0.375
      }
    ],
    "gaps": ["L-lysine", "L-methionine"],
    "summary": {
      "total_pathways": 18,
      "complete": 15,
      "gaps": 3
    }
  },
  "genome_id": "SAMN31331780",
  "source": "cache"
}
```

## Examples

### Basic Gap Analysis

```bash
uv run microgrowagents analyze-gaps \
  "Check auxotrophies for M. extorquens AM-1" \
  SAMN31331780
```

### Force Re-analysis

```bash
uv run microgrowagents analyze-gaps \
  "Metabolic gaps" \
  SAMN31331780 \
  --force_refresh
```

### By Organism Name

```bash
uv run microgrowagents analyze-gaps \
  "Amino acid biosynthesis gaps" \
  --organism "Escherichia coli"
```

## Interpretation Guide

### Confidence Levels

- **High** (100% complete): All pathway steps present with good confidence
- **Medium** (80-99%): Most steps present, some gaps may be filled by alternatives
- **Low** (50-79%): Partial pathway, organism may have alternative routes
- **Gap** (<50%): Major gaps detected, likely auxotrophy

### Auxotrophy Detection

Organisms with **gap** confidence for an amino acid are likely **auxotrophic** and require that amino acid in the medium.

**Example:**
```
L-lysine: gap (3/8 steps) → Likely lysine auxotroph → Add lysine to medium
```

## Integration with Other Agents

### Cross-Validation with FBA

Use `compare-gap-fba` skill to cross-validate GapMind predictions with FBA-based auxotrophy detection:

```python
from microgrowagents.skills.simple.compare_gap_fba import CompareGapFBASkill

skill = CompareGapFBASkill()
result = skill.run(
    query="Validate GapMind with FBA",
    organism="SAMN31331780",
    media="MP"
)
```

### Medium Optimization

Use gap analysis results to optimize media formulations:

1. Run `analyze-gaps` to identify auxotrophies
2. Use `recommend-media` to find suitable media
3. Validate with `predict-growth` (FBA)

## Performance

- **Analysis Time**: ~15 seconds per genome (local installation)
- **Cache Lookup**: <1 second
- **Accuracy**: 95% (validated against literature)

## Requirements

### Option 1: Pre-computed Results (Recommended)

Results are cached in the database after first analysis. No external dependencies needed for cached organisms.

### Option 2: Local Installation (Optional)

Install GapMind Perl scripts for new organisms:

```bash
# Install GapMind
git clone https://github.com/morgannprice/PaperBLAST.git
cd PaperBLAST/
export GAPMIND_DIR=$(pwd)

# Install dependencies
cpan Bio::SeqIO
```

## Related Skills

- **check-carbon-sources** - Analyze carbon source utilization (62 carbon sources)
- **compare-gap-fba** - Cross-validate GapMind with FBA predictions
- **predict-growth** - FBA-based growth prediction
- **recommend-media** - Medium recommendation workflow

---

**Skill Type:** Simple
**Agent:** GapMindAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-18
