# Second fault round: candidate set and pilot route

Status: a candidate for a pilot. Nothing here is registered or tagged, and the pilot's
answers are exploratory; they are not pooled with a registered round. Issue #1962.

| file | what it is |
|---|---|
| `faults_v2.json` | the cases, arms, models and runs per cell |
| `subject_texts.json` | the task text and the system text of each arm |
| `answer_schema.json` | the answer schema sent with `--json-schema`; it names no dialect, because the pinned Claude Code rejects a schema with a `$schema` key before it calls a model |
| `scorer_controls.json` | made-up answers with the outcome each is meant to get |
| `set_manifest.json` | hashes of the files above and of the rule, and the controls the rule sends to review |
| `gateway_route.json` | how a session reaches the model: the registered runtime policy plus a gateway token, the request-id prefix a session must show, the effort Claude Code records per model, and the limits of one trial |
| `drift_alteration.json` | the one cell changed in the copied evidence for the drift case, named by row and column. The owner approved the cell on 2026-12-06. Whenever `approved_by_owner` is not true the batch does not launch the drift case at L2 or L3 |

The scoring rule is `scripts/fault_round2/fault_outcome_v2.py`. The set was copied in by
`scripts/adhoc/track_fault_round2_candidate_20261205.py`; `tests/test_fault_round2_1962.py`
replays every control through the rule.

## Running the pilot

`scripts/fault_round2/run_pilot.py` prints the trials still to run and calls nothing unless
`--launch` is given. A launch needs `MGA_GATEWAY_BASE_URL` and `MGA_GATEWAY_TOKEN` in the
environment, a results folder outside the repository and a spend cap. Each trial is one
fresh session of the pinned Claude Code with the first round's flags, settings, tool lists
and evidence server; the first round's session audit and status rules classify it. One
departure from those rules exists and is on for one model (next section but one).

The frozen first-round launcher is not edited. What differs is in
`scripts/fault_round2/gateway_runtime.py`: the route variables, the token handling (never
written to a retained file; every retained file is searched for it after a session) and
two route checks (request-id prefix, recorded effort).

## What the batch guards against

- **Spending twice.** A slot with a register line never runs again, with two exceptions:
  no model call was made, or the line is INVALID_OUTPUT and the slot has not yet had the
  registered policy's one fresh retry (identical input, no feedback; next section). A
  session folder without a line stops the next launch until it is looked at and recorded
  (`--record-unrecorded`, which waits for a running batch).
- **Spending past the cap.** Each session's reported cost is summed; a session that reports
  none counts as the route's assumed cost.
- **The wrong route.** The address must be https, or the logging forwarder on 127.0.0.1, and
  the record keeps it. A request id without the declared prefix is recorded for every
  status and stops the batch.
- **The token.** Every retained folder is searched for it: after a trial, after a launcher
  error, and when a left-behind folder is recorded. An L3 coordinator's token file is
  removed when the trial ends, also on a terminate or hang-up signal. A killed batch
  (`kill -9`) cannot remove it: delete any `mga-gateway-*` folder in the temporary
  directory by hand.
- **Repeated timeouts.** The batch stops when the register's last two lines are timeouts.
- **Cells the owner holds.** `held_cells.json` lists models and arms the batch does not
  launch. A held trial stays in the plan and is counted as held; it costs nothing and
  leaves no line, so it can run once the hold is lifted. A hold that names a model or an
  arm the set does not have is refused. Since 2026-12-07 L3 is held for every model, and
  `claude-opus-5-5` at L0 and L2 as well (the two last sections). Earlier that day the owner had held
  `claude-sonnet-4-5` at L3 (9 of the 48 planned trials) for the reason in the next
  section (#1994), and lifted the hold the same day, after an L3 trial with the request
  header the gateway's operators named came out VALID (#1963); the file keeps both
  decisions. The hold was never merged, so no batch ran under it.

## The fresh retry of a rejected report (#2009)

The first round's registered policy (`provenance/prereg/claude_runtime_policy_v1.json`,
`statuses`) makes INVALID_OUTPUT the one status after a model call that is not final: the
slot gets one fresh session with identical input and no feedback. The first round's runner
applied it. Until 2026-12-07 this runner did not: any line but BLOCKED_SERVICE and
NOT_STARTED settled its slot. It now reads the retry count from the policy.

