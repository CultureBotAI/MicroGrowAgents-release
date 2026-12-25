# Exploratory ANOVA of ingredient effects on growth (2026-10-07)

**Status:** new, post hoc, exploratory analysis.
- **Plan:** `provenance/exploratory/anova_factor_decomposition_v1.yaml` (prose companion: [`EXPLORATORY_ANOVA_PLAN.md`](../EXPLORATORY_ANOVA_PLAN.md)). It was committed and pushed before any response was fitted.
- **Amendments:** `provenance/exploratory/anova_factor_decomposition_v1_amendments.yaml`. They were decided from the design alone, before any response fit. Amendment A2 decides whether E1 and E4 get pair-level results at all (see the bottom line).
- **Review:** two independent, read-only reviewers checked the work, one for statistics and code and one for interpretation and provenance.
  - Their findings are filed as #1218–#1226. A final pre-merge review added #1229–#1232.
  - The post hoc robustness checks they asked for run in a separate review stage and never change a label.
- **Scope:** nothing here changes a frozen input, output, pin, reported result or manuscript claim.

## Bottom line

**Feasibility: conditionally feasible.** A regression ANOVA is defensible for each round separately. It uses nested-model F-tests and coefficient intervals for a pre-declared quadratic-plus-interaction surface, fitted to cell means with plate as a fixed effect. A classical factorial ANOVA is not possible, because the design is a 69-point space-filling design with no crossed levels. The 48-well validation and the residual Nd were not decomposed (see the plan).

| Endpoint | Global non-additivity (pre-specified label) | Pairs labelled "interaction evidence" | Of those, stable under the post hoc checks | Fallback as amended / under the frozen trigger |
|---|---|---|---|---|
| **E1** round 2a, 590 nm AUC above own baseline (primary) | evidence | Phosphate:NH4, Phosphate:Succinate, NH4:Succinate, NH4:Methanol | Phosphate:NH4; Phosphate:Succinate (scale-ambiguous) | none / **F1** |
| **E2** round 1, sparse AUC above the 17 h read | uncertain | none | — | none / none |
| **E4** round 2, 6 h OD600 (sibling culture) | in-sample only | none (4 suggestive) | — | none / **F1** |

- **E1 meets the pre-specified evidence rule for non-additivity.**
  - The test: F(15, 42) = 4.83, p = 3×10⁻⁵, with bootstrap p 0.0005.
  - It holds in every sensitivity fit (p ≤ 0.025) and is stronger without the fit-gate wells (F = 8.0, p = 6×10⁻⁸).
  - Out of sample, the interaction model predicts better (Q² 0.67 against 0.56). However, the interval for the gain (0.004–0.206) falls below zero when any one of MPOB_058, MPOB_008 or MPOB_041 is left out.
- **Two of the four labelled E1 pairs are robust.**
  - **Phosphate:NH4** is the most stable: it survives every standard-error choice, the exclusion of fit-gate wells, leave-one-out, and both scale checks.
  - **Phosphate:Succinate** is stable but scale-ambiguous.
- **The other two depend on one condition, MPOB_009.**
  - **The pairs:** NH4:Succinate and NH4:Methanol.
  - **The condition:** MPOB_009 is the lowest-growth condition, and all four of its wells failed the 590 nm curve-fit gate.
  - **Robust inference:** with heteroskedasticity-robust (HC2) errors, their Holm p are 0.16 and 0.11. Without the fit-gate wells they are 0.094 and 0.053.
  - **Leave-one-out:** leaving MPOB_009 out lowers them by 47% and 40%.
- **Amendment A2 decides whether pair-level results exist.**
  - The frozen standard-error trigger (HC3) exceeds its limit for 6 of 15 terms in E1 and 5 of 15 in E4. Under the frozen plan, both endpoints would therefore have moved to fallback F1, which reports neither pair attribution nor interaction fractions.
  - A2 replaced HC3 with HC2. It was fixed from design-only simulations, in which HC3 fired in 53–56% of pure-noise runs, before any response was fitted (see the timeline under Reproduce).
  - A1 and A3 change no label.
- **Size of the interaction share.** D is the plate-adjusted between-condition variation of the E1 cell means, 52.5 (OD·h)².
  - The 15 product terms take 0.18 of D after the linear and quadratic terms, or 0.22 if entered before the quadratic terms.
  - Subtracting their null expectation leaves 0.14.
  - These intervals are biased upward (see the fraction table).
- **Absence of an interaction is never claimed.** E2's interaction intervals are finite but wide (95% t intervals from −1.06 to +1.41 OD·h per SD × SD): they allow sizeable effects of either sign as well as none. E4's interactions are at most suggestive.

## What was available

**Inputs and their checks.** Every input was read from the maintainer checkout without modification. Each must match the sha256 recorded in the plan, or the runner refuses to start.

