# Experimental Plate Data Analysis Pipeline

## Overview

This document describes the statistical analysis pipeline for experimental plate reader data from 96-well microplate growth assays.

## Pipeline Components

### 1. Statistical Analysis (`scripts/analyze_plate_replicates.py`)

**Purpose:** Core statistical processing of plate reader data with replicate handling and control normalization.

**Features:**
- Load and merge multiple plate files
- Harmonize timepoint naming across plates
- Calculate control well statistics
- Normalize experimental data by controls (3 methods)
- Compute replicate statistics (mean, std, CV)
- Calculate growth metrics
- Outlier detection (Z-score, IQR)
- Export processed datasets

**Usage:**
```bash
uv run python scripts/analyze_plate_replicates.py <data_dir> \
    --output-dir outputs/experimental_analysis/ \
    --source-data-id plate_designs_v10_maxprooptblock_long__results \
    --normalization subtract_mean
```

**Parameters:**
- `data_dir`: Directory containing plate TSV files (plate1.tsv, plate2.tsv, plate3.tsv)
- `--output-dir`: Output directory for results (default: outputs/experimental_analysis/)
- `--source-data-id`: Source data identifier for output file prefixing (auto-detected from data_dir if not provided)
- `--normalization`: Normalization method (default: subtract_mean)
  - `subtract_mean`: Background subtraction (OD_norm = OD - control_mean)
  - `divide_mean`: Fold-change (OD_norm = OD / control_mean)
  - `zscore`: Z-score normalization (OD_norm = (OD - control_mean) / control_std)

**Outputs:**
All output files are prefixed with `{source_data_id}_` for traceability. For example, with `source_data_id="plate_designs_v10_maxprooptblock_long__results"`, the prefix would be `v10_maxprooptblock_long__results_`:

- `{prefix}processed_data_raw.tsv`: Raw data with growth metrics
- `{prefix}processed_data_normalized.tsv`: Normalized data
- `{prefix}replicate_statistics.tsv`: Summary statistics per condition
- `{prefix}control_statistics.tsv`: Control well statistics

### 2. Exploratory Visualization (`scripts/visualize_plate_data.py`)

**Purpose:** Comprehensive exploratory data analysis with publication-quality plots.

**Features:**
- Growth curves (timepoint progression)
- Dose-response relationships (ingredient effects)
- Heatmaps (condition comparison, ingredient correlation)
- Replicate variability analysis (box plots, violin plots)
- PCA (ingredient space clustering)
- Summary statistics (distributions, tables)

**Usage:**
```bash
uv run python scripts/visualize_plate_data.py outputs/experimental_analysis/ \
    --source-data-id plate_designs_v10_maxprooptblock_long__results
```

**Parameters:**
- `analysis_dir`: Directory containing analysis results from analyze_plate_replicates.py
- `--source-data-id`: Source data identifier for output file prefixing (should match the ID used in analyze_plate_replicates.py)

**Outputs:**
All plots generated in both PNG (300 dpi) and PDF (vector) formats with `{prefix}` based on source_data_id:
- `{prefix}growth_curves.png/.pdf`
- `{prefix}dose_response_curves.png/.pdf`
- `{prefix}heatmaps.png/.pdf`
- `{prefix}replicate_variability.png/.pdf`
- `{prefix}pca_ingredient_space.png/.pdf`
- `{prefix}summary_statistics.png/.pdf`

### 3. Hierarchical Clustering (`scripts/cluster_heatmap_replicates.py`)

**Purpose:** Perform hierarchical clustering analysis on experimental conditions based on growth patterns or ingredient composition.

**Features:**
- Growth-based clustering (OD600 trajectories across timepoints)
- Ingredient-based clustering (media composition similarity)
- Combined clustering (both growth and composition)
- Dendrogram visualization with heatmaps
- Cluster assignments export
- Automated cluster descriptions

**Usage:**
```bash
# Growth-based clustering
uv run python scripts/cluster_heatmap_replicates.py \
    outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv \
    --output-dir outputs/experimental_analysis_clustering/ \
    --source-data-id plate_designs_v10_maxprooptblock_long__results \
    --feature-type growth \
    --n-clusters 6

# Ingredient-based clustering
uv run python scripts/cluster_heatmap_replicates.py \
    outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv \
    --output-dir outputs/experimental_analysis_clustering/ \
    --source-data-id plate_designs_v10_maxprooptblock_long__results \
    --feature-type ingredients \
    --n-clusters 6
```

**Parameters:**
- `data_file`: Path to replicate_statistics.tsv from analyze_plate_replicates.py
- `--output-dir`: Output directory for clustering results
- `--source-data-id`: Source data identifier for output file prefixing
- `--feature-type`: Type of features to cluster on (growth, ingredients, or combined)
- `--n-clusters`: Number of clusters to identify (default: 6)

