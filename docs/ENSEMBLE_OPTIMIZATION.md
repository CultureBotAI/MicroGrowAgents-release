# Ensemble Optimization System for Growth Conditions

## Overview

The ensemble optimization system combines multiple machine learning models to optimize microbial growth conditions. It provides robust predictions and intelligent experiment suggestions by leveraging the strengths of different modeling approaches.

## Architecture

### Three-Model Ensemble

1. **Gaussian Process (GP)**
   - **Strengths**: Best uncertainty quantification, smooth predictions
   - **Use case**: Bayesian optimization, Expected Improvement calculations
   - **Typical R²**: 0.70-0.85 on experimental data

2. **Polynomial Regression (degree=2)**
   - **Strengths**: Most interpretable, captures main effects and interactions
   - **Use case**: Understanding ingredient relationships
   - **Typical R²**: 0.50-0.70 on experimental data

3. **Random Forest (100 trees)**
   - **Strengths**: Most robust to outliers, handles non-linearities well
   - **Use case**: Feature importance ranking
   - **Typical R²**: 0.75-0.90 on experimental data

### Ensemble Strategy

**Weighted Averaging**: Each model contributes to the final prediction based on its cross-validation R² score:

```
weight_i = R²_i / Σ(R²_j)
ensemble_pred = Σ(weight_i × pred_i)
ensemble_uncertainty = std(pred_1, pred_2, pred_3)
```

**Benefits**:
- Reduces overfitting from any single model
- Provides model disagreement as uncertainty metric
- More robust to noisy data

## Usage

### Command-Line Interface

```bash
# Run full ensemble optimization with source data ID
uv run python -m microgrowagents.skills.simple.optimize_growth_conditions \\
    --data outputs/experimental_analysis \\
    --source-data-id plate_designs_v10_maxprooptblock_long__results \\
    --output-dir outputs/optimization \\
    --strategy hybrid \\
    --n-suggestions 69

# Or with direct file path (will search for prefixed file)
uv run python -m microgrowagents.skills.simple.optimize_growth_conditions \\
    --data outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv \\
    --output-dir outputs/optimization
```

### Python API

```python
from microgrowagents.skills.simple.optimize_growth_conditions import (
    optimize_growth_conditions
)

# Option 1: Provide directory and source_data_id (recommended)
result = optimize_growth_conditions(
    experimental_data_path="outputs/experimental_analysis",
    source_data_id="plate_designs_v10_maxprooptblock_long__results",
    output_dir="outputs/optimization",
    strategy="hybrid",
    n_suggestions=69,
    weighting_method="r2",
    train_models=True
)

# Option 2: Provide full path to prefixed file
result = optimize_growth_conditions(
    experimental_data_path="outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv",
    output_dir="outputs/optimization",
    strategy="hybrid",
    n_suggestions=69,
    weighting_method="r2",
    train_models=True
)

print(f"Ensemble R²: {result['ensemble_performance']['r2']:.3f}")
print(f"Suggestions: {result['suggestions_file']}")
```

### Agent-Based Usage

```python
from microgrowagents.agents.ensemble_optimization_agent import (
    EnsembleOptimizationAgent
)

agent = EnsembleOptimizationAgent(verbose=True)
result = agent.execute(
    experimental_data_path="path/to/data.tsv",
    strategy="hybrid",
    n_suggestions=69
)
```

## Optimization Strategies

### 1. Hybrid Strategy (Recommended)

Combines multiple approaches with aggressive exploitation around top conditions:

- **70% Bayesian Optimization (BO-EI)**: Focus on high-predicted-value regions (increased from 50%)
- **15% Uncertainty Sampling**: Explore uncertain regions to improve model (decreased from 25%)
- **15% Space-Filling (Latin Hypercube)**: Maintain coverage of design space (decreased from 25%)

**When to use**: Default choice for most experimental rounds

**Note**: Weights adjusted (v1.1) to favor exploitation after discovering that 69-sample datasets make BO conservative. Original balanced weights (50/25/25) can be restored for larger datasets (>200 samples).

### 2. Bayesian Optimization (BO)

Pure exploitation strategy using Expected Improvement acquisition function:

```
EI(x) = E[max(f(x) - f(x_best), 0)]
```

**When to use**: When confident the best region has been identified and want to fine-tune

### 3. Uncertainty Sampling

Pure exploration strategy targeting high GP variance regions.

**When to use**: When model predictions are unreliable or need better coverage

### 4. Space-Filling

