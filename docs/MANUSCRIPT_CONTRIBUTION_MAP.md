# MGA Manuscript Contribution Map (authoritative)

**Created:** 2026-07-07 · **Status:** authoritative source of truth for manuscript
inclusion · **Owner:** (authors)

This map supersedes the looser "VALIDATED/PARTIAL/UNVALIDATED" evidence sweep in
`MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` §2 as the basis for what appears in the
manuscript and Figure 1. It is **trace-based**: every inclusion is backed by a
concrete contribution to real manuscript work, not by a passing test.

**Regenerate the current table** with the `manuscript-contribution-review` skill
(`src/microgrowagents/skills/development/manuscript_contribution_review.py`), which
enumerates every current agent/skill, gathers trace evidence, and writes a
timestamped TSV + Markdown report to `outputs/manuscript_review/`. This narrative
map holds the reasoning; the skill keeps the table current. Rows the skill marks
**REVIEW** must be verified by hand (against design `GENERATION_SUMMARY.md` files,
capability docs, and traces) — a missing output file is never a silent exclude.

## Why earlier passes mis-counted (read this first)

Two systematic errors, both now corrected here:

1. **File-artifact bias.** Searching only for standalone files in `outputs/`
   under-counts **knowledge-graph / DuckDB-backed infrastructure** and
   **engine-role** components. GenomeFunction, Transporter, and Co-occurrence
   operate on the 2.45 GB `data/processed/microgrow.duckdb` and contribute by
   *feeding other skills* (e.g. Co-occurrence → `validate-formulation-comprehensive`;
   Transporter → `metabolic_source_agent`), not by writing their own reports. They
   are **core components** and must be credited and highlighted.
2. **Design-pipeline-scoped traces.** The `skills_usage_*` / `decision_log_*` logs
   live under `data/designs/MP_plus/` and cover only the media-design step. Agents
   that act on genomes, transport, or the KG don't appear there — absence from those
   traces is **not** absence of contribution.

## Evidence types (a component needs at least one)

- **A — Output artifact:** produced a documented result file/report used for the manuscript.
- **B — Engine of artifact:** feeds a component that produced an (A), verified by import/trace.
- **KG — Knowledge-graph/DB core:** core capability operating on `microgrow.duckdb` that the system relies on.
- **T✓ — Trace success:** an MGA `skills_usage`/`decision_log` records it ran with `Success=True` and output used.
- **N — Documented negative result:** the capability **ran successfully** and the
  *finding* was that the approach/result was not useful, and that finding is reported
  (e.g. GEM/FBA reconstruction). **A runtime failure (errored / rate-limited /
  placeholder / could-not-run) is NOT a negative result** — it is held back for
  post-release, never counted.
- **S — Structural/operational:** dev/utility/process capability kept as operational context.

## Trace sources mined

`data/designs/MP_plus/*/skills_usage_v1{1,3}.tsv`, `.../decision_log_v1{0,1,2,3}*.json`,
`.../analogy_discovery_details.tsv`, `.../literature_search_log.json`,
`outputs/recommendations/v14_generation_provenance.json`,
`notes/*` result reports, and `data/processed/models/**` (GEM/FBA).

---

## Agents — contribution & verdict

