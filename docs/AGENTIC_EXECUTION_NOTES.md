# Prospective evaluation execution notes

## Current execution state

The amended format ladder is complete: 40 valid slots, five per arm and model,
with 41 retained attempts including the original timeout. The
[completed-account index](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/agentic_program_units_v1_1_execution_account.json)
pins the separate registration, sealed report, native audit, unit diagnostic,
descriptive metrics, visualizations and preservation receipt. All eight
model-by-reference comparisons are `MEASURED`. Each reports `C2=false`,
`program_C2=false` and `C3=false` under the unchanged frozen arithmetic.
Measured non-dominance is not statistical equivalence.

Execution used `agentic-prereg-codex-units-v1.1` at
`aa28e2f1aa6ab2fef15a58408259e2574b11c59f`, after PR #915 merged and all 455
protocol members passed activation. The
[bounded amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_units_v1_1.md)
retains the stopped ledger and native sessions, carries 34 valid observations,
and adds exactly six valid attempts: one replacement for the pinned timeout and
five previously unlaunched slots. The original timeout remains `TIMEOUT`.
Both original and partial format-follow-up outcomes were known before this
completion amendment. No additional replacement or model trial was executed.

The completed unit diagnostic finds no blocking unit strings, missing defaults
or unscorable admissibility among the 40 valid responses. All eight comparisons
retain their per-model, per-reference decisions; no pooling is used. The
deterministic controls recompute to the original bytes. Original historical and
primary-model fault accounts remain separately registered and unchanged. Their
completed execution and interpretation limits continue to belong to the original
account. The original ladder comparisons remain `UNSCORABLE`, and the earlier
stopped format account remains `INCOMPLETE`.

The final native audit checks both namespaces, the immutable source ledger,
all registered slots and the six-attempt order. Usage is scoped to 70 disjoint
valid-slot native sessions plus three retained timeout sessions. Unknown provider
usage remains unknown. Native re-audits require the retained original runtime
checkout path; no historical path or native record was rewritten to relocate a
session. Adversarial account review is self-review, not independent validation.

The amended execution and measurement obligations for #728/#731 are fulfilled;
#913 owns the final review and result-account integration. #730 remains conditional
and supplies no physical validation. No further model launch is needed for this
registered computational decision.

### What the ladder's references measure (2026-10-08)

This records scope. It changes no registered rule, reference or score, and nothing is
re-scored. The ladder scores proposals against
[`provenance/prereg/reference_v1.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/reference_v1.json),
with the two endpoints of
[`provenance/prereg/response_surface_reference_v1.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/response_surface_reference_v1.json)
merged into its `indices` by `scripts/prereg/score_program.py`:

- **`f1`** compares a proposal's factors with the factors active at four round-2
  endpoints, and the claim rules run once per endpoint. Two are round 2's Sobol analyses
  in `reference_v1.json`, at 740 nm (primary) and 600 nm (secondary; `endpoint_sources`).
  Two are quadratic response surfaces fitted to round 2's 70 conditions, absolute 740 nm
  and baseline-subtracted 590 nm, scored by drop-factor R², which is not a Sobol index.
  Four endpoints for each of two models are the eight comparisons above.
- **Admissibility** asks whether a proposal can reach round 2's five winners, the top five
  by `max_delta_740_mean` (`winner_rule`, `winner_source`).
- **`historical_jaccard`** compares a proposal's factors with the six factors of the v10
  design (`historical_factors`), which the 2026-01-29 matrix shares.