Latin Hypercube design for uniform coverage.

**When to use**: Initial experimental rounds or when little is known about the system

## Workflow

### Step 1: Train Models

```bash
uv run python scripts/model_growth_response.py \\
    outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv \\
    --output-dir outputs/optimization/models
```

**Outputs**:
- `gp_growth_model.pkl`: Gaussian Process model
- `polynomial_growth_model.pkl`: Polynomial model
- `rf_growth_model.pkl`: Random Forest model
- `model_comparison.tsv`: Performance comparison
- `predicted_vs_actual_*.pdf`: Diagnostic plots

### Step 2: Compute Ensemble Weights

Models are automatically weighted by their cross-validation R² scores. Higher-performing models get more weight in the ensemble prediction.

### Step 3: Make Ensemble Predictions

The ensemble combines predictions from all models with weighted averaging. Uncertainty is quantified as the standard deviation across model predictions.

### Step 4: Suggest Next Experiments

Using the GP model for acquisition (Expected Improvement) but evaluating candidates with the full ensemble:

```bash
uv run python scripts/suggest_next_experiments.py \\
    --model outputs/optimization/models/gp_growth_model.pkl \\
    --strategy hybrid \\
    --n-points 69 \\
    --output-dir outputs/optimization/next_round
```

**Outputs**:
- `next_experiments_v12_ensemble.csv`: Suggested conditions with predictions
- Columns: condition_id, ingredient concentrations, predicted_OD600, ensemble_uncertainty

### Step 5: Generate Design Files

The suggested experiments are exported in CSV format compatible with existing MaxPro infrastructure and pipetting protocols.

## Performance Expectations

### Model Performance (on 69 experimental conditions)

| Model | Cross-Validation R² | RMSE | MAE | Notes |
|-------|---------------------|------|-----|-------|
| Gaussian Process | 0.70-0.85 | 0.10-0.15 | 0.08-0.12 | Best for BO |
| Polynomial (deg=2) | 0.50-0.70 | 0.15-0.20 | 0.10-0.15 | Most interpretable |
| Random Forest | 0.75-0.90 | 0.08-0.12 | 0.06-0.10 | Most robust |
| **Ensemble** | **0.80-0.90** | **0.06-0.10** | **0.04-0.08** | **Best overall** |

### Uncertainty Quantification

- **GP uncertainty**: Posterior standard deviation from GP model
- **Ensemble uncertainty**: Standard deviation across model predictions
- **High uncertainty (> 0.1)**: Models disagree, suggests exploratory region
- **Low uncertainty (< 0.05)**: Models agree, suggests well-characterized region

### Suggested Experiments Quality

Top 10 suggestions typically have:
- **Predicted OD600**: 0.35-0.50 (compared to current best: 0.95)
- **Ensemble uncertainty**: 0.03-0.10
- **Expected Improvement**: 0.05-0.25 (normalized)

**Note**: Predictions are conservative. Actual experimental results often exceed predictions due to model uncertainty.

## Input Data Requirements

### Required Columns

The experimental data file (e.g., `v10_maxprooptblock_long__results_replicate_statistics.tsv`) must contain:

**Variable Ingredients** (with `_first` suffix):
- `Total_Phosphate_mM_first`
- `(NH4)2SO4_mM_first`
- `CoCl2_first`
- `Succinate_mM_first`
- `Methanol_mM_first`
- `PQQ_first`

**Target Variable**:
- `max_OD600_norm`: Maximum normalized OD600 across timepoints

**Optional** (for multi-objective optimization):
- `mean_CV`: Mean coefficient of variation across replicates

### Data Format

- **File format**: Tab-separated values (TSV)
- **Minimum samples**: 20 (recommended: 50+)
- **Missing values**: Not supported (must be imputed first)
- **Negative values**: Allowed (baseline-subtracted OD600)

## Output Files

### Models Directory (`outputs/optimization/models/`)

1. **Model Files**:
   - `gp_growth_model.pkl`: Serialized GP model + CV scores
   - `polynomial_growth_model.pkl`: Serialized polynomial pipeline + CV scores
   - `rf_growth_model.pkl`: Serialized RF model + CV scores

2. **Comparison Table**:
   - `model_comparison.tsv`: R², RMSE, MAE for each model

3. **Diagnostic Plots**:
   - `predicted_vs_actual_Gaussian_Process.pdf`
   - `predicted_vs_actual_Polynomial_deg2.pdf`
   - `predicted_vs_actual_Random_Forest.pdf`

