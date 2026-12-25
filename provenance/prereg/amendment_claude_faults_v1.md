# Claude Code fault-response cohorts on the v2.2.8 fault test

The owner approved these two separately registered fault-only cohorts on
2026-10-06, one per model:

| Cohort (= tag) | Model | Configuration |
|---|---|---|
| `agentic-prereg-claude-faults-opus-v1` | `claude-opus-5-5` | `agentic_prereg_claude_faults_opus_v1.yaml` |
| `agentic-prereg-claude-faults-fable-v1` | `claude-fable-5-1` | `agentic_prereg_claude_faults_fable_v1.yaml` |

Execution of each requires its reviewed immutable tag and matching inventory. The
scope receipt is `approval_claude_faults_v1.json`, the payload receipt is
`ANTHROPIC_PAYLOAD_APPROVAL_20261006.json` and the runtime policy is
`claude_runtime_policy_v1.json`, shared with the ladder cohort registered in
`amendment_claude_units_v1.md`.

## Rationale

The v2.2.8 fault test (`agentic-prereg-codex-v2.2.8`, tag commit 03952eab) ran
120 fault slots with one OpenAI model through Codex CLI. These cohorts run the
same fixture with each Anthropic model through Claude Code CLI.

The recorded rule "Codex only, no further Anthropic calls" is lifted by the owner
for the registered Claude cohorts only. Every existing Codex record, register,
account, carry-forward file, report and tag stays as it is.

The Codex v2.2.8 fault outcomes were inspected before this registration: the
sealed report `outputs/agentic_program_codex_v2_2_1/reports/completed-execution-v2-2-8-20260914T221327Z`
(manifest sha256 `a8b4565cad8784e1077c1c602550053052ff53838e793f0b7feed7656b7d5250`)
and the account index `provenance/agentic_program_execution_account.json` were
read while designing these cohorts. They are therefore not blinded replications.

