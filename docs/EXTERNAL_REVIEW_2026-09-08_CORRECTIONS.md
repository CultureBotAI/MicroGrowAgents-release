# External review (2026-09-08) — corrections computed alongside the reported results

**Purpose.** An external adversarial review of the manuscript on 2026-09-08 found defects in
three reported analyses; each was verified here and filed (#718, #717, #725). This one-pager is
the analysis home for the corrections. Every correction is computed **alongside** — never
replacing — the archived artifact the manuscript reports, per `STATUS.md`'s hard constraint,
and each section ends with what it hands to the manuscript. Whether to adopt a corrected
number or figure is an authorial decision; this repository records both readings and which
is which.

**One-line status (2026-09-10).** All three done: §1 (#718), §2 (#717, plus #743 found while fixing it), §3 (#725).

---

## 1. Det-MD-B shared-factor count: NH4Cl is not (NH4)2SO4 (#718)

**What was wrong.** `scripts/ablation/det_md_baseline.py`'s `factor_canonical()` had
`n == "nh4cl"` inside the `(NH4)2SO4` branch, ahead of its own dedicated `NH4Cl` branch (dead
code as a result). Det-MD-B selects **NH4Cl**; MGA varies **(NH4)2SO4**. The archived
comparison counted them as the same factor, giving Det-MD-B 3 shared factors of 6 and a
factor-set Jaccard of 0.333. The bug was present at the pre-registration tag
`ablation-prereg-v1` (2026-06-27), so the reported number came from the pre-registered code —
this is a post-hoc correction of the **comparison metric**, not of the pre-registered filters
or the selection, both of which are unchanged.

**What was done.** The canonicalizer now keeps the two ammonium salts distinct, and the
"both pipelines chose to vary an ammonium source" reading is reported as a **separate, named**
metric (`M1_functional_bucket_jaccard`, bucket `ammonium_source = [(NH4)2SO4, NH4Cl]`) so the
number a reader sees says which question it answers. The corrected run is written to
`outputs/ablation_det_md_chemical_identity/` and registered as
`act:r2_det_md_ablation_chemical_identity`; the archived `outputs/ablation_det_md/` is left
exactly as reported. Selection outputs (`factor_Det_MD_{A,B}.json`) are byte-identical between
the two runs.

| arm | reading | shared factors | Jaccard | archived value |
|---|---|---|---|---|
| Det-MD-A | chemical identity | phosphate, (NH4)2SO4, CoCl2, methanol (4/6) | **0.50** | 0.50 — unchanged |
| Det-MD-A | ammonium bucket | same four | 0.50 | — |
| Det-MD-B | chemical identity | methanol, phosphate (**2/6**) | **0.20** | 0.333 — wrong under this reading |
| Det-MD-B | ammonium bucket | ammonium_source, methanol, phosphate (3/6) | 0.333 | 0.333 — reproduced, now labelled |

Det-MD-A is unaffected: its salt really is (NH4)2SO4 (`NH42SO4` in MediaDive). The headline
"Det-MD-A recovers four of the six" and its Jaccard 0.50 stand under either reading. Figure S2's
Det-MD-B × (NH4)2SO4 cell flips from "yes" to "no" in the re-rendered copy.

**What this hands to the manuscript.** Wherever Det-MD-B is quoted as "recovers three (Jaccard
0.333)": either (a) change it to **two (Jaccard 0.20)**, or (b) keep three / 0.333 and state
that NH4Cl and (NH4)2SO4 were counted as one ammonium-source factor. Both are defensible;
(b) is only honest if it is said. The claim record (`claim:r2_det_md_recovers_four`) now
carries both values with the bucket reading labelled, and stays SUPPORTED because the
four-of-six headline does not move.

**Follow-up (#742, 2026-09-11).** Only the Jaccard had a bucket-reading counterpart; a reader
taking that reading saw 3 shared buckets beside `M2_contingency["(NH4)2SO4"] = false` and
`n_covered_of_6 = 2` in the same file. `METRICS.json` and `RESULTS.json` in the side-by-side
directory now also carry `M2_functional_bucket_contingency` (keyed by bucket name: Det-MD-B
`ammonium_source` true) and `n_covered_of_6_functional_bucket` (Det-MD-B 3 beside the
chemical-identity 2; Det-MD-A 4 both ways). Re-recorded with every pre-existing key and value
verified identical first; the archived manuscript directory is untouched.

## 2. Held-out benchmark: wrong channel released, and a leaky naive baseline (#717)

**What was wrong.** Two copies of `run_dry_benchmark.py` existed and disagreed. The copy
vendored here (2026-08-04, #180) targets `AUC_740_mean`; the manuscript-side copy moved to
`AUC_590_mean` on 2026-08-19 — the growth channel this campaign settled on as primary — and
hardcodes one laptop's absolute path, so nothing outside that laptop could reproduce it. The
archived `outputs/table_s2_benchmark/`, the manifest claim and `REPRODUCIBILITY.md` were all
the 740 run. Separately, in both copies the naive baseline was filled with the mean of **all
70** conditions including the held-out one, which forces R² = 0 by construction: the true
held-out floor of a LOO mean is 1 − (n/(n−1))² = **−0.029** at n = 70. `_Mean` — the fold-wise
predictor — was defined and never used.

**What was done.** One script, no absolute paths, `--target {AUC_590_mean, AUC_740_mean}`
(default 590), `--naive {fold, global}` (default fold), the target and naive mode written to
`RUN_METADATA.json` and the table title. The corrected 590 run is written alongside to
`outputs/table_s2_benchmark_590/` and registered as `act:r2_held_out_benchmark_590`. The
archived 740 directory is untouched; its manifest record now replays it with
`--target AUC_740_mean --naive global` and declares the tolerance its own `REPLAY_NOTE.md`
always stated (GradientBoosting 0.5839 → 0.5820 across scikit-learn versions), instead of
`BYTEWISE`, which had failed every replay since August. No ART leaderboard exists for 590, so
that comparison row is absent from the 590 table and the metadata says so. *(2026-11-24: true
of the benchmark as run. ART's own 590 nm run was delivered later and is summarized, apart
from the benchmark, in `provenance/art_590_prediction_errors/`; #1787.)*

| model | 740 nm, archived (naive = global mean) | 740 nm, naive = fold mean | **590 nm, naive = fold mean** | manuscript-side 590 copy (2026-08-19) |
|---|---|---|---|---|
| Naive | 0.000 (leak) | −0.029 | **−0.029** | 0.000 (leak) |
| RandomForest | 0.472 | 0.472 | **0.510** | 0.510 |
| GradientBoosting | 0.584 | 0.582* | **0.588** | 0.587 |
| GaussianProcess | 0.523 | 0.523 | **0.608** | 0.608 |
| Precision@5 (RF / GB / GP) | 0.60 / 0.60 / 1.00 | same | **0.60 / 0.60 / 1.00** | same |

\* scikit-learn drift, third decimal, seeded and byte-identical on consecutive runs.

The baseline fix moves nothing but the naive row: it lowers the floor the learned models are
measured against by 0.03, so every learned-model margin over baseline grows slightly. The
channel choice moves the learned numbers (0.47–0.58 → 0.51–0.61) and the best model
(GradientBoosting → GaussianProcess); winner recovery is identical on both channels.

### 2a. A third defect, found while fixing the first two: the GP was never seeded (#743)

The replay harness kept failing this step with a *different* deviation each run
(`MAE max rel dev 1.606e-02`, then `1.028e-02`, then `Precision@5 max rel dev 2.000e-01`)
while three direct runs of the identical command were byte-identical. Snapshotting the file
mid-replay caught the harness writing `GaussianProcess 0.5292 0.3082 0.6972 0.8000` where a
direct run writes `0.5229 0.3114 0.6834 1.0000`.

Cause: `GaussianProcessRegressor` was constructed with **no `random_state`**, so its
`n_restarts_optimizer=5` drew restart points from the global NumPy RNG — reseeded from OS
entropy in every process. RandomForest and GradientBoosting were both seeded; only the GP
was not. It usually reached the same optimum, which is why `REPLAY_NOTE.md` says "both
estimators are seeded and consecutive runs here are byte-identical" and why the manifest
called the activity `SEEDED_STOCHASTIC`. Both statements were false for that one row.

Over 12 draws per channel:

| channel | GP R² range | modal draw | Precision@5 |
|---|---|---|---|
| AUC_740 (archived) | **0.4989 – 0.5616** | 0.5229 (5/12) | 1.00 in 11/12, **0.80 in 1/12** |
| AUC_590 | 0.5988 – 0.6290 | 0.6075 (9/12) | 1.00 in 12/12 |

So the archived GP row is **one sample**, not a reproducible number, and the ±0.002
"scikit-learn version drift" the replay note attributes all movement to is ~30× too small to
account for it. The script now passes `random_state=0` (the seed the other two estimators
already used); that makes the table invariant to the global RNG and pins the **modal**
optimum — which reproduces the archived 740 row exactly (0.5229 / 0.3114 / 0.6834 / 1.00)
and the 590 row (0.6075) that the manuscript-side copy reported. With that, both benchmark
activities replay green; `act:r2_held_out_benchmark` had been failing every replay since it
was registered.

**What this hands to the manuscript.** "GaussianProcess recovers 5 of the top 5 conditions"
is the strongest single number in Table S2, and it is the one that degrades (to 4 of 5) on an
alternate optimum. The archived draw is the modal one, so it is representative — but it should
not be quoted as reproducible to the digit, and the range "R² = 0.47–0.58" silently mixes GP
sampling spread in with genuine between-model differences. The conclusion is untouched: every
learned model clears the held-out floor by a wide margin on both channels under every draw.

**What this hands to the manuscript.** Wherever the benchmark is quoted: (a) say which
channel — if the reported numbers are the 590 ones (RF 0.51 / GB 0.59 / GP 0.61), the
repository now reproduces them and `outputs/table_s2_benchmark_590/` is the source; if the
740 ones (0.47–0.58), the archived directory is; (b) the naive baseline is **−0.03**, not 0.00,
and "R² ≈ 0 by construction" should not be said of a held-out baseline. The claim
(`claim:r2_factors_carry_learnable_signal`) stays SUPPORTED — the learned models clear the
floor by the same wide margin either way.

## 3. Design-coverage source versions (#725, corrected by #929)

The earlier delivered render combined Round-2 coordinates with the later 150 mM
methanol candidate pool. Its apparent 45-condition overflow described that
incompatible pairing. The recovered January archive supplies the matching
candidate pool and selected design; delivered coordinates agree with that selection
at their recorded precision. The earlier inference of a dispensing deviation is
withdrawn. The control has factor coordinates but is not a designed condition.

The maintained renderer now verifies source hashes, exact candidate membership and
both coordinate reporting steps before drawing the pairs grid. Executed plate
membership supplies the four histogram groups. The old mixed-version output and the
later planned output retain their identities; corrected outputs have a separate
activity and directory. See [the maintained reproduction guide](V10_DELIVERED_COVERAGE.md)
for source acquisition, precision rules and commands, and the Figure 3 row in
[REPRODUCIBILITY.md](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/REPRODUCIBILITY.md)
for the current output identity.

## 4. Response-surface grid: the printed R² was a tuning score (#720)

**What was wrong.** `scripts/regenerate_response_surface_grid.py` chose the thin-plate-spline
smoothing by leave-one-condition-out over seven candidates and then printed **that same
loop's** RMSE and implied R² in the panel title as the surfaces' skill. A score minimised
over a hyper-parameter is a tuning score; the ≈0.65 (AUC) / ≈0.73 (fitted slope) it produced
were optimistic by an amount the script never measured. Its own docstring argued the bias
was small because the leave-one-out curve is nearly flat across smoothings — a fair guess,
and an unmeasured one. Two smaller points from the same review: the surfaces were fitted on
unreferenced metrics although condition and plate are confounded in round 2, and they carried
no uncertainty representation at all.

**What was done.** Skill is now a **nested** leave-one-out figure: for every held-out
condition the smoothing is chosen on the other n − 1 conditions (their own inner
leave-one-out), the surface is fitted on those, and the held-out condition is predicted. The
RMSE of those predictions, and the R² it implies against a predict-the-mean null, is what the
title reports. The selection score is still written — in its own column, named
`selection_loocv_rmse` / `r2_selection`, in a separate `_skill.tsv` — so the two cannot be
conflated again; the `_smoothing.tsv` carries no skill column at all. Per-condition held-out
predictions and residuals go to `_conditions.tsv` and the title states that the drawn
surfaces have **no pointwise uncertainty band**. A `--reference-mode plate` variant
expresses every well as its difference from its own plate's `ctrl_media` mean before the
condition means are taken (plate offsets cancel by construction; the same idea as the
within-plate contrast the Nd analysis already uses); the default `both` renders raw and
plate-referenced grids side by side and compares them in the one skill table.

| metric | reference | held-out R² (nested) | selection R² (tuning) | optimism |
|---|---|---|---|---|
| AUC above baseline | raw | **0.65** | 0.65 | +0.003 |
| fitted maximum slope | raw | **0.70** | 0.73 | +0.033 |
| AUC above baseline | plate-referenced | **0.59** | 0.59 | +0.003 |
| fitted maximum slope | plate-referenced | **0.70** | 0.72 | +0.015 |

So the docstring's guess was right for the AUC surface and off by three hundredths for the
slope surface, and now both are measured. Referencing to plate lowers the AUC surface's
held-out skill by about 0.06 and leaves the slope surface's unchanged; every slice still
peaks on a panel edge (29–30 of 30), so the "no interior optimum" reading stands under both.

**Control-inclusion decision (#772, 2026-09-11).** Keep `ctrl_media` in both the fit and the
held-out skill in both reference modes. Each eligible condition, including the control,
counts once: AUC has n = 70; slope has n = 69 because MPOB_009 has no acceptable fit.
The control's plate-referenced mean is zero by construction, but its measured contribution
to skill is comparable in raw and plate modes:

| surface | held-out R² delta, raw | held-out R² delta, plate |
|---|---|---|
| AUC above baseline | +0.0247 | +0.0248 |
| fitted maximum slope | −0.0065 | +0.0056 |

Deltas are control-included minus control-excluded, with smoothing selected independently
in each arm. Removing the control costs about 0.025 in AUC skill in either mode. This
supports treating it as an ordinary seventieth design point at the low corner of the box;
the small slope deltas have opposite signs and do not support a plate-specific anchor
effect. The `_skill.tsv` records `control` and n for each arm; `excluded` rows are
diagnostics with n = 69 (AUC) / 68 (slope). The rendered surfaces, their reported skill,
and their per-condition held-out predictions retain the control. For other inputs,
`absent` means a metric has no usable control point. An exclusion diagnostic that cannot
be fitted or scored is reported as a degraded operation and omitted (#815), while primary
outputs and skill are retained. Strict failure mode raises with the original diagnostic
error as its cause.

**The archived grid is untouched.** The first-version directory
`outputs/round2_response_surface_grid/` is unchanged (sha-checked before and after), the
script refuses to write into it, and the corrected run lives in
`outputs/round2_response_surface_grid_nested_cv/`, registered as
`act:r2_response_surface_grid_nested_cv` (replay VERIFIED on the skill table). Its 590 nm
per-well input had been unregistered since #595 and is now `act:r2_kinetic_fits_590`,
re-recorded the same way as #754's 740 nm table (one column added by #691, all 17 shared
columns identical within rtol 1e-6, the grid's outputs byte-identical before and after).

**What this hands to the manuscript.** If the Figure 7 title or caption quotes the R²
values, they are tuning scores: quote the held-out ones (0.65 / 0.70) and say how they were
obtained, or drop the numbers. If the figure is meant to show effects net of plate, the
plate-referenced render is the one to place, with 0.59 / 0.70. Either way, say the surfaces
carry no uncertainty band. The choice between raw and plate-referenced is authorial.

## 5. The described replicate-outlier procedure has no implementation (#719)

**What was wrong.** The methods text described a QC step — Ward clustering of replicates,
wells removed beyond 3 SD from their cluster centroid, over 95% retained — that does not
exist in this repository. An ignore-independent search (`grep -r`, gitignored `data/` and
`outputs/` included) finds no code that measures a distance from a cluster centroid and no
code that reports a retention fraction. What does exist, and what each piece actually does:

| what exists | what it does | removes wells? |
|---|---|---|
| `scripts/fit_kinetic_curves.py` `fit_quality_ok` (R² ≥ 0.9) | flags per-well Gompertz fits that do not describe the data | from the **slope** aggregate only |
| `scripts/analyze_plate_replicates.py` `detect_outliers` | z-score flag, default **3 SD from the replicate mean** (the likely origin of "3 SD") | switch `remove_outliers` defaults off; no caller in the repository turns it on |
| `scripts/cluster_heatmap_replicates.py` | Ward-linkage clustering of replicates it **synthesises** from each condition's mean ± SD | nothing — and it could not identify a real outlying well |
| `src/microgrowagents/utils/data_auditor.py` | IQR detector used by the research auditor | not in the analysis pipeline |

**The rule the code applies, stated once.** Every well contributes its measured
`AUC_above_baseline`. The fitted maximum slope contributes only from `fit_quality_ok`
wells. A condition with no acceptable fit leaves the slope surface and stays in the AUC one.
That is the whole rule, it is per well, and it is what `scripts/regenerate_response_surface_grid.py`
and `scripts/build_metric_sensitivity_table.py` implement.

**Measured on the artifacts of record.**

| channel | wells | `fit_quality_ok` | retained (slope) | conditions with no acceptable fit |
|---|---|---|---|---|
| 740 nm (`outputs/round2_kinetic_fits/`) | 292 | 282 | 96.6% | MPOB_009 |
| 590 nm (`outputs/round2_kinetic_fits_590/`) | 292 | 284 | 97.3% | MPOB_009 |

So "over 95% retained" happens to be true of the rule that exists — for the slope, and
for a different reason than the one described. For the AUC, retention is 100%.

**What was done.** `tests/test_replicate_inclusion_rule_719.py` pins all of the above against
the code (no centroid distance anywhere under `scripts/`; the detector's default is a 3-SD
z-score with removal off and never enabled; the clustering script synthesises its
replicates and removes nothing) and, where the local artifacts are present, against the real
well counts. The v2 architecture diagram no longer lists an "Outlier filter" under
`analyze_plate_replicates.py` or presents `cluster_heatmap_replicates.py` as a QC stage;
its clustering box now says it clusters condition means with no well removal. No number
in the repository moved: the rule was already the one applied.

**Count-pin decision (#781, 2026-09-11).** Retain the exact 282/284 well-count assertions
and close the solver-drift concern. The nearest recorded fits on either side of R² = 0.9
are well separated from the threshold:

| channel | nearest below 0.9 | nearest above 0.9 |
|---|---|---|
| 740 nm | 0.886424 | 0.910408 |
| 590 nm | 0.880025 | 0.910167 |

A flip requires an R² perturbation of at least 0.010167 on these artifacts. These are not
marginal wells at solver-round-off distance from the cutoff. A fitter change that moves a
count is a change the test should catch. A per-channel artifact check requires the nearest
fits to stay more than 0.005 from the threshold, so a future re-record can reopen this
question without weakening the retained-count assertions.

**The one reading under which the sentence could still be true (#780).** If the step was
applied *outside* this repository — in a spreadsheet, before the plate-reader exports
reached `data/experimental/` — then the per-well tables here already reflect it, the 292-well
count is post-removal rather than raw, and nothing in the release can reconstruct which wells
went. That is a bench question, not one this repository can settle: it needs either the list
of removed wells (to be recorded as a gap with the raw count) or confirmation that none were.

**What this hands to the manuscript.** Replace the Ward/centroid/3-SD sentence with the
rule above: all wells for AUC; fitted-slope quantities from wells whose Gompertz fit reaches
R² ≥ 0.9, which retained 282 of 292 wells at 740 nm and 284 of 292 at 590 nm (MPOB_009 has
no acceptable fit and is absent from slope-based displays). If a retention figure is quoted,
it is 96.6% / 97.3% and it applies to the slope only.

## 6. Skill count reported three ways (43 / 45 / 44) and mixing science with tooling (#721)

**What was wrong.** `docs/architecture/architecture_taxonomy.json` carried `skills = 43`,
`skills_listed = 45` and `skills_unique = 44` with nothing to say what separated them. They
were three populations: the code registry's release set (43, a hand-pinned constant), the
Markdown catalog's entries (45), and that catalog's distinct slugs (44). The catalog and the
registry disagreed on five names — it listed a plain function, a Claude Code Markdown skill
and the executor class as skills, and omitted two registered skills — and the headline 43
counted code review, test-driven development and skill scaffolding alongside genome analysis.

**What was done.** One count, generated. `scripts/validate_architecture_taxonomy.py` now
reads the release set from `SkillRegistry.discover_skills(include_experimental=False)` — the
registry the runtime uses — writes it as `counts.skills`, fails if it disagrees with the
Figure 1 pin, fails if the catalog does not enumerate exactly that set, and splits it by the
registry's own category field into buckets that every category maps to (an unmapped
category is a failure, not a guess):

| bucket | n | what it holds |
|---|---|---|
| **scientific** | **30** | core (genome, chemistry, knowledge, modelling), design, analysis and workflow skills |
| infrastructure | 3 | `initialize-database`, `export-results`, `validate-ingredient` |
| development / meta | 10 | code review, TDD, debugging, verification, skill scaffolding and validation, schema review |
| **total (registry release set)** | **43** | |

The catalog was brought to the registry: `fba-gene-knockout-lanthanophore` and
`review-schema` added; `optimize_growth_conditions()`, `plot` and `ParallelSkillExecutor`
kept as documentation but no longer written as skill entries. Its counts are now labelled
`doc_catalog_unique = 43` and `doc_catalog_listed = 44`, the excess being one named
cross-listing. `tests/test_architecture_taxonomy.py` fails on any divergence.

**What this hands to the manuscript.** "43 skills" stays true as the release-set count, but
as a capability denominator it is **30 scientific capabilities** (plus 3 utilities and 10
skills that act on the repository's own source). Quote 43 only with that split, or quote 30.

## Sources

`scripts/ablation/det_md_baseline.py` · `tests/scripts/test_det_md_baseline_factor_canonical.py` ·
`scripts/benchmark/run_dry_benchmark.py` · `tests/scripts/test_run_dry_benchmark.py` ·
`outputs/table_s2_benchmark/` (archived 740 nm, as reported) · `outputs/table_s2_benchmark_590/` (corrected, alongside) ·
`REPRODUCIBILITY.md` (Table S2 rows, Figure 3 row, Figure 6 row) ·
`scripts/regenerate_response_surface_grid.py` · `tests/test_scripts/test_regenerate_response_surface_grid.py` ·
`tests/test_replicate_inclusion_rule_719.py` · `scripts/validate_architecture_taxonomy.py` · `docs/architecture/architecture_taxonomy.json` · `docs/AGENTS_SKILLS_TOOLS.md` · `scripts/fit_kinetic_curves.py` · `scripts/analyze_plate_replicates.py` · `scripts/cluster_heatmap_replicates.py` · `scripts/generate_architecture_diagrams_v2.py` ·
`outputs/round2_response_surface_grid/` (archived first version) · `outputs/round2_response_surface_grid_nested_cv/` (corrected, alongside) ·
`scripts/regenerate_v10_scatterplot_matrix.py` · `tests/test_scripts/test_regenerate_v10_scatterplot_matrix.py` ·
`outputs/round2_design_coverage_delivered/` (corrected, alongside the placed planned asset) ·
`outputs/ablation_det_md/` (archived, as reported) · `outputs/ablation_det_md_chemical_identity/` (corrected, alongside) ·
`data/provenance/round2_manifest.yaml` (`act:r2_det_md_ablation`, `act:r2_det_md_ablation_chemical_identity`,
`claim:r2_det_md_recovers_four`, `act:r2_held_out_benchmark`, `act:r2_held_out_benchmark_590`,
`claim:r2_factors_carry_learnable_signal`, `act:r2_design_coverage_delivered`) · issues #718, #717, #743, #725, #747.
