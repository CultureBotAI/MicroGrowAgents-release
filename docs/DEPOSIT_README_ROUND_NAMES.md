# Deposit README: round names and operator folders

This page prepares the round-name section of the deposit README. It has two parts:

- **Part A is the text to paste.** It is written for a public reader.
- **Part B is for the README's author and is not for publication.** It holds the evidence,
  the dates, the limits and four corrections.

The cross-scheme map of round names, with the operator's own words, stays in §0e of
[the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md). That section owns the map;
this page owns only the README wording derived from it.

## Part A. Text for the deposit README

> ### Round names
>
> The paper, the files in this deposit and the laboratory's folder names count the rounds
> differently. Read a round label together with its scheme.
>
> | The paper | Laboratory folder name | What it was |
> | --- | --- | --- |
> | Round 0 (DBTL0) | none | Design of the MP_plus medium. No cultivation. |
> | Round 1 (DBTL1) | `dbtl0` | First cultivation round. |
> | Round 2 (DBTL2) | `dbtl1` | Second cultivation round. |
>
> The laboratory's folder number is one lower than the paper's round number for the same
> cultivation.
>
> Labels you will meet inside the files:
>
> - **"DBTL2" in the Round-2 folders.** The README files in
>   `plate_designs_v10_maxprooptblock_long__round2_results/` and
>   `plate_designs_v10_maxprooptblock_long__round2_results_asezuran/` call their experiment
>   DBTL2. That coincides with the paper's Round 2.
> - **"DBTL round 1" and `dbtl1` in the 48-well validation.** The 48-well README and the
>   workbook name `05222026_top5_media_dbtl1` use the laboratory's numbering. They refer to
>   media from the paper's Round 2.
> - **"DBTL3" labels ART's run and its designs.** It appears in the recommendation IDs
>   `REE_DBTL3_01` to `REE_DBTL3_70`, in the directory names `art_dbtl3/` and
>   `results/dbtl3/`, and in the title of the ART artifact index. ART made these designs
>   from Round-2 data. No DBTL3 file in this deposit is a measurement.
> - **`round3_recommendations` in a directory name** means recommendations made for a
>   later round. The files under it come from ART's run on Round-2 data.
> - **`art_training_dbtl12.csv`** holds Round-2 rows only, despite its name.
> - **"asezuran" in two directory names** is a historical misspelling of "arsenazo", the
>   Nd assay dye. The names are kept because the file identities are pinned to them.
> - **`maxprooptblock` in directory names** is a historical design label. The executed
>   design was a MaxPro selection without blocking across plates.

## Part B. Notes for the README's author (not for publication)

### Before pasting

- **Re-check the paper's labels.** "The paper" column uses the labels checked against the
  manuscript on 2026-10-25. The standing instruction in the
  [deposit guide](ZENODO_DEPOSIT.md) still applies: re-check that column before the archive
  is built.
- **Round 3 is left out on the owner's decision of 2026-11-16,** not on a manuscript check
  made from this repository. The ART-guided round sits in the operator's `dbtl2` folder and
  is outside this release.
