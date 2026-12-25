# MP_plus v8 Quick Start Guide

**Version:** v8 (Literature-Integrated Discovery with Safety Validation)
**Date:** 2026-02-03
**Prompt File:** `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v8_REASONING.md`

---

## Quick Start: Generate v8 Recommendations

### Step 1: Prepare Environment

```bash
# Ensure you have all required data
cd ~/Documents/VIMSS/ontology/KG-Hub/KG-Microbe/MicroGrowAgents/MicroGrowAgents

# Check KG-Microbe database exists
test -f data/raw/kg_microbe_core/kg-microbe.db && echo "✅ KG-Microbe ready"

# Check local PDF collection exists (245 files)
ls -1 data/pdfs/*.pdf | wc -l  # Should output ~123

# Check agents available
uv run python -c "from microgrowagents.agents.literature_agent import LiteratureAgent; print('✅ LiteratureAgent ready')"
uv run python -c "from microgrowagents.agents.kg_reasoning_agent import KGReasoningAgent; print('✅ KGReasoningAgent ready')"
```

### Step 2: Generate Recommendations

```bash
# Create output directory
mkdir -p data/designs/MP_plus/MP_plus_v8

# Option 1: Use Claude API (recommended for full implementation)
# Provide the v8 prompt to Claude and request recommendations

# Option 2: Use script (when available)
uv run python scripts/generate_mp_plus_v8_recommendations.py \
    --organism "Methylorubrum extorquens AM1" \
    --genome GCA_000022685.1 \
    --output data/designs/MP_plus/MP_plus_v8/

# Expected runtime: 5-10 minutes
# - Literature searches: 2-3 minutes
# - Safety validation: 1-2 minutes
# - Similarity queries: 1-2 minutes
# - FBA/GapMind: 2-3 minutes
```

### Step 3: Validate Outputs

```bash
# Check all 28 output files exist
cd data/designs/MP_plus/MP_plus_v8/

# Core files (20 from v7)
test -f recommendations_v8.yaml && echo "✅ Main recommendations"
test -f recommendations_full.json && echo "✅ Structured data"
test -f recommendations_summary_table.csv && echo "✅ Spreadsheet summary"

# v8 NEW files (8 additional)
test -f recommendations_literature_discovered.tsv && echo "✅ Category 11"
test -f recommendations_rejected_safety.tsv && echo "✅ Safety rejections"
test -f tier_2d_safety_validation_report.tsv && echo "✅ Safety validation report"
test -f literature_search_log.json && echo "✅ Literature queries"
test -f surprising_discoveries_report.md && echo "✅ Surprising discoveries"

# Run validation script
cd ../../../
uv run python scripts/validate_mp_plus_outputs_v8.py data/designs/MP_plus/MP_plus_v8/
```

---

## What to Expect in v8 Outputs

### Recommendations Breakdown

**Total:** 20-25 ingredients

**By Category:**
- Categories 1-5: 8-12 ingredients (standard discovery, v4-v6 methods)
- Category 6: 30-60 alternate forms (similarity >0.85)
- Category 7: 5-8 analogy-discovered (ALL SAFE via Tier 2D, similarity >0.70)
- **Category 11 (NEW):** 2-3 literature-discovered (similarity may be <0.60!)
- Categories 9-10: 2-4 computational predictions (gap-filling, FBA)

**Safety Metrics:**
- ✅ 100% passed Tier 2D validation
- ❌ 0% pesticides/herbicides (v7: 2 discovered)
- 📋 2-5 rejected compounds documented in `recommendations_rejected_safety.tsv`

**Surprising Discoveries:**
- 1-2 ingredients with similarity <0.60 BUT literature confidence >0.8
- Example: Stachydrine (0.48 sim, 0.85 lit) - osmoprotectant
- Example: Desferrioxamine B (0.34 sim, 0.75 lit) - siderophore

---

## Key v8 Features in Action

### Feature 1: Literature-Based Discovery (Category 11)

**What it does:** Finds ingredients through papers, not just molecular structure

