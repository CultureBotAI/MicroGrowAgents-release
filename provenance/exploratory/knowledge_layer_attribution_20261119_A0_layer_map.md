<!-- WP8 A0 record (records only, no computation; post hoc, exploratory). Produced by a read-only research pass on 2026-11-19 under provenance/exploratory/knowledge_layer_attribution_v1.yaml. Two load-bearing cells were re-checked by the analyst: scripts/ablation/det_md_baseline.py imports only duckdb (no LLM client), and src/microgrowagents/provenance/builder/round1.py records act:r1_range_selection as HUMAN_JUDGEMENT. -->

# A0: mapping components and comparison arms to layers (evidence tables)

Scope: read-only. W = worktree `.temp/worktrees/wp8` (origin/main `b7f96403`). M = main checkout, which holds the gitignored `data/` and `outputs/`. Paths are relative to W unless they are marked `M:`. In the source paths, `ag/` = `src/microgrowagents/agents/`. Layer labels are the owner's terms: **Symbolic**, **Neural** and **Model**. "None" means the code fits none of the three. No fits, predictions or scores were computed; the numbers below are copied from records.

## 1. Components and their layers

**Which components count as contributing.** The three sources disagree, so the row set used here is stated first.
- `docs/architecture/agent_inventory.json` (summary): 33 classes; 24 released, 5 held back, 4 not in the taxonomy; `calls_model: 0`; `campaign_used` = AnalogyReasoning, MaxProOptBlock, SQL; `campaign_failed` = GapMind, Literature.
- `docs/MANUSCRIPT_CONTRIBUTION_MAP.md:66-97` gives INCLUDE to 25 agents. Two of them, ResearchAuditor and DesignRecommendationAgent, are outside the released set (`not-in-taxonomy`).
- The rows below follow the map's verdict, plus the map's non-agent components (`:124`, `:137-180`).

**What the two "model" columns mean.**
- `cm` = `calls_model`, an LLM-SDK regex (`scripts/build_agent_inventory.py:83-84`). It is false (F) for every class.
- `ext` = the inventory `external` field (`model` = cobra/sklearn/scipy.optimize). It is a heuristic; for example it misses MaxPro's use of scipy.

**Neural agentic layer.** It is assigned only where a harness record shows an LLM session invoking the component.

