---
description: Launch the independent Codex audit of docs/BENCH_GAPS.md (Claude does not mediate the result)
argument-hint: '[--model <model>] [focus text]'
disable-model-invocation: true
allowed-tools: Bash(bash:*), Bash(just:*), Read
---

Launch the Codex gap audit. **You are a launcher, not a reviewer.**

Raw slash-command arguments:
`$ARGUMENTS`

## Why you must not mediate this

`docs/BENCH_GAPS.md` and the provenance manifests were produced by Claude — by you, in
earlier sessions. This audit exists to check that work independently. If you run it,
summarise it, and decide what to relay, the independence is gone: the agent being
audited would be choosing which criticisms the user sees.

So the review is executed by `codex exec` through a shell script, and its verdict is
written to a file. Your only jobs are to start it and say where the output is.

## What to do

The script needs `.claude/prompts/VALIDATE_PROVENANCE_GAPS.md`, which is not tracked;
`docs/RELEASE_CONTENT_POLICY_AUDIT.md` says how to restore it.

Run exactly this, forwarding the user's arguments verbatim:

```bash
bash scripts/review_gaps_codex.sh $ARGUMENTS
```

Prefer `run_in_background: true` — the audit reads several large manifests.

The script refreshes `docs/BENCH_GAPS.md` first (it is generated, so a stale copy would
mean auditing a fiction) and refuses to run if the manifests cannot be built, rather
than producing an audit that looks clean because the gap section rendered empty.

## What to report

- The output path it printed, under `outputs/gap_reviews/GAP_REVIEW_<timestamp>.md`.
- Whether it exited non-zero, and the error if so.

## What NOT to do

- **Do not summarise the findings.** Point the user at the file.
- **Do not respond to criticism of the record**, agree with it, or explain it away. If
  the user asks you to act on a finding, that is a separate request — read the file
  then, on their instruction.
- Do not edit `docs/BENCH_GAPS.md`, the manifests, the generator, or the prompt as part of
  this command.
- Do not re-run with a different model to get a different answer.