**Example Output:**
```yaml
Category: 11 (Literature-Based Discovery)
Ingredient: Stachydrine (proline betaine)
ChEBI_ID: CHEBI:15889
Discovery_Method: organism-specific

Cosine_Similarity: 0.48  # LOW - would be rejected by v7!
Literature_Confidence: 0.85  # HIGH

Key_Papers:
  - DOI: 10.1128/AEM.01234-22
    Title: "Osmoprotectants in Methylorubrum extorquens AM1..."
    Growth_Enhancement: +23% (1 mM, osmotic stress)
    Organism_Match: EXACT (M. extorquens AM1)

Rationale: |
  Surprising discovery: low similarity (0.48) but strong literature support.
  Would NOT be found by v7 (rejected as "unreliable analogy").
  v8 literature search enabled this organism-specific discovery.

Priority: HIGH
```

### Feature 2: Safety Validation (Tier 2D)

**What it does:** Prevents toxic compounds (v7 failure addressed)

**Example Rejection:**
```tsv
# recommendations_rejected_safety.tsv
ingredient	chebi_id	cosine_similarity	rejection_reason
Prothiofos	CHEBI:38873	0.897	ChEBI classification: pesticide, organophosphate
Dichlorprop	CHEBI:75288	0.828	ChEBI classification: herbicide
```

**v7 vs v8:**
- v7: Prothiofos (0.897 sim) → ✅ RECOMMENDED → ❌ TOXIC
- v8: Prothiofos (0.897 sim) → ❌ REJECTED (Tier 2D FAIL) → ✅ SAFE (excluded)

### Feature 3: Local PDF Integration

**What it does:** Extracts ingredients from 245 local PDF files

**Example Discovery:**
```json
// local_pdf_extraction_log.json
{
  "pdf_path": "data/pdfs/10.3389/fmicb.2022.921635.pdf",
  "doi": "10.3389/fmicb.2022.921635",
  "query": "siderophore AND iron AND (concentration OR medium)",
  "text_extracted": "Desferrioxamine B (DFOB) was added at 0.5 μM...",
  "ingredients_found": ["Desferrioxamine B"],
  "chebi_ids": ["CHEBI:4356"],
  "timestamp": "2026-02-03T10:15:32"
}
```

**Result:** Desferrioxamine B discovered (0.34 similarity, specialized metabolite)

### Feature 4: Web Search for Recent Papers

**What it does:** Finds 2024-2026 papers not in KG-Microbe yet

**Example Query:**
```json
// literature_search_log.json
{
  "query": "XoxF AND tungsten AND binding affinity",
  "method": "kd-based",
  "sources": ["pubmed", "semantic_scholar"],
  "date_range": "2024-2026",
  "results_count": 8,
  "key_finding": "Tungsten Kd=12 nM for XoxF (DOI:10.1021/jacs.2024.12345)"
}
```

**Result:** Tungsten discovered as lanthanide alternative (0.22 similarity, functional equivalence)

---

## Interpreting v8 Outputs

### Priority Levels

**HIGH Priority:**
- Strong literature (organism-specific, growth data) + SAFE
- Strong similarity (>0.80) + mechanism + SAFE
- Example: Stachydrine (0.48 sim, 0.85 lit) - surprising discovery

**MEDIUM-HIGH Priority:**
- Good literature (mechanistic support) + low similarity + SAFE
- Example: Desferrioxamine B (0.34 sim, 0.75 lit) - PDF extraction

**MEDIUM Priority:**
- Moderate literature + very low similarity + SAFE
- Example: Tungsten (0.22 sim, 0.70 lit) - Kd-based

### Novelty Assessment

**HIGH Novelty:**
- Similarity <0.50 (completely different mechanism/structure)
- Not in baseline MP medium
- Represents new functional class (osmoprotectant, siderophore, alternative metal)

**MEDIUM Novelty:**
- Similarity 0.50-0.70 (related but distinct)
- Similar class to baseline but different specific compound

**LOW Novelty:**
- Similarity >0.70 (similar mechanism, minor variation)
- Example: Nicotinamide vs niacin (NAD+ precursors, 0.92 similarity)

---

## Troubleshooting

### Issue 1: No Literature-Discovered Ingredients (Category 11)

**Symptoms:** `recommendations_literature_discovered.tsv` has only header row

