# Instrument & assay map (authoritative)

Single source of truth for **which instrument and which wavelength produced each
biomass and each Nd number, per round.** It exists because instrument/assay/wavelength
facts were scattered across email, gdoc comments, an evidence dossier, prose inside
`scripts/build_provenance_manifest.py`, and STATUS.md caveats — and were repeatedly
re-derived, re-asked, and occasionally contradicted (the #241 / #249 / #250 thread).

The structured records this file was the precursor to now exist (**#254**):
`provenance/instruments/`, `provenance/assay_types/`, `provenance/plans/` (schema:
`src/microgrowagents/schema/instrument_assay.yaml`), coherence-checked by
`just check-instrument-assay` — referential integrity, wavelength-vs-channel,
enum values, the `measurement_modalities.yaml` cross-check, and refusal of
cross-instrument joint pairings. (Full LinkML schema validation is not yet wired;
the schema documents the shape, the checker enforces the semantics.) This file
remains the narrative source the records cite; for machine-readable facts, read
the records.

> **Provenance of the facts below:** answered directly by the project owner on
> **2026-08-05** (verbatim in `outputs/codex_reviews/EVIDENCE_241_axis_decision.md`
> §8). Anything not stated by the owner is marked ❓ OPEN and must not be treated as
> settled.

## Biomass (growth) readout, per round

| Round | Instrument | Plate format | Biomass wavelength(s) | Notes |
|---|---|---|---|---|
| **round 1** | **Hamilton** system; reader a **BioTek Synergy H4** (operator, 2026-12-11; [§0h](EXPERIMENTALIST_QS_RESOLVED.md#the-reply-of-2026-12-11), answer 3) | — | **600 nm** | No export header: the reader's serial, firmware and settings are not recorded (`gap:missing_instrument_detail`). |
| **round 2a** | **Biolog "Odin", used as a plate reader only** | 96-well **standard** plates | **590 nm and 740 nm** | **Report 590 nm as standalone growth axis (#258).** ART's numbers are reported on their own AUC_740 basis with disclosure; no 590 nm ART refit; ART 740 nm metrics are never ranked against 590 nm metrics in either direction (owner-delegated decision 2026-10-11, #1315). **Reversed in part (owner; confirmed 2026-11-24, #1785):** the "no 590 nm ART refit" part no longer holds. Current state: open item 1 below. |
| **round 2b** | **BioTek microplate reader** | 48-well | **600 nm** | Orthogonal growth validation. **Not the Odin.** Carries OD600 only — no arsenazo / Nd column in any file (verified 2026-08-05). |
| **round 3** | **Biolog "Odin"** (kinetics); **plate reader** (deep-well) | 96-well standard plates; 96 deep-well plates | **590 nm and 740 nm** (Odin); **600 nm** (deep-well) | Primary growth readout is **Odin 590 nm AUC** against own-plate ctrl_media (#1314). ART predicted-vs-observed compared on ART's own **AUC_740** basis at condition level (#1314, #1315). Deep-well OD600 sampled at ~3, 7, 22 h (supplement). |

> **The Odin runs STANDARD plates here, not Biolog phenotype-microarray plates** (owner,
> 2026-08-05). There is **no tetrazolium dye**, so 590 nm and 740 nm are **both plain
> OD/absorbance (turbidity) readouts of cell density** — neither is the Biolog redox
> phenotype. This removes the earlier "590 = metabolic activity, not biomass" worry:
> reporting 590 nm as biomass is a straightforward OD measurement. The 590-vs-740 choice
> is only which OD wavelength to report, both measuring the same thing.

**Settles "is round2b (48-well) also the Odin?" → No.** round2b is a BioTek reader at
600 nm. round2a is the Odin at 590/740 nm.

## Nd (arsenazo III) readout

The arsenazo assays are a **separate set of plates** from the biomass plates above.

| Round | Nd data? | Sampling | Nd wavelength |
|---|---|---|---|
| **round 1** | ✅ yes | — | 660 nm (arsenazo III) |
| **round 2a** | ✅ yes | **sampled from the 96 deep-well plate** | 660 nm (arsenazo III) |
| **round 2b** | ❌ none | — | — (growth-only) |
| **round 3** | ✅ yes | **sampled from the 96 deep-well plate** at ~3, 7, 22 h | 650 nm (arsenazo III; 15 µM starting Nd spike) |

> ✅ **SETTLED 2026-12-11 — 660 nm for rounds 1 and 2.** On
> 2026-12-10 the operator named a Synergy H4 at 650 nm without saying which round or assay
> that covered. Asked again, the operator answered "yes same wavelength for both rounds. the
> data files value are correct". The "yes" is read as answering whether the Synergy H4 read
> both rounds; the files name the reads `Abs660` and `abs660`. So the 660 nm in the rows
> above rests on the operator's July 2026
> answer ("abs660nm for arsenazo") and on this pointer to the column names; no instrument
> header records it. Round 3's 650 nm is not affected. See §0h of
> [the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md), answer 2.
>
> The structured records give the same status (#2075): the instrument records
> `provenance/instruments/arsenazo_plate_reader.yaml` and `provenance/instruments/plate_reader_r1.yaml`
> name the Synergy H4 for rounds 1 and 2, and the round-1 Nd modality in
> `src/microgrowagents/schema/measurement_modalities.yaml` records its 660 nm as attested by
> the operator. Round 1's 600 nm growth wavelength is attested there as well, since the
> operator's reply of 2026-12-14 (#2234): asked what wavelength round 1's growth was read at
> on the H4, the operator answered 600 nm on the Synergy H4. The answer of 2026-12-11 had
> named the reader, not the wavelength, and the owner's 600 nm of 2026-08-05 (the table
> above) is in that record's basis but is not recorded as first-hand, so the class stayed
> inferred until the operator answered (#2112). The same reply puts round 2's undyed OD600
> biomass read on the same Synergy H4 as the arsenazo read. Round 3's deep-well and 650 nm reads have their own reader record,
> `provenance/instruments/arsenazo_plate_reader_r3.yaml`, which no answer covers (#2095).

**round 2a Nd was sampled from the 96 deep-well plate.** ⚠️ This is *not* the same as "the
Odin read the same culture the Nd came from." The harvested C4b answer is explicit that the
two round-2 sets were **sibling cultures, separately incubated in different machines** (the
Biolog set in the Odin, the other in an incubator — static vs shaken), sharing only a
preculture. "Sampled from the 96 deep-well plate" narrows the provenance but does not
establish a same-well pairing between the **Odin** growth and the arsenazo Nd. This is why
the joint analysis was moved off that cross-instrument pairing entirely: it uses the
**arsenazo plate's own 600 nm OD600**, which IS same-well with the Nd (#241 fully resolved,
gap closed; the last residual B6 — mislabeled-740 cross-plate Pareto artifacts — was fixed by
relabeling the biomass column Abs740, #306).

## Terminology

**Scope: this defines "Nd uptake" ONLY for ARSENAZO-DERIVED readouts** — the round-2 arsenazo
Nd columns, the round-1 Abs660 proxy (`100·Abs660 − 8.57`, one fixed line whose calibration
status is unverified, as the closed `gap:od600_is_a_placeholder_name` records; #1533), and
labels built from them (docs, plot labels, the "top-Nd-uptake cluster" name, session logs).
It does **not** cover genuine transport/mechanism uses of "uptake" elsewhere (e.g. transporter
annotations in `scripts/build_am1_curated_v1.py`), which mean biological transport in the
literature sense.

For those arsenazo-derived labels, **"Nd uptake" / "REE uptake" is shorthand for soluble-Nd
DEPLETION** — Nd that disappeared from the soluble phase — and is **not** confirmed biological
uptake. Two cautions, because a blanket "just say depletion" is itself insufficient
(`docs/TECHNICAL_GAPS.md` says so):

**(1) Depletion has more than one route.** Arsenazo reports **soluble Nd remaining**; Nd can
leave the soluble phase by at least three:
- **biological** — cellular uptake AND cell-surface association/biosorption (the pellet-associated
  fraction is not necessarily intracellular);
- **precipitation/complexation** — e.g. the **PQQ-Nd** confound (Lumpe 2020): it lowers soluble
  Nd, so **any soluble-only assay (arsenazo AND LanM alike) reads it as "uptake"** even when no
  cell took up anything (#281);
- **vessel/plate adsorption** — Nd binding to the plate walls, abiotic and cell-free.

The abiotic terms are large, not negligible: see the ~90% abiotic contribution in
`gap:r2_abiotic_controls_precipitate`.

**(2) Not every "uptake" number is even the same quantity.** Depending on the artifact the
value may be *soluble Nd remaining*, *apparent depletion from the nominal dose*, or a
*biotic-minus-abiotic contrast* (which reflects relative solubilisation/retention, not raw
depletion). Read each in the context of the file that produced it.

**What would actually attribute the loss:** a paired, **fractionated** mass balance — input,
supernatant, washed cell pellet, and recovered vessel/precipitate — by ICP-MS, planned on the
round-3 anchor wells (#275). Pellet Nd from that is "cell-associated" (surface + intracellular)
unless intracellular localisation is independently established. Until it runs, read an
arsenazo-derived "uptake" number as **soluble-Nd depletion of unresolved biological vs abiotic
origin**. This section is the single definition; the arsenazo-derived uses across the repo are
not individually reworded (#292) — they resolve here.

## Two quantities named `mu_max` (#691)

Both of these appear in committed tables, joined on `Condition_ID`, and neither column
name says which is which. They are **not the same measurement**:

| Column | Quantity | Unit | Method | Produced by |
|---|---|---|---|---|
| `mu_max` (per-well fits) | maximum absolute slope of the fitted curve — this is **not a growth rate** | **OD/h** | 3-parameter Zwietering-parameterised logistic or Gompertz fit | `scripts/fit_kinetic_curves.py` |
| `mu_max_*_mean_per_h` | specific growth rate | **1/h** | sliding 4-h log-linear regression on ln(Δabs) after Savitzky–Golay smoothing | delivered; `data/experimental/round2_validation/48well/README.md` |

A slope divided by the biomass at which it was measured is not the slope, so the two sit
**~30–40× apart** for the same wells and neither converts to the other without that
biomass.

**What this already cost.** "The top-five µ_max winners span PQQ …" resolves to
0.118–4.972 µM (**42×**, conditions 041/058/008/020/063) on the collaborator's column and
0.118–4.167 µM (**35×**, conditions 041/024/058/009/008) on this repository's. Two
published numbers, both correct, different top-five sets, neither naming its estimator
(`docs/PQQ_STORY.md` §4.1).

**Rules.**

- **Never difference them.** OD/h minus 1/h has no unit. `delta_mu_max` in the comparison
  table is retained only because saved outputs reference it; the ratio beside it is the
  number that characterises the separation.
- A **correlation** between them across conditions measures agreement in *ordering*, not
  in value.
- This repository's value is also emitted as **`max_slope_od_per_h`**, a correctly-named
  duplicate; select on that name in new code. `mu_max` stays because saved outputs
  reference it — the same treatment `AUC_above_baseline` and `inverse_max_slope_h_per_OD`
  already get.
- Prose is gated separately: calling the Zwietering `mu_max` a growth rate is a retired
  phrasing (#683/#684). Artifacts are guarded by
  `microgrowagents.analysis.mu_max_estimators.assert_single_estimator`, which refuses a
  frame carrying both.

## The joint growth-×-Nd axis (#241) — RESOLVED (gap closed)

> ✅ **RESOLVED 2026-08-06 (#241, gap:r2_joint_axis_unconfirmed CLOSED).** Three things settled
> it: (1) the cross-cluster double-winner analysis uses the **arsenazo plate's own 600 nm OD600
> same-well** read — `join_round2_double_winners.py` was rewritten to cluster observed wells and
> join per well (strict: MPOB_020, MPOB_063; majority: MPOB_008, MPOB_058, MPOB_068); (2) the
> standalone growth-axis reporting is **Odin 590 nm** (#258); (3) the last residual — B6, the
> cross-plate Pareto artifacts carrying 740 nm values under `OD600` names — is **fixed (#306)**:
> `three_way_pareto_round2.py` and `mc_pareto_round2.py` now name the biomass column by its
> resolved wavelength (Abs740 for the Biolog file, OD600 for the same-well file), so nothing
> mislabels 740 as OD600; `check-wavelength-labels` passes.

The question: *for the joint growth-×-Nd analysis, can the Odin cell-density readout be
paired with the arsenazo plate's Nd, or must biomass come from the same well as the Nd?*

Owner, 2026-08-05: **"there might be correlation between Nd and cell biomass measured at
740 nm."** **Clarified same day** (the operator): *"by correlation I mean that more biomass could
mean more uptake of Nd. Nd is invisible if we don't do the arsenazo assay and add the
dye!"*

So the correlation is **biological, not optical** — more cells → more Nd uptake — **not**
a claim that the 740 nm signal contains an Nd component. The 740 nm (and 590 nm) readouts
carry **no Nd information at all**; Nd is measurable *only* via the arsenazo assay (660 nm,
dye added). Growth and Nd-uptake are therefore expected to be **positively correlated by
biology**, which matters when reading the joint Pareto: the two objectives are not
independent.

The owner's position is that the round-2a **standalone** growth axis to report is the
**Odin 590 nm** OD (resolved as #258, below). The **double-winner join** was rewritten to
the arsenazo plate's own **600 nm same-well** read on observed wells (#241; it no longer reads
740). **#241 is now fully RESOLVED (gap closed):** the last residual — B6, the cross-plate
Pareto artifacts (`round2_3way_pareto`, `round2_mc_pareto`) carrying **740 nm values under
`OD600` names** — was fixed by naming the biomass column by its resolved wavelength (Abs740),
so no figure/table describes that axis as OD600/600 nm (#306; `check-wavelength-labels` passes).

## ❓ OPEN / reconciliation needed

1. 590-vs-740 scope. **Resolved 2026-08-06 by the owner (#258); resolved for ART reporting 2026-10-11 (#1315); reversed for ART reporting 2026-11-24 (#1785, #1787): ART is reported at 590 nm.**
   The **manuscript reports Odin 590 nm** as the standalone round-2 growth axis.
   - **ART is in the paper** (owner, 2026-10-09).
   - **Settled 2026-10-11 (owner-delegated decision, #1315):** Report ART's numbers on their own AUC_740 basis,
     with disclosure. Do not ask for a 590 nm ART reanalysis. ART was trained on AUC_740, and the reported ART
     result describes that model. A 590 nm refit would be a new model fitted after outcomes were known, and the
     original fit cannot be reproduced anyway (`gap:r2_art_artifacts_external`). The 590 nm leave-one-condition-out
     benchmark already tests whether the six factors predict growth on the 590 nm axis. ART's 740 nm quantities
     are exempt from 590 nm reconciliation because they are reported on their own AUC_740 basis, with disclosure;
     they are never ranked against 590 nm metrics, in either direction. Odin 590 nm remains the standalone round-2
     growth axis (#258). *(Update 2026-10-12: the owner relayed that the operator would run ART with 590 nm and
     report back. That plan is outside the paper's analysis and does not change this decision; any 590 nm ART
     results are not part of the paper's analysis unless the owner decides otherwise, #1422.)*
     **Reversed in part (owner; confirmed 2026-11-24, #1785).** The instruction "do not ask for a 590 nm
     ART reanalysis" no longer holds. The 2026-10-12 note kept 590 nm ART results out of the paper's
     analysis "unless the owner decides otherwise"; on 2026-11-24 the owner said that the new 590 nm ART
     results are available and asked for them to be analysed and the results updated (#1787). The two
     delivered files behind ART's held-out score at 590 nm were added on 2026-11-24, with a summary of
     their prediction errors, in `provenance/art_590_prediction_errors/` (see its `README.md`).
     **Decided by the owner on 2026-11-24 (#1787): the 590 nm run replaces the 740 nm run as ART's
     reported result.** ART is reported on AUC_590, so the "own AUC_740 basis" clause above no longer
     describes what is reported. Wherever the 590 nm score is given, two things are said with it: the
     run was made in November 2026, and it left design `MPOB_001` out. ART may be set beside the 590 nm
     benchmark at condition level, on the conditions both have, with no claim that one model predicts
     better than another; the well-level score is still not ranked against condition-level metrics.
     State on 2026-11-24: the round-2 manifest builder records the 590 nm run (`act:r2_art_590_run`),
     and the folder's results hold the score and the condition-level comparison. The 740 nm run's
     record and its two files are still in the manifest of record and in the 2026-11-22 deposit
     candidate; they leave the public release with the successor candidate (#1755), which completes
     the replacement. State on 2026-11-25 (#1805): the prediction-error supplement was regenerated
     without its ART rows and its README carries no note on the reversal any more; the 590 nm
     folder's factor check reads the 590 nm condition table of that supplement. The owner
     decided the same day that this repository keeps the 740 nm run and the release drops it:
     the public tree now carries no record, file or score of that run (the list of dropped
     records is `provenance/deposit/round2_release_view_records.json`; see "The earlier ART
     run leaves the release" in `docs/PUBLIC_RELEASE_CLEAN_TREE.md`). The successor deposit
     candidate, recorded on 2026-11-26 (`docs/DEPOSIT_CANDIDATE_20261126.md`, #1755, kept in the
     development repository), carries the two 590 nm files and neither file of the 740 nm run.
     So does the candidate of 2026-12-01 (`docs/DEPOSIT_CANDIDATE_20261201.md`, owner decision
     of that day), which also carries five more files of the 590 nm run and its three model
     objects (#1847, #1852). The current candidate, of 2026-12-24
     ([`DEPOSIT_CANDIDATE_20261224.md`](DEPOSIT_CANDIDATE_20261224.md)), keeps the two files and the
     five, and leaves the three model objects out (owner decision of 2026-12-22, #1852). **This
     paragraph is the current state of the reversal;** the other dated notes on it, in
     `STATUS.md`, `NEXT_TASKS.md` and the instrument and plan records,
     point here. Those notes were written when only the "no 590 nm refit" part was reversed; where they
     say ART is reported on its AUC_740 basis, this paragraph supersedes them.
   - **The ART-guided round 3** (650 nm arsenazo, Odin 590/740 nm): the owner decided on
     2026-10-12 (#1314) how it would be reported, subject to the pre-specified 3-part inclusion gate.
     The gate's outcome is in the Round-3 records (#1672), and the round is outside this release
     (owner, 2026-11-16).
     Raw data registered in `data/experimental/dbtl2/` with checksums in `round3_primary_data_manifest.json`.
     Primary growth readout is 590 nm AUC against own-plate `ctrl_media`; ART predicted-versus-observed
     is evaluated on ART's own AUC_740 basis at condition level with disclosure (#1314, #1315).
2. ~~590 is redox, not turbidity.~~ **RESOLVED 2026-08-05:** standard plates are used, not
   Biolog phenotype plates, so there is no tetrazolium dye and 590/740 nm are both plain
   OD readouts of cell density. No redox interpretation applies. One survivor is
   deliberate: the collaborator's delivered
   `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/README.md`
   still calls 590 nm a redox / dye-reduction read (and gives PQQ in µM where the file
   is in mM). That README is hash-pinned as delivered and is **not** edited; the
   corrections travel with its checksum in the `errata` field of
   `round2_primary_data_manifest.json` (#683, 2026-09-06).
3. ~~Does a true same-well biomass+Nd exist for round 2a?~~ **RESOLVED 2026-08-06.** Yes:
   the arsenazo plate carries its own **600 nm OD600** per well, which joins **1:1** with the
   arsenazo Nd across all **292 wells** (Condition_ID/Replicate/Plate/Well). The double-winner
   join now uses exactly that (`..._asezuran_samewell_od600_...` processed data).
4. ~~Downstream 740 references.~~ **RESOLVED (#306).** `join_round2_double_winners.py` uses the
   same-well `biomass_600` (#241), and the cross-plate Pareto artifacts (`round2_3way_pareto`,
   `round2_mc_pareto`) were relabeled: their biomass column is now `Abs740_*` (it holds 740 nm
   values), so **nothing remains 740-under-`OD600`** and `gap:r2_joint_axis_unconfirmed` is
   CLOSED. `check-wavelength-labels` passes.
