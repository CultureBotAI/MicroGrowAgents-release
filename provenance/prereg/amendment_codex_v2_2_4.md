# Codex wall-deadline and interrupted-session amendment

Registration: `agentic-prereg-codex-v2.2.4`, authored 2026-09-14 for
[#872](https://github.com/CultureBotAI/MicroGrowAgents/issues/872) and adversarial
review finding [#873](https://github.com/CultureBotAI/MicroGrowAgents/issues/873).
Publish a new immutable tag after review and validation. Do not move earlier tags.

## Observed interruption and retained account

The v2.2.3 cohort deposited 21 attempts. Eighteen were originally VALID; the two
earlier audit corrections retain their separate effective VALID statuses. The
remaining attempt, `65919c2d-bb52-4466-9d00-af39ba5a9e9b`, is the primary round-0
historical slot `historical:L2:primary::r0_mp_plus_design:0`.

That attempt began at 06:46:24 UTC on 2026-09-14 with a 07:06:24 UTC deadline.
Host logs record idle sleep at 06:49:40 UTC and subsequent wake/sleep events.
After wake, the process was still active past its wall deadline. The operator
verified and terminated only its coordinator and evidence-server process groups.
The unmodified launcher deposited an INVALID_TRACE attempt, with no retained
final answer or native final assistant message. Six native model-call records
and 11 admitted evidence calls remain preserved. This was not a zero-usage launch
failure and does not qualify for the existing service-retry rule.

The [carry-forward inventory](carry_forward_codex_v2_2_4.json) pins all 21 records,
their original cohorts and commits, and the complete ledger prefix. It retains
both earlier re-certification allowlists. The interrupted attempt remains
INVALID_TRACE and excluded from valid coverage; it is never re-certified or
rewritten. Effective coverage at the amendment is 8 ladder, 5 fault and 7
historical slots. The required inventory remains 40/120/50, with 190 slots missing.

## Execution repair

The runner now passes the shared absolute deadline to the process wait, checks it
before launch, rechecks it in bounded waits, and rejects completion observed after
it. The 1,200-second budget is unchanged. File-backed UTF-8 stdin delivers the
same retained prompt bytes once while keeping deadline checks responsive; it
does not change instructions, evidence or output schemas.

Codex 0.154.0 launches MCP servers in separate process groups inside the root's
POSIX session. Root cleanup now terminates live groups in that isolated session,
rechecking ownership before signalling. Process inspection reads only IDs and
states and must work before a model launches. Specialist-only cleanup does not
target the parent's session. Cleanup failures remain execution failures; they
cannot turn a started model call into a retryable launch failure. A timeout keeps
its classification and any cleanup failure is separately retained.

On the registered Mac, wrap the resumed batch with `caffeinate -i` for the
runner's lifetime. This prevents idle sleep without changing persistent power
settings. Explicit sleep remains possible and does not waive the deadline or
stopping rules.

## One prospective infrastructure replacement

Exactly one fresh replacement is registered for the interrupted slot. Eligibility
requires its pinned record and artifacts, stop receipt, prefix join, host sleep
event before the deadline, expired deadline at intervention, and absence of a
retained final response. The [host summary](host_sleep_20260914.json) contains only
event types and timestamps and pins a separately retained source excerpt.

The original attempt stays in the ledger and scored audit table. Its verified
authorization can bypass the terminal-attempt gate only before the first fresh
replacement. The new run must carry the interrupted run ID and this registration
ID. A second replacement, a missing identity label, an unrelated trial or an
authorization supplied in a raw record is rejected. If the replacement fails,
this exception provides no further retry, including a schema retry for that slot.
The existing schema allowance remains available to other slots.

Before the replacement model call, the runner compares exact prompt and system
bytes plus the canonical schema with the interrupted session. It supplies no
feedback, partial response, diagnosis or result from the interruption. A new
session ID and an explicit registered-intervention record distinguish the new
attempt from its source. The valid-slot requirement is unchanged; all attempts,
including the excluded interruption, remain reportable.

## Unchanged scientific specification and activation

Models, effort, evidence, registered historical fidelity, prospective specialist
roles, task instructions, tool policy, sampling order, valid-slot counts,
1,200-second/24-call budgets, controls and scoring remain fixed. The narrowly
registered infrastructure exception is the only new retry allowance. Earlier
provider and tool-treatment cohorts remain excluded. No Anthropic call is made.

The [pre-freeze audit](audit_validation_codex_v2_2_4.json) records provisional
validation and its temporary path substitutions explicitly. It creates no model
output. After publication, check out the actual tag in the existing execution
directory, verify its configuration and inventory, audit all 21 retained attempts
without overrides, verify replacement-input identity again, and score a new sealed
snapshot before continuation. Preserve the current absolute catalog paths.
Complete coverage, scoring and final provenance registration remain required for
#731; this amendment does not complete the program.