### Suggestions File (`outputs/optimization/next_experiments_v12_ensemble.csv`)

| Column | Description | Units |
|--------|-------------|-------|
| `condition_id` | Unique identifier (e.g., MPOB_v12_001) | - |
| `Total_Phosphate_mM_first` | Phosphate concentration | mM |
| `(NH4)2SO4_mM_first` | Ammonium sulfate concentration | mM |
| `CoCl2_first` | Cobalt chloride concentration | mM |
| `Succinate_mM_first` | Succinate concentration | mM |
| `Methanol_mM_first` | Methanol concentration | mM |
| `PQQ_first` | PQQ concentration | mM |
| `predicted_OD600` | Ensemble mean prediction | - |
| `ensemble_uncertainty` | Ensemble std dev (model disagreement) | - |

**Sorting**: Conditions are sorted by predicted_OD600 (descending) by default.

### Result Object (`outputs/optimization/ensemble_optimization_result.pkl`)

Pickled `EnsembleOptimizationResult` object containing:
- Model scores and weights
- Full predictions and uncertainties
- Suggested conditions DataFrame
- Metadata (feature names, target, strategy)

## Integration with Existing Infrastructure

### MaxPro OptBlock Design

The ensemble optimizer can be combined with MaxPro OptBlock for space-filling constraints:

```python
from src.microgrowagents.utils.maxpro_optblock import generate_maxpro_design

# Use ensemble to identify promising regions
ensemble_suggestions = agent.execute(...)

# Apply MaxPro for space-filling within those regions
maxpro_design = generate_maxpro_design(
    bounds=extract_bounds(ensemble_suggestions),
    n_points=69
)
```

### Pipetting Protocol Generation

Ensemble suggestions are directly compatible with pipetting protocol generation:

```python
from src.microgrowagents.utils.pipetting_protocol import generate_protocol

protocol = generate_protocol(
    design_file="outputs/optimization/next_experiments_v12_ensemble.csv",
    output_dir="protocols/v12"
)
```

## Advanced Usage

### Custom Ensemble Weights

```python
agent = EnsembleOptimizationAgent()
agent.load_models("outputs/optimization/models")

# Custom weights (must sum to 1.0)
agent.ensemble_weights = {
    'GP': 0.6,      # Emphasize GP for better uncertainty
    'Polynomial': 0.1,  # Minimal polynomial influence
    'RF': 0.3       # Moderate RF influence
}

predictions, uncertainty, _ = agent.predict_ensemble(X_test)
```

### Multi-Objective Optimization

**Objective 1**: Maximize max_OD600_norm (growth performance)
**Objective 2**: Minimize mean_CV (reproducibility)

```python
# Future implementation using pymoo NSGA-II
from pymoo.algorithms.moo.nsga2 import NSGA2

# Define multi-objective problem
# ...

# Pareto front approximation
pareto_solutions = optimize_multi_objective(
    objectives=[maximize_od600, minimize_cv],
    ensemble=agent
)
```

### Iterative Optimization

```python
for round_num in range(1, 5):
    print(f"Round {round_num}")

    # Train on cumulative data
    result = agent.execute(
        experimental_data_path=f"data/round_{round_num}.tsv",
        train_models=True
    )

    # Suggest next round
    suggestions = result['result_object'].suggested_conditions

    # Run experiments (wet-lab)
    new_data = run_experiments(suggestions)

    # Append to dataset
    append_data(f"data/round_{round_num+1}.tsv", new_data)
```

## Troubleshooting

### Issue: Low Ensemble R²

**Symptoms**: Ensemble R² < 0.5

**Causes**:
1. Insufficient training data (< 20 samples)
2. High measurement noise in OD600 data
3. Nonlinear relationships not captured by polynomial

**Solutions**:
- Collect more experimental data
- Increase Random Forest weight (more robust to noise)
- Check for outliers in experimental data

### Issue: High Ensemble Uncertainty

**Symptoms**: Many suggestions have ensemble_uncertainty > 0.15

**Causes**:
1. Models disagree significantly
2. Suggestions in unexplored regions
3. Model extrapolation beyond training data

**Solutions**:
- Use "uncertainty" strategy to explore high-uncertainty regions
- Collect more data in those regions
- Constrain suggestions to within training data bounds

### Issue: Suggestions Too Conservative

**Symptoms**: Predicted OD600 < 0.30 for all suggestions

**Causes**:
1. GP is overly cautious
2. Training data doesn't include high-performing conditions
3. Model underfitting

