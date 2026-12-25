# Optimization System Quick Reference

One-page reference for the MicroGrowAgents optimization system.

## Quick Commands

```bash
# Full pipeline (recommended)
just analyze-experimental-full data/experimental/v10_results/

# Absolute mode only
just analyze-experimental data/experimental/v10_results/ --skip-relative

# Disable optimization (faster)
just analyze-experimental-no-optimization data/experimental/v10_results/

# Standalone optimization report
just generate-optimization-report outputs/v10_analysis_absolute/ absolute

# Standalone v14 recommendations
just recommend-v14-design outputs/v10_analysis_absolute/optimization/

# Validate recommendations
just validate-linkml outputs/recommendations/recommendations_v14.yaml
```

## Pipeline Steps

| Step | Tool | Purpose | Time |
|------|------|---------|------|
| 1 | analyze_plate_replicates | Compute replicate statistics | 10s |
| 2 | cluster_heatmap_replicates | Hierarchical clustering | 5s |
| 3 | visualize_plate_data | Growth curves, PCA plots | 15s |
| 4 | analyze_response_surfaces | Fit GP models | 20s |
| 5 | generate_optimization_report | Pareto, Sobol, BO, boundaries | 30s |
| 6 | recommend_v14_design | LinkML-validated YAML | 5s |
| **Total** | - | - | **~90s** |

## Key Outputs

```
outputs/
├── {source_data_id}_experimental_analysis_absolute/
│   ├── replicate_statistics_absolute.tsv           # Step 1
│   ├── response_surfaces/gp_models_absolute.pkl    # Step 4
│   └── optimization/
│       ├── OPTIMIZATION_REPORT_absolute.md         # Step 5
│       ├── sensitivity_sobol_absolute.csv
│       ├── next_experiments_bayesian_absolute.csv
│       ├── sensitivity_tornado_absolute.pdf        # Visualization
│       ├── acquisition_surface_absolute.pdf
│       └── uncertainty_heatmap_absolute.pdf
└── recommendations/
    ├── recommendations_v14.yaml                    # Step 6 ✓ LinkML validated
    ├── v14_factor_recommendations.csv
    └── v14_generation_provenance.json
```

## Interpreting Results

### Sobol Indices (Sensitivity)

| ST Value | Impact | Action |
|----------|--------|--------|
| > 0.3 | High | Prioritize exploration |
| 0.1-0.3 | Moderate | Standard exploration |
| < 0.1 | Low | Consider contracting range |

### Boundary Effects

| Flag | Meaning | v14 Action |
|------|---------|------------|
| UPPER | Optima at max | Expand upper bound (×1.5) |
| LOWER | Optima at min | Expand lower bound (×0.5) |
| BOTH | At both limits | Expand both bounds |
| NONE | Interior optimum | Maintain current range |

### Adjustment Types

| Type | Trigger | Example |
|------|---------|---------|
| EXPAND_UPPER | Boundary=UPPER | 10-100 mM → 10-150 mM |
| EXPAND_LOWER | Boundary=LOWER | 10-100 mM → 5-100 mM |
| CONTRACT | Sobol ST<0.05 | 0-100 mM → 40-60 mM |
| SHIFT | Pareto≠center | 0-100 mM → 30-130 mM (center 80→80) |
| MAINTAIN | None | 10-100 mM → 10-100 mM |

### Priority Levels

| Priority | Score | Typical Factors |
|----------|-------|-----------------|
| VERY HIGH | >0.6 | High Sobol + Boundary effect + Top EI |
| HIGH | >0.4 | High Sobol OR Top 5 EI |
| MEDIUM | >0.2 | Moderate Sobol OR Top 10 EI |
| LOW | ≤0.2 | Low Sobol, Low EI, No boundary |

**Priority Score Formula:**
```
score = 0.5 × Sobol_ST + 0.3 × (1 - EI_rank/20) + 0.2 × boundary_flag
```

## Troubleshooting

