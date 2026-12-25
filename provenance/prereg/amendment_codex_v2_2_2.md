# Equivalent pre-send recovery audit correction for #864

This amendment changes trace certification after partial execution. Freeze it as
`agentic-prereg-codex-v2.2.2` before further model calls. It does not change the
evidence, prompts, models, settings, tools, three-specialist treatment, sampling,
order, budgets, schemas, scoring or decision rules.

The v2.2.1 ledger contains four VALID attempts and one INVALID_TRACE attempt. The
coordinator in `59f83a12-980c-45e5-bf74-7bd68f475361` completed with its three valid
specialists. The original auditor rejected an internal WebSocket send failure,
although the immediately following retry completed. The failed event has no
upstream request identity and no partial response. Its error identifies a
normally closed connection at the send boundary. This correction was developed
using the retained trace after the response existed; it is an audit amendment,
not a claim that its parser was frozen before that response.

## Narrow certification rule

The failed request must have a unique start and terminal event. It must match the
pinned client's specific pre-send normal-close error, explicitly lack both an
upstream identity and a partial response, and be immediately followed by the
retry request. The retry must itself have a unique completed lifecycle. A full
retry can replace an incremental request only when its complete input reconstructs
from locally retained predecessor requests and completed response items.

Comparison retains all request fields except the WebSocket request-start timestamp.
Item comparison follows the pinned client's exclusion of internal message
metadata and treats absent versus empty reasoning content as the same serialized
empty value. It retains encrypted content, nonempty content, tool declarations,
model settings and all actual messages/results. Unknown predecessors, changed
inputs, partial output, receive failures, cancellations, intervening events and
incomplete retries still fail. The normal model/native usage, tool dispatch,
source, output and child-session audits must all pass. Recovery counts remain
visible; failed transport events are never removed from their trace.

Pinned source references are Codex `rust-v0.154.0`:

- `codex-rs/codex-api/src/endpoint/responses_websocket.rs`, `send_websocket_request`
- `codex-rs/core/src/client.rs`, `get_incremental_items` and
  `response_items_equal_ignoring_internal_metadata`
- `codex-rs/protocol/src/models.rs`, `ResponseItem` serialization

These source paths explain transport and representation; the retained request
comparison provides the evidence for each accepted recovery.

## Original and effective records

[carry_forward_codex_v2_2_2.json](carry_forward_codex_v2_2_2.json) pins all five
original records by canonical hash, cohort and commit, and pins the original byte
prefix of the append-only ledger. Only the identified L3 attempt is eligible for
re-certification, only with its exact original pair of trace errors, successful
exit, and a complete successful audit including at least one proved recovery.
Its original answer, schema and model-call log must already be artifact-pinned.
Adversarial review finding [#865](https://github.com/CultureBotAI/MicroGrowAgents/issues/865)
also requires the inventory to cover the exact retained file set. The producer
and re-auditor use the same rule: exclude the root record and the prepared
`evidence/` mount, while retaining every other session file. A missing entry,
unexpected file or changed checksum fails the audit.

The launcher, scorer and registrar use one audited view with original status,
effective status, original trace errors, recovery count and audit revision. They do not rewrite a record, replace an
answer, give feedback, rerun a completed trial or allocate a new run identity for
this correction. Re-certified output paths point to the original deposited
files. Other failures stay excluded.

Continue the same append-only `outputs/agentic_program_codex_v2_2_1` ledger after
the new tag. The directory retains its historical name; future records use the
v2.2.2 cohort and commit. Preserve a snapshot of the original prefix before
continuing. Four previously valid slots and the one eligible audited slot may
fill their existing identities; all remaining slots are still required. Earlier
v2 and v2.1 attempts remain excluded under their existing dispositions. This
amendment grants no other retry. The OpenAI/Codex payload approval remains in
force and no Anthropic calls are authorized.
