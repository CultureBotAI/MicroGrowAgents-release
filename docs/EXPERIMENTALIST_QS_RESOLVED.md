# Resolved — companion to `docs/Qs_FOR_EXPERIMENTALISTS.md`

**Purpose:** everything we asked, or were about to ask, and then answered ourselves.
Split out of the questions document on 2026-07-27 so that document contains only
things still needing a human answer.

Nothing here needs action, except the questions listed under "Still open" in the newest
section, §0h (#2030, #2269). It is kept because the reasoning is the evidence for
several manuscript claims, and because a reviewer asking "how do you know that?"
should find the answer without reading correspondence.

**If you spot something wrong in here, that matters** — several of these are
inferences from data rather than statements from the bench, and they are marked.

---

## Where the bench's answers actually live — and the gap in it

Three places, only one of which is in version control:

| where | what it holds | tracked? |
|---|---|---|
| **This file** | our TRANSCRIPTION of each answer, mapped to a question id | ✅ in git |
| `outputs/gdoc_backups/` | **snapshots of the published document** — the answers as written, 18 for the bench doc, 2026-07-29 to date | ❌ **gitignored, local-only** |
| Google Drive revision history | 11 revisions retained; the collaborator's 2026-08-03 edit is revision **464** | ❌ external, and Drive prunes over time |

**The primary record is not in version control.** What is tracked is our transcription of
it, and transcription is lossy: the first pass of the 2026-08-03 harvest **missed C5's
answer entirely**. There were two bare "yes" replies; C3's was recorded and C5's was not.
It was recovered only because a snapshot happened to be on this machine — and the published
document had already been rebuilt over the original, since `publish_gdoc` replaces the whole
body.

So the safety margin was: one gitignored file on one laptop. That is the situation
`gap:r2_primary_data_no_recovery_path` describes for the experimental data, applied to the
bench's own words.

**Until that is fixed**, treat `outputs/gdoc_backups/` as irreplaceable, and after every
harvest verify the extraction against the snapshot before publishing over it.

---

## 0h. Answered by the bench by email, 2026-12-04 to 2026-12-22, verbatim

**How these were received.** The owner put the questions to the operator by email. Eight
replies are recorded here. The first three follow; the fourth, of 2026-12-11, has its own
table [below](#the-reply-of-2026-12-11), and so have the fifth, of
[2026-12-14](#the-reply-of-2026-12-14), the sixth, of
[2026-12-16](#the-reply-of-2026-12-16), the seventh, of
[2026-12-21](#the-reply-of-2026-12-21), and the eighth, of
[2026-12-22](#the-reply-of-2026-12-22). The first three replies:

- 2026-12-04 00:11 UTC (the evening of 2026-12-03 in California), to two questions on the
  48-well follow-up sent on 2026-12-02 05:30 UTC;
- 2026-12-10 18:25 UTC, to three questions sent on 2026-12-10 01:59 UTC;
- 2026-12-10 22:07 UTC, to the owner's email of 2026-12-09 19:26 UTC, which the owner sent
  again on 2026-12-10 21:51 UTC. That email asked which arsenazo procedure the two rounds
  followed and offered the owner's own reading of the 100 µM; whether the trace-metal stock
  of the screen media held cobalt; and whether the 48-well media had the screen's base.

In the first two the operator typed each answer after its question. In the third the
answers stand at the top, above the quoted email, and are matched to questions here by
their content. The questions are paraphrased; the operator's words are quoted exactly, with
the operator's spelling. The mail is not held here. The second reply carries one image, the
plate map of 2026-12-08 (§0g) carried along in the quoted thread: the two files are
byte-identical. The third carries no attachment. Apart from the answers, greetings, a
signature and a note on reference edits, every other line of the three replies is quoted
from earlier messages.

| sent | question (paraphrased) | answer, verbatim |
|---|---|---|
| 12-02 | 48-well follow-up: what concentration of methanol was in the published-MP wells? | *"The published MP wells used 50mM methanol"* |
| 12-02 | 48-well follow-up: which shaking mode and speed? The question quoted the run's export header (§2). | *"… double orbital, continuous,, as that matches the instrument file header."* The opening words of the sentence, about how the text should describe it, are left out. |
| 12-10 | Round 2: were the 69 media and the control wells assigned to wells of the four Biolog plates at random or in a fixed pattern, and if at random, how? | *"assigned at random using claude code and python code"* |
| 12-10 | Round 1: which wavelengths were read for growth and for the arsenazo assay, and on which reader? And which reader took round 2's arsenazo plates? | *"SYNERGY-H4 BIOTEK , 650nm"* |
| 12-10 | Round 1: where did the line `Nd_uM` = (Abs660 − 0.0857)/0.01 come from: standards run with the round-1 plates, or a curve from another run? | *"rowB has Nd calibration, that's used to make the calibration curve"* |
| 12-09 | Which arsenazo procedure did the two rounds follow, the protocol of §0g or the procedure as the owner described it? The owner added that 10 µL of the 2 mM stock gives about 95 µM in the well, which would match the 100 µM of §0g's answer 5, and that 2.5 µL would give about 25 µM. | *"10 uL of the 2 mM stock the reagent comes to about 95 uM in the well."* |
| 12-09 | The recipe puts CoCl₂ in the trace-metal stock, and CoCl₂ is a designed factor. Was the stock for the screen media made without cobalt, or did the designed level come on top? | *"Also, the base metal doesn't have CoCl2."* |

### What each settles

**Methanol in the published-MP wells — ANSWERED: 50 mM.** No record in this repository gave
it before: the recipe file of §0g lists no carbon source. The same email of 2026-12-02 also
asked whether methanol was the only carbon source in those wells and whether the medium
otherwise followed the recipe, and the owner asked that again on 2026-12-04 (01:52 UTC).
That is not answered (see "Still open").

*2026-12-11 ([answer 7](#the-reply-of-2026-12-11)): CaCl₂ (none) and CoCl₂ ("as published") are answered; the
carbon source and the rest of the recipe stay open (item 2 of "Still open").*

**Shaking of the 48-well plate — the mode is ANSWERED; the speed is answered by reference.**
Double orbital, continuous, as the export header records it. The answer gives no speed of
its own and points to the header, which gives 807 cpm at 1 mm (§2). Round 1's 200 rpm
(answer A1, §0) belongs to another run and is not affected.

**Round 2's layout — RANDOM, by the operator's statement; the procedure is not held.** This
answers the "whether" of the first open unknown in
[`DESIGN_LINEAGE_ERRATA.md`](DESIGN_LINEAGE_ERRATA.md). It does not answer the "how". No
script, seed or session record of the assignment is held. Three places were searched:

- this checkout's `scripts`, `src`, `provenance`, `docs`, `data` and `notes`, ignored files
  included (`rg --no-ignore`, files up to 5 MB): every file that names `well_assignment`
  reads the layout, stages the file for the deposit or records it, and none generates it;
- the listing of the operator's round-2 folder taken on 2026-11-16
  (`provenance/deposit/operator_dbtl1_listing_2026-11-16.json`): no script among the
  entries it saw. It is not a full listing: it records its own top level as incomplete,
  and it does not list the contents of the folder named `analysis`. So it does not show
  that no script exists;
- the owner's session transcripts of 2026-01-22 to 2026-02-26 (`rg --no-ignore`): none
  names the file. This search cannot bear on the question: the listing above dates
  `well_assignment.xlsx` to 2026-05-04, after those transcripts end, and no transcripts
  are held for the months between.

The operator's own sessions would be on the operator's machine. What follows:

- the layout can be described as randomised, on the operator's statement;
- it cannot be rerun or checked from the record;
- whether the randomisation was complete or restricted (for example within a plate) is not
  stated.

*2026-12-11 ([answer 8](#the-reply-of-2026-12-11)): asked for the script and seed, the operator asked whether they
are needed. What the layout itself shows, including that each medium sits whole on one
plate, is under answer 8.*

*2026-12-12: the owner told the operator that the script is not needed ("Still open",
item 4). The seed and the scope of the randomisation were not asked again and stay
unknown.*

Answer 7e ("Verbatim operator answers" below), on why replicates share a plate, still stands.

**The reader and the wavelength — a reader and a wavelength are named, but not the run they
belong to, and the wavelength disagrees with the operator's earlier answer and with the
files.**

- **Which run.** The question asked about up to three reads: round 1's growth, round 1's
  arsenazo assay and round 2's arsenazo assay. The answer gives one reader and one
  wavelength, typed after the question's last sentence, on round 2. It does not say which
  reads it covers. Round 1's growth wavelength and reader are not answered on any reading.
  Answer A3 (§0d) said the same instrumentation was used for round 1's arsenazo run, so the
  answer would cover both arsenazo runs if A3 meant the arsenazo reader. That is a reading
  of two answers together, not a statement.
- **The reader: BioTek Synergy H4.** No delivered file names a reader for either arsenazo
  run (§2: no export header exists for the round-1 run or the round-2 arsenazo run). The
  one reader recorded from an export header is the 48-well run's Synergy H1, serial
  201105D, a different model. So the answer adds a model that is not otherwise on record,
  and no file contradicts it.
- **The wavelength: 650 nm, against 660 nm in the operator's own earlier answer.**
  - **For 660 nm:** in July 2026 the operator wrote *"we use abs660nm for arsenazo"*
    (answer 2d, in "Verbatim operator answers" below). The round-1 workbook names its
    columns `Abs660`, and the round-2 arsenazo file names its columns `abs660`. Neither
    column name comes from an instrument header: the round-1 workbook was assembled by
    hand (§2), and no header exists for the round-2 arsenazo run. The
    [instrument map](INSTRUMENT_ASSAY_MAP.md) records 660 nm for both rounds.
  - **For 650 nm:** the new answer, and the protocol of §0g. Round 3's arsenazo workbook
    is named `…_Arsenazo_650nm.xlsx`, and the map records 650 nm for that round.
  - So two statements of the operator disagree. The 650 nm matches round 3 and the
    protocol, so the answer may describe the later practice rather than rounds 1 and 2.
    That is an inference, not a statement.

  Until the operator says which runs the 650 nm applies to, the wavelength of rounds 1
  and 2 is not settled.

The map's rows are not changed; a note under its Nd table points here.

*Settled 2026-12-11 ([answers 2 and 3](#the-reply-of-2026-12-11)): 660 nm for both rounds,
by the operator's pointer to the files' labels. That the arsenazo reads of both rounds were
taken on the Synergy H4 is the record's reading of answer 2. The operator named the Synergy
H4 for round 1's growth reads (answer 3).*

**The round-1 line — the answer names standards, and the delivered workbook holds none of
them.** The answer says the standards were in row B and that the curve was made from them.
If that row B is on a plate of round 1, this answers the question in favour of standards run
with round 1. What the pinned workbook shows (`scripts/adhoc/describe_round1_row_b_and_nd_line_20261210.py`,
run on the file with sha256 `ca611109…` of `frozen_baseline.json`):

- **Row B of the culture plates holds no standards.** On each of the three plates, row B
  holds 11 designed conditions and one control, 36 wells in all. No condition or column in
  either sheet is named as a standard or a calibration.
- **The line is typed into formulas.** All 4 × 288 cells of the four `Nd_uM` columns are
  spreadsheet formulas of the form `=(<cell>-0.0857)/0.01`, each reading the matching
  `Abs660` column in its own row. The workbook does not compute the line from anything it
  holds.

So the answer's row B is not row B of the culture plates as the workbook records them. It may
be row B of the separate plates on which the arsenazo reads were taken: the workbook
records the culture plates' wells only. That guess is weak. The workbook has an `Abs660`
reading for all 288 culture wells, row B included, so if the assay plates kept the culture
plates' layout, their row B held samples too. Two earlier records may bear on that layout. On
2026-12-08 the operator answered a question about "the eight blank wells" with Nd standards
for a calibration curve (§0g, answer 2), and the protocol's example calibration has eight
concentrations (§0g). Whether those eight standards and this row B are the same is not
known. The following are not on record:

- which plate held the standards;
- their concentrations and their readings;
- the fit;
- whether one curve served all three plates and all three timepoints, as the workbook's
  single line does.

What follows: that a calibration was made is now the operator's statement, and its readings
would let the line be checked. The line stays unverified, as the closed
`gap:od600_is_a_placeholder_name` records. Whether the provenance inputs that call it
"uncalibrated" should change is #1533. Nothing is changed here.

*2026-12-11: asked again, the operator did not answer ([answer 4](#the-reply-of-2026-12-11)).
Round 2's layout holds its standards in row B of every plate, which bears on what this
answer's row B may describe; see answer 4.*

**The arsenazo reagent — ANSWERED: about 95 µM in the well, from 10 µL of the 2 mM stock.**
This settles what the 100 µM of §0g's answer 5 refers to: the concentration in the well,
rounded. With the protocol's 100 µL of buffer and 100 µL of sample (§0g) and the answer's
10 µL, the well holds 2 mM × 10/210 ≈ 95 µM. The protocol's own 2.5 µL would give about
25 µM, so on the operator's answer the runs did not follow the protocol's reagent step as
written.

Two limits on how far the answer goes:

- **It is the owner's sentence, returned, about the operator's own description.** The
  answer repeats, almost word for word, the sentence in which the owner gave this reading and
  asked whether it was right. It is agreement with wording put to the operator, not an
  account given independently. The 10 µL in that sentence comes from the procedure as the
  owner described it, which the owner's email took from a written description of the
  procedure; the owner stated on 2026-12-12 that the operator wrote that description. So the
  answer agrees with the operator's own earlier description, and with the owner's arithmetic
  on it. It favours that description over the operator's other written account, the protocol
  of §0g, which gives 2.5 µL. *(Corrected 2026-12-12: this called the reading the owner's
  alone.)*
- **It covers the reagent step only.** It names no round; it is read as being about the two
  rounds because the question asked about them. It says nothing about the other steps on
  which the two versions differ: acid strength and volume, incubation and shaking times,
  and the wavelength. On the wavelength the answer of 18:25 UTC (above) gave the
  protocol's 650 nm. So neither written version is confirmed as a whole, and this answer
  does not settle 650 against 660 nm.

*2026-12-11 ([answers 1 and 2](#the-reply-of-2026-12-11)): the acid step and the shaking
after it, and the wavelength (660 nm), are now answered. The shaking time after the reagent
is added is not.*

*2026-12-12: still not answered. Since the owner stated that the operator wrote the
description the owner's version came from, both written values for that step are the
operator's own: the description's, and the §0g protocol's 5 min. Neither is confirmed for
either round; the owner will ask the operator in the next email ("Still open", item 1).*

*2026-12-14 ([the reply of that date](#the-reply-of-2026-12-14)): answered. 5 min after the
reagent, the same in round 1 and round 2.*

**Cobalt in the screen media — ANSWERED: the base trace metals held none.** In the
operator's words, *"the base metal doesn't have CoCl2"*. That "the base metal" means the
trace-metal stock of the screen media is a reading from the question it answers. On that
reading the CoCl₂ of a screen well is its designed level only, and the recipe's 2 µM is not
added on top. The question named no round. It followed on §0g's answer 3, which is about
the round-2 screen media, so the answer is read as being about round 2. Whether round 1's
stock also lacked cobalt is not stated. *Answered 2026-12-11 ([answer 5](#the-reply-of-2026-12-11)):
it did.*

**This qualifies §0g's answer 3.** That answer put the trace metals of the round-2 screen
media at the concentrations of the published MP recipe, which lists CoCl₂ at 2 µM in the
trace-metal stock. Cobalt is the exception: the base held none. The other trace metals are
not affected by this answer.

Two things it does not cover:

- the five media of the 48-well plate, whose base was asked about in the same email and is
  not answered;
- the published-MP wells, which by the recipe would hold CoCl₂ at 2 µM. Whether they did is
  part of item 3 below. *(Item 3 refers to the list as it stood on 2026-12-10; see answer 7
  of 2026-12-11 for cobalt, and item 2 of "Still open" for the rest of their recipe.)*

*Both answered 2026-12-11 ([answers 6 and 7](#the-reply-of-2026-12-11)).*

[`DESIGN_LINEAGE_ERRATA.md`](DESIGN_LINEAGE_ERRATA.md) (E12) carries a pointer to this
answer.

### The reply of 2026-12-11

On 2026-12-11 at 05:39 UTC (21:39 on 2026-12-10 in California) the owner sent the operator
one email that put every open question in a numbered list, eight in all, and said that a
detail not in the operator's notes would be described as not recorded. The operator replied
at 18:49 UTC, typing each answer after its question, as in the first two replies above. The
reply carries no attachment. Two further items in the same email concern the manuscript and
are recorded with it, not here. The questions are paraphrased; the answers are quoted
exactly, with the operator's spelling and punctuation.

| # | question (paraphrased) | answer, verbatim |
|---|---|---|
| 1 | Arsenazo, rounds 1 and 2: for the acid step and the shaking times, did the runs follow the procedure as the owner described it (2026-12-09) or the protocol of §0g? | *": 12 uL of 0.5 M HCl per 120 uL of supernatant, 20 min shaking at 200 rpm"* |
| 2 | Arsenazo, rounds 1 and 2: the protocol and the answer of 2026-12-10 give 650 nm, but the data files label the reads 660 nm. Which wavelength did the reader use, and was it the Synergy H4 for both rounds? | *"yes same wavelength for both rounds. the data files value are correct"* |
| 3 | Round 1: growth was read at 600 nm on the Hamilton system; which plate reader was that? | *"Synergy H4"* |
| 4 | Round 1: the workbook's row B holds media, so were the Nd standards on separate assay plates? At what concentrations, was one line used for every plate and timepoint, and could the readings be put in the round-1 folder? | no answer |
| 5 | Round 1: was the trace-metal stock without CoCl₂, as in round 2? | *"yes"* |
| 6 | 48-well plate: were MP_plus and the five MPOB media made on the round-2 screen base (trace metals without CoCl₂, no CaCl₂)? | *"yes"* |
| 7 | 48-well plate: in the published-MP wells, was 50 mM methanol the only carbon source, and was the rest the published recipe, including CaCl₂ at 20 µM and CoCl₂ at 2 µM? | *"no CaCl2, and CoCl2 as published"* |
| 8 | Round 2's layout: did the random assignment use a fixed seed, was it random within each plate or across all four, and could the script be put in the round-2 folder? | *"is it necessary, it doesnt change the results or impact the study ?"* |

#### What each settles

**1. The acid step and the shaking after it — the operator's written description, by the
operator's agreement.** The answer repeats the words of the owner's email of 2026-12-09: the
acid's strength and volume per volume of supernatant, then 20 min of shaking at 200 rpm. The
email took them from a written description of the procedure, and the owner stated on
2026-12-12 that the operator wrote that description. So the answer agrees with the
operator's own earlier description, in words put to the operator, not an account given
independently. It favours that description over the operator's other written account, the
protocol of §0g, whose sample preparation is 10 µL of 5 M HCl per mL and then 15 min at room
temperature before the spin, with no shaking stated. With the reagent answer and
answer 2, every difference between the two versions that the owner's email of 2026-12-09
listed is now answered in favour of the description, except one: the shaking time after the
reagent is added. The question asked about "the shaking times"; the answer gives one. For
the step left unanswered, both values are the operator's own: the description's, and the
§0g protocol's 5 min. *(Corrected 2026-12-12: this called the described version the
owner's alone.)* *(Answered 2026-12-14: 5 min in both rounds; see
[the reply of 2026-12-14](#the-reply-of-2026-12-14).)*

**2. The wavelength — 660 nm for both rounds, by reference to the files; the reader — a
Synergy H4 for both rounds.** The "yes" is read as answering whether the Synergy H4 read
both rounds. The wavelength is given by pointing at the files, whose columns are named
`Abs660` (round 1) and `abs660` (round 2); the answer states no number of its own. It
reverses the 650 nm of the answer of 2026-12-10 18:25 UTC and agrees with the operator's
July answer (2d). No export header exists for either arsenazo run (§2), so the 660 nm rests
on the operator's two statements and the column names. The
[instrument map](INSTRUMENT_ASSAY_MAP.md) keeps its 660 nm rows, and its open note is
closed.

**3. Round 1's growth reader — a BioTek Synergy H4.** The answer names the model; the
question's 600 nm is not disputed. No export header exists for that run, so its serial,
firmware and settings are still not recorded (`gap:missing_instrument_detail`, narrowed on
2026-12-11). *(The operator stated the 600 nm on 2026-12-14; see
[the reply of 2026-12-14](#the-reply-of-2026-12-14).)*

**4. The round-1 standards — not answered.** One observation bears on the answer of
2026-12-10, which put round 1's standards in row B. In round 2's layout
(`well_assignment.xlsx`) the four Nd standards sit in row B of every plate, in the same
wells: 15 µM in B1–B3, 7.5 µM in B4–B6, 3.75 µM in B7–B9 and 1.875 µM in B10–B12
(`scripts/adhoc/describe_round2_layout_restriction_20261211.py`). Whether the answer of
2026-12-10 described round 2's arrangement, or round 1 used the same arrangement on assay
plates the workbook does not record, is not known. That is an observation, not a finding.

**5. Round 1's trace-metal stock — no CoCl₂.** A bare "yes" to the owner's wording. It
agrees with round 1's protocol of record as
[`MP_MEDIUM_COMPARISON_REPORT.md`](MP_MEDIUM_COMPARISON_REPORT.md) transcribes it: the
1000× metal stock holds Zn, Mn, Fe, Mo, Cu, W and citrate, and CoCl₂ has a stock of its own
among the varied components. So the CoCl₂ meant for a round-1 well is its designed addition
alone, with nothing from the base stock, as for round 2. That is the recipe; no well
concentration was measured.

**6. The base of the 48-well media — the round-2 screen base.** A bare "yes" to the owner's
wording: MP_plus and the five MPOB media were made on the screen base, with trace metals
without CoCl₂ and no CaCl₂. Their base is therefore on record, no longer an inference from
§0g's answer 3. The recipe table (E12 of the errata) now records it.

**7. The published-MP wells — no CaCl₂, and CoCl₂ as published.** "As published" is read as
the published recipe's 2 µM. So these wells differed from the recipe in calcium (20 µM in
the recipe, none in the wells). The answer does not say whether methanol was their only
carbon source, nor whether the rest followed the recipe. The recipe table fills three cells
of these wells (methanol 50 mM from the answer of 2026-12-04, no CaCl₂, CoCl₂ 2 µM) and
leaves the others not on record.
*Since the reply of 2026-12-16 ([below](#the-reply-of-2026-12-16)) the carbon source is
answered and the recipe table fills six cells of these wells; whether the rest followed the
recipe is still open.*

**8. The layout's procedure — not answered; the operator asks whether it is needed.** What
the layout itself shows, from `scripts/adhoc/describe_round2_layout_restriction_20261211.py`
run on the file with sha256 `c0c8df64…`, with 10,000 shuffles and seed 20261211:

- each of the 69 designed media has its four wells on one plate. The plates hold 18, 17, 17
  and 17 media, and the ranges of medium numbers on the plates overlap one another, so media
  were not assigned to plates in number order. The
  [design evaluation](exploratory/V10_DESIGN_EVALUATION_20261009.md) (Q6) compared round 2's
  plate membership with 10,000 random partitions: every percentile it reports lies inside
  5–95, and it reads no single percentile as evidence either way;
- the 12 standard wells of each plate are in the same wells on every plate (row B, above),
  and the shuffle below keeps them there. The layout cannot show whether that arrangement
  was chosen once at random and reused or set by hand;
- within the plates, 31 pairs of one medium's replicate wells are neighbours (sharing a side
  or a corner). Shuffling every label except the standards over each plate's other wells,
  empty wells included, gives a mean of 29.3 such pairs (range 13–49). 40% of the shuffles
  have at least as many and 68% at most as many. Each plate on its own gives the same
  picture.

So the layout is consistent with a restricted randomisation: whole media to plates, then
wells at random within each plate, around standards that sit in row B on every plate. The neighbour count
tests one thing only, whether replicate wells cluster or keep apart more than a shuffle
would make them. It cannot show which procedure or seed was used, and the layout still
cannot be regenerated from the record.

### The reply of 2026-12-14

On 2026-12-13 at 00:31 UTC (16:31 on 2026-12-12 in California) the owner sent the operator
three questions, items 1, 5 and 6 of the list below as it then stood. The operator replied
on 2026-12-14 at 17:51 UTC with two numbered answers, typed at the top of the reply, above
the quoted email; the second answers two of the questions. The reply carries no attachment.
The answers are quoted exactly and in full. The first and second questions are paraphrased;
the third is quoted, because its wording matters (#2112).

| question | answer, verbatim |
|---|---|
| Arsenazo: after the reagent is added, how long was the plate shaken before the read? The question listed three written values: 10 min in the written description, 5 min in the protocol the operator sent (§0g), and 30 s in another protocol document of the operator's. And was it the same in round 1 and round 2? | *"1. For the arsenazo reagent shaking time, it was 5 minutes as stated in the protocol, and it was the same for both Round 1 and Round 2."* |
| Round 2: was the OD600 biomass read, on the sample without dye, done on the same Synergy H4 as the arsenazo read? | *"2. Yes, in Round 2, the OD600 biomass read was done on the same Synergy H4 reader as the arsenazo read."* |
| *"And in Round 1, what wavelength did you read growth at on the H4?"* | *"For Round 1, growth was also read at 600 nm on the Synergy H4."* (the second sentence of answer 2) |

#### What each settles

**The shaking time after the reagent — 5 min, in both rounds.** This was the one difference
between the two written versions that answer 1 of 2026-12-11 left open. "The protocol" is
read as the protocol the operator sent on 2026-12-08 (§0g), which gives 5 min for this
step. The answer covers this step only. The acid step stays as answered on 2026-12-11
(answer 1): 12 µL of 0.5 M HCl per 120 µL of supernatant, then 20 min of shaking at 200 rpm,
which is the written description's version and not the §0g protocol's. So the two rounds
followed the description at the acid step and the protocol's time after the reagent;
"as stated in the protocol" does not say the runs followed the protocol throughout. The
description's 10 min and the other document's 30 s are not what the runs used. No
structured record holds this time; it is recorded here.

**Round 2's biomass reader — the same Synergy H4 as the arsenazo read.** Until this reply
the operator's answers named the reader of the 660 nm arsenazo reads only (#2105).
`provenance/instruments/arsenazo_plate_reader.yaml` now names the device of the undyed
600 nm read as well. The reply does not say whether that is the same physical device as
round 1's reader, and names no serial, firmware or settings
(`gap:missing_instrument_detail`).

**Round 1's growth wavelength — 600 nm, on the Synergy H4.** The question named no
wavelength, by the owner's decision of 2026-12-12 (#2112). Two neighbouring statements had
given 600 nm, and both are recorded with the answer: the sentence before the question, in
the same email, asked about round 2's "OD600" biomass read, and the email of 2026-12-11,
quoted below the reply, had put growth at 600 nm as the premise of its question 3. The
answer states the number itself and agrees with the owner's statement of 2026-08-05. The
rule for it was set before it came: an answer of 600 nm moves `mod:r1_od600` and the
600 nm channel of `provenance/instruments/plate_reader_r1.yaml` to
`ATTESTED_BY_PARTICIPANT` together, and they have moved (#2234). No instrument export
records the setting, so this is an attestation and not a machine record.

### The reply of 2026-12-16

On 2026-12-15 at 08:22 UTC (00:22 in California) the owner sent the operator three numbered
items: items 3 and 2 of the list below, in that order, and a third about the manuscript's
references. The operator replied on 2026-12-16 at 20:47 UTC with three numbered answers,
typed at the top of the reply, above the quoted email. The reply carries one image, placed
after answer 2: a table of six concentrations for seven media (#2269). The third answer
concerns the manuscript and is recorded with it, not here. The questions are paraphrased;
answers 1 and 2 are quoted exactly and in full.

| question (paraphrased) | answer, verbatim |
|---|---|
| Round 1's Nd standards: which plates they were on, their concentrations, and whether one calibration line served every plate and timepoint. The question asked for the readings, and said that standards not recorded can be described as not recorded. | *"1. Let me check the data and come back to you later."* |
| The 48-well plate: in the published-MP wells, was 50 mM methanol the only carbon source? | *"2. Yes, 50 mM methanol was the only carbon source in the published MP wells. here are the concentrations"*, followed by the image |

The image's table, transcribed by reading it. The headers, the row labels and the values
are as shown. The image states no units. "(blank)" is the image's own text. The image is
not held here; it is a PNG of 115,852 bytes.

| Condition_ID | Phosphates | NH₄SO₄ | CoCl₂ | Succinate | Methanol | PQQ |
|---|---|---|---|---|---|---|
| MPOB_008 | 6.061 | 9.812 | 0.000917 | 18.655 | 66.293 | 0.000118 |
| MPOB_058 | 2.354 | 13.167 | 0.074869 | 7.727 | 141.377 | 0.000362 |
| MPOB_045 | 0.587 | 41.842 | 0.047592 | 65.975 | 233.637 | 0.004894 |
| MPOB_041 | 8.164 | 11.270 | 0.026385 | 4.788 | 353.778 | 0.003283 |
| MPOB_068 | 1.504 | 26.856 | 0.034831 | 41.150 | 258.401 | 0.000242 |
| control_MBOP | 25 | 50 | 0.001 | 15 | 125 | 0.001 |
| MP | 30 | 8 | 0.002 | (blank) | 50 | 0 |

#### What each settles

**The published-MP wells' carbon source — methanol only, at 50 mM.** Answer 7 of 2026-12-11
left two things open for these wells: whether methanol was their only carbon source, and
whether the rest of the medium followed the recipe. This answers the first. The image
agrees: its MP row has no succinate and methanol at 50. The concentration itself was
answered on 2026-12-04. The second stayed open until 2026-12-22 (item 2 below): the image
gives these wells' ammonium sulfate and PQQ, and a phosphate value that was item 7, and says
nothing of PIPES, MgCl₂ or the trace metals other than cobalt. *Answered 2026-12-22: the rest
of the medium was the same as the published recipe
([the reply of 2026-12-22](#the-reply-of-2026-12-22)).*

**The round-1 standards — not answered yet.** The operator will check the data. Item 3
stays open.

**The table's units — mM, by agreement with the design.** The five MPOB rows were compared
with the designed concentrations in round 2's per-condition roll-up
(`ent:r2_condition_rollup`), which are in mM: all 30 values agree to the precision the image
prints (`scripts/adhoc/compare_operator_48well_table_with_design_20261216.py`). That also
checks the transcription of those five rows. So for these media the table restates the
design and adds nothing to it.

**The control row — the round-2 control.** The row labelled "control_MBOP" holds
25, 50, 0.001, 15, 125 and 0.001, the six levels of `ctrl_media` in the same roll-up, which
is the MP_plus standard; the same script compares them, and all six agree. That the label
means that control is read from the values; the label's spelling is the image's.

**The published-MP row — four values agree with the record, and the phosphate value does
not.** Against the published recipe as the repository holds it (erratum E12 of
`docs/DESIGN_LINEAGE_ERRATA.md`) and the earlier answers:

| column | image | record |
|---|---|---|
| NH₄SO₄ | 8 | 8 mM in the recipe |
| CoCl₂ | 0.002 | 2 µM in the recipe; "CoCl2 as published" (answer 7 of 2026-12-11) |
| Methanol | 50 | 50 mM (the answer of 2026-12-04) |
| PQQ | 0 | none in the recipe |
| Succinate | (blank) | none in the recipe |
| Phosphates | 30 | 3.33 mM total in the recipe (1.45 + 1.88) |

The phosphate value differs about ninefold from the recipe's. The reply does not say that
the wells held more phosphate than the recipe, and nothing else on record says so. Two
readings are possible and neither is on record: the wells held 30 mM phosphate, or the
value is a slip. The recipe's PIPES buffer is at 30 mM; whether that is where the number
comes from is a guess of this record, not something the operator said. No record is changed
on the strength of this value. It is item 7 of the list below.
*Answered 2026-12-22: the wells held 3.33 mM and the 30 was a typo
([the reply of 2026-12-22](#the-reply-of-2026-12-22)). The second reading above was right.
The guess about the PIPES level stays a guess: the operator did not say where the number
came from.*

**What the recipe table held for these wells until 2026-12-22.**
`scripts/adhoc/build_recipe_table_sources_20261208.py` filled six cells: methanol 50 mM, no
other carbon source, no CaCl₂, CoCl₂ 2 µM, ammonium sulfate 8 mM and PQQ 0. The last two
came from the image's MP row alone, so their basis said that the row was not confirmed: its
phosphate value was disputed. Both agree with the recipe. The total-phosphate cell stayed
empty, and its basis said that the table's value was not confirmed. Every other cell of
these wells was not on record. What it holds since the reply of 2026-12-22 is under that
reply.

### The reply of 2026-12-21

On 2026-12-17 the owner sent the operator two emails. The first, at 05:04 UTC, put item 7
and the second part of item 2 of the list below, and a note on the manuscript's references.
The second, at 22:48 UTC (14:48 in California), held seven numbered requests about the
manuscript's references and two questions, the two of the table below. The operator replied
on 2026-12-21 at 02:32 UTC (18:32 on 2026-12-20 in California), above the quoted thread:
one line on the references, then two numbered answers. The reply answers the second email.
It does not mention the first: item 7 and the second part of item 2 are not addressed, and
neither is item 3. The line on the references and answer 2 concern the manuscript and are
recorded with it, not here. The question is quoted, because its wording matters; answer 1
is quoted exactly and in full.

| question | answer, verbatim |
|---|---|
| *"Is Hogendoorn et al. 2018 (doi 10.1128/AEM.02887-17) the arsenazo protocol you followed, or was it another paper?"* | *"1. We are using a modified version of the protocol from Hogendoorn et al. 2018."* |
| Is there a paper that describes the deletion strain? | Answer 2 says that the operator cited one in the manuscript. It names no paper. |

The reply carries one image, in the quoted thread at the place of the table of 2026-12-16:
a PNG of the same size, 115,852 bytes, that shows the same table. It adds nothing.

#### What it settles

**The arsenazo procedure's published source — a modified version of the protocol of
Hogendoorn et al. 2018.** Until this answer the record held the procedure in the
operator's words only: the protocol the operator sent (§0g) and the answers of 2026-12-10,
2026-12-11 and 2026-12-14 on the acid step, the reagent and the shaking time. Those name no
paper. The procedure now has a source the operator states. The answer is in the present
tense and does not say which round it covers. The question asked about the protocol that
was followed, and the answers of 2026-12-11 and 2026-12-14 give one wavelength and one
shaking time for both rounds.

**What it does not settle.** The answer says "modified" and does not say how. This
repository has not compared the procedure on record with that paper, so which steps differ
is not on record. No record is changed by this answer: no instrument record, modality or
gap rests on the procedure's published source, and the recipe table's cells are not
affected.

### The reply of 2026-12-22

The owner wrote to the operator on 2026-12-21 at 18:24 UTC (10:24 in California). The email
opened with a question on the arsenazo protocol — whether anything was changed from the
paper named in the reply of 2026-12-21 — and then put four numbered requests, numbered 1, 2,
3 and 5. Items 1 to 3 are about the manuscript's references. Item 5 put two of the list
below: item 7 (the phosphate level of the published-MP wells) and item 3 (the round-1
standards), with the standing offer that standards not recorded can be described as not
recorded. The operator replied on 2026-12-22 at 19:44 UTC (11:44 in California), above the
quoted thread, with four numbered answers; the fourth answers the owner's item 5. Answers 1
to 3 concern the manuscript's references and are recorded with it, not here. Answer 4 is
quoted exactly and in full.

| question | answer, verbatim |
|---|---|
| *"did the published MP wells have 30 mM phosphate or 3.33 mM as in the recipe, and was the rest of the medium as in the recipe (PIPES, MgCl2, the other trace metals)?"* | *"4. The published MP wells had 3.33 mM phosphate (the 30 mM was a typo in the previous email). The rest of the medium was the same as the published recipe."* |

The reply carries one image in the quoted thread, at the place of the table of 2026-12-16.

#### What it settles

**The phosphate level of the published-MP wells — 3.33 mM, and the 30 was a typo.** This
answers item 7, raised by the table of 2026-12-16 and asked on 2026-12-17 and 2026-12-21.
The operator states the recipe's level and withdraws the table's value as a mistake in the
email, not as a different medium. The record is no longer two statements that disagree
ninefold: there is one, and it agrees with the recipe page. The operator writes 3.33 mM;
the recipe page's two phosphate salts sum to 3.3269 mM, which 3.33 is that sum rounded.

**The rest of that medium — the published recipe.** This answers the second part of item 2,
open since 2026-12-02 and asked five times. The question named PIPES, MgCl₂ and the other
trace metals, and said "apart from no CaCl₂"; the answer covers the medium as a whole. The
exceptions already on record stand: no CaCl₂ (answer 7 of 2026-12-11), methanol as the only
carbon source at 50 mM (2026-12-04 and 2026-12-16), and CoCl₂ "as published", read as the
recipe page's 2 µM. That the page is the recipe the answer means is still an inference from
its heading (erratum E12 of [the design-lineage errata](DESIGN_LINEAGE_ERRATA.md)).

**What the recipe table holds for these wells now.**
`scripts/adhoc/build_recipe_table_sources_20261208.py` fills twelve more cells: the two
phosphate salts and the total, and the nine components the page lists for the base — PIPES,
MgCl₂, citrate and the six trace metals — each at the page's level, with the page and its
sha256 as the source and this answer as what applies it. The ammonium-sulfate and PQQ cells
no longer say that their row is unconfirmed, and say instead that the row's phosphate value
was withdrawn as a typo; both still agree with the page. Three cells of these wells stay off
the record: the lanthanide and the two vitamins, which the page does not list, so the answer
cannot fill them.

**Which plated start point the knowledge-layer run uses.** AM10 (#2280) ran two plated start
points on 2026-12-18 because this value was open: `mp_plated` at 3.33 mM and
`mp_plated_phosphate30` at 30 mM. The answer selects `mp_plated`, as AM10 said it would, and
no new run is needed. AM11 in
`provenance/exploratory/knowledge_layer_attribution_v1_amendments.yaml` records the
selection and adds no start point; AM10's text is left as it was written. The registered MP
point, results, scorecard and labels are unchanged.

**What it does not settle.** The round-1 standards (item 3) are not mentioned, although the
owner's item 5 asked for them again. Whether anything was changed from the arsenazo protocol
of the paper named on 2026-12-21 is not answered either, although the email asked it: the
record for item 8 said that question had not been asked, which was true until 2026-12-21 and
is corrected in the list below.

### Still open (#2030)

This list replaces the one at the end of §0g. It holds every question put to the operator
by email and not answered by 2026-12-22 19:44 UTC. It covers the owner's email thread with
the operator only. Questions put by chat are not covered. The numbering is the one the list
had on 2026-12-13, when it had six items; an item that is answered or withdrawn keeps its
number and says so. Item 7 was added on 2026-12-16 and item 8 on 2026-12-21. Two items await
an answer: item 3, and the question under item 8 of what was changed from the published
arsenazo protocol. The owner put item 7, and the second part of item 2 again, to the
operator on 2026-12-17 at 05:04 UTC and again on 2026-12-21 at 18:24 UTC; the
[reply of 2026-12-21](#the-reply-of-2026-12-21) answers a later email and does not address
them, and the [reply of 2026-12-22](#the-reply-of-2026-12-22) answers both. Item 4 is no longer asked: its
script request is withdrawn, and its two other parts stay unknown. The reply of 2026-12-14 answered items 1,
5 and 6 and does not address items 2 and 3 (#2234). The owner asked items 2 and 3 again on
2026-12-12 at 01:42 UTC and on 2026-12-15 at 08:22 UTC. The reply of 2026-12-16 answered
item 2's question about the carbon source, not its question about the rest of the recipe,
and promised a later answer to item 3 (#2269).

1. **The arsenazo procedure: the shaking time after the reagent is added. ANSWERED
   2026-12-14: 5 min, the same in round 1 and round 2.** Asked 2026-12-09, 2026-12-11 and
   2026-12-13; see [the reply of 2026-12-14](#the-reply-of-2026-12-14).
2. **The published-MP wells: the carbon source and the rest of the recipe.** Was methanol
   their only carbon source, and did the medium otherwise follow the recipe? Asked
   2026-12-02, 2026-12-04 and 2026-12-11; answer 7 covers CaCl₂ and CoCl₂ only. Whether
   50 mM methanol was the only carbon source was asked again on 2026-12-12 and 2026-12-15.
   **ANSWERED IN PART 2026-12-16: 50 mM methanol was the only carbon source.** See
   [the reply of 2026-12-16](#the-reply-of-2026-12-16). The emails of 2026-12-12 and
   2026-12-15 asked about the carbon source only. This part was asked again on 2026-12-17
   and on 2026-12-21, naming PIPES, MgCl₂ and the other trace metals. **ANSWERED 2026-12-22:
   the rest of the medium was the same as the published recipe.** See
   [the reply of 2026-12-22](#the-reply-of-2026-12-22). On record for these wells: the
   published recipe's levels, with methanol at 50 mM as the only carbon source, no CaCl₂ and
   CoCl₂ as published. Still not on record: the lanthanide and the vitamins, which the recipe
   page does not list.
3. **The round-1 standards.** Where they were, their concentrations and readings, and
   whether one line served every plate and timepoint. Asked 2026-12-11; not answered. Asked
   again on 2026-12-12 and 2026-12-15, each time saying that standards not recorded can be
   described as not recorded. On 2026-12-16 the operator wrote that they will check the data
   and come back. Asked again on 2026-12-21 at 18:24 UTC, with the same offer; the reply of
   2026-12-22 answers the other half of that item and does not mention the standards.
   **Open, and the longest-standing item on this list.**
4. **The layout's procedure. The script request WITHDRAWN by the owner on 2026-12-12; the
   seed and the scope of the randomisation not asked again.** The question of 2026-12-11
   had three parts: whether the assignment used a fixed seed, whether it was random within
   each plate or across all four, and whether the script could be put in the round-2
   folder. The operator asked whether that is needed (answer 8). The owner's email of
   2026-12-12 01:42 UTC told the operator that the layout script is not needed, because
   the well-assignment file holds the layout that was used; it names what is left to
   answer, and the seed and the scope of the randomisation are not among it. That email
   withdraws the script. It does not state that the other two parts are withdrawn, and no
   answer to them exists: they are unknown and no longer asked. What the layout shows
   without the script is under answer 8; the layout still cannot be regenerated from the
   record.
5. **Round 1's growth wavelength. ANSWERED 2026-12-14: 600 nm, on the Synergy H4.** Asked
   2026-12-10 with round 1's arsenazo wavelength and reader, an answer that left it not
   answered on any reading (the 12-10 rows above), and again 2026-12-13, as an open
   question that names no wavelength (#2112). `mod:r1_od600` is ATTESTED_BY_PARTICIPANT
   since the answer (#2234).
6. **Round 2's biomass reader. ANSWERED 2026-12-14: the same Synergy H4 as the arsenazo
   read.** Asked 2026-12-13.
7. **The phosphate level of the published-MP wells. ANSWERED 2026-12-22: 3.33 mM, and the
   table's 30 was a typo.** The table of 2026-12-16 gave 30; the published recipe gives
   3.33 mM total phosphate. Raised by the reply of 2026-12-16; asked on 2026-12-17 at
   05:04 UTC and on 2026-12-21 at 18:24 UTC; see
   [the reply of 2026-12-22](#the-reply-of-2026-12-22).
8. **The arsenazo procedure's published source. ANSWERED 2026-12-21: a modified version of
   the protocol of Hogendoorn et al. 2018.** Asked 2026-12-17 at 22:48 UTC; see
   [the reply of 2026-12-21](#the-reply-of-2026-12-21). **Which steps were modified is open.**
   The earlier wording here, that it had not been asked, was true when written: the owner
   asked it on 2026-12-21 at 18:24 UTC ("let me know if any changes from their protocol"),
   and the reply of 2026-12-22 does not address it.

---

## 0g. Answered by the bench — relayed 2026-12-08, verbatim (a reply the owner relayed)

**How these were received.** The owner put five questions on execution details to the operator
and relayed the reply on 2026-12-08, as text with each answer typed after its question. The
operator's words are quoted exactly, with the operator's spelling. The questions are
paraphrased. The owner had put the questions in a chat. The reply is not held here, and its
date is not recorded. The file it says is attached (answer 5) was passed on by the owner the
same day, without a note of where it arrived: a four-page print of the operator's protocol page for the arsenazo assay, dated
2025-10-29 by the file's own metadata, sha256 `24f02ebccd6c4a0a61d606e1993d7e1a37798f79e1e5b927f6cb5a08a87d7c5e`. It
is kept outside the repository, like the rest of the bench correspondence. A copy with the
same sha256 came attached to the operator's email reply of the same day (below).

| # | question (paraphrased) | answer, verbatim |
|---|---|---|
| 1 | 48-well follow-up: did the three wells of each medium come from one preculture, or from separate ones? | *"same preculture"* |
| 2 | Which medium was in the eight blank wells? | *"standards of Nd for calibration curve"* |
| 3 | Are the concentrations of PIPES, MgCl₂ and trace metals in the round-2 screen media on record? | *"yes the same concentration that is in the reported MP media. No Cacl2 was added"* |
| 4 | Which carbon source and lanthanide were in the liquid precultures? | *"Mp+15mM succinate"* |
| 5 | Arsenazo assay: pH and concentration of the citrate-phosphate buffer, and concentration of the arsenazo III reagent? | *"100uM arsenazo agent , the recipe and protocol is attached"* |

### What each settles

Four of the five are settled (1, 2, 3 and 4; 2 and 4 by the email replies below). One is
not (5): the buffer is answered by the protocol, and the reagent concentration is not.
*The reagent concentration was answered on 2026-12-10 ([§0h](#0h-answered-by-the-bench-by-email-2026-12-04-to-2026-12-22-verbatim)).*

**1 — ANSWERED.** The three wells of a medium on the 48-well plate were inoculated from one
preculture. They are separate wells that share an inoculum, not cultures started
independently. The plate's tests in `scripts/analyze_growth_auc_primary.py` and
`scripts/analyze_round2_48well_validation.py` (two-sided Welch tests) take the well as their
unit, so their spread is the spread between wells that share a preculture and a plate, and
anything that says "replicate" for that plate must mean that.

**2 — SETTLED BY THE EMAIL REPLIES BELOW: the eight wells of the 48-well plate were empty.**
This answer itself did not settle it, and what follows in this item was written before the
replies came. The question as sent followed
the one on the 48-well plate and said "the eight blank wells" without naming a plate. On the
48-well plate the delivered cleaning script and README call wells B1–E1 and B8–E8
"blank (media only, no cells)" and subtract their mean at every read. The answer names Nd
standards for a calibration curve, which does not agree with that if it is about the same
wells. Standards of that kind are on record for the arsenazo plate (§3, the four calibration
standards), so the answer may be about that plate. The readings of the 48-well plate cannot
decide it (`scripts/adhoc/describe_48well_blank_wells_20261208.py`, run on the
instrument export):

- The eight wells read 0.121 to 0.138, and none changes by more than 0.001 in 48 h.
- The 19 wells the README calls unused and empty have means of 0.120 to 0.140, the same level.
- The 21 cultured wells start at 0.184 or above (median 0.203).

So the eight wells held nothing that grew, and nothing in the readings separates medium, a
standard solution or an empty well. What does not depend on the answer:

- **The subtracted value.** It is 0.1266 to 0.1273 at every read, and leaving any one of the
  eight wells out moves it by at most 0.0016.
- **The area above the first reading**, the primary measure of that plate
  (`REPRODUCIBILITY.md`, in the repository root). A constant
  subtracted from every read cancels in it, and the subtracted value stays within 0.0004 of
  its first value, which can move an area by at most 0.02 OD·h over the 48 h.

What does depend on it: the peak and endpoint values are blank-subtracted readings, and their
percent changes are ratios of them, so they assume that 0.127 is the reading of uninoculated
medium in that plate. `REPRODUCIBILITY.md` calls the correction a medium-blank correction, and
the provenance builder calls the wells blank wells. If the wells held something else, that assumption has no record. Asked again
below.

**3 — ANSWERED, by reference.** PIPES, MgCl₂ and the trace metals were at the concentrations
of "the reported MP media", and no CaCl₂ was added. That phrase is read here as the published
MP recipe; the answer does not name a paper. No concentration is restated here: the recipe is
the source. Two files in this repository give different PIPES values for MP
(20 mM in `src/microgrowagents/data/designs/MP_latinhypercube/FINAL_SUMMARY.md`, 30 mM in
`docs/MP_MEDIUM_COMPARISON_REPORT.md`; #2033), so neither is a substitute for reading the
recipe. A recipe file came with the email reply (below); it gives 30 mM. Erratum E12 of
[`DESIGN_LINEAGE_ERRATA.md`](DESIGN_LINEAGE_ERRATA.md) compares every fixed level of the design
summaries with that file and says what each describes.
The answer on CaCl₂ agrees with the design, which left CaCl₂ out.
*Qualified 2026-12-10 22:07 UTC ([§0h](#0h-answered-by-the-bench-by-email-2026-12-04-to-2026-12-22-verbatim)):
the operator wrote "the base metal doesn't have CoCl2", so the trace metals were at the
recipe's levels except cobalt, which the base did not hold.*

**4 — ANSWERED, with the email reply.** The precultures were in MP with 15 mM succinate. This
answer names no lanthanide, which was not read as a statement that none was added. The email
reply (below) states it: no lanthanide was added to the precultures.

**5 — BUFFER ANSWERED BY THE PROTOCOL; REAGENT CONCENTRATION ANSWERED 2026-12-10 (§0h).** What the
protocol states, quoted with its spelling:

| item | the protocol, verbatim |
|---|---|
| buffer recipe | *"For 100 mL, combine 84.15 mL of 0.1 M citric acid and 15.85 mL of 0.2 M Na2HPO4."* |
| buffer pH | *"The final pH Of this buffer solution should be 2.8"* |
| sample preparation | *"for supernatants, 10 uL of 5M HCL is added to 1 mL, incubate at room temp for 15 min, then spin down"* |
| mix in the well | *"add 100 uL citric phosphate buffer, pH 2.8 + 100 uL standard/sample"* |
| reagent stock | *"2 mM Arsenazo in miliQ water"* |
| reagent added, step 13 | *"then add 2.5 uL of 2 mM Arsenazo, shake 5 minutes, read Abs 650 again"* |
| reagent added, step 15 | *"standards - add 2.5 uL of arsenazo per 200 uL max volume. unless, concentration of LN is above 2 uM. if above 2 uM LN, then add another 1.25 uL of arsenazo for a total of 2.5 uL."* |
| readout | *"read Abs650 using a plate reader"* |
| standards | *"standards should be in technical triplicates."* and *"make standards in acidified MP"* |
| lower limit | *"this assay does not really work under 2 uM."* |
| calibration example | *"for example, 0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, and 2 uM"* |

- **The buffer.** By that recipe it holds 84.15 mM citric acid and 31.7 mM phosphate
  (0.1 M × 84.15/100 and 0.2 M × 15.85/100), at pH 2.8, and it is mixed 1:1 with the sample.
- **The reagent: the answer and the protocol differ.** The answer says 100 µM. The protocol's
  stock is 2 mM. Its two steps on the volume do not read the same way: 2.5 µL in 200 µL
  comes to about 25 µM in the well (2 mM × 2.5/202.5), and 1.25 µL to about 12 µM
  (2 mM × 1.25/201.25). On either reading the well does not hold 100 µM, and the stock is
  not 100 µM. What the answer's figure refers to is not known.
  *Answered 2026-12-10 22:07 UTC ([§0h](#0h-answered-by-the-bench-by-email-2026-12-04-to-2026-12-22-verbatim)):
  about 95 µM in the well, from 10 µL of the 2 mM stock. On that answer, which repeats the
  owner's reading of the operator's own written description (§0h, corrected 2026-12-12), the
  runs did not use the protocol's 2.5 µL.*
- **The wavelength.** The protocol reads at 650 nm. The
  [instrument map](INSTRUMENT_ASSAY_MAP.md) gives 660 nm for rounds 1 and 2 and 650 nm for
  round 3. For round 2 the 660 nm was established from the delivered file (§2). For round 1
  no primary instrument evidence exists (§2). The protocol is not a record of a run and
  does not change the map.
- **The lower limit.** The protocol's note puts it at 2 µM, which is the dose of round 1,
  while its own example of a calibration curve runs from 0 to 2 µM. The two are not
  reconciled in the protocol. The operator's remark of 2026-11-02 (§0f) concerns the other end of the range
  (runs over the detection capacity). Both are statements, not measured limits.
- **What the protocol is not.** It is a general page written for lanthanum standards, and
  it is not a record of any one run. Answer 5 attached it in reply to a question about the
  buffer and the reagent; it does not say the runs followed it. The later answers (§0h)
  favour the operator's written description over it on the reagent volume and the acid
  step. On the wavelength, answer 2 points to the data files' labels (660 nm), which agree
  with the description rather than with the protocol's 650 nm.

### The operator's reply by email — 2026-12-08, verbatim

**How it was received.** On 2026-12-08 the owner put two follow-up questions to the operator
by email, with a request to send the protocol again, and a third question (the reagent, below)
in a second email later the same day. The operator replied the same day to the first email,
with each answer typed after its question. The reply quotes the first email and not the
second, so it does not answer the third question. The mail is not held here. The questions
are paraphrased; the operator's words are quoted exactly.

| question (paraphrased) | answer, verbatim |
|---|---|
| What was in wells B1–E1 and B8–E8 of the 48-well plate (`05222026_top5_media_dbtl1.xlsx`): uninoculated medium and which one, a standard solution, or nothing? And were the 19 wells called unused left empty? | *"The wells were empty."* |
| Was a lanthanide added to the liquid precultures, and which one? | *"no lanthanide was added in the precultures. it was succinate as a carbon source"* |
| Request to send the arsenazo recipe and protocol again | no text; the file was attached |

**The 19 unused wells and the eight wells — ANSWERED: all were empty.** The first reply was
one sentence after a question on both groups of wells, and could be read as covering all
of them or only the 19. The owner asked again by email the same day whether wells B1–E1
and B8–E8 were also empty, with no medium, like the 19. The operator's answer, verbatim:
*"Yes, my notes show they were left empty!"*

So the eight wells whose mean the delivered cleaning script subtracts held no medium. Two
earlier statements do not agree with that, and the operator's notes are taken over both:

- the delivered cleaning script and README call the wells medium without cells;
- answer 2 above names Nd standards for a calibration curve, to a question that named no
  plate, so it is read as being about another plate.

The readings agree with the answer: the eight wells read at the level of the 19 empty ones.

What follows for the plate's figures:

- **The subtracted value (0.127) is the reading of an empty well**, not of uninoculated
  medium. No well of uninoculated medium was read on that plate, so the medium's own
  reading is not known from it.
- **The area above the first reading**, the primary measure, is unaffected: the subtracted
  value cancels in it, to within the bound given under answer 2.
- **The peak and endpoint values** are readings above an empty well, so they include
  whatever the medium itself reads, and **their percent changes** are ratios of such
  values. How far they would move with a medium blank cannot be computed from this plate.
- `REPRODUCIBILITY.md` and `docs/GROWTH_AUC_ANALYSIS.md` called the correction a medium
  blank and were corrected with this record. The provenance builder's two descriptions say
  "blank wells" without saying what they held; adding that is #2039.

**The precultures — ANSWERED.** No lanthanide was added. The carbon source was succinate,
as in answer 4.

**The three files attached**, all kept outside the repository:

- **The arsenazo protocol.** Byte-identical to the copy recorded above (same sha256).
- **A recipe for MP medium**, sent without comment: one page headed *"Table S1: Recipe for
  MP Medium"*, sha256 `2bc3f1e3c875b12cda1313c7a2fd4e0e96e9502f7be9779c1a6519a5ec2698ad`.
  That this is "the reported MP media" of answer 3 is an inference from its heading and its
  title metadata, which names the paper's supplementary table; the reply does not say so.
  It gives PIPES as a 300 mM stock (10X) at 30 mM final, adjusted to pH 6.75 with KOH. It
  lists CaCl₂ at 20 µM final; answer 3 says none was added to the screen media. Which of the
  two PIPES values in this repository's files is to be corrected is #2033.
- **An image** of a plate map for the 48-well plate that marks the eight wells with a
  question mark and the unused wells with a dot. Its origin and purpose are not stated. It
  is not evidence of what the wells held.

### Still open (#2030)

Moved to the end of §0h on 2026-12-10, which lists every question put to the operator by
email and not yet answered. The one item that stood here, what the 100 µM of answer 5
refers to, was answered on 2026-12-10 at 22:07 UTC (§0h). None of the open questions is in
`docs/Qs_FOR_EXPERIMENTALISTS.md`: the published document is the authority for that list
and has not been changed.

---

## 0f. Answered by the bench — 2026-11-02, verbatim (a chat the owner relayed)

**How these were received.** The operator had added a round-1 folder with a README. The owner
asked the operator to confirm two corrections to that README, and relayed the reply on
2026-11-02. The operator's words are quoted exactly, with the operator's numbering and
spelling; only the line breaks are not kept. The owner's questions are paraphrased.

| question (paraphrased) | answer, verbatim |
|---|---|
| The README should name the renamed workbook, `…results_arsenazo.xlsx`; it still says "asezuran". | *"1- The file name is now arsenazo"* |
| v10 was not optimally blocked. It was a MaxPro selection, and each condition's four replicates were on one plate. | *"2- it is likely MaxPro selection,"* |
| *(unprompted, in the same reply)* | *"for DBTL0 we used 2uM Nd, but dbtl1 and dbtl2 have used 15uM Nd. The arsenazo results are not so reliable, esp bc the runs are over the detection capacity of the arsenazo"* |

**The folder.** The round-1 folder is `dbtl0`, Drive folder `withheld from public copies (#1602)`,
created 2026-10-27 inside the operator's folder `withheld from public copies (#1602)`. A Drive
listing on 2026-11-04 shows two files:
- **The workbook** `DBTL0_plate_designs_v10_maxprooptblock_long__results_arsenazo.xlsx`
  (`withheld from public copies (#1602)`).
  - It is byte-identical to the frozen round-1 workbook `ent:r1_nd_workbook`: sha256
    `ca6111094cafc62d1deaa1e26216732a5457f4e6bee22b6a5780cac5cbc5a96c`, downloaded and hashed
    on 2026-11-04. Only the name changed.
  - This repository's frozen path keeps the old spelling
    (`data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/`, pinned in
    `frozen_baseline.json`).
- **The README,** a Google Doc (`withheld from public copies (#1602)`). It was last
  modified on 2026-10-27, and it was unchanged when re-read on 2026-11-04.

### What each settles

- **The rename: settled.** The round-1 workbook's name now spells "arsenazo". The README the
  owner asked about still uses the old name (error 1 below).
- **The design: consistent with the record, but hedged.**
  - **What the operator said:** "likely MaxPro selection".
  - **What the code shows:** the v10 generator takes the unblocked path (errata E9 in
    `docs/DESIGN_LINEAGE_ERRATA.md`).
  - **Still open:** the round-1 builder's "OptBlock" labels are #1289 (post-submission).
  - **Not answered:** the reply does not address the replicate layout. The record already
    settles it. All four replicates of each condition were on one plate in rounds 1 and 2,
    against the designed 2/1/1 spread across plates (the round-1 plate files; answers C3
    and 7e; errata E2).
- **Nd doses: nothing new.**
  - The doses are 2 µM in round 1 and 15 µM in rounds 2 and 3. In the operator's scheme
    those rounds are "DBTL0", "dbtl1" and "dbtl2" (see the map in §0e).
  - This agrees with answers 2i and C2, the 2026-10-08 chat (§0e), the round-3 README and
    the operator's round-3 processing notes.
  - Older lines that say "the round-3 RUN uses ~0.1–10 µM" (§0-pre below, `STATUS.md` and
    `gap:r2_v16_cocl2_intent_unknown`) record the 2026-08-06 plan for a round 3 built on the
    v16 design (#282). That is not the round 3 that was run: v16 is out of the manuscript
    (#1282), and the executed ART-guided round 3 held Nd at 15 µM (§0e).
- **Arsenazo reliability: new.** #1520 holds the counts. The round-2 check is
  `scripts/adhoc/arsenazo_range_check_round2_1520.py`; the round-3 check is a script of the
  development repository, named in #1520.
  - **Round 2:**
    - The standard curve steepens above 7.5 µM, so a straight line does not fit it.
    - Most samples read in its flat low end.
    - Some read below the lowest standard; almost none read above the top one.
  - **Round 3:** what the round-3 reads show is recorded in #1520. The round is outside
    this release (#1670), so this page does not repeat it (#1760).
  - *Inference, not confirmed:* "over the detection capacity" most plausibly means one of
    two things:
    - the 15 µM spike exceeding the arsenazo window recorded in #282 (about 0.1–10 µM);
    - something the round-3 reads show (#1520).

    Two points cut against reading it as a high-end limit only:
    - #282's window comes from the detection-limit column of a planning note, not from a
      measured range;
    - a second point, from the round-3 reads, is in #1520.

    The owner can ask what was meant.

**The `dbtl0` README's errors** (as of 2026-11-04). Check these before reusing the README,
for example in a deposit README:
1. It names the data file `…results_asezuran.xlsx`, twice.
2. It describes an optimal-block design that keeps its blocking properties across plates.
3. It says `Nd_uM` is converted from absorbance using calibration curves, in the plural.
   - **What the workbook does:** it applies one fixed line to every well and timepoint,
     `Nd_uM` = (Abs660 − 0.0857)/0.01.
   - **What is unverified:** whether that line came from a real calibration. The closed
     `gap:od600_is_a_placeholder_name` records this conclusion. Some provenance inputs still
     call the line "uncalibrated" (#1533).
4. It does not state the 2 µM Nd dose.

---

## 0e. Answered by the bench — 2026-10-08, verbatim (a chat the owner relayed)

**How these were received.** The owner asked the round-2 operator in a chat, and relayed the
exchange on 2026-10-08 (#1302). The operator's words are quoted exactly; the owner's
questions are paraphrased.

| question (paraphrased) | answer, verbatim |
|---|---|
| *(The owner's earlier request was not relayed; this reply opens the exchange.)* | *"This folder has the designs and results. The ART designs are in DBTL2 and the DBTL1 is from maxPro- MGA"* |
| Was there one more round before DBTL1: a repeat on the Odin with slightly different ranges? Or was the Odin round the ART one? | *"yes on odin, I repeated with the same design but different concentration of Nd (2uM in the first cycle and then 15uM in the second)"* |
| So DBTL0 is the Hamilton round, DBTL1 is DBTL0's design run on the Odin, and DBTL2 is ART? | *"correct!"* |

**The folder** is the operator's Google Drive folder `withheld from public copies (#1602)`.
- **Round folders:** `dbtl1` (round 2) and `dbtl2` (the ART-guided round), with an `ART`
  folder.
- **Other folders:** proteomics, transcriptomics and 48-well validation.
- **No round-1 data.** *(True on 2026-10-08. On 2026-10-27 the operator added a `dbtl0`
  folder for round 1; see §0f.)*

### What each settles

- **Round 2 repeated round 1's design, by the operator's account.**
  - **What the operator said:** round 2 repeated round 1's design with only the Nd dose
    changed, 2 µM in round 1 and 15 µM in round 2. Answers 2i and C2 agree on the doses.
    The "correct!" also confirmed that DBTL1 was DBTL0's design run on the Odin.
  - **What the records show:** round 2 executed the 2026-01-29 matrix, at different factor
    levels (§1, "DBTL2 ran design v9"; errata E1 in `docs/DESIGN_LINEAGE_ERRATA.md`).
  - *Inference:* the substitution was therefore unintended, not a design decision.
- **Round names follow different schemes.** The chat confirmed that DBTL0, DBTL1 and DBTL2
  in the bench exchange correspond to rounds 1, 2 and 3 in this repository; see
  *Round-name map across schemes* below for the full cross-reference across this
  repository, the manuscript, the chat, the operator's folders and ART's files.
- **The ART-guided round was run, in July 2026.**
  - **Designed:** its wells were assigned by 2026-06-25 (`dbtl2/design_assigned.csv`): 70
    designs × 4 runs, plus 16 `ctrl_media` and 16 `MP_succinate` wells, on 4 plates.
  - **Built:** the media were built on the Hamilton Vantage.
  - **Read in July:**
    - The Odin growth reads begin on 2026-07-10, at 590 and 740 nm.
    - The arsenazo workbook is `07142026 DBTL3_Arsenazo_650nm.xlsx`, read at 650 nm at
      about 3, 7 and 22 h.
  - **The factors:** the six ART factors were varied, CoCl₂ among them. Nd was a fixed 15 µM
    spike in every design well (the `dbtl2` README).
  - **Where the data are:** registered in this repository under `data/experimental/dbtl2/`
    with checksums in `round3_primary_data_manifest.json` (#1314). The pre-specified
    inclusion gate was evaluated on 2026-10-12; its outcome is in the Round-3 records (#1672).
    *(On 2026-11-16 the owner took this round out of the release; it
    belongs to the follow-up paper. See `docs/DEPOSIT_CANDIDATE_20261122.md`.)*
- **The owner's 2026-08-06 round-3 decisions came after that round had run, so they did not
  govern it.** They fix CoCl₂ and vary Nd (B3c, #272, #282). The ART-guided round did the
  reverse.
- *Inference, not confirmed:* B1's deferral of 2026-08-05 (*"we have yet to decide the
  round 3"*) probably means the round after the ART-guided one.
  - **The timing:** it came after the ART-guided round had run.
  - **A2c:** the same harvest's answer (*"3,6,9 hours would be fine for round 3 arsenazo"*)
    reads as advice for a round still to come.
  - **The catch:** B1's own question used this repository's numbering for round 3.

### Round-name map across schemes (analysis and cross-reference, not verbatim bench text)

Before reading a round number in a bench, ART or manuscript statement, check which scheme
it uses.

| this repository | the manuscript (main-text Google Doc, checked 2026-10-25) | the chat (the owner's labels, confirmed by the operator) | the operator's folders and their READMEs (`dbtl1` and `dbtl2` dated 2026-08-12; `dbtl0` added 2026-10-27) | ART's files |
|---|---|---|---|---|
| DBTL0, the MP_plus design round (no wet lab) | Round 0 (DBTL0) | — | — | — |
| DBTL1, round 1 | Round 1 (DBTL1) | DBTL0, "hamilton" | `dbtl0`, "DBTL0" (Design-Build-Test-Learn Cycle 0). Its README has errors (§0f). | — |
| DBTL2, round 2 | Round 2 (DBTL2) | DBTL1, "odin" | `dbtl1`, "the first Design–Build–Test–Learn (DBTL) round" | — |
| DBTL3, round 3, the 70 ART-recommended media | Round 3 (DBTL3) | DBTL2, "ART" | `dbtl2`, "DBTL cycle 2". Its files carry DBTL3 labels, which the README says to read as DBTL2. | DBTL3 (`REE_DBTL3_01`–`70`), "the DBTL cycle 3 run" |

- **The manuscript uses this repository's numbering.** Re-check its column against the
  manuscript before the deposit README reuses this table.
  - *2026-11-16:* the manuscript column above is as checked on 2026-10-25. Since the owner's
    release-scope decision of 2026-11-16 the paper no longer reports Round 3, so its last
    row no longer applies to this release. The section written for the deposit README is
    `docs/DEPOSIT_README_ROUND_NAMES.md`.
  - *2026-11-16:* the operator's `dbtl1` folder was checked against the Round-2 raw reads by
    file name and size (same document).
- **The same label can name different rounds.** Here and in the manuscript, DBTL0, DBTL1
  and DBTL2 are the design round, round 1 and round 2. In the chat they are rounds 1, 2
  and 3, and the operator's `dbtl0`, `dbtl1` and `dbtl2` folders are rounds 1, 2 and 3.
- **The 48-well validation has no round number outside this repository.** This
  repository calls the 48-well BioTek run round 2b (`docs/INSTRUMENT_ASSAY_MAP.md`). The
  manuscript reports it as a separate follow-up, not as part of Round 2, and the operator
  keeps it in a separate 48-well validation folder.
- **The operator's prose counts like this repository.** Answer C2's *"round 1 was 2uM, and
  round 2 is 15uM"* and the chat's "first cycle … second" both make round 1 the Hamilton
  round.
- **ART's training table** is named `dbtl12`, but it holds round-2 data only (`STATUS.md`,
  "Round-3 ART recommendations").

---

## 0d. Answered by the bench — 2026-08-05/06, verbatim (harvested 2026-08-06)

Typed inline in the live Google Doc (no comments this time — body edits), plus two
clarifications given directly in chat the same session. Source snapshot:
`outputs/gdoc_backups/gdoc_bench_20260806T002019Z_HARVEST_SOURCE.md`, body sha256
`4a90bde54b71a6e11758836099d3d5092027d0a054b5dd6abeb65c5667121aeb`.

| ID | Question, in short | Answer, verbatim |
|---|---|---|
| **A2c** | Which timepoints for the round-3 arsenazo reads? | *"the earlier time points, 20 hours is too late (as very low Nd concentration is detected). 3,6,9 hours would be fine for round 3 arsenazo"* |
| **A3** | Export header / instrument settings for the round-1 arsenazo run | *"same instrumentation was used for round 1."* |
| **B1** | Which condition for the round-3 ICP-MS confirmation? *(wording as published to the bench; that framing was later corrected — see docs/INSTRUMENT_ASSAY_MAP.md §Terminology)* | *"we have yet to decide the round 3. that would be done using ART to propose the next step of recommendations"* |
| **B2** | MPOB_035 in or out of the anchor base? | *"i am not sure what this means,"* |
| **B3c** | Vary CoCl₂ in round 3, at the cost of the Nd dose-response? | *"we can vary Cobalt in round 3."* / *"keep Nd constant, because of variation in bioavailable Nd due to precipitation and interaction with other media components."* / *"there's no harm in changing cobalt, because experimentally it's not a nuisance for now."* |
| **C7** | A citable reference for the Nd-phosphate precipitation prior | *"what does this mean? what should i do?"* |
| **C8** | How much Nd do the ABIOTIC control wells lose? | *"the Nd gets precipitated in solution, and we see close to 90% precipitation in abiotic conditions. There is bioavailability in the presence of the microbe, because microbe is able to increase the solubility of the Nd."* |
| **(clarif.)** | Did "correlation … at 740 nm" mean the 740 signal carries Nd? | *"by correlation I mean that more biomass could mean more uptake of Nd. Nd is invisible if we don't do the arsenazo assay and add the dye!"* |
| **(clarif.)** | Are these Biolog phenotype plates? | *"we are not using biolog plates but rather using standard plates and just using the odin for measurements"* |

### What each settles

- **A2c — ANSWERED.** Round-3 arsenazo reads at **3, 6, 9 h**; 20 h is too late (Nd too
  low by then). Closes the timepoint half of A2b; a round-3 planning input.
- **A3 — PARTIALLY answered, NOT closed.** He said *"same instrumentation was used for
  round 1"* — which establishes reuse but does **not** identify a model/serial/firmware/
  gain/path-length record, nor which round-2 instrument "same" refers to (the map has three:
  Hamilton 600 nm, Odin 590/740 nm, BioTek 48-well 600 nm). ⚠️ **Do not substitute the known
  48-well Gen5 header** — that belongs to the BioTek validation plate, not round 1. Apply
  round-2 settings to round 1 only if the operator confirms the *settings*, not just the
  instrument, were the same. `gap:missing_instrument_detail` stays **open**.
- **B1 — DEFERRED by the bench, not a missing fact.** Round 3 is undecided and will be
  set by ART, so no ICP-MS target can be named yet. *(2026-10-08, §0e: the ART-guided round 3
  had already run, so this "round 3" probably means the round after it.)*
- **B2 — WITHDRAWN, not a bench question.** He answered *"i am not sure what this means"*;
  the discrepancy was ours to close. No anchor base was ever plated — the deployed v16
  protocol has 70 conditions × 4 reps + 16 controls and **zero anchor-labelled rows**
  (`STATUS.md:250-253`). The "13 vs 14" is an arithmetic slip: the enumerated base list sums
  to **14** but is labelled "13-well base" (`STATUS.md:230-235`), and the "19-well Option B"
  inherits it. MPOB_035 **is** in the proposed base, but the allocation is on-hold and round 3
  is deferred to ART, so it will be recomputed. Fix our own count if needed; do not re-ask.
  *(2026-10-08: as generated, that v16 protocol cannot be run as written, because its layout
  puts two to four runs in 61 wells; see #1272.)*
- **B3c — answered 2026-08-05, then REVERSED by the owner 2026-08-06.**
  - *2026-08-05 harvest:* "we can vary Cobalt in round 3" / "keep Nd constant, because of
    variation in bioavailable Nd due to precipitation" — i.e. **vary CoCl₂, fix Nd**
    (Option A).
  - ⚠️ **REVERSED 2026-08-06 (owner):** round 3 should **FIX Cobalt and VARY Nd** (Option
    B) — "but the Nd range is very limited due to the arsenazo assay." So the CURRENT
    round-3 factor direction is **CoCl₂ fixed, Nd variable**, which the deployed Option B
    design already takes (Nd 0–30 µM, CoCl₂ 75 µM). ✅ **Round-3 Nd assay = ARSENAZO, not
    LanM (owner 2026-08-06, #272 resolved).** ✅ **Nd-range RESOLVED 2026-08-06 (owner, #282):
    narrow the round-3 Nd span to the arsenazo window** — verbatim *"282 arsenazo ~0.1–10 µM
    for round 3"* — i.e. narrow to ~0.1–10 µM, **not** preserve 0–30 µM by dilution. Recorded,
    not applied: v16 is not regenerated (owner #259), so the deployed design still carries
    0–30 µM; the round-3 RUN uses ~0.1–10 µM *(2026-11-04: this was the plan for a round 3
    built on v16, which is not the round 3 that was run (#1282); the executed ART-guided
    round 3 held Nd at 15 µM, §0e and §0f)*. And the PQQ–Nd
    interference (Lumpe 2020) is a real confound —
    complexation/precipitation that lowers **soluble** Nd and so biases **any** soluble-Nd
    readout (arsenazo AND LanM alike), not an arsenazo-specific spectral cross-reactivity that
    LanM would have dodged. ✅ **PQQ decision RESOLVED 2026-08-06 (owner, #275): KEEP PQQ
    variable** — verbatim *"keep pqq"*, with *"disclose the confound, and lean on the planned
    cell-pellet ICP-MS mass balance on the anchor wells to detect and quantify any
    precipitation."* Read as a **paired fractionated** ICP-MS mass balance (input, supernatant,
    washed pellet, vessel/precipitate), it is **assay-independent** and is what would attribute
    "less soluble Nd because it precipitated" vs "less soluble Nd because cells took it up"
    (pellet Nd is cell-associated, not necessarily intracellular), so the plan is to disclose the
    confound and measure it (round-3 execution is post-manuscript; not yet run) rather than avoid
    it by fixing PQQ. This supersedes the
    2026-08-05 Option-A reading. v16 is **not** regenerated now (round-3 execution is
    post-manuscript); the Nd-range decision (#282 — narrow to ~0.1–10 µM) is recorded, not applied.
    *(2026-10-08, §0e: these round-3 decisions came after the ART-guided round 3 had run, in
    July 2026 with CoCl₂ varied and Nd fixed at 15 µM, so they did not govern it.)*
    *(2026-10-09, updated 2026-10-12: "post-manuscript" above described the planned round 3
    (v16, Option B), which never ran and is out of the manuscript, #1282. The ART-guided
    round 3 was registered under `data/experimental/dbtl2/` with checksums in
    `round3_primary_data_manifest.json` (#1314); its pre-specified inclusion gate was evaluated
    on 2026-10-12, with frozen gate and analysis outputs in
    `provenance/round3_frozen_outputs/`, #1422; see §0e. On 2026-11-16 the owner took the round
    out of the release.)*
- **C7 — RESOLVED by finding a citation ourselves (2026-08-06), so the bench need not
  supply one.** The prior (Nd precipitates as an insoluble phosphate, reducing
  bioavailability) is well supported in the literature:
  - **Oliva, G., Vigliotta, G., Di Stasio, L., Vasca, E., & Castiglione, S. (2024).
    Development of Broad-Range Microbial Minimal Culture Medium for Lanthanide Studies.
    *Microorganisms* 12(8):1531. DOI 10.3390/microorganisms12081531** — the best fit
    (microbial lanthanide medium): Ln³⁺ show *"poor solubility and consequent precipitation
    at low concentrations in mineral solution, caused by the reaction with phosphate,
    sulfate, or carbonate ions"*, which reduces bioavailability; a reduced-phosphate +
    citrate medium raises Ln³⁺ solubility ~100×. Open access → archivable in `data/pdfs/`.
    It supports the **general chemistry** (lanthanide–phosphate precipitation reduces
    bioavailability; chelation raises solubility) — it does **not** independently confirm
    *this experiment's* specific ~90% figure or the microbe-driven solubilisation, which
    remain the bench's own C8 observations.
  - **Poitrasson, F., Oelkers, E., Schott, J., & Montel, J.-M. (2004). Experimental
    determination of synthetic NdPO₄ monazite end-member solubility in water from 21 to
    300 °C. *Geochim. Cosmochim. Acta* 68(10):2207-2221. DOI 10.1016/j.gca.2003.12.010** —
    the hard-chemistry anchor: NdPO₄ (monazite) has an extremely low solubility product.

  `gap:r2_expert_priors_uncheckable` is **CLOSED** on identification+verification of these
  DOI-backed sources (a citable prior is checkable without further steps). Archiving the
  Oliva PDF and the authors' citation choice are separate manuscript-governance follow-ups.
- **C8 — ANSWERED, and it is material.** **~90 % of the Nd precipitates in abiotic
  conditions**, and the **microbe increases Nd solubility/bioavailability**. So the
  abiotic control is *not* stable chemistry-without-biology: it loses most Nd to
  precipitation, and the biotic−abiotic difference is **confounded by** microbial
  solubilisation and soluble-Nd retention (and a 660 nm cell-scattering offset), so it
  **cannot be read as clean uptake** and the favourable sign is not established — uptake,
  solubilisation, adsorption and scattering remain unseparated. Every abiotic-corrected
  round-2 contrast must be reread in that light.
  `gap:r2_abiotic_controls_precipitate` closes with a number (~90 %).
- **Correlation clarification** — the biomass↔Nd relationship is **biological** (more
  cells → more uptake), not optical; 740/590 nm carry no Nd signal (Nd only via arsenazo
  660 nm + dye). See `docs/INSTRUMENT_ASSAY_MAP.md`.
- **Instrument clarification** — the Odin runs **standard plates, not Biolog phenotype
  plates**, so 590/740 nm are plain OD readouts, not redox. See `docs/INSTRUMENT_ASSAY_MAP.md`.

---

## 0-pre. Answered by the bench — 2026-08-03 20:12, verbatim (harvested 2026-08-04)

**Found by an independent Codex review, not by us**, ten hours after we had republished the
document over them. Five answers were typed inline beneath their questions in the live Google
Doc. Source: `outputs/gdoc_backups/gdoc_bench_20260804T185556Z_HARVEST_SOURCE.txt`,
body sha256 `906e21e93989aa6b993d67956e873926f675b40427adfb3e3ea8ad50e6252972`, Drive revision
2026-08-03T20:12 by the operator's account.

| ID | Question, in short | Answer, verbatim |
|---|---|---|
| **C4b** | Were the two round-2 plates INCUBATED together, or only precultured together? | *"the biolog culture is in biolod odin machine. and the other set of culture is in incubator"* |
| **D2** | Was `ctrl_media` intended as an Nd comparator, or only for growth? | *"- it can be used as both a Nd readout and for growth ."* |
| **D4** | What other routes remove Nd from the medium besides uptake? | *"there is precipitation of Nd, and adsorption to the plate is plausible. We dont have a number for this."* |
| **D1** | Is there a biological reason the baseline sits near the top on both axes? | *"not sure about biological reasoning. the Nd data is prone to error, moreover there is precipitation in non-biot[ic]"* |
| **D3** | Do MPOB_002 / _007 / _053 look plausible? | *"not sure"* |

### What each settles

**C4b — ANSWERED, and it is the answer we did not want.** The two cultures were in **different
machines**: the Biolog set in the Odin, the other in an incubator. They shared a preculture but
were **not incubated together**. So the time-aligned Biolog run is a sibling culture under
different conditions, and every cross-set comparison must say so. This closes C4b.

**D2 — ANSWERED.** `ctrl_media` was intended for **both** readouts. So the within-plate Nd
contrast against it is a comparison the control was designed to support, and "no condition beats
the control on Nd removal" is not an artefact of choosing the wrong comparator. That removes the
disclosure we had been preparing to write.

**D4 — ANSWERED, with an explicit no-number.** Precipitation of Nd is confirmed and plate
adsorption is considered plausible; **no quantitative split exists**. So the 90%-by-20 h figure
cannot be apportioned between cellular uptake and surface loss, and any wording implying uptake
must be softened to depletion.

**D1 — a partial answer that carries a substantive finding.** "Not sure" on the biological
reasoning, but two facts volunteered: the **Nd data is prone to error**, and **there is
precipitation in the non-biotic wells**. The second is new information about the abiotic controls
themselves and bears directly on every abiotic-corrected contrast.

**D3 — "not sure".** No view on MPOB_002 / _007 / _053. Re-asking it unchanged will not produce
more, so it is withdrawn rather than left standing.

⚠️ **How this was nearly lost, recorded because the mechanism matters.** We republished the
document as v4.3 at 2026-08-04T01:33, **after** these answers were typed at 20:12. `publish_gdoc`
does `deleteContentRange` + `insertText` over the whole body, so a regenerated body would have
destroyed all five. They survived only because that build PATCHED the previous snapshot rather
than regenerating from the markdown — preserved by accident of method, not by design. Worse, the
republished header then told the collaborator the document contained "ONLY questions still needing
your answer" while carrying their five answers back to them.

The verification that declared the document "in sync" the same day compared **question-ID sets**,
which cannot detect content added *inside* an entry. That check has been useless for exactly this
failure mode since it was written.

---

## 0a. Answered by the bench — 2026-08-03 evening (v107), verbatim

A second round of inline answers, added after our v4.1 rebuild. Extraction was **verified
against the snapshot** (`gdoc_1mfR28pu7eHL_20260803T191812Z_COLLAB2.txt`) before
republishing — the check that was skipped in the first harvest and lost C5.

| ID | Question, in short | Answer, verbatim |
|---|---|---|
| **B3b** | CoCl₂ is not fixed — what is its actual range? | *"CoCl₂ (0.92–100 µM)"* |
| **C1** | Inoculum OD at inoculation, round 1 | *"starting inocculation OD is 0.1"* |
| **C6b** | Is the GitHub repo the copy of record, and may we archive it under a DOI? | *"yes"* |

### What each settles

**B3b — "CoCl₂ (0.92–100 µM)" — WITHDRAWN as a v16 answer 2026-08-03. Re-asked as B3c.**

This paragraph read: *"CoCl₂ is 0.92–100 µM in v16. This confirms our record was wrong …
The v16 generator can now be corrected rather than merely flagged."* It was acted on —
`STATUS.md` and the generator were both rewritten to call CoCl₂ variable. **All of that is
retracted.** Three things rule out reading this answer as a statement about v16:

1. **Round 3 has not been plated.** The campaign index holds DBTL1 and DBTL2 only and no
   round-3 results exist on disk, so there is no deployed v16 CoCl₂ to describe.
   *(2026-10-08, §0e: the ART-guided round 3 had in fact run, from ART recipes rather than
   v16. No v16 plate exists, so the point stands for v16.)*
2. **0.92–100 µM is round 2's range.** Round 2 ran **0.917–99.4 µM over 70 distinct
   values** across its 70 conditions. Checkable from our own
   `condition_design_outputs_merged.csv` without needing his repository — it also matches
   the `design_concentrations.csv` he sent, which is the file we had just quoted back at
   him. Read as round 2, *"cocl2 is not fixed, it is chnaged"* is simply true.
3. **A variable CoCl₂ is not Option B.** CoCl₂ varies in **Option A** (which fixes Nd³⁺ at
   15 µM, abandoning the Nd dose-response) and in **Option C** (which fixes PQQ at 362 nM).
   Both were rejected. So "correcting the range" would not have corrected Option B — it
   would have silently replaced it with a design we turned down.

The warning against exactly this error was already in this document, at §0b: *"It does not
answer B3b … Do not treat round-2 evidence as settling a round-3 question."* A number
identical to that round-2 evidence then arrived, and was treated as settling it anyway.

What is genuinely open is narrower and is a **design decision, not a transcription fix**:
does the bench intend CoCl₂ to *vary* in round 3, knowing it costs the Nd³⁺ slot? Asked as
**B3c**.

**C1 — inoculum OD 0.1.** This was the last outstanding half of
`gap:r1_wet_lab_conditions`; A1 (200 rpm) closed the other on 2026-08-03. **That gap can
now close.**

**C6b — "yes".** He confirms `github.com/saadnaseem/mga_experimental_data_V1` is the copy of
record and is happy for it to be archived under a DOI. That removes the consent question
from #83 and from `gap:r2_primary_data_no_recovery_path`; what remains is doing the
deposit.

---

## 0b. Answered by EMAIL — and asked again for weeks afterwards

Found 2026-08-03 by searching Gmail, after the owner asked why the methanol question was
still open. **Both of these were answered in email and never harvested**, so the questions
document kept asking them.

### B4 — "was 500 mM methanol ever ACHIEVED at the bench?" — ANSWERED 2026-07-06

> **The operator, 2026-07-06:** *"I double checked and the maximum methanol concentration
> used was 500mM. I think this also addresses the concern regarding ART?"*

The follow-up — *"was that for both round 1 and round 2? Or just the ART run?"* (2026-07-07)
— was never answered in email. **It is answered by his data**, see below: 499.9 mM is
**round 2**. Round 1 tops out at 149.3 mM.

So B4 is closed: 500 mM was used, in round 2. **v16's 360 mM ceiling therefore leaves real
headroom unused**, which is the decision B4 existed to inform.

### C6 — "where is the authoritative copy?" — ANSWERED 2026-07-26

> **The operator, 2026-07-26:** *"here is the data.
> https://github.com/saadnaseem/mga_experimental_data_V1/tree/main/48wellData"*

Verified 2026-08-03: the repository is **public**, 8.8 MB, last pushed 2026-07-26, and
carries a `CITATION.cff`, `LICENSE` and `LICENSE-DATA`. It contains `48wellData/`,
`SN1_RawReads/`, `SN1_PlateInfo.csv`, `design_concentrations.csv`, `data/` and `figures/`.

That is a **fetchable, citable location**, which is what `gap:r2_primary_data_no_recovery_path`
asks for and what C6b was drafted to chase. It does not close the gap by itself — a GitHub
repo owned by one person is not an archival deposit — but it is a far better recovery path
than "i have it", and it should be pinned in `download.yaml` now rather than waiting on
Zenodo (#83).

### And it independently confirms the B3 answer

`design_concentrations.csv` in that repo matches **our round 2 exactly** — 70 conditions,
max |Δ methanol| = 0 against `condition_design_outputs_merged.csv`, versus a 378 mM
mismatch against round 1. In it:

| factor | range across 70 round-2 conditions |
|---|---|
| Methanol | 16.2 – **499.9 mM** |
| CoCl₂ | 0.92 – **99.4 µM**, 70 distinct values |

So CoCl₂ was **variable in round 2**, which is consistent with the operator's *"cocl2 is not fixed,
it is chnaged"*. ⚠️ **It does not answer B3b**, which is about the **v16 / round-3** deployed
set. Do not treat round-2 evidence as settling a round-3 question.

---

## 0. Answered by the bench — 2026-08-03, verbatim

The operator answered these inline in the published questions document
(`1mfR28pu7eHL…`, v87, 2026-08-03T15:51:26Z). **Quoted exactly, typos included**, because
this is the primary record and the document itself was rebuilt afterwards.

| ID | Question, in short | Answer, verbatim |
|---|---|---|
| **A1** | Shaking speed for the round-1 plates | *"200 rpm shaking of the plates"* |
| **A2 / A2b** | Round-3 arsenazo read timepoints, **and** how many draws 600 µL allows | *"3 draws of 150ul each"* — **answers the draws half only** |
| **B3** | Confirm the deployed v16 factor set is Option B, with CoCl₂ fixed at 75 µM | *"-cocl2 is not fixed, it is chnaged"* |
| **B6** | LanM fluorescence assay feasibility for round 3 | *"-havent done it yet"* |
| **C2** | Round-1 Nd dose — protocol says ~2 µM, our notes say 5.5 µM | *"round 1 was 2uM, and round 2 is 15uM"* |
| **C3** | Round-2 plate layout — 69 conditions × 4 reps, one plate each | *"yes"* |
| **C4** | Same preculture **and** incubated together? | *"yes same precuture"* — **answers the preculture half only** |
| **C5** | Round 1 — same plate and wells for OD600 and arsenazo? | *"yes"* |
| **C6** | Where is the authoritative copy of the round-2 primary data? | *"i have it"* |

### What each one settles, and what it does not

**A1 — 200 rpm.** Closes the round-1 shaking-speed half of `gap:r1_wet_lab_conditions`.
It also removes the puzzle the protocol created: clumping and settling were recorded, and
under shaking that needed a different explanation. It now has one — the same 200 rpm as
the preculture, which we had explicitly declined to assume.

**C2 — round 1 was 2 µM.** This SETTLES `gap:r1_nd_dose_records_disagree` in favour of the
protocol (~2 µM) and against our own notes (5.5 µM). Consequence, and it is not small:
**round-1 Nd depletion expressed as a fraction of delivered dose changes by 2.75×**, and
every analysis note written against 5.5 µM is now wrong on that axis. `CLAUDE.md` still
documents 5.5 µM as the initial concentration.

**B3 — CoCl₂ is NOT fixed.** This CONTRADICTS what the repository records as the deployed
Option B factor set, which states "CoCl₂ fixed at 75 µM". Whatever v16 actually deploys,
our record of it is wrong. This needs a follow-up: what is CoCl₂'s range?

**C4 — same preculture.** Strengthens the round-2 pairing argument: the Biolog and
arsenazo plates share a source culture, so the time-aligned Biolog is a sibling-culture
comparison rather than an unrelated one. It does NOT make them the same wells — that
distinction is recorded separately.

**C3 — layout confirmed.** Lets us state the round-2 layout rather than infer it from data.

**C5 — "yes", round 1 used the same plate and wells.** Closes
`gap:r1_growth_nd_pairing_unknown`. We had inferred this from the files — the two round-1
files carry identical OD600 across all 288 wells at all three timepoints, which is only
consistent with one set of measurements — but that was a fact about the FILES. It is now a
statement about the physical execution, so round-1 growth-vs-Nd pairing can be asserted
rather than hedged.

⚠️ **This answer was MISSED in the first pass of this harvest (2026-08-03) and recovered
the same day.** There were two bare "yes" answers in the document; C3's was recorded and
C5's was not. Because the published document was rebuilt immediately afterwards and
`publish_gdoc` replaces the whole body, the only surviving copy was
`outputs/gdoc_backups/gdoc_1mfR28pu7eHL_20260803T171019Z_COLLAB.txt`. Harvesting primary
evidence and then destroying its source in the same operation leaves no margin for a
missed line — take the snapshot, extract, and VERIFY the extraction against the snapshot
before publishing.

**C6 — "i have it".** Does not close `gap:r2_primary_data_no_recovery_path`. A copy on one
person's machine is the situation the gap describes; what it needs is a recorded, fetchable
location. Worth going back on.

**B6 — LanM not yet attempted.** Round-3 planning only; no manuscript consequence.

---

## 1. Resolved by finding the artifact

### DBTL2 ran design v9 — not a repeat of v10

Every one of the 69 round-2 conditions equals the corresponding row of
`design_matrix_v9.csv` **in row order**, to a maximum elementwise difference of
**5×10⁻⁸**. The design sat in `MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz`
at the repo root, never unpacked into `data/designs/` — which is why an earlier
search missed it and why we previously, and wrongly, described round 2 as "a repeat of v10".

We generated it ourselves: `design_quality_metrics_v9.yaml` records MaxPro Optimal
with Replicates, 2026-01-27T23:15:35, 69 × 4 = 276 runs, criterion 0.665; bounds in
`factors_v9.json`. So there was nothing to ask about its origin.

**Why it ran: answered 2026-10-08 (§0e).** The operator says round 2 repeated round 1's
design with only the Nd dose changed. Its use in round 2 was therefore an unintended
substitution, not a design decision.

*Still open in the questions doc as §1a:* whether the delivered concentration table
is the **as-pipetted** recipe. The v9 match tells us what was *intended*, not what
ended up in the wells.

### Round-2 concentrations

Recovered in full from the two delivered files. Only the recipe's provenance
remains open (§1a above).

### Round-1 processed outputs were not lost

They are present, and their regeneration is now verified by replay.

### Origin of the Figure 7 source image

Established as the Figure 5C panel exported from the manuscript Google Doc — since
**superseded**, because the raw 48-well data arrived on 2026-07-26 and Figure 7 is
now reproducible from it directly (`scripts/analyze_round2_48well_validation.py`).

### Round-1 label/column swap

A Methanol↔Succinate column swap was applied 2026-02-23 and **reverted** the same
day; the plate files are byte-identical to their pre-correction archives. No bench
action was involved.

> ✅ **The substantive question is ALSO closed — resolved 2026-07-27, corrected here
> 2026-08-04 (#196).** This block said the two round-1 files "still disagree about which
> column is methanol", that it was "live as §4-bis in the questions document" and that it
> was "a blocking item". All three are false: §4-bis has never existed, the item is not in
> the questions document (correctly — it is answered), and it is not blocking.
>
> The operator settled it: *"discard pipetting protocol that was suggested by claude. I used
> the concentration designs and built my own hamilton vantage files"* (Google Doc comment,
> 2026-07-27). The data agrees independently — `plate{1,2,3}.tsv` matches
> `design_matrix_v10.csv` exactly, while `pipetting_protocol_v10.tsv` is the transposed
> file that never reached the bench. `gap:r1_factor_identity_unresolved` is CLOSED and
> `README_FACTOR_IDENTITY.md` records which file is authoritative.

---

## 2. Resolved from instrument metadata in the delivered files

### 48-well reader, make/model/settings — Key Resources Table content

Read straight out of the Gen5 header in `05222026_top5_media_dbtl1.xlsx`:

> BioTek **Synergy H1**, serial **201105D**, Gen5 **3.10.06** · Plate type **48 WELL
> PLATE** · Setpoint **30 °C** (recorded 30.0–30.1 °C) · Runtime **48:00:00**,
> interval **0:20:00**, **145 reads** · Shake **double orbital, continuous, 807 cpm
> (1 mm)** · **Wavelengths: 600** · read speed normal, delay 100 ms, 8
> measurements/data point.

**This block is the template for the still-open instrument questions** (§3b–3d):
an export header exactly like it, for the round-1 run and the round-2 arsenazo run,
would close all of them at once.

It also carries a naming signal: this workbook writes its 600 nm channel as
**`abs600`** (and `Lagtime [abs600:600]`), while the round-2 arsenazo file writes
**`abs660`** — the two names differ by a deliberate digit in the same project's
conventions.

### Which channel the Biolog growth numbers come from

Verified against the raw reads: **876 of 876 wells match 740 nm exactly, none match
590 nm.** The 2026-07-23 manuscript comment agrees ("only biolog data was from
740 nm").

> ⚠️ Answering this did **not** settle the analysis. 740 nm turned out to be the
> wrong axis to pair with Nd — that is §2 in the questions document, and is the
> current blocking item.

### Which wavelength the arsenazo Nd readout uses — 660 nm

Established from the data, not from a document: Nd is an *exact* per-plate linear
function of `abs660` (fit residual **5.4×10⁻⁷ µM**) and essentially uncorrelated
with every 600 nm channel (|r| ≤ 0.31).

*Confirm-only, listed as §2d.* Note that `STATUS.md` asserts round 1 also used
"OD₆₀₀ @ 600 nm" and "Arsenazo III @ 660 nm, same 96-well layout" — but **no primary
instrument evidence exists for round 1** (see below), so that line is an assertion,
not a record.

### Round-1 growth timepoints

Recorded directly in the plate files as literal column headers
`OD600_17hrs / 30hrs / 46hrs`. No inference needed.

### Round-1 instrument metadata does not exist

An exhaustive search of every XML part of the round-1 workbook found **zero**
reader metadata. The file was hand-assembled (`Microsoft Macintosh Excel`), not
exported by an instrument. This is why §3c cannot be closed from the repository and
has to be asked.

---

## 3. Resolved by analysis — no bench data needed

### Do the Nd winners survive plate-control referencing? No.

Analysed in full; the conclusion and the remaining interpretation questions live at
§6a of the questions document. Summary: **zero of 69 conditions beat their own plate
control at t2**; 47 of 69 are significantly worse.

### Three errors in our own first version of that analysis

An adversarial re-review found three, all ours. Recorded here because one changed a
number we had already sent:

1. **"Only MPOB_035 survives (q ≈ 0.065)" was an artefact of our variance model.**
   Variance is not equal across the four plates (Levene **p = 5.7×10⁻⁴**; per-plate
   residual SD 0.0044 / 0.0050 / 0.0041 / 0.0054). Pooling into a single global
   denominator makes the noisiest plate look more significant than it is. Under the
   correctly specified **plate-local** variance MPOB_035 goes to **q = 0.108** and
   nothing survives. The count is **zero**, not one.
2. **"The plates agree well" is true at t2 but false at t3.** At t3 the between-plate
   SD (0.0095) *exceeds* the within-plate replicate SD (0.0065), and control
   absorbance differs across plates (ANOVA **F = 6.52, p = 0.007**) — a real plate
   effect, driven by plate 4 (residual SD 0.0151, ≈2.8× plate 3). The t2 statement
   stands; we should not have generalised it.
3. **We had not used the abiotic controls in that contrast.** On (biotic − abiotic)
   absorbance at t2, **3 conditions beat control** and MPOB_035 collapses to
   **q = 0.86** — a third answer. A biotic-only number therefore cannot be quoted as
   *biological* Nd removal, and we stopped doing so.

**Power framing, which supersedes any "refuted" language.** With n = 4 and this
noise the design detects only differences above about **1.0 µM** (80% power), while
the published winners' effects are **0.27 / 0.24 / +0.13 µM** — four- to eightfold
below it. The data therefore **bounds** the effect rather than disproving it.

A related count correction: `ctrl_media` ranks **8th of 70** at t2 (an earlier
figure of 74th wrongly included the four arsenazo calibration standards). At t3 it
ranks 44th of 70.

### Withdrawn question: was MPOB_035 interesting on other grounds?

Withdrawn — it does not survive the corrected analysis. Superseded by §6a-iv, which
asks about MPOB_002 / _007 / _053 from the abiotic-corrected contrast instead.

### Were the arsenazo samples drawn from the Biolog cultures? Almost certainly not.

Tested because it would have invalidated the whole §2 framing. The Biolog kinetic is
**continuous and undisturbed** — 144 reads at a uniform 20-minute interval across
47.67 h, no gaps — with **no step at 3, 6 or 9 h**. Withdrawing supernatant shortens
the path length and drops the reading proportionally; removing even a third of a
well would appear as roughly a 70σ negative step against this plate's noise. The
observed changes at those times are +1.3σ to +2.2σ and *positive* — ordinary growth.

> ⚠️ **Inference, not testimony.** Left open as §2f–2h because only the bench can
> confirm it, and because whether the two plates shared a preculture and incubator
> changes how the Biolog kinetic may be described.

---

## Appendix — data we already hold

Listed so nothing is re-sent:

- Round-1 OD₆₀₀ plate data + arsenazo III plates, 3 × 96-well, 288 wells.
- Round-2 Biolog PM08 raw reads (4 plates, 144 timepoints, 740/590 nm) and the
  per-condition rollup.
- Round-2 arsenazo Nd predictions **including** the paired abiotic controls at
  t1/t2 (delivered 2026-05-16) — this is what made the chemistry-vs-biology
  analysis possible at all.
- The round-1 protocol document, the v10/v16 design files, and the ART DBTL3
  bundle (model, metric tables, 70 recommendations).
- **The 48-well validation data — received 2026-07-26.** At
  `data/experimental/round2_validation/48well/` (7 files, pinned to commit
  `4f299a7`): the Gen5 workbook, the plate map, `clean_omics.py`, and the three
  derived growth tables. Figure 7 is reproducible from it.

## Verbatim operator answers — the primary record

Moved here 2026-07-31, when `docs/Qs_FOR_EXPERIMENTALISTS.md` was trimmed to pending questions
only. **Four of these existed nowhere else in the repository**, so trimming that file
without moving them first would have destroyed the only copy of primary evidence. They are
kept verbatim, with their original spelling, because a paraphrase of a collaborator's
answer is our interpretation of it and these are the record.

The old question numbers (1a, 2d, …) are given as they were at the time. They do **not**
match the A/B/C/D scheme the published document uses — that divergence is exactly why the
questions file is now keyed to the published IDs instead.

| old ID | date | answer, verbatim | what it settled |
|---|---|---|---|
| 1a | 2026-07 | *"this is the target concentration."* | The delivered concentration table is the TARGET, not an as-pipetted record. |
| 2a | 2026-07 | *"yes correct, these are two different sets of data but has the same media design"* | The Biolog growth plate and the arsenazo plate are different plates sharing a design — the finding that forced the Figure 8 retraction. |
| 2d | 2026-07 | *"we use abs660nm for arsenazo (after sample processing and adding dye), and OD600 is for biomass (with no sample processing and dye)."* | 660 nm vs 600 nm, and that the two reads are different sample PREPARATIONS — the basis for `mod:r2_arsenazo_od600`'s evidence note. |
| 2e | 2026-07-28 | *"It can be, but we already see close to 90% bioaccumulation at around 20 hours. moreover volume in the plate is limited (600ul), so we can only take limited samples"* | Redirected the request for later arsenazo reads; also the source of the 600 µL working volume. |
| 2f/2g | 2026-07-27 | *"biolog odin doesnt shake — the arsenazo assays were sampled from shaking plate."* | The two plates were differently AERATED, not merely different plates — a mechanism we had not found ourselves. |
| 2i | 2026-07 | *"all samples have 15uM Nd."* | No lanthanide-free condition exists in round 2, so round-2 data alone cannot separate "Nd gates growth" from "growth consumes Nd". |
| 4a | 2026-07 | *"30C shaking incubator."* | Round-1 plate incubation was shaken at 30 °C — which means the recorded cell clumping needs an explanation other than static incubation. |
| 4-bis | 2026-07-27 | *"discard pipetting protocol that was suggested by claude. I used the concentration designs and built my own hamilton vantage files."* | `plate{1,2,3}.tsv` is authoritative and the generated pipetting protocol is not; retired a blocking Methanol/Succinate question. |
| 7e | 2026-07-28 | *"to avoid plate to plate differences. each plate is at a different place in the incubator and may have different evaporation and different handling based on where it's in the incubator."* | Why replicates were co-located. A deliberate choice for a real reason — though our own data does not demonstrate the positional effect (F = 0.414, p = 0.746 on raw absorbance). |

**A5, round-1 working volume: 600 µL per well**, added after dividing the plate. Stated
directly by the operator. Our ~512.5 µL figure was an inference from a plate-division
assumption and was never a measurement. The question was withdrawn from the published
document in v3.6 after it had been left standing past the answer.
