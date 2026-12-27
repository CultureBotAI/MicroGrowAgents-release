# Public release: the clean tree and the owner's checklist

This page describes how the public code release is prepared from this private repository,
what was built and verified locally on 2026-11-16, and the steps that only the owner takes.
The decision behind it is in
[the release-content audit](RELEASE_CONTENT_POLICY_AUDIT.md#disposition-and-owner-decision):
this repository stays private, and a reviewed current tree goes to a new repository without
the old history.

Nothing on this page was published. No repository was created, nothing was pushed outside
this repository, no tag was pushed and no DOI was reserved.

## Owner decisions this page applies (2026-11-16)

- **Destination:** a new public repository, recommended name
  `CultureBotAI/MicroGrowAgents-release`. The owner creates it and decides when it goes
  public. *(2026-12-24: created, private, on the owner's word; public since 2026-12-25. See
  "State of the release" below.)* *(2026-12-26, #2362: the two repositories swap names. This
  repository is now `CultureBotAI/MicroGrowAgents-dev`, and the public one is to take the name
  `CultureBotAI/MicroGrowAgents`.)*
- **First tag:** `v1.3.0` (owner decision of 2026-11-20, #1603): public tags continue this
  repository's sequence (`v1.0.0` to `v1.2.0`) instead of restarting. The licence email of
  2026-10-30 names the disclosed software "MGA v1.0.0"; whether a later version needs a word
  with the IP Office is the owner's call.
- **Archive:** from Zenodo's GitHub integration on that tag.
- **Release reviewer:** named by the owner. *(2026-12-24: the owner.)*
- **Scope:** Round 3 is not part of this release (owner decision of 2026-11-16, above).

## Owner decisions of 2026-11-17

Recorded as rules under `clean_tree.publication_exclusions` in the registry, each with its
issue and reason. The files stay in this repository; only the public tree leaves them out.

- **Internal material**
  ([#1620](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1620)): left out are
  `.claude/settings.json`, the AI-session records (`.claude/provenance/sessions/`, its
  index `SESSIONS_INDEX.md` and one session manifest that records a machine name),
  `notes/`, `outreach/` and a stray `.md.tmp` file among the prompts. One note ships:
  `notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md`, a preregistered evidence source that
  `provenance/prereg/evidence_sources_v1.json` pins by SHA-256 (a `keep` entry of the
  `notes/` rule). The design prompts under `.claude/prompts/`, the labelled synthetic test
  key and the institutional host names stay. `src/microgrowagents/provenance/builder/model_attribution.py`
  still cites the session manifests as corroboration; in the public tree that text points at
  files it does not carry. Organism-programme
  content is separate work: pull request #1549 removed it from this repository (2026-11-20)
  instead of a rule here, and `check-manuscript-content` now rejects organism-workspace content.
- **Round-3 material** ([#1574](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1574)):
  left out are the Round-3 catalog `round3_primary_data_manifest.json`, the Round-3 result
  records, and the scripts that compute or acquire them, with the tests that import them.
  The Round-3 design code, the Round-3 manifest builder (the package imports it), its gap
  and plan records, and the checksum-only history record stay. *(Superseded 2026-11-19 by
  #1670: the design code, the manifest builder and the checksum-only record are left out
  too; the gap and plan records stay. See the registry.)*
- **CI workflows** ([#1607](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1607)):
  `.github/` is left out. v1.3.0 ships without CI; a workflow written for the public
  repository can be added after release.
- **Links into this repository and version tags**
  ([#1602](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1602),
  [#1603](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1603)): links are kept, and
  the README says that `#NNN` references and repository links point to the private
  development repository and that public tags continue its sequence. *(2026-11-20, #1603: the
  first public tag is `v1.3.0`, after this repository's `v1.0.0` to `v1.2.0`, replacing the
  2026-11-17 choice to restart at `v1.0.0`.)* No `microgrowagents` package is on PyPI or
  TestPyPI (checked 2026-11-17). *(2026-12-26, #2362: since the name swap, links to issues, pull
  requests, tags and commits carry this repository's new name, `MicroGrowAgents-dev`. A file
  link to `main` keeps the public name when its target is in the public tree. Files whose
  bytes are fixed by a recorded hash keep the old form, and the README says how to read it.)*
- **Home-directory paths, Drive locators and email addresses**
  ([#1602](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1602)): redacted in this
  repository by pull request #1636 (merged 2026-11-18): home paths in unpinned files, the
  collaborator's Drive locators, and the literature-API contact address, which now comes
  from `MGA_CONTACT_EMAIL`. Pinned and hash-bound records, working Drive configuration and
  the service account's address are owner decisions listed in #1636. Contact addresses in
  documentation stay.
  *(2026-11-20, "Targeted" and "Withhold": the remaining items are settled.)*
  - **Private Drive IDs are withheld by the builder** (`clean_tree.drive_withholding`). The
    files that `download.yaml` and `download_ber_cmm_am1.yaml` name are readable by anyone
    with the link (#135), so shipping their IDs would publish them. Every Drive file, folder
    or shared-drive ID in those two files, `scripts/gdoc/verify_drive_snapshots.py`,
    `scripts/export_cmm_sheets.py` and `scripts/check_drive_locations.py` that
    `download_public.yaml` and `download_taxonomy.yaml` do not also name is replaced, in every
    shipped file, by `withheld-1602-NN-not-public`. The build refuses to finish if such an ID
    survives in a source (#1728). `RELEASE_MANIFEST.json` records how many
    were replaced in which file, never an ID. This repository keeps the IDs, so `just
    download` works here. In the public copy only `just download-public` and the taxonomy
    download work; the rest of the data comes from the Zenodo deposit.
  - **The service account is not named.** The gdoc scripts take its address from the
    credentials file; docs and download configurations describe it.
  - **Kept:** home-relative credential defaults (`~/Documents/…`, no user name, as #1636
    left them); the personal address where it is a contact line; hash-pinned records. Gap
    records keep their bytes in this repository, where the freeze pins them; in the public
    tree one is masked (below).
  - **User names in home paths are masked by the builder**
    ([#1732](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1732), 2026-11-22;
    `clean_tree.home_path_masking`): in `round2_primary_data_manifest.json`, one gap record and
    four 2026-10-06 historical-recovery records, which nothing in the public tree pins,
    `/Users/<name>` becomes `/Users/<user>` (and `-Users-<name>-` in Claude project paths,
    #1737). The build refuses if a shipped file pins a masked file. Records the public tree
    pins by hash (`input_data_manifest.json`, the licence-audit receipts,
    `historical_recovery/2026-09-13.json`) keep their bytes; this repository keeps the
    originals.

## Owner decision of 2026-11-19

ART and Round 3 move to the follow-up paper
([#1670](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1670), extending #1574).
*(2026-11-22, [#1745](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1745): ART's
held-out score stays in this release as an external comparison. Its cross-validated metrics
and Round-2 training table stay deposit entries, and the prediction-error supplement and the
ART score statements stay in the tree. ART's recommendations and Round 3 stay out.)*
*(2026-11-24 and 2026-11-25, #1787 and #1805: ART's 590 nm run replaces that run. See "The
earlier ART run leaves the release" below.)*
Recorded as `#1670` rules under `clean_tree.publication_exclusions` and as
`clean_tree.withdrawn_additions` in the registry.

- **Left out of the public clean tree:**
  - the checksum-only record of the 42 Round-3 files;
  - the Round-3 fixed-factor design code, with its entry point and tests;
  - the Round-3 provenance-manifest builder. The package's `provenance.builder` still
    imports without it, and its `build_round3` then refuses with a pointer to #1670.
- **No longer added:** ART's `recommendations_70.csv`. *(2026-11-22: the deposit candidate
  of that date drops it with the training-fit metrics and the index, and its hash record and
  the record's tooling leave the tree with the superseded candidates, #1713 and #1670.)* The builder still
  requires `--data-root`, although nothing is added from it now.
- **Kept:** `provenance/rounds/round3_gaps.yaml` and `provenance/plans/round3.yaml`. The
  provenance builder's gap loader reads every round's list, and the instrument-assay gate reads
  the plan. *(2026-11-23, #1680: the plan record holds the plan only; see the decisions of 2026-11-23 below.)*
- **`STATUS.md` stays in the tree.** Package code, gates and tests read it, so it cannot be
  left out. Its Round-3 result values were copies of the Round-3 records; since 2026-11-19 it
  points to those records instead of repeating them (#1670). *(2026-11-23, #1672, #1679: it no
  longer states the gate outcome or what ART recommended; see the decisions of 2026-11-23 below.)*

## Owner decision of 2026-11-20

No Round-3 file identity ships
([#1709](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1709)). Recorded as `#1709`
rules under `clean_tree.publication_exclusions`, with their test modules under
`dependent_exclusions`.

- **Left out of the public clean tree:**
  - the superseded deposit candidates of 2026-10-13 and 2026-10-15, which list the 42 Round-3
    files by path, size and SHA-256, with their pages;
  - the scripts that generated them (#1406, #1440) or stage and inspect their stages (#1411).
- *(2026-11-22, #1713 step 2: only the current candidate ships.)* The candidates of 2026-11-16
  and 2026-11-19, the 2026-11-16 page, their generators and tests leave too, and so does the
  hash record of ART's recommendations with its generator (#1670). The 2026-11-16 candidate
  carried the set-level Round-3 fingerprint, and both carried ART's file hashes. The tests of
  the 2026-11-22 candidate that regenerate it from the 2026-11-19 record skip in the public
  tree (`tests/release_tree.py`); its checks of the shipped file run there.
  *(2026-11-25, #1805: the 2026-11-22 candidate is superseded and leaves too. No candidate
  ships until its successor is recorded.)*

## Owner decisions of 2026-11-23

These settle four findings from the reviews of the #1670 change
([#1677](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1677), [#1672](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1672), [#1679](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1679), [#1680](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1680)).

**SHA-256 values of the ART files that are not in the release** (the recommendations, the
training-fit metrics, the artifact index and the model; the redacted index's value is
searched for too, and is in no file of the public tree):

- **Kept, as a recorded exception** (owner, 2026-11-23), listed under
  `clean_tree.art_identities_kept`:
  - `frozen_baseline.json` carries four. Two shipped records hold this file's own SHA-256:
    the run record of the prediction-error supplement, which is part of the held-out score
    material, and the round-2 shared-control sensitivity record. A public copy without the
    four entries would make both recorded digests stale.
    *(2026-11-25, [#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805): the
    prediction-error supplement was regenerated without its ART rows. Its script no longer
    reads `frozen_baseline.json` and its run record no longer holds this file's SHA-256.
    Since that day the file carries five: the fifth is the SHA-256 of the earlier ART run's
    cross-validated metrics, which no longer ship. The sensitivity record holds the hash
    of the baseline as it was before the 590 nm ART files were added (#1806), so no shipped
    record pins the baseline as it now is. The entries stay because the owner's ruling
    keeps them (#1677), not because a pin would go stale.)*
  - `provenance/frozen_distribution/availability.json` carried two, for the artifact index
    and its redacted copy. Since the owner's ruling on #1759 (below) the public tree ships
    that file without the entry, so `frozen_baseline.json` is the only file with a value.
    The deposit's derivation record carries the index's two values as before (#1741).
- **The builder enforces it.** It reads the values from the two inventories as the source
  commit has them, so it still knows the redacted copy's value, and refuses a tree
  in which:
  - another file carries one in its bytes, or a listed file carries a different number;
  - a file is itself one of those files, or a file name or symlink target spells a value;
  - the manifest would carry one.
- **What the check does not cover.** It searches for the full hexadecimal value, in either
  case. It does not find a prefix, a value split across lines or another encoding. A count is
  of distinct values. The set is the list of entities the registry names, so a file pinned
  later is covered only once it is named there. Without the rule the builder runs no check;
  a test requires the rule in the tracked registry.
- **Left out:** `provenance/deposit/clean_tree_build_2026-11-16.json` and
  `clean_tree_build_2026-11-18.json`, the records of the two rehearsal builds. Both predate
  #1670 and name ART's recommendations by path and SHA-256. Nothing pins them. They stay in
  the development repository.

**Round-3 statements** (owner instruction of 2026-11-23 to address #1672, #1679 and #1680):

- **`provenance/plans/round3.yaml` holds the plan only** (#1680, [#1761](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1761)). It keeps
  the planned integration window, the first 144 reads, and gives no read time; nor do the
  round-3 modality records in `src/microgrowagents/schema/measurement_modalities.yaml`. The
  read times, their offset from round 2's and the outcome of the inclusion gate are in the
  Round-3 records, which are left out.
- **Gate outcome** (#1672). `STATUS.md`, `README.md`, `docs/EXPERIMENTALIST_QS_RESOLVED.md`,
  `docs/INSTRUMENT_ASSAY_MAP.md` and `docs/MANUSCRIPT_CONTRIBUTION_MAP.md` no longer state
  the outcome of the Round-3 inclusion gate. They still record the decision history: the
  owner's decision of 2026-10-12 on how the round would be reported, and the removal of the
  round from this release on 2026-11-16.
- **What ART recommended** (#1679). `STATUS.md` no longer repeats it: the top prediction,
  the count of recommendations predicted to gain, how the ranges narrow, and the
  near-duplicate designs.
- **Round-3 arsenazo observations** ([#1760](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1760)).
  `docs/EXPERIMENTALIST_QS_RESOLVED.md` and the C3 row of `STATUS.md` point to #1520 instead
  of repeating them.
- **ART's model-performance figures stay in `STATUS.md`** (owner, 2026-11-23): the held-out
  score (#1745), with the training fit and the spread across unseeded draws.
  *(2026-11-24, #1787: `STATUS.md` now gives the 590 nm run's score and no figure of the
  earlier run.)*

**Still in the public tree:**

- **Content of the dropped ART claims outside the builder.** `STATUS.md` names the three
  dropped claim IDs and states one caveat that a dropped claim made. `STATUS.md` and
  `provenance/plans/round3.yaml` give the exploit and explore split of the 70 designs.
- **Prose about the supporting archive.** `provenance/frozen_distribution/README.md` and
  `docs/ZENODO_DEPOSIT.md` say that the archive holds ART outputs and the model.
- **Round-3 read timing.** Two lines of `STATUS.md` give the execution dates and read timing
  of the round.
- **The operator's remark on the arsenazo reads**, quoted verbatim in
  `docs/EXPERIMENTALIST_QS_RESOLVED.md` and the C3 row. It names both rounds.
- **ART's feature importance for one factor**, once, in `docs/PQQ_STORY.md`.
  *(2026-11-25, [#1813](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1813): no
  longer. It was a figure of ART's earlier run and stood in two documents, this one and
  `docs/MANUSCRIPT_ISSUES_TRIAGE_2026-08-29.md`. The owner decided it goes, now that the
  590 nm run replaces that run; both documents keep the sentence without the number.)*

## The Round-2 manifest builder ships as the release view (#1756)

Found while addressing #1677 ([#1756](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1756)). Owner decision of 2026-11-23: the
public copy is stripped by the tree builder, and the stale pins named below are
accepted. The
alternatives put to the owner were to split the private source, to record an exception, or
to wait for the successor candidate. The registry records the decision under
`clean_tree.record_stripping`.

- **What is removed.** `src/microgrowagents/provenance/builder/round2.py` held, as source
  text, the seven records that the deposited Round-2 copy drops: the records of the four ART
  files that are not in the release, and the three claims about ART's recommendations. The
  tree builder removes them from the public copy, with the eight list entries in the source
  that refer to them. The views record lists 12 pruned references: these eight, and four in
  the reproducibility summary, which the builder computes.
- **Result.** With the records removed, the builder's Round-2 output equals the release view
  of the full manifest, apart from the build timestamp. A test checks this. So the public
  copy of the builder states nothing about ART's recommendations that the deposited copy
  does not. Other kept files are not covered by this: see "Still in the public tree" above.
- **What stays in the builder, as in the deposited copy.** Kept records keep their prose.
  The 740 nm ART run keeps its name, its exploit and explore parameters, its
  nondeterminism notes and its model-fit entries; the ART agent, the round summary and the
  reproducibility statement mention the run. Until 2026-11-24 one kept claim also
  named a dropped claim; that sentence was rewritten for #1787.
- **Since 2026-11-24 the builder is ahead of the deposited copy.** It records the 590 nm ART
  run (one activity, two files) and has the rewritten claim sentence. The Round-2 copy of the
  2026-11-22 candidate has neither. Until the successor candidate, a public rebuild gives the
  release view of the current builder, not the deposited copy. *(2026-11-26, #1755: the
  Round-2 copy of the 2026-11-26 candidate is made from the manifest the current builder
  builds, so the two agree again in which records they hold.)* *(2026-12-01: so is the
  Round-2 copy of the 2026-12-01 candidate, made from a build at commit `ac115138`, after
  the builder changes of #1823, #1837 and #1847. The copies of the 2026-12-04 candidate were
  made the same way from a build at commit `d81afa14`, and those of the 2026-12-21
  candidate from a build at commit `c5861fd1`; the candidates of 2026-12-22 and 2026-12-23
  carried the same copies. The copies of the current candidate, of 2026-12-24, were made from a
  build at commit `606501a2`, which holds a corrected gap text (#2337).)*
- **The trade-off.** The public source of the builder now differs from the source that
  built the manifests of record. A public rebuild gives the release view, not the manifest
  of record. The views script (`scripts/adhoc/build_deposit_manifest_views_20261122.py`)
  expects the full manifest and stops with its stale-rule error on a public build, because
  the seven records are already absent.
- **How it is done.** The records are located in the syntax tree and cut out as whole lines.
  The build fails if the counts differ from the registry (4 entity statements, 3 claims,
  8 list entries), if a record shares its lines with other code, if an identifier remains
  as a value or in a comment, or if the result does not parse. The identifiers come from
  the views record, `provenance/deposit/manifest_views_2026-11-22.json`.
- **The forms the tool can remove.** In the builder's source there are four, and the
  registry gives a count for each under `removed`: an entity statement
  (`E(entity("<id>", ...))`), an activity statement (`A(activity("<id>", ...))`), a claim
  record in a list, and a bare identifier in a list. In a YAML file there is one: a list
  item that holds the identifier and nothing else on its line (`- <id>`, quoted or not).
  The activity statement and the YAML item were added on 2026-11-25
  ([#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805)). The current rule
  used neither when they were added. Since the same day it uses both: see the next section.
- **A kept record that points at a removed one is refused.** A removed identifier may not
  remain as a value of its own. So if a kept entity names a removed activity as its
  generator, or a kept claim names it as its asserter, the build fails. The kept record has
  to be removed too, or changed in the development repository.
- **YAML lists.** The optional part `yaml_lists` of the rule names files, each with the
  number of items to remove: `{"path": ..., "removed": n}`. The identifiers are the same
  ones. Each matching line is cut out whole. Comments and all other lines keep their bytes;
  a comment that names a removed record is not searched for and stays. The build fails if:
  - the number removed differs from the recorded one, or the recorded one is not a positive
    integer;
  - a path is listed twice, is absent from the tree, is a symlink, is the stripped builder
    or is a stale pin;
  - an identifier remains as a scalar of its own: a mapping key or value (the `gap_id` of a
    gap record, for one), an item of an inline list, or an item with a comment on its line.
    A longer string that mentions an identifier is prose and stays;
  - the source or the stripped text does not parse as YAML;
  - a list that held items is left empty. The record that holds the list has to go instead
    (#1754);
  - the parsed result differs from the parsed source by more than the removed items. This
    catches a line inside a block of text that only looks like a list item;
  - a shipped file holds the SHA-256 of the unstripped file. The search is for SHA-256
    values, not for Git blob IDs.

  The tree manifest records each path and count under `stripped_records.yaml_lists`, not
  the hash of the unstripped file.
- **Stale pins.** The registry lists the shipped files that hold the SHA-256 of the
  unstripped source, and the build fails if the set changes. When the decision was taken
  there were four: three inventories of the registered evaluation and one licence-audit
  listing, all snapshots of an earlier state. The builder has since gained the record of
  the 590 nm ART run (#1787), so those four pin an earlier version of the file, as they do
  for other members of the same inventories, and the list is empty. The semantic golden in
  `tests/test_provenance_builder_modules.py` also pins the unstripped builder's Round-2
  output; that test needs the development history and is skipped in the public tree.
- **The file in the development repository keeps the seven records.**

## The earlier ART run leaves the release (#1787, #1805)

Owner decisions of 2026-11-24 and 2026-11-25. ART's 590 nm run, made in November 2026
without design `MPOB_001`, replaces ART's earlier 740 nm run as ART's reported result. The
development repository keeps the earlier run's record and files. The release drops them.

- **The list of dropped records** is `provenance/deposit/round2_release_view_records.json`,
  with the decision for each. It holds the seven records dropped since 2026-11-22 and three
  more: the earlier run (`act:r2_art_run`), the record of its cross-validated metrics, and
  the closed gap about that run's files, whose only affected activity is that run. The
  owner decided that the release drops the run; dropping the gap is a consequence of that,
  not a ruling of its own. The record `env:art_external_2026_06` stays as recorded: no
  activity refers to it in either build, and it says only that ART's environment is outside
  this repository and cannot be rebuilt from the record. The registry's
  `clean_tree.record_stripping` now reads this list, not the 2026-11-22 views record.
- **What the tree builder removes.** In the public copy of the Round-2 builder: five entity
  statements, one activity statement, three claim records and one list entry. In four YAML
  lists, one item each: the run in the activity lists of two gap records, and the dropped
  gap in the gap lists of Round 2 and Round 3. The dropped gap's own file is left out.
- **One input is pruned from a kept record.** The earlier 740 nm benchmark activity lists
  a metrics record of the earlier run among its inputs. The release view removes that input
  from the list. The activity's description says, in both builds, which table the run read
  and that the release carries no file of that run. The benchmark's result file is not in
  the release. *(Corrected on 2026-11-25,
  [#1812](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1812): the script read that
  run's training-fit table and printed it in its report under a heading that calls it
  cross-validation; the development record listed the cross-validated record instead. The
  record now lists the table that was read, and the description states the wrong heading.
  No benchmark figure is computed from that table, and the results table has no ART row.
  The script's heading, docstring and help text are corrected too; no output that a replay
  compares changes, and the archived report, which the script's predecessor wrote, stays
  as it is.)*
- **Hand-written text that described the earlier run was reworded** in the development
  builder, so that it is true in both builds (#1811): the last sentence of the round
  summary, and the passage of the reproducibility statement about ART. Other kept prose
  that says ART is kept as recorded. The successor's views script will list each such field
  in its record, as the 2026-11-22 one did; the module that makes the view today lists only
  the fields that name a dropped record.
- **The view is checked.** `scripts/adhoc/round2_release_view_1805.py` makes the view from
  a full build. A test strips the builder and the YAML lists as the tree builder does and
  requires the stripped build to equal that view. The module refuses a kept record whose
  reference list pruning would empty (#1754).
- **Left out of the tree:** the two tracked files of the earlier run under
  `provenance/prediction_error_supplement/inputs/`; the dated records of the superseded
  2026-11-22 candidate, with their scripts and tests, and the record and script of the
  approved additions, which read them; and the scripts and the test module that hold the
  earlier run's figures. The registry gives each with its reason.
- **The error supplement** was regenerated without its ART rows, and the 590 nm summary
  now checks its factor columns against the 590 nm condition table. Neither script reads a
  file of the earlier run. Three shipped scripts still name one. The check of the 590 nm
  delivery (`scripts/adhoc/verify_art_590_delivery_1787.py`) compared the delivered table
  with the earlier training table; it cannot run in a public tree, which has neither the
  delivery nor that table. A staging helper of October 2026
  (`scripts/adhoc/prepare_deposit_sources_1411.py`) names the earlier training table's
  tracked copy as a source path. The benchmark script
  (`scripts/benchmark/run_dry_benchmark.py`) prints the first rows of an ART metric table
  into its report when one is present, and in a public tree none is. Two more scripts name
  files in the earlier run's folder that are not its outputs
  (`scripts/build_metric_sensitivity_table.py`
  and `scripts/analyze_round2_48well_validation.py`, #1780).
- **The hash that stays.** `frozen_baseline.json` keeps the entry of the earlier run's
  metrics file, with its SHA-256, as it keeps the entries of the other four ART files that
  do not ship (#1677). The builder refuses the tree if that hash sits in any other file.
- **The acceptance scan.** `scripts/adhoc/scan_built_tree_for_art_740_1805.py` reads every
  file of a built tree for the earlier run's file hashes, file names, record IDs and
  reported figures, and compares the result with a reviewed list. On the tree built for
  this change it finds the metrics hash only in `frozen_baseline.json`, the training
  table's hash nowhere, and no statement of the run's score. One other figure of the
  earlier run stood in two documents until this change: ART's feature importance for one
  factor. It was taken out on the owner's decision of 2026-11-25 (#1813) and is now one of
  the scan's search terms. The remaining mentions are by
  file name or record ID: in the registry, the list of dropped records, the tree's own
  manifest, tests that assert the absence, and dated notes in the tracking documents, some
  of which also describe the earlier run's ensemble or where its files were kept. The
  figures searched for are the three that were reported and every metric cell of the run's
  cross-validated table at several roundings; a hit on such digits in unrelated data is
  listed with what the number is there. The scan does not find a two-decimal rounding, a
  percentage, or a ranking in other words than "best fit". A reviewer searched the first
  tree by hand for the figures in other roundings and as percentages, and for the two
  files' bytes and hashes in other forms, and found none (#1811); nobody has searched for
  rankings in other words. Run it on the tree built for the release, from the development
  repository: `just check-earlier-art-run <tree>`. The scan and its list are left out of
  the tree, because they hold the
  figures as search terms.
- **The author-facing section** of the metric-sensitivity report also leaves the tree
  (owner decision of 2026-11-25, #1778). Its lines moved to
  `scripts/metric_sensitivity_author_notes.py`, which the tree leaves out. Without it the
  script writes the report without that section and changes no other output. With it, the
  report's bytes are as pinned. So a replay in a public tree gives a report whose bytes
  differ from the pinned ones by exactly that section; the report is not in the release,
  and the verifier reports such a difference as a warning (#1794). One sentence of the
  section also stands, in part, in the open gap record on metric heterogeneity, which
  predates this change and is not touched by it.
- **Until the successor candidate is recorded** the public tree ships no deposit candidate,
  and no deposited Round-2 copy matches the public builder. The successor's copy will be
  made from one build of the manifests of record at a commit that has these changes.
  *(2026-11-26, #1755: recorded. Until 2026-12-01 the tree carried the 2026-11-26 candidate,
  its views record, its selection record and its page, `docs/DEPOSIT_CANDIDATE_20261126.md`.
  The copies were made from one build of the manifests of record at commit `79cf24d4`.)*
  *(2026-12-01, owner decision of that day: until 2026-12-02 the tree carried the 2026-12-01
  candidate instead, with its views record, its selection record and its page,
  `docs/DEPOSIT_CANDIDATE_20261201.md`; the 2026-11-26 records stay in the development
  repository. Its copies were made from one build of the manifests of record at commit
  `ac115138`.)*
  *(2026-12-02, owner decision of that day: until 2026-12-04 the tree carried the 2026-12-02
  candidate instead, with its selection record and its page,
  `docs/DEPOSIT_CANDIDATE_20261202.md`, and the 2026-12-01 views
  record and derivation records, which it kept as payload; the 2026-12-01 candidate record,
  selection record, private-strings list and page stay in the development repository.)*
  *(2026-12-04, #1411: until 2026-12-21 the tree carried the 2026-12-04 candidate instead, with
  its selection record, its views record and its page, `docs/DEPOSIT_CANDIDATE_20261204.md`,
  and the derivation records of 2026-12-01, which it kept as payload.)*
  *(2026-12-21, #2054: until 2026-12-22 the tree carried the 2026-12-21 candidate instead, with
  its selection record, its views record and its page, `docs/DEPOSIT_CANDIDATE_20261221.md`, the
  owner's clearance of 2026-12-20, and the derivation records of 2026-12-01, which it kept as
  payload.)*
  *(2026-12-22, #2316, #1852: until 2026-12-23 the tree carried the 2026-12-22 candidate
  instead, with its selection record, its views record and its page,
  `docs/DEPOSIT_CANDIDATE_20261222.md`. It kept the clearance and the derivation records. The
  record of the 590 nm run's three model objects stays in the tree too: it gives their sizes and
  hashes, and the deposit no longer carries the files.)*
  *(2026-12-23, #2334: until 2026-12-24 the tree carried the 2026-12-23 candidate instead, with
  its selection record and its page, `docs/DEPOSIT_CANDIDATE_20261223.md`. Its views record was
  the 2026-12-22 candidate's, carried unchanged. The surveys archive of 2026-12-23 has its own
  record, decisions record and script, which the tree carries; those of the archive of
  2026-12-21 stay in the development repository.)*
  *(2026-12-24, #2338, #2337: the tree carries the 2026-12-24 candidate instead, with its
  selection record, its views record and its page,
  [`DEPOSIT_CANDIDATE_20261224.md`](DEPOSIT_CANDIDATE_20261224.md). It also carries the record of
  the archive of the evaluation reports that this candidate adds, the record of where the files
  that the execution accounts index are, and the scripts and tests of both. The records and the
  script of the surveys archive of 2026-12-23 stay in the tree, since the candidate carries that
  archive unchanged.)*

## Other identities of the ART files (#1759)

Found in the review of pull request #1757 ([#1759](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1759)). The owner asked for it to be
addressed, and ruled on 2026-11-23 that the redacted index's entry is removed. That ruling
is the only owner decision here: the removal of the byte sizes and the confinement of the
archive hashes are the handling chosen in #1757. The registry records all of it under
`clean_tree.art_other_identities`, with the ruling on the entry it concerns.

- **Byte sizes: removed from the bundle manifest.**
  `provenance/frozen_distribution/manifest.json`, the manifest of the supporting archive,
  listed the model, the recommendations and the training-fit metrics by entity ID and byte
  size. The public tree ships it without the three entries (17 members; the development
  repository keeps 20). *(2026-11-25, #1805: four entries and 16 members, since the
  cross-validated metrics of the earlier ART run left the release.)* The entity IDs stay in other kept files, among them
  `frozen_baseline.json` and the registry.
- **The redacted index: removed from two inventories.** The owner ruled on the first on
  2026-11-23; the second follows from it.
  - `provenance/frozen_distribution/redacted_manifest.json` listed it by path and byte
    size. The public tree ships that manifest with the three members that remain: two views
    and the derivation record.
  - `provenance/frozen_distribution/availability.json` pinned it as the view of the
    artifact index. Package code requires the views manifest to list every view the policy
    pins, so the policy's entry leaves with the manifest's (two entries remain). This follows
    from the ruling; it is not a separate one. That entry held the SHA-256 of the index and
    of its redacted copy.
- **What the removals cost.** The public copies of the two manifests no longer describe
  their archives. Each archive holds a file that the public manifest does not select, so
  the installer in the public tree refuses both. A reader of the public tree cannot fetch
  either archive: their Drive locations are withheld (#1602). `README.md` and
  `PRIVATE_VIEWS.md` under `provenance/frozen_distribution/` say so. Without the policy's entry, the frozen-baseline
  gate in the public tree reports the artifact index as missing, not as withheld; it passes
  either way.
- **No pin is broken, and no hash of an unstripped file is recorded.** No file in the public
  tree holds the SHA-256 of any of the three inventories. The tree manifest records each
  path and count, not the hash of the unstripped file, which would commit to what was
  removed. The build fails if a count differs from the registry.
- **Archive hashes: confined.** The SHA-256 of the supporting archive and of the
  redacted-views archive identify the archives, not the ART files. Neither archive is a
  deposit payload entry. The hashes stay in five files: the two manifests, two tests that
  assert them (`tests/test_frozen_bundle_984.py`, `tests/test_distribution_views_984.py`),
  and comments in `download_ber_cmm_am1.yaml`. The builder refuses a tree that carries one
  elsewhere, or that ships an archive.
- **Still named.** `docs/ZENODO_DEPOSIT.md` names the redacted index by path and calls it an
  approved separate view, in its record of October 2026. A comment in
  `download_ber_cmm_am1.yaml` says the exact view pins are in the availability policy. The
  registry names the redacted index in the rule that removes it. `frozen_baseline.json`
  keeps the artifact index's entry with its SHA-256.

## Files a public reader does not have (#1776, #1777)

Owner decision of 2026-11-24. The provenance manifests mark every file that was on the build
machine `IN_REPO`, tracked or not. A public reader has the public tree and the deposit only.

- **The 2026-11-22 deposit copies are unchanged.** In a public tree,
  `scripts/verify_provenance_manifest.py` reports the files a reader does not have as
  missing and fails on the Round-2 copy (and on the Round-1 copy once the deposit files are
  in place). No hash mismatches. The schema validation passes.
- **The copies of the 2026-11-26 candidate mark those records `NOT_RELEASED`** (#1755), a
  value the schema now defines, and so do the copies of the later candidates; the page of the current candidate gives the counts
  and the result of the verifier in a public tree. The verifier skips such a file when it is absent.
  `scripts/adhoc/deposit_copy_availability_1776.py` holds the step and its three checks: a
  walk over the availability values, a comparison of the copy with its input with those
  values and the pin digests blanked, and a comparison of every record left `IN_REPO` with
  the hash a reader gets from the deposit or from a built public tree. The hash, size and path of a marked file stay in the copy. The step
  is its own, after the release view and before the pins between the copies are rewritten:
  the public builder must reproduce the release view (#1756), and a rebuild reads
  availability from the reader's own disk. The views script does not call it yet.
- **Tried on the 2026-11-22 copies on 2026-11-24** (scratch copies; nothing was deposited):
  147 records marked (3, 50 and 94 by round; 139 distinct paths). In a public tree with the
  four copies the verifier then passes with 4 records verified (3 files) and the 18 deposit
  members reported as absent; with all 35 members in place it passes with 22 records
  verified (21 files).
- **A regenerated file is checked** (owner decision of 2026-11-24, #1794). When a file
  marked `NOT_RELEASED` is present, because a reader has regenerated it, the verifier
  hashes it. A match is reported on a line of its own; it is not added to the count of
  released files that match. A difference is a warning and never fails the check. A
  regenerated file does not make an absent deposit member in the same folder count as
  lost.
- **What the warning says of a difference.** It names the step that generated the file
  where the manifest records one, and gives a reason where a difference is unexpected. Of
  the 147 marked records:
  - 48 are frozen: such a file cannot be regenerated, so a different file at its path is
    another file. The warning says so, whatever the class of its step (34 of the 48 come
    from generative, human, physical or nondeterministic steps, and 12 are inputs).
  - 2 more are inputs that no step generated.
  - 70 come from a deterministic or seeded step whose replay is compared byte for byte:
    the same bytes are expected.
  - 15 come from a deterministic or seeded step whose replay is compared by a numeric
    tolerance or as a set. The warning names that comparison and does not call the bytes
    expected.
  - 12 come from tolerance-reproducible steps. The warning gives no reason for these: a
    difference is expected.
- **Why a difference only warns.** A reader cannot tell from the bytes alone whether a
  regenerated file is an imperfect replay or a wrong file, and for 27 of the records a
  byte difference is expected. The decision was that none of them fails the check.

## Licence scheme

Recorded in [#722](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/722) and
[the deposit guide](ZENODO_DEPOSIT.md):

- **Code:** Berkeley Lab Non-Commercial Use Only License. `LICENSE` names no version; the
  curated-inputs notice still calls it "v2.0", and [the licensing page](LICENSING_MODEL.md)
  says where that label comes from
  ([#1782](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1782)). A separate
  commercial licence is available from Berkeley Lab.
- **Project data:** CC BY 4.0 is planned, subject to source-specific terms. The clean tree
  declares no data licence beyond what its files already state. One such statement exists:
  the owner set CC BY 4.0, with source terms kept, for the seventeen sheet TSVs on
  2026-11-27 ([#1779](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1779)); the
  `terms` entry of
  [`provenance/sheets_cmm/MANIFEST.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/sheets_cmm/MANIFEST.json)
  is the record.
- **Third-party exceptions are preserved.** The builder changes no notice file. The
  exclusions for CAS-derived columns, the CC BY-NC article excerpt, KEGG-derived maps and
  the CC BY-SA taxonomy sources stay as
  [`provenance/curated_inputs/NOTICE.md`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/curated_inputs/NOTICE.md)
  states them.

The tree's `LICENSE` is the tracked `LICENSE` of the source commit unless the build is given
`--licence-file`, which replaces it with that file's bytes, unchanged. *(2026-11-20, #1605: the
tracked `LICENSE` now carries the signed licence for LBL IPO 2027-011 word for word, so no
`--licence-file` is needed. `provenance/licensing/signed_licence_ipo_2027-011.json` records the
signed originals' hashes and the comparison.)*

## The builder

`scripts/adhoc/build_public_clean_tree_20261116.py` writes the tree from one full commit
SHA.

- **It reads Git blobs, not the working tree.** Untracked files, uncommitted edits and
  local configuration cannot enter the tree. Git runs with replacement objects disabled and
  without inherited `GIT_*` variables. There is no `.git` directory in the output.
- **It is reproducible.** Two builds of one commit give the same bytes and the same
  `tree_sha256`. The manifest holds no timestamp and no absolute path.
- **It applies the release scope** from
  `provenance/deposit/release_scope_2026-11-16.json` as that file stands at the source
  commit:
  - it leaves out the follow-up-paper paths;
  - it leaves out the paths of the owner's publication decisions
    (`clean_tree.publication_exclusions`). Each rule must name its decision issue and a
    reason;
  - it leaves out the test modules that cannot run without those paths, each with its
    reason in the registry. `tests/test_round3_lineage.py` also checks the Round-3 manifest
    builder, which the public tree no longer carries (#1670); those checks are not in the public tree
    ([#1619](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1619));
  - it removes the left-out paths from the list files named in the registry. Each filter
    must remove at least one line, and no left-out path may remain in a filtered file;
  - it adds the gitignored files named in `kept_in_scope`, after checking their bytes
    against their hash records. Since 2026-11-19 (#1670) that list is empty:
    `recommendations_70.csv` is no longer added.
- **It refuses before writing anything:** an abbreviated or symbolic commit, an existing
  output directory, a rule that matches nothing, an added file whose bytes differ from its
  hash record, paths that collide when case is folded, a path inside a symlinked directory,
  a symlink whose target is absolute or leaves the tree, and a `LICENSE` that is a symlink.
- **It builds into a temporary directory** beside the output and renames it into place only
  on success, so a failed build leaves nothing.
- **It writes `RELEASE_MANIFEST.json`** at the tree root: every file with its SHA-256, size
  and mode, what was left out, filtered and added, and a `tree_sha256` over the sorted
  listing of mode, content hash (or symlink target) and path.
- **It says which pinned files of the plan manifests the tree carries**
  ([#2338](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2338), 2026-12-23;
  `clean_tree.plan_manifest_pins`). Each `provenance/prereg/protocol_manifest_*.json` pins
  files by SHA-256 as they were when its plan was frozen. The tree is built from a later
  commit, leaves some files out and rewrites a few, so not every pin matches a file of the
  tree. Under `plan_manifest_pins`, `RELEASE_MANIFEST.json` gives for each plan manifest:
  `members` (how many files it pins), `unchanged` (how many the tree holds with the pinned
  bytes), `changed` (the paths the tree holds with other bytes) and `absent` (the paths it
  does not hold). A changed path says whether the file already differed at the source commit
  (`differs_at_source_commit`: it was edited after the plan was frozen) and whether this
  build rewrote it (`rewritten_by_build`). An absent path says whether the source commit
  tracks it (`tracked_at_source_commit`: a rule left it out) or not (it was removed or
  renamed before the commit). No file is changed for this record: the plan manifests keep
  their bytes, and the record holds paths and counts only. The build refuses a pattern that
  matches no kept file and a matched file that is not a plan manifest. It also refuses to
  write a manifest whose lists of rewritten files (the filtered, masked, withheld and
  stripped files, and a replaced licence) are not exactly the files whose bytes it changed
  ([#2340](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2340)).

~~~bash
uv run python scripts/adhoc/build_public_clean_tree_20261116.py build \
  --source-commit <full 40-character commit> \
  --output-dir .temp/public-clean-tree/<name> \
  --data-root <checkout that holds outputs/> \
  [--licence-file <signed licence, as a text file>]

uv run python scripts/adhoc/build_public_clean_tree_20261116.py verify \
  --tree <tree> --expected-tree-sha256 <tree_sha256 printed by the build> [--committed]
~~~

`verify` recomputes the tree hash and the totals from the manifest and compares them with
the stored values and with `--expected-tree-sha256`. It re-hashes every file, checks the
executable bit, and reports unlisted files and empty directories. It ignores only the
top-level `.git`. With `--committed` it checks the blobs of `HEAD` in the tree's own Git
repository instead of the working files: that is what a push sends.
It also recomputes the record of the plan manifests' pinned files from the tree and names,
under `plan_manifest_pins`, each plan manifest whose record differs or is missing (#2338).
The reasons are checked as far as a tree without history shows them (#2340):

- `tracked_at_source_commit` against the manifest's list of files left out;
- `rewritten_by_build` against the manifest's lists of files the build rewrote;
- `differs_at_source_commit` only for a member the build did not rewrite, where it has to
  be true. For a rewritten member it rests on the build: the source commit's bytes are not
  in the tree, so `verify` cannot recompute it;
- the record's decision and reason against the registry in the tree; a difference is
  reported under `RELEASE_MANIFEST.json`.

`scripts/adhoc/verify_public_clean_tree_20261116.sh` runs the gates in an isolated copy, and
`scripts/adhoc/record_clean_tree_build_20261116.py` writes the tracked record of a build.

## Latest rehearsal (2026-12-24)

`provenance/deposit/clean_tree_build_2026-12-24.json` records a build of `bbae3772`, a commit of
the pull request that fixed what the rehearsal found (#2348): 4,085 files, 371 left out, built
twice with identical results, every one of the 19 gates at its expected exit, and the default
suite with 0 failures. The suite ran in three parallel parts; the verifier script runs it in one
process. The record stays in the development repository, like the two before it: it lists every
path that the tree leaves out.

The rehearsal began at `5ec0e836`. There the tree failed its own type check, because a shipped
script imported scripts that the tree leaves out
([#2346](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2346)). It also practised the
later steps of the checklist below, on one machine:

- **Steps 9 and 10:** the tree was committed, pushed to a local folder in place of GitHub, cloned
  back and verified. Every file was identical.
- **Step 13:** a local `v1.3.0` tag was archived, unpacked outside any Git repository and
  installed. It reported `1.3.0`.

Steps 7, 8, 11 and 12 act only on GitHub and Zenodo, so nothing of them was tried. The release
build is repeated from the `main` commit the owner chooses.

## Rehearsal of 2026-11-18

*(2026-11-23, #1677: the two rehearsal records named in this section and the next are left out
of the public tree. They are in the development repository.)*

`provenance/deposit/clean_tree_build_2026-11-18.json` records a build of the publication
rules (pull request #1641) on top of the merged #1623, #1624 and #1636: 3,679 files, 227
left out, built twice with identical results, every one of the 19 gates at its expected
exit, and the default suite with 0 failures. Like the earlier record, it describes a
branch commit; the release build is repeated from the `main` commit the owner chooses.
It predates #1670: in that build `recommendations_70.csv` was still added, so its file
count and tree hash are not those of a build that applies #1670. The section below
describes the first rehearsal.

## What was built and verified on 2026-11-16

The numbers of the local build are in `provenance/deposit/clean_tree_build_2026-11-16.json`:
source commit, file count, tree hash, what was left out, and the result of every gate with
its expected exit status. The record describes a build of an earlier commit, so it is
committed after that commit and is not part of the tree it describes.

That build is a rehearsal. Its source commit is on the work-package branch. A squash or
rebase merge gives the content a new commit identity, and later merges change the tree.
**The release build must be repeated from the commit of `main` that the owner chooses**, and
that commit is the one to cite.

The gates are those of the fresh-clone check recorded on
[#20](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/20) for an unpopulated clone,
plus the repository's own gates and the default test suite. They ran in a copy of the tree,
committed to a throwaway local repository (with `core.autocrlf` off) and installed into its
own environment, so the built tree stayed pristine.

Expected differences from that check, recorded in the gate table:

- **`hash_input_data --verify` exits 1,** as it did on #20 in an unpopulated clone: the
  gitignored inputs are absent.
- **Frozen entities present:** 1 of 62, as in the fresh clone. *(Until 2026-11-19 the clean
  tree had 2, because it carried `recommendations_70.csv`; #1670 took that file out.)*
- **Five tests fail for want of this repository's Git history** (#1601): the pinned-digest
  test of the provenance builder and four tests of historical lock-file reads. The
  fresh-clone check ran in a clone with the full history; the clean tree has none by
  design. *Since 2026-11-17 (pull request #1623, #1627) these five skip in a tree whose
  `RELEASE_MANIFEST.json` declares no history, and a counterpart test checks there that
  the builder degrades honestly.*

Tests whose subject the tree leaves out by an owner decision (the workflows under
`.github/`, `.github/copilot-instructions.md`, `.claude/settings.json`,
`round3_primary_data_manifest.json`; 14 test functions) are marked with
`tests/release_tree.py`. They skip only when the tree's `RELEASE_MANIFEST.json` declares a
clean tree (`git_history: none` and a tree hash), records the path as left out, and the file
is absent; everywhere else, including a public repository that later adds the file back,
they run.

## Release checklist for the owner

Each step is the owner's. Steps 1 to 6 are local; steps 7 to 13 act on GitHub or Zenodo.
No agent runs any of steps 7 to 13 without the owner's yes to that step.

**State of the release (2026-12-26)**

- The owner chose `8a4a75dc` as the release commit. Its tree was built twice and passed every
  gate and the suite (tree_sha256 `382690e83f09028f8900c926837f31fc07f54e19462250b9245e4aaf456e9b08`).
- Steps 7 to 10 were done for that tree, each on the owner's yes. The repository is private with
  Actions off; its first commit is `12f80f099377b3d7d67cc37ef1b361f99f9bb3cb`, and a fresh clone
  equals the built tree.
- Before step 11, the pushed tree was read as a visitor would read it. The setup texts told a
  reader to clone and install from the private development repository
  ([#2353](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2353)). The release commit
  therefore moved to the merge of that fix, `26f4360b` (tree_sha256
  `fb1710c2018e7d84bce9e48a5c8ca871a98bc29ed42587453dfbbf85c9f59f75`). Steps 6, 9 and 10 were
  repeated for it, and its tree is the second commit, `f4b0b92903f246caad3a6b528cf2382e0534438b`,
  on top of the first.
- Step 11: the repository has been public since 2026-12-25, on the owner's yes. Signed out, the
  README's clone command gives the built tree, its untagged install command works, and Actions are
  still off.
- The same check requested the outside links of the public pages. Three were dead, and the README
  presented the audit's rubric as an outside standard
  ([#2359](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2359)). The release commit moved
  to the merge of that fix, `8306f352` (tree_sha256
  `04f4f3aa0e9b948e30cf207953a756a89928a25fc1e944e1c3fa2fc09d58a0ef`), and its tree is the third
  commit, `bd31c091257f97928508b86d9c916542d05088be`. A fourth dead link stays,
  in a notice that the deposit candidate pins
  ([#2360](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2360)).
- **The names swap** (owner decision of 2026-12-26,
  [#2362](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2362)). The package metadata and
  the manifest copies of the data deposit give `CultureBotAI/MicroGrowAgents` as the repository, and
  their bytes are fixed; with the swap that address is the public one. This repository was renamed
  `CultureBotAI/MicroGrowAgents-dev` on 2026-12-26 and stays private. The public repository's
  rename to `CultureBotAI/MicroGrowAgents` is not done and needs the owner's yes. GitHub redirects
  an old name only until it is used again, so from that rename on, a push or an issue sent to the
  old address reaches the public repository. Before it, every clone and script that uses the old
  address is updated, and the public repository is set to refuse new branches. The release commit
  moves to the merge of #2362's changes, and its tree goes on top as the fourth commit right
  after the rename.
- Steps 12 to 14 are not done: Zenodo, the tag and release, the record of the DOIs.

**Before building**

1. Merge the release pull requests into `main` (pull request #1549, which removed
   organism-programme content, merged on 2026-11-20). Confirm the public repository's name;
   then choose the release commit. `.zenodo.json` carries the repository's address,
   `https://github.com/CultureBotAI/MicroGrowAgents` (until the name swap of 2026-12-26, #2362:
   `https://github.com/CultureBotAI/MicroGrowAgents-release`)
   ([#1724](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1724)), and Zenodo reads that
   file from the release archive. Another name has to be written there, here and in step 7, and
   merged, before the release commit is chosen.
2. Put the signed licence for LBL IPO 2027-011 at a local path. Decide how it becomes the
   tree's `LICENSE`
   ([#1605](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1605)):
   - the content-policy gate rejects PDF and DOCX files in the tree, so the signed PDF and
     DOCX cannot be added as they are without changing that gate;
   - if the licence text equals the tracked `LICENSE`, the tracked file already is the
     licence and no replacement is needed;
   - if it differs, pass the text to `--licence-file`.
3. Settle what is still open under "Open before publication" below; the redaction of #1602
   changes what is in the tree, so it lands before building.
4. Check the version source for archives
   ([#1617](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1617), pull request
   #1624). The package version comes from Git tags, and Zenodo's and GitHub's source
   archives contain no `.git`. `.git_archival.json`, marked `export-subst`, lets an install
   from such an archive report the tag; in a local rehearsal it built `1.0.0` from a
   `git archive` of a commit tagged `v1.0.0` (the tag then planned), and `0.0.0` without the file. CI does not
   run that version step (#1634); step 13 checks it on the real download. If it fails
   there, set a static version for the release instead.
5. Name the release reviewer.

**Build and verify (local)**

6. Build from the release commit into a new directory. Record `source_commit` and
   `tree_sha256` from the build's output. Run
   `scripts/adhoc/verify_public_clean_tree_20261116.sh <tree> <new work dir> <tree_sha256>`
   and compare its gate table with the latest record,
   `provenance/deposit/clean_tree_build_2026-12-24.json` in the development repository. Every gate
   must give its expected exit.
   The source commit, the tree hash and the counts of files and tests differ, because the release
   commit is a later one.

**Publish**

7. **Create the empty repository** `CultureBotAI/MicroGrowAgents-release`, private at
   first, with no README, licence or other initial file. *(2026-12-26, #2362: it is to be
   renamed `CultureBotAI/MicroGrowAgents`; see "State of the release".)*
8. **Turn GitHub Actions off for the new repository** before the first push
   ([#1607](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1607)). Since
   2026-11-17 the tree carries no `.github/` directory, so no workflow ships; keeping
   Actions off is the guard against one being added by mistake. This repository's workflows
   were left out because they include:
   - a nightly job that files a GitHub issue whenever the suite fails;
   - an email alert step that reads repository secrets;
   - a documentation deploy that runs on every push to `main` and would publish a
     `gh-pages` site whose URLs point at this private repository;
   - a publishing workflow (manual dispatch only) and Dependabot configuration.

   Turn Actions on only after a workflow written for the new repository has been added and
   reviewed.
9. **Commit in the built tree and check before pushing**
   ([#1609](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1609)):
   - make sure the directory holds only the built tree: no `.DS_Store`, virtual
     environment or cache has appeared since the build (`verify --tree <tree>` reports
     unlisted files and empty directories);
   - `git init -b main`, then `git -c core.autocrlf=false add --force --all`, and commit.
     `--force` is needed because 13 files of the tree match `.gitignore` patterns, all of
     them licence-audit records (14 until 2026-11-19, when `recommendations_70.csv` left the
     tree, #1670). `core.autocrlf=false` keeps every file byte-identical;
   - run `verify --tree <tree> --committed --expected-tree-sha256 <tree_sha256>` and push
     only if it reports `clear`;
   - push `main`.

   **For a later tree,** once the repository has a commit
   ([#2356](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2356)): do not run
   `git init`, which makes an unrelated history that could only be force-pushed. Clone the
   repository into a new directory, run `git rm -rq .` there so that files the new tree no
   longer has go away, copy the new tree in (`cp -R <tree>/. <clone>/`), then add, commit,
   verify and push as above.
10. **Check what arrived:** clone the new repository into a fresh directory and run
    `verify --tree <clone> --committed --expected-tree-sha256 <tree_sha256>` there.
11. **Make the repository public** when the owner decides. First open the README on GitHub and
    check that every install command names the new repository. Once it is public, run the clone
    command and the untagged install command of the README signed out (#2353); the commands that
    name `v1.3.0` wait for step 13 (#2355). This step comes before Zenodo is
    enabled: "Zenodo can only access public repositories"
    ([GitHub: referencing and citing content](https://docs.github.com/en/repositories/archiving-a-github-repository/referencing-and-citing-content)).
    *(2026-12-24, #2347: this was step 13, after the release.)*
12. **Enable Zenodo for the new repository before making the release.** Zenodo's guide says
    it archives new releases of an enabled repository, so a release made earlier is not
    picked up
    ([Zenodo: enable a repository](https://help.zenodo.org/docs/vcs/enable-repository/)).
    - The citation metadata is in the tree: `CITATION.cff` and `.zenodo.json`
      ([#1604](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1604)). Before the
      real release, check on the Zenodo sandbox that the record shows the non-commercial
      licence (`other-nc`, [#1720](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1720))
      and both related identifiers: the preprint and the public repository.
13. **Tag `v1.3.0`** on that commit and create the GitHub release from the tag. The commit
    must carry exactly one `v*` tag: `git describe` reports the newest one, so a second tag
    would become the archive's version (#1635). Then download the release's source
    archive, install it in a fresh directory outside any Git repository and check that it
    reports `1.3.0` (step 4). `verify --tree` on the unpacked archive reports one mismatch,
    `.git_archival.json`, and exits 1: Git writes the commit and the tag into that file when it
    makes an archive. Any other difference is a real one. Last, run the commands of
    `docs/GETTING_STARTED.md` and `docs/NEW_PROJECT_SETUP.md` that name `v1.3.0`, signed out: the
    archive download and the tagged install (#2355). A later public tag has to be added to
    `PUBLIC_TAGS` in `tests/test_repository_addresses_2362.py`,
    `scripts/adhoc/scan_clean_tree_private_locators_20261117.py` and
    `scripts/adhoc/check_outside_links_20261225.py` before a page links to it: the checks take a
    link to any other release tag for one into the development repository (#2367).

**After publication**

14. Record the DOI that Zenodo assigns and the public commit in this repository's gap evidence, as the
    [deposit guide](ZENODO_DEPOSIT.md) describes under "Post-DOI repo steps".

## Open before publication

These were found while building and reviewing. Each is filed as an issue. The decisions of
2026-11-17 above settle #1574, #1607 and #1620; #1636 did the redaction of #1602. The tree
should not be made public before the owner decisions listed in #1636 are taken.

- **Home-directory paths, Drive locators and email addresses** in tracked files
  ([#1602](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1602)): redacted by pull
  request #1636; the rest was settled on 2026-11-20 (see the decisions above). The builder
  leaves out whole paths and rewrites text in only one way: it replaces withheld Drive IDs.
  Some kept files also still name left-out paths
  ([#1621](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1621)).
- ~~**The signed licence**~~ — settled 2026-11-20
  ([#1605](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1605)): `LICENSE` carries the
  signed text.
- **Provenance manifests without the history**
  ([#1601](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1601)). The builder of the
  round manifests reads earlier commits of this repository. In a tree without history the
  manifests rebuild with different text; the five tests that check them skip there (pull
  request #1623). *(2026-11-22: addressed.)* The deposit candidate of 2026-11-22 carries
  deposit copies of the Round-0, Round-1 and Round-2 manifests and the campaign index, with
  the public tree's Drive-ID placeholders and masked user names (#1733, #1732); the Round-2
  copy is a release view without the records of ART's recommendations (#1745). `provenance/deposit/manifest_views_2026-11-22.json`
  maps each copy to its manifest of record (`docs/DEPOSIT_CANDIDATE_20261122.md`).
  *(2026-11-25, #1805: that candidate is superseded and its records are left out of the
  public tree. The successor's copies are made from a new build of the manifests of record;
  the same check applies to them. 2026-11-26, #1755: the successor is the 2026-11-26
  candidate; its copies are recorded in `provenance/deposit/manifest_views_2026-11-26.json`
  and described in `docs/DEPOSIT_CANDIDATE_20261126.md`. 2026-12-01, owner decision of that
  day: the candidate of 2026-12-01; its copies are recorded in
  `provenance/deposit/manifest_views_2026-12-01.json`, and the 2026-11-26 records stay in
  the development repository. 2026-12-04, #1411: the candidate of 2026-12-04, whose records
  stay there too. 2026-12-21, #2054: the candidate of 2026-12-21, whose records
  stay there too. 2026-12-22, #2316: the candidate of 2026-12-22, whose records stay there too,
  apart from its views record. 2026-12-23, #2334: the candidate of 2026-12-23, which carried the
  2026-12-21 copies; its records and that views record stay there too. 2026-12-24, #2338, #2337:
  the current candidate is that of 2026-12-24; its copies were built again and are recorded in
  `provenance/deposit/manifest_views_2026-12-24.json` and described in
  [`DEPOSIT_CANDIDATE_20261224.md`](DEPOSIT_CANDIDATE_20261224.md).)* Before the release,
  regenerate the copies at the release commit with `--check`.
- **Version of an archive install**
  ([#1617](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1617)): addressed by the
  Git archival file of pull request #1624, checked locally; the real download is checked at
  step 13, with a static version as the fallback.
- **Citation metadata**
  ([#1604](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1604)): addressed.
  `CITATION.cff` and `.zenodo.json` carry the licensed title and the preprint's authors with
  their ORCID iDs. The preprint record gives no iD for one author; hers was confirmed by the
  owner on 2026-11-22 ([#1726](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1726)).
