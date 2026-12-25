# MGA Manuscript-Release Functionality Audit

**Created:** 2026-07-06 · **Updated:** 2026-07-07 · **Status:** living document · **Owner:** (authors)

> **Finalized removal set (2026-07-07, updated 2026-07-19): see §8.** Authors decided:
> release must be **fully functional**; keep functional PARTIAL skills/agents; keep the
> structural/operational/process skills. Net held-back set = **15 skills**
> (`experimental=True`) and **5 agents** (`GapMindAgent`, `GrowthCodonAgent`,
> `KGReasoningAgent`, `ReconcileAgent`, `LiteratureAgent`), giving a release count of
> **43 skills / 24 agents**. §2 below is the underlying evidence sweep; §8 is the
> authoritative tracker of what is actually held back;
> `docs/MANUSCRIPT_CONTRIBUTION_MAP.md` is the trace-based contribution basis.

## Purpose

Define exactly which MGA capabilities may appear in the **v1.0.0 manuscript** and
which must be held back. This exists so the paper's claims, Figure 1 counts, and
the shipped package all describe the *same, validated* system.

### Inclusion criterion (the bar)

> **A skill or agent may be presented in the manuscript only if it was actually
> exercised and returned documented, real results.** Anything else — stubs,
> silently-failing code, capabilities whose integration path was never run — is
> **removed from the manuscript release** and instead **discussed as future
> work** in the Discussion. Such code stays in the repository and is re-enabled
> **immediately after** the manuscript release.

"Documented results" means concrete evidence the capability ran and produced
output that lives in the repo: files under `outputs/`, result write-ups in
`notes/` or `docs/`, session records in `.claude/provenance/sessions/`, or tests
that pass against **real** data (not mocks/placeholders).

Corollary — **freeze date.** Functionality added *after* the v1.0.0 release
(≈2026-06-26, per `notes/PROJECT_UPDATE_2026-07.md`) is **new work** and does not
belong in the manuscript even if it works. See §6.

---

## 1. TL;DR — decisions

| Capability | Documented results? | Manuscript decision |
|---|---|---|
| **`compare-auxotrophy-methods`** (multi-method auxotrophy) | **No** — never ran; every branch silently returned `'unknown'` | **REMOVED** (done this session — marked `experimental`, now fails honestly). Discuss as future work. |
| **GapMind** (`GapMindAgent`, `analyze-gaps`, `compare-gap-fba`) | **No** — zero output files, reference DBs not installed, all tests mocked | **REMOVE from manuscript + Figure 1 counts.** Discuss as future work (see §3). |
| **Metabolic modeling / FBA** (`GEMsemblerAgent`, `reconstruct-model`) | **Yes** — real SBML models in `data/processed/models/**` | **Keep** — the figure's "Metabolic Modeling" box is justified by reconstructed models. (Verify which FBA *growth-prediction* claims are documented.) |
| Everything else | see §2 classification table | see §2 |

**Figure 1 is safe to keep as drawn.** Its boxes are *conceptual and generic*
("Metabolic Modeling", "Genome Function", …); it names no concrete agent/skill,
so no box needs redrawing. The **only** figure exposure is the **legend count**
("29 agents · 58 skills · 7 categories") and the backing docs/taxonomy that feed
it — see §4.

> ### ⚠️ Headline finding
> The evidence sweep (§2) classifies **19 of 58 skills and 4 of 29 agents as
> UNVALIDATED** (no documented results — stubs/placeholders/dead paths), with a
> further 13 skills / 8 agents PARTIAL (author decision). So the honest,
> **validated** manuscript count is **~26–39 skills and ~21–25 agents, not
> "58 skills / 29 agents."** The caption and prose should report the validated
> number and the removed capabilities should move to the Discussion as future
> work. A whole functional area still stands on validated capabilities — no
> Figure 1 *box* is emptied (verified in §3–4).

---

## 2. Per-capability classification

Method: for each of the 29 agents and 58 registry skills, searched `outputs/`,
`notes/`, `docs/`, `.claude/provenance/sessions/`, and test status for evidence of
a **real (non-mocked) run producing documented output**. "Implementation-complete"
notes do **not** count.

- **VALIDATED** — documented real results exist.
- **PARTIAL** — code (or the delegated agent) runs, but no result artifact is
  attributable to the capability itself, or it is gated by a broken dependency.
  **Author decision** whether these clear the manuscript bar (see §6).
- **UNVALIDATED** — stub, dead path, placeholder output, or zero evidence it ran.
  **Remove from the manuscript release.**

