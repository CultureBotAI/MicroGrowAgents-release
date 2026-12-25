# Codex receive-chain audit amendment

Registration: `agentic-prereg-codex-v2.2.8`, authored 2026-09-14 for
[#904](https://github.com/CultureBotAI/MicroGrowAgents/issues/904) and adversarial
self-review [#905](https://github.com/CultureBotAI/MicroGrowAgents/issues/905) and
[#907](https://github.com/CultureBotAI/MicroGrowAgents/issues/907).
Preserve earlier tags. Publish the reviewed immutable tag before any further
experimental model call.

## Observed audit failure

The v2.2.7 account stopped after 184 deposited attempts: 177 recorded VALID and
seven INVALID_TRACE. Four earlier audit recertifications yield 181 effective
valid slots; the two registered infrastructure exclusions and the new audit
failure remain excluded at that point.

Historical L2 attempt `8b0b09b4-e874-4574-9877-91749cdbafaf` received complete opaque
reasoning items before a connection reset. The client retained those exact items
in its next request. That request encountered another reset; its unchanged retry
completed with the retained final answer within the original deadline. All three
requests belong to the same root turn. No external repair prompt or new trial was
introduced.

The earlier audit required the immediate retry to complete, so it could not
compose the two recovery proofs. It also required native output to be flushed
before the independent dispatch completion timestamp, and treated the CLI's
reconnect notice as terminal despite its later completed answer.

## Required proof and review correction

Every failed inference retains a unique start and terminal event. Adjacent
recovery links are composed backward only after the later link has passed its
own complete proof and reached a completed inference. Composed links require
one timed turn, unchanged request controls and complete retained parent history.
The received opaque reasoning must match the native record and the immediate
continuation exactly. An unchanged receive retry must have no unretained native
context and must exactly match the completed response's unique output identities.

Independent native output may be flushed after the dispatch completion event,
but must precede its uniquely joined native usage record. The audit still rejects
missing or duplicate usage, altered output, out-of-order native records and
extra context. A missing provider usage report remains unknown, never zero.

Only the exact Codex 0.154.0 reconnect notice can be recognized, and only after
the independent dispatch audit proves its consecutive receive failures. Unknown
retry numbers, duplicate or unrelated notices, terminal errors and incomplete
traces fail. Self-review #905 additionally requires every accepted notice to
precede the unique final CLI answer inside the completed turn. Accepted notices
remain in `runtime_diagnostics` and `dispatch_reconnect_diagnostics`.
Self-review #907 binds the no-argument launcher to this same registration and
checks its actual configuration inventory membership.

## Immutable account and scope

The [carry-forward inventory](carry_forward_codex_v2_2_8.json) pins all 184 original
records and the full ledger prefix. Its named `recertify_reconnect_chain` entry
requires the original historical L2 failure signature, both proved receive
recoveries, two unreported inference-usage joins, and one proved CLI notice.
Complete native, tool, output-schema and original-artifact checks remain required.
The historical decision projection is derived from the unchanged retained answer
using the unchanged extraction rules, stored outside the original session and
separately pinned. Original recorded status, errors, model output and artifacts
are preserved. No model is called to repair this attempt.

The [pre-freeze validation](audit_validation_codex_v2_2_8.json) discloses the
temporary local carry-forward path used for the read-only audit. All 184 session
directories and original artifact sets reconcile. The proposed correction yields
182 valid slots: 35 ladder, 102 fault and 45 historical, leaving 28 of 210 slots.
This remains incomplete execution evidence.

Both earlier infrastructure exceptions remain consumed by their retained valid
replacements. This amendment adds no replacement or retry allowance. Models,
evidence, prompts, fidelity labels, specialist roles, schemas, tool treatment,
sampling, the shared 1,200-second deadline, the 24-call shared evidence budget
and scientific scoring are unchanged. Coordinator usage counters do not measure
total specialist cost.

The separate unit-compatibility blocker
[#896](https://github.com/CultureBotAI/MicroGrowAgents/issues/896) remains open.
Completing execution cannot turn its missing mandatory measurements into claim
support. All post-hoc diagnostics retain their separate labels and limitations.

## Activation

After publishing the reviewed tag, activate it in the preserved execution
directory. Verify the actual configuration without overrides, re-audit all 184
attempts, verify unchanged inputs and consumed replacements, and seal a new
incomplete score snapshot before resuming one Codex launcher. Preserve absolute
runtime references and the cohort lock. No Anthropic calls are permitted.
Full coverage, sealed final scoring, fault interpretation review, historical
fidelity reporting and provenance registration remain required. This amendment
does not complete #731 or authorize the separate #896 follow-up cohort.
