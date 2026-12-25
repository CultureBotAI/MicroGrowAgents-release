# MP_plus v7 Quick Start Guide

**Version:** v7 (Mandatory Similarity Integration)
**Date:** 2026-02-02
**Status:** ✅ Implemented and tested

## What's New in v7?

v7 makes **embedding similarity scoring MANDATORY** for all alternate ingredients and analogy-based discoveries. This ensures every recommendation has quantitative validation, not just qualitative descriptions.

### Key Changes

1. **Category 6 (Alternate Forms):** ALL must have cosine similarity >0.70
2. **Category 7 (Analogy Discovery):** Minimum 3-5 ingredients using 4 mandatory query patterns
3. **Section 10.5:** NEW similarity-based validation framework
4. **Appendix G:** NEW 4 worked examples showing similarity scoring
5. **Schema:** NEW fields for cosine_similarity, reference_similarities, novelty_assessment

---

## Files You Need

### 1. Main Prompt
**`.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v7_REASONING.md`**
- 5,424 lines (38% larger than v6)
- Use this for ALL new MP_plus recommendations

### 2. Schema
**`src/microgrowagents/schema/mp_plus_schema.yaml`**
- Updated with v7 fields (version 1.1)
- Validates v7 output with new similarity fields

### 3. Documentation
**`.claude/prompts/FILES_UPDATED_FOR_V7.md`**
- Complete implementation summary
- Migration guide from v6

---

## Quick Usage

### Generate v7 Recommendations

```bash
# Use v7 prompt with your LLM/agent system
# The prompt will enforce:
# - 3-5 analogy-discovered ingredients (Category 7)
# - Cosine similarity for all Category 6 alternates
# - Reference compounds (≥2) for validation
# - Novelty assessment (HIGH/MEDIUM/LOW)
```

### Expected Output Structure

```yaml
additional_ingredients:
  - id: ADD_001
    category: 7  # Analogy-Based Discovery
    ingredient: EDTA
    # v7 REQUIRED FIELDS:
    cosine_similarity: 0.823
    analogy_score: 0.845
    reference_similarities:
      - compound_name: Citric acid
        cosine_similarity: 0.823
        context: Both chelators
      - compound_name: EGTA
        cosine_similarity: 0.792
        context: Similar chelator
    novelty_assessment: MEDIUM

alternate_forms:
  - id: ALT_001
    category: 6  # Alternate Forms
    current_form: FeSO4·7H2O
    alternate_form: Fe(NH4)2(SO4)2
    # v7 REQUIRED FIELDS:
    cosine_similarity_to_original: 0.881
    similarity_interpretation: VERY_HIGH
    reference_compounds:
      - compound_name: Iron(II) sulfate
        cosine_similarity: 1.000
        context: Original
```

---

## Validation Checklist

After generating v7 recommendations, verify:

### Mandatory Fields
- [ ] All Category 6 alternates have `cosine_similarity_to_original` >0.70
- [ ] All Category 7 discoveries have `cosine_similarity` >0.65
- [ ] All have `reference_similarities` with ≥2 references
- [ ] All references have `cosine_similarity` >0.70

### Minimum Requirements
- [ ] ≥3 analogy-discovered ingredients (Category 7)
- [ ] All 4 query patterns used:
  - [ ] Pattern 1: Chelator Analogy
  - [ ] Pattern 2: Carbon Source Analogy
  - [ ] Pattern 3: Cofactor Analogy
  - [ ] Pattern 4: Organism Transfer

### Output Files
- [ ] `recommendations_v7.yaml` with all v7 fields
- [ ] `analogy_discovery_details.tsv` (new in v7)
- [ ] `similarity_validation_report.tsv` (new in v7)

---

## Similarity Thresholds Reference

| Range | Interpretation | Category 6 Action | Category 7 Action |
|-------|---------------|-------------------|-------------------|
| **0.95-1.00** | Nearly identical | ✅ HIGH priority | ✅ Include, LOW novelty |
| **0.85-0.95** | Very high | ✅ HIGH priority | ✅ Include, LOW novelty |
| **0.70-0.85** | High | ✅ MEDIUM priority | ✅ Include, MEDIUM novelty |
| **0.65-0.70** | Moderate-high | ⚠️ Validate | ✅ Include, HIGH novelty |
| **0.60-0.65** | Moderate | ❌ Reject | ⚠️ Requires Tier 1 evidence |
| **<0.60** | Low | ❌ Reject | ❌ Reject |

---

## Four Mandatory Query Patterns (Category 7)

