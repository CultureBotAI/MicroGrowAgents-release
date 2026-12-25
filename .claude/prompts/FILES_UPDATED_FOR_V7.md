# MP_plus v7 Implementation Summary

**Date:** 2026-02-02
**Version:** v7 (Mandatory Similarity Integration)
**Base:** v6 (Quantitative Metabolic Analysis Integration)

## Executive Summary

v7 enhances the MP_plus recommendation system by making **embedding similarity scoring mandatory** throughout all recommendation categories, particularly for alternate chemical forms (Category 6) and analogy-based discoveries (Category 7). This addresses the critical gap where v6 only produced 1 analogy-discovered ingredient despite extensive AnalogyReasoningAgent documentation.

### Key Problem Solved

**v6 Issue:** Despite 25+ mentions of AnalogyReasoningAgent and documented embedding similarity capabilities, v6 recommendations only included:
- 1 analogy-discovered ingredient (HEPES in Category 7)
- 5 alternate ingredients (Category 6) with **NO cosine similarity scores**
- Vague similarity thresholds ("high similarity" without numbers)

**v7 Solution:** Makes similarity scoring MANDATORY with:
- Concrete thresholds (0.70, 0.80, 0.85)
- Four mandatory query patterns for Category 7
- Minimum 3-5 analogy-discovered ingredients (enforced)
- Cosine similarity required for ALL Category 6 alternates
- Reference compounds (≥2) required for validation

---

## Files Modified

### 1. Prompt Files

**Created:**
- `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v7_REASONING.md` (5,424 lines, +38% from v6)

**Key Sections Enhanced:**
- **Header (lines 1-20):** Updated version, date, new_in_v7 declaration
- **Category 6 (lines ~594-900):** MANDATORY cosine similarity, threshold guidance, workflow steps
- **Category 7 (lines ~619-1300):** Four mandatory query patterns, minimum 3-5 ingredients, "Why v6 Failed" section
- **Section 10.5 (lines ~3314-3670):** NEW similarity-based validation framework (~350 lines)
- **Appendix G (lines ~4384-5363):** NEW similarity scoring examples (~980 lines)
- **Evidence Framework (lines ~93-250):** Updated Tier 2B thresholds, combination rules

### 2. Schema Files

**Modified:**
- `src/microgrowagents/schema/mp_plus_schema.yaml`

**Changes:**

#### AdditionalIngredient class (new fields):
```yaml
cosine_similarity:
  description: Maximum cosine similarity to reference compounds (0-1) (v7+)
  range: float

reference_similarities:
  description: List of reference compounds with similarity scores (v7+)
  range: ReferenceSimilarity
  multivalued: true

novelty_assessment:
  description: Novelty level based on similarity (v7+)
  range: NoveltyEnum

analogy_score:
  description: Analogy-specific score for Category 7 (v7+)
  range: float
```

#### AlternateForm class (new fields):
```yaml
cosine_similarity_to_original:
  description: Cosine similarity between alternate and original form (v7+)
  range: float

similarity_interpretation:
  description: Textual interpretation of similarity score (v7+)
  range: SimilarityInterpretationEnum

reference_compounds:
  description: Reference compounds for context (v7+)
  range: ReferenceSimilarity
  multivalued: true
```

#### New class: ReferenceSimilarity
- compound_name, chebi_id, cosine_similarity, context fields

#### New enums:
- `NoveltyEnum`: HIGH/MEDIUM/LOW based on similarity
- `SimilarityInterpretationEnum`: NEARLY_IDENTICAL/VERY_HIGH/HIGH/MEDIUM/LOW

### 3. Documentation Files

**Created:**
- `.claude/prompts/FILES_UPDATED_FOR_V7.md` (this file)

---

## Key Enhancements by Section

### 1. Category 6: Alternate Chemical Forms (Enhanced)

**MANDATORY** cosine similarity between original and alternate with concrete thresholds:
- **>0.85:** HIGH priority (drop-in replacement)
- **0.70-0.85:** MEDIUM priority (functional equivalent)
- **<0.70:** DO NOT RECOMMEND (different chemical behavior)

### 2. Category 7: Analogy-Based Discovery (Enhanced)

**MANDATORY** minimum 3-5 ingredients using **Four Query Patterns:**
1. **Pattern 1: Chelator Analogy** (citrate → malate, α-ketoglutarate)
2. **Pattern 2: Carbon Source Analogy** (methanol → methylamine, formate)
3. **Pattern 3: Cofactor Analogy** (PQQ alternatives, niacin variants)
4. **Pattern 4: Organism Transfer** (PA1 → AM1 ingredient knowledge)

