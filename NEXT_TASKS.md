# Next Tasks — work with no GitHub issue filed

**This file owns exactly one thing: deferred work that is NOT tracked as a GitHub issue.**
If something has an issue number, it does not belong here.
The publication-arrangements section below is an explicit exception: besides issue
pointers, it lists the deposit inputs still unresolved in #1411, kept there at the
owner's request (2026-10-14), and the deposit's open items after the current candidate,
at the owner's request (2026-12-01). Its linked issues and records remain authoritative.

Merged 2026-07-31 from `NEXT_TASKS.md` + `FUTURE_WORK.md`. Those were two hand-maintained
backlogs with no cross-reference between them — the same duplication that made the
provenance-gap section below drift three times, one level up. One list now, with an explicit
boundary.

| what | where | maintained |
|---|---|---|
| **Issues in the GitHub queue**, prioritised | `STATUS.md` § Next Actions | by hand |
| **Work with no issue filed** | **this file** | by hand |
| **Provenance / reproducibility gaps** | `docs/BENCH_GAPS.md`, `docs/TECHNICAL_GAPS.md` | **generated** — never edit |
| **Open questions for the bench** | `docs/Qs_FOR_EXPERIMENTALISTS.md` | by hand, mirrors the published doc |
| **Manuscript work** | `repo-research-writer/manuscript/MicroGrowAgents_v8/NEXT_TASKS.md` | separate repository |

Add new items at the top of the relevant section; move completed items to the bottom of
their section with a date. **If an item gets an issue, delete it here** and let
`STATUS.md` own it — a task in two places is a task that will disagree with itself.

---

## Open

### Fault-handling assessment — returned copies read and scored (2026-12-18)

Added 2026-12-08 at the owner's request; completed 2026-12-18. Neither item has an issue of its
own. The second round's review is #2019. The surveys and transcripts that are to join a deposit
candidate are #2316: the archive that holds them is made and recorded, and no candidate carries
it yet.

