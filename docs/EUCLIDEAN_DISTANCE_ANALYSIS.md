# Euclidean Distance-Based Exploratory Analysis

## Overview

The Euclidean distance analysis module provides comprehensive pairwise distance computations between experimental conditions in three different spaces:

1. **Ingredient Space** (6 dimensions): Distances based on media formulation
2. **Measurement Space** (3 dimensions): Distances based on growth outcomes
3. **Combined Space** (9 dimensions): Distances based on both ingredients and measurements

This analysis helps identify:
- Similar/dissimilar experimental conditions
- Relationships between formulation changes and growth outcomes
- Outlier conditions
- Design space coverage
- Nearest neighbors for any given condition

---

## Key Features

- **Standardized distances**: Z-score normalization ensures equal weighting across features
- **K-nearest neighbors**: Identifies the k most similar conditions for each condition
- **Summary statistics**: Mean, median, std, min, max distances per condition
- **Rich visualizations**: Heatmaps, distribution plots, clustered hierarchies
- **Mode-aware**: Works with both absolute (raw OD600) and relative (fold-change) data

---

## Usage

### Standalone Analysis

```bash
# Analyze ingredient and measurement distances
just analyze-euclidean-distance \\
    outputs/v10_analysis_absolute/replicate_statistics_absolute.tsv \\
    outputs/euclidean_distance \\
    absolute \\
    5

# Arguments: STATS_FILE OUTPUT_DIR MODE K_NEIGHBORS
```

### Integrated Pipeline

```bash
# Run full dual analysis with Euclidean distance enabled
just analyze-experimental-with-distance \\
    data/experimental/plate_designs_v10_maxprooptblock_long__results

# Or manually add the flag
uv run python scripts/run_dual_analysis.py \\
    data/experimental/plate_designs_v10_maxprooptblock_long__results \\
    --enable-euclidean-distance
```

---

## Output Files

### Directory Structure

```
{analysis_dir}/euclidean_distance/
├── pairwise_distances_ingredients.csv       # n×n distance matrix
├── pairwise_distances_measurements.csv      # n×n distance matrix
├── pairwise_distances_combined.csv          # n×n distance matrix
├── nearest_neighbors_ingredients.csv        # k-NN for each condition
├── nearest_neighbors_measurements.csv
├── nearest_neighbors_combined.csv
├── distance_summary_ingredients.tsv         # Stats per condition
├── distance_summary_measurements.tsv
├── distance_summary_combined.tsv
├── distance_heatmap_ingredients.pdf/.png    # Clustered heatmap
├── distance_heatmap_measurements.pdf/.png
├── distance_heatmap_combined.pdf/.png
├── distance_distribution_ingredients.pdf/.png  # Histogram + boxplot
├── distance_distribution_measurements.pdf/.png
├── distance_distribution_combined.pdf/.png
└── distance_analysis_report.txt             # Summary report
```

**Total:** 22 files (3 CSV matrices + 3 CSV neighbors + 3 TSV summaries + 12 plots + 1 report)

---

## File Formats

### Distance Matrix (CSV)

```csv
,MPOB_001,MPOB_002,MPOB_003,...
MPOB_001,0.0,2.34,5.67,...
MPOB_002,2.34,0.0,3.89,...
MPOB_003,5.67,3.89,0.0,...
```

- Symmetric matrix (n×n)
- Diagonal is zero (self-distance)
- Euclidean distances after z-score normalization

### Nearest Neighbors (CSV)

```csv
Condition_ID,nearest_neighbor_1,distance_1,nearest_neighbor_2,distance_2,...
MPOB_001,MPOB_015,2.34,MPOB_027,3.45,...
MPOB_002,MPOB_003,1.23,MPOB_009,2.56,...
```

- One row per condition
- k pairs of (neighbor_id, distance)
- Sorted by distance (ascending)

### Distance Summary (TSV)

```
Condition_ID    mean_distance    median_distance    std_distance    min_distance    max_distance
MPOB_001        4.56             4.23               1.89            2.34            8.90
MPOB_002        5.12             4.98               2.01            1.23            9.45
```

- Summary statistics for each condition's distances
- Excludes self-distance (diagonal)

---

## Biological Interpretation

### Ingredient Space Distances

**What it measures:** Similarity of media formulations

**High distance means:** Conditions have very different ingredient compositions (e.g., one has high phosphate, the other has low phosphate)

**Low distance means:** Conditions have similar ingredient profiles (e.g., both are slight variations of the same base medium)

**Use cases:**
- Identify redundant experiments (very low distances)
- Find maximally different formulations (high distances)
- Assess design space coverage (are conditions evenly distributed?)

---

### Measurement Space Distances

**What it measures:** Similarity of growth outcomes

**High distance means:** Conditions produce very different growth curves (e.g., one grows well, the other poorly)

**Low distance means:** Conditions produce similar growth outcomes (e.g., both reach the same final OD600)

**Use cases:**
- Identify conditions with similar phenotypes
- Find "safe swaps" (similar outcomes despite different formulations)
- Detect outliers (conditions far from all others)

---

### Combined Space Distances

**What it measures:** Overall similarity in both formulation and outcome

**Use cases:**
- Comprehensive condition clustering
- Identify formulation-outcome relationships (do close formulations give close outcomes?)
- Find conditions that are distant in ingredients but close in measurements (functional equivalence)

