# MicroGrowAgents — Internal Agentic-System Design Principles (Rubric)

**Status:** Internal rubric, self-generated for MicroGrowAgents (MGA).
**Provenance:** These nine principles were defined internally for the MGA project and used
as the scoring rubric for the Claude-Code self-audit recorded in
[`AUDIT_REPORT_BBOP_SKILLS.md`](AUDIT_REPORT_BBOP_SKILLS.md) (audit date **2026-02-19**,
system version v1.4).

> **Naming note / provenance clarification.** The audit file was originally titled
> "bbop-skills," but these criteria were **generated internally**, not taken from an external
> standard. A public `berkeleybop/bbop-skills` repository does exist, but it (a) was created
> **2026-04-08 — after this audit** and (b) documents *best practices for BBOP group repositories
> for coding agents/humans*, **not** a nine-criterion rubric for local-first agentic systems. It is
> therefore **not** the source of these principles. To avoid implying an external standard, the
> manuscript refers to this as the **"internal MGA agentic-principles (self-)audit."** If a suitable
> external rubric is later adopted, cite it here and re-score against it.

## The nine principles

Organized into three categories (4 + 4 + 1). Audit result at v1.4: **7 of 9 PASS (78%)**.

### A. Provenance & Reproducibility (4)
1. **Structured session logging** — every session emits a structured manifest (YAML) + action log
   (JSONL) capturing inputs, decisions, and outputs. — **PASS**
2. **Model-version recording** — the LLM model/version is recorded in each session manifest. — **PASS**
3. **Reasoning vs. code separation** — deterministic computation is architecturally separated from
   agentic/LLM reasoning, and documented (agents = deterministic tools; skills = orchestration). — **PASS**
4. **Input-data hashing** — cryptographic hashing of *input* datasets for reproducibility. — **FAIL**
   *(outputs and action manifests are hashed; raw input datasets are not yet hashed — see gap note below.)*

### B. Scientific Capability (4)
5. **Standardized tool exposure (MCP)** — external tools exposed via a standard protocol
   (Model Context Protocol) for uniform discovery/metadata. — **FAIL**
   *(tools are integrated via direct, well-abstracted agent interfaces rather than MCP — see gap note.)*
6. **Ontology / schema validation** — outputs validated against LinkML schemas + ontology/KG
   integration (5 active schemas; KG-Microbe). — **PASS**
7. **Error-correction loops** — iterative refinement / validation cascades / multi-agent
   reconciliation that detect and route around bad tool output. — **PASS**
8. **Retrieval-augmented context loading (RAG)** — evidence loaded from a DOI-linked PDF corpus,
   PubMed, and the knowledge graph to ground recommendations. — **PASS**

### C. User Experience & Safety (1)
9. **Transient-artifact cleanup** — temporary artifacts are managed/cleaned up.
   — **PASS** *(with a LOW recommendation to document the cleanup policy explicitly.)*

## The two unmet principles — why they are not adopted currently

- **#5 MCP-standardized tool exposure (deferred, not deficient).** MCP is not mandatory for an
  effective agentic system. For MGA's single-organism, local-first deployment, the existing
  agent/skill abstraction already provides the modularity, tool abstraction, and discovery that MCP
  standardizes; adopting MCP would add integration complexity/overhead without a commensurate
  near-term benefit. It is retained as a roadmap item for multi-lab tool interoperability.
- **#4 Full input-data hashing (planned hardening).** Provenance currently checksums pipeline
  *outputs* and action manifests but not every *raw input* dataset. The large external inputs
  (the KG-Microbe snapshot, curated FACTS sheets, the DOI-linked corpus) are instead pinned by
  version and source identifier. Full cryptographic hashing of all input datasets is a tracked
  hardening step; neither gap affects the reproducibility of released results, which derive from
  versioned, released code and data.

## Count note
The Feb-2026 audit report enumerated a **broad** inventory of 32 agents / 63 skills (including
workflow-composed/meta agents); the code registry (`src/microgrowagents/skills/registry.py`) defines
**24 agents / 43 skills**, which is the manuscript-release count (held-back
experimental capabilities excluded; see MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md §8).