- **Say what the deposit holds for each round.** *(2026-11-25, #1805: the candidate of
  2026-11-22 is superseded. 2026-11-26, #1755: its successor is the candidate of 2026-11-26
  (`provenance/deposit/candidate_2026-11-26.json`, `docs/DEPOSIT_CANDIDATE_20261126.md`). The
  statements below hold for both, with two exceptions: the ART files of the successor are
  those of the 590 nm run, and the successor carries five result files that derive from
  Round-1 data, though still no Round-1 measurement file.)* *(2026-12-01, owner decision of
  that day: the candidate of 2026-12-01
  (`provenance/deposit/candidate_2026-12-01.json`, `docs/DEPOSIT_CANDIDATE_20261201.md`), whose
  Round-1 files the current candidate, of 2026-12-24
  ([`DEPOSIT_CANDIDATE_20261224.md`](DEPOSIT_CANDIDATE_20261224.md)), keeps, answers #1584
  for Round 1 ([#1846](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1846)): its
  payload holds the two Round-1 workbooks, as copies without a person's name, the six plate
  tables extracted from them and the marker file that tells the reader of the Nd tables what
  they measure. For that candidate the Round-1 line below no longer holds, and Part A can
  say that the deposit holds Round-1 data. The Round-0 and Round-2 lines still hold; its ART
  files are those of the 590 nm run.)* As
  the candidate of 2026-11-22 stands
  (`provenance/deposit/candidate_2026-11-22.json`, `docs/DEPOSIT_CANDIDATE_20261122.md`), each
  round's provenance manifest is a payload entry (a deposit copy, #1601), and:
  - Round 2: the growth collection, the delivered Nd collection and the 48-well validation
    files are payload entries.
  - Round 1: no measurement file is a payload entry. No Round-1 measurement file is
    tracked in this repository either.
  - Round 0: no file other than its manifest copy is a payload entry.

  Part A therefore says what each round was, and not that its data are in the deposit.
  Whether Round-1 data belong in this deposit is the owner's question
  ([#1584](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1584)).
- **The 48-well workbook is withheld.** The deposit carries the redacted view
  `data/redacted/frozen/05222026_top5_media_dbtl1.redacted.xlsx`; Part A therefore names the
  workbook without its extension. *(2026-11-26,
  [#1820](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1820): an identical file is
  public in the collaborator's repository. This project still does not distribute the
  original; the deposit does not call it private.)*

### How the Round-2 label was checked (2026-11-16)

The mapping of Round 2 to the operator's `dbtl1` had rested on the operator's chat answers
and an earlier folder listing (§0e). On 2026-11-16 it was checked against a fresh listing
and the local operator copies. The listing is recorded, without identifiers, in
[`operator_dbtl1_listing_2026-11-16.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/operator_dbtl1_listing_2026-11-16.json).

- **Observed, folder listing:** `dbtl1/biologOdin/SN1_RawReads/` holds four raw-read files
  whose names and byte sizes equal the four Round-2 raw-read entries of
  `round2_primary_data_manifest.json` (635,813; 635,238; 636,084 and 635,649 bytes).
  `dbtl1/well_assignment.xlsx` is 16,746 bytes, the size of the manifest's entry.
- **Observed, local operator copy:** the `dbtl2` README says ART trained on "DBTL1" data,
  and ART's training table holds Round-2 rows only.
- **Not done:** no operator-folder file was downloaded, so no hash was compared. Byte
  identity is inferred from name and size.
- **Not checked:** the delivered Nd folder `…__round2_results_asezuran/`. The check covers
  the growth folder only.

### The operator's Round-1 README: four errors not to inherit

The `dbtl0` folder has a README. It is not in the deposit. If the deposit README draws on
it, use the corrected facts below (recorded in §0f of the resolved bench questions):

1. **File name.** It calls the data file `…results_asezuran.xlsx`. The file was renamed
   `DBTL0_plate_designs_v10_maxprooptblock_long__results_arsenazo.xlsx`. It is
   byte-identical to the frozen Round-1 workbook (sha256
   `ca6111094cafc62d1deaa1e26216732a5457f4e6bee22b6a5780cac5cbc5a96c`). This repository's
   frozen path keeps the old spelling, `…__results_asezuran/`, until after submission.
2. **Blocking.** It describes a design blocked across plates. The executed design had no
   blocking: it is a MaxPro selection, and the four replicates of each designed condition
   were on one plate; the control was on every plate
   ([design-lineage errata](DESIGN_LINEAGE_ERRATA.md), E2 and E9). A block-assignment file
   exists among the frozen design files and was not what the bench executed.
3. **`Nd_uM`.** It says the values are back-calculated from calibration curves. The
   workbook applies one fixed line to every well and timepoint:
   `Nd_uM` = 100 × Abs660 − 8.57.
4. **Nd dose.** It omits the Round-1 dose, which was 2 µM. Round 2 used 15 µM.
