# MP_plus_reasoning_v6 Quick Start Guide

**File:** `SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v6_REASONING.md`
**Version:** v6 (Quantitative Metabolic Analysis Integration)
**Date:** 2026-02-02
**Lines:** 3,923

---

## What is v6?

v6 transforms the MP_plus recommendation system from **analogy-enhanced** (v5) to **quantitative computational metabolic design** by adding:

1. **Category 9: Gap-Filling Discovery** - Systematic auxotrophy detection (GapMindAgent)
2. **Category 10: FBA-Based Optimization** - Quantitative growth predictions (GEMsemblerAgent)
3. **Enhanced validation** - Transporter bioavailability + TF-IDF synergy
4. **Computational evidence tier** - Tier 2A with FBA predictions, gap analysis, shadow prices

---

## Key Features

| Feature | v5 | v6 |
|---------|----|----|
| Growth predictions | Qualitative | **Quantitative (+21% growth rate)** |
| Auxotrophy detection | Literature search | **GapMind systematic analysis** |
| Concentration recommendations | Literature ranges | **FBA optimal concentration sweeps** |
| Synergy validation | Embedding similarity | **TF-IDF + embedding + pathway** |
| Bioavailability | Chemical solubility | **Transporter-based uptake capacity** |

---

## 10 Ingredient Categories

**v4/v5 Categories (preserved):**
1. XoxF-MDH Activity Enhancers
2. Formaldehyde Assimilation Boosters
3. Nd Solubility Maintainers
4. Growth & Metabolic Enhancers
5. Methylolanthanin Production Stimulators
6. Alternate Chemical Forms
7. Analogy-Based Discovery (v5)
8. Organism Transfer Reasoning (v5)

**v6 Categories (NEW):**
9. **Gap-Filling Discovery** - Systematic pathway gap analysis
10. **FBA-Based Optimization** - Quantitative growth predictions

---

## Required Agents

**v5 Agents (continue using):**
- `AnalogyReasoningAgent` - Embedding similarity
- `KGReasoningAgent` - Pathway queries
- `GenomeFunctionAgent` - Enzyme annotations
- `LiteratureAgent` - DOI extraction

**v6 Agents (NEW):**
- `GapMindAgent` - Pathway completeness analysis
- `GEMsemblerAgent` - FBA metabolic modeling (optional if no CarveMe)
- `TransporterAgent` - Bioavailability validation
- `IngredientCooccurrenceAgent` - TF-IDF synergy scores

---

## Testing Agent Availability

```bash
# Test all v6 agents importable
uv run python -c "
from microgrowagents.agents.gapmind_agent import GapMindAgent
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent
from microgrowagents.agents.transporter_agent import TransporterAgent
from microgrowagents.agents.ingredient_cooccurrence_agent import IngredientCooccurrenceAgent
print('✅ All v6 agents importable')
"
```

**If FBA not available:** Can skip Category 10, still use Categories 1-9.

---

## Example: Category 9 (Gap-Filling)

**Input:**
```python
from microgrowagents.agents.gapmind_agent import GapMindAgent

agent = GapMindAgent()
result = agent.run(
    "amino_acids",
    organism="Methylorubrum extorquens AM1",
    genome_id="GCA_000022685.1"
)

# Check for gaps
for aa, data in result["data"]["pathways"].items():
    if data["confidence"] == "gap":
        print(f"AUXOTROPH: {aa} - REQUIRE supplementation")
```

**Output:**
```yaml
Category: 9 (Gap-Filling Discovery)
Ingredient: L-Methionine
Gap_Confidence: gap  # 0/8 enzymes present
Pathway: KEGG:M00017 (Methionine biosynthesis)
Missing_Enzymes: [EC:2.5.1.49, EC:2.1.1.14, EC:4.4.1.8, ...]
Recommendation: REQUIRED supplementation
Concentration: 0.1-1.0 mM
Priority: HIGH
```

---

## Example: Category 10 (FBA-Based)

