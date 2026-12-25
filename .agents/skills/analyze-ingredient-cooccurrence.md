# Analyze Ingredient Co-occurrence

**Version:** 1.0.0
**Category:** Simple
**Agent:** IngredientCooccurrenceAgent

## Overview

Analyzes ingredient co-occurrence patterns using TF-IDF-like scoring to provide statistical evidence for ingredient recommendations.

This skill addresses a critical gap in ingredient validation: statistical evidence from real media formulations. When recommending ingredients, we need to know:
- How often do these ingredients co-occur in actual media?
- Is this association meaningful or just because they're both common?
- What ingredients are strongly associated (frequent together but rare overall)?

## TF-IDF Analogy for Media

**Traditional TF-IDF** (for text documents):
- TF (Term Frequency): How often a word appears in a document
- IDF (Inverse Document Frequency): log(total_docs / docs_containing_word)
- TF-IDF score: Words frequent in this document but rare across all documents

**Adapted for Media Ingredients**:
- **TF (Ingredient Frequency)**: co_occurrence_count / media_with_ingredient_a
- **IDF (Inverse Media Frequency)**: log(total_media / co_occurrence_count)
- **Co-occurrence Score**: TF × IDF

**Example**:
- Glucose + NH4+ co-occur in 80% of media → HIGH TF, LOW IDF (ubiquitous)
- PQQ + Neodymium co-occur in 5 media → LOWER TF, HIGH IDF (meaningful!)

**Goal**: Identify PQQ + Neodymium as a meaningful association for validation.

## Usage Modes

### 1. Find Associations for an Ingredient

```python
from microgrowagents.skills.simple import AnalyzeCooccurrenceSkill

skill = AnalyzeCooccurrenceSkill()
result = skill.execute(
    query="Find ingredients that co-occur with PQQ",
    ingredients=["PQQ"],
    top_n=10,
    min_tfidf=0.1
)

print(result["formatted"])
```

**Output:**
```markdown
# Ingredient Co-occurrence Associations

## PQQ
**Total media:** 15
**Associations:** 8

### Top Associations
- **neodymium**: 5 media, TF-IDF: 2.41 (high)
  PQQ and neodymium have strong association (5 media, TF-IDF: 2.41)
- **biotin**: 8 media, TF-IDF: 1.83 (medium)
  PQQ and biotin co-occur moderately (8 media, TF-IDF: 1.83)
...
```

### 2. Validate Ingredient Pair

```python
result = skill.execute(
    query="Validate PQQ and neodymium pair",
    validate_pair=("PQQ", "neodymium"),
    formulation={"PQQ": "0.5 μM", "methanol": "100 mM"}
)

print(result["formatted"])
```

**Output:**
```markdown
# Ingredient Pair Validation

**Supported:** ✅ Yes
**Co-occurrence:** 5 media
**TF-IDF Score:** 2.413
**Confidence:** high

## Evidence
PQQ and neodymium co-occur in 5 media (TF-IDF: 2.41, significance: high)

## Example Media
- mediadive.medium:123
- mediadive.medium:456
...
```

### 3. Analyze Complete Formulation

```python
formulation = {
    "glucose": "10 g/L",
    "NH4Cl": "1 g/L",
    "K2HPO4": "0.5 g/L",
    "MgSO4": "0.2 g/L"
}

result = skill.execute(
    query="Analyze formulation co-occurrence patterns",
    formulation=formulation
)

print(result["formatted"])
```

**Output:**
```markdown
# Formulation Co-occurrence Analysis

**Ingredient Count:** 4
**Formulation Score:** 1.523

## Pairwise Associations
- **glucose** + **NH4Cl**: 850 media, TF-IDF: 1.82 (medium)
- **glucose** + **K2HPO4**: 720 media, TF-IDF: 1.65 (medium)
- **NH4Cl** + **K2HPO4**: 680 media, TF-IDF: 1.58 (medium)
- **MgSO4** + **glucose**: 640 media, TF-IDF: 1.51 (medium)
...

## Recommendations
- ✅ Formulation has strong co-occurrence patterns. Ingredients commonly appear together.
```