- **Human assessment of fault-handling answers: returned copies. Done 2026-12-18.** Four copies
  came back, two of the first survey (2026-12-08) and two of the second (2026-12-08 and
  2026-12-18). Each was read by
  [`transcribe_returned_survey_20261208.py`](scripts/adhoc/transcribe_returned_survey_20261208.py)
  at one hash and compared by eye with a rendering of its question lines
  ([`render_survey_question_lines_20261208.py`](scripts/adhoc/render_survey_question_lines_20261208.py)).
  Both keys were opened on 2026-12-09, and the copies were compared with them by
  [`score_returned_surveys_against_keys_20261209.py`](scripts/adhoc/score_returned_surveys_against_keys_20261209.py).
  The record is [`provenance/fault_review/`](provenance/fault_review/README.md): the hashes
  and counts of the four copies, the two reviews' counts, and what limits them. The returned
  files, their tables and the keys stay outside the repository.
  - **Owner's decisions, 2026-12-08 to 2026-12-11**, which replace the three "owner input" lines
    this entry held:
    - The owner fills in no copy. The keys were opened for the three copies then in hand
      (2026-12-09); the fourth copy was read afterwards, with the unchanged reader.
    - An underlined option counts as the chosen one. An item with nothing marked stays
      "cannot tell"; the assessor confirmed to the owner that they were unsure on those items.
    - The copy filled in with an AI assistant's help is kept and reported beside the other,
      with the assistance record cited. The two are not presented as independent agreement.
    - The second round's declared reviewer is the assessor whose copy came back on 2026-12-08.
      The other assessor's copy of that round is reported beside it. The tagged declaration names
      one reviewer; the owner's addition of 2026-12-08, recorded on #2019 before the survey was
      sent, provides for the second copy and for reporting the agreement between the two.
    - 2026-12-18: that agreement is given as the table of the two copies' judgements and Cohen's
      kappa ([`round_two_agreement.json`](provenance/fault_review/round_two_agreement.json)).
    - The first round stays the fault-handling result; the second round is a follow-up with
      its limits.
    - The two blank surveys and the transcripts of the returned copies go into the next deposit
      candidate; the returned copies stay with the authors. *(2026-12-21: the four open points are
      decided in `provenance/deposit/fault_review_surveys_decisions_2026-12-21.json`
      and one archive of the two surveys and the four tables of marks is recorded in
      `provenance/deposit/fault_review_surveys_archive_2026-12-21.json`; both records are in the
      development repository and are left out of the public release since 2026-12-23.
      2026-12-22: the deposit candidate of that day carries the archive,
      [#2316](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2316).
      2026-12-23: the owner decided that the model reviewers' six tables of marks and six replies
      go into the archive too. The candidate of that day carries the new archive,
      [`fault_review_surveys_archive_2026-12-23.json`](provenance/deposit/fault_review_surveys_archive_2026-12-23.json),
      in place of the earlier one; its decisions are in
      [`fault_review_surveys_decisions_2026-12-23.json`](provenance/deposit/fault_review_surveys_decisions_2026-12-23.json)
      ([#2334](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2334)).)*
- **Fault-handling results for the manuscript session. Hold lifted 2026-12-09.** The owner
  lifted the hold for the three copies scored that day; the fourth copy's counts followed on
  2026-12-18. The operator's answers of 2026-12-08 on execution details were never part of
  this hold ([section 0g](docs/EXPERIMENTALIST_QS_RESOLVED.md)).

### Finish publication arrangements — issue pointers and owner inputs

**Open after the 2026-12-24 deposit candidate.** Listed here at the owner's request
(2026-12-01), after the candidate `mga-deposit-2026-12-01` became the current one
([#1861](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1861)). The current one is
`mga-deposit-2026-12-24`
([`docs/DEPOSIT_CANDIDATE_20261224.md`](docs/DEPOSIT_CANDIDATE_20261224.md)). Where an item
links an issue, the issue is authoritative; where it links none, the record its line names
is. When an item is settled, record the answer there and delete its line here. The
attribution text and the author list are in the next block (#1411).

- **Uploading the deposit is the owner's step.** The hold of 2026-12-07 ended on 2026-12-20:
  the owner cleared the deposit's content and the licence of the two ingredient tables
  ([record](provenance/deposit/deposit_clearance_2026-12-20.json)). The candidates since the one of
  2026-12-21 give both tables their terms and carry the licence record, the label and the citation
  updates. Nothing is uploaded until the owner says so
  ([#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83)).
- **ART's licence and trained models**
  ([#1439](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1439)): whether ART's
  academic licence allows sharing trained models. The deposit carries none since the candidate of
  2026-12-22 ([#1852](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1852)); the question
  stays for the 740 nm run's model in the frozen archive that is shared by link.
- **A data licence for KG-Microbe's releases** (KG review, decision 4). It was requested
  upstream as `Knowledge-Graph-Hub/kg-microbe#1900`. The deposit's KG members carry
  CC BY-NC-SA 4.0 because BactoTraits is merged into the graphs (decision 1), and they carry
  every source's credit ([KG review](docs/KG_EMBEDDINGS_TERMS_REVIEW.md)).
- **The retained cache records** (`data/cache/embeddings/`): current acquisition and
  identity verification. This is still open in the candidate's `unresolved_items`.
- **Two licence pull requests, held by the owner** until a check with Berkeley Lab's IP
  office: `CultureBotAI/assay-metadata#6` (CC BY 4.0) and `CultureBotAI/MicroMediaParam#1`
  (MIT). They were proposed for two upstream inputs that have no licence file (KG review,
  decision 5). This line is the record of the hold. Merging each is the owner's call.
- **Status notes for #1411, #1778 and #1787**, drafted on 2026-11-30 and deferred by the
  owner. The drafts are kept outside the repository (`pending-comments-20261130.md`, in the
  owner's working folder). They are posted only on the owner's word.

**Owner inputs the deposit still needs.** Listed here at the owner's request (2026-10-14;
updated 2026-10-25). The remaining items are tracked in
[#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411). The authoritative
record is [`docs/ZENODO_DEPOSIT.md`](docs/ZENODO_DEPOSIT.md), Part B step 2 (its terms
decisions and review refinements). When one is settled, record the answer there and in
#1411, update `STATUS.md`'s #1411 bullet if it names the item, then delete its line here.

- the operator's attribution text for the data the operator gave terms for. That is the four
  delivered round-2 files (`round2_delivered_collection`, decided 2026-10-25), and since
  2026-11-30 also the five Round-1 result files, the two Round-1 workbooks, the two 590 nm
  ART tables and five of that run's files (`docs/ZENODO_DEPOSIT.md`, Part B step 2). *The round-3 delivery, its scripts and its
  external analysis left this list on 2026-11-16: the owner took Round 3 out of this release
  (`docs/ZENODO_DEPOSIT.md`, Part B step 2). The operator gave the terms on 2026-11-30,
  CC BY 4.0 (#1787, `provenance/deposit/operator_terms_2026-11-30.json`). The attribution
  wording is still open for each of these groups (#1411).*
- the author list with ORCIDs, and whether the operator is named as a data creator.

The owner routes the round-2 terms request to the operator; this repository contacts no
one.

The citable data deposit and applicable licensing remain under
[#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83). The future public code
repository needs its destination and release reviewer selected under
[#972](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/972).

**740, completed Drive sharing, and optional cleanup do not block submission.**
*(2026-10-09: ART is in the paper on AUC_740. Decided 2026-10-11,
[#1315](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1315): report ART's
numbers on their own AUC_740 basis with disclosure; do not ask for a 590 nm ART reanalysis;
no cross-wavelength ranking; 590 nm remains standalone round-2 growth axis.)*
*(Owner, confirmed 2026-11-24, #1785: the "do not ask for a 590 nm ART reanalysis" part is
reversed. Current state: open item 1 of [the instrument map](docs/INSTRUMENT_ASSAY_MAP.md).)*
As of 2026-10-05, the latest manuscript has not been re-audited; author-facing checks
cannot yet be marked complete in the external manuscript task register linked below.

### Manuscript work — external pointer only

All manuscript drafting, submission work, and author-facing wording belongs in the separate
`repo-research-writer/manuscript/MicroGrowAgents_v8/NEXT_TASKS.md` register. Record only
code-side implementation work in this repository; do not copy external task text here.

### 103 stray `tests/**/*.py.bak` files

**Done 2026-08-07 (#221 / PR #334).** All 104 deleted — the 103 under `tests/` plus one
under `src/` found during the sweep. The confirm-nothing-unique condition was met before
deletion: every file compared against its live counterpart at the test-function and
assert-line level; the six with bak-only assert lines were all superseded wording, not
lost coverage. All 104 were git-tracked, so history recovers any of them.
`tests/test_no_backup_files.py` and a `.gitignore` pattern keep the tree from
re-accumulating them.

*(Count measured 2026-07-31 as 103; previously "~100"; final count 104 with the `src/` one.)*

### Post-release: re-implement `compare_auxotrophy_methods`

Currently `experimental=True` and failing honestly. Needs real `GapMindAgent` per-compound
gap extraction and `GEMsemblerAgent` FBA auxotrophy detection, then flip `experimental` back
to `False`. Context: `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`.

### GapMind end-to-end integration run

The wrapper was rewritten to GapMind's real pipeline (`buildorgs.pl` → `gapsearch.pl` →
`gaprevsearch.pl` → `gapsummary.pl`), but has **never been run end to end**: its phase-3
reference databases (`tmp/path.<set>/` from papers.genomics.lbl.gov) and HMMer/diamond are
not installed here. Verify once they are. This unblocks the GapMind branch of the item
above.

---

## Where provenance gaps are NOT

**Provenance and reproducibility gaps are not listed in this file**, and should not be added
to it.

They live in **`docs/BENCH_GAPS.md`** (bench-facing, full records) and **`docs/TECHNICAL_GAPS.md`**
(ours to fix), both generated by `just gaps` from the built manifests plus a curated
artifact-loss ledger. Each is a declared `ProvenanceGap` with a `remediation`; closing one
means doing that work and re-running `just build-provenance-manifest && just gaps`.

This file used to carry a hand-maintained copy, and it **drifted from the manifests three
times** — listing a closed gap as open, omitting two open MAJOR ones, and finally showing 12
of 18. A duplicate of a generated fact is a liability, so it was deleted rather than
re-synced. That lesson is why this file now states its boundary at the top.

---

## Resolved

### Subagent-API defect — resolved for the manuscript (2026-07-06)

Surfaced by the mypy pass on 2026-07-03: a *described agent capability* called subagent
methods that do not exist, swallowed by a broad `try/except`, so it **silently returned
`'unknown'` and had never actually run**. Any manuscript claim reporting its results would
have been at risk.

`compare_auxotrophy_methods` is now `experimental=True` and `execute()` fails honestly
instead of returning a misleading `success=True`. It is excluded from the manuscript's
validated set. `tests/test_agent_smoke.py` guards this class going forward. Detail:
`docs/KNOWN_BUGS_subagent_api_mismatch.md`. *(Re-implementation is tracked above under
Open.)*

### GapMind wrapper rewritten (2026-07-04)

`run_gapmind_analysis` used to call `perl <dir>/gap/gapview.pl` — a script that exists in no
current PaperBLAST. Rewritten to the real multi-step pipeline, with `parse_gapmind_tsv`
reading the real `.rules` columns (`nHi`/`nMed`/`nLo` → confidence/steps). It now raises
clear, actionable errors when GapMind or its reference databases are absent, instead of a
cryptic "script not found". *(The integration run is still outstanding — see Open.)*

### Two construction-time bugs on `main` (2026-07-04)

- **Cofactor-evidence retrieval** — `cofactor_media_agent` passed
  `query_pdfs_for_cofactor_evidence(cofactor=…)` when the parameter is `ingredient`, a
  `TypeError`. Fixed.
- **Provenance-enabled `SQLAgent`** — `metabolic_source` constructs
  `SQLAgent(enable_provenance=False)` but `SQLAgent.__init__` had no such parameter, a
  `TypeError` at construction. Added and passed through to `super()`. *(Not the false
  positive I had earlier claimed — that reading came from a WIP-modified working tree.)*

Both were caught by `tests/test_agent_smoke.py` only with the DB present, since its
construction layer skips in CI. Green either way now.

### Type-surfaced defects (2026-07-05)

mypy dropped 43 → 35 fixing these.

- **GEMsembler model-cache calls** — the `model_id` branch now calls a new
  `ModelCache.get_model_metadata_by_id(model_id)`; `get_model_metadata` delegates to it. The
  organism branch is the clean `get_model_metadata(organism, "carveme")` with an
  `assert organism is not None` to satisfy `model_exists`/`get_model_path`. Also renamed a
  shadowed `result` in the Docker-CarveMe fallback to `docker_result` — a
  `CompletedProcess`-vs-`dict` reassignment.
- **`genome_function_agent.py:157`** — added `assert search_term is not None`.
- **`csv_all_dois_enrichment_agent.py:74`** — `pdf_extractor.pdf_cache_dir` →
  `cache_dir`. Also a **latent runtime bug**: the override set a stray unused attribute, so
  a caller's custom `pdf_cache_dir` was silently ignored and the extractor always used its
  own temp dir.

### Vendor PaperBLAST / GapMind properly (2026-06-26 → 2026-07-04)

`external_tools/gapmind/PaperBLAST` had been committed as a bare gitlink (mode `160000`)
with **no `.gitmodules` entry** — an orphan submodule reference. `git clone
--recurse-submodules` and `git submodule update --init` were silent no-ops, and the GitHub
source tarball shipped an empty directory.

Resolved with a pinned fetch manifest: `download_gapmind.yaml` pins PaperBLAST to upstream
commit `36d3d70df8988de2265cc77cf2f5e48239b1b993` (declarative and reproducible; it is a
Perl tool, not on PyPI, so uv cannot manage it). `just setup-gapmind` fetches that pinned
tarball on demand into a gitignored path, and `find_gapmind_installation()` auto-detects it
or honours `GAPMIND_DIR`. Bump the pin by editing the SHA.

References: PaperBLAST/GapMind at http://papers.genomics.lbl.gov/gaps/; consumer is
`GapMindAgent` (see `docs/AGENTS_SKILLS_TOOLS.md`).
