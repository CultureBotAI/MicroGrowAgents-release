# Codex declared-tool correction for #859

This amendment is prospective for `agentic-prereg-codex-v2.2`. Freeze its
inventory under that new immutable tag before further research responses. The
v2.1 cohort stopped after two L1 attempts: Astra was recorded VALID and Sol was
INVALID_TRACE. Preserve both original statuses, all deposited artifacts and the
incomplete report in `prior_codex_v2_2.json`. Carry forward zero trials and restart
all 210 slots in a separate results directory. Do not retry or recertify either
old attempt under the new interface.

The evidence, scientific prompts, fidelity labels, two model IDs, effort,
schemas, deterministic controls, fault fixtures, scoring, decision rule, seed,
order, shared deadlines and budgets remain unchanged from the
[v2.1 amendment](amendment_codex_v2_1.md). The owner-approved OpenAI/Codex payload
and prospective host-mediated three-specialist configuration remain authorized.
No Anthropic calls are authorized. #730 remains separate physical bench work.

## Observation and cause

Sol attempted Code Mode in L1 despite the disabled host. The CLI rejected the
attempt and reported that the host was unavailable. No file was created in its
isolated working directory. Inspection of the retained inference request showed
that L1 still advertised `functions.exec`, `functions.wait`, and native
collaboration tools. These declarations occur in `additional_tools` input items,
not necessarily a top-level `tools` field.

The account catalog's `tool_mode=code_mode_only` and `multi_agent_version=v2`
override the feature switches used by v2.1. That amendment removed other built-in
tools and checked observed dispatches, but its synthetic checks did not establish
the absence of uncalled declarations. Their original records remain preserved;
they are not evidence that the new declaration requirement was satisfied.

## Prospective controls and certification

`codex_tool_policy_v2_2.json` pins two local catalogs derived from the same
two-model account snapshot. Both keep patch, shell and experimental tools
disabled and clear `multi_agent_version`. L0/L1 also clear `tool_mode`; L2/L3
retain `code_mode_only`, matching the models' supported tool interface. All other
selected-model metadata is preserved. Each root and child receives the catalog
selected for its registered arm, verified by hash and capability fields.

Explicitly disable both native collaboration versions and their mode switch.
Disable Code Mode for L0/L1 and enable its isolated host only for L2/L3. The
registered specialist treatment still uses the bounded evidence server and
separate host-launched Codex sessions. No native collaboration tool is admitted.

For each full inference request, L0/L1 must declare zero tools. L2/L3 must declare
exactly `functions.exec` as a custom tool and `functions.wait` as a function.
Unexpected, duplicate or missing declarations fail certification even when no
unregistered call was attempted. Validate both top-level tools and
`additional_tools` input items.

Codex's incremental Responses requests omit unchanged declarations and name a
`previous_response_id`. They may inherit only from a completed response already
audited in that session, and must add no declarations. An unknown parent, changed
surface or missing declarations on a full request fails closed. The existing
native/CLI/server joins, executed-source checks, artifact pins, model identity
checks, child-role bound and terminal stopping rules remain in force.

## Pre-freeze validation

Invented-data probes are excluded from research coverage. The first candidate
cleared tool metadata for every arm; the no-tool probes passed, while the tool
probes exposed a capability warning and the incremental request format. Preserve
those failed synthetic records separately. Correct catalog selection and request
inheritance before the new freeze; do not suppress CLI errors.

`codex_surface_validation_v2_2.json` pins the final synthetic checks and their
complete artifacts. Verify both model interfaces, all four arms, and all three
host-mediated specialists before tagging. No scientific prompt is changed in
response to a synthetic or research result.

The implementation follows pinned official source:
[tool-mode precedence](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/tools/mod.rs),
[tool registration](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/tools/spec_plan.rs),
and [Responses construction and incremental requests](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/client.rs).