### Pattern 1: Chelator Analogy
```python
# Known: Citrate chelates Iron
# Query: What else chelates metals like citrate?
result = agent.run(
    "analogy",
    source_pair=("CHEBI:16738", "CHEBI:29033"),  # (Citrate, Iron)
    query_a="CHEBI:16738",
    top_k=10
)
# Expected: Malate, α-Ketoglutarate, EDTA
```

### Pattern 2: Carbon Source Analogy
```python
# Known: Methanol is C1 carbon source
# Query: What other C1 sources exist?
result = agent.run(
    "similar",
    query_node="CHEBI:17790",  # Methanol
    dimensions=["embedding", "metabolic"],
    top_k=10
)
# Expected: Methylamine, Formate, Methyl sulfide
```

### Pattern 3: Cofactor Analogy
```python
# Known: PQQ is cofactor for MDH
# Query: What else might serve as cofactor?
result = agent.run(
    "analogy",
    source_pair=("CHEBI:18943", "MDH_function"),  # (PQQ, MDH)
    query_a="CHEBI:18943",
    top_k=5
)
# Expected: Alternative quinones, niacin variants
```

### Pattern 4: Organism Transfer
```python
# Known: PA1 uses certain ingredients
# Query: Transfer knowledge from PA1 to AM1
result = agent.run(
    "transfer",
    source_organism="NCBITaxon:243230",  # M. extorquens PA1
    target_organism="NCBITaxon:272630",  # M. extorquens AM1
    function="growth_enhancement"
)
# Expected: PA1-specific ingredients that AM1 might benefit from
```

---

## Testing the Implementation

### 1. Verify AnalogyReasoningAgent Works

```bash
uv run python -c "
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent

agent = AnalogyReasoningAgent()

# Test similarity query
result = agent.run('similar', query_node='CHEBI:75832', top_k=5)
assert result['success']
print('✅ Similarity queries work')

# Test analogy query
result2 = agent.run(
    'analogy',
    source_pair=('CHEBI:16738', 'CHEBI:29033'),
    query_a='CHEBI:16738',
    top_k=5
)
assert result2['success']
print('✅ Analogy queries work')
"
```

### 2. Validate Schema

```bash
# Schema validation (should pass)
uv run linkml-validate --schema src/microgrowagents/schema/mp_plus_schema.yaml

# Test v7 fields
uv run python /private/tmp/.../scratchpad/test_v7_schema.py
```

### 3. Generate Recommendations

```bash
# Use v7 prompt to generate recommendations
# Expected output: 21-25 ingredients with full similarity validation
```

---

## Differences from v6

| Aspect | v6 | v7 |
|--------|----|----|
| **Category 7 output** | 1 ingredient | 3-5 ingredients (enforced) |
| **Category 6 similarity** | 0/5 had scores | ALL must have scores |
| **Similarity thresholds** | Vague | Concrete (0.70, 0.80, 0.85) |
| **Query patterns** | Ad-hoc | 4 mandatory patterns |
| **Reference compounds** | Optional | Required (≥2) |
| **Validation framework** | Qualitative | Quantitative (Section 10.5) |
| **Worked examples** | 0 | 4 (Appendix G) |

---

## Common Issues & Solutions

### Issue: "Not enough analogy-discovered ingredients"
**Solution:** Ensure all 4 query patterns are used systematically. Each pattern should yield 1-2 candidates.

### Issue: "Similarity score too low (<0.70)"
**Solution:** For Category 6, do NOT recommend alternates with similarity <0.70. For Category 7, require Tier 1 mechanistic evidence if similarity <0.70.

### Issue: "Missing reference compounds"
**Solution:** Every recommendation must have ≥2 reference compounds with similarity >0.70. Use `agent.run("similar", query_node=X, top_k=10)` to find references.

---

## Next Steps

1. ✅ **v7 prompt created** (5,424 lines)
2. ✅ **Schema updated** with v7 fields
3. ✅ **Documentation complete**
4. ⏳ **Generate v7 recommendations** using the new prompt
5. ⏳ **Validate output** against checklist
6. ⏳ **Compare v6 vs v7** to confirm improvements

---

## Support & Resources

- **Full implementation details:** `.claude/prompts/FILES_UPDATED_FOR_V7.md`
- **Worked examples:** See Appendix G (lines 4384-5363) in v7 prompt
- **Schema reference:** `src/microgrowagents/schema/mp_plus_schema.yaml`
- **Query patterns:** See lines 841-1020 in v7 prompt

---

**TL;DR:** Use the v7 prompt (5,424 lines) for all new work. It ensures quantitative similarity validation with concrete thresholds, mandatory query patterns, and ≥3 analogy-discovered ingredients.