### 3. Section 10.5: Similarity-Based Validation (NEW)

**NEW SECTION** (~350 lines) providing:
- Validation dimensions for Categories 6, 7, synergy
- Similarity interpretation guide (0.95-1.00 = nearly identical, etc.)
- Validation checklist with specific thresholds
- Python validation function example

### 4. Appendix G: Similarity Scoring Examples (NEW)

**NEW APPENDIX** (~980 lines) with four worked examples:
1. Cosine Similarity for Alternate Forms (FeSO₄ → Fe(NH₄)₂(SO₄)₂)
2. Analogy Discovery for Chelators (citrate → malate)
3. Synergy Validation (Pyruvate + Acetate)
4. Novelty Assessment (methylamine vs succinate)

---

## Implementation Statistics

| Metric | v6 | v7 | Change |
|--------|----|----|--------|
| **Total Lines** | 3,923 | 5,424 | +1,501 (+38%) |
| **Sections** | 13 | 13 + 10.5 | +0.5 |
| **Appendices** | F | F + G | +1 |
| **Query Patterns** | 0 (ad-hoc) | 4 (enforced) | +4 |
| **Worked Examples** | 0 | 4 | +4 |
| **Thresholds** | Vague | Concrete (0.70/0.80/0.85) | Defined |
| **Category 7 Min** | 2-3 (produced 1) | 3-5 (enforced) | Required |
| **Category 6 Similarity** | 0/5 had scores | ALL MUST have | MANDATORY |

---

## Expected Output Differences

### v6 Output
- 1 analogy-discovered ingredient
- 5 alternates with NO similarity scores
- Embedding similarity in synergy analysis only

### v7 Output (Expected)
- 3-5 analogy-discovered ingredients (MANDATORY)
- ALL alternates with cosine_similarity >0.70
- ALL Category 6/7 with ≥2 reference compounds
- NEW files: `analogy_discovery_details.tsv`, `similarity_validation_report.tsv`

---

## Validation Criteria

### v7 Success Checklist

**Prompt:**
- [x] v7 header with updated version, date, new_in_v7
- [x] Category 6 has MANDATORY similarity requirement
- [x] Category 7 has four mandatory query patterns
- [x] Category 7 has minimum 3-5 ingredient requirement
- [x] Section 10.5 added (similarity-based validation)
- [x] Appendix G added (4 worked examples)
- [x] Evidence Tier 2B thresholds defined

**Schema:**
- [x] cosine_similarity field added to AdditionalIngredient
- [x] reference_similarities field added (multivalued)
- [x] novelty_assessment enum added
- [x] analogy_score field added
- [x] cosine_similarity_to_original added to AlternateForm
- [x] similarity_interpretation enum added
- [x] ReferenceSimilarity class added
- [x] NoveltyEnum and SimilarityInterpretationEnum added

**Output (when v7 generates recommendations):**
- [ ] ≥3 analogy-discovered ingredients (Category 7)
- [ ] All Category 6 alternates have cosine_similarity >0.70
- [ ] All Category 7 have cosine_similarity >0.65
- [ ] All have ≥2 reference compounds
- [ ] analogy_discovery_details.tsv created
- [ ] similarity_validation_report.tsv created

---

## Next Steps

### 1. Test AnalogyReasoningAgent Integration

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

### 2. Generate v7 Recommendations

Use v7 prompt to generate recommendations with expected output:
- 21-25 ADDITIONAL ingredients
- 5-8 ALTERNATE ingredients
- All with full similarity validation

### 3. Validate v7 Output

Check for mandatory fields and minimum requirements using validation script.

### 4. Compare v6 vs v7 Outputs

Create comparison report showing improvements in similarity coverage.

---

## Migration Guide: v6 → v7

**Schema:** v7 fields are additive (no breaking changes)
- v6 files validate against v7 schema (new fields optional)
- v7 files NOT compatible with v6 schema (new required fields)

**Recommendation:** Use v7 for all new work.

---

## Summary

v7 transforms MP_plus from qualitative similarity mentions to **quantitative mandatory similarity validation** with:

1. **Concrete thresholds** (0.70, 0.80, 0.85)
2. **Mandatory query patterns** (4 patterns)
3. **Minimum requirements** (3-5 ingredients)
4. **Validation framework** (Section 10.5 + Appendix G)
5. **Schema enforcement** (new fields make similarity data-first)

This ensures future recommendations have the same quantitative rigor for similarity as v6 added for FBA and gap analysis.

---

**Implementation completed:** 2026-02-02
**Files modified:** 2 (prompt + schema)
**Lines added:** ~6,500
**Ready for testing:** Yes