### Headline

| Layer | VALIDATED | PARTIAL (author call) | UNVALIDATED (remove) | Total |
|---|---|---|---|---|
| **Agents** | 17 | 8 | **4** | 29 |
| **Skills** | 26 | 13 | **19** | 58 |

**Manuscript skill count lands between 26 (validated only) and 39 (validated +
partial) — not 58.** Agents land between ~21 and 25, not 29. This is the single
biggest manuscript-integrity finding: the "29 agents · 58 skills" caption
substantially overstates the *validated* system.

### Agents (29)

| Agent | Status | Evidence |
|---|---|---|
| maxpro_optblock_agent | VALIDATED | real design tarballs + provenance sessions v5/v6/v8/v10; `notes/MAXPRO_IMPLEMENTATION_COMPLETE.md`; 62 tests |
| evidence_extraction_orchestrator | VALIDATED | `notes/FULL_EXTRACTION_RESULTS.md` (20 ingredients, 89.3% coverage) |
| pdf_evidence_extractor | VALIDATED | engine behind `FULL_EXTRACTION_RESULTS.md`, `csv_all_dois_report.md` (92/158 PDFs) |
| csv_all_dois_enrichment_agent | VALIDATED | `notes/csv_all_dois_report.md` (158 DOIs, 92 downloads); 12 tests |
| ingredient_effects_enrichment_agent | VALIDATED | `notes/ENRICHMENT_SUMMARY.md` (20/20 enriched) |
| ingredient_cooccurrence_agent | VALIDATED | ran on 3,327 real MediaDive formulations; 21 tests |
| genome_function_agent | VALIDATED | 57 genomes/667K features, real EC 1.1.* enzymes; 17 integration tests (2 methods stubbed) |
| lanthanide_genes_agent | VALIDATED | real AM1 xoxF/xoxG genes; real-DB test |
| gen_media_conc_agent | VALIDATED | 59 real-data tests (0 mocks); `MEDIADIVE_CONCENTRATION_ANALYSIS.md` |
| sql_agent | VALIDATED | 12 tests on real `microgrow.duckdb`; core DB engine |
| sheet_query_agent | VALIDATED | 27 tests loading real sheets; real `data/sheets_cmm/` |
| sensitivity_analysis_agent | VALIDATED | `notes/SENSITIVITY_ANALYSIS_GUIDE.md`; 23 tests |
| transporter_agent | VALIDATED | real-DB tests; consumed by metabolic_source |
| chemistry_agent | VALIDATED | real deterministic tests, 0 mocks |
| media_role_agent | VALIDATED | real agent tests; `notes/media_role_classification_report.md` |
| mediamatch_agent | VALIDATED | real-DB skill tests delegate to it |
| media_formulation_agent | VALIDATED* | 32 real-data tests (0 mocks); *only documented e2e run errored pre-fix, no post-fix artifact (see §6) |
| analogy_reasoning_agent | PARTIAL | ran on real KG embeddings (timing only); no discovered-analogy result |
| cofactor_media_agent | PARTIAL | own tests mocked; `cofactor_enhancement_*.md` produced by scripts, not the agent |
| ensemble_optimization_agent | PARTIAL | real sklearn impl, but no test and no output file |
| gemsembler_agent | PARTIAL | real CarveMe model + FBA table exist (built by bypass script); `detect_auxotrophies`/Phase 4–5 are stubs |
| literature_agent | PARTIAL | real PubMed impl; tests heavily mocked; no documented real search |
| media_ph_calculator | PARTIAL | real Henderson–Hasselbalch; mocked in its only test |
| metabolic_source_agent | PARTIAL | 39 unit tests; source methods mocked; C/N branches call placeholder GapMind |
| reconcile_agent | PARTIAL | default `use_real_predictions=False`; "real" tests use Mock sub-agents; depends on placeholder GapMind + stub GEMsembler |
| **gapmind_agent** | **UNVALIDATED** | only outputs are empty placeholder caches (`pathways:[]`, `complete:0`); never integration-tested (§3) |
| **growthcodon_agent** | **UNVALIDATED** | `_run_grodon2` placeholder returns mock 0.0; gRodon2 absent |
| **kg_reasoning_agent** | **UNVALIDATED** | all 40 tests skipped (no GRAPE); reasoner "not yet implemented"; no output |
| **gemsembler auxotrophy/Phase 4–5 methods** | **UNVALIDATED** | explicit "not yet implemented" stubs (`gemsembler_agent.py` L558/600/638/683) |