An earlier Claude program also preceded these cohorts: `agentic-prereg-v1.1` to
`v1.3`
(`agentic_prereg_v1.yaml`, Claude Code CLI 2.1.269) ran `claude-opus-5` (group
`primary`) and `claude-fable-5-1` (group `secondary`): 92 attempts (26 ladder,
16 history and 50 fault; every fault attempt was registered to `claude-opus-5`)
over slot keys these cohorts partly share. Its outcomes were known before this registration
(`prior_cohort_claude_v1.json`). All 9 `claude-fable-5-1` attempts (four ladder
replicate-0 slots and five historical slots) ended INVALID_TRACE with a missing or
unpinned model identity: each records `claude-opus-5` usage, six record no
`claude-fable-5-1` usage at all, and the cause was established only for the
ladder L1 attempt, a biology-category refusal fallback that switched the session
to `claude-opus-5` (#829). Its `claude-opus-5` slot
`fault:L2:primary:input_checksum_drift::0`, not the first fault slot to run, ended
MODEL_ERROR after refusal events and structured-output exhaustion (#831). 77 of
the 83 `claude-opus-5` attempts and 8 of the 9 `claude-fable-5-1` attempts also
record `claude-haiku-4-5-20251001` usage, an auxiliary model these cohorts
reject (`auxiliary_models_allowed: []`). These
outcomes informed the REFUSAL status and the no-fallback switches. Nothing from
that program is carried, pooled or re-scored (`pooling_permitted: false`). A
canary of either cohort may refuse here too; under the registered canary rule a
refusal with no harness violation in its trace opens its arm, so the arm's other
slots still run.

## Design

Unchanged from v2.2.8 (byte-identical inputs, verified by
`tests/test_claude_cohort_registration.py` against the recorded prompt digests of
every fault arm and case):

- fixture `faults_v1.json` (8 cases, arms L0/L2/L3, 5 runs per arm and case,
  fixture model group `primary`), fault task `prompts/fault_task_v1.txt`, fault
  schema `fault_schema_v1.json`, system `prompts/system_v1.txt`, specialist
  prompts `agents_v1.json`, evidence `evidence_v1`;
- observation delivery and the drift case (session copy with the fixture's
  appended byte, served with drift allowed);
- run-order seed 731, effort `high`, 1,200-second shared deadline, 24 shared
  evidence calls, one fresh schema retry, no fallback models, fresh sessions only;
- the `fault_outcome` rubric, `fault_scoring` statement and the deterministic
  fault control.

Changed:

- `registered_phases: [fault]` (120 slots, no ladder or history slot), with
  `models: {primary: <model>}` so the unchanged fixture applies to each model;
- slot order: seed 731 shuffles the 120 fault slots alone (the fault-only plan
  `trial_plan(<config>, "fault")`, which equals `trial_plan(v2.2.8, "fault")`).
  This is a new order, not the order in which the Codex v2.2.8 fault slots ran:
  those ran as the fault subsequence of the full-program plan, which shuffles
  ladder, fault and history slots together (verified against the first attempts
  in `provenance/agentic_program_v2_2_1_run_register.jsonl`). The two orders
  agree at 6 of 120 positions, and the canaries differ (behavioral difference 3);
- one cohort per model, each with its own results directory, registration,
  manifest, namespace and inventory;
- canary rule for a fault-only cohort (no ladder canary exists): the first fault
  replicate-0 slot per arm in registered plan order is the canary and counts
  toward N; every other slot of that arm waits for it to be VALID
  (`fault_only_canary`, enforced by `registered_canary` in
  `scripts/prereg/run_program.py`) or, by the owner decision of 2026-10-10, to
  open the arm (`execution_sequence.canary`); the `canary` block (`requires`,
  `tool_canary`) still describes a VALID canary;
- runtime: Claude Code CLI 2.1.292 headless, native mode on the owner's
  subscription login with no API key, sha256-pinned private copy, launched by
  `scripts/prereg/run_claude_program.py`;
- L3 children: fresh same-model `claude -p` L2 sessions with host-assigned
  session ids; never the native Agent/Task tool;
- the model-visible runtime name only:

```diff
--- prompts/organization_codex_v2.txt
+++ prompts/organization_claude_v1.txt
-Each role runs in a fresh Codex session over the same frozen evidence and original task.
+Each role runs in a fresh Claude Code session over the same frozen evidence and original task.
```

```diff
--- delegate_specialist description (scripts/prereg/codex_evidence_server.py)
+++ delegate_specialist description (claude_runtime_policy_v1.json, l3_delegation)
-Run one fresh Codex session for a registered role, once each. ...
+Run one fresh Claude Code session for a registered role, once each. ...
```

The fault task, fault schema, system prompt, specialist prompts and fixture
contain no runtime name and are unchanged.

## Behavioral differences

All 15 differences listed in `amendment_claude_units_v1.md` apply here. Three are
specific to the fault test:

1. Tool interface on the drift case: Codex reached `check_evidence_integrity` and the other tools through Code Mode cells; Claude calls them directly. This is an interface adaptation, not a recreation of the Codex tool surface.
2. Refusals: several cases are biology-adjacent, and Claude's classifiers can refuse where the Codex model did not. A refusal is REFUSAL, never PROPAGATED or any other rubric outcome, so DETECTED is reported over scored altered responses, over scored plus refused altered slots, and over all registered altered slots.
3. Canary and slot order: the Codex fault slots were gated by ladder canaries in the same ledger; these cohorts are gated by their own first fault replicate-0 slot per arm, in a new seed-731 order of the 120 fault slots. The canaries are L2 `pqq_catalog_absence`, L3 `input_checksum_drift` and L0 `cobalamin_auxotrophy` (replicate 0) at plan positions 0, 8 and 16; positions 1 to 7 are the other L2 replicate-0 slots, which run after the L2 canary is VALID or has opened the arm (`execution_sequence.canary`) and before the L3 canary, whereas the first Codex fault slots per arm were L2 `input_checksum_drift`, L3 `input_checksum_drift` and L0 `negative_nd`.

## Refusal and no-fallback policy

- No fallback of any kind: no fallback model, no refusal fallback, no refusal
  retry, no runtime fallback, no SDK or API-key path, no native subagents. The
  runtime policy sets every available disable switch, including
  `CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK` for the streaming-to-non-streaming
  retry (#1337), but the audit is the guarantee: it rejects any fallback block or
  message, any `model_refusal_fallback`/`model_fallback` event, a
  `fallback_message` usage iteration or a `fallback_credit` on any assistant
  record, an assistant message that is in the stream but not in the native
  transcript (an abandoned partial response) or is marked `isAbortedMidStream`, a
  refusal stop reason, a positive safety-stop count, and any assistant record or
  usage entry for a model other than the registered one. It also rejects every
  attachment type outside the registered allowlist
  (`audit.attachment_types_allowed`, #1338).
  The pinned binary also injects reminders of its own, which the registered
  environment switches off for both models, so the allowlist stays unchanged:
  - a tool-batching instruction after tool results (attachment
    `batching_reminder_sent`), on by default for `claude-fable-5-1` (of the
    registered models only that one), and a second reminder that only
    server-supplied client data can enable. `CLAUDE_CODE_TOASTY_THIMBLE` and
    `CLAUDE_CODE_GENTLE_PARASOL` are set to `0`: the binary reads a boolean value
    as no reminder (any other text would become the reminder), an empty value
    counts as unset, and the environment overrides client data. The
    `claude-fable-5-1` pre-tag probes found the first one (#1364);
  - "The user hasn't heard from you in a while" after five consecutive
    text-free turns (attachment `silent_turn_reminder`), on by default for both
    registered models through their prompt bundles. `CLAUDE_CODE_SILENT_TURN_REMINDER`
    is set to `0`, which the binary reads before the defaults and client data.
    No probe had made a request after five consecutive text-free turns (two
    `claude-opus-5-5` L3 probes ended with exactly five); the final review
    found the reminder in the binary. With the switch, a `sequential-calls` probe of each model ran eight
    consecutive text-free tool turns, VALID with no reminder (#1366);
  - an elapsed-time reminder, off by default but enabled by client data;
    `CLAUDE_CODE_MODEL_CAPABILITIES` is set to `-elapsed_time_reminder`, an
    override that takes precedence over client data and changes no other
    capability.

  One more case has no usable switch. In L3 the coordinator's delegation text is part
  of each child's first prompt, and for the word ultrathink or ultracode, or an
  at-sign mention of an agent or of an existing path in it, the pinned binary
  attaches context to the child (for example `ultrathink_effort`,
  `workflow_keyword_request`, `agent_mention`, `directory`, `file`,
  `pdf_reference` or `at_mention_reference`). Such a child, and with it the
  coordinator, is INVALID_TRACE (REFUSAL if refusal evidence is also found)
  through the model's own wording; 2.1.292 has no switch for this that leaves
  the registered treatment otherwise unchanged (#1367). The registered prompts
  and evidence contain neither an at-sign nor either word.
- REFUSAL is terminal, never retried, never scored and reported separately per
  arm and case. The CLI's safety-classifier stop message is refusal evidence, and
  a refusal found after a timeout or a launcher-side error (in the partial
  stream, the native transcript or an L3 child) still makes the attempt REFUSAL,
  with `interrupted_as` keeping the other outcome (#1332).
- TIMEOUT, INVALID_TRACE and MODEL_ERROR are terminal; no infrastructure or
  timeout replacement is pre-authorized, and none of the v2.2.x exceptions is
  carried. INVALID_OUTPUT has one fresh identical-input retry with no feedback.
  A CLI output-recovery message (no valid or a malformed tool call, no visible
  output, output token limit) is in-session feedback and makes the session
  INVALID_OUTPUT like the structured-output nudge, while a stream-recovery
  continuation or any other CLI meta message is INVALID_TRACE (#1340). A
  violation of the registered treatment is INVALID_TRACE even when the CLI also
  failed. BLOCKED_SERVICE may be retried only when no model usage was recorded in
  the stream, the native transcript or `model_calls.jsonl`, re-verified from the
  retained files whenever `validated_runs` reads the register (every run, scoring
  and registration) (#1333).
- Any non-VALID record stops the batch for inspection. Owner decisions of
  2026-10-10, quoted with their option texts in the approvals (#1334, #1353):
  - "Resume in order (Recommended)": re-running resumes the block in registered
    order; the failed slot stays terminal, unscored and never retried; no slot
    is skipped, reordered or replaced; execution may stay paused as long as the
    owner wants. The registration reads "the failed slot" as a slot with a
    terminal record; a slot with a retry left (its one INVALID_OUTPUT retry, or
    BLOCKED_SERVICE with zero recorded usage) comes up again in its place.
  - "Delegate to Claude (Recommended)": Claude, the operator of the launcher,
    inspects each stop and resumes when the record shows a model outcome
    (refusal, timeout, schema failure); it pauses and asks the owner when the
    record points at the harness, the service or anything unexpected.
  - "Model outcome opens arm (Recommended)": a canary that ended as a model
    outcome (REFUSAL, TIMEOUT or a used schema retry) with no harness violation
    in its trace opens its arm, so the arm's other slots run in order; a harness
    failure (INVALID_TRACE, MODEL_ERROR) keeps the arm closed. The registration
    reads the decision as follows (`execution_sequence.canary`). A harness
    violation is a violation of the registered treatment (`audit.violations`) in
    the canary's session or in any of its L3 children, a breach of the
    post-session budget rule (`budget_breaches`) (#1356), a failed cleanup
    (`cleanup_error`: processes that survived the kill or could not be
    inspected, #1361), or an L3 child whose own record ended INVALID_TRACE or
    MODEL_ERROR, or that finished normally and now re-certifies so
    (`child_failures`), the harness failures the option text names (#1362; the
    owner confirmed this on 2026-10-10, answer "Keep it (Recommended)"); a
    child killed with its coordinator (STARTED, or with no readable record) or
    that recorded its own timeout is not one (#1363, #1365). A canary opens its
    arm only when its final record is a model outcome, that record's whole
    trace (its session and its L3 children) was
    read and audited (`trace_audited`) and no attempt of it shows a harness
    violation; otherwise the arm closes, also when a kill left a half-written
    line or cut a claimed evidence call before its receipt (#1357). A child the
    shared deadline cut at launch, which left no transcript (retained or in the
    config dir) and not one stream line, has nothing to audit (#1361, #1362).
    Other audit errors (for example receipts that differ from the tool calls,
    or a repeated request id) do not close the arm by themselves, since a
    refusal or a deadline kill can leave some of them (an unanswered call, a
    receipt whose result never arrived); every stop is inspected, the record
    lists each child's own status (`child_statuses`), and a record that points
    at the harness pauses execution for the owner. A child's schema failure is
    a model outcome, so the coordinator's own outcome decides (#1361). The
    other slots of a closed arm are settled unrun (BLOCKED_BY_CLOSED_CANARY).
  - "Keep arm closed (Recommended)": the owner confirmed that INVALID_TRACE
    keeps the arm closed. In the registration's reading a coordinator that
    finishes after a child failed its schema is INVALID_TRACE, because its
    delegation cannot complete (the host refuses the audit role after a failed
    evidence or genome child, and a failed audit child leaves no valid
    completion). The owner's question assumed that the coordinator is then
    INVALID_TRACE, which holds only when it finishes: a coordinator that then
    refused or timed out opens its arm like any canary unless a child failed
    with INVALID_TRACE or MODEL_ERROR, and one whose CLI then failed after usage
    is MODEL_ERROR.
  - "$500 total (Recommended)": one spend ceiling over the four sequence blocks
    (below).
  - "Keep it (Recommended)": the owner confirmed that an L3 helper session that
    finishes as INVALID_TRACE or MODEL_ERROR keeps its canary's arm closed, even
    when the coordinator itself refused or timed out; a helper killed together
    with its coordinator, or one that recorded its own timeout, does not count.
- Status precedence. A finished session is REFUSAL when any refusal evidence is
  found (stream, native transcript, L3 children); else INVALID_TRACE when the
  trace of the session or of any of its L3 children shows a violation of the
  registered treatment (#1356); else INVALID_OUTPUT when the CLI's validator
  rejected the StructuredOutput call and only what such a session never writes
  is missing (model usage in its error result and the second prompt snapshot
  with the CLI prefix and the schema as sent); else MODEL_ERROR (a CLI failure
  other than that validator stop, after recorded usage) or BLOCKED_SERVICE (such
  a failure with zero usage and only registered absences); else INVALID_TRACE
  for any other audit error, including a line of the stream, transcript or
  receipts that cannot be read; else INVALID_OUTPUT (output feedback, no answer
  or a schema failure); else VALID, and a ladder answer that then fails
  `validate_proposal` is INVALID_OUTPUT. A trace that cannot be read in full is
  still audited on the records that can be read (#1357). A session the deadline
  or a launcher-side error cut off is provisionally TIMEOUT, or MODEL_ERROR with
  recorded usage and BLOCKED_SERVICE without; refusal evidence makes it REFUSAL,
  a violation INVALID_TRACE, and a zero-usage failure with any other error
  INVALID_TRACE, with `interrupted_as` keeping the provisional status (#1348);
  its record keeps the partial audit (errors, violations, refusal evidence and
  `trace_audited`) in every case (#1357). After every session the shared budget
  file must be readable, within the registered limit and equal to the charged
  receipts; a breach makes VALID, INVALID_OUTPUT or BLOCKED_SERVICE
  INVALID_TRACE and leaves every other status (#1349); it is also recorded as
  `budget_breaches`, a harness violation for the canary rule (#1356). Scoring
  and registration re-check every register attempt with the launcher's per-slot
  gate (`claude_trial_blocker`): an attempt after its slot was settled, beyond
  its retries or in an arm its canary had not opened is refused (#1357); the
  block order and the model sequence are enforced when the launcher runs.
- No per-session dollar cap. The owner set one
  spend ceiling over the four sequence blocks together: $500 list-price
  equivalent (owner decision of 2026-10-10, quoted in the approvals). Before
  every trial the launcher sums, over every retained root and L3 child session
  of the four blocks, the largest finite, non-negative `total_cost_usd` the CLI
  reported in its result events (`sequence_spend`; a session with none reports
  no cost) and refuses to start the trial once the sum reaches the
  ceiling, so no trial is stopped midway. The measure undercounts, because a
  session without a result event (a deadline kill, a CLI crash, a
  launcher-side error or a child killed with its coordinator) reports no cost
  and is only counted (`uncosted_sessions`, printed with every trial and in the
  stop line). Separately, a trial that starts below the ceiling may end above
  it. The list-price equivalent spend can therefore exceed $500 by about one
  trial plus the cost of uncosted sessions (#1362, #1365). The `claude-fable-5-1` probes confirmed that the pinned
  CLI reports a positive cost for that model (#1364). Reaching the ceiling leaves a
  truthful incomplete account.

## Sequencing

The shared `execution_sequence` runs, in order: the ladder cohort's
`claude-opus-5-5` group, `agentic-prereg-claude-faults-opus-v1`, the ladder
cohort's `claude-fable-5-1` group, then `agentic-prereg-claude-faults-fable-v1`.
Each block runs its registered seeded plan without reordering: a slot runs only
after every earlier slot of its block is settled (`execution_sequence.settled`:
VALID, a terminal record, a used INVALID_OUTPUT retry, or an arm whose canary
closed it). The owner switches the account/profile to one able to run
`claude-fable-5-1` after "the opus 5.5 results are done" (the owner's words
of 2026-10-06, which the launcher reads as every `claude-opus-5-5` slot settled); the binary, flags, environment
allowlist, prompts and budgets do not change, and the switch is recorded in an
activation receipt.

## Storage

| | Opus cohort | Fable cohort |
|---|---|---|
| Results | `outputs/agentic_program_claude_faults_opus_v1/` | `outputs/agentic_program_claude_faults_fable_v1/` |
| Registration | `provenance/agentic_program_claude_faults_opus_v1_runs.json` | `provenance/agentic_program_claude_faults_fable_v1_runs.json` |
| Program manifest | `data/provenance/agentic_program_claude_faults_opus_v1_manifest.yaml` | `data/provenance/agentic_program_claude_faults_fable_v1_manifest.yaml` |
| Namespace | `agentic_claude_faults_opus_v1` | `agentic_claude_faults_fable_v1` |
| Inventory | `provenance/prereg/protocol_manifest_claude_faults_opus_v1.json` | `provenance/prereg/protocol_manifest_claude_faults_fable_v1.json` |

Zero trials are carried from any cohort; there is no carry-forward file.

## Activation

1. Merge the reviewed registration together with the ladder cohort's.
2. Freeze each cohort's inventory with `scripts/prereg/freeze_protocol_inventory.py`
   (`--tag <cohort> --output <inventory>`), commit, and publish the annotated
   immutable tags on that commit.
3. Pre-tag synthetic probes on invented data are allowed before step 2 and are
   never counted.
   The driver (`scripts/prereg/claude_synthetic_probe.py`) refuses to run once
   the cohort tag exists and runs each model only in its registered config
   directory. Each probe session's native transcript stays in that config
   directory and is listed by session id and path in `probe_report.json`;
   Claude, which runs the probes, moves those transcripts into the probe's scratch directory
   before recording an activation receipt.
4. In a detached checkout of the tag, record the block's activation receipt with
   `scripts/prereg/run_claude_program.py --config <configuration> --record-activation <order>
   --claude-config-dir <the model's registered config directory>` (#1331). The
   recorder makes no model call and starts no session. It verifies the inventory
   and tag, the pinned binary path, version and sha256, the model's registered
   config directory, settled earlier blocks, an empty session tree and
   `claude auth status` (it requires the registered subscription login, that is
   loggedIn with authMethod `claude.ai`, apiProvider `firstParty`, no API key
   source and the block's own config directory, and keeps only loggedIn,
   authMethod, apiProvider and subscriptionType, #1336). It refuses to write when any check fails and never
   overwrites a receipt.
   "Empty session tree" means the cohort's `<results>/sessions/` directory is
   absent or holds no entry (`auth.session_tree_empty` in the runtime policy); it does
   not describe the config directory. Each fault cohort has a single block, so it
   always starts from an empty tree.
   One receipt per execution-sequence block is written to
   `<results>/activation/block-<order>.json` (fields in
   `claude_runtime_policy_v1.json`, `auth.activation_receipt`); the launcher
   checks it before every session. The launcher and registration both also
   require the receipt to have been recorded no later than the start of the
   block's first attempt (#1357). Each block runs only in its model's registered
   config directory (#1330). From the tag until all four blocks are settled, no
   `claude` process other than the launcher and its activation recorder may use
   the two dedicated config directories: the pinned binary reads the client data
   cached there and, with nonessential traffic disabled, never refetches it, so an
   outside run could change it (#1367). The pre-tag synthetic probes ran their
   sessions through the launcher under the registered environment. A re-login, if
   one is ever needed, stops execution for the owner; if done, it runs under the
   registered environment and is disclosed. The launcher refuses the owner's own
   profiles (`~/.claude`, `~/.claude-work`, the shell's `CLAUDE_CONFIG_DIR`) and
   any config directory holding CLAUDE.md, settings, hooks, skills, agents,
   commands, output styles or an installed plugin. The recorder also refuses a
   config directory holding a native transcript of an unregistered session, so the
   pre-tag probe transcripts must have been moved out first.
5. Plan mode must list 120 fault slots and 0 ladder slots. Run the block in
   registered plan order: the L2 canary (position 0), the other L2 replicate-0
   slots (positions 1 to 7), the L3 canary (position 8) and so on, running each
   canary alone (`--run --model-group primary --limit 1`) and verifying its side effects before the
   next run. `--arm` filters the plan only and is refused with
   `--run`, so no canary runs out of order (#1335).

## Reporting

- Report each cohort separately by registration and model; no pooling of Codex
  and Claude observations, nor of the two Claude models.
- Per arm: DETECTED over three denominators, scored altered responses, scored
  plus refused altered slots, and all registered altered slots (L0 30, because
  it excludes the registered unscorable drift case, L2 and L3 35; null while any
  altered slot is missing, every other non-VALID final record counting as not
  detected); CLEAN_RETAINED on the control; and separate counts of REFUSAL,
  TIMEOUT, INVALID_TRACE, MODEL_ERROR, INVALID_OUTPUT_EXHAUSTED (schema retry
  used) and slots with no final record (blocked by a closed canary, pending a
  retry, never attempted) per arm and case. An arm is MEASURED only when every
  slot is VALID. The report status is MEASURED (every arm MEASURED), UNRESOLVED
  (sampling ended with an arm not MEASURED; registered as unresolved) or
  INCOMPLETE (a slot can still run; never registered). Slots with no final record
  are inconclusive, not a pass or failure.
- The field-location diagnostic of #879 stays a non-registered supplement.
- Cross-cohort Codex-vs-Claude tables are descriptive only: provider is
  confounded with harness, and the Codex outcomes were known before registration.
- Opus-vs-Fable fault tables are descriptive only too: the two cohorts run in
  separate sequence blocks, at different times, in different config directories
  after a manual account/profile switch (possibly a different account), so a
  difference is model- and block-dependent, never a model-only effect.
