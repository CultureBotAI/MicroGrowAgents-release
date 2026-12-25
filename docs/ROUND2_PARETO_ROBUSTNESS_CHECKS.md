# Round-2 Pareto/Nd robustness checks — plate-blocking and corrected resampling (#732, #733, #737)

**Purpose.** A reviewer critiqued two round-2 statistical methods as candidates for a
Gaussian-process fix: the plate-confounded within-plate Nd contrast, and the MC-Pareto
stability resampling. Both critiques were investigated and addressed with classical
(non-GP) methods, computed **alongside** — never replacing — the existing published
analyses, per `STATUS.md`'s hard constraint. This one-pager is the analysis home; it
records what each new script found and what, if anything, a manuscript session should do
with it.

**One-line status (2026-09-09).** This doc's first version (#732/#733) compared against
`outputs/round2_mc_pareto/` and against `analyze_round2_nd_within_plate.py`'s hardcoded
`PUBLISHED_T2_WINNERS`, without checking that the former carries a `RETRACTED_PAIRING.md`
(flagged 2026-07-27, well before this check was written) and the latter is stale. **#737
caught this.** Both scripts are re-run below against the actual published same-well
analysis (`outputs/round2_mc_pareto_samewell/`, `claim:r2_mc_stability_samewell`). The
corrected conclusions differ in specifics from the first version but are still, on net,
favorable: no published number is contradicted, and the plate-blocked model surfaces a
real, reportable qualified counterpoint to the manuscript's Nd null result that the first
version had wrongly filed as "no impact".

---

## 1. Plate-blocked response surface (#732)

**What was checked.** `scripts/analyze_round2_nd_within_plate.py` (unchanged, still the
primary analysis) can only ask whether a condition beats `ctrl_media` on its *own* plate,
because every one of the 69 designed conditions sits on exactly one plate.
`scripts/analyze_round2_plate_blocked_response_surface.py` fits `abs660 ~ six factors +
C(Plate)` (OLS, all 292 wells at once) — the classical equivalent of the reviewer's
proposed GP additive kernel — so a condition's estimated effect borrows information from
every other condition's wells too, through the six shared factor coefficients.

**Result.** R² = 0.329; no residual plate effect once factors are in the model (joint
F-test p = 0.86), corroborating Figure 10(A)'s ANOVA that `ctrl_media`'s between-plate
spread is not a plate effect. Factor coefficients on abs660 (all new, not in any report the
manuscript currently cites): succinate +, ammonium (NH4SO4) +, methanol +, phosphate −
(all four p < 0.01); CoCl2 and PQQ not significant.