**Input:**
```python
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

agent = GEMsemblerAgent()

# Reconstruct model (one-time, 10-30 min)
model_result = agent.run(
    "reconstruct",
    organism="Methylorubrum extorquens AM1",
    genome_id="GCA_000022685.1",
    tool="carveme"
)

# Test pyruvate addition
growth_result = agent.run(
    "predict_growth",
    model_id=model_result["data"]["model_id"],
    medium="MP_plus_pyruvate",
    medium_definition={
        "EX_meoh_e": -150.0,
        "EX_pyr_e": -1.0,  # Add 1 mM pyruvate
        # ... other MP medium components
    }
)

print(f"Growth improvement: +{growth_result['data']['improvement_pct']:.1f}%")
```

**Output:**
```yaml
Category: 10 (FBA-Based Optimization)
Ingredient: Pyruvate
FBA_Analysis:
  Baseline_Growth_Rate: 0.42 h⁻¹
  With_Ingredient_Growth_Rate: 0.51 h⁻¹
  Growth_Improvement: +21.4%
  Limiting_Reactions_Resolved:
    - R_PDH (Pyruvate dehydrogenase) - flux +28%
  Shadow_Price: 0.034 h⁻¹/mM
Optimal_Concentration_Range: 0.5-1.5 mM
Priority: HIGH
```

---

## Evidence Framework

**Tier 2A: Computational (NEW in v6, weight 0.9)**

Examples of computational evidence:
- "FBA predicts +21% growth with 1 mM pyruvate"
- "GapMind detects cobalamin biosynthesis gap (4/17 enzymes missing)"
- "TransporterAgent finds 2 high-affinity B12 transporters (Km 0.05 µM)"
- "TF-IDF score 0.73 for PQQ-Nd pair (p<0.001)"

**Integration:**
```
Recommendation =
  0.3 × Mechanistic_Score (pathways) +
  0.3 × Computational_Score (FBA/GapMind) +  ← NEW
  0.2 × Analogical_Score (embedding) +
  0.2 × Empirical_Score (TF-IDF)
```

---

## Validation Checklist

**For Category 9 (Gap-Filling):**
- [ ] GapMind query executed
- [ ] Pathway confidence: gap/low/medium/high
- [ ] Missing enzymes identified (EC numbers)
- [ ] Genome validated (GenomeFunctionAgent)
- [ ] Transporter checked (TransporterAgent)

**For Category 10 (FBA-Based):**
- [ ] GEM reconstructed (model ID)
- [ ] Baseline growth predicted
- [ ] Growth improvement calculated (%)
- [ ] Flux distribution analyzed
- [ ] Shadow prices computed
- [ ] Optimal concentration identified

