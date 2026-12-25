# Claude Code ladder cohort on the units-v1.1 treatment

The owner approved this separately registered cohort on 2026-10-06. Execution
requires the reviewed immutable tag `agentic-prereg-claude-units-v1` and its
matching inventory. The configuration is `agentic_prereg_claude_units_v1.yaml`,
the scope receipt is `approval_claude_units_v1.json`, the payload receipt is
`ANTHROPIC_PAYLOAD_APPROVAL_20261006.json` and the runtime policy is
`claude_runtime_policy_v1.json`. The fault test is registered separately per
model in `amendment_claude_faults_v1.md`.

## Rationale

The units-v1.1 ladder (`agentic-prereg-codex-units-v1.1`, tag commit aa28e2f1)
measured two OpenAI models through Codex CLI. This cohort applies the same
registered treatment, sampling and fixed comparison rules to two Anthropic
models, `claude-opus-5-5` (group `primary`) and `claude-fable-5-1` (group
`secondary`), through Claude Code CLI.

The recorded rule "Codex only, no further Anthropic calls" (`approval_codex_units_v1_1.json`,
`amendment_codex_units_v1_1.md`, `prior_cohort_codex_v2.json`,
`docs/AGENTIC_EXECUTION_NOTES.md`) is lifted by the owner for these registered
Claude cohorts only. Every existing Codex configuration, approval, register,
account, carry-forward file, report and tag stays as it is.

The Codex units-v1.1 outcomes were inspected before this registration: the sealed
report `outputs/agentic_program_codex_units_896_v1_1/reports/completed-execution-20260915T054308Z`
and the account index `provenance/agentic_program_units_v1_1_execution_account.json`
were read while designing this cohort. It is therefore not a blinded
replication.