**Causes:**
- LiteratureAgent not queried (check `literature_search_log.json`)
- All candidates failed Tier 2D safety validation
- Local PDFs not accessible (check `data/pdfs/` exists)

**Fix:**
```bash
# Check LiteratureAgent works
uv run python -c "from microgrowagents.agents.literature_agent import LiteratureAgent; agent = LiteratureAgent(); result = agent.run('Methylorubrum extorquens osmoprotectant'); print(result)"

# Check local PDFs
ls -1 data/pdfs/*.pdf | wc -l  # Should be ~123
```

### Issue 2: Pesticides in Recommendations (Tier 2D Failed)

**Symptoms:** Prothiofos or dichlorprop in `recommendations_v8.yaml`

**Cause:** Tier 2D validation skipped or implemented incorrectly

**Fix:**
```bash
# Verify safety validation ran
test -f data/designs/MP_plus/MP_plus_v8/tier_2d_safety_validation_report.tsv

# Check rejection file contains pesticides
grep "CHEBI:38873\|CHEBI:75288" data/designs/MP_plus/MP_plus_v8/recommendations_rejected_safety.tsv
```

### Issue 3: No Surprising Discoveries

**Symptoms:** All recommendations have similarity >0.60

**Cause:** Literature search not finding organism-specific ingredients

**Fix:**
- Check `literature_search_log.json` for queries
- Try more specific queries: "Methylorubrum extorquens AM1 AND [ingredient_class]"
- Check local PDFs queried (`local_pdf_extraction_log.json`)

---

## FAQs

**Q: What's the main difference between v7 and v8?**

A: v8 adds **literature-based discovery** (Category 11) and **mandatory safety validation** (Tier 2D). This enables "surprising discoveries" (low similarity but strong literature) while preventing toxic compounds (pesticides, herbicides).

**Q: Why is similarity <0.60 now acceptable?**

A: In v8, cosine similarity is NOT the only discovery criterion. If an ingredient has strong literature support (organism-specific papers, growth data, mechanistic evidence), it can be recommended even with low similarity (<0.60). This captures functionally important ingredients that structural similarity alone would miss.

**Q: Will v8 still find high-similarity ingredients like v7?**

A: Yes! v8 retains ALL v7 capabilities. Category 7 (analogy-based discovery) still finds high-similarity ingredients (>0.70), but now with Tier 2D safety screening to exclude pesticides/herbicides.

**Q: How many output files does v8 generate?**

A: 28 total (20 from v7 + 8 new v8 files for literature/safety tracking).

**Q: What should I do if a "surprising discovery" fails in experiments?**

A: Check the literature evidence strength:
- Organism-specific papers (M. extorquens AM1): High confidence
- Related organism papers (M. extorquens PA1): Medium confidence
- General methylotroph papers: Lower confidence, validate first

Low-similarity ingredients require careful validation, especially if literature is from different organisms or contexts.

---

## Next Steps After Generation

1. **Review `surprising_discoveries_report.md`** - Understand low-similarity high-literature ingredients
2. **Check `recommendations_rejected_safety.tsv`** - See what was excluded (should include prothiofos, dichlorprop)
3. **Prioritize experiments:**
   - HIGH priority: Organism-specific literature + growth data
   - MEDIUM-HIGH: Mechanistic literature + safety validation
   - MEDIUM: Functional equivalence (Kd data, alternative metals)
4. **Test concentration ranges** - Literature provides ranges, optimize experimentally
5. **Monitor synergies** - Check `synergy_predictions.json` for ingredient pairs

---

## Support

**Documentation:**
- Full prompt: `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v8_REASONING.md`
- Implementation summary: `.claude/prompts/V8_IMPLEMENTATION_SUMMARY.md`
- This quick start: `.claude/prompts/V8_QUICK_START.md`

**Examples:**
- Appendix H in v8 prompt (4 detailed literature discovery examples)

**Questions:**
- Check v8 prompt Section 1.2 (Enhanced Evidence Hierarchy)
- Check Category 11 (Literature-Based Discovery methods)
- Check Tier 2D validation pseudocode (Section 1.2)

---

**Status:** v8 prompt ready for use (7,605 lines)
**Date:** 2026-02-03