| Component | What it does (code) | Layer(s) | cm / ext | Contribution evidence |
|---|---|---|---|---|
| MaxProOptBlockAgent | MaxPro design; `ag/maxpro_optblock_agent.py:17` → `utils/maxpro_optblock.py:26` (`scipy.stats.qmc`) | Model | F / – | inventory `campaign_use`: `act:r1_design_generation (via scripts/generate_v10_maxpro_design_long.py): used`; map `:68` |
| AnalogyReasoningAgent | Cosine search over `combined_ingredients.npz` (`ag/analogy_reasoning_agent.py:87-94`) plus DuckDB (`:113`) | Symbolic (DuckDB/ChEBI IDs) + embeddings (4a, not classified). Neural: invoked in v13 | F / db | `act:r1_v13_agentic` (M:`data/provenance/round1_manifest.yaml`) is associated with `agent:claude_code`, kind `LLM_GENERATION`; `provenance/historical_recovery/2026-10-06/README.md:44-50` records successful `find_similar` and `run("similar")` calls |
| SQLAgent | DuckDB `kg_nodes` and `media` (`ag/sql_agent.py:128,274,502`) | Symbolic. Neural: invoked in v13 | F / db | README `:45-46` (24 `kg_nodes` rows); map `:70` |
| SheetQueryAgent | CMM sheets → `sheet_data` (`ag/sheet_query_agent.py:60,155`) | Symbolic | F / db | map `:71` KG; inventory outcome `none` |
| IngredientCooccurrenceAgent | TF-IDF-style score (`:4-9`) over MediaDive `media_ingredients` / `kg_edges` (`:581-597`) | Symbolic + frequency statistic | F / db | map `:72`; `none` |
| GenomeFunctionAgent | Bakta annotations in `genome_annotations` (`ag/genome_function_agent.py:29,617`) | Symbolic | F / db | map `:73`; `none` |
| TransporterAgent | `genome_annotations` (`ag/transporter_agent.py:150`) | Symbolic | F / db | map `:74`; `none` |
| LanthanideGenesAgent | `genome_metadata` / `genome_annotations` (`:481,556`) | Symbolic | F / db | map `:75`; `notes/LANTHANIDE_CORE_GENES_COMPLETE.md` exists |
| ChemistryAgent | ChEBI/PubChem clients (`ag/chemistry_agent.py:15,64-87`); Ksp and chelation calculators (`:27-28`; `chemistry/precipitation.py:4`) | Symbolic + chemistry calculation | F / – | map `:76` B + T✓ (see note t) |
| MetabolicSourceAgent | Properties CSV (`:97`); SQL and Transporter agents; GapMind import (`:21-24`); redox (`:10`) | Symbolic + calculation | F / – | map `:77` T✓ (see note t) |
| GEMsemblerAgent | CarveMe/ModelSEED/gapseq through a subprocess (`ag/gemsembler_agent.py:113`); cobra FBA (`:30-32,296`) | Model | F / model | map `:78` N; `notes/MODEL_RECONSTRUCTION_FINAL_REPORT.md` exists |
| MediaFormulationAgent | Orchestrates Chemistry, GenMediaConc, GenomeFunction, KGReasoning, Literature, MediaRole, SQL and AlternateIngredient (`:24-32,99,105`) | Symbolic (two sub-agents are held back) | F / db | map `:79` T✓ (see note t) |
| MediaMatchAgent | `mediadive_media`, `kg_edges`, `genome_metadata` (`ag/mediamatch_agent.py:255,364,623`) | Symbolic | F / db | map `:80` T✓ (see note t) |
| AlternateIngredientAgent | `kg_nodes` / `kg_edges` (`ag/alternate_ingredient_agent.py:317-321`) | Symbolic | F / db | map `:81` T✓ (see note t) |
| MediaRoleAgent | Name-pattern rules (`ag/media_role_agent.py:106,162-190`) | Symbolic (rule table) | F / – | map `:82`; `notes/media_role_classification_report.md` exists |
| GenMediaConcAgent | `ingredients`, `ingredient_effects` (`:399,634`); Chemistry, Literature and MediaPh imports (`:30-34`) | Symbolic + rules | F / – | map `:83`; `notes/MEDIADIVE_CONCENTRATION_ANALYSIS.md` exists |
| DesignRecommendationAgent | Reads analysis and clustering outputs (`ag/analysis/design_recommendation_agent.py:159-207`); fixed rules (`:276,346,374`) | Consumes Model outputs; the rules are deterministic | F / – | map `:84`, flagged for owner review (#1282) |
| SensitivityAnalysisAgent | pH/salinity LOW–HIGH sweep (`:4-13`) | Calculation + Symbolic | F / – | map `:85`; M:`outputs/recommendations/v14_generation_provenance.json` exists (contents not checked) |
| EvidenceExtractionOrchestrator | Regex organism and snippet extractors (`:16-17`); writes the ingredient CSV (`:427`) | Produces Symbolic | F / – | map `:86`; `notes/FULL_EXTRACTION_RESULTS.md` exists |
| PDFEvidenceExtractor | HTTP PDF fetch plus regex (`ag/pdf_evidence_extractor.py:254-591,428`) | Produces Symbolic | F / http | map `:87` B |
| CSVAllDOIsEnrichmentAgent | PDFEvidenceExtractor over the DOI columns (`:15,85`) | Produces Symbolic | F / – | map `:88`; `notes/csv_all_dois_report.md` exists |
| IngredientEffectsEnrichmentAgent | Regex enrichment of `ingredient_effects` (`:13,40,72`) | Produces Symbolic | F / db | map `:89`; `notes/ENRICHMENT_SUMMARY.md` exists |
| ResearchAuditor | Workflow audit (`ag/analysis/research_auditor.py:1-5`) | None (operational) | F / db | map `:90` S |
| EnsembleOptimizationAgent | GP + polynomial + RF ensemble (`:1-12,243,363`) | Model | F / model | map `:91`. The owner note (#1317) says the row has no campaign trace |
| MediaPhCalculator | Henderson–Hasselbalch with a pKa table (`ag/media_ph_calculator.py:15-33`) | Calculation | F / – | map `:92`; M:`data/designs/MP_plus/MP_plus_v6/GENERATION_SUMMARY.md` exists (not read) |
| KG/DuckDB substrate | `microgrow.duckdb` (map `:124-125`) | Symbolic | n/a | map `:122-130` |
| DBTL provenance manifest | `src/microgrowagents/provenance/manifest.py` and builders (map `:171-180`) | None (infrastructure); it types LLM steps as BOUNDARY (`:163-168`) | n/a | map `:137` A+S |

Note t: **The T✓ evidence was not confirmed.**
- The trace files that exist are M:`data/designs/MP_plus/MP_plus_v1{1,2}_agentic/skills_usage_v11.tsv`. They list the skill names, but their only columns are `Skill_Name, Category, Triggers, Dependencies`; there is no Success or Output-used column.
- The v10–v13 decision logs do not name these skills or classes, with one exception: `ChemistryAgent` appears once, at `decision_log_v10_audited.json:22`.

**Not contributing.**
- Held back (map `:93-97`): Literature, GapMind (both `failed` in v13), GrowthCodon, KGReasoning, Reconcile.
- Not in the map: CofactorMediaAgent (`:63-64`), ExperimentalInterpretationAgent, SchemaReviewAgent.

## 2. Comparison arms and their layers

| Arm | Inputs and knowledge sources (record) | LLM? | Scripts / outputs | Layers |
|---|---|---|---|---|
| Historical six (H) | Factors are in `provenance/prereg/reference_v1.json` `historical_factors`. The activity that chose them is `act:r1_range_selection` (`src/microgrowagents/provenance/builder/round1.py:235-244`; M:`round1_manifest.yaml`): `HUMAN_JUDGEMENT`, `agent:analyst` only, `used [ent:ingredient_properties, ent:kg_microbe_0124]`. The KG input is "retrospective… not an original byte-consumption receipt" (`docs/ZENODO_DEPOSIT.md:185-186`; `provenance/taxonomy/README.md:80`). | None per the record; no native trace exists | `factors_v10.json` (`ent:r1_factor_ranges`) | **The records do not show which layers produced the selection.** They declare curated (Symbolic) inputs to a human decision. |
| "Round 0" `act:r0_mp_plus_design` | `used [ent:published_mp_reference]` (the MP ingredient CSV); `LLM_GENERATION`; associated with `agent:mga, agent:claude_code, agent:analyst` (`builder/round0.py:104-131`). The model, `claude-sonnet-4-5-20250929`, is in `docs/HISTORICAL_ACTIVITY_RECOVERY.md:22,28-29`. The session's own M:`data/designs/MP_plus/MP_plus_v1/provenance.md:60-66,275-280` (sha `1c177a23…`) lists Read/Grep/Bash/Write/Edit, with Grep over the CSV and no MGA agent call. | Yes | M:`data/designs/MP_plus/VERSION_HISTORY.md` (ctrl_media) | Neural + Symbolic. It recommended ingredients (succinate, PQQ), not the six-factor set (`provenance/prereg/references/r0_mp_plus_design_v1.json` `target_fidelity`) |
| Det-MD-A / Det-MD-B | Hand-locked genus list (`scripts/ablation/det_md_baseline.py:78-83`), fixed-ingredient and phosphate patterns (`:85-120`), C1 patterns. DuckDB `organism_media`, `organisms`, `media_ingredients`, `ingredients` (`:123-157`). Imports (`:49-59`): argparse, json, subprocess (git), sys, unicodedata, duckdb, matplotlib, numpy, pandas; no LLM. The comparison stage alone reads the H factors (`:394`) and the round-2 design table. | **No; confirmed** | M:`outputs/ablation_det_md{,_chemical_identity}/` | Symbolic (MediaDive + KG organism records) plus hand-written rules and frequency ranking |
| D0 | `det_md_baseline.py:rank_candidate_factors` on methylotroph MediaDive | No (`model: false`) | M:`…/completed-execution-20260915T054308Z/deterministic.json` (sha `79ed863b…`; byte-equal to M:`outputs/agentic_program_v1/development_score_v3/deterministic.json`) | Symbolic |
| D1 | E: MediaDive export, `ingredient_properties.csv` (citation fields), `genome_products.tsv` (Bakta), FACTS candidates (`scripts/prereg/det_md_plus.py:30-38`; `d1_rules_v1.yaml`). It does not read `embedding_neighbors.tsv`. | No | same file | Symbolic |
| L0 | `evidence: none, tools: false` | Yes | 5+5 VALID; `evidence_calls` all 0 | Neural only |
| L1 | Every E file inlined in the prompt (`scripts/prereg/run_codex_program.py:324-333`), including `embedding_neighbors.tsv` | Yes | 5+5 VALID; 0 calls | Neural + Symbolic; E also contains embedding neighbours (4a) |
| L2 | E through MCP. `scripts/prereg/codex_evidence_server.py:15` imports `EvidenceTools` from `evidence_server.py`, where `query_knowledge_graph` reads only `sheets/` in non-historical runs (`:268-276`), `find_alternates` reads `embedding_neighbors.tsv` (`:240`), and `analyze_gaps` returns UNAVAILABLE (`:230-236`). | Yes | 5+5 VALID; `evidence_calls` primary [16,20,15,15,17], secondary [26,17,27,25,28]. Server ledger `find_alternates` per run: primary [0,1,0,0,1], secondary all 0 | Neural + Symbolic; embedding neighbours were queried in 2 of 10 runs. `read_evidence` targets cannot be determined from the ledger, which records input hashes only |
| L3 | As L2, plus three specialist roles (`provenance/prereg/agents_v1.json`, named at yaml `:48`) | Yes | primary 5 VALID; secondary 5 VALID + 1 TIMEOUT; ledger `find_alternates` 0 in all 40 ledgers | Neural + Symbolic |

**Cohort.** The L, D0 and D1 rows use the Codex units-v1.1 registration:
- Arm definitions: `provenance/prereg/agentic_prereg_codex_units_v1_1.yaml:54-85,152`.
- Models: `gpt-6-astra` and `gpt-5.6-sol` (`:11-13`).
- Register: `provenance/agentic_program_units_v1_1_run_register.jsonl`.

This is the cohort whose ladder comparisons are `MEASURED` (`docs/AGENTIC_EXECUTION_NOTES.md:5-11`). The original Codex account's ladder is `UNSCORABLE`, and the Claude cohorts are `UNRESOLVED` (`:28-30,75-100`).

**Factor lists**, as recorded in `deterministic.json`:
- D0: `[Total_Phosphate, NaCl, CoCl2 x 6 H2O, NH42SO4, Methanol, Glucose]`.
- D1: `[phosphate, CoCl2, (NH4)2SO4, methanol, glucose, NH4Cl]`.
- The record's `historical_jaccard` is 0.5 for both.

## 3. The two Det-MD runs

Both runs are in M:`outputs/`.

| File | sha256 |
|---|---|
| `ablation_det_md/RESULTS.json` (`git_commit bbb12552…`, clean; it has no METRICS.json) | `458d0b782987f8f8b73a1dd93fda4cf0658a11b7ec5f57a878a683806dc239c5` |
| `ablation_det_md_chemical_identity/METRICS.json` | `e32e62c464082e869e8a7c20ac50119a7136d1ba25be69bdd1e51686d2f315f2` |
| `ablation_det_md_chemical_identity/RESULTS.json` (`de6f43e5…`, `git_clean: false`) | `e224d009a46d8258480c4fb08f4cb0700ce5a35e5b3e726be3c15b4a201c0bbb` |
| `factor_Det_MD_A.json` / `_B.json`, identical in both runs | `157c290a…ad471` / `3ed9c963…6c201` |

| Value reported | Archived RESULTS | Chemical-identity METRICS |
|---|---|---|
| Det-MD-A `M1_factor_jaccard` | 0.5 | 0.5 |
| Det-MD-A `M1_functional_bucket_jaccard` | absent | 0.5 |
| Det-MD-B `M1_factor_jaccard` | 0.3333 (shared: (NH4)2SO4, methanol, phosphate) | 0.2 (shared: methanol, phosphate) |
| Det-MD-B `M1_functional_bucket_jaccard` | absent | 0.3333 (`ammonium_source=[(NH4)2SO4, NH4Cl]`) |

**Factor lists**, the same in both runs:
- Det-MD-A (37 media): `[Total_Phosphate, NaCl, CoCl2 x 6 H2O, NH42SO4, Methanol, Glucose]`.
- Det-MD-B (301 media): `[Total_Phosphate, NaCl, NH4Cl, Na2S x 9 H2O, Methanol, NaHCO3]`.
- Historical six: `[Total_Phosphate, (NH4)2SO4, CoCl2, Succinate, Methanol, PQQ]`.

**Which run the records cite.** The answer is split.
- **No hash in tracked files.** None of the hashes appears in any tracked file. `frozen_baseline.json` has 0 hits for the paths or the hashes.
- **The archived run is labelled the manuscript-reported run.** See `scripts/ablation/det_md_baseline.py:19-20,386-388`, `round2.py:3288-3290` and the `ent:r2_det_md_chemical_identity_metrics` description (`round2.py:3437`). `REPRODUCIBILITY.md:273` calls it "the archived Det-MD account".
- **The corrected values are recorded beside it.** `docs/EXTERNAL_REVIEW_2026-09-08_CORRECTIONS.md:26-40` and `claim:r2_det_md_recovers_four` (`round2.py:3505-3563`) both give them. The claim's Det-MD-A evidence cites `ent:r2_det_md_results` (archived, 0.5, `:3538`). Its Det-MD-B evidence cites the chemical-identity METRICS (0.2 and 0.3333, `:3549,3561`).
- **The hashes exist only in a gitignored file.** M:`data/provenance/round2_manifest.yaml` has `458d0b78…` at `:1345-1357` and `e32e62c4…`/`e224d009…` at `:1390-1395`.
- **Reproduction records adopt the chemical-identity run.** `provenance/reproduction/current_run_adoption_2026-10-06.json:145-160` adopts its METRICS and factor JSONs by exact bytes, and `producer_replays_2026-10-05.json:159-161` records them matching.

## 4. Boundary cases (facts only)

*(2026-11-20, AM9: one boundary case was removed from this record; its subject belongs to the
follow-up paper (#1670, #1707).)*

**(a) DeepWalk skip-gram graph embeddings.**
- **What they are.** `DeepWalkSkipGramEnsmallen(...)` embeddings with 512 dimensions, from an upstream `src/kg_microbe_DeepWalk_512.py` at commit `636ae9a`, graph label `20260120` (`provenance/historical_recovery/2026-10-06/embedding_upstream_evidence.json`).
- **Entities.** `ent:deepwalk_embedding_0201` and `ent:r1_v13_embedding_index` (sha `0ef4ab22…`, 208,811 nodes, regenerated after the original was destroyed; `builder/round1.py:134-165`).
- **Used in the v13 agentic run.** It is used through AnalogyReasoningAgent in `act:r1_v13_agentic`, an LLM session.
  - The builder records that run's output, `ent:r1_v13_alternates`, as "the AnalogyReasoningAgent output the manuscript includes" (`round1.py:1469-1482`; frozen, `derived_from ent:r1_v13_embedding_index`). The map's AnalogyReasoningAgent INCLUDE rests on it (`:69`).
  - Erratum #1198 says the EDTA 0.951 score was printed against EDTA ferrate, not citrate (README `:52-58`).
  - No round-1 or round-2 activity `used` `ent:r1_v13_alternates`, `ent:r1_v13_decision_log` or the index; there is no downstream design use.
- **Prereg export.** `scripts/prereg/export_embedding_evidence.py:23` writes E/`embedding_neighbors.tsv` (`provenance/prereg/evidence_sources_v1.json:2-5`).
  - L1: inlined in the prompt.
  - L2: queried through `find_alternates` in 2 of 10 runs.
  - L3: 0 runs.
  - D0, D1 and Det-MD do not read it.
- **Embedding_Similarity category.**
  - It is a column in M:`data/designs/MP_plus/MP_plus_v13_agentic/evidence_sources_v13.tsv` (sha `4b9716fa…`; 16 rows; 7×`1`, 9×`0`).
  - The v13 LLM session wrote the file. `v13_tool_attribution.json:609,735` binds it with an "unpaired Edit" flag.
  - Heatmap scripts plot it (`scripts/generate_provenance_heatmap.py:45`).
  - No provenance builder registers it.

## Open questions for the owner

1. **Which record is "Round 0"?** "Historical six-factor selection (Round 0)" could mean `act:r0_mp_plus_design` (LLM; added succinate and PQQ) or `act:r1_range_selection` (human; chose the six). `AGENTIC_EXECUTION_NOTES.md:71` says no registered historical activity is a v10 design decision.
2. **Is there a trace behind the T✓ rows?** The map's T✓ for six skill-based agents has no success or output trace in the files the map names (footnote). Does another trace exist?
3. **Where do the chemistry calculations belong?** Do deterministic calculations (Ksp, pKa, redox; Chemistry, MediaPh, Sensitivity, MetabolicSource) belong to the Model layer or to none?
4. **How should the embedding index be classed?** Is it Symbolic (derived from KG-Microbe), Model, or a separate class? This affects AnalogyReasoningAgent, the v13 output and L1/L2.
5. **Which Det-MD-B number will the manuscript use?** The records label the archived run (0.333) as the manuscript-reported one, while the claim and reproduction records use the chemical-identity 0.20, with 0.333 kept as the bucket reading. Which will be reported going forward?

## Searches run

All searches below included gitignored files (`rg -uu`/`find`/`grep -r`) and excluded `.git/`, unless stated otherwise.

**Det-MD and the six-factor records**
- `rg -uu 'ablation_det_md|e32e62c4|458d0b78|e224d009'` (W).
- `grep -i ablation frozen_baseline.json`: 0 hits.
- `rg -uu 'r1_range_selection|factors_v10.json|DESIGN_CRITERIA_v10' docs provenance`.

**Embeddings**
- `rg -uu DeepWalkSkipGramEnsmallen` (W).
- `rg -uu Embedding_Similarity` (W, M:`data/designs`, M:`outputs`).
- `rg 'evidence_sources_v13|heatmap'` over the provenance builders and `docs/*.md`. This search was tracked files only.

**LLM SDK**
- `rg -uu -l -i 'import anthropic|from openai|claude_agent_sdk|litellm' src scripts`: the only hit is `scripts/build_agent_inventory.py`.

**T✓ traces**
- `ls`, `grep` and csv parsing of M:`data/designs/MP_plus/*/skills_usage_v1*.tsv`.
- `rg -uu` over M:`data/designs/MP_plus/*/decision_log*.json` for the hyphenated skill names, the underscore forms and the class names.
- `find notes -name <artifact>.md` for each cited note.

**Inline read-only Python** (not saved, because the brief forbids writing outside this file)
- Read `evidence_calls` / `shared_evidence_calls` and each VALID row's `server_tool_calls.jsonl` tool names from the units-v1.1 register.
- Searched `native.jsonl` for `embedding_neighbors`. The filename appears in every L1–L3 trace, but that includes the inlined or catalogued text, so it is not evidence of a read.

**Other**
- `shasum -a 256` on the files cited above.
- YAML parsing of M:`data/provenance/round{0,1,2}_manifest.yaml`.
