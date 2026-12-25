# Pre-execution policy binding correction for #861

The immutable `agentic-prereg-codex-v2.2` tag remains at
`b21c6f981d2f9778cfeec562f514186696504e60`. It produced no research attempts. Its
dedicated checkout setup failed before model launch because the YAML still
selected `codex_tool_policy_v2_1.json`. The synthetic probes used the intended
v2.2 policy explicitly and therefore did not test the production default binding.

This prospective patch registration uses `agentic-prereg-codex-v2.2.1` and a new
results directory. It selects `codex_tool_policy_v2_2.json` and declares
`execution.tool_policy_id=codex-isolation-v2.2`. Launch and re-audit require that
the selected file matches the declared identity. The regression test loads the
actual default configuration instead of supplying a separate policy path.
`configuration_binding_validation_v2_2_1.json` pins input preparation for all
42 distinct trial configurations (one per replicate group), with zero model
calls, plus re-audit of the retained final synthetic sessions.

All scientific inputs, prompts, models, sampling, order, deadlines, treatment,
scoring and stopping rules are unchanged. The two v2.2 catalogs and the eight
final synthetic roots/six specialists in `codex_surface_validation_v2_2.json`
remain the exact intended interface. Recheck that the corrected configuration
selects those catalogs for each arm and model before research. The existing
OpenAI/Codex payload approval remains effective; no Anthropic calls are allowed.

There is no v2.2 research register to carry forward. Both earlier executed Codex
cohorts remain excluded and preserved under the dispositions in
[the v2.2 amendment](amendment_codex_v2_2.md). Do not move an earlier tag or treat
this patch as permission to retry an earlier terminal attempt.
