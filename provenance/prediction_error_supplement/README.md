# Retained prediction error supplement

This directory owns the supplementary metric inputs and account for
[#1358](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1358).
It preserves the retained targets and predictions; no model fitting, curve fitting,
endpoint substitution or change to the historical R² >= 0.9 fitted-parameter
inclusion rule is part of this activity.

It holds five populations, all at 590 nm: the held-out benchmark and four
response-surface targets. It holds no ART population. ART's held-out error is
summarized from the delivered 590 nm run in
[the sibling folder](../art_590_prediction_errors/README.md), which reads two of
this folder's inputs
([#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805)).

Recorded outputs: [technical report](results/REPORT.md),
[metric table](results/metrics.tsv), [paired differences](results/paired_differences.tsv),
[structured summary](results/summary.json) and [execution receipt](results/RUN_METADATA.json).
The receipt records a clean code commit; all four report/numerical outputs were
repeated byte-for-byte in a separate destination. Execution receipts retain their
own timestamps and commands.

The results were regenerated on 2026-11-25 without the ART rows (#1805). The 12
rows of `metrics.tsv` are byte-identical to the same rows recorded on 2026-10-10,
and `paired_differences.tsv` is byte-identical as a whole. In `summary.json` the
ART entries are gone and no other value changed. The report lost its ART table
and sentences. `scripts/adhoc/compare_regenerated_error_results_1805.py` makes the
comparison against a Git revision. The script no longer reads
`frozen_baseline.json`, so the receipt no longer records that file's hash.

## Reproduce the supplement

From an installed checkout, choose an absent destination:

```bash
uv run python scripts/summarize_retained_prediction_errors.py \
  --output-dir outputs/reproduction/retained-prediction-errors \
  --iterations 2000 --seed 0
```

The six tables that [sources.json](sources.json) lists are tracked in `inputs/`,
and the command reads no other input. A file in `inputs/` that the source record
does not list belongs to another record and is not read here. No download,
database, model file or model refit is required. Existing destinations, including
dangling symlinks, are refused. `--dataset benchmark_590` runs a single-population
canary after verifying the complete source inventory.

The command writes `metrics.tsv`, `paired_differences.tsv`, `summary.json`, a
technical `REPORT.md` and `RUN_METADATA.json`. The receipt records input hashes,
code revision and hashes, environment, settings, excluded identities and output
hashes. Input hashes bind the captured bytes used by the calculation.

## Source and execution identity

[sources.json](sources.json) records unchanged copies, original paths, SHA256s,
sizes and whether a pre-existing frozen pin applies. A newly recorded fingerprint
is not evidence that the original activity checksummed its input.

- **Benchmark:** 70 condition-level observations, six-decimal saved predictions;
  original metadata and four-decimal score table are retained. Existing numerical
  adoption covers these predictions in
  [the accepted current-run account](../reproduction/current_run_adoption_2026-10-06.json),
  inheriting the `held-out-benchmark-590-uncertainty` evidence from
  [the producer replay receipt](../reproduction/producer_replays_2026-10-05.json).
- **Surfaces:** separately retained full-precision condition tables for raw and
  control-subtracted targets, with their shared skill table. The accepted
  `response-surfaces-590` replay covers the numerical tables. Only the
  control-included fits have saved condition-level predictions: 70 AUC rows and
  69 fitted-slope rows. The missing MPOB_009 slope remains excluded. The
  control-excluded skill rows belong to separately fitted models and are not
  rescored by deleting a prediction from the included-control fits.
- **Used by the sibling folder:** `benchmark_predictions_590.tsv` and
  `surface_raw_conditions_590.tsv` are also read by
  `scripts/summarize_art_590_prediction_errors.py`, each checked against the hash
  and size recorded here. Changing either file or its entry changes that summary.

## Statistical scope

RMSE and MAE use pooled held-out residuals in each target's units. Conventional
R² uses deviations from the overall observed mean. The historical surface
`r2_nested` instead uses the leave-one-condition-out fold-mean baseline error.
Both scores are reported with distinct names. For a fixed target and denominator,
RMSE and either score give the same model ordering.

Benchmark target rounding differs slightly from the surface target representation.
These populations are not combined into a model leaderboard.

Intervals are paired, pointwise percentile summaries over retained predictions.
Condition rows are resampled, the same rows for every model of a population. The
intervals do not include retraining variability, recover new-plate replication or
model shared plate effects. [The existing percentile-interval limitation](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/945)
remains separate; this supplement does not replace the recorded R² intervals.

Top-five recovery is undefined when ties cross its cutoff. The fold-mean baseline
has no ranking interpretation; the older 5/70 chance expectation is retained in
its source table, not replaced by a rank of fold means. Gompertz residual
diagnostics and any change to its historical inclusion rule would require
separate work.
