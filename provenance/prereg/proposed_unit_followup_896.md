# Proposed unit-format follow-up (#896)

Decision recorded on 2026-09-14: the owner selected Option A, one separate
40-run ladder. The exact registration and execution requirements are in
`amendment_codex_units_896_v1.md` and `agentic_prereg_codex_units_896_v1.yaml`.
Execution of the original Codex v2.2.8 account is complete in PR #911. Its
prompts, schema, converter, original scores and stopping rules remain unchanged,
and the required measurement limitation remains open under #896.

## Observed software contract

The registered proposal schema accepts free-form `unit` strings. The frozen
converter recognizes whole-string unit representations and does not interpret
qualifiers. Some valid responses consequently have missing required admissibility
measurements. Those retained slots remain part of the registered comparison;
finishing the other repetitions cannot remove their missing values.

The separate `audit_unit_compatibility.py` diagnostic reports the original strings,
their exact frozen conversion availability, matched winner coordinates and absent
defaults. It does not infer a corrected solute basis or produce substitute scores.
The original report must retain its `UNSCORABLE` comparison status where applicable.

## Option A: separate prospective ladder

Prepare and review a new immutable registration before executing 40 new ladder
slots: five repetitions of L0–L3 for each of the same two registered Codex models.
Keep the frozen evidence, deterministic controls, comparison references, scoring
arithmetic, closed-corpus tools, L3 specialist roles, budgets and no-feedback rules.

The declared format change would require each `unit` to be one bare molar
concentration token: `M`, `mM`, `uM`, `µM`, `μM` or `nM`. Keep factor names limited
to the chemical or composite identity. Put concentration qualifiers and composite
quantity-basis details only in `objective_rationale`, so they do not alter the
factor name used by the frozen exact-alias lookup. These tokens already have
numeric conversions in the unchanged frozen converter. The new schema, task
instruction and this proposal must agree on that vocabulary and qualifier
placement (#903).

This is a format-constrained follow-up, not a repair or replacement of the old
responses. Do not pool its trials with the original ladder. Retain the original
scoring failure as an observed measurement limitation. The altered instruction
may affect model choices, so the follow-up cannot establish that the original
answers would have been identical in a different format.

Before launch, the new registration must pin the complete task/schema bytes,
evidence and control identities, model catalogs, sampling plan, output namespace,
native-audit configuration and independent stopping rules. Test that a response
using an annotated unit fails the new schema and that every allowed bare token
passes the existing converter. Missing empirical measurements or unresolved
chemical identity remain unscorable; this format restriction cannot guarantee
that every scientific comparison will be measurable.

All original outcomes are available before any follow-up registration. Disclose
that timing in the new freeze and keep this follow-up distinct from the original
confirmatory comparison.

The existing 50 historical-activity slots and 120 fault slots remain their own
registered accounts and do not need repetition solely for this ladder-format
change. A final synthesis must label the different registrations and dates.

## Option B: retrospective interpretation only

Finish and retain the original registered account, then explicitly label any
manual or automated unit interpretation as retrospective. Each proposed numeric
projection must preserve the original string and be justified for the actual
solute basis, salt stoichiometry and composite identity. A leading concentration
token alone is not sufficient evidence.

Such an interpretation may describe robustness to formatting, but it cannot
replace the original preregistered C2/C3 decision or make its missing metrics
measured. With no separately registered follow-up, the required original
comparison remains unresolved. This option adds no model calls.

## Recorded decision

The owner selected the separately registered ladder and retained the original
unscorable account. If required follow-up comparisons remain unscorable, report
them as inconclusive and do not claim support from them. The existing payload
authorization and Codex-only instruction remain in force. No further scope or
destination approval is pending for this registered computational cohort.
