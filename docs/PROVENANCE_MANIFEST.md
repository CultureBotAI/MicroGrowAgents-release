# DBTL Provenance Manifest

A standardized, machine-checkable record of how each DBTL round's
**recommendations**, **experimental design**, and **results interpretation**
were produced — and precisely how much of that can be reproduced.

| | |
|---|---|
| **Schema** | [`src/microgrowagents/schema/provenance_manifest.yaml`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/src/microgrowagents/schema/provenance_manifest.yaml) |
| **Instances** | `data/provenance/round0_manifest.yaml`, `round1_manifest.yaml`, `round2_manifest.yaml`, `campaign_index.yaml` — **local-only, generated** |
| **Model** | [`src/microgrowagents/provenance/manifest.py`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/src/microgrowagents/provenance/manifest.py) |
| **Builder** | [`src/microgrowagents/provenance/builder/`](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/src/microgrowagents/provenance/builder) with `scripts/build_provenance_manifest.py` as the CLI adapter |
| **Verifier** | `scripts/verify_provenance_manifest.py` |
| **Tests** | `tests/test_provenance_manifest.py` and `tests/test_provenance_builder_modules.py` |

```bash
just build-provenance-manifest      # generate manifests from repository state
just verify-provenance-manifest     # integrity + checksums + summary drift
just validate-provenance-manifest   # linkml-validate against the schema
just provenance-replay-plan         # ordered commands to reproduce each round
```

> **The manifests are internal artifacts, not repository content.** They live
> under `data/`, which is gitignored by the 2026-06-15 local-only policy, and
> they describe artifacts that are themselves local. Start with
> `just build-provenance-manifest` — nothing in `data/provenance/` exists until
> you do. The schema, model, builder, verifier and tests *are* tracked, so the
> record is reproducible on any machine that has the campaign data.
>
> Everything the manifests assert is re-derivable from local state, so this
> costs nothing in auditability: `just verify-provenance-manifest` re-hashes
> every artifact and recomputes the reproducibility summary from scratch.
> Instance-layer tests skip cleanly where the manifests have not been built.

---

## The central idea

The requirement is traceability and reproducibility **up to but excluding
nondeterministic steps**. That phrase only becomes meaningful if "nondeterministic
step" is a typed property of the record rather than a caveat in prose. So every
`Activity` carries a required `determinism` class, and the classes fall into two
disjoint groups:

| Group | Classes | Contract |
|---|---|---|
| **Replayable** | `DETERMINISTIC`, `SEEDED_STOCHASTIC`, `TOLERANCE_REPRODUCIBLE` | Must carry a `ReplaySpec`: exact command, pinned environment, every random seed, expected output checksums, comparison method |
| **Boundary** | `NONDETERMINISTIC_COMPUTATIONAL`, `NONDETERMINISTIC_GENERATIVE`, `HUMAN_JUDGEMENT`, `PHYSICAL_EXECUTION` | Cannot be re-executed to the same result. Must carry a `NondeterminismRecord` **and freeze its outputs** |

**Freezing is the mechanism.** A boundary activity's outputs must be marked
`frozen: true` with a `sha256`. A frozen artifact is then a *pinned input* for
everything downstream — which means the deterministic closure can reach **past** a
nondeterministic step instead of terminating at it.

```
  curated inputs ──▶ [HUMAN_JUDGEMENT]  ──frozen──▶ factor ranges
                        range selection              │
                                                     ▼
                                          [SEEDED_STOCHASTIC] ──▶ design matrix
                                            MaxPro, seed=42          │
                                                                     ▼
   plate reader ──▶ [PHYSICAL_EXECUTION] ──frozen──▶ raw workbook ──▶ [DETERMINISTIC]
                       wet lab + measure                               statistics
                                                                          │
                                                                          ▼
                                            [NONDETERMINISTIC_GENERATIVE] ──frozen──▶ report
                                                 LLM interpretation
```

Every arrow crossing a boundary passes through a checksum. That is the whole
reproducibility argument, and it is computed, not asserted:

```python
from microgrowagents.provenance.manifest import deterministic_closure, load_manifest

m = load_manifest("data/provenance/round2_manifest.yaml")
deterministic_closure(m)   # → activity ids, in dependency order
```

An activity joins the closure only when (1) its class is replayable, (2) it has a
runnable command and pinned environment, and (3) every entity it uses is pinned or
produced by an activity already in the closure. Computed as a least fixed point.

