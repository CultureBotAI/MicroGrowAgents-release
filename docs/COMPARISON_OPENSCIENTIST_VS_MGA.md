# MicroGrowAgents vs OpenScientist — comparison + improvement targets

**Date:** 2026-06-20 · **Reviewed & updated:** 2026-06-22
**Subject:** Side-by-side review of MicroGrowAgents (MGA) against [OpenScientist](https://github.com/openscientist-io/openscientist) (Reese et al., medRxiv 2026), with focused recommendations for what MGA should adopt and what it should consciously skip.
**Audience:** Project owner + collaborators sizing whether to incorporate patterns from OpenScientist.

> **Review note (2026-06-22, updated).** All MGA figures below re-verified
> against the live repo (agent count, DuckDB size, schema lines, audit
> status). The OpenScientist GitHub repo is **unchanged since v0.1.0
> (March 2026)**. The **full medRxiv preprint has now been reviewed**
> (19-page PDF) — superseding the earlier abstract-only sourcing and adding
> first-party case-study metrics, cost figures, authorship/affiliation
> corrections, and the authors' own failure-mode catalog (§5.4). See §11
> for the full change log across the three review passes.

> **Pricing-model caveat.** This analysis assumes MGA runs predominantly under a
> **Claude Code subscription** (flat-rate, marginal per-call cost ≈ 0). Several
> OpenScientist features that are valuable under per-token API billing
> (multi-provider routing, project-level spend caps) reweight substantially
> under subscription. The recommendations below are calibrated to the
> subscription regime; per-section notes call out what changes if any part of
> the workload moves to API billing in the future. **The adoption candidates
> are deliberately structured so the subscription-tuned versions are forward-
> compatible with an API-billed expansion** — when/if MGA takes on cloud
> batch work, the telemetry and abstraction layers extend rather than
> require rewriting.

## 1. TL;DR

**MGA and OpenScientist solve adjacent but different problems.** MGA is a domain-deep, agent-rich, schema-validated DBTL platform for one organism's media optimization; OpenScientist is a domain-agnostic, MCP-native, sandboxed-Python-executing co-scientist that runs hypothesis-test cycles on user-supplied data.

MGA is **~10× deeper in domain modelling**; OpenScientist is **~100× wider in problem coverage**. Notably, the OpenScientist preprint's own catalog of failure modes (empty-cells-as-zero, duplicates-as-independent observations, p-value-over-effect-size, live-literature-coverage dependency) reads as a checklist of exactly what MGA's schema-validation + encoded-facts + curated-citation layer is built to prevent — the general-purpose system's *published* weaknesses are the domain-specific system's *built-in* guarantees (§5.4).

**MGA's central differentiator is evidence-grounded provenance and explainability.** Both systems are auditable, but on *different axes*: OpenScientist is transparent at the **process** level (inspectable reasoning loop, code-execution logs, JSON knowledge state), whereas MGA is transparent at the **evidence** level — every recommendation traces to curated DOI citations (158 DOIs, 90.5 % coverage), LinkML-schema-validated and checksummed data, KG/ontology-aligned terms (METPO, KG-Microbe), and per-action provenance manifests, with reasoning kept separate from code. The OpenScientist paper itself lists "literature summaries lacking transparent citation tracking" and "the final report generated from summaries rather than directly interrogating the data" among its architectural failure modes — precisely the gaps MGA's citation-grounded, schema-checkable provenance closes (§5.5).

The most valuable cross-pollination opportunities are:

1. MGA adopting OpenScientist's **MCP-server** pattern to wrap MGA's read-only queries — *more* valuable under subscription since Claude Code is already MCP-native and would drive the server with zero per-call overhead.
2. The **knowledge-state JSON** pattern as a complement to our session-manifest provenance — per-round artifact that makes round-N → round-N+1 hand-off explicit.
3. A **sandboxed-Python scratchpad agent** for ad-hoc analytical queries that don't justify a new agent — orthogonal to billing model.

MGA should **not** adopt OpenScientist's pure-iterative loop as the *primary* control flow — MGA's DBTL cycles are wet-lab-gated, not LLM-gated, and the iterative-loop framing misfits. The **multi-provider LLM abstraction + spend ledger** that OpenScientist ships is a strong design but is shelved here for the subscription regime; a lightweight *utilization* telemetry (§7c) is the subscription-appropriate analog and is forward-compatible with full provider+spend tracking should the project later take on API-billed batch work.

## 2. What each system is

|  | **MicroGrowAgents** | **OpenScientist** |
|---|---|---|
| **Scope** | One organism (*M. extorquens* AM1), one optimization target (REE-recovery media), one DBTL campaign | Domain-agnostic *by design*; demonstrated domain is **clinical biomedicine, heavily neurodegeneration/aging** — the 66 evaluation runs were 30 % proteomics, 24 % transcriptomics, 12 % histology images (Alzheimer's biomarkers, plasma-proteomic aging clocks, tau single-cell, multiple myeloma) |
| **Authoring team** | Internal (LBL-affiliated VIMSS) | **WashU St. Louis + C-BRAIN consortium** (Roberts, Abrams, …, Bateman *co-corr.*) with LBL (Reese *co-corr.*, Mungall, Caufield); Apache-2.0, public. *Not* an LBL-led project — primarily a Washington University neurodegeneration-AI consortium |
| **Built on** | Claude Code harness (this repo) | **Claude Code** + the public [`K-Dense-AI/claude-scientific-skills`](https://github.com/K-Dense-AI/claude-scientific-skills) skill collection. Sibling Claude Code application to MGA. |
| **Release status** | Public submission release: source tagged `v1.1.0` (GitHub: CultureBotAI/MicroGrowAgents-dev, the development repository); archived snapshot on Zenodo (DOI pending — minted from the `v1.1.0` tag) | v0.1.0 (2026-03-13), 502 commits, 35★, 51 open issues; web app at openscientist.io; data on [Zenodo](https://doi.org/10.5281/zenodo.18852839) |
| **Control model** | Wet-lab-gated DBTL rounds + per-round agentic interpretation + ART/BO recommendations; human-in-the-loop on design selection | Per-job iterative loop, **Claude Sonnet 4.5**, **N=10 iterations default** (user-tunable); each iteration: generate hypotheses → run sandboxed Python → query PubMed → update KSDS (Knowledge State Data Structure, a JSON file) |
| **Output** | Plate recipes, statistical reports, decision memos, curated GEMs | Final discovery report (markdown) synthesized from the KSDS + execution logs |
| **Cost** | Flat-rate (Claude Code subscription) | **< $10 per run** in API tokens (authors' figure); domain-scientists estimate weeks-to-months of human time saved per analysis |

## 3. Architecture comparison

**Agent composition.**
MGA has **26 agent classes** (`BaseAgent` subclasses across 29 modules in `src/microgrowagents/agents/`) organized into 4 tiers (Knowledge / Modeling / Design / Analysis — see [`docs/AGENTS_SKILLS_TOOLS.md`](AGENTS_SKILLS_TOOLS.md), whose broader inventory lists ~32 entries when composed sub-agents and skills are counted separately). Each encodes a chunk of methylotroph biology, plate-design DoE, or KG-Microbe querying. Composition is by **explicit orchestration** — e.g. `ReconcileAgent` reads from `SQLAgent`, `AnalogyReasoningAgent`, `ExperimentalInterpretationAgent` and emits a consensus.
OpenScientist has **one core loop** (`AgentExecutor` / `ClaudeCodeAgent`) plus a **modular skill library** loaded into Claude's context; composition is by **LLM-routed tool use** through the MCP layer.

**Data layer.**
MGA has **5 LinkML schemas (5,012 lines total)**, a **2.3 GB DuckDB** with 30+ tables, SHA256 input-checksums, and per-ingredient DOI citation tracking (**90.5 % coverage**, 158 unique DOIs).
OpenScientist uses **JSON knowledge state + filesystem job storage**; the README mentions SQL but provides no schema detail. MGA's data model is the system's primary asset; OpenScientist treats data as transient input to the loop.

**Execution model.**
MGA mixes **deterministic pipelines** (seeded MaxPro+OptBlock plate generation, fixed-seed ART runs) with **agentic interpretation** (LLM-driven analysis of round results) — separation documented at [`docs/AGENTIC_VS_DETERMINISTIC_APPROACHES.md`](AGENTIC_VS_DETERMINISTIC_APPROACHES.md).
*(Corrected 2026-10-09: the ART run is not shown to be reproducible. Its run script set seed=10, but the round-2 manifest classes it `NONDETERMINISTIC_COMPUTATIONAL` (`UNSEEDED_STOCHASTIC`): it says the TPOT pipeline search ran in parallel and the MCMC sampling was not seeded. The run was also resumed from its saved model after a crash. No refit has been tried (#1314).)* *(Updated 2026-10-09: The saved engine (`art.cpkl`, saved again during the resumed run; read without unpickling) records seed=10. ART's own sklearn L0 learners carry random_state=10; the TPOT pipeline estimators carry random_state=None and rely on the global RNG. The engine's PCG64 generator has the increment that ART commit `e579885`'s seeding derives from seed=10, and the model code recorded in the pickle passes that generator to PyMC; the pickle does not record the `random_seed` of the sampling call, and the run's own ART commit was not recorded. Cross-validation ran 80 TPOT searches, up to ten at a time; the final model's eight ran one after another. So the manifest's "MCMC sampling was not seeded" is not supported, and reproducibility from a clean start is untested (#1323, #1324).)*
OpenScientist runs every step through the LLM via **sandboxed Python execution** (Docker-isolated `execute_code` MCP tool) — even reproducible numerical analyses go through the agent. Its MCP surface is **6 tools**: 3 core (`execute_code`, `search_pubmed`, `update_knowledge_state`) + 3 optional structural-biology tools (`run_phenix_tool`, `compare_structures`, `parse_alphafold_confidence`).

## 4. Capability matrix

| axis | MGA | OpenScientist |
|---|---|---|
| **Domain depth** | Very high — encodes MxaF/XoxF biochemistry, PQQ-operon facts, ethylmalonyl-CoA pathway, Biolog kinetics, arsenazo Nd assay drift | Very low — no encoded biology; relies on the LLM's parametric knowledge + PubMed retrieval |
| **Domain breadth** | Very narrow — one organism, one objective | Wide — genomics / transcriptomics / proteomics / metabolomics / structural (PDB/mmCIF) / FASTA / image data |
| **Reproducibility tooling** | Strong — LinkML schemas, deterministic seeds, SHA256 checksums, justfile, provenance manifests, 78 % bbop-skills compliance per audit | Moderate — Apache-2.0, Docker sandboxing, code logs; no schema validation, no cryptographic input hashing visible in README |
| **LLM abstraction** | Implicit — Claude Code as the harness; no multi-provider abstraction; no cost tracking | Strong — unified interface for **CBORG + Vertex AI + Bedrock + Azure Foundry**; project-level budget caps |
| **Tool exposure** | Direct Python imports, justfile recipes; no MCP server | **MCP-native** — 6 tools: `execute_code`, `search_pubmed`, `update_knowledge_state` + structural trio (`run_phenix_tool`, `compare_structures`, `parse_alphafold_confidence`); standardized + composable |
| **Observability** | Session manifests (YAML) + action logs (JSONL) + human summaries (MD), per-session; queryable via `jq`/`yq` | NiceGUI live job monitoring + per-job log directories + JSON knowledge state |
| **DBTL / wet-lab integration** | First-class — adapter scripts, plate layouts, replicate stats, abiotic-correction analysis, Pareto+MC pipelines | None — designed for dry analysis of provided data only |
| **Validation framing** | Cascade — LinkML schema + chemistry + biological feasibility (FBA on iRP911 / curated GEM) + MC stability under replicate σ | Single — execution success + LLM self-judgment + literature cross-check |

## 5. Where MGA is strictly ahead

1. **Domain-knowledge encoding.** [`notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md), the lanthanide-genes scripts, the curated AM1 GEM at `data/processed/models/curated/`, and the iRP911 v1.1 EC-stamped model — MGA carries biology that an OpenScientist-style loop would have to rediscover or hallucinate every run.

2. **Validation rigor.** LinkML-driven schema validation + chemical property checks + cross-round reproducibility analysis + MC-perturbation Pareto stability is structurally more rigorous than a single LLM hypothesis-test pass. The **t2 vs t3 endpoint debate** (resolved 2026-05-15 in favor of t2 because only t2 has paired abiotic controls) is the kind of decision a general-purpose loop would not make on its own.

3. **DBTL closure with wet lab.** MGA's design recommendations land in actual plate layouts (`data/designs/MP_latinhypercube/.../plate_designs_v16_*`), executed at the bench, returned to the same analysis pipeline. OpenScientist has no concept of execution beyond the LLM sandbox — and the OpenScientist authors list "integrate autonomous reasoning with experimental validation (automated design of perturbation/intervention experiments)" as one of their **three top future priorities**. MGA's DBTL-with-wet-lab loop is, structurally, that priority already realized for one organism.

4. **The OpenScientist paper independently validates MGA's design philosophy.** The preprint's own failure-mode catalog reads as a list of exactly what MGA's schema/validation layer is built to prevent:
   - *SEABIRD case:* OpenScientist initially treated empty CSV cells as zero (not missing), treated duplicate records as independent observations, used a literature cutoff instead of the prespecified one, and generalized to the full cohort despite the data being only the PET subset — all caught only via iterative human prompt-refinement. **MGA's LinkML schema validation + checksum'd, deduplicated input tables structurally prevent this class of error.**
   - *Survival + NFT cases:* the authors flag "domain-science errors in some skills (e.g. incorrect biochemical interpretation of metabolite ratios as flux proxies, inappropriate statistical treatment of RNA-seq count data)" and "tendency to over-rely on statistical significance over effect size." **MGA encodes the domain facts (FACTS files, curated GEM) and judges by effect-size-aware MC stability, not p-value alone.**
   - *Survival case:* missed a key CX3CL1 longevity paper because it wasn't in PubMed at analysis time — "a dependency on literature source coverage rather than analytical reasoning." **MGA's curated 158-DOI citation layer doesn't depend on live retrieval.**
   - The authors' conclusion — agentic systems "should be viewed as powerful accelerators of hypothesis testing and analysis, rather than fully independent scientific actors … continued need for expert scientist oversight" — is precisely MGA's human-in-the-loop, wet-lab-gated posture.

   This is the strongest single takeaway of the comparison: the general-purpose system's *published* weaknesses are the domain-specific system's *built-in* guarantees. The tradeoff is breadth — MGA buys that rigor by giving up everything outside one organism.

5. **Evidence-grounded provenance & explainability — a different axis from OpenScientist's process transparency.** This is worth stating explicitly because "transparency" is also OpenScientist's headline claim, so the distinction matters:
   - **OpenScientist is transparent at the *process* level** — and genuinely strong here: you can inspect the agentic reasoning loop, the sandboxed code it ran, the PubMed queries, and the evolving JSON knowledge state. That's its design thesis ("open, auditable, agentic AI"), and MGA does not beat it on process visibility.
   - **MGA is transparent at the *evidence* level** — the complementary axis OpenScientist is weaker on. Each recommendation is traceable to: curated **DOI citations** (158 DOIs, 90.5 % coverage, per-ingredient), **LinkML-schema-validated + SHA256-checksummed** inputs, **KG/ontology-aligned** terms (METPO precise metabolic relations, KG-Microbe entities), **reasoning/code separation** (a bbop-skills PASS criterion), and **per-action provenance manifests** (`.claude/provenance/sessions/*/manifest.yaml` + `actions.jsonl`). A reviewer can ask "*why* this ingredient at this concentration?" and follow it to a paper + an ontology term + a validated data row — not to an LLM's in-context reasoning.
   - **The paper supports the distinction, not just the claim.** OpenScientist's own limitations section flags "literature summaries lacking transparent citation tracking" and "the final report generated from summaries rather than directly interrogating the data." Those are exactly the failure modes MGA's citation-grounded, schema-checkable provenance is built to avoid. So MGA's edge here is *documented by the co-scientist's own authors*, not asserted.
   - **Why it matters for adoption/credibility:** for regulated, collaborator-facing, or publication-bound work, "the AI's reasoning is logged" (process transparency) is necessary but not sufficient; "every claim cites a verifiable source and a validated datum" (evidence provenance) is what survives review. MGA is built for the latter — fitting the talk's framing, *"Can we make AI evidence-based and trustworthy for science?"*

## 6. Where OpenScientist is strictly ahead

1. **Multi-provider LLM abstraction + cost controls** *(ahead under API billing; ≈neutral under MGA's subscription regime)*. Provider-agnostic abstraction (CBORG, Vertex, Bedrock, Azure Foundry) with per-job budget enforcement. The preprint quantifies the regime difference: a typical OpenScientist run costs **< $10 in API tokens**, billed per-job — so a spend ledger + budget cap is genuinely useful there. Under MGA's Claude Code subscription, that same analysis is inside the flat rate, per-call marginal cost ≈ 0, and provider switching means *leaving* the subscription — so multi-provider routing has little near-term payoff. The pattern *would* close a real gap if any MGA workload moves to API billing (cloud batch jobs, agent-driven CI, fan-out parallel analyses); see §7(c) for the staged adoption path. The bbop-skills audit does not currently flag LLM-spend tracking, so this isn't closing an open audit FAIL — it's an option to preserve. (At < $10/run, the ledger only pays off at scale, which reinforces the Phase-2-deferral logic in §7c.)

2. **MCP-native tool exposure.** OpenScientist's 6 tools (3 core: `execute_code`, `search_pubmed`, `update_knowledge_state`; 3 structural: `run_phenix_tool`, `compare_structures`, `parse_alphafold_confidence`) live behind a single MCP protocol that any MCP-aware client can drive. MGA's tools are Python imports + justfile recipes — usable only inside this repo, not portable to other harnesses. The bbop-skills audit explicitly flagged MCP adoption as a FAIL ([`AUDIT_REPORT_BBOP_SKILLS.md`](AUDIT_REPORT_BBOP_SKILLS.md) Criterion 5).

3. **Open release + benchmark transparency.** OpenScientist published **7 case studies (4 featured + 3 supplementary) drawn from 66 data-runs across 29 scientific topics** (Nov 2025–Feb 2026), with quantitative, externally-anchored results:
   - **SEABIRD Alzheimer's biomarkers** (n=325): identified %pTau217 as the best amyloid-PET predictor, **AUC 0.97 (95 % CI 0.95–0.99)**, matching an independent human SAS analysis with **100 % script-output concordance**.
   - **Plasma-proteomic survival** (n=500): full proteomic model **c-index 0.796 vs 0.615** age+sex baseline (+0.181, ~30 % relative; 5-fold CV 0.811 vs 0.610); **ranked 3rd** against published Biomarkers-of-Aging clocks. *Caveat:* internal 50/50 split, not the competition holdout.
   - **NFT tau single-cell**: proposed lysosomal-acidification-via-ion-channel-downregulation mechanism; **r = 0.983** between AI-claimed and human-verified log2 fold-changes.
   - **Multiple myeloma** (discovery n=99 → external n=162 + scrambled control): correctly *rejected* its own H1 on empirical evidence, supported H2–H4 in real data but not the randomized control, and flagged the randomized set as having 6.9× lower signal-to-noise **without being told it was randomized** — a genuine autonomous-quality-control result.

   MGA's outputs have no published evaluation baseline; the round-3 wet-lab confirmation will be the first quantitative external check. This is the gap §7(e) proposes to close — and the OpenScientist case-study format (external dataset + randomized negative control) is the template.

## 7. Adoptable upgrades for MGA

**(a) Build an MCP server wrapping MGA's core read-only queries** *(closes bbop-skills FAIL; ~1 week)*

- Expose `query_ingredient(name)`, `recent_round_winners(n)`, `lookup_doi(ingredient)`, `predict_growth(condition)`, `get_provenance(session_id)` as MCP tools.
- Reuses existing `SQLAgent`, `LiteratureAgent`, `MediaFormulationAgent` Python APIs.
- Benefit: any MCP-aware client (Claude Code, OpenScientist itself, custom orchestrators) can drive MGA's knowledge without re-implementing.

**(b) Add a sandboxed-Python "scratchpad agent" for ad-hoc queries** *(~3 days)*

- Pattern: a new agent that runs LLM-generated analysis code in a Docker-isolated environment against the duckdb (read-only mount).
- Use for one-off questions that don't justify writing a new agent (e.g. "what's the median PQQ across MC-stable round-2 winners?"). Right now those flow into hand-written scripts under `scripts/` or get discarded.
- **Sandboxing is a hard requirement, not a nicety.** The OpenScientist paper explicitly warns that "since agentic systems can execute arbitrary code, there still remains a risk of … arbitrary code that could destroy or exfiltrate sensitive data." Given MGA holds unpublished collaborator data (round-2/3 readouts, ICP-MS), the read-only mount + Docker isolation + no-network default are load-bearing. Mirror OpenScientist's containment posture: runtime + any model API in the same trust boundary, or no external API at all for sensitive runs.

**(c) Subscription utilization telemetry, forward-compatible with multi-provider expansion** *(~3 days for the subscription version; ~1 additional week if/when API-billed work justifies the full multi-provider layer)*

The subscription regime makes spend caps moot but utilization awareness is still useful: knowing which agents burn the most calls, when we'd benefit from a tier upgrade, and whether rate limits are about to bite during a DBTL crunch.

**Phase 1 — Subscription telemetry (~3 days, do now):**
- Per-session call counter wedged into the existing session manifest YAML — fields: `agent_id`, `n_calls`, `cumulative_tokens_estimate`, `wall_clock_minutes`.
- `scripts/utilization_report.py` rolls these up across sessions and emits "top-N agents by quota use, last 30 days."
- No DuckDB ledger yet; the YAML manifests are the source.
- Closes the *"which agent is the LLM bottleneck"* question without overbuilding.

**Phase 2 — Provider abstraction + spend ledger (~1 week, do when justified):**
- Trigger: any MGA workload moves to API billing (cloud batch, CI, fan-out parallel). Until then, leave shelved.
- Wrap harness LLM calls with a provider-agnostic interface (Anthropic + CBORG / Vertex / Bedrock per OpenScientist's pattern).
- Add `data/processed/llm_usage.duckdb` schema: `session_id, agent_id, ts, provider, model, prompt_tokens, completion_tokens, cost_usd`.
- Surface per-session totals in session manifest YAML; add `just cost-report` recipe.
- Phase 1's YAML telemetry continues to work; the duckdb ledger sits alongside.

**Why staged.** Building Phase 2 today costs ~1 week and produces a ledger that always reads zero (since subscription calls have no per-token cost). Phase 1 captures the only signal that's meaningful under subscription — *call volume / rate-limit pressure* — at a fraction of the effort, and Phase 2 plugs in cleanly when its premise becomes true.

**(d) "Knowledge state JSON" as a per-round summary complement to session manifests** *(~2 days)*

- Per-DBTL-round, emit a single `round{N}_knowledge_state.json` capturing: the round's findings, the open questions, the decisions deferred to next round. Drop into `outputs/round{N}_recommendations/`.
- Complements (does not replace) existing session manifests — those are *per-session*, knowledge state is *per-round*.
- Benefit: makes round-N → round-N+1 hand-off explicit and machine-readable.

**(e) Public-facing benchmark / case-study writeup** *(~2 weeks after round-3 wet-lab returns)*

- Once round-3 produces measurements, publish: predicted-vs-observed for ART's top exploit set, MxaF/XoxF Nd dose-response (round-3 Nd assay = arsenazo III, owner 2026-08-06 #272; not LanM), MC-stable winner confirmation. Match OpenScientist's case-study format — external dataset + randomized negative control.
- Benefit: empirical credibility for the design pipeline + community-readable artifact.

## 8. What MGA should *not* adopt

1. **Pure iterative LLM loop as the primary control flow.** OpenScientist runs N hypothesis-test iterations until the budget exhausts. MGA's DBTL rounds are **wet-lab-gated** — the "loop" is months long with humans at the gates. Forcing an OpenScientist-style loop onto DBTL would either trivialize the wet-lab step (bad) or stall (worse). Keep MGA's outer loop human/wet-lab; use the loop pattern only for sub-tasks (e.g. the scratchpad agent in 7b).

2. **Knowledge-as-prompt vs knowledge-as-schema.** OpenScientist injects biology knowledge per-job via Claude's parametric knowledge + Agent Skills loaded into context. MGA encodes biology as **schema + facts + curated GEMs**. The OpenScientist pattern is faster to set up but harder to audit; MGA's pattern is the right tradeoff for an organism-specific platform. Don't move our FACTS files into LLM prompts.

## 9. Recommended action

**Short-term (1–2 weeks):** adopt **(a) MCP wrapping** — the single unambiguous near-term move. It directly closes the standing bbop-skills MCP-integration FAIL, makes MGA's knowledge composable into the Claude Code subscription harness (and any future MCP-aware client), and has zero coupling to the billing model. Optionally pair with **(c) Phase 1 (subscription utilization telemetry, ~3 days)** since it's cheap and answers the *"which agents are the LLM bottleneck"* question without committing to the full multi-provider build.

**Medium-term (after round-3 wet-lab returns):** add **(d) per-round knowledge state JSON**, **(b) sandboxed scratchpad agent**, and prepare **(e) the public case-study writeup**. The round-3 results give an empirical anchor for the case study; the other two improve hand-off and ad-hoc querying with minimal disruption.

**Conditional (trigger-based, not time-based):** **(c) Phase 2 — full multi-provider abstraction + spend ledger** activates when any MGA workload moves to per-token API billing (cloud batch jobs, agent-driven CI, fan-out parallel analyses). The Phase 1 telemetry already in place at that point extends cleanly into Phase 2's duckdb ledger — no rewrite needed.

**Cross-cutting:** stand up a small `scripts/benchmark_against_openscientist.py` that runs an OpenScientist instance on a held-out MGA dataset (e.g. round-1 raw data, round-2 readouts) and produces a head-to-head growth-prediction comparison. Honest comparison against the same input data.

## 10. References

- MGA audit report: [`docs/AUDIT_REPORT_BBOP_SKILLS.md`](AUDIT_REPORT_BBOP_SKILLS.md) — 78 % compliance (7 of 9 PASS); Criterion 5 (MCP Server Integration) is the standing FAIL, Criterion 4 (input data hashing) the other.
- MGA agent inventory: [`docs/AGENTS_SKILLS_TOOLS.md`](AGENTS_SKILLS_TOOLS.md)
- MGA agentic vs deterministic doctrine: [`docs/AGENTIC_VS_DETERMINISTIC_APPROACHES.md`](AGENTIC_VS_DETERMINISTIC_APPROACHES.md)
- MGA AM1 biochemistry facts: [`notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md)
- MGA campaign status: [`STATUS.md`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/STATUS.md) §"DBTL Campaign Status"
- [OpenScientist GitHub](https://github.com/openscientist-io/openscientist) (Apache-2.0, v0.1.0, March 2026); skills at [`K-Dense-AI/claude-scientific-skills`](https://github.com/K-Dense-AI/claude-scientific-skills); case-study data on [Zenodo 10.5281/zenodo.18852839](https://doi.org/10.5281/zenodo.18852839)
- OpenScientist preprint: Roberts KF, Abrams ZB, … Bateman RJ, Reese JT. *"OpenScientist: evaluating an open agentic AI co-scientist to accelerate biomedical discovery."* medRxiv 2026, DOI [10.64898/2026.03.15.26348338](https://www.medrxiv.org/content/10.64898/2026.03.15.26348338v1). WashU St. Louis + C-BRAIN consortium + LBL. **Full text reviewed 2026-06-22** (local PDF) — supersedes the earlier abstract-only sourcing.
- [alamarbio plain-English summary](https://alamarbio.com/agentic-ai-biomedical-discovery-openscientist/) — used in the first pass before the full text was available; retained for traceability.

## 11. Review addendum (2026-06-22)

Second-pass verification of the original 2026-06-20 report.

**MGA figures re-checked against the live repo — corrections applied:**

| claim | original | corrected | source of truth |
|---|---|---|---|
| Agent count | "32 specialized agents" | **26 agent classes** (`BaseAgent` subclasses; 29 modules) | `grep 'class …(BaseAgent)' src/microgrowagents/agents/*.py` → 26; the docs' "32" counts composed sub-agents + skills separately |
| DuckDB size | 2.4 GB | **2.3 GB** | `ls -la data/processed/microgrow.duckdb` |
| LinkML schema lines | ≈5,012 | **5,012** (exact) | `wc -l src/microgrowagents/schema/*.yaml` |
| DOI coverage | 90.5 % / 158 DOIs | unchanged ✓ | `STATUS.md` |
| bbop compliance | 78 %, MCP=FAIL | unchanged ✓ — now cited as **Criterion 5** | `docs/AUDIT_REPORT_BBOP_SKILLS.md` |

**OpenScientist re-checked:**

- **Repo unchanged since v0.1.0 (March 2026):** still 502 commits, 35★, 6 forks, 51 open issues. The original snapshot remains current — no architecture drift to fold in.
- **MCP tool surface was undersold in the original.** It's **6 tools, not 3** — the structural-biology trio (`run_phenix_tool`, `compare_structures`, `parse_alphafold_confidence`) was missed. Corrected in §3, §4, §6.2. This slightly *strengthens* OpenScientist's "tool exposure" lead but doesn't change any recommendation.
- **Data modalities broader than stated:** adds transcriptomics + image data beyond the original genomics/proteomics/metabolomics/structural list. Corrected in §4.

**Third pass — full preprint obtained (2026-06-22):**

The earlier "full text inaccessible (403)" gap is **now resolved** — the complete 19-page PDF was reviewed locally. This added/corrected substantive content, not just figures:

| item | before (abstract-only) | after (full text) |
|---|---|---|
| Authorship | "Reese et al., LBL" | **WashU St. Louis + C-BRAIN consortium**; Roberts lead, Bateman + Reese co-corresponding. LBL is a *partner*, not the lead. (§2) |
| Foundation | "Claude Sonnet 4.5 default" | **Built on Claude Code** + public `K-Dense-AI/claude-scientific-skills`. Sibling Claude Code app to MGA. (§2) |
| Evaluation scale | "4 case studies" | **7 case studies from 66 data-runs across 29 topics** (93 total runs, CONSORT-documented). (§6.3) |
| Case-study metrics | none (the flagged gap) | **Now quantified** — SEABIRD AUC 0.97 / 100 % concordance; survival c-index 0.796 vs 0.615 (ranked 3rd vs aging clocks); NFT r=0.983; MM randomized-control passed at 6.9× S/N discrimination. (§6.3) |
| Cost | unknown | **< $10 per run** (authors' figure) — sharpens §6.1 and the §7c Phase-2 deferral logic. |
| KSDS | "knowledge state JSON" | precise term **Knowledge State Data Structure**; N=10 default iterations. (§2) |
| Failure modes | not available | The paper's **own catalog** of OpenScientist failures (empty-cells-as-zero, duplicates-as-independent, significance-over-effect-size, literature-coverage dependency, metabolite-ratio misinterpretation) — added as §5.4, the strongest new finding. |

**Net effect on recommendations:** still none directional — the five adoption candidates (§7) and two anti-patterns (§8) stand. But the evidentiary basis is now first-party: §5.4 (the authors' failure catalog validating MGA's schema/validation rigor) and the concrete < $10/run cost both *strengthen* the existing conclusions rather than change them. The case-study metrics that were "do not rely on" in the second pass are now verified and safe to cite.