---

## Example Report

```
EUCLIDEAN DISTANCE ANALYSIS REPORT
================================================================================

Mode: absolute
Conditions analyzed: 69
K-nearest neighbors: 5

INGREDIENT SPACE (6 dimensions)
--------------------------------------------------------------------------------
Mean distance: 3.3905
Median distance: 3.4437
Distance range: [1.1093, 6.1278]

MEASUREMENT SPACE (3 dimensions)
--------------------------------------------------------------------------------
Mean distance: 2.0993
Median distance: 1.5759
Distance range: [0.0438, 6.9067]

COMBINED SPACE (9 dimensions)
--------------------------------------------------------------------------------
Mean distance: 4.1295
Median distance: 3.9481
Distance range: [1.1670, 8.4344]
```

**Interpretation:**
- **Ingredient space:** Conditions are moderately spread out (mean ~ 3.4)
- **Measurement space:** Tighter clustering (mean ~ 2.1), suggesting many conditions have similar growth outcomes
- **Combined space:** Intermediate spread (mean ~ 4.1)

---

## Algorithm Details

### Distance Computation

1. **Extract features:**
   - Ingredients: 6 columns (Total_Phosphate_mM_first, (NH4)2SO4_mM_first, CoCl2_first, Succinate_mM_first, Methanol_mM_first, PQQ_first)
   - Measurements: 3 columns (OD600_t1_{mode}_mean, OD600_t2_{mode}_mean, OD600_t3_{mode}_mean)
   - Combined: All 9 columns

2. **Standardization (z-score):**
   ```
   X_scaled = (X - μ) / σ
   ```
   - Ensures equal weighting across features
   - Prevents large-range features from dominating

3. **Pairwise Euclidean distance:**
   ```
   d(i,j) = sqrt(Σ(x_i - x_j)^2)
   ```
   - Uses `scipy.spatial.distance.pdist`
   - Symmetric matrix via `squareform`

4. **Nearest neighbors:**
   - For each condition, sort distances (ascending)
   - Take top k (default k=5)

5. **Summary statistics:**
   - For each condition, compute mean/median/std/min/max of distances to all other conditions

---

## Visualizations

### Clustered Heatmaps

- Hierarchical clustering of distance matrix
- Color scale: darker = closer (lower distance)
- Reveals blocks of similar conditions

### Distribution Plots

**Left panel (Histogram):**
- Distribution of all pairwise distances
- Red dashed line: median
- Reveals whether distances are normally distributed or skewed

**Right panel (Boxplot):**
- Summary statistics of distance distribution
- Identifies outliers (extreme distances)

---

## Implementation Details

### Files

| File | Description | Lines of Code |
|------|-------------|---------------|
| `scripts/analyze_euclidean_distance.py` | Main analysis script | ~500 |
| `tests/scripts/test_euclidean_distance.py` | TDD tests | ~150 |
| `scripts/run_dual_analysis.py` | Integration into pipeline | +50 (modified) |
| `src/microgrowagents/schema/experimental_analysis_outputs_schema.yaml` | Schema definition | +100 (modified) |
| `justfile` | Command recipes | +10 (modified) |

**Total:** ~700 lines of code

### Dependencies

- `pandas`: Data manipulation
- `numpy`: Numerical operations
- `scipy.spatial.distance`: Distance computations
- `sklearn.preprocessing`: StandardScaler
- `matplotlib`: Plotting
- `seaborn`: Clustered heatmaps

### Testing

**7 unit tests:**
1. `test_compute_distance_matrix` - Distance matrix computation
2. `test_find_nearest_neighbors` - K-NN identification
3. `test_standardized_distances` - Z-score normalization
4. `test_distance_summary_statistics` - Summary statistics
5. `test_get_measurement_cols` - Mode-aware column selection
6. `test_compute_distance_matrix_with_condition_id` - Condition ID handling
7. `test_nearest_neighbors_multiple_k` - Multiple neighbors

**4 doctests:** Inline examples in function docstrings

---

## Future Extensions

### Potential Enhancements (Not Implemented)

1. **Distance-outcome correlation plots:**
   - Scatter plot: ingredient distance vs measurement distance
   - Identify if similar formulations produce similar outcomes

2. **Mahalanobis distance:**
   - Account for feature correlations
   - More sophisticated than Euclidean

3. **Weighted distances:**
   - Weight ingredients by their impact on growth
   - Use feature importance from GP models

4. **Distance-based clustering validation:**
   - Compare distance-based clusters with hierarchical clustering
   - Assess cluster quality metrics

5. **Time-series distance:**
   - Dynamic Time Warping for growth curves
   - Captures temporal dynamics better than endpoint measurements

6. **Multi-measurement distances:**
   - Include Nd_uM for v13+ datasets
   - Separate distance matrices for each measurement type

---

## References

- **Euclidean distance:** Standard L2 norm in n-dimensional space
- **StandardScaler:** Scikit-learn z-score normalization
- **Hierarchical clustering:** Scipy linkage methods
- **K-nearest neighbors:** Non-parametric similarity search

---

## Contact

For questions or issues, please refer to the MicroGrowAgents documentation or open an issue on the GitHub repository.
