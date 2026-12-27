# Questions to relay to the experimentalists

**This file is the relay list, not the reasoning.** It holds only what is currently
pending, phrased as it is phrased to them. Why each question matters, what it blocks and
what closing it takes live in the gap records; answers already received live in the
resolved companion.

| what | where |
|---|---|
| Reasoning, evidence and consequence for each open item | **`docs/BENCH_GAPS.md`** § "Gaps awaiting the bench — full record" |
| Answers already received, verbatim | **`docs/EXPERIMENTALIST_QS_RESOLVED.md`** |
| The document they actually read and answer in | *MGA — Open Requests for the Experimentalists* (a shared Google Doc; its address is withheld from public copies (#1602)) — always current; this file does not pin a version, because pinned ones drift |
| Gaps needing no bench input | `docs/TECHNICAL_GAPS.md` |

**IDs are the published document's IDs (A1, B2, C5, D1 …), not a scheme of our own.**
Restructured 2026-07-31 to fix a real failure: this file had grown its own numbering
(§7b, §3d, §2c) matching nothing the collaborator sees. That divergence caused a
consolidated request to be drafted against the wrong IDs — it would have renumbered
questions he had been answering and re-asked items already withdrawn. One scheme now, and
it is theirs.

**Keeping it in sync — and it HAS drifted.** The published document is authoritative.
Snapshot it with `just snapshot-gdoc`, then reconcile this list against it, never the other
way round.

Nothing generates this file: it is a hand-maintained third copy of information that also
lives in the published doc (authoritative) and in `docs/BENCH_GAPS.md` § "Gaps awaiting the
bench" (generated, and holding the reasoning). On 2026-07-31 D1's growth figures here still
read "2 significantly above, 35 worse" for a day after the published doc was corrected to
the plate-local "4 above, 29 worse" — the exact failure this arrangement invites.

`just check-phrasings` now compares the headline figures in this file against the artifacts
they come from. It did NOT catch that drift: the wording used here previously — "only 2
significantly above", with no "of 69" and no "of them upward" — matched none of the patterns
it knew, so it scanned the file and reported clean. The patterns were widened afterwards,
and this very paragraph then tripped the widened gate until it was marked as the quotation
it is. Treat the gate as a backstop for wordings someone has already thought of, not as a
guarantee.

---

> **Answered by the bench 2026-08-03 and removed from this list:** A1 (200 rpm), A2 and the draws half of A2b (see **A2c** for the rest)
> (3 draws of 150 µL each), B3 (CoCl₂ **not** fixed), B6 (LanM not yet attempted), C2
> (**round 1 was 2 µM**, round 2 15 µM), C3 (layout confirmed), C4's preculture half (see **C4b** for the rest), C6
> (he holds the copy). Verbatim answers and what each settles:
> `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0.
>
> **Two follow-ups were added**, because two answers did not close their item: **B3b** —
> CoCl₂ is not fixed, so what is its range? Our record of the deployed v16 set is wrong.
> **C6b** — "i have it" is the risk `gap:r2_primary_data_no_recovery_path` describes, not
> the fix; we need a fetchable location.

## 1 · Highest value

> **A2c is answered and removed; A3 is only PARTIALLY answered and STAYS OPEN.** **A2c** —
> *"3,6,9 hours would be fine for round 3 arsenazo"*, 20 h is too late. **A3** — *"same
> instrumentation was used for round 1"* establishes reuse but does **not** pin which
> instrument (Hamilton / Odin / BioTek) or supply model/serial/settings, and the known
> Gen5 header belongs to the 48-well BioTek, so it must not be substituted;
> `gap:missing_instrument_detail` stays open. Verbatim: `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0d.

> **A2 is answered; A2b's draws half is answered; A2b's timepoint half is now A2c.**
> **A5 was withdrawn in v3.6** — it had been left standing after he had already
> answered it (600 µL per well). **C5 was answered "yes" on 2026-08-03** and is
> removed; it closes `gap:r1_growth_nd_pairing_unknown`.
>
> *Two composite questions were briefly removed whole on partial answers (2026-08-03) and the unanswered halves restored as A2c and C4b the same day. A "yes" to a two-clause question is not two yeses.*

> **Answered in EMAIL and removed 2026-08-03:** **B4** — *"the maximum methanol
> concentration used was 500mM"* (2026-07-06); his `design_concentrations.csv` shows the
> 499.9 mM is **round 2**, so v16's 360 mM ceiling leaves headroom unused. **C6** —
> the data is at `github.com/saadnaseem/mga_experimental_data_V1` (2026-07-26), verified
> public. Both had been asked here for weeks after he answered them. See
> `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0b.

> **Answered 2026-08-03 evening (v107) and removed:** **B3b** — *"CoCl₂ (0.92–100 µM)"*,
> which corrects our "fixed at 75 µM" record. **C1** — *"starting inocculation OD is 0.1"*,
> which closes the last half of `gap:r1_wet_lab_conditions`. **C6b** — *"yes"*, he is happy
> for the GitHub repo to be the copy of record and archived under a DOI. Verbatim:
> `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0a.

## 2 · Round-3 decisions needed before plating

**These expire when the plate is poured.**

> *(2026-10-08, local note, #1302)*
> - **The ART-guided round 3 has already run:** in July 2026, with CoCl₂ varied and Nd fixed at
>   15 µM.
> - **These questions and the 2026-08-06 decisions came after it,** so they did not govern it.
>
> See `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0e for the round names.

| ID | Question | Gap |
|---|---|---|
| **B1** | **Which condition do the v16 planning documents nominate for the proposed round-3 ICP-MS confirmation?** Our notes carry two conflicting nominations, MPOB_008 and MPOB_058, plus a line saying the MPOB_058 one was reverted. Our recommendation: pick on grounds this dataset can support — kinetic or chemistry-confirmation value — rather than Monte-Carlo stability from either axis, since the retracted axis is not defensible and the replacement is endpoint-dependent. We would also rather ICP-MS went to a paired condition-plus-own-control design than to any single condition. **⏸ Deferred by the bench 2026-08-05:** *"we have yet to decide the round 3. that would be done using ART to propose the next step of recommendations"* — no target can be named yet. | `gap:r2_status_doc_stale` |
> **B2 — WITHDRAWN 2026-08-06, not a bench question.** He answered *"i am not sure what this
> means"*; on investigation, the question was ours to close, not his. The "13-well base" was
> only ever a **paper proposal** — the deployed v16 protocol
> (`data/designs/.../pipetting_protocol_v16.csv`) has 70 conditions × 4 reps + 16 controls and
> **zero anchor-labelled rows** (`STATUS.md:250-253`), so no anchor base was ever plated. The
> "13 vs 14" is our own arithmetic: the enumerated base list sums to **14** (058:4 + 008:3 +
> 019:2 + 022:1 + 024/035/020/066:1 each), while the note labels it "13-well base"
> (`STATUS.md:230-235`); the "19-well Option B" inherits that slip (13+6 vs 14+6). MPOB_035 **is**
> in the proposed base, but the allocation is on-hold ("do not plate as written") and round 3 is
> deferred to ART, so it will be recomputed regardless. Fix the count in our own notes if it
> matters; do not re-ask. *(2026-10-08: as generated, that v16 protocol cannot be run as
> written, because its layout puts two to four runs in 61 wells; see #1272.)*

> B5 is answered — replicates were co-located to avoid plate-to-plate differences.
>
> **B3c answered 2026-08-05, then REVERSED by the owner 2026-08-06.** The harvest read *"we
> can vary Cobalt in round 3"* / *"keep Nd constant …"* (vary Co, fix Nd = Option A); the
> owner then reversed it: round 3 should **FIX CoCl₂ and VARY Nd** (Option B) — *"but the Nd
> range is very limited due to the arsenazo assay."* So the current round-3 direction is
> CoCl₂ fixed, Nd variable — the direction the deployed Option B design already takes, though
> its Nd span is **not yet** narrowed. Round-3 Nd assay = **arsenazo, not LanM** (owner
> 2026-08-06, #272), so (a) ✅ **Nd-range RESOLVED (owner 2026-08-06, #282): narrow the
> round-3 Nd span to the arsenazo window ~0.1–10 µM** (verbatim *"282 arsenazo ~0.1–10 µM
> for round 3"*) — narrow, not dilute-to-preserve-0–30. Recorded, not applied: v16 is not
> regenerated (owner #259), so the deployed design still carries 0–30 µM; the round-3 RUN
> uses ~0.1–10 µM — and (b) the PQQ–Nd
> interference —
> complexation/precipitation that lowers soluble Nd and biases **any** soluble-Nd assay
> (arsenazo AND LanM), not an arsenazo-specific cross-reactivity LanM would dodge. ✅ **DECIDED
> 2026-08-06 (owner, #275 resolved): KEEP PQQ variable** — disclose the confound and
> detect/quantify it via the assay-independent paired fractionated ICP-MS mass balance on anchors, not
> by fixing PQQ. v16 not regenerated;
> `gap:r2_v16_cocl2_intent_unknown` closes. Verbatim: `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0d.

## 3 · Execution details still missing from the record

| ID | Question | Gap |
|---|---|---|
| **C7** | **A citation for the Nd-phosphate precipitation prior.** We archived the Nd-PQQ one (DOI 10.1002/chem.202002653) so a reviewer can check it; the Nd-phosphate prior was correspondence-only. **✅ Citation found 2026-08-06 — bench no longer needs to supply one.** Primary (microbial-medium context): **Oliva et al. 2024, *Microorganisms* 12(8):1531, DOI 10.3390/microorganisms12081531** — lanthanides show "poor solubility and consequent precipitation at low concentrations in mineral solution, caused by the reaction with phosphate, sulfate, or carbonate ions", reducing bioavailability; reduced phosphate + citrate raises Ln³⁺ solubility ~100× (open access, archivable). Chemistry anchor for the low solubility: **Poitrasson et al. 2004, *Geochim. Cosmochim. Acta* 68(10):2207-2221, DOI 10.1016/j.gca.2003.12.010** (NdPO₄ monazite solubility product). Confirm these are acceptable as the cited prior. | `gap:r2_expert_priors_uncheckable` |


> **C8 is answered (2026-08-05) and removed.** *"the Nd gets precipitated in solution, and we
> see close to 90% precipitation in abiotic conditions. There is bioavailability in the presence
> of the microbe, because microbe is able to increase the solubility of the Nd."* So the abiotic
> control is not stable chemistry-without-biology — it loses **~90%** of Nd to precipitation, and
> the biotic−abiotic difference reflects microbial **solubilisation**, not only uptake. Every
> abiotic-corrected round-2 contrast must be reread in that light.
> `gap:r2_abiotic_controls_precipitate` closes with a number. Verbatim:
> `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0d.

## 4 · Interpretation — your read, not our data

> ✅ **All four answered 2026-08-03 20:12; harvested 2026-08-04.** Verbatim answers and what each
> settles: [`docs/EXPERIMENTALIST_QS_RESOLVED.md`](EXPERIMENTALIST_QS_RESOLVED.md) §0-pre.
>
> - **D2** — `ctrl_media` *"can be used as both a Nd readout and for growth"*, so the within-plate
>   Nd contrast is a comparison the control was designed to support.
> - **D4** — Nd precipitation confirmed, plate adsorption plausible, *"We dont have a number"*. The
>   90%-by-20 h figure cannot be split between uptake and surface loss.
> - **D1** — *"not sure"* on the biology, but two facts volunteered: the Nd data is error-prone, and
>   **there is precipitation in the non-biotic wells**.
> - **D3** — *"not sure"*. Withdrawn rather than re-asked.

## Withdrawn — do not re-ask

| item | why |
|---|---|
| **C9** which biomass axis for the joint figures | **Withdrawn 2026-08-05 as a bench question** — the instrument provenance was already stated (arsenazo = OD600, Biolog = 740 nm). **Now settled on both axes it conflated:** the **standalone** growth readout to report is the **Odin 590 nm** OD (standard plates, not Biolog phenotype plates — 590/740 are both plain OD; #258 resolved), and the **JOINT growth-×-Nd axis** was **resolved 2026-08-06 as the arsenazo plate's own same-well 600 nm** (owner #241; the join was rewritten on observed wells — superseding the momentary "option 2 = Odin 590" lean, which would have crossed instruments). The biomass↔Nd correlation is **biological**, not optical. See `docs/INSTRUMENT_ASSAY_MAP.md`. The last residual (B6 — cross-plate Pareto artifacts carrying 740 nm under `OD600` names) was relabeled Abs740 (#306), so `gap:r2_joint_axis_unconfirmed` is now **CLOSED**. |
| **A5** round-1 working volume | Answered: **600 µL** per well, added after dividing the plate. Withdrawn in v3.6 after being left standing past the answer. Our ~512.5 µL figure was an inference from a plate-division assumption, never a measurement. |
| Arsenazo **calibration** script | Withdrawn in v3.5. We refitted it ourselves from the 48 retained row-B standards; it reproduces the delivered `Nd_uM_remaining` to 5.0×10⁻⁷ µM at t2 and t3 across all 292 sample wells. We had asked on the grounds that it was the one step we could not check — wrong twice over, since we could check it and should have tried first. |
| **Rollup** script | Never needed. Per-condition ordering reproduces from the raw Biolog exports, Spearman ρ = 1.000, n = 69. `gap:r2_external_rollup_pipeline` is closed against the in-repo reimplementation. |

## What is deliberately not asked here

- **Attribution and ORCID** (`gap:missing_operator_attribution`) — an author-level courtesy
  question, better asked directly than buried in a technical list. *(Closed 2026-11-29 on the
  owner's sign-off: the operator is a named agent with the ORCID that `CITATION.cff` records
  ([#1832](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1832)).)*
- **Anything already answered.** Nine questions were answered on 2026-07-27 and more since;
  all of it, with the verbatim wording, is in
  [`docs/EXPERIMENTALIST_QS_RESOLVED.md`](EXPERIMENTALIST_QS_RESOLVED.md). Four of
  those quotes existed in no other file before this restructure, which is why they were
  moved there rather than dropped.