**Outputs:**
All files prefixed with `{prefix}`:
- `{prefix}clustered_heatmap_{feature_type}.png/.pdf`: Main visualization with dendrogram
- `{prefix}cluster_assignments_{feature_type}.csv`: Cluster membership per condition
- `{prefix}cluster_summary_{feature_type}.pdf`: Cluster size and OD600 distributions
- `{prefix}cluster_descriptions_{feature_type}.txt`: Detailed text summary
- `{prefix}CLUSTERING_ANALYSIS_SUMMARY.md`: Complete analysis summary

## Data Structure

### Input Data Format

**Plate TSV Files:**
- Columns: Well, Condition_ID, Replicate, OD600_t1/t2/t3 (or OD600_17hrs/30hrs/46hrs), ingredient concentrations
- Control wells: Condition_ID == "ctrl_media" or Replicate == 0
- Experimental conditions: Unique Condition_ID with Replicate 1-4

**Expected Structure:**
```
Well    Condition_ID    Replicate    OD600_t1    OD600_t2    OD600_t3    Ingredient1    Ingredient2    ...
A1      cond1           1            0.10        0.30        0.50        1.0            2.0            ...
A2      cond1           2            0.12        0.32        0.52        1.0            2.0            ...
...
H11     ctrl_media      0            0.05        0.05        0.06        1.0            2.0            ...
```

### Output Data Format

**Replicate Statistics:**
```
Condition_ID    Replicate_count    OD600_t1_norm_mean    OD600_t1_norm_std    OD600_t1_norm_cv    ...
cond1           4                  0.045                 0.010                0.222               ...
cond2           4                  0.050                 0.015                0.300               ...
```

## Statistical Methods

### Control Normalization

**Subtract Mean (default):**
```python
OD600_norm = OD600_raw - control_mean
```

**Divide Mean:**
```python
OD600_norm = OD600_raw / control_mean
```

**Z-score:**
```python
OD600_norm = (OD600_raw - control_mean) / control_std
```

### Replicate Statistics

**Mean:**
```python
mean = sum(replicates) / n_replicates
```

**Standard Deviation:**
```python
std = sqrt(sum((x - mean)^2) / (n - 1))
```

**Coefficient of Variation:**
```python
CV = std / mean
```

### Growth Metrics

**Max OD:**
```python
max_OD = max(OD600_t1, OD600_t2, OD600_t3)
```

**Delta OD:**
```python
delta_OD = OD600_t3 - OD600_t1
```

**Growth Rate (relative):**
```python
growth_rate = ln(OD600_t3 / OD600_t1)
```

### Outlier Detection

**Z-score Method:**
```python
z_score = |x - mean| / std
outlier = z_score > threshold (default: 3.0)
```

**IQR Method:**
```python
Q1, Q3 = percentile(values, [25, 75])
IQR = Q3 - Q1
outlier = (x < Q1 - 1.5*IQR) or (x > Q3 + 1.5*IQR)
```

## Visualization Details

### Growth Curves
- **Panel 1:** All conditions (sample, n=24) - shows overall variability
- **Panel 2:** Top 10 growers - best performing conditions
- **Panel 3:** Bottom 10 growers - poorest performing conditions
- **Panel 4:** Mean trajectory with 95% CI - population average

### Dose-Response Curves
- 6 panels (one per ingredient)
- Log scale on x-axis (concentration)
- Trend lines show dose-response relationship
- Red dashed line at y=0 (control baseline)

### Heatmaps
- **Panel 1:** Condition × timepoint matrix (sample, n=40)
  - Colors: Red (low OD) → Yellow → Green (high OD)
  - Center: 0 (control baseline)
- **Panel 2:** Ingredient correlation matrix (6×6)
  - Colors: Blue (negative) → White (zero) → Red (positive)
  - Values: -1 to +1

### Replicate Variability
- **Panel 1:** CV by timepoint (box plots) - shows variability distribution
- **Panel 2:** Overall CV histogram - shows data quality
- **Panel 3:** Std by timepoint (violin plots) - shows absolute variability
- **Panel 4:** Top 10 high-variability conditions - identifies problematic conditions

### PCA
- **Panel 1:** PC1 vs PC2 scatter
  - Points colored by max growth (OD600)
  - Shows clustering of conditions in ingredient space
- **Panel 2:** PCA loadings
  - Arrows show ingredient contributions to principal components
  - Identifies which ingredients drive variation

### Summary Statistics
- **Panel 1:** Max OD600 histogram - growth distribution
- **Panel 2:** Replicate count histogram - data completeness
- **Panel 3:** OD600 by timepoint (violin) - temporal progression
- **Panel 4:** Summary statistics table - key metrics

## Test Coverage

