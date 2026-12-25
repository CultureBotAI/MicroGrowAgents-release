# Records of the Claude fault trials

**The responses and the tool calls in these files were written by an AI model. They are not covered
by the project's CC BY 4.0 data licence.** The evidence they repeat is also in
`provenance/prereg/evidence_v1` and keeps the terms of its sources.

`claude_fault_trials/` holds one file for each trial of the two registered Claude fault cohorts that
ended with a valid answer: 5 with `claude-opus-5-5` (`opus/`) and 29 with `claude-fable-5-1`
(`fable/`). Each file holds what the model was given, its tool calls and their results, its answer,
and the registered score of that answer.

Most registered trials ended with a refusal and have no valid answer, so they have no file here. The
factor-selection cohort has no valid trial. The
[account index](../agentic_program_claude_v1_execution_account.json) counts every slot. The raw
session logs, the model's reasoning, its messages between tool calls and the account details that
Claude Code adds to a session are not included.

The owner decided on 2026-12-04 that the trial records can be shared, and that these are
supplementary files in the repository. The records of the Codex trials are in the deposit instead.

To check every file against the tracked run registers, and to score every answer again, run this. No
model is called:

```bash
uv run python scripts/adhoc/claude_trial_record_20261204.py check
```