**The count that matters is 0/69 vs 6/69, not "63 agree" (#737).** Under the pre-designated
within-plate primary test, **0 of 69** conditions beat `ctrl_media` significantly (q <
0.10) — this is the manuscript's stated Nd null result (Figure 10). Under the plate-additive
model, **6 of 69** do, all six in the favorable (less-Nd-remaining) direction:

| Condition | Plate | model Δabs660 | model q | within-plate q |
|---|---|---|---|---|
| MPOB_024 | 2 | −0.00658 | 3.1e-08 | 0.316 |
| MPOB_063 | 4 | −0.00399 | 1.3e-04 | 0.574 |
| **MPOB_020** | 2 | −0.00357 | 7.3e-03 | 0.821 |
| MPOB_059 | 3 | −0.00315 | 1.9e-02 | 0.430 |
| MPOB_056 | 3 | −0.00273 | 1.6e-02 | 0.617 |
| MPOB_001 | 3 | −0.00236 | 1.0e-01 | 0.119 |

**Two of these six are published Table 1 conditions (#737): MPOB_020 and MPOB_024** — both
among the same-well analysis's 4 deterministic MC-Pareto winners (§2). The earlier version
of this doc checked against the wrong "published winners" list (`PUBLISHED_T2_WINNERS =
["MPOB_058", "MPOB_008", "MPOB_019"]`, a stale constant in
`analyze_round2_nd_within_plate.py` predating the same-well correction) and concluded "none
of the 6 are published winners" — wrong, for that reason.

**Manuscript impact: a qualified counterpoint to report, not a correction.** Figure 10's
"no condition removes significantly more Nd than its own-plate control" is true and stays
true under the pre-designated primary test. The plate-additive model offers a real,
model-predicted (not directly observed) counterpoint for MPOB_020 and MPOB_024
specifically — the model's own limits belong beside it if cited: R² = 0.33, the six
contrasts are estimated from the shared factor surface rather than each condition's own
plate alone, and the design still cannot separate a true condition-specific effect from a
condition-specific plate interaction (no condition sits on more than one plate). Whether
and how to report this is an authorial decision.

## 2. Corrected MC-Pareto resampling (#733)

**What was checked, and against what (#737 correction).** `scripts/mc_pareto_round2.py`'s
default `--od600` resolves to the Biolog Abs740 biomass file — paired with the arsenazo
plate's Nd read from a *different physical plate run*. That pairing (`act:r2_mc_pareto`,
`outputs/round2_mc_pareto/`) was retracted 2026-07-27
(`outputs/round2_mc_pareto/RETRACTED_PAIRING.md`): "it describes no culture that ever
existed." **The published analysis is `act:r2_mc_pareto_samewell`**
(`outputs/round2_mc_pareto_samewell/`), which pairs same-well OD600_net + Nd, both from the
arsenazo plate. The first version of this doc's #733 work ran against the retracted
directory and never noticed the flag file sitting beside its own report. Both scripts are
fixed:

- `scripts/mc_pareto_round2_corrected_resampling.py --mode se-corrected` now **defaults**
  to the published same-well `--od600` file (the retracted Biolog default is refused with a
  clear error unless explicitly overridden, matching a real same-well `--nd`).
- `--mode paired-bootstrap` now reads `OD600_net_t2` (not `OD600_biotic_t2`) from
  `master_wide_with_nd_predictions.csv` — the same channel the published analysis uses; the
  previous version silently used the un-corrected biotic read (MPOB_020's biomass mean was
  0.161 there vs the published 0.119 — same well, wrong column).

**Result — directly relevant to the manuscript's headline claim, on the correct axis.**

Published deterministic MC-Pareto winners (`outputs/round2_mc_pareto_samewell/`, Table 1):
MPOB_020 (sole stable, 0.871), MPOB_008 (borderline, 0.667), MPOB_019 (0.416), MPOB_024
(0.394); MPOB_058 (0.278, not a deterministic winner — the previously-published, now
superseded, sole "stable" condition under the retracted pairing).

| Condition | freq, original (SD) | freq, SE-corrected |
|---|---|---|
| MPOB_020 | 0.871 (stable) | 0.980 |
| **MPOB_008** | **0.667** | **0.827 (crosses 0.8)** |
| **MPOB_019** | **0.416** | **0.811 (crosses 0.8)** |
| MPOB_024 | 0.394 | 0.640 |
| MPOB_058 | 0.278 | 0.127 |

The SE correction moves two conditions across the 0.8 threshold — MPOB_008 and MPOB_019.
2/70 conditions overall change classification; the direction and qualitative finding (the
SD-scale analysis understates stability) survive the input-data correction unchanged, even
though the specific frequencies are different from the first (retracted-axis) version of
this doc.

**Paired bootstrap — this IS the published axis (#737), not a different one.** The earlier
version of this doc said the bootstrap "does not itself bear on the published claim"
because it assumed the published biomass was Abs740. That was true only of the retracted
analysis. Corrected (`OD600_net_t2`, matching the published axis exactly):

| Condition | freq, published (independent-normal SD) | freq, paired bootstrap |
|---|---|---|
| MPOB_020 | 0.871 | 0.977 |
| MPOB_019 | 0.416 | 0.787 |
| MPOB_008 | 0.667 | 0.782 |
| MPOB_024 | 0.394 | 0.652 |
| MPOB_058 | 0.278 | 0.154 |

The deterministic winner set matches the published one exactly (020, 008, 019, 024). The
independent-per-axis-normal assumption the bootstrap removes was already self-disclosed as
conservative in the original script's Caveats — this is the direct, requested answer to
that caveat, not new information about a mismatch. Two conditions (019, 008) rise to just
under the stable threshold; none cross it under this method.

**Manuscript impact: a strengthening, not a correction, on the axis actually published.**
If round-2 Nd/Pareto stability frequencies are quoted, the SE-corrected numbers in the first
table are the more defensible ones for the reported (absolute-endpoint) analysis — same
method, same data, only the noise-model scale fixed to match the stated question. The
existing manifest record (`claim:r2_mc_stability_samewell`) already carries the necessary
endpoint-sensitivity caveat (nothing reaches 0.8 under the increment-growth definition); this
doc does not change that caveat, only the absolute-endpoint frequencies beside it.

## 3. What this hands to the manuscript

- **Figure 10 / the Nd null result**: stays correct under the pre-designated primary test
  (0/69 beat control). The plate-additive model's 6/69 counterpoint (§1), naming MPOB_020
  and MPOB_024 specifically, is new, reportable, model-based evidence that a manuscript
  session should decide whether and how to cite alongside the null result — not a
  contradiction of it.
- **Table 1 / MC-Pareto stability**: if quoted, use the SE-corrected frequencies (§2, first
  table) computed on the actually-published same-well axis. MPOB_008 and MPOB_019 cross the
  0.8 threshold under the SE correction; MPOB_020 remains the strongest single winner.
- The paired-bootstrap result (§2, second table) is confirmatory of the published
  independent-normal analysis's ordering, not a competing claim.

## Sources

`scripts/analyze_round2_nd_within_plate.py` · `scripts/analyze_round2_plate_blocked_response_surface.py` ·
`scripts/mc_pareto_round2.py` · `scripts/mc_pareto_round2_corrected_resampling.py` ·
`outputs/round2_plate_blocked_response_surface/` · `outputs/round2_mc_pareto_corrected_resampling/` ·
`outputs/round2_mc_pareto_samewell/` · `outputs/round2_mc_pareto/RETRACTED_PAIRING.md` ·
`data/provenance/round2_manifest.yaml` (`claim:r2_mc_stability_samewell`, `act:r2_mc_pareto_samewell`) ·
issues #732, #733, #737.
