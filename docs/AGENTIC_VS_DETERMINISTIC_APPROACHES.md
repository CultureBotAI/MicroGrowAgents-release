# Agentic vs Deterministic Approaches in MicroGrowAgents

**Date:** 2026-02-11
**Status:** Design Pattern Documentation

---

## Overview

MicroGrowAgents supports **two fundamentally different approaches** for generating experimental designs and media recommendations:

1. **Deterministic Approach** - Traditional algorithmic with fixed parameters
2. **Agentic Approach** - Skills-based with LLM-driven decision making

This document explains both approaches, when to use each, and provides concrete examples.

---

## Comparison Matrix

| Aspect | Deterministic | Agentic |
|--------|---------------|---------|
| **Decision Making** | Hardcoded parameters | LLM-driven adaptive |
| **Workflow** | Fixed sequence | Dynamic orchestration |
| **Parameters** | Manual tuning | Data-driven selection |
| **Validation** | Fixed thresholds | Adaptive criteria |
| **Refinement** | Manual iteration | Automatic refinement |
| **Reproducibility** | Perfect (same seed → same output) | Variable (LLM decisions may vary) |
| **Flexibility** | Low (requires code changes) | High (adapts to context) |
| **Complexity** | Simple, predictable | Complex, intelligent |
| **Use Case** | Production experiments | Exploratory research |

---

## 1. Deterministic Approach

### Philosophy

**"Algorithmic precision with human-defined parameters"**

The deterministic approach uses:
- Fixed mathematical algorithms (MaxPro, Latin Hypercube, etc.)
- Hardcoded concentration ranges
- Predetermined workflows
- Manual parameter tuning based on experimental feedback

### Example: v11 MaxPro Design (Deterministic)

**Script:** `scripts/generate_v11_maxpro_design_long.py`

**Key Characteristics:**

```python
# FIXED PARAMETERS (hardcoded)
VERSION = "11"
N_UNIQUE_CONDITIONS = 69
N_REPLICATES = 4
SEED = 42

# FIXED FACTOR RANGES (manually tuned)
factors = [
    {
        "name": "Methanol",
        "min": 15.0,
        "max": 750.0,  # Manually selected based on v10 results
        "unit": "mM",
        "description": "Methanol (primary C1 carbon source)"
    },
    # ... other factors with hardcoded ranges
]

# FIXED CONSTRAINTS (predetermined)
osm_constraint = OsmolarityConstraint(
    max_osmolarity=798.5,  # Hardcoded threshold
    factor_map={...},
    coefficients=[3, 3, 3, 1, 3, 3]  # Fixed coefficients
)

# DETERMINISTIC ALGORITHM
result = agent.run(
    query="generate optimal design",
    n_samples=N_UNIQUE_CONDITIONS,
    factors=factors,
    n_replicates=N_REPLICATES,
    seed=SEED,  # Same seed → same output
    constraint_filter=constraint_filter
)
```

**Decision Points (ALL manual):**
- Methanol max 750 mM: Based on literature showing toxicity at ~560-617 mM
- Citrate 0.5 mM: Below 5 mM Ln³⁺ chelation threshold
- Osmolarity 798.5 mOsm: Physiological limit
- 69 conditions: Fits 3 × 96-well plates with controls

**Reproducibility:**
- Same script + same seed → **identical output**
- Perfect for production experiments
- Easy to validate and audit

**Workflow:**
```
1. Define factors (hardcoded)
   ↓
2. Define constraints (hardcoded)
   ↓
3. Generate design (deterministic algorithm)
   ↓
4. Validate (fixed schema)
   ↓
5. Export files
```

**Pros:**
- ✅ Reproducible
- ✅ Predictable
- ✅ Fast execution
- ✅ Easy to debug
- ✅ Audit-friendly

**Cons:**
- ❌ Requires manual parameter tuning
- ❌ Fixed workflow (no adaptation)
- ❌ Need code changes for new factors
- ❌ No learning from data

**When to Use:**
- Production experiments
- Regulatory submissions
- Repeatability required
- Parameters well-understood
- Stable workflows

---

## 2. Agentic Approach

### Philosophy

**"Intelligent orchestration with LLM-driven decision making"**

The agentic approach uses:
- Skills framework with enriched metadata
- LLM-based parameter selection
- Adaptive workflow orchestration
- Iterative refinement based on results
- Context-aware validation

### Example: v11 MP_plus Design (Agentic)

**Script:** `scripts/generate_mp_plus_v11_agentic.py`

**Key Characteristics:**