An earlier Claude program also preceded this registration: `agentic-prereg-v1.1`
to `v1.3`
(`agentic_prereg_v1.yaml`, Claude Code CLI 2.1.269) ran `claude-opus-5` (group
`primary`) and `claude-fable-5-1` (group `secondary`): 92 attempts (26 ladder,
16 history and 50 fault; every fault attempt was registered to `claude-opus-5`)
over slot keys these cohorts partly share. Its outcomes were known before this registration
(`prior_cohort_claude_v1.json`). All 9 `claude-fable-5-1` attempts (four ladder
replicate-0 slots and five historical slots) ended INVALID_TRACE with a missing or
unpinned model identity: each records `claude-opus-5` usage, six record no
`claude-fable-5-1` usage at all, and the cause was established only for the
ladder L1 attempt, a biology-category refusal fallback that switched the session
to `claude-opus-5` (#829). A `claude-opus-5` L2 checksum-drift fault slot ended
MODEL_ERROR after refusal events and structured-output exhaustion (#831). 77 of
the 83 `claude-opus-5` attempts and 8 of the 9 `claude-fable-5-1` attempts also
record `claude-haiku-4-5-20251001` usage, an auxiliary model these cohorts
reject (`auxiliary_models_allowed: []`). These
outcomes informed the REFUSAL status and the no-fallback switches. Nothing from
that program is carried, pooled or re-scored (`pooling_permitted: false`). A
`claude-fable-5-1` canary may refuse here too; under the registered canary rule a
refusal with no harness violation in its trace opens its arm, so the arm's other
slots still run. The `claude-fable-5-1` pre-tag probe of the L1 arm (invented
data of the registered size, about 340K input tokens) ended as REFUSAL too, so
its counted L1 slots are likely to refuse; each costs about $7 list-price
equivalent against the spend ceiling (#1364).

## Design

Unchanged from units v1.1 (byte-identical inputs, verified by
`tests/test_claude_cohort_registration.py`):

- task `prompts/ladder_task_units_896_v1.txt`, system `prompts/system_v1.txt`,
  schema `proposal_schema_units_896_v1.json`;
- evidence `evidence_v1` (24 files, 627,790 bytes), `evidence_sources_v1.json`,
  `d1_rules_v1.yaml`, `reference_v1.json`, `response_surface_reference_v1.json`;
- specialist prompts `agents_v1.json`;
- arms L0 to L3, 5 runs per model group and arm (40 slots), run-order seed 731,
  effort `high`, temperature/top_p/seed null;
- 1,200-second absolute deadline shared by an L3 coordinator and its children,
  24 shared evidence calls, one fresh schema retry, no fallback models, fresh
  sessions only;
- comparisons, reference limits and exclusions, and the `canary` block, which
  still describes a VALID canary (the gating of an arm whose canary is not VALID
  is amended, see Changed);
- group names `primary`/`secondary`, so every slot key and the seeded slot order
  equal units v1.1 (the first 8 slots are the replicate-0 canaries in arm order
  L1, L2, L3, L0).

Changed:

- provider and models: Anthropic `claude-opus-5-5` / `claude-fable-5-1`;
- runtime: Claude Code CLI 2.1.292 headless (`claude -p`), native mode on the
  owner's subscription login with no API key, run from a sha256-pinned private
  copy (sha256 `97a01e5bc74a199e67189435d0331ea3a24eac2e07db4b76d9148c5b0386138f`),
  launched by `scripts/prereg/run_claude_program.py`;
- L3 children: host-mediated, each a fresh same-model `claude -p` L2 session with
  a host-assigned `--session-id`, launched by the `delegate_specialist` tool. The
  native Agent/Task tool is never offered;
- canary gating: an arm's other slots also run after a canary that ended as a
  model outcome with no harness violation in its trace (owner decision of
  2026-10-10, `execution_sequence.canary`), so a refused, timed-out or
  schema-failed canary no longer leaves its arm unrun;
- the model-visible runtime name in the L3 organization prompt and in the
  delegate tool description. Nothing else in any model-visible input changes.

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

All other sentences of both texts are byte-identical. No Codex tool policy or
model catalog applies; the Claude runtime policy replaces it.

## Behavioral differences

These differences between the Codex and Claude Code cohorts cannot be held
constant and are disclosed with every result:

1. Provider, model and tokenizer: Anthropic models instead of OpenAI models. The L1 evidence prompt is about 1.47 times as many tokens on the Anthropic tokenizer (about 346K versus 235K).
2. Effort calibration: both cohorts use the word `high`, but OpenAI and Anthropic effort levels are different scales. Thinking cannot be disabled on either Claude model; claude-opus-5-5 defaults to medium, so `--effort high` is passed explicitly and audited on every assistant record.
3. Context window and truncation: the Codex catalog pinned a 272,000-token window and a 10,000-token tool-output truncation policy. Claude has a 1M window and an MCP output limit set to 100,000 tokens; a VALID canary verifies that no truncation occurred (a truncated result would differ from its receipt); a canary that ended as a model outcome may not, and its record is inspected before its arm continues.
4. Tool interface: Codex L2/L3 reached the evidence tools through Code Mode JavaScript cells; Claude makes direct tool calls with no code execution and may issue parallel calls. The stdio evidence server still serves requests one at a time.
5. Declared tools in L0/L1: Claude declares one tool (StructuredOutput); Codex declared none.
6. Output-schema enforcement: Claude returns the answer through the StructuredOutput tool with client-side validation; Codex used a strict output schema. Forced tool choice is unavailable on these models, so emitting the answer depends on the model calling the tool. No in-session output feedback is allowed: `MAX_STRUCTURED_OUTPUT_RETRIES=1` is set so that the session ends at the first StructuredOutput call that fails validation (a static reading of the pinned binary, which the pre-tag probes of both models confirmed: `claude-opus-5-5` on 2026-10-10 and `claude-fable-5-1` on 2026-10-11 UTC). A session in which the model nevertheless received structured-output feedback (more than one StructuredOutput call, a validator error result, or the CLI's `[structured-output-enforce]` nudge) is INVALID_OUTPUT, so the registered retry stays one fresh session with identical input and no feedback. The pinned CLI's other output-recovery messages (no valid or a malformed tool call, no visible output, output token limit) are in-session feedback of the same kind and also make the session INVALID_OUTPUT (#1340). `structured_output_calls` and `structured_output_feedback` are reported per run.
7. Injected runtime context: the Codex sessions received an unregistered skills listing and the owner's global Codex instructions. Claude Code injects its own context, as the pre-tag synthetic probe of 2026-10-10 recorded: the working directory, platform, OS version and git flag, the date, a line naming the model and its knowledge cutoff, a token countdown (`<total_tokens>N tokens left</total_tokens>`) after each tool result, the identity line "You are a Claude agent, built on Anthropic's Claude Agent SDK." ahead of the registered system prompt (pinned as `audit.cli_prefix`), and a session context. With the subscription login the session context carries the binary's fixed sentence naming the email address of the logged-in subscription account and asking the model to use it only to identify the user, so that address reaches the model in every root and child session (for the claude-fable-5-1 blocks, the address of the account logged in after the switch); `account_email_disclosure` in the payload receipt states this and requires the owner's acknowledgement before any registered session. Neither runtime's context is a registered input; the Claude cohort records attachment types and session-context keys (never values) per session, rejects any session-context key other than `userEmail`, and rejects every attachment type outside a registered allowlist taken from the 2026-10-10 `claude-opus-5-5` probes and confirmed by the `claude-fable-5-1` probes of 2026-10-11 UTC once the batching reminder was switched off (`audit.attachment_types_allowed`), which excludes memory, CLAUDE.md, hook, skill, budget, tool-search, at-sign file mention, keyword, MCP resource and context-section attachments (#1338). The registered settings switch off the two built-in plugins the probe found enabled, one of which loads AGENTS.md as project instructions.
8. Auxiliary calls: Claude Code may make a session-title call on a different model. No auxiliary model is allowed (`auxiliary_models_allowed: []`), so such a call makes the trial INVALID_TRACE unless the list is changed before the tag from a pre-tag synthetic probe and disclosed here.
9. Safety classifiers: Claude has refusal classifiers (including a biology category) and fallback machinery with no Codex counterpart. With every fallback disabled, a refusal, including the CLI's in-session safety-classifier stop message, is the terminal status REFUSAL.
10. L3 child identity: Claude children carry a host-assigned `--session-id`; Codex children had a thread id read from the stream. The organization prompt and delegate tool text name the runtime (diff above).
11. Trace depth: Claude Code has no outgoing-request dispatch trace equivalent to the Codex rollout trace. The audit relies on the init tool list, the native transcript, modelUsage and server receipts, so it is shallower.
12. Native record location and format: `$CLAUDE_CONFIG_DIR/projects/<project>/<session-id>.jsonl` instead of the Codex rollout files.
13. MCP behaviour: Claude has no required-server flag, so the `connected` status is verified in the init event; timeouts and auto-backgrounding are configured differently from the Codex tool timeout. Whether Claude Code rejects malformed tool inputs before they reach the server (which would change budget accounting) is unverified.
14. Billing and quota: subscription quota windows on a claude.ai plan (claude-fable-5-1 may draw on usage credits) instead of ChatGPT account quota. Neither cohort has a dollar cap per session.
15. Prior knowledge and replacements: this cohort is registered after the Codex outcomes were known, and it starts with no pre-authorized deadline replacement, whereas units v1.1 includes one owner-authorized post-hoc deadline replacement.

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
- A model refusal is the terminal status REFUSAL. It is never retried, never
  scored (in particular never as a fault outcome) and reported separately per
  model and arm. It never supplies a VALID run, so comparisons that need the slot
  are inconclusive, and once sampling ends the report is UNRESOLVED.
  The CLI's safety-classifier stop message is refusal evidence, and a refusal
  found after a timeout or a launcher-side error (in the partial stream, the
  native transcript or an L3 child) still makes the attempt REFUSAL, with
  `interrupted_as` keeping the other outcome (#1332).
- TIMEOUT, INVALID_TRACE and MODEL_ERROR are terminal; no timeout replacement is
  pre-authorized. INVALID_OUTPUT has one fresh identical-input retry with no
  feedback. A CLI output-recovery message (no valid or a malformed tool call, no
  visible output, output token limit) is in-session feedback and makes the
  session INVALID_OUTPUT like the structured-output nudge, while a
  stream-recovery continuation or any other CLI meta message is INVALID_TRACE
  (#1340). A violation of the registered treatment is INVALID_TRACE even when
  the CLI also failed. BLOCKED_SERVICE may be retried only when no model usage
  was recorded in the stream, the native transcript or `model_calls.jsonl`,
  re-verified from the retained files whenever `validated_runs` reads the
  register (every run, scoring and registration) (#1333).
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
- There is no per-session dollar cap. The owner set one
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

One registered execution sequence (`execution_sequence`, identical in all three
Claude configurations) orders the cohorts by model:

1. this cohort, group `primary` (`claude-opus-5-5`);
2. `agentic-prereg-claude-faults-opus-v1`;
3. this cohort, group `secondary` (`claude-fable-5-1`);
4. `agentic-prereg-claude-faults-fable-v1`.

Each block runs its cohort's registered seeded plan filtered by model group,
without reordering: a slot runs only after every earlier slot of its block is
settled (`execution_sequence.settled`: VALID, a terminal record, a used
INVALID_OUTPUT retry, or an arm whose canary closed it), so each ladder block's
four replicate-0 canaries run first. Between blocks 2 and 3, after "the opus
5.5 results are done" (the owner's words of 2026-10-06, which the
launcher reads as every `claude-opus-5-5` slot settled), the owner manually
switches the logged-in account/profile to one able to
run `claude-fable-5-1`. The switch must not change the binary, flags,
environment allowlist, prompts or budgets, and it is recorded in an activation
receipt.

## Storage

- Results: `outputs/agentic_program_claude_units_v1/` (run register, sessions,
  reports). No Codex results directory is written.
- Registration: `provenance/agentic_program_claude_units_v1_runs.json`.
- Program manifest: `data/provenance/agentic_program_claude_units_v1_manifest.yaml`.
- Provenance namespace: `agentic_claude_units_v1`.
- Protocol inventory: `provenance/prereg/protocol_manifest_claude_units_v1.json`.
- No carry-forward file: zero trials are carried from any cohort.

## Activation

1. Merge the reviewed registration (configuration, amendment, approvals, payload
   receipt, runtime policy, launcher and tests).
2. Freeze the inventories with `scripts/prereg/freeze_protocol_inventory.py`
   (`--tag agentic-prereg-claude-units-v1 --output provenance/prereg/protocol_manifest_claude_units_v1.json`,
   and likewise for the two fault cohorts), commit them, and publish the three
   annotated immutable tags on that commit.
3. Pre-tag synthetic probes on invented data are allowed before step 2; they are
   never counted and never written to a registered results directory.
   The driver (`scripts/prereg/claude_synthetic_probe.py`) refuses to run once
   the cohort tag exists and runs each model only in its registered config
   directory. Each probe session's native transcript stays in that config
   directory and is listed by session id and path in `probe_report.json`;
   Claude, which runs the probes, moves those transcripts into the probe's scratch directory
   before recording an activation receipt.
4. In a detached checkout of the tag, record each block's activation receipt with
   `scripts/prereg/run_claude_program.py --config <configuration> --record-activation <order>
   --claude-config-dir <the model's registered config directory>`, adding
   `--account-switch` for block 3 (#1331). The recorder makes no model call and
   starts no session. It verifies the inventory and tag, the pinned binary path,
   version and sha256, the model's registered config directory, settled earlier
   blocks, accounted session directories and `claude auth status` under the
   launcher's environment (it requires the registered subscription login, that is
   loggedIn with authMethod `claude.ai`, apiProvider `firstParty`, no API key source
   and the block's own config directory, and keeps only loggedIn, authMethod,
   apiProvider and subscriptionType, #1336). It refuses to write when any check fails and never overwrites
   a receipt.
   The first block of each cohort needs an empty session tree: the cohort's
   `<results>/sessions/` directory is absent or holds no entry (`auth.session_tree_empty` in
   the runtime policy); it does not describe the config directory. Block 3, the
   `claude-fable-5-1` group, runs in the same cohort as block 1, so its receipt
   records that tree truthfully and accounts for block 1's retained sessions in
   `prior_sessions` (the register prefix's sha256 and its record and directory
   counts). The launcher re-checks that prefix before every block-3 session; no
   session is moved or deleted to satisfy activation (#1329).
   One receipt per execution-sequence block is written to
   `<results>/activation/block-<order>.json` (fields in
   `claude_runtime_policy_v1.json`, `auth.activation_receipt`); the launcher
   checks it before every session, including the account-switch record for the
   first `claude-fable-5-1` block. The launcher and registration both also
   require each receipt to have been recorded no later than the start of its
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
5. Run block 1 in registered order, its four counted canaries first: run each
   canary alone (`--run --model-group primary --limit 1`; `secondary` in block 3) and verify its side effects before the next
   run, then the remainder of the block; continue with the sequence above. `--arm` filters the plan only and is refused with `--run`
   (#1335).

## Reporting

- Report separately by registration and model; no pooling of Codex and Claude
  observations, nor of the two Claude models. `across_models` applies within
  this cohort only.
- Apply the unchanged fixed rules (C2, C3, program_C2, priors, D1/L3
  non-dominance, deterministic_core) per model group and endpoint where measured.
  A missing or unscorable required comparison is inconclusive and supplies no
  claim support.
- Report REFUSAL, TIMEOUT, INVALID_TRACE, MODEL_ERROR, INVALID_OUTPUT_EXHAUSTED
  (schema retry used) and slots with no final record (blocked by a closed canary,
  pending a retry, never attempted) separately per model and arm. The report status is MEASURED, UNRESOLVED (sampling ended with a required
  comparison missing or unscorable; registered as unresolved) or INCOMPLETE (a
  slot can still run; never registered). Medians and lower quartiles, computed as
  the fixed rules compute them (`agentic_evaluation.quantile(values, 0.25)`), need
  all five measured runs of a model group and arm and are otherwise null; the
  scorer reports them per model group, arm and reference (`metric_summaries`)
  with the inputs of every fixed-rule comparison (`fixed_rule_comparisons`); the
  medians of `ladder_table.tsv` follow the same five-run rule.
- Cross-cohort Codex-vs-Claude tables are descriptive only: provider is
  confounded with harness, and the Codex outcomes were known before registration.
- Within this cohort `across_models` compares models that ran in separate
  sequence blocks, at different times, in different config directories after a
  manual account/profile switch (possibly a different account, and so a different
  account email address in the injected context). Discordance is therefore model-
  and block-dependent and descriptive only, never a model-only effect. C2 support
  across models means `program_C2` in both groups (raw C2 never bypasses its
  attribution guards, as in the units-v1.1 account); raw C2 is a descriptive row
  (`C2_raw`).
- What the references measure (recorded 2026-10-08; nothing is re-scored). The cohort
  scores against the unchanged `provenance/prereg/reference_v1.json` and
  `provenance/prereg/response_surface_reference_v1.json`, whose outcome references are
  round-2 results: the factors active at four endpoints behind `f1` (Sobol analyses at
  740 nm, primary, and 600 nm, secondary; quadratic response surfaces at absolute 740 nm
  and baseline-subtracted 590 nm, which are not Sobol indices) and the top five winners
  by `max_delta_740_mean` behind admissibility. Round 2 executed the 2026-01-29 matrix under the v10 condition IDs, not
  the v10 design (`docs/DESIGN_LINEAGE_ERRATA.md` on `main`). `historical_jaccard` uses
  v10's six factors, which that matrix shares, and the H control's envelope takes its
  methanol bound from a v10 memo that misstates it (errata E3). Reports describe the
  references in these terms, not as an evaluation of the v10 design.
- Physical bench work under #730 remains a separate conditional activity.
