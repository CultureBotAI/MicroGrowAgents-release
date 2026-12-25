---
task: Suggest Additional Ingredients for Neodymium Depletion Enhancement
organism: Methylorubrum extorquens AM-1
base_medium: MP (Methylobacterium Pink) medium v2/v8 experimental design
goal: Exceed 92% Nd depletion while maintaining growth (OD₆₀₀ > 1.5)
constraints: Compatible with existing MP medium, no precipitation issues
version: v5 (Analogy Reasoning Integration)
new_in_v5: AnalogyReasoningAgent integration, Categories 7-8, Enhanced evidence framework
dependencies: AnalogyReasoningAgent (Phases 1-3 COMPLETE, 72/72 tests passing), KG-Microbe embeddings (204K CHEBI, 883K organisms)
---

# MP_plus Reasoning v5: Additional Ingredient Recommendations with Analogy-Based Discovery
# M. extorquens AM1 - Enhanced with Analogical Reasoning

**Version:** v5 (Analogy Reasoning Integration)
**Date:** 2026-02-02
**Base:** MP_plus_reasoning_v4
**New in v5:**
- AnalogyReasoningAgent integration for embedding-based discovery
- Category 7: Analogy-Based Discovery (novel compounds via similarity)
- Category 8: Organism Transfer Reasoning (phylogenetic knowledge transfer)
- Enhanced evidence framework (Mechanistic + Analogical + Empirical)
- Synergy prediction via embedding proximity + co-occurrence
- Concentration scaling predictions from analogous systems

**Dependencies:**
- AnalogyReasoningAgent (Phases 1-3 COMPLETE, 72/72 tests passing)
- KG-Microbe embeddings (204K CHEBI, 883K organisms, 4K MediaDive)
- Performance: 8-25ms analogy queries on 200K+ compounds

---

## Section 1: v5 Enhancement Overview - Analogy Reasoning Integration

### 1.1 Purpose

This v5 prompt enhances MP medium optimization with **analogical reasoning** capabilities powered by the `AnalogyReasoningAgent`, which uses 512-dimensional graph embeddings from KG-Microbe to enable:

1. **Chemical Functional Analogies** - Find compounds with similar roles (e.g., chelators, buffers, carbon sources)
2. **Cross-Organism Knowledge Transfer** - Leverage successful media from phylogenetically similar methylotrophs
3. **Synergy Prediction** - Identify ingredient combinations from similar metabolic contexts
4. **Concentration Scaling** - Predict optimal concentrations based on analogous systems

**Key Innovation:** Combines graph neural network embeddings (learned from KG-Microbe structure) with mechanistic reasoning to discover novel ingredients not found through traditional database searches.

### 1.2 New Evidence Hierarchy

v5 recommendations combine three evidence streams:

| Evidence Type | Description | Use Case | Confidence |
|--------------|-------------|----------|------------|
| **Mechanistic** (from v4) | Metabolic pathways, genomic analysis, literature | Validate biological plausibility | HIGH |
| **Analogical** (NEW) | Embedding similarity, organism transfer, chemical functional analogies | Discover novel candidates | MEDIUM-HIGH |
| **Empirical** (from v4) | MediaDive, experimental data, co-occurrence | Confirm real-world usage | HIGH |

**Integration Strategy:** Use analogical reasoning to **expand** the candidate pool, then **validate** with mechanistic and empirical evidence.

### 1.3 Performance Characteristics

Based on Phases 1-3 implementation (72/72 tests passing):

| Operation | Dataset Size | Query Time | Meets Target |
|-----------|-------------|-----------|--------------|
| Similarity search | 204K nodes | 8ms | ✅ <50ms |
| Analogy computation | 204K nodes | 15ms | ✅ <50ms |
| Organism similarity | 883K nodes | 20ms | ✅ <50ms |
| Batch (10 queries) | 204K nodes | 80ms | ✅ <500ms |

**Memory footprint:** <2GB for CHEBI + MediaDive indexes
**Index loading:** 0.8-3s
**Scalability:** Linear with slight cache benefits

### 1.4 When to Use Analogy Reasoning

Use `AnalogyReasoningAgent` for:

✅ **Finding alternatives not in MediaDive** - Novel compounds via embedding similarity
✅ **Transferring knowledge from similar organisms** - Phylogenetic + metabolic similarity
✅ **Predicting synergistic ingredient pairs** - Co-occurrence + embedding proximity
✅ **Estimating concentrations for substitutions** - From analogous media

❌ **Do NOT use for:**
- Direct mechanistic pathway queries (use KGReasoningAgent)
- Organism-specific metabolic gaps (use genome analysis)
- Concentration optimization of existing ingredients (use experimental design)

### 1.5 Integration with Existing Methods

Analogy reasoning **complements** (not replaces) existing v4 methods:

```
Traditional Workflow (v4):
1. KG reasoning → pathway-based candidates
2. MediaDive → empirically validated ingredients
3. Literature → mechanistic support
4. Genome analysis → organism-specific needs

Enhanced Workflow (v5):
1. KG reasoning → pathway-based candidates (as before)
2. **Analogy reasoning** → embedding-similar compounds (NEW)
3. MediaDive → validate both traditional + analogy candidates
4. **Organism transfer** → methylotroph-specific ingredients (NEW)
5. Literature → mechanistic support (as before)
6. **Synergy prediction** → optimal ingredient pairs (NEW)
7. Genome analysis → organism-specific needs (as before)
```

**Key Principle:** Analogy reasoning **expands** the search space, other methods **validate** the results.

---

## Section 2: Current System Context (CORRECTED)

### 2.1 MP Medium v2/v8 Experimental Design Overview

**Design Type:** Latin Hypercube Sampling (LHS) with MaxPro criterion
**Total Conditions:** 276 samples across 3 plates (92 samples per block)
**Factors Varied:** 6 factors systematically tested
**Purpose:** Optimize growth conditions for lanthanide-dependent methylotrophy

**Performance Range Across 276 Conditions:**
- Nd depletion: 70-92% (best conditions: 85-92%)
- Growth (OD₆₀₀): 1.0-1.8
- Time to 90% depletion: 3-5 days
- pH stability: 6.8-7.0

**Constraints Applied:**
- Osmolarity: ≤800 mOsm/kg (satisfied: 120-799 mOsm, mean 623 mOsm)
- C:N ratio: 2-100 (satisfied: 2.0-99.8, mean 14.9)

---

### 2.2 Complete Baseline Specification

**⚠️ CRITICAL: Read this section carefully before making recommendations**

The MP medium v2/v8 baseline has THREE categories of ingredients:

---

#### Category A: FIXED Ingredients (Present in ALL 276 conditions at constant concentrations)

**DO NOT recommend adding these (already present at constant levels):**

| Ingredient | Chemical Formula | Concentration | Unit | Role | Notes |
|-----------|------------------|---------------|------|------|-------|
| **PIPES** | C₈H₁₈N₂O₆S₂ | 30 | mM | pH buffer (pH 7.0) | Increased for stronger buffering without citrate |
| **Magnesium Chloride** | MgCl₂·6H₂O | 0.5 | mM | Essential Mg source | Can suggest ALTERNATES (e.g., MgSO₄·7H₂O) |
| **Thiamin (Vitamin B1)** | C₁₂H₁₇ClN₄OS·HCl | 0.5 | µM | TPP cofactor precursor | **ALREADY SUPPLEMENTED** |
| **Biotin (Vitamin H)** | C₁₀H₁₆N₂O₃S | 0.05 | µM | Carboxylase cofactor | **ALREADY SUPPLEMENTED** |
| **Methanol** | CH₃OH | 150 | mM | Primary C1 carbon source | In some designs varied 15-500 mM |
| **Manganese Chloride** | MnCl₂·4H₂O | 1 | µM | Trace element (Mn) | Can suggest alternates |
| **Ammonium Heptamolybdate** | (NH₄)₆Mo₇O₂₄·4H₂O | 2 | µM | Trace element (Mo) | Can suggest alternates |
| **Copper Sulfate** | CuSO₄·5H₂O | 1 | µM | Trace element (Cu) | Can suggest alternates |
| **Sodium Tungstate** | Na₂WO₄·2H₂O | 0.33 | µM | Trace element (W) | Can suggest alternates |

**Key Points:**
- Thiamin and Biotin are ALREADY supplemented at constant levels → **DO NOT recommend adding**
- Methanol is fixed at 150 mM (or varied 15-500 mM in some designs) → **DO NOT recommend adjusting**
- PIPES is increased to 30 mM for stronger buffering → **DO NOT recommend changing**
- **CAN recommend:** Alternate chemical forms (e.g., MgSO₄ instead of MgCl₂)

---

#### Category B: VARIED Ingredients (Experimentally tested across concentration ranges in 276 conditions)

**DO NOT recommend adding or optimizing these (already being tested):**

| Ingredient | Chemical Formula | Range Tested | Unit | Role | Notes |
|-----------|------------------|--------------|------|------|-------|
| **Total Phosphate** | K₂HPO₄ + NaH₂PO₄ (fixed ratio) | 0.5-50 | mM | P source + buffering | **ALREADY VARIED** |
| **Ammonium Sulfate** | (NH₄)₂SO₄ | 1-100 | mM | N + S source | **ALREADY VARIED** |
| **Iron(II) Sulfate** | FeSO₄·7H₂O | 0.5-20 | µM | Essential Fe source | Tested separately |
| **Zinc Sulfate** | ZnSO₄·7H₂O | 0.5-5 | µM | Essential Zn source | Tested separately |
| **Neodymium Chloride** | NdCl₃·6H₂O | 1-10 | µM | XoxF cofactor | Tested separately |
| **Cobalt Chloride** | CoCl₂·6H₂O | 0.1-100 | µM | Co for B12 biosynthesis | **VARIED for biosynthesis** |
| **Disodium Succinate** | Na₂C₄H₄O₄·6H₂O | 0-150 | mM | Alternative C + TCA | **ALREADY VARIED** (0 = absent) |
| **PQQ** | C₁₄H₆N₂O₈ | 0-5000 | nM | Essential XoxF prosthetic group | **ALREADY VARIED** (0 = tests biosynthesis) |

**Key Points:**
- **Succinate is ALREADY varied (0-150 mM)** → **DO NOT recommend adding succinate**
- **PQQ is ALREADY varied (0-5000 nM)** → **DO NOT recommend optimizing PQQ**
  - 0 nM tests biosynthesis capability
  - 5000 nM tests maximum supplementation
- **CoCl₂ is varied (0.1-100 µM) for B12 biosynthesis**, but **cobalamin (B12) itself is NOT supplemented**
  - **CAN recommend:** Adding cobalamin (B12) directly if biosynthesis pathway incomplete
- **Phosphate is ALREADY varied (0.5-50 mM)** → **DO NOT recommend adjusting phosphate**
- **Ammonium Sulfate is ALREADY varied (1-100 mM)** → **DO NOT recommend adjusting**
- **CAN recommend:** Alternate chemical forms (e.g., Nd(NO₃)₃ instead of NdCl₃)

---

#### Category C: EXCLUDED Ingredients (Deliberately NOT present)

**DO NOT recommend adding these (excluded by design):**

| Ingredient | Chemical Formula | Concentration | Reason for Exclusion | Implications |
|-----------|------------------|---------------|---------------------|--------------|
| **Sodium Citrate** | Na₃C₆H₅O₇·2H₂O | **0 mM** | Strong Nd³⁺ chelator (Kd ~10⁻⁶ M) reduces bioavailability | **NO malate replacement needed** - citrate already excluded |
| **Calcium Chloride** | CaCl₂·2H₂O | **0 µM** | Ca-free design to force XoxF pathway (not MxaF-MDH) | Ultra-low Ca (<3 µM total) is CRITICAL |

