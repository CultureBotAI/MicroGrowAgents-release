# Composite-variable follow-up to the exploratory ANOVA: plan

**Date:** 2026-10-07 · **Status:** pre-specified, post hoc follow-up, hypothesis-generating ·
**Plan of record:** `provenance/exploratory/anova_composite_followup_v1.yaml` · **Tracking:** #1227

This plan was committed before any composite model was fitted to a real response. The parent
analysis is the exploratory ANOVA (plan `provenance/exploratory/anova_factor_decomposition_v1.yaml`,
report [`ANOVA_FACTOR_DECOMPOSITION_20261007.md`](exploratory/ANOVA_FACTOR_DECOMPOSITION_20261007.md)).
The repository owner approved the follow-up on 2026-10-07. It changes no frozen input,
output, pin, reported result or manuscript claim.

## Question

In the parent analysis, the 590 nm AUC above baseline in round 2a (E1) was not additive in the
six ingredients. Is that non-additivity the footprint of a few shared composite quantities of
the medium, rather than of factor-specific two-factor interactions?

## Composites

| Composite | Definition | Added to the additive-plus-quadratic model |
|---|---|---|
| C1, osmolarity | S = 3·Phosphate + 3·NH4 + 3·Succinate + Methanol (the design constraint) | S² (1 df; nested in the full interaction model) |
| C2, carbon to nitrogen | (Methanol + Succinate) / NH4 (the design constraint's ratio) | log10 and its square (2 df; not nested) |
| C3, nitrogen to phosphate | NH4 / Phosphate | log10 and its square (2 df; not nested) |

Each composite's base quantity is z-scored over the 69 designed conditions.

## What the author had seen

The composites were chosen after the parent results were known:
- the single-osmolarity check, where signs agree and magnitudes do not;
- that the lowest-growth condition, MPOB_009, sits at the design's lower C:N bound.

E1 results are therefore hypothesis-generating only. The 6 h OD600 (E4, a sibling culture)
and round 1 (E2, very imprecise) are the partial checks.

## Analysis

- **Unit, coding and fallbacks:** cell means with plate as a fixed effect, the parent's coding,
  inputs, hashes, seeds and cross-validation.
- **Design-only checks before any fit:** rank, VIF of the composite terms, and how far each
  composite reaches beyond the interaction span.
- **Tests:**
  - each composite model against the additive-plus-quadratic model, with Holm over the four
    composite models;
  - for C1, the 14-df non-additivity left after the composite;
  - the share of the 15-df interaction sum of squares each composite reproduces;
  - AIC and BIC, reported only.
- **Out of sample:** the parent's grouped cross-validation, comparing each composite model with
  the full interaction model and with the additive one.
- **Sensitivity:** MPOB_009 excluded, fit-gate wells excluded, HC2 standard errors.
- **"Accounts for the non-additivity (exploratory)"** needs all four of:
  - a Holm-significant composite test;
  - at least half of the interaction sum of squares reproduced;
  - no out-of-sample advantage for the full interaction model;
  - the composite test surviving the exclusion of MPOB_009.

  "Not supported" is never read as "no effect".
- **Canary:** the full launcher runs once for each endpoint path on a planted composite before
  any real response is fitted.
