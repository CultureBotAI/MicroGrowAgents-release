# Composite-variable follow-up to the exploratory ANOVA (2026-10-07)

**Status:** pre-specified, post hoc follow-up; hypothesis-generating.
- **Plan:** `provenance/exploratory/anova_composite_followup_v1.yaml` (prose companion: [`EXPLORATORY_ANOVA_COMPOSITE_PLAN.md`](../EXPLORATORY_ANOVA_COMPOSITE_PLAN.md)). It was committed and pushed before any composite model was fitted to a real response.
- **Tracking:** #1227.
- **Parent:** [`ANOVA_FACTOR_DECOMPOSITION_20261007.md`](ANOVA_FACTOR_DECOMPOSITION_20261007.md).
- **Scope:** nothing here changes a frozen input, output, pin, reported result or manuscript claim.

## Bottom line

**No single composite meets the pre-specified rule for the E1 non-additivity.**
- **Osmolarity curvature (C1)** is Holm-significant in E1 (post hoc) and labelled partial.
  - It reproduces 33% of the 15-df interaction sum of squares (Holm p = 0.001).
  - Significant non-additivity remains after it: F(14, 42) = 3.49, p = 0.0008.
  - That is a post hoc result supported only in E1; it was not significant in E4 or E2.
  - It does not stand out among osmolarity-shaped forms (post hoc). Of the 60 squares of a weighted sum over four of the six factors (weights 3, 3, 3 and 1), C1 ranks 11th: 10 others reproduce more of the interaction sum of squares, two of them by less than 0.001.
- **Carbon to nitrogen (C2) and nitrogen to phosphate (C3)** are not supported on their own (Holm p 0.22 and 0.099).

**The three composites together (C123, 5 df) meet the pre-specified "accounts for the non-additivity" rule in E1.**
- **In sample:** they reproduce 75% of the interaction sum of squares (Holm p = 8×10⁻⁶).
- **Robustness:** the result survives excluding MPOB_009 (73%) and excluding the fit-gate wells. These overlap: all four MPOB_009 wells fail the fit gate.
- **Out of sample:** they are not detectably worse than the full 15-df interaction model (Q² 0.73 against 0.67) and are better than the additive model.

**On this design the label can credit C123 with a single interaction among the four constraint factors when the composites largely reproduce that interaction. How often depends on the noise level and effect size simulated** (post hoc specificity checks, below):
- **Inside the interaction span.** 90% of the C123 gain over MQ lies inside the span of M3, that is, of the 15 products after MQ. Adding C123 to M3 does not detectably reduce the residual: F(4, 38) = 0.55, p = 0.70.
- **Coverage.** Without noise, C123 reproduces at least half of only 3 of the 15 single products, all among the constraint factors: succinate × methanol 0.69, phosphate × NH4 0.66 and NH4 × methanol 0.59. The median over the 15 is 0.08, and the average over all interaction directions is 0.20.
- **Operating characteristics.** These use the real E1 design at full plan settings, with 100 simulations per truth and two noise calibrations, and a product coefficient of 0.4 on z-scores.
  - **Recorded noise** (the M3 residual, cell SD 0.33): C123 is labelled "accounts" in 57% of runs for a single succinate × methanol product and 72% for a single phosphate × NH4 product.
  - **Lower noise** (MPOB_009 left out of the calibration, cell SD 0.20): the rates are 83% and 23%.
  - **Co × PQQ product** (coverage 0.12): C123 is never labelled "accounts", although the parent's interaction test detects the product in every run.
- **MPOB_009 dominates the recorded noise.** Removing it lowers the M3 residual sum of squares from 5.42 to 2.45 (55% of it); its standardized residual is −4.8.

**That label should therefore be read as a parsimonious description, not as evidence of a mechanism or of shared composites.** Five reasons:
1. **Chosen after the results.** The composites were selected after the parent results were known (the plan records this).
2. **The label is not specific for the interactions the composites cover.** Under the known single-product truths that C123 reproduces well (succinate × methanol, phosphate × NH4), it is given to C123, which was not planted (see above).
   - It can also call an additive surface non-additivity. A surface almost identical to C3's own linear term (r = 0.9994) is labelled "accounts" for C3 in 84% and 100% of runs (recorded and lower noise).
   - For the same surface, the parent's interaction test reaches p < 0.05 in 1% and 0% of runs.
