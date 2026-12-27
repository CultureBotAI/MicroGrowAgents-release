# Zenodo deposit preparation for the MGA campaign data (#83)

Two MAJOR provenance gaps (`gap:r2_embedding_not_distributable`,
`gap:r2_primary_data_no_recovery_path`) stay open until the campaign's data
artifacts carry a **citable DOI**. Approved public downloads now provide access
to pinned artifacts, but a Drive link is not a DOI. The download and distribution
contracts record the available files; they do not authorize a new deposit.

**Part A preserves the historical artifact inventory and round mapping. It is
not an upload allowlist or a README to publish verbatim.** Part B explains how to
prepare a candidate under the current privacy and distribution policies. Actual
deposit creation, upload and publication require the owner's specific approval
of that candidate and access to the selected account. The earlier deposit
deferral does not prevent local preparation.

The initial source-bound candidate specification (`DEPOSIT_CANDIDATE_20261013.md`) records
the selected file identities, exclusions, terms matrix and preparation limits
under #1406, and the revised specification (`DEPOSIT_CANDIDATE_20261015.md`,
`provenance/deposit/candidate_2026-10-15.json`) applies the 2026-10-14 terms
decisions under #1440. Both list the Round-3 files and are left out of the public release
(#1709). The 2026-11-16 candidate applied the owner's release-scope decision of that date
(Round 3 is not part of this release), and the 2026-11-19 candidate moved the 2026-01-24
KG-Microbe core snapshot to `data/raw/kg_microbe_core/historical/`; both are history here and
left out of the public release (#1713). The specification of 2026-11-22 (`docs/DEPOSIT_CANDIDATE_20261122.md`)
(`provenance/deposit/candidate_2026-11-22.json`) keeps the two ART files behind ART's held-out
score (#1745), drops ART's recommendations, training-fit metrics and index (#1670), and adds
deposit copies of the provenance manifests with their record (#1601, #1733).
*(2026-11-25, [#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805): that
specification is superseded. ART's 590 nm run replaces the earlier run, so the two files of
the earlier run leave the deposit and the two 590 nm files enter it. The successor is not
recorded yet; the 2026-11-22 records are history here and left out of the public release.)*
*(2026-11-26, [#1755](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1755): the successor is the specification of 2026-11-26,
`provenance/deposit/candidate_2026-11-26.json`, described in
`docs/DEPOSIT_CANDIDATE_20261126.md`. It was the current candidate until 2026-12-01; its
records are history here and left out of the public release.)*
*(2026-12-01, owner decision of that day: the specification of 2026-12-01,
`provenance/deposit/candidate_2026-12-01.json`, described in
`docs/DEPOSIT_CANDIDATE_20261201.md`. It was the current candidate until 2026-12-02; its
candidate record, selection record, private-strings list and page are history here and left
out of the public release. Its derivation records ship with the later candidates, and its views
record shipped until 2026-12-04.)*
*(2026-12-02, owner decision of that day: until 2026-12-04 the current candidate was the
specification of 2026-12-02, `provenance/deposit/candidate_2026-12-02.json`, described in
`docs/DEPOSIT_CANDIDATE_20261202.md`. Its payload is the
2026-12-01 candidate's, byte for byte; two of that candidate's records are corrected (#1866,
#1869).)*
*(2026-12-04, #1411: until 2026-12-21 the current candidate was the specification of
2026-12-04, `provenance/deposit/candidate_2026-12-04.json`, described in
`docs/DEPOSIT_CANDIDATE_20261204.md`.)*
*(2026-12-21, #2054: until 2026-12-22 the current candidate was the specification of
2026-12-21, `provenance/deposit/candidate_2026-12-21.json`, described in
`docs/DEPOSIT_CANDIDATE_20261221.md`. The owner cleared the deposit's content on 2026-12-20
(`provenance/deposit/deposit_clearance_2026-12-20.json`).)*
*(2026-12-22, #2316, #1852: until 2026-12-23 the current candidate was the specification of
2026-12-22, `provenance/deposit/candidate_2026-12-22.json`, described in
`docs/DEPOSIT_CANDIDATE_20261222.md`. It added the archive of the fault-review surveys and left
out the 590 nm run's three model objects.)*
*(2026-12-23, #2334: until 2026-12-24 the current candidate was the specification of 2026-12-23,
`provenance/deposit/candidate_2026-12-23.json`, described in
`docs/DEPOSIT_CANDIDATE_20261223.md`. Its surveys archive also holds the marks and replies of
three model reviewers (owner decision of 2026-12-23); every other entry was the 2026-12-22
candidate's.)*
*(2026-12-24, #2338, #2337: the current candidate is the specification of 2026-12-24,
`provenance/deposit/candidate_2026-12-24.json`, described in
[`DEPOSIT_CANDIDATE_20261224.md`](DEPOSIT_CANDIDATE_20261224.md). It is the only one in the
public release. It adds one archive with the evaluation reports that the execution account of
the Codex units cohort v1.1 indexes (owner decision of 2026-12-23), and its deposit copies of
the provenance manifests were built again from manifests with a corrected gap text. Uploading
it is still the owner's step.)*
All are metadata-only specifications. The local stage built from the
initial specification under #1411 is described in [the staging record](DEPOSIT_STAGING_1411.md);
it still holds the Round-3 files and the model, and is not a stage of the current
specification. The stage of the current specification is the local one recorded in
its page, re-hashed clear against the record. None is an
approved deposit.

The [recorded licensing plan](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/722#issuecomment-5945003208)
retains the existing Berkeley Lab software licence and plans CC BY 4.0 for
project data after submission, subject to third-party terms. This document does
not assign a new licence or reopen that choice. Source-specific terms and
attributions still need to be checked for the actual candidate.

Maintenance note (#390-M5, accepted residual): the historical hashes, sizes,
dates and node counts below were copied from the artifact manifests and gap
records. Bind a candidate to the existing manifests and a specific source
commit; do not regenerate frozen pins or scientific data to make it match.

## Current payload boundary

Apply [frozen-input availability](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/frozen_distribution/availability.json)
and [curated-input availability](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/input_availability.json) before
selecting files. A retained original's manifest entry records its identity; it
does not imply permission to distribute that original.

In particular, the historical 19-file primary-data inventory includes a withheld
workbook. Keep that original private. Use only its separately named derivative
and derivation record from the
[redacted-view contract](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/frozen_distribution/redacted_manifest.json).
Preserve the original manifest and the separate derivative pins. Do not rename
the derivative onto the original path or claim all 19 original bytes are shipped.
The current primary-data verification contract is 18 originals verified and one
original withheld, with the required derivative and record present and valid.

The KG manifest also distinguishes two absent-but-regenerable cache entries
from the six KG/embedding files it pins. *(2026-12-01,
[#1859](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1859): the current candidate
deposits five of those files, as the embedding gap amended by
[#1858](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1858) requires: the 2026-02-01
embedding and the two node files unchanged, and the two edge files as cleaned copies
([#1842](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1842)). The v2 embedding is
identified by size and SHA-256 only. `just verify-kg-artifacts` therefore does not pass on
an installation from the deposit, which lacks the v2 embedding and the original edge files.
Check the three unchanged files with
`uv run python scripts/hash_kg_artifacts.py verify --paths <their three paths>` (3 of 3
verified on the local stage, 2026-12-01), and each cleaned copy against the size and SHA-256
that the candidate record and its derivation record under
`provenance/deposit/kg_edges_cleaned_2026-12-01/` give; the derivation record also gives the
identity of the original.)*
Rebuilding a later cache record does not recover historical metadata bytes.
If the deposit candidate includes retained cache artifacts, list their exact
pins and provenance separately; do not silently substitute newly built bytes.

> **Superseded in part, 2026-11-16 (owner; recorded on #1411).** Round 3, the ART-guided
> round, is not part of this release. The "Round 3 delivered collection" entry below is no
> longer a deposit entry: neither the candidates of 2026-11-22 and 2026-11-26
> (`docs/DEPOSIT_CANDIDATE_20261122.md` and `docs/DEPOSIT_CANDIDATE_20261126.md`, kept in the
> development repository), the candidate of 2026-12-01 (`docs/DEPOSIT_CANDIDATE_20261201.md`,
> kept there too) nor the current one, of 2026-12-24
> ([`DEPOSIT_CANDIDATE_20261224.md`](DEPOSIT_CANDIDATE_20261224.md)), carries or
> checksum-lists it. *(2026-11-19, #1670, and 2026-11-22, #1745: ART's recommendations move
> to the follow-up paper; ART's held-out score stays, so of the ART entry below only the
> cross-validated metrics and the training table are deposit entries. 2026-11-25, #1805:
> those two are the files of the 590 nm run in the successor candidate, recorded on
> 2026-11-26 (#1755); the earlier run's files are not deposit entries.)* The text below is
> kept as the record of 2026-10-12.

Candidate entries (2026-10-12, #1314): ART and the ART-guided round are in
the paper (owner). The candidate entries for deposit are:
- **Round 3 delivered collection:** 42 measurement and supporting-analysis artifacts
  under `data/experimental/dbtl2/`, including raw reads, processed tables, scripts,
  figures and documentation, cataloged in `round3_primary_data_manifest.json`. *(2026-11-20,
  #1713: its size and combined checksum are removed from this record; they stay in the
  development repository and are left out of the public release.)* Deposited only once the operator gives terms
  (Part B step 2, 2026-10-14).
- **ART DBTL3 bundle:** retained recommendation and model artifacts under
  `outputs/round3_recommendations/art_dbtl3/` (recommendations, model, training data
  and metric tables with recorded identities). Under the 2026-10-14 terms decisions the
  model (`art.cpkl`) stays out of any new published archive unless ART's terms allow it
  (Part B step 2; #1411, #1440). The original `ARTIFACTS_INDEX.md`
  remains withheld. Propose its approved separate view at
  `data/redacted/frozen/ARTIFACTS_INDEX.redacted.md` with
  `data/redacted/frozen/derivation.json`. The wider bundle, including
  `dbtl3_analysis.md`, needs a complete candidate member inventory before inclusion.

**Deposit deferral (owner decision, 2026-10-12):** Public deposit on Zenodo
(#83) is deferred until submission. The candidate entries define the round 3
scope if deposited at submission alongside rounds 1 and 2.

---

## Part A — historical inventory and attribution

The original paths and counts below describe the retained inventory. The
current payload boundary above takes precedence when preparing a deposit.

> ### MicroGrowAgents DBTL campaign data — KG snapshots, embeddings, and round-2 primary data
>
> Data artifacts behind the MicroGrowAgents (MGA) Design–Build–Test–Learn
> campaign for *Methylorubrum extorquens* AM1 ΔmxaF lanthanide-dependent
> growth-media optimisation. Code, analysis pipeline, and full provenance
> manifests: https://github.com/CultureBotAI/MicroGrowAgents
>
> #### Contents
>
> Filenames are **verbatim from the repository, build timestamps included** —
> they are the manifest keys and the names `download.yaml` pins, and the two
> embeddings are distinguishable *only* by filename (a Drive copy once served
> one under the other's name; see the repository's
> `gap:r2_embedding_not_distributable`).
>
> | # | Deposit path | Bytes | SHA256 (prefix) |
> |---|---|---:|---|
> | 1 | `kg_microbe_core_2026-01-24/merged-kg_nodes.tsv` | 209,096,591 | `e7f82ff13d2aa601…` |
> | 1 | `kg_microbe_core_2026-01-24/merged-kg_edges.tsv` | 1,077,184,974 | `22ba418c21809b67…` |
> | 2 | `kg_microbe_core_2026-01-31/merged-kg_nodes.tsv` | 209,545,218 | `8b4cda73ca7e9d02…` |
> | 2 | `kg_microbe_core_2026-01-31/merged-kg_edges.tsv` | 1,034,256,091 | `d13812a436bd0b1c…` |
> | 3 | `DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz` | 3,481,466,528 | `f95729c1ce4d2b9c…` |
> | 3a | `derived_index_2026-02-01/combined_ingredients.npz` | 448,526,550 | `0ef4ab2216975a8b…` |
>
> **Reconciling the KG members against upstream KG-Hub (#456):** the
> download-date directory names are local labels; the graphs are upstream
> **release 20260117** (`…2026-01-24/`) and **release 20260120**
> (`…2026-01-31/`). The 01-31 pair is byte-identical to its release members,
> so its SHA256s reconcile directly. The 01-24 **edges** file CANNOT
> byte-match release 20260117 — edge `id`s are `urn:uuid:` minted per merge
> run — and reconciles at the triple level instead: sorting
> `(subject, predicate, object)` over either file yields SHA256
> `4ad4456be10ab476…`, zero triples unique to either side (recorded per file
> as `semantic_digest` in `kg_artifacts_manifest.json`; recheck with
> `python scripts/hash_kg_artifacts.py verify --semantic`, #447). The 01-24
> **nodes** file is a strict subset of the release's — 1,509,390 rows vs
> 1,509,418, the 28 absent ids all GO/OBO annotation-property housekeeping
> terms referenced by no edge (`gap:kg_snapshot_release_id_unrecorded`,
> #435). A depositor comparing raw hashes against KG-Hub should expect
> exactly these two divergences and no others.
> | 4 | `DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz` | 5,693,643,085 | `0de03c4d059be089…` |
> | 4a | `current_cache_2026-05-04/metadata.json` | 1,080 | `8b5a13f85c66b4ee…` |
> | 5 | `round2_primary_data/` (19 files, three groups — see below) | 3,199,583 | combined `b3a8cd96f1b62496…` |
> | 6 | `round3_primary_data/` (42 files in `data/experimental/dbtl2/`, candidate) | withheld (#1713) | withheld (#1713) |
> | 7 | `art_dbtl3_bundle/` (`outputs/round3_recommendations/art_dbtl3/`, candidate) | ~26 MB | see bundle index |
>
> Per-file checksums ship alongside as `kg_artifacts_manifest.json`,
> `round2_primary_data_manifest.json`, and `round3_primary_data_manifest.json` (the last stays in the
> development repository and is left out of the public release, #1574; these JSON files are the manifests
> themselves; the `combined_sha256` values recorded **inside** them are
> `2e9e1d275a1b9550…` and `b3a8cd96f1b62496…` for the first two, the latter being the
> fingerprint shown for bundle 5 above; the Round-3 value is left out of the public release, #1713).
>
> #### Verifying against the MGA repository
>
> The manifests key files by **repository paths**. To verify a download with
> the repo's own gates (`just verify-kg-artifacts`,
> `just verify-data-integrity` — both need a repo checkout, not the deposit
> alone), place the deposit contents at:
>
> | Deposit path | Repository path |
> |---|---|
> | `kg_microbe_core_2026-01-24/*` | `data/raw/kg_microbe_core/historical/` |
> | `kg_microbe_core_2026-01-31/*` | `data/raw/kg_microbe_core/` |
> | `…512_2026-02-01_05_54_01.tsv.gz` | `data/embeddings/` |
> | `derived_index_2026-02-01/combined_ingredients.npz` | `data/cache/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01/` |
> | `…512_v2_2026-04-25_20_44_08.tsv.gz` | `data/embeddings/` |
> | `current_cache_2026-05-04/metadata.json` | `data/cache/embeddings/` |
> | `round2_primary_data/<group>/*` | per group: see `round2_primary_data_manifest.json` `recovery[].path_prefix` |
> | `round3_primary_data/*` | `data/experimental/dbtl2/` (candidate) |
> | `art_dbtl3_bundle/*` | `outputs/round3_recommendations/art_dbtl3/` (candidate) |
>
> With all eight KG-artifact files placed, `just verify-kg-artifacts` passes
> (8 of 8, combined `2e9e1d27…`).
>
> #### Artifact identity and recorded activity dependencies
>
> The two KG snapshots are **not interchangeable and neither is a superset of
> the other**: the 2026-01-24 edges file is *larger* than the 2026-01-31 one,
> and the two embeddings are demonstrably different builds (3.48 vs 5.69 GB;
> derived ingredient indexes of 208,811 vs 208,857 nodes).
>
> - **Frozen database:** retained production state with documented partial-load
>   lineage to snapshot **1**, internal additions and unresolved residual rows.
>   Neither raw archive is an exact replacement; see
>   [the snapshot source record](DATABASE_SNAPSHOT.md#included-content).
> - **v10 design generation (2026-01-30):** `ent:kg_microbe_0124` is a declared
>   input of `act:r1_range_selection`. This retrospective dependency declaration
>   is not an original byte-consumption receipt.
> - **v13 agentic run (2026-02-17):** snapshot **2** is a retrospectively declared
>   input, but the retained decision log supports embedding-index attribution,
>   not demonstrated raw-archive consumption. **Automated v14 recommendation
>   (2026-02-23):** the current activity declares Nd Sobol and Bayesian-optimization
>   artifacts, with no direct graph or embedding input. Availability of snapshot
>   **2** by either date does not demonstrate consumption or a database reload.
> - **Embedding 3 (2026-02-01) and its derived index 3a:** the index
>   (`combined_ingredients.npz`, 208,811 ingredient embeddings — rows whose
>   ids begin `CHEBI:`, `mediadive.ingredient:`, `mediadive.medium:`) is what
>   the v13 decision log reports reading. The original index was lost before it was hashed;
>   the deposited copy regenerates from embedding 3, reproducing exactly
>   208,811 nodes — *strong evidence of equivalence, not proof of
>   byte-identity*, stated here exactly as the provenance record states it.
>   Source and reconstruction have separate hashes; present checksum matches do
>   not recover the overwritten original index.
> - **Embedding 4 (v2, 2026-04-25):** a later rebuild (208,857-node index).
>   **No recorded activity in either round's manifest consumes it** — it is
>   the round-2-era distribution copy, deposited for completeness because it
>   is what a collaborator obtains today; its consumption is unrecorded, and
>   the deposit does not assert one. It is **not** the build behind the
>   round-1 agentic outputs.
>   Its recovered graph-run label is `20260423_nometatraits`; exact training-graph
>   bytes and an executed training command bound to this hash remain unverified.
>   The [embedding identity record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/reproduction/embedding_identity_2026-10-06.json)
>   owns the primary commit links and attribution limits.
> - **Cache metadata 4a (2026-05-04 rebuild):** this record names embedding
>   **4** as its source and reports 208,857 combined ingredient nodes. It
>   describes the later cache, not the 208,811-node historical index **3a**.
>   The retained artifact manifest includes no historical metadata sidecar
>   for index 3a; this later record must not be presented as that sidecar or
>   as evidence of byte-identity with the original index.
> - **Bundle 5:** the wet lab's delivered round-2 primary data, hashed as
>   delivered; no code regenerates it. The 19-file count deliberately excludes
>   the repo's `.measurement_type` marker files (pipeline bookkeeping, not
>   data — the manifest's `exclude` field, #93). Its three groups have
>   **different recovery standings** (recorded in
>   `round2_primary_data_manifest.json`'s `recovery` block):
>   - `biolog_raw` (7 files) — **already publicly archived**:
>     github.com/saadnaseem/mga_experimental_data_V1 (`SN1_RawReads`),
>     CC-BY-4.0 with `CITATION.cff`.
>   - `validation_48well` (8 files) — **already publicly archived** (same
>     repository, `48wellData`); the local copy is pinned to revision
>     `4f299a769e152561b17ab84e8fda4c72a85667c1`.
>   - `arsenazo` (4 files) — originally delivered locally; current distribution
>     and recovery are recorded by the primary-data manifest and download
>     contracts. A citable deposit is still a separate step.
>     `master_wide_with_nd_predictions.csv` is the primary record of the
>     neodymium arm and cannot be regenerated from code.
> - **Bundle 6 (Candidate):** the wet lab's delivered round-3 primary data (42 files
>   under `data/experimental/dbtl2/`, cataloged in `round3_primary_data_manifest.json`;
>   its combined checksum is left out of the public release, #1713). Delivered via collaborator Google
>   Drive (`dbtl2/`). Zenodo deposit deferred until submission (owner decision, 2026-10-12).
> - **Bundle 7 (Candidate):** the ART DBTL3 bundle (`outputs/round3_recommendations/art_dbtl3/`),
>   containing ART's 70 recommendations, training inputs, CV evaluation, and analysis memos.
>   Zenodo deposit deferred until submission (owner decision, 2026-10-12).
>
> #### Reconciling the deposit against upstream KG-Microbe (#456)
>
> The deposit directory names above are **our download dates**, which identify
> nothing upstream. The upstream releases are:
>
> | Deposit bundle | Upstream release | Reconciles by |
> |---|---|---|
> | `kg_microbe_core_2026-01-24/` | **20260117** | triple digest (edges); subset note (nodes) — see below |
> | `kg_microbe_core_2026-01-31/` | **20260120** | file SHA256 — byte-identical to the release members |
>
> **Do not expect the 2026-01-24 edges file to byte-match release 20260117.**
> It cannot: KG-Microbe mints each edge's `id` as a fresh `urn:uuid:` per merge
> run, so every one of its 6,369,983 rows differs on that column and, while
> that id scheme holds upstream, no two builds of the same graph agree
> byte-for-byte. Equivalence is established at the triple level instead — sorting `(subject, predicate, object)` over our
> file and the release member yields the same SHA256 `4ad4456b…`, with zero
> triples unique to either side:
>
> ```
> LC_ALL=C tail -n +2 merged-kg_edges.tsv | cut -f2,3,4 | sort | shasum -a 256
> ```
>
> The 2026-01-24 **nodes** file is a strict subset of release 20260117's:
> 1,509,390 rows against 1,509,418. The 28 absent ids are GO/OBO
> annotation-property housekeeping terms (`goslim_*`, `gocheck_*`, `OIO:status`,
> `IAO:0000233`, `RO:0002161`, `RO:0002175`); none appears as a subject or an
> object in the edges file, so no query can reach them and no reported number
> depends on them. The deficit's origin is unexplained
> (`gap:kg_snapshot_release_id_unrecorded`).
>
> #### Licence
>
> Apply the recorded release plan and retain source-specific terms:
>
> 1. Project-owned primary data: CC BY 4.0 is planned after submission, as
>    recorded in #722. This is a future plan, not a current licence assignment.
>    Decided on 2026-10-25 (#1411, Part B step 2): the four operator-delivered round-2
>    files (`round2_delivered_collection`) require explicit operator terms and
>    attribution as well, matching the round-3 delivery policy.
> 2. Biolog + 48-well groups: **already published CC-BY-4.0 by their
>    author** (github.com/saadnaseem/mga_experimental_data_V1) — this deposit
>    redistributes them under that licence with attribution; MGA is not the
>    licensor and cannot relicense them.
> 3. KG-Microbe snapshots and DeepWalk embeddings: review redistribution and
>    derivative terms separately for the sources actually included. A
>    project-level data licence cannot replace third-party terms. *(Reviewed on
>    2026-11-29, [#1831](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1831):
>    [KG_EMBEDDINGS_TERMS_REVIEW.md](KG_EMBEDDINGS_TERMS_REVIEW.md). The graph files,
>    the 2026-02-01 embedding and its cache go under CC BY-NC-SA 4.0, because BactoTraits
>    is merged in; the 2026-04-25 embedding leaves the next dated candidate.)*
> 4. Round 3 primary data: delivered by the operator with no licence stated. Superseded on
>    2026-10-14 (Part B step 2): deposited only once the operator gives terms and
>    attribution, with CC BY 4.0 as the target.
> 5. ART DBTL3 bundle: the ART run's outputs (`act:r2_art_run`: recommendations, model and
>    metric tables), its training input (`ent:r3_art_training_data`, derived from round-2
>    data) and the ART session's scripts and memos; none of it is an MGA output.
>    Superseded on 2026-10-14 (Part B step 2): each CSV is deposited with its own source's
>    attribution, and the model pickle stays out unless ART's terms allow it.
> 6. Ingredient tables (`mp_medium_ingredient_properties_original.csv` and
>    `mp_medium_ingredient_properties_with_roles.csv`): their notes appear to have been drafted
>    by an AI model, and many of the papers cited beside the notes do not support them. The
>    [label of 2026-12-04](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_tables_label_2026-12-04.json)
>    gives the review's counts. The owner decided on 2026-12-04 that both tables can carry
>    CC BY 4.0, the licence the project gives its own data (#722), in place of the curated-input
>    notice's "planned" for the original sheet
>    ([record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_tables_licence_2026-12-04.json)).
>    Their [citation updates](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_citation_updates_2026-12-04/README.md)
>    ship beside them under the same licence; the tables themselves are not changed.
>    *(2026-12-21, #2054: the candidate of that day gives both tables these terms and carries
>    the licence record, the label and the citation updates in one archive.)*

---

## Part B — prepare, review and publish

### Local preparation

1. Record the selected source commit, existing manifests and per-file
   availability/derivative contracts. Select the candidate's exact paths,
   sizes and full hashes from those records. Keep withheld originals out of
   the candidate even when they exist locally. Record missing inputs as missing;
   do not rebuild or repin them during packaging.
2. Review source-specific terms and attribution against that file list. The
   #722 decision names CAS-derived columns, the Lumpe excerpt, KEGG-derived
   maps and GTDB/LPSN as exceptions requiring separate handling. LPSN remains
   local-only under the recorded decision. Check the remaining named source
   contributions rather than assigning the planned project licence to them.
   **Release scope (owner, 2026-11-16, #1411):** Round 3 is not part of this release. Its
   delivery, its scripts and its external analysis are no longer deposit entries, so the
   operator's terms for them are not needed for this deposit. The round-3 bullets below are
   kept as the record of 2026-10-14. Still needed: the operator's terms and attribution for
   the four delivered round-2 files (decision of 2026-10-25, below). *(2026-11-30,
   [#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787): the operator gave
   CC BY 4.0 for these four files, for the five Round-1 result files, and for the two 590 nm
   ART tables and five of that run's files, but not for the local change to ART it ran with.
   In a second reply the same day (US Pacific), the operator also gave CC BY 4.0 for the two
   Round-1 workbooks ([#1846](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1846)).
   Attribution text is still needed. See
   [the terms record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/operator_terms_2026-11-30.json).)*

   **Terms decisions (owner, 2026-10-14, #1411)** for the staged candidate:
   - **Round-3 delivery** (the 42 files of the operator's `dbtl2` folder; no licence stated):
     deposited only after the operator gives explicit terms and attribution text, with
     CC BY 4.0 as the target, the licence of the published round-2 Biolog and 48-well groups
     (Part A, Licence item 2). The owner routes the request; this repository contacts no one.
   - **The external analysis in that delivery** (`biologOdin/analysis/`): included only if
     the operator's terms cover it, and then labelled "external, not adopted"; otherwise it
     is listed by checksum only.
   - **ART outputs:** *(2026-11-22, #1745 and #1670: only the cross-validated metric table
     and the training table are deposited, for ART's held-out score. The recommendations and
     the training-fit metric table are not. 2026-11-25, #1805: in the successor candidate,
     recorded on 2026-11-26 (#1755), the two deposited files are those of the 590 nm run.
     2026-11-30, #1787: the person who ran it gave CC BY 4.0 for both tables and released
     five of the run's files, tracked under `provenance/art_590_run/`; the local change to
     ART it ran with, and the run's archive as it is, since it holds a copy of that change,
     stay out at their request. The owner decided the same day to deposit the run's three saved
     model objects under CC BY 4.0, without its checkpoints folder
     ([#1852](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1852)). 2026-12-22, #1852:
     the owner took that decision back, so the candidate of that day leaves the three model
     objects out.)* As written on
     2026-10-14: the CSV outputs
     (recommendations, metric tables, training table) are deposited with attribution. The pickled model `art.cpkl` stays out of any new published
     archive unless ART's terms allow redistributing it. The local stage still holds the
     model, so the archive build must drop it.
   - **`art.cpkl` in the existing frozen archive:** the model is already in the frozen
     supporting-artifacts archive (`provenance/frozen_distribution/manifest.json`), which is
     shared by link. The project downloader fetches that archive anonymously, so restricting
     the link would break `just download-project`. The owner decided to keep the sharing
     until after submission ([#1439](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1439)).
     *(2026-11-30: the operator said the saved ART model objects may also be left out, and
     gave no reason for them. The owner decided the same day that `art.cpkl` stays shared
     until submission; a removal plan,
     [#1850](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1850), was closed.)*
   - **MGA-produced items:** the #722 plan applies, the Berkeley Lab software licence for code
     and CC BY 4.0 for MGA-generated data. It does not relicense third-party files.
   - **Round names:** the README's round-name table is §0e of
     [the resolved bench questions](EXPERIMENTALIST_QS_RESOLVED.md), which includes the
     manuscript's labels ([#1302](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1302)).
     Re-check that column against the manuscript before the archive is built.
     §0e owns the map. The wording derived from it for the deposit README, with the release
     scope of 2026-11-16 applied, is in
     [DEPOSIT_README_ROUND_NAMES.md](DEPOSIT_README_ROUND_NAMES.md): Part A is the text to
     paste, Part B is notes for the README's author.
   - **Still open:** whether the bench operator is named as data creator is an author
     input. The author list with ORCID iDs is the preprint's, recorded in `CITATION.cff`
     ([#1604](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1604)); all five
     authors have an iD since the owner confirmed the last one on 2026-11-22
     ([#1726](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1726)). Publication stays at
     submission.

   **Review refinements (#1438, #1443).** These apply the decisions above to the candidate.
   They are not owner decisions:
   - **Listing the round-3 delivery before its terms arrive:** by path, size and sha256 only,
     with no download location. The listing is generated at
     `provenance/deposit/round3_primary_data_checksums_only.json` as a privacy-reviewed
     derivative of `round3_primary_data_manifest.json`, because that source manifest records
     a local root path, file mtimes and the delivery location, so it cannot ship as the
     Part A listing describes.
   - **Code in the round-3 delivery:** its Python scripts need code terms as well, since a
     data licence grants nothing for code.
   - **Attribution of the ART CSVs:** the recommendations and the two metric tables are the
     ART run's outputs and carry ART's attribution. The training table is a curated input
     (`ent:r3_art_training_data`) built from round-2 AUC_740 values, so it carries the
     round-2 data's attribution and terms.
   - **ART's licence:** its academic licence permits redistribution in source or binary form
     with its copyright notice, for internal, research and non-commercial use by academic,
     non-profit or US-government users. It does not mention trained models.
   - **MGA-produced members of this candidate:** the redaction derivation record
     (`data/redacted/frozen/derivation.json`) and the two KG cache records (`kg_caches`: an
     index computed from the 2026-02-01 embedding, and a cache build record written by
     `scripts/filter_embeddings.py`). The cache records derive from the embeddings, so they
     also follow the KG and embedding review (`kg_and_embeddings`). The two redacted views
     (of the withheld round-2 workbook and of ART's index) carry their sources' content and
     keep their sources' terms; redaction does not relicense.
   - **Owner decision on delivered round-2 files (2026-10-25, #1411):** the four
     operator-delivered round-2 files (`round2_delivered_collection`, the
     `plate_designs_v10_maxprooptblock_long__round2_results_asezuran/` folder) carry no
     licence from the operator and require explicit operator terms and attribution before
     publication, matching the round-3 delivery policy rather than being relicensed under
     the #722 project-data plan. *(2026-11-30, #1787: the operator gave CC BY 4.0 for the
     four files; the attribution text is still needed.)*
   - **Tooling:** `scripts/adhoc/prepare_deposit_candidate_1440.py` (left out of the public
     release with its output, #1709) generates the revised
     candidate specification (`provenance/deposit/candidate_2026-10-15.json`,
     `DEPOSIT_CANDIDATE_20261015.md`; both left out of the public release, #1709) and the privacy-reviewed
     Round 3 derivative (`provenance/deposit/round3_primary_data_checksums_only.json`),
     excluding `art.cpkl` (`withheld_pending_licence`), moving the 42 round-3 files into
     `listed_checksum_only`, and assigning `round2_public_collection` to
     `art_training_dbtl12.csv` ([#1440](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1440)).
     Restaging the final archive awaits the operator's terms and attribution for both the
     round-3 delivery and the four delivered round-2 files. *(2026-11-16: only the four
     delivered round-2 files; the round-3 delivery is outside this release. 2026-11-30,
     #1787: their terms are given; only the attribution text is awaited.)*
3. Prepare only a new, owned staging tree from reviewed copies. Preserve
   originals and verify their hashes and metadata before and after copying.
   For each archive, inventory every member, reject unsafe paths and links,
   and remove owner names and absolute local paths from archive metadata.
   Preserve already published pinned archives; a changed payload requires a
   separately identified candidate.
4. If the candidate contains the legacy design directory, generate its
   provenance note **in staging only**, then check it with
   `uv run python scripts/write_design_dir_readme.py --check --dir <staged-design-directory>`.
   The generator uses the same `--dir` option without `--check`. Add the note
   only if that staging path is absent and inventory it as new metadata. If
   an existing README differs, stop for review instead of overwriting it.
   Never invoke its default write against original data. See
   [the design-directory provenance](DESIGN_DIRECTORY_PROVENANCE.md).
5. Write a technical deposit README for the actual candidate. Include the
   historical attribution limits from Part A, exact member hashes, original
   versus derivative paths, distribution notices and the separately reviewed
   terms. Review metadata and content for private material before publication.
   The final version and repository URL must identify the selected release;
   do not copy the old `1.0.0` placeholder or expose this private repository.
6. Validate the candidate in an isolated repository checkout with its existing
   policy contracts. Use `just verify-kg-artifacts` for a KG payload and
   `uv run python scripts/hash_input_data.py --dataset round2-primary --verify`
   for primary data. Assert the candidate's promised files and derivatives are
   present in addition to recording verifier exit status. The complete supported
   installation should also pass `just verify-data-integrity`. Record verified,
   withheld, regenerable and missing counts separately; a policy-aware pass
   does not mean every historical original was installed.
7. Check the current download manifests' Drive sharing with
   `just deposit-sharing-checkpoint` (#705). This read-only command runs
   `audit_manifest_sharing.py --check --require-complete`: exit 0 means every
   discovered Drive target was checked and conforms to the recorded policy;
   exit 1 means a complete audit found confirmed drift; exit 2 means the audit
   is incomplete, including absent credentials, unreadable manifests, no discovered
   targets or failed lookups. Incompleteness takes precedence when drift is also
   found. Preserve
   the full report and actual exit status in a dated preparation receipt,
   alongside the source commit and names and SHA256 hashes of the inspected
   `download*.yaml` manifests. Interpret exit 1 as confirmed drift only with a
   completed audit report; a traceback or command failure is not a completed receipt.
   A passing receipt covers sharing at preparation time only. It is not continuous
   monitoring or approval to change permissions,
   upload or publish. Keep account credentials outside the candidate and receipt;
   the existing [Drive audit setup](GETTING_STARTED.md) describes access.

A primary-data-only deposit is an option after the same checks and approval;
its size does not exempt it from the privacy or terms review. Existing package
archive checks cover the software wheel/sdist, not a scientific-data deposit.

### Final authorization and account actions

Present the exact candidate inventory, archive hashes, technical README,
source-specific terms, version, destination account and intended visibility
for the owner's approval. Creation/upload and final publication are distinct
actions; a reviewed local candidate does not authorize either. After approval,
use the selected account, preserve filenames that the download contracts pin,
and record the resulting DOI and verified remote identities.

The code repository remains private. A public code release uses a new repository
with a clean tree and no inherited history, following the
[release-content decision](RELEASE_CONTENT_POLICY_AUDIT.md#disposition-and-owner-decision).
Select that destination and its release settings before publication. Local
preparation does not create the repository or change existing access controls.

**Post-DOI repo steps** (tracked under #83; do not close it until these land):

- Update only the applicable entries in `download.yaml` and
  `download_ber_cmm_am1.yaml` for the approved DOI payload, keeping pinned
  filenames and hashes. Do not imply that a partial deposit contains every
  artifact served by those manifests.
- Verify on a clean machine: download from the DOI, place per the path-mapping
  table and derivative contracts, then verify the declared scope **from a repo
  checkout** using the commands above. Run the full supported installation
  integrity check when all of its datasets have been acquired.
- Record the DOI in the repository gap evidence and hand off any external
  availability-statement update to its separate repository. Close each gap in
  `provenance/gaps/` only when its own required artifacts have DOI-backed
  delivery and the corresponding fresh-acquisition and integrity evidence.
  A primary-data-only deposit does not close
  `gap:r2_embedding_not_distributable`; evaluate
  `gap:r2_primary_data_no_recovery_path` against its separate requirements.
