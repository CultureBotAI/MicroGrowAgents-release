# Held-out prediction error of the delivered 590 nm ART run

This folder holds the two delivered files behind ART's held-out score at 590 nm, and a
summary of their prediction errors
([#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787)). It sits beside
[the benchmark supplement](../prediction_error_supplement/README.md), which holds the 590 nm
benchmark and surface predictions. This summary reads two of that supplement's inputs.

Recorded outputs: [technical report](results/REPORT.md), [metric table](results/metrics.tsv),
[condition-level table](results/condition_level.tsv), [structured summary](results/summary.json)
and [execution receipt](results/RUN_METADATA.json). They were regenerated on 2026-11-25 after
the factor check changed its reference (#1805): the two tables and the structured summary are
byte-identical to the ones before, and the report and the receipt describe the new check.
They were regenerated again on 2026-12-01 (UTC) for
[#1836](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1836): the report now gives
the answer about how ART chose its models, and `sources.json` records the terms; again only
the report and the receipt changed.

**This is ART's reported result** (owner decision of 2026-11-24, #1787). Wherever the score
is given, say with it that the run was made in November 2026 and that it left design
`MPOB_001` out.

## What is here

| File | What it is |
| --- | --- |
| `inputs/art_cv_590.csv` | ART's cross-validated metrics: 16 models, each with a held-out prediction for every well |
| `inputs/art_training_590.csv` | The table ART was trained on: 288 wells of 69 designs, six factors and `AUC_590` |
| `sources.json` | Where the two files came from, the path of each in the delivered archive, its hash and size, and the terms they ship under |

The files are unchanged copies. The archive they came in also holds ART's recommendations,
its model files and its training-fit metrics; none of those is kept here (#1670). For the
same reason the archive's own hashes and the source commit are not recorded here: they are
kept with the downloaded archive, outside the repository (#1677).

**Terms.** The source repository states no licence. Tracking these two files puts them in
the public tree; that they ship is the owner's decision, made by merging them
([#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787)). *(2026-11-30: the
person who ran the run gave CC BY 4.0 for both files, and released five more of the run's
files, tracked in [`../art_590_run/`](../art_590_run/README.md); see
[the terms record](../deposit/operator_terms_2026-11-30.json). `sources.json` records these
terms since the regeneration of 2026-12-01 (UTC).)*

## What the delivered run is

As its own records state: made on 2026-11-22 and 2026-11-23, its settings decided on the
22nd and the run itself from 06:57 to 10:43 UTC on the 23rd, with 10 cross-validation
partitions and seed 10. One design, `MPOB_001`, was left out of training because its
replicates diverge, so the table has 288 wells of 69 designs.

## What was checked

- **In this folder, by the script on every run:** the input bytes against `sources.json`;
  the designs, their replicate counts and their replicate numbers; the six factor columns
  against the 590 nm condition table; each stated MAE, MSE and R² against its own
  prediction array; and that every replicate of a design carries one held-out prediction,
  which ties the grouping of wells into designs to the rows that were scored.
- **The factor check and its reference**
  ([#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805)). The reference is
  `surface_raw_conditions_590.tsv` of the benchmark supplement, used only if its bytes and
  size are the ones that supplement's `sources.json` records. It has one row per condition:
  70 conditions, of which this run has 69. The one absent here is `MPOB_001`, and the script
  refuses any other difference in the two sets. A well is matched to its condition by the
  design in its line name. `Phosphates`, `NH4SO4`, `Succinate` and `Methanol` must equal the
  condition's values as numbers. `CoCl2` and `PQQ` are in mM in the ART table and in µM in
  the condition table, so the ART value times 1000 must equal the condition's value, to a
  relative tolerance of 1e-12. All 288 wells pass with no differing value. The number of
  wells of each design must equal the condition table's `n_wells`.
- **Once, against local data** (`scripts/adhoc/verify_art_590_delivery_1787.py`, 2026-11-24):
  `AUC_590` of all 288 wells equals a recalculation from this repository's raw plate reads,
  net of the first read, by the trapezoid rule. The largest difference is 3.6e-15. The reads
  end at 47.67 h, so the 48 h window cuts nothing. The delivered table that says which well
  holds which design equals this repository's own well-assignment workbook for all 292
  wells. The raw reads and the workbook are deposit members and are not tracked, so this
  check is not repeated in CI. A reader with the deposit can repeat the recalculation of
  `AUC_590` from the raw reads and the workbook. The comparison with the delivered mapping
  table cannot be repeated, because that table is not released.
- **In this folder, for the comparison:** the benchmark's saved held-out predictions against
  the pin their own supplement holds, and the benchmark's observed condition means against
  the means of ART's wells (they differ by at most 0.0005, which is rounding).
- **Replicate numbers.** The `-r1` to `-r4` in a line name (`-r1` to `-r16` for the media
  control) follow the delivered run's rule (wells of a design sorted by plate and well).
  They are not the `Replicate` column of the well-assignment workbook; join wells to designs
  by plate and well, not by replicate number.

## Reproduce the summary

From an installed checkout, into an absent destination:

```bash
uv run python scripts/summarize_art_590_prediction_errors.py \
  --output-dir outputs/reproduction/art-590-prediction-errors \
  --iterations 2000 --seed 0
```

It needs no download, database, model file or model fit. `--iterations` sets the resamples
of the well-level table. The condition-level section always uses 100,000 resamples of
conditions, with the same seed.

## How to read the score

- **Over wells.** Every replicate of a design carries the same held-out prediction, and the
  error in the metric table is taken over wells.
- **Beside the 590 nm benchmark, over conditions.** The benchmark of the other supplement is
  scored over condition means, each predicted with that condition left out. ART's one
  prediction per design can be scored against the condition mean too. The condition-level
  table does that for ART's ensemble and the three benchmark models, on the 69 conditions
  both have, with the paired difference in error from 100,000 resamples of conditions. The
  owner allowed this comparison on 2026-11-24, with no claim that one model predicts better
  than another.
- **How far the differences are from zero.** All six percentile intervals of ART's error
  minus a model's include zero. Five lie well inside their intervals. One is at the edge:
  against the random forest, for RMSE, the interval ends less than 0.01 above zero, and a
  basic bootstrap interval excludes zero there. The report gives both kinds of interval for
  every comparison.
- **It is not a controlled comparison.** `MPOB_001` is not among the 69 conditions: ART
  never saw it, and the benchmark models had it in their training folds. ART was
  cross-validated in 10 partitions and the benchmark left one condition out at a time. ART's
  training table has one row per well; the benchmark models were fitted to condition means.
  The person who ran ART states that it chose its models and ensemble weights inside each
  partition, from that partition's training designs only (`gap:r2_art_590_run_not_held`).
  The run's log shows the search and the ensemble fit repeated ten times in
  cross-validation; that each used only its partition's training designs is not checked
  here. If it did not, its held-out error is optimistic. ART's run was made after the
  benchmark.
- **The well-level score is not ranked against condition-level metrics**, in either
  direction.