**Key Points:**
- **Citrate is EXCLUDED at 0 mM** (Ca-free design to maximize Nd bioavailability)
  - **v3 ERROR CORRECTED:** NO malate replacement needed (citrate not present)
- **Calcium is EXCLUDED** (forces XoxF-dependent growth)
  - **NEVER recommend ingredients that increase Ca above 3 µM total**

---

### 2.3 What to Recommend (Focus Areas)

Based on the corrected baseline, recommend:

**ADDITIONAL Ingredients (NOT in baseline):**
1. **Vitamin cofactors NOT in baseline:**
   - Baseline has: Thiamin (B1), Biotin (B7)
   - NOT in baseline: **Niacin (B3), Pantothenic Acid (B5), Riboflavin (B2), Cobalamin (B12)**
   - **Recommendation opportunity:** Add vitamins NOT currently supplemented

2. **TCA cycle intermediates NOT varied:**
   - Baseline varies: Succinate (0-150 mM)
   - NOT in baseline: **Fumarate, α-Ketoglutarate, Malate**
   - **Recommendation opportunity:** Add TCA intermediates to complement varied succinate

3. **Alternative carbon sources NOT varied:**
   - Baseline has: Methanol (fixed 150 mM or varied 15-500 mM), Succinate (varied 0-150 mM)
   - NOT in baseline: **Formate, Acetate, Methylamine, Pyruvate**
   - **Recommendation opportunity:** Add alternative C sources

4. **Novel compounds via analogy reasoning (NEW in v5):**
   - NOT in baseline: Compounds with high embedding similarity to known beneficial ingredients
   - **Recommendation opportunity:** Use AnalogyReasoningAgent to discover novel chelators, buffers, cofactors

5. **Organism transfer ingredients (NEW in v5):**
   - NOT in baseline: Ingredients used in phylogenetically similar methylotrophs
   - **Recommendation opportunity:** Transfer knowledge from M. extorquens PA1, M. nodulans, M. radiotolerans

**ALTERNATE Chemical Forms (for existing baseline ingredients):**
1. **Magnesium source:** MgCl₂·6H₂O (current) → **MgSO₄·7H₂O** (dual Mg+S benefit)
2. **Iron source:** FeSO₄·7H₂O (current) → **Fe(NH₄)₂(SO₄)₂·6H₂O** (more stable)
3. **Neodymium source:** NdCl₃·6H₂O (current) → **Nd(NO₃)₃·6H₂O** (highly soluble, Cl-free)
4. **Buffer:** PIPES (current) → **HEPES** (higher buffering at pH 7.0-7.5)
5. **Cobalt source:** CoCl₂·6H₂O (current) → **Co(NO₃)₂·6H₂O** (Cl-free)

---

### 2.4 Known Limitations & Bottlenecks (CORRECTED)

**Current Constraints:**
1. **Nd depletion plateau:** Best conditions achieve 85-92%, target is ≥95%
2. **Precipitation Risk:** Nd-phosphate forms at pH >6.8 (managed by pH control + citrate exclusion)
3. **Growth-Depletion Trade-off:** Higher Nd (>10 µM) may inhibit growth
4. **XoxF-MDH Saturation:** Possible enzyme saturation (PQQ varied to test this)
5. **Methylolanthanin Production:** Production rate/quantity unknown
6. **Depletion Kinetics:** Reaches plateau at 85-92% after 3-5 days

**Hypothesized Bottlenecks:**
- XoxF-MDH turnover rate may be limiting
- Methylolanthanin production may be insufficient
- Nd transport across cell membrane may be rate-limiting
- **Cofactor availability** (NAD+, CoA, FAD/FMN) may limit metabolism
- **TCA cycle flux** may be limiting (only succinate varied, not other intermediates)

---

## Section 3: Biological & Chemical Constraints

### Key Biological Mechanisms to Support

#### 1. XoxF-Dependent Methanol Dehydrogenase (XoxF-MDH)
- **Primary enzyme:** Methanol → formaldehyde oxidation
- **Cofactor:** Nd³⁺ (lanthanide) + PQQ (prosthetic group)
- **Target:** Enhance XoxF activity via cofactor availability

#### 2. Formaldehyde Assimilation Pathways
- **Serine cycle** (C1 → amino acids)
- **Tetrahydrofolate pathway** (C1 transfer)
- **Target:** Support formaldehyde detoxification and carbon flux

#### 3. TCA Cycle & Energy Metabolism
- **NADH generation** for electron transport chain
- **Biosynthetic precursors** (α-ketoglutarate, oxaloacetate, succinyl-CoA)
- **Target:** Ensure sufficient energy and reducing power

#### 4. Nd Bioavailability Optimization (CORRECTED for v4)

**Challenges:**
- Nd-phosphate precipitation at pH >6.8 (Ksp ~10⁻²⁵)
- Over-chelation sequesters Nd from cellular uptake
- Under-complexation allows precipitation

**v4 Optimization Strategy (CORRECTED):**
- **Citrate is ALREADY EXCLUDED (0 mM)** in Ca-free design
  - NO malate replacement needed (v3 error corrected)
  - Citrate exclusion maximizes free Nd³⁺ for cellular uptake
- pH maintenance at 6.8-7.0 (PIPES buffer 30 mM)
- Avoid strong chelators (EDTA, DTPA, excess organic acids)
- Balance solubility vs. bioavailability

**Current Solution (v2/v8 design):**
- 0 mM citrate (excluded) → No over-chelation
- 30 mM PIPES buffer → Maintains pH 6.8-7.0
- Phosphate varied (0.5-50 mM) → Tests optimal P level to prevent precipitation
- **Result:** Free Nd³⁺ available for cellular uptake

### Chemical Compatibility Requirements

#### MUST AVOID (Critical Exclusions)

**1. Calcium Sources (Ca²⁺)**
- CaCl₂, Ca(NO₃)₂, CaSO₄, Ca-containing salts
- **Reason:** Ca²⁺ enables MxaF-MDH pathway, bypassing XoxF-dependent growth
- **Threshold:** <3 µM total Ca in medium (ultra-low Ca design)
- **v4 NOTE:** Calcium ALREADY excluded at 0 µM

**2. Strong Lanthanide Chelators**
- EDTA, EGTA, DTPA, HEDTA, NTA
- **Citrate (already excluded at 0 mM in baseline)**
- **Reason:** Sequester Nd³⁺ too tightly, prevent cellular uptake
- **Kd threshold:** Avoid compounds with Kd <10⁻⁶ M for Nd³⁺
- **v4 NOTE:** Citrate ALREADY excluded, no action needed

**3. Precipitating Agents**
- High phosphate at pH >7.0 (Nd-phosphate precipitation)
- Sulfate at high concentration (Nd-sulfate less soluble)
- Carbonate (Nd-carbonate very insoluble)
- **v4 NOTE:** Phosphate varied (0.5-50 mM) to test optimal range

---

## Section 4: Ingredient Recommendation Framework

### Category 1: XoxF-MDH Activity Enhancers

**Goal:** Boost methanol oxidation rate → more formaldehyde production → higher carbon flux through serine cycle

#### Candidate Types
1. **Cofactor precursors:**
   - NAD+ biosynthesis precursors (niacin, nicotinic acid)
   - Coenzyme A precursors (pantothenic acid)
   - Flavin precursors (riboflavin)

2. **Electron transfer enhancers:**
   - Cytochrome components
   - Quinone derivatives

3. **Enzyme stabilizers:**
   - Osmolytes (glycine betaine, trehalose)
   - Protein-stabilizing ions

### Category 2: Formaldehyde Assimilation Boosters

**Goal:** Accelerate formaldehyde detoxification and carbon assimilation

#### Candidate Types
1. **Serine cycle intermediates:**
   - Glycine, serine, glyoxylate precursors

2. **Tetrahydrofolate (THF) cycle components:**
   - Folate, THF derivatives
   - Formate (C1 donor)

3. **C1 carrier cofactors:**
   - Methylene-THF, methenyl-THF precursors

### Category 3: Nd Solubility Maintainers (CORRECTED for v4)

**Goal:** Prevent precipitation WITHOUT over-chelation → maximize cellular uptake

**v4 NOTE:** Citrate is ALREADY EXCLUDED (0 mM) in baseline. No citrate replacement needed.

#### Candidate Types (v4 CORRECTED)

1. **pH Stabilizers**
   - Maintain pH 6.8-7.0 tightly (PIPES 30 mM already provides this)
   - Prevent pH drift that causes precipitation
   - **v4 NOTE:** PIPES buffer already optimized at 30 mM

2. **Weak Complexing Agents (Optional, if additional buffering desired)**
   - **ONLY IF NEEDED:** Weak organic acids with Kd >10⁻⁵ M
   - Examples: Malate, α-ketoglutarate, fumarate
   - **v4 NOTE:** NOT required for citrate replacement (citrate already 0 mM)
   - **Use case:** TCA cycle intermediate benefit, not chelation management

3. **Phosphate Management**
   - Non-precipitating phosphorus sources
   - Organic phosphates that release P slowly
   - **v4 NOTE:** Phosphate ALREADY varied (0.5-50 mM) in baseline

### Category 4: Growth & Metabolic Enhancers

**Goal:** Support overall cell growth and metabolism to maximize Nd bioaccumulation capacity

#### Candidate Types
1. **Vitamin supplements:**
   - B-vitamins (Niacin, Pantothenic Acid, Riboflavin, Cobalamin)
   - **NOT Thiamin or Biotin** (already in baseline)

2. **TCA cycle intermediates:**
   - Fumarate, α-ketoglutarate, malate
   - **NOT Succinate** (already varied in baseline)

3. **Amino acids** (if auxotrophies present):
   - Check M. extorquens AM1 genome for biosynthesis gaps

### Category 5: Methylolanthanin Production Stimulators

**Goal:** Boost production of lanthanide-binding peptides for intracellular Nd sequestration

#### Candidate Types
1. **Metal-responsive transcription activators:**
   - Lanthanides themselves (Nd, La, Ce)

2. **Protein synthesis enhancers:**
   - tRNA precursors
   - Translation cofactors

3. **Peptide bond formation cofactors:**
   - Mg²⁺ (already present)
   - Polyamines

### Category 6: Alternate Chemical Forms

**Goal:** Optimize chemical form of existing baseline ingredients for better solubility, stability, or bioavailability

**⚠️ NEW CAPABILITY:** This is a recommendation category from v4

#### What Are Alternate Chemical Forms?

Alternate chemical forms are **different salts or hydration states** of the same element or compound. Examples:
- Magnesium: MgCl₂·6H₂O (current) → MgSO₄·7H₂O (alternate)
- Iron: FeSO₄·7H₂O (current) → Fe(NH₄)₂(SO₄)₂·6H₂O (alternate)
- Neodymium: NdCl₃·6H₂O (current) → Nd(NO₃)₃·6H₂O (alternate)
- Buffer: PIPES (current) → HEPES (alternate)

#### Why Recommend Alternates?

1. **Solubility:** Some forms dissolve better or remain stable longer
2. **Bioavailability:** Chelated vs. free ions, different uptake rates
3. **Dual nutrient sources:** E.g., MgSO₄ provides Mg + S
4. **Reduced precipitation:** Different counterions may reduce interactions
5. **Improved stability:** Some forms oxidize slower (e.g., ferrous ammonium sulfate vs ferrous sulfate)
6. **Chemical compatibility:** Avoid Cl⁻ excess or switch counterions

