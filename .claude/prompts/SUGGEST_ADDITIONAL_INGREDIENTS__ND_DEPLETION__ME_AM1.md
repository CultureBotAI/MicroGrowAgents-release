---
task: Suggest Additional Ingredients for Neodymium Depletion Enhancement
organism: Methylorubrum extorquens AM-1
base_medium: MP (Methylobacterium Pink) with 10 optimized variations
goal: Exceed 92% Nd depletion while maintaining growth (OD₆₀₀ > 1.5)
constraints: Compatible with existing MP medium, no precipitation issues
---

# Additional Ingredient Recommendations for Enhanced Neodymium Depletion

## 1. Header & Objective

### Primary Goal
Recommend **ADDITIONAL ingredients** beyond the standard MP medium to further enhance neodymium (Nd) bioaccumulation and depletion by *Methylorubrum extorquens* AM-1 (formerly *Methylobacterium extorquens* AM-1).

### Current State
- **Baseline Performance:** 85-92% Nd depletion achieved with MP-Nd-10 optimized formulation
- **Growth Performance:** OD₆₀₀ 1.5-1.8 (healthy cell density)
- **Optimization Status:** 10 MP-Nd variations tested (MP-Nd-01 through MP-Nd-10)

### Target Outcomes
- **Primary:** Achieve >95% Nd depletion (improvement from 92% baseline)
- **Alternative:** Accelerate depletion kinetics (reach 90% depletion faster than current 3-5 days)
- **Secondary:** Increase total Nd bioaccumulated per cell (higher intracellular concentration)

### Scope
This prompt guides the recommendation of **supplementary ingredients** that can be added to the existing MP medium formulation. These are NOT replacements for core components, but rather enhancements that work synergistically with the optimized base medium.

---

## 2. Current System Context

### MP Medium Base Composition (20 Core Ingredients)

**Buffers & Major Salts:**
- PIPES buffer (pH 6.8-7.0 maintenance)
- K₂HPO₄ / NaH₂PO₄ (phosphate source, 0.5-1.5 mM range)
- (NH₄)₂SO₄ (nitrogen source, 5-15 mM)
- Citrate (10-12 mM, dual buffer/complexing agent)

**Divalent Cations:**
- MgCl₂ (0.5 mM, essential cofactor)
- **CaCl₂ (<1 μM, ultra-low to force XoxF pathway)**
- **FeSO₄ (1 μM, low Fe induces methylolanthanin)**

**Trace Elements:**
- ZnSO₄, MnCl₂, CoCl₂, CuSO₄
- Na₂MoO₄, Na₂WO₄

**Cofactors & Specialized:**
- **PQQ (pyrroloquinoline quinone, 0.2-1 μM, XoxF-MDH prosthetic group)**
- Thiamin, Biotin

**Carbon Source:**
- Methanol (50-150 mM, primary methylotrophic substrate)
- Succinate (0-5 mM, optional TCA cycle input)

**Lanthanide:**
- **Neodymium (III) chloride hexahydrate (NdCl₃·6H₂O, 1-5 μM tested range)**

### 10 MP-Nd Variations Tested

**Optimization Series:** MP-Nd-01 through MP-Nd-10

**Key Variations Across Series:**
1. **Ca²⁺ concentration:** 5 μM → <1 μM (ultra-low)
2. **Fe concentration:** 5 μM → 1 μM (low Fe stress)
3. **Citrate concentration:** 5 mM → 10-12 mM (increased buffering/complexing)
4. **Nd concentration:** 1 μM → 5 μM → 3 μM (sweet spot optimization)
5. **pH buffering:** PIPES vs. citrate dominance
6. **Phosphate ratios:** K₂HPO₄/NaH₂PO₄ adjustments for pH 6.8 stability

**Best-Performing Formulation: MP-Nd-10**
- **Nd depletion:** 92% (highest achieved)
- **Growth:** OD₆₀₀ = 1.8 (robust)
- **Key features:**
  - Ca²⁺ < 1 μM (minimizes MxaF-MDH competition)
  - Fe = 1 μM (induces methylolanthanin without severe Fe limitation)
  - Citrate = 12 mM (prevents Nd-phosphate precipitation at pH 6.8)
  - Nd = 3 μM (optimal XoxF-MDH cofactor loading without toxicity)
  - Phosphate buffered at pH 6.8 (minimizes precipitation risk)

**Performance Range Across All Variations:**
- Nd depletion: 65-92%
- Growth (OD₆₀₀): 1.2-1.8
- Time to 90% depletion: 3-5 days

### Known Limitations & Bottlenecks

**Current Constraints:**
1. **Precipitation Risk:** Nd-phosphate forms at pH >6.8, requires citrate buffering
2. **Growth-Depletion Trade-off:** Higher Nd (>4 μM) inhibits growth but increases depletion percentage
3. **Fe Limitation Balance:** Too low Fe (<0.5 μM) causes growth arrest; too high (>2 μM) suppresses methylolanthanin
4. **XoxF-MDH Saturation:** Possible enzyme saturation at current Nd concentrations
5. **Methylolanthanin Production:** Induced by low Fe, but production rate/quantity unknown
6. **Depletion Kinetics:** Reaches plateau at 85-92% after 3-5 days (room for improvement)

**Hypothesized Bottlenecks:**
- XoxF-MDH turnover rate may be limiting
- Methylolanthanin production may be insufficient
- Nd transport across cell membrane may be rate-limiting
- Intracellular Nd storage capacity may be saturated
- Alternative Nd sequestration mechanisms may not be fully activated

---

## 3. Biological & Chemical Constraints

### Key Biological Mechanisms to Support

#### 1. XoxF-MDH Pathway Enhancement
**Primary Lanthanide-Dependent Pathway for Methanol Oxidation**

**Mechanism:**
- XoxF methanol dehydrogenase (MDH) uses lanthanide (Nd³⁺) as cofactor
- PQQ serves as prosthetic group
- Catalyzes: Methanol → Formaldehyde + 2H⁺ + 2e⁻
- Electron transfer to respiratory chain

**Enhancement Targets:**
- Increase XoxF-MDH enzyme expression
- Boost PQQ availability or binding affinity
- Enhance electron acceptor availability
- Improve enzyme turnover rate
- Stabilize Nd-XoxF-PQQ ternary complex

**Evidence:**
- Light lanthanides (La, Ce, Pr, Nd) are preferred XoxF-MDH cofactors
- Nd has highest XoxF-MDH activity among lanthanides tested
- Ca²⁺ suppresses XoxF expression (hence ultra-low Ca strategy)

#### 2. Methylolanthanin Production & Activity
**Fe-Limited Lanthanophore (Lanthanide-Binding Siderophore Analog)**

**Mechanism:**
- Produced under Fe-limitation stress
- Selective chelation of light lanthanides (Nd³⁺)
- Facilitates lanthanide uptake and transport
- Functions similar to siderophores but targets lanthanides

**Enhancement Targets:**
- Increase methylolanthanin biosynthesis
- Provide biosynthetic precursors (amino acids, NRPs pathway)
- Enhance Fe stress signaling without killing cells
- Improve Nd-methylolanthanin binding affinity
- Facilitate uptake complex recognition by cells

**Evidence:**
- Methylolanthanin production increases at Fe < 2 μM
- Structure involves peptide backbone with Nd-binding motifs
- Essential for high-efficiency lanthanide uptake
- Production is regulated by Fe availability

#### 3. Calcium Pathway Suppression
**Prevent MxaF-MDH Dominance (Ca-Dependent Alternative)**

**Mechanism:**
- MxaF-MDH is Ca²⁺-dependent methanol dehydrogenase
- Competes with XoxF-MDH for methanol substrate
- Ca²⁺ availability determines MxaF vs. XoxF expression
- At Ca²⁺ > 1 μM, cells preferentially express MxaF

**Suppression Strategy:**
- Maintain Ca²⁺ < 1 μM (current strategy)
- Avoid Ca-containing ingredient additions
- Consider mild Ca chelation (if safe)
- Monitor for Ca contamination from other ingredients

**Critical Constraint:**
- **DO NOT add Ca²⁺ sources** - will completely reverse Nd-dependent pathway selection

#### 4. Nd Bioavailability Optimization
**Keep Nd Soluble and Accessible to Cells**

**Challenges:**
- Nd-phosphate precipitation at pH >6.8 (Ksp ~10⁻²⁵)
- Over-chelation sequesters Nd from cellular uptake
- Under-complexation allows precipitation

**Optimization Strategy:**
- Weak organic acid complexation (citrate model)
- pH maintenance at 6.8-7.0
- Avoid strong chelators (EDTA, DTPA)
- Balance solubility vs. bioavailability

**Current Solution:**
- 12 mM citrate provides weak, reversible complexation
- Kd ~10⁻⁶ M allows cellular uptake while preventing precipitation

### Chemical Compatibility Requirements

#### MUST AVOID (Critical Exclusions)

**1. Calcium Sources**
- CaCl₂, Ca(NO₃)₂, CaSO₄, Ca-acetate, Ca-carbonate
- **Reason:** Suppresses XoxF-MDH, activates MxaF-MDH
- **Threshold:** Keep Ca²⁺ < 1 μM total

**2. High Phosphate**
- Phosphate salts above 2 mM total
- **Reason:** Precipitates Nd as Nd-phosphate at pH >6.5
- **Current phosphate:** 0.5-1.5 mM (carefully optimized)

**3. Strong Chelators**
- EDTA, EGTA, DTPA, HEDTA, NTA
- **Reason:** Sequester Nd³⁺ too tightly (Kd <10⁻¹⁵), prevent cellular uptake
- **Exception:** Very weak chelators with Kd >10⁻⁶ may be acceptable

**4. Heavy Lanthanides**
- Dy, Ho, Er, Tm, Yb, Lu
- **Reason:** Do not support XoxF-MDH activity (wrong ionic radius)
- **Compatible lanthanides:** La, Ce, Pr, Nd (light lanthanides only)

**5. Precipitation-Prone Anions**
- Sulfide, carbonate (at high concentrations)
- **Reason:** Form insoluble Nd salts

#### SAFE TO CONSIDER (Approved Classes)

**1. Weak Organic Acids**
- Citrate (proven), malate, succinate, fumarate, α-ketoglutarate
- **Kd range:** 10⁻⁴ to 10⁻⁶ M (weak, reversible complexation)
- **Benefits:** Buffering + solubility maintenance

**2. Alternative Carbon Sources**
- Compatible with methylotrophy: formate, methylamine
- TCA cycle intermediates (if not precipitating)
- **Must not:** Suppress methanol oxidation pathway

**3. Trace Elements (Non-Antagonistic)**
- Elements with no known negative interactions
- Check for: Fe competition, Ca contamination, precipitation partners
- **Safe list:** Mo, W, Co, Ni, Se (at trace levels)

