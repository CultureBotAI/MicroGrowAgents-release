# Round-2 shared MP_plus controls: primary-AUC sensitivity

This new supplementary analysis addresses [issue 1253](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1253).
It is a retrospective activity, separate from the original campaign. It changes no frozen
endpoint, result, input, output or source pin. The machine-readable source and result binding is
[the analysis receipt](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/sensitivity/round2_shared_control_auc_2026-10-07.json).

## Recommendation and scope

The five candidates carried into validation remain the point-estimate top five under all three
normalizations. This supports that set as a **descriptive within-run selection** under the two
examined shared-effect assumptions. It does not support treating the entire ordering as invariant:
the top two exchange positions, other candidates move up to 16 ranks, and fifth-place membership
has appreciable uncertainty under ratio normalization. Retain the historical results and report
the sensitivity separately when making cross-plate comparisons.

The controls show plate-associated differences for MP_plus. Subtraction assumes a common additive
effect on AUC; division assumes a common multiplicative effect. Neither is established for other
media by this layout. Each candidate occurs on only one plate, so candidate-specific plate effects
cannot be estimated. No stronger claim about independent runs, equivalence of plates, or a
universally best candidate is justified. Such inference needs candidates independently repeated
across plates and runs. No result here requires a frozen artifact to be replaced.

## Verified input contract

- Endpoint: signed trapezoidal 590 nm absorbance AUC after subtracting each well's first reading,
  over 144 observations from 0 to 47.665833 h. Negative contributions are retained.
- 69 designed media, four wells each, plus four MP_plus controls on each of four plates: 292 wells.
  Each designed medium occurs on exactly one plate. The assignment workbook also contains 48 Nd
  calibration assignments, excluded from this growth analysis.
- All measured wells are included, including eight that fail the fitted-curve quality criterion.
  No curve fitting is performed here. A pooled 24 h absorbance CV is not used.
- Four raw exports and the well-assignment workbook match `frozen_baseline.json`. The retained
  `outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv` matches its existing pin in
  [the exploratory input inventory](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/exploratory/anova_factor_decomposition_v1.yaml).
  Recalculation from raw readings agrees with every retained AUC within 4.45e-16 absorbance · h.
- The five validation candidates are fixed from `scripts/analyze_growth_auc_primary.py`; their
  evaluation here does not redefine the historical basis for selecting them.

## Control variation

Units are absorbance · h. SD uses n−1. Each mean interval is a two-sided t interval with df=3;
it assumes independent, approximately normal well errors. These are within-run well intervals,
not between-run intervals. The separate output tables also give empirical bootstrap intervals
and six descriptive differences among plate means, without a family of significance tests.

| Plate | MP_plus wells | n | Mean | SD | Mean 95% t interval |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | A02, A05, D08, F01 | 4 | 4.1371 | 0.3208 | 3.6267–4.6475 |
| 2 | C03, D03, E01, F06 | 4 | 3.8960 | 0.2163 | 3.5519–4.2401 |
| 3 | A12, D09, E06, G03 | 4 | 3.4993 | 0.2169 | 3.1541–3.8444 |
| 4 | A09, C06, G12, H10 | 4 | 3.9394 | 0.1329 | 3.7279–4.1509 |

The largest mean exceeds the smallest by 0.6378 absorbance · h (18.23% of the smallest).
Plate 3 has the lowest control mean. Its candidates consequently rise under normalization;
MPOB_059 moves from rank 46 to 30. This does not identify the cause of the difference or prove
that applying the control correction removes candidate-specific effects.

## Candidate rankings and uncertainty

“Unnormalized” below still means within-well baseline-subtracted AUC. The other two estimates
subtract or divide by the candidate's own plate mean control AUC. Controls are excluded from
candidate ranking. Rankings descend from the largest effect, with average ranks for ties.

| Comparison | Spearman | Kendall tau-b | Shared top five | Largest rank change |
| --- | ---: | ---: | ---: | ---: |
| Unnormalized vs subtracted | 0.9324 | 0.8048 | 5/5 | 16 |
| Unnormalized vs ratio | 0.9301 | 0.7997 | 5/5 | 16 |
| Subtracted vs ratio | 0.9990 | 0.9847 | 5/5 | 2 |

The fixed validation set is exactly the point-estimate top-five set for this endpoint:

