# Scope of the metric-disclosure rule (owner decision, 2026-11-16)

This page records how far the disclosure rule behind
`gap:metric_heterogeneity_across_layers` reaches, why the gap's fields and status are
unchanged for now, and how to close it. The gap record is
[`provenance/gaps/metric_heterogeneity_across_layers.yaml`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/gaps/metric_heterogeneity_across_layers.yaml);
while the gap is open, its rendered form is in [TECHNICAL_GAPS.md](TECHNICAL_GAPS.md). The
closure is tracked in
[#1595](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1595).

## The decision

The gap's current remaining action is a disclosure audit: an independent check that
reported responses are disclosed with their recorded metric, wavelength and observation
window, on the main and the supplementary reporting surfaces. On 2026-08-12 an independent
audit left one point to the authors: whether the rule reaches derived statistics whose
metric is not restated beside them. The owner decided it on 2026-11-16:

- **Primary measurements, and every number that compares measurements,** carry their
  metric, wavelength and elapsed time once per sentence, caption or table header.
- **Derived statistics** (p, q, ρ, R², RMSE, MAE, confidence interval, percentage change)
  inherit them from that same sentence, caption or table header. They need not repeat them.

Read as one rule: each sentence, caption or table header names all three (metric,
wavelength, and elapsed time or observation window) once, and a derived statistic in that
unit inherits all three. A unit that names only one or two of them does not satisfy the
rule for the statistics in it.

Two points the decision's wording leaves open, both for the owner (#1596, #1597):

- **The list of derived statistics is the owner's wording, and nothing records whether it
  is complete.** It does not name Sobol indices, which the 2026-08-12 audit gave as one of
  its two examples, nor Kendall's tau or top-set overlap, which the same gap record uses.
- **"Percentage change" fits both bullets,** because it is also a number that compares
  measurements. Under the one-rule reading above the two bullets ask the same of it.

## What this settles and what it does not

- **Settles:** which statements an audit counts as violations, for the statistics the list
  names. A derived statistic is a violation only when its sentence, caption or table header
  does not name the metric, wavelength and elapsed time for it to inherit.
- **Does not settle:** whether the reporting surfaces now meet the rule. That audit belongs
  to the separate manuscript repository, as the gap's remediation says.
- **Changes nothing measured.** No channel role, response definition, frozen output or
  reported number moves.

## Where the scope is recorded on the gap

The scope is recorded on the gap record as a YAML comment, with a pointer to this page. A
comment was used because it does not reach the manifest:

- The builder loads gap records with a YAML parser, so comments are dropped. The parsed
  record is identical with and without the comment, and the pinned Round-2 digest test
  passes unchanged.
- `provenance/gaps/od600_is_a_placeholder_name.yaml` already carries dated comments of this
  kind.

The comment is not visible in the manifests or in the generated gap registers. If the owner
prefers no touch at all to a frozen record's file, the comment can be dropped without any
other change.

## Why the gap's fields and status are unchanged

The owner asked for the gap to be closed as scoped if the register has such a state. It
does not, and the record's fields are frozen:

1. **No scoped state.** `GapStatusEnum` in
   `src/microgrowagents/schema/provenance_manifest.yaml` allows `OPEN`, `CLOSED` and
   `WONTFIX`. `WONTFIX` is not functional: `scripts/build_current_gaps.py` knows only `OPEN`
   and `CLOSED`, and no record uses it.
2. **The fields are embedded in a pinned manifest.** The builder loads the record's fields
   verbatim into the round manifests. A change to any field changes the Round-2 manifest's
   semantic digest, which `SEMANTIC_GOLDEN` in `tests/test_provenance_builder_modules.py`
   pins. Under the manuscript-consistency freeze
   ([DESIGN_LINEAGE_ERRATA.md](DESIGN_LINEAGE_ERRATA.md)), text covered by those digests
   stays as it is until submission unless the owner grants a named exception.

## Proposed route to closure

Either after submission, or earlier if the owner grants a freeze exception for this record:

1. **Description.** Prepend a paragraph that begins `RESOLVED <date>:` and states the scope.
   The closure audit and a schema test both require the word `RESOLVED` in a closed gap's
   description.
2. **Historical text.** Keep it, and mark as history the two sentences that say the gap
   stays open (one in the description, one in the remediation). Left as they are, they
   would contradict the status, and `just audit-closed-gaps` flags "remains" and "still" in
   a closed record for review.
3. **Status.** Set `status: CLOSED`. `CLOSED` with the scope in the text is how this
   register can say "closed as scoped".
4. **Rebuild and verify** in the full order of the `sync-project-docs` skill:
   `just build-provenance-manifest`, `just gaps`, `just verify-provenance-replay`,
   `just validate-provenance-manifest`, `just verify-provenance-manifest`,
   `just audit-closed-gaps`, `just verify-frozen-baseline`, `just check-phrasings`.
5. **Re-pin** the Round-2 entry of `SEMANTIC_GOLDEN`, and show that restoring the edited
   fields recovers the previous digest. The gap is also a member of the Round-3 manifest,
   which is not digest-pinned, so no second re-pin is needed.
6. **This page.** Closing removes the gap from both generated registers, so the pointer to
   its rendered form at the top of this page must then be changed.

A new `SCOPED` status was considered and is not proposed: it would change the schema, the
gap-document builder and the closure audit for a single record.

## Decisions the owner still has to make

1. **Freeze exception:** close now, or after submission.
2. **What closes it:** the scope decision itself, or the manuscript-side audit under that
   scope. The gap's remediation says to keep it open until that audit is recorded; the
   owner's instruction of 2026-11-16 was to close it as scoped.
3. **Coverage of the list:** whether Sobol indices and rank-agreement statistics count as
   derived statistics under the rule.