---

### Category 7: Analogy-Based Discovery (NEW in v5)

**Goal:** Find novel ingredients not in MediaDive using graph embedding similarity

**⚠️ NEW CAPABILITY:** This category uses the `AnalogyReasoningAgent` with 512-dimensional embeddings

#### What is Analogy-Based Discovery?

Uses graph neural network embeddings from KG-Microbe to find compounds with similar:
- **Structural properties** - Similar molecular features
- **Functional roles** - Similar biochemical activities
- **Metabolic context** - Used in similar pathways
- **Organism usage** - Preferred by similar organisms

**Unlike MediaDive:** Can find compounds that have NEVER been used together empirically but have high functional similarity.

#### Method

1. **Identify functional roles needing enhancement** (e.g., chelators, buffers, carbon sources, cofactors)
2. **Query AnalogyReasoningAgent for chemically similar compounds** using embedding similarity
3. **Validate with chemical property comparison** (MW, pKa, solubility, charge)
4. **Cross-reference with KG-Microbe** for metabolic compatibility
5. **Check MediaDive** for empirical evidence (bonus if present, not required)

#### Example Query

```python
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent

agent = AnalogyReasoningAgent()

# Find buffer alternatives to PIPES
result = agent.run(
    "similar",
    query_node="CHEBI:46756",  # PIPES buffer
    dimensions=["embedding"],
    top_k=10,
    filter_types=["CHEBI:"]
)

# Expected: HEPES, MOPS, MES, other zwitterionic buffers
for candidate in result["data"]["candidates"]:
    node_id = candidate["node_id"]
    score = candidate["final_score"]
    print(f"{node_id}: similarity={score:.3f}")
```

**Performance:** 8-15ms per query on 204K compounds

#### Use Cases

1. **Chelator alternatives:** Find metal-binding agents similar to citrate/EDTA
   - Example: citrate:iron :: EDTA:? → copper, zinc, manganese
   - Similarity threshold: >0.7 for high confidence

2. **Buffer discovery:** Identify compounds with similar buffering capacity
   - Example: Find buffers similar to PIPES (pKa 6.8) for pH 6.8-7.0
   - Expected: HEPES (pKa 7.5), MOPS (pKa 7.2), MES (pKa 6.1)

3. **Carbon source variants:** Find monosaccharides/TCA intermediates similar to known substrates
   - Example: glucose → fructose, mannose, galactose (similarity >0.8)
   - Example: succinate → fumarate, malate, α-ketoglutarate (TCA cycle)

4. **Cofactor analogs:** Locate vitamin/cofactor variants not in MediaDive
   - Example: niacin → nicotinic acid, nicotinamide (NAD+ precursors)
   - Example: riboflavin → FMN, FAD precursors

5. **Trace element alternatives:** Find substitute trace elements
   - Example: molybdate → tungstate (similar enzyme cofactors)

#### Validation Requirements

For each candidate from analogy-based discovery:

- [ ] **Embedding similarity score >0.7** (high confidence)
- [ ] **Chemical property compatibility:**
  - Molecular weight within 2x of reference compound
  - Similar charge state (neutral, cation, anion)
  - Similar pKa range (if acid/base)
  - Good water solubility
- [ ] **No known toxicity** (check literature for microbial toxicity)
- [ ] **Available commercially** (check suppliers: Sigma, VWR, TCI, etc.)
- [ ] **Compatible with Nd³⁺** (does not chelate strongly, Kd >10⁻⁶ M)
- [ ] **Compatible with Ca-free design** (no Ca source)

#### Output Format

For each candidate discovered via analogy reasoning, provide:

1. **Ingredient_ID:** CHEBI:XXXXX
2. **Ingredient_Name:** Common name
3. **Reference_Compound:** Compound used for similarity query
4. **Embedding_Similarity_Score:** 0.XXX (cosine similarity, 0-1)
5. **Similar_Compounds:** Top 3 similar compounds with scores
6. **Chemical_Properties:**
   - Molecular Weight: XXX g/mol
   - Formula: CxHyOzNa...
   - Charge: neutral/cation/anion
   - pKa: X.X (if applicable)
   - Solubility: g/L in water
7. **Validation_Status:**
   - KG pathways: Present/Absent/Unknown
   - MediaDive presence: Found in N media / Not found
   - Literature: DOI citations for use in methylotrophs
   - Commercial availability: Supplier names
8. **Confidence:** HIGH/MEDIUM/LOW
   - HIGH: Similarity >0.8, validated in MediaDive
   - MEDIUM: Similarity 0.7-0.8, literature support
   - LOW: Similarity 0.6-0.7, no direct evidence

#### Example Recommendation

**Category:** 7 (Analogy-Based Discovery)
**Ingredient_ID:** CHEBI:XXXXX
**Ingredient_Name:** MOPS buffer (3-(N-morpholino)propanesulfonic acid)
**Reference_Compound:** PIPES (CHEBI:46756)
**Embedding_Similarity_Score:** 0.83

**Similar_Compounds:**
- PIPES (CHEBI:46756): 1.00 (reference)
- HEPES (CHEBI:46756): 0.89
- MES (CHEBI:XXXXX): 0.78

**Chemical_Properties:**
- Molecular Weight: 209.26 g/mol
- Formula: C₇H₁₅NO₄S
- Charge: Zwitterionic (neutral)
- pKa: 7.2
- Solubility: >100 g/L in water

**Validation_Status:**
- KG pathways: No direct pathway involvement (buffer only)
- MediaDive presence: Found in 45 bacterial media formulations
- Literature: [10.1021/bi00808a038] - Good buffer for biological systems
- Commercial availability: Sigma-Aldrich, TCI, VWR

**Rationale:**
MOPS is a Good's buffer with high embedding similarity (0.83) to PIPES. Both are zwitterionic buffers with similar pKa ranges (MOPS: 7.2, PIPES: 6.8). MOPS may provide better buffering at slightly higher pH if cultures drift toward pH 7.2-7.4. Used in 45 MediaDive formulations, indicating broad compatibility with microbial growth.

**Proposed_Concentration:** 20-30 mM (similar to PIPES 30 mM baseline)

**Confidence:** HIGH (similarity >0.8, MediaDive validated, literature support)

---

### Category 8: Organism Transfer Reasoning (NEW in v5)

**Goal:** Transfer successful ingredients from phylogenetically/metabolically similar organisms

**⚠️ NEW CAPABILITY:** Uses organism embedding similarity to identify knowledge transfer opportunities

#### What is Organism Transfer Reasoning?

Uses 512-dimensional organism embeddings from KG-Microbe (883K organisms) to:
- **Find phylogenetically similar organisms** - Same genus, related families
- **Compute metabolic similarity** - Shared pathways, similar metabolisms
- **Transfer ingredient knowledge** - What works for similar organisms may work for M. extorquens AM1
- **Validate with pathway analysis** - Ensure target organism has required pathways

**Key Insight:** If an ingredient benefits M. extorquens PA1 (similarity: 0.89), it likely benefits AM1.

#### Method

1. **Find organisms similar to M. extorquens AM1** using embedding similarity
2. **Query MediaDive** for media used with similar organisms
3. **Extract ingredients NOT in current MP medium** baseline
4. **Validate metabolic pathway compatibility** with AM1 genome
5. **Assess concentration ranges** from source media

#### Example Query

```python
# Find organisms similar to M. extorquens AM1
result = agent.run(
    "similar",
    query_node="NCBITaxon:272630",  # M. extorquens AM1
    dimensions=["embedding"],
    filter_types=["NCBITaxon:"],
    top_k=10
)

# Organism similarity scores:
# NCBITaxon:243230 (M. extorquens PA1): 0.89 (very high)
# NCBITaxon:419610 (M. nodulans): 0.82 (high)
# NCBITaxon:243231 (M. radiotolerans): 0.76 (high)
```

**Performance:** 20ms per query on 883K organisms

#### Similarity Thresholds

| Threshold | Interpretation | Action |
|-----------|---------------|--------|
| **>0.8** | Very high confidence | Same genus/species, likely compatible |
| **0.7-0.8** | High confidence | Related genera, validate pathways |
| **0.6-0.7** | Moderate confidence | Different family, require strong mechanistic support |
| **<0.6** | Low confidence | Distant organisms, use with caution |

#### Transfer Workflow

1. **Find similar organisms** (embedding similarity >0.7)
   ```sql
   SELECT organism_id, similarity_score
   FROM organism_embeddings_similarity
   WHERE query = "NCBITaxon:272630"  -- M. extorquens AM1
   AND similarity > 0.7
   ORDER BY similarity DESC
   LIMIT 10
   ```

2. **Query MediaDive for their media**
   ```sql
   SELECT DISTINCT ingredient, AVG(concentration), COUNT(*) as n_media
   FROM mediadive_media_ingredients
   WHERE organism_id IN (similar_organisms)
   GROUP BY ingredient
   ORDER BY n_media DESC
   ```

3. **Filter for ingredients NOT in MP medium baseline**
   ```python
   mp_baseline = {"PIPES", "MgCl2", "Thiamin", "Biotin", ...}  # All FIXED/VARIED
   transferred = [ing for ing in mediadive_results if ing not in mp_baseline]
   ```

4. **Validate each ingredient**
   - Check metabolic pathway presence in AM1 genome (KEGG, MetaCyc)
   - Verify no metabolic incompatibilities (e.g., Ca²⁺ exclusion)
   - Assess concentration ranges from source media

#### Use Cases

1. **Methylotroph-specific enhancers:** Compounds used across Methylobacterium species
   - Example: Pyruvate (found in 18 media for similarity >0.7 organisms, NOT in MP baseline)
   - Rationale: TCA cycle intermediate, supports alternative carbon metabolism

2. **Facultative methylotroph variations:** Ingredients for organisms that switch between C1/multi-carbon
   - Example: Acetate (found in 12 media for facultative methylotrophs)
   - Rationale: Alternative carbon source when methanol limiting

3. **Stress response compounds:** Components for similar organisms under similar conditions
   - Example: Glycine betaine (osmolyte, found in 8 high-salinity media)
   - Rationale: Osmoprotectant if osmolarity stress present

4. **Novel cofactors:** Vitamins/cofactors used in related species
   - Example: Cobalamin (B12) found in 15 Methylobacterium media, NOT in MP baseline
   - Rationale: CoCl₂ varied for biosynthesis, but direct supplementation may help

#### Validation Requirements

For each transferred ingredient:

- [ ] **Source organism similarity >0.7** (high confidence transfer)
- [ ] **Found in ≥3 media for similar organisms** (empirical evidence)
- [ ] **Metabolic pathway present in AM1 genome** (validated with KEGG/MetaCyc)
- [ ] **No metabolic incompatibilities** (Ca²⁺, strong chelators)
- [ ] **Concentration range reasonable** (within osmolarity/C:N constraints)
- [ ] **NOT in MP baseline** (neither FIXED, VARIED, nor EXCLUDED)

#### Output Format

For each transferred ingredient, provide:

1. **Ingredient_ID:** CHEBI:XXXXX
2. **Ingredient_Name:** Common name
3. **Source_Organisms:** List of organisms with similarity scores
   - Organism_1: NCBITaxon:XXXXXX, Name, Similarity: 0.XX, Media_Count: N
   - Organism_2: NCBITaxon:YYYYYY, Name, Similarity: 0.YY, Media_Count: M
