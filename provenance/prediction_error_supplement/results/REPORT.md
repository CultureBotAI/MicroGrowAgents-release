# Retained prediction error supplement

New retrospective metric summary; no models, curves or scientific endpoints were refitted.
Historical outputs, pins and the R² >= 0.9 fitted-parameter inclusion rule are unchanged.

## Definitions and scope

RMSE = sqrt(mean((observed - predicted)^2)); MAE = mean(abs(observed - predicted)).
Errors are pooled over held-out observations, never averaged single-observation fold RMSEs.
Conventional R² = 1 - SSE/SST about the overall observed mean. Fold-mean skill =
1 - SSE/SSE_fold_mean; the retained response-surface r2_nested uses this latter definition.
They order models identically on fixed observations but have different denominators.
Spearman and top-five recovery describe prioritization, not absolute prediction error.
Cutoff ties make top-five recovery undefined here; no tie is broken to improve a score.

Benchmark rows use the stored six-decimal predictions and rounded AUC_590_mean target.
Surface rows use separately retained full-precision targets; their AUC differs from the
benchmark rollup by up to about 0.0005 absorbance*h. Do not pool these as one benchmark.
Surface control-included predictions are retained. The separate control-excluded fits
have recorded RMSEs only; new MAE/ranking summaries for those fits are outside this run.
The missing surface slope for MPOB_009 remains missing; all 70 measured-AUC conditions remain.

## Error and ranking tables

### benchmark_590

n=70; units: absorbance*h; resampling groups=70.

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Fold-mean skill | Spearman | Top-five recovery |
|---|---:|---:|---:|---:|---:|---:|
| RandomForest | 0.634561 [0.394463, 0.891122] | 0.390343 [0.288, 0.523015] | 0.510105 | 0.524002 | 0.773727 | 0.6 |
| GradientBoosting | 0.582316 [0.366408, 0.798285] | 0.36355 [0.2697, 0.479828] | 0.587454 | 0.599157 | 0.827511 | 0.6 |
| GaussianProcess | 0.568026 [0.402443, 0.753862] | 0.38752 [0.304839, 0.489094] | 0.607453 | 0.618589 | 0.708291 | 1 |
| FoldMean | 0.919753 [0.688345, 1.14286] | 0.668988 [0.52548, 0.823196] | -0.0291956 | 0 | — | — |

### surface_raw_auc_above_baseline_590

n=70; units: absorbance*h; resampling groups=70.

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Fold-mean skill | Spearman | Top-five recovery |
|---|---:|---:|---:|---:|---:|---:|
| RBF | 0.547771 [0.344968, 0.751027] | 0.342652 [0.248935, 0.450068] | 0.634943 | 0.645298 | 0.825282 | 0.8 |
| FoldMean | 0.919744 [0.689967, 1.13926] | 0.668978 [0.526694, 0.825349] | -0.0291955 | 0 | — | — |

### surface_raw_max_slope_590

n=69; units: absorbance/h; resampling groups=69.

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Fold-mean skill | Spearman | Top-five recovery |
|---|---:|---:|---:|---:|---:|---:|
| RBF | 0.000653548 [0.000530581, 0.000780184] | 0.000520574 [0.000428154, 0.000619354] | 0.688871 | 0.697824 | 0.780891 | 0.8 |
| FoldMean | 0.00118891 [0.000926928, 0.00145755] | 0.00092584 [0.000756982, 0.00111029] | -0.029628 | 0 | — | — |

### surface_plate_auc_above_baseline_590

n=70; units: absorbance*h; resampling groups=70.

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Fold-mean skill | Spearman | Top-five recovery |
|---|---:|---:|---:|---:|---:|---:|
| RBF | 0.566432 [0.368162, 0.772063] | 0.364741 [0.272304, 0.47405] | 0.576459 | 0.588474 | 0.779127 | 0.6 |
| FoldMean | 0.882977 [0.656886, 1.08647] | 0.629438 [0.490956, 0.777623] | -0.0291955 | 0 | — | — |

### surface_plate_max_slope_590