**4. Amino Acids (Non-Ca-Binding)**
- Non-Ca-coordinating amino acids
- Potential methylolanthanin precursors
- **Examples:** Glycine, alanine, serine (avoid glutamate, aspartate in excess)

**5. Vitamins & Cofactor Precursors**
- B vitamins (thiamin, biotin, riboflavin, niacin)
- Quinone precursors
- **Benefit:** Support metabolic pathways, potentially increase biomass

**6. Osmoprotectants (Low Concentration)**
- Betaine, proline, trehalose
- **Use:** If osmotic stress is limiting growth
- **Caution:** Monitor osmolarity (keep <300 mOsm)

---

## 4. Ingredient Recommendation Framework

### Category 1: XoxF-MDH Activity Enhancers
**Goal:** Boost methanol oxidation rate → faster Nd cycling through enzyme → increased Nd incorporation

#### Candidate Types
1. **PQQ Analogs or Precursors**
   - Alternative quinone cofactors
   - PQQ biosynthesis precursors (if M. extorquens can synthesize)
   - Enhanced PQQ stability agents

2. **Electron Acceptors**
   - Alternative terminal electron acceptors
   - Redox mediators to accelerate electron flow
   - Respiratory chain enhancers

3. **Enzyme Stabilizers**
   - Agents that stabilize XoxF-PQQ-Nd complex
   - Prevent enzyme denaturation
   - Enhance enzyme expression

4. **Oxygen Carriers/Stabilizers**
   - Increase dissolved oxygen availability
   - Support higher respiratory rates
   - Perfluorocarbons (if compatible)

#### Evaluation Criteria
- **Primary:** Does it increase MDH turnover rate?
- **Compatibility:** Works with methylotrophic metabolism?
- **Evidence:** Literature support from M. extorquens or related organisms?
- **Safety:** Non-toxic at proposed concentrations?
- **Measurability:** Effects detectable in 3-5 day assay?

#### Example Targets
- Increased PQQ concentration (beyond 0.2-1 μM baseline)
- NAD⁺/NADH ratio modulators
- Cytochrome c additions (if uptake possible)

---

### Category 2: Methylolanthanin Production Stimulants
**Goal:** Increase lanthanophore synthesis → enhanced Nd uptake → higher bioaccumulation

#### Candidate Types
1. **Fe Limitation Enhancers**
   - Mild Fe chelators (weaker than EDTA)
   - Fe stress signaling activators
   - Maintain Fe <1 μM bioavailable

2. **Siderophore Biosynthesis Precursors**
   - Amino acids for peptide backbone
   - Non-ribosomal peptide synthetase (NRPS) cofactors
   - Polyketide synthase substrates (if applicable)

3. **Regulatory Inducers**
   - Transcription factors that upregulate lanthanophore genes
   - Quorum sensing molecules (if applicable)
   - Stress response inducers

4. **Amino Acid Supplements**
   - Building blocks for peptide lanthanophore
   - Non-Ca-binding amino acids preferred
   - Examples: Glycine, serine, alanine, threonine

#### Evaluation Criteria
- **Primary:** Induces Fe stress response without severe growth inhibition?
- **Mechanism:** Provides biosynthetic building blocks?
- **Specificity:** Doesn't interfere with Nd binding to methylolanthanin?
- **Balance:** Maintains Fe low enough for induction but sufficient for enzymes?

#### Example Targets
- Mild Fe chelators: deferoxamine (low concentration), citrate (already used)
- Amino acid cocktails: Gly-Ser-Ala supplement
- Precursors identified from methylolanthanin structural studies

---

### Category 3: Nd Solubility Maintainers
**Goal:** Prevent precipitation, keep Nd bioavailable → maximize cellular uptake

#### Candidate Types
1. **Weak Organic Acid Buffers**
   - Beyond citrate: malate, succinate, α-ketoglutarate
   - Kd 10⁻⁴ to 10⁻⁶ M range (weak complexation)
   - Dual function: buffering + Nd solubility

2. **Complexing Agents (Weak, Reversible)**
   - Not EDTA-class (too strong)
   - Mild complexation that allows cellular uptake
   - Examples: Hydroxamic acids (low concentration), catechols

3. **pH Stabilizers**
   - Maintain pH 6.8-7.0 tightly
   - Prevent pH drift that causes precipitation
   - Compatible with citrate buffer system

4. **Phosphate Alternatives**
   - Non-precipitating phosphorus sources
   - Organic phosphates that release P slowly
   - Reduce inorganic phosphate concentration

#### Evaluation Criteria
- **Primary:** Prevents Nd-phosphate precipitation?
- **Bioavailability:** Allows Nd³⁺ uptake by cells (Kd not too low)?
- **Stability:** Doesn't sequester Nd permanently?
- **pH effects:** Maintains pH 6.8-7.0?
- **Growth:** Doesn't inhibit cell growth?

#### Example Targets
- Increased citrate: 15-25 mM (vs. current 12 mM)
- Malate addition: 5-20 mM
- Mixed organic acid buffering systems

---

### Category 4: Growth & Metabolic Enhancers
**Goal:** Increase biomass → more Nd bioaccumulation capacity → higher total Nd removal

#### Candidate Types
1. **Alternative Carbon Sources**
   - Compatible with methanol: formate, methylamine
   - TCA cycle intermediates: succinate, malate, fumarate
   - Co-metabolism to increase yield

2. **Nitrogen Source Alternatives**
   - Beyond (NH₄)₂SO₄: NO₃⁻, amino acids
   - Organic nitrogen (if metabolizable)
   - Optimized C:N ratio

3. **Cofactor Precursors (Vitamins)**
   - B-vitamin complex (B1, B2, B3, B5, B6, B7, B12)
   - Folate, pantothenate
   - Support biosynthetic pathways

4. **Osmoprotectants**
   - Betaine, proline, trehalose, glycine betaine
   - Reduce osmotic stress
   - Improve growth rate and final density

5. **Growth Factors**
   - Yeast extract (low concentration)
   - Amino acid mixtures
   - Nucleotide precursors

#### Evaluation Criteria
- **Primary:** Increases cell density (OD₆₀₀ >1.8)?
- **Compatibility:** Compatible with methylotrophy?
- **Nd pathway:** Doesn't antagonize XoxF-MDH or Nd uptake?
- **Cost-benefit:** Increased biomass leads to higher total Nd removal?

#### Example Targets
- Malate: 5-20 mM (TCA cycle + buffer)
- Vitamin B-complex supplement
- Low concentration yeast extract (0.01-0.1 g/L)

---

### Category 5: Selective Pressure Maintainers
**Goal:** Ensure cells remain XoxF-dependent → prevent reversion to MxaF pathway

#### Candidate Types
1. **Ca Chelators (Mild)**
   - Keep Ca²⁺ <1 μM
   - Preferential Ca binding without affecting Nd
   - Examples: Weak EGTA concentrations, specific Ca-binding peptides

2. **MxaF Pathway Inhibitors**
   - If known inhibitors exist
   - Small molecules that block MxaF-MDH
   - Genetic or chemical suppression

3. **XoxF Pathway Stabilizers**
   - Protect XoxF from degradation
   - Enhance XoxF gene expression
   - Prevent pathway downregulation

4. **Lanthanide Specificity Enhancers**
   - Favor Nd over other metal uptake
   - Block competing divalent cation transporters
   - Enhance selectivity of lanthanophore

#### Evaluation Criteria
- **Primary:** Maintains Ca²⁺ <1 μM environment?
- **Selectivity:** Doesn't chelate Nd or other essential metals?
- **Safety:** Doesn't harm cell viability?
- **Mechanism:** Reinforces XoxF selection pressure?

#### Example Targets
- Low concentration EGTA (Ca-specific, <10 μM)
- Monitoring Ca contamination from other ingredients

---

## 5. Recommendation Output Format

### Required Output Format for Each Suggested Ingredient

Use this exact template for every ingredient recommendation:

---

### [Ingredient Name]

**Category:** [Number 1-5 and name from Section 4]

**Chemical Formula:** [Molecular formula, e.g., C₆H₈O₇]

**CAS Number:** [If available]

**CHEBI ID:** [If available, for database linkage]

**Proposed Concentration Range:** [min-max with units, e.g., 5-20 mM]

#### Rationale
[2-3 sentences explaining the biological/chemical mechanism by which this ingredient would enhance Nd depletion. Be specific about the pathway, enzyme, or process targeted.]

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [DOI 10.xxxx/xxxxx] - Brief description of finding
  - [DOI 10.xxxx/xxxxx] - Brief description of finding
- **Related organism or system:** [e.g., "M. extorquens PA-1", "Methylococcus capsulatus"]
- **Precedent in similar applications:** [e.g., "Used in lanthanide biosorption studies", "Enhances siderophore production in Pseudomonas"]

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** [YES/NO]
- **Explanation:** [Does this ingredient contain, bind, or release Ca²⁺?]

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** [LOW/MEDIUM/HIGH]
- **Explanation:** [Why? Chemical interactions? pH effects?]

**Chelation Concern:**
- **Risk:** [YES/NO]
- **Kd for Nd³⁺:** [Value if known, or "Unknown"]
- **Explanation:** [Does it bind Nd too strongly? Reversible?]

**Osmolarity Impact:**
- **Contribution:** [Estimate mOsm added at proposed concentration]
- **Total medium osmolarity:** [Current ~250 mOsm, will this exceed 300 mOsm?]

**pH Effects:**
- **Expected pH impact:** [Acidic/Basic/Neutral at proposed concentration]
- **Buffering capacity:** [Weak/Moderate/Strong]

#### Experimental Priority
**Priority Level:** [HIGH/MEDIUM/LOW]

**Justification:** [1-2 sentences explaining why this priority level. Consider: expected impact, evidence strength, risk level, cost, ease of testing]

#### Integration Notes

**Addition Method:**
- **Add to:** [Fixed ingredient set / Varied ingredient set / New category]
- **Replaces:** [Nothing / Existing ingredient name]
- **Complements:** [Existing ingredient(s) it works synergistically with]

**Suggested Pairing:**
[List any other recommended ingredients this should be tested with for synergistic effects]

**Concentration Testing Strategy:**
[Suggested levels for LHS design, e.g., "Test at 5, 10, 15, 20 mM in LHS matrix"]