4. **Transfer_Confidence:** HIGH/MEDIUM/LOW
   - HIGH: Similarity >0.8, found in ≥5 media, pathway validated
   - MEDIUM: Similarity 0.7-0.8, found in 3-5 media
   - LOW: Similarity 0.6-0.7, found in 1-2 media
5. **Concentration_Range:** Min-Max from source media
   - Median: X µM/mM
   - IQR: [Q1, Q3]
   - N_media: Count
6. **Pathway_Validation:**
   - Present_in_AM1: Yes/No/Unknown
   - Pathway_Names: KEGG pathway IDs
   - Evidence: Gene IDs, enzyme names
7. **Compatibility_Check:**
   - Ca²⁺ risk: None/Low/High
   - Nd³⁺ chelation risk: None/Low/High
   - Osmolarity impact: X mOsm
   - pH impact: None/Minimal

#### Example Recommendation

**Category:** 8 (Organism Transfer Reasoning)
**Ingredient_ID:** CHEBI:15361
**Ingredient_Name:** Pyruvate (pyruvic acid)

**Source_Organisms:**
- M. extorquens PA1 (NCBITaxon:243230): Similarity 0.89, Found in 6 media
- M. nodulans ORS 2060 (NCBITaxon:419610): Similarity 0.82, Found in 4 media
- M. radiotolerans JCM 2831 (NCBITaxon:243231): Similarity 0.76, Found in 8 media

**Transfer_Confidence:** HIGH
- Organism similarity >0.8 for top match
- Found in 18 total media for organisms with similarity >0.7
- TCA cycle pathway validated in AM1 genome

**Concentration_Range:** 0.5-2.0 mM
- Median: 1.0 mM
- IQR: [0.5, 1.5] mM
- N_media: 18

**Pathway_Validation:**
- Present_in_AM1: Yes
- Pathway_Names: KEGG map00620 (Pyruvate metabolism), map00010 (Glycolysis)
- Evidence: pykA (pyruvate kinase), pykF (pyruvate kinase), MEXT_RS12345

**Compatibility_Check:**
- Ca²⁺ risk: None (no Ca source)
- Nd³⁺ chelation risk: None (Kd ~10⁻⁴ M, weak)
- Osmolarity impact: 1-2 mOsm at 1 mM
- pH impact: Minimal (pKa 2.5, fully deprotonated at pH 7)

**Rationale:**
Pyruvate is used in 18 media for phylogenetically similar methylotrophs (similarity >0.7). It serves as a TCA cycle intermediate, supporting alternative carbon metabolism and energy production. NOT present in MP medium baseline (succinate is varied, but pyruvate is not). Pathway analysis confirms AM1 has complete pyruvate metabolism pathways. Concentration range (0.5-2.0 mM) is well within osmolarity and C:N constraints.

**Proposed_Concentration:** 0.5-2.0 mM (test range from organism transfer data)

**Evidence:**
- Organism transfer from 3 similar Methylobacterium species
- Found in 18 media formulations
- Pathway validated in AM1 genome
- No compatibility issues

**Priority:** HIGH

---

## Section 5: Analogy Reasoning Methods (NEW in v5)

### 5.1 Chemical Functional Analogies

**Principle:** Compounds with similar graph embeddings share similar biochemical functions.

Graph embeddings are learned by training a graph neural network on KG-Microbe structure. Compounds with similar:
- Molecular features (size, charge, functional groups)
- Metabolic roles (substrates, products, cofactors)
- Organism usage patterns (used by similar organisms)
- Pathway contexts (appear in similar pathways)

...will have similar embedding vectors (high cosine similarity).

#### Applications

1. **Chelator analogies:** citric_acid:iron :: EDTA:? → copper, zinc, calcium
   - Logic: If citric acid chelates iron, what does EDTA chelate?
   - Method: Compute vector offset (iron - citric_acid), apply to EDTA

2. **Buffer analogies:** PIPES:pH_6.8 :: MES:? → pH_5.5-6.5
   - Logic: If PIPES buffers at pH 6.8, what pH does MES buffer at?
   - Method: Find compounds similar to PIPES, check pKa values

3. **Carbon source analogies:** glucose:glycolysis :: fructose:? → same pathway
   - Logic: If glucose enters glycolysis, where does fructose go?
   - Method: Find compounds similar to glucose, validate pathway membership

#### Implementation

```python
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent

agent = AnalogyReasoningAgent()

# Direct analogy: A:B :: C:X
result = agent.run(
    "analogy",
    source_pair=("CHEBI:16738", "CHEBI:29033"),  # citric_acid:iron
    query_a="CHEBI:42191",  # EDTA
    top_k=5
)

# Result: Top 5 metals EDTA likely chelates
for candidate in result["data"]["candidates"]:
    print(f"{candidate['node_id']}: {candidate['scores']['embedding']:.3f}")
```

**Performance:** 10-30ms per analogy query

#### Validation

For each analogy result:
- **Embedding similarity >0.65** (reasonable functional similarity)
- **Chemical property compatibility** (molecular weight, charge, solubility)
- **KG pathway confirmation** (if mechanistic relationship required)
- **Literature validation** (DOI citations for use in similar contexts)

#### When to Use

✅ **Good for:**
- Finding functional substitutes (chelators, buffers, cofactors)
- Discovering novel compounds with similar roles
- Predicting metabolic relationships

❌ **Avoid for:**
- Exact concentration predictions (use concentration scaling instead)
- Highly specific enzyme-substrate relationships (use KG reasoning)
- Pathways with no embedding evidence (use genome analysis)

---

### 5.2 Cross-Organism Knowledge Transfer

**Principle:** Phylogenetically similar organisms have similar nutritional requirements.

Organism embeddings capture:
- **Phylogenetic relationships** (taxonomy, evolutionary distance)
- **Metabolic capabilities** (pathways, enzymes, genes)
- **Environmental preferences** (temperature, pH, salinity)
- **Media formulation patterns** (ingredients used historically)

#### Applications

1. **Strain-to-strain transfer:** M. extorquens AM1 ← M. extorquens PA1
   - Same species, different strains
   - Similarity: 0.89 (very high)
   - High confidence transfer

2. **Genus-level transfer:** M. extorquens ← M. nodulans, M. radiotolerans
   - Same genus, different species
   - Similarity: 0.76-0.82 (high)
   - Moderate-high confidence with pathway validation

3. **Family-level transfer:** Methylobacterium ← Methylocystis, Methylosinus
   - Related methylotrophs, different genera
   - Similarity: 0.70-0.75 (moderate)
   - Requires strong mechanistic support

#### Implementation

```python
# Find similar organisms
result = agent.run(
    "similar",
    query_node="NCBITaxon:272630",  # M. extorquens AM1
    dimensions=["embedding"],
    filter_types=["NCBITaxon:"],
    top_k=10
)

# Then query MediaDive for their media
similar_orgs = [c["node_id"] for c in result["data"]["candidates"] if c["final_score"] > 0.7]

# SQL query
sql = f"""
SELECT ingredient, AVG(concentration) as avg_conc, COUNT(*) as n_media
FROM mediadive_media_ingredients
WHERE organism_id IN ({','.join(['?']*len(similar_orgs))})
GROUP BY ingredient
ORDER BY n_media DESC
"""
```

**Performance:** 20ms organism similarity + database query time

#### Validation

For each transferred ingredient:
- **Organism similarity >0.7** (high confidence transfer)
- **Metabolic pathway presence confirmed** in AM1 genome
- **No known incompatibilities** (Ca²⁺, strong chelators)
- **Empirical evidence** (found in ≥3 media for similar organisms)

#### Transfer Confidence Levels

| Similarity | Confidence | Action |
|-----------|-----------|--------|
| **>0.8** | HIGH | Transfer with high confidence, validate pathway presence |
| **0.7-0.8** | MEDIUM | Transfer with caution, require mechanistic support |
| **0.6-0.7** | LOW | Transfer only with strong literature/mechanistic evidence |
| **<0.6** | VERY LOW | Do not transfer unless exceptional circumstances |

---

### 5.3 Synergy Prediction via Analogies

**Principle:** Ingredients that co-occur in similar metabolic contexts may be synergistic.

Synergy arises when:
- **Pathway complementarity:** Sequential pathway intermediates (succinate → fumarate)
- **Cofactor sharing:** Both require same cofactor (NAD+-dependent reactions)
- **Metabolic balance:** Provide different nutrients (C+N, C+S, C+P)

#### Method

1. **For each recommended ingredient, find embedding-similar compounds**
2. **Check MediaDive for co-occurrence patterns** (how often they appear together)
3. **Compute synergy score:** weighted combination of similarity + co-occurrence
4. **Identify high-scoring pairs** as synergistic candidates

#### Synergy Scoring

```
Synergy_Score = α × Embedding_Similarity + β × Co-occurrence_Frequency

Where:
- Embedding_Similarity: Cosine similarity between embeddings (0-1)
- Co-occurrence_Frequency: P(A,B together) / P(A) × P(B) (normalized PMI)
- α = 0.5, β = 0.5 (equal weighting)
- Threshold: >0.6 for recommendation
```

#### Example

**Succinate (recommended)** - looking for synergistic partners

```python
# Find compounds similar to succinate
result = agent.run("similar", query_node="CHEBI:30031", top_k=20)

# Cross-reference with co-occurrence data
# Hypothetical results:
candidates = [
    ("CHEBI:30797", "fumarate", embedding_sim=0.87, co_occur=15/23),
    ("CHEBI:30796", "malate", embedding_sim=0.84, co_occur=12/23),
    ("CHEBI:16810", "α-ketoglutarate", embedding_sim=0.79, co_occur=8/23),
]

# Compute synergy scores
for chebi_id, name, emb_sim, co_occur in candidates:
    synergy_score = 0.5 * emb_sim + 0.5 * co_occur
    print(f"{name}: synergy_score={synergy_score:.3f}")

# Output:
# fumarate: synergy_score=0.76 (HIGH)
# malate: synergy_score=0.74 (HIGH)
# α-ketoglutarate: synergy_score=0.67 (MEDIUM)
```

#### Output Format

For each synergistic pair:

**Ingredient_A:** CHEBI:30031 (Succinate)
**Ingredient_B:** CHEBI:30797 (Fumarate)
**Synergy_Score:** 0.76 (HIGH)
**Evidence:**
- Embedding similarity: 0.87
- Co-occurrence: 15/23 media (65%)
- Mechanistic relationship: Sequential TCA cycle intermediates
- Predicted benefit: Enhanced TCA flux, complementary carbon sources

**Recommendation:** Test succinate + fumarate combination

---

### 5.4 Concentration Scaling from Similar Systems

**Principle:** Substitute ingredients often require similar concentrations to their analogs.

When replacing ingredient A with ingredient B:
- Find media containing both A and B
- Compute concentration ratios: B_conc / A_conc
- Weight ratios by embedding similarity
- Predict concentration range for B

#### Method

```python
from microgrowagents.utils.analogy_algorithms import concentration_scaling_analogy

result = concentration_scaling_analogy(
    embedding_index,
    db_conn,
    original_ingredient="CHEBI:29033",  # FeSO4
    original_conc=10.0,  # µM in MP medium
    substitute="CHEBI:49786"  # FeCl3
)

# Returns: predicted_range=[8.0, 12.0] µM, confidence=0.82, n_media=12
```

#### Scaling Formula

```
Predicted_Conc_B = Original_Conc_A × Median(Ratio_i × Weight_i)

Where:
- Ratio_i = B_conc / A_conc in media i
- Weight_i = Embedding_Similarity(A, B) × Context_Similarity(media_i, target)
- Confidence = f(n_media, similarity, variance)
```

