# Observed-window growth AUC analysis

Related work: #925 (48-well), #926 (Round-1 sparse observations), #927 (response identities).

## Reproduce

```bash
uv run python scripts/analyze_growth_auc_primary.py --data-root /path/to/data-checkout --out-dir outputs/growth_auc_primary
```

The data checkout must contain the retained 48-well long CSV and Round-1 plate TSVs.
The producer refuses a nonempty output directory. It writes per-well values, all
contrasts, a PNG/PDF plot and `RUN_METADATA.json` with input hashes, versions,
comparison-family definitions and the retrospective status. It does not run a
growth-curve fit or any agentic model. The older peak producer and frozen outputs
are unchanged. The required inputs are local campaign data; this command does not
provide public access to them.

`provenance/reproduction/round2_48well_growth_2026-12-03.json` records each medium's mean and SD
and the six comparisons for three metrics. It also repeats the `auc_above_first` comparisons with
single high reads replaced: each stays below Holm p = 0.05. The raw peak does depend on those reads.

## Dense 48-well time course

The primary response is `auc_above_first`: signed trapezoidal integration of the
blank-corrected trace after subtraction of its first observed value. The blank is the
mean of eight wells that were left empty, not of uninoculated medium (operator,
2026-12-08; [section 0g](EXPERIMENTALIST_QS_RESOLVED.md)); it cancels in this response
and not in the measures that keep the first reading (raw area, peak, endpoint). All 21
wells retain all 145 reads over 0.3258–48.3258 h. The producer rejects missing reads,
missing condition/well identities, a physical well assigned to multiple conditions,
nonfinite values and mismatched time grids; it does not extrapolate, smooth, clip
negative differences or exclude wells. This is an outcome-aware retrospective
choice, not a prospective endpoint registration.

The six comparisons are five candidates versus `ctrl_media`, and `ctrl_media`
versus `MP`. Two-sided Welch p-values are Holm-adjusted together across all six.
Reported 95% confidence intervals are pointwise intervals for absolute mean
differences, not simultaneous intervals. Each secondary metric has its own
six-comparison family: `auc_blank_corrected`, `peak_robust`, `peak_raw`, `endpoint`.
Small within-plate replicate counts do not establish across-plate reproducibility.
Plot bounds include signed observations and displayed uncertainty, and the interval
label is computed from the validated observations rather than a fixed caption.

## Sparse Round-1 observations

`check_round1_growth_nd_pairing.load_growth` supplies the existing plate-specific
column harmonization. The retained `plate1.tsv`, `plate2.tsv` and `plate3.tsv` are
authoritative for condition/well identity; the generated pipetting suggestion is
not the executed layout (see the input directory's `README_FACTOR_IDENTITY.md`).

The producer verifies all 288 physical plate/well pairs (A1–H12 on each plate),
four controls per plate, four wells per design on one plate, complete readings at
17/30/46 h and the exact design identities MPOB_001–MPOB_069.
`sparse_auc_observed_17_46` integrates the observed unblanked OD. The separate
`sparse_auc_above_17h` integrates change above the first observed value. Neither
includes the unobserved 0–17 h interval, and the 17 h reading is not an inoculum
measurement. Inferred wavelength provenance remains qualified. These sparse
summaries are not interchangeable with full growth-curve AUC in another round.

Own-plate Welch comparisons cover all 69 designs; Holm and BH columns are emitted
separately for each metric. Percentage changes are undefined when the reference
mean is zero or negative; the absolute difference and its interval remain valid.
Endpoint values remain separately named. Recipe, instrument and observation-window
differences still preclude a simple cross-round replication claim.

## Factor-response audit

The machine-readable `provenance/growth_auc_response_inventory_20260917.json`
records each retained named-response artifact, preprocessing identity, estimator,
input and output hashes, and the registered quadratic source identities. All nine
named-response input hashes and both quadratic source hashes match the current
local files; every named response column is present. This verifies identity, not
predictive validity or an AUC interpretation of peak responses.

The following identities are established by the retained producers and metadata:

| Artifact family | Actual response | Role |
|---|---|---|
| Named-response `r2_740_AUC` | `AUC_740_mean`, raw integral | Historical channel/preprocessing sensitivity |
| Named-response `r2_740_auc_above_baseline` | `delta_AUC`, baseline-subtracted 740 nm | Historical alternative channel |
| Named-response peak/600 nm variants | Explicit peak or sparse/single-read response in each metadata file | Separate named sensitivities |
| `prepare_response_reference.py`, `quadratic_absolute740` | `max_Abs740_absolute` | Frozen peak reference |
| `prepare_response_reference.py`, `quadratic_delta590` | `max_delta_590_mean` | Frozen baseline-subtracted peak reference; not AUC |
| Held-out 590 nm benchmark | `AUC_590_mean` | Prediction benchmark, not a Sobol factor ranking |
| Automated Recommendation Tool output | `AUC_740` | Separate channel and model; ART is not an aligned-rank-transform analysis here |

The audit included ignored artifacts under `outputs/sobol_named_response`,
`outputs/table_s2_benchmark_590`, `outputs/round3_recommendations`, and the
registered reference producers. No baseline-subtracted 590 nm AUC Sobol ranking
is supplied by that reviewed set. This is a scoped finding, not a claim about
unsearched external records. No peak ranking is relabeled as AUC. A new AUC-specific
factor-importance estimate would be a separate analysis; this change performs no
such fit and does not alter any registered study reference, criterion or outcome.

## Matched neodymium axis

The joint depletion analysis retains the arsenazo culture's own 6 h OD read paired
with its 6 h residual-Nd measurement. Dense-screen or 48-well AUC cannot replace
that coordinate because those growth traces come from different cultures and
cultivation formats. This producer never reads or modifies the Nd artifacts.