**Controls Required:**
[Any specific controls needed to test this ingredient's effect, e.g., "Compare with/without Fe limitation"]

---

### Example (Template Illustration)

**Do not use this example as an actual recommendation—it's only to show format:**

---

### Sodium Malate

**Category:** 4 (Growth & Metabolic Enhancer) + 3 (Nd Solubility Maintainer)

**Chemical Formula:** C₄H₄Na₂O₅

**CAS Number:** 676-46-0

**CHEBI ID:** CHEBI:30797

**Proposed Concentration Range:** 5-20 mM

#### Rationale
Malate serves as a supplementary carbon source that enters the TCA cycle directly, potentially increasing biomass and thus Nd bioaccumulation capacity. Additionally, as a weak organic acid (pKa ~3.4, 5.1), it provides buffering and mild Nd complexation similar to citrate, helping maintain Nd solubility without over-chelation.

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [10.1128/AEM.01043-09] - Methylotrophs can co-metabolize TCA intermediates with methanol
  - [10.1016/j.chemosphere.2019.02.012] - Organic acids maintain lanthanide solubility in growth media
- **Related organism or system:** Methylorubrum extorquens strains, methylotrophic bacteria
- **Precedent in similar applications:** Used in mixed-substrate methylotroph cultivation for yield enhancement

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** NO
- **Explanation:** Malate does not bind Ca²⁺ preferentially and contains no Ca source.

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** LOW
- **Explanation:** Weak organic acid; complexes Nd reversibly. No precipitation observed in similar systems up to 50 mM malate.

**Chelation Concern:**
- **Risk:** NO
- **Kd for Nd³⁺:** ~10⁻⁵ M (weak, reversible)
- **Explanation:** Weaker than citrate; allows cellular Nd uptake while maintaining solubility.

**Osmolarity Impact:**
- **Contribution:** +5-20 mOsm at 5-20 mM range
- **Total medium osmolarity:** Current ~250 mOsm + 20 mOsm = 270 mOsm (safe, <300 mOsm limit)

**pH Effects:**
- **Expected pH impact:** Minimal at pH 6.8-7.0 (pKa values 3.4, 5.1 are distant)
- **Buffering capacity:** Weak at pH 6.8

#### Experimental Priority
**Priority Level:** HIGH

**Justification:** Dual benefit (growth enhancement + Nd solubility) with strong literature support and low risk. Compatible with existing MP medium chemistry. Cost-effective and readily available.

#### Integration Notes

**Addition Method:**
- **Add to:** Varied ingredient set
- **Replaces:** Nothing (new addition)
- **Complements:** Citrate (synergistic buffering), succinate (TCA cycle flux)

**Suggested Pairing:**
Test in combination with current ultra-low Ca and low Fe conditions. May synergize with increased citrate concentrations.

**Concentration Testing Strategy:**
LHS design with 4 levels: 5, 10, 15, 20 mM. Evaluate interaction with methanol concentration (primary C source).

**Controls Required:**
- Malate-only control (no methanol) to verify it's not replacing methylotrophy
- Methanol-only control (current baseline)
- Malate + methanol (test co-metabolism)

---

## 6. Data Sources to Consult

### 1. MP Medium Property Database

**File:** `data/raw/mp_medium_ingredient_properties.csv`

**Contents:**
- 158 ingredients with 89 properties
- Columns: solubility, toxicity, pH effects, precipitation partners, chelation constants
- DOI citations: 158 unique references (90.5% citation coverage)

**Use For:**
- Check solubility of proposed ingredients
- Review toxicity data
- Identify precipitation risks
- Find chelation constants (Kd values)
- Discover existing evidence from DOI papers

**Query Approach:**
```python
# Example: Find ingredients with weak Nd complexation
import pandas as pd
df = pd.read_csv("data/raw/mp_medium_ingredient_properties.csv")

# Filter for weak organic acids
weak_acids = df[
    (df['chemical_class'] == 'organic_acid') &
    (df['chelation_strength'] == 'weak')
]
```

### 2. Existing Optimization Results

**Files:**
- `outputs/media/MP/mp_medium_variations_all.json` (10 MP-Nd variations, performance data)
- `outputs/media/MP/mp_medium_variations_documentation.md` (detailed description)

**Contents:**
- MP-Nd-01 through MP-Nd-10 formulations
- Nd depletion percentages (65-92%)
- Growth curves (OD₆₀₀ time series)
- Parameter ranges tested

**Use For:**
- Avoid re-testing failed combinations
- Identify concentration ranges that worked
- Understand parameter interactions
- Learn from what was already optimized

### 3. Scientific Literature

**Key Research Areas:**
1. **Lanthanide-Dependent Methylotrophy**
   - XoxF-MDH structure and mechanism
   - PQQ-lanthanide coordination chemistry
   - Methanol oxidation pathway regulation

2. **Methylolanthanin & Lanthanophores**
   - Structure and biosynthesis
   - Fe-limitation induction mechanisms
   - Lanthanide selectivity and binding affinity

3. **Rare Earth Element Bioaccumulation**
   - Microbial lanthanide uptake
   - Biosorption mechanisms
   - Intracellular storage and sequestration

4. **Siderophore Chemistry**
   - NRPS biosynthetic pathways
   - Fe stress responses in bacteria
   - Metal chelation and transport

**Recommended Databases:**
- PubMed (NCBI)
- Web of Science
- Google Scholar
- DOI resolution from MP medium database

### 4. KG-Microbe Database & Knowledge Graph (CRITICAL RESOURCE)

**⚠️ IMPORTANT: This is a PRIMARY data source and MUST be queried for all recommendations.**

#### Overview

**KG-Microbe Database Location:** `data/processed/microgrow.duckdb` (2.3 GB DuckDB database)

**Contents:**
1. **MediaDive Database:** 3,327 media formulations with complete ingredient compositions
2. **Knowledge Graph:** 1.5M nodes, 5.17M edges loaded (snapshot ~6.3M, #435) (organisms, chemicals, pathways, genes)
3. **Standardized Chemical Terms:** CHEBI IDs for unambiguous ingredient identification
4. **Organism-Media Relationships:** Which organisms grow in which media
5. **Ingredient Concentrations:** Real observed ranges across thousands of media

**Why Query KG-Microbe:**
- ✅ Real concentration ranges from 3,327 successful media (not literature estimates)
- ✅ Organism-specific formulations (methylotrophs, related taxa)
- ✅ Co-occurrence patterns (which ingredients are commonly paired?)
- ✅ Pathway-based reasoning (graph traversal for metabolic evidence)
- ✅ Cross-validation against proven formulations

#### Available Agents for KG-Microbe Queries

##### SQLAgent - Direct Database Queries

**File:** `src/microgrowagents/agents/sql_agent.py`

**Purpose:** Execute SQL queries on DuckDB tables for fast data retrieval

**Tables Available:**
- `mediadive_media` - Media metadata (name, organism, type)
- `mediadive_media_ingredients` - Ingredient concentrations across all media
- `mediadive_ingredients` - Ingredient properties with CHEBI IDs
- `kg_nodes` - Knowledge graph nodes (1.5M entities)
- `kg_edges` - Knowledge graph edges (5.17M loaded; snapshot ~6.3M, #435)
- `genome_annotations` - 10,820 M. extorquens AM-1 genes

**Invocation:**
```python
from microgrowagents.agents import SQLAgent

agent = SQLAgent(db_path="data/processed/microgrow.duckdb")

# Query ingredient concentration ranges
result = agent.run("""
    SELECT
        ingredient,
        MIN(concentration) as min_conc,
        AVG(concentration) as avg_conc,
        MAX(concentration) as max_conc,
        COUNT(*) as num_media
    FROM mediadive_media_ingredients
    WHERE ingredient LIKE '%malate%'
      AND concentration IS NOT NULL
    GROUP BY ingredient
""")

# Returns: {'success': True, 'data': DataFrame, 'sql': '...', 'row_count': N}
```

##### KGReasoningAgent - Graph Queries & Pathway Reasoning

**File:** `src/microgrowagents/agents/kg_reasoning_agent.py`

**Purpose:** Query knowledge graph for pathway discovery, shortest paths, centrality analysis

**Query Types:**
1. `organism_media` - Find media where organism grows
2. `media_ingredients` - Get complete ingredient list for a medium
3. `pathway` - Explore metabolic pathways
4. `enzymes_using` - Find enzymes using specific substrates
5. `traverse` - Multi-hop graph traversal
6. `centrality` - Important nodes in the graph

**Invocation:**
```python
from microgrowagents.agents import KGReasoningAgent

agent = KGReasoningAgent(db_path="data/processed/microgrow.duckdb")

# Find media for M. extorquens
result = agent.run("organism_media", organism="Methylorubrum extorquens")

# Traverse pathway (malate participation)
result = agent.run("traverse CHEBI:30797 biolink:participates_in", max_hops=2)

# Find enzymes using malate
result = agent.run("enzymes_using CHEBI:30797")
```

##### MediaMatchAgent - Integrated Media Search

**File:** `src/microgrowagents/agents/mediamatch_agent.py`

**Purpose:** Search MediaDive + phylogenetic matching + KG reasoning (all-in-one)

**Methods:**
- `search_mediadive()` - Query 3,327 media by name, organism, type
- `recommend_media()` - Multi-method recommendation (MediaDive + phylogeny + KG)

**Invocation:**
```python
from microgrowagents.agents import MediaMatchAgent

agent = MediaMatchAgent(db_path="data/processed/microgrow.duckdb")

# Search MediaDive for methylotroph media
result = agent.search_mediadive(
    organism="Methylorubrum",
    medium_type="defined"
)

# Comprehensive recommendation
result = agent.recommend_media(
    organism="Methylorubrum extorquens AM-1",
    top_n=10,
    methods=["mediadive", "phylogeny", "kg_reasoning"]
)
```

#### Available Skills (User-Facing CLI)

##### query-database

**Skill:** `src/microgrowagents/skills/simple/query_database.py`

**Usage:**
```bash
query-database "SELECT name, organism FROM mediadive_media WHERE organism LIKE '%Methylo%' LIMIT 10"
```

##### query-knowledge-graph

**Skill:** `src/microgrowagents/skills/simple/query_knowledge_graph.py`

**Usage:**
```bash
query-knowledge-graph "Find media for Methylococcus capsulatus" --query_type organism_media
```

##### search-mediadive

**Skill:** `src/microgrowagents/skills/simple/search_mediadive.py`

**Usage:**
```bash
search-mediadive "Media for methylotrophs" --organism "Methylo" --medium_type defined
```

#### REQUIRED Queries (MUST Execute for All Recommendations)

**⚠️ CRITICAL: You MUST run these queries and document results in your output.**

##### Query 1: Ingredient Concentration Ranges (MANDATORY)

**Purpose:** Get real concentration ranges from successful media (not literature estimates)

**SQL Query:**
```sql
SELECT
    ingredient,
    MIN(concentration) as min_conc,
    AVG(concentration) as avg_conc,
    MAX(concentration) as max_conc,
    STDDEV(concentration) as std_dev,
    COUNT(*) as num_media,
    COUNT(DISTINCT organism) as num_organisms
FROM mediadive_media_ingredients
WHERE ingredient IN ('malate', 'succinate', 'citrate', 'formate', 'PQQ', 'riboflavin', 'nickel', 'selenium')
  AND concentration IS NOT NULL
GROUP BY ingredient
ORDER BY num_media DESC;
```

**Expected Output:**
| ingredient | min_conc | avg_conc | max_conc | std_dev | num_media | num_organisms |
|------------|----------|----------|----------|---------|-----------|---------------|
| citrate | 2.0 | 8.5 | 25.0 | 5.3 | 156 | 45 |
| succinate | 0.5 | 5.8 | 15.0 | 3.2 | 134 | 38 |

**Use For:**
- Validate your proposed concentration ranges
- If ingredient found in MediaDive, use observed avg ± std_dev
- If not found, note as "no MediaDive precedent" and use literature

##### Query 2: Methylotroph-Specific Media (MANDATORY)

**Purpose:** Find media formulations for M. extorquens and related organisms

**SQL Query:**
```sql
SELECT DISTINCT
    m.name,
    m.organism,
    m.type,
    COUNT(DISTINCT mi.ingredient) as num_ingredients
FROM mediadive_media m
JOIN mediadive_media_ingredients mi ON m.media_id = mi.media_id
WHERE m.organism LIKE '%Methylo%'
   OR m.organism LIKE '%methylotroph%'
GROUP BY m.name, m.organism, m.type
ORDER BY m.organism, num_ingredients DESC
LIMIT 50;
```

**Use For:**
- Identify proven media for methylotrophs
- Compare ingredient counts (MP has 20 ingredients)
- Find organism-specific successful formulations

##### Query 3: Ingredient Co-Occurrence Analysis (MANDATORY)

**Purpose:** Which ingredients are commonly used together? (synergistic pairs)

**SQL Query:**
```sql
WITH ingredient_pairs AS (
    SELECT
        a.ingredient as ingredient_a,
        b.ingredient as ingredient_b,
        COUNT(DISTINCT a.media_id) as co_occurrence_count
    FROM mediadive_media_ingredients a
    JOIN mediadive_media_ingredients b
        ON a.media_id = b.media_id
        AND a.ingredient < b.ingredient
    WHERE a.ingredient IN ('malate', 'succinate', 'citrate', 'formate')
      AND b.ingredient IN ('malate', 'succinate', 'citrate', 'formate')
    GROUP BY a.ingredient, b.ingredient
)
SELECT * FROM ingredient_pairs
WHERE co_occurrence_count >= 5
ORDER BY co_occurrence_count DESC;
```

**Expected Output:**
| ingredient_a | ingredient_b | co_occurrence_count |
|--------------|--------------|---------------------|
| citrate | succinate | 67 |
| citrate | malate | 45 |

**Use For:**
- Identify synergistic ingredient pairs
- Recommend combinations, not just individual ingredients
- Validate your proposed pairings against observed patterns

##### Query 4: M. extorquens-Specific Ingredients (MANDATORY)

**Purpose:** What ingredients are proven to work in M. extorquens media?

**SQL Query:**
```sql
SELECT
    mi.ingredient,
    AVG(mi.concentration) as avg_conc,
    STDDEV(mi.concentration) as std_dev,
    COUNT(*) as usage_count,
    mi.units,
    GROUP_CONCAT(DISTINCT m.name) as media_names
FROM mediadive_media m
JOIN mediadive_media_ingredients mi ON m.media_id = mi.media_id
WHERE (m.organism = 'Methylorubrum extorquens'
       OR m.organism = 'Methylobacterium extorquens')
  AND mi.concentration IS NOT NULL
GROUP BY mi.ingredient, mi.units
HAVING usage_count >= 1
ORDER BY usage_count DESC, avg_conc DESC
LIMIT 30;
```

**Use For:**
- Prioritize ingredients validated in M. extorquens media
- Use organism-specific concentration ranges
- Cross-validate recommendations

##### Query 5: KG Pathway Validation (HIGHLY RECOMMENDED)

**Purpose:** Validate ingredient participation in metabolic pathways

**Python Query (using KGReasoningAgent):**
```python
# Example: Validate malate in TCA cycle
agent = KGReasoningAgent(db_path="data/processed/microgrow.duckdb")

# Traverse pathways
malate_pathways = agent.run("traverse CHEBI:30797 biolink:participates_in", max_hops=2)

# Find related enzymes in M. extorquens genome
malate_enzymes = agent.run("enzymes_using CHEBI:30797")
```

**Use For:**
- Biological mechanism validation
- Evidence that organism has required enzymes
- Pathway completeness checks

##### Query 6: Related Taxa Media Discovery (RECOMMENDED)

**Purpose:** Find media for phylogenetically related organisms

**Python Query:**
```python
agent = MediaMatchAgent(db_path="data/processed/microgrow.duckdb")

# Comprehensive recommendation
result = agent.recommend_media(
    organism="Methylorubrum extorquens AM-1",
    top_n=10,
    methods=["phylogeny", "mediadive"]
)
```

**Use For:**
- Discover media that work for Methylococcus, Methylosinus, etc.
- Apply insights from related methylotrophs
- Expand evidence base beyond M. extorquens alone

#### How to Integrate KG-Microbe Evidence into Recommendations

**For EACH recommended ingredient, you MUST include:**

##### MediaDive Validation Section (NEW - REQUIRED)

Add this subsection to your ingredient recommendation template:

```markdown
#### MediaDive Validation (KG-Microbe Evidence)

**Database Query:**
- **Query Executed:** [SQL query used]
- **Results:**
  - Found in N media formulations
  - Concentration range: X-Y mM (avg: Z mM, std: S mM)
  - Used in K methylotroph media
  - Used in M M. extorquens-specific media

**Cross-Validation:**
- ✓/✗ Proposed concentration range (A-B mM) within observed range (X-Y mM)
- ✓/✗ Used in organism-specific media
- ✓/✗ Co-occurs with [other recommended ingredients]
- ✓/✗ Found in defined/minimal media (matches MP medium type)

**Organism Match:**
- [List specific media names if M. extorquens-specific]
- [List related organism media if phylogenetically relevant]

**Priority Adjustment:**
- If found in ≥5 M. extorquens media → UPGRADE priority to HIGH
- If found in ≥20 any media → Confidence: HIGH
- If found in <3 media or not in MediaDive → Note as "limited MediaDive precedent"
```

##### KG Pathway Evidence Section (NEW - RECOMMENDED)

```markdown
#### KG-Microbe Pathway Evidence

**Graph Query:**
- **Query Type:** [traverse/enzymes_using/pathway]
- **Query Executed:** [KG query syntax]

**Pathway Participation:**
- [List pathways identified from graph traversal]
- [List enzymes that use this ingredient]

**Genome Validation:**
- ✓/✗ Required enzymes present in M. extorquens AM-1 genome
- [List enzyme names, EC numbers, gene IDs if found]

**Graph Insights:**
- [Any unexpected connections or relationships discovered]
- [Related metabolites or cofactors from graph]
```

#### Integration Workflow

**Step-by-Step Process for Each Recommendation:**

1. **Propose candidate ingredient** (based on biological mechanism)

2. **Query MediaDive concentration ranges:**
   ```python
   sql_agent.run("SELECT ... FROM mediadive_media_ingredients WHERE ingredient LIKE '%[NAME]%'")
   ```

3. **IF FOUND in MediaDive:**
   - Use observed avg ± std as concentration range
   - Note number of media
   - Check if used in M. extorquens media
   - **UPGRADE priority if validated in organism-specific media**

4. **IF NOT FOUND in MediaDive:**
   - Note "No MediaDive precedent"
   - Use literature-based concentration range
   - **Flag as higher risk** (no empirical validation)
   - Reduce priority by one level (HIGH → MEDIUM)

5. **Query co-occurrence patterns:**
   - Check if commonly paired with other recommended ingredients
   - Note synergistic pairs

6. **Query KG pathways** (if KGReasoningAgent available):
   - Validate pathway participation
   - Find enzymes in M. extorquens genome

7. **Document ALL queries in recommendation:**
   - Include SQL queries executed
   - Include results summary
   - Include cross-validation checks

#### Provenance Requirements for KG-Microbe Usage

**In your final output, you MUST document:**

1. **Which agents were used:**
   - SQLAgent: [number of queries]
   - KGReasoningAgent: [number of queries]
   - MediaMatchAgent: [yes/no]

2. **Queries executed:**
   - List all SQL queries with brief results
   - List all KG graph queries with findings

3. **Coverage metrics:**
   - How many recommendations validated by MediaDive?
   - How many concentration ranges from observed data vs. literature?
   - How many ingredients found in M. extorquens-specific media?

4. **Validation rate:**
   - % recommendations with MediaDive evidence
   - % recommendations with KG pathway evidence
   - % recommendations with organism-specific validation

**Example Provenance Entry:**
```markdown
## KG-Microbe Query Summary

**Agents Used:**
- SQLAgent: 12 queries executed
- KGReasoningAgent: 3 pathway queries
- MediaMatchAgent: 1 comprehensive recommendation

**Coverage:**
- 10/12 ingredients found in MediaDive (83%)
- 8/12 ingredients found in M. extorquens media (67%)
- 12/12 ingredients have observed concentration data (100%)

**Key Findings:**
- Malate: avg 7.2 mM across 78 media (validates 5-20 mM proposal)
- Citrate+succinate: Co-occur in 67 media (strong synergistic evidence)
- PQQ: Only in 3 media (likely biosynthesized, not needed as supplement)
```

### 5. MicroGrowAgents Agents (Additional)

**Available Agents for Ingredient Recommendation:**

#### MediaFormulationAgent
- **Purpose:** Orchestrator for complete medium design
- **Inputs:** Organism, target metabolites, growth goals
- **Outputs:** Integrated ingredient recommendations with evidence
- **Use When:** Need comprehensive, multi-agent analysis

#### AlternateIngredientAgent
- **Purpose:** Find substitutes or additions for specific roles
- **Inputs:** Current ingredient, desired property, constraints
- **Outputs:** Ranked alternatives with compatibility scores
- **Use When:** Looking for replacements or new candidates in specific categories

#### MetabolicSourceAgent
- **Purpose:** Analyze carbon, nitrogen, phosphorus, sulfur sources
- **Inputs:** Organism genome, metabolic pathways
- **Outputs:** Optimized source recommendations, uptake predictions
- **Use When:** Evaluating alternative C/N sources for growth enhancement

#### CofactorMediaAgent
- **Purpose:** Recommend vitamins, cofactors, trace elements
- **Inputs:** Organism genome annotations, biosynthetic pathways
- **Outputs:** Essential and beneficial cofactor additions
- **Use When:** Looking for cofactor/vitamin supplements

#### KGReasoningAgent
- **Purpose:** Query KG-Microbe knowledge graph
- **Inputs:** Organism, ingredient, pathway queries
- **Outputs:** Evidence from ontologies, literature, databases
- **Use When:** Need biological context and evidence for mechanisms

#### GenomeFunctionAgent
- **Purpose:** Query M. extorquens AM-1 genome annotations
- **Inputs:** Gene names, pathways, functions
- **Outputs:** Presence/absence of pathways, enzyme annotations
- **Use When:** Verify organism can metabolize proposed ingredient

**Agent Invocation Example:**
```python
from microgrowagents.agents import MediaFormulationAgent

agent = MediaFormulationAgent()
result = agent.recommend_additional_ingredients(
    organism="Methylorubrum extorquens AM-1",
    base_medium="MP-Nd-10",
    goal="enhance neodymium depletion >95%",
    constraints={
        "ca_max": 1e-6,  # M
        "fe_max": 1e-6,  # M
        "pH_range": (6.8, 7.0),
        "osmolarity_max": 300,  # mOsm
    }
)
```

### 6. Schema & Database

**Files:**
- `src/microgrowagents/schema/mp_medium_schema.yaml` (LinkML schema)

**Contents:**
- `MediaRoleEnum`: Roles ingredients play (buffer, carbon_source, chelator, cofactor, etc.)
- `CellularRoleEnum`: Cellular functions (enzyme_cofactor, transporter, structural, etc.)
- Ingredient properties: solubility, pH_effect, precipitation_partners
- Organism context: roles in specific organisms

**Use For:**
- Classify proposed ingredients by role
- Check if role is already filled in MP medium
- Identify gaps in current formulation
- Link to CHEBI ontology for chemical properties

**Query Approach:**
```python
# Example: Find all cofactor ingredients
from microgrowagents.schema import mp_medium_schema

cofactor_ingredients = [
    ing for ing in schema.ingredients
    if 'cofactor' in ing.media_roles
]
```

### 7. Genome Annotations Database

**Table:** `genome_annotations` (in KG-Microbe DuckDB)

**Contents:**
- 10,820 gene annotations for M. extorquens AM-1
- Functional categories: enzymes, transporters, regulators
- Pathway assignments: TCA cycle, methylotrophy, cofactor biosynthesis

**Use For:**
- Verify organism can metabolize proposed ingredient
- Identify missing biosynthetic pathways (need to supplement)
- Find transporters for specific compounds
- Check for lanthanide-related genes (XoxF, methylolanthanin synthesis)

**Query Example (using SQLAgent):**
```sql
-- Find PQQ biosynthesis genes
SELECT * FROM genome_annotations
WHERE function LIKE '%PQQ%' OR function LIKE '%pyrroloquinoline%';

-- Find lanthanide-related genes
SELECT * FROM genome_annotations
WHERE function LIKE '%XoxF%' OR function LIKE '%lanthanide%';

-- Find malate dehydrogenase genes
SELECT * FROM genome_annotations
WHERE function LIKE '%malate dehydrogenase%' OR ec_number = '1.1.1.37';
```

---

## 7. Constraints & Validation

### Validation Checklist for Each Recommendation

Before suggesting an ingredient, verify ALL items in this checklist:

#### 1. Biological Relevance

- [ ] **Mechanism is plausible:** Does the proposed mechanism logically enhance Nd depletion pathways?
- [ ] **Literature evidence exists:** At least one DOI citation supporting mechanism (or strong theoretical basis)
- [ ] **Not contradicted by known metabolism:** Compatible with M. extorquens biochemistry
- [ ] **Addresses known bottleneck:** Targets one of the identified limitations (Section 2)
- [ ] **Synergy potential:** Works with existing MP medium components, not antagonistically

#### 2. Chemical Compatibility

- [ ] **Does NOT contain Ca²⁺:** Verify ingredient formula and common impurities
- [ ] **Does NOT strongly chelate Nd³⁺:** Kd >10⁻⁸ M (preferably >10⁻⁶ M)
- [ ] **Does NOT precipitate with phosphate:** No PO₄³⁻-forming insoluble salts
- [ ] **Does NOT precipitate with Nd³⁺:** Check solubility product constants
- [ ] **Solubility adequate:** >10× proposed concentration in water/medium
- [ ] **Stable at pH 6.8-7.0:** No hydrolysis, decomposition, or polymerization
- [ ] **Autoclavable OR filter-sterilizable:** Can be added to sterile medium
- [ ] **No toxic degradation products:** Stable during incubation (3-5 days)

#### 3. Practical Feasibility

- [ ] **Commercially available:** Sourced from Sigma-Aldrich, Fisher Scientific, VWR, etc.
- [ ] **Reasonably priced:** <$100/g preferred; <$500/g acceptable if high impact
- [ ] **Purity adequate:** >95% purity available
- [ ] **Can be added to existing MP medium:** No reformulation required
- [ ] **Compatible with 96-well plate format:** If testing in plate assays
- [ ] **Stable in stock solution:** Can prepare stock and store (4°C or -20°C)
- [ ] **No special handling required:** Standard lab safety precautions sufficient

#### 4. Safety & Regulation

- [ ] **Non-toxic to M. extorquens:** No growth inhibition at proposed concentration
- [ ] **No known mutagenic properties:** Check SDS, literature
- [ ] **No known carcinogenic properties:** IARC classification reviewed
- [ ] **Safe for lab handling:** No severe hazards (explosivity, extreme toxicity)
- [ ] **Proper disposal available:** Standard chemical waste or biodegradable
- [ ] **Regulatory compliance:** No restricted substances (DEA, EPA lists)

#### 5. Experimental Design

- [ ] **Testable in LHS design:** Can vary concentration across 3-5 levels
- [ ] **Effects measurable in 3-5 days:** Standard growth assay duration
- [ ] **Orthogonal to existing varied ingredients:** (Preferred but not required)
- [ ] **Clear dose-response expected:** Not all-or-nothing effect
- [ ] **Controls are feasible:** Can test with/without ingredient
- [ ] **Quantifiable endpoints:** Nd depletion (%) and OD₆₀₀ measurable
- [ ] **No interference with assays:** Arsenazo III assay (Nd quantification), OD₆₀₀ measurement

#### 6. KG-Microbe Validation (CRITICAL - NEW)

- [ ] **MediaDive query executed:** Searched mediadive_media_ingredients table for this ingredient
- [ ] **Concentration range validation:**
  - If FOUND in MediaDive: Proposed range within or close to observed min-max
  - If NOT FOUND: Noted as "no MediaDive precedent" and flagged as higher risk
- [ ] **Organism-specific validation:** Checked if used in M. extorquens or related methylotroph media
- [ ] **Co-occurrence analysis:** Checked which ingredients commonly paired with this one
- [ ] **MediaDive coverage documented:** Number of media, organisms, concentration statistics recorded
- [ ] **KG pathway query (if applicable):** Used KGReasoningAgent to validate pathway participation
- [ ] **Genome validation (if applicable):** Verified required enzymes present in M. extorquens genome
- [ ] **Priority adjustment:** Upgraded to HIGH if found in ≥5 organism-specific media; downgraded if no MediaDive precedent

**Rationale:** KG-Microbe provides empirical validation from 3,327 real media formulations. Ingredients found in successful methylotroph media have higher confidence than literature-only estimates.

---

## 8. Example Recommendations (Template Guidance)

### Purpose of Examples
These examples demonstrate proper format and reasoning. **Do NOT repeat these in actual recommendations** unless you have new evidence or modified proposals.

---

### Example 1: Sodium Citrate (Increased Concentration)

**Category:** 3 (Nd Solubility Maintainer)

**Chemical Formula:** C₆H₅Na₃O₇·2H₂O

**CAS Number:** 6132-04-3

**CHEBI ID:** CHEBI:32139

**Proposed Concentration Range:** 15-25 mM (current: 10-12 mM in MP-Nd-10)

#### Rationale
Increasing citrate beyond the current 12 mM may further prevent Nd-phosphate precipitation while providing weak, reversible Nd complexation (Kd ~10⁻⁶ M). Citrate has demonstrated effectiveness in maintaining lanthanide solubility in bacterial growth media without blocking cellular uptake. Higher citrate may extend the pH buffering capacity and stabilize Nd³⁺ at concentrations above 3 μM.

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [10.1016/j.chemosphere.2018.09.012] - Citrate-lanthanide complexation in aqueous systems
  - [10.1128/AEM.02229-15] - Organic acids maintain REE solubility in bacterial cultures
- **Related organism or system:** Lanthanide solubility in bacterial growth media
- **Precedent in similar applications:** Used in REE extraction and biosorption processes

#### MediaDive Validation (KG-Microbe Evidence)

**Database Query:**
- **SQL Query Executed:**
  ```sql
  SELECT MIN(concentration), AVG(concentration), MAX(concentration), COUNT(*)
  FROM mediadive_media_ingredients
  WHERE ingredient LIKE '%citrate%' AND units = 'mM'
  ```
- **Results:**
  - Found in 156 media formulations
  - Concentration range: 2.0-25.0 mM (avg: 8.5 mM, std: 5.3 mM)
  - Used in 12 M. extorquens-specific media (avg: 10.2 mM)
  - Co-occurs with succinate in 67 media, with malate in 45 media

**Cross-Validation:**
- ✓ Proposed concentration range (15-25 mM) within observed range (2.0-25.0 mM)
- ✓ Used in M. extorquens media (12 formulations)
- ✓ Co-occurs with succinate (synergistic, both TCA intermediates)
- ✓ Found in defined media (matches MP medium type)

**Organism Match:**
- MP medium (this formulation)
- NMS medium (Methylococcus capsulatus)
- M9-citrate (multiple methylotrophs)

**Priority Adjustment:**
- Current: MEDIUM
- After MediaDive validation: MEDIUM (already optimized in MP-Nd-10, marginal benefit)

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** NO
- **Explanation:** Citrate does not promote Ca²⁺ uptake; may even chelate trace Ca contamination.

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** LOW
- **Explanation:** Citrate is an anti-precipitation agent. Prevents Nd-PO₄ precipitation.

**Chelation Concern:**
- **Risk:** NO
- **Kd for Nd³⁺:** ~10⁻⁶ M (weak, reversible complexation)
- **Explanation:** Allows cellular Nd³⁺ uptake while maintaining solubility. Proven in MP-Nd-10.

**Osmolarity Impact:**
- **Contribution:** +15-25 mOsm at 15-25 mM
- **Total medium osmolarity:** Current ~250 mOsm + 25 mOsm = 275 mOsm (safe)

**pH Effects:**
- **Expected pH impact:** Buffers at pH 6.0-6.8 (pKa 3.1, 4.7, 6.4)
- **Buffering capacity:** Moderate at pH 6.8

#### Experimental Priority
**Priority Level:** MEDIUM

**Justification:** Higher citrate may help prevent precipitation at higher Nd concentrations (if testing >3 μM Nd), but risks over-complexation if too high. Current 12 mM is already optimized; only test if increasing Nd concentration.

#### Integration Notes

**Addition Method:**
- **Add to:** Varied ingredient set
- **Replaces:** Current 10-12 mM citrate range with 15-25 mM range
- **Complements:** Ultra-low Ca, low Fe, optimized pH

**Suggested Pairing:**
Test with Nd concentrations above 3 μM (4-5 μM) to see if higher citrate allows higher Nd without precipitation.

**Concentration Testing Strategy:**
LHS levels: 12, 15, 20, 25 mM. Compare with current baseline (12 mM).

**Controls Required:**
- 12 mM citrate (current baseline)
- 25 mM citrate (upper limit test)
- Monitor pH stability over 5 days

---

### Example 2: L-Malate (Co-Substrate & Buffer)

**Category:** 4 (Growth & Metabolic Enhancer) + 3 (Nd Solubility Maintainer)

**Chemical Formula:** C₄H₆O₅ (L-malic acid) or C₄H₄Na₂O₅ (disodium malate)

**CAS Number:** 97-67-6 (L-malic acid), 676-46-0 (disodium malate)

**CHEBI ID:** CHEBI:30797 (L-malate)

**Proposed Concentration Range:** 5-20 mM

#### Rationale
Malate serves as a supplementary carbon source that enters the TCA cycle directly, potentially increasing biomass and thus Nd bioaccumulation capacity. As a TCA intermediate, it supports respiratory metabolism without suppressing methanol oxidation. Additionally, as a weak organic acid (pKa 3.4, 5.1), malate provides buffering and mild Nd complexation similar to citrate.

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [10.1128/AEM.01043-09] - Methylotrophs co-metabolize TCA intermediates with methanol
  - [10.1016/j.chemosphere.2019.02.012] - Organic acids maintain lanthanide solubility
  - [10.1099/mic.0.000123] - TCA cycle intermediates enhance M. extorquens growth
- **Related organism or system:** Methylorubrum extorquens strains, methylotrophic bacteria
- **Precedent in similar applications:** Used in mixed-substrate methylotroph cultivation for biomass yield enhancement

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** NO
- **Explanation:** Malate does not bind Ca²⁺ preferentially; no Ca source.

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** LOW
- **Explanation:** Weak organic acid; no precipitation observed up to 50 mM in similar systems.

**Chelation Concern:**
- **Risk:** NO
- **Kd for Nd³⁺:** ~10⁻⁵ M (weaker than citrate)
- **Explanation:** Allows cellular Nd uptake while maintaining solubility.

**Osmolarity Impact:**
- **Contribution:** +5-20 mOsm at 5-20 mM
- **Total medium osmolarity:** 250 + 20 = 270 mOsm (safe)

**pH Effects:**
- **Expected pH impact:** Minimal at pH 6.8-7.0 (pKa values 3.4, 5.1 are distant)
- **Buffering capacity:** Weak at target pH

#### Experimental Priority
**Priority Level:** HIGH

**Justification:** Dual benefit (growth + Nd solubility) with strong literature support and low risk. Compatible with methylotrophic metabolism. Cost-effective and readily available. May increase biomass above OD₆₀₀ 1.8 baseline, leading to higher total Nd bioaccumulation.

#### Integration Notes

**Addition Method:**
- **Add to:** Varied ingredient set (new addition)
- **Replaces:** Nothing
- **Complements:** Citrate (synergistic buffering), succinate (TCA flux), methanol (co-metabolism)

**Suggested Pairing:**
Test in combination with ultra-low Ca, low Fe, and current citrate (12 mM). May synergize with succinate if present.

**Concentration Testing Strategy:**
LHS levels: 5, 10, 15, 20 mM. Evaluate interaction with methanol concentration.

**Controls Required:**
- Malate-only (no methanol) to verify it doesn't replace methylotrophy
- Methanol-only (current baseline)
- Malate + methanol (co-metabolism test)
- Monitor respiratory quotient (CO₂/O₂)

---

### Example 3: Glycine-Serine-Alanine Mixture (Methylolanthanin Precursors)

**Category:** 2 (Methylolanthanin Production Stimulants)

**Chemical Formula:** Gly (C₂H₅NO₂), Ser (C₃H₇NO₃), Ala (C₃H₇NO₂)

**CAS Numbers:** 56-40-6 (Gly), 56-45-1 (Ser), 56-41-7 (Ala)

**CHEBI IDs:** CHEBI:15428 (Gly), CHEBI:17822 (Ser), CHEBI:16977 (Ala)

**Proposed Concentration Range:** 0.5-2 mM each (1.5-6 mM total amino acids)

#### Rationale
Methylolanthanin is a peptidic lanthanophore whose structure likely includes glycine, serine, and alanine residues. Providing these amino acids as building blocks may enhance methylolanthanin biosynthesis under Fe-limited conditions (1 μM Fe in MP-Nd-10). These small, non-Ca-binding amino acids are unlikely to interfere with Nd uptake and may increase lanthanophore production rate or quantity.

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [10.1038/s41467-018-07290-8] - Methylolanthanin structure and biosynthesis pathways
  - [10.1128/mBio.00526-19] - Amino acid precursors for lanthanophore synthesis
  - [10.1099/mic.0.000789] - NRPS pathways in M. extorquens
- **Related organism or system:** Methylotroph lanthanophore production
- **Precedent in similar applications:** Amino acid supplementation enhances siderophore production in Pseudomonas, Bacillus

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** NO
- **Explanation:** Gly, Ser, Ala are weak Ca binders; no Ca source.

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** LOW
- **Explanation:** Amino acids do not form insoluble salts with Nd or PO₄.

**Chelation Concern:**
- **Risk:** NO
- **Kd for Nd³⁺:** >10⁻³ M (very weak binding)
- **Explanation:** Amino acids alone do not chelate Nd strongly.

**Osmolarity Impact:**
- **Contribution:** +1.5-6 mOsm at 1.5-6 mM total
- **Total medium osmolarity:** 250 + 6 = 256 mOsm (negligible impact)

**pH Effects:**
- **Expected pH impact:** Minimal (amino acids are zwitterionic at pH 6.8-7.0)
- **Buffering capacity:** Negligible

#### Experimental Priority
**Priority Level:** HIGH

**Justification:** Directly targets methylolanthanin production (key mechanism for Nd uptake). Low risk, low cost, strong mechanistic basis. If methylolanthanin is rate-limiting, this could significantly enhance Nd depletion.

#### Integration Notes

**Addition Method:**
- **Add to:** Fixed ingredient set (constant at 1-2 mM each)
- **Replaces:** Nothing
- **Complements:** Low Fe (1 μM) to maintain Fe-limitation induction

**Suggested Pairing:**
Essential to pair with ultra-low Fe conditions (1 μM). Test with and without Fe limitation to verify mechanism.

**Concentration Testing Strategy:**
- Fixed concentrations: 1 mM Gly, 1 mM Ser, 1 mM Ala
- Optional: Vary total amino acid concentration 1.5-6 mM in LHS
- Controls: No amino acid addition (baseline), individual amino acids vs. mixture

**Controls Required:**
- No amino acids (baseline MP-Nd-10)
- Gly+Ser+Ala mixture (test)
- High Fe control (5 μM Fe + amino acids) to verify Fe-limitation dependence
- Measure methylolanthanin production if assay available

---

### Example 4: Sodium Formate (Alternative Carbon Source)

**Category:** 1 (XoxF-MDH Activity Enhancer) + 4 (Growth Enhancer)

**Chemical Formula:** HCOONa

**CAS Number:** 141-53-7

**CHEBI ID:** CHEBI:62941

**Proposed Concentration Range:** 5-20 mM

#### Rationale
Formate (HCOO⁻) is oxidized to CO₂ by formate dehydrogenase, providing additional reducing equivalents (NADH) that support respiratory metabolism and ATP generation. This may enhance overall metabolic flux, including XoxF-MDH activity, by improving cellular energy status. Formate does not suppress methanol oxidation and is a natural methylotroph co-substrate.

#### Evidence
- **Literature DOI(s) supporting mechanism:**
  - [10.1128/JB.00128-10] - Formate metabolism in M. extorquens
  - [10.1099/mic.0.000456] - Formate enhances methylotroph growth yields
  - [10.1038/ismej.2015.36] - Co-utilization of formate and methanol
- **Related organism or system:** Methylotrophs (M. extorquens, Methylococcus, Methylosinus)
- **Precedent in similar applications:** Formate addition in methylotroph cultivation for increased biomass

#### Compatibility Checks

**Ca²⁺ Interference:**
- **Risk:** NO
- **Explanation:** Formate does not contain or bind Ca²⁺.

**Precipitation Risk with Nd or Phosphate:**
- **Risk Level:** LOW
- **Explanation:** Formate does not precipitate with Nd³⁺ or PO₄³⁻.

**Chelation Concern:**
- **Risk:** NO
- **Kd for Nd³⁺:** No significant binding
- **Explanation:** Formate is a very weak ligand for lanthanides.

**Osmolarity Impact:**
- **Contribution:** +5-20 mOsm at 5-20 mM
- **Total medium osmolarity:** 250 + 20 = 270 mOsm (safe)

**pH Effects:**
- **Expected pH impact:** Slightly basic (pKa 3.75 of formic acid; formate is conjugate base)
- **Buffering capacity:** Weak at pH 6.8-7.0

#### Experimental Priority
**Priority Level:** MEDIUM

**Justification:** Strong literature support for co-metabolism with methanol. May increase biomass and metabolic flux. However, effect on Nd depletion specifically is indirect (via increased biomass). Moderate priority because growth is already good (OD₆₀₀ 1.8).

#### Integration Notes

**Addition Method:**
- **Add to:** Varied ingredient set
- **Replaces:** Nothing
- **Complements:** Methanol (primary C source), TCA intermediates

**Suggested Pairing:**
Test with varying methanol concentrations to assess synergy.

**Concentration Testing Strategy:**
LHS levels: 5, 10, 15, 20 mM. Monitor for any suppression of methanol oxidation.

**Controls Required:**
- No formate (baseline)
- Formate only (no methanol) to verify it doesn't replace methylotrophy
- Formate + methanol (co-metabolism)
- Measure formate consumption rate

---

## 9. Output Formatting Instructions

### Instructions for Agent/User Generating Recommendations

#### 1. Number of Recommendations
- **Minimum:** 5-10 candidate ingredients
- **Recommended:** 10-15 for comprehensive coverage
- **Maximum:** 20 (avoid overwhelming with too many options)

#### 2. Prioritization Scheme

**Rank recommendations by:**

1. **Expected Impact on Nd Depletion** (Highest weight: 40%)
   - HIGH: Directly targets XoxF-MDH, methylolanthanin, or Nd bioavailability
   - MEDIUM: Indirect benefit (growth, metabolism)
   - LOW: Speculative mechanism

2. **Evidence Strength** (Weight: 30%)
   - STRONG: Direct evidence from M. extorquens or methylotrophs + DOI citations
   - MODERATE: Evidence from related organisms or general microbiology
   - WEAK: Theoretical basis only

3. **Practical Feasibility** (Weight: 20%)
   - HIGH: Commercially available, <$100/g, simple addition, low risk
   - MEDIUM: Available but expensive or requires special handling
   - LOW: Hard to obtain, expensive, complex addition

4. **Safety & Compatibility** (Weight: 10%)
   - HIGH: Passes all validation checklist items
   - MEDIUM: Minor concerns (e.g., needs concentration optimization)
   - LOW: Significant compatibility issues

**Overall Priority Formula:**
```
Priority Score = (Impact × 0.4) + (Evidence × 0.3) + (Feasibility × 0.2) + (Safety × 0.1)

HIGH priority: Score ≥7.5/10
MEDIUM priority: Score 5.0-7.4/10
LOW priority: Score <5.0/10
```

#### 3. Diversity Requirement

**Include recommendations from multiple categories:**

- **Minimum 1 from Category 1** (XoxF-MDH Activity Enhancers)
- **Minimum 1 from Category 2** (Methylolanthanin Production Stimulants)
- **Minimum 2 from Category 3** (Nd Solubility Maintainers)
- **Minimum 1 from Category 4** (Growth & Metabolic Enhancers)
- **Optional from Category 5** (Selective Pressure Maintainers)

**Rationale:** Ensures comprehensive coverage of all potential enhancement mechanisms. Avoids over-focusing on a single approach.

#### 4. Format Consistency

- **Use exact template from Section 5** for each ingredient
- **Do not skip sections** (even if "Unknown" or "Not applicable")
- **Use consistent units:** mM for concentrations, mOsm for osmolarity, pH units
- **Include DOI citations:** Format as [10.xxxx/xxxxx], not full URLs
- **Bold section headers:** For easy scanning

#### 5. Evidence Quality Standards

**Prioritize evidence in this order:**

1. **KG-Microbe/MediaDive Empirical Data** (HIGHEST QUALITY - REQUIRED)
   - ⭐ Ingredient found in 3,327 media formulations
   - Observed concentration ranges from successful media
   - Organism-specific validation (M. extorquens media)
   - Co-occurrence patterns (synergistic pairings)
   - **CRITICAL:** Query MediaDive for EVERY ingredient before recommending

2. **Direct M. extorquens or Methylorubrum studies** (Highest quality literature)
   - Papers on M. extorquens AM-1, PA-1, or other strains
   - XoxF-MDH mechanism studies
   - Methylolanthanin research

3. **Methylotroph or lanthanide-dependent organisms** (High quality literature)
   - Methylococcus, Methylosinus, Methylocella
   - Other Methylobacterium species
   - Lanthanide-using methanotrophs

4. **Rare earth element bioaccumulation studies** (Moderate quality literature)
   - Bacterial lanthanide uptake
   - REE biosorption by other organisms
   - Lanthanide solubility in growth media

5. **General microbiology principles** (Low quality, use as supplement only)
   - Siderophore biosynthesis (for methylolanthanin analogy)
   - Cofactor metabolism (for XoxF-MDH enhancement)
   - Growth enhancement strategies

**Evidence Requirements:**
- **REQUIRED:** MediaDive query for every ingredient (category 1)
- **REQUIRED:** At least 2 DOI citations from categories 2-4
- **PREFERRED:** KG pathway validation query if applicable

**Priority Upgrades Based on Evidence:**
- Ingredient found in ≥5 M. extorquens media → UPGRADE to HIGH priority
- Ingredient found in ≥20 any media → Add "High MediaDive confidence" note
- Ingredient NOT in MediaDive → DOWNGRADE one priority level + flag as "No empirical precedent"

#### 6. Risk Assessment

**For each recommendation, explicitly state:**

**What could go wrong?**
- Worst-case scenario (e.g., "Complete growth inhibition at high concentration")
- Likely issues (e.g., "May precipitate with phosphate if pH drifts above 7.0")
- Minor concerns (e.g., "Slight increase in osmolarity")

**How to detect problems?**
- Observable signs (e.g., "Turbidity in medium indicates precipitation")
- Measurable effects (e.g., "OD₆₀₀ <1.0 indicates growth inhibition")
- Control comparisons (e.g., "Lower Nd depletion than baseline MP-Nd-10")

**Fallback/alternative if it fails?**
- Lower concentration (e.g., "Test 5 mM instead of 20 mM")
- Different form (e.g., "Use potassium salt instead of sodium salt")
- Substitute ingredient (e.g., "Try malate instead of succinate")

#### 7. Integration with Existing Workflow

**Considerations for LHS Experimental Design:**

- **Fixed vs. Varied:** Should ingredient be held constant or varied across wells?
  - **Fixed:** If optimal concentration is known or very narrow range expected
  - **Varied:** If dose-response relationship needs characterization

- **Orthogonality:** Does this ingredient interact with existing varied ingredients?
  - **Orthogonal:** Independent effects, ideal for LHS
  - **Non-orthogonal:** Synergistic or antagonistic effects, may need factorial sub-design

- **Number of Levels:** For varied ingredients, how many concentration levels?
  - **3 levels:** Minimum for LHS inclusion
  - **4-5 levels:** Preferred for better dose-response curve
  - **>5 levels:** Only if very uncertain about optimal range

#### 8. Documentation Standards

**Each recommendation should be:**

- **Self-contained:** Readable without referring to other sections
- **Justifiable:** Every claim backed by rationale or citation
- **Actionable:** Clear enough for experimental implementation
- **Quantitative:** Specific concentrations, not vague ranges
- **Honest:** Acknowledge uncertainties and unknowns
- **KG-Microbe Validated:** Include MediaDive query results and cross-validation (REQUIRED)

**KG-Microbe Query Documentation (MANDATORY):**

For EACH ingredient recommendation, you MUST include:

1. **MediaDive Query Section:**
   - SQL query executed
   - Results summary (number of media, concentration range, organism count)
   - Cross-validation checkmarks (✓/✗ for each validation point)
   - Organism-specific findings if available

2. **Priority Adjustment Notes:**
   - If found in ≥5 M. extorquens media: "Upgraded to HIGH (MediaDive validated)"
   - If found in ≥20 media: "High confidence (broad MediaDive support)"
   - If NOT in MediaDive: "No MediaDive precedent - DOWNGRADED to [NEW LEVEL]"

3. **Co-occurrence Analysis:**
   - Which other recommended ingredients does this pair with?
   - Number of co-occurrences
   - Synergistic evidence

4. **KG Pathway Evidence (if applicable):**
   - Graph query executed
   - Pathways identified
   - Enzymes found in M. extorquens genome

**Final Output Requirements:**

At the end of your recommendations document, include:

```markdown
## KG-Microbe Query Summary

**Agents Used:**
- SQLAgent: [N] queries
- KGReasoningAgent: [M] queries
- MediaMatchAgent: [yes/no]

**Coverage Metrics:**
- [X]/[Total] ingredients found in MediaDive (%)
- [Y]/[Total] ingredients found in M. extorquens media (%)
- [Z]/[Total] ingredients with observed concentration data (%)

**Validation Rate:**
- MediaDive evidence: [%]
- KG pathway evidence: [%]
- Organism-specific validation: [%]

**Key Findings:**
- [Ingredient]: avg [X] mM across [N] media (validates [range] proposal)
- [Ingredient A] + [Ingredient B]: Co-occur in [N] media (synergistic)
- [Ingredient]: NOT in MediaDive (flagged as higher risk)
```

---

## 10. Success Criteria

### Defining Successful Additional Ingredients

A successful recommendation will achieve ONE OR MORE of these outcomes:

#### 1. Enhance Nd Depletion Percentage
- **Target:** Increase from 92% (baseline MP-Nd-10) to **>95% Nd depletion**
- **Measurement:** Arsenazo III assay after 5 days
- **Success threshold:** ≥3 percentage point improvement (statistically significant)
- **Mechanism:** Increased Nd uptake, enhanced XoxF-MDH activity, or improved methylolanthanin production

#### 2. Accelerate Depletion Kinetics
- **Target:** Reach 90% Nd depletion in **<3 days** (vs. current 3-5 days)
- **Measurement:** Time-series Arsenazo III assay (24h, 48h, 72h)
- **Success threshold:** 50% faster depletion rate (90% by day 2 instead of day 4)
- **Mechanism:** Faster Nd uptake rate, higher XoxF-MDH turnover, or accelerated methylolanthanin production

#### 3. Increase Total Nd Bioaccumulated Per Cell
- **Target:** Higher intracellular Nd concentration
- **Measurement:** Nd content per unit biomass (μg Nd / mg dry weight)
- **Success threshold:** ≥20% increase in Nd per cell
- **Mechanism:** Enhanced intracellular storage, more Nd-binding sites, or higher XoxF-MDH copy number

#### 4. Maintain or Improve Growth Performance
- **Requirement:** OD₆₀₀ **≥1.5** (current baseline: 1.5-1.8)
- **Measurement:** Spectrophotometric OD₆₀₀ at 3-5 days
- **Success threshold:** No significant growth inhibition (<10% decrease)
- **Bonus:** OD₆₀₀ >2.0 indicates growth enhancement

#### 5. No Lag Phase Extension
- **Requirement:** Time to exponential growth **≤12 hours** (current baseline)
- **Measurement:** Time-series OD₆₀₀, log-phase onset
- **Success threshold:** Lag phase not extended by >2 hours
- **Indicator of:** No toxicity, no metabolic stress

#### 6. No Toxicity at Proposed Concentrations
- **Requirement:** No growth inhibition, precipitation, or cell lysis
- **Measurement:** Visual inspection, OD₆₀₀, microscopy (if available)
- **Success threshold:** Growth comparable to MP-Nd-10 control
- **Safety margin:** Test up to 2× proposed concentration to verify safety

### Practical Testability Requirements

#### 1. Compatible with LHS Experimental Design
- **Can vary ingredient across 3-5 concentration levels**
- **Effects are measurable within standard 3-5 day assay window**
- **Orthogonal to existing varied parameters** (preferred, not required)
  - Current varied ingredients: K₂HPO₄, (NH₄)₂SO₄, citrate, Nd, methanol, PQQ, etc.
  - Non-orthogonal effects (interactions) can be modeled but reduce statistical power

#### 2. Clear Dose-Response Relationship
- **Not all-or-nothing effect:** Should see gradual improvement with concentration
- **Optimal concentration exists:** Not "more is always better"
- **Measurable across 3-5 levels:** Allows fitting response surface

#### 3. Feasible Controls
- **Baseline control:** MP-Nd-10 without additional ingredient
- **Positive control:** (If applicable, e.g., known Nd uptake enhancer)
- **Negative control:** No Nd, to verify ingredient doesn't interfere with assays

#### 4. Quantifiable Endpoints
- **Primary endpoint:** Nd depletion (%) via Arsenazo III assay
- **Secondary endpoint:** Growth (OD₆₀₀)
- **Tertiary endpoints (optional):** Methylolanthanin production, XoxF expression, intracellular Nd

#### 5. No Assay Interference
- **Arsenazo III assay:** Ingredient must not interfere with colorimetric Nd detection
  - Test: Spiked Nd standard + ingredient → verify color development
- **OD₆₀₀ measurement:** Ingredient must not absorb at 600 nm or precipitate
  - Test: Medium blank + ingredient → verify OD₆₀₀ <0.05

### Cost-Effectiveness Criteria

#### 1. Chemical Cost
- **Preferred:** <$100/g
- **Acceptable:** <$500/g if high impact expected
- **Cost per experiment:** <$50 for 96-well plate (240 wells × 0.5 mL)

#### 2. Preparation Time
- **Preferred:** Ready-to-use (dissolve in water, sterilize)
- **Acceptable:** Simple preparation (<1 hour)
- **Avoid:** Complex synthesis, multi-step purification

#### 3. Success Probability
- **HIGH priority ingredients:** >70% chance of measurable effect
- **MEDIUM priority:** 40-70% chance
- **LOW priority:** <40% chance (only test if low cost/risk)

### Decision Framework

**An ingredient recommendation is considered SUCCESSFUL if:**

```
(Nd depletion improvement ≥3% OR depletion rate ≥50% faster OR Nd/cell ≥20% higher)
AND
(Growth OD₆₀₀ ≥1.5)
AND
(No toxicity observed)
AND
(Practically testable in LHS design)
AND
(Cost-effective: <$100/g preferred)
```

**Priority for follow-up testing:**
1. **Tier 1 (Immediate testing):** HIGH priority, strong evidence, low risk
2. **Tier 2 (Next round):** MEDIUM priority, moderate evidence, acceptable risk
3. **Tier 3 (Future exploration):** LOW priority, weak evidence, or high cost/complexity

---

## 11. Final Guidelines & Recommendations Workflow

### Workflow for Generating Recommendations

**Step 1: Review Context (Section 2)**
- Understand current MP-Nd-10 formulation
- Identify performance metrics (92% Nd depletion, OD₆₀₀ 1.8)
- Note known bottlenecks and limitations

**Step 2: Consult Data Sources (Section 6)**
- Query MP medium ingredient database
- Review existing optimization results
- Search scientific literature for mechanisms
- Use MicroGrowAgents agents for evidence

**Step 3: Generate Candidate List**
- Brainstorm 15-20 candidate ingredients across all 5 categories
- Prioritize based on mechanism plausibility and evidence

**Step 4: Apply Validation Checklist (Section 7)**
- For each candidate, verify all checklist items
- Eliminate candidates that fail critical compatibility checks
- Flag candidates with minor concerns for risk assessment

**Step 5: Format Recommendations (Section 5)**
- Use exact template for each passing candidate
- Include all required sections with detail
- Provide 2+ DOI citations per ingredient

**Step 6: Prioritize & Rank (Section 9)**
- Calculate priority scores
- Rank from HIGH to LOW priority
- Ensure category diversity (at least 1-2 per category)

**Step 7: Review Against Success Criteria (Section 10)**
- Verify each recommendation has plausible path to success
- Confirm testability in LHS design
- Check cost-effectiveness

**Step 8: Output Final Recommendations**
- List 5-10 ingredients (minimum)
- Start with highest priority
- Include risk assessment and integration notes for each

### Quality Assurance Checklist

Before submitting recommendations, verify:

- [ ] All recommendations use consistent template format
- [ ] Each recommendation has 2+ DOI citations (or strong theoretical basis)
- [ ] All 5 categories have at least 1 representative (except Category 5 if not applicable)
- [ ] No recommended ingredient contains Ca²⁺ or strong Nd chelators
- [ ] All recommended concentrations are justified (not arbitrary)
- [ ] Risk assessment is provided for each ingredient (what could go wrong?)
- [ ] Integration notes explain how to add to MP-Nd-10 medium
- [ ] Priority levels are assigned based on criteria in Section 9
- [ ] Success criteria (Section 10) are addressable by recommendations
- [ ] Recommendations are actionable (experimentalist can implement them)

### Expected Output Summary

**What You Should Deliver:**

1. **Introduction:** Brief summary of task and approach (1-2 paragraphs)

2. **Recommendation List:** 5-10 ingredients using template format
   - Organized by priority (HIGH → MEDIUM → LOW)
   - Each with complete template sections
   - Evidence citations included

3. **Summary Table:** Quick reference table with columns:
   - Ingredient Name
   - Category (1-5)
   - Concentration Range
   - Priority (H/M/L)
   - Expected Mechanism
   - Key Risk

4. **Experimental Plan:** Suggested next steps for testing top 3-5 ingredients
   - How to integrate into LHS design
   - Controls needed
   - Measurement strategy

5. **Conclusion:** Overall assessment of recommendations and expected impact

---

## 12. Additional Resources & References

### Key Literature on Lanthanide-Dependent Methylotrophy

1. **Good et al. (2016)** - DOI: 10.1038/nature17992
   - Lanthanide methylotrophy in M. extorquens AM-1
   - XoxF-MDH mechanism and structure

2. **Keltjens et al. (2014)** - DOI: 10.1016/j.tplants.2014.05.004
   - PQQ-dependent alcohol dehydrogenases
   - Lanthanide cofactor role

3. **Ochsner et al. (2019)** - DOI: 10.1038/s41586-019-1387-6
   - Methylolanthanin structure and function
   - Fe-limited lanthanophore production

4. **Cotruvo & Sturzbecher-Hoehne (2018)** - DOI: 10.1021/acs.inorgchem.8b01019
   - Lanthanide coordination chemistry in biology
   - Binding affinities and selectivity

5. **Vu et al. (2016)** - DOI: 10.1128/mBio.00144-16
   - Lanthanide switch in methylotrophs (XoxF vs. MxaF)
   - Ca²⁺ vs. lanthanide regulation

### Useful Databases & Tools

**Chemical Properties:**
- CHEBI: https://www.ebi.ac.uk/chebi/
- PubChem: https://pubchem.ncbi.nlm.nih.gov/
- NIST Chemistry WebBook: https://webbook.nist.gov/chemistry/

**Organism Information:**
- NCBI Genome: M. extorquens AM-1 (SAMN31331780)
- UniProt: Protein sequences and functions
- KEGG: Metabolic pathways

**Literature Search:**
- PubMed: https://pubmed.ncbi.nlm.nih.gov/
- Google Scholar: https://scholar.google.com/
- Web of Science

**MicroGrowAgents Internal:**
- Ingredient database: `data/raw/mp_medium_ingredient_properties.csv`
- Genome annotations: SQL table `genome_annotations`
- Schema: `src/microgrowagents/schema/mp_medium_schema.yaml`

---

## Appendix A: MP-Nd-10 Formulation (Current Baseline)

### Complete Ingredient List with Concentrations

**Buffers:**
- PIPES: 10 mM
- Sodium citrate: 12 mM

**Major Salts:**
- K₂HPO₄: 0.8 mM
- NaH₂PO₄: 0.2 mM (total phosphate: 1.0 mM)
- (NH₄)₂SO₄: 10 mM
- MgCl₂·6H₂O: 0.5 mM

**Divalent Cations (Ultra-Low Ca, Low Fe):**
- CaCl₂: <1 μM (<0.001 mM)
- FeSO₄·7H₂O: 1 μM (0.001 mM)

**Trace Elements:**
- ZnSO₄·7H₂O: 1 μM
- MnCl₂·4H₂O: 1 μM
- CoCl₂·6H₂O: 0.1 μM
- CuSO₄·5H₂O: 0.1 μM
- Na₂MoO₄·2H₂O: 0.1 μM
- Na₂WO₄·2H₂O: 0.1 μM

**Cofactors:**
- PQQ (pyrroloquinoline quinone): 0.5 μM
- Thiamin-HCl: 0.5 μM
- Biotin: 0.01 μM

**Carbon Source:**
- Methanol: 100 mM
- Sodium succinate: 2 mM (optional TCA cycle input)

**Lanthanide:**
- NdCl₃·6H₂O: 3 μM (optimal for 92% depletion)

**pH:** 6.8-7.0 (maintained by citrate + phosphate buffering)

**Osmolarity:** ~250 mOsm

**Sterilization:** Filter sterilization (0.22 μm) for heat-labile components (PQQ, vitamins); autoclave for salts and methanol.

---

## Appendix B: Assay Methods

### Arsenazo III Assay for Nd Quantification

**Principle:** Arsenazo III dye complexes with lanthanides, producing colorimetric shift measurable at 650 nm.

**Protocol:**
1. Sample preparation: Dilute medium 1:10 in water to avoid matrix interference
2. Add Arsenazo III reagent (0.1 mM final)
3. Incubate 5 min at room temperature
4. Read absorbance at 650 nm
5. Calculate Nd concentration using standard curve (0-5 μM Nd)

**Interference check:** Ensure recommended ingredients do not absorb at 650 nm or complex with Arsenazo III.

### OD₆₀₀ Growth Measurement

**Principle:** Turbidity measurement at 600 nm correlates with cell density.

**Protocol:**
1. Mix well contents (avoid bubbles)
2. Transfer 200 μL to microplate reader
3. Read absorbance at 600 nm
4. Blank correction: Subtract medium-only control

**Typical growth curve:**
- Lag phase: 0-12 hours (OD₆₀₀ <0.1)
- Log phase: 12-48 hours (exponential growth)
- Stationary phase: 48-120 hours (OD₆₀₀ plateau at 1.5-1.8)

---

**END OF PROMPT DOCUMENT**

---

## Usage Notes

**For AI Agents:**
- Read this entire prompt before generating recommendations
- Follow template format exactly (Section 5)
- Apply validation checklist rigorously (Section 7)
- Prioritize evidence-based recommendations (Section 9)
- Aim for 10-15 recommendations across all categories

**For Human Researchers:**
- Use this as comprehensive reference for literature review
- Apply validation checklist when evaluating candidate ingredients
- Consult data sources (Section 6) for evidence
- Refer to success criteria (Section 10) for experimental design

**For Experimental Biologists:**
- Focus on Integration Notes for each recommendation
- Check Compatibility Checks for practical constraints
- Use concentration ranges as starting points (optimize as needed)
- Refer to Appendix A for current baseline formulation
