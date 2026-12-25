# Reported script-error audit correction for #869

Freeze this audit correction as `agentic-prereg-codex-v2.2.3` before further model
calls. It preserves the evidence, prompts, models, settings, tool capabilities,
three-specialist treatment, sampling, order, budgets, schemas, scoring and decision
rules. It changes certification of a fully reported computation error, not the
computation's outcome.

The stopped ledger contains 15 attempts: 13 originally VALID, the previously
re-certified pre-send failure from #864, and the newly rejected historical trial
`69a4074e-d422-40b0-8ebf-3d8612a138f1`. Its coordinator completed with exit code
zero. A local table join raised a JavaScript TypeError; the client retained its
partial output and exact error, and the model subsequently inspected the
unmatched rows and continued in the same session. Its original sole trace error
is `code cell lacks a unique completed lifecycle`.

## Trace completeness and computation outcome

Pinned Codex CLI 0.154.0 distinguishes a terminal `RuntimeResponse::Result` with
an `error_text` from a yielded or terminated cell. The former is recorded with
status `failed`, although its lifecycle and result are complete. The prior
auditor required `completed` for every cell, conflating these two dimensions.
The failed computation remains visible in its original trace and the new
`dispatch_failed_cells` count. A VALID audit does not assert a successful
computation or a correct scientific answer.

The narrow correction requires one start, one directly failed initial response
and one failed terminal response, in order. Initial and terminal payloads must
match and contain a Result for the same cell, text-only partial outputs and a
nonempty error. Exactly one matching native exec receipt must occur after its
request and before the final answer. It must preserve every partial output and
the exact `Script error` item. Only the pinned client's precisely formatted
optional failure/timing header is treated as presentation metadata.

Yielded initial responses, termination, missing or duplicate lifecycle events,
changed output/error receipts and incomplete model/tool joins remain rejected.
Unregistered operations remain rejected even inside an otherwise fully reported
failed cell. All existing model identity, tool treatment, root deadline, shared
evidence budget, output-schema and child-session audits still apply. This
correction was developed from a retained outcome after execution; it is not a
claim that the parser was frozen before that outcome.

Adversarial finding [#870](https://github.com/CultureBotAI/MicroGrowAgents/issues/870)
also requires the runtime's historical tool-availability flag to match the
registered phase. Checking only tools that were called could miss a different
available interface. All 15 original records already satisfy this check.

The client semantics are defined in Codex `rust-v0.154.0`:

- `codex-rs/rollout-trace/src/code_cell.rs`, `code_cell_status_for_runtime_response`
- `codex-rs/core/src/tools/code_mode/mod.rs`, `handle_runtime_response` and
  `prepend_script_status`

## Preserved records and separate derived projection

[carry_forward_codex_v2_2_3.json](carry_forward_codex_v2_2_3.json) pins every original
record and the stopped ledger byte prefix. The earlier #864 allowlist remains
unchanged. Only the named historical attempt may use the new cell-error
re-certification, with its exact original error, successful exit and complete
re-audit including a proved reported error. All original session files and raw
records remain unchanged. No response is replaced, no session is retried and no
feedback is supplied.

Because the original trace rejection preceded historical decision extraction,
the missing projection is derived separately under
`outputs/agentic_program_codex_v2_2_1/audit_amendments/869/`. The carry-forward entry
pins that file. Every re-audit recomputes its content from the original answer
using the already registered `extract_historical_decisions` function and frozen
molar masses. Its path must stay within the cohort's amendment directory; a
changed hash or changed content fails. The effective view adds this derived
artifact and its decision path without modifying the original artifact inventory.
Scored audit snapshots retain the original errors, reported-cell count and
separate derived-artifact pins.

The launcher, scorer and registrar use that same audited view. Continue the
existing append-only ledger after the new tag, keeping its historical directory
name. Earlier provider/tool-treatment cohorts remain excluded. This amendment
grants no other retry or reclassification. The OpenAI/Codex payload approval
remains in force; no Anthropic calls are authorized. Missing required study
coverage still prevents a complete program decision.
