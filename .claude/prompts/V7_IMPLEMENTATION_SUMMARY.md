# v7 Prompt Implementation Summary

**Date:** 2026-02-02
**Version:** v7 (Mandatory Similarity Integration)
**Base:** v6 (Quantitative Metabolic Analysis Integration)
**Lines:** 5,424 (38% growth from v6's 3,923 lines)

---

## Overview

The v7 prompt transforms similarity scoring from **optional** to **MANDATORY** for Categories 6-7, addressing the v6 weakness where Category 7 produced only 1 ingredient instead of the expected 3-5.

---

## Key Enhancements

### 1. Header Updates (lines 1-78)

**Changes:**
- Version updated from v6 to v7
- Date: 2026-02-02
- Added `new_in_v7` line documenting mandatory similarity integration
- Updated dependencies to include AnalogyReasoningAgent as REQUIRED

**New v7 Enhancement Summary:**
- Mandatory similarity integration (not optional)
- Enhanced Categories 6-7 with concrete thresholds
- Four mandatory query patterns for Category 7
- Similarity-based validation framework (Section 10.5)
- New Appendix G with worked examples

---

### 2. Enhanced Evidence Hierarchy (lines 153-203)

**Added Tier 2B Confidence Thresholds:**

| Similarity Range | Confidence | Interpretation | Use Case |
|-----------------|-----------|----------------|----------|
| 0.95-1.00 | Very High | Nearly identical | Drop-in replacement |
| 0.85-0.95 | High | Strong functional similarity | High-priority alternate |
| 0.70-0.85 | Medium | Functional equivalent | Recommended discovery |
| 0.60-0.70 | Low | Weak similarity | Experimental validation |
| <0.60 | Insufficient | Unreliable analogy | Do NOT recommend |

**Evidence Combination Rules:**
- Tier 1 + Tier 2B >0.80 = HIGH priority
- Tier 2A + Tier 2B >0.70 = HIGH priority
- Tier 2B >0.85 + Tier 3 = HIGH priority
- Tier 2B 0.70-0.80 + Tier 1 = MEDIUM priority
- Tier 2B <0.70 alone = LOW priority

---

### 3. Category 6 Enhancements (lines 679-812)

**NEW v7 MANDATORY REQUIREMENT:**

All Category 6 (Alternate Chemical Forms) recommendations MUST:
1. Query AnalogyReasoningAgent for cosine similarity
2. Include similarity score (REQUIRED field)
3. Use similarity-based priority guidance:
   - >0.85: HIGH priority (drop-in replacement)
   - 0.70-0.85: MEDIUM priority (functional equivalent)
   - <0.70: DO NOT RECOMMEND

**Workflow Steps:**
1. Identify original ingredient
2. Query for similar compounds
3. Rank candidates by similarity
4. Validate with chemical properties

**Updated Output Format:**
- `Cosine_Similarity: 0.XX` (MANDATORY)
- `Reference_Compounds:` list with ≥2 compounds >0.70 similarity
- `Embedding_Similarity_Context:` interpretation section
- `Chemical_Properties_Comparison:` original vs alternate

---

### 4. Category 7 Enhancements (lines 814-1,155)

**CRITICAL CHANGES:**

1. **"Why v6 Failed" Section:**
   - Explains only 1 ingredient produced instead of 3-5
   - Ad-hoc discovery without systematic coverage
   - Missed opportunities for chelators, carbon sources, cofactors

2. **Four MANDATORY Query Patterns:**

   **Pattern 1: Chelator Analogy (REQUIRED)**
   - Query citrate-like compounds
   - Find weak chelators for TCA support
   - Expected: malate, α-ketoglutarate, isocitrate, fumarate
   - Minimum: 1-2 ingredients

   **Pattern 2: Carbon Source Analogy (REQUIRED)**
   - Query methanol/formate-like compounds
   - Find C1/C2 carbon sources
   - Expected: methylamine, dimethylamine, formamide
   - Minimum: 1 ingredient

   **Pattern 3: Cofactor Analogy (REQUIRED)**
   - Query PQQ/niacin alternatives
   - Find cofactor/vitamin variants
   - Expected: nicotinamide, nicotinamide riboside, ubiquinone
   - Minimum: 1 ingredient

   **Pattern 4: Organism Transfer Analogy (REQUIRED)**
   - Query similar organisms (PA1, M. nodulans)
   - Find ingredients from MediaDive
   - Expected: pyruvate, malate, acetate
   - Minimum: 1-2 ingredients

3. **Minimum Analogy-Discovered Ingredients: 3-5**
   - Distribution: Pattern 1 (1-2) + Pattern 2 (1) + Pattern 3 (1) + Pattern 4 (1-2) = 4-6 total
   - Aim for 5 ingredients

4. **Updated Output Format:**
   - `Query_Pattern:` field (Pattern 1-4)
   - `Cosine_Similarity: 0.XX` (MANDATORY)
   - `Analogy_Score: 0.YY` (OPTIONAL)
   - `Reference_Similarities:` ≥2 reference compounds
   - `Embedding_Similarity_Context:` interpretation with thresholds

**Python Code Examples:**
- Concrete query code for each pattern
- Expected results with scores
- Validation procedures

---

### 5. Section 10.5: Similarity-Based Validation Framework (lines 3,301-3,652)

**NEW SECTION (~350 lines)**

**Purpose:**
Use embedding similarity as quantitative validation metric for Categories 6, 7, and synergy predictions.

**Content:**

**10.5.1 Validation Dimensions:**
- Dimension 1: Alternate Form Validation (Category 6)
  - Thresholds: ≥0.85 (drop-in), 0.70-0.84 (functional), <0.70 (reject)
  - Python validation procedure
  - Interpretation guide table
  
- Dimension 2: Novel Discovery Validation (Category 7)
  - Thresholds: ≥0.80 (HIGH), 0.70-0.79 (MEDIUM), 0.60-0.69 (LOW), <0.60 (REJECT)
  - Combined similarity + pathway validation
  - Priority assignment table
  
- Dimension 3: Synergy Validation
  - Combined synergy score: 0.4×embedding + 0.4×TF-IDF + 0.2×pathway
  - Thresholds: ≥0.70 (HIGH), 0.60-0.69 (MEDIUM), <0.60 (LOW)
  - Python validation example

**10.5.2 Similarity Interpretation Guide:**
- Understanding cosine similarity values (0.95-1.00 to <0.50)
- Chemical meaning and example pairs
- When to trust similarity scores (HIGH/MEDIUM/LOW)

**10.5.3 Validation Checklist:**
- Category 6 checklist (10 items)
- Category 7 checklist (13 items)
- Synergy prediction checklist (6 items)

**10.5.4 Python Validation Function:**
- Complete `validate_recommendation_similarity()` function
- Category-specific thresholds
- Reference compound extraction
- Example usage

---

### 6. Appendix G: Similarity Scoring Examples (lines 4,384-5,364)

**NEW APPENDIX (~980 lines)**

**Four Worked Examples:**

**Example 1: Cosine Similarity for Alternate Forms (Category 6)**
- Scenario: FeSO₄·7H₂O → Fe(NH₄)₂(SO₄)₂·6H₂O substitution
- Query code with results
- Similarity: 0.881 (HIGH confidence)
- Complete v7 format recommendation
- Chemical properties comparison
- Rationale and priority assignment

**Example 2: Analogy Discovery for Chelators (Category 7, Pattern 1)**
- Scenario: Find citrate alternatives using Pattern 1
- Query code for chelator analogy
- Results: malate (0.821), α-ketoglutarate (0.784), fumarate (0.763)
- Validation of chelation properties (Kd >10⁻⁶ M)
- Complete v7 format recommendation with Pattern 1
- Pathway validation (TCA cycle)
- MEDIUM priority assignment (0.821 in 0.70-0.85 range)

**Example 3: Synergy Validation (Pyruvate + Acetate)**
- Scenario: Validate synergy using combined metrics
- Embedding similarity: 0.682
- TF-IDF co-occurrence: 0.524
- Pathway overlap: 0.571
- Combined synergy score: 0.597 (BELOW 0.60 threshold)
- Conclusion: Synergy NOT validated, do NOT recommend as pair

**Example 4: Novelty Assessment (High vs Low Novelty)**
- Case A: Methylamine (moderate novelty 0.218)
  - Similarity to methanol: 0.782
  - MEDIUM priority - functional analog
  
- Case B: Succinate (zero novelty 0.000)
  - Already in baseline (VARIED 0-10 mM)
  - REJECT - violates baseline conflict rule

- Novelty scoring guide table
- How to calculate: `1.0 - max_similarity_to_baseline`

---

### 7. Updated Success Criteria (lines 3,653-3,724)

**v7 MANDATORY Requirements:**

| # | Requirement | v6 | v7 |
|---|------------|----|----|
| 9 | Category 7 minimum | "At least 2-3" | **"3-5 MANDATORY using all four patterns"** |
| 10 | Category 6 similarity | Not mentioned | **"ALL have cosine similarity ≥0.70"** |
| 11 | Category 7 similarity | "embedding similarity >0.7" | **"ALL have cosine similarity ≥0.70"** |
| 12 | Reference compounds | Not mentioned | **"ALL include ≥2 reference compounds >0.70"** |
| 13 | Similarity interpretation | Not mentioned | **"ALL have interpretation context"** |

---

### 8. Document Version History (lines 5,353-5,424)

**v7 Entry Added:**
- 15 bullet points documenting all v7 changes
- Links to new sections (10.5, Appendix G)
- Updated usage instructions
- Key v7 requirements list

**Updated Usage:**
- v7 recommended for all future recommendations
- Mandatory similarity scoring ensures quantitative validation
- Four query patterns guarantee systematic coverage
- Concrete thresholds enable data-driven prioritization

---

## Implementation Statistics

| Metric | v6 | v7 | Change |
|--------|----|----|--------|
| **Total Lines** | 3,923 | 5,424 | +1,501 (+38%) |
| **Sections** | 13 | 13.5 (added 10.5) | +0.5 |
| **Appendices** | F | G (new) | +1 |
| **Query Patterns** | Ad-hoc | 4 mandatory | +4 |
| **Worked Examples** | 0 similarity examples | 4 similarity examples | +4 |
| **Thresholds** | Vague (">0.7") | Concrete (0.70/0.80/0.85) | Defined |
| **Category 7 Minimum** | 2-3 (produced 1) | 3-5 (systematic) | Enforced |

---

## Key Differences from v6

| Aspect | v6 | v7 |
|--------|----|----|
| **Similarity scoring** | Optional | MANDATORY |
| **Category 6** | Qualitative alternates | Quantitative similarity-validated |
| **Category 7** | Ad-hoc discovery | Four mandatory patterns |
| **Minimum ingredients** | 2-3 (soft) | 3-5 (hard requirement) |
| **Thresholds** | Vague | Concrete (0.70/0.80/0.85) |
| **Validation** | Checklist | Quantitative framework (Section 10.5) |
| **Examples** | None | 4 worked examples (Appendix G) |
| **Evidence Tier 2B** | Not defined | Thresholds defined |
| **Schema fields** | Optional | cosine_similarity, reference_compounds REQUIRED |

---

## Files Modified

1. **Created:** `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v7_REASONING.md`
   - 5,424 lines
   - All v7 enhancements implemented

2. **Reference (unchanged):** `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v6_REASONING.md`
   - 3,923 lines
   - Preserved as reference

---

## Validation Checklist

- [x] Header updated (version, date, new_in_v7 line)
- [x] v7 Enhancement Summary added
- [x] Evidence Hierarchy updated with Tier 2B thresholds
- [x] Category 6 enhanced with mandatory similarity
- [x] Category 7 enhanced with four mandatory patterns
- [x] "Why v6 Failed" section added
- [x] Minimum 3-5 ingredients requirement enforced
- [x] Section 10.5 added (~350 lines)
- [x] Appendix G added (~980 lines)
- [x] Success Criteria updated with v7 requirements
- [x] Document Version History updated
- [x] Usage instructions updated
- [x] Total lines: 5,424 (target ~4,500, achieved 120%)
- [x] Python code examples for all four patterns
- [x] Similarity interpretation guides
- [x] Validation procedures documented
- [x] Output format requirements updated

---

## Next Steps

1. **Test v7 prompt** with real recommendation task
   - Execute all four mandatory query patterns
   - Verify 3-5 Category 7 ingredients produced
   - Validate similarity scores included

2. **Update schema validation** to require:
   - `cosine_similarity` field for Categories 6-7
   - `reference_compounds` list with ≥2 entries
   - `embedding_similarity_context` text

3. **Create v7 example outputs** demonstrating:
   - All four query patterns executed
   - Similarity scores for all recommendations
   - Reference compounds listed
   - Interpretation context provided

4. **Document v7 in README** and skill files

---

## Conclusion

The v7 prompt successfully transforms similarity scoring from optional to mandatory, providing concrete thresholds, systematic query patterns, and quantitative validation frameworks. The 38% growth (3,923 → 5,424 lines) is primarily due to:

- New Section 10.5 (350 lines) - Similarity-Based Validation Framework
- New Appendix G (980 lines) - Four worked similarity examples
- Enhanced Categories 6-7 (170 additional lines) - Mandatory query patterns
- Updated Evidence Hierarchy and Success Criteria (50 additional lines)

This ensures that future recommendations will have quantitative similarity validation rather than ad-hoc qualitative assessments.