### 4. Get Top Co-occurrence Pairs (Matrix Mode)

```python
result = skill.execute(
    query="Show top ingredient co-occurrence pairs",
    top_n=20
)

print(result["formatted"])
```

**Output:**
```markdown
# Top Co-occurrence Pairs

**Total pairs:** 20

## Rankings
1. **glucose** + **NH4Cl**: 850 media, TF-IDF: 1.82 (medium)
2. **NaCl** + **KCl**: 720 media, TF-IDF: 1.75 (medium)
...
```

## Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | str | No | - | Natural language query describing analysis |
| `ingredients` | list[str] | No | - | List of ingredients to analyze |
| `formulation` | dict[str, str] | No | - | Formulation to analyze (ingredient: concentration) |
| `validate_pair` | tuple[str, str] | No | - | Ingredient pair to validate |
| `medium_name` | str | No | - | Medium name to analyze (fetches composition) |
| `top_n` | int | No | 10 | Number of top results to return |
| `min_tfidf` | float | No | 0.1 | Minimum TF-IDF score threshold |
| `output_format` | str | No | "markdown" | Output format ("markdown" or "json") |

## Output Format

### Success Response
```python
{
    "success": True,
    "data": {
        # Mode-specific data (associations, validation, formulation analysis, or matrix)
    },
    "formatted": "# Markdown or JSON string..."
}
```

### Error Response
```python
{
    "success": False,
    "error": "Error message"
}
```

## Use Cases

### 1. Validate Ingredient Recommendations

**Scenario:** MediaFormulationAgent recommends adding biotin to MP medium. Check if biotin co-occurs with other MP ingredients.

```python
mp_formulation = {
    "PQQ": "0.5 μM",
    "neodymium": "3 μM",
    "methanol": "100 mM",
    # ... other MP ingredients
}

result = skill.execute(
    query="Validate biotin recommendation for MP medium",
    validate_pair=("biotin", "PQQ"),
    formulation=mp_formulation
)

# Check if supported
if result["data"]["supported"]:
    print(f"✅ Biotin co-occurs with PQQ in {result['data']['co_occurrence']} media")
    print(f"   TF-IDF: {result['data']['tfidf_score']:.2f} ({result['data']['confidence']})")
else:
    print("⚠️ Weak co-occurrence support - validate with literature")
```

### 2. Find Missing Ingredients

**Scenario:** Check what ingredients commonly co-occur with ingredients already in the formulation but are missing.

```python
# For each ingredient in formulation, find associations
current_formulation = {"glucose": "10 g/L", "NH4Cl": "1 g/L"}

for ingredient in current_formulation.keys():
    result = skill.execute(
        query=f"Find associations for {ingredient}",
        ingredients=[ingredient],
        top_n=5,
        min_tfidf=0.5  # High threshold for meaningful associations
    )

    # Check which associations are missing from formulation
    for assoc in result["data"][0]["associations"]:
        if assoc["ingredient"] not in current_formulation:
            print(f"Missing: {assoc['ingredient']} (TF-IDF: {assoc['tfidf_score']:.2f})")
```

### 3. Assess Formulation Novelty

**Scenario:** Determine if a formulation has unusual ingredient combinations (high novelty) or common combinations (low novelty).

```python
result = skill.execute(
    query="Analyze formulation novelty",
    formulation=novel_formulation
)

score = result["data"]["formulation_score"]

if score < 0.5:
    print("High novelty: Unusual ingredient combinations")
    print("⚠️ Validate with literature or genome analysis")
elif score > 1.5:
    print("Low novelty: Common ingredient combinations")
    print("✅ Well-established formulation pattern")
```

## Integration with KGValidationHelper

This skill integrates with `KGValidationHelper` to add co-occurrence evidence to validation reports:

```python
from microgrowagents.utils.kg_validation import KGValidationHelper

validator = KGValidationHelper()

# Generate validation report with co-occurrence evidence
report = validator.generate_validation_report(
    ingredient="biotin",
    mediadive_results={"count": 25, "total_media": 3327},
    current_formulation={"PQQ": "0.5 μM", "methanol": "100 mM"},
    include_cooccurrence=True  # NEW: Add co-occurrence validation
)

print(report)
```

