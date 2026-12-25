# Agentic program run registers

One JSONL ledger per cohort of the agentic-substantiation program (#731), with one
record per executed slot. These are the **call log** that #724 requires be inspectable:
without them a reader holding only this repository could verify a checksum but never
see the runs it pins.

| tracked ledger | cohort | records |
|---|---|---|
| `agentic_program_v2_2_1_run_register.jsonl` | original 210-slot ladder | 212 |
| `agentic_program_units_896_v1_run_register.jsonl` | stopped concentration-format ladder | 35 |
| `agentic_program_units_v1_1_run_register.jsonl` | completed amended ladder | 41 |

## Why they were not tracked before

They are written under `outputs/`, which `.gitignore` excludes wholesale (`.gitignore:177`),
alongside the session directories they reference. The execution accounts in this directory
pin each one by SHA-256, so their integrity was always provable — but only to someone who
already had the bytes. The copies here are byte-identical to the pinned originals and close
that chain inside the repository.

## What a record contains

Run identity (`run_id`, `trial_key`, `arm`, `replicate`, `phase`, `cohort`), the model and
model group, `prompt_sha256`, provider `response_ids`, `started_at`/`ended_at`, `status`,
`exit_code`, token `usage`, `human_interventions`, `trace_errors`, `runtime_diagnostics`,
and an `artifacts` map of session-relative paths to SHA-256.

It contains **no prompt text and no model output**. That is what makes the ledger
releasable while the session payloads under `outputs/` remain local; `tests/test_agentic_run_registers_724.py`
asserts the absence of payload fields so a future cohort cannot quietly turn this
provenance artifact into a transcript.

## Rules

- **Never regenerate or reformat these files.** They must stay byte-identical to the
  ledgers the sealed accounts pin. Rewriting one breaks the integrity chain and the test.
- The `artifacts`, `work_path`, `proposal_path` and `model_calls_path` values point into
  gitignored session directories. Those bytes are not in this repository; they are part of
  the data deposit tracked by #83.
- Adding a new cohort means tracking its ledger here too. The final test in the module
  fails if any tracked account pins a ledger the repository does not carry.