### Skills (58)

**VALIDATED (26):** analyze-cofactors, analyze-electron-balance, analyze-genome,
analyze-ingredient-cooccurrence, analyze-lanthanide-genes, analyze-sensitivity,
analyze-transporters, annotate-transporters, calculate-chemistry, classify-role,
fba-gene-knockout-lanthanophore, predict-concentration,
predict-transport-requirements, interpret-experimental-results,
design-maxpro-optblock, recommend-media, search-mediadive, sheet-query,
query-knowledge-graph, create-skill, document-skill, test-skill, validate-skill,
validate-linkml, review-schema, systematic-debugging. _(each backed by a produced
artifact and/or a passing real-data test — see the evidence sweep for per-item
citations.)_

**PARTIAL — author decision (13):** predict-growth, reconstruct-model,
reconcile-growth-predictions, find-alternates, recommend-media-quick,
validate-media, search-literature, query-database, recommend-media-comprehensive,
ingredient-report, optimize-medium, validate-formulation-comprehensive,
initialize-database. _(Mostly thin wrappers over validated agents with no
skill-level test/artifact, or real artifacts produced by a bypass script rather
than a demonstrated skill invocation.)_

**UNVALIDATED — remove from manuscript (19):**
- *GapMind-dependent (7):* analyze-gaps, analyze-carbon-sources,
  check-carbon-sources, compare-gap-fba, **compare-auxotrophy-methods** (dead —
  already resolved, §5), analyze-nitrogen-sources, analyze-metabolic-requirements
- *CUB / gRodon2-dependent (4):* predict-growth-cub, predict-growth-hybrid,
  analyze-limitations, growth-prediction-dashboard
- *MetabolicSource mock-only (2):* analyze-phosphate-sources, analyze-sulfur-sources
- *No test + no output (6):* recommend-next-design, validate-ingredient,
  export-results, code-review, test-driven-development,
  verification-before-completion

### PARTIAL cases — how each could be resolved (author decision)

Each PARTIAL can be promoted to VALIDATED (kept in the manuscript) by producing
**one** recorded real run; otherwise treat as future work:
- **predict-growth / reconstruct-model / gemsembler_agent:** real FBA models +
  `fba_validation_report.json` exist but were produced by a direct COBRApy/bypass
  script, not a demonstrated skill invocation → *record one skill-driven FBA run
  in provenance.*
- **thin wrappers** (recommend-media-quick, validate-media, query-database,
  search-literature, find-alternates): validated at the *agent* level but no
  *skill*-wiring test/artifact → *decide whether an agent-level test suffices, or
  add a skill test.*
- **media_formulation_agent:** 32 real tests pass but no successful end-to-end
  *output artifact* post-bugfix → *save one documented formulation output.*
- **analogy_reasoning_agent:** ran on real embeddings but no discovered-analogy
  result → *record one analogy inference.*
- **cofactor_media_agent:** agent tests mocked, but delegated skill
  `analyze-cofactors` has a passing real-DB test → *decide if that validates the
  agent.*
- **reconcile_agent / reconcile-growth-predictions:** cannot be trustworthy until
  GapMind + GEMsembler auxotrophy are real → treat as future work.
- **ensemble_optimization_agent, media_ph_calculator, literature_agent:** real
  impls, mocked/absent tests, no output → *one recorded real run each.*

> Note: `interpret-experimental-results` is VALIDATED on its real
> `INTERPRETATION_REPORT.md` artifacts, but its **own pytest suite currently
> skips** (a glob mismatch on the `_absolute`/`_relative` dir suffix). The result
> artifacts carry it; the test does not — worth fixing so CI actually exercises it.

---

## 3. GapMind — assessment and recommendation

**Recommendation: remove GapMind from the manuscript release and Figure 1; keep
the code; discuss as future work in the Discussion.**

Evidence it has **no documented results**:
- **No output artifacts.** No files under `outputs/` reference GapMind or gap
  analysis; no `outputs/**gapmind**`.
- **Cannot run here.** GapMind's phase-3 reference databases (`tmp/path.<set>/`
  from papers.genomics.lbl.gov) and HMMer/diamond are not installed;
  `external_tools/gapmind/PaperBLAST` holds only the Perl code (`bin/`, `cgi/`).
  Per `NEXT_TASKS.md`, the rewritten `run_gapmind_analysis` pipeline has **never
  been integration-tested end-to-end**.