```python
# AGENTIC ORCHESTRATOR
class AgenticMPPlusOrchestrator:
    """
    Orchestrates MP_plus generation using skills framework.

    Instead of hardcoded workflows, this orchestrator:
    1. Queries skill registry for relevant skills
    2. Uses LLM to decide which skills to invoke
    3. Makes data-driven decisions about parameters
    4. Adapts workflow based on intermediate results
    5. Iteratively refines recommendations
    """

    def agentic_literature_search(self, context: str):
        """
        LLM decides:
        - What search terms to use
        - Which databases to query
        - How many results to retrieve
        - What validation criteria to apply
        """
        # Discover relevant skills using trigger-based matching
        skills = self.registry.find_by_trigger(
            "search literature lanthanides methylotrophs"
        )

        # LLM generates search queries (not hardcoded)
        queries = self.generate_queries_with_llm(context)

        # Execute searches and analyze results
        results = self.execute_and_analyze(queries)

        return results

    def agentic_validation(self, recommendations):
        """
        Agent decides:
        - What validation checks to run
        - What thresholds to apply
        - Whether to accept, reject, or flag
        """
        # LLM selects validation criteria
        criteria = self.select_validation_criteria(recommendations)

        # LLM determines acceptance thresholds
        thresholds = self.determine_thresholds(recommendations)

        # Adaptive validation
        validated = self.validate_with_criteria(
            recommendations,
            criteria,
            thresholds
        )

        return validated

    def iterative_refinement(self, initial_results):
        """
        Agent can:
        - Adjust search parameters based on results
        - Re-run searches with refined queries
        - Explore alternative approaches
        - Request additional validation
        """
        # LLM analyzes result quality
        quality_score = self.analyze_quality(initial_results)

        if quality_score < threshold:
            # LLM decides how to refine
            refinement_strategy = self.decide_refinement()

            # Execute refinement
            refined_results = self.apply_refinement(refinement_strategy)

            return refined_results

        return initial_results
```

**Decision Points (ALL agentic):**
- **Search queries**: LLM generates based on context
- **Similarity thresholds**: Data-driven selection
- **Validation criteria**: Adaptive to compound types
- **Refinement strategy**: Based on result analysis

**Reproducibility:**
- Same script + same inputs → **variable output** (LLM may make different decisions)
- Tradeoff: flexibility vs reproducibility
- Can log decisions for audit trail

**Workflow:**
```
1. Discover relevant skills (skill registry)
   ↓
2. LLM generates search queries (adaptive)
   ↓
3. Execute searches (parallel if possible)
   ↓
4. LLM analyzes results (quality assessment)
   ↓
5. LLM decides: refine or proceed?
   ├─ Refine → adjust parameters, re-run
   └─ Proceed → validate
   ↓
6. LLM determines validation criteria (adaptive)
   ↓
7. Validate and flag (context-aware)
   ↓
8. Export files with decision logs
```

**Pros:**
- ✅ Adaptive to context
- ✅ Learns from data
- ✅ Explores alternatives
- ✅ Handles novelty well
- ✅ Reduces manual tuning

**Cons:**
- ❌ Less reproducible
- ❌ Harder to debug
- ❌ Requires LLM access
- ❌ More complex logic
- ❌ Variable execution time

**When to Use:**
- Exploratory research
- Novel organisms/conditions
- Unclear optimal parameters
- Need adaptive workflows
- Discovery-focused

---

## 3. Hybrid Approach (Recommended for Many Cases)

### Philosophy

**"Best of both worlds: Agentic exploration → Deterministic execution"**

**Phase 1: Agentic Exploration**
- Use agentic approach to discover:
  - Optimal concentration ranges
  - Relevant ingredients
  - Validation thresholds
  - Design parameters

**Phase 2: Deterministic Execution**
- Lock in discovered parameters
- Use deterministic approach for:
  - Production experiments
  - Reproducible outputs
  - Regulatory compliance

### Example Workflow

```python
# Phase 1: Agentic Discovery (v11_agentic)
orchestrator = AgenticMPPlusOrchestrator()
results = orchestrator.run()

# Extract discovered parameters
methanol_max = results["optimal_ranges"]["methanol"]["max"]  # Agent found 750 mM
citrate_conc = results["optimal_fixed"]["citrate"]  # Agent found 0.5 mM

# Phase 2: Deterministic Production (v12)
# Use discovered parameters in deterministic script
factors = [
    {
        "name": "Methanol",
        "min": 15.0,
        "max": methanol_max,  # From agentic discovery
        "unit": "mM"
    },
    # ...
]

# Deterministic design with discovered parameters
design = generate_deterministic_design(factors, seed=42)
```