> **Generated companion (#726):** `docs/architecture/agent_inventory.md` derives, from the code,
> what each class under `agents/` is — `BaseAgent` subclass or not, taxonomy category, release
> status, whether it calls a model (none does), role class, and every place the campaign record
> names it. Compare this hand-maintained table against it row by row; `just check-agent-inventory`
> fails when the generated file is stale. `CofactorMediaAgent` is released and in the taxonomy but
> has no row below (inventory finding).

| Agent | Evidence | Verdict |
|---|---|---|
| MaxProOptBlockAgent | A: MaxPro design tarballs from v7_maxprooptblock (2026-01-22) to v16 + provenance (the LHS v5–v7 packages of 2026-01-21 came from standalone LHS scripts); engine of both executed designs — round 1's v10 design and the 2026-01-29 matrix that round 2 ran ([errata](DESIGN_LINEAGE_ERRATA.md)) — through its unblocked selection path; the blocked optimiser never ran for either (E9). v16 is not in the manuscript (#1282). | **INCLUDE** |
| AnalogyReasoningAgent | T✓: v13 native direct-index queries and four successful child `run("similar")` calls; see the [paired tool outcomes and score-attribution erratum](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/58482ff59ff73d481793275f37061da50a53cf88/provenance/historical_recovery/2026-10-06/README.md#v13-outcomes-and-attribution-correction) (#1198). | **INCLUDE** |
| SQLAgent | KG + T✓: v13 native lookup returns 24 selected `kg_nodes` rows; see the [paired tool outcomes](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/58482ff59ff73d481793275f37061da50a53cf88/provenance/historical_recovery/2026-10-06/v13_tool_attribution.json). | **INCLUDE (core)** |
| SheetQueryAgent | KG: loads real `data/sheets_cmm/` sheets into the pipeline | **INCLUDE (core)** |
| IngredientCooccurrenceAgent | KG + B: TF-IDF over MediaDive formulations in DuckDB; feeds `validate-formulation-comprehensive` + `analyze-cooccurrence` | **INCLUDE (core)** |
| GenomeFunctionAgent | KG + B: genome annotation / EC analysis over the KG; feeds lanthanide-genes work | **INCLUDE (core)** |
| TransporterAgent | KG + B: transport prediction; feeds `metabolic_source_agent`; skills `predict-transport-requirements`/`annotate-transporters`/`analyze-transporters` | **INCLUDE (core)** |
| LanthanideGenesAgent | A: `notes/LANTHANIDE_CORE_GENES_COMPLETE.md` (real AM1 xoxF/xoxG) | **INCLUDE** |
| ChemistryAgent | B + T✓: `calculate-chemistry` ran in the agentic pipeline | **INCLUDE** |
| MetabolicSourceAgent | B + T✓: `analyze-electron-balance` ran in the agentic pipeline (electron/redox). *Nutrient-tracing (GapMind) part remains future work* | **INCLUDE** |
| GEMsemblerAgent | N: GEM reconstruction + FBA attempted, not useful, not carried forward — `notes/MODEL_RECONSTRUCTION_FINAL_REPORT.md`, `fba_validation_report.json` | **INCLUDE (negative result)** |
| MediaFormulationAgent | B + T✓: `validate-media` / `validate-formulation-comprehensive` ran in the agentic pipeline | **INCLUDE** |
| MediaMatchAgent | B + T✓: `recommend-media-quick` ran in the agentic pipeline | **INCLUDE** |
| AlternateIngredientAgent | B + T✓: `find-alternates` ran in the agentic pipeline | **INCLUDE** |
| MediaRoleAgent | A: `notes/media_role_classification_report.md`; T✓ (`classify-role`) | **INCLUDE** |
| GenMediaConcAgent | A: `notes/MEDIADIVE_CONCENTRATION_ANALYSIS.md` | **INCLUDE** |
| DesignRecommendationAgent | A: `outputs/round3_recommendations/round3_decision_memo.md`. **Flagged for owner review, 2026-10-08:** this memo is a v16 round-3 artifact that does not name the agent, and v16 is not in the manuscript (#1282). The agent's recorded round-1 use is the v11 range recommendations (`data/provenance/historical_recovery/r1_interpretation_20260213/v11_recommendation_observation.txt`, local), whose defects are #1285. Verdict unchanged until the owner decides. | **INCLUDE** *(memo frozen as delivered; its “Cell-pellet ICP-MS is the only assay that settles "biology vs chemistry"” (L57) is corrected by [docs/INSTRUMENT_ASSAY_MAP.md §Terminology](INSTRUMENT_ASSAY_MAP.md#terminology): only a paired fractionated mass balance attributes the loss — #373)* |
| SensitivityAnalysisAgent | B: appears in `outputs/recommendations/v14_generation_provenance.json` (response-surface / sensitivity) | **INCLUDE** |
| EvidenceExtractionOrchestrator | A: `notes/FULL_EXTRACTION_RESULTS.md` | **INCLUDE** |
| PDFEvidenceExtractor | B: engine behind FULL_EXTRACTION_RESULTS + `csv_all_dois_report.md` | **INCLUDE** |
| CSVAllDOIsEnrichmentAgent | A: `notes/csv_all_dois_report.md` | **INCLUDE** |
| IngredientEffectsEnrichmentAgent | A: `notes/ENRICHMENT_SUMMARY.md` | **INCLUDE** |
| ResearchAuditor | S: cross-cutting audit/meta (operational) | **INCLUDE (operational)** |
| EnsembleOptimizationAgent | A: `docs/ENSEMBLE_OPTIMIZATION.md` — GP+Polynomial+RF ensemble, R²-weighted; **Random Forest (trees) most predictive (R² 0.75–0.90 vs GP 0.70–0.85, Poly 0.50–0.70)**; feeds the optimization/recommendation pipeline. *(2026-10-14, owner, #1317: ART's DBTL3 ensemble (15 base models stacked by an L1 ensemble, per ART's metric tables), from the external run `act:r2_art_run` (`agent:art`, `agent:analyst`), is not evidence for this agent, and neither are the permutation importances that the ART bundle's `analyze_dbtl3.py` later computed on it. The owner kept the INCLUDE verdict; this row has no campaign trace.)* | **INCLUDE** |
| MediaPhCalculator | A: pH-impact result **"All pH impacts minimal"** (`data/designs/MP_plus/MP_plus_v6/GENERATION_SUMMARY.md`); pH-compatibility validation 15/15 @ pH 6.8–7.0 (`MP_plus_v5`), used as a design criterion (v5/v6/v8) | **INCLUDE (small-but-used effect)** |
| LiteratureAgent | T✗ (v13: HTTP 429, PubMed 0 results, fell back to expert knowledge) — a **runtime failure, NOT a negative result** | **HELD BACK** |
| GapMindAgent | T✗ (v13: placeholder DB, 0 pathways, "results not usable") | **HELD BACK** (unimplemented ≠ scientific negative result) |
| GrowthCodonAgent | none: gRodon2 absent; mock 0.0 | **HELD BACK** |
| KGReasoningAgent | none: reasoner unimplemented; no functional contribution | **HELD BACK** |
| ReconcileAgent | none: placeholder inputs; no artifact | **HELD BACK** |

## Skills — follow their engine agent

INCLUDE skills map to the INCLUDE agents above, e.g.: `design-maxpro-optblock`,
`classify-role`, `predict-concentration`, `analyze-lanthanide-genes`,
`analyze-genome`, `analyze-transporters`/`annotate-transporters`/`predict-transport-requirements`,
`analyze-ingredient-cooccurrence`, `calculate-chemistry`, `analyze-electron-balance`,
`recommend-media`/`-quick`/`-comprehensive`, `find-alternates`, `validate-media`,
`validate-formulation-comprehensive`, `recommend-next-design`, `interpret-experimental-results`,
`search-mediadive`, `query-database`, `query-knowledge-graph`, `sheet-query`,
`reconstruct-model`/`predict-growth`/`fba-gene-knockout-lanthanophore` (GEM negative result),
`analyze-cofactors`, `analyze-sensitivity`, `analyze-electron-balance`, `optimize-medium`.

Structural/operational skills kept per author decision: `code-review`,
`test-driven-development`, `verification-before-completion`, `export-results`,
`validate-ingredient`, plus the meta/dev skills (`create-skill`, `document-skill`,
`test-skill`, `validate-skill`, `validate-linkml`, `review-schema`,
`systematic-debugging`, `initialize-database`).

Held back (GapMind/CUB/reconcile-dependent): as in
`MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` §8.1.

## Core components to highlight in manuscript & Figure 1

These are foundational and were nearly under-credited — they must be visible:

- **Knowledge Graph / DuckDB** (2.45 GB `microgrow.duckdb`) — the substrate the whole
  system queries. **SQLAgent** and **SheetQueryAgent** are its access layer.
- **Ingredient Co-occurrence (TF-IDF)** — statistical association engine over real
  MediaDive formulations; underpins recommendation/validation.
- **Genome Function** — genome annotation / EC analysis; underpins the
  lanthanide-dependent growth story.
- **Transporter analysis** — uptake feasibility; gates whether nutrients are usable.

Figure 1's Specialized layer already carries Transport Systems and Chemistry;
**Genome Function** and a **Knowledge-Graph / Co-occurrence** box should be explicitly
represented (conceptual `fig1_concept` has "Knowledge Graph Search", "Pattern Mining",
"Genome Function", "Transport Systems" — keep all four).

### DBTL Provenance Manifest — **INCLUDE** (evidence: A + S)

**Author decision 2026-07-25:** promoted to a manuscript capability, not merely
shipped infrastructure. This is a deliberate exception to the audit's §6 rule that
post-v1.0.0 work is excluded — see `MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` §6.1.

- **Evidence A** — produces `data/provenance/{round1,round2}_manifest.yaml` and
  `campaign_index.yaml`: complete PROV-O-aligned lineage for DBTL rounds 1 and 2
  covering recommendations, design, and results interpretation. Round 1: 13
  activities, 36 checksummed artifacts. Round 2: 17 activities, 32 checksummed
  artifacts. Both validate under `linkml-validate`.
  *(2026-10-12: the owner decided how the ART-guided round 3 would be reported, subject to
  its inclusion gate; the gate's outcome is in the Round-3 records (#1672), and on 2026-11-16
  the owner took the round out of this release. Its lineage is implemented in `round3.py`
  (`microgrow:dbtl3_provenance_manifest`), covering 10 activities and 44 entities; it is
  not yet built into the released manifests or the campaign index (deferred under the
  freeze). `provenance/rounds/round3_gaps.yaml` lists six existing gaps: the external ART
  artifacts (`gap:r2_art_artifacts_external`), environment capture, operator attribution
  (closed on 2026-11-29, #1832), instrument detail, the OD600 placeholder name and metric heterogeneity across layers.
  The well map records each well's designed concentrations (in the 280 design wells,
  equal to ART's recommendations); the operator's README names the Hamilton Vantage build, and no
  worklist or plating log was delivered; #1314, #1427.)*
- **Evidence S** — the reproducibility model is the operational contract the rest
  of the release is audited against.

**What it contributes that is novel** (the manuscript claim, if made):
per-activity **determinism classification** that makes "reproducible up to but
excluding nondeterministic steps" *computable* rather than asserted. Activities are
typed REPLAYABLE (`DETERMINISTIC` / `SEEDED_STOCHASTIC` / `TOLERANCE_REPRODUCIBLE`)
or BOUNDARY (LLM generation / human judgement / wet-lab execution / unseeded
stochastic). Boundary steps cannot be replayed, so they must **freeze their outputs**
under SHA256 — which lets the deterministic closure reach *past* a nondeterministic
step instead of terminating at it. This is the mechanism that lets an
agentic-AI-in-the-loop campaign make a bounded, checkable reproducibility claim.

**Components** (none are agents or skills, so the 24/43 counts are unaffected):

| File | Role |
|---|---|
| `src/microgrowagents/schema/provenance_manifest.yaml` | LinkML schema (PROV-O aligned) |
| `src/microgrowagents/provenance/manifest.py` | Closure / replay-plan / integrity model |
| `scripts/build_provenance_manifest.py` | Manifest generation |
| `scripts/verify_provenance_manifest.py` | Verification + reproducibility report |
| `tests/test_provenance_manifest.py` | 102 tests |
| `docs/PROVENANCE_MANIFEST.md` | Reference |

**Honest limits to state if this is claimed in the paper:**

1. **Replay status is computed, not stated here.** *(Corrected 2026-10-08: this item said
   no replay had been executed and compared, which was already false on 2026-07-28.)* Each
   `ReplaySpec` records its own `verification_status`, and each round manifest's
   `reproducibility` block records the counts (`replay_verified_count`,
   `replay_not_attempted_count`, `replay_failed_count`;
   [why they are not restated](PROVENANCE_MANIFEST.md#4-gaps-are-declared-never-filled-with-plausible-values)). `just verify-provenance-replay`
   re-runs the replays. The deterministic closure is demonstrated only for specifications
   whose replay is VERIFIED.
2. **The ART DBTL3 environment is unreconstructable** — the run stays
   NONDETERMINISTIC_COMPUTATIONAL: predictions can be regenerated from the saved
   model and the CV R² checked independently, but the original fit cannot be
   reproduced. (No BLOCKING gap is open — as of 2026-07-25; STATUS.md §DBTL
   Campaign Status states the same.)
   ⚠️ **CORRECTED 2026-08-07 (#391).** This item previously said "**One** BLOCKING gap
   is open: the ART DBTL3 bundle is external and unpinned", and the 2026-08-05
   correction below repeated "Only the ART round-3 bundle remains". Both are
   contradicted by the gap store: `provenance/gaps/r2_art_artifacts_external.yaml` is
   **CLOSED** at severity **MINOR** (resolved 2026-07-25 — the whole bundle was copied
   into `outputs/round3_recommendations/art_dbtl3/` and checksummed). The honest limit
   is the environment nondeterminism above, not an open BLOCKING gap.
   ⚠️ **CORRECTED 2026-08-05.** That second gap is no longer open and was never BLOCKING: `gap:r2_missing_recommendation_outputs` is **CLOSED** at severity **MINOR**, and the directory is present (5 files) — it was recovered from git history on 2026-07-25 and is recorded in the artifact-loss ledger as RECOVERED. ~~Only the ART round-3 bundle remains.~~ *(struck 2026-08-07 — see the correction above)*
   *(2026-10-09: ART is in the paper (owner), so this limit concerns a reported method. The
   records disagree on the run's seeding: its run script set seed=10, while the round-2
   manifest says the MCMC sampling was not seeded. No refit has been tried. Settle that
   before the limit is disclosed; #1314.)* *(Largely settled below, 2026-10-09.)*
   *(Updated 2026-10-09: The saved engine (`art.cpkl`, saved again during the resumed run; read without unpickling) records seed=10. ART's own sklearn L0 learners carry random_state=10; the TPOT pipeline estimators carry random_state=None and rely on the global RNG. The engine's PCG64 generator has the increment that ART commit `e579885`'s seeding derives from seed=10, and the model code recorded in the pickle passes that generator to PyMC; the pickle does not record the `random_seed` of the sampling call, and the run's own ART commit was not recorded. Cross-validation ran 80 TPOT searches, up to ten at a time; the final model's eight ran one after another. So the manifest's "MCMC sampling was not seeded" is not supported, and reproducibility from a clean start is untested (#1323, #1324).)*
   *(Corrected 2026-10-09: "copied into" above means the maintainer's checkout. `outputs/` is gitignored, so the bundle is not in git. Its pinned files are the `ent:r2_art_*` entries in `frozen_baseline.json`; all but the index install through `just download-project`, which needs CultureBot shared-drive access, and the index is withheld (a redacted view exists). The training table is unpinned (#1314).)*
3. **Manifests are local-only** (gitignored under `data/`), regenerated by
   `just build-provenance-manifest`. The generator is the artifact of record.
4. **Per-run environments were not captured** — the manifests describe the project's
   declared runtime, not each historical execution (`gap:missing_environment_capture`).

**Open figure decision:** if claimed, Figure 1 likely needs a provenance/reproducibility
element. No caption counts change (24 agents / 43 skills are unaffected).

## Resolved: failures are held back (not negative results)
Runtime failures do **not** qualify as negative results and are held back for
post-release:
- **LiteratureAgent** — HTTP 429 / 0 results / fell back to expert knowledge → HELD BACK.
- **GapMind** — placeholder DB, 0 pathways → HELD BACK (already).
Only a capability that **ran and produced a documented "not useful" finding** counts
as a negative result (GEM/FBA).
