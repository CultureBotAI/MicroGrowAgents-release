# Exploratory ANOVA plan: ingredient main effects and interactions in growth responses

**Date:** 2026-10-07 · **Status:** pre-specified, post hoc, exploratory · **Plan of record:**
`provenance/exploratory/anova_factor_decomposition_v1.yaml`

This plan was committed before any response-based model, test, effect estimate or variance
fraction was computed.
- **It is a new, post hoc analysis.** It is not part of the original campaign and does not change or update any frozen input, output, pin, reported result or manuscript claim.
- **Where its results go:** a dated exploratory directory, plus a tracked report, `docs/exploratory/ANOVA_FACTOR_DECOMPOSITION_20261007.md`.

## What already exists

A read-only search, including ignored files and git history, found **no existing model or table that decomposes growth responses into ingredient main effects and interactions**:
- **One-way per-well ANOVAs.** Both use condition as a single factor:
  - `scripts/compare_round2_growth_axis.py`, used to choose the growth axis;
  - the plate-drift check in `scripts/analyze_round2_nd_within_plate.py`.
- **A plate-blocked OLS with linear main effects only** (`scripts/analyze_round2_plate_blocked_response_surface.py`). Its response is Nd (abs660), not growth.
- **A full-quadratic "drop-factor R² loss"** in `src/microgrowagents/analysis/agentic_results.py:145-202` and `provenance/prereg/response_surface_reference_v1.json`. It is not comparable:
  - it counts each interaction under both of its factors;
  - it clips and renormalizes the shares;
  - it has no plate term;
  - it uses peak responses.
