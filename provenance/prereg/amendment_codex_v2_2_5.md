# Codex retained-reasoning continuation audit amendment

Registration: `agentic-prereg-codex-v2.2.5`, authored 2026-09-14 for
[#875](https://github.com/CultureBotAI/MicroGrowAgents/issues/875) and adversarial
review finding [#876](https://github.com/CultureBotAI/MicroGrowAgents/issues/876).
Publish a new immutable tag after review and validation; preserve earlier tags.

## Observed client continuation

The v2.2.4 cohort deposited 25 attempts. Its primary historical replacement
completed, followed by two valid fault trials. The next secondary historical
attempt, `5bc07b7a-0e27-4d7c-88e2-cec92eb6c29f`, returned its final answer but was
classified INVALID_TRACE because one provider stream did not complete.

The retained dispatch contains 16 inference requests and 15 completed native
usage records. The failed request received one complete encrypted reasoning item
before a WebSocket receive reset. That exact item occurs once in native history.
The immediate completed continuation expands to the original 37 input items plus
the retained reasoning item; all request metadata is unchanged. All 24 admitted
evidence calls and the final answer are retained. Two fully reported failed code
cells remain visible under the earlier terminal-result audit rule.

This is a received continuation. It is not the earlier pre-send case, an identical
request, or proof that the failed provider request used zero tokens. Its complete
reasoning item is observed; its provider usage and completed response identifier
are unreported.

## Pinned client behavior and audit rule

The [source verification](client_reasoning_source_codex_v2_2_5.json) records four
files fetched from the official `openai/codex` `rust-v0.154.0` tag and checked
against the retained local bytes. The client records completed output items even
if a later stream event fails. The trace failure payload retains those items.
The sampling retry reconstructs input from the recorded conversation history.

The auditor separately proves this narrow recovery class. It requires the exact
observed receive-reset error; explicitly absent response/upstream identifiers and
unreported token usage; nonempty encrypted reasoning with empty summaries; fresh, unique item IDs; exact
ordered native-history matches between the surrounding completed usage records;
and the immediate uniquely completed continuation. Its expanded input must equal
the failed request plus only those retained items, with identical other metadata.

Cancellation, missing or changed payloads, other output types, stale or duplicate
reasoning, changed instructions/tools/models, intervening events, unknown parents
and incomplete continuations remain failures. Existing model, tool, native/CLI,
child-delivery, deadline and evidence-budget checks remain in force. The failed
inference remains in the trace; this does not turn it into a completed provider
request or reconstruct an unobserved item.

## Preserved originals and separate projection

The [carry-forward inventory](carry_forward_codex_v2_2_5.json) pins all 25 original
records, their cohorts/commits and the complete ledger prefix. Only the named
historical attempt is newly eligible for re-certification. Its original
INVALID_TRACE status, errors, answer and native artifacts remain unchanged.

The old rejected certification did not emit a historical decision projection.
The amendment separately pins a projection under `audit_amendments/875/` and
recomputes it from the original answer using the unchanged extractor. It is never
inserted into the original session. Earlier pre-send and terminal-cell corrections
retain their allowlists and pins.

The host-interrupted attempt remains excluded. Its already completed replacement
retains the original v2.2.4 registration label; this amendment does not renew that
single-attempt exception or authorize another replacement.

## Usage accounting and scope

Review #876 requires the usage-gap counter to include inference requests lacking
a completed response/usage join, including recovered failed sends. The counter
does not infer token quantities or charges. The corrected historical attempt has
one such gap; the provisionally valid coordinator traces together have two.

Scored dispatch metrics explicitly identify their coordinator scope. Each L3
specialist retains its own native audit, inference events and usage records.
Coordinator counters are not a complete L3 cost account. Missing provider usage
must remain unreported; it cannot be filled with zero or a guessed amount.

## Unchanged specification and activation

Models, effort, evidence, historical fidelity labels, prospective specialist
roles, prompts, schemas, tool treatment, sampling, 1,200-second/24-call budgets and
scientific scoring remain unchanged. No experimental model is called for this
correction, and no Anthropic call is made. All earlier excluded cohorts stay
excluded.

The [pre-freeze audit](audit_validation_codex_v2_2_5.json) discloses its temporary
carry-forward path substitution. It verifies all 25 original artifact sets and
the separate projection: original statuses are 21 VALID and four INVALID_TRACE;
effective statuses are 24 VALID and one excluded interruption. This is 8 ladder,
7 fault and 9 historical slots, with 186 of the required 210 slots missing.

After publication, activate the actual tag in the existing execution directory,
verify the default configuration without overrides, audit all 25 attempts and
their projection/replacement joins, and seal a new score snapshot before resuming
the single Codex launcher under `caffeinate -i`. Do not relocate the absolute
catalog paths. Complete coverage, scoring and provenance registration remain
required for #731.
