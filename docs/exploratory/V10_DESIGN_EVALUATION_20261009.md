# Design-only evaluation of the two executed designs, v10 and matrix_20260129 (2026-10-09)

**Status:** new, post hoc, exploratory and design-only analysis, pre-specified before any design metric was computed on either real matrix in this branch.
- **Plan:** `provenance/exploratory/v10_design_evaluation_v1.yaml`, sha256 `c0e5141bb491ebf403ba0a0cc3451d8a8dab32df6379884c4b7eeecd4e8c6c83`. It was committed at `482cd02` (2026-10-08 22:40 UTC), then pushed, and has not been edited since.
- **Amendments:** `provenance/exploratory/v10_design_evaluation_v1_amendments.yaml`, sha256 `f9d67ed5fc3c2ef088a8be56ccd15237d7de71767e4a670a62fc5b09aa5c55e9`. They were pinned as `AMENDMENTS_SHA256` in `1455ef9`, before the canary.
  - A1–A5 settle contradictions and gaps inside the plan. The file also records the implementation's literal readings of ambiguous keys and an exposure after the freeze (see [Blinding](#blinding-and-exposures)).
  - None of them changes an input, a metric definition, a baseline, a seed or a run-size setting.
- **Reviews:**
  - The draft plan had an independent, read-only review on synthetic data before the freeze: #1291, 29 findings (14 statistics, 15 provenance), all applied before the plan was committed.
  - The implementation had two independent, read-only reviews against the plan before the canary, one for plan conformance and one for correctness and safety, on synthetic data only: #1293. Every finding was fixed in `1455ef9`.
- **Scope:** design-only. No growth, Nd, fit or other response is read anywhere. Nothing here changes a frozen input, output, pin, golden, `frozen_baseline.json` entry, reported result or manuscript claim.
- **Names** are fixed by the plan:
  - `v10` is round 1's executed matrix, generated 2026-01-30, methanol 15–150 mM.
  - `matrix_20260129` is the matrix round 2 executed, methanol 15–500 mM. It is never called v10 here, although its archive member is named `design_matrix_v10.csv`.
  - `round1` and `round2` are their executed plate layouts.
  - `MPOB_k` is row k of one design only. The same ID names different media in the two rounds.

## Bottom line

**Both executed designs lie inside their own boxes and constraints. Against designs drawn the way the generator drew its candidates, each sits at or near the extreme of its own baselines on MaxPro, D-efficiency and mean SPV, and on maximin except v10's log-scale value against filtered Sobol (79.2), in each metric's stated direction. The largest VIF is near that extreme only for v10 on the log scale (0.5–4.4) and elsewhere sits at 6.2–60.4. Their projections give a mixed picture that depends on the baseline type and the scale.**

Every result below is a descriptive position within a stated reference distribution. No design is called better, no composite score is formed, and v10 and matrix_20260129 are reported in parallel, each against its own baselines and box, never ranked against each other.

- **Bounds and constraints.** Neither design has a value outside its declared bounds, an osmolarity above 800 or a C:N ratio outside the strict 2–100 window: 0 violations in 69 rows each. This is a computed check, which the generator's fixed "100%" string is not (#1287).
- **Full-dimensional space filling (Q1).** On both the unit and the log scale, each design's MaxPro (lower is better) is below all 1,000 replicates of its pool-subset, filtered-LHS and uniform baselines (percentile 0).
  - Against filtered Sobol, MaxPro sits at percentile 3.2 (unit) and 3.3 (log) for v10, and 6.6 and 5 for matrix_20260129.
  - Maximin (higher is better) is at percentile 97.1–100 against pool-subset, filtered-LHS and uniform baselines.
  - Two qualifications. With ε = 0, v10's MaxPro sits at percentile 46.7 among filtered-Sobol replicates on the unit scale (80.5 against a median of 82.1; 3.3 points below 50, just outside the 3.2-point band) and at 60.6 on the log scale, so that comparison depends on ε. v10's unit-scale CD2² is above the filtered-Sobol median (61.2).
- **Projections (Q2): a trade-off, not a verdict.**
  - **Unit scale.** The most thinly covered factor is PQQ in both designs (40 and 45 of 69 bins occupied), and the thinnest pair occupies 38 of 64 cells in both. Against filtered Sobol these sit at percentile 0 (v10's factor and both pairs) and 2.95 (matrix_20260129's factor). Against pool-subset and uniform baselines they are at or above the median.
  - **Log scale.** The thinnest pair occupies more cells than nearly every baseline replicate's thinnest pair (percentile 99.85–100).
  - The largest KS distance from uniform is at percentile 0–10 for both designs on both scales (lower is closer to uniform).
- **Estimability (Q3).** For the full quadratic model, each design's D-efficiency is above every baseline replicate (percentile 100), and its mean scaled prediction variance is below every one (0). This holds on both scales and both reference sets.
- **ctrl_media (Q4), descriptive.**
  - v10's nearest condition to the reference medium is closer than in most baselines on both scales (percentile 9.1–27).
  - matrix_20260129's is farther than in most on the unit scale (79.9–89.2) and closer than in most on the log scale (26.65–35.8).
  - Both designs put more points in PQQ's lowest decade (14 and 12) than the median of any baseline type (6).
- **Typicality of v10 (Q5).** On the optimiser's own objective, the raw-mM criterion, v10 is lower than 26 of the 49 sweep designs (95% Wilson interval for the share, 0.394–0.663). The plan's precision rule does not separate that from the middle.
  - On unit and log MaxPro, v10 is lower than 40 of 49 (0.686–0.900).
  - On the smallest 2-D distance, it is higher than only 3 (unit) and 2 (log) of 49.
- **Layouts (Q6).**
  - **Round 1's plates** are the matrix's row order cut into thirds, with each condition in one half-column.
  - **The primary objective.** On the primary within-plate objective, J_maxpro_unit, the realised partitions sit at the 68.95th (round 1) and 67.72nd (round 2) percentile of 10,000 random partitions.
  - **Near 5 and 95.** Round 1's NH4 Kruskal-Wallis H is at 95.37 and its Total_Phosphate H at 5.71; both are within the layout null's 1.0-point precision of the 5–95 limits, and every other layout percentile lies inside them. About two of the 18 are expected outside 5–95 by chance.
  - **The plan's caveat.** Under a random partition the percentile is uniform on 0–100. No single layout percentile is therefore evidence for or against a within-plate objective.