### Analysis Tests (`tests/test_analyze_plate_replicates.py`)

**Test Cases:**
1. `test_load_plate_data()` - Load and harmonization
2. `test_calculate_control_statistics()` - Control statistics
3. `test_normalize_by_controls_*()` - All normalization methods
4. `test_detect_outliers_*()` - Outlier detection methods
5. `test_calculate_replicate_statistics()` - Replicate statistics
6. `test_calculate_growth_metrics()` - Growth metrics
7. `test_export_results()` - File exports

**Total:** 15 tests

### Visualization Tests (`tests/test_visualize_plate_data.py`)

**Test Cases:**
1. `test_plot_growth_curves()` - Growth curve plotting
2. `test_plot_dose_response()` - Dose-response plotting
3. `test_plot_heatmaps()` - Heatmap plotting
4. `test_plot_replicate_variability()` - Variability plotting
5. `test_plot_pca()` - PCA plotting
6. `test_plot_summary_statistics()` - Summary plotting
7. `test_all_plots_generate_without_errors()` - Integration test
8. `test_plot_with_larger_dataset()` - Scalability test

**Total:** 8 tests

**Run Tests:**
```bash
uv run pytest tests/test_analyze_plate_replicates.py tests/test_visualize_plate_data.py -v
```

## Example Workflow

### Complete Analysis Pipeline

```bash
# Define source data identifier
SOURCE_DATA_ID="plate_designs_v10_maxprooptblock_long__results"

# Step 1: Run statistical analysis
uv run python scripts/analyze_plate_replicates.py data/experimental/v1/ \
    --output-dir outputs/experimental_analysis/ \
    --source-data-id "${SOURCE_DATA_ID}" \
    --normalization subtract_mean

# Step 2: Generate visualizations
uv run python scripts/visualize_plate_data.py outputs/experimental_analysis/ \
    --source-data-id "${SOURCE_DATA_ID}"

# Step 3: Run hierarchical clustering
uv run python scripts/cluster_heatmap_replicates.py \
    outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv \
    --output-dir outputs/experimental_analysis_clustering/ \
    --source-data-id "${SOURCE_DATA_ID}" \
    --feature-type growth \
    --n-clusters 6

# Step 4: Review results
ls -lh outputs/experimental_analysis/
ls -lh outputs/experimental_analysis_clustering/

# Or use the just command (handles all steps and prefixing automatically)
just analyze-experimental data/experimental/plate_designs_v10_maxprooptblock_long__results/
```

### Expected Output
```
outputs/experimental_analysis/
├── README.md                                              # Documentation
├── v10_maxprooptblock_long__results_control_statistics.tsv            # Control well stats
├── v10_maxprooptblock_long__results_processed_data_raw.tsv            # Raw data + growth metrics
├── v10_maxprooptblock_long__results_processed_data_normalized.tsv     # Normalized data
├── v10_maxprooptblock_long__results_replicate_statistics.tsv          # Summary per condition
├── v10_maxprooptblock_long__results_growth_curves.png/.pdf            # Growth trajectories
├── v10_maxprooptblock_long__results_dose_response_curves.png/.pdf     # Dose-response relationships
├── v10_maxprooptblock_long__results_heatmaps.png/.pdf                 # Condition comparison
├── v10_maxprooptblock_long__results_replicate_variability.png/.pdf    # Variability analysis
├── v10_maxprooptblock_long__results_pca_ingredient_space.png/.pdf     # PCA clustering
└── v10_maxprooptblock_long__results_summary_statistics.png/.pdf       # Summary metrics

outputs/experimental_analysis_clustering/
├── v10_maxprooptblock_long__results_clustered_heatmap_growth.png/.pdf         # Growth-based clustering
├── v10_maxprooptblock_long__results_cluster_assignments_growth.csv            # Cluster membership
├── v10_maxprooptblock_long__results_cluster_summary_growth.pdf                # Cluster distributions
├── v10_maxprooptblock_long__results_cluster_descriptions_growth.txt           # Text summary
├── v10_maxprooptblock_long__results_clustered_heatmap_ingredients.png/.pdf    # Ingredient-based clustering
├── v10_maxprooptblock_long__results_cluster_assignments_ingredients.csv       # Cluster membership
├── v10_maxprooptblock_long__results_cluster_summary_ingredients.pdf           # Cluster distributions
├── v10_maxprooptblock_long__results_cluster_descriptions_ingredients.txt      # Text summary
└── v10_maxprooptblock_long__results_CLUSTERING_ANALYSIS_SUMMARY.md            # Complete summary
```

**Note:** The prefix `v10_maxprooptblock_long__results_` is automatically generated from the source data ID by removing the `plate_designs_` prefix. This ensures full traceability from experimental data to analysis outputs.

