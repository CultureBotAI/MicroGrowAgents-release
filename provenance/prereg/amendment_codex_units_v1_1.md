# Bounded completion after the registered deadline stop (#913)

The owner explicitly requested completion after the stopped concentration-format
account was reported. This amendment is prepared after its partial outcomes were
known. It permits six missing valid slots, not a new 40-run cohort. Earlier
preregistrations, the original unscorable ladder, the completed historical/fault
accounts and the sealed stopped report remain unchanged.

## Exact authorization and retained failure

Carry forward the 35 recorded attempts from `agentic-prereg-codex-units-v1`: 34
valid observations and one timeout. Their native artifacts, original statuses,
record hashes and complete source ledger are pinned in
`carry_forward_codex_units_v1_1.json`.

One fresh attempt is authorized for `ladder:L3:secondary:::2`, whose retained
failed run is `3b270b72-737f-4172-83c5-9c8b1f3b70e7`. The failed attempt remains
`TIMEOUT`, with its partial and unknown usage retained. It is neither recertified
nor classified as a zero-usage infrastructure failure. The fresh attempt must
have identical prompt, system instructions and response schema. Its authorization
is consumed by that attempt even if it fails. No second replacement is allowed.

Run the five previously unlaunched slots in their existing registered order:
L0 primary repetition 4, L0 secondary repetition 4, L1 primary repetition 1,
L1 secondary repetition 3, and L2 secondary repetition 4. The unchanged planner
determines their order relative to the named replacement. No observed score is
used to select a slot, alter inputs or choose among valid responses.

Models, high effort, CLI version, evidence, arm-specific tools, prospective L3
roles, molar-unit schema, scoring arithmetic and deterministic controls are
unchanged. Every fresh root and its children share the same 1,200-second deadline
and 24 evidence-call budget. A new terminal failure stops execution; this
amendment does not grant another timeout exception or an increased budget.

## Separate storage and freeze

The new configuration is `agentic_prereg_codex_units_v1_1.yaml`, namespace
`agentic_units_896_v1_1`, with new results under
`outputs/agentic_program_codex_units_896_v1_1/`. Its ledger begins with byte-exact
copies of the 35 prior records; those records retain their original session
locations under `outputs/agentic_program_codex_units_896_v1/`. Only new sessions
and records use the continuation namespace. The complete old ledger and both
session inventories are checked before launch and registration. Review #914
requires a whole-file pin for this separately preserved source ledger, rather
than the legacy appendable-prefix check.

Before any new model output, review and test the implementation, configuration,
scope receipt and exact carry-forward inventory, then create and publish the
immutable `agentic-prereg-codex-units-v1.1` tag and its complete protocol inventory.
Verify both pinned model catalogs, unchanged deterministic controls, the six
pending slots and identical replacement inputs in the tagged execution checkout.
Use Codex/OpenAI under the existing payload approval. No Anthropic call is allowed.

## Reporting and interpretation

Report the original stopped state and amended completion separately. Distinguish
the 34 carried valid observations, the failed attempt and every new attempt.
If all six fresh attempts are valid, the amended account has 40 valid slots across
41 retained attempts. Do not claim that the original stop rule completed a
40-valid-run study. The continuation decision was made after partial outcomes
were known; it is not an independent blinded replication.

Apply the unchanged fixed per-model/per-endpoint C2, C3 and `program_C2` rules
only when their required measurements are complete. Report missing metrics and
model/endpoint disagreement. A measured rule outcome describes this amended,
revised-interface account; it does not retroactively repair original unit strings
or establish historical causality. Include the timeout in execution/reliability
reporting, even when the valid-response comparison can be evaluated. #730 remains
conditional and no physical experiment is included.