**Enhanced Report:**
```markdown
# Validation Report: biotin

## MediaDive Evidence
- Found in: 25 media
- Concentration range: 0.1-5.0 μM

## 📊 Co-occurrence Evidence
- ✅ **Supported by co-occurrence data**
  - biotin co-occurs with **PQQ** in 8 media (TF-IDF: 1.83, significance: medium)
  - biotin co-occurs with **methanol** in 12 media (TF-IDF: 1.65, significance: medium)

## 📋 Recommendations
- ✅ biotin co-occurs with PQQ in 8 media (TF-IDF: 1.83)

**Overall Confidence:** MEDIUM
```

## Key Advantages

### 1. Statistical Evidence
- Goes beyond hardcoded rules and single-source queries
- Provides quantitative support for recommendations
- Identifies rare but meaningful associations

### 2. Hierarchical Search
- Searches both direct ingredients AND ingredients in solutions
- 5-10x better coverage for trace ingredients (e.g., biotin: 2 direct → 20+ via solutions)

### 3. Meaningful Associations
- TF-IDF scoring filters out ubiquitous ingredients
- Highlights specialized co-occurrences (e.g., PQQ + Neodymium in methylotroph media)

### 4. Validation Context
- Provides media examples for validation
- Confidence levels based on TF-IDF scores
- Integration with existing validation framework

## Limitations

### 1. Database Coverage
- Limited to 3,327 MediaDive media
- May not capture very specialized or new formulations

### 2. Causality
- Co-occurrence ≠ causation
- Ingredients may co-occur for non-biological reasons (e.g., historical precedent)

### 3. Trace Ingredients
- Hierarchical search helps, but trace ingredients still underrepresented
- Low co-occurrence count doesn't mean "not needed"

## Best Practices

### 1. Use with Other Validation
Co-occurrence analysis should complement, not replace, other validation:
- **Genome analysis** for biosynthesis capabilities
- **Literature search** for domain expertise
- **MediaDive** for concentration ranges

### 2. Interpret TF-IDF Scores
- **High TF-IDF (>0.8)**: Strong, meaningful association
- **Medium TF-IDF (0.3-0.8)**: Moderate association, common but not ubiquitous
- **Low TF-IDF (<0.3)**: Weak association, may be ubiquitous or rare

### 3. Consider Context
- Low co-occurrence for trace cofactors is EXPECTED (often in solutions)
- High co-occurrence may reflect database bias, not biology

### 4. Use min_tfidf Threshold
- For recommendations: `min_tfidf=0.1` (permissive)
- For validation: `min_tfidf=0.5` (strict, high confidence only)

## Examples from MicroGrowAgents

### Example 1: PQQ + Neodymium for M. extorquens AM1

```python
# Validate PQQ and Neodymium co-occurrence in MP medium
result = skill.execute(
    query="Validate PQQ and Nd for methylotroph medium",
    validate_pair=("PQQ", "neodymium"),
    formulation={"methanol": "100 mM"}
)

# Expected: Strong association (TF-IDF: 2.41)
# Rationale: Both are specific to methylotroph growth on C1 compounds
```

### Example 2: Biotin Recommendation

```python
# Check if biotin commonly co-occurs with ingredients in minimal medium
result = skill.execute(
    query="Find biotin associations for validation",
    ingredients=["biotin"],
    top_n=10,
    min_tfidf=0.3
)

# Expected: Associates with other vitamins, cofactors
# Use to validate biotin recommendation
```

## References

- **MediaDive Database:** 3,327 media formulations with ingredient concentrations
- **Hierarchical Search:** medium → solution → ingredient (10x coverage improvement)
- **TF-IDF Algorithm:** Adapted from information retrieval for media validation

## See Also

- **validate-media** skill: Three-tier validation including co-occurrence
- **search-mediadive** skill: Hierarchical ingredient search
- **KGValidationHelper:** Validation utilities with co-occurrence integration
