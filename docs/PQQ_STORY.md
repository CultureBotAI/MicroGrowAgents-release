# The PQQ story — claims, evidence, and status for the manuscript

**Purpose.** PQQ (pyrroloquinoline quinone) is a load-bearing thread in the results —
it is Figure 4's subject, a designed factor across all rounds, and the axis of the
main Nd-assay confound. This one-pager consolidates what the record supports, what it
does **not**, and what is still open, so the manuscript can be written from one place
rather than from a dozen issues. It is a hand-maintained summary; the authoritative
sources are cited inline and the live issue states govern.

**One-line status (2026-09-08).** The PQQ science is well-evidenced, the design decisions
are settled, and **every item this page tracked is now closed**: the rate-vs-endpoint
reconciliation (#502), the phase-decomposed growth framing (#496), the `ctrl_media`
mislabel (#517/#536, via #541) and Figure 4's provenance (#498). None of it required
rerunning an analysis. See §8. *(2026-10-09: the caption that carried the #502
reconciliation belongs to a figure that is not in the SI; where the reconciliation now sits
is an author check, §4.)*

---

## 1. Why PQQ is in the results

**The knowledge case (Figure 4's subject).** PQQ scores **8/8 (100%) knowledge-based
evidence** as a baseline ingredient for *M. extorquens* AM1
(`data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/README.md`): the full *pqq* operon
(pqqA–G), a C1-pathway role, and the fact that **both** MxaF- and XoxF-MDH require PQQ —
they differ in the *metal* cofactor, not in the PQQ requirement (a 2026-02-17
correction of an earlier erroneous "XoxF works without PQQ" claim, which the sheet labels
a user correction; see `notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md`, and
`provenance/reproduction/pqq_fact_sheet_origin_2026-12-08.json` for how the sheet was
written).

**The knowledge-graph guard-rail (a reportable agentic result).** MediaDive lists
**0 / 3,141 media** containing PQQ, and `scripts/validate_pqq_requirement.py` documents
the system *correcting its own* draft recommendation — from v2 "REMOVE PQQ (absent from
MediaDive)" to v3 "MAINTAIN/INCREASE PQQ" — because absence from a media database is not
evidence PQQ is unnecessary. Absence-of-evidence caught mechanically.

## 2. PQQ as a designed factor — the range arc

| Design | PQQ range | Note |
|---|---|---|
| v10 / v11 / v12 (round 1) | **50 – 5000 nM** | the deployed round-1/2 range |
| v15 | **80 – 500 nM** | *narrowed*, upper bound capped by the Lumpe-2020 PQQ–Nd precipitation constraint |
| v16 (round 3) | **80 – 5000 nM** | cap *released* (10×); restored because the top-5 µ_max winners span **PQQ 0.12–4.97 µM (42×)** — condition-level `mu_max_590_mean_per_h`; see §4.1 |

The v15→v16 re-expansion was originally argued as "LanM removes the Lumpe constraint" —
that rationale was **retracted** (#281, see §3). The range decision survived on new
grounds: an **endpoint** importance ranking cannot narrow a factor whose best-performing
conditions span essentially the whole surveyed range on a **rate** measure
(`src/microgrowagents/analysis/round3_fixed_factor.py`, PROTECTED list). §4.1 states that
argument in the weaker, defensible form the manuscript adopted.

## 3. The PQQ–Nd confound and the round-3 decisions

**The mechanism.** PQQ–Nd interference (Lumpe et al. 2020, DOI 10.1002/chem.202002653,
archived at `data/references/nd_pqq_precipitation_reference.yaml`) is
**complexation/precipitation that lowers *soluble* Nd**, so it biases **any soluble-only
Nd assay — arsenazo III AND LanM alike**. It is *not* an arsenazo-specific spectral
cross-reactivity that LanM would dodge.

| Decision | Resolution (owner) | Status |
|---|---|---|
| **#275** — keep PQQ variable? | ✅ **KEEP PQQ variable** (2026-08-06). Disclose the confound; detect/quantify it via an **assay-independent fractionated ICP-MS mass balance** on the anchor wells — not by fixing PQQ. | settled |
| **#281** — does LanM avoid the constraint? | ❌ **No** — the "LanM removes that constraint" rationale is **wrong** and retracted (the confound hits any soluble-only assay). | settled |
| **#282** — round-3 Nd range | Narrow to the arsenazo window **~0.1–10 µM** (recorded, not applied — v16 not regenerated, so the deployed artifact still shows 0–30 µM). | settled |

Verbatim owner answers: `docs/EXPERIMENTALIST_QS_RESOLVED.md`. The v16 review's live
"LanM removes that constraint" sentence carries a SUPERSEDED banner naming #281/#275.

## 4. Sensitivity and the rate-vs-endpoint tension

**Sobol total-order index for PQQ — always label the round** (#501, CLOSED):
round-1 **ST = 0.244**, round-2 **ST = 0.060** (a 4× cross-round difference; an unlabeled
"PQQ ST" is meaningless). Both are pinned to their source CSVs; the old docs quoted
0.249, which matched no artifact (fixed under #504).

**The tension the manuscript had to reconcile (#502, CLOSED 2026-09-07):** the paper
includes both "PQQ is the **lowest**-importance factor" (ART DBTL3 feature importance;
the v13 "Omit PQQ" alternate) **and** "PQQ is **kept variable** in round 3." A
reviewer will ask why the design keeps varying its least-important factor. The answer —
**those importances are fit to endpoint and integrated metrics, while the conditions that
perform best on growth rate span essentially the whole surveyed PQQ range, so an endpoint
ranking is not grounds for fixing the factor** — was written into the manuscript's
Supplementary Figure S3 caption on 2026-08-13, alongside the #544 response-dependence
qualification, and was verified present in the live document on 2026-09-07. It no longer
lives only in code docstrings. *(2026-10-09: the manuscript session reports that the
DBTL-summary figure, which `scripts/figures/dbtl_summary_figure.py` labels "Supplementary
Figure S3", is not in the SI. Where this reconciliation now sits in the paper is an author
check (`STATUS.md`, "Added 2026-10-09").)*

*(2026-11-25: the value of that feature importance was a figure of ART's earlier 740 nm
run. It was taken out here when the 590 nm run replaced that run, on the owner's decision
(#1813).)*

Two things the adopted wording gets right that this document previously did not:

- It **names the estimator** behind the PQQ spread (§4.1).
- It makes the **weaker, defensible claim** — an endpoint ranking cannot narrow this factor,
  *not* that a rate effect has been demonstrated. Across the surveyed range PQQ has no
  monotonic association with rate either: Spearman rho = **-0.041, p = 0.74** (n = 69
  designed conditions; PQQ against the per-condition mean of the per-well Gompertz maximum
  slope on the 590 nm trace), recomputed 2026-09-07. Do not upgrade this to a positive rate
  claim.

### 4.1 Two different µ_max estimators — always say which

"The top-five µ_max winners span PQQ ..." is true at two different numbers, because two
**genuinely different quantities** are both called µ_max here. This is the same collision
`scripts/hash_input_data.py` documents for the delivered 48-well data and that #683/#684
gate in prose; it also decides which five conditions the phrase selects:

| Estimator | What it is | Source | Top-5 conditions | PQQ span | Fold |
|---|---|---|---|---|---|
| `mu_max_590_mean_per_h` | the **collaborator's** specific growth rate, 1/h — a sliding 4-h log-linear regression on ln(Δabs) after Savitzky–Golay smoothing (`data/experimental/round2_validation/48well/README.md`) | `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv` | 041, 058, 008, 020, 063 | 0.118 – 4.972 µM | **42×** |
| per-well `mu_max`, averaged by condition | **this repository's** Zwietering-parameterised fit: the maximum absolute slope of the fitted curve, OD/h (`scripts/fit_kinetic_curves.py`) | `outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv` | 041, 024, 058, 009, 008 | 0.118 – 4.167 µM | **35×** |

Both were recomputed on 2026-09-07 and each is correct for its own estimator. The two
columns sit ~30× apart on the 590 nm data here, consistent with the ~40× separation
`hash_input_data.py` records for the same wells: a slope divided by the biomass at which it
was measured is not the slope. They are not one quantity under two names.

- The **42×** figure carries the v16 design record — it is what
  `scripts/generate_v16_maxpro_design_long.py` and
  `src/microgrowagents/analysis/round3_fixed_factor.py` acted on when the PQQ cap was
  released. Do not restate it as 35×; that would falsify the design rationale.
- The **35×** figure is the one quoted downstream, because the growth axis reported
  throughout this campaign is this repository's own fitted maximum slope on the 590 nm trace.

Neither source named its estimator before this pass. Per #683/#684, the quantity this
repository fits is a maximum slope and not a specific growth rate; do not relabel it as one,
and do not read the collaborator's column as interchangeable with it.

## 5. Figure 4 (the PQQ provenance trail)

- **The #175 "command flags never recorded / not recoverable" concern is RESOLVED**
  (#498/#499): the command is the script's own docstring example and the flag space is
  forced (the evidence TSV has one data row). `REPRODUCIBILITY.md` records it recovered.
- **⚠️ Do NOT swap the manuscript's Figure 4 for that script's output** (withdrawn 2026-08-12,
  #525). The manuscript's *embedded* Figure 4 is a **different image** (five components
  matching its caption; no `REE_Chemistry` column). `generate_provenance_heatmap.py`
  hardcodes **held-back** agents (Graph Query, Metabolic Gap, Literature, GapMind), so any
  render from it would re-introduce components the release excludes — repeating the #62/#175
  defect. **The provenance gap (#498) is CLOSED 2026-09-08 — by disclosure, not by a swap.**
  The manuscript Figure 4's generating script is in neither this repository nor
  repo-research-writer (`provenance_heatmap` appears in 0 Python files there), so it could
  not be deposited. The manuscript's SI provenance note and development-records table now
  state that the panel is not reproduced by any script in the released repository and that
  its generating script is not deposited. The
  tracked render here was separately corrected to the post-#63 version and verified to
  reproduce at 0.000000% difference; the pre-fix original is archived as
  `provenance_heatmap_pqq_baseline_PRE63FIX_20260627.png`.

## 6. The baseline mislabel (#517 / #536, CLOSED, fixed via #541)

`ctrl_media` — the control every plate carries — is the **MP_plus** standard (an
agent-designed, Nd-depletion-targeted medium, now DBTL0), **not** published MP.
`docs/MP_MEDIUM_COMPARISON_REPORT.md` §3 used to annotate its values as "Standard MP
concentration," which was wrong (published MP has ~3.3 mM phosphate, 8 mM ammonium, zero
succinate, **zero added PQQ**); §3 now reads "MP_plus (DBTL0) design value" (#541). This
mattered for PQQ specifically: the manuscript must not imply PQQ is part of "standard MP"
— it is an MP_plus addition.

## 7. Guardrails — what the manuscript must / must not claim

- **"Uptake" is DEPLETION.** Arsenazo reads *soluble Nd remaining*; precipitation
  (PQQ–Nd), cell-surface binding, and plate adsorption all lower it. Report Nd results as
  **soluble-Nd depletion, not confirmed biological uptake**
  (`docs/INSTRUMENT_ASSAY_MAP.md#terminology`, #292).
- **Do not claim PQQ enhances biological Nd uptake.** The confound (§3) means a PQQ-dose
  effect on soluble Nd is not attributable to biology without the fractionated mass balance.
- **PQQ is an MP_plus/DBTL0 addition, not "standard MP"** (§6).
- **Quote PQQ Sobol ST with its round** (§4).

## 8. Item status (none requires a rerun)

| Item | Issue | Status |
|---|---|---|
| PQQ rate-vs-endpoint reconciliation | **#502** (CLOSED 2026-09-07) | ✅ adopted 2026-08-13 in the supplementary figure caption that carries the round-2 factor ranking, with the estimator named and the weaker claim made (§4, §4.1). *2026-10-09: that figure is not in the SI (manuscript session), so where the sentence now sits is an author check (§4)* |
| `ctrl_media` "Standard MP" mislabel | **#517 / #536** (CLOSED, fixed via #541) | done — §3 annotations in `MP_MEDIUM_COMPARISON_REPORT.md` now read "MP_plus (DBTL0) design value" |
| Figure 4 generating script not in repo | **#498** (CLOSED 2026-09-08) | ✅ closed by disclosure: no script in either repository produces it, so the SI provenance note and development-records table state that its generating script is not deposited. The tracked render was corrected to post-#63 (verified 0.000000% reproduction) and the pre-fix original archived. Still do **not** swap — the repo script hardcodes three held-back components the figure deliberately omits |
| Phase-decomposed growth framing | **#496** (CLOSED 2026-09-07) | ✅ adopted: the knowledge-derived control alone reaches **+76.7%** robust-peak OD600 over published MP (0.562 vs 0.318) and the data-driven rounds add **+23.2%** on top (MPOB_008, Holm p = 0.0019), with the endpoint-metric variant (+69.7% then +39.5%) carried alongside |

The #496 numbers above were re-verified on 2026-09-07 against
`outputs/round2_48well_validation/validation_vs_control.csv` and its `per_well_metrics.csv`.
Note that the adopted framing reports the **robust peak** (a 5-read centred median) at
+76.7%, not the raw-peak ~70% the issue was opened against; the estimator is named wherever
the number appears, and the raw-peak variant is carried as a sensitivity analysis.

Closed along the way: **#501** (Sobol drift, PR #504); **#544** (Sobol named responses — the
four reporting decisions are settled, `docs/SOBOL_NAMED_RESPONSE.md` §6).

## Sources

`data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/` · `data/references/nd_pqq_precipitation_reference.yaml` ·
`docs/EXPERIMENTALIST_QS_RESOLVED.md` · `docs/INSTRUMENT_ASSAY_MAP.md` ·
`repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md` (§3.7, #496 row) ·
`src/microgrowagents/analysis/round3_fixed_factor.py` · `scripts/validate_pqq_requirement.py` ·
`notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md` · the round-1/round-2 `sensitivity_sobol_absolute.csv`.
