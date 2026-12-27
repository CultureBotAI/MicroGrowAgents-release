# Candidate technical README: the deposit specification of 2026-12-24 (#2338)

This page records the deposit candidate of 2026-12-24 (`mga-deposit-2026-12-24`). It is the
current specification and the only candidate the public clean tree carries. It holds 97
payload entries, 6,487,338,675 bytes. It is the 2026-12-23 candidate with two changes, both by
the owner's decisions of 2026-12-23
([#2338](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2338)):

- **One archive is added: the evaluation reports of one registered cohort of trials.**
  `outputs/agentic_evaluation_reports/codex_units_v1_1_evaluation_reports_2026-12-24.zip`
  (4,097,919 bytes) holds what the execution account of the Codex units cohort v1.1
  ([`agentic_program_units_v1_1_execution_account.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/agentic_program_units_v1_1_execution_account.json))
  indexes and neither release held: four report folders and two receipts, its 21 files, and a
  README. The folders are the report of the completed cohort (the scores of each trial and of the
  deterministic comparators, the table by model group and arm, the summary and the audit of the
  traces), the descriptive statistics by model group, arm and endpoint, a diagnostic of the
  concentration units in the selected factors, and two plots of the frozen scores. The receipts are
  those of the cohort's audit and of its preservation. Each file is in the archive under the path
  the account gives it, so the account's hashes can be checked against it.
- **One receipt ships as a masked copy.** The preservation receipt holds a home path with a user
  name and is not released. The copy differs from it only in that path, where the user name is
  `<user>`, so it does not have the SHA-256 the account gives. The archive's
  [record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/evaluation_reports_archive_2026-12-24.json)
  gives the SHA-256 of both, and of every other file.
- **One archive, not 21 files.** Zenodo takes at most 100 files in one record, and the candidate
  already had 96 entries.
- **Terms.** The reports, the plots and the receipts were written by the project's code and carry
  the project's CC BY 4.0 data licence. The factor selections that the reports score and repeat
  were written by AI models in the trials and keep the terms of the trial records (below). These
  terms apply the owner's earlier decisions to the new files; the owner made no separate decision
  about them.
- **The deposit copies of the provenance manifests were built again**
  ([#2337](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2337)). The Round-1 and Round-2
  manifests describe one gap, about the knowledge-graph edges that the production database lost
  on loading, with a corrected text. The four copies, the masked result file beside them and
  their record have this candidate's date: `data/provenance/deposit_views/2026-12-24/` and
  `manifest_views_2026-12-24.json`. The masked result file has the bytes it had.
- **Everything else is carried.** The other 90 entries have the path, size and SHA-256 they had
  in the 2026-12-23 candidate.

A second record made for this candidate is not a payload entry: it says where each file that
the three execution accounts index is ([below](#where-the-files-that-the-execution-accounts-index-are)).

**The Codex trial records have their own terms** (owner decision of 2026-12-03). The responses and the
tool calls were written by an AI model, every record says so, and the records are not covered by
the project's CC BY 4.0 data licence. They are in the deposit only: neither the development
repository nor the public tree carries them. The records of the Claude trials are not in this
candidate. They are in the repository, in
[`provenance/trial_records`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/trial_records/README.md).

At least 55 of the Codex trial records repeat short excerpts copied from papers, which were part of the evidence
the model was given. The owner decided on 2026-12-04 that the excerpts can be published as they are
([#1917](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1917)).

The 2026-12-23 candidate and its records are history in the development repository. This page
repeats what a reader needs from that candidate's page, since the public tree does not carry it.

**What the rest of the payload holds.** It applies the owner's decisions of 2026-11-29 to
2026-12-23:

- **The archive of the fault-review surveys**
  ([#2334](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2334);
  `outputs/fault_review/fault_review_surveys_2026-12-23.zip`). It holds the two blank surveys of
  the fault-handling review as they were issued, and one table for each of the four returned
  copies with the marks in it. Under `model_reviewers/` it holds twelve more files: for each of
  three AI models and each survey, one table of marks and the model's reply that the table was
  read from, which gives the model's reason for each mark. Its README describes all of them.
- **The model reviewers are an exploratory addition, not human review.** They were asked after the
  returned copies were scored, they are not part of either round's declared review, and no
  registered result rests on them. A fourth model gave no copy, because another model answered in
  its place on every run; its replies are not in the archive.
  [`provenance/fault_review/README.md`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/fault_review/README.md) says how the
  models were asked and what limits the addition has.
- **The surveys' terms.** The surveys' own text and the four tables of marks of the returned copies
  carry CC BY 4.0. The answers the surveys quote, and the model reviewers' tables and replies, were
  written by AI models and keep the terms of the trial records. No file names a reviewer:
  each returned copy's table has a role label. The
  [decisions](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/fault_review_surveys_decisions_2026-12-23.json)
  say which files, how the copies are labelled and under which terms, and the
  [record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/fault_review_surveys_archive_2026-12-23.json)
  gives each file's identity. Not in the archive: the four returned Word files, the reviewers'
  written comments, the keys the copies were compared with, the model reviewers' filled Word copies
  and the tools' raw output.
- **The three saved model objects of ART's 590 nm run are left out**
  ([#1852](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1852)), by the owner's
  decision of 2026-12-22. The candidates of 2026-12-01 to 2026-12-21 carried them. The person who
  ran ART gave no terms for them and said that they may be left out, and ART's academic licence
  does not mention trained models. The record that describes only these three files is not a
  payload entry either. It stays in the repository, where it gives their sizes and SHA-256
  ([`art_590_model_objects_2026-12-01.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/art_590_model_objects_2026-12-01.json)).
- **The terms of the two ingredient tables, as one archive** (added on 2026-12-21). The original
  sheet and the roles table carry CC BY 4.0 by the owner's decision of 2026-12-04
  ([record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_tables_licence_2026-12-04.json)),
  which the owner confirmed on 2026-12-20.
  `outputs/deposit_terms/ingredient_tables_terms_2026-12-21.zip` holds that record, the tables'
  [label](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_tables_label_2026-12-04.json)
  and the five files of their
  [citation updates](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_citation_updates_2026-12-04/README.md),
  each under its repository path, with a README. Read the tables with the label: their notes
  appear to have been drafted by an AI model, many of the papers cited beside the notes do not
  support them, and the tables keep their bytes.
- **The owner's clearance of 2026-12-20**
  ([record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/deposit_clearance_2026-12-20.json))
  covers the deposit's content, the records of the Codex trials among it. No statement by Berkeley
  Lab's Intellectual Property Office is on record.
- **The ingredient-roles table** (added on 2026-12-04).
  `data/processed/mp_medium_ingredient_properties_with_roles.csv` lists the 20 ingredients of the
  MP medium with their roles and properties. The paper calls it available, so the deposit carries
  it.
- **The records of the 160 Codex trials, as one archive** (added on 2026-12-04;
  `outputs/agentic_trial_records/codex_trial_records_2026-12-04.zip`). There is one JSON file for
  each of the 120 fault trials and the 40 factor-selection trials run with OpenAI's Codex CLI:
  what the model was given, its tool calls, its answer and the registered score. The raw session
  logs are not included.
- **Terms stated by the person who ran the experiments** (2026-11-30,
  [`operator_terms_2026-11-30.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/operator_terms_2026-11-30.json)):
  CC BY 4.0 for the delivered Round-2 collection, the Round-1 results, the two 590 nm tables,
  the 590 nm run's five files and the two Round-1 workbooks. Two groups carry those terms by
  inference, as the record says: the cited result files that derive from the Round-2
  collection, and the six Round-1 plate tables extracted from the workbooks. The wording of
  the attribution is still open ([#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)).
- **The Round-1 data** ([#1846](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1846)):
  the two workbooks, the six plate tables and the marker file that tells the Nd tables'
  reader what they measure. The five Round-1 results regenerate from these files only with
  that marker.
- **The two workbooks ship as copies without a person's name** (owner decisions of
  2026-12-01): the arsenazo workbook's last editor is emptied, and both workbooks' record of
  the folder they were saved in has its user name masked as `<user>`.
- **ART's 590 nm run**: its five tracked files
  ([#1847](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1847)). The run's saved model
  objects, its local change to ART, its archive as it is and its checkpoints folder stay out.
- **The KG members** ([#1831](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1831)):
  CC BY-NC-SA 4.0 with the credit of every source the
  [KG review](KG_EMBEDDINGS_TERMS_REVIEW.md) lists. The 2026-04-25 v2 embedding is not
  deposited. The two edge files ship as copies without their stray carriage returns
  ([#1842](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1842)). The cache record's
  `metadata.json` is kept and said to describe a later build
  ([#1843](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1843)).
- **The curated inputs' licence item** cites #1779's decision that the data record lists
  every licence that applies
  ([#1835](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1835)), and the embedding
  gap's coverage follows its amendment
  ([#1858](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1858),
  [#1859](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1859)).

Round 3 (the ART-guided round, operator folder `dbtl2/`) and ART's recommendations are not
part of this release (owner decisions of 2026-11-16 and 2026-11-19). The owner cleared the
deposit's content on 2026-12-20; the upload waits for the owner's go-ahead
([#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83)). Nothing here uploads,
reserves a DOI or publishes; the owner does those steps.

## Records

| Record | What it is | Made by |
| --- | --- | --- |
| `provenance/deposit/candidate_2026-12-24.json` | The per-file inventory. | `scripts/adhoc/prepare_deposit_candidate_20261224.py` |
| `provenance/deposit/successor_additions_2026-12-24.json` | The selection record: each selected file's size, SHA-256, pin, scan result and open items, each derived member with both identities, and the eight files that are held: the three model objects and their record, the surveys archive of 2026-12-21, the preservation receipt as the account indexes it, and two result files held by the owner's decision of 2026-11-24 (#1778). Eight files that no manifest pins (four cited results, four Round-1 result files) rest on the fingerprints the 2026-11-26 selection took, which the row repeats. | `scripts/adhoc/prepare_deposit_candidate_20261224.py` |
| `provenance/deposit/manifest_views_2026-12-24.json` | How each manifest copy was made from its manifest of record, and which original each derived member stands for. A payload entry. | `scripts/adhoc/build_deposit_manifest_views_20261201.py` |
| `provenance/deposit/evaluation_reports_archive_2026-12-24.json` | The identity of the archive of the evaluation reports and of each file in it, the account that indexes them, and the SHA-256 of the preservation receipt and of its masked copy. | `scripts/adhoc/archive_evaluation_reports_20261224.py` |
| `provenance/deposit/account_index_check_2026-12-24.json` | Where each path that the three execution accounts index is: in the code release, in the deposit or in neither. | `scripts/adhoc/check_account_index_paths_20261224.py` |
| `provenance/deposit/fault_review_surveys_archive_2026-12-23.json` and `fault_review_surveys_decisions_2026-12-23.json` | The identity of the surveys archive and of each file in it, the archive it replaced, and the decisions about its files, labels and terms. | the first by `scripts/adhoc/archive_fault_review_surveys_20261223.py`; the second written by hand |
| `provenance/deposit/deposit_clearance_2026-12-20.json` | The owner's clearance of 2026-12-20: what it covers, what it settles and what it does not do. | written by hand |
| `provenance/deposit/ingredient_tables_licence_2026-12-04.json`, `ingredient_tables_label_2026-12-04.json` and `ingredient_citation_updates_2026-12-04/` | The licence of the two ingredient tables, their label and their citation updates. The archive of terms holds a copy of each. | written by hand; the updates by `scripts/adhoc/build_ingredient_citation_updates_20261204.py` |
| `provenance/deposit/kg_edges_cleaned_2026-12-01/` (two records) | Each edge file's identity and its cleaned copy's, the rule and the counts removed. Payload entries, unchanged. | `scripts/adhoc/clean_kg_edge_carriage_returns_1842.py` |
| `provenance/deposit/workbooks_redacted_2026-12-01/` (two records) | Each Round-1 workbook's identity and its copy's, and what was emptied or masked. Payload entries, unchanged. | `scripts/adhoc/redact_round1_workbooks_20261201.py` |
| `provenance/deposit/art_590_model_objects_2026-12-01.json` | The sizes and SHA-256 of the three model objects, which the deposit leaves out. Not a payload entry since the 2026-12-22 candidate. | `scripts/adhoc/extract_art_590_model_objects_1852.py` |
| `provenance/deposit/private_strings_stage_mentions_20261224.json` | The reviewed result of the scan of the local stage for home paths, addresses and author fields. | `scripts/adhoc/write_stage_reviewed_lists_20261224.py` |
| `provenance/deposit/release_scope_2026-11-16.json` | The release-scope registry: what the public clean tree leaves out, withholds or masks, each with its decision. | edited by hand |

The archive of the evaluation reports is made by
`scripts/adhoc/archive_evaluation_reports_20261224.py`. It reads each folder's `MANIFEST.json`
and each receipt at the hash the account gives, and each other file of a folder at the hash and
size that the folder's `MANIFEST.json` lists, and it refuses a folder that holds a file its
manifest does not list. It masks the user name in the preservation receipt with the function the
public tree uses. Like the other archives it stores its files uncompressed with fixed times, so it
gives the same bytes each time, and its `check` step compares an archive with its record.

The archive of the ingredient tables' terms is made by
`scripts/adhoc/archive_ingredient_terms_20261221.py` from seven tracked files, and its `check`
step compares an archive with the tracked files. The archive of trial records was made by
`scripts/adhoc/archive_trial_records_20261204.py`. The surveys archive is made by
`scripts/adhoc/archive_fault_review_surveys_20261223.py`, which takes each file only at the hash
a tracked record gives: a survey at the hash in its receipt, a returned copy's table at the hash
in the record of the copies, and a model's table and reply at the hashes in the record of the
model reviewers' runs. It refuses a table that does not list its survey's items in order, and a
reply whose judgements are not its table's. All three are carried as they were.

## The payload by group

| Group | Members | Bytes |
| --- | --- | --- |
| `art_590_run` | 5 | 9,966 |
| `art_artifacts` | 2 | 85,300 |
| `cited_results` | 15 | 517,191 |
| `curated_inputs` | 20 | 179,647 |
| `derivation_records` | 4 | 4,870 |
| `evaluation_reports` | 1 | 4,097,919 |
| `fault_review_surveys` | 1 | 166,142 |
| `ingredient_roles` | 1 | 34,755 |
| `ingredient_terms` | 1 | 254,736 |
| `kg_caches` | 2 | 448,527,630 |
| `kg_sources` | 5 | 6,010,932,921 |
| `provenance_manifests` | 5 | 627,000 |
| `redaction_records` | 1 | 2,893 |
| `round1_data` | 9 | 268,630 |
| `round1_results` | 5 | 2,201 |
| `round2_collection` | 19 | 3,132,308 |
| `trial_records` | 1 | 18,494,566 |

The groups are those of the 2026-12-23 candidate and one new one, `evaluation_reports`, whose
only member is the new archive. `provenance_manifests` holds the four manifest copies and their
record, built again; the masked result file beside the copies is one of the `cited_results`.
Zenodo takes at most 100 files in one record.

## Where the files that the execution accounts index are

Three execution accounts index files and report folders of the evaluation cohorts by SHA-256:
128 paths in all. By the owner's decision of 2026-12-23
([#2338](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2338)),
[`account_index_check_2026-12-24.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/account_index_check_2026-12-24.json)
records a mechanical check of where each of them is.

| Account | Indexed paths | In the code release | In the deposit | In the deposit as a masked copy | In neither |
| --- | --- | --- | --- | --- | --- |
| `provenance/agentic_program_execution_account.json` | 88 | 2 | 0 | 0 | 86 |
| `provenance/agentic_program_units_v1_1_execution_account.json` | 11 | 5 | 5 | 1 | 0 |
| `provenance/agentic_program_claude_v1_execution_account.json` | 29 | 18 | 0 | 0 | 11 |
| All three | 128 | 25 | 5 | 1 | 97 |

- **The six paths in the deposit** are the four report folders and the two receipts in the new
  archive. With them, no path that the account of the Codex units cohort v1.1 indexes is in
  neither release. One of the six, the preservation receipt, is in the deposit only as a copy
  with the user name masked.
- **Six of the 25 paths in the code release** are there under another name: each is a run
  register, and the release holds a tracked copy with the same bytes under `provenance/`. The
  record gives both paths.
- **The 97 paths in neither release** were each found on the development machine with the
  indexed hash. None was found with another hash, and none was missing. A reader cannot check
  them: only someone who has the files can.
- **The check compares hashes and nothing else.** Nobody opened or read a file for it. A folder
  was checked by its `MANIFEST.json`, and by its `summary.json` where the account gives that hash.
  The record says "checked" for that reason.
- **It was made for one commit.** The code release it names is a public tree built from commit
  `606501a2`, and the deposit is this candidate. A later candidate or release commit needs the
  check again: `scripts/adhoc/check_account_index_paths_20261224.py` makes the record, and its
  `check` step compares a record with a new run.

## The derived copies

Four members are copies made by a saved producer, after a one-file canary; each producer
refuses a source that is not its pinned original, and each copy's derivation record gives
the identity of the original and of the copy. No record holds a name or a home path. All were
made for the 2026-12-01 candidate and are unchanged.

- **The two KG edge files.** The producer removes only the carriage returns #1842 found:
  inside a line, directly before a TAB, one in the header and at most one per row. It checked
  the row counts #1842 gives (190,505 and 425,974) before writing. Every other byte is
  unchanged, so each copy is its original less those bytes. `kg_artifacts_manifest.json`
  keeps pinning the originals.
- **The two Round-1 workbooks.** In the arsenazo workbook the one `cp:lastModifiedBy` element
  is emptied; in both, the user name in `xl/workbook.xml`'s `x15ac:absPath` becomes `<user>`,
  written `&lt;user&gt;` as XML requires. Every other member keeps its content. The first
  copies of 2026-12-01 held the placeholder unescaped, so no reader could open them; they
  were made again after the review of the 2026-12-01 candidate
  ([#1862](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1862)). Every part of each
  copy parses, and openpyxl, pandas and LibreOffice read the same values from each copy as
  from its original (`scripts/adhoc/check_workbook_copies_open_1862.py`).

The views record maps every member that records an original to that original
(`derived_members`): these four copies and the 48-well workbook's redacted view carried from
earlier candidates. The Round-1 manifest copy marks the two original workbooks
`NOT_RELEASED`. The masked copy of the preservation receipt is a file inside an archive, not a
member; the archive's record maps it to its original.

### Checking the five KG files

`just verify-kg-artifacts` does not pass on an installation from this deposit: it expects the
v2 embedding and the original edge files, which the deposit does not carry. Check the three
files deposited unchanged (the 2026-02-01 embedding and the two node files) with
`uv run python scripts/hash_kg_artifacts.py verify --paths <their three paths>`. Check each
cleaned edge copy against the size and SHA-256 that this candidate and its derivation record
give.

## The provenance manifests

The manifests of record were built once with `scripts/build_provenance_manifest.py` in the
development repository at commit `606501a2`, in a clean worktree with the local data copied in.
`just verify-provenance-manifest` and the LinkML validation pass on them, and each one's semantic
digest equals the pin in `tests/test_provenance_builder_modules.py`. They equal the build of the
main checkout at the same commit apart from the build time. This candidate starts from the same
commit.

They replace the manifests of record of the candidates of 2026-12-21 to 2026-12-23, which were
built at `c5861fd1`. The two sets differ in 19 fields: the build stamps (the build time, and the
commit and version in each round), the two texts of one gap in Rounds 1 and 2 that say what
follows from it and what was decided (`gap:kg_edges_production_load_loss`, corrected for
[#2337](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2337)), and the five digests that
follow from those.

**A rebuild does not reproduce their bytes.** Every build stamps `generated_at`, and a build at a
later commit also changes the recorded commit and version, and with them the digests. So the build
of record is archived: the four files and a `SHA256SUMS` are at
`tmp/handoffs/deposit-staging-20261224/manifests-of-record/` in the development checkout (local and
gitignored), and the views record holds their hashes
and the commit they were built at.

The copies were made by `scripts/adhoc/build_deposit_manifest_views_20261201.py`. Each copy
is its manifest of record with four kinds of change, made in this order:

1. **Round 2 is a release view.** It drops the 10 records that
   `provenance/deposit/round2_release_view_records.json` lists: ART's earlier run, the
   records of its four files and of ART's recommendations, the closed gap about those files,
   and the three claims about ART's recommendations. The 9 references to them from kept
   records are pruned and listed. A kept record that would lose every reference in a list
   is refused ([#1754](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1754)); none
   was. The derived keys of the stored reproducibility summary are recomputed.
2. **Availability.** The manifests of record mark every file that was on the build machine
   `IN_REPO`. A copy marks such a file `NOT_RELEASED` unless its path is in the public tree
   or is a deposit member
   ([#1776](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1776)). Hash, size and
   path stay, so the copy still says which file an activity used.

   | Copy | Marked `NOT_RELEASED` | Left checked: deposit member | Left checked: public tree |
   | --- | --- | --- | --- |
   | Round 0 | 3 | 0 | 0 |
   | Round 1 | 46 | 8 | 2 |
   | Round 2 | 84 | 30 | 2 |

   Every record left checked was compared with the bytes a reader gets: the candidate's
   hash for a member, the file in a built public tree for a tree file.
3. **Pins.** Each round's `derived_from_manifests` digest and the campaign index's
   per-round digests are rewritten to the copies' canonical digests, so the deposited set
   verifies on its own; the record keeps both digests.
4. **Drive IDs and user names.** Private Drive IDs carry the same
   `withheld-1602-NN-not-public` placeholders as the public clean tree (#1602, #1733), and
   user names in home paths are masked (#1732): two IDs and six paths in the Round-1 copy,
   two IDs in the Round-2 copy.

- **Prose is kept as recorded.** The views record lists the 30 fields of the Round-2 copy
  that say ART and the one field that names a path into the output directory of ART's
  earlier run (a gap's remediation text). No kept field names a dropped record.
- **Checked against the records.** Before writing, the script walks each copy against its
  manifest of record and refuses any difference beyond the four kinds above, and checks the
  availability step with the functions of `scripts/adhoc/deposit_copy_availability_1776.py`.
- **One held result file ships as a masked copy**
  ([#1778](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1778)):
  `ablation_det_md_RESULTS.json` in the views folder, whose one home path has its user name
  masked.

In the deposit the copies sit at `repository_files/data/provenance/deposit_views/2026-12-24/`
(the deposit path of every member is `repository_files/` plus its repository path). The folder and
the views record have this candidate's date. To use the copies with the code, copy them to
`data/provenance/`.

A copy depends on four things at a commit: the private-ID set, the public tree's file list,
the deposit's member list, and the bytes of the files it leaves checked. Four of those are
tracked files that are not members (`uv.lock`, twice; `input_data_manifest.json`;
`provenance/v10_delivered_source.json`), and seven are tracked files as well as members: the
two 590 nm tables and the run's five files. If one of them changes before the release, the
released verifier reports a mismatch to every reader. A test compares their bytes with the
record, in a public tree only. Before the release, check the copies at the release commit,
in the development repository, with that commit checked out and a public tree built from it.
A difference means a new dated candidate; so does a refusal to rebuild, unless the tree
given was built from another commit:

~~~bash
uv run python scripts/adhoc/build_deposit_manifest_views_20261201.py \
  --candidate-module prepare_deposit_candidate_20261224 \
  --records tmp/handoffs/deposit-staging-20261224/manifests-of-record \
  --repository . --commit <full release commit> --data-root . \
  --public-tree <a public tree built from that commit> \
  --output data/provenance/deposit_views/2026-12-24 \
  --record provenance/deposit/manifest_views_2026-12-24.json --check
~~~

## What a public reader's verifier reports

`scripts/adhoc/check_reader_verifies_deposit_copies_20261126.sh`, given `2026-12-24` as its
third argument (the date of the copies), runs the released verifier on the three round copies
in a built public tree, twice.

| Reader has | Round 0 | Round 1 | Round 2 | Result |
| --- | --- | --- | --- | --- |
| The public tree and the four copies | 0 matched, 0 missing | 2 matched, 8 missing | 9 matched, 23 missing | pass on all three |
| The public tree and all 97 deposit members | 0 matched, 0 missing | 10 matched, 0 missing | 32 matched, 0 missing | pass on all three |

- **No hash mismatched in either run.** With every member in place the verifier matches
  exactly the records the copies leave checked (10 and 32), and reports nothing missing.
  With the tree alone, the Round-2 copy matches its two tree files and the seven tracked
  members.
- **A missing deposit member is a warning, not a failure,** where every file a copy expects
  under `data/` or `outputs/` is absent: the verifier then treats those folders as never
  built. A reader who has some of those files and not others gets errors for the others.
- **The LinkML validation passes** on the three round copies and the campaign index.
- These counts were found on 2026-12-24, in a public tree built from this candidate's branch.
  They equal those of the 2026-12-23 candidate.

## Regenerating the records

`scripts/adhoc/mint_deposit_candidate_20261224.sh` runs the steps in order in the development
repository, with the local files:

1. `archive` packs the archive of the evaluation reports from the files the account indexes, which
   are in the development checkout only, and writes its record. `records` makes the selection
   record, the manifest copies and their record, and the candidate.
2. `check` makes each of them again and compares it with the tracked file. It also reads the carried
   files again, against the manifests of record: their rows must be those of the 2026-12-01
   selection, apart from the bytes of the two regenerated metric files, which must be the recorded
   ones. It compares each archive with its record. And it confirms that the public tree holds no
   Codex trial record.
3. `stage`, `scans` and `stage-checks` make a local stage and check it.

Tests assert that the tracked records regenerate exactly from their inputs. None of this runs in
the public tree: the scripts that ship there are the record of how the records were made, and they
need earlier records and local files that the public tree does not have. The driver is left out,
because it runs scripts that the tree leaves out.

## Local stage (2026-12-24)

A local stage was made from this candidate in the development checkout, at
`tmp/handoffs/deposit-staging-20261224/r1/` (local and gitignored). It is a rehearsal of the byte
preparation, not a deposit. Its checks are in the `checks-` folder there.

- **Sources.** 90 members were read from the 2026-12-23 candidate's stage, which was first hashed
  again against that candidate (96 of 96 matched). The other seven are the new archive, the four
  manifest copies, the masked result file and the record of the copies.
- **Staged in two steps.** The new archive first, compared with its source, then the rest.
- **Verified.** All 97 members match this candidate, 6,487,338,675 bytes. Nothing is missing,
  different or unlisted.
- **Scanned for ART files that do not ship.** The scan looks for the three model objects too, by
  path and by hash. None was found, apart from the recorded exception:
  the redaction record `data/redacted/frozen/derivation.json` names two ART files that do not ship,
  with their hashes. Six members above 64 MiB (KG tables, the embedding and a cache file) were not
  read by this scan and the next one.
- **Scanned for ART's earlier run.** No member holds a file of that run or states its score. Digits
  of the run's figures occur by chance in 21 members: the new archive, and 20 that the previous
  stage also had, each reviewed for an earlier candidate. Two of the 20 are in this candidate's
  folder of copies, under a new path: the masked Det-MD result, with the same bytes, and the copy
  of the Round 2 manifest, built again, with the same matches. In the new archive one value of the
  project's own reference surface begins with the digits of a figure the earlier run reported; the
  code release ships the same value in `provenance/prereg/response_surface_reference_v1.json`. The
  new archive is stored uncompressed, so the scan reads its JSON and TSV files. The streams of its
  two PDF files are compressed, so their text was taken out and searched with the same scan, and
  nothing was found. Its two PNG files show the same two plots as images, which no scan reads;
  both were looked at and name neither ART run.
- **Scanned for home paths, addresses and author fields.** The scan read all 97 members whole, and the
  287 parts inside zip files, the trial records and the files of the two other archives among them.
  It found what `provenance/deposit/private_strings_stage_mentions_20261224.json` lists: what the
  previous stage held, and two places in the new archive where a home path has the placeholder
  `<user>` in place of a user name. One is the masked copy of the preservation receipt; the other
  is the archive's README, where it describes that copy. The new archive has no other match, and
  the surveys archive, the archive of trial records and the roles table have none. The text of the
  two PDF files holds no home path either.
  Three members hold hits, each ruled on or read in place: the Round-2 well-assignment workbook (its
  author fields hold the spreadsheet program's default user name, and its one absolute path ships as
  it is by the owner's decision of 2026-11-26), and the two Round-1 workbook copies, whose author
  fields hold that default name.

## A known limit: a clause in five recorded notes (#2235)

Five recorded sidecar files that describe Round-2 measurements carry a note with the clause that
Round 1's 600 nm is inferred, not recorded. Since the attestation of 2026-12-14 that wavelength is
attested ([#2234](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2234)), and the modality registry says so. Each sidecar's own fields,
which describe its Round-2 measurement, are right.

- **The sidecars are not members of this deposit.** Redacted views of two of them are members of the
  separately distributed archive of replay inputs, which
  `provenance/replay_inputs/matched_culture_pareto.json` pins.
- **The owner decided on 2026-12-20 not to supersede that archive.** So the five sidecars stay as
  recorded and the clause stays in them. The candidate's record states this under `known_limits`.

## What this page does not settle

- The wording of the attribution for the operator's data
  ([#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)).
- A data licence from KG-Microbe (Knowledge-Graph-Hub/kg-microbe#1900) and the licences of two
  upstream repositories (KG review decision 5).
- Current acquisition and identity verification for the retained cache records.
- The upload itself. The owner cleared the content on 2026-12-20; uploading, reserving a DOI and
  publishing are the owner's steps ([#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83)).