| Candidate | Plate | Unnormalized rank | Subtracted rank | Ratio rank | Top-five bootstrap frequency: unnormalized / subtracted / ratio |
| --- | ---: | ---: | ---: | ---: | --- |
| MPOB_008 | 1 | 1 | 2 | 2 | 1.0000 / 1.0000 / 1.0000 |
| MPOB_058 | 4 | 2 | 1 | 1 | 1.0000 / 1.0000 / 1.0000 |
| MPOB_041 | 2 | 3 | 3 | 3 | 0.9999 / 0.9999 / 0.9993 |
| MPOB_045 | 2 | 4 | 4 | 4 | 1.0000 / 0.9999 / 0.9975 |
| MPOB_068 | 2 | 5 | 5 | 5 | 0.9809 / 0.9711 / 0.8943 |

MPOB_008 and MPOB_058 each have a 95% bootstrap rank interval of 1–2 in every method.
For MPOB_068 the interval expands from 4–5 unnormalized to 4–6 subtracted and 4–7 for the ratio.
Under ratio normalization, the largest alternative top-five frequencies are MPOB_039 (0.0504)
and MPOB_032 (0.0336). Frequencies are resampling summaries, not posterior probabilities or
selection-adjusted significance statements. All 69 candidates, effect intervals and rank shifts
are reported in `candidate_estimates.tsv`.

## Shared-control bootstrap

50,000 iterations; NumPy `default_rng`/PCG64 seed 20261007. Within each iteration:

1. Sample four control wells with replacement independently for each plate.
2. Sample four wells with replacement independently for each candidate, preserving its plate.
3. Reuse the same plate-control mean for every candidate on that plate. Reuse candidate draws
   across all three methods, preserving the covariance induced by the shared reference.
4. Rank all 69 effects together and summarize the joint draws. Ties at the fifth position split
   the remaining membership weight equally.

Effect and rank intervals are pointwise 2.5th–97.5th percentiles. Four wells per group limit
tail estimation; resampling assumes exchangeable well errors and cannot recover unobserved
well dependencies or new-plate variation. The maximum Monte Carlo SE for a membership frequency
is 0.00224 at this iteration count; this is distinct from experimental sampling uncertainty.

Every observed control AUC is positive (minimum 3.2547). No draw has a zero, negative or
numerically near-zero denominator, neither control interval crosses zero, and all 50,000 complete
ranking iterations are usable. The implementation retains signed ratios, marks exact zero
denominators undefined, reports instability flags and finite-effect counts, and excludes an
undefined ranking iteration as a whole. It never clips denominators or ranks a reduced field.

## Relation to existing work

- `regenerate_response_surface_grid.py` already compares 590 nm unnormalized and own-plate
  control-subtracted AUC response surfaces. With the control included, the saved nested R² values
  are 0.6453 and 0.5885. Prediction skill is not ranking agreement or shared-control uncertainty.
- The earlier `build_metric_sensitivity_table.py` tau=0.8090 and identical top five concern
  **740 nm** AUC, not the endpoint evaluated here. The numerical similarity to the new tau is
  coincidental; the source artifacts and endpoints remain distinct.
- `analyze_round2_plate_blocked_response_surface.py` addresses Nd absorbance, not growth AUC.
- `benchmark/benchmark_uncertainty.py` bootstraps condition-level prediction errors. It does
  not resample control wells or propagate shared denominators.

## Reproduction and retained outputs

From an isolated checkout with dependencies installed, point to a read-only source checkout and
choose a destination that does not exist:

```bash
uv run python scripts/analyze_round2_shared_control_auc.py \
  --input-root /path/to/source-checkout \
  --output-dir outputs/supplementary/round2_shared_control_auc_new \
  --seed 20261007 --iterations 50000
```

The source revision is recorded in the receipt. The full local run is retained at
`tmp/handoffs/round2-shared-control-auc-2026-10-07/analysis-reviewed/`: `REPORT.md`, input well AUC,
control summaries and differences, candidate estimates, rank agreement, a compact PNG/PDF plot,
and `RUN_METADATA.json`. These analysis artifacts were not uploaded or added to the frozen
baseline. The tracked receipt records their hashes, source pins, environment and code hashes.
The CLI refuses an existing destination and verifies input hashes again after execution.

`provenance/sensitivity/round2_shared_control_auc_od_h.png` is the plot with its AUC axis in
OD·h, the unit this page calls absorbance · h. Only that axis label differs from the run's own image,
whose hash the receipt records. `scripts/adhoc/draw_shared_control_figure_20261203.py` draws it from
the run's tables. `provenance/sensitivity/round2_shared_control_auc_od_h_panels.png` is the same plot
labelled A, B and C and drawn at its printed size, so its text sizes are the printed ones (#1925):
`--panel-letters --print-size 6.5 2.6`. Each title then follows its letter on two lines. `--pdf`
also writes the PDF. The data, axes and colours are those of the plot above.