**Benefits:**
- ✅ Intelligent parameter discovery (agentic)
- ✅ Reproducible execution (deterministic)
- ✅ Best of both worlds
- ✅ Audit trail of decisions

---

## 4. Technical Implementation Details

### Skills Framework Integration

Both approaches can use the skills framework, but differently:

**Deterministic:**
```python
# Direct agent calls with fixed parameters
from microgrowagents.agents import MaxProOptBlockAgent

agent = MaxProOptBlockAgent()
result = agent.run(
    query="generate design",
    n_samples=69,
    factors=FIXED_FACTORS,  # Hardcoded
    seed=42  # Fixed
)
```

**Agentic:**
```python
# Skills-based orchestration with discovery
from microgrowagents.skills.registry import get_global_registry

registry = get_global_registry()

# Discover relevant skills
design_skills = registry.find_by_trigger("design experiments")

# LLM decides which skill to use and with what parameters
skill_name = llm_select_skill(design_skills, context)
parameters = llm_generate_parameters(context)

# Execute dynamically
skill = registry.get_skill(skill_name)
result = skill.run(**parameters)
```

### Enriched Metadata Usage

The enriched skill metadata (from Phase 1-6 work) enables agentic orchestration:

```python
# Skill metadata (from enrichment)
metadata = SkillMetadata(
    name="predict-growth",
    dependencies=["run-fba", "detect-auxotrophies"],  # Auto-resolve
    triggers=["predict growth", "estimate yield"],      # LLM matching
    workflow_stage="implementation",                    # Workflow guidance
    supports_parallel=True                              # Performance
)

# Agentic usage
# 1. Trigger-based discovery
skills = registry.find_by_trigger("predict growth rate")

# 2. Dependency resolution
deps = registry.get_dependencies("predict-growth")
# → ["run-fba", "detect-auxotrophies"]

# 3. Workflow-guided orchestration
planning_skills = registry.find_by_workflow_stage("planning")
implementation_skills = registry.find_by_workflow_stage("implementation")

# 4. Parallel execution
parallel_executor.execute_batch([
    (skill1, params1),
    (skill2, params2)  # Only if both support_parallel=True
])
```

---

## 5. Real-World Examples

### Example 1: MaxPro Experimental Design

| Version | Approach | Method | Reproducible | Adaptive |
|---------|----------|--------|--------------|----------|
| v10 | Deterministic | Hardcoded ranges, fixed seed | ✅ Yes | ❌ No |
| v11 | Deterministic | Hardcoded ranges, fixed seed | ✅ Yes | ❌ No |
| v12 (proposed) | Hybrid | Agentic discovery → deterministic | ✅ Yes* | ✅ Yes |

*Reproducible once parameters locked in

**v11 Deterministic Code:**
```python
# scripts/generate_v11_maxpro_design_long.py
factors = [
    {"name": "Methanol", "min": 15.0, "max": 750.0, "unit": "mM"},
    # ^^ Manually selected based on literature
]

result = agent.run(n_samples=69, factors=factors, seed=42)
# ^^ Same every time
```

**v12 Agentic Code (proposed):**
```python
# scripts/generate_v12_maxpro_agentic.py
# LLM searches literature for methanol toxicity
lit_results = agentic_literature_search("methanol toxicity M. extorquens")

# LLM analyzes papers and suggests range
methanol_max = llm_suggest_range(lit_results)
# → Might suggest 750 mM, or 800 mM, or 600 mM depending on analysis

factors = [
    {"name": "Methanol", "min": 15.0, "max": methanol_max, "unit": "mM"},
    # ^^ Dynamically determined
]

result = agent.run(n_samples=69, factors=factors, seed=42)
# ^^ Still deterministic once parameters set
```

### Example 2: MP_plus Ingredient Recommendations

| Version | Approach | Discovery | Validation | Output |
|---------|----------|-----------|------------|--------|
| v10 | Deterministic | Fixed queries | Fixed thresholds | 15 ingredients |
| v11_agentic | Agentic | LLM-generated queries | Adaptive criteria | Variable |

**v10 Deterministic Code:**
```python
# scripts/generate_mp_plus_v10_complete.py
LANTHANIDE_QUERIES = [
    "lanthanide methylotroph",
    "rare earth elements bacteria",
    # ^^ Hardcoded queries
]

TOXICITY_THRESHOLD = {
    "pesticide": "REJECT",  # Fixed decision
    "herbicide": "REJECT",
}

for query in LANTHANIDE_QUERIES:
    results = lit_agent.run(query=query)
```

