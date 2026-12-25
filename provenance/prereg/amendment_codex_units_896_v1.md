# Separate concentration-format ablation (#896)

The owner selected this separate 40-run ladder on 2026-09-14. Execution requires
the reviewed immutable tag and matching inventory described below. The scope
receipt is `approval_codex_units_896_v1.json`. The original v2.2.8 account is
complete, and all its outcomes were available before this registration.

## Why a separate cohort

The original proposal schema accepts unrestricted unit strings. Its frozen
converter recognizes whole-string units and cannot interpret accepted unit
annotations. Retained responses can therefore lack required admissibility
measurements. The original responses, scores and unscorable comparisons remain
unchanged. A complete trial inventory is distinct from complete measurement.

This follow-up was designed after inspecting original responses. It
prospectively evaluates a changed concentration-format instruction on new
responses, with no original trial carried forward, replaced or pooled. It cannot
establish what the original answers would have been under a different format.

## Declared change and its limits

The follow-up configuration is
`provenance/prereg/agentic_prereg_codex_units_896_v1.yaml`. It selects
`registered_phases: [ladder]` and uses a separate task and response schema:

- `prompts/ladder_task_units_896_v1.txt` retains the original task and adds the
  concentration-format instruction before any new model response.
- `proposal_schema_units_896_v1.json` requires each unit to be exactly `M`, `mM`,
  `uM`, `µM`, `μM` or `nM`. All six tokens already have numeric conversions in
  the unchanged scorer.
- Names carry only chemical or composite identity. Rationales carry final-medium,
  nominal-total, dosing and quantity-basis qualifiers, including the species
  summed in a composite. The task does not authorize an invented conversion or
  silent salt/ion substitution.

Review #903 identified that placing concentration qualifiers in `name` can break
the unchanged scorer's exact aliases. The instruction therefore reserves those
qualifiers for `objective_rationale`. This does not expand the frozen aliases:
unrecognized or untested factor identities can still leave empirical metrics
missing. Correct unit formatting does not guarantee complete claim measurement.

Requiring a molar concentration representation can affect which factors or
quantities a model proposes. It also excludes unsupported non-concentration
representations from the factor-range fields. This is an instruction-constrained
follow-up, with a changed response contract. Even a schema-valid unit token does
not independently validate chemical identity, stoichiometry or biological
meaning. Missing required measurements remain unscorable.

The factor canonicalization, molar converter, empirical references, exclusions,
deterministic D0/D1/H computations, comparison arithmetic and stability rule are
unchanged. Model schema restrictions do not rewrite the deterministic controls.

## Sampling and treatment

Collect five fresh repetitions of each of L0, L1, L2 and L3 for each registered
model, `gpt-6-astra` and `gpt-5.6-sol`: 40 valid ladder slots. Preserve each failed
attempt separately. The existing historical and fault accounts belong to the
original registration and are not repeated or attributed to this cohort.

Retain the original E bundle, bounded closed-corpus evidence tools, arm-specific
catalogs, high effort, CLI version, sampling settings and seed 731. The planner
uses its fixed ladder order, with each arm/model's replicate-zero canary counting
toward five. Run the complete declared plan; do not select an outcome-dependent
order or omit difficult slots. No success metric is supplied as model feedback.

L3 retains exactly the same prospective evidence, genome and audit specialist
roles, delivered completion requirements and native trace checks. The root and
children share the existing 1,200-second deadline and 24-call evidence budget.
No historical multi-agent configuration is claimed to have been reconstructed.

The same native-valid schema retry allowance and stopping rules apply. Earlier
infrastructure replacements and named re-certifications do not transfer to this
cohort. A timeout, model substitution, budget overrun or trace failure stops the
batch for a separately justified disposition. Preserve every preparation,
session, failed attempt and original status; no silent orphan retry is allowed.

## Registration and activation

The tag is `agentic-prereg-codex-units-v1`. Before any new model call:

1. Verify the recorded owner scope choice and original-account disclosure.
2. Review the task, schema, phase scope, configuration and reporting changes;
   run the focused and repository-required checks. Recompute D0/D1/H and verify
   their equality to the original deterministic controls.
3. Freeze all protocol dependencies in a new inventory, including exact task,
   schema, evidence, reference, tool-policy and source bytes. Keep earlier tags
   and inventories unchanged.
4. Commit and review the resulting registration, publish its new immutable tag,
   and activate a checkout of that tag with matching model catalogs. Verify the
   actual configuration and empty follow-up session inventory before launch.

The launch command after those checks is:

```sh
caffeinate -i uv run python scripts/prereg/run_codex_program.py --config provenance/prereg/agentic_prereg_codex_units_896_v1.yaml --run
```

Only Codex through the already authorized OpenAI account is permitted. The scope
decision is not a request to approve the same provider/payload destination again.
The owner has approved execution; the immutable-tag and integrity checks remain
mandatory before the first call.

## Separate accounting and interpretation

The results directory is `outputs/agentic_program_codex_units_896_v1/`.
The planner, native validator, scorer and registrar all use the declared phases.
Reports must show a 40-slot ladder inventory and no invented history/fault
coverage. Exact model/arm identities, failed attempts, original versus effective
status, empirical-reference limitations and unscorable metrics remain visible.

Score a new immutable report with the follow-up configuration and register it
using that same configuration. Its default destinations are separate:

- `provenance/agentic_program_units_896_v1_runs.json`
- `data/provenance/agentic_program_units_896_v1_manifest.yaml`

The original `provenance/agentic_program_runs.json` remains the source of the five
historical activity accounts. A follow-up registration with only ladder groups
must not replace those accounts or claim fresh historical or fault executions.

Cohort-specific activity and entity identifiers use the registered namespace
`agentic_units_896_v1`, including protocol, control and report references (#898).
The original account retains its identifiers, so joining the separate manifests
cannot equate the two cohorts' activities or outputs merely by shared names.

Apply the fixed C2/C3 rules separately to the follow-up's two model groups and
retain every per-endpoint decision. A top-level report completion label does not
turn an unscorable comparison into a measured result. Any overall program account
must name which registration supplies each observation, retain the original
ladder's measurement failure, and report model disagreement. No pooled original
and follow-up comparison or historical causal effect is claimed.

Physical bench work under #730 remains a separate conditional activity.

The owner selected one follow-up cohort for this decision. Use measured
comparisons to determine support under the fixed rules. A required comparison
that remains unscorable is inconclusive and supplies no claim support; it is
not relabeled as a measured pass or failure. No outcome-dependent extension or
replacement cohort is authorized by this registration.