- **Criterion scale.** The raw-mM criteria the generators recorded are reproduced: 0.962 for v10 and 0.665 for matrix_20260129, both within 3×10⁻¹² absolute.
  - That criterion is lower-is-better and depends on units and on the box.
  - Its PQQ term is set by ε in a third of all pairs.
  - The 0.665 → 0.962 pair therefore does not measure a change in quality (#1286).
- **Blinding.** A reviewer computed four MaxPro values after the freeze, and the operator saw them (incident D1 in the deviation log).
  - They equal this run's unit and log MaxPro for both designs to two decimals, so those four values were not blind.
  - D1 included no baseline, percentile, projection, estimability, layout or seed-sweep value. What was known before the freeze, including a layout-percentile record and a qualitative probe against the baselines, is listed under [Blinding](#blinding-and-exposures).

## What was evaluated

**Designs and boxes.** Each design is scaled by the bounds in its own factors JSON.

| Factor | Declared bounds, mM |
|---|---|
| Total_Phosphate | 0.5–50 |
| (NH4)2SO4 | 1–100 |
| CoCl2 | 0.0002–0.1 |
| Succinate | 0.4–150 |
| Methanol | 15–150 (v10); 15–500 (matrix_20260129) |
| PQQ | 0.00005–0.005 |

**Constraints.** The repository's medium filter (`create_mp_medium_filter`) is applied in raw mM:
- osmolarity: 3·Total_Phosphate + 3·(NH4)2SO4 + 3·Succinate + Methanol ≤ 800;
- C:N: 2 < (Methanol + Succinate) / (NH4)2SO4 < 100, strict.

**Scales.**
- **unit:** u = (x − lo) / (hi − lo).
- **log:** v = (log10 x − log10 lo) / (log10 hi − log10 lo). Methanol spans one decade for v10 and 1.52 decades for matrix_20260129.
- **Sampling.** The designs and every baseline were sampled uniformly on the linear scale, as the generator sampled. The log scale re-expresses the same points. Neither scale is privileged.

**Baselines.** There are four types, each with 1,000 replicates of 69 points per design, drawn under that design's own bounds and constraints:
- **pool_subset:** 69 random rows of the design's own regenerated candidate pool (1,402 rows for v10, 1,147 for matrix_20260129);
- **sobol_filtered:** the first 69 feasible points of a scrambled Sobol sequence. After filtering, it is not a balanced net.
- **lhs_filtered:** Latin hypercube draws with the infeasible points removed. The result is stratified, then filtered; it is not a Latin hypercube.
- **uniform_feasible:** uniform on the feasible region, by rejection.

The plan includes no log-uniform baseline and no design optimised for maximin, MaxPro or discrepancy. The question is how the executed designs compare with designs drawn as the generator drew its candidates.

**Percentiles.**
- **Definition.** "pct" in the tables is the plan's `pct_asc`: the percentage of reference values below the design's value, ties counted half.
- **Reading.** For a metric marked ↓ (lower is better), a small percentile means the design's value is below most references. For ↑ (higher is better), a large percentile means it is above most.
- **Precision rule (the plan's).** The Monte Carlo standard error of a share is at most 0.016 for baselines (B = 1,000), 0.005 for the layout null (N = 10,000) and 0.071 for the seed sweep (K_run = 49). A percentile is not read as differing from 50, or from another percentile, by less than two standard errors of that difference:
  - 3.2 points from 50 for a baseline percentile (marked ° in the tables);
  - 4.5 points between two baseline percentiles with independent references;
  - 1.0 point for the layout null;
  - 14.3 points from 50 for the seed sweep.

**Metrics.** The plan's metrics a–g, all on the unit and log scales unless stated:
- bounds and constraints (raw mM);
- MaxPro with ε = 10⁻⁶ and with ε = 0, maximin, and the squared centred L2 discrepancy (CD2²);
- 1-D bins, KS distances and gaps; 2-D distances, 8 × 8 cells and Pearson correlations;
- D-efficiency, scaled prediction variance (SPV) and VIF, for the full quadratic model. The model has 28 columns, box-centred coding and no plate term. SPV uses 2¹⁴ Sobol reference points: those that pass the design's bounds and filter ("feasible", primary) or all of them ("box", secondary).
- the distance to ctrl_media, and counts in each factor's lowest decade;
- the raw-mM criterion, which documents units and ranks nothing;
- the executed layouts.

The plan names twelve headline metrics, each on both scales; every other metric stays in the full tables.

**Seed sweep (v10 only).**
- **The call.** The repository's exchange optimiser runs on the regenerated v10 pool with the generator's settings: at most 50 iterations, 400 sampled candidates and ε = 10⁻⁶ in raw mM. It is called once per seed, for seeds 0–49 except 42 (K = 49).
- **The gate.** Seed 42 must reproduce v10 (gate c11).
- **The informational run.** A separate run with the 2026-01-29 bounds and pool and seed 42 tests whether today's code reproduces matrix_20260129. It gates nothing.

**Layouts.** The plate membership of the designed conditions is compared with 10,000 random partitions of the 69 conditions into groups of the observed sizes:
- round 1: three plates of 23;
- round 2: 18, 17, 17 and 17.

Edge-well positions and each factor's Kruskal-Wallis H across plates are reported alongside.

**Inputs.** Every input is read-only from the maintainer checkout, under the sha256 the plan pins. Archive members are read in memory and never extracted.

| Input | Used for |
|---|---|
| `data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/design_matrix_v10.csv` (`ent:r1_design_matrix`) | v10 |
| `factors_v10.json` and `candidate_points_v10.csv` in the same directory | v10's box; the pool identity check |
| `data/experimental/plate_designs_v10_maxprooptblock_long__results/plate{1,2,3}.tsv` | round 1's executed levels and layout (factor and layout columns only) |
| members `design_matrix_v10.csv`, `factors_v10.json` and `candidate_points_v10.csv` of `MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz` | matrix_20260129, its box and the pool identity check |
| `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv` (`ent:r2_condition_rollup`) | round 2's executed levels (check only) |
| `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/well_assignment.xlsx` (`ent:r2_well_assignment`) | round 2's layout (authoritative) |
| `outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv` | layout cross-check only (A4), layout columns only |

**Never used:**
- the mis-linked round-2 design entities (errata E2);
- `design_matrix_v10_CORRECTED.csv`;
- the transposed round-1 sheets, the generated protocols, the block assignments and the generated control mapping (`control_mapping_v10.csv`);
- the non-authoritative copies of the round-1 plates;
- every response column;
- the 2026-01-28, 2026-01-30 and v9 archives, whose sha256 values the plan records for reference; the run neither reads nor hashes them.

## Checks and run record

Checks c01–c11 run in order before any metric. A failure of c01–c10 stops the run. A c11 failure does not: the canary records it and finishes so that the owner can decide whether to run without the seed sweep (amendments, `interpretations`), and in the full run it would only have disabled the seed sweep. All of them passed in canary attempt 1 and in the full run, and c01–c03 passed again in summarize. At `1455ef9`, summarize's c01 checked the plan pin but not the amendments pin. The committed amendments file matched its pin, as canary's and full's c01 confirmed (#1305, #1312).

| Check | Observed (full run; the canary matched) |
|---|---|
| c01 plan and amendments | both sha256 values equal the pins in `src/microgrowagents/analysis/design_evaluation.py` |
| c02 tree | HEAD `1455ef9`, clean; the package and library imported from this worktree's `src/` |
| c03 hashes | all 13 inputs and archive members match; the 590 nm table is verified |
| c04 archive members | only the three named regular members were read, in memory (8,020, 875 and 132,296 bytes); nothing was extracted |
| c05 factor order | both headers follow the factors JSON order; the declared bounds are as tabled above |
| c06 shape | 69 × 6 finite, strictly positive values in each matrix |
| c07 executed levels | round 1: largest relative difference 9.9×10⁻¹⁵ over 69 conditions and 276 wells; round 2: largest absolute difference 5.0×10⁻⁸ mM, inside each token's half-unit allowance |
| c08 layouts | round 1: 3 plates of 96 wells, each with 23 conditions and 4 ctrl_media wells (A01–D01); round 2: 340 rows, 48 Nd standards excluded (row B), 76/72/72/72 culture wells, 18/17/17/17 conditions, and the 590 nm layout equal (292 rows each) |
| c09 ctrl_media | 25 / 50 / 0.001 / 15 / 125 / 0.001 mM in all 12 round-1 plate rows and in the round-2 rollup (`n_reps` 16) |
| c10 regeneration | the pools regenerated from seed 42 equal the archived pools (largest relative difference 0.0); every matrix row is a pool member, once, at relative tolerance 10⁻¹² (amendment A1) |
| c11 reproduction | seed 42 reproduces v10's 69 rows in order (largest relative difference 6.96×10⁻¹³) and its criterion (relative difference 0.0) in 13 iterations |

- **Regeneration.**
  - v10: 2,048 raw Sobol points gave 1,402 feasible ones. The osmolarity limit removed 112, then C:N removed 534.
  - matrix_20260129: 2,048 gave 1,147, with 708 and 193 removed.
  - Both regenerated pools match the float64 reference hashes in the plan (`full/regeneration.json`).
- **Canary.** Attempt 1 covered v10 and round 1 only, with B = 20, N = 200 and sweep seeds 42 and 0. It met every pass condition:
  - every listed file was present, non-empty and in the attempt's manifest with a matching sha256;
  - the root files were present, and the plan copy equalled the pin;
  - c01–c11 passed, so no owner decision about the sweep was needed.

  The canary computed v10 and round-1 metrics before the full run. The plan allows no change to a metric definition, baseline, seed or setting after the canary, and none was made:
  - the canary and the full run ran at the same code revision and pins (c02);
  - summarize ran at that revision too, by the analysis worktree's HEAD reflog (see [Reproduce](#reproduce); #1304, #1310).
- **Determinism.** The full run recomputed the canary's 20 replicates of each v10 baseline and its 200 round-1 permutations, with a largest relative difference of 0.0 (tolerance 10⁻¹²). Sweep seed 0 gave the same criterion in both runs (0.9657331082043864, 8 iterations).
- **What the full run added.** The matrix_20260129 and round-2 outputs, full B and N, the sweep summaries, 8 concurrent sweep workers and the sweep's total wall time were beyond the canary's reach; the full run produced them.

## Results

### Bounds and constraints

- **Violations.** Neither design has any (`designs/<design>/metrics_scalar.tsv`): none of the six bounds, the osmolarity limit or the C:N window is broken in any of the 69 rows.
- **Closeness to the limits.** Both designs reach close to the constraint boundaries (`bounds_constraints.tsv`):
  - the largest row osmolarity is 799.96 for v10 and 798.89 for matrix_20260129, against a limit of 800;
  - the smallest C:N ratio is 2.005 and 2.013, against the strict lower limit of 2.
- **#1287.** That issue records that the generator writes "100%" constraint satisfaction as a fixed string. This evaluation supplies the computed check that the issue's first item asks for. The generator's string is unchanged.

### Q1. Space filling in full dimension

Percentiles are given against the pool-subset / filtered-Sobol / filtered-LHS / uniform baselines, in that order.

| Design | Metric | Unit value | Unit pct | Log value | Log pct |
|---|---|---|---|---|---|
| v10 | MaxPro ↓ | 64.7 | 0 / 3.2 / 0 / 0 | 327 | 0 / 3.3 / 0 / 0 |
| v10 | MaxPro, ε = 0 ↓ | 80.5 | 0 / 46.7 / 0 / 0 | 481 | 0.1 / 60.6 / 0 / 0 |
| v10 | maximin ↑ | 0.349 | 100 / 99.4 / 100 / 100 | 0.133 | 97.1 / 79.2 / 97.7 / 98 |
| v10 | CD2² ↓ | 0.0437 | 6 / 61.2 / 18.6 / 6.2 | 1.19 | 1.1 / 0 / 0 / 1.8 |
| matrix_20260129 | MaxPro ↓ | 69.7 | 0 / 6.6 / 0 / 0 | 298 | 0 / 5 / 0 / 0 |
| matrix_20260129 | MaxPro, ε = 0 ↓ | 71.7 | 0 / 8.3 / 0 / 0 | 336 | 0 / 17.6 / 0 / 0 |
| matrix_20260129 | maximin ↑ | 0.338 | 100 / 98.6 / 100 / 100 | 0.158 | 100 / 97.3 / 100 / 100 |
| matrix_20260129 | CD2² ↓ | 0.0499 | 1.6 / 14.6 / 7.1 / 2.5 | 1.10 | 5.9 / 0.1 / 4 / 9.2 |

Sources: `summary/percentile_overview.tsv`; the ε = 0 rows are from `full/baselines/percentiles.tsv`.

- **Filtered Sobol is the closest reference.** Its median unit-scale MaxPro is 80.3 in v10's box and 86.0 in matrix_20260129's. The other three types have medians of 158–341 and 163–347 respectively.
- **MaxPro, ε = 10⁻⁶.** For v10, the four percentiles (0 to 3.3) are not separable from each other under the 4.5-point rule. For matrix_20260129, the filtered-Sobol percentile (6.6 unit, 5 log) is the only one above 0, and it is separable from 0 under that rule.
- **Sensitivity to ε.** With ε = 0, v10's percentile among filtered-Sobol replicates moves to 46.7 (unit, 3.3 points from 50) and 60.6 (log); matrix_20260129's moves to 8.3 and 17.6. Without ε, a pair that nearly coincides in any single coordinate dominates the criterion; ε = 10⁻⁶ bounds each such term.
- **CD2².** It is low against most baselines. The exception is v10 on the unit scale against filtered Sobol (61.2), with its other three unit-scale percentiles at 6–18.6.

### Q2. Projections

The summaries take the worst factor or pair, which is named in brackets. The plan reads them against the baselines, not against U(0, 1).

| Design | Metric | Unit value | Unit pct | Log value | Log pct |
|---|---|---|---|---|---|
| v10 | fewest of 69 bins occupied ↑ | 40 (PQQ) | 47.05° / 0 / 0 / 57.95 | 28 (Succinate) | 98.25 / 83.7 / 90.85 / 98.45 |
| v10 | largest KS distance ↓ | 0.156 ((NH4)2SO4) | 1.1 / 1.1 / 2.4 / 1 | 0.553 (Succinate) | 1.6 / 0 / 0.8 / 1 |
| v10 | smallest 2-D distance ↑ | 0.00391 (Methanol:PQQ) | 21 / 1.1 / 56.1 / 84.1 | 0.00114 (Methanol:PQQ) | 13.4 / 0.2 / 32.3 / 57.2 |
| v10 | fewest of 64 cells occupied ↑ | 38 ((NH4)2SO4:PQQ) | 73.7 / 0 / 54.15 / 82.4 | 22 (Total_Phosphate:Succinate) | 100 / 100 / 100 / 99.95 |
| v10 | largest abs r ↓ | 0.257 ((NH4)2SO4:Succinate) | 26.9 / 74.4 / 25.5 / 25.7 | 0.262 ((NH4)2SO4:Succinate) | 38 / 78 / 37.1 / 34.2 |
| matrix_20260129 | fewest of 69 bins occupied ↑ | 45 (PQQ) | 99.9 / 2.95 / 2.6 / 100 | 30 (CoCl2) | 96.55 / 67.05 / 84.9 / 96.7 |
| matrix_20260129 | largest KS distance ↓ | 0.168 (PQQ) | 0.5 / 10 / 3.7 / 0.6 | 0.517 (CoCl2) | 2.3 / 0.5 / 2.2 / 2.3 |
| matrix_20260129 | smallest 2-D distance ↑ | 0.00822 (Succinate:PQQ) | 97.55 / 18.6 / 98.6 / 99.9 | 0.00282 (CoCl2:Succinate) | 75.65 / 7.2 / 89.1 / 97.8 |
| matrix_20260129 | fewest of 64 cells occupied ↑ | 38 (Succinate:PQQ) | 85.05 / 0 / 69.85 / 91.8 | 23 (CoCl2:Succinate) | 100 / 99.85 / 99.95 / 100 |
| matrix_20260129 | largest abs r ↓ | 0.447 (Succinate:Methanol) | 51.7° / 56.3 / 52.6° / 54.3 | 0.344 (Succinate:Methanol) | 43.6 / 48.1° / 44.6 / 41.3 |

Source: `summary/percentile_overview.tsv`; per-factor and per-pair values are in `designs/<design>/projections_1d.tsv` and `projections_2d.tsv`.

- **One dimension.**
  - **Ten bins.** On the unit scale every factor of both designs occupies all ten bins, as the median replicate of every baseline type does. As the plan notes, ten bins rarely discriminate at n = 69.
  - **69 bins.** v10's fewest occupied bins over its six factors (PQQ, 40) is below that minimum in every filtered-Sobol and filtered-LHS replicate (percentiles 0 and 0). It equals both the pool-subset and the uniform median (40), at percentiles 47.05 (within 3.2 points of 50) and 57.95; the uniform percentile is above 50 only through ties (467 of 1,000 uniform replicates below 40, 225 at 40).
  - matrix_20260129's minimum (PQQ, 45) sits at 2.95 and 2.6 against those two types, and at 99.9 and 100 against the others.
  - **Log scale.** The thinnest factors are at 67.05–98.45.
- **PQQ, per factor (`full/baselines/percentiles.tsv`).**
  - **Unit scale.** Both designs' PQQ values are farther from uniform than most baseline replicates' PQQ values: KS percentiles 88.2–100 for v10 and 96.6–100 for matrix_20260129.
  - **Log scale.** They are closer to uniform than most: 0–5 and 0.1–4.7.
  - **Low decade.** With the low-decade counts in Q4, this means both designs place relatively more PQQ values at low concentration than designs drawn uniformly on the linear scale. This describes the designs; it does not explain them.
- **Two dimensions.**
  - **Smallest pair distance.** v10's (Methanol:PQQ on both scales) sits at 1.1 (unit) and 0.2 (log) among filtered-Sobol replicates, and at 13.4–84.1 among the other three types. matrix_20260129's sits at 18.6 and 7.2 among filtered Sobol, and at 75.65–99.9 among the others.
  - **Thinnest pair's cells.** On the unit scale the thinnest pair is at 0 against filtered Sobol for both designs. On the log scale it is at 99.85–100 against all four types for both.
- **Correlation.**
  - v10's largest |r| is (NH4)2SO4:Succinate: 0.257 (unit) and 0.262 (log), at percentiles 25.5–78.
  - matrix_20260129's is Succinate:Methanol, r = −0.447 (unit) and −0.344 (log), at 41.3–56.3; three of those eight percentiles are within 3.2 points of 50.
  - The baselines drawn in the same feasible region show a similar pair correlation (medians −0.439 to −0.444 on the unit scale; the design's per-pair percentiles are 43.7–47.9). This describes the design; it does not explain it.
- **The trade-off.** Against filtered Sobol, the baseline type whose full-dimensional MaxPro values lie closest to the designs', the full-dimensional criteria and the unit-scale occupancy summaries point in opposite directions:
  - MaxPro sits near the low end (3.2–6.6), and maximin mostly near the high end (79.2–99.4);
  - on the unit scale, 1-D and 2-D occupancy sit at or near the bottom (0–2.95).

  Against pool-subset and uniform baselines, both kinds of metric sit mostly at or beyond the median in each metric's own direction. The exceptions are v10's smallest 2-D distance against pool subsets (21 unit, 13.4 log) and matrix_20260129's unit-scale largest |r| against uniform baselines (54.3, lower is better). Under the plan this is a trade-off between criteria and between baseline types, not a verdict on either design.

### Q3. Estimability

Full quadratic model, 28 columns, box-centred coding, no plate term. Percentiles are in the same baseline order as above.

| Design | Metric | Unit value | Unit pct | Log value | Log pct |
|---|---|---|---|---|---|
| v10 | D-efficiency ↑ | 14.4 | 100 / 100 / 100 / 100 | 4.47 | 100 / 100 / 100 / 100 |
| v10 | mean SPV, feasible set ↓ | 30.1 | 0 / 0 / 0 / 0 | 574 | 0 / 0 / 0 / 0 |
| v10 | mean SPV, box set ↓ | 47.7 | 0 / 0 / 0 / 0 | 664 | 0 / 0 / 0 / 0 |
| v10 | largest VIF ↓ | 2.59 ((NH4)2SO4 × Succinate) | 7.2 / 60.4 / 9.4 / 6.2 | 4.57 (CoCl2²) | 1 / 4.4 / 0.5 / 0.7 |
| matrix_20260129 | D-efficiency ↑ | 13.3 | 100 / 100 / 100 / 100 | 3.74 | 100 / 100 / 100 / 100 |
| matrix_20260129 | mean SPV, feasible set ↓ | 28.5 | 0 / 0 / 0 / 0 | 663 | 0 / 0 / 0 / 0 |
| matrix_20260129 | mean SPV, box set ↓ | 59.5 | 0 / 0 / 0 / 0 | 720 | 0 / 0 / 0 / 0 |
| matrix_20260129 | largest VIF ↓ | 3.50 (Succinate × Methanol) | 16.7 / 41.6 / 14.4 / 13.9 | 5.78 (Succinate²) | 11.8 / 36.5 / 10.7 / 12.3 |

Sources: `summary/percentile_overview.tsv`, `full/baselines/percentiles.tsv`, `designs/<design>/estimability.tsv` and `vif.tsv`.

- **Rank.** All four model matrices have full rank (28).
- **Feasible reference sets.** They keep 11,252 (unit) and 12,108 (log) of the 16,384 points for v10, and 9,269 and 12,040 for matrix_20260129.
- **D-efficiency.** It is relative to an orthogonal design that no design attains for this model, so the values are read only against the reference distributions, never as percentages of an attainable optimum. The baseline medians are:
  - v10: 8.85–10.1 (unit) and 1.90–2.27 (log);
  - matrix_20260129: 8.11–9.29 and 1.92–2.30.
- **VIF.** The largest VIF uses main effects centred at the design's own mean.
  - **The box-centred VIF** in `vif.tsv` is for reference only, as the plan requires. It mainly measures the collinearity between a term and its square that box centring creates when points crowd one end of a range. On the log scale it reaches 44.3 (v10, the PQQ linear term) and 53.4 (matrix_20260129, the methanol linear term).
- **What these numbers cover.** They hold for the stated model, coding and absence of a plate term. They do not speak to the exploratory ANOVA's fits.

### Q4. Reference medium (ctrl_media)

The distance is descriptive: lower means closer to ctrl_media, not better.

| Design | Unit distance (nearest condition) | Unit pct | Log distance (nearest condition) | Log pct |
|---|---|---|---|---|
| v10 | 0.287 (MPOB_048) | 24 / 9.1 / 9.6 / 10.3 | 0.352 (MPOB_048) | 27 / 24.3 / 23.4 / 23.9 |
| matrix_20260129 | 0.476 (MPOB_021) | 82.8 / 89.2 / 81.4 / 79.9 | 0.364 (MPOB_021) | 26.65 / 35.8 / 30.4 / 29.8 |

Sources: `summary/percentile_overview.tsv` and `designs/<design>/ctrl_media_coverage.tsv`.

- **Different positions in each box.** ctrl_media sits at a different place in each design's box. Its 125 mM methanol is at 0.815 of v10's unit range and at 0.227 of matrix_20260129's (`points.tsv`).
- **IDs.** The nearest-condition IDs belong to their own designs and are not compared across rounds.

Points with x below ten times the lower bound, that is, in each factor's lowest decade (raw mM; `full/baselines/percentiles.tsv`):

| Factor (lowest decade) | v10 count | v10 baseline medians | v10 pct | matrix_20260129 count | matrix_20260129 baseline medians | matrix_20260129 pct |
|---|---|---|---|---|---|---|
| Total_Phosphate (< 5 mM) | 9 | 6 / 7 / 7 / 6.5 | 83.8–98.5 | 9 | 7 / 7 / 8 / 7 | 74–89.8 |
| (NH4)2SO4 (< 10 mM) | 11 | 8 / 9 / 8 / 8 | 81.5–99.85 | 9 | 7 / 7 / 7 / 7 | 73.75–90.55 |
| CoCl2 (< 0.002 mM) | 5 | 1 / 1 / 1 / 1 | 99.65–100 | 2 | 1 / 1 / 1 / 1 | 71.3–80.05 |
| Succinate (< 4 mM) | 2 | 1 / 1 / 1 / 1 | 82.65–88.35 | 4 | 2 / 2 / 2 / 2 | 86.1–99.35 |
| Methanol (< 150 mM) | 69, degenerate (the whole range is one decade) | 69 for every type | 50 | 24 | 23 / 23 / 23 / 23 | 56.9–66.5 |
| PQQ (< 0.0005 mM) | 14 | 6 / 6 / 6 / 6 | 99.7–100 | 12 | 6 / 6 / 6 / 6 | 98.65–100 |

- **PQQ.** Both designs' PQQ counts exceed every baseline type's median.
  - v10 also places 5 points in CoCl2's lowest decade, against medians of 1.
  - The 49 sweep designs place 8–22 points in PQQ's lowest decade (median 12; 2.5–97.5%: 8–18), all above the baseline medians of 6; v10's 14 sits at percentile 71.4 among them (`full/seed_sweep/percentiles.tsv`). The sweep runs on v10's pool only.
- **The log-scale companion count** (v < 0.1) is 0–3 per factor in both designs; methanol's is 3 in each.

### Q5. Typicality of v10: the seed sweep

- **The sweep ran in full.** K_run is 49 of 49: no seed failed or was left unstarted, and the 3-hour cap was not reached.
- **Convergence.** Every run converged, in 4–18 iterations; seed 42 needed 13.
- **The raw criterion.** Across the sweep it runs from 0.931 to 1.016, with a median of 0.964; v10's is 0.962 (`full/seed_sweep/runs.tsv`).
- **How r is defined.** r is the number of the 49 sweep designs that v10 is ahead of in the metric's own direction, ties counted half. The Wilson interval is for the share r/49. By the plan's precision rule, a percentile within 14.3 points of 50 (r between 17.5 and 31.5) is not read as differing from the middle.

| Metric | Scale | v10 | Sweep median | r of 49 | Wilson 95% for r/49 | pct | Read |
|---|---|---|---|---|---|---|---|
| raw-mM criterion ↓ (the optimiser's objective) | raw | 0.962 | 0.964 | 26 | 0.394–0.663 | 46.9 | no |
| MaxPro ↓ | unit | 64.7 | 69.7 | 40 | 0.686–0.900 | 18.4 | yes |
| MaxPro ↓ | log | 327 | 370 | 40 | 0.686–0.900 | 18.4 | yes |
| maximin ↑ | unit | 0.349 | 0.341 | 28 | 0.433–0.700 | 57.1 | no |
| maximin ↑ | log | 0.133 | 0.147 | 11 | 0.130–0.359 | 22.4 | yes |
| CD2² ↓ | unit | 0.0437 | 0.0460 | 29 | 0.452–0.718 | 40.8 | no |
| CD2² ↓ | log | 1.19 | 1.16 | 19 | 0.264–0.528 | 61.2 | no |
| fewest of 69 bins ↑ | unit | 40 | 41 | 16.5 | 0.221–0.477 | 33.7 | yes |
| fewest of 69 bins ↑ | log | 28 | 28 | 20 | 0.282–0.548 | 40.8 | no |
| largest KS ↓ | unit | 0.156 | 0.157 | 27 | 0.413–0.681 | 44.9 | no |
| largest KS ↓ | log | 0.553 | 0.560 | 35 | 0.576–0.822 | 28.6 | yes |
| smallest 2-D distance ↑ | unit | 0.00391 | 0.00460 | 3 | 0.021–0.165 | 6.1 | yes |
| smallest 2-D distance ↑ | log | 0.00114 | 0.00226 | 2 | 0.011–0.137 | 4.1 | yes |
| fewest of 64 cells ↑ | unit | 38 | 38 | 22 | 0.319–0.587 | 44.9 | no |
| fewest of 64 cells ↑ | log | 22 | 20 | 45 | 0.808–0.968 | 91.8 | yes |
| largest abs r ↓ | unit | 0.257 | 0.219 | 6 | 0.057–0.242 | 87.8 | yes |
| largest abs r ↓ | log | 0.262 | 0.225 | 8 | 0.085–0.290 | 83.7 | yes |
| D-efficiency ↑ | unit | 14.4 | 15.0 | 10 | 0.115–0.336 | 20.4 | yes |
| D-efficiency ↑ | log | 4.47 | 4.25 | 31 | 0.493–0.753 | 63.3 | no |
| mean SPV, feasible ↓ | unit | 30.1 | 27.8 | 7 | 0.071–0.267 | 85.7 | yes |
| mean SPV, feasible ↓ | log | 574 | 705 | 36 | 0.597–0.838 | 26.5 | yes |
| largest VIF ↓ | unit | 2.59 | 2.74 | 32 | 0.513–0.771 | 34.7 | yes |
| largest VIF ↓ | log | 4.57 | 6.08 | 43 | 0.758–0.943 | 12.2 | yes |
| distance to ctrl_media (descriptive) | unit | 0.287 | 0.410 | — | — | 24.5 | yes |
| distance to ctrl_media (descriptive) | log | 0.352 | 0.359 | — | — | 42.9 | no |

Sources: `summary/summary.json` (`seed_sweep_headline`) and `full/seed_sweep/percentiles.tsv`.

- **On its own objective, the seed-42 outcome is typical of this optimiser on this pool** (r = 26).
- **On other metrics it sits on both sides of the middle.**
  - **Ahead of most sweep designs:** MaxPro on both scales (40), the log-scale VIF (43), the log-scale 2-D cell count (45), the log-scale mean SPV (36) and KS distance (35), and the unit-scale VIF (32).
  - **Behind most:** the smallest 2-D distance (3 and 2), the largest |r| (6 and 8), the unit-scale mean SPV (7) and D-efficiency (10), the log-scale maximin (11) and the unit-scale 69-bin count (16.5).
  - **Descriptive:** on the unit scale, v10's nearest condition is closer to ctrl_media than in most sweep designs (percentile 24.5).
- **Scope of the sweep.** It describes this optimiser's spread on this pool. It does not rank v10 against other design methods, and the plan runs no sweep for matrix_20260129.
- **Informational reproduction.** With the 2026-01-29 bounds and pool, seed 42 reproduces matrix_20260129 exactly: largest relative difference 0.0, criterion 0.6650877629782945, 15 iterations (`full/seed_sweep/reproduction.json`). So today's code can produce that matrix. It is not a record of how the matrix was produced (see [What is not covered](#what-is-not-covered)).

### Q6. Executed layouts

- **Round 1.** Each of the three plates holds 23 conditions and 4 ctrl_media wells (A01–D01).
  - The plates hold MPOB_001–023, MPOB_024–046 and MPOB_047–069. Each condition's four wells form one half-column (rows A–D or E–H), filled in ID order (`layout/round1/plate_membership.tsv`).
  - Round 1's partition is therefore the matrix's row order, which is the order the optimiser's seed-42 run returns (c11 reproduces the rows in order).
- **Round 2.** The four plates hold 18, 17, 17 and 17 conditions spread across the ID range, with four ctrl_media wells per plate at plate-specific positions and 12 Nd-standard wells per plate in row B (excluded). How the round-2 wells were assigned is not recorded.

| Objective (lower = …) | Round 1 observed | Round 1 null median (2.5–97.5%) | Round 1 pct | Round 2 observed | Round 2 null median (2.5–97.5%) | Round 2 pct |
|---|---|---|---|---|---|---|
| J_maxpro_unit, primary (more space-filling within plates) | 191 | 182 (157–212) | 68.95 | 266 | 256 (216–299) | 67.72 |
| J_maxpro_log (the same, log scale) | 843 | 881 (739–1,052) | 31.2 | 972 | 1,037 (845–1,268) | 27.84 |
| H_sum (plates more alike, summed over factors) | 11.9 | 11.3 (4.40–23.0) | 54.54 | 15.7 | 17.4 (8.38–31.5) | 37.99 |

| Factor | Round 1 H (df 2) | Round 1 pct | Round 2 H (df 3) | Round 2 pct |
|---|---|---|---|---|
| Total_Phosphate | 0.113 | 5.71 | 3.66 | 68.81 |
| (NH4)2SO4 | 6.16 | 95.37 | 1.24 | 24.84 |
| CoCl2 | 2.72 | 74.235 | 1.94 | 40.47 |
| Succinate | 0.498 | 21.89 | 3.23 | 64.17 |
| Methanol | 0.300 | 13.845 | 0.498 | 7.86 |
| PQQ | 2.11 | 64.83 | 5.15 | 83.67 |

Sources: `layout/<round>/partition_summary.tsv` and `plate_factor_kw.tsv`; N = 10,000 random partitions per round.

**The plan's caveat, applied literally.**
- **No within-plate objective.** The reported generators took the unblocked selection path and optimised no within-plate objective.
- **Uniform null.** Under a random partition each percentile is uniform on 0–100: its mean is 50, but 20% of random layouts fall in 40–60 and 10% outside 5–95. About two of these 18 percentiles are therefore expected outside 5–95 by chance. Round 1's NH4 H (95.37) and Total_Phosphate H (5.71) lie within 1.0 point, the layout null's precision, of those limits.
- **Conclusion.** No single percentile, near 50 or not, is evidence for or against a within-plate objective.

Three further points:
- The exploratory ANOVA plan (`provenance/exploratory/anova_factor_decomposition_v1.yaml`, endpoint E2) lists as a caveat that round 1's plates are imbalanced on NH4. The NH4 H here (6.16, percentile 95.37) is a position in a null distribution; it neither confirms nor tests that caveat.
- `plate_factor_kw.tsv` also carries the asymptotic Kruskal-Wallis p. It is a descriptive statistic of the realised partition, not a test, and it is not used here.
- The two rounds are reported in parallel. Their objectives use different plate counts and boxes and are not compared.

**Edge wells** (row A or H, or column 1 or 12; `layout/<round>/edge_wells.tsv`):

| Quantity | Round 1 | Round 2 |
|---|---|---|
| designed wells at the edge | 96 of 276 (0.348) | 109 of 276 (0.395) |
| conditions with at least one edge well | 69 of 69 | 61 of 69 (0.884) |
| conditions with 0 / 1 / 2 / 3 / 4 edge wells | 0 / 60 / 0 / 0 / 9 | 8 / 26 / 23 / 11 / 1 |
| ctrl_media wells at the edge | 12 of 12 | 8 of 16 |
| Spearman ρ, a condition's edge wells vs each factor's level, all plates | −0.0756 to 0.127 | −0.0137 to 0.147 |

- In round 1 a condition's edge count is fixed by its column. It is 1 in columns 2–11 and 4 for the half-columns in columns 1 and 12, so edge position follows the ID order.
- Within single plates, ρ reaches 0.749 (round 2, plate 4, NH4, 17 conditions). ρ is descriptive, with no null.

## Criterion scale: the generator's raw-mM criterion

The plan computes the generator's own criterion only to document how it depends on units; it never ranks anything.

| Quantity | v10 | matrix_20260129 |
|---|---|---|
| raw-mM MaxPro, ε = 10⁻⁶ (the generator's scale) | 0.96153774175387818 | 0.66508776298117844 |
| recorded by the generator | 0.9615377417536678 | 0.66508776297829453 |
| absolute difference (limit 10⁻⁹ relative) | 2.1×10⁻¹³ | 2.9×10⁻¹² |
| raw-mM MaxPro, ε = 0 | 2.20 | 1.28 |
| box range factor, ∏ₖ (hiₖ − loₖ)^(1/3) | 36.6 | 56.0 |
| raw ε = 0 value × range factor | 80.4917291871 | 71.6600712849 |
| unit MaxPro, ε = 0 | 80.4917291871 | 71.6600712849 |
| identity check, relative difference (limit 10⁻⁹) | 3.6×10⁻¹⁴ | 1.0×10⁻¹⁴ |
| unit MaxPro, ε = 10⁻⁶ | 64.7 | 69.7 |
| log MaxPro, ε = 10⁻⁶ and ε = 0 | 327 and 481 | 298 and 336 |
| share of the 2,346 pairs whose term ε sets: PQQ | 0.334 | 0.330 |
| the same share: CoCl2 | 0.0175 | 0.0166 |
| the same share: the other four factors | 0 | 0 |

Source: `designs/<design>/criterion_scale.tsv`.

**Why the 0.665 → 0.962 pair does not measure a change in quality.** `notes/V10_UPDATES_COMPLETE_2026-01-30.md` calls this rise an improvement, and #1286 records that; PR #1290 adds a dated correction to the note. The outputs above show four reasons it is not one:
1. **Direction.** The criterion is lower-is-better, as the docstring in `src/microgrowagents/utils/maxpro_optblock.py` says. By the code's own definition, a rise from 0.665 to 0.962 cannot be an improvement.
2. **Different boxes.**
   - **The identity.** Without ε, the raw criterion is the unit criterion divided by the box's range factor. The identity check confirms this to 4×10⁻¹⁴ for both designs.
   - **The two factors.** The range factors are 36.6 for v10's box and 56.0 for matrix_20260129's. Their ratio, about 1.53 = (485/135)^(1/3), comes from the methanol bound alone.
   - **The consequence.** Two designs identical on the unit cube would differ by that factor in raw mM, so raw values from the two boxes cannot be compared in either direction.
3. **ε dominates the small factors.** With ε = 10⁻⁶ mM², a factor's term in a pair is set by ε whenever the pair's raw difference in that factor is below 0.001 mM.
   - That happens for PQQ in a third of all pairs (0.334 and 0.330) and for CoCl2 in under 2%, and never for the other four factors.
   - The criterion the optimiser minimised therefore barely registers PQQ spacing.
4. **Box-normalised scales do not make the pair a ranking either.**
   - The unit and log scales are each relative to the design's own box, and the two designs fill different boxes and feasible regions, so their unit and log values are not compared across designs either.
   - The plan therefore reports each design against its own baselines (Q1–Q4) and ranks neither.

## Blinding and exposures

**Seen before the freeze.** The plan quotes these verbatim under `blinding.not_blind_to`:
1. **A scratch probe by a planning agent.** It indicated that v10 beats the random-pool, LHS and uniform baselines on full-dimensional criteria, ties filtered Sobol on unit-cube MaxPro and CD2, and is worse on 1-D and 2-D projections, with PQQ the most thinly covered. The plan records it as not a result and not reproduced in this branch.
2. **The exploratory ANOVA's design-only stage:** full rank, 42 residual df, a largest VIF of 2.83 (round 1) and 4.02 (round 2), and a smallest detectable interaction of 0.61–0.89 σ in round 1.
3. **The recorded generator values,** including v10's raw-mM MaxPro of 0.9615377417536678, and the v10 note's description of 0.665 → 0.962 as an improvement.
4. **A session record** that the realised plates score like random partitions: round 1 at the 42nd percentile and round 2 at the 64th, with the objective unspecified.

The plan also lists the file heads, documents, report sections, a session memory record and pre-freeze checks read while drafting (`blinding.also_seen_while_drafting`). It records that no optimiser ran on real data before the freeze; one timing run used a synthetic pool.

Three consequences follow:
- Item 1 was known, so the qualitative pattern it describes is not blind in this report. The probe is not scored here, and its terms are not this plan's definitions.
- Item 4's objective is unrecorded, so its percentiles are not compared with this run's.
- `also_seen_while_drafting` includes the exploratory ANOVA's caveat that round 1's plates are imbalanced on NH4. So round 1's NH4 layout result (Kruskal-Wallis H at the 95.37th percentile) is not blind either (#1310).

**After the freeze: incident D1.**
- **What happened.** The plan was committed at `482cd02` (2026-10-08 22:40 UTC). After that and before any canary attempt, a reviewer of PR #1290 checked the correction that PR adds to the v10 note (#1286) by computing the MaxPro criterion of both real matrices on the unit and log scales. The operator read the values.
- **Settings.** The reviewer's settings were not recorded.

| Value seen (D1) | This run's MaxPro, ε = 10⁻⁶ (`designs/<design>/metrics_scalar.tsv`) |
|---|---|
| unit, matrix_20260129: 69.67 | 69.667797671437711 |
| unit, v10: 64.69 | 64.690873540743794 |
| log, matrix_20260129: 298.15 | 298.15177834892165 |
| log, v10: 326.77 | 326.76533346751648 |

- **The match.** All four equal this run's MaxPro with ε = 10⁻⁶ to the two decimals shown. None matches the ε = 0 values (80.5, 71.7, 481 and 336).
- **What was exposed.** Four of this run's 48 headline values for the real designs (12 headline metrics × 2 scales × 2 designs) were known before the run, and they are not blind. Nothing else was seen after the freeze: no baseline, percentile, projection, estimability, layout or seed-sweep value.
- **No effect on what was computed.** Every metric definition, baseline, seed and setting was fixed in the plan at `482cd02`, and the amendments change none of them.
- **The record.**
  - The exposure is disclosed in the pinned amendments (`exposures_after_freeze`, committed in `1455ef9` at 02:29:53 UTC, before the canary started at 02:30:29) and in #1291.
  - It was appended to the deviation log as incident D1 at 02:35:46 UTC, with `decided_before_full_run` true. That was after canary attempt 1 had finished and before the full run started at 02:56:04.
  - The plan makes the run-start record R0 the log's first line, so D1 follows it, as the amendments say. #1291's own text expected the log entry before the canary.

## Interpretation limits

These are the plan's interpretation rules, applied literally.
- **Descriptive positions only.** Each percentile is a position within a stated reference distribution: a baseline type, the design's own box and constraints, and n = 69. No p-value, significance or "better design" claim is made.
- **No primary metric, no composite.** No design metric is primary, and no composite design score is formed. J_maxpro_unit, J_maxpro_log and H_sum are layout objectives only. Where a design leads on full-dimensional criteria and trails on projections (Q1 against Q2, filtered Sobol), that is a trade-off, not a verdict.
- **Scales.** The unit and log scales are reported side by side, and neither is privileged. The raw-mM criterion documents unit dependence only and ranks nothing. The 0.665 → 0.962 change is never described as an improvement.
- **No ranking across rounds is a judgement of round 2.**
  - Its matrix was not chosen as a response to round 1. It existed before v10 was generated: byte-identical copies are in the v9 archive of 2026-01-27 and the 2026-01-28 archive, and it was delivered in the 2026-01-29 archive.
  - At the freeze, whether its use in round 2 was deliberate was not recorded. The round-2 bench operator has since said that round 2 repeated round 1's design, so the substitution was not deliberate; see "Order of events" below.
  - The two designs fill different boxes and feasible regions and are reported in parallel.
- **Condition IDs.** Like condition IDs are never compared across rounds.
- **Layouts.** Partition percentiles describe the realised plates only (Q6).
- **Estimability.** The estimability metrics hold for the stated quadratic model, box-centred coding and absence of a plate term. They do not speak to the exploratory ANOVA's fits, which use sample z-scores, a plate term and cell means.
- **Sweep.** The seed sweep describes this optimiser's spread on this pool. It does not rank v10 against other design methods.
- **Precision.** Differences below the plan's precision thresholds are not interpreted: 3.2 points from 50 and 4.5 points between independent baseline percentiles, 1.0 point for the layout null, and 14.3 points from 50 for the sweep.
- **Manuscript.** Any manuscript use goes through the author, and decisions go to the author-facing task register. This report quotes no manuscript text.

## What is not covered

From the plan's `not_covered` list:
- the responses of either round (growth, Nd, fits). Nothing here bears on effects.
- **blocking that never ran.**
  - No within-plate objective was optimised. The reported generators call the unblocked path; only the superseded v7 and v8 generators called the blocked optimiser.
  - The layout metrics describe the realised partitions only.
- **the unused generated layouts:**
  - the well layout of the generator's `pipetting_protocol_v10.csv` (`assign_randomized_wells`) and its well collisions (#1272);
  - the generated ctrl_media positions G02, G06, G09 and H11 (round 1 used A1–D1);
  - the generated replicate spread of `block_assignments_v10.csv` (2/1/1 over three plates).
- **the 2026-01-29 matrix's missing generation record:** no run log, script revision or decision record.
  - The v9 archive (2026-01-27) and the 2026-01-28 archive hold earlier byte-identical copies. They show how the matrix could have been produced but are not a record of the 2026-01-29 run.
  - The informational reproduction (Q5) shows only that today's code reproduces it.
- **the physical correctness of round 1's Methanol and Succinate labels (#181).** The evaluation inherits the executed labelling, whose internal consistency with the plate files it verifies.
- measured concentrations (both rounds record targets only), the round-2 well-randomisation procedure (not recorded) and the fixed background medium;
- the 48-well validation conditions, the v16 proposal, the superseded designs v2–v9 and v11–v13, and robustness to dispensing error.

Also outside this evaluation, by the plan's design:
- the positions of the designs among log-uniform designs, or among designs optimised for maximin, MaxPro or discrepancy;
- a seed sweep for matrix_20260129.

## Relation to round 2 and to earlier records

**Round 2.**
- **What it executed.** Round 2 executed matrix_20260129 under the same condition IDs, MPOB_001–MPOB_069, at different factor levels ([design-lineage errata](../DESIGN_LINEAGE_ERRATA.md)).
- **Shared pool draw.** Both candidate pools are filtered scalings of the same 2,048 seed-42 Sobol points and differ only in the methanol bound (c10).
- **Replication.** No designed condition is replicated across the rounds (errata E8): by like ID no round-2 condition shares any factor level with its round-1 counterpart, and across IDs four round-2 conditions share all five non-methanol levels of a round-1 condition but differ in methanol. ctrl_media is replicated: it has the same recipe in both executed tables (c09).
- **Order of events.**
  - **Before v10:** round 2's matrix predates v10, so nothing in it responds to round 1.
  - **After this plan was frozen:** the round-2 bench operator said (2026-10-08) that round 2 repeated round 1's design with only the Nd dose changed. The owner relayed the answer, and #1302 records it.
  - **So** running matrix_20260129 was not a deliberate design change.

**Earlier records.**
- **The exploratory ANOVA** ([`ANOVA_FACTOR_DECOMPOSITION_20261007.md`](ANOVA_FACTOR_DECOMPOSITION_20261007.md)). Its design-only stage uses a different model and coding: sample z-scores, a plate term, the control cells, cell means, and empirical quartiles for its corners. That stage covers VIFs in M3 plus plate, leverage, outer-quartile corners and the minimum detectable interaction. Those numbers are not compared like for like with this run's VIFs, cells or SPV.
- **The v10 note and the raw-mM pair** (#1286). See [Criterion scale](#criterion-scale-the-generators-raw-mm-criterion). This report changes no note.
- **The fixed constraint-satisfaction string** (#1287). This report gives the computed result: 0 violations in either design.
- **Well collisions in generated protocols** (#1272). These layouts were never executed and are not evaluated.
- **Design lineage.**
  - Issue #1216 reported the lineage discrepancies; PR #1240 corrected the tracked records and recorded the frozen ones as errata.
  - #1238 holds the deferred post-submission lineage items.
  - This evaluation reads round 2's matrix from the 2026-01-29 archive and never uses the mis-linked round-2 entities. It changes no lineage record.
- **[The delivered-coverage record](../V10_DELIVERED_COVERAGE.md).** Check c07 uses its step-2 half-unit rule for the round-2 rollup.

**Routing notes for the authors.** These go to the external, author-facing manuscript task register. They are routing notes, not decisions, and this report quotes and proposes no manuscript text.
1. **The raw-mM pair.** Any use of 0.665 and 0.962, or of the direction of their change, needs an author check against #1286 and the criterion-scale section.
2. **Space filling.** Any statement about how the executed designs fill their space needs checking against these descriptive positions and their limits: each design against its own baselines, trade-offs as trade-offs, and no verdict.
3. **Constraint satisfaction.** Any statement about it can rest on the computed check (0 violations in both designs), not on the generator's fixed string (#1287).
4. **Blocking and plate layouts.** Any statement about them needs checking against Q6 and its caveat that the reported generators optimised no within-plate objective.
5. **Round 2's design.** It is matrix_20260129 (methanol 15–500 mM), not v10. Any text implying otherwise is an author check (see the lineage errata).

## Reproduce

Run from a clean checkout at the code revision below (`1455ef9`; since the #1299 merge it is in main's history).
- **Revisions with the #1305 fix (PR #1311's merge or later).**
  - summarize also writes to `summary.json` what its own c01–c03 observed: `summarize_checks`, including the HEAD it ran at, `summarize_code_revision`, `same_code_revision_as_full` and `summarize_checks_not_run`.
  - Before creating `summary/`, it also refuses a planned file missing from `full/` and an existing tracked manifest (#1312).
  - The run of record's `summary.json`, written at `1455ef9`, predates those fields.
- `--data-root` is a separate checkout holding the plan's inputs. The runner refuses to write under it, so run from a different checkout (or pass `--out` outside it).
- Each stage refuses on any hash mismatch or a dirty tree. It never writes into an existing stage directory.
- A new output root is named for the UTC date on which the first canary attempt starts. `full` and `summarize` find that root themselves, or take `--out`.

```bash
uv run python scripts/run_design_evaluation.py canary    --data-root <checkout>
uv run python scripts/run_design_evaluation.py full      --data-root <checkout>
uv run python scripts/run_design_evaluation.py summarize --data-root <checkout>
uv run pytest tests/test_design_evaluation.py tests/scripts/test_run_design_evaluation.py
```

**Outputs** are in `outputs/exploratory/v10_design_evaluation_20261009/` of the maintainer checkout. That location is gitignored. The files were copied from the analysis worktree, and the copy was checked file by file against the tracked manifest, `provenance/exploratory/v10_design_evaluation_20261009_outputs.sha256`: all 95 files match.

| Path | Contents |
|---|---|
| `plan/` | the plan copy and its sha256 |
| `inputs_manifest.json` | every input, archive and member, with expected and observed sha256 |
| `deviations.jsonl` | the deviation log |
| `canary/attempt_1/` | the canary (v10 and round 1; B = 20, N = 200, seeds 42 and 0), its manifest and `canary_check.json` |
| `full/designs/<design>/` | metrics a–f per design |
| `full/baselines/` | 1,000 replicates per type and design, and `percentiles.tsv` (1,472 rows) |
| `full/layout/<round>/` | plate membership, Kruskal-Wallis, edge wells, the 10,000 null partitions and their summary |
| `full/seed_sweep/` | the reproduction record, runs, designs, metrics, percentiles and runtime |
| `full/plots/` | projections per design and scale, baseline percentiles per design, partition nulls per round, and the seed sweep |
| `full/checks.json`, `regeneration.json`, `determinism.json`, `run_metadata.json` | the gates and the run record |
| `summary/` | `summary.json` and `percentile_overview.tsv` (192 headline rows) |

**Deviation log.**

| Entry | UTC | Kind | Content |
|---|---|---|---|
| R0 | 2026-10-09 02:30:29 | run_start | canary attempt 1 started |
| D1 | 02:35:46 | incident | the MaxPro exposure after the freeze (see [Blinding](#blinding-and-exposures)) |
| R2 | 02:56:05 | run_start | full run started (canary attempt 1; seed sweep allowed) |
| R3 | 03:32:44 | run_start | summarize started |

The log holds no amendment, deviation or gate-failure record.
- **A3.** No reference held +inf or NaN (`n_inf` and `n_nan` are 0 in every row of `full/baselines/percentiles.tsv`), so amendment A3's logging never fired.
- **A4.** The 590 nm layout was equal, so A4's logging never fired either.
- **A5.** No full or summarize run stopped, so its rename-and-rerun rule was not needed. The full run applied A5's refusals before creating `full/`: the amendments half of c01, c02 and c03. At `1455ef9`, summarize's refusals lacked the amendments half of c01 (#1305, #1312).

**Timeline (UTC):**

| Time | Event |
|---|---|
| 2026-10-08 22:40:55 | plan committed (`482cd02`), then pushed |
| after 22:40:55, before 02:30:29 | exposure D1 (time not recorded) |
| 2026-10-09 01:36:05 | implementation committed (`4be3054`) |
| 02:29:53 | review fixes (#1293) and the amendments pin committed (`1455ef9`) |
| 02:30:29 | canary attempt 1 started (R0) |
| 02:34:59 | canary finished; `canary_check.json` (passed) written at 02:35:00 |
| 02:35:46 | D1 appended to the deviation log |
| 02:56:04 | full run started (R2 logged at 02:56:05) |
| 03:32:18 | full run finished |
| 03:32:44 | summarize started (R3); summary and tracked manifest written |

The operator reports holding the full run until the machine load fell below 30. The outputs do not record this.

**Code revisions and checks.**

| Stage | Code revision |
|---|---|
| plan frozen | `482cd02` |
| implementation | `4be3054` |
| review fixes and amendments pin | `1455ef9` |
| canary attempt 1 and full | `1455ef9` (clean tree, c02) |
| summarize | `1455ef9`: summarize's c02 passed, but at that revision summarize recorded no HEAD; revisions with the #1305 fix record it. On 2026-10-09 the analysis worktree's HEAD reflog showed HEAD at `1455ef9` from 02:29:53 to 04:31:18 UTC, with no entry between, and summarize ran at 03:32:44 UTC. The reflog is local to that worktree; #1305 keeps a copy of its two lines. |

- **No code change between the canary and the full run.** The full run's determinism check reproduced the canary's draws exactly.
- **Stage timings of the full run** (`full/run_metadata.json`):
  - checks: 148 s;
  - baselines: 206 s;
  - layouts: 51.7 s;
  - plots: 2.30 s;
  - seed sweep: 1,764 s. The 49 seeds took 1,576 s on 8 workers (`runtime.json`), and the informational round-2 run took 186 s.
- **The sweep ran longer than the canary projected.** The projection was 592 s, from the canary's single seed-0 run of 84.5 s. With 8 concurrent workers, the per-seed wall times were 98.1–481 s. The 3-hour cap was far away.

**Seeds and environment.**
- **Baselines.** The base seed is 20261008. Replicate b of baseline type t for design d is seeded 20261008 + 10000·(100·d + t) + b.
  - d: v10 1, matrix_20260129 2.
  - t: pool_subset 1, sobol_filtered 2, lhs_filtered 3, uniform_feasible 4.
  - So v10's pool-subset seeds run from 21271008 to 21272007, and matrix_20260129's uniform seeds from 22301008 to 22302007.
- **Other seeds:**
  - layout null: one generator per round, seeded 23271008 (round 1) and 23281008 (round 2);
  - reference set: 24261008;
  - candidate pools: 42, the generator's own;
  - sweep: numpy's legacy global seed s, for s in 0–49 except 42.
- **Environment.**
  - Python 3.13.12, numpy 2.2.6, scipy 1.16.3, pandas 2.3.3, matplotlib 3.10.8, openpyxl 3.1.5 and PyYAML 6.0.3, on macOS 26.5.1 (arm64).
  - `uv.lock` sha256 `3950bc168e748ef0b9f3bfa0fb92f92f0c52545f6ca77d608c55b8c50971b2cb`; each stage's `run_metadata.json` records it.
  - The pools regenerated in this environment equal the archived pools and the plan's float64 reference hashes.