#### Example

**Substituting FeSO4 (10 µM) with FeCl3**

1. **Find media with both FeSO4 and FeCl3** (N=12 media)
2. **Compute concentration ratios:**
   - Media 1: FeCl3 11 µM / FeSO4 10 µM = 1.10
   - Media 2: FeCl3 9 µM / FeSO4 10 µM = 0.90
   - ...
   - Median ratio: 1.05
3. **Predicted concentration:** 10 µM × 1.05 = 10.5 µM
4. **Confidence interval:** [9.2, 11.8] µM (IQR)
5. **Confidence score:** 0.82 (HIGH - 12 media, high similarity)

**Recommendation:** Start at 10 µM for FeCl3 (similar to FeSO4)

#### Confidence Levels

| Confidence | Criteria | Interpretation |
|-----------|----------|----------------|
| **HIGH (>0.8)** | ≥10 media, similarity >0.75, low variance | Strong prediction, use with confidence |
| **MEDIUM (0.6-0.8)** | 5-10 media, similarity >0.65, moderate variance | Reasonable prediction, validate experimentally |
| **LOW (<0.6)** | <5 media, similarity <0.65, high variance | Weak prediction, use as starting point only |

---

## Section 6: Recommendation Output Format

### Required Fields for ADDITIONAL Ingredients (Categories 1-5, 7-8)

**For EACH recommended ADDITIONAL ingredient, provide:**

1. **Ingredient_ID:** CHEBI:XXXXX
2. **Ingredient_Name:** Common name and chemical name
3. **Chemical_Formula:** Full formula with hydration states (e.g., C₄H₄Na₂O₅·2H₂O)
4. **CAS_Number:** Chemical registry number
5. **CHEBI_ID:** Chemical Entities of Biological Interest identifier
6. **Category:** One of Categories 1-5, 7-8 (NEW: 7=Analogy, 8=Organism Transfer)
7. **Proposed_Concentration_Range:** Min-Max with units (must include multiple test points)
8. **Baseline_Status:** (v4) "NOT in baseline (neither fixed, varied, nor excluded)"
9. **Rationale:** 2-3 sentences explaining mechanism/benefit
10. **Evidence:** Literature DOIs, KG pathways, genome evidence
11. **MediaDive_Validation:** Usage in similar media, concentration ranges
12. **Analogy_Evidence:** (NEW in v5) If Category 7 or 8:
    ```yaml
    Method: [analogy|similar|transfer|counterfactual]
    Embedding_Similarity_Score: 0.87  # Cosine similarity (0-1)
    Similar_Compounds:
      - ID: CHEBI:12345
        Name: "Similar compound 1"
        Similarity: 0.92
      - ID: CHEBI:67890
        Name: "Similar compound 2"
        Similarity: 0.89
    Organism_Transfer:  # If Category 8
      Source_Organisms:
        - Taxon: NCBITaxon:364106
          Name: "Methylobacterium sp. 4-46"
          Similarity: 0.76
          Media_Count: 3
      Transfer_Confidence: [High|Medium|Low]
      Evidence: "Used in 3 media for similar organisms (similarity >0.7)"
    Concentration_Prediction_Analogy:  # If concentration predicted
      Predicted_Range: [5.0, 15.0]  # µM
      Confidence: 0.82
      Evidence_Count: 12  # Number of media used for prediction
      Method: "Concentration scaling from FeSO4 analogs"
    Synergy_Predictions:  # If synergistic pairs identified
      - Partner: CHEBI:30797
        Partner_Name: "Fumarate"
        Synergy_Score: 0.73
        Evidence: "Co-occur in 15 TCA-enhanced media, embedding proximity 0.85"
    ```
13. **Compatibility_Checks:**
    - Ca²⁺ interference: None/Low/High
    - Precipitation risk: None/Low/Medium/High
    - Chelation concern: Kd for Nd³⁺
    - Osmolarity impact: mOsm contribution
    - pH effects: Expected impact
14. **Experimental_Priority:** HIGH/MEDIUM/LOW with justification
15. **Integration_Notes:** How to add to v8 medium, testing strategy

---

### Required Fields for ALTERNATE Chemical Forms (Category 6)

**For EACH recommended ALTERNATE ingredient, provide:**

1. **Current_Ingredient:**
   - Name
   - Chemical Formula (with hydration state)
   - Molecular Weight (g/mol)
   - Current Concentration + Unit
   - Status in baseline (FIXED or VARIED)

2. **Alternate_Ingredient:**
   - Name
   - Chemical Formula (with hydration state)
   - Molecular Weight (g/mol)
   - Suggested Concentration + Unit (usually equimolar)

3. **Trade-offs:**
   - **Pros:** List 2-4 benefits
   - **Cons:** List 1-3 drawbacks or risks

4. **Compatibility_Notes:**
   - Impact on Nd³⁺ bioavailability
   - Impact on Ca²⁺ (must not increase)
   - Precipitation risk
   - Osmolarity impact

5. **Recommendation_Status:**
   - "GOOD ALTERNATE" - Recommended for testing, clear benefits
   - "EXPERIMENTAL" - Worth testing, uncertain benefits
   - "NOT RECOMMENDED" - Risks outweigh benefits

6. **Testing_Strategy:**
   - How to test (parallel comparison, sequential testing)
   - Conditions to compare
   - Metrics to measure

---

## Section 7: Data Sources to Consult

### 1. MP Medium v2/v8 Baseline Files (CRITICAL)

**⚠️ IMPORTANT: Read these files BEFORE making recommendations**

**Baseline Documentation:**
- `data/designs/MP_latinhypercube/plate_designs_v8_maxprooptblock_long/DESIGN_CRITERIA_v8.md`
- `data/designs/MP_latinhypercube/fixed_concentrations_v2.txt`
- `data/designs/MP_plus/MP_plus_v4/baseline_formulation.yaml`

**Why Read Baseline Files:**
- ✅ Prevent recommending ingredients already in baseline
- ✅ Understand what is FIXED vs VARIED vs EXCLUDED
- ✅ Identify gaps (ingredients NOT in baseline)
- ✅ Avoid redundant recommendations

### 2. KG-Microbe Database (PRIMARY)

**Database Location:** `data/raw/kg_microbe_core/kg-microbe.db` (DuckDB)

**Key Tables:**
- `edges` - Knowledge graph relationships
- `nodes` - Entity metadata (CHEBI compounds, NCBITaxon organisms, GO terms, KEGG pathways)
- `mediadive_media_ingredients` - MediaDive ingredient-media relationships
- `mediadive_ingredients` - Ingredient properties (MW, formula, solubility)

**Access Pattern:**
```python
import duckdb

conn = duckdb.connect("data/raw/kg_microbe_core/kg-microbe.db", read_only=True)
result = conn.execute("SELECT * FROM mediadive_media_ingredients WHERE ingredient LIKE '%succinate%'").fetchall()
```

### 3. Graph Embeddings (NEW in v5)

**Embedding Files:**
- `data/cache/embeddings/chebi_embeddings.npz` - 204K compounds (411 MB)
- `data/cache/embeddings/organisms.npz` - 883K organisms (1.8 GB)
- `data/cache/embeddings/mediadive_ingredients.npz` - 4K ingredients (8 MB)
- `data/cache/embeddings/combined_ingredients.npz` - 209K combined (428 MB)

**Access Pattern:**
```python
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent

agent = AnalogyReasoningAgent()

# Similarity search
result = agent.run("similar", query_node="CHEBI:17234", top_k=10)

# Organism transfer
result = agent.run("transfer", source_organism="NCBITaxon:272630", target_organism="NCBITaxon:243230")
```

### 4. M. extorquens AM-1 Genome

**Genome Assembly:** GCA_000022685.1
**Reference:** [DOI:10.1128/JB.01277-10]

**Query for:**
- Metabolic pathway completeness (KEGG, MetaCyc)
- Auxotrophy predictions (amino acid biosynthesis gaps)
- Transporter presence (nutrient uptake systems)
- Cofactor biosynthesis pathways

### 5. Literature Sources

**Key Review Papers:**
- [10.1128/mBio.00144-16] - Lanthanide-dependent methanol oxidation
- [10.1128/JB.00377-13] - Methylotroph metabolism
- [10.1016/j.mib.2014.05.002] - C1 metabolism review
- [10.1038/s41586-018-0212-7] - Lanthanide biology

---

## Section 8: Constraints & Validation

### Validation Checklist for Each Recommendation

Before suggesting an ingredient, verify ALL items in this checklist:

#### 1. Baseline Status Check (CRITICAL)

- [ ] **Read baseline files:** Reviewed v2/v8 design specification
- [ ] **FIXED ingredients checked:** Ingredient is NOT in fixed list (Thiamin, Biotin, PIPES, MgCl₂, methanol, trace elements)
- [ ] **VARIED ingredients checked:** Ingredient is NOT in varied list (Phosphate, (NH₄)₂SO₄, Succinate, PQQ, CoCl₂, Fe, Zn, Nd)
- [ ] **EXCLUDED ingredients checked:** Ingredient is NOT in excluded list (Citrate 0 mM, CaCl₂ 0 µM)
- [ ] **Baseline status documented:** Clearly stated whether ingredient is in baseline or not
- [ ] **If in baseline:** Recommend alternate form only, NOT adding ingredient
- [ ] **If NOT in baseline:** Recommend as ADDITIONAL ingredient

#### 2. Chemical Compatibility (CRITICAL)

- [ ] **No Ca²⁺ source:** Ingredient does not contain Ca or increase Ca above 3 µM
- [ ] **No strong Nd chelators:** Kd for Nd³⁺ >10⁻⁶ M (weak chelation acceptable)
- [ ] **No precipitation risk:** Compatible with phosphate, pH 6.8-7.0
- [ ] **Osmolarity safe:** Total medium <800 mOsm/kg after addition
- [ ] **pH compatible:** Does not shift pH outside 6.8-7.0 range

#### 3. Evidence Quality (v4 + v5)

- [ ] **Mechanistic rationale:** Clear biological mechanism for benefit
- [ ] **Literature support:** ≥2 DOI citations OR strong mechanistic basis
- [ ] **MediaDive validation:** Checked usage in similar media (if available)
- [ ] **Analogy evidence (NEW):** If Category 7/8, embedding similarity >0.7
- [ ] **Organism transfer (NEW):** If Category 8, similarity >0.7 and pathway validated
- [ ] **Not database-absence-only:** Do not recommend based solely on absence from MediaDive

#### 4. Analogy Reasoning Validation (NEW in v5)

For Category 7 (Analogy-Based Discovery):
- [ ] **Embedding similarity >0.7:** High confidence functional similarity
- [ ] **Chemical properties compatible:** MW, pKa, solubility reasonable
- [ ] **Commercially available:** Can be purchased from suppliers
- [ ] **No known toxicity:** Checked literature for microbial toxicity

For Category 8 (Organism Transfer):
- [ ] **Organism similarity >0.7:** High confidence transfer
- [ ] **Found in ≥3 media:** Empirical evidence for similar organisms
- [ ] **Pathway present in AM1:** Validated metabolic compatibility
- [ ] **Concentration range reasonable:** Within osmolarity/C:N constraints

#### 5. Concentration Reasonableness

- [ ] **Concentration range provided:** Min-Max with units (not single value)
- [ ] **Justified by evidence:** From MediaDive, analogy scaling, or literature
- [ ] **Multiple test points:** At least 3 concentrations for experimental testing
- [ ] **Not arbitrary:** Clear rationale for chosen range

