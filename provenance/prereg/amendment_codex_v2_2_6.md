# Codex receive-recovery and host audit-gate amendment

Registration: `agentic-prereg-codex-v2.2.6`, authored 2026-09-14 for
[#882](https://github.com/CultureBotAI/MicroGrowAgents/issues/882) and adversarial
self-review finding [#883](https://github.com/CultureBotAI/MicroGrowAgents/issues/883).
Publish a new immutable tag after validation and review; preserve every earlier tag.
Further self-review finding [#886](https://github.com/CultureBotAI/MicroGrowAgents/issues/886)
requires complete session-directory accounting before a restart or final registration.

## Observed interruption

The v2.2.5 account stopped after 66 deposited attempts. Original statuses are
61 VALID and five INVALID_TRACE; the three previously registered audit corrections
yield 64 effective valid slots and two excluded attempts. Coverage is 11 ladder,
38 fault and 15 historical slots; 146 of the required 210 slots remain missing.

L3 fault attempt `ecc2ad66-7fe9-4323-a1fb-8a10aa60b6f5` received its evidence
specialist result. Its genome specialist completed a native retry after a receive
reset, but the auditor rejected the failed inference's missing completion. The
coordinator requested the audit specialist. The host rejected that request because
the genome record was INVALID_TRACE, leaving only two child directories. The
parent's exclusion is correct: later child certification cannot supply a missing
third specialist or restore the original three-role treatment.

The unchanged genome retry has five input items. The sole request difference is
the already excluded `x-codex-ws-stream-request-start-ms` timestamp. The failed
request has an explicit null partial-response reference and null upstream ID;
its adjacent retry completes with an exact native output/usage join. The child
has five inference requests and four completed usage records. Failed-request
provider usage remains unreported; the counter is not a token estimate.

## Pinned client semantics and strict proof

The [official-release source receipt](client_reasoning_source_codex_v2_2_5.json)
pins Codex `rust-v0.154.0`. In `rollout-trace/src/inference.rs`, `record_failed`
uses a null partial reference when no completed output items were retained, but
also when its best-effort payload write fails. Null alone therefore proves
neither empty output nor zero server processing. `core/src/client.rs` retains
completed output items before forwarding them, and `core/src/session/turn.rs`
builds a retry from conversation history.

The new auditor admits only the exact observed receive-reset error with explicit
null partial/upstream fields; adjacent failed-request, failure and retry events;
one uniquely completed retry; and identical expanded requests under the existing
comparison rule. All four inference events must share one explicit native turn
and ordered wall timestamps. The native window must contain exactly the retry's
complete, ordered, uniquely identified output items and one matching usage join.
Only the supported accounting/item-completion event forms are admitted alongside
those items. Missing times, context events, changed turns or inputs, unknown
parents, duplicate identities, partial references and incomplete retries fail.

This proof establishes unchanged retained context, not an absence of server-side
work or uncompleted stream fragments. It has its own
`dispatch_empty_receive_recoveries` counter and preserves the failed inference
in `dispatch_unreported_usage_inferences`. Pre-send and retained-reasoning
recoveries remain separate. Existing model, tool-surface, complete-artifact,
native/CLI, deadline, budget and specialist checks remain in force.

## One fresh replacement; no parent re-certification

The [carry-forward inventory](carry_forward_codex_v2_2_6.json) pins all 66 original
records and the complete ledger prefix. No additional whole trial is re-certified.
The original L3 failure, answer and child records remain unchanged and excluded.

The new `l3_audit_gate` exception applies only to the named trial. A separately
pinned witness joins both original child records to the three ordered delegation
requests, exact server receipt hashes and the host prerequisite rejection. The
current native audit must certify both child results, prove exactly one empty
receive recovery in the genome child, and verify the parent trace, distinct child
identities, original outcomes, shared deadline and evidence-call accounting.

Only after this proof and tag activation may the launcher create one fresh
replacement for that slot. Original root prompt/system bytes and canonical schema
must match before launch. No partial answer, result feedback, diagnostic text or
old conversation is supplied. Child delegations are generated in the new run;
this is a labeled replacement, not a reconstruction of missing historical output.
The exception permits one attempt, including a schema-invalid replacement; no
second replacement or extra schema retry is granted. Both attempts remain visible.

Review #886 closes the interruption window before a result reaches the ledger.
Under the launcher lock, every session directory must join one registered run
before another is created. Empty preparations, STARTED records and completed
sessions whose ledger append was interrupted stop the launcher for reconciliation.
The guard includes hidden directories, rejects missing or foreign registered paths,
and preserves every artifact. The final provenance registrar also requires this
accounting. Read-only progress remains usable while a registered launcher owns
an active session; it cannot authorize a new attempt or omit an orphan from final
registration. The retained 66-directory account passes this guard.

The earlier host-sleep exception remains separately registered under v2.2.4.
Its valid replacement already consumed that exception; this amendment does not
renew it. Other slots retain their existing stopping and schema-retry rules.

## Interpretation and activation

Models, effort, evidence, historical fidelity labels, prospective specialist roles,
prompts, schemas, tool treatment, sampling, 1,200-second/24-call budgets and frozen
scientific scoring are unchanged. PR #880's separate fault-interpretation
diagnostic was introduced after inspecting responses and remains post-hoc even
when its source is included in this new inventory. It does not alter the original
rubric or replace full-response contradiction review.

The [pre-freeze audit](audit_validation_codex_v2_2_6.json) discloses its temporary
carry-forward path substitution and verifies the 66 original artifact sets without
model calls. Valid coordinator traces contain three missing completed usage joins.
The excluded genome child has its own additional unreported join. Coordinator
metrics do not represent complete L3 cost; specialist records remain separate.

After publication, activate the actual tag in the existing frozen execution
directory, verify the actual default configuration without overrides, re-audit
the full account and exact replacement input, and seal a new incomplete score
snapshot. Only then resume one Codex launcher under the temporary idle-sleep
assertion. Keep the original absolute catalog paths. No Anthropic call is made.
Complete coverage, sealed scoring, interpretation review and provenance
registration remain required for #731.