**For Synergy (Enhanced in v6):**
- [ ] TF-IDF score >0.5 (IngredientCooccurrenceAgent)
- [ ] Statistical significance p<0.05 (Fisher's exact)
- [ ] Embedding similarity >0.7 (AnalogyReasoningAgent)
- [ ] Combined score >0.6

---

## Common Pitfalls

**❌ DON'T:**
- Recommend ingredients already in baseline (FIXED/VARIED/EXCLUDED)
- Add citrate (excluded by design, conflicts with Nd bioavailability)
- Add calcium (excluded to force XoxF pathway)
- Suggest succinate (already varied 0-150 mM)
- Recommend thiamin or biotin (already supplemented)

**✅ DO:**
- Check baseline status FIRST (Section 2.2)
- Cross-validate GapMind with genome annotations
- Use transporter analysis for bioavailability
- Compute TF-IDF scores for synergy claims
- Provide quantitative predictions (growth %, concentrations)

---

## Output Files Expected

When using v6 prompt, generate these files:

1. **recommendations_v6.yaml** - Structured ingredient recommendations
2. **gap_analysis_results.json** - GapMind pathway completeness
3. **fba_predictions.json** - Growth rates, flux distributions (if FBA available)
4. **transporter_analysis.json** - Uptake system validation
5. **statistical_synergy.json** - TF-IDF co-occurrence scores
6. **GENERATION_SUMMARY.md** - Human-readable summary

---

## Performance Expectations

| Operation | Time | Frequency |
|-----------|------|-----------|
| GapMind analysis | 2-5s per organism | Once per organism |
| FBA model reconstruction | 10-30 min | Once per organism |
| FBA simulation | 0.1-1s per condition | Per ingredient test |
| TransporterAgent query | 1-2s per substrate | Per ingredient |
| TF-IDF synergy | <1s per pair | Per ingredient pair |

**Total time for 20 ingredients:**
- Category 9 (Gap-filling): ~5-10s
- Category 10 (FBA): ~30 min (first time) + 20s (testing)
- Validation: ~40-60s
- **Total: ~35 minutes first run, ~2 minutes subsequent**

---

## Troubleshooting

**"GapMindAgent not found"**
→ Ensure `src/microgrowagents/agents/gapmind_agent.py` exists
→ Check `uv run python -c "from microgrowagents.agents.gapmind_agent import GapMindAgent"`

**"CarveMe not available" for FBA**
→ Install: `pip install carveme` or use Docker
→ Alternative: Use ModelSEED or gapseq
→ Or skip Category 10 (still use Categories 1-9)

**"Model reconstruction timeout"**
→ Increase timeout in GEMsemblerAgent init
→ Or use pre-built model if available
→ Default timeout: 30 minutes

**"Transporter Km values not in database"**
→ Use literature values or estimates
→ Default Km assumptions: ABC (1 µM), TonB (0.1 µM), MFS (10 µM)

---

## When to Use v5 vs v6

**Use v5 if:**
- Want fast qualitative recommendations (<5 min)
- Focus on novel compound discovery (analogy reasoning)
- No FBA infrastructure available
- Exploratory brainstorming phase

**Use v6 if:**
- Need quantitative growth predictions
- Want systematic auxotrophy detection
- Prioritizing ingredients by predicted impact
- Have FBA tools (CarveMe/ModelSEED) available
- Final recommendation for experimental design

**Hybrid approach:**
1. Use v5 for initial brainstorming (fast, broad)
2. Use v6 for top candidates (quantitative validation)

---

## Example Workflow

```bash
# 1. Test agent availability
uv run python -c "from microgrowagents.agents import *"

# 2. Generate v6 recommendations (use prompt with Claude)
# → Produces: recommendations_v6.yaml, gap_analysis_results.json, etc.

# 3. Review gap-filled ingredients (Category 9)
cat gap_analysis_results.json | jq '.[] | select(.confidence == "gap")'

# 4. Review FBA-optimized ingredients (Category 10)
cat fba_predictions.json | jq '.[] | select(.improvement_pct > 10)'

# 5. Cross-validate with v5 output
diff recommendations_v5.yaml recommendations_v6.yaml

# 6. Create experimental design
# → Use top 15-20 ingredients from v6 (prioritized by FBA + gap analysis)
```

---

## Key Sections in v6 Prompt

**Section 1:** v6 enhancement overview (lines 1-183)
**Section 2-4:** Baseline + constraints (lines 184-496) - UNCHANGED from v5
**Section 4:** Categories 1-10 (lines 497-1329) - Categories 9-10 NEW
**Section 5:** Quantitative methods (lines 1330-2402) - 5.5-5.8 NEW
**Section 6-13:** Output format + validation (lines 2403-2966) - Enhanced
**Appendix F:** Metabolic modeling examples (lines 2967-3567) - NEW
**Appendix A-E:** (lines 3568-3923) - UNCHANGED from v5

---

## Documentation

- **Full prompt:** `.claude/prompts/SUGGEST_ADDITIONAL_INGREDIENTS__ND_DEPLETION__ME_AM1_v6_REASONING.md`
- **Summary:** `.claude/prompts/V6_IMPLEMENTATION_SUMMARY.md`
- **This guide:** `.claude/prompts/V6_QUICK_START.md`

For agent implementations:
- `src/microgrowagents/agents/gapmind_agent.py`
- `src/microgrowagents/agents/gemsembler_agent.py`
- `src/microgrowagents/agents/transporter_agent.py`
- `src/microgrowagents/agents/ingredient_cooccurrence_agent.py`

For tests:
- `tests/test_agents/test_gapmind_agent.py`
- `tests/test_agents/test_gemsembler_agent.py`
- `tests/test_agents/test_transporter_agent.py`
- `tests/test_agents/test_ingredient_cooccurrence_agent.py`

---

**Version:** v6
**Status:** ✅ Ready for use
**Date:** 2026-02-02
**Lines:** 3,923 (+1,833 from v5)