#### 6. Priority Assignment

- [ ] **Priority level assigned:** HIGH/MEDIUM/LOW
- [ ] **Justification provided:** 3-5 reasons for priority level
- [ ] **Expected impact estimated:** Quantitative prediction (e.g., "5-10% improvement")

---

## Section 9: Example Recommendations (Template Guidance)

### Purpose of Examples

These examples demonstrate proper format and reasoning for v5 (with analogy evidence). **Do NOT repeat these in actual recommendations** unless you have new evidence or modified proposals.

---

### Example 1 (v5 NEW): Niacin (Vitamin B3) - ADDITIONAL Ingredient with Organism Transfer

**Category:** 1 (XoxF-MDH Activity Enhancer) + 4 (Growth & Metabolic Enhancer) + 8 (Organism Transfer)

**Ingredient_ID:** CHEBI:15940
**Ingredient_Name:** Niacin (Nicotinic acid, Vitamin B3)
**Chemical_Formula:** C₆H₅NO₂
**CAS_Number:** 59-67-6
**CHEBI_ID:** CHEBI:15940

**Proposed_Concentration_Range:** 0.1-1.0 µM

**Baseline_Status:** **NOT in baseline** (neither fixed, varied, nor excluded)
- Baseline has: Thiamin (B1) 0.5 µM fixed, Biotin (B7) 0.05 µM fixed
- Baseline does NOT have: Niacin (B3), Pantothenic Acid (B5), Riboflavin (B2), Cobalamin (B12)

#### Rationale
Niacin is a precursor for NAD+/NADP+ biosynthesis. NAD+ is essential for XoxF-MDH electron transfer, TCA cycle dehydrogenases, and formaldehyde oxidation. NADPH is required for biosynthetic reactions. Methylotrophic metabolism has HIGH NAD+ demand. **NOT present in current baseline** (neither fixed nor varied).

#### Evidence
- **Literature DOI(s):**
  - [10.1128/mBio.00144-16] - XoxF-MDH electron transfer requires NAD+ pool
  - [10.1128/JB.00377-13] - Methylotroph NAD+ metabolism
  - [10.1016/j.mib.2014.05.002] - C1 metabolism NAD+ requirements

#### MediaDive Validation
- Found in 98 media formulations
- Concentration range: 0.1-2.0 µM (avg: 0.6 µM, std: 0.4 µM)
- Used in 4 M. extorquens-specific media (avg: 0.5 µM)

#### Analogy_Evidence (NEW)
```yaml
Method: organism_transfer
Organism_Transfer:
  Source_Organisms:
    - Taxon: NCBITaxon:243230
      Name: "Methylorubrum extorquens PA1"
      Similarity: 0.89
      Media_Count: 2
    - Taxon: NCBITaxon:419610
      Name: "Methylobacterium nodulans ORS 2060"
      Similarity: 0.82
      Media_Count: 2
  Transfer_Confidence: High
  Evidence: "Used in 4 M. extorquens media, organism similarity >0.8"
Concentration_Prediction_Analogy:
  Predicted_Range: [0.3, 0.8]
  Confidence: 0.76
  Evidence_Count: 4
  Method: "Concentration range from M. extorquens media in MediaDive"
```

#### Compatibility Checks
- **Ca²⁺ interference:** None (no Ca source)
- **Precipitation risk:** Low (µM concentration)
- **Chelation concern:** None (does not chelate metals)
- **Osmolarity impact:** <0.001 mOsm at 1 µM
- **pH effects:** None

#### Experimental_Priority
**Priority:** HIGH

**Justification:**
1. Addresses cofactor gap (NAD+ for XoxF-MDH electron transfer)
2. NOT in baseline (neither fixed nor varied)
3. Dual benefit: XoxF activity + TCA cycle support
4. Strong literature support for NAD+ requirement in methylotrophy
5. MediaDive validated: Found in 4 M. extorquens media
6. **Organism transfer validated:** Used in PA1 (similarity 0.89) and M. nodulans (similarity 0.82)
7. Low risk: Common vitamin, no toxicity

**Expected Impact:** 5-10% improvement in Nd depletion via enhanced XoxF activity

#### Integration_Notes
**Addition Method:** Add to fixed ingredient set at 0.5 µM OR vary 0.1-1.0 µM in new v9 design
**Complements:** XoxF-MDH (enzyme), PQQ (prosthetic group), Nd³⁺ (cofactor)
**Testing Strategy:** Option 1 (Fixed): Add 0.5 µM to all v8 conditions; Option 2 (Varied): Include in v9 design

---

### Example 2 (v5 NEW): HEPES Buffer - Analogy-Based Discovery (Category 7)

**Category:** 7 (Analogy-Based Discovery - Buffer Alternative)

**Ingredient_ID:** CHEBI:46756
**Ingredient_Name:** HEPES (4-(2-hydroxyethyl)-1-piperazineethanesulfonic acid)
**Chemical_Formula:** C₈H₁₈N₂O₄S
**CAS_Number:** 7365-45-9
**CHEBI_ID:** CHEBI:46756

**Proposed_Concentration_Range:** 20-30 mM

**Baseline_Status:** **NOT in baseline** (PIPES is fixed at 30 mM, HEPES not present)

#### Rationale
HEPES is a Good's buffer with high embedding similarity (0.89) to PIPES. Both are zwitterionic buffers. HEPES has pKa 7.5 (vs PIPES 6.8), providing better buffering if cultures drift toward pH 7.2-7.5. May complement PIPES buffering capacity.

#### Evidence
- **Literature DOI(s):**
  - [10.1021/bi00808a038] - Good's buffers for biological systems
  - [10.1016/0003-2697(66)90292-6] - HEPES buffer properties

#### MediaDive Validation
- Found in 127 bacterial media formulations
- Concentration range: 10-50 mM (avg: 25 mM, std: 8 mM)
- Used in 6 Methylobacterium media (avg: 25 mM)

#### Analogy_Evidence (NEW)
```yaml
Method: similar
Embedding_Similarity_Score: 0.89
Reference_Compound: CHEBI:46756 (PIPES)
Similar_Compounds:
  - ID: CHEBI:46756
    Name: "PIPES"
    Similarity: 1.00  # reference
  - ID: CHEBI:XXXXX
    Name: "MOPS"
    Similarity: 0.85
  - ID: CHEBI:XXXXX
    Name: "MES"
    Similarity: 0.78
Chemical_Properties:
  Molecular_Weight: 238.30  # g/mol
  Formula: C₈H₁₈N₂O₄S
  Charge: Zwitterionic (neutral)
  pKa: 7.5
  Solubility: ">100 g/L"
Validation_Status:
  KG_Pathways: "No direct pathway (buffer only)"
  MediaDive_Presence: "Found in 127 media (6 Methylobacterium)"
  Literature: "10.1021/bi00808a038 - Good's buffer"
  Commercial_Availability: "Sigma-Aldrich, TCI, VWR"
```

#### Compatibility Checks
- **Ca²⁺ interference:** None (no Ca source)
- **Precipitation risk:** None (no metal coordination)
- **Chelation concern:** None (does not chelate Nd³⁺)
- **Osmolarity impact:** 50-75 mOsm at 25 mM
- **pH effects:** Buffers at pH 7.0-7.5 (complements PIPES at 6.8)

#### Experimental_Priority
**Priority:** MEDIUM

**Justification:**
1. High embedding similarity (0.89) to PIPES (current buffer)
2. Complementary pKa (7.5 vs 6.8) for broader pH buffering
3. Found in 6 Methylobacterium media (empirical validation)
4. Low risk: Well-characterized buffer, widely used
5. **Analogy-based discovery:** Not suggested by traditional methods
6. **Moderate priority:** PIPES already adequate, HEPES is incremental improvement

**Expected Impact:** 2-5% improvement in pH stability if cultures drift to pH >7.0

#### Integration_Notes
**Addition Method:** Replace PIPES with HEPES at 30 mM OR use mixed buffer (15 mM PIPES + 15 mM HEPES)
**Testing Strategy:** Parallel comparison (PIPES vs HEPES vs mixed)
**Metrics:** pH stability over time, growth rate, Nd depletion %

---

### Example 3 (v5 NEW): Pyruvate - Organism Transfer (Category 8)

**Category:** 8 (Organism Transfer Reasoning) + 2 (TCA Cycle Enhancer)

**Ingredient_ID:** CHEBI:15361
**Ingredient_Name:** Pyruvate (Pyruvic acid)
**Chemical_Formula:** C₃H₄O₃
**CAS_Number:** 127-17-3
**CHEBI_ID:** CHEBI:15361

**Proposed_Concentration_Range:** 0.5-2.0 mM

**Baseline_Status:** **NOT in baseline** (neither fixed, varied, nor excluded)

#### Rationale
Pyruvate is a TCA cycle entry point and gluconeogenesis precursor. Transferred from phylogenetically similar methylotrophs (similarity >0.7). Supports alternative carbon metabolism and energy production when combined with methanol. NOT present in MP baseline (succinate varied, but pyruvate not).

#### Evidence
- **Literature DOI(s):**
  - [10.1128/JB.00377-13] - Pyruvate metabolism in methylotrophs
  - [10.1016/j.mib.2014.05.002] - C1 + multi-carbon metabolism

#### MediaDive Validation
- Found in 64 bacterial media formulations
- Concentration range: 0.2-5.0 mM (avg: 1.2 mM, std: 0.8 mM)
- Used in 18 Methylobacterium media (avg: 1.0 mM)

#### Analogy_Evidence (NEW)
```yaml
Method: organism_transfer
Organism_Transfer:
  Source_Organisms:
    - Taxon: NCBITaxon:243230
      Name: "M. extorquens PA1"
      Similarity: 0.89
      Media_Count: 6
    - Taxon: NCBITaxon:419610
      Name: "M. nodulans ORS 2060"
      Similarity: 0.82
      Media_Count: 4
    - Taxon: NCBITaxon:243231
      Name: "M. radiotolerans JCM 2831"
      Similarity: 0.76
      Media_Count: 8
  Transfer_Confidence: High
  Evidence: "Used in 18 media for similarity >0.7 organisms"
Concentration_Prediction_Analogy:
  Predicted_Range: [0.5, 2.0]
  Confidence: 0.81
  Evidence_Count: 18
  Method: "Median concentration from organism transfer media"
Pathway_Validation:
  Present_in_AM1: Yes
  Pathway_Names: "KEGG map00620 (Pyruvate metabolism), map00010 (Glycolysis)"
  Evidence: "pykA, pykF genes (pyruvate kinase)"
Synergy_Predictions:
  - Partner: CHEBI:30031
    Partner_Name: "Succinate"
    Synergy_Score: 0.68
    Evidence: "Co-occur in 12 TCA-enhanced media, complementary TCA intermediates"
```

#### Compatibility Checks
- **Ca²⁺ interference:** None (no Ca source)
- **Precipitation risk:** None (weak chelator, Kd ~10⁻⁴ M)
- **Chelation concern:** None (Kd for Nd³⁺ ~10⁻⁴ M, very weak)
- **Osmolarity impact:** 1-2 mOsm at 1 mM
- **pH effects:** Minimal (pKa 2.5, fully deprotonated at pH 7)

#### Experimental_Priority
**Priority:** HIGH