- **Sobol indices on GP surrogates,** first and total order only, with no second-order indices. The defective round-1 Nd Sobol artifacts are excluded outright.
- **An archival round-1 interpretation report** lists "No Interaction Analysis" as a limitation, because the design is space-filling, not factorial. It is in the gitignored `data/provenance/historical_recovery/r1_interpretation_20260213/original_report.md`.
  - *Correction (2026-10-07, after the analysis ran, #1231):* this line first called it the frozen round-1 interpretation report. It is the archival original.

## Feasibility verdict: conditionally feasible

A **regression ANOVA** is defensible for round 2a and for round 1, analysed separately. That means nested-model F-tests and coefficient confidence intervals for a pre-declared polynomial surface. A classical factorial ANOVA is **not** appropriate: the design is a 69-point space-filling (MaxPro) design with no crossed factor levels.

**Why it holds:**
- **Unit of analysis.** The 4 wells per condition are technical replicates that share one preculture, plate and run. So the unit is the **cell mean** (one condition on one plate), and factor terms are tested against between-condition error.
- **Equivalence to a mixed model.** Every cell has exactly 4 wells, so OLS on cell means equals the well-level REML fixed effects of `y ~ terms + C(plate) + (1|cell)`.
- **Estimability, from the design alone.**
  - The full model has 6 linear, 6 quadratic and 15 two-factor interaction terms plus plate. It has full rank, with 42 residual degrees of freedom in each round.
  - The largest variance inflation factor is 3.86 in round 2 and 2.90 in round 1 on the linear scale.
- **Curvature comes first.** Without quadratic terms, interaction coefficients absorb curvature. In round 2, Succinate×Methanol takes on most of the Methanol² term. So interactions are interpreted only in the full quadratic model.
- **Power is limited.** The smallest detectable interaction is about 3.8 standard errors after Holm adjustment over 15 tests. A non-significant interaction is therefore uninformative, and absence of an interaction is never claimed.

**Not feasible, and excluded:**
- a balanced factorial ANOVA;
- pooling the two rounds: they share no factor points except the control, and their recipe, reader, wavelength, observation window, methanol bound and Nd dose differ;
- condition × plate terms;
- round-1 position effects, which are aliased with condition;
- three-factor interactions;
- any decomposition of the 48-well validation, which has fewer design points than an additive model has parameters.

Inference is limited to this run and preculture.

**What a variance fraction means here.**
- Fractions depend on the model, the coding, the response and factor scales, and this design's distribution of points.
- With correlated terms there is no unique, model-independent decomposition. Unique and overlapping contributions are therefore reported against a stated denominator, and are not forced to sum to 100%.
- An interaction fraction means "variation explained by product terms beyond additive-plus-quadratic, under this coding". It is not a claim of mechanistic synergy.

## Endpoints

Each endpoint is its own family and is never combined with another.

| ID | Role | Response | Source |
|---|---|---|---|
| E1 | Primary | Round 2a, 590 nm, `AUC_above_baseline` (own first read subtracted, 0–47.67 h) | `outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv` |
| E2 | Secondary family (round 1) | `sparse_auc_above_17h`, recomputed and checked against the adopted per-well table | `…__results/plate{1,2,3}.tsv` |
| E4 | Secondary family (6 h OD, separate culture) | `OD600_net_t2` | round-2 arsenazo wide table |

**E2's response choice.** `sparse_auc_above_17h` is baseline-adjusted, like E1. The unblanked `sparse_auc_observed_17_46` would let medium absorbance that varies with factor levels pose as a main effect, so it and the 46 h OD are pre-specified sensitivities instead.

**E2's limits.** Round 1 carries the major deviation `dev:r1_cell_clumping` and a non-randomized layout, and its interpretation is limited accordingly.

*Note of 2026-12-17 (#2237).* The plan file labels E2's round "600 nm inferred". That was the registry's evidence class for round 1's growth wavelength when the plan was frozen. The operator attested 600 nm on 2026-12-14 (#2234; `mod:r1_od600` in `src/microgrowagents/schema/measurement_modalities.yaml`). The plan file is pinned by its sha256 and is left as written.

**Residual Nd is excluded.** It is not a growth response, and the pre-designated Nd analyses stand.

## The analysis

The plan of record (the YAML) fixes every detail:
- **Models:** plate-only → linear → plus quadratic → plus the 15 interactions, each including `C(plate)`. Marginality is always kept.
- **Tests:** exact F-tests on cell means with the full model's residual df. They use Type II, marginality-respecting comparisons, plus a wild-bootstrap check of the global tests.
- **Coefficient intervals:** t, HC3 and wild-bootstrap (B = 9,999, seed 20261007).
- **Multiplicity:** Holm within families of 15 interaction, 6 curvature and 6 factor tests. A global gate on non-additivity is applied, and all 15 interaction estimates are reported regardless.
- **Variance fractions:** the denominator is the plate-adjusted between-condition variation. Sequential fractions are shown in both orders; unique fractions and their (possibly negative) overlap are reported. Nothing is clipped or renormalized.
- **Predictive check:** grouped 10-fold cross-validation, 50 repeats, stratified by plate, keeping each condition together. It compares the additive-plus-quadratic and interaction models out of sample.
- **Sensitivity fits and diagnostics:**
  - no plate term;
  - control-referenced response;
  - control cells excluded;
  - log10 factor scale;
  - log or normal-score response;
  - cell medians;
  - REML;
  - leave-one-condition-out;
  - fit-gate wells excluded;
  - round-2 position covariates, which are descriptive only.
- **Decision rules:**
  - **"Interaction evidence (exploratory)"** requires all of: a passed global non-additivity gate, Holm significance, a bootstrap interval excluding zero, sign stability across the key sensitivity fits, and sign stability under leave-one-condition-out.
  - **"Suggestive"** and **"uncertain"** are reported as such.
  - **Qualifiers** are added for scale dependence and for extrapolation-limited corners. The latter apply to round 2 Succinate:Methanol, and round 1 NH4:Succinate and Methanol:PQQ.
- **Fallbacks:** three triggers that do not depend on significance (influential cells, unstable standard errors, unstable fractions) move an endpoint to a narrower model with no pair attribution. The full model's results are still reported, labelled as not supported.

## Decisions taken for this plan

The owner's request delegated these choices to the analyst:
- **Factor scale:** linear mM is primary, because it is the scale the design was generated on and it is well conditioned. log10 is a sensitivity.
- **Wells failing the 590 nm fit gate:** kept, because that gate applies to curve fits, not to AUC. Excluding them is a sensitivity.
- **Media preparation:** unknown. The cell-mean analysis is valid either way, and within-cell variance is reported as technical noise only.
- **No equivalence margin is set,** so "no interaction" and "small, if any" are never used.
- **Plan authors' exposure:** they had seen prior control-contrast counts, two control standard deviations and Sobol summaries. They had not seen any factor-effect result, because none existed.
- **Review:** an independent skeptical reviewer who did not write the code reviews the interpretation.

## Related records

### Runner maintenance

The safeguards in #1226 apply to subsequent executions; they do not revise the frozen
plan or rewrite recorded analyses. Cross-validation and leave-one-condition-out refits
refuse a rank-deficient training design and identify the model and omitted group.
Full-rank fits retain the same least-squares calculation.

For E1, the already-pinned `r2_arsenazo_wide` input supplies an independent layout check:
its six recorded ingredient levels must agree with the condition rollup, and its physical
well/plate/condition assignments must match the 590 nm table. Its response measurements
are not used for E1. This check runs whenever E1 is loaded, including design-only loads.

New TSV writes retain 17 significant digits. When reloading them with pandas, use
`float_precision="round_trip"` for exact binary64 recovery. Historical 10-digit tables
remain unchanged; the composite runner's scalar reproduction check accepts their original
precision as well as the new precision (#1258). New run receipts record `table_float_format`;
older receipts use their original 10-digit contract. The composite table comparator reports
agreement at that recorded precision separately from exact cell-text agreement (#1261).

The output-registry gate checks markers in every locally present registered directory
and reports unavailable directories. An unrelated new analysis does not require installing
historical outputs; missing markers in present directories still fail the gate.

### Analysis records

- **Amendments before any response was fitted:** `provenance/exploratory/anova_factor_decomposition_v1_amendments.yaml`. The design-only stage showed two settings reacted to design leverage rather than to the data, so they were changed before the canary and before any real response:
  - **A1:** the coefficient and fraction bootstrap uses leverage-adjusted (HC2) residuals. Raw residuals would have made the intervals about a quarter too narrow.
  - **A2:** the standard-error fallback trigger compares HC2 rather than HC3. With HC3 it fired in more than half of simulated pure-noise runs.
  - **A3:** the extrapolation qualifier covers both the pairs the plan names and the pairs the rule computes.
  - The fraction-stability trigger is kept as frozen.
- Design-lineage discrepancies found during discovery are filed as #1216. The analysis reads factor levels only from the executed per-round tables, never from the mis-linked entities or the transposed sheets.