| Input | Used for | Check |
|---|---|---|
| `outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv` | E1 response (`AUC_above_baseline`); fit-gate flags | 292 culture wells, 73 cells × 4 |
| `…round2_results/condition_design_outputs_merged.csv` (`ent:r2_condition_rollup`) | round-2 factor levels (E1, E4) | 69 designs + control |
| `…round2_results_asezuran/master_wide_with_nd_predictions.csv` | E4 response (`OD600_net_t2`) | Same layout as the Odin plates (stage A). Factor columns match the rollup within six-decimal rounding. |
| `…__results/plate{1,2,3}.tsv` (`ent:r1_plate{1,2,3}`) | E2 response and round-1 factor levels | Recomputed with `scripts/analyze_growth_auc_primary.py`. Equal to the adopted per-well table within 1e-12. That table came from the same script, so this checks determinism, not independent validation. |
| `…/factors_v10.json` | round-1 units and bounds | All designed levels within the declared bounds |

**Never used:**
- the defective round-1 Nd Sobol and BO artifacts;
- the mis-linked round-2 design entities and the transposed sheets (#1216);
- the non-authoritative arsenazo copies of the round-1 plates;
- retracted outputs.

**Prior work.** None of it decomposes growth into ingredient main effects and interactions (see the plan's inventory, and the Sobol comparison below).

## Model and scope

**Unit of analysis.**
- The unit is the cell mean: one condition on one plate.
- Every cell holds 4 technical-replicate wells, so OLS on cell means equals the well-level REML fixed effects of `y ~ terms + C(plate) + (1|cell)`. The largest difference was 1.5×10⁻¹³ (E1).
- Factor terms are therefore tested against between-condition error, never against well-to-well noise.

**Coding.**
- Linear mM, z-scored over the 69 designed conditions.
- Quadratic terms are `z²` and interactions are `z_a·z_b`, neither re-centred.
- Plate is a treatment-coded fixed effect.
- Coefficients are in response units per SD (or per SD × SD).

**Models.** Every model includes the intercept and plate. Marginality is always kept.

| Model | Terms |
|---|---|
| P0 | plate only |
| M1 | + 6 linear |
| MQ | M1 + 6 quadratic |
| M2 | M1 + 15 interactions |
| M3 | M1 + 6 quadratic + 15 interactions: 31 parameters in round 2 and 30 in round 1, 42 residual df in each |

**Tests.** All are Type II nested F-tests that use M3's residual mean square:

| Test | Comparison |
|---|---|
| H_int | M3 vs MQ, 15 df |
| H_curv | M3 vs M2, 6 df |
| H_ab | each interaction, 1 df |
| H_aa | each quadratic term, 1 df |
| H_tot | each factor's 7-df set |
| H_add | each factor's linear and quadratic pair, within MQ |

Holm and BH adjustments apply within each family. A restricted-residual wild bootstrap checks the global tests. Rademacher weights are used, with the control cells sharing one draw, B = 9,999 and seed 20261007.

**Intervals.** Each coefficient gets three intervals:
- a t interval with 42 df;
- an HC3 interval;
- a wild-bootstrap percentile interval with leverage-adjusted residuals (amendment A1).

**Variance fractions.**
- **Denominator:** D = RSS(P0), the plate-adjusted between-condition variation of the cell means.
- **Sequential fractions** are shown in both orders. They sum to 1 by construction.
- **Unique fractions** are shown for each block, term and factor set, together with the overlap.
- **Adjusted fractions and partial η²** are reported alongside.
- Nothing is clipped or renormalized.

**Out-of-sample check.**
- Grouped 10-fold cross-validation, 50 repeats.
- Folds are stratified by plate, and control cells always train.
- The models compared are P0, M1, MQ, M2, M3, and M3 with a ridge penalty on the 15 interaction coefficients.
- The paired comparison is d = squared error(MQ) − squared error(M3) per condition, with a bootstrap interval over conditions.

**Decision rules (pre-specified).** "Interaction evidence (exploratory)" needs all of:
- a passed H_int gate;
- Holm p < 0.05 on classical errors;
- a bootstrap interval excluding 0;
- the same sign, at half the size or more, in four sensitivity fits: no plate, controls excluded, cell medians, and REML;
- the same sign in all 69 leave-one-condition-out refits.

**Qualifiers:**
- **scale_dependent:** the pair is not significant, or flips sign, on the log response scale (normal scores if the log is undefined).
- **scale_ambiguous:** the same, under log10 factor coding.
- **extrapolation_limited:** an outer-quartile corner of the pair holds one design point or none.

**Known weaknesses of these rules** (#1219, #1225). The REML refit equals cell-mean OLS by construction when cells are balanced, so it cannot disagree. The leave-one-out check reads sign only. The Holm step uses classical errors. "Suggestive" is not corrected for multiplicity: the canary labelled two pairs with no planted effect as suggestive.

## Design-only findings (stage A)

- **Layouts and units.**
  - The round-2 Odin and arsenazo layouts are identical.
  - Round-1 levels are within the declared bounds.
  - Full rank and 42 residual df in both rounds.
  - Largest VIF in M3+plate: 4.02 in round 2 (Succinate:Methanol) and 2.83 in round 1 (NH4:Succinate). The plan quoted 3.86 and 2.90 from discovery; no rule depends on these numbers.
- **High leverage.** Mean leverage in M3+plate is 0.42, and the largest single-condition leverage is 0.76 in round 2 and 0.81 in round 1.
  - **Bootstrap residuals (A1).** Raw-residual wild-bootstrap intervals would have been about a quarter too narrow: their expected SE ratio is 0.69–0.76 for the interaction terms. The bootstrap therefore uses leverage-adjusted residuals.
  - **Standard-error trigger (A2).** The plan's HC3-based trigger fired in 53–56% of simulated pure-noise responses over the real designs, against 0% for HC2. It therefore uses HC2.
  - **Not simulated:** the HC2 trigger's ability to fire under unequal variance or a single outlier (#1218).
- **Cook's distance trigger is nearly inert.** With 31 parameters and 73 cells it can exceed 1 only at leverage above about 0.43, and it fired in none of 800 simulations. No trigger reacts to a single gross outlier such as MPOB_009 (#1218, #1225).
- **Fraction-stability trigger kept as frozen.** It fires in 4.5–5% of pure-noise simulations. With a correctly specified surface it fires in 28.5% (round 2) and 67% (round 1), because single high-leverage conditions move unique fractions. It did not fire for any real endpoint.
- **Sparse corners.**
  - Round 2 Succinate:Methanol has 0 points in its high/high corner.
  - Round 1 NH4:Succinate has 1 point in its sparsest corner.
  - Round 1 Methanol:PQQ is named in the plan and is qualified as well (A3), although it holds 2 points under the empirical-quartile reading.
- **Minimum detectable interaction.** At the first Holm step with 80% power, it is 0.58–1.07 σ in round 2 and 0.61–0.89 σ in round 1, where σ is the between-condition residual SD of a cell mean.

## Results

### E1: round 2a, 590 nm AUC above each well's first read (primary)

- **Range:** cell means run from 1.42 to 7.07 OD·h; the control cells from 3.50 to 4.14.
- **Fit:** plate-adjusted R² is 0.897, and the residual SD of a cell mean is 0.36 OD·h.
- **Technical noise:** within-cell noise is 7% of the well-level variation and about 16% of a cell mean's residual variance.

**Global and factor-level tests** (F, with df 42 in the denominator):

| Test | F | p | Holm p | Bootstrap p |
|---|---|---|---|---|
| H_int (15 df) | 4.83 | 3×10⁻⁵ | — | 0.0005 |
| H_curv (6 df) | 2.33 | 0.049 | — | 0.023 |
| H_tot Phosphate (7 df) | 30.6 | 2×10⁻¹⁴ | 1×10⁻¹³ | |
| H_tot NH4 | 15.9 | 5×10⁻¹⁰ | 3×10⁻⁹ | |
| H_tot Succinate | 8.70 | 1×10⁻⁶ | 6×10⁻⁶ | |
| H_tot Methanol | 2.73 | 0.020 | 0.059 | |
| H_tot Co | 2.27 | 0.047 | 0.094 | |
| H_tot PQQ | 1.96 | 0.084 | 0.094 | |

The additive-model tests, H_add, drop a factor's linear and quadratic terms from MQ. They carry the plan's mis-specification caveat, because interactions are present. Their Holm p-values:
- phosphate, NH4 and succinate below 0.001;
- PQQ 0.018, although PQQ's H_tot, which includes its interactions, has Holm p 0.094;
- Co and methanol 0.055 each.

H_curv is not stable across the sensitivity fits: its p ranges from 1×10⁻⁸ (log10 coding) to 0.10. Curvature is not claimed.

**Interactions** (coefficient per SD × SD of the two factors, in OD·h). The labels follow the pre-specified rules. The Holm columns for HC2 and HC3 errors and for the fit with the fit-gate wells excluded are post hoc.

| Pair | Estimate | t 95% CI | HC3 95% CI | Holm p: classical / HC2 / HC3 | Holm p, fit-gate wells excluded | Label | Qualifiers |
|---|---|---|---|---|---|---|---|
| Phosphate:NH4 | +0.367 | 0.256, 0.479 | 0.184, 0.551 | 7×10⁻⁷ / 1×10⁻⁵ / 0.003 | 2×10⁻⁹ | interaction evidence (exploratory) | — |
| Phosphate:Succinate | +0.253 | 0.135, 0.371 | 0.102, 0.404 | 0.001 / 0.0004 / 0.022 | 2×10⁻⁶ | interaction evidence (exploratory) | scale_ambiguous |
| NH4:Succinate | +0.320 | 0.179, 0.460 | −0.028, 0.667 | 0.0006 / 0.16 / 0.80 | 0.094 | interaction evidence (exploratory) | — |
| NH4:Methanol | +0.268 | 0.121, 0.416 | −0.002, 0.538 | 0.008 / 0.11 / 0.67 | 0.053 | interaction evidence (exploratory) | scale_ambiguous |
| NH4:Co | −0.146 | −0.265, −0.027 | −0.303, 0.010 | 0.19 / 0.14 / 0.80 | 0.053 | suggestive | scale_dependent, scale_ambiguous |
| other 10 pairs | −0.09 to +0.11 | all within −0.21, +0.27 | | ≥ 0.90 (classical) | | uncertain | Succinate:Methanol also extrapolation_limited |

The HC2 wild-bootstrap 95% intervals exclude 0 for all four evidence pairs. They are listed in `coefficients_M3_plate.tsv`.

**Reading the "uncertain" pairs.** Their 95% t intervals together span −0.212 to +0.266 OD·h per SD × SD. The wider HC3 intervals span −0.30 to +0.39, and given the leverage they are the safer bounds:
- effects outside a pair's interval are not supported by these data;
- smaller effects in either direction, including zero, remain possible.

For scale, the minimum detectable interaction at 80% power after Holm is 0.21–0.38 OD·h per SD × SD.

**Main effects and curvature at the design centre:**
- **Linear:** Phosphate −0.59 (CI −0.70, −0.49); NH4 −0.32 (−0.46, −0.18); Co +0.14 (0.04, 0.23).
- **Curvature:** suggestive only, for Succinate² (−0.15) and PQQ² (+0.20). Neither survives Holm adjustment over 6 terms.

**Influential cells.**
- **MPOB_009** has a studentized residual of −7.05 and a Cook's D of 0.62, below the trigger of 1.
  - It is the lowest-growth condition: 88.5 mM NH4 and 1.3 mM succinate.
  - It carries 30% of the residual SS. All four of its wells failed the 590 nm curve-fit gate; that gate concerns the Gompertz fits, not the AUC, so the plan kept them.
  - Leaving it out lowers NH4:Succinate from 0.32 to 0.17 (−47%) and NH4:Methanol from 0.27 to 0.16 (−40%), with their signs kept.
  - Phosphate:NH4 (0.30–0.39 across all leave-one-out refits) and Phosphate:Succinate (0.23–0.30) are stable.
- **Other cells above the Cook's flag of 0.095:**
  - MPOB_049: 0.24, studentized residual −3.16;
  - MPOB_004: 0.17;
  - MPOB_007: 0.13, leverage 0.76 (also leverage-flagged);
  - MPOB_041: 0.097.

**Lack of fit.** Against pure error, the lack-of-fit test gives F(42, 219) = 6.4, p = 1×10⁻²⁰. The between-condition scatter is larger than technical noise alone predicts. With technical replicates only, model misfit cannot be separated from condition-level preparation error, which is why the tests use between-condition error.

**Position covariates** (edge fraction, mean row and mean column) show no detectable association with the residual variation (p = 0.68, 0.85 and 0.74). Adding them shifts interaction estimates by at most 0.012, raises H_int p from 3×10⁻⁵ to 8×10⁻⁵, and raises H_curv p from 0.049 to 0.10.

**Variance fractions.** D = 52.5 (OD·h)², and the bootstrap bias of D itself is +3.9. Intervals use the leverage-adjusted wild bootstrap. The basic limits (2 × estimate − percentile limits) are a first-order bias correction, computed post hoc; they are not calibrated intervals.

| Quantity | Value | Percentile 95% | Bias | Basic 95% |
|---|---|---|---|---|
| Sequential, linear | 0.646 | 0.522–0.730 | −0.026 | 0.561–0.769 |
| Sequential, curvature (before interactions) | 0.073 | 0.023–0.156 | +0.009 | −0.010–0.123 |
| Sequential, interactions (after curvature) = unique interactions | 0.178 | 0.129–0.282 | +0.025 | 0.074–0.227 |
| Residual | 0.103 | 0.060–0.134 | −0.008 | 0.072–0.147 |
| Interactions before curvature | 0.217 | 0.146–0.337 | +0.023 | 0.097–0.288 |
| Curvature after interactions = unique curvature | 0.034 | 0.013–0.088 | +0.011 | −0.019–0.056 |
| Adjusted unique interactions (minus 15·MS_res) | 0.141 | 0.090–0.254 | +0.028 | 0.028–0.193 |

How to read these intervals:
- **Bias.** Percentile intervals of non-negative shares cannot reach 0, and they are biased upward for small shares. A simulation on this design run by the independent review found the following, though it is not among the committed outputs (#1221). The 95% percentile interval for the interaction share covered the truth 90% of the time at the observed strength, 37% at half of it, and never when the true share was zero.
- **Lower bounds.** A lower bound above zero is therefore not evidence of a non-zero share. The curvature share is an example: its percentile interval is 0.023–0.156, but its basic limits include 0.

Two further cautions:
- **Factor sets.** The unique fractions of each factor's 7-df set are 0.53 for Phosphate, 0.27 for NH4, 0.15 for Succinate, 0.047 for Methanol, 0.039 for Co and 0.034 for PQQ. They do not depend on the coding origin. They overlap, and sum to 1.07.
- **Coding-dependent quantities, not interpreted** (#1220). These drop linear terms while their squares and products stay. The plan's own rule excludes that for linear terms, and the values move with the arbitrary origin of the coding.
  - The unique linear fraction is 0.434, ranging 0.23–0.51 across four origins.
  - The single-linear-term fractions also move.
  - The overlap is 0.25 of D, which is 0.28 of the 0.90 explained, ranging 0.17–0.46.
  - Fallback trigger 3 reads the unique linear fraction, but it stays below 0.10 at every origin (largest 0.085; deviation P7).

**Out of sample** (out-of-fold Q², range over 50 repeats):

| Model | Q² | Range |
|---|---|---|
| M1 | 0.56 | 0.52–0.60 |
| MQ | 0.56 | 0.51–0.61 |
| M3 | 0.67 | 0.62–0.73 |
| M3 with ridge-penalized interactions | 0.66 | |

- Paired d (MQ − M3) is 0.096 (OD·h)², with a 95% interval of 0.004–0.206. All 50 repeats favour M3.
- The interval rests on a few conditions. MPOB_058 supplies 33% of the total gain, MPOB_008 30% and MPOB_041 15%. With any one of them left out, the lower bound falls to −0.013, −0.014 or −0.008.
- The condition bootstrap also treats conditions as independent although they share training sets, so the interval is likely too narrow (#1225).
- The out-of-fold RMSE of M3 is 0.53, against a technical-noise floor of 0.14.

### E2: round 1, sparse AUC above the 17 h read

This endpoint is very imprecise:
- **Technical noise.** Within-cell noise is 51% of the well-level variation, and the pooled within-cell SD is 2.87 OD·h against cell means of −2.2 to 13.5. Technical noise is still only about 39% of a cell mean's residual variance (REML between-cell variance 3.27, against 2.06 for the within-cell variance over 4).
- **Lack of fit.** The rest is condition-level scatter that the surface does not capture: F(42, 216) = 2.59, p = 4×10⁻⁶.
- **Controls.** The control cells differ by plate: 0.53, 2.62 and −2.23. That is consistent with the major deviation `dev:r1_cell_clumping`.

The results:
- **Global tests.** H_int F = 0.38, p = 0.98; H_curv p = 0.16. No H_tot test survives Holm.
- **Interactions.** All 15 pairs are labelled uncertain. Their minimum detectable size is 1.4–2.1 OD·h per SD × SD.
- **Out of sample.** M3 predicts worse than MQ (Q² −0.67 against 0.09; paired d −4.8, interval −7.2 to −2.7). The ridge chose the strongest penalty in 495 of 500 folds.
- **Fractions.** D = 427 (OD·h)².

  | Quantity | Value | Percentile 95% | Basic limits |
  |---|---|---|---|
  | Sequential, linear | 0.23 | | |
  | Sequential, curvature | 0.17 | | |
  | Sequential, interactions | 0.07 | 0.086–0.297 (lies wholly above the estimate; bias +0.11) | −0.15–0.06 |
  | Residual | 0.52 | | |
  | Plate-adjusted R² | 0.48 | | |
  | Adjusted unique interactions | −0.12 | | |

- **Sensitivity responses.** The unblanked `sparse_auc_observed_17_46` and the 46 h OD give the same picture (H_int p = 0.90 for each).

So the round-1 intervals are finite but wide: from −1.06 to +1.41 OD·h per SD × SD (−1.31 to +1.86 with HC3 errors). They allow sizeable interactions of either sign as well as none. The "No Interaction Analysis" limitation recorded for round 1 is in the archival original report, `data/provenance/historical_recovery/r1_interpretation_20260213/original_report.md` (gitignored, line 401). This attempt does not resolve it.

### E4: round 2 arsenazo culture, 6 h OD600 net of the matched abiotic well

- **Range and noise.** The cell means span 0.054–0.119 OD, and technical noise is 22% of the variation.
- **Lack of fit.** The lack-of-fit test is not significant (F = 1.06, p = 0.39).
- **REML.** The between-cell variance is at its boundary (≈ 0). So the cell-mean tests are exact but use 42 df rather than about 260; they are less powerful, not invalid.
- **Factor tests.** Strong for NH4 (F = 31.2), succinate (34.4), phosphate (8.6) and methanol (7.7); Co and PQQ do not survive Holm.
- **Linear effects at 6 h.** Phosphate, NH4, succinate, methanol and PQQ are negative with intervals excluding 0. Co's interval spans 0.
- **Interactions in sample.**
  - H_int F = 2.05, p = 0.035, with bootstrap p 0.026.
  - It is not stable across the sensitivity fits: p exceeds 0.05 in 3 of 8 (controls excluded 0.058, position covariates 0.075, log response 0.078), and is 0.0500 without the plate term.
- **Out of sample.** There is no detectable gain from M3: Q² 0.78 against 0.83 for MQ. The paired d is −8×10⁻⁶, with an interval of −1.6×10⁻⁵ to +1.7×10⁻⁶ that still includes a small gain. So non-additivity is "in-sample only".
- **Pairs.** Four are suggestive, none at the evidence level (Holm p 0.13–0.30).
- **Fractions.** D = 0.0112 OD².
  - Sequential: linear 0.875 (percentile 0.806–0.890), curvature 0.018, interactions 0.045, residual 0.062.
  - Interactions: percentile 0.030–0.107, bias +0.021, basic −0.016 to 0.060.
  - Adjusted unique interactions 0.023. The overlap is coding-dependent (0.54–0.71 across origins).

### Comparing E1 and E4

The two culture sets are siblings that share a preculture (`provenance/instruments/arsenazo_plate_reader.yaml`, `provenance/plans/round2.yaml`). They differ in three ways:
- the Odin plates were static and the arsenazo plates shaken;
- E1 integrates 48 h, while E4 is a single 6 h read;
- E1 is read at 590 nm and E4 at 600 nm, net of the matched abiotic well.

| E1 pair (label) | E4 estimate (p) | E4 label and qualifiers |
|---|---|---|
| Phosphate:NH4 (evidence) | +0.0004 (0.56) | uncertain; scale_dependent, scale_ambiguous; sign not stable under leave-one-out |
| Phosphate:Succinate (evidence) | −0.0018 (0.008) | suggestive, **opposite sign** |
| NH4:Succinate (evidence) | +0.0020 (0.013) | suggestive; scale_dependent, scale_ambiguous |
| NH4:Methanol (evidence) | +0.0020 (0.022) | suggestive; scale_ambiguous; fails the half-size sensitivity check |

Three of the four signs agree, but only NH4:Succinate and NH4:Methanol reach even the suggestive level in E4, and they are the two E1 pairs that depend on MPOB_009. E1's most stable pair, Phosphate:NH4, is positive but near zero at 6 h (p = 0.56). Phosphate:Succinate reverses.

### Supplementary: BH across endpoints

Across all 81 term-level tests (H_ab, H_aa and H_tot for E1, E2 and E4), E1's four evidence pairs keep q < 0.01. Three other interactions have q < 0.10:
- E4 Phosphate:Succinate (0.057);
- E4 NH4:Succinate (0.081);
- E1 NH4:Co (0.095).

## Post hoc review supplements

The `review` stage (code `2af52b0`) writes `review/post_hoc_supplements/`. It was computed after unblinding and never feeds a label, rule or trigger. It holds:

| Contents | Files |
|---|---|
| Holm over interactions and curvature with classical, HC2 and HC3 errors | `E*_interactions_holm_by_se.tsv`, `E*_curvature_holm_by_se.tsv` |
| The standard-error trigger as frozen and as amended, on the real estimates | `summary.json` |
| Percentile and basic limits, bias, and whether an interval excludes its estimate | `E*_fraction_intervals.tsv` |
| Every fraction under four coding origins (design mean, median, range midpoint, control) | `E*_fractions_by_origin.tsv` |
| The E1 fit-gate-excluded tests | `E1_fit_gate_excluded_tests.tsv` |
| The per-condition paired differences, and the interval without each of the three largest contributors | `E1_cv_paired_*` |

The cross-validation is recomputed with the same seeds and reproduces the stage-B interval exactly.

## Interpretation limits

- **The fractions are conditional.** They depend on this design's distribution of points, on the coding (linear mM), on the response scale and on the model. An "interaction fraction" is the variation explained by product terms beyond the additive-plus-quadratic model under this coding. It is not mechanistic synergy.
- **Scale matters.** Under log10 factor coding, both global tests strengthen (H_int F = 9.6, H_curv F = 13.7), but two of the four E1 pairs lose significance. Which product terms carry the non-additivity depends on the factor scale.
- **The osmolarity pattern fits in sign only.**
  - **What matches.** In E1, all six cross-terms among phosphate, ammonium sulfate, succinate and methanol are positive. These are the four factors bound by the design constraint 3·P + 3·NH4 + 3·Succ + MeOH ≤ 800. The signs alone are compatible with a response to a shared composite such as total osmolarity.
  - **What does not.** A single composite implies two things. First, linear terms of one sign, in proportion to each factor's per-SD weight (about 45, 88, 138 and 137 mM). Second, cross-terms in proportion to the products of those weights. Neither holds:
    - the linear terms differ in sign: phosphate −0.59, NH4 −0.32, succinate +0.06, methanol +0.10;
    - the largest cross-term is Phosphate:NH4 (0.37), not Succinate:Methanol (0.07). The composite predicts their ratio at about 0.2, against 5.2 observed.
  - **Alternatives, untested:**
    - factor-specific interactions;
    - non-additivity created by the response scale among the factors with the largest effects;
    - curvature and interaction trading off where the constraint shapes the design;
    - the influence of MPOB_009.
  - **Corners.** Only the Succinate:Methanol high/high corner is empty. Each of the four evidence pairs holds at least 3 points in every outer-quartile corner.
- **One preculture and one run.** The four wells per condition are technical replicates from one preculture, plate and run. Inference is limited to this run and preculture. Plate effects are estimable mainly through the one control cell per plate.
- **Round-2 well positions are descriptive only.** Their randomization is not recorded.
- **Blinding record gaps.** The plan's blinding record omits two exposures that the discovery notes disclose. The pinned plan cannot change, so the disclosure is in the deviation log (entry P2, #1224):
  - the drop-factor shares in `provenance/prereg/response_surface_reference_v1.json`;
  - the OD600_net ranges at 3, 6 and 9 h printed by a discovery script.

## Relation to earlier results and decisions for the authors

**No frozen result decomposes growth by ingredient.** The closest earlier results are the round-2 named-response Sobol indices: `outputs/sobol_named_response/`, documented in [`SOBOL_NAMED_RESPONSE.md`](../SOBOL_NAMED_RESPONSE.md).
- **Not frozen.** These tables are not pinned in `frozen_baseline.json`, which pins only the round-1 Sobol entities.
- **Different method and readout.** They are Gaussian-process surrogate indices at 740 nm and 600 nm, not 590 nm, and they use a different method. So the comparison below is loose.

| Response | Total-order indices (ST) | First-order indices (S1) | Relation to this analysis |
|---|---|---|---|
| Raw 740 nm AUC | phosphate 0.65, NH4 0.36, succinate 0.22, methanol 0.16, Co 0.10, PQQ 0.06 | phosphate 0.40; every other factor about 0.05 or less | Phosphate leads, as in E1's factor sets |
| Baseline-subtracted 740 nm AUC (the closer analogue of E1's response) | 0.22–0.46 for every factor | near 0 | The surrogate attributes most variance to non-additive structure. That agrees in direction with E1, but it is not an independent test, because the Gaussian process interpolates its own training data. Its ranking, with NH4, succinate and phosphate nearly tied, differs from E1's phosphate-first ranking. |
| 6 h OD600 (absolute, not net) | NH4 0.49 and succinate 0.42 lead | mostly first order | Consistent with E4's succinate and NH4 lead |

**Decisions** (repository owner, 2026-10-07; items 3 and 5, first made as analyst recommendations, were accepted the same day):

1. **Use only the defensible findings.**
   - **The findings:** E1's in-sample non-additivity, Phosphate:NH4, and Phosphate:Succinate with its scale qualifier.
   - **Not used as findings:** the two NH4 pairs, which depend on MPOB_009, and the predictive gain, which is fragile.
   - **Routing:** this decision goes to the manuscript task register. No manuscript claim changes here.
2. **Amendments A1–A3:** accepted.
   - A1 and A3 change no label.
   - A2 decides whether E1 and E4 report pair-level results at all. Under the frozen HC3 trigger, 6 of 15 terms (E1) and 5 of 15 (E4) exceed the limit, so both would have moved to fallback F1. It would have been F1, not F2, because no cell of the additive-plus-quadratic fit has Cook's D above 1 (maxima 0.34 and 0.25; deviation P5).
3. **MPOB_009 and the 590 nm fit gate.** *Accepted 2026-10-07:* keep fit-failed wells in AUC-based analyses and exclude them only from fitted-parameter analyses (μmax, lag, A). That is how `scripts/fit_kinetic_curves.py` already separates `fit_ok` from `fit_quality_ok`. The reasons:
   - The AUC integrates the measured curve and does not depend on the Gompertz fit.
   - MPOB_009's four wells agree (AUC above baseline 1.12–1.78, fit RMSE at most 0.005). Their R² is low because there is little growth to fit, not because the measurement is poor.
   - Excluding such wells would bias every AUC analysis against low-growth conditions.
   - Within-cell outliers should instead go to trace inspection. MPOB_001's two fit-failed wells, for example, have half the AUC of its other two.
   - Results that hinge on one such condition should be reported with the fit-gate-excluded sensitivity, as done here.
   - This choice changes no frozen result.
   - One consumer does not follow it yet: Figure 6's builder (`scripts/figures/build_figure6.py`) also gates its AUC column. On the pinned 590 nm per-well table that changes no number, because no top-5 or `ctrl_media` well fails the gate. Aligning it waits for the post-freeze release (#1267).
4. **Composite-variable follow-up:** approved and run as a separate, pre-specified analysis (#1227, merged in #1239). Its pre-specified rule, that the composites "account for the non-additivity", was met in E1 only. Post hoc checks show the rule is not specific on this design at the noise levels and effect sizes simulated, so the follow-up adds a description, not a finding. See [the follow-up report](ANOVA_COMPOSITE_FOLLOWUP_20261007.md).
5. **Round-1 interactions in the gap register.** *Accepted 2026-10-07, tracked in #1256:* record the limitation as a gap ("round-1 factor interactions are estimable but too imprecise to characterize with the existing data") once the manuscript freeze ends.
   - **Where it lives now:** in the gitignored archival report, in this report and in #1256.
   - **What a gap record adds:** it would make the limitation discoverable and stop a repeat attempt.
   - **Why not now:** adding a gap changes the generated gap counts, which manuscript text may cite.
6. **Design lineage (#1216):** #1240 corrected the tracked text that the freeze allowed it to change. The records it left in place, including builder text pinned by `SEMANTIC_GOLDEN`, are listed in [the design-lineage errata](../DESIGN_LINEAGE_ERRATA.md), whose entry numbers are unrelated to this report's endpoint labels. The remaining work is tracked in #1238.

## Reproduce

Run from a clean checkout of the analysis branch. `--data-root` is a checkout holding the plan's inputs; each stage refuses to run on any hash mismatch. Re-running into an existing output directory needs a fresh `--out`.

```bash
uv run python scripts/run_exploratory_anova.py stage-a    --data-root <checkout>
uv run python scripts/run_exploratory_anova.py canary     --data-root <checkout>
uv run python scripts/run_exploratory_anova.py stage-b    --data-root <checkout> --endpoint E1
uv run python scripts/run_exploratory_anova.py stage-b    --data-root <checkout> --endpoint E2
uv run python scripts/run_exploratory_anova.py stage-b    --data-root <checkout> --endpoint E4
uv run python scripts/run_exploratory_anova.py summarize  --data-root <checkout>
uv run python scripts/run_exploratory_anova.py review     --data-root <checkout>
uv run pytest tests/test_exploratory_anova.py tests/scripts/test_run_exploratory_anova.py
```

**Outputs** are in `outputs/exploratory/anova_factor_decomposition_20261007/` of the maintainer checkout. That location is gitignored. The files were copied from the analysis worktree, and the copy was verified file by file against the committed sha256 manifest, `provenance/exploratory/anova_factor_decomposition_20261007_outputs.sha256`.

| Path | Contents |
|---|---|
| `plan/` | the plan copy |
| `inputs_manifest.json` | the input manifest |
| `deviations.jsonl` | the deviation log |
| `design_only/` | stage A |
| `canary/` | the canary, which recovered every planted term within 3 SE and labelled the planted pair "evidence" |
| `results/E1`, `results/E2`, `results/E4` | per endpoint: coefficients, tests, fractions, CV, sensitivity fits, leave-one-out refits, influence, classifications, `decision.json`, `run_metadata.json` and `plots/` |
| `summary/` | the cross-endpoint BH table |
| `review/post_hoc_supplements/` | the post hoc checks |

The deviation log holds the amendments, the clarification and the run incidents:

| Entry | Content |
|---|---|
| A1–A3 | amendments |
| R0 | a first stage-A attempt stopped on the factor cross-check |
| R1 | the first E2 attempt stopped in plotting |
| R1-time | when R1 ran versus when it was logged |
| P1–P3 | post hoc reporting and disclosure entries |
| P4–P7 | the post-run code changes and their re-run check; the A2 counterfactual's outcome; the pre-existing amendment machinery; the trigger-3 check across coding origins |

**Timeline (UTC, 2026-10-07):**

| Time | Event |
|---|---|
| 21:57:00 | plan committed, then pushed |
| 22:18:53 | first stage-A attempt stopped, design-only (R0) |
| 22:20:06 | stage A |
| 22:24:05 | amendments committed |
| 22:24:15 | canary |
| 22:24:49 | E1 |
| 22:26:30 | first E2 attempt stopped in plotting (R1) |
| 22:28:52 | E2 |
| 22:29:21 | E4 |

**Code revisions and checks.**

| Stage | Code revision |
|---|---|
| stage A | `2f37de7` (first attempt at `6f8e4f2`) |
| canary and E1 | `9a4e71e` |
| E2, E4 and the summary | `aac3da1` |
| review | `2af52b0` |
| after all runs (no stage re-run) | `2996a8d` and `47c3c84` (REML check), `47c3c84` (review-stage provenance) |

- Between `9a4e71e` and `aac3da1` only plotting code changed. The first E2 attempt's 27 tables and JSON files are byte-identical to the completed run's; they are kept under `results/_incomplete/`.
- The canary exercised only E1's code path. E2's own path later stopped in plotting (R1).
- The REML check changed after every stage had run. An in-memory re-run of stage B at `47c3c84` reproduces every compared table within 5×10⁻¹⁰ relative (the output precision), with identical labels (deviation P4).
- The machinery behind amendments A1 and A2 was already in the code at `6f8e4f2`, before stage A ran: the bootstrap-scheme and trigger settings, and the stage-A trigger simulation. The amendments were anticipated as options and decided only from stage-A output, before any response was fitted (deviation P6).

**Seeds and environment.**
- Seeds: 20261007 for every bootstrap, and 20261007 + r for CV repeat r.
- Each stage's `run_metadata.json` records the environment and the `uv.lock` sha256.