**v11 Agentic Code:**
```python
# scripts/generate_mp_plus_v11_agentic.py
# LLM generates queries based on context
queries = llm_generate_queries(
    context="optimizing media for M. extorquens AM-1",
    objective="find novel growth-enhancing compounds"
)
# → Might generate: ["lanthanide methylotroph", "cerium bacteria", ...]

# LLM determines validation strategy
validation_strategy = llm_determine_validation(
    discoveries=discoveries,
    context="methylotroph cultivation"
)
# → Might decide: "FLAG pesticides but include for transparency"
```

---

## 6. Decision Guide: Which Approach to Use?

### Use Deterministic When:

1. **Reproducibility is critical**
   - Regulatory submissions
   - Published methods
   - Production experiments
   - Audits required

2. **Parameters are well-understood**
   - Established concentration ranges
   - Known constraints
   - Previous experimental data

3. **Speed is important**
   - No LLM inference needed
   - Faster execution
   - Predictable runtime

4. **Simplicity preferred**
   - Easy to understand
   - Easy to debug
   - Fewer moving parts

### Use Agentic When:

1. **Exploration is needed**
   - Novel organisms
   - New conditions
   - Unknown optimal parameters
   - Discovery-focused

2. **Flexibility is valuable**
   - Adapting to results
   - Exploring alternatives
   - Iterative refinement
   - Context-aware decisions

3. **Expertise is limited**
   - LLM can suggest parameters
   - Literature-guided decisions
   - Reduced manual tuning

4. **Novelty handling required**
   - Unexpected results
   - New ingredient classes
   - Adaptive validation

### Use Hybrid When:

1. **Best of both worlds needed**
   - Exploration first
   - Production later

2. **Parameter discovery phase**
   - Agentic to find ranges
   - Deterministic to execute

3. **Validation workflow**
   - Agentic for exploration
   - Deterministic for confirmation

---

## 7. Code Organization

### File Structure

```
scripts/
├── generate_v11_maxpro_design_long.py          # Deterministic MaxPro
├── generate_v11_agentic.py                     # Agentic MaxPro (proposed)
├── generate_mp_plus_v10_complete.py            # Deterministic MP_plus
├── generate_mp_plus_v11_agentic.py             # Agentic MP_plus ✅
└── generate_hybrid_v12.py                      # Hybrid (proposed)

docs/
├── DESIGN_VERSIONING_GUIDE.md                  # Deterministic guide
├── AGENTIC_ORCHESTRATION_GUIDE.md              # Agentic guide (proposed)
└── AGENTIC_VS_DETERMINISTIC_APPROACHES.md      # This document ✅
```

---

## 8. Future Directions

### Short Term

1. **Complete Agentic Implementation**
   - Fix agent parameter issues
   - Integrate skill registry properly
   - Add LLM decision logging

2. **Hybrid Workflow Templates**
   - Agentic discovery scripts
   - Deterministic production scripts
   - Parameter handoff mechanism

3. **Decision Logging**
   - Record all agentic decisions
   - Create audit trail
   - Enable decision replay

### Long Term

1. **Reinforcement Learning**
   - Learn from experimental outcomes
   - Improve parameter selection
   - Optimize workflows

2. **Multi-Agent Collaboration**
   - Multiple agents collaborate
   - Consensus decision making
   - Distributed workflows

3. **Active Learning**
   - Agents suggest next experiments
   - Adaptive design of experiments
   - Closed-loop optimization

---

## 9. Conclusion

Both deterministic and agentic approaches have their place in MicroGrowAgents:

**Deterministic:**
- ✅ Use for production experiments
- ✅ Use when reproducibility critical
- ✅ Use when parameters known

**Agentic:**
- ✅ Use for exploration
- ✅ Use when parameters unknown
- ✅ Use for adaptive workflows

**Hybrid:**
- ✅ Use for best of both worlds
- ✅ Use for parameter discovery + production
- ✅ Use for most real-world workflows

The enriched skills framework (Phases 1-6) enables both approaches, with agentic orchestration becoming increasingly powerful as the skill library grows.

---

**Related Documents:**
- `docs/DESIGN_VERSIONING_GUIDE.md` - Creating new deterministic designs
- `notes/SESSION_SUMMARY_skill_enrichment_2026-02-11.md` - Skill enrichment work
- `.claude/skills/design-maxpro-optblock.md` - MaxPro skill documentation

**Examples:**
- `scripts/generate_v11_maxpro_design_long.py` - Deterministic example
- `scripts/generate_mp_plus_v11_agentic.py` - Agentic example ✅

---

**Last Updated:** 2026-02-11
**Authors:** MicroGrowAgents Team
