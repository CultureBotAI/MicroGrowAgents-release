# Design-lineage errata (#1216)

**Purpose.** This page lists the records found to misstate which design each DBTL round
executed, or how a design was made, and says which of them have been corrected.
Tracked text that could change was corrected in the change that added this page. Under the
manuscript-consistency freeze, everything else stays as it is until submission: frozen
entities, files under `frozen_baseline.json` or `provenance/prereg/`, gitignored and
collaborator-delivered files, and builder text covered by the test-pinned manifest digests
(`SEMANTIC_GOLDEN` in `tests/test_provenance_builder_modules.py`). The one exception is the
owner's decision of 2026-10-07, which allowed three descriptive builder corrections before
submission: E1, E4 and part of E5.

On 2026-10-08 the owner extended it to two more record corrections in the same re-pin:
- the records that still stated the refuted 2026-02-23 label swap, namely the
  campaign-index note and the round-1 summary (#1263);
- the rest of E5 (#1264).

These corrections:
- were made on 2026-10-08;
- re-pinned the `campaign_index.yaml` and `round1_manifest.yaml` digests;
- changed no scientific result.

E1 and E5 each say what they leave inconsistent; for both, that is the round-2 manifest
(E2). The remaining post-submission work is tracked in #1238.

Statements added or changed on 2026-10-08 were checked that day: the opening paragraph
above, the E1, E4 and E5 entries in full, E8's note that the first campaign note was
corrected, the condition-ID bullet and the bullet on why round 2 ran its matrix under
"What each round executed", and E2's notes on the unregistered archive and on the block
assignments. Open question 2 and the "What round 2 took from the draft" bullet were changed
on 2026-10-10 from the owner's answer, and checked that day against the bench operator's
2026-03-27 email, the protocol of record (§3.3–3.5) and bench answers C2, 2i and §0e. The
citrate bullet under open question 2 was changed on 2026-10-14 from the owner's decision on
#1355. It was checked that day against the operator's emails of 2026-02-08, 2026-02-11 and
2026-03-27, the owner's emails of 2026-02-09, 2026-02-10 and 2026-04-07, the protocol of
record (§3.3–3.4) and `round1.py` (`act:r1_range_selection`, `act:r1_design_generation`,
`act:r1_wet_lab`). The "What round 2 took from the draft" bullet and the bullet on round 2's
concentrations under open question 2 were changed again on 2026-12-17 (#2072, #2275, #2276, #2278),
from the operator's answers of 2026-12-08 and 2026-12-10. They were checked that day against
§0g (answer 3 and the note on the attached recipe file) and §0h of
[the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md), E12 of this page and
`scripts/adhoc/build_recipe_table_sources_20261208.py`. Every other statement below was
re-checked on 2026-10-07 against the files named. Hashes are full sha256 values.

## What each round executed

| Round | Executed matrix | Methanol bound | Where it is | sha256 |
|---|---|---|---|---|
| 1 | v10, generated 2026-01-30 | 15–150 mM | `data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/design_matrix_v10.csv` | `c49ec395036e2be8832c74741bc479a4229817d594412b44153ebfea97e19b1e` |
| 2 | the 2026-01-29 matrix | 15–500 mM; 45 of the 69 conditions are above 150 mM | member `plate_designs_v10_maxprooptblock_long/design_matrix_v10.csv` of the repository-root archive `MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz` | `19702c939e135e508159ee87eb7f81cef4f52564d70b108c91fdb33df99e43be` |

- The round-1 file re-serialises the matching member of
  `MP_latinhypercube_v10_maxprooptblock_long_20260130.tar.gz`: same values to 1e-14, with
  different float formatting. The round-1 plate files match it
  (`tests/test_v10_design_matrix_authority.py`).
- The round-2 matrix is byte-identical to `design_matrix_v9.csv` in
  `MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz`, the archive
  `scripts/generate_v9_maxpro_design_long.py` writes. The round-2 condition table
  (`ent:r2_condition_rollup`, sha256
  `0b89761201418874b88f469d7b919db0238be157b1155162af0760bc00d6b0b6`) equals it row for row:
  matrix row *k* is condition `MPOB_k`, zero-padded. The largest difference is 5×10⁻⁸ mM,
  which is the table's rounding.
- Neither matrix file carries condition IDs: in each round, row *k* is condition `MPOB_k`
  (`MPOB_001`–`MPOB_069`). Their factor declarations differ only in the methanol
  maximum: the archive's `factors_v10.json`
  (`a8535a9ee8673f0163001afd17e84b21ae303b4838d60715fc1bbd26ff358792`) declares 500 mM,
  and round 1's
  (`09a895fc76eb5556fb4758beff339cbd59efe61b399b911139c200129ec85bee`) declares 150 mM.
- **Why round 2 ran it: not by design.**
  - **The operator's account:** on 2026-10-08 the round-2 operator said that round 2 repeated
    round 1's design, with only the Nd dose changed. The answer is recorded verbatim in
    [the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md), §0e (#1302).
  - **The records:** round 2 in fact ran the 2026-01-29 matrix.
  - *Inference:* the substitution was unintended.

The archive binding used by the corrected coverage figure is described in
[the delivered-coverage record](V10_DELIVERED_COVERAGE.md).

### How the round-2 matrix relates to v9 and v10 (added 2026-10-09)

*Checked 2026-10-09 against the archives at the root of the maintainer checkout and the notes
named below (#1328). The "What round 2 took from the draft" bullet was changed on 2026-10-10
(open question 2), and again on 2026-12-17 from the operator's answers of 2026-12-08 and
2026-12-10 (#2072).*

All four packages below came from MGA's MaxPro design agent. The tracked v9 and v10
generators use the same settings:
- seed 42;
- 69 conditions × 4 replicates;
- a 20× Sobol candidate pool and a sample size of 400;
- the same medium-constraint filter.

The v10 script entered git only on 2026-02-06, in its final form, so the drafts' settings are
inferred from their identical outputs. Computing a matrix involves no language model. The
range and medium changes between packages were human decisions; the 2026-01-30 note says "based
on user feedback".

| | v9 | v10, 2026-01-28 | v10 draft, 2026-01-29 | v10 final, 2026-01-30 |
|---|---|---|---|---|
| Archive sha256 | `70d9fc44ea5f6753e49e358b22a001acb8f33c4b2dceef67b4493fd8bd2e76ca` | `6a2737d2563d19ecce179bb00497b328f53365e8bca64c2de90d6138227387b5` | `d7e681d372f6cd96b4b88a13b160160a32faa496c97f5bf3c8907fded0f12d8e` | `894cad96f238c862ff1b6a39ef2a1df23384f30936a4a738f1ab7f6bebe003a1` |
| Methanol range | 15–500 mM | 15–500 mM | 15–500 mM | 15–150 mM |
| Other five factor ranges | same in all four: phosphate 0.5–50 mM, (NH₄)₂SO₄ 1–100 mM, CoCl₂ 0.2–100 µM, succinate 0.4–150 mM, PQQ 50–5000 nM | | | |
| Controls in the design | none (276 wells) | four control types at fixed positions | 4 `ctrl_media` per plate (288 wells) | as the draft |
| Declared fixed background | none listed (base given only as `MP_medium`) | declared | MgSO₄ 1 mM, FeSO₄ 10 µM, trace metals, **biotin and thiamin**; no CaCl₂ or citrate | as the draft, but **vitamins excluded** |
| Design matrix sha256 | `19702c939e135e508159ee87eb7f81cef4f52564d70b108c91fdb33df99e43be` | same as v9 | same as v9 | `3f52a265c2e0fb51eb6a5c1cecf15e7cdb0fb1c73a36e3ea70bdcba3ee0d145e` |
| Run in | — | — | round 2 | round 1 |

What this means:
- **Which package round 2 ran.** The registered delivered-design archive
  (`ent:r2_delivered_design_archive`) binds round 2 to the 2026-01-29 draft. The matrix hash
  alone cannot choose between v9, the 01-28 package and the 01-29 draft, because all three hold
  the same 69 points. They hold the same points because every design input was the same.
  "Byte-identical to v9" above is true of the matrix file, not of the package.
- **Draft vs final, the design round 2 ran vs the one round 1 ran.** Two declared changes:
  methanol's maximum, from 500 to 150 mM, and the removal of biotin and thiamin from the fixed
  background (`notes/V10_UPDATES_COMPLETE_2026-01-30.md`).
  - Narrowing methanol changed the candidate pool, so MaxPro chose different points.
  - No condition shares any factor level with its same-ID counterpart. Across IDs, four
    conditions share all five non-methanol levels (E8).
- **Why methanol was cut.** `notes/V10_MINIMAL_MEDIUM_UPDATE.md` gives four reasons:
  physiological relevance; osmolarity, since 500 mM contributes 500 mOsm; more valid candidates;
  and finer resolution. No owner decision record exists.
- **Well positions.** Both v10 packages randomise them, but their experimental wells collide on
  every plate (#1272).
- **The MaxPro criterion (0.6651 for the first three, 0.9615 for the final)** is lower-is-better,
  and it is computed on raw concentrations. So values from designs with different methanol bounds
  are not comparable (#1286).
- **What round 2 took from the draft.** It took the condition matrix. The plates followed the
  operator's own layout, 4 plates with 340 assigned wells. It did not take the draft's declared
  background: on 2026-10-10 the owner confirmed that both rounds used the same base
  ingredients, without vitamins. Round 2's Nd dose was 15 µM against round 1's 2 µM. For
  PIPES, MgCl₂ and the trace metals other than cobalt, its concentrations are on record by
  reference to the published MP recipe, from the operator's answer of 2026-12-08; the base
  held no cobalt (answer of 2026-12-10). The answer does not name citrate; the recipe's
  trace-metal stock contains it, and it is read as following the recipe with the trace
  metals. See open unknown 2 below, and E12 for the recipe file's levels. *(Reworded
  2026-12-17, #2072: this said round 2's other concentrations were not recorded.)*
- **Stale memos.** The final archive's `DESIGN_CRITERIA_v10.md` still lists methanol up to 500 mM
  (see E3) and still lists the vitamins as fixed.

## Errata

### E1. The campaign note said round 2 reused the round-1 matrix (corrected)

- **Where:** the last `cross_round_notes` entry in
  `src/microgrowagents/provenance/builder/orchestrator.py`. It is copied into the locally
  built `data/provenance/campaign_index.yaml`.
- **What was wrong:** the note said round 2 reused the round-1 v10 design matrix
  unchanged, so that `MPOB_*` IDs named the same formulations in both rounds. The table
  above shows this is false, and the first note in the same list already said that no
  designed condition matched round 1.
- **Corrected 2026-10-08** (#1238, by the owner's decision of 2026-10-07 under the
  freeze):
  - The last note now says which matrix each round executed. Round 1 executed the v10
    matrix generated 2026-01-30 (`ent:r1_design_matrix`, 150 mM methanol bound). Round 2
    executed the 2026-01-29 matrix (500 mM bound), the `design_matrix_v10.csv` member of
    `ent:r2_delivered_design_archive`, which is byte-identical to `design_matrix_v9.csv`
    in `MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz`. The note adds that
    neither matrix file carries condition IDs: in each round, row *k* is condition
    `MPOB_k`, so the same `MPOB_*` ID names a different formulation in each round.
  - The first note said "zero designed conditions match round 1"; it now says that no
    designed condition matches its same-ID round-1 counterpart (E8).
  - The `campaign_index.yaml` entry of `SEMANTIC_GOLDEN` was re-pinned. A locally built
    `data/provenance/campaign_index.yaml` keeps the old notes until the next
    `just build-provenance-manifest`.
- **Still inconsistent (E2, deferred):** the round-2 manifest still points
  `act:r2_design_adoption` and `act:r2_wet_lab` at `ent:r2_design_matrix`, the round-1
  matrix. Until E2 is corrected, the campaign index and the round-2 manifest disagree about
  round 2's design. The last note ends with a pointer to E2 that says so.

### E2. Round-2 lineage entities hold the round-1 files

- **Entities.** All of these are frozen, and all point into the round-1 directory
  `data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/`:
  - `ent:r2_design_matrix` is the round-1 matrix (150 mM). Its `frozen_baseline.json`
    rationale says it was carried over from DBTL1.
  - `ent:r2_design_factor_ranges` is round 1's `factors_v10.json` (150 mM).
  - `ent:r2_design_candidate_points` is round 1's pool
    (`1205b5bcc58c502f81e547a53a365303222d4542438db5671dd58fb08f6e037e`). The 2026-01-29
    archive holds a different pool
    (`664a5c003d16fe3c32c0b68b7890cc7094313af00b263d17901b4e65d1e126c6`).
  - `ent:r2_design_block_assignments`
    (`c788dac511faadfb67b5bc151d5be3500ee7640a99516da5f7c0648749b5a6cb`) is byte-identical
    in both archives. Its location and lineage are wrong, and it records the design's
    layout, which neither round executed: it spreads each designed condition's four
    replicates over the three plates (2, 1 and 1; its blocks are the plates), but both
    rounds put all four on one plate (the round-1 plate files; answers C3 and 7e in
    [the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md)). Its Well column also
    carries the generator's well collisions (71 of its 197 plate-wells hold more than one
    run; #1272).
  - The rationale of each of the last three says honestly that it is a round-1 input to
    the superseded coverage renderer. `ent:r2_design_matrix` is the one whose use makes
    round 2 look as if it ran the round-1 design.
- **Activities.**
  - `act:r2_design_adoption` and `act:r2_wet_lab` use `ent:r2_design_matrix`, so the
    record says round 2 adopted and executed the 150 mM matrix.
  - The superseded `act:r2_design_coverage_delivered` used all four entities.
  - Six more cite `ent:r2_design_matrix` even though their replay scripts read no design
    file: `act:r2_precipitation_model`, `act:r2_det_md_ablation`,
    `act:r2_det_md_ablation_chemical_identity`, `act:r2_held_out_benchmark`,
    `act:r2_held_out_benchmark_590` and `act:r2_48well_reproduction`.
  - Only `act:r2_design_coverage_matched_20260129` uses the 2026-01-29 archive
    (`ent:r2_delivered_design_archive`).
- **Wording in the same builder.**
  - `act:r2_design_adoption` is labelled as adopting the v10 design "with minor
    adjustments".
  - Its recorded human decision reads "Repeat the v10 condition set". That form escapes
    the retired-phrasing rule, which needs "repeat of".
  - Two round-2 statements say no condition matches round 1 on any factor without the
    same-ID scope of E8. They are in the confidence basis of `claim:r2_modality_drift`
    and in the round summary.
- **Unregistered archive.** The campaign note and this page name
  `MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz`, whose `design_matrix_v9.csv`
  is byte-identical to the round-2 matrix, but no manifest or `frozen_baseline.json` entry
  registers that archive. The E2 correction should register it, or cite its member's
  sha256 (the round-2 row of the table above), beside `ent:r2_delivered_design_archive`.
- **Why it is not corrected here:** the entities are frozen and baselined, and every
  change listed above moves the round-2 `SEMANTIC_GOLDEN`.

### E3. The round-1 design memo states the wrong methanol bound

- **The memo.** `scripts/generate_v10_maxpro_design_long.py` writes
  `DESIGN_CRITERIA_v10.md` from a hard-coded table whose Methanol row reads 15 to 500 mM.
  The factor list the script optimises over stops at 150 mM.
- **The frozen record.** The frozen `ent:r1_design_criteria`
  (`d6a88e8d4aa7e0b1e1d0892f767fa3f1b26a1a5082d24508f789b25924570887`) therefore misstates
  round 1's bound. It is recorded as an output of the human range-selection step
  `act:r1_range_selection`, beside `ent:r1_factor_ranges`, which correctly declares
  150 mM. Round 1's executed methanol runs from 15.83 to 149.28 mM. The memo in the
  2026-01-29 archive has the same table, and for that design 500 mM is correct.
- **The prereg reference.** `provenance/prereg/reference_v1.json` copies its
  `historical_declared_ranges_mM` from that frozen memo: its `historical_range_source` is
  the memo, with the sha256 above. Its Methanol range [15, 500] matches round 2's declared
  bound only by coincidence. The other five ranges are the same in both rounds.
- **Why it is not corrected here:** the memo is a frozen entity and `reference_v1.json` is
  a prereg file. The generator's template is round-1 design code, so under the freeze it
  waits for the re-pointing too.

### E4. The round-1 replay labelled the seeds wrongly (corrected)

- **Wrong label.** `act:r1_design_generation` recorded seed 142 as `candidate_point_draw`,
  "applied to candidate generation".
- **What the code does.** Seed 42 (`SEED`) seeds the scrambled Sobol pool
  (`CandidateSetGenerator.generate_sobol`) and the exchange optimiser's initial design.
  `SEED + 100` = 142 seeds only `assign_randomized_wells`, which places the experimental
  wells of the protocol's layout; seed 42 places its control wells. The bench never used
  that layout (E5).
- **The other seed entry** (`control_well_placement` = 42) was right, but it is not the
  only use of 42.
- **Corrected 2026-10-08** (#1238, by the owner's decision of 2026-10-07 under the
  freeze):
  - The replay now lists four seeds: `sobol_candidate_pool`, `exchange_optimiser` and
    `control_well_placement` at 42, and `experimental_well_positions` at 142. The last
    name says that 142 does not place the controls.
  - `control_well_placement` chooses four `ctrl_media` positions, which the generated
    layout uses on each of its three plates: 12 wells in all (`control_mapping_v10.csv`).
    The bench did not use these positions either: the executed plate files
    (`plate{1,2,3}.tsv`) put the `ctrl_media` wells at A1–D1 on each plate, and the seed
    note says so.
  - The exchange optimiser's stochastic candidate sampling continues the stream seeded
    for its initial design, so 42 drives the whole optimisation, not only its start.
  - The replay command, its outputs and its tolerances are unchanged. The
    `round1_manifest.yaml` entry of `SEMANTIC_GOLDEN` was re-pinned.

### E5. The round-1 wet-lab activity cited the wrong input (corrected)

- **Recorded input.** `act:r1_wet_lab` used `ent:r1_pipetting_protocol` (the generated
  `pipetting_protocol_v10.csv`) and `ent:r1_stock_solutions`.
- **What the bench used.** The operator discarded the generated protocol and built
  Hamilton Vantage files from the concentration design (answer 4-bis in
  [the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md)). The executed layout in
  `plate{1,2,3}.tsv` agrees with the protocol on only 4 of 288 plate, well and condition
  assignments.
- **Corrected 2026-10-08** (#1238 and #1264, by the owner's decisions of 2026-10-07 and
  2026-10-08 under the freeze):
  - `act:r1_wet_lab` uses `ent:r1_design_matrix` instead of `ent:r1_pipetting_protocol`.
  - `act:r1_design_generation`'s description no longer calls the generated protocol the
    bench's: it says the run writes `pipetting_protocol_v10.csv` and that the bench did
    not use it.
  - `ent:r1_pipetting_protocol` remains an output of `act:r1_design_generation` and an
    input of `act:r1_label_correction`.
  - `act:r1_wet_lab` no longer cites `ent:r1_stock_solutions` (#1264, by the owner's
    decision of 2026-10-08). That entity is the generator's `stock_solutions_v10.tsv`:
    414 per-level 10× recipes, 69 per factor. They are not the high and low stocks that
    the protocol of record (`ent:r1_protocol_docx`, sections 3.1–3.2 and 5.2) describes:
    one high stock per component, low stocks diluted from them, on Hamilton source plates
    S1 and S4.
    `act:r1_wet_lab` links that protocol as `wet_lab.protocol_ref`.
  - The `round1_manifest.yaml` entry of `SEMANTIC_GOLDEN` was re-pinned.
- **Still inconsistent:** round 2 is not corrected. The round-2 manifest still points
  `act:r2_design_adoption` and `act:r2_wet_lab` at `ent:r2_design_matrix`, the round-1
  matrix (E2, deferred).

### E6. Round-1 sheets with transposed columns are still present

- **The files.** These are in the gitignored round-1 results directory
  `data/experimental/plate_designs_v10_maxprooptblock_long__results/`:
  - `Sheet1.tsv`;
  - `Sheet2.tsv`, byte-identical to `Sheet2_CORRECTED.tsv`;
  - `pipetting_protocol_v10.tsv`.

  All three swap Methanol and Succinate for all 70 conditions, `ctrl_media` included. The
  comparison is against `plate{1,2,3}.tsv` and every sheet of the frozen workbook
  `BER_CMM_results_v1.xlsx`.
- **Origin.** The 2026-02-23 column swap was never reverted in these three files:
  - their archives `*_INCORRECT_LABELS_20260223_121908.tsv` match the plate files for all
    70 conditions;
  - the generator's own `pipetting_protocol_v10.csv` matches too, both in the design
    directory and in the 2026-01-30 archive.

  The transposition is therefore not a property of the generated protocol.
- **Local records that are out of date:**
  - `README_FACTOR_IDENTITY.md` names only the protocol as transposed.
  - `data/experimental/control_media_metadata.json` names `Sheet2.tsv` as its raw data
    source. Its composition values are right: they match the plate files and the MP_plus
    recipe.

  No tracked code reads `Sheet1.tsv` or `Sheet2.tsv`. Only
  `scripts/compare_plate_vs_protocol.py` reads `pipetting_protocol_v10.tsv`, and its report
  warns readers not to take factor levels from that file.
- **Corrected here:** the tracked notes `notes/DATA_CORRECTION_FINAL_SUMMARY.md` and
  `notes/CONTROL_MEDIA_COMPOSITION.md`. The first claimed the three files were not archived
  and already correct; the second named `Sheet2.tsv` as the raw data.

### E7. The stale "repeat" description

- **Corrected here.**
  - The README's round-2 summary previously read "Repeat of v10 with minor recipe
    adjustments".
  - The retired-phrasing rule `v10_repeat` now catches that form and the round-1 variant.
  - The README's campaign summary and STATUS's quick summary previously said that both
    rounds executed the v10 design. The rule `round2_is_a_design_repeat` now catches
    both forms.
- **Not changed:** the gitignored `data/experimental/README.md`. Round 2 is not a repeat,
  but that file still says "Repeat of round 1 with minor recipe adjustments". The
  builder wording is under E2.

### E8. "No condition matches round 1" holds only for like IDs

- **The finding.** Compared ID by ID, no round-2 condition shares any factor level with
  its round-1 counterpart. Across IDs, four round-2 conditions carry all five
  non-methanol levels of a round-1 condition and differ only in methanol:

  | Round 2 | Round 1 |
  |---|---|
  | `MPOB_008` | `MPOB_015` |
  | `MPOB_043` | `MPOB_004` |
  | `MPOB_059` | `MPOB_012` |
  | `MPOB_061` | `MPOB_059` |

  The comparison uses the executed tables and allows for the condition table's rounding.
  This fits both designs drawing on the same seed-42 scrambled Sobol sequence, scaled to
  different methanol bounds and then constraint-filtered. The two archived pools are
  different files: round 1's holds 1,402 candidates and the 2026-01-29 pool 1,147. They
  share 865 candidates on the five non-methanol factors. For each of those, and for each
  pair above, (methanol − 15)/135 in round 1 equals (methanol − 15)/485 in round 2.
- **Corrected here:** `README.md`, `STATUS.md` and the rationale of the retired-phrasing
  rule `modality_drift_attribution`. The first `cross_round_notes` entry was corrected on
  2026-10-08 (E1).
- **Not changed:**
  - the `comparability_note` of `mod:r2_growth_740` in
    `src/microgrowagents/schema/measurement_modalities.yaml`, which the round manifests
    embed verbatim, so changing it moves the round-2 `SEMANTIC_GOLDEN`;
  - the round-2 statements under E2;
  - the report text that `scripts/compare_round1_vs_round2.py` emits. Under the freeze,
    analysis-code output waits.

### E9. Design-type labels

- **Corrected here:**
  - `docs/DESIGN_DIRECTORY_PROVENANCE.md` and the deposit note generated by
    `scripts/write_design_dir_readme.py` said the v10 directory holds the design behind
    both rounds, and called the selection optimal blocking. The reported generators take
    the unblocked `"generate design"` path. Only v7 and v8 use the blocked optimiser.
  - `notes/CONTROL_MEDIA_COMPOSITION.md` called the design Latin hypercube sampling.
  - `README.md` and `STATUS.md` called the v10 design, and STATUS also the v16 design,
    "MaxPro+OptBlock". The name stays where it means the generator or the agent, which
    can run the blocked optimiser.
- **Not changed:**
  - `data/experimental/control_media_metadata.json`, which gives the design type as
    Latin Hypercube Sampling;
  - the frozen protocol `ent:r1_protocol_docx`
    (`56ee935766dc705f33df81faa2bf869bd118bb5e2d8c4021191b259c340f3f00`), which calls the
    design LHS and labels its plate maps "LHS Design #1" to "#3";
  - a copy of the deposit note written before this change, for example
    `data/designs/MP_latinhypercube/README.md`. It now fails
    `scripts/write_design_dir_readme.py --check`. Regenerate it in staging, as
    [the deposit procedure](ZENODO_DEPOSIT.md) requires.

### E10. Errors in pinned collaborator files

These files are pinned in `round2_primary_data_manifest.json`. That manifest's
recovery-group `errata` field is the existing mechanism for delivered files (#683), but
adding entries means regenerating the pinned manifest, so they are listed here instead:

| Delivered file | What it says | What the data show |
|---|---|---|
| `plate_designs_v10_maxprooptblock_long__round2_results/README.md` | row B and a few wells are unused on each plate | `well_assignment.xlsx` (`ent:r2_well_assignment`) assigns all 48 row-B wells, 12 per plate, to the four Nd calibration standards; the arsenazo README says the same |
| `plate_designs_v10_maxprooptblock_long__round2_results_asezuran/README.md` | the designed IDs are `MPOB_005`–`MPOB_089` (69 unique) | the delivered tables use `MPOB_001`–`MPOB_069` |
| `plate_designs_v10_maxprooptblock_long__round2_results_asezuran/analysis_brief.md` | 89 unique formulations, in 3–4 replicates | 69 formulations with 4 replicates each; the brief is right that no formulation spans two plates |

All three files are under `data/experimental/`.

### E11. The Det-MD round-2 design table

- **Corrected here:** `find_round2_design_table()` in
  `scripts/ablation/det_md_baseline.py` named `design_matrix_v10_CORRECTED.csv` as the
  round-2 design table. That file is the round-1 matrix with Methanol and Succinate
  swapped, and it matches no measured data. The function now names the round-2 condition
  table. It is metadata only: it fills `design_table_meta` in `RESULTS.json`, and no
  metric, factor selection or figure reads it.
- **Not changed:** both archived Det-MD `RESULTS.json` files still record the old path,
  under `outputs/ablation_det_md/` and `outputs/ablation_det_md_chemical_identity/`.

### E12. The January Latin-hypercube summaries state a base medium the bench did not use (#2033)

Two tracked summaries, dated 2026-01-12 and 2026-01-15, list eleven fixed components for the
nine-variable Latin-hypercube design of January 2026:
`src/microgrowagents/data/designs/MP_latinhypercube/FINAL_SUMMARY.md` and
`src/microgrowagents/data/designs/MP_latinhypercube/plate_designs/DESIGN_SUMMARY.md`.
The two agree with each other. Seven of their levels differ from the recipe the operator
sent on 2026-12-08, not only PIPES, which is what #2033 was filed for.

| Component | The two summaries | The recipe file (stock, dilution) | Same |
|---|---|---|---|
| PIPES | 20 mM | 30 mM (300 mM, 10X) | no |
| MgCl₂·6H₂O | 0.5 mM | 0.5 mM (2 M, 4000X) | yes |
| CaCl₂·2H₂O | 0 | 20 µM (2 M, 100,000X) | see below |
| ZnSO₄·7H₂O | 5 µM | 1.2 µM (1.2 mM, 1000X) | no |
| MnCl₂·4H₂O | 2 µM | 1.0 µM (1.0 mM, 1000X) | no |
| FeSO₄·7H₂O | 8 µM | 18 µM (18 mM, 1000X) | no |
| (NH₄)₆Mo₇O₂₄·4H₂O | 0.05 µM | 2 µM (2 mM, 1000X) | no |
| CuSO₄·5H₂O | 0.5 µM | 1 µM (1 mM, 1000X) | no |
| Na₂WO₄·2H₂O | 0.05 µM | 0.33 µM (0.33 mM, 1000X) | no |
| Thiamin·HCl | 0.5 µM | not listed | |
| Biotin | 0.05 µM | not listed | |

The recipe file also lists sodium citrate (45.53 µM), CoCl₂·6H₂O (2 µM), K₂HPO₄·3H₂O
(1.45 mM), NaH₂PO₄·H₂O (1.8769 mM) and (NH₄)₂SO₄ (8 mM). Phosphate, ammonium sulfate and
cobalt are design factors in both executed matrices, so their recipe levels are not the
levels of a screen well.
*For cobalt, answered 2026-12-10 and 2026-12-11 ([§0h](EXPERIMENTALIST_QS_RESOLVED.md)):
the trace-metal stock held no CoCl₂ in round 1, in the round-2 screen media and in MP_plus
and the five MPOB media of the 48-well plate, so the CoCl₂ meant for those wells is the
designed addition alone, with nothing from the base stock (a recipe, not a measured
concentration; open unknown 3). The published-MP wells of the 48-well plate had no CaCl₂
and CoCl₂ "as published", read as the recipe's 2 µM.*
*Completed 2026-12-22 (§0h, the reply of 2026-12-22): the operator answered that those wells
held 3.33 mM phosphate — the recipe's total, with the 30 of a table sent on 2026-12-16
withdrawn as a typo — and that the rest of their medium was the same as the published recipe.
So the recipe's levels apply to those wells too, with the two exceptions just named. The
lanthanide and the vitamins are not covered: the recipe page does not list them.*

- **What the bench used.** The operator's answer of 2026-12-08 says PIPES, MgCl₂ and the
  trace metals of the round-2 screen media were at the concentrations of the published MP
  recipe and that no CaCl₂ was added
  ([section 0g](EXPERIMENTALIST_QS_RESOLVED.md), answer 3). On CaCl₂ the summaries and the
  answer agree, and the recipe file's 20 µM is the published medium's level.
  *Qualified 2026-12-10 (section 0h): the base trace metals held no CoCl₂, so cobalt is an
  exception to "at the concentrations of the published MP recipe". On 2026-12-11 the
  operator put MP_plus and the five MPOB media of the 48-well plate on the same base
  (section 0h, answer 6).*
- **The recipe file.** One page headed "Table S1: Recipe for MP Medium", sha256
  `2bc3f1e3c875b12cda1313c7a2fd4e0e96e9502f7be9779c1a6519a5ec2698ad`, kept outside the
  repository. It was sent without comment. That it is the recipe the answer meant is an
  inference from its heading. It lists no carbon source and no lanthanide.
- **Why the files differ.** They describe different things. The summaries belong to a
  nine-variable design generated in mid-January 2026. Neither round executed it: the table under "What each
  round executed" names the matrices that were run, and both have six factors. The
  summaries' fixed levels are that design's own statement, and no record shows a medium
  made to them. The 30 mM of [`MP_MEDIUM_COMPARISON_REPORT.md`](MP_MEDIUM_COMPARISON_REPORT.md)
  is the bench protocol's value and matches the recipe file.
- **The v10 generator states a third base.** `scripts/generate_v10_maxpro_design_long.py`
  lists as fixed MgSO₄·7H₂O at 1 mM, FeSO₄·7H₂O at 10 µM and trace elements at "MP
  standard", and excludes citrate and CaCl₂. It names the vitamins both as excluded and as
  "MP standard". The operator's answer differs from that list in the magnesium salt and
  its level, in iron, and in citrate, which the recipe's trace-metal stock contains. The
  answer is the record of what was made. The generator's list is a design statement, and
  the script is not changed.
- **A table of what is on record per medium** is written by
  `scripts/adhoc/build_recipe_table_sources_20261208.py`:
  one row per medium and component for published MP, the control and the five media of
  the 48-well follow-up, each with its source. It checks the delivered levels against the
  executed matrix, and a cell without a record says so. Updated 2026-12-11 for the
  operator's answers in section 0h: the base of MP_plus and the five MPOB media is on record, and the
  published-MP wells carry methanol, CaCl₂ and CoCl₂ from those answers.
- **Not changed:** both summaries. Each is pinned by hash in about twenty tracked records,
  among them preregistration protocol manifests, so they keep their bytes and are
  annotated here.
- **Effect on results:** none found. No script, test or package module reads either
  summary. The executed matrices hold the six factors only (total phosphate, (NH₄)₂SO₄,
  CoCl₂, succinate, methanol, PQQ), so no analysis has a fixed component as a variable.

## Open unknowns that need the experimentalists

Question 3 is not recorded anywhere in the repository or in the delivered files. The
operator answered question 1 in part on 2026-12-10 (and on 2026-12-11 asked whether the
rest is needed), and the owner answered question 2 on 2026-10-10. Under the
freeze they are not added to the gap store, because a new gap changes the counts that the
generated registers report. Nor are they added to
[the bench-question mirror](Qs_FOR_EXPERIMENTALISTS.md), whose authoritative copy is the
published document.

1. **The round-2 well randomisation.** `well_assignment.xlsx` records the layout that was
   used, but nothing records how it was produced: whether it was randomised, and by what
   procedure, tool or seed. Answer 7e explains why replicates share a plate, not how wells
   were assigned.

   *Answered in part 2026-12-10 ([§0h](EXPERIMENTALIST_QS_RESOLVED.md)): the operator
   wrote that the wells were "assigned at random using claude code and python code". No
   script, seed or session record of it is held, so the assignment cannot be rerun or
   checked, and whether it was restricted (for example within a plate) is not stated.*

   *2026-12-11 ([§0h](EXPERIMENTALIST_QS_RESOLVED.md), answer 8): asked for the script and
   seed, the operator asked whether they are needed. The layout itself is consistent with
   whole media assigned to plates and wells shuffled within each plate around Nd standards
   placed in row B; §0h gives the check and what it cannot show.*
2. **Round 2's fixed background medium (answered 2026-10-10).** The background is the
   components held constant while the six factors varied. On 2026-10-10 the owner confirmed
   that every designed medium and `ctrl_media` on both rounds' screening plates had the same
   base ingredients: what the owner calls the "MP_plus ingredients" (not the MP-Nd-10 base
   named in the DBTL0 record), namely PIPES buffer, MgCl₂, the trace metals, citrate and
   NdCl₃, with no vitamins. The owner confirmed the ingredients, not their concentrations.
   - **Round 1's concentrations** are in the protocol of record (`ent:r1_protocol_docx`,
     §3.3–3.5): PIPES 30 mM (pH 6.75), MgCl₂ 0.5 mM, NdCl₃ 2 µM, ZnSO₄ 1.2 µM, MnCl₂
     1 µM, FeSO₄ 18 µM, (NH₄)₆Mo₇O₂₄ 2 µM, CuSO₄ 1 µM, Na₂WO₄ 0.33 µM and citrate
     45.5 µM (45.5 mM in the 1000× metal stock). `docs/MP_MEDIUM_COMPARISON_REPORT.md`
     transcribes them. The bench operator confirmed the same values by email on 2026-03-27,
     with citrate at 45.6 µM. Neither source lists a vitamin, and the owner confirmed there
     were none.
   - **Round 2's Nd dose was 15 µM**, not round 1's 2 µM (bench answers C2 and 2i, and §0e
     of [the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md)). For PIPES, MgCl₂,
     the trace metals other than cobalt and, on the reading given below, citrate, round 2's
     concentrations are on record by reference to a recipe, not as levels stated for round 2.
     The operator
     answered that PIPES, MgCl₂ and the trace metals were at the concentrations of "the
     reported MP media", which is read as the published MP recipe, and that no CaCl₂ was
     added ([§0g](EXPERIMENTALIST_QS_RESOLVED.md), answer 3, relayed 2026-12-08); and that
     "the base metal doesn't have CoCl2" ([§0h](EXPERIMENTALIST_QS_RESOLVED.md),
     2026-12-10), which §0h reads as the screen media's trace-metal stock holding no
     cobalt. A one-page recipe for MP medium came with the email reply and is kept outside
     the repository; §0g says why it is taken to be the recipe the answer means. Erratum
     E12 tabulates that file's levels, and
     `scripts/adhoc/build_recipe_table_sources_20261208.py` writes them out per medium. No
     delivered data file and no builder record gives round 2's base concentrations. The
     answer names PIPES, MgCl₂ and the trace metals. It does not name citrate: the recipe
     file's trace-metal stock contains citrate, so citrate is read as following the recipe
     with the trace metals, which is the reading the helper applies and labels as such.
     That the base held citrate at all, and no vitamins, rests on the owner's confirmation
     above and on the decision recorded under #1355 below.
     *(Reworded 2026-12-17, #2072. This bullet said that no record gave these
     concentrations, the bench answers included, and that the shared base rested on the
     owner's confirmation alone.)*
   - Round 2 therefore did not use the 2026-01-29 draft's declared background (MgSO₄ 1 mM,
     FeSO₄ 10 µM, trace metals, biotin and thiamin; no citrate).
   - The base also differs from the template in round 1's design record
     (`act:r1_design_generation`: 1 mM MgSO4·7H2O, 0.01 mM FeSO4·7H2O and MP trace
     elements). Both design memos carry the generator's hard-coded version of that
     template, which also lists biotin and thiamin (see "Stale memos"). The record gives the
     designed template; the protocol and the answers give the medium the bench made.
   - **The bench base deviated from a reviewed design decision (#1355).**
     `act:r1_range_selection` records a reviewed and accepted decision to exclude citrate,
     because it chelates lanthanides and would confound the Nd readout. The design left it
     out of the medium altogether, not only out of the varied factors:
     `act:r1_design_generation` lists citrate among its excluded components and not among
     the fixed ones, and keeping it at a reduced concentration is a rejected alternative.
     The bench put it back:
     - on 2026-02-08 the operator wrote that the metal stock would not dissolve, and that
       citrate had been added to keep it in solution;
     - the owner accepted the addition on 2026-02-09, and on 2026-02-10 asked for it to be
       treated as a fixed ingredient;
     - on 2026-02-11 the operator sent the protocol used, a document with the same title,
       date (2026-02-07) and §3.3 citrate row as the protocol of record (45.5 mM citrate in
       the 1000× metal stock), and gave the final concentration as 45.6 µM, confirmed again
       on 2026-03-27.

     *Resolved 2026-10-14 (owner, #1355): a bench deviation from the design, not an error in
     either record. The design records describe the design and stay as they are; the
     protocol describes what the bench made. Round 2 kept the citrate: the owner wrote on
     2026-04-07 that it would not change for the repeat, and the owner's 2026-10-10 answer
     above lists it. No record states round 3's base. `act:r1_wet_lab` does not yet list the
     addition among its deviations. It is added after submission, because `round1.py` is
     frozen.*
3. **Measured concentrations, for either round.** Both rounds record targets only. Answer
   1a confirms that round 2's table holds targets. Round 1's plate files carry the design
   levels from which the operator built the Hamilton files. Neither round has a measurement
   of the concentrations in the wells. The operator's Hamilton Vantage files for either
   round are not in this checkout's `data/` or `outputs/`.

## What does not depend on these records

Analyses that take factor levels from the executed tables are not affected by E2 to E6.
For round 1 that table is `plate{1,2,3}.tsv`; for round 2 it is `ent:r2_condition_rollup`.
The mis-linked entities are lineage records, and no analysis takes factor levels from the
transposed sheets. The superseded coverage figure, which did read the round-1 files, was
replaced under #929.