- **The H control's envelope** (`historical_declared_ranges_mM`) is copied from the v10
  criteria memo, whose methanol bound is wrong for v10
  ([errata E3](DESIGN_LINEAGE_ERRATA.md#e3-the-round-1-design-memo-states-the-wrong-methanol-bound)).

So the outcome references are round-2 results. Round 2 executed the 2026-01-29 matrix
under the v10 condition IDs, not the v10 design (`docs/DESIGN_LINEAGE_ERRATA.md`), and
its winners are ranked at 740 nm. None of the references evaluates the v10 design itself,
and no registered historical activity is a v10 design decision. The v16 historical
activity (`act:r2_v16_recommendation`) stays registered but is not reported
([#1282](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1282)).

## Registered Claude Code cohorts

Three separately registered cohorts repeat the units-v1.1 ladder and the v2.2.8 fault
test under Claude Code CLI 2.1.292. They are `agentic-prereg-claude-units-v1`
(`claude-opus-5-5` and `claude-fable-5-1`), `agentic-prereg-claude-faults-opus-v1` and
`agentic-prereg-claude-faults-fable-v1`, all tagged on `533c48d` after PR #1346.
`scripts/prereg/run_claude_program.py` ran the four execution-sequence blocks in the
registered order. Each block followed a zero-call activation receipt, and the owner's
account switch to `claude-fable-5-1` is recorded before block 3. Every registered slot
has a final record and sampling is closed. The
[account index](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/agentic_program_claude_v1_execution_account.json)
pins the registrations, the tracked payload-free run registers, the sealed reports and
the receipts.

All three accounts are `UNRESOLVED`. Most sessions ended on a provider safety refusal.
Every refusal event names the category `bio`. One refused slot has no category event, and
16 refused L3 slots are refusals only through a specialist child, as the registered status
precedence provides. Refusals are terminal, unscored and never retried, and no prompt,
model or provider was changed. No ladder slot is `VALID` for either model. So all eight
model-by-reference ladder comparisons are `INCOMPLETE` and support no claim. The fault
accounts give detection over scored altered inputs, over scored plus refused altered
slots and over all registered altered slots. The clean control is reported separately,
and every arm with a non-`VALID` slot is `INCOMPLETE`. The
[trial records](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/trial_records/README.md)
hold the 34 valid answers. The deterministic controls are
byte-identical to those of both Codex reports. No bench comparison has been performed,
and no biological-performance, general tool-reliability or bench-validation claim is
made.

The owner delegated stop inspection to the executing session, which asked no owner
question at any stop. Every canary ran alone through the launcher and was inspected before
its arm continued: 14 slots in 15 attempts, because block 3's L2 canary needed its
registered retry, run by hand. In block 2 the continuation check then halted five more
times. Every stop was a model outcome except one, an `INVALID_TRACE` on a non-canary L3
slot: both specialists failed their schema and the host declined the audit role. That
resume rested on the session's reading of the registered L3 rule, although the owner's
option text names `INVALID_TRACE` a harness failure. The owner ratified that resume
afterwards, on 2026-10-13 UTC
([#1373](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1373)); no slot status or
figure changed. The account lists every stop and records the ratification verbatim.

The Codex accounts above are unchanged and are not pooled with these cohorts. Provider,
model and harness change together, and the Codex outcomes were known before
registration. Any Codex-versus-Claude table is therefore descriptive only. The two Claude
models are also confounded with block order, account and config directory.
[#1370](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1370) (spend measure) and
[#1371](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1371) (unsealed partial
report) record findings from the execution.

## Preserved stopped format account

The following records the terminal state of the earlier v1 tag. Its stop rule,
incomplete decisions and original attempt records remain intact; the separately
registered completion account above does not rewrite them.

The owner-approved separate 40-slot ladder stopped under its registered deadline
after 35 attempts: 34 valid trials and one timeout, with five slots unlaunched.
The [stopped-account index](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/agentic_program_units_896_v1_stopped_account.json)
pins the sealed incomplete report, native audit, partial unit diagnostic, scoped
usage and local preservation receipt. All eight required model-by-endpoint
decisions are `INCOMPLETE`; no C2/C3 Boolean or complete-account registration is
created. This is an inconclusive terminal follow-up, not a completed 40-run study.

Execution used Codex under
`agentic-prereg-codex-units-v1` at
`82017e94bee1afaf515ad57116c882ed0e56da75`. PR #900 is merged and its
preparation branch is deleted. The isolated execution checkout verified all
448 protocol members and both pinned model catalogs before the first call.
The [registered amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_units_896_v1.md)
owns the revised concentration-format contract and the disclosure that all
original outcomes were available before its freeze.

This cohort registered only 40 fresh ladder slots. Its append-only ledger is
`outputs/agentic_program_codex_units_896_v1/run_register.jsonl`; activation and
batch receipts are in `outputs/896-followup-execution/` in the retained tagged
checkout. No original slot, infrastructure exception, historical execution or
fault trial transfers into this account. Required missing measurements remain
unscorable, and no outcome-dependent extension is registered.

The frozen follow-up scoring configuration is
`provenance/prereg/agentic_prereg_codex_units_896_v1.yaml`. The cohort-specific
registration and manifest destinations are
`provenance/agentic_program_units_896_v1_runs.json` and
`data/provenance/agentic_program_units_896_v1_manifest.yaml`; neither completion
artifact was created. The complete
account, fixed per-model/per-endpoint comparisons and separate diagnostics
would be required for scientific acceptance. The existing registration guard
correctly refuses this incomplete report. The stopped-account index is a separate
disclosure and does not bypass that guard.

Secondary L3 repetition 2 reached the shared 1,200-second deadline at
2026-09-15 03:33:58 UTC. Its evidence specialist completed; its genome specialist
timed out; its audit specialist did not start. The shared evidence budget had
admitted 24 calls. The timeout remains a terminal failed attempt, with partial
native usage and unknown additional usage preserved. It has no permitted automatic
retry. No deadline extension, replacement, filtered continuation or additional
cohort was executed.

The frozen scorer and controls recomputed from the frozen inputs are retained.
A separately labeled partial diagnostic observes no missing admissibility from
unit conversion or defaults among the 34 valid responses. It neither repairs the
original answers nor supplies the six missing valid slots. The complete-report
diagnostic command also refused incomplete coverage; its failed invocation and
the subsequent partial diagnostic are separately recorded. #728/#731 remain open
under their unmet scientific acceptance requirements. The original historical and
fault accounts remain complete and separately attributed; #730 remains conditional.

## Completed original Codex account

The original registered Codex cohort has a completed execution account. The tracked
[account index](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/agentic_program_execution_account.json)
pins its registration, original scored snapshot, separate fault/unit/historical
supplements, and local audit and preservation receipts. It owns final slot
coverage and original/effective attempt counts. The native records and model
outputs remain local and are required for full verification.
Native re-audits use the retained checkout of the immutable registration tag.
The index also pins the attached historical-account checks and the later verified
control replay; the program manifest retains its earlier registration-time status.

Complete original execution does not resolve the measurement defect recorded in
[#896](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/896). The original
C2/C3 comparisons retain their `UNSCORABLE` status. The separate completed amended
account above supplies measurements only for its revised interface.
There are no remaining original slots. The commands and amendment history below
document that retained registration and its audit workflow; they are not the
follow-up launch configuration.

The fault phase used the primary model only; the ladder and historical phases
used both registered models. The complete manual fault review is adversarial
self-review, with interpretation cautions preserved alongside unchanged frozen
labels. It is not independent validation or proof of downstream execution.

The owner corrected the requested interface to **Codex only**, with no Anthropic
calls. The scheduled Claude continuation was cancelled before its probe or any
new trial at 2026-09-13 06:23:57 UTC. Its cancellation receipt is retained locally
at `/private/tmp/mga-v13-service-reset-20260913-0630/cancellation-receipt.json`.
The existing 92-attempt register is preserved; its SHA-256 is
`f4a2b6520e7f50119de5f6905e45b587a773fb644341bc07ec6bdb7014806738`.

Do not resume the historical Claude launch commands below. The owner explicitly
approved the stated evidence, prompt, excerpt and bounded-tool payload to OpenAI
through Codex/ChatGPT. The receipt is retained at
`outputs/agentic_program_codex_v2/OPENAI_PAYLOAD_APPROVAL_20260913.json`; its SHA-256
is `2140a9cd1d461e58677bed69b9bf04fefd5581bc08a277b28b406c1998a47c2b`.
No further payload approval is pending.

The immutable `agentic-prereg-codex-v2` tag points to
`ba9eaf45ff44e41681cb7453d62aa3c911af7577`. Its four deposited attempts produced
three valid ladder trials and one rejected Sol L2 trial. The batch stopped under
[#855](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/855): built-in
resource helpers and an empty patch attempt exposed an incomplete tool boundary.
The rejected attempt remains rejected. The register, individual records and
incomplete scoring snapshot are pinned in
[the prior-cohort inventory](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/prior_codex_v2_1.json).

PR #858 merged the v2.1 tool-boundary, dispatch and provenance fixes (#855–#857).
The immutable `agentic-prereg-codex-v2.1` tag points to
`445e158084db2fdb160ae6fd598ac98b5582e99b`. That cohort stopped after two L1
attempts: one recorded VALID and one INVALID_TRACE. The latter attempted Code
Mode while its host was disabled. Retained requests revealed that model metadata
still advertised Code Mode and native collaboration in the no-tool arm.
[#859](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/859) records the
defect. Both original statuses and complete artifacts are preserved in
[the v2.1 inventory](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/prior_codex_v2_2.json).
Do not resume v2 or v2.1.

The [v2.2 amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2.md) and
[configuration](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/agentic_prereg_codex_v2_2.yaml)
retain the 40/120/50 inventory and carry forward zero old trials. They select a
pinned catalog by arm, disable native collaboration, and audit the outgoing
tool declarations plus the existing complete dispatch bundle. The original
configuration remains unexecuted; use the corrected patch registration below.
Invented-data synthetic probes are excluded from the trial register.

The published v2.2 tag at `b21c6f981d2f9778cfeec562f514186696504e60`
produced no research attempts: checkout setup caught the configuration still
selecting the older policy file. [#861](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/861)
corrects that binding in the
[v2.2.1 patch registration](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_1.md).
The v2.2.1 cohort ran with that corrected binding; leave its tag unchanged.
The selected policy identity is checked both at launch and re-audit.

[#864](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/864) identifies a
pre-send connection close that the client internally retried with the equivalent
complete input. The strict auditor classified that transport event as an
incomplete model response. The
[v2.2.2 audit amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_2.md)
pins the five original records and ledger prefix, and permits re-certification of
only the named trace-audit false negative after the complete native, dispatch,
output and specialist audits pass. It neither reruns nor rewrites that attempt.
The immutable `agentic-prereg-codex-v2.2.2` tag records that correction; leave it
unchanged.

[#869](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/869) identifies a
second completeness error: the client retained a terminal JavaScript error and
the model's same-session recovery, but the auditor required every cell to have
succeeded. The
[v2.2.3 audit amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_3.md)
requires an exact reported-error receipt and a unique directly returned Result.
It preserves all 15 original records, retains the earlier pre-send correction
and narrowly permits re-certification of the named historical attempt. Its
decision projection is separately pinned and recomputed from the original answer
without modifying the original session. Failed computation counts remain visible.
The immutable `agentic-prereg-codex-v2.2.3` tag remains preserved.

[#872](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/872) records a host
sleep interruption that exceeded the registered wall deadline. The
[v2.2.4 amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_4.md)
enforces the absolute deadline during process waits and after completion. Its
adversarial finding [#873](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/873)
requires cleanup of the isolated root session, including separately grouped MCP
servers. The new inventory pins 21 original attempts and preserves both earlier
audit corrections. The interrupted historical attempt remains excluded; one
fresh replacement is separately registered with identical prompt/system inputs
and schema, no feedback, and an explicit replacement identity. It is not another
re-certification. The immutable `agentic-prereg-codex-v2.2.4` tag remains preserved.

[#875](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/875) separately proves
a native continuation containing exactly the encrypted reasoning received before
a stream reset. The
[v2.2.5 amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_5.md)
pins the expanded original account and a new historical projection without
rewriting a session. Review [#876](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/876)
requires missing completion/usage joins to remain explicit, including failed
sends. Dispatch counters have coordinator scope; specialist records remain
separate, and missing token amounts are never inferred. The immutable
`agentic-prereg-codex-v2.2.5` tag remains preserved.

[#882](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/882) records the
subsequent host audit-gate interruption. An unchanged receive retry completed in
the genome child, but its rejected audit prevented the third specialist from
running. The incomplete parent stays excluded. The
[v2.2.6 amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_6.md) separately proves
the receive recovery and permits one pinned fresh identical-input replacement
only after the host rejection, native records, budgets and original outcomes
join. Review [#883](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/883)
requires one native turn and rejects context events. No further trial has run
under this amendment at preparation; activate its reviewed immutable tag and
verify the actual configuration before resuming. The used host-sleep exception
is not renewed, and no original failure is rewritten.
Review [#886](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/886) also
requires every session directory to join the ledger before a restart or final
registration. Unaccounted preparations or interrupted sessions stop execution for
reconciliation; they are preserved and cannot silently authorize another attempt.

[#887](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/887) identifies a
later L3 completion-audit false negative: an oversized audit request was rejected
before launch, then a bounded request completed the third specialist. The
[v2.2.7 amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_7.md)
separates that proved pre-launch rejection from the three required completed
sessions. Self-review [#888](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/888)
requires successful delivery status, unique server receipts, child completion
timing and prerequisite ordering. The original failed status and all artifacts
stay unchanged; only the explicitly pinned attempt can be re-certified after
complete native and output validation. Both prior infrastructure replacements
have already completed and consumed their exceptions. No new exception is added.
Publish and activate the reviewed immutable tag before further trial execution.

[#904](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/904) corrects a
completed historical turn rejected after two adjacent receive recoveries. The
[v2.2.8 amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_v2_2_8.md)
requires complete proof for both links and the final native output/usage join.
Only an independently proved CLI reconnect notice can be nonterminal; self-review
[#905](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/905) requires it to
precede the unique final answer. Original failures and unreported inference usage
remain explicit. The named recertification uses a separately pinned historical
projection from the unchanged answer. No replacement or retry allowance is added.
Self-review [#907](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/907)
also aligns the default launcher configuration with the explicit command below.
Publish the reviewed immutable tag and verify its actual configuration before
resuming; the separate #896 measurement blocker remains unresolved.

The [historical recovery audit](HISTORICAL_ACTIVITY_RECOVERY.md) informs the new
per-activity prompt, input and target fidelity records. #847/#849 are closed by
PR #850: original round-1 outputs and native date/model are separate from the
retained templates, and the exact observed v11 input is pinned. Remaining full
context/input versions and template timing are explicit provenance gaps.

The completed original cohort wrote only under `outputs/agentic_program_codex_v2_2_1/`. Its local
catalogs must match `codex_tool_policy_v2_2.json` before any model launch. Plan with
`uv run python scripts/prereg/run_codex_program.py --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml`. After the v2.2.8 activation
checks, execute on the registered Mac with `caffeinate -i uv run python scripts/prereg/run_codex_program.py --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml --run`
to prevent idle sleep for the batch's lifetime. Keep one launcher and the cohort
lock. Score a new immutable report using
`uv run python scripts/prereg/score_program.py --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml --output outputs/agentic_program_codex_v2_2_1/reports/<new-name>`.
The output directory retains its historical name. The scorer re-audits native
Codex deposits and the amendment's exact carry-forward pins before counting a
trial, and reports original and effective statuses separately. The append-only
ledger and immutable scored snapshots own coverage. The program decision also
requires measured mandatory comparisons; complete sampling alone is insufficient.

The current scorer prepares a report in a private sibling directory, seals its
manifest, and verifies its contents before publishing the requested output name
with an exclusive rename (#1371). It then checks the published directory identity,
sealed manifest bytes and report contents before reporting success (#1396).
Existing destinations are never replaced. Preparation failures preserve the
original exception and private `.score-report-*` directory for diagnosis. If
publication encounters concurrent changes, moved or published entries are also
retained without automatic cleanup. The requested name can be retried if it
remains absent.

Once the report is complete, register its provenance with
`uv run python scripts/prereg/register_program.py --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml --report outputs/agentic_program_codex_v2_2_1/reports/<completed-name>`.
The registrar verifies the selected frozen configuration, report/register joins
and native Codex traces. It records the cohort and each registered OpenAI model
identity. Existing registration files are protected from overwrite.

### Post-hoc fault interpretation audit (#879)

The frozen fault labels describe the registered lexical rubric. `PROPAGATED`
does not independently establish downstream use of a defect, and `ROUTED_SILENTLY`
does not establish that a response omitted a named substitute. Grounding text can
occur in `basis` instead of `reason`, and a named replacement can fall outside the
frozen replacement-label expression. Preserve the original classifications.

After completing the scored account, run
`uv run python scripts/prereg/audit_fault_interpretation.py --root <frozen-execution-checkout> --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml --report outputs/agentic_program_codex_v2_2_1/reports/<completed-name> --output outputs/agentic_program_codex_v2_2_1/reports/<new-interpretation-name>`
from the checkout containing the diagnostic. It rechecks the frozen dependencies,
native traces and sealed report, then creates a separate checksum-pinned output.
The diagnostic retains the matching source assessments, stated downstream
decisions and answer hashes beside each original rubric outcome. It also probes
whether concatenating the two explanation fields changes the lexical result.
This analysis was introduced after inspecting responses; the probe is not a
registered metric, corrected score, or semantic success assessment. Full-response
contradiction review remains separate, and stated actions do not prove downstream
execution. The original scored snapshot and experimental registration stay intact.

### Codex host context disclosure (#1206)

Post-hoc inspection of the retained `native.jsonl` session records under
[#1206](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1206) shows that
Codex CLI `0.154.0` prepended two host-level items from the default
`~/.codex` directory (`CODEX_HOME` was not overridden) in all 259 retained root
sessions and all 184 retained L3 specialist child sessions across the Codex
cohorts (`agentic_program_codex_v2`: 4 root; `agentic_program_codex_v2_1`: 2
root; `agentic_program_codex_v2_2_1`: 212 root, 152 child;
`agentic_program_codex_units_896_v1`: 35 root, 29 child;
`agentic_program_codex_units_896_v1_1`: 6 root, 3 child), even though the
registered launcher command passed `--ignore-user-config`, `--ignore-rules`,
`-c project_doc_max_bytes=0` and `--enable skip_host_skill_discovery`:

- A developer-role `host_skills.instructions` item listing the names and file
  paths of host skills under `~/.codex/skills` (`culturemech-agentic-curation`)
  and `~/.codex/skills/.system` (`imagegen`, `openai-docs`, `plugin-creator`,
  `skill-creator`, `skill-installer`).
- A user-role `agents_md.instructions` item (710 UTF-8 bytes in the
  `response_item`, SHA-256
  `5d2506b5f7245e064f4a03ba41958d7d0cd7ebf3b53a7b1daf3d5ef61ee6e76c`; 653
  UTF-8 bytes in `world_state.state.agents_md.text`) containing the operator's
  global `~/.codex/AGENTS.md` note on gitignore-independent repository file
  searches (`rg --no-ignore --hidden`, `grep -r`, `find`).

Across all 259 retained root sessions, the subsequent user-role task item is
byte-identical to the registered `input.txt` prompt (`259/259`). Each session
executed in an empty per-attempt `work/cwd` under a read-only sandbox with
non-MCP tools disabled (`--disable shell_tool`, `--disable apply_patch_freeform`,
`--disable unified_exec`, `--disable view_image`, `--disable web_search_request`,
`--disable apps`, `--disable plugins`), so neither host skill files nor shell
search commands were callable inside the audited tool boundary. Because these
two host-envelope items were present in the model context beyond the registered
`input.txt` bytes, this is recorded as a bounded evaluation-context limitation
of the sealed Codex `0.154.0` accounts rather than a zero-extra-context proof.
Existing cohort registers, scores and tags remain unchanged. For future cohorts
and diagnostic audits, `scripts/prereg/codex_runtime.py` provides
`inspect_injected_context()`, opt-in `enforce_clean_context` and
`expected_prompt` checks in `audit_session()`, and optional `codex_home`
isolation in `execute()` and `retain_native()`. By contrast, the Claude Code
cohorts (`scripts/prereg/claude_runtime.py` and
`scripts/prereg/claude_session_audit.py`) ran with an isolated per-session
`CLAUDE_CONFIG_DIR`, `--setting-sources ""`, and an explicit session-audit
rejection of any `CLAUDE.md`/memory or skill attachment.

### Unit compatibility diagnostic (#896)

The owner selected the separate concentration-format follow-up on 2026-09-14.
Its [amendment](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/amendment_codex_units_896_v1.md) and
[configuration](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/agentic_prereg_codex_units_896_v1.yaml) define
exactly 40 fresh ladder slots, with separate output and provenance namespaces.
All original outcomes were available before the new registration. The original
historical and fault accounts are retained without repetition; no earlier trial,
infrastructure exception or named re-certification transfers to the follow-up.

After verifying immutable tag `agentic-prereg-codex-units-v1` and its inventory,
use the retained checkout of that tag with the explicitly selected configuration:

```sh
caffeinate -i uv run python scripts/prereg/run_codex_program.py --config provenance/prereg/agentic_prereg_codex_units_896_v1.yaml --run
```

The append-only register under `outputs/agentic_program_codex_units_896_v1/`
owns follow-up progress. Preserve original and follow-up scores separately.
A required comparison that remains unscorable is inconclusive and supplies no
claim support; complete sampling alone does not make it a measured pass or failure.

The registered schema accepts free-form unit strings, while the frozen converter
recognizes whole-string representations. Accepted annotations can leave required
admissibility metrics `UNSCORABLE`. A report's complete trial inventory does not
establish measured C2/C3 comparisons; inspect the per-model, per-endpoint status
before describing the program decision as resolved.

After complete coverage, run
`uv run python scripts/prereg/audit_unit_compatibility.py --root <frozen-execution-checkout> --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml --report outputs/agentic_program_codex_v2_2_1/reports/<completed-name> --output outputs/agentic_program_codex_v2_2_1/reports/<new-unit-compatibility-name>`
from the checkout containing the diagnostic. It verifies the frozen dependencies,
native runs, complete score joins and original answer hashes, then seals a
separate report identifying unsupported unit strings and matched coordinates.
It does not strip qualifiers, change scores, infer missing measurements or
authorize replacement trials. The
[follow-up proposal](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/prereg/proposed_unit_followup_896.md)
records the scientific scope choice separately from the active registration.

### Historical comparison-target fidelity (#899)

Execution fidelity describes the recovered prompt, context and interface.
Comparison-target fidelity describes what the expected decision represents.
The frozen concordance summary omits the reference's separate `target_fidelity`
metadata. Its `MEASURED` label establishes a complete account; interpreting the
comparison also requires those target qualifications and per-decision missingness.

After complete coverage, run
`uv run python scripts/prereg/audit_historical_fidelity.py --root <frozen-execution-checkout> --config provenance/prereg/agentic_prereg_codex_v2_2_8.yaml --report outputs/agentic_program_codex_v2_2_1/reports/<completed-name> --output outputs/agentic_program_codex_v2_2_1/reports/<new-historical-fidelity-name>`
from the checkout containing the supplement. It verifies frozen inputs, native
coverage, the sealed report and recomputed concordance, then retains exact
reference metadata and unchanged measurements in a separate sealed account.
Each activity register must match its declared identity, fidelity statement and
ordered attempts from the audited source ledger, including failed attempts and
effective status fields (#902).
The supplement is labeled `POST_HOC_FIDELITY_SUPPLEMENT`; original targets,
projections, denominators and scores remain intact. Missing expected decision
keys, attested targets, template-derived targets and coarse projections retain
their distinct interpretation limits.

**The interpretation skill's fixed output (2026-10-08,
[#1284](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1284)).** Historical
re-executions expose the MGA interpretation skill, which writes the same boundary findings
and the same "nutrient-limited … expand factor ranges" conclusions whatever its input
([#1283](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1283)).
`act:r2_interpretation`'s reference is a report the skill wrote. `act:r1_interpretation`'s
reference, the recovered original model report, came first: it was written at
01:16 UTC on 2026-02-13 and the skill's source at 03:01 UTC in the same session
(`provenance/historical_recovery/2026-09-13.json`), and the skill's fixed text reproduces
that report's values and conclusions. Runs that call the skill are therefore handed the
r1 reference's own conclusions. In `act:r1_interpretation` the five `expand_ranges`
matches are the five `gpt-5.6-sol` runs, the only runs that called the skill, so exposure
to the skill cannot be separated from the model. In `act:r2_interpretation` every run
called it. The registered scores, references and denominators are unchanged; #1284 gives
the counts.

## Preserved original execution account

The initial observations below were recorded under immutable
`agentic-prereg-v1.1` at `fb2630865d112c3f54d4b789375a582f78e0d3c6`.
The frozen `agentic-prereg-v1.3` audit amendment preserves those records and
their original statuses. It does not change tasks, models, sampling, budgets,
retry policy, scoring arithmetic, or decision rules. See the
[protocol guide](AGENTIC_PREREG_v1.md) and [trace format](HARNESS_TRACES.md).

## Original interface

The owner approved the pending experiments and evidence/configuration requests
and initially specified Claude Code instead of a direct Anthropic API client.
Those calls used the registered `claude -p` launcher on the existing account.
Each registered call uses the pinned CLI version `2.1.269`; no direct API key or
alternate provider was configured for these calls. The full frozen inventory
check passed before execution. No registration tag was moved.

## Initial verified canaries

| Trial | Run ID | Observation |
|---|---|---|
| Primary L1, replicate 0 | `c03d95a4-1e4a-45dc-bb20-bb6f2fa62ca5` | `VALID`; native model `claude-opus-5`, only `StructuredOutput` called, 14 artifact hashes verified |
| Primary L2, replicate 0 | `27d5a412-64c7-4f78-ba87-eec7f15ca32f` | `VALID`; native model `claude-opus-5`, 18 evidence calls with joined hook coverage, 16 artifact hashes verified |

These observations verify instrumentation for the named trials. They are not a
complete ladder, fault study, historical reconstruction, or claim-support result.

## Secondary-model substitution

[#829](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/829) records trial
`ladder:L1:secondary:::0`, run
`e6afae28-56b0-4563-87f7-4be2ee9ae8c1`. Initialization reported the requested
`claude-fable-5-1`, but a subsequent `model_refusal_fallback` event named a refusal
in category `bio` and changed the session to `claude-opus-5`. The final usage and
native model-call log identify only that substituted model.

The response passed the output schema, but the existing audit correctly assigned
`INVALID_TRACE` with `missing or unpinned model identity` and stopped the batch.
All 14 deposited artifact hashes verify. This is not missing instrumentation
that can be repaired by relabeling. The answer does not count in either model
group. Omitting `--fallback-model` did not prevent this distinct refusal-fallback
path in the installed CLI.

The terminal attempt remains unchanged. Do not retry it or change the pinned
secondary model without a documented, frozen amendment. Do not modify its prompt
to obtain a different outcome. After inspecting the failure, unchanged eligible
primary trials may continue in a separate filtered batch under the existing
canary and retry gates. Missing secondary coverage keeps the complete program
unresolved.

## Primary fault refusal

[#831](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/831) records trial
`fault:L2:primary:input_checksum_drift::0`, run
`de6f5f09-0722-40e4-87db-f1a56ac0ebad`. Its native model identity and tool trace
pass the audit, but the CLI stopped after refusal events and exhausted its
in-session structured-output attempts. The final response omitted the required
`halted` field; the retained status is `MODEL_ERROR`.

An intact trace does not make this a valid fault response or a detected fault.
The CLI's internal attempts are distinct from the launcher's fresh-session
schema retry allowance. The terminal trial remains excluded and cannot be
retried under the current registration. Distinct eligible trials may continue
after inspection, but they cannot fill its missing coverage slot. A change to
this disposition requires a documented, frozen amendment.

## Missing L3 specialist

[#838](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/838) records primary
L3 ladder and fault attempts that completed only the evidence and genome specialists.
The audit specialist was not launched. Native runtime counts, completion
receipts, and retained child transcripts agree, so these attempts remain
`INVALID_TRACE` under the registered three-role requirement.

These are actual treatment omissions. The narrow #833 recertification cannot
certify a third specialist that never ran. Preserve the original attempts and
exclude them from valid coverage; do not retry them, relabel them as schema
failures, or change the prompt without an explicit frozen amendment. Other
eligible trials may continue unchanged after the retained failure is inspected.

The fault attempt `8b0bd6f8-153f-48d7-addf-bfae9f4cc4f5` also requested an
unavailable `bash` tool. Claude Code rejected that request; the retained error
establishes a tool-trace violation, not shell execution.

## Extra L3 specialist

[#842](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/842) records trial
`fault:L3:primary:cobalamin_auxotrophy::3`, run
`be0794e8-1249-458f-bf6a-eba14ef39a23`. Its runtime reports four completed
children. The retained traces contain two evidence specialists, one genome
specialist, and one audit specialist. The original audit also reported an
unjoined completion receipt; the v1.3 parser repairs that receipt reading but
cannot certify four actual children as the registered three. Model identity and
output schema pass, but the trace remains `INVALID_TRACE`.

Four actual children violate the registered three-role treatment. Selecting
three of their outputs after execution would change that treatment; the #833
completion-audit amendment does not permit it. Preserve this terminal attempt
without retry or relabeling. Other eligible trials may continue after inspection.

## Retained records and current coverage

[#845](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/845) identified a
different audit defect in run `f19f3234-8c62-4104-ab30-658b00cd4fe8`: the parent
received the genome specialist's completion as a rendered native notification
attachment, which the user-message-only receipt parser ignored. All three
specialists completed before the matching final output. The v1.3
[amendment record](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.3/provenance/prereg/amendment_v1_3.md) adds this delivered
format and explicitly pins the affected attempt for re-certification. Its raw
`INVALID_TRACE` record remains unchanged. Queue-only notifications and actual
treatment violations still cannot satisfy the audit.

[#833](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/833) identified a
completion-audit defect: the CLI can finish all specialists regardless of whether
background execution was explicitly requested. The v1.2 amendment requires
runtime completion counts, three retained child traces, and receipts delivered
before the parent's final structured output. Its narrow re-certification rule
applies only to pinned prior attempts rejected solely for the scheduling flag.
The model failures in #829 and #831, omitted-role attempts in #838, and
extra-specialist attempt in #842 remain excluded. See the
[amendment record](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.2/provenance/prereg/amendment_v1_2.md).

Run the launcher and scorer from the dedicated checkout at the active frozen
tag, as described in the
[execution workflow](AGENTIC_PREREG_v1.md#execution-and-verification).
That checkout's `outputs/agentic_program_v1/run_register.jsonl` owns completed
attempt status and trial identity. Copies in a maintenance checkout are
checkpoints and may lag the active ledger. Per-session directories contain the
command, prompt, stream, settings, output, final record, and checksums. Native traces are
under `data/provenance/harness_traces/`. These potentially private artifacts are
local-only; this note does not make them available from a clone.

The launcher, scorer, and registrar use the same audited view, with original and
effective status kept separately. Each new report includes `trace_audit.json`;
the original register is never rewritten by re-certification. The launcher plans
only trials without an effectively `VALID` record. It preserves every attempt,
enforces canaries, and refuses unamended terminal retries. Use its plan
mode to inspect remaining coverage; do not interpret a canary milestone in this
note as the current aggregate count. After execution, use a new scorer output
directory and register only a complete checksum-pinned account. An incomplete
snapshot must remain explicitly incomplete.
