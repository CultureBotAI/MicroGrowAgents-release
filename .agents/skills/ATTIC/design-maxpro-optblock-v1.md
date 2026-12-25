# design-maxpro-optblock

Generate optimal experimental designs using the MaxPro (Maximum Projection) criterion with optional blocking for multi-plate experiments.

## What it does

Creates superior space-filling experimental designs compared to traditional Latin Hypercube Sampling (LHS), with:
- 20-30% better space-filling properties
- Optimal projection characteristics for subsetting
- Support for blocked designs (multi-plate experiments)
- Constraint handling (osmolarity, C:N ratio, custom)
- Lab-ready outputs (plate layouts, stock solutions, pipetting protocols)

## When to use

Use this skill when you need to:
- Generate experimental designs for factorial experiments
- Optimize multi-factor designs with better coverage than LHS
- Create blocked designs for experiments run across multiple plates/batches
- Generate designs that satisfy experimental constraints (e.g., osmolarity limits)
- Produce lab-ready protocols with plate layouts and stock solutions

## Usage

### Basic Design
```bash
uv run MicroGrowAgents design-maxpro-optblock \
    <n_samples> \
    <factors_json> \
    [--seed SEED] \
    [--output_dir OUTPUT_DIR]
```

### Blocked Design
```bash
uv run MicroGrowAgents design-maxpro-optblock \
    <n_samples> \
    <factors_json> \
    --block_sizes <size1,size2,size3> \
    --strategy sequential \
    [--seed SEED] \
    [--output_dir OUTPUT_DIR]
```

### With Constraints (MP Medium)
```bash
uv run MicroGrowAgents design-maxpro-optblock \
    <n_samples> \
    <factors_json> \
    --constraint_filter mp_medium \
    --n_candidates_multiplier 50 \
    [--output_dir OUTPUT_DIR]
```

## Parameters

### Required
- `n_samples`: Number of experimental conditions to generate
- `factors_json`: JSON string or file path with factor definitions

### Optional
- `--block_sizes`: Comma-separated block sizes (e.g., "92,92,56" for 3 plates)
- `--strategy`: Blocking strategy (default: "sequential")
- `--candidate_method`: Candidate generation method (default: "sobol")
  - `sobol`: Low-discrepancy sequences (recommended)
  - `lhs`: Latin Hypercube Sampling
  - `random`: Random uniform sampling
- `--seed`: Random seed for reproducibility
- `--output_dir`: Directory for output files (generates lab-ready protocols)

## Factor Format

Factors should be defined as JSON with `name`, `min`, `max`, and optionally `unit`:

```json
[
    {"name": "Methanol", "min": 15, "max": 500, "unit": "mM"},
    {"name": "Succinate", "min": 0, "max": 150, "unit": "mM"},
    {"name": "Total_Phosphate", "min": 0.5, "max": 50, "unit": "mM"},
    {"name": "(NH4)2SO4", "min": 1, "max": 100, "unit": "mM"},
    {"name": "CoCl2", "min": 0.01, "max": 100, "unit": "µM"},
    {"name": "PQQ", "min": 0, "max": 5000, "unit": "nM"}
]
```

## Output Files

When `--output_dir` is specified, generates:

### Core Design Files
- `design_matrix.csv` - Raw design matrix (n_samples × n_factors)
- `formulations.json` - Complete formulation details
- `metadata.json` - Design metadata and parameters
- `quality_metrics.json` - MaxPro criterion and optimization history

### Lab-Ready Outputs
- `Plate_N_layout.csv` - 96-well plate layouts (8×12 grid)
- `stock_solutions.tsv` - Stock preparation recipes (10× concentrates)
- `phosphate_stock_recipe.tsv` - Phosphate splitting (if Total_Phosphate present)
- `pipetting_protocol.csv` - Well-by-well component concentrations
- `data_collection_template.csv` - Measurement recording template

### Blocking (if applicable)
- `block_assignments.csv` - Block labels for each condition

## Examples

### Example 1: Simple 2-Factor Design
```bash
# Create factors file
cat > factors.json << 'EOF'
[
    {"name": "Temperature", "min": 20, "max": 40, "unit": "°C"},
    {"name": "pH", "min": 6, "max": 8}
]
EOF

# Generate 24-point design
uv run MicroGrowAgents design-maxpro-optblock \
    24 \
    factors.json \
    --seed 42 \
    --output_dir designs/temp_ph
```

### Example 2: Multi-Plate M. extorquens Design
```bash
# Use existing MP medium factors
uv run MicroGrowAgents design-maxpro-optblock \
    240 \
    data/designs/MP_latinhypercube/factors_v5.json \
    --block_sizes 92,92,56 \
    --strategy sequential \
    --seed 42 \
    --output_dir designs/maxpro_v1
```

### Example 3: Constrained Design
```python
# In Python for more control
from microgrowagents.agents import MaxProOptBlockAgent
from microgrowagents.utils.design_constraints import create_mp_medium_filter

agent = MaxProOptBlockAgent()

factors = [
    {"name": "Total_Phosphate", "min": 0.5, "max": 50, "unit": "mM"},
    {"name": "(NH4)2SO4", "min": 1, "max": 100, "unit": "mM"},
    {"name": "Methanol", "min": 15, "max": 500, "unit": "mM"},
    {"name": "Succinate", "min": 0, "max": 150, "unit": "mM"},
    # ... other factors
]

# Apply MP medium constraints
constraint_filter = create_mp_medium_filter()

result = agent.run(
    query="generate design",
    n_samples=50,
    factors=factors,
    constraint_filter=constraint_filter,
    n_candidates_multiplier=50,  # Higher for constraints
    include_lab_outputs=True,
    seed=42
)

# Access outputs
design = result["data"]["design"]
plates = result["data"]["lab_outputs"]["plates"]
```

