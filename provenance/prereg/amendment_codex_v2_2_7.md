# Codex specialist-delivery audit amendment

Registration: `agentic-prereg-codex-v2.2.7`, authored 2026-09-14 for
[#887](https://github.com/CultureBotAI/MicroGrowAgents/issues/887) and adversarial
self-review [#888](https://github.com/CultureBotAI/MicroGrowAgents/issues/888).
Preserve every earlier tag. Publish the new immutable tag after validation and
review, before any further experimental model call.

## Observed audit failure

The v2.2.6 account stopped after 93 deposited attempts: 87 recorded VALID and six
INVALID_TRACE. The three earlier registered audit corrections yield 90 effective
valid slots, with three excluded attempts. Coverage before this correction is
17 ladder, 53 fault and 20 historical slots.

L3 ladder attempt `4a5f8473-a0fa-4b71-b0c7-8f7bef1bb680` completed its evidence
and genome specialists. The coordinator then submitted an audit request above
the server's registered 30,000-character task limit. The server returned its
explicit task-bound error before creating a child directory or invoking a model.
The coordinator shortened the request and successfully completed the audit
specialist and final response in the same root session.

The original completion auditor counted the rejected MCP request as a specialist
completion. It therefore reported an unverified delivery and incorrect role count,
although the retained account contains exactly three valid child sessions. The
rejected request remains visible in native, CLI and server records. It is neither
a failed child session nor a fresh trial retry.

## Required proof and adversarial review

Only the exact task-bound error paired with a string above the registered maximum
is recognized. Its registered role, argument shape, unique start/completion
identity, failed transport status, failed server receipt and request/result hashes
must agree. The receipt must precede both the eventual child's recorded start and
native session creation. A later successful delivery for that role is required.
Missing, ambiguous or contradictory proof fails; other delegation errors retain
their existing invalid status.

Self-review #888 adds successful transport and receipt checks for all three child
deliveries. RPC identities must be unique; each delivered result must match a
successful server receipt, the child thread and answer, and a timestamp after
child completion. The audit child cannot launch before the evidence and genome
children finish. Existing complete-artifact, native/CLI, tool-surface, output,
distinct-child, role-order, deadline and shared-budget requirements remain in force.
New L3 certifications record `delegation_argument_rejections` separately. This
counter does not replace evidence-call or provider-usage accounting. Non-L3
certification shapes remain unchanged so earlier pinned interruption witnesses
continue to verify byte-for-byte.

## Immutable account and scope

The [carry-forward inventory](carry_forward_codex_v2_2_7.json) pins all 93 original
records and the complete ledger prefix. Its explicit
`recertify_delegation_rejection` entry permits only the named unchanged ladder
attempt to become effectively VALID after full native, specialist and schema
validation. The original recorded status, errors and artifacts are retained.
No response is edited, no historical projection is reconstructed, and no model
is called to repair this attempt.

The [pre-freeze verification](audit_validation_codex_v2_2_7.json) discloses the
temporary local carry-forward path used for read-only validation. It verifies
all original artifact sets and all 93 session-directory joins. The proposed
correction yields 91 valid slots: 18 ladder, 53 fault and 20 historical, with
119 of the required 210 slots still missing. This is incomplete evidence.

Both earlier infrastructure exceptions are consumed by their separately retained
valid replacements. Their original interrupted attempts remain excluded. This
amendment adds no replacement, renews no exception and changes no stopping or
schema-retry rule. Earlier audit corrections and separately pinned historical
projections remain in force.

Models, evidence, prompts, fidelity labels, specialist roles, schemas, tool
treatment, sampling, 1,200-second deadline, 24-call shared evidence budget and
scientific scoring are unchanged. The separate post-hoc fault interpretation
diagnostic remains post-hoc and cannot replace the frozen rubric or full-response
semantic review. Provider usage gaps remain explicit; coordinator counters do
not represent total L3 cost.

## Activation

After publishing the reviewed tag, activate it in the preserved execution
directory and verify the actual configuration without overrides. Re-audit all
93 attempts, verify the consumed exceptions and unchanged input bundles, and seal
a new incomplete score snapshot before resuming one Codex launcher. Keep original
absolute catalog paths and the cohort lock. No Anthropic calls are permitted.
Full coverage, final sealed scoring, interpretation review and provenance
registration remain required before completing #731.