**Justification:**
1. **Organism transfer validated:** Used in 18 media for phylogenetically similar methylotrophs (similarity >0.7)
2. **Pathway confirmed:** AM1 has complete pyruvate metabolism pathways
3. **NOT in baseline:** New ingredient, complements succinate
4. **Concentration predicted:** 0.5-2.0 mM from transfer data (confidence 0.81)
5. **Synergy predicted:** Works well with succinate (synergy score 0.68)
6. **Low risk:** Well-characterized metabolite, no toxicity
7. **Dual benefit:** TCA cycle + gluconeogenesis support

**Expected Impact:** 5-10% improvement in growth and Nd depletion via enhanced TCA flux

#### Integration_Notes
**Addition Method:** Add to fixed ingredient set at 1.0 mM OR vary 0.5-2.0 mM in v9 design
**Complements:** Succinate (varied 0-150 mM), TCA cycle intermediates
**Testing Strategy:** Test with high succinate conditions (synergistic pair)

---

## Section 10: Output Formatting Instructions

### Required Output Files

**For ADDITIONAL Ingredients (10-15 recommendations):**
1. `recommendations_full.json` - Structured data with all metadata
2. `recommendations_summary_table.csv` - Spreadsheet-ready summary
3. `ingredient_recommendations.md` - Detailed descriptions
4. `validation_report.md` - KG-Microbe validation results
5. `experimental_integration_plan.md` - Testing strategies
6. `kg_microbe_query_results.md` - Database query summary
7. `kg_microbe_query_results_raw.json` - Raw database results
8. `provenance.md` - Audit trail
9. `baseline_formulation.yaml` - v2/v8 baseline specification

**For ALTERNATE Ingredients (30-60 recommendations):**
10. `alternate_ingredients.yaml` - 30-60 alternate chemical forms
11. `ingredient_alternates_matrix.tsv` - Comprehensive TSV table

**For ANALOGY EVIDENCE (NEW in v5):**
12. `analogy_evidence_summary.json` - All analogy queries and results
13. `organism_transfer_analysis.md` - Organism similarity analysis
14. `synergy_predictions.json` - Predicted synergistic pairs

**Additional Documentation:**
15. `README.md` - Quick reference and overview
16. `PROMPT_UPDATE_v4_to_v5_SUMMARY.md` - Changes from v4
17. `IMPLEMENTATION_COMPLETE_v5.md` - Status report

---

## Section 11: Success Criteria

### Quantitative Targets

1. **10-15 ADDITIONAL ingredients** (Categories 1-5, 7-8)
2. **30-60 ALTERNATE chemical forms** (Category 6)
3. **All recommendations have MediaDive validation attempted** (if available in database)
4. **All recommendations have ≥2 DOI citations** OR strong mechanistic basis
5. **All recommendations compatible** with Ca-free design (no Ca²⁺)
6. **All recommendations compatible** with Nd bioavailability (Kd >10⁻⁶ M)
7. **Priority levels distributed:** ~30% HIGH, ~50% MEDIUM, ~20% LOW
8. **NEW in v5:** At least 2-3 recommendations from Category 7 (Analogy-Based Discovery)
9. **NEW in v5:** At least 2-3 recommendations from Category 8 (Organism Transfer)
10. **NEW in v5:** All Category 7/8 recommendations have embedding similarity >0.7

### Qualitative Requirements

1. **No baseline conflicts:** Zero recommendations for ingredients already in v2/v8 baseline
2. **No citrate addition:** Zero recommendations to add citrate (already excluded at 0 mM)
3. **No PQQ/Succinate optimization:** Zero recommendations to optimize (already varied)
4. **Clear rationale:** Each recommendation explains mechanism and benefit
5. **Concentration ranges justified:** From MediaDive, analogy scaling, or literature
6. **Testing strategies provided:** How to integrate into experiments
7. **Risk assessment included:** Compatibility checks documented
8. **NEW in v5:** Analogy evidence provided for all Categories 7/8
9. **NEW in v5:** Organism transfer confidence scores for Category 8
10. **NEW in v5:** Synergy predictions included where applicable

---

## Section 12: Final Guidelines & Recommendations Workflow

### Quality Assurance Checklist

Before submitting recommendations, verify:

**Baseline Checks:**
- [ ] Baseline files read (v2/v8 design specification)
- [ ] No FIXED ingredients recommended (Thiamin, Biotin, PIPES, MgCl₂, Methanol, trace elements)
- [ ] No VARIED ingredients recommended (Succinate, PQQ, Phosphate, (NH₄)₂SO₄, CoCl₂, Fe, Zn, Nd)
- [ ] No EXCLUDED ingredients recommended (Citrate 0 mM, CaCl₂ 0 µM)
- [ ] All ADDITIONAL ingredients are NEW (not in baseline)
- [ ] Baseline status documented for each recommendation

**v4 Corrections (still apply):**
- [ ] No ingredient increases citrate above 0 mM (already excluded)
- [ ] No ingredient removal based solely on database absence
- [ ] All trace cofactors (<10 µM) have mechanistic justification
- [ ] Chelation decisions validated (Kd >10⁻⁶ M for Nd ligands)

**v5 Analogy Checks (NEW):**
- [ ] At least 2-3 Category 7 recommendations (Analogy-Based Discovery)
- [ ] At least 2-3 Category 8 recommendations (Organism Transfer)
- [ ] All Category 7/8 have embedding similarity >0.7
- [ ] All Category 7 validated for chemical properties and commercial availability
- [ ] All Category 8 validated for pathway presence in AM1 genome
- [ ] Organism transfer confidence scores provided
- [ ] Concentration predictions from analogy scaling (where applicable)
- [ ] Synergy predictions provided (where applicable)

**Standard Checks:**
- [ ] All recommendations use consistent template format
- [ ] Each recommendation has ≥2 DOI citations OR strong mechanistic basis
- [ ] All 8 categories have at least 1 representative (including Categories 7-8)
- [ ] No recommended ingredient contains Ca²⁺ or strong Nd chelators (Kd <10⁻⁶ M)
- [ ] All recommended concentrations are justified (not arbitrary)
- [ ] Risk assessment provided for each ingredient
- [ ] Integration notes explain how to add to v8 medium or test alternates
- [ ] Priority levels assigned based on criteria

**Alternate Ingredients:**
- [ ] 30-60 alternates documented (at least 23 for FIXED, 37 for VARIED)
- [ ] Full chemical formulas with hydration states
- [ ] Trade-offs provided (pros/cons)
- [ ] Recommendations clear (GOOD ALTERNATE, EXPERIMENTAL, NOT RECOMMENDED)
- [ ] Testing strategies included

---

## Section 13: Additional Resources & References

### Key Literature

**Lanthanide Biology:**
- [10.1038/s41586-018-0212-7] - Lanthanide cofactor discovery
- [10.1128/mBio.00144-16] - XoxF-MDH mechanism
- [10.1128/JB.01277-10] - M. extorquens AM1 genome

**Methylotroph Metabolism:**
- [10.1128/JB.00377-13] - Methylotroph NAD+ metabolism
- [10.1016/j.mib.2014.05.002] - C1 metabolism review
- [10.1016/j.tim.2015.12.001] - Methylotrophy overview

**Graph Embeddings & KG:**
- Implementation docs: `ANALOGY_REASONING_COMPLETE.md`
- Quick start: `ANALOGY_REASONING_QUICK_START.md`
- Test suite: 72/72 tests passing

### Contact & Support

For questions about this prompt or the AnalogyReasoningAgent:
- Implementation status: `ANALOGY_REASONING_COMPLETE.md`
- Test coverage: 100% (72/72 tests)
- Performance: All queries <50ms

---

## Appendix A: MP Medium v2/v8 Baseline (Complete Specification)

### FIXED Ingredients (Constant in all 276 conditions)

| Ingredient | Formula | Concentration | Unit | Role |
|-----------|---------|---------------|------|------|
| PIPES | C₈H₁₈N₂O₆S₂ | 30 | mM | pH buffer |
| Magnesium Chloride | MgCl₂·6H₂O | 0.5 | mM | Mg source |
| Thiamin (B1) | C₁₂H₁₇ClN₄OS·HCl | 0.5 | µM | TPP cofactor |
| Biotin (B7) | C₁₀H₁₆N₂O₃S | 0.05 | µM | Carboxylase |
| Methanol | CH₃OH | 150 | mM | C1 carbon |
| Manganese Chloride | MnCl₂·4H₂O | 1 | µM | Trace Mn |
| Ammonium Heptamolybdate | (NH₄)₆Mo₇O₂₄·4H₂O | 2 | µM | Trace Mo |
| Copper Sulfate | CuSO₄·5H₂O | 1 | µM | Trace Cu |
| Sodium Tungstate | Na₂WO₄·2H₂O | 0.33 | µM | Trace W |

### VARIED Ingredients (Tested across ranges in 276 conditions)

| Ingredient | Formula | Min | Max | Unit | Role |
|-----------|---------|-----|-----|------|------|
| Total Phosphate | K₂HPO₄ + NaH₂PO₄ | 0.5 | 50 | mM | P source |
| Ammonium Sulfate | (NH₄)₂SO₄ | 1 | 100 | mM | N + S source |
| Iron(II) Sulfate | FeSO₄·7H₂O | 0.5 | 20 | µM | Fe source |
| Zinc Sulfate | ZnSO₄·7H₂O | 0.5 | 5 | µM | Zn source |
| Neodymium Chloride | NdCl₃·6H₂O | 1 | 10 | µM | XoxF cofactor |
| Cobalt Chloride | CoCl₂·6H₂O | 0.1 | 100 | µM | B12 biosynthesis |
| Disodium Succinate | Na₂C₄H₄O₄·6H₂O | 0 | 150 | mM | Alternative C + TCA |
| PQQ | C₁₄H₆N₂O₈ | 0 | 5000 | nM | XoxF prosthetic group |

### EXCLUDED Ingredients (Deliberately NOT present)

| Ingredient | Formula | Concentration | Reason |
|-----------|---------|---------------|--------|
| Sodium Citrate | Na₃C₆H₅O₇·2H₂O | **0 mM** | Strong chelator, excluded to maximize Nd bioavailability |
| Calcium Chloride | CaCl₂·2H₂O | **0 µM** | Ca-free design to force XoxF pathway |

---

## Appendix B: Evidence Hierarchy (v3/v4/v5)

### Tier 1: Mechanistic Evidence (Highest Weight)

**Domain Expertise & Metabolic Logic:**
- Enzyme mechanisms (XoxF-MDH, formaldehyde oxidation)
- Cofactor requirements (NAD+, CoA, PQQ)
- Pathway analysis (TCA cycle, serine cycle)
- Genome-based predictions (auxotrophies, transporter presence)

**Weight:** 1.0 (full confidence)

### Tier 2: Analogical Evidence (NEW in v5) (High Weight)

**Embedding-Based Reasoning:**
- Chemical functional analogies (similarity >0.7)
- Organism transfer reasoning (similarity >0.7)
- Synergy predictions (combined score >0.6)
- Concentration scaling (confidence >0.6)

**Weight:** 0.7-0.9 (high confidence when validated)

### Tier 3: Empirical Evidence (High Weight)

**MediaDive & Experimental Data:**
- Found in ≥5 similar media formulations
- Used with similar organisms (Methylobacterium)
- Concentration ranges from experiments
- Co-occurrence patterns

**Weight:** 0.8 (high confidence)

### Tier 4: Literature Evidence (Medium Weight)

**Published Studies:**
- Peer-reviewed papers (DOI citations)
- Review articles
- Mechanistic studies
- Organism-specific reports

**Weight:** 0.6 (medium confidence)

### Tier 5: Trace Cofactors (<10 µM) (Requires Mechanistic Support)