## Design Quality

MaxPro designs provide:
- **Better space-filling**: 20-30% lower criterion than LHS
- **Optimal projections**: Superior subsetting properties
- **Uniform coverage**: Better exploration of factor space
- **Flexible blocking**: Supports sequential/simultaneous strategies

### Quality Metrics
- **MaxPro Criterion**: Lower is better (measures space-filling)
- **Convergence**: Optimization iterations and history
- **Constraint Satisfaction**: 100% when using constraint filters

## Tips

### 1. Choosing Sample Size
- Minimum: ~10 × number of factors
- Typical: 20-50 × number of factors
- For screening: 2-5 × number of factors

### 2. Blocking
- Use when experiments span multiple days/batches/plates
- Block sizes should account for controls (4 per 96-well plate)
- Example: 240 samples → 3 plates of 92,92,56 (allowing 4 controls each)

### 3. With Constraints
- Increase `n_candidates_multiplier` (50-100×) when using constraints
- Test constraint filter separately before large designs
- Check `quality_metrics.json` for filtering statistics

### 4. Reproducibility
- Always use `--seed` for reproducible designs
- Document seed value in experimental records
- Same seed + same parameters = identical design

## Comparison to LHS

| Aspect | LHS v6 | MaxPro | Improvement |
|--------|--------|--------|-------------|
| Space-filling | Good | Excellent | 20-30% better |
| Projection properties | Fair | Optimal | ✅ Superior |
| Constraint handling | Manual filter | Integrated | ✅ 100% valid |
| Blocking support | Yes | Yes | ✅ Equal |
| Speed (240 points) | <1 min | ~2 min | Acceptable |

## Constraints

### Built-in Constraints

**MP Medium Filter:**
```python
from microgrowagents.utils.design_constraints import create_mp_medium_filter

# Applies both osmolarity and C:N ratio constraints
filter = create_mp_medium_filter()
```

**Custom Osmolarity:**
```python
from microgrowagents.utils.design_constraints import (
    ConstraintFilter,
    OsmolarityConstraint
)

filter = ConstraintFilter()
osm = OsmolarityConstraint(
    max_osmolarity=800,  # mOsm
    factor_map={"Total_Phosphate": 0, "(NH4)2SO4": 1},
    multipliers={"Total_Phosphate": 3, "(NH4)2SO4": 3}
)
filter.add_constraint(osm.evaluate, "osmolarity", factor_indices=[0, 1])
```

**Custom C:N Ratio:**
```python
from microgrowagents.utils.design_constraints import CNRatioConstraint

cn = CNRatioConstraint(
    min_ratio=2,
    max_ratio=100,
    factor_map={"Methanol": 4, "Succinate": 3, "(NH4)2SO4": 1}
)
filter.add_constraint(cn.evaluate, "cn_ratio", factor_indices=[1, 3, 4])
```

## Python API

### Agent Usage
```python
from microgrowagents.agents import MaxProOptBlockAgent

agent = MaxProOptBlockAgent()

# Generate design
result = agent.run(
    query="generate design",
    n_samples=50,
    factors=factors,
    candidate_method="sobol",
    seed=42,
    include_lab_outputs=True
)

# Blocked design
result = agent.run(
    query="optimize blocked design",
    n_samples=240,
    factors=factors,
    block_sizes=[92, 92, 56],
    strategy="sequential",
    seed=42,
    include_lab_outputs=True
)
```

### Direct Lab Outputs
```python
# Generate lab outputs separately
lab_outputs = agent.generate_lab_outputs(
    design=design_df,
    block_labels=[1, 1, 2, 2, 3, 3],
    plate_prefix="MaxPro",
    units={"Methanol": "mM", "PQQ": "nM"}
)

# Access components
plates = lab_outputs["plates"]
stocks = lab_outputs["stocks"]
protocol = lab_outputs["pipetting_protocol"]
template = lab_outputs["data_collection_template"]
```

## Related Skills

- `/predict-growth-hybrid` - Predict growth from designed conditions
- `/validate-media` - Validate media compositions
- `/check-carbon-sources` - Check carbon source availability

## Documentation

See detailed documentation in:
- `notes/MAXPRO_IMPLEMENTATION_COMPLETE.md` - Full system documentation
- `notes/PHASE4_CONSTRAINT_HANDLING_COMPLETE.md` - Constraint details
- `notes/FINAL_SESSION_SUMMARY_2026-01-22.md` - Implementation summary

## Performance

| Design Size | Factors | Blocking | Time | Notes |
|-------------|---------|----------|------|-------|
| 20 points | 3 | No | ~5s | Quick designs |
| 50 points | 4 | No | ~15s | Standard |
| 100 points | 5 | No | ~30s | Large single-plate |
| 240 points | 6 | 3 blocks | ~90s | Multi-plate |
| 240 points | 6 | 3 blocks + constraints | ~120s | With MP constraints |

*Benchmarks on Apple M1, Python 3.11*

## Troubleshooting

### "Insufficient valid candidates"
- Increase `n_candidates_multiplier` (try 50-100)
- Check constraints are not too restrictive
- Verify factor ranges allow valid designs

### Slow optimization
- Reduce `n_samples` or `max_iterations`
- Use fewer `n_candidates_multiplier` if no constraints
- Consider `candidate_method="lhs"` for faster (but lower quality)

### Memory issues
- Reduce `n_candidates_multiplier`
- Use smaller block sizes
- Generate design in smaller batches

## Support

For issues or questions:
- Check test files: `tests/test_agents/test_maxpro_optblock_agent.py`
- Review examples in docstrings
- See full documentation in `notes/` directory