n=69; units: absorbance/h; resampling groups=69.

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Fold-mean skill | Spearman | Top-five recovery |
|---|---:|---:|---:|---:|---:|---:|
| RBF | 0.000644188 [0.000509361, 0.000769602] | 0.000481875 [0.000381872, 0.000586002] | 0.694921 | 0.7037 | 0.802046 | 0.8 |
| FoldMean | 0.00118344 [0.000927558, 0.00144485] | 0.000897605 [0.000721507, 0.00108317] | -0.029628 | 0 | — | — |

## Paired differences

| Population | First minus second | Error | Difference | 95% interval |
|---|---|---|---:|---|
| benchmark_590 | RandomForest minus GradientBoosting | rmse | 0.0522457 | [-0.0210445, 0.114518] |
| benchmark_590 | RandomForest minus GradientBoosting | mae | 0.0267927 | [-0.0233189, 0.0815646] |
| benchmark_590 | RandomForest minus GaussianProcess | rmse | 0.0665356 | [-0.083877, 0.188823] |
| benchmark_590 | RandomForest minus GaussianProcess | mae | 0.00282264 | [-0.096691, 0.102147] |
| benchmark_590 | RandomForest minus FoldMean | rmse | -0.285192 | [-0.460441, -0.104495] |
| benchmark_590 | RandomForest minus FoldMean | mae | -0.278645 | [-0.394406, -0.159881] |
| benchmark_590 | GradientBoosting minus GaussianProcess | rmse | 0.01429 | [-0.113824, 0.148164] |
| benchmark_590 | GradientBoosting minus GaussianProcess | mae | -0.0239701 | [-0.118226, 0.0733252] |
| benchmark_590 | GradientBoosting minus FoldMean | rmse | -0.337437 | [-0.503426, -0.178233] |
| benchmark_590 | GradientBoosting minus FoldMean | mae | -0.305437 | [-0.42455, -0.192092] |
| benchmark_590 | GaussianProcess minus FoldMean | rmse | -0.351727 | [-0.587535, -0.134808] |
| benchmark_590 | GaussianProcess minus FoldMean | mae | -0.281467 | [-0.44074, -0.133012] |
| surface_raw_auc_above_baseline_590 | RBF minus FoldMean | rmse | -0.371974 | [-0.562785, -0.191554] |
| surface_raw_auc_above_baseline_590 | RBF minus FoldMean | mae | -0.326326 | [-0.4518, -0.20398] |
| surface_raw_max_slope_590 | RBF minus FoldMean | rmse | -0.000535357 | [-0.000760745, -0.000297358] |
| surface_raw_max_slope_590 | RBF minus FoldMean | mae | -0.000405266 | [-0.000572643, -0.000244639] |
| surface_plate_auc_above_baseline_590 | RBF minus FoldMean | rmse | -0.316544 | [-0.504494, -0.152296] |
| surface_plate_auc_above_baseline_590 | RBF minus FoldMean | mae | -0.264697 | [-0.375572, -0.154131] |
| surface_plate_max_slope_590 | RBF minus FoldMean | rmse | -0.000539253 | [-0.000750428, -0.000310674] |
| surface_plate_max_slope_590 | RBF minus FoldMean | mae | -0.00041573 | [-0.000581181, -0.000249488] |

## Uncertainty and interpretation

B=2000; seed=0; NumPy default_rng/PCG64; pointwise 95% percentile intervals.
Every model in a population uses the same sampled conditions.
All intervals condition on retained predictions and the observed experiment. They omit
retraining variability and do not establish transfer to new plates/runs; shared plate
effects and overlapping training folds are not modeled by condition resampling.
These are descriptive percentile intervals, not simultaneous or calibrated model-selection
tests. Existing R² intervals and the separate #945 limitation remain unchanged.
A negative paired difference favors the first model. Do not infer a stable winner from
a point-score ordering alone.
Fold-mean ranking cells are deliberately blank: the archived 5/70 chance expectation
is not a measured ranking of the fold means.
No Gompertz residual or parameter uncertainty analysis was performed. High in-sample R²
alone remains insufficient to establish reliable nonlinear parameters; changing its
historical inclusion rule would be a separate sensitivity analysis.

RUN_METADATA.json binds source bytes, code revision/hashes, environment, settings and outputs.