- **All tests are mocked.** Every GapMind reference in `tests/` patches
  `analyze_amino_acid_pathways` with a canned return
  (`tests/test_agents/test_metabolic_source_agent.py`,
  `tests/test_reconcile_agent*.py` — incl. `test_gapmind_prediction_placeholder`).
  No test exercises the real GapMind pipeline.
- The dead `compare-auxotrophy-methods` skill (now removed) depended on a
  non-existent `GapMindAgent.analyze_gaps`.

**Transitive impact.** GapMind being unvalidated also poisons every capability
that depends solely on it: agents `metabolic_source_agent` (C/N branches) and
`reconcile_agent`, and skills `analyze-gaps`, `analyze-carbon-sources`,
`check-carbon-sources`, `compare-gap-fba`, `compare-auxotrophy-methods`,
`analyze-nitrogen-sources`, `analyze-metabolic-requirements`. All are in the
remove/PARTIAL sets in §2 for this reason.

**Why the figure survives without it:** GapMind is not drawn in Figure 1 (the
figure auditor confirmed it appears nowhere as an SVG label). It is only *counted*
in the legend and *listed* in `docs/AGENTS_SKILLS_TOOLS.md` /
`architecture_taxonomy.json`. Removing it therefore changes **counts and prose**,
not the diagram. The generic "Metabolic Modeling" box remains valid because
`GEMsemblerAgent` produced real reconstructed models.

**Discussion framing (suggested):** "Genome-scale gap analysis (GapMind) is
integrated architecturally and is a priority for the next release, pending
installation of its reference databases; results are not reported here."

---

## 4. Figure / caption / doc impact of any removal

Removing a capability from the manuscript set touches these coupled artifacts
(all data-driven, so most regenerate). This is the checklist to run **once the
final removal set is approved**:

1. **`docs/AGENTS_SKILLS_TOOLS.md`** — remove the agent/skill catalog entries for
   the removed capabilities (the single source of truth the validator parses).
2. **`scripts/validate_architecture_taxonomy.py`** — `EXPECTED_SKILLS` (currently
   58, registry-grounded) drops by the number of removed *registry* skills. Also
   its docstring "57 skills".
3. **`docs/architecture/architecture_taxonomy.json`** — regenerate:
   `uv run python scripts/validate_architecture_taxonomy.py`.
4. **`docs/architecture/architecture_concept.json`** — update
   `totals.skills` (58) in the legend, then regenerate the figure:
   `uv run python scripts/generate_architecture_fig1_concept.py`
   → refreshes `microgrow_agents_architecture_fig1_concept.{svg,png}` legend
   ("29 agents · N skills · 7 categories").