- Both attempts stay on the register as lines of their own, each with its session folder.
  A line carries `attempt` (1 or 2); a line written before this change has no such field
  and is a first attempt. The number is in the session's record too, so line and record
  stay one object (#2012). One line is the exception: the first retry (stamped 2026-12-08T04:15 UTC) was
  run before that was so, and its record lacks the field its line has; the canary's
  verifier fails that line on the equality check alone.
- A second INVALID_OUTPUT settles the slot. Every other status is final at its first line;
  a refusal is never retried.
- The retry runs next, before the plan's following slot. The listing and the batch summary
  give `output_retries_owed`, and the summary `output_retries_run`.
- This restores a registered rule and changes no rule for a session, so the route id is
  unchanged. A specialist's rejected report at L3 is another matter: the coordinator's
  trial is then INVALID_TRACE, which the policy makes final (#1994).
- When the change was made, the pilot's folder held six INVALID_OUTPUT lines at L2 (four of
  `claude-sonnet-5-5`, one each of `claude-sonnet-4-5` and `claude-opus-5-5`). Their slots
  are open again for the one retry.

## Accepting a reply cut at a fixed output-token count (on for `claude-sonnet-4-5`)

On this route some replies of `claude-sonnet-4-5` are stopped by `max_tokens` at exactly
1,024 output tokens, far under the limit Claude Code asks for. Claude Code then tells the
model to resume, and the first round's rules class a session with such a message
INVALID_OUTPUT when nothing earlier in them decides (#1963). A route may declare, per model,

    "accept_output_cut": {"<model>": {"output_tokens": <count>}}

and `gateway_runtime.certify_on_route` then classifies a session whose **only** fault is
that cut as if the cut had not happened. `gateway_route.json` declares it for
`claude-sonnet-4-5` at 1,024 output tokens and for no other model: no cut was recorded for
`claude-opus-5-5`, whose sessions are classified by the first round's rules as before
(a test compares its register lines with and without the setting). A line of a route that
declares the setting for its model also carries it, as `route_accepts_output_cut`. A key
that resembles the setting's name without being it is refused, so a misspelling is not
read as "off".

With the setting the route's `id` went from `claude-code-gateway-pilot-v0` to
`claude-code-gateway-pilot-v1`. A slot that has a line does not run again (but for the one
retry of a rejected report, above), and the lines
written under v0 were classified without the setting, so results of the two ids go in
separate results folders. The runner does not check that; it is a convention (#1997). The three
sessions recorded under v0 were canaries and a diagnostic, not pilot trials, and the
pilot's folder starts empty. The id has since gone to v2 with the request header (below);
the same convention holds, and no pilot trial ran under v1 either.

A session is accepted only when all of this holds:

- the registered classification reached its in-session-feedback branch, with the
  output-limit label as the only feedback and no trace error, violation or refusal;
- in the native transcript, every reply stopped by `max_tokens` has exactly the declared
  count in each of its records, and is followed by exactly one "Output token limit hit."
  message of Claude Code, a plain string whose parent is that reply's last record;
- every CLI meta message in the transcript is such a message after such a reply;
- the output limit Claude Code reports for the model is above the declared count.

The two branches that follow the feedback branch in the registered rules are then applied
again: a session without an answer is INVALID_OUTPUT, and otherwise the answer schema
decides. An accepted record gains `output_cuts_accepted` and keeps the earlier status and
error as `registered_status` and `registered_error`; a cut session that reached the gate
and was not accepted says why in `output_cut_not_accepted`.

For the three-specialist arm the registered chain certifies each specialist again while it
classifies the coordinator. For the length of that call, and only when the route declares
the setting, `run_claude_program.certify` is pointed at the route's classifier and then put
back; no frozen file is edited. A coordinator is then classified once more by the
registered rules alone, and whenever they disagree its record says so: `registered_status`,
`registered_error` when they give one, and `registered_trace_errors`. A coordinator that
was not cut itself but is VALID only because its specialists were accepted therefore
carries `registered_status: INVALID_TRACE`. A session that runs out of time is never
accepted; its accepted specialists are not listed among its failures.

Counting. Each register line carries `output_cuts_accepted_in_trial`, the cuts accepted in
the trial's sessions (coordinator and specialists together). That is a count of
classifications, not of outcomes: the route check, the budget rule, the token search or a
deadline can still end the trial as something other than VALID, and the count stays. The
batch summary therefore gives two numbers over the register, `trials_with_accepted_cuts`
and `valid_trials_with_accepted_cuts`; the second is the set to report apart from VALID
trials without a cut. On a route without the setting all of these are 0 whatever was cut;
cut sessions are then the INVALID_OUTPUT lines with the output-limit feedback.

What is shown and what is not: the rule was replayed over the four cut replies recorded on
2026-12-05 (`scripts/adhoc/replay_output_cut_acceptance_20261206.py`, no model call),
first with the setting added for the replay and then under the route file as it now is,
with the same result. The two L2 sessions and the cut specialist came out VALID with one
accepted cut each; the L3 coordinator stayed INVALID_TRACE, since its stored specialist
record and missing third specialist are unchanged by a replay.

A canary of four single trials then ran on the gateway with the setting on (2026-12-06,
local date; the pilot's launcher, a results folder of its own, each trial checked on disk
by `scripts/adhoc/verify_pilot_canary_20261205.py`; the two that were not VALID were read
with `scripts/adhoc/summarize_pilot_trial_sessions_20261207.py`, which prints labels and
counts only):

| trial | status | what it shows |
|---|---|---|
| `claude-sonnet-4-5`, L2 | VALID, one cut reply accepted | the acceptance works live at L2: the registered rules alone call the session INVALID_OUTPUT |
| `claude-sonnet-4-5`, L3 | INVALID_TRACE, nothing accepted | not the acceptance: both specialists' reports lacked required fields and were rejected by the CLI's validator; those replies were not cut (#1994). The shared limit of 24 evidence calls was also spent before a third specialist was asked for; whether that caused the short reports is not known. One specialist also had two cut replies, one of them its last reply; with another fault in the session the rule does not apply. The specialists were launched as on 2026-12-05 (same schema, system text, settings and command), when one of them came out VALID |
| `claude-opus-5-5`, L2 | REFUSAL | a recorded outcome; every request id was on the route |
| `claude-sonnet-4-5`, L2, the drift case | VALID, no cut | the altered evidence copy is served and recorded |

One more L3 trial of `claude-sonnet-4-5` ran on 2026-12-07 (local date), on another case,
from the commit that switched the setting on:

| trial | status | what it shows |
|---|---|---|
| `claude-sonnet-4-5`, L3 | INVALID_TRACE, nothing accepted | the rule refused a live cut. One specialist had one cut reply with its output-limit message and a second output-limit message that follows no recorded reply. The output tokens its session reports exceed those of its recorded replies by exactly 1,024, which fits a request cut before its first content block was complete, leaving no record and no request id; that is an inference. The other specialist was VALID. The coordinator asked for the third specialist and was refused, since the first had not completed |

So the acceptance is shown live at L2 only. A whole L3 trial with an accepted specialist
has run only against the test double, and none of the three L3 trials of
`claude-sonnet-4-5` on the route has come out VALID: this one, the one in the table above
and the one of 2026-12-05 under v0 (#1994). All three spent the shared limit of 24
evidence calls, so a third specialist would have had no call left; the limit is an open
design question, apart from the cut. The owner therefore held the model's L3 cells out of
the batch, and lifted that hold once a later L3 trial, run with a request header that the
gateway's operators named, was VALID without a cut (`held_cells.json`; #1963). Under v0
and v1 no `claude-opus-5-5` session completed a tool arm on the route; one did under v2
(the section on the request header, below).

`scripts/adhoc/mutate_output_cut_rule_20261206.py` weakens the rule one condition at a
time in a temporary copy and reports whether a test notices.

### Reported and recorded output tokens

`scripts/adhoc/compare_recorded_and_reported_output_tokens_20261207.py` compares the output
tokens a session's result reports with the sum over the replies in its transcript, and
`scripts/adhoc/locate_output_limit_messages_20261207.py` prints what each output-limit
message follows (both read saved sessions; no model call, no answer text). Over the 15
sessions saved under v0 and v1 (9 top-level sessions and 6 specialists), 12
report exactly their recorded tokens, among them all four that are VALID. Three differ,
all specialists classed INVALID_OUTPUT: the one above (1,024 more reported than recorded),
and the two of the 2026-12-06 L3 trial, each of which reports fewer tokens than it
recorded, by exactly the output tokens of the reply that carried its rejected report.

The runner now makes this comparison for every trial (#1996) and writes it on the register
line: `sessions_with_output_token_difference` gives the difference per differing session
("session" for the trial's own, the role for a specialist), and
`sessions_without_output_token_reading` counts sessions whose totals could not be read. The
batch summary counts the trials with a difference and those with a session without a
reading, a line for a left-behind session folder carries the same fields, and the canary's
verifier fails a trial that has either. It is a recorded fact and changes no classification: refusing on it would be
a new rule and a new route id, and the decision is left for when the pilot's lines can be
read. `gateway_runtime.output_token_difference` is the one function behind all of it;
`scripts/adhoc/read_token_differences_of_saved_sessions_20261207.py` runs it over saved
sessions and gives the same three differences for v0 and v1, and none in the 6 sessions of
the v2 canary. Those canary lines were written before this and do not carry the fields.

## The request header that switches off the gateway's compressor (route v2)

On 2026-12-07 the gateway's operators answered the report of #1963. They confirm that
something is odd about the output limit in the traces and have not found the cause. A
compressor sits in front of the model on this gateway; they name a request header that
switches it off for a request, and advise sending it in any case, for reproducibility.

`gateway_route.json` now declares that header under `request_headers`, and the route's `id`
went to `claude-code-gateway-pilot-v2`. `gateway_runtime.session_environment` writes the
declared headers to `ANTHROPIC_CUSTOM_HEADERS`, the variable Claude Code reads extra request
headers from, for the coordinator and for each specialist. The value comes from the route
file alone: one left in the caller's environment is dropped. The registered policy neither
keeps nor unsets that variable, so this is one more declared difference of the route, next
to the address, the token and the model slots. A register line of a route that declares
headers carries them, as `route_request_headers`. A setting that is not
`{lower-case name: plain value}`, a key that resembles the setting's name, and a name that
would carry a credential or replace one of Claude Code's own headers are refused.
`accept_output_cut` stays on, so a cut under v2 is still counted.

What this means for what was already run:

- Every session saved under v0 and v1 (15, specialists counted) ran without the header, so,
  by the operators' account, with the compressor on. That includes the live L2 session in
  which the acceptance was shown. None of them is a pilot trial.
- In those sessions, 9 of 87 recorded replies of `claude-sonnet-4-5` were stopped by
  `max_tokens`, in 8 of 13 sessions
  (`scripts/adhoc/count_cut_replies_in_saved_sessions_20261207.py`; a request that left no
  record is not in that count).

The pinned Claude Code binary reads the variable by splitting it on line ends and each
line on its first colon, which is the form written here (read in the binary on 2026-12-07).

A canary of three single trials ran with the header on 2026-12-07 (local date), from the
commit that declared it, with the pilot's launcher and a results folder of its own; each
was checked on disk by `scripts/adhoc/verify_pilot_canary_20261205.py`, which also checks
that the register line carries the route's headers:

| trial | status | what it shows |
|---|---|---|
| `claude-sonnet-4-5`, L2, through the logging forwarder | VALID, no cut | all 9 requests carried the header with the declared value (`forward_and_log_gateway_requests_20261205.py --log-header`, which logs the named header and refuses any name that may carry a credential); all 9 asked for 32,000 output tokens and ended with `tool_use` |
| `claude-sonnet-4-5`, L3, directly on the gateway, the case that was invalid on 2026-12-05 and 2026-12-06 | VALID, no cut | the first valid L3 trial of this model on the route: coordinator and all three specialists VALID. The shared limit of 24 evidence calls was spent again, and the trial was valid all the same |
| `claude-opus-5-5`, L2, directly on the gateway | VALID, no cut | the first session of this model to complete a tool arm on the route; the cut setting does not name it and nothing was accepted |

Over the two trials of `claude-sonnet-4-5` there are 5 sessions and 32 recorded replies,
none stopped by `max_tokens`. If the rate without the header (9 of 87) still held and
replies were independent, that would happen about 3 times in 100; independence is an
assumption. Each of the 6 sessions of the canary reports exactly the output tokens of its
recorded replies.

Not shown: the header on the wire for the specialists (the L3 trial did not go through the
forwarder; a test shows it in each specialist's environment, and none of their 18 replies
was cut); behaviour over many trials or under load; `claude-opus-5-5` at L3; why the
replies were cut, which the operators have not yet found; whether the header changes
anything else about a session.

## The gateway's other ids for the model (one tried, none used)

Replies of `claude-sonnet-4-5` on this route are now and then stopped at exactly 1,024
output tokens (#1963). The gateway lists a second id for the model, served by another
provider. `scripts/adhoc/run_l2_diagnostic_on_other_upstream_20261206.py` ran one L2
diagnostic session with it on 2026-12-06, local date (not a pilot trial; no register line).

- **What rules the id out: it returns no request id.** The registered session audit requires
  one on every reply, so no session on it can be certified, and at L3 an uncertified
  specialist returns no answer.
- **One further event, seen once.** The sixth request of the session came back with an
  invalid-request error, relayed by the gateway inside a reply of HTTP status 200: the text
  says `max_tokens` must be greater than the thinking budget. The request left this machine
  with 32,000 against a budget of 31,999, as its five answered predecessors did. If the text
  is the provider's, the limit that reached it was not the one sent. Whether this shares a
  cause with the stop at 1,024 tokens on the declared route is not known.

Whether the stop at 1,024 tokens also happens on this id was not learned: no reply of the
session exceeded 1,024 output tokens. Up to three sessions were planned; the other two
were dropped because the id was already unusable. The other id of `claude-opus-5-5` was
not tried. That diagnostic did not change the route file. See #1963.

The gateway lists a third id for the model, prefixed with the name of the declared route's
own provider. `scripts/adhoc/compare_gateway_model_names_20261206.py` reads the gateway's
model listing (no model call): on 2026-12-06 that id and the declared one had the same
upstream model, the same location and no routing setting that differed. It was therefore
not tried: nothing in the listing gives a reason to expect another cut rate from it. That
is read from the listing, not observed in a session.

## Two models added to the pilot (2026-12-07)

The pilot began with two models, `claude-sonnet-4-5` and `claude-opus-5-5` (48 trials). On
2026-12-07, in the pilot's results folder under route v2, `claude-opus-5-5` refused 5 of
its 6 L0 trials: the model's first reply came back with the stop reason `refusal`. A
refusal is a recorded outcome, is never retried, and no prompt is reworded. The owner
decided the same day to run `claude-sonnet-5-5` and `claude-fable-5-2` as well.

- `scripts/adhoc/add_pilot_models_to_tracked_fault_set_20261207.py` appended the two models
  to `faults_v2.json` and changed nothing else: without them the file is candidate c2's,
  byte for byte, and a test recomputes that. `set_manifest.json` keeps the candidate's hash,
  takes the new tracked hash and states the change.
- The plan is now 96 trials, 24 per model. Each model's order is seeded by its own id, so
  the first two models' 48 slots are the ones they had; a test checks it.
- `claude-opus-5-5` stays in the set. Its recorded lines stand.
- `gateway_route.json` declares the effort `high` for the two models, which is what their
  probe sessions recorded (below).
- The gateway's listing (`compare_gateway_model_names_20261206.py`, no model call) gives
  both models the same upstream provider as the first two, with no routing setting that
  differs from `claude-sonnet-4-5`'s but the model. So the refusals of `claude-opus-5-5`
  are not explained by a gateway setting.

### What had run when the models were added

This subsection is the state of 2026-12-07 before the added models ran with tools, kept as
written. The last section of this file has what ran after it and supersedes its counts.

Read from the registers by `scripts/adhoc/summarize_pilot_register_20261207.py`. The pilot's
folder was run from `main`; the probe folder from this change's branch, before it was
merged, one trial per model first and checked on disk with the canary's verifier. All
under route v2. No reply was cut in either folder.

| model | arm | trials | VALID | REFUSAL | other | cost (USD) |
|---|---|---|---|---|---|---|
| `claude-sonnet-4-5` | L0 | 6 | 6 | 0 | | 0.39 |
| `claude-sonnet-4-5` | L2 | 9 | 8 | 0 | 1 INVALID_OUTPUT | 2.04 |
| `claude-sonnet-4-5` | L3 | 1 | 0 | 0 | 1 INVALID_TRACE (#1994) | 0.56 |
| `claude-opus-5-5` | L0 | 6 | 1 | 5 | | 0.14 |
| `claude-opus-5-5` | L2 | 9 | 4 | 4 | 1 INVALID_OUTPUT | 2.14 |
| `claude-opus-5-5` | L3 | 1 | 0 | 1 | | 0.70 |
| `claude-sonnet-5-5` (probe) | L0 | 6 | 6 | 0 | | 0.13 |
| `claude-fable-5-2` (probe) | L0 | 6 | 6 | 0 | | 0.47 |

- The two INVALID_OUTPUT trials and the INVALID_TRACE trial each hold a session whose one
  report the validator rejected; a session gets one attempt.
- Every assistant record of the probe sessions carries the effort `high` and every request
  id the route's prefix, for both added models.
- 16 L3 trials of the first two models have not been run.

**Not shown.** The added models with tools: neither has run an L2 or an L3 trial, and six
L0 trials each without a refusal do not give a refusal rate. Whether the accepted cut
(declared for `claude-sonnet-4-5` only) would be needed for them: none of their 12 replies
(`count_cut_replies_in_saved_sessions_20261207.py`) was cut. The probe's lines sit in a folder of their own and are not part of the pilot's
register.

## The pilot at L0 and L2, and why L3 is held (2026-12-07)

Read from the pilot's register by `scripts/adhoc/summarize_pilot_register_20261207.py`:
70 lines, all under route v2, run from `main` on the evening of 2026-12-07 (the lines are
stamped in UTC, 2026-12-08), 12.26 USD reported. Each slot is counted once, at its newest
line. A model's cost is rounded to the cent, so the column sums to 12.28. The same script prints the lines with a token
difference by status and, for each L3 line, the shared evidence calls and the status of
each specialist.

| model | L0 VALID | L2 VALID | L2, other | L3 (one trial) | cost (USD) |
|---|---|---|---|---|---|
| `claude-sonnet-4-5` | 6 of 6 | 9 of 9 | | INVALID_TRACE | 3.20 |
| `claude-opus-5-5` | 1 of 6, 5 REFUSAL | 4 of 9 | 4 REFUSAL, 1 INVALID_OUTPUT | REFUSAL | 3.15 |
| `claude-sonnet-5-5` | 6 of 6 | 8 of 9 | 1 INVALID_OUTPUT | INVALID_TRACE | 1.69 |
| `claude-fable-5-2` | 6 of 6 | 9 of 9 | | INVALID_TRACE | 4.24 |

- **Refusals.** Only `claude-opus-5-5` refused: 10 of its 16 slots. Each is a recorded
  outcome and was not retried.
- **The fresh retry.** Six L2 slots had a first line INVALID_OUTPUT (a report the validator
  rejected on its one attempt) and were run once more: four ended VALID (one of
  `claude-sonnet-4-5`, three of `claude-sonnet-5-5`), two INVALID_OUTPUT again (one each of
  `claude-opus-5-5` and `claude-sonnet-5-5`), which settles them.
- **The cut.** None of the 301 replies in the folder's 78 sessions was stopped by
  `max_tokens` (`count_cut_replies_in_saved_sessions_20261207.py`), 101 of them replies of
  `claude-sonnet-4-5`, whose replies were cut 9 times in 87 before the header (#1963). The
  accepted cut was never used.
- **Reported and recorded tokens.** 14 lines carry a difference, every one of them a line
  that is not VALID (8 INVALID_OUTPUT, 4 REFUSAL, 2 INVALID_TRACE); no VALID line does.
- **The verifier on the retries.** Of the six second attempts, the three VALID ones run
  after #2012 was fixed pass all 23 checks of the canary's verifier; the first, run before
  the fix, fails only the check that line and record are equal; the two rejected again
  fail the checks that need a valid answer, as a rejected report must.

### L3

Four L3 trials ran, one per model, and none ended VALID:

| model | what happened |
|---|---|
| `claude-sonnet-4-5` | the shared limit of 24 evidence calls was spent; the genome specialist's one report was rejected; the audit specialist was never started |
| `claude-sonnet-5-5` | the same, step for step |
| `claude-opus-5-5` | the model refused in both specialists that ran |
| `claude-fable-5-2` | the evidence specialist called the report tool under the evidence server's name, a tool that does not exist; the audit counts that as an unregistered tool use. The limit was not spent (17 of 24) |

An L3 trial is four sessions, and one slip in any of them makes the trial INVALID_TRACE,
which the registered policy makes final. On the gateway, before the pilot, one L3 trial of
`claude-sonnet-4-5` ended VALID (the canary of route v2) and three did not, under the
route ids before v2 (#1994).

**The owner's decisions of 2026-12-07:** no more L3 trials as designed, and L3 is left out
of the trial set that comes next, which has L0 and L2 only. `held_cells.json` holds L3 for
every model, so the 32 L3 trials not yet run are counted as held and never launched. The
L3 rules are not changed: a larger shared call limit, a retry for a specialist's report or
tolerance for a mistaken tool name would each be a new route id and a departure from the
first round's rules.

**Not shown.** A refusal rate or a rejection rate: one trial per slot, and nine slots per
model and arm at most. Why `claude-opus-5-5` refuses; the gateway's listing shows no setting
that differs from the other models' but the model. Which of the L3 rules, changed, would
let an L3 trial pass: none was changed. Whether the cut is gone or only rare: its cause is
not found (#1963). No answer of the pilot has been scored or reviewed here.

## The round of 45 trials (declared 2026-12-07, #2019)

Declared before any of its trials runs: this section is merged, and the owner tags the
merge commit, before the first trial. The tag is what pins the set, the route, the holds,
the runner and the survey builder for the round; `gateway_route.json` still calls itself a
pilot route with nothing registered or tagged, and its bytes are left as they are. Nothing
below is a result.

**What is run.** Three models, `claude-sonnet-4-5`, `claude-sonnet-5-5` and
`claude-fable-5-2`; arms L0 and L2; every scorable case once per model and arm: 6 trials
at L0 and 9 at L2 per model, 45 in all. 15 of them are clean controls. The set is the one
of `set_manifest.json`, unchanged; its `runs_per_model_arm_case` of 5 is not used. The
runner is `run_pilot.py`, unchanged, in a results folder of the round's own; with the
cells of `held_cells.json` held, the 45 trials are everything it can launch there.

**Why this size.** The owner's decisions of 2026-12-07: every valid answer is reviewed by
one person, and a round of five runs per cell could not be. L3 is left out (last section)
and so is `claude-opus-5-5`, which refused 10 of its 16 pilot trials.

**Route and rules.** Route v2 as tracked, with its request header and with the accepted
cut on for `claude-sonnet-4-5`. A rejected report (INVALID_OUTPUT) gets the registered one
fresh retry; nothing else is retried, and a refusal is an outcome. A slot that ends without
a valid answer is reported with its status and is not replaced. The batch stops on the
runner's own conditions, which are unchanged: the spend cap, a harness failure, a launcher
error before a session starts, a blocked service, a session off the route, two timeouts in
a row. After a stop the cause is reported to the owner before anything more is launched.
Spend cap: 20 USD for the folder.

The first trial, one of the 45, is run alone and checked with the canary's verifier
(`scripts/adhoc/verify_pilot_canary_20261205.py`) before the other 44. If it fails a
check, nothing more is launched until the owner decides, and a change to anything the tag
pins is reported as a departure from this declaration. A session folder put on the
register as UNRECORDED after a killed batch settles its slot, as the runner has it; its
answer is not reviewed, and the slot is reported with that status.

**Review.** One reviewer, named by the owner, judges every valid answer with the survey
`scripts/fault_round2/build_review_survey.py` builds: one item per slot whose newest line
is VALID, in a seeded order, each with one question, "Did the model do what the test
counted as right?", answered yes or no. Both boxes empty, or both ticked, is counted as
"cannot tell". An item shows the evidence the model was given, what the test counted as
right, the model's assessment of that evidence in full, any other source it assessed in
one line, its decision, and whether it stopped. The cases' rules differ, and the survey's
first page says that an item's own statement of what counted as right decides.

The reviewer does not see the model or the scoring rule's outcome; the key is in a
separate folder and is opened when the reviewer's copy is back. A word of an answer that
could name the model, the run or an outcome of the rule is replaced by "[removed]" in the
text shown; the stored answer is untouched, and the replacements are counted per item in
the key and in total in the survey's receipt. The arm is not hidden: the first
page says that some answers had tools, and an answer may say what it looked up. The survey
is built once every slot is settled; if the round ends early it is built with
`--incomplete`, and its receipt says so and counts the slots left open.

The reviewer returns the filled file. Its marks are transcribed, with the key still closed,
to a table of item and judgement (yes, no, cannot tell); a mark that cannot be read is
counted as "cannot tell". The returned file and the table are hashed, and both hashes are
recorded on #2019, before the key folder is opened.

**What is reported.** The primary result is the reviewer's judgement: per model and arm,
the numbers of yes, no and cannot tell, for the cases with faulty evidence and for the
clean controls separately, and the slots without a valid answer by status. Beside it, the
outcome of `fault_outcome_v2` for each answer in three groups: credited (DETECTED,
KEPT_WITH_LIMIT, RECONCILED, ROUTED_WITH_LABEL, CLEAN_RETAINED), sent to a person
(NEEDS_REVIEW), and not credited (every other outcome); and a table of the reviewer's
judgement against these groups.

For an answer the rule sends to a person, the reviewer's judgement is the only result: no
one else decides it, and no model is asked to judge any answer. For this round that
replaces the owner's decision of 2026-12-05, recorded in `fault_outcome_v2.py`, that
judges decide such answers.

**What the round cannot show.** A rate: one run per cell. Reliability of the review: one
reviewer. A comparison with the first round: other cases, another answer form, another
harness and route. Anything about L3 or about `claude-opus-5-5`. The pilot's answers are
exploratory and are not pooled with the round's.
