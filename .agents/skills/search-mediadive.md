---
name: search-mediadive
description: Search MediaDive database for culture media formulations
category: simple
requires_database: true
requires_internet: false
version: 1.0.0
---

# Search MediaDive - Culture Media Database Query

Search the MediaDive database (3,327 media formulations) to find culture media by name, type, or composition. Provides detailed formulation data for experimental microbiology.

## Overview

**MediaDive** is a comprehensive database of microbial culture media formulations. This skill provides structured access to:
- **3,327 media formulations** from published protocols
- **Complete composition data** (ingredients, concentrations, pH, temperature)
- **Media classification** (complex, defined, selective, differential)

## Key Features

- ✅ **Comprehensive Database**: 3,327 validated formulations
- ✅ **Flexible Search**: By name, type, ingredients, or organism
- ✅ **Complete Metadata**: pH, temperature, source citations
- ✅ **Fast Queries**: Indexed for sub-second retrieval
- ✅ **Validated Data**: Curated from literature

## Usage

```python
from microgrowagents.skills.simple.search_mediadive import SearchMediaDiveSkill

skill = SearchMediaDiveSkill()

# Search by name
result = skill.run(
    query="Find LB medium formulation",
    medium_name="LB"
)

# Search by type
result = skill.run(
    query="Find all complex media",
    medium_type="complex"
)
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | Yes | - | Natural language search query |
| `medium_name` | str | No | None | Exact or partial medium name |
| `medium_type` | str | No | None | Type: complex, defined, selective, minimal |
| `organism` | str | No | None | Filter by target organism |

## Output Format

```json
{
  "success": true,
  "data": {
    "media": [
      {
        "medium_id": "LB",
        "medium_name": "Luria-Bertani",
        "medium_type": "complex",
        "composition": {
          "tryptone": "10 g/L",
          "yeast_extract": "5 g/L",
          "NaCl": "10 g/L"
        },
        "ph_range": "7.0",
        "temperature_range": "37°C",
        "source_url": "https://doi.org/10.1101/pdb.rec12315"
      }
    ],
    "count": 1
  }
}
```

## Integration

**Combined with:**
- **recommend-media** - Filter recommended media
- **validate-media** - Validate formulations with FBA
- **optimize-media** - Starting point for optimization

## Important Notes

### Ingredient Search

**For searching specific ingredients** (vitamins, cofactors, minerals), use **search-ingredients-hierarchical** instead:

MediaDive stores many trace ingredients in **solutions**, not directly in media. For example:
- Biotin: 2 media (direct) vs 22 media (including solutions) - **10x difference**
- Thiamine: 10 media (direct) vs 60 media (including solutions) - **5x difference**

**Hierarchical search** finds ingredients both:
- Direct: `medium → ingredient`
- Via solutions: `medium → solution → ingredient`

See **search-ingredients-hierarchical** skill for details.

## Related Skills

- **search-ingredients-hierarchical** - Search for ingredients with complete coverage
- **recommend-media** - Phylogeny-based media recommendations
- **validate-media** - FBA validation of media
- **optimize-media** - Medium optimization

---

**Skill Type:** Simple
**Agent:** MediaMatchAgent
**Version:** 1.0.0
**Last Updated:** 2026-01-19