3. **Random composites often reach the 50% share criterion (one of the rule's four).** This is a post hoc baseline: random composite sets of the same structural form, on the same design and response. The rule's other three criteria are not applied to them.
   - 21% of 2,000 sets drawn from all six factors reach the 50% share, and 38% of 1,993 sets drawn from the four constraint factors do.
   - Their median shares, 0.35 and 0.45, sit not far below the 0.5 threshold.
   - The real C123 share of 0.75 is only modestly distinctive: it sits at the 93.6th percentile of the all-factor sets and the 89.8th of the constraint-factor sets. The composites were chosen post hoc.
4. **Individual coefficients are imprecise.** The linear log-ratio terms are 92–96% explained by the factors' own linear and quadratic terms (VIF 25–82 in round 2, 16–102 in round 1).
5. **No replication.** No composite meets the rule in E4 (the 6 h OD600, sibling culture) or in E2 (round 1).
   - In E4 the parent's interaction test was significant (F(15, 42) = 2.05, p = 0.035), yet C123 reproduced only 33% of that interaction sum of squares.
   - That is a share 52% of the constraint-factor random sets reach (post hoc baseline). So E4 counts against carrying the E1 description over.
   - E2 (parent interaction p = 0.98) is very imprecise.

Absence of a composite effect is never claimed: "not supported" means only that the pre-specified test did not reach significance.

## What was run

The parent's machinery is reused, with the same inputs and hashes:
- cell means, plate as a fixed effect, the same coding and z-scores;
- the same grouped cross-validation (10 folds × 50 repeats, plate-stratified), with the same folds and seeds.

| Composite | Definition | Terms added to MQ |
|---|---|---|
| C1 | osmolarity S = 3·P + 3·NH4 + 3·Succ + MeOH | S² (nested in M3) |
| C2 | carbon to nitrogen (MeOH + Succ) / NH4, a molecule ratio | log10 and its square (not nested) |
| C3 | nitrogen to phosphate NH4 / P | log10 and its square (not nested) |
| C123 | all three | 5 terms |

**C2 counts molecules, not carbon atoms.** It is not the elemental C:N ratio, which would be (MeOH + 4·Succ) / NH4.
- A constant factor in the ratio only shifts its logarithm, which the z-scoring removes. The two forms therefore differ only through the 1 : 4 weighting of methanol and succinate.
- As a post hoc sensitivity, the union test for C123 with elemental C:N gives F(4, 38) = 0.88, p = 0.49 in E1; 0.68, p = 0.61 in E4; and 3.69, p = 0.012 in E2. With the molecule ratio the same tests give 0.55, 1.36 and 2.67 (p = 0.70, 0.27 and 0.047). The E2 p-values are unadjusted, and round 1 is very imprecise (see the specificity section).
- The pre-specified tests were not re-run with elemental C:N; only the union diagnostic was.

**Rule.** "Accounts for the non-additivity (exploratory)" needs all four of:
- Holm p < 0.05 against MQ;
- at least half of the interaction sum of squares reproduced;
- no out-of-sample advantage for M3, meaning the paired interval for d = SE(composite) − SE(M3) includes or lies below 0;
- the composite test surviving the exclusion of MPOB_009 (round 2 only; E2 is therefore judged on three criteria).

**Limits of the cross-validation criterion.**
- It passes whenever M3 overfits, because it compares against M3 rather than requiring a gain.
- The composite forms were chosen with all of E1 in view, so the folds do not hold them out.
- The condition bootstrap treats conditions as independent.

## Design-only findings (stage A, before any fit)

| Term | Explained by MQ, round 2 / round 1 | Explained by M3, round 2 / round 1 | VIF in own model, round 2 / round 1 |
|---|---|---|---|
| S² | 0.64 / 0.58 | 1.00 / 1.00 (inside the span of M3 by construction) | 2.8 / 2.4 |
| log C:N | 0.96 / 0.92 | 0.97 / 0.95 | 36.9 / 53.7 |
| (log C:N)² | 0.44 / 0.51 | 0.71 / 0.71 | 2.6 / 9.0 |
| log N:P | 0.96 / 0.94 | 0.97 / 0.96 | 25.3 / 15.7 |
| (log N:P)² | 0.45 / 0.53 | 0.71 / 0.77 | 1.9 / 2.1 |

In C123 the VIFs of the linear log ratios rise to 82 and 58 (round 2) and 102 and 49 (round 1). Over all models, the linear log-ratio VIFs range over 25–82 in round 2 and 16–102 in round 1. The plan treats a VIF above 10 as a limit on interpreting that coefficient, not as a reason to change the model.

**Caveat on this table.** The "explained by M3" column is the R² on all of M3, including MQ. One reading of the plan's design check is a different quantity: of each term's variance left after MQ, the share the 15 interaction columns explain. It is reported in the post hoc specificity section below.
- S² lies inside the span of M3 by construction, so that partial share is 1 for it.
- That does not place S² in the span of the 15 product columns alone.

**Canary.** It ran on every endpoint path with a planted carbon-to-nitrogen effect.
- C2 and C123 were labelled "accounts" on all three paths.
- On the round-1 design, C1 and C3 were labelled "partial" only through their correlation with the planted C2 (log C:N against log N:P is about −0.66 there).
- So a "partial" label for a composite correlated with another is not independent evidence.

## Results

### E1: round 2a, 590 nm AUC above own baseline (discovery)

| Model | F vs MQ (df) | Holm p | HC2 Holm p | Interaction SS reproduced | Out-of-fold Q² | Label |
|---|---|---|---|---|---|---|
| MQ | — | — | — | — | 0.56 | — |
| MQ + C1 | 14.5 (1, 56) | 0.001 | 0.004 | 0.33 | 0.64 | partial |
| MQ + C2 | 1.56 (2, 55) | 0.22 | 0.24 | 0.08 | 0.55 | not supported |
| MQ + C3 | 3.17 (2, 55) | 0.099 | 0.24 | 0.16 | 0.56 | not supported |
| MQ + C123 | 9.41 (5, 52) | 8×10⁻⁶ | 1.5×10⁻⁶ | 0.75 | 0.73 | accounts (exploratory) |
| M3 (15 interactions) | — | — | — | 1 by definition | 0.67 | — |

- **After osmolarity.** The non-additivity left after C1 (M3 against MQ + C1) is F(14, 42) = 3.49, p = 0.0008.
- **Out of sample:**
  - C123 against M3: paired d = −0.050 (OD·h)², interval −0.111 to 0.007.
  - C123 against MQ: d = −0.147, interval −0.265 to −0.050.
  - C1 against MQ: d = −0.066, interval −0.154 to 0.009.
- **Information criteria** (reported only): AIC favours M3 (−125.8 against −119.6). BIC favours C123 (−69.3 against −52.5).
- **Sensitivity.**
  - With MPOB_009 excluded, C1 gives p = 0.0002 (33%→29%), C3 p = 0.006 (23%) and C123 p = 6×10⁻⁸ (73%). C2 has p = 0.58.
  - The fit-gate-excluded fit gives the same picture. **These are not two independent checks:** all four MPOB_009 wells fail the fit gate, so both fits drop MPOB_009. The fit-gate fit also drops two wells each of MPOB_001 and MPOB_024.
- **Coefficients.**
  - The osmolarity square is positive: +0.22 per SD² (MQ + C1), CI 0.11–0.34. A positive square means the fitted response is convex in osmolarity. The data do not show where along the range it bends.
  - The log-ratio coefficients in C123 are large and nearly collinear with the factors (log C:N +1.86, log N:P +1.23). They are imprecise and are not interpreted.

### E4: round 2, 6 h OD600 (partial check, sibling culture)

- **Parent:** the interaction test was significant in E4: F(15, 42) = 2.05, p = 0.035 (bootstrap p = 0.026).
- **Composites:** none supported (Holm p 0.29–0.70). Even the unadjusted p-values exceed 0.05: C1 0.073, C2 0.096.
  - C123 reproduces 33% of the E4 interaction sum of squares (Holm p = 0.32).
  - In the post hoc baselines, 52% of constraint-factor random sets and 27% of all-factor sets reach that share.
  - So E4 counts against carrying the E1 composite description over to the 6 h endpoint.
- **Out of sample:** none improves on MQ. Q² is 0.83 for MQ against 0.79 for C123 and 0.78 for M3.
- **After osmolarity:** the non-additivity left after C1 is F(14, 42) = 1.90, p = 0.055.
- **Sensitivity:** with MPOB_009 excluded, nothing is significant.

### E2: round 1 (partial check, very imprecise)

- **Composites:** none supported (Holm p = 1).
- **Out of sample:** C123 predicts worse than MQ (Q² −0.12 against 0.09).
- **After osmolarity:** the non-additivity left after C1 is F(14, 42) = 0.38, p = 0.97. The parent's round-1 interaction test did not reach significance (p = 0.98); round 1 is very imprecise, so this does not show that round 1 is additive.
- **Decision rule:** the plan requires all four criteria, but round 1 runs no MPOB_009 sensitivity, so E2 is judged on three. Round 1's MPOB_009 is a different medium from round 2's, because condition IDs are reused across rounds.

## Post hoc baseline: random composites of the same form

This was computed after unblinding (`review` stage) and does not change any label. Each random set is shaped like C123:
- the square of a weighted sum (weights 3, 3, 3, 1) over four random factors;
- a log ratio of a random two-factor sum to a third factor, and its square;
- a log ratio of two random factors, and its square.

Each set is fitted on top of MQ, and its interaction-sum-of-squares share is computed (2,000 sets, seed 20261007).

| Endpoint | Real C123 share | Random median (5–95%) | Random sets at or above the real share | Random sets reaching the 0.5 share |
|---|---|---|---|---|
| E1 | 0.75 | 0.35 (0.09–0.84) | 6.5% | 21% |
| E4 | 0.33 | 0.24 (0.08–0.50) | 27% | 5% |
| E2 | 0.39 | 1.21 (0.31–2.30) | 93% | 88% |

In E2 the denominator, the interaction sum of squares, is small relative to the noise, so shares above 1 are common and the measure is uninformative.

The real share sits at the 93.6th percentile of these sets in E1. The baseline evaluates only the 50% share criterion; the rule's Holm, out-of-sample and MPOB_009 criteria are never applied to random sets. The `specificity-2` stage reran these draws in memory and reproduced the recorded shares; none of them rebuilds C123.

**Restricted to the four constraint factors.** The random sets above draw from all six factors, so many include Co or PQQ sums. The specificity stages repeat the baseline with phosphate, NH4, succinate and methanol only (2,000 draws, same seed).
- Seven of those draws (ids 1225, 1350, 1522, 1606, 1724, 1744 and 1805) rebuild C123 itself, up to sign, which is the expected 1 in 288. They are excluded, leaving 1,993 sets.
- Each remaining share is compared with the real share computed in memory from the same cells. A share counts as at or above it when share ≥ real, with no tolerance; no remaining share lies within 10⁻⁹ of it.
- The first specificity stage kept those copies and compared against the real share as written to 10 significant digits. That counted all seven as ties in E1 (10.5%), and none in E4 or E2.

| Endpoint | Real C123 share | Random median (5–95%) | Random sets at or above the real share | Random sets reaching the 0.5 share |
|---|---|---|---|---|
| E1 | 0.75 | 0.45 (0.17–0.91) | 10.2% | 38.2% |
| E4 | 0.33 | 0.33 (0.14–0.60) | 51.9% | 11.5% |
| E2 | 0.39 | 1.29 (0.37–2.11) | 94.2% | 85.5% |

**Osmolarity-shaped forms.** The `specificity-2` stage fits all 60 squares of a weighted sum over four of the six factors (weights 3, 3, 3 and 1, each factor of the four weighted 1 in turn), each alone on MQ. C1 is one of them.
- In E1, C1 ranks 11th: 10 of the other 59 forms reproduce more of the interaction sum of squares, two of them by less than 0.001.
- C1 ranks 12th in E4 and 28th in E2.

## Post hoc specificity check

These were computed after unblinding by two post hoc stages that are not in the plan; neither changes a label. `specificity` addressed issue #1241. `specificity-2` addressed issues #1248–#1250, wrote to a new directory and records itself as a post hoc deviation in its `run_metadata.json`. They ask whether the label tells shared composites apart from factor-specific interactions on these designs.

**Where the gain lies.** For each composite, the gain over MQ is split into the part inside the span of M3 and the part outside. The union test adds the composite's terms to M3 (S² adds no df because it lies inside M3).

| Endpoint | C123 gain inside the interaction span | M3 + C123 against M3 |
|---|---|---|
| E1 | 90% | F(4, 38) = 0.55, p = 0.70 |
| E4 | 90% | F(4, 38) = 1.36, p = 0.27 |
| E2 | 34% | F(4, 38) = 2.67, p = 0.047 |

In E1, adding C2, C3 or C123 to M3 does not detectably reduce the residual (p = 0.58, 0.97 and 0.70).
- C2's gain lies 81% inside the span, but 53% of C3's gain lies outside it.
- With elemental C:N for C2, the C123 union test is F(4, 38) = 0.88, p = 0.49 in E1 (96% of the gain inside the span); 0.68, p = 0.61 in E4 (92%); and 3.69, p = 0.012 in E2 (43%).
- The E2 union p-value is unadjusted, and round 1 is very imprecise.

**Design-only share inside the interaction columns.** One reading of the plan's design check: of each term's variance not explained by MQ, the share that the 15 interaction columns explain. S² is 1 because it lies inside the span of M3 by construction.

| Term | Round 2 | Round 1 |
|---|---|---|
| S² | 1.00 | 1.00 |
| log C:N | 0.27 | 0.42 |
| (log C:N)² | 0.48 | 0.41 |
| log N:P | 0.18 | 0.31 |
| (log N:P)² | 0.47 | 0.50 |

**Noise-free coverage of single products.** Each of the 15 products z_a·z_b lies in the span of M3. C123's captured share of a product is the fraction of its sum of squares beyond MQ that C123 removes.

| Rank 1–8 | C123 share | Rank 9–15 | C123 share |
|---|---|---|---|
| succinate × methanol | 0.69 | Co × succinate | 0.07 |
| phosphate × NH4 | 0.66 | Co × methanol | 0.06 |
| NH4 × methanol | 0.59 | succinate × PQQ | 0.05 |
| NH4 × succinate | 0.20 | phosphate × succinate | 0.04 |
| phosphate × PQQ | 0.20 | phosphate × Co | 0.04 |
| Co × PQQ | 0.12 | phosphate × methanol | 0.03 |
| NH4 × PQQ | 0.11 | NH4 × Co | 0.01 |
| methanol × PQQ | 0.08 | | |

The median is 0.08. Averaged over all directions of the 15-dimensional interaction space after MQ, C123 captures 0.20. The two products simulated in the first stage are the two best covered.

**Operating characteristics of the decision rule.** The full `analyse` path runs on the real E1 design with the plan's settings: 9,999 bootstrap draws, 50 CV repeats and the MPOB_009 sensitivity. There are 100 simulations per truth.
- **Two noise calibrations.** Each simulated cell gets noise so that its mean's residual SD matches an M3 fit to E1. Well noise is the pooled within-cell SD (0.28).
  - **As recorded:** the first stage's calibration, residual mean square 0.129, cell SD 0.33.
  - **MPOB_009 excluded:** that condition left out of both estimates, residual mean square 0.060, cell SD 0.20.
  - MPOB_009 alone accounts for 55% of the M3 residual sum of squares (5.42 falls to 2.45 without it), with a standardized residual of −4.8.
  - Only the noise differs between the two calibrations. The truths and the design are the same, and both use the same seeds.
- **Seeds.** The first stage's five truths share one random stream (seed 20261007) in their original order. The added Co × PQQ truth has its own stream (seed [20261007, 1]), so it cannot shift the others' draws.
- **Reproduction.** At the recorded calibration, `specificity-2` reproduces the first stage's 2,000 recorded runs row for row at output precision. The only difference is that the truth "null" is renamed "zero_surface", because "null" reads back as missing.
- **Truths.** For each, the C123 coverage without noise:
  - **E1's fitted M3 surface: a reproducibility check, not a specificity check.** It contains the composites' projection whatever the mechanism; C123 captures 0.72 of it.
  - **An additive surface, 0.6 × (z log NH4 − z log P).** It is almost identical to C3's own linear term (r = 0.9994).
    - Without noise, C3 removes all but 0.05% of its sum of squares beyond MQ, while the 15 interaction columns remove 18%.
    - So its captured share is far above 1.
  - **Single products, coefficient 0.4 on z-scores:** succinate × methanol (C123 coverage 0.69), phosphate × NH4 (0.66) and, added in `specificity-2`, Co × PQQ (0.12).
  - **The zero surface.**

Rate of the "accounts" label. The last column is how often the parent's interaction test, M3 against MQ, reaches p < 0.05.

| Truth | Noise | C1 | C2 | C3 | C123 | Parent interaction test |
|---|---|---|---|---|---|---|
| Fitted M3 (reproducibility check) | as recorded | 0% | 0% | 0% | 88% | 100% |
| | MPOB_009 excluded | 0% | 0% | 0% | 60% | 100% |
| Additive, C3's linear term | as recorded | 0% | 23% | 84% | 71% | 1% |
| | MPOB_009 excluded | 0% | 45% | 100% | 100% | 0% |
| Succinate × methanol | as recorded | 0% | 1% | 0% | 57% | 79% |
| | MPOB_009 excluded | 0% | 0% | 0% | 83% | 98% |
| Phosphate × NH4 | as recorded | 0% | 0% | 3% | 72% | 100% |
| | MPOB_009 excluded | 0% | 0% | 0% | 23% | 100% |
| Co × PQQ | as recorded | 0% | 0% | 0% | 0% | 100% |
| | MPOB_009 excluded | 0% | 0% | 0% | 0% | 100% |
| Zero surface | as recorded | 0% | 0% | 0% | 1% | 6% |
| | MPOB_009 excluded | 0% | 0% | 0% | 1% | 3% |

Monte Carlo standard errors are up to 5 percentage points. Four points follow:
- **In these three products, the label is given only where coverage is high, and how often depends on the noise.** It is given to C123 for the two products C123 reproduces well without noise (0.69 and 0.66), though at the lower noise only in 23% of the phosphate × NH4 runs. It is never given for the Co × PQQ product it barely reproduces (0.12): there, C123 is Holm-significant in 1% of runs, although the parent's interaction test detects the product in every run.
- **Noise level and effect size matter.** At the lower noise the phosphate × NH4 rate falls from 72% to 23%, while the succinate × methanol rate rises from 57% to 83%.
  - In 73 of the 100 phosphate × NH4 runs at the lower noise, C123 is Holm-significant and reaches the 50% share, but the out-of-sample or MPOB_009 criterion fails. The runs table does not record which.
  - Whether the label discriminates is therefore not a fixed property of the design. These rates hold only for the noise levels and the 0.4 effect size simulated.
- **C3 alone captures 0.32 of the phosphate × NH4 product without noise.** It is labelled "accounts" in 3% and 0% of those runs.
- **The additive row labels an additive composite as non-additivity.** It does not show unplanted composites being credited, except for C2 (23% and 45%). The captured share is a ratio to the interaction sum of squares, which is small for this surface, so C3 passes the 50% criterion easily.

**Fit gate and MPOB_009.** The fit gate fails 8 E1 wells: all four MPOB_009 wells and two each of MPOB_001 and MPOB_024. The two robustness fits therefore share their main exclusion.

## Interpretation

- **What E1 supports.** A small set of smooth composite terms describes most of its non-additivity: osmolarity curvature, plus carbon-to-nitrogen and nitrogen-to-phosphate ratios. These 5 terms are not detectably worse out of sample than 15 product terms.
- **What it does not support:**
  - **Not specific for the interactions they cover.** Most of the composites' gain lies inside the span of M3.
    - At the noise levels and the effect size simulated, the label is also given when the truth is a single product among the constraint factors that C123 reproduces well, or an additive surface almost identical to C3's linear term.
    - It is not given for a Co × PQQ product, which the composites barely reproduce.
  - **Only modestly distinctive.** The real share sits at the 93.6th percentile of all-factor random sets and the 89.8th of constraint-factor sets. The composites were chosen after the parent results.
  - **Not separable.** The ratio terms cannot be separated from the factors themselves.
  - **Not replicated.** In E4 the parent's interaction test was significant (p = 0.035), but C123 reproduced only 33% of it. Round 1 is very imprecise.
- **What testing it would take:** a design built for the question. For example, vary C:N and N:P at fixed osmolarity, and osmolarity at fixed ratios, with biological replicates.

**For the authors:**
- This follow-up does not add a usable finding beyond the parent's defensible part.
- At most, it records a weak hypothesis: shared medium composites may contribute to the round-2 non-additivity. This design cannot distinguish them from ingredient-specific interactions.

## Reproduce

Run from a clean checkout of the branch, with `--data-root` pointing at a checkout that holds the parent plan's inputs:

```bash
uv run python scripts/run_exploratory_composite.py stage-a    --data-root <checkout>
uv run python scripts/run_exploratory_composite.py canary     --data-root <checkout>
uv run python scripts/run_exploratory_composite.py stage-b    --data-root <checkout> --endpoint E1
uv run python scripts/run_exploratory_composite.py stage-b    --data-root <checkout> --endpoint E2
uv run python scripts/run_exploratory_composite.py stage-b    --data-root <checkout> --endpoint E4
uv run python scripts/run_exploratory_composite.py summarize  --data-root <checkout>
uv run python scripts/run_exploratory_composite.py review     --data-root <checkout>
uv run python scripts/run_exploratory_composite.py specificity --data-root <checkout>
uv run python scripts/run_exploratory_composite.py specificity-2 --data-root <checkout>
uv run pytest tests/test_exploratory_composite.py tests/scripts/test_run_exploratory_composite.py
```

**Outputs** are in the maintainer checkout's `outputs/exploratory/anova_composite_followup_20261007/`. That location is gitignored. The files were copied from the analysis worktree and verified against the committed sha256 manifest, `provenance/exploratory/anova_composite_followup_20261007_outputs.sha256`. That is 121 files: 93 from the original runs, 12 from the first specificity stage and 16 from the second. The later entries are appended to the manifest, and earlier entries are unchanged. The directory holds:

| Path | Contents |
|---|---|
| `plan/` | the plan copy |
| `inputs_manifest.json` | the input manifest |
| `design_only/` | stage A |
| `canary/E1`, `canary/E2`, `canary/E4` | the canary on each endpoint path |
| `results/E1`, `results/E2`, `results/E4` | composite tests, labels, robust Wald tests, coefficients, information criteria, cross-validation, sensitivity fits, the residual test after C1, `run_metadata.json` and a plot |
| `summary/` | the labels by endpoint |
| `review/post_hoc_supplements/` | the random baseline |
| `review/post_hoc_specificity/` | the union diagnostic, the design-only share inside the interaction columns, the constraint-factor baseline and the operating characteristics (added after review; 12 files including its `run_metadata.json`) |
| `review/post_hoc_specificity_2/` | the operating characteristics at two noise calibrations with a Co × PQQ truth, the noise-free single-product and per-truth shares, the osmolarity-shaped forms, the constraint-factor baseline flagged for copies of C123 and the elemental C:N union diagnostic (second post hoc stage; 16 files including its `run_metadata.json`) |

**Provenance.**
- **Plan pin:** sha256 `229ef777…fe413`, committed in `2f93f9a` before any fit.
- **Code revisions:** stages A and B and the canary ran at `942ddd6`; the review at `0e2ee2a`; the specificity stage at `5206bb3` (started 2026-10-08 03:06 UTC); the second specificity stage at `d1dfde4` (2026-10-08 04:22–04:32 UTC). Before that real run, the second stage was smoke-tested once with tiny settings (2 simulations, B = 99, 2 CV repeats) into a temporary output root, which was not retained.
- **After the second stage:** `osmolarity_forms` gained a rank guard that gives NaN to a form adding no rank to MQ (#1252). Recomputing the three recorded osmolarity tables with it reproduces them to output precision; no form is rank-deficient.
- **Timing:** stages A and B, the canary and the summary started on 2026-10-08 between 00:23 and 00:24 UTC; the review started at 00:26 UTC (still 2026-10-07 in Pacific time).
- **Recorded summary:** the recorded `summary/labels_by_endpoint.tsv` predates the fixes for #1243 and #1250. It shows `False` for every C123 agreement, which is correct: the C123 labels differ between E1 and E4 or E2, and a label difference is a disagreement whatever the sign. The current code writes "no" there, and "not_applicable" only when the labels match and a sign is undefined.
- **Recorded review:** the recorded `review/post_hoc_supplements/run_metadata.json` predates table hashing and has no `stage_b_tables_sha256` key. Both specificity stages record the sha256 of every table they read. `specificity-2` also records the earlier outputs it reads and `tree_clean`.
- **After the runs:** the branch took main by a merge commit, `34eade0`, which brought in the parent's final fixes and left the follow-up's own commits unchanged. An in-memory re-run at that commit reproduces every compared E1, E2 and E4 table within 5×10⁻¹⁰ relative (the output precision), with identical labels.
- **Seeds:** 20261007 for the bootstraps and the baseline, and 20261007 + r for CV repeat r.
