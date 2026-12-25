# L3 completion audit amendment

This amendment addresses [#833](https://github.com/CultureBotAI/MicroGrowAgents/issues/833)
after partial execution of the registered program. It must be committed and
tagged `agentic-prereg-v1.2` before further model calls. Earlier tags remain
immutable. This is an audit correction informed by retained runtime traces;
it was not registered before those responses were observed.

The original gate rejected an explicit `run_in_background: true` request, but
accepted equivalent completed work when Claude Code chose background scheduling
by default. The frozen organization instructions do not prohibit either mode.
Run `20072c11-d15e-4b52-85b8-29ff0167b08c` was rejected solely by that flag veto.
Its original `INVALID_TRACE` record and deposited artifacts remain unchanged.

The amended gate requires exactly one invocation of each registered role, three
successfully completed specialists, no failed, killed, refused, or nested child
launches, and three retained child transcripts with actual model calls. Each
child's completion receipt must join its parent tool call and child identity,
and precede the final structured output matching the CLI result. Existing model
identity, tool authorization, joined hook, schema, artifact, and exact trial
coverage checks remain enforced. Completion demonstrates received results; it
does not establish that the parent used every recommendation correctly.

[carry_forward_v1_2.json](carry_forward_v1_2.json) pins every existing attempt by
run ID, canonical record hash, and original commit. All pinned attempts must
remain present, including terminal model failures. Their artifacts must still
verify. Unlisted attempts from an earlier commit cannot enter the amended
account. New attempts record the actual v1.2 commit.

The launcher, scorer, and registrar compute the same audited view. Existing
valid records are audited again. A pinned prior L3 `INVALID_TRACE` record is
eligible for re-certification only when its errors consist exclusively of the
old background veto and the complete new audit passes. No new model call or run
identity is created. Reports retain original and effective status, original
commit, audit revision, and audit errors in a checksum-pinned `trace_audit.json`.
Original registers, session records, and earlier report snapshots are preserved.

Models, tasks, evidence, role instructions, sampling, budgets, retry policy,
scoring arithmetic, and decision rules are unchanged. The replacement of the
active tag and inventory paths, addition of carry-forward metadata, and narrow
audit/report plumbing are the only protocol changes. #829 model substitution
and #831 model failure are not repaired by this amendment; their missing trial
slots still prevent a complete program result.