5. **Tests** pinning counts: `tests/test_skill_count.py` (`EXPECTED_SKILLS`),
   `tests/test_architecture_taxonomy.py` (`doc_catalog_unique`, `doc_catalog_listed`,
   `duplicate_skills`, and the registry-derived scientific / infrastructure /
   development-meta breakdown — #721). Update to the new numbers.
6. **Docs quoting the count:** `docs/MGA_AGENTIC_PRINCIPLES.md`,
   `docs/GETTING_STARTED.md`, `REPRODUCIBILITY.md`, `docs/AUDIT_REPORT_BBOP_SKILLS.md`.
7. **Outreach agent cards** (`outreach/DOE_NNSA/*.md`) — these make forward
   capability claims (e.g. "detect auxotrophies", `detect_auxotrophies=True`).
   They are marketing, not the manuscript, but should be reconciled so they don't
   over-claim relative to the paper.

### Pre-existing caption issue to settle at the same time (57 vs 58)
Independently of any removal, the caption number is already inconsistent:
- **58** = canonical registry count (`SkillRegistry.discover_skills()`), printed
  in the figure legend and pinned in tests.
- **57** = *unique doc slugs* (the catalog lists 58 but cross-lists
  `recommend-media-comprehensive` twice → 57 unique).
- The two figure scripts' *docstrings* say "57" while the legend + code constant
  say "58".

`notes/PROJECT_UPDATE_2026-07.md` already flags "standardize the skill count" as
an open author decision. **Recommendation:** the manuscript caption should report
the **validated** count (registry total minus the removed experimental skills),
and the docstrings/legend/tests should all be brought to that one number in the
same pass as §4.1–6.

---

## 5. What was done this session (auxotrophy)

`compare-auxotrophy-methods` is resolved:
- **Root cause confirmed:** all three methods failed silently — `analyze_gaps`
  and `test_auxotrophy` don't exist, and even the pathway call used wrong kwargs;
  a broad `try/except` turned each into `'unknown'`, so the skill returned
  `success=True` with a meaningless `0/3 methods agree` consensus for every
  compound. It never produced a real result.
- **Fix (additive, reversible):**
  - Added an `experimental: bool = False` field to `SkillMetadata`
    (`base_skill.py`) — the standard marker for "excluded from the manuscript
    release" (default `False`, non-breaking).
  - Marked the skill `experimental=True`.
  - `execute()` now returns an **explicit not-validated error** instead of the
    misleading fake-success `'unknown'`, so no manuscript claim can rest on it.
    The consensus/method helpers are retained as scaffolding for the post-release
    implementation.
  - `tests/test_agent_smoke.py` continues to guard the agent-method contract.
- **Not yet changed:** the registry still counts it (58) — see §4. The actual
  registry removal + count/figure recount is deferred to the coordinated pass so
  the caption is updated **once**, to the final approved number.

---

## 6. "New since v1.0.0" — keep out of the manuscript

The release was ~2026-06-26 (`notes/PROJECT_UPDATE_2026-07.md`: "MGA v1.0.0
released"). Work dated **after** that is new and must not be presented as a
manuscript result. Known post-release additions (from `NEXT_TASKS.md` /
`NEXT_TASKS.md` / this session), for exclusion tracking:

- Curated **input-data provenance manifest** + `hash_input_data.py`
  (2026-07-06) — infrastructure/provenance, not a scientific result.
- The **type/lint/test-health remediation** (2026-07-05) — engineering hygiene.
- The rewritten **GapMind pipeline** (2026-07-04) — still unvalidated (see §3).

These are legitimately in the codebase and support reproducibility, but they are
**not** manuscript capability claims.

### 6.1 Exception — DBTL Provenance Manifest (author decision 2026-07-25)

One post-v1.0.0 addition is **promoted to a manuscript capability** rather than
excluded under the rule above: the **DBTL provenance manifest** (2026-07-24/25) —
LinkML schema, reproducibility model, builder, verifier, and the round-1/round-2
manifests.

Rationale for the exception: unlike `hash_input_data.py` (which checksums curated
inputs), this contributes a **method** rather than hygiene — per-activity determinism
classification with output-freezing at nondeterministic boundaries, which makes the
reproducibility claim of an agentic-AI-in-the-loop DBTL campaign computable and
bounded. That is a presentable result, not just infrastructure.

Consequences:

- Registered in `MANUSCRIPT_CONTRIBUTION_MAP.md` (evidence **A + S**) with its
  limits enumerated. *(Corrected 2026-10-08: this said no replay had been executed and
  compared, which was already false on 2026-07-28; each specification records its status,
  and each round manifest's `reproducibility` block records the counts.)*
- **No change to the 24 agents / 43 skills counts** — none of its components is an
  agent or a skill, so §8 and every caption citing those counts stand unmodified.
- Ships in the code release. The manifests themselves are local-only (gitignored
  under `data/`); the **generator** is the tracked artifact of record.
- Open: whether Figure 1 gains a provenance element (author/figure call).

`hash_input_data.py` and the curated input-data manifest remain **excluded** as
capability claims — they are the hygiene layer beneath this one, and this exception
does not extend to them.

---

## 7. Remediation plan (ordered)

1. **[done]** Resolve `compare-auxotrophy-methods` (§5).
2. **Approve the removal set** from §2 (authors decide any borderline cases).
3. **Mark** each removed skill `experimental=True` (one line in its
   `get_metadata`); make any dead `execute()` fail honestly (as in §5).
4. **Filter** experimental skills from the manuscript-release registry (add an
   `include_experimental=False` default to `SkillRegistry.discover_skills`), OR
   keep them discoverable but excluded from the caption count — authors' choice.
5. **Recount + regenerate** the figure/taxonomy/docs/tests in one pass (§4),
   settling 57-vs-58 to the single validated number.
6. **Reconcile outreach cards** so they don't over-claim vs the paper.
7. Run `just test` — the suite must stay green at the new counts.
8. **Post-release:** flip the `experimental` flags back to `False` as each
   capability is implemented + validated, and restore its catalog entry.

---

## 8. Manuscript-Release Removal Tracker (finalized set)

**Author decisions applied (2026-07-07):**

- **Bar for the release:** every skill/agent shipped as a manuscript-release
  capability must be **fully functional**. Anything not functional is held back
  (`experimental=True` for skills; `EXPERIMENTAL` marker + catalog removal for
  agents) and re-added in commits **after** the paper code release.
- **PARTIAL skills/agents are kept** *provided they are functional* (thin wrappers
  over validated agents, real impls with light test coverage). PARTIALs that are
  only functional via a **held-back dependency** are on the **watchlist** below —
  they need a real run or they, too, get held back.
- **Kept despite the earlier "unvalidated" label** — structural / operational /
  process skills that provided key operational context even without a manuscript
  artifact: `recommend-next-design`, `validate-ingredient`, `export-results`,
  `code-review`, `test-driven-development`, `verification-before-completion`.

**Mechanism:** skills carry `experimental=True` in `get_metadata()`;
`SkillRegistry.discover_skills(include_experimental=False)` enumerates the release
set. Agents carry **both** a grep-able `# EXPERIMENTAL:` marker above the class —
for a reader — and, since #792, a machine-readable
`EXPERIMENTAL: ClassVar[bool] = True` on the class itself, which is what
`scripts/build_agent_inventory.py` derives release status from; the two are
cross-checked and a class carrying one without the other is reported. Held-back
agents are also dropped from the `docs/AGENTS_SKILLS_TOOLS.md` catalog (which
drives the agent count). Nothing is deleted from the repo. Counts are pinned in
`tests/test_skill_count.py` (`EXPECTED_RELEASE_SKILLS = 44`,
`EXPECTED_EXPERIMENTAL_SKILLS`).

**Release counts:** skills **58 → 44** (14 held back); agents **29 → 25**
(4 held back). Figure 1 legend, `architecture_concept.json` /
`architecture_taxonomy.json`, and the taxonomy/count tests are all regenerated to
these numbers (see §8.4). Note: the doc catalog (`AGENTS_SKILLS_TOOLS.md`) is
informational and lists **45 unique / 46 entries** after the trim — a pre-existing
±1 drift vs the canonical registry count (44), left as a separate cleanup.

### 8.1 Held-back SKILLS (14) — `experimental=True`

> **Two held-back categories.** This table is the **dependency-blocked** set — skills that cannot run until an external tool/DB is installed and validated. Separately, a small number of **post-release tooling/analysis** skills are also `experimental=True` for a different reason: they work, but were not exercised to produce documented v1.0.0 results, so they are held back from the manuscript's validated set rather than blocked on a dependency — `manuscript-contribution-review` and `analyze-reasoning-trace` (added 2026-08-12). The machine-checked held-back set is `EXPECTED_EXPERIMENTAL_SKILLS` in `tests/test_skill_count.py`; it is the union of both categories.

| Skill | Category | Blocker | Functional when… | Physical-removal candidate? |
|---|---|---|---|---|
| analyze-gaps | modeling | GapMind ref DBs absent; tests mocked | GapMind DBs + HMMer/diamond installed & pipeline integration-tested | optional (dep-gated) |
| analyze-carbon-sources | modeling | GapMind pathway dependence | same as above | optional |
| check-carbon-sources | design/validation | GapMind pathway dependence | same as above | optional |
| compare-gap-fba | modeling | GapMind side unvalidated | GapMind validated | optional |
| analyze-nitrogen-sources | modeling | GapMind pathway dependence | GapMind validated | optional |
| analyze-metabolic-requirements | modeling | aggregates C/N/S/P incl. GapMind | GapMind + source branches validated | optional |
| compare-auxotrophy-methods | genome | **dead** — called non-existent methods; now fails honestly | GapMind + FBA auxotrophy real | **yes** (was non-functional) |
| predict-growth-cub | modeling | gRodon2 absent; `_run_grodon2` mock 0.0 | gRodon2 installed & wired | optional (dep-gated) |
| predict-growth-hybrid | modeling | depends on predict-growth-cub + FBA | CUB path real | optional |
| analyze-limitations | modeling | CUB/FBA ratio; CUB side mock | CUB path real | optional |
| growth-prediction-dashboard | analysis/experimental | cross-validates FBA+CUB+Hybrid; CUB side mock | CUB path real | optional |
| analyze-phosphate-sources | modeling | MetabolicSource branch mock-only; no real run | one recorded real run | optional |
| analyze-sulfur-sources | modeling | MetabolicSource branch mock-only; no real run | one recorded real run | optional |
| reconcile-growth-predictions | analysis/experimental | reconciles **placeholder** predictions by default; real path needs held-back GapMind + GEMsembler auxotrophy; no result artifact in `outputs/` | GapMind + auxotrophy real, one recorded reconcile run | optional (dep-gated) |

### 8.2 Held-back AGENTS (4) — `# EXPERIMENTAL` marker + catalog removal

| Agent | Blocker | Functional when… | Physical-removal candidate? |
|---|---|---|---|
| GapMindAgent | reference DBs not installed; all tests mocked; pipeline never integration-tested e2e | DBs installed + one real e2e run recorded | **strong** (pure infra-gated; no real output) |
| GrowthCodonAgent | gRodon2 absent; `_run_grodon2` returns mock 0.0 | gRodon2 installed + one real prediction | **strong** |
| KGReasoningAgent | reasoner "not yet implemented"; all 40 tests skipped (no GRAPE) | reasoner implemented + GRAPE present | **strong** (stub) |
| ReconcileAgent | `use_real_predictions=False` by default (placeholder inputs); real path needs held-back GapMind + GEMsembler auxotrophy; no reconciliation artifact exists | those deps real + one recorded reconcile run | moderate (framework real, inputs placeholder) |

### 8.3 Watchlist resolution (2026-07-07) — each investigated

The three transitively-dependent PARTIALs were checked against their actual code
paths and any documented output:

| Capability | Functional for the manuscript? | Decision |
|---|---|---|
| reconcile_agent / reconcile-growth-predictions | **No** — defaults to placeholder inputs; real path needs held-back GapMind + auxotrophy; zero result artifacts in `outputs/` | **Held back** (added to §8.1/§8.2) |
| metabolic_source_agent (C/N branches) | **Partially yes** — `_load_mp_medium_sources` returns the real, validated MP role classifications; GapMind pathway enrichment is additive and fails soft (confidence 0.9→0.7) | **Agent kept** (see §8.5); its GapMind-based **"Nutrient Tracing"** is post-release future work — already reflected: all its dedicated source skills (`analyze-carbon/nitrogen/sulfur/phosphate-sources`, `analyze-metabolic-requirements`) are `experimental=True` |
| gemsembler_agent — `detect_auxotrophies` / Phase 4–5 | **No, but fail honestly** — hard stubs returning `success=False, "not yet implemented"`; can't fabricate a claim | **Kept** — the agent's real CarveMe+FBA core is validated; the stub methods are safe as-is (optional `# EXPERIMENTAL` marker per method) |

### 8.4 Coordinated recount — DONE (2026-07-07)

> **Superseded 2026-07-19:** these were the counts *at that time*; LiteratureAgent
> was subsequently held back, so the current release count is **43 skills / 24
> agents** (see §8.6). Post-release re-enablement of the held-back capabilities is
> tracked in issues **#57–#62**.

The manuscript-facing recount to **44 skills / 25 agents** is complete and green:
- `docs/AGENTS_SKILLS_TOOLS.md` catalog trimmed (4 agents + 12 listed skills
  removed; agents renumbered 1→25).
- `scripts/validate_architecture_taxonomy.py`: `EXPECTED_AGENTS 29→25`,
  `EXPECTED_SKILLS 58→44` (+ docstring/doctest).
- `tests/test_architecture_taxonomy.py`: `n_agents 25`, `EXPECTED_SKILLS 44`,
  `skills_unique 45`, `skills_listed 46`.
- Regenerated `docs/architecture/architecture_taxonomy.json` and
  `architecture_concept.json` (`totals: 25 agents / 44 skills`); re-rendered
  `microgrow_agents_architecture_fig1_concept.{svg,png}` — legend now
  "25 agents · 44 skills · 7 categories".
- Count docs updated: `AGENTS_SKILLS_TOOLS.md`, `GETTING_STARTED.md`,
  `MGA_AGENTIC_PRINCIPLES.md`, `AUDIT_REPORT_BBOP_SKILLS.md`, `STATUS.md`,
  `REPRODUCIBILITY.md` (also re-pointed its Figure 1 row to the concept script).

**The `v2_simplified` detailed-view diagram — resolved.** The original
`scripts/generate_architecture_diagrams_v2_simplified.py` renders a hand-laid
diagram whose committed SVG **names GapMind, GrowthCodon and KGReasoning as boxes**.
A release-safe replacement in the identical visual style and layout is now provided
as the **v3** detailed view:
- **`scripts/generate_architecture_diagrams_v3.py`** →
  `docs/architecture/microgrow_agents_architecture_v3.{svg,png}`.
- The three held-back boxes are removed and every arrow re-laid onto validated /
  kept agents: `KGReasoning → Knowledge Graph (SQL Agent)` in the Core row, and the
  Specialized row redistributed to Chemistry / GEMsembler / Transporter / Lanthanide
  / Analogy (GapMind pathway analysis and CUB growth prediction have no validated
  stand-in and are intentionally not depicted). Layers stay balanced (6 data · 5
  core · 5 specialized · 5 decision · 4 services · 3 tasks) and no arrow terminates
  on a removed box.
- ~~The old `v2_simplified` script/SVG are left in place (git history) but should be
  treated as superseded for manuscript use.~~ *(Corrected 2026-08-10, #62/PR #417:
  the script and its four committed images are now REMOVED — git history retains
  them. The v2 developer-reference diagrams remain, carrying an explicit
  not-for-manuscript warning in `docs/architecture/overview.md`, #418.)* **Author call:** whether Figure 1 is the
  conceptual figure (`fig1_concept`) or this detailed view (`v3`).

### 8.5 "Nutrient Tracing" → "Nutrient Sourcing" (2026-07-07)

Author decision: the GapMind-based **Nutrient Tracing** capability (tracing whether
an organism can synthesise/utilise each nutrient via pathway completeness /
auxotrophy) is **held for post-release**. The conceptual Figure 1 box was therefore
relabeled **"Nutrient Tracing" → "Nutrient Sourcing"** so it reflects only what is
**validated and used in the manuscript**: identifying *which medium ingredients
supply each nutrient role* (carbon / nitrogen / sulfur / phosphate source, pH
buffer, trace element, …).

- **What the box now covers (validated):** ingredient nutrient-role classification —
  `MediaRoleAgent` / the `classify-role` skill (VALIDATED; `notes/media_role_classification_report.md`),
  which populates the MP-medium role columns. This is real, manuscript-used work.
- **What is deferred (post-release):** GapMind pathway tracing in
  `MetabolicSourceAgent` — already reflected in code, since its dedicated source
  skills are all `experimental=True` (§8.1).
- **Why `MetabolicSourceAgent` is NOT held back as an agent:** the VALIDATED
  `analyze-electron-balance` skill wraps it for electron donor/acceptor + redox
  (Eh/pE) analysis. Holding back the agent would break that validated skill, so the
  agent stays in the release; only its GapMind *tracing* pathway (exposed via the
  already-experimental source skills) is future work. **No count change** (no agent
  or non-experimental skill added/removed).
- **Figure:** `docs/architecture/architecture_concept.json` box renamed; concept
  figure re-rendered (`microgrow_agents_architecture_fig1_concept.{svg,png}`) and
  re-validated.

### 8.6 LiteratureAgent held back (2026-07-19)

Trace evidence (`skills_usage_v13.tsv`) shows `LiteratureAgent` **failed at runtime**
(Semantic Scholar HTTP 429 / PubMed 0 results) and fell back to hand-entered expert
knowledge. A runtime failure is **not** a negative result (unlike GEM/FBA, which ran
and produced a "not useful" finding) — so, like GapMind, it is **held back as future
work**.

- `LiteratureAgent` → `# EXPERIMENTAL`; `search-literature` → `experimental=True`.
- Removed from the `AGENTS_SKILLS_TOOLS.md` catalog; **release counts 25→24 agents /
  44→43 skills**; taxonomy JSON + concept-figure legend + count pins updated.
- **v3 detailed figure:** the "Literature Agent" box was replaced with **PDF Evidence
  Extractor** — the validated agent that actually turned the curated `data/pdfs/`
  corpus (154 PDFs) into manuscript evidence. The curated-literature contribution is
  thus retained (credited to `PDFEvidenceExtractor` / `EvidenceExtractionOrchestrator`),
  and the "Scientific Literature" data-source box stays.
- **Near-future addition:** wire `LiteratureAgent` to fall back to the local
  `data/pdfs/` corpus instead of the live API, then re-enable.

### 8.7 Concept-figure "Prediction Reconciliation" box swapped (2026-07-19)

Follow-up figure-consistency fix: the conceptual Figure 1's "Experimental Analysis
& Interpretation" layer still named **"Prediction Reconciliation"**, which maps to
the held-back `ReconcileAgent`. It was swapped to **"Sensitivity Analysis"**
(validated `SensitivityAnalysisAgent`). After this, both the conceptual figure and
the v3 detailed figure are **free of held-back capability names**. ("Literature
Retrieval" is retained — a generic capability fulfilled by the validated PDF/DOI
evidence-extraction path, not the held-back live `LiteratureAgent`.)