## Just Commands

The project provides convenient `just` commands for running the complete analysis pipeline:

### Complete Analysis Pipeline

**Command:**
```bash
just analyze-experimental DATA_DIR="data/experimental/plate_designs_v10_maxprooptblock_long__results"
```

**What it does:**
1. Extracts source data ID from directory name
2. Runs statistical analysis (analyze_plate_replicates.py)
3. Generates visualizations (visualize_plate_data.py)
4. Performs hierarchical clustering (cluster_heatmap_replicates.py)
   - Growth-based clustering (6 clusters)
   - Ingredient-based clustering (6 clusters)
5. Creates output directories with prefixed filenames

**Optional Parameters:**
- `DATA_DIR`: Path to experimental data directory (default: "data/experimental/plate_designs_v10_maxprooptblock_long__results")
- `OUTPUT_DIR`: Path to output directory (default: "outputs/experimental_analysis")

### Individual Clustering Commands

**Growth-based clustering:**
```bash
just cluster-replicates \
    DATA_FILE="outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv" \
    OUTPUT_DIR="outputs/clustering" \
    FEATURE_TYPE="growth" \
    N_CLUSTERS="6"
```

**Ingredient-based clustering:**
```bash
just cluster-replicates \
    DATA_FILE="outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv" \
    OUTPUT_DIR="outputs/clustering" \
    FEATURE_TYPE="ingredients" \
    N_CLUSTERS="6"
```

**Complete clustering analysis (growth + ingredients + combined):**
```bash
just cluster-all \
    DATA_FILE="outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv" \
    OUTPUT_DIR="outputs/clustering"
```

## Dependencies

**Core:**
- pandas (data manipulation)
- numpy (numerical operations)
- scipy (statistical functions)

**Visualization:**
- matplotlib (plotting)
- seaborn (statistical visualization)
- scikit-learn (PCA)

**Development:**
- pytest (testing)
- mypy (type checking)
- ruff (linting)

**Installation:**
```bash
# All dependencies managed via uv
uv sync
```

## Quality Assurance

### Code Quality
- ✅ Type hints on all functions
- ✅ Comprehensive docstrings
- ✅ Passes mypy type checking
- ✅ Passes ruff linting
- ✅ Follows CLAUDE.md guidelines

### Test Coverage
- ✅ 23/23 tests passing
- ✅ Unit tests for all core functions
- ✅ Integration tests for workflows
- ✅ Test data fixtures included

### Documentation
- ✅ Function-level docstrings
- ✅ Usage examples in scripts
- ✅ README in output directory
- ✅ This pipeline documentation

## Troubleshooting

### Common Issues

**Issue:** Missing plate files
```
Error: [Errno 2] No such file or directory: 'data/experimental/v1/plate1.tsv'
```
**Solution:** Ensure all three plate files (plate1.tsv, plate2.tsv, plate3.tsv) exist in data directory.

**Issue:** Incompatible timepoint names
```
KeyError: 'OD600_t1'
```
**Solution:** Script automatically harmonizes Plate 3 timepoint naming (17/30/46hrs → t1/t2/t3).

**Issue:** No control wells found
```
Warning: No control wells found
```
**Solution:** Ensure control wells have Condition_ID == "ctrl_media" or Replicate == 0.

**Issue:** Missing visualization input files
```
Error: Required file not found: replicate_statistics.tsv
```
**Solution:** Run analyze_plate_replicates.py before visualize_plate_data.py.

### Debug Mode

Run with Python's debug flag for detailed output:
```bash
python -u scripts/analyze_plate_replicates.py data/experimental/v1/
```

## Future Enhancements

Potential improvements to the pipeline:

1. **Advanced Statistics**
   - ANOVA for multi-condition comparison
   - Post-hoc tests (Tukey HSD, Bonferroni)
   - Growth curve fitting (logistic, Gompertz)
   - Lag phase detection

2. **Additional Visualizations**
   - 3D scatter plots (PC1, PC2, growth)
   - Time-series animations
   - Interactive plots (Plotly, Bokeh)
   - Plate layout heatmaps

3. **Automation**
   - Command-line interface for complete pipeline
   - Batch processing of multiple experiments
   - Automatic report generation (PDF/HTML)

4. **Integration**
   - Export to statistical software (R, GraphPad)
   - Integration with LIMS systems
   - Database storage of results

## Citation

If you use this pipeline in publications, please cite the software and its preprint as
`CITATION.cff`, at the top of the repository, gives them.

## Contact

For questions, issues, or contributions:
- GitHub: https://github.com/CultureBotAI/MicroGrowAgents-release
- Issues: https://github.com/CultureBotAI/MicroGrowAgents-release/issues

## License

This pipeline is part of the MicroGrowAgents project. See LICENSE file for details.