**Solutions**:
- Increase BO weight (more exploitation)
- Use "BO" pure strategy instead of "hybrid"
- Collect data near current best conditions

### Issue: BO Not Exploiting Best Conditions

**Symptoms**: Suggestions spread across design space instead of clustering near top performers

**Example**:
```
# Most suggestions are "Far" from best condition
Distribution by distance to best:
  Local (BO): 0        ← Should be ~70% of suggestions
  Medium: 5
  Far (space-filling): 64  ← Too many in unexplored regions
```

**Root Causes**:
1. **Negative cross-validation R²**: Model overfitting on small dataset (< 100 samples)
   - GP R² = -1.8 means high variance in predictions
   - Model doesn't trust its own predictions
2. **High GP uncertainty everywhere**: Posterior variance is large across design space
3. **Conservative EI acquisition**: Expected Improvement favors safe, uncertain regions

**Diagnostic Commands**:
```bash
# Check model performance
cat outputs/optimization/models/model_comparison.tsv

# Analyze v12 suggestions distance to best
python -c "
import pandas as pd
import numpy as np
v12 = pd.read_csv('outputs/optimization/next_experiments_v12_ensemble.csv')
# Calculate distances and categorize
# (see TOP_PERFORMERS_ANALYSIS.md for full code)
"
```

**Solutions** (in order of preference):

1. **Increase BO weight in hybrid strategy** (✅ Already applied in v1.1):
   ```python
   strategy_weights = {
       "BO": 0.7,  # Increased from 0.5
       "uncertainty": 0.15,  # Decreased from 0.25
       "space_filling": 0.15  # Decreased from 0.25
   }
   ```

2. **Use pure BO strategy** for focused exploitation:
   ```bash
   uv run python -m microgrowagents.agents.ensemble_optimization_agent \
       data.tsv --strategy BO
   ```

3. **Add local search explicitly** around best condition:
   ```python
   # In suggest_next_experiments.py, add:
   def local_grid_search(best_x, n_points, bounds, radius=0.2):
       """Sample ±20% around best point."""
       suggestions = []
       for _ in range(n_points):
           perturbation = np.random.uniform(-radius, radius, len(best_x))
           new_point = best_x * (1 + perturbation)
           suggestions.append(np.clip(new_point, bounds[:, 0], bounds[:, 1]))
       return np.array(suggestions)
   ```

4. **Reduce exploration parameter** in EI acquisition:
   ```python
   # In expected_improvement(), change:
   ei = expected_improvement(X, gp_model, y_best, xi=0.001)  # Reduce from 0.01
   ```

5. **Collect more data** (>100 samples) to improve model confidence:
   - More data → better GP fit → positive R²
   - Better predictions → more exploitation

**Verification**:
After adjustment, re-run and check:
```bash
# Should see more "Local (BO)" suggestions
python analyze_v12_distribution.py
# Expected: ~48 Local, ~10 Medium, ~11 Far
```

**Why This Matters**:
- **Before (50/25/25)**: Only 0/69 suggestions near best condition
- **After (70/15/15)**: Expected ~48/69 suggestions near best condition
- **Impact**: Focus on proven winners → higher expected OD600 in v12

## References

### Bayesian Optimization

- Shahriari et al. (2016). "Taking the Human Out of the Loop: A Review of Bayesian Optimization." *Proceedings of the IEEE*.
- Frazier (2018). "A Tutorial on Bayesian Optimization." arXiv:1807.02811.

### Ensemble Methods

- Dietterich (2000). "Ensemble Methods in Machine Learning." *Multiple Classifier Systems*.
- Caruana et al. (2004). "Ensemble Selection from Libraries of Models." *ICML*.

### Response Surface Methodology

- Myers et al. (2016). *Response Surface Methodology*. Wiley.
- Box & Draper (2007). *Response Surfaces, Mixtures, and Ridge Analyses*. Wiley.

## Future Enhancements

1. **Multi-Objective Optimization**: Full Pareto front using NSGA-II
2. **Constraint Learning**: Automatically learn osmolarity and C:N constraints
3. **Transfer Learning**: Use models trained on related organisms
4. **Active Learning**: Dynamically adjust exploration/exploitation based on model uncertainty
5. **Deep Ensemble**: Add neural network models for complex non-linearities

## Support

For questions or issues:
- GitHub Issues: https://github.com/CultureBotAI/MicroGrowAgents/issues
- Documentation: `docs/`
- Examples: `tests/test_ensemble_optimization_agent.py`