**Special Case:**
- MediaDive absence means NOTHING (not tracked consistently)
- REQUIRE mechanistic justification OR genome evidence
- Do NOT rely on database presence alone

**Weight:** Mechanistic evidence REQUIRED, database evidence = 0.0

---

## Appendix C: Validation Framework Methods

### Method 1: MediaDive Validation (v4)

```sql
-- Check ingredient usage in similar media
SELECT
    ingredient_id,
    ingredient_name,
    COUNT(*) as n_media,
    AVG(concentration) as avg_conc,
    MIN(concentration) as min_conc,
    MAX(concentration) as max_conc,
    STDDEV(concentration) as std_conc
FROM mediadive_media_ingredients
WHERE ingredient_name LIKE '%niacin%'
    AND organism_taxon IN (
        SELECT taxon_id FROM organisms WHERE genus = 'Methylobacterium'
    )
GROUP BY ingredient_id, ingredient_name
ORDER BY n_media DESC;
```

### Method 2: Analogy Similarity Validation (NEW in v5)

```python
from microgrowagents.agents.analogy_reasoning_agent import AnalogyReasoningAgent

agent = AnalogyReasoningAgent()

# Find compounds similar to reference
result = agent.run(
    "similar",
    query_node="CHEBI:16738",  # citric acid
    dimensions=["embedding"],
    top_k=10,
    filter_types=["CHEBI:"]
)

# Validate similarity >0.7 for recommendations
candidates = [
    c for c in result["data"]["candidates"]
    if c["final_score"] > 0.7
]
```

### Method 3: Organism Transfer Validation (NEW in v5)

```python
# Step 1: Find similar organisms
result = agent.run(
    "similar",
    query_node="NCBITaxon:272630",  # M. extorquens AM1
    filter_types=["NCBITaxon:"],
    top_k=10
)

similar_orgs = [
    c["node_id"] for c in result["data"]["candidates"]
    if c["final_score"] > 0.7
]

# Step 2: Query MediaDive for their media
import duckdb
conn = duckdb.connect("data/raw/kg_microbe_core/kg-microbe.db")

query = """
SELECT ingredient, AVG(concentration), COUNT(*)
FROM mediadive_media_ingredients
WHERE organism_id IN ({})
GROUP BY ingredient
ORDER BY COUNT(*) DESC
""".format(','.join(['?']*len(similar_orgs)))

results = conn.execute(query, similar_orgs).fetchall()
```

### Method 4: Pathway Presence Validation (v4/v5)

```python
from microgrowagents.agents.kg_reasoning_agent import KGReasoningAgent

kg = KGReasoningAgent()

# Check if AM1 has pathway for ingredient metabolism
result = kg.run(
    "pathway_query",
    organism="NCBITaxon:272630",  # M. extorquens AM1
    compound="CHEBI:15361",  # pyruvate
    pathway_type="metabolism"
)

# Validate: pathway should be present
assert result["success"]
assert len(result["data"]["pathways"]) > 0
```

---

## Appendix D: Alternate Ingredients Examples

### Buffer Alternates

**Current:** PIPES (C₈H₁₈N₂O₆S₂, pKa 6.8, 30 mM)

| Alternate | Formula | pKa | Pros | Cons | Recommendation |
|-----------|---------|-----|------|------|----------------|
| HEPES | C₈H₁₈N₂O₄S | 7.5 | Higher buffering at pH 7.0-7.5 | Slightly higher pKa | GOOD ALTERNATE |
| MOPS | C₇H₁₅NO₄S | 7.2 | Good buffering at pH 7.0-7.4 | Lower capacity than PIPES | ALTERNATE |
| MES | C₆H₁₃NO₄S | 6.1 | Cheaper, good solubility | Lower pKa, less effective at pH 7.0 | NOT RECOMMENDED |

### Metal Salt Alternates

**Magnesium:**
- Current: MgCl₂·6H₂O (203.30 g/mol, 0.5 mM)
- Alternate 1: MgSO₄·7H₂O (246.48 g/mol) - GOOD ALTERNATE (dual Mg+S)
- Alternate 2: Mg(NO₃)₂·6H₂O (256.41 g/mol) - EXPERIMENTAL (Cl-free)

**Iron:**
- Current: FeSO₄·7H₂O (278.01 g/mol, 0.5-20 µM)
- Alternate 1: Fe(NH₄)₂(SO₄)₂·6H₂O (392.14 g/mol) - GOOD ALTERNATE (more stable)
- Alternate 2: FeCl₂·4H₂O (198.81 g/mol) - EXPERIMENTAL (less stable)

**Neodymium:**
- Current: NdCl₃·6H₂O (358.69 g/mol, 1-10 µM)
- Alternate 1: Nd(NO₃)₃·6H₂O (438.35 g/mol) - GOOD ALTERNATE (highly soluble, Cl-free)
- Alternate 2: Nd₂(SO₄)₃·8H₂O (720.68 g/mol) - EXPERIMENTAL (lower solubility)

**Cobalt:**
- Current: CoCl₂·6H₂O (237.93 g/mol, 0.1-100 µM)
- Alternate 1: Co(NO₃)₂·6H₂O (291.03 g/mol) - GOOD ALTERNATE (Cl-free)
- Alternate 2: CoSO₄·7H₂O (281.10 g/mol) - GOOD ALTERNATE (dual Co+S)

---

## Appendix E: Analogy Reasoning Examples (NEW in v5)

### Example 1: Buffer Discovery via Functional Similarity

**Context:** MP medium uses PIPES buffer (pKa 6.8). Looking for alternatives with different pKa ranges.

**Query:**
```python
agent = AnalogyReasoningAgent()
result = agent.run(
    "similar",
    query_node="CHEBI:46756",  # PIPES
    dimensions=["embedding"],
    top_k=10,
    filter_types=["CHEBI:"]
)
```

**Results:**

| Compound | Similarity | pKa | Use Case |
|----------|-----------|-----|----------|
| HEPES | 0.89 | 7.5 | Higher pH buffering |
| MES | 0.85 | 6.1 | Lower pH buffering |
| MOPS | 0.83 | 7.2 | Neutral pH buffering |
| CHES | 0.79 | 9.3 | Alkaline buffering |

**Recommendation:**
Add MES (5-10 mM) for lower pH optimization experiments based on:
- High embedding similarity (0.85)
- Zwitterionic buffer class (like PIPES)
- Compatible pKa range for slight pH variation
- Used in 23 MediaDive media for similar organisms

---

### Example 2: Carbon Source Transfer from Similar Organisms

**Context:** Looking for novel carbon sources for ND depletion studies.

**Step 1: Find Similar Organisms**
```python
result = agent.run(
    "similar",
    query_node="NCBITaxon:272630",  # M. extorquens AM1
    filter_types=["NCBITaxon:"],
    top_k=10
)
```

**Similar Organisms:**
- M. extorquens PA1 (0.89) - same species, different strain
- M. nodulans (0.82) - same genus
- M. radiotolerans (0.76) - same genus
- Methylocystis parvus (0.71) - related methylotroph

**Step 2: Query MediaDive for Their Media**

Found ingredients used in >5 media for similarity >0.7 organisms:
- Pyruvate (18 media, NOT in MP medium baseline) ✅
- Succinate (15 media, already in MP_plus v3) ❌
- Malate (12 media, NOT in MP medium baseline) ✅

**Recommendation:**
Add pyruvate (0.5-2 mM) based on:
- Used in 18 media for organisms with similarity >0.7
- TCA cycle intermediate (metabolic compatibility confirmed)
- Organism transfer confidence: HIGH
- Pathway validation: Present in AM1 genome

---

### Example 3: Synergistic Pair Prediction

**Context:** Succinate recommended as TCA enhancer. Looking for synergistic partners.

**Query:**
```python
# Find compounds similar to succinate
result = agent.run(
    "similar",
    query_node="CHEBI:30031",  # succinate
    top_k=20
)
```

**Analysis:**
Cross-reference embedding similarity with MediaDive co-occurrence:

| Partner | Embedding Sim | Co-occurrence | Synergy Score |
|---------|--------------|---------------|---------------|
| Fumarate | 0.87 | 15/23 media | 0.75 (HIGH) |
| Malate | 0.84 | 12/23 media | 0.71 (HIGH) |
| α-Ketoglutarate | 0.79 | 8/23 media | 0.65 (MEDIUM) |

**Recommendation:**
Consider succinate + fumarate combination:
- Sequential TCA intermediates (mechanistic synergy)
- High embedding similarity (0.87)
- Co-occur in 65% of succinate-containing media
- Predicted synergy score: 0.75 (HIGH)

---

### Example 4: Concentration Optimization via Analogy

**Context:** Substituting FeSO4 with FeCl3 - what concentration?

**Query:**
```python
result = concentration_scaling_analogy(
    embedding_index,
    db_conn,
    original_ingredient="CHEBI:29033",  # FeSO4
    original_conc=10.0,  # µM in MP medium
    substitute="CHEBI:49786"  # FeCl3
)
```

**Analysis:**
- Found 12 media with both FeSO4 and FeCl3
- Concentration ratios: median=1.05, IQR=[0.92, 1.18]
- Weighted by embedding similarity (0.78)

**Prediction:**
- Predicted range: [9.2, 11.8] µM for FeCl3
- Confidence: 0.82 (HIGH)
- Recommendation: Start at 10 µM (similar to FeSO4)

**Validation:**
- Chemical similarity: Both Fe(III) salts
- Embedding similarity: 0.78
- Empirical evidence: 12 media comparisons

---

**END OF PROMPT DOCUMENT (v5 - Analogy Reasoning Integration)**

---

## Document Version History

**v5 (2026-02-02):**
- ✅ **NEW: AnalogyReasoningAgent integration** - 512-dimensional embeddings for ingredient discovery
- ✅ **NEW: Category 7 added** - Analogy-Based Discovery (novel compounds via similarity)
- ✅ **NEW: Category 8 added** - Organism Transfer Reasoning (phylogenetic knowledge transfer)
- ✅ **NEW: Section 1 added** - v5 Enhancement Overview
- ✅ **NEW: Section 5 added** - Analogy Reasoning Methods (4 subsections)
- ✅ **NEW: Appendix E added** - 4 worked analogy examples
- ✅ **Enhanced evidence framework** - Mechanistic + Analogical + Empirical (3 tiers)
- ✅ **Enhanced output format** - Analogy_Evidence fields for Categories 7-8
- ✅ **Enhanced validation** - Embedding similarity >0.7, organism transfer confidence
- ✅ **Synergy prediction** - Combined embedding + co-occurrence scoring
- ✅ **Concentration scaling** - Predictions from analogous systems
- ✅ **3 new example recommendations** - Niacin (with organism transfer), HEPES (analogy), Pyruvate (organism transfer)

**v4 (2026-01-26):**
- ✅ Baseline corrected - MP medium v2/v8 experimental design (276 conditions)
- ✅ Category 6 added - Alternate chemical forms recommendation framework
- ✅ Section 2.2 added - Complete baseline specification (FIXED/VARIED/EXCLUDED)

**v3 (2026-01-25):**
- ✅ Corrected citrate over-chelation error
- ✅ Added Evidence Hierarchy (domain expertise highest)
- ✅ Enhanced validation checklist

**Usage:**
- Use v5 for all future ingredient recommendations with analogy reasoning
- Leverage AnalogyReasoningAgent for Categories 7-8
- Apply enhanced evidence framework (Mechanistic + Analogical + Empirical)
- Include Analogy_Evidence fields in all recommendations