Structured YAML/JSON replay comparisons allow the declared numeric tolerance and
exclude timing metadata. For the v10 design validation report, a changed absolute
`schema_path` can also match when both references use the expected relative schema
location, the new reference resolves inside the active checkout, and both schema
files have identical SHA-256 hashes. The comparison records that hash. Missing or
changed schema files remain unverified, and all other substantive report values
must still match. This scoped relocation check preserves both report files
([#891](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/891)); it does not
recover unavailable historical schema bytes.

---

## What the rounds actually look like

> **Three rounds, one of them a design round (added 2026-08-12, #518).** The campaign
> now spans **DBTL0 → DBTL1 → DBTL2**. DBTL0 is the knowledge-driven MP_plus medium
> design (2026-01-24) that produced `ctrl_media`, the control every DBTL1/2 plate
> carries: a single boundary-class activity `act:r0_mp_plus_design` that freezes its
> output `ent:ctrl_media_recipe` under a SHA256, with no data-driven Build/Test/Learn of
> its own — so its deterministic closure is empty by construction, not omission. It is a
> `PRECEDING_ROUND` of DBTL1 in `campaign_index.yaml`. DBTL1 and DBTL2 are the two
> executed rounds described below; where this document says "both rounds" it means those
> two, and DBTL0 is the design step they depart from.

> **Counts are deliberately not printed here.** They were, and they drifted: this
> table once read 21 activities / 12 closure / 22 frozen / 43 checksums / one
> blocking gap for round 2, none of which was still true. A hand-maintained copy of
> a generated fact is a liability — the same failure `NEXT_TASKS.md` hit three
> times. For live figures run:
>
> ```bash
> just verify-provenance-manifest     # activities, closure, boundary, frozen, checksums
> just gaps                           # open gaps, by severity, plus the loss ledger
> ```
>
> Both read the built manifests, so they cannot disagree with them.

Boundary steps are not failures of rigour — they are the irreducible parts of an
experimental campaign. Round 1's **eight**: factor-range selection, the v13 agentic
run, wet-lab execution, instrument measurement, the plate-label correction, the LLM
interpretation, the v14 recommendation, and the v15 plan adjudication. All freeze
their outputs, in both rounds. For a period round 2's orthogonal 48-well validation
had no raw data in the repository and surfaced as an *acknowledged*
`UNFROZEN_BOUNDARY_OUTPUT` backed by `gap:r2_48well_raw_data_missing`, then rated
BLOCKING — that was the mechanism working,
the hole visible on every verification run rather than absent from the record. The
raw export arrived on 2026-07-26, the gap is CLOSED, and Figure 7 is now rebuilt
from data. **Run `just gaps` for the current blocking set rather than trusting this
paragraph.**

---

## What this record is designed to make impossible to hide

The schema exists to force four things into the open that narrative documentation
lets slide.

### 1. Corrections stay in the record

On 2026-02-23 round 1's condition labels were judged swapped, relative to a pipetting
protocol that turned out to be a generated suggestion the bench never used. The swap was
applied and reverted the same day. The record keeps both sides of that decision:
- the `plate*_INCORRECT_LABELS_*.tsv` archives are entities with `superseded: true`;
- the current plate files are their successors;
- `act:r1_label_correction` links the two;
- `corr:r1_plate_label_swap` cites the mismatch report as its evidence. It deliberately
  lists no `superseded_entities`, since nothing was invalidated (#850).

The correction was first recorded as `severity: BLOCKING`, with the consequence that *any
round-1 analysis produced before 2026-02-23 is invalid*. The swap and that consequence
were later refuted:
- each current plate file is byte-identical to its archive;
- `corr:r1_plate_label_swap` now begins "REFUTED", with severity MINOR;
- `claim:r1_pre_correction_invalid` is REFUTED;
- `act:r1_label_correction` is SUPERSEDED.

The record keeps the reversed decision instead of deleting it, which is the point of this
section (#1263).

Some corrections cannot enter the record before submission, because they would change
frozen entities or the test-pinned manifest digests. The design-lineage ones (#1216) are
recorded in [the design-lineage errata](DESIGN_LINEAGE_ERRATA.md). Among them: round-2
entities that point at the round-1 design files and a round-1 memo with the wrong
methanol bound. Three descriptive ones were corrected before submission, on 2026-10-08,
by the owner's decision of 2026-10-07 (#1238): the campaign note on which matrix each
round executed, the round-1 seed labels and part of the round-1 wet-lab input. On
2026-10-08 the owner extended that decision to two more record corrections in the same
re-pin:
- the records that still stated the refuted label swap, namely the campaign-index note and
  the round-1 summary (#1263);
- the rest of the wet-lab input (#1264).

### 2. Refuted claims stay in the record

`InterpretiveClaim` has a `status` (`SUPPORTED` / `PROVISIONAL` / `REFUTED` /
`SUPERSEDED` / `WITHDRAWN`), and refuted claims are retained rather than deleted.
Round 2's NdPO₄ precipitation-risk hypothesis is recorded as `REFUTED`, with the
refuting activity named and the refutation quantified (r = +0.23, wrong sign; 54 of
62 model-HIGH-risk conditions show stable abiotic signal). The reasoning history is
auditable, not silently rewritten.

Claims also carry `falsification_test` — the observation that *would* refute them.

### 3. Cross-round comparability is a typed fact

Round 1 read endpoint OD₆₀₀ at 600 nm; round 2 read kinetic AUC at 740 nm on a
different instrument. `MeasurementModality` records wavelength, assay, instrument
and timepoints, plus a `comparability_note` stating what may and may not be
compared. The near-zero cross-round rank correlation was recorded as modality drift rather than
rediscovered as a biological finding; that attribution is **CONTESTED 2026-08-02**,
since round 2 also changed the media.

### 4. Gaps are declared, never filled with plausible values

The builder computes checksums, sizes and availability from disk. It does **not**
invent operator names, instrument serials, package versions or timestamps. What
isn't known becomes a `ProvenanceGap` with a severity, a consequence, and a
remediation.

**The open set is NOT restated here.** It used to be, as a hand-maintained table, and
it drifted: on 2026-07-28 that table still listed both `*_unverified_replay` gaps as
open and MAJOR (they are CLOSED and MINOR) and asserted "No replay has been executed
and compared" while every replay specification was VERIFIED. Restating a computed value
in prose is how this document goes stale, so it no longer does it — and this very
sentence proved the point on 2026-07-29, when it still read "24 of 24" after a
twenty-fifth replayable activity was registered. The count is deliberately not written
here now; run `just verify-provenance-manifest` for it.

For the current set, with severities and consequences:

```
just gaps                          # regenerates docs/BENCH_GAPS.md + docs/TECHNICAL_GAPS.md
just verify-provenance-manifest    # replay counts, gap references, drift
```

`docs/TECHNICAL_GAPS.md` is the actionable backlog — every open technical gap with what
closing it takes. `docs/BENCH_GAPS.md` adds the artifact-loss ledger and the bench-facing
set.

**Three examples resolved 2026-07-25** (retained as CLOSED gaps, since how a gap
closed is itself provenance). These are illustrative, not the full set — 18 gaps are
now CLOSED; run `just gaps` for the current list. The **Was** column records the
severity each carried AT THE TIME, which is deliberately not the severity the
manifests carry now: a closed gap is re-rated by its remaining consequence, and all
three are MINOR today.

| Gap | Was | How it closed |
|---|---|---|
| `gap:r2_missing_recommendation_outputs` | was BLOCKING | `outputs/round2_recommendations/` recovered from git history at `4f161b3^` — and revealed a third document STATUS.md never cited, `v16_revised_recommendation.md`. That directory carries a RETRACTED_PAIRING.md marker: the recovery stands, the JOINT growth-vs-Nd reasoning inside it does not (#723) |
| `gap:r2_art_artifacts_external` | was BLOCKING | False alarm: `ARTIFACTS_INDEX.md` cites collaborator paths, but the whole ART bundle is in-repo under `art_dbtl3/results/dbtl3/` and is now checksummed. *Corrected 2026-10-09: "in-repo" means the maintainer's checkout. `outputs/` is gitignored, so the bundle is not in git. Its pinned files are the `ent:r2_art_*` entries in `frozen_baseline.json`; all but the index install through `just download-project`, which needs CultureBot shared-drive access, and the index is withheld (a redacted view exists). The training table is unpinned (#1314).* |
| `gap:r1_interpretation_narrative_not_retained` | was MAJOR | Round-1 `INTERPRETATION_REPORT.md` recovered from git history; it lives under the older `_experimental_analysis` directory name |

### Declared breaks vs. silent breaks

A manifest is **not** required to be unbroken — real campaigns have broken links.
It is required to declare them. `check_manifest_integrity` marks an ERROR as
`acknowledged` when a declared gap names the same subject and states the error's
code in its `acknowledges` field, and the gate is:

```python
unacknowledged_errors(manifest) == []
```

A gap that states no code acknowledges nothing (#2250). Until 2026-12-15 any open gap
excused every error on the activities and entities it named, whatever the gap was
about; in a checkout with no data files, gaps about other things excused 25 of 44
`UNFROZEN_BOUNDARY_OUTPUT` errors that way. The codes a gap may state are the
schema's `IntegrityErrorCodeEnum`.

Both rounds currently report **zero** integrity errors, acknowledged or otherwise —
4 warnings each, no errors. Do not take that number from this paragraph; run the
verifier.

*(Superseded, kept because it shows the mechanism: round 2 used to report two
acknowledged `UNFROZEN_BOUNDARY_OUTPUT` errors for the unpinned ART model and
recommendations. They were tolerated because they were declared, and closing
`gap:r2_art_artifacts_external` is what cleared them. This paragraph asserted they
were still present for three days after that gap closed — which is why the document
no longer states counts it does not compute.)*

---

### A gap's wavelength claims are fields

A gap record often says in prose how a wavelength is known: who stated it, or that an
instrument wrote it. The verifier's prose check reads only a few assertion words, and it
skips a whole record that carries a history marker such as "CORRECTED", which every
record that discusses round 1's wavelengths does. So such a record also states the claim
as fields:

```yaml
wavelength_claims:
- modality: mod:r1_od600
  wavelength_nm: 600.0
  evidence_class: ATTESTED_BY_PARTICIPANT
```

`verify_provenance_manifest.py` compares each claim with the modality's record: the
manifest's own, then the other manifests it was given. It checks open
and closed gaps, whatever their prose says. When the registry changes a wavelength or its
evidence class, every gap that states the old one fails until it is brought up to date
(#2242). The check does not read the prose: a record whose fields are right and whose
sentence is wrong still passes.

Verify the round manifests together. The verifier does not consult the registry for a
claim, so a frozen manifest cannot fail because the registry moved later; a claim whose
modality no supplied manifest declares is reported as not checked (#2258), and in the
default run, which has every round, it is a failure (#2259). The tracked
gap records are compared with the registry by `tests/test_gap_wavelength_claims_2242.py`.

## Structure

PROV-O aligned (`prov:Entity` / `prov:Activity` / `prov:Agent`, with `prov:used`,
`prov:wasGeneratedBy`, `prov:wasDerivedFrom`, `prov:wasAssociatedWith`,
`prov:wasInvalidatedBy` on the corresponding slots).

**Core**: `ProvenanceManifest` (tree root) · `CampaignIndex` · `Campaign` ·
`Objective` · `DBTLRound` · `Entity` · `Activity` · `Agent`

**Reproducibility**: `ReplaySpec` · `KeyExclusion` · `ExecutionEnvironment` · `PackageVersion` ·
`RandomSeed` · `NondeterminismRecord` · `LanguageModelInvocation` ·
`HumanDecisionRecord` · `ReproducibilitySummary`

**Domain**: `WetLabExecution` · `ProtocolDeviation` · `DataCorrection` ·
`MeasurementModality` · `DesignSpecification` · `FactorRange` · `ModelFitMetric`

**Interpretation**: `InterpretiveClaim` · `Evidence`

**Honesty**: `ProvenanceGap` · `Parameter` · `EntityUsage`

A few slots that carry more weight than their size suggests:

- `Objective.proxy_for` / `proxy_caveat` — AUC₇₄₀ is a *growth proxy* for the REE
  objective; the caveat travels with the objective definition so it cannot be
  dropped from a downstream summary.
- `ModelFitMetric.is_optimistic` — separates a training-fit R² from a cross-validated
  one, so the honest number is unambiguous.
- `InterpretiveClaim.generative_contribution` — records which part of a claim came
  from an LLM versus deterministic computation.
- `NondeterminismRecord.verification_strategy` — **required**. A boundary step must
  say how a third party gains confidence in its output *without* replaying it.
- `NondeterminismRecord.kind` — why the step cannot be replayed. `EXTERNAL_EXECUTION`
  (the step was run outside this repository and its environment and intermediate files
  are not held here) was added within schema version 1.9.0 on 2026-11-24 for the 590 nm
  ART run (#1787), so a manifest that carries it needs the schema at or after that change.
- `Entity.availability` — `IN_REPO` / `GITIGNORED` / `EXTERNAL` /
  `COLLABORATOR_PRIVATE` / `NOT_RETAINED`. Lineage entries survive even when the
  artifact does not. The builder sets `IN_REPO` for any file present on the build
  machine, tracked or not; in a deposit copy `IN_REPO` therefore also covers a deposit
  member placed at its repository path. A sixth value, `NOT_RELEASED`, is set only in
  deposit copies, for a file that is in neither the public release nor the deposit. The
  verifier skips it when it is absent. When a reader has regenerated it, the verifier
  hashes it and reports a match, or warns of a difference without failing (#1776, #1794). The
  value was added within schema version 1.9.0, so a copy that carries it needs the
  schema at or after that change.

### Timestamps

`IsoTimestamp` makes the UTC offset optional. Several timestamps were copied
verbatim from artifacts storing naive local time; a missing offset means the offset
was not recorded, **not** that it is UTC. Stamping one in would assert a fact the
source doesn't support (`gap:naive_timestamps`).

### Chaining rounds

`ManifestReference.sha256` is a *canonical content digest* — SHA256 over the
manifest with `generated_at` removed and keys sorted
(`canonical_manifest_sha256`). File-level hashing would churn on every rebuild;
this tracks meaning instead of build time.

---

## Maintaining it

The manifests are generated, not hand-edited. Versioned modules under
`src/microgrowagents/provenance/builder/` hold the curated lineage — which activities
ran, their determinism class, and their replay command — because only a human knows
that. `round0.py`, `round1.py`, and `round2.py` own their respective records;
`runtime.py` owns repository introspection and record factories; `assembly.py` owns
shared assembly; and `orchestrator.py` owns campaign ordering and serialization. The
tracked CLI script delegates to that API.

Every assembled round and campaign index is validated against the LinkML schema before
it crosses its module boundary. `contracts.py` is the single owner of schema and
manifest versions. Everything mechanically checkable still comes from repository state
at build time. Since the manifests are local-only, the builder (not the generated file)
is the artifact of record.

**Gap records live outside the builder** (#219): one canonical, git-tracked YAML
file per gap under `provenance/gaps/`, plus ordered per-round membership lists in
`provenance/rounds/round{0,1,2}_gaps.yaml`. To add or amend a gap, edit those data
files — never the builder. A gap shared by both rounds is one file listed in both
membership lists, so the rounds cannot drift apart on its text, severity or
status (this replaced the assembly-time "longest prose, worst severity"
reconciliation heuristic). The builder's `load_gap_records` fails the build on a
dangling id, a duplicate, a `gap_id`/filename mismatch, or an orphan file no
round references.

Re-run `just build-provenance-manifest` after changing any referenced artifact.
Three tests guard this:

- `test_builder_is_deterministic` — two builds of identical state must agree
  (runs everywhere, including a fresh checkout with no data).
- `test_local_manifests_are_not_stale` — a built copy must still match what the
  builder produces now.
- `test_in_repo_entity_checksums_match_disk` — recorded SHA256s must still
  describe the files on disk.
- `test_decomposed_builder_matches_the_pre_refactor_semantic_golden` — record IDs,
  ordering, relationships, claim status/evidence, and replay specifications remain
  identical to the #601 pre-refactor baseline after live checkout facts are removed.

The optional `just audit-issue-states --check` command compares explicit issue-state
assertions with GitHub in `docs/PQQ_STORY.md`, `docs/SOBOL_NAMED_RESPONSE.md`,
`docs/TECHNICAL_GAPS.md` and `docs/DECISIONS_FOR_HUMANS.md` (#714). It reads the
generated control document without rebuilding or editing it. Issue pairs, Markdown
emphasis and dated state labels are recognized; later references such as "fixed via"
are not assigned the earlier state. Fenced or indented code, single-line code spans,
and historical "was open" wording are excluded. Literal comment markers inside
those code examples do not hide later assertions (#1399). Findings identify
locations for human review rather than correcting
historically qualified prose automatically.

Without `--check`, the command reports and exits zero. With it, mismatches exit 1 and
incomplete lookups or unreadable documents exit 2, taking precedence over known
mismatches. Missing authentication is explicitly `AUTH_UNAVAILABLE` and exits zero
for credential-free environments; it is not a verified clean result. `--json` emits
coverage and findings to stdout. This read-only network audit is not a default CI
prerequisite and never changes documents, issue states or credentials. Both
authentication and issue lookups explicitly target GitHub.com (#1398).

### Adding a round

1. Add `builder/roundN.py` with a `ROUND_DEFINITION_VERSION` and one
   `build_roundN(previous_round)` function. Do not add the records to another round's
   module.
2. Add `provenance/rounds/roundN_gaps.yaml`; shared gaps stay single-source under
   `provenance/gaps/` and are listed by every applicable round.
3. Chain the round through `derived_from_manifests`, then register its build order and
   campaign-index reference in `orchestrator.py`.
4. If the schema changes, update the LinkML schema and the version in `contracts.py`
   together.
5. Run the builder, verifier, schema validator, replay checks, and frozen-baseline gate.
   The semantic golden may change only when the lineage change is intentional and
   reviewed; a purely structural refactor must leave it unchanged.

**To record a new activity**, decide its determinism class first — the rest follows:

- Replayable → add a `ReplaySpec` with command, environment, seeds, expected outputs.
- Boundary → add a `NondeterminismRecord` with a `verification_strategy`, and freeze
  every output with a checksum.

If an output genuinely cannot be pinned, do not fake `frozen: true`. Declare a
`ProvenanceGap` naming the entity, with `acknowledges: [UNFROZEN_BOUNDARY_OUTPUT]`;
the verifier will report the error as acknowledged and the record stays honest.

---

## Relationship to existing provenance in this repo

This manifest is the round-level spine tying together machinery that already
existed in pieces:

| Existing | Relationship |
|---|---|
| `input_data_manifest.json` | Curated-input checksums — referenced as a pinned `Entity` |
| `data/checksums.txt`, `outputs/*/input_data_checksums.json` | Per-run experimental checksums — the per-analysis layer beneath this one |
| `mp_plus_schema.yaml` `ProvenanceMetadata` / `Decision` / `SkillUsage` | Generation-time decision logs — `v14_generation_provenance.json` is a frozen boundary output here |
| `microgrowagents/provenance/` (`ProvenanceTracker`) | Session-level event tracking — the natural place to close `gap:missing_llm_invocation_detail` |
| `scripts/provenance/harness_trace_hook.py`, `trace_session.py` ([trace guide](HARNESS_TRACES.md)) | The Claude Code hook writes a hashed, redacted tool-call log; `just trace-session` deposits the local transcript and derives model-call metadata. The [historical recovery audit](HISTORICAL_ACTIVITY_RECOVERY.md) owns per-activity recovery and remaining input/context gaps. The active Codex account uses the separate adapter and registration in the [execution notes](AGENTIC_EXECUTION_NOTES.md#current-execution-state). |
| `provenance/agentic_program_runs.json`, `provenance/agentic_program_execution_account.json` | The completed prospective account attaches `LLMActivitySpec` records to the historical generative activities. The account index pins the original scores, separate diagnostics and local verification receipts. Complete execution and measured concordance do not establish historical equivalence or measured mandatory C2/C3 comparisons. Native re-audits use the retained frozen execution checkout and preserve original runtime paths. |
| `experimental_design_schema.yaml`, `experimental_analysis_outputs_schema.yaml` | Artifact-level schemas — referenced via `Entity.schema_ref` / `schema_target_class` |

It also targets two open bbop-skills audit findings: input hashing (Criterion 4)
now extends across the full round lineage rather than curated inputs alone, and
artifact retention (Criterion 9) is expressed per-entity via `retention_tier`.

## Replay script bindings across checkouts

New replay sidecars declare `code_hash_scheme: repo-relative-scripts-v2` and a
`code_sha256` over framed repository-relative script names and their content hashes.
The replay runner and manifest builder share this implementation. Moving identical
scripts to another checkout preserves their binding; changing a recognized script's
name or bytes invalidates it. The command string must still match exactly.

Historical sidecars without a scheme retain their original absolute-path digest.
The builder can verify that digest after relocation only when the sidecar's recorded
absolute output paths and their matching manifest entity paths establish one consistent
historical checkout prefix. It combines that recorded prefix with current script bytes
and checks the original digest. It does not access the historical directory, rewrite the
sidecar, backdate a new execution, or replace an accepted reproduction record.

Missing or conflicting location evidence, missing script bytes, absent digests, and
unsupported schemes are reported as an unverifiable code binding. Such records do not
supply a current VERIFIED stamp. A digest mismatch with a verifiable binding is reported
separately as stale. Existing historical outcomes remain preserved in their sidecars.

This binding covers recognized command-line scripts and scripts named directly in one
`just` recipe. It also covers a script the command reads from a pinned commit with
`git show <full hash>:<path>`, as `act:r2_design_coverage_delivered` does (#2226). That
script is bound by its bytes at the commit, read from the repository's object store, under
the record name `git:<hash>:<path>`, so editing the working-tree copy does not change the
digest. The hash must be a full commit hash and the path must be relative to the top of the
repository with no `.`, `..` or empty segments. An abbreviated hash, a branch or tag name,
or a `./` path could resolve differently later, so the command is then unresolvable. A
checkout that lacks the commit, such as a shallow clone, reads the binding as
unverifiable. Other commands' digests are unchanged, so the scheme name stays `v2`.
It does not cover arbitrary shell behavior, imported modules, or configuration
files. The existing [imported-module binding gap](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/gaps/replay_binding_blind_to_imported_modules.yaml)
retains that separate limitation. Verify metadata changes with synthetic fixtures; this
binding change does not require rerunning scientific producers or updating frozen pins.

A replay runs in place: each step's write targets are the artifacts of record. To see which
receipts are verified or stale without running anything, use `just replay-status`.

Before a step copies anything it checks that the checkout's volume and the backups' have room
for two copies of its write targets and a margin. A step that is refused did not run and is
not recorded as a result; the run stops there with exit 4, and the recipe does not rebuild
(steps before it are in the receipts, so build by hand once there is room). The restore
copies the backup beside the target, compares the copy with the backup file by file and byte
by byte, and swaps it in by rename, so a copy that fails or comes back short or different
deletes nothing.

From the moment a step's backup is complete until its targets are restored, the checkout
holds a file for it under `data/provenance/replay_not_restored/`, naming the backup. A
failure, an interrupt or a kill leaves that file. While any such file exists no replay
starts, the manifest builder refuses to write (exit 3), `just verify-provenance-replay` does
not rebuild, and `just replay-status` reports it: a rerun would delete the backup, and a
rebuild would record the changed files (#2253). The record names the process that wrote it; while that process is
alive the report says a replay is running, and the thing to do is wait. Otherwise restore the
targets from the named backup by hand, then remove the file. The backups live in the system's temporary directory, in a folder per checkout; the
system may clear that directory, so copy the backup somewhere durable first.

After each step, `scripts/run_provenance_replay.py` restores the step's declared write
targets, and only those: a write anywhere else is not undone. The round-1 analysis appends a
block for its input directory to the central checksum log on every run (#2225). For every
step, the runner names a scratch log in the step's backup directory through
`MGA_CHECKSUM_MANIFEST`, and `append_to_central_manifest` writes there when its caller gives
no explicit path. So a replay never writes the shared `data/checksums.txt`, unless its
command names that file explicitly. The runner does not restore the shared log, because that
would erase blocks other processes append during a step (#2231). The default destination
also follows where the package is installed, not the checkout being replayed (#2233).
`analyze_plate_replicates.py` still prints "Appended to data/checksums.txt" in that case;
the script is left unchanged because its bytes are part of the round-1 receipts' code binding.

The portability and fail-closed corrections are tracked in
[#1266](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1266),
[#1385](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1385), and
[#1386](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1386). A recognized `cd`
changes the script's lookup directory; a same-named file at the repository root cannot
stand in for a missing file in that directory.

Legacy verification also requires its historical candidate set to cover every current
resolved command script ([#1387](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1387)).
Recipe lookup is restricted to simple direct-script bodies. Directory changes and shell
control flow inside a recipe yield an unverifiable binding instead of guessing which
same-named script ran. This is distinct from the supported explicit `cd` command chain.
Native quiet and ignore-error recipe-line modifiers are removed before portable command
classification ([#1388](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1388));
legacy token discovery retains its original behavior.
The explicit command parser recognizes `cd` only at the start of a command or immediately
after `&&`. A `cd` token in an argument position is not interpreted as a directory change
and leaves the binding unverifiable ([#1390](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1390)).

## Declared key exclusions and bound source files

Two optional `ReplaySpec` fields were added within schema version 1.9.0 on 2026-12-13
([#2198](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2198)). A manifest that
carries them needs the schema at or after that change.

`key_exclusions` names one expected YAML or JSON output, a list of dotted keys and the
`recorded_sha256` of the frozen file. The replay leaves those keys out when it compares
that output with the pinned file. The rule is narrow (tightened after two reviews of
PR #2199, issues #2201 to #2213 and #2215 to #2224):

- the comparison is with the file whose hash the exclusion pins, read by the builder from
  a tracked pin. The manifest's own `sha256` for the output is computed from the file on
  disk, so without the pin a re-rendered file could become its own baseline. The
  pre-replay copy of the file on disk must have the pinned hash before anything else is
  compared, even when the regenerated file matches the pin;
- identical bytes then pass on their own, and no key is reported as left out;
- both files must parse without duplicate keys, YAML anchors, aliases or merge keys,
  explicit YAML tags, non-string mapping keys, or JSON's non-standard `NaN` and
  `Infinity`. A refusal names the construct's class, never content;
- every declared key must exist in both files, with the same value type;
- everything else must be equal exactly, with the same structure, types, values and
  `repr` (so timestamp offsets and `-0.0` count), and no numeric tolerance. Key order and
  YAML layout are not compared. Scalars are compared as PyYAML reads them, with YAML 1.1
  typing, so `no` and `false` count as the same value (#2220);
- the activity's other outputs keep its `comparison_method`;
- the receipt in `data/provenance/replay_results.json` records the declaration the
  replay ran under (`key_exclusions`: entity, keys and pin, without the reason), and each
  output lists the keys left out (`excluded_keys`) and the pin (`recorded_sha256`). A
  mismatch names paths from the recorded file and declared key names only, never values;
  keys found only in the regenerated file are counted, not named;
- the runner and the manifest verifier share one validator. The runner refuses the step
  before running the command, in a dry run too, when an exclusion names an output that is
  not expected, has no path in the activity's own manifest, or is not YAML or JSON; names
  an output a second time; declares no keys, or a key that is not a dotted path of
  non-empty parts; or pins no valid hash. A refused step still records its declaration
  and bound-source digest, so the manifest reads it as FAILED with the refusal;
- the manifest builder keeps a receipt only while the activity declares exactly the
  exclusions the receipt ran under. Adding, removing, narrowing or widening one, or
  changing its pin, makes the receipt STALE. A receipt written before receipts recorded
  declarations counts as having run under none.

It exists for a recorded output kept as the frozen record after a descriptive text it was
rendered from changed. Round 2's Nd and same-well modality sidecars are the two cases:
#2089 rewrote their `wavelength_evidence.basis` and `attributed_by` in the modality
registry, and their July files are pinned by
`provenance/replay_inputs/matched_culture_pareto.json` and the deposit views. The list of
keys is declared in the builder rather than taken from that file's `redacted_keys`, which
for the Nd sidecar names `attributed_by` only.

`bound_source_files` lists tracked files, other than the command's scripts, whose bytes the
result depends on. The replay records their digest (`bound_sources_sha256`, scheme
`repo-relative-sources-v1`) just before the command runs, and refuses to run when a
declared file cannot be read. The manifest builder recomputes the digest: a changed file
or a changed list makes the receipt STALE, removing the declaration included, and an
outcome recorded without the digest is an unverifiable binding. The check also runs on
a receipt that carries a digest without its list (#2224). A file changed during
the replay and restored before the build is not detected
([#2212](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2212)). This is separate from the script binding above, whose scheme and
digests are unchanged, so activities that declare no bound files behave as before. The
five round-2 adapters bind the modality registry
(`src/microgrowagents/schema/measurement_modalities.yaml`) they render their sidecars
from. Binding the whole file is coarser than binding the records an activity renders: an
edit to any record marks all five receipts STALE. It needs no hand-kept map from activity
to modality. Other readers of the registry, and imported modules, are still outside any
binding ([imported-module binding gap](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/gaps/replay_binding_blind_to_imported_modules.yaml)).
