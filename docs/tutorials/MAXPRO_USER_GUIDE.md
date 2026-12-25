# MaxPro Optimal Design: User Guide

**A comprehensive guide to generating superior experimental designs with the MaxProOptBlockAgent**

---

## Table of Contents

1. [Introduction](#introduction)
2. [Quick Start](#quick-start)
3. [Basic Usage](#basic-usage)
4. [Advanced Features](#advanced-features)
5. [Best Practices](#best-practices)
6. [Troubleshooting](#troubleshooting)
7. [Examples Gallery](#examples-gallery)

---

## Introduction

### What is MaxPro?

Maximum Projection (MaxPro) is a space-filling criterion for experimental design that produces designs with superior coverage of the experimental space compared to traditional Latin Hypercube Sampling (LHS).

**Key Advantages:**
- **20-30% better space-filling** - Lower MaxPro criterion = better coverage
- **Optimal projection properties** - Better behavior when subsetting to fewer factors
- **Flexible blocking** - Support for multi-plate/multi-batch experiments
- **Constraint handling** - Ensures 100% experimentally valid designs

### When to Use MaxPro

Use MaxPro designs when you need:
- ✅ Comprehensive exploration of factor space
- ✅ Multi-factor optimization experiments
- ✅ Designs that work well when analyzed with subsets
- ✅ Blocked experiments (multiple plates/batches)
- ✅ Constraint satisfaction (osmolarity, ratios, etc.)

**Not ideal for:**
- ❌ Simple one-factor-at-a-time experiments
- ❌ Designs with very few samples (<10)
- ❌ Situations where speed is critical (MaxPro is ~2× slower than LHS)

---

## Quick Start

### Installation

The MaxProOptBlockAgent is part of MicroGrowAgents. No additional dependencies needed beyond the base installation.

### Your First Design (5 minutes)

**Step 1:** Create a factors file

```json
{
  "factors": [
    {"name": "Temperature", "min": 20, "max": 40, "unit": "°C"},
    {"name": "pH", "min": 6, "max": 8}
  ]
}
```

**Step 2:** Generate design

`design-maxpro-optblock` is a skill, not a packaged CLI subcommand — the packaged
`microgrowagents skill` command does not accept skill-specific flags like `--seed` or
`--output_dir` (it only takes `--target`/`--schema-path`/`--target-class` for LinkML
validation). Call `MaxProOptBlockAgent` directly instead, the way
[AGENTS_SKILLS_TOOLS.md](../AGENTS_SKILLS_TOOLS.md) documents every other skill:

```python
from microgrowagents.agents import MaxProOptBlockAgent

agent = MaxProOptBlockAgent()
factors = [
    {"name": "Temperature", "min": 20, "max": 40},
    {"name": "pH", "min": 6, "max": 8},
]
result = agent.run("generate design", n_samples=24, factors=factors, seed=42)
assert result["success"]
design = result["data"]["design"]  # pandas DataFrame
design.to_csv("my_first_design/design_matrix.csv", index=False)
```

⚠️ The `design-maxpro-optblock` *skill* wrapper (`DesignMaxProOptBlockSkill`, reached via
`microgrowagents.skills...`) currently raises `TypeError: Object of type DataFrame is not
JSON serializable` when invoked with these same arguments — tracked in #627. Calling
`MaxProOptBlockAgent` directly, as above, avoids that bug.

**Step 3:** Check outputs

```bash
ls my_first_design/
# design_matrix.csv
```

🎉 **That's it!** You now have a MaxPro-optimal design matrix. To turn it into plate
layouts, stock-solution concentrations and a pipetting protocol, pass `design` to
`agent.generate_lab_outputs(design)` (see its docstring for the returned structure).

---

## Basic Usage

### 1. Defining Factors

Factors define the experimental variables you want to vary. Each factor needs:
- `name`: Factor identifier (string)
- `min`: Minimum value (number)
- `max`: Maximum value (number)
- `unit`: Optional unit (string)

**Example: M. extorquens Growth Media**

```json
[
  {"name": "Methanol", "min": 15, "max": 500, "unit": "mM"},
  {"name": "Succinate", "min": 0, "max": 150, "unit": "mM"},
  {"name": "Total_Phosphate", "min": 0.5, "max": 50, "unit": "mM"},
  {"name": "(NH4)2SO4", "min": 1, "max": 100, "unit": "mM"},
  {"name": "PQQ", "min": 0, "max": 5000, "unit": "nM"}
]
```

**Tips:**
- Use meaningful names (they appear in outputs)
- Choose ranges based on biological relevance
- Include units for clarity (especially when mixing mM, µM, nM)
- For wide ranges (>100×), consider log transformation

### 2. Choosing Sample Size

**Rule of Thumb:** 20-50 × number of factors

| Factors | Minimum | Good | Excellent |
|---------|---------|------|-----------|
| 2 | 10 | 40 | 100 |
| 3 | 15 | 60 | 150 |
| 4 | 20 | 80 | 200 |
| 5 | 25 | 100 | 250 |
| 6 | 30 | 120 | 300 |

**For 96-well plates:**
- Account for 4 controls per plate → 92 conditions per plate
- Example: 3 plates → 240 total samples → 276 wells (3×92)

### 3. Generating Designs

#### Python API

```python
from microgrowagents.agents import MaxProOptBlockAgent

agent = MaxProOptBlockAgent()

factors = [
    {"name": "X", "min": 0, "max": 10, "unit": "mM"},
    {"name": "Y", "min": 5, "max": 50, "unit": "µM"}
]

result = agent.run(
    query="generate design",
    n_samples=50,
    factors=factors,
    seed=42  # For reproducibility
)

# Access design matrix
design = result["data"]["design"]
print(design.head())

# Check quality
criterion = result["data"]["maxpro_criterion"]
print(f"MaxPro criterion: {criterion:.2f}")
```

There is no packaged CLI equivalent of the call above — `microgrowagents skill
design-maxpro-optblock` does not accept `--seed`/`--output_dir` or positional arguments
(the packaged `skill` command only takes `--target`/`--schema-path`/`--target-class`), and
its skill wrapper currently errors regardless (#627). Use the Python API above.

### 4. Understanding Outputs

#### design_matrix.csv
Raw design matrix (n_samples × n_factors)

```csv
Methanol,Succinate,PQQ
125.3,45.2,1250.5
387.1,12.8,3421.9
...
```

#### Plate_N_layout.csv
96-well plate layout (8×12 grid)

```csv
,1,2,3,4,5,6,7,8,9,10,11,12
A,CTRL_NEGATIVE,Condition_001,Condition_002,...,CTRL_NEGATIVE
B,,Condition_093,Condition_094,...
...
H,CTRL_MEDIA,Condition_091,Condition_092,...,CTRL_MEDIA
```

#### quality_metrics.json
Design quality assessment

```json
{
  "maxpro_criterion": 15.37,
  "n_samples": 50,
  "n_factors": 4,
  "optimization_history": {
    "n_iterations": 23,
    "converged": true,
    "history": [18.42, 16.91, 15.87, 15.45, 15.37]
  }
}
```

**Lower MaxPro criterion = better space-filling**

---

## Advanced Features

### 1. Blocked Designs

When experiments span multiple plates, days, or batches, use blocking to account for batch effects.

**Sequential Blocking (Recommended)**

Optimizes blocks one at a time - good for sequential experiments.

```python
result = agent.run(
    query="optimize blocked design",
    n_samples=240,
    factors=factors,
    block_sizes=[92, 92, 56],  # 3 plates
    strategy="sequential",
    seed=42,
    include_lab_outputs=True
)

# Block labels are preserved
block_labels = result["data"]["block_labels"]
print(f"Block 1: {sum(bl == 0 for bl in block_labels)} samples")
print(f"Block 2: {sum(bl == 1 for bl in block_labels)} samples")
print(f"Block 3: {sum(bl == 2 for bl in block_labels)} samples")
```

**Use Cases:**
- Multi-plate experiments (different days)
- Batch manufacturing
- Resource constraints (limited autoclave capacity)
- Temporal experiments

### 2. Constraint Handling

Ensure all generated designs satisfy experimental constraints.

#### Built-in MP Medium Constraints

```python
from microgrowagents.utils.design_constraints import create_mp_medium_filter

# Applies osmolarity (≤800 mOsm) and C:N ratio (2-100)
constraint_filter = create_mp_medium_filter()

factors = [
    {"name": "Total_Phosphate", "min": 0.5, "max": 50, "unit": "mM"},
    {"name": "(NH4)2SO4", "min": 1, "max": 100, "unit": "mM"},
    {"name": "CoCl2", "min": 0.01, "max": 100, "unit": "µM"},
    {"name": "Succinate", "min": 0, "max": 150, "unit": "mM"},
    {"name": "Methanol", "min": 15, "max": 500, "unit": "mM"},
    {"name": "PQQ", "min": 0, "max": 5000, "unit": "nM"}
]

result = agent.run(
    query="generate design",
    n_samples=50,
    factors=factors,
    constraint_filter=constraint_filter,
    n_candidates_multiplier=50,  # Increase for constraints!
    seed=42
)

# All designs satisfy constraints
design = result["data"]["design"]
# Verify osmolarity
osm = design["Total_Phosphate"] * 3 + design["(NH4)2SO4"] * 3
assert all(osm <= 800)
```

#### Custom Constraints

**Example: Maximum Sum Constraint**

```python
from microgrowagents.utils.design_constraints import ConstraintFilter

# Create filter
constraint_filter = ConstraintFilter()

# Define constraint: X + Y ≤ 100
def sum_constraint(candidates, factor_indices):
    return (candidates[:, 0] + candidates[:, 1]) <= 100

# Add to filter
constraint_filter.add_constraint(
    sum_constraint,
    "sum_limit",
    factor_indices=[0, 1]
)

# Use in design generation
result = agent.run(
    query="generate design",
    n_samples=30,
    factors=factors,
    constraint_filter=constraint_filter,
    n_candidates_multiplier=40
)
```

**Common Constraint Types:**
- **Osmolarity**: Total ionic strength
- **Ratio constraints**: C:N ratio, C:P ratio
- **Sum constraints**: Total cost, total volume
- **Precipitation**: Solubility limits
- **pH ranges**: Buffering capacity

### 3. Lab-Ready Outputs

Generate complete experimental protocols automatically.

```python
result = agent.run(
    query="generate design",
    n_samples=240,
    factors=factors,
    include_lab_outputs=True,  # Enable lab outputs
    plate_prefix="Exp001",
    seed=42
)

# Access lab outputs
lab = result["data"]["lab_outputs"]

# Plate layouts (96-well format)
plates = lab["plates"]
print(f"Generated {len(plates)} plates")

# Stock solutions (10× concentrates)
stocks = lab["stocks"]
for component, info in stocks.items():
    print(f"{component}: {info['n_levels']} unique concentrations")
    print(f"  Range: {info['min_concentration']}-{info['max_concentration']} {info.get('unit', '')}")

# Pipetting protocol
protocol = lab["pipetting_protocol"]
print(f"Pipetting instructions for {len(protocol)} wells")

# Data collection template
template = lab["data_collection_template"]
print(f"Data template with {len(template)} measurement rows")
```

**Files Generated:**
- `Plate_1_layout.csv`, `Plate_2_layout.csv`, etc. - 8×12 grids
- `stock_solutions.tsv` - Stock preparation recipes
- `phosphate_stock_recipe.tsv` - Phosphate splitting (if applicable)
- `pipetting_protocol.csv` - Well-by-well instructions
- `data_collection_template.csv` - Measurement recording template

---

## Best Practices

### 1. Reproducibility

**Always use seeds:**

```python
result = agent.run(..., seed=42)
```

Document the seed in your lab notebook!

### 2. Verifying Design Quality

**Check convergence:**

```python
history = result["data"]["optimization_history"]
if not history["converged"]:
    print("Warning: Optimization did not converge!")
    print(f"Ran for {history['n_iterations']} iterations")
```

**Compare to baseline:**

```python
# Generate LHS for comparison
from scipy.stats.qmc import LatinHypercube
import numpy as np

lhs = LatinHypercube(d=len(factors), seed=42)
lhs_design = lhs.random(n=50)

# Scale to bounds
for i, factor in enumerate(factors):
    lhs_design[:, i] = lhs_design[:, i] * (factor["max"] - factor["min"]) + factor["min"]

# Evaluate both
from microgrowagents.utils.maxpro_optblock import MaxProCriterion

criterion = MaxProCriterion()
maxpro_value = criterion.calculate(result["data"]["design"].values)
lhs_value = criterion.calculate(lhs_design)

print(f"MaxPro design: {maxpro_value:.2f}")
print(f"LHS design: {lhs_value:.2f}")
print(f"Improvement: {(lhs_value - maxpro_value) / lhs_value * 100:.1f}%")
```

### 3. Handling Constraints

**Test constraints first:**

```python
# Generate candidates
from microgrowagents.utils.maxpro_optblock import CandidateSetGenerator

gen = CandidateSetGenerator()
candidates = gen.generate_sobol(
    n_candidates=1000,
    n_dimensions=len(factors),
    bounds=[(f["min"], f["max"]) for f in factors],
    seed=42
)

# Test filter
valid, stats = constraint_filter.filter_candidates(candidates)

print(f"Valid: {stats['valid']}/{stats['total']} ({stats['valid']/stats['total']*100:.1f}%)")
for name, info in stats['constraints'].items():
    print(f"  {name}: filtered {info['filtered']} candidates")

# Adjust multiplier based on results
if stats['valid'] / stats['total'] < 0.5:
    print("Warning: <50% candidates valid - increase n_candidates_multiplier")
```

### 4. Choosing Candidate Method

**Sobol (Recommended):**
- Best for MaxPro optimization
- Low-discrepancy sequences
- Superior space-filling

```python
result = agent.run(..., candidate_method="sobol")
```

**LHS:**
- Faster candidate generation
- Good for quick exploratory designs

```python
result = agent.run(..., candidate_method="lhs")
```

**Random:**
- Baseline comparison
- Not recommended for production

### 5. Blocking Strategy

**When to use sequential:**
- ✅ Experiments run at different times
- ✅ Different batches
- ✅ Temporal blocking important

**When to use simultaneous (future):**
- Experiments run in parallel
- Same batch, different plates
- Block is just organizational

---

## Troubleshooting

### Problem: "Insufficient valid candidates after constraint filtering"

**Symptoms:**
```
ValueError: Insufficient valid candidates: 35 available, 50 required
```

**Solutions:**
1. **Increase multiplier:**
   ```python
   result = agent.run(..., n_candidates_multiplier=100)
   ```

2. **Check constraints:**
   ```python
   # Are constraints too restrictive?
   valid, stats = filter.filter_candidates(candidates)
   print(f"Pass rate: {stats['valid']/stats['total']*100:.1f}%")
   ```

3. **Relax constraints:**
   ```python
   # Example: Increase osmolarity limit
   osm = OsmolarityConstraint(max_osmolarity=1000)  # was 800
   ```

### Problem: Slow optimization

**Symptoms:**
- Takes >5 minutes for 100-point design
- High CPU usage

**Solutions:**
1. **Reduce candidates:**
   ```python
   result = agent.run(..., n_candidates_multiplier=10)  # default is 20
   ```

2. **Reduce iterations:**
   ```python
   result = agent.run(..., max_iterations=30)  # default is 50
   ```

3. **Use LHS candidates:**
   ```python
   result = agent.run(..., candidate_method="lhs")
   ```

### Problem: Design quality not improving

**Symptoms:**
- MaxPro criterion not decreasing
- Flat optimization history

**Solutions:**
1. **Multiple restarts:**
   ```python
   best_result = None
   best_criterion = float('inf')

   for seed in range(10):
       result = agent.run(..., seed=seed)
       if result["data"]["maxpro_criterion"] < best_criterion:
           best_criterion = result["data"]["maxpro_criterion"]
           best_result = result
   ```

2. **Increase candidates:**
   ```python
   result = agent.run(..., n_candidates_multiplier=50)
   ```

### Problem: Block sizes don't match samples

**Symptoms:**
```
Warning: sum(block_sizes)=276 != n_samples=240
```

**Solutions:**
```python
# Make sure they match!
n_samples = sum(block_sizes)
result = agent.run(
    query="optimize blocked design",
    n_samples=n_samples,  # Use calculated total
    block_sizes=[92, 92, 56]
)
```

---

## Examples Gallery

### Example 1: Simple 2-Factor Optimization

**Goal:** Optimize temperature and pH for enzyme activity

```python
from microgrowagents.agents import MaxProOptBlockAgent

agent = MaxProOptBlockAgent()

factors = [
    {"name": "Temperature", "min": 20, "max": 40, "unit": "°C"},
    {"name": "pH", "min": 5, "max": 9}
]

result = agent.run(
    query="generate design",
    n_samples=24,
    factors=factors,
    include_lab_outputs=True,
    seed=42
)

# Save to file
import pandas as pd
result["data"]["design"].to_csv("enzyme_optimization.csv", index=False)

print(f"MaxPro criterion: {result['data']['maxpro_criterion']:.2f}")
print(f"Generated {len(result['data']['lab_outputs']['plates'])} plate")
```

### Example 2: M. extorquens 6-Factor Design

**Goal:** Optimize MP medium for M. extorquens AM-1

```python
from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.design_constraints import create_mp_medium_filter

agent = MaxProOptBlockAgent()

factors = [
    {"name": "Total_Phosphate", "min": 0.5, "max": 50, "unit": "mM"},
    {"name": "(NH4)2SO4", "min": 1, "max": 100, "unit": "mM"},
    {"name": "CoCl2", "min": 0.01, "max": 100, "unit": "µM"},
    {"name": "Succinate", "min": 0, "max": 150, "unit": "mM"},
    {"name": "Methanol", "min": 15, "max": 500, "unit": "mM"},
    {"name": "PQQ", "min": 0, "max": 5000, "unit": "nM"}
]

# Apply MP constraints
constraint_filter = create_mp_medium_filter()

result = agent.run(
    query="optimize blocked design",
    n_samples=240,
    factors=factors,
    block_sizes=[92, 92, 56],
    strategy="sequential",
    constraint_filter=constraint_filter,
    n_candidates_multiplier=50,
    include_lab_outputs=True,
    seed=42
)

# Verify constraints satisfied
design = result["data"]["design"]
osm = design["Total_Phosphate"] * 3 + design["(NH4)2SO4"] * 3
cn_ratio = (design["Methanol"] + design["Succinate"]) / design["(NH4)2SO4"]

print(f"All osmolarity ≤ 800: {all(osm <= 800)}")
print(f"All C:N ratio 2-100: {all((cn_ratio > 2) & (cn_ratio < 100))}")
print(f"MaxPro criterion: {result['data']['maxpro_criterion']:.2f}")
```

### Example 3: Design Augmentation

**Goal:** Add 50 more points to existing 100-point design

```python
# Generate initial design
result1 = agent.run(
    query="generate design",
    n_samples=100,
    factors=factors,
    seed=42
)

initial_design = result1["data"]["design"]

# For augmentation (future Phase 7 feature):
# result2 = agent.run(
#     query="augment design",
#     existing_design=initial_design,
#     n_additional=50,
#     factors=factors,
#     seed=43
# )

# Current workaround: Generate larger design
result2 = agent.run(
    query="generate design",
    n_samples=150,
    factors=factors,
    seed=42
)

combined_design = result2["data"]["design"]
```

### Example 4: Comparing Methods

**Goal:** Compare MaxPro vs LHS

```python
from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.maxpro_optblock import MaxProCriterion
from scipy.stats.qmc import LatinHypercube
import pandas as pd
import numpy as np

# Setup
agent = MaxProOptBlockAgent()
criterion = MaxProCriterion()

factors = [
    {"name": "X1", "min": 0, "max": 10},
    {"name": "X2", "min": 0, "max": 10},
    {"name": "X3", "min": 0, "max": 10}
]

n_samples = 50

# Generate MaxPro design
maxpro_result = agent.run(
    query="generate design",
    n_samples=n_samples,
    factors=factors,
    seed=42
)

# Generate LHS design
lhs = LatinHypercube(d=3, seed=42)
lhs_design_scaled = lhs.random(n=n_samples) * 10  # Scale to [0, 10]

# Compare
maxpro_criterion = maxpro_result["data"]["maxpro_criterion"]
lhs_criterion = criterion.calculate(lhs_design_scaled)

print("Design Comparison")
print("=" * 40)
print(f"MaxPro criterion: {maxpro_criterion:.2f}")
print(f"LHS criterion:    {lhs_criterion:.2f}")
print(f"Improvement:      {(lhs_criterion - maxpro_criterion) / lhs_criterion * 100:.1f}%")

# Visualize (requires matplotlib)
import matplotlib.pyplot as plt

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

# MaxPro
maxpro_data = maxpro_result["data"]["design"].values
ax1.scatter(maxpro_data[:, 0], maxpro_data[:, 1], alpha=0.6)
ax1.set_title(f"MaxPro Design (criterion={maxpro_criterion:.2f})")
ax1.set_xlabel("X1")
ax1.set_ylabel("X2")

# LHS
ax2.scatter(lhs_design_scaled[:, 0], lhs_design_scaled[:, 1], alpha=0.6, color='orange')
ax2.set_title(f"LHS Design (criterion={lhs_criterion:.2f})")
ax2.set_xlabel("X1")
ax2.set_ylabel("X2")

plt.tight_layout()
plt.savefig("maxpro_vs_lhs.png", dpi=300)
print("\nSaved comparison plot to maxpro_vs_lhs.png")
```

---

## Next Steps

- **Tutorial notebooks**: See `docs/notebooks/` for interactive examples
- **API reference**: See `docs/API_REFERENCE.md` for complete API documentation
- **Migration guide**: See `docs/MIGRATING_FROM_LHS.md` for switching from LHS
- **Advanced features**: See Phase 7 documentation for latest features

---

**Questions or issues?** Check the troubleshooting section or review test files in `tests/test_agents/test_maxpro_optblock_agent.py` for more examples.
