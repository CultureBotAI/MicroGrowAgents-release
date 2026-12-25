# Harness traces — the prospective account of model calls (#727)

The LLM in this system is the coding-agent harness that invokes the deterministic
components; no class under `agents/` constructs a prompt or calls a model
(`docs/architecture/agent_inventory.md`). The
[historical recovery audit](HISTORICAL_ACTIVITY_RECOVERY.md) records recovered
native sessions and user history by activity. Full historical input versions,
context, and some attribution remain unresolved in
[`gap:missing_llm_invocation_detail`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/gaps/missing_llm_invocation_detail.yaml).
Its negative findings apply only to accessible searched sources, including hidden
and ignored files; they do not establish permanent loss.

This guide describes the Claude Code trace hook and transcript depositor. The
current evaluation uses a separately registered Codex trace adapter; its
[execution notes](AGENTIC_EXECUTION_NOTES.md#current-execution-state) own the active
configuration and retained account. Both mechanisms preserve inspectable traces;
a prospective run does not reconstruct missing historical context.

## What is captured, by whom

| file (under `data/provenance/harness_traces/<session_id>/`) | written by | carries | deposit? |
|---|---|---|---|
| `tool_calls.jsonl` | `scripts/provenance/harness_trace_hook.py`, live, on `PreToolUse`, `PostToolUse`, and `PostToolUseFailure` | timestamp, event, session and agent IDs, tool-use ID, tool, input/output hashes, failure flag, a redacted ≤120-char summary, redacted cwd and transcript path | yes |
| `transcript.jsonl` | `just trace-session` at the end of a run | the harness transcript **verbatim** — prompts, model outputs, tool payloads | **no** — local only; its SHA-256 is in the summary |
| `subagents/agent-*.jsonl` | `just trace-session` | this session's delegated transcripts, copied and hashed individually | **no** — local only |
| `model_calls.jsonl` | `just trace-session` | one record per assistant message: timestamp, model id, request id, content-block types, tool names, **SHA-256 of each tool-use input** (joins the tool-call log), token usage — **no text** | yes |
| `session_summary.json` | `just trace-session` | session id, models with counts, message / tool-use / user-turn counts, a heuristic human-turn count beside the harness-injected-turn count, first and last timestamp, tool-call-log size, transcript SHA-256 | yes |

`data/` is gitignored, so nothing here reaches git by accident; what a registered
activity deposits is the three deposit-safe files, and the transcript stays on the machine
that produced it.

The model log includes parent and child model calls, agent IDs, tool-use IDs,
input hashes, and a synthetic-message flag. Child prompts are excluded from the
parent's heuristic human-turn count. The summary records parent and child counts
and individual child-transcript hashes. Tool-use IDs distinguish repeated calls
with identical inputs; input hashes alone are not unique call identifiers.

## What a real session looked like (canary, 2026-09-11)

Run on the transcript of the session that built this instrument, `trace-session` deposited
a 12 MB transcript and derived 1,503 assistant messages across three model ids plus a
`<synthetic>` marker (harness-injected messages that were not model calls — count them out
of any concordance figure), 806 `tool_use` blocks, and — of 853 user turns at the re-run — 805 `tool_result` turns, 14
harness-injected turns (compaction summaries, task notifications) and 34 typed by a person
(`n_human_turns`, a heuristic the analyst confirms; #797). The hook, wired only for that canary, wrote one record.
Nothing from that run is deposited; it verified the path, not a result.

## Redaction happens in the hook, not afterwards

Before a record is written: the home directory becomes `~`; anything shaped like
`api_key=…`, `token=…`, `password=…`, `Authorization …` or `Bearer …` becomes
`<redacted>`; tool inputs and outputs are never written, only hashed; the summary is the
command (Bash) or the path (file tools), cut at 120 characters. A record can therefore be
read as a narrative — what ran, in what order, how long — without carrying the content.

## The hook never blocks the work it traces

On any failure (unreadable stdin, unwritable directory) the hook writes nothing and exits
0. `--strict` (used by the tests) makes it exit 1 and say why. The hook is standard-library
only and is wired with `python3`, not `uv run`, so it does not pay for an environment
resolve on every tool call.

## Wiring

`.claude/settings.json` is tracked, so the hook runs for **every** Claude Code session in
this repository on every machine that opens it. `MGA_TRACE_OFF=1` in the environment turns
it off for a session that does not want a trace. The files accumulate per session under
`data/provenance/harness_traces/` (local, gitignored) and are never rotated — a trace that
rotates is a trace with holes; `du -sh data/provenance/harness_traces` is the check. The
hook command needs `python3` on the harness's PATH; where it is missing the harness reports
a hook error and continues, and the session leaves no trace (#798).


`.claude/settings.json` (tracked) registers the hook for `PreToolUse`, `PostToolUse`, and `PostToolUseFailure` on
every tool. To trace a session you are in, nothing else is needed. At the end of a run
that is to be registered:

```bash
just trace-session <session_id>                 # transcript path read from the tool-call log
just trace-session-from ~/.claude/projects/<slug>/<session>.jsonl
```

## How a trace becomes provenance

A traced re-execution of an LLM-attributed activity (the five in #727) is registered as
an activity whose `used` names the frozen inputs, whose generated entities are the three
deposit-safe files, and whose `nondeterminism` record names the model id from
`session_summary.json`. Human interventions are the `n_human_turns` user turns in the
transcript — user turns that are neither `tool_result` turns nor harness-injected
(compaction summaries, task notifications, system reminders); the count is a heuristic, and
the analyst confirms each turn when tagging it `HUMAN_DECISION` in the manifest afterwards,
which is the class the manifests already use. Concordance with the historical decision is measured
per decision, not asserted — that is the re-execution half of #727, which this instrument
makes possible and does not itself perform.

[AGENTIC_PREREG_v1.md](AGENTIC_PREREG_v1.md) documents the prospective run launcher,
the frozen evidence and comparison references, and the required instrumentation
canaries. Its `LLMActivitySpec` account is verified by `DECISION_CONCORDANCE` from
deposited decisions and logs. Such an audit never invokes a model and does not
convert a generative activity into a deterministic replay.

## Tests

`tests/test_harness_traces_727.py`: a synthetic session produces a tool-call log with
hashes and no payloads, credentials and home paths are redacted at the hook, a broken
event never blocks, the model-call log carries ≥ 1 tool call and a model id, the human-turn
count excludes tool results, and the hooks are wired in the tracked settings without
`uv run`.