| Error | Cause | Solution |
|-------|-------|----------|
| "Response surface skipped" | Missing measurements | Run with single measurement: `--measurements OD600` |
| "Pareto skipped (need 2+)" | Only 1 measurement | Normal - BO/Sobol still work |
| "Optimization failed" | <5 data points | Need more experimental conditions |
| "LinkML validation error" | Schema mismatch | Check schema version compatibility |

## File Sizes (Reference)

| File | Typical Size | Notes |
|------|--------------|-------|
| OPTIMIZATION_REPORT_*.md | 2-5 KB | Text report |
| sensitivity_sobol_*.csv | <1 KB | Small table |
| next_experiments_bayesian_*.csv | 3-5 KB | 20 suggestions |
| uncertainty_grid_*.csv | 5-10 MB | 5000-point grid |
| *.pdf | 30-50 KB | Compressed vector |
| *.png | 150-700 KB | 300 DPI raster |
| recommendations_v14.yaml | 3-5 KB | LinkML YAML |

## Example Workflow

```bash
# 1. Run full pipeline
just analyze-experimental-full data/experimental/plate_designs_v10_results/

# 2. Review optimization report
cat outputs/plate_designs_v10_results_experimental_analysis_absolute/optimization/OPTIMIZATION_REPORT_absolute.md

# 3. Check top sensitivities
head -8 outputs/.../optimization/sensitivity_sobol_absolute.csv

# 4. Inspect tornado chart
open outputs/.../optimization/sensitivity_tornado_absolute.pdf

# 5. Review v14 recommendations
cat outputs/recommendations/recommendations_v14.yaml

# 6. Validate YAML
just validate-linkml outputs/recommendations/recommendations_v14.yaml

# 7. Export to CSV for spreadsheet
cat outputs/recommendations/v14_factor_recommendations.csv
```

## Common Use Cases

### Use Case 1: Identify Most Important Factors

```bash
# Run pipeline
just analyze-experimental-full DATA_DIR

# Check Sobol indices
sort -t',' -k4 -rn outputs/.../sensitivity_sobol_absolute.csv | head -5
```

### Use Case 2: Find Next Experiments

```bash
# Get top 5 BO suggestions
head -6 outputs/.../next_experiments_bayesian_absolute.csv

# Visual inspection
open outputs/.../acquisition_surface_absolute.pdf
```

### Use Case 3: Generate v14 Design

```bash
# Get recommendations
cat outputs/recommendations/v14_factor_recommendations.csv

# Apply to DOE tool (e.g., MaxPro)
# Use recommended_range_min and recommended_range_max columns
```

## Performance Tips

- **Faster testing:** Use `--skip-relative` (analyze absolute mode only)
- **Skip optimization:** Use `--disable-optimization-report` (Steps 1-4 only)
- **Parallel processing:** Process multiple datasets in parallel with different output dirs
- **Memory usage:** Typically <4 GB, scales with grid size (default 10,000 points)

## Version Compatibility

| Feature | Schema Version | Pipeline Version |
|---------|----------------|------------------|
| Basic optimization | v1.3+ | Any |
| Optimization recommendations | v1.4+ | Week 3+ |
| Provenance tracking | v1.3+ | Week 3+ |
| Multi-measurement Pareto | Any | Week 2+ |

## Key Metrics (Example: v10 Data)

```
Experimental Conditions: 69
Ingredients: 6
Measurements: 1 (OD600)

Runtime: ~90 seconds
Sobol Top Factor: (NH4)2SO4 (ST=0.52)
BO Top EI: 0.0108
v14 Recommendations: 6 (all MAINTAIN - well-calibrated)
```

## Links

- [Full Guide](./OPTIMIZATION_GUIDE.md)
- [Pipeline code](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/scripts/run_dual_analysis.py)
- [Optimization report code](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/scripts/generate_optimization_report.py)
- [v14 recommendations code](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/scripts/recommend_v14_design.py)
- [LinkML schema](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/src/microgrowagents/schema/mp_plus_schema.yaml)

---

**Version:** 1.0 | **Date:** 2026-02-15 | **System:** MicroGrowAgents v14
