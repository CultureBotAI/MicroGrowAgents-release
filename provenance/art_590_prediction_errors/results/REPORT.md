# Held-out prediction error of the delivered 590 nm ART run

A retrospective summary of delivered predictions. No model was fitted here, no
delivered script was run and no model file was read.

## What was scored

n=288 wells of 69 designs; units: delivered AUC_590 units (net of the first read, 48 h).
The delivered run left one design, MPOB_001, out of its training table (4 wells).
The six factor columns equal those of the 590 nm condition table of the other
supplement for every well, with CoCl2 and PQQ converted from mM to µM.
The run was made on 2026-11-22 and 2026-11-23, after the Round-2 analyses, with 10
cross-validation partitions and seed 10, as its own records state. The owner decided
on 2026-11-24 that the date and the excluded design are said wherever this score is
reported (#1787).

Every replicate of a design carries the same held-out prediction, and the error in
the table below is taken over wells. The 590 nm benchmark of the other supplement is
scored over condition means, so the well-level figures are not set beside it. The
comparison is made at condition level, in its own section.

## Checks made before scoring

- input bytes against the source record;
- the replicates of every design numbered from 1 to its number of wells, and that
  number against the 590 nm condition table;
- factor values that differ from the 590 nm condition table: 0. CoCl2 and PQQ are
  in mM here and in µM there, so they are compared after multiplying by 1000, to a
  relative tolerance of 1e-12; the other four are compared as written;
- conditions of that table absent here: MPOB_001;
- MAE, MSE and R² stated in the delivered file against a recalculation from its
  prediction arrays, for all 16 models: largest absolute difference 1.05e-09;
- one held-out prediction per design in every model, which ties the grouping of wells
  into designs to the scored rows.

## Definitions

RMSE = sqrt(mean((observed - predicted)^2)); MAE = mean(abs(observed - predicted)).
Errors are pooled over held-out wells, never averaged per fold.
Conventional R² = 1 - SSE/SST about the overall observed mean.

## Errors

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² |
|---|---:|---:|---:|
| Neural Regressor | 0.759732 [0.617794, 0.912031] | 0.569652 [0.473254, 0.687688] | 0.294603 |
| Random Forest Regressor | 0.626081 [0.478312, 0.768971] | 0.450271 [0.355088, 0.553431] | 0.520957 |
| Support Vector Regressor | 0.663833 [0.491118, 0.838377] | 0.461647 [0.366755, 0.569453] | 0.461444 |
| Kernel Ridge Regressor | 0.792008 [0.626436, 0.962325] | 0.584943 [0.477811, 0.708378] | 0.233394 |
| K-NN Regressor | 0.859493 [0.669794, 1.04608] | 0.611711 [0.489078, 0.747474] | 0.0971877 |
| Gaussian Process Regressor | 0.898492 [0.687881, 1.11083] | 0.656059 [0.536074, 0.800096] | 0.0134002 |
| Gradient Boosting Regressor | 0.570594 [0.429732, 0.719243] | 0.404667 [0.330278, 0.494566] | 0.602106 |
| TPOT Regressor 1 | 0.541063 [0.399314, 0.710386] | 0.380524 [0.312072, 0.468315] | 0.642227 |
| TPOT Regressor 2 | 0.594918 [0.44136, 0.762029] | 0.416597 [0.338168, 0.508179] | 0.567459 |
| TPOT Regressor 3 | 0.588746 [0.435225, 0.764732] | 0.412859 [0.338436, 0.508117] | 0.576388 |
| TPOT Regressor 4 | 0.588948 [0.450701, 0.757581] | 0.427227 [0.353984, 0.515296] | 0.576097 |
| TPOT Regressor 5 | 0.595708 [0.461604, 0.745753] | 0.434953 [0.362518, 0.525672] | 0.56631 |
| TPOT Regressor 6 | 0.57386 [0.433418, 0.738695] | 0.413829 [0.34167, 0.506012] | 0.597538 |
| TPOT Regressor 7 | 0.549638 [0.399083, 0.73127] | 0.377549 [0.308017, 0.469423] | 0.630797 |
| TPOT Regressor 8 | 0.583689 [0.443561, 0.742766] | 0.424417 [0.345889, 0.512897] | 0.583633 |
| Ensemble Model (L1) | 0.560216 [0.417274, 0.727225] | 0.395737 [0.324202, 0.486675] | 0.616449 |

## Uncertainty and interpretation

B=2000; seed=0; NumPy default_rng/PCG64; pointwise 95% percentile intervals.
Whole designs are resampled, keeping all four replicates of a candidate or all 16 of
the control; the error stays replicate-weighted, matching the delivered score.
The intervals condition on the delivered predictions and the observed experiment. They
omit retraining variability and do not establish transfer to new plates or runs; shared
plate effects and overlapping training folds are not modeled by resampling designs.
These are descriptive percentile intervals, not simultaneous or calibrated
model-selection tests. Do not infer a stable winner among the 16 models from a
point-score ordering alone.
No ranking metric is given for the 16 models: the errors are at replicate level, and
no paired comparison among them is made.

## Beside the 590 nm benchmark, on condition means

n=69 conditions, the ones both ART and the benchmark scored; units:
condition means of delivered AUC_590 units (net of the first read, 48 h).
ART is scored on its one held-out prediction per design against the condition mean.
The benchmark models are scored from their saved held-out predictions on the same
conditions and against the same target. The mean of ART's wells and the benchmark's
target differ by at most 0.0005.

| Model | RMSE [95% interval] | MAE [95% interval] | Conventional R² | Spearman |
|---|---:|---:|---:|---:|
| ART ensemble | 0.516613 [0.347378, 0.70098] | 0.336764 [0.253213, 0.43738] | 0.664613 | 0.81179 |
| Random forest | 0.639032 [0.392399, 0.894551] | 0.394566 [0.289057, 0.525079] | 0.486832 | 0.765937 |
| Gradient boosting | 0.584919 [0.365523, 0.802891] | 0.363605 [0.265979, 0.480906] | 0.570062 | 0.821765 |
| Gaussian process | 0.570376 [0.399057, 0.772366] | 0.387753 [0.298605, 0.495161] | 0.591175 | 0.697284 |

Paired difference in error, ART minus the model, over the same 100000 resampled
sets of conditions:

| Model | Error | ART minus model | 95% percentile interval | 95% basic interval |
|---|---|---:|---:|---:|
| Random forest | RMSE | -0.122419 | [-0.216508, 0.00661471] | [-0.251452, -0.0283294] |
| Random forest | MAE | -0.0578016 | [-0.134471, 0.0185179] | [-0.134121, 0.0188673] |
| Gradient boosting | RMSE | -0.0683055 | [-0.159215, 0.0420148] | [-0.178626, 0.0226039] |
| Gradient boosting | MAE | -0.0268411 | [-0.100319, 0.045753] | [-0.0994353, 0.0466368] |
| Gaussian process | RMSE | -0.0537632 | [-0.135748, 0.0401107] | [-0.147637, 0.0282213] |
| Gaussian process | MAE | -0.0509889 | [-0.130784, 0.029993] | [-0.131971, 0.0288065] |

No claim is made that one model predicts better than another.
All intervals in this section come from 100000 resamples of conditions with seed 0.
They are pointwise and are not adjusted for the 6 comparisons. The basic
interval is twice the estimate minus the percentile bounds.
All 6 percentile intervals include zero.
The percentile interval with a bound nearest zero is Random forest RMSE: 0.0066 from zero on a width of 0.22.
The two kinds of interval disagree about zero for Random forest RMSE, so for that comparison the answer depends on how the interval is formed.
The comparison is not a controlled one:

- MPOB_001 is not among these conditions. ART never saw it. The benchmark models
  had it in their training folds when they predicted the other conditions.
- ART was cross-validated in 10 partitions; the benchmark left one condition out at
  a time, so each of its models was trained on more conditions per prediction.
- ART's training table has one row per well; the benchmark models were fitted to
  condition means.
- The person who ran ART states that it chose its models and its ensemble weights
  inside each partition, from that partition's training designs only
  (gap:r2_art_590_run_not_held). That is not checked here; if it did not, its
  held-out error is optimistic.
- ART's run was made in November 2026, after the benchmark.

RUN_METADATA.json binds source bytes, code revision and hashes, environment, settings
and outputs.
