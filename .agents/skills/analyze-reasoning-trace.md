---
name: analyze-reasoning-trace
description: Analyse the campaign's reasoning trace from the DBTL provenance manifests — generative steps, claims with their verdicts and evidence, and cross-round revisions.
category: analysis
requires_database: false
requires_internet: false
version: 1.0.0
experimental: true
---

# Analyze Reasoning Trace

Reads the DBTL provenance manifests back out as a **reasoning** trace, not a
numbers trace. The manifests already record how each round reasoned — this skill
surfaces it in one place so you can ask "did the loop learn, and which of its
reasoning held up?" directly from the record.

Implementation: `src/microgrowagents/skills/analysis/analyze_reasoning_trace.py`
(a thin wrapper over the pure-function module
`src/microgrowagents/analysis/reasoning_trace.py`). Reads
`data/provenance/round{N}_manifest.yaml` — **no database, no network**. The
manifests are local-only; run `just build-provenance-manifest` first.

By default the trace spans **rounds 0, 1 and 2**. DBTL0 is the MP_plus design
that produced `ctrl_media` (a design-only round: one generative reasoning step,
`act:r0_mp_plus_design`, and no interpretive claims), so the trace starts where
the campaign's reasoning actually started. Pass `--rounds 1 2` for the results
rounds only.

## What it extracts

Per round:
- **Reasoning steps** — the generative activities (interpretation, recommendation,
  human judgement: `determinism` ∈ {`NONDETERMINISTIC_GENERATIVE`,
  `HUMAN_JUDGEMENT`}), each with its `dbtl_phase`, model attribution, and
  human-review decision. A model is read from two places in the round manifests
  and both are reported: the step's retrospective slot (`inferred_model`) and a
  dated language-model agent of the step (the invocation's `agent_ref` first,
  then the associated agents in order). `model_source` says which of the two
  `model_id` shows. A placeholder ("not recorded per-session") names no model.
  The count is of what the manifests record, not of what other recovery records
  may know. Deterministic/computational steps are excluded — they transform
  data, they don't reason.
- **Claims** — every `InterpretiveClaim` with its verdict
  (SUPPORTED / REFUTED / CONTESTED / SUPERSEDED), confidence, evidence,
  expert priors, falsification test, and refutation/supersession links.

Across rounds:
- **Revisions** — claims whose `supersedes` / `superseded_by` crosses a round
  boundary: where the loop overturned an earlier conclusion.

## Metrics (per round and overall)

- claim status distribution and **refutation rate** (refuted / claims that
  reached a verdict; SUPERSEDED is excluded — it means re-scoped, not wrong),
- **evidence density** (evidence items per claim),
- **falsifiable fraction** and **human-review coverage**,
- reasoning-step count and **model-attribution coverage**: steps that name a
  specific model from either place, with the count from each
  (`n_model_attributed`, `n_model_from_agent_record`,
  `n_model_from_retrospective_slot`, `n_model_from_both`).

## Usage

```bash
# Default: rounds 0, 1 and 2 from data/provenance, markdown to stdout
analyze-reasoning-trace

# Write the structured trace + narrative to a directory
analyze-reasoning-trace --rounds 0 1 2 --output_dir outputs/reasoning_trace

# Results rounds only, excluding the DBTL0 design round
analyze-reasoning-trace --rounds 1 2
```

Outputs when `output_dir` is given: `reasoning_trace.json` (structured trace +
metrics) and `reasoning_trace.md` (human-readable narrative).

## Why experimental

Held back from the manuscript's validated capability set: it is a post-release
analysis tool, not a capability exercised to produce documented v1.0.0 results.
See `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`.
