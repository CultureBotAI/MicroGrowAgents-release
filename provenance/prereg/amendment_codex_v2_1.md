# Codex tool-boundary correction for #855

This amendment is prospective for `agentic-prereg-codex-v2.1`. Freeze the new
inventory under that immutable tag before further research responses. The v2
cohort stopped after four attempts: three valid ladder trials and one rejected
Sol L2 attempt. All four records, their original statuses and artifacts remain
pinned in `prior_codex_v2_1.json`. No attempt is retried, reclassified, pooled or
carried forward. Start all 210 slots in a separate results directory.

The evidence, scientific prompts, historical fidelity labels, two model IDs,
reasoning effort, schemas, deterministic controls, fault fixtures, scoring,
decision rule, seed and trial order are unchanged from
[the v2 amendment](amendment_codex_v2.md). The owner has approved the specified
payload to OpenAI through Codex/ChatGPT. That approval remains effective. No
Anthropic execution is authorized. #730 remains a separate physical bench step.

## Observed defect and disposition

The rejected attempt invoked both global MCP resource-list helpers and attempted
an empty patch. The patch was rejected; all four isolated working directories
contain no files. The two discovery calls returned empty lists, but their CLI
events could not join evidence-server receipts because Codex implements them
outside that server. The native rollout recorded the patch attempt inside Code
Mode, while the CLI stream omitted a corresponding file-change item.

The old adapter therefore did not implement its declared tool boundary. The
rejected attempt stays rejected. Removing the unintended capabilities and
changing certification alters the execution interface, so even the three valid
v2 trials are excluded from the new cohort. Their incomplete scoring snapshot
is preserved; no program decision is taken from those observations.

## Prospective runtime controls

Codex CLI remains 0.154.0 with account authentication and the OpenAI provider.
`codex_tool_policy_v2_1.json` pins a local, two-model catalog copied from the
account cache. Only `apply_patch_tool_type=null`, `shell_type=disabled`, and
`experimental_supported_tools=[]` are changed. All other selected-model metadata
is retained in the local artifact. Each root and specialist gets a verified copy
through the supported `model_catalog_json` process setting. The global account
configuration and cache are not edited.

Explicitly disable plan updates, user-input helpers, deferred executor,
permission-request tools, token-budget tools and current-time reminders, in
addition to the v2 disabled features. General shell, patch, app, browsing and
native delegation remain unavailable. The fixed three-role host-mediated
specialist treatment remains prospective.

Codex adds resource helpers whenever an MCP server exists. Only
`list_mcp_resources({})` and `list_mcp_resource_templates({})`, returning exactly
their respective empty lists, are admitted in L2/L3. Count them separately from
evidence calls. No resource content is exposed. Scoped/changed arguments, nonempty
results, resource-read attempts and other built-in calls remain terminal trace
failures. L0/L1 still admit no tools. The two empty discovery helpers cannot be
used to certify the old cohort retroactively.

The shared deadline remains 1,200 seconds and the evidence budget remains 24
admitted calls, including children. Denied evidence requests and empty discovery
are retained as attempted operations; they do not create additional admitted
evidence calls. Specialist launches retain their separate three-role bound.

## Complete dispatch evidence

Set `CODEX_ROLLOUT_TRACE_ROOT` independently for every root and child. Retain the
native trace bundle, its contiguous event stream and every referenced payload.
This records inference requests/completions, runtime tool attempts/results and
their owning Code Mode cells, including failures omitted by CLI item reporting.
Enable native executed-tool metadata as an additional diagnostic; ordinary
rollouts alone do not retain that metadata comprehensively.

Certification requires matching native response identities, complete dispatch
and cell lifecycles, exact runtime/CLI argument/result multiset joins and the
existing CLI/server receipt joins. Native exec/wait IDs are joined to runtime
cells and waits. Missing payloads, sequence gaps, unmatched tools, failed
inferences, missing terminal events or unexpected capabilities fail closed.
Model-authored JavaScript is retained, not treated as a reliable dispatch log.
Catalog hashes and the registered policy are rechecked before launch and scoring.

The original output retry and stopping rules remain. Synthetic checks use only
invented data, stay outside the trial register, and test both model interfaces,
no-tool execution and the three-specialist path before the new tag.
`codex_isolation_validation_v2_1.json` pins the six root checks and six specialist
sessions. Adversarial finding #856 additionally requires executed source to match
the native exec request after pragma removal and malformed completion shapes to
be retained as trace failures. All six checks passed re-audit after that repair.

Pre-freeze integration finding #857 corrects the final provenance registrar:
an explicit frozen configuration selects the corresponding retained-trace
validator, cohort identity and per-model harness attribution. A tagged synthetic
report verifies Codex registration, rejects borrowed configurations and substituted
native models, and preserves the existing-output guard. This changes registration
plumbing; no research output or scoring rule is changed.

The controls are grounded in the pinned official source:
[tool registration](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/tools/spec_plan.rs),
[model catalog loading](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/core/src/config/mod.rs),
[trace recording](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/rollout-trace/src/thread.rs),
and [dispatch events](https://github.com/openai/codex/blob/rust-v0.154.0/codex-rs/rollout-trace/src/tool_dispatch.rs).
