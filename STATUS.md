# MicroGrowAgents Project Status

**Last Updated:** 2026-11-16

**Upstream binary/source licensing review:**
[#1457](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1457) remains open
for exact source-incorporation evidence and licensing review of the separate
publication dependency candidate. The
[audit record](docs/UPSTREAM_BINARY_SOURCE_AUDIT.md) distinguishes verified artifact
identity from unresolved build inputs and the owner's user-downloaded-dependency
delivery preference. Component-specific notice aggregation is tracked under
[#1462](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1462). The audit does
not grant closed-source clearance or change dependencies. Its draft acquisition
inventory and component/material matrix make the remaining artifact selections,
evidence limits and licensing decisions reviewable; the audit record links both.
The bounded numerical notice supplement adds explicit source-to-material
associations. The next audit decisions are the licensing reviewer's dispositions
of historical evidence limits, applicable terms and required release materials;
these are not settled by packet integrity checks.

The audit also retains the exact Ubuntu base-image GCC runtime members' hashes,
package records and notices. This narrows runtime attribution without establishing
the final tested files or satisfaction of the unmodified-library condition.

**Completed computational evaluation:** The amended format ladder under
[#913](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/913) now has 40 valid
slots and 41 retained attempts. Its
[account index](provenance/agentic_program_units_v1_1_execution_account.json)
pins the separate registration, sealed scores, native audit, unit diagnostic,
descriptive projections and local preservation receipt. All eight fixed
model-by-reference comparisons are `MEASURED`; `C2`, `program_C2` and `C3` are
false in each. These are decisions under the registered rules, not statistical
equivalence or evidence that model assistance can never help.

The reviewed `agentic-prereg-codex-units-v1.1` tag preserves 34 valid observations
and the timeout, then adds the one explicitly authorized replacement and five
previously unlaunched slots. Partial outcomes were known before this amendment.
No missing unit/default measurement remains among the 40 valid responses.
Deterministic controls reproduce the original bytes. The original 210-slot
account and stopped format account remain unchanged; the historical and
primary-model fault accounts keep their separate attribution and limits.
The computational obligations of #728/#731 now have complete measured accounts;
#730 remains conditional and has no physical result. Review and closure evidence
belongs with #913 and the result-account pull request.

**Registered Claude Code cohorts (2026-10-12):** the units-v1.1 ladder and the v2.2.8
fault test were repeated with `claude-opus-5-5` and `claude-fable-5-1` under three
separate tags. Every slot is settled and all three accounts are `UNRESOLVED`. No ladder
comparison is measured, because every ladder slot ended as a provider safety refusal.
The figures are in the
[execution notes](docs/AGENTIC_EXECUTION_NOTES.md#registered-claude-code-cohorts) and the
[account index](provenance/agentic_program_claude_v1_execution_account.json). Follow-up:
- [#1370](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1370): fixed for future
  registrations in [run_claude_program.py](scripts/prereg/run_claude_program.py)
  (`_session_cost`) so zero-cost error results (`is_error=true`, `value == 0`) with model
  usage or turns return `None` (uncosted); the sealed v1 cohort account remains unchanged
  and already separates `error_results_reporting_zero_cost` (`3`) from `uncosted_sessions`.

**Scoring report preparation:**
[#1371](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1371) is fixed in
[PR #1397](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1397). Later scorer runs
prepare, seal and verify a private report before publishing it. Existing cohort reports
remain unchanged.

**Codex host context disclosure:**
[#1206](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1206) records that Codex
CLI `0.154.0` prepended the operator's `~/.codex/AGENTS.md` (710-byte `response_item`,
653-byte `world_state.state.agents_md.text`) and `~/.codex/skills` listing in all 259
retained root sessions and 184 L3 child sessions across the Codex cohorts even when
`--ignore-user-config --ignore-rules -c project_doc_max_bytes=0 --enable skip_host_skill_discovery`
were passed, because `CODEX_HOME` defaulted to `~/.codex`. Across all 259 root sessions,
the user task prompt matches `input.txt` bytewise (`259/259`) inside an empty read-only
`work/cwd` with non-MCP tools disabled. This bounded evaluation-context limitation is
disclosed in [the execution notes](docs/AGENTIC_EXECUTION_NOTES.md#codex-host-context-disclosure-1206),
and `scripts/prereg/codex_runtime.py` now provides `inspect_injected_context()`, opt-in
`enforce_clean_context`/`expected_prompt` auditing, and optional `codex_home` isolation
while leaving sealed cohort accounts unchanged.

**Revised deposit candidate and local staging:**
[#1440](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1440) (closed) prepares
`provenance/deposit/candidate_2026-10-15.json` (left out of the public release, #1709; 33 payload
files, 12,156,963,979 bytes, plus 42 checksum-only Round-3 entries via
`provenance/deposit/round3_primary_data_checksums_only.json` (left out of the public release, #1670)
and `art.cpkl` moved to `excluded_originals`) and stages and independently verifies all
33 payload files locally under `tmp/handoffs/codex-deposit-staging-20261015/stage`
(`docs/DEPOSIT_CANDIDATE_20261015.md`, also left out, #1709). That stage folder was removed on
2026-12-09; the page records the checks and where the surviving copies are.

**Release scope decided 2026-11-16 (owner,
[#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)):** Round 3 is not part
of this release. The candidate of 2026-11-22 was
`provenance/deposit/candidate_2026-11-22.json`: the 2026-11-19
candidate without ART's recommendations, training-fit metrics and index (#1670; the two files
behind ART's held-out score stay, #1745) and with deposit copies of the
provenance manifests (#1601, #1733); see
`docs/DEPOSIT_CANDIDATE_20261122.md`. The 2026-10-15,
2026-11-16 and 2026-11-19 records are kept as history in this repository and left out of the
public release (#1709, #1713).
*(2026-11-25, [#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805): the
2026-11-22 candidate is superseded, because ART's 590 nm run replaces the earlier run whose
two files it lists. Its dated records are kept here as history and left out of the public
release.)*
*(2026-11-26, [#1755](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1755): the successor is recorded. Until 2026-12-01 the current candidate was
`provenance/deposit/candidate_2026-11-26.json`, the only one the public tree carried: the
2026-11-22 candidate without the two files of ART's earlier run, with the two tables of
ART's 590 nm run (#1787), the approved result files and curated inputs (#1778, #1779), and
new deposit copies of the provenance manifests that mark a file a public reader does not
have `NOT_RELEASED` (#1776); see `docs/DEPOSIT_CANDIDATE_20261126.md`.)*
*(2026-12-01, owner decision of that day: until 2026-12-02 the current candidate was
`provenance/deposit/candidate_2026-12-01.json`, the only one the public tree carried; the
2026-11-26 records are history here. It applies the operator's terms of 2026-11-30 and adds
the Round-1 data ([#1846](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1846)), the
590 nm run's five files and three model objects (#1847, #1852) and the KG members under
their terms, with cleaned copies of the two edge files (#1831, #1842); 96 members, about
6.5 GB; see `docs/DEPOSIT_CANDIDATE_20261201.md`.)*
*(2026-12-02, owner decision of that day: until 2026-12-04 the current candidate was
`provenance/deposit/candidate_2026-12-02.json`, the only one the public tree carried; the
2026-12-01 candidate record, selection record, private-strings list and page are history
here. Its payload is the 2026-12-01 candidate's, byte for
byte. It corrects two of that candidate's records: the IUBMB confirmation the owner gave on
2026-11-24 is no longer listed as open
([#1866](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1866)), and the records name
records the public tree carries
([#1869](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1869)). See
`docs/DEPOSIT_CANDIDATE_20261202.md`.)*
*(2026-12-04, #1411: until 2026-12-21 the current candidate was
`provenance/deposit/candidate_2026-12-04.json`, the only one the public tree carried. It adds
the ingredient-roles table and the records of the 160 Codex trials (owner decision of
2026-12-03), and has new deposit copies of the provenance manifests (#1828); 98 members, about
6.5 GB. See `docs/DEPOSIT_CANDIDATE_20261204.md`.)*
*(2026-12-21, [#2054](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2054): until
2026-12-22 the current candidate was `provenance/deposit/candidate_2026-12-21.json`, the only one
the public tree carried. It adds one archive with the terms and citation updates of the two ingredient tables,
records their licence and the owner's clearance of 2026-12-20
(`provenance/deposit/deposit_clearance_2026-12-20.json`), carries the metric-definitions table
as regenerated for #2161, and has new deposit copies of the provenance manifests, built at
commit `c5861fd1`; 99 members, about 6.5 GB. See `docs/DEPOSIT_CANDIDATE_20261221.md`.)*
*(2026-12-22, [#2316](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2316),
[#1852](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1852): until 2026-12-23 the current
candidate was `provenance/deposit/candidate_2026-12-22.json`, the only one the public tree carried.
It adds the archive of the two fault-review surveys and the marks of the four returned copies, and
leaves out the 590 nm run's three saved model objects with the record that describes only them
(owner decision of 2026-12-22); 96 members, about 6.5 GB. See
`docs/DEPOSIT_CANDIDATE_20261222.md`.)*
*(2026-12-23, [#2334](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2334): until
2026-12-24 the current candidate was `provenance/deposit/candidate_2026-12-23.json`, the only one
the public tree carried. Its surveys archive also holds the six tables of marks and the six replies
of three model reviewers (owner decision of 2026-12-23) and replaces the archive of 2026-12-21;
every other entry was the 2026-12-22 candidate's; 96 members, about 6.5 GB. See
`docs/DEPOSIT_CANDIDATE_20261223.md`.)*
*(2026-12-24, [#2338](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2338),
[#2337](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2337): the current candidate is
`provenance/deposit/candidate_2026-12-24.json`, the only one the public tree carries. It adds one
archive with the four report folders and the two receipts that the execution account of the Codex
units cohort v1.1 indexes, one receipt as a masked copy (owner decision of 2026-12-23), and its
deposit copies of the provenance manifests were built again at commit `606501a2`, with a corrected
gap text; 97 members, about 6.5 GB. A tracked record says where each file that the three execution
accounts index is (`provenance/deposit/account_index_check_2026-12-24.json`). Nothing is uploaded.
See [`docs/DEPOSIT_CANDIDATE_20261224.md`](docs/DEPOSIT_CANDIDATE_20261224.md).)*

## Prior evaluation states (preserved)

The following entries retain the sequence of preparation, failures and amendments.
Their pending-state language describes those earlier accounts; the current
measured account is linked above.

**Authorized continuation:** [#913](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/913)
prepares the owner's request to complete the stopped format ladder. Its
[amendment](provenance/prereg/amendment_codex_units_v1_1.md) retains the 34 valid
observations and failed attempt, permits one same-input/same-budget replacement
for the pinned timeout, and runs the five unlaunched slots. It requires a new
reviewed immutable tag before execution. Self-review
[#914](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/914) adds a complete
source-ledger pin for the separate continuation namespace. The stopped account
below remains the measured state until the amended slots produce audited results.

**Current evaluation work:** [#731](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/731)
remains open because required comparisons are incomplete. The separately registered
format follow-up stopped at its fixed deadline with 34 valid trials, one timeout
and five unlaunched slots. Its [stopped account](provenance/agentic_program_units_896_v1_stopped_account.json)
retains all eight `INCOMPLETE` decisions; no C2/C3 acceptance or complete execution
registration is granted. The original account remains unchanged.
The prospective protocol, evidence exports, scoring rules, and trace
checks for #727–#729 are in [docs/AGENTIC_PREREG_v1.md](docs/AGENTIC_PREREG_v1.md),
including the pre-experiment completion-validation amendment from #825.
The owner has corrected the execution interface to **Codex only**. The scheduled
Claude continuation was cancelled before any new call; its original attempts
remain preserved. [#851](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/851)
implemented the separate Codex cohort through PR #853. The owner's explicit
OpenAI/Codex payload approval is recorded. Four v2 attempts produced three valid
ladder trials and one terminal trace failure.
PR #858 closed #855–#857: it removed unintended built-ins, retained complete
dispatch bundles, joined executed source to the native call, and made malformed
completions trace failures. Final provenance registration now uses the selected
cohort and actual model interface.
The v2.1 cohort then stopped after two L1 attempts under
[#859](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/859): account metadata
still advertised Code Mode and native collaboration in the no-tool arm.
The [v2.2 amendment](provenance/prereg/amendment_codex_v2_2.md) selects catalogs by
arm and audits outgoing declarations, including incremental requests. It preserves
all earlier attempts and starts 210 separate slots with zero carry-forward after
the new immutable tag. Current run state belongs in
[the execution notes](docs/AGENTIC_EXECUTION_NOTES.md#current-execution-state).
[#861](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/861) corrects the
default configuration's policy-file binding. The published v2.2 tag produced no
research attempts; the [v2.2.1 patch registration](provenance/prereg/amendment_codex_v2_2_1.md)
selects and verifies the intended v2.2 policy before further execution.
[#864](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/864) corrects a trace
false negative for a proved equivalent retry after a pre-send connection close.
The [v2.2.2 audit amendment](provenance/prereg/amendment_codex_v2_2_2.md) preserves
the original ledger and permits only its pinned re-certification after the full
retained-trace audit passes. Scientific rules and runtime treatment are unchanged.
Its adversarial review finding
[#865](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/865) requires exact
coverage of retained files by the artifact inventory.
[#869](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/869) distinguishes a
fully reported terminal JavaScript error from an incomplete trace. Its
[v2.2.3 audit amendment](provenance/prereg/amendment_codex_v2_2_3.md) pins the stopped
ledger, preserves original failures, and separately verifies the affected
historical decision projection. Continue only after the immutable tag and actual
configuration audit; current coverage remains owned by the execution artifacts.
[#872](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/872) repairs wall
deadline enforcement after host sleep. Adversarial finding
[#873](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/873) extends cleanup
to separately grouped MCP descendants in the owned root session. The
[v2.2.4 amendment](provenance/prereg/amendment_codex_v2_2_4.md) preserves the
interrupted attempt as excluded and registers one fresh replacement with unchanged
inputs. Use the new immutable tag only after its actual configuration audit.
[#875](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/875) adds a distinct
audit for a completed continuation from exactly retained encrypted reasoning.
Review [#876](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/876) makes
missing usage joins explicit and labels coordinator scope. The
[v2.2.5 amendment](provenance/prereg/amendment_codex_v2_2_5.md) pins the expanded
original account and a separate historical projection. Its immutable tag and all
original failures stay preserved.
[#882](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/882) records a later
L3 host audit-gate interruption. The
[v2.2.6 amendment](provenance/prereg/amendment_codex_v2_2_6.md) proves unchanged
receive recovery, keeps the incomplete parent excluded and permits one separately
pinned replacement after native verification. Adversarial finding
[#883](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/883) requires one
native turn and rejects context events. Activate only the reviewed immutable tag;
the earlier used infrastructure exception remains used.
Review [#886](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/886) stops
restarts and final registration if any session directory lacks its ledger account.
[#887](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/887) separates a
proved pre-launch task rejection from completed specialists. The
[v2.2.7 audit amendment](provenance/prereg/amendment_codex_v2_2_7.md) preserves the
stopped account and narrowly re-certifies its named unchanged L3 attempt after
native verification. Self-review [#888](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/888)
requires consistent transport status, unique receipts and child completion timing.
No replacement is added, and both earlier infrastructure exceptions remain used.
[#904](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/904) composes proved
receive recoveries ending in one completed native turn and preserves their CLI
diagnostics. The [v2.2.8 amendment](provenance/prereg/amendment_codex_v2_2_8.md)
pins the original account and the named historical decision projection.
Self-review [#905](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/905)
requires accepted reconnect notices to precede the unique final CLI answer.
[#907](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/907) binds the
launcher default to that same audit registration.
Activate only after the reviewed immutable tag and actual-configuration audit;
no replacement or additional retry allowance is introduced.
Review [#879](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/879) requires
a separate post-hoc fault interpretation audit alongside the frozen rubric;
lexical classifications must not be treated as observed downstream behavior.
The [execution notes](docs/AGENTIC_EXECUTION_NOTES.md#post-hoc-fault-interpretation-audit-879)
own its scope and command. It does not alter the active experimental registration.
The [historical recovery audit](docs/HISTORICAL_ACTIVITY_RECOVERY.md) recovers
January/February native prompts and traces plus May user instructions, and
identifies remaining input, output-attribution, and conversation gaps for #727.
[#847](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/847) separates the
original round-1 model report from the retained templates and records native
model/date evidence. Full historical analysis-input versions and the exact
template-producing invocation remain in `gap:r1_interpretation_input_versions`;
the original frozen comparison target is preserved.
Self-review [#890](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/890)
scopes that gap's target description to the preserved earlier cohort and the
active Codex definition; correcting the target does not close the input gap.
Review [#891](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/891) verifies
relocated references in the v10 validation report using the expected schema path
and matching schema bytes, while retaining substantive replay failures.
[#893](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/893) records the
corresponding semantic-golden update after verifying the exact two-field gap diff;
the complete semantic assertion and the other manifest expectations are retained.
The initial primary L1 and L2 canaries passed their native trace and artifact
checks. [#829](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/829) tracks
secondary canaries rejected after Claude Code substituted a different model.
[#831](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/831) tracks a primary
fault trial that ended on a refusal without a schema-valid response.
The v1.2 audit amendment from [#833](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/833)
certifies completed L3 specialists using retained completion evidence, preserves
all original attempts, and leaves those model failures excluded.
[#838](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/838) tracks L3
attempts that omitted the required audit specialist. These actual treatment
omissions remain excluded under the unchanged three-role requirement.
[#842](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/842) tracks an L3
fault attempt that launched a fourth specialist. This treatment change also
remains excluded; completed children cannot be selected after execution to
reconstruct the registered three-role treatment.
The canceled-route issues #829, #831, #838 and #842 are closed as not planned;
their original failures remain preserved and excluded from the Codex cohort.
The v1.3 audit correction for [#845](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/845)
recognizes delivered native completion attachments and pins the affected prior
attempt for re-certification. It preserves original records and does not change
the registered treatment or retry rules.
The registered execution account is complete; the program remains unresolved.
The [execution notes](docs/AGENTIC_EXECUTION_NOTES.md) link the authoritative
account index, sealed scores and separate diagnostics. The historical and
fault accounts retain their interpretation limits; complete execution alone
does not close #728 or #731. Adversarial self-review
[#908](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/908) corrects
the tracing guides to match the scoped historical recovery record.
Self-review [#909](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/909)
corrects the corresponding round-0 and round-2 generated notes while retaining
historical classifications, input/context gaps and original frozen records.
Review [#896](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/896)
also identifies accepted annotated unit strings that the frozen converter cannot
map. A required admissibility metric can therefore remain `UNSCORABLE` even after
all trial slots finish. The separate compatibility diagnostic preserves those
missing measurements; the [proposed follow-up](provenance/prereg/proposed_unit_followup_896.md)
distinguishes a new format-constrained ladder from retrospective interpretation.
Neither the diagnostic nor complete execution alone resolves that comparison.
Merged PR [#901](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/901) closes
[#899](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/899) and
[#902](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/902). Final accounting
requires the separate historical fidelity supplement and exact joins to the
native-audited activity registers, including original and effective failures.
PR [#900](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/900) merged
the owner-approved separate concentration-format ladder. Review findings
[#898](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/898) and
[#903](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/903) are closed;
the preparation branch is deleted. The owner selected the separate computational follow-up on
2026-09-14; no additional scope or OpenAI payload approval is pending. The
[amendment](provenance/prereg/amendment_codex_units_896_v1.md) owns its exact
scope and disclosure of previously available original outcomes. Execution used
immutable `agentic-prereg-codex-units-v1`, after all 448 protocol members and both
model catalogs passed activation checks. The registered 1,200-second deadline
stopped secondary L3 repetition 2 after its evidence specialist completed and its
genome specialist timed out; the audit specialist was not started. The retained
35 attempts contain 34 valid trials and one timeout, with five further slots
unlaunched under the stop rule. All eight fixed comparisons are `INCOMPLETE`.
The separate stopped-account audit verifies native records, identical deterministic
controls, unchanged original results and refusal of complete-account registration.
Its partial diagnostic finds measurable admissibility in all 34 valid responses;
that observation does not establish a complete or confirmatory comparison.
No timeout replacement, deadline extension or filtered continuation is authorized
by the frozen protocol. The terminal follow-up disposition is inconclusive;
#728/#731 retain their unmet scientific acceptance requirements.

## Current bench and figure work

**Bench preparation:** #730 remains conditional, and no plate has run. The precision
sensitivity and complete-block slot generator are documented in
[docs/BENCH_POWER_PREPARATION.md](docs/BENCH_POWER_PREPARATION.md). Ranked complete
recipes, the primary estimator and practical effect target, final analysis,
delivered-condition sign-off, and the collaborator slot remain prerequisites.

**Figure render fixes:** #821 and #822 are implemented with executed plate
membership checks and title-free PNG/PDF generation. Commands and artifact
validation are recorded in [docs/FIGURE_RENDERING.md](docs/FIGURE_RENDERING.md).

> **⭐ Manuscript inclusion — authoritative source of truth:**
> `docs/MANUSCRIPT_CONTRIBUTION_MAP.md`. Which agents/skills appear in the
> manuscript and Figure 1 is decided there, **trace-based** (output artifact /
> engine role / KG-DuckDB-backed core / `Success=True` trace / documented negative
> result), not by passing tests. **Do not under-count knowledge-graph-backed core
> components** (GenomeFunction, Transporter, Ingredient Co-occurrence, SQL/Sheet
> access layer) — they contribute by feeding other skills over
> `data/processed/microgrow.duckdb`, not by writing files. All manuscript/figure/
> capability reasoning must align to that map.

> **Engineering health (2026-08-22):** the full data-backed test suite is green
> (`2856 passed, 268 skipped, 1 deselected`); **ruff = 0** (was 1409). Issue #607 makes shipped source
> baseline-free under plain mypy and splits tests from maintained scripts; see
> `docs/MYPY_SCOPES.md` and `docs/CI_LINT_TYPE_DEBT.md`. See `NEXT_TASKS.md` for
> remaining work such as the blocked auxotrophy skill, GapMind integration run,
> and unified DuckDB `read_only` policy.
>
> **Manuscript-release audit (2026-07-06, finalized 2026-07-07):** a functionality
> audit classified every agent/skill by "tried + returned documented results" and
> the authors finalized the held-back set: **14 skills** (`experimental=True`) and
> **4 agents** (GapMind, GrowthCodon, KGReasoning, Reconcile — stubs/placeholders/
> dep-gated) are excluded from the manuscript release and discussed as future work.
> Release counts are now **43 skills / 24 agents** (full registry 59 / 29;
> LiteratureAgent + search-literature held back 2026-07-19 — runtime failure, no
> local-corpus fallback). See
> `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` §8 for the tracker. The held-back
> skills carry `experimental=True` (excluded via
> `SkillRegistry.discover_skills(include_experimental=False)`); the held-back agents
> carry an `# EXPERIMENTAL` marker and are dropped from the catalog. Figure 1's
> legend and all count pins are regenerated to 44/25. Full report + remediation plan:
> **`docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`**.
>
> **Provenance (2026-07-06):** curated input data now has a cryptographic
> baseline — `input_data_manifest.json` records SHA256 for every
> manuscript-critical input (ingredient CSV, references, schema, DOI corrections)
> plus a `combined_sha256` fingerprint. `just verify-data-integrity` re-hashes and
> compares (exit 1 on drift). Closes bbop-skills audit Criterion 4. Purely
> additive — no analysis outputs changed.

## Quick Summary

Two parallel workstreams are active:

1. **DBTL campaign** for *M. extorquens* AM1 ΔmxaF media optimisation —
   rounds 1 and 2 executed under the v10 condition IDs (round 1 the v10 design,
   round 2 the 2026-01-29 matrix at different factor levels, #1216). Round 3, the
   ART-guided round, was run at the bench in July 2026 (#1302). See **§DBTL Campaign
   Status** below, including what this repository records about what the paper reports.
2. **MP Medium Ingredient Properties dataset** with citation tracking — see
   **§Ingredient Properties Dataset** below.

## DBTL Campaign Status

### Rounds executed

| Round | Date | Design | Growth assay | Nd assay | Status |
|---|---|---|---|---|---|
| 0 | Jan 2026 | MP_plus knowledge-driven medium design (produced `ctrl_media`, the control every DBTL1/2 plate carries) | — (design round) | — (design round) | **formalized as DBTL0** (#518) |
| 1 | Feb–Mar 2026 | v10: Sobol pool, unblocked MaxPro selection (69 conditions × 4 reps + 12 controls = 288 runs, **3 × 96-well plates**) | OD600 @ 600 nm, 3 timepoints | Arsenazo III @ 660 nm, same 96-well layout | analysed |
| 2 | May 2026 | v10 condition IDs with **different factor levels — not a design repeat** (no condition matches its same-ID round-1 counterpart on any of the six factors, though four share all five non-methanol levels with a different round-1 condition, #1216; methanol reaches 499.9 mM vs 149.3 mM), **4 × 96-well Biolog PM08** (340 assigned wells) + orthogonal **48-well shaken-microplate** validation | Biolog PM08, 740/590 nm, 144 timepoints | Arsenazo III @ 660 nm (15 µM Nd dose), 96-well | analysed |
| 3 | Jul 10–14, 2026 | ART recs (6-factor, AUC_740): 70 media, `REE_DBTL3_01`–`70`, 4 replicates each (all four on one plate), plus 16 `ctrl_media` and 16 `MP_succinate` wells (312 wells, **4 × 96-well**). The v16 design was never plated. | Biolog Odin, 590/740 nm, 2026-07-10 to 2026-07-14 (`2026-07-10T22:21:33Z`–`2026-07-14T22:02:21Z`, 288 cycles over ~95.67 h in the operator's `biologOdin` folder; #1433) | Arsenazo III @ 650 nm, ~3/7/22 h (`07142026 DBTL3_Arsenazo_650nm.xlsx` created `2026-07-14T21:04:45Z`; 15 µM Nd spike; the operator's `dbtl2` README) | **analysed**; raw data registered in `data/experimental/dbtl2/` (`round3_primary_data_manifest.json`, #1314); inclusion gate evaluated 2026-10-12 (outcome in the Round-3 records, #1672); hashes, RUN_METADATA and headline values of the frozen gate and analysis outputs recorded in `provenance/round3_frozen_outputs/` (#1422; the outputs themselves stay local) |

> **What the paper reports, as far as this repository records it (2026-10-09).**
> - **Rounds 1 and 2** are reported, as is the round-0 MP_plus control (#496).
> - **ART is in the paper** (owner, 2026-10-09). The round-2 manifest records ART's
>   recommendation step (`act:r2_art_run`). Decided 2026-10-11 (owner-delegated decision,
>   #1315): report ART's numbers on their own AUC_740 basis with disclosure; do not ask for a
>   590 nm ART reanalysis; no cross-wavelength ranking against 590 nm metrics in either direction;
>   590 nm remains the standalone round-2 growth axis (#258). Builder text updates to `round2.py`
>   are deferred post-submission to avoid changing the golden hash. *(Update 2026-10-12: the owner relayed that
>   the operator would run ART with 590 nm and report back. That is a plan outside the paper's analysis,
>   not an owner decision changing it: the #1315 decision stands, and any 590 nm ART results are not part
>   of the paper's analysis unless the owner decides otherwise (#1422).)* *(Update, owner, confirmed
>   2026-11-24, #1785: the "do not ask for a 590 nm ART reanalysis" part is reversed. Current state:
>   open item 1 of [the instrument map](docs/INSTRUMENT_ASSAY_MAP.md).)*
> - *(2026-11-16: superseded. The owner took Round 3 out of this release; it belongs to the
>   follow-up paper. See `docs/DEPOSIT_CANDIDATE_20261122.md`. The record below stays as written.)*
> - **The ART-guided round 3:** the owner decided on 2026-10-12 (#1314) how it would be reported,
>   subject to a pre-specified 3-part inclusion gate; the gate's outcome is in the Round-3 records
>   (#1672). Raw measurements registered in
>   `data/experimental/dbtl2/`. Reported on ART's own AUC_740 basis at condition level with
>   disclosure, alongside 590 nm growth relative to own-plate `ctrl_media`. The hashes,
>   RUN_METADATA and headline values of the frozen gate and analysis outputs, and the code that
>   produced them, are recorded in `provenance/round3_frozen_outputs/record.json` (#1422); the
>   outputs themselves stay local.
> - **v16** was never plated and is out of the manuscript (#1282).

> **Round names differ outside this repository (#1302).**
> - **The operator's data folders:** `dbtl0` is round 1 (added 2026-10-27), `dbtl1` is round 2
>   and `dbtl2` is the ART-guided round.
> - **The chat of 2026-10-08:** the operator confirmed calling round 1 "DBTL0".
> - **ART's files:** they label the ART-guided round DBTL3.
>
> The map, with the manuscript's labels, is in `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0e. The
> operator's answers of 2026-10-08 are in §0e, and those of 2026-11-02 are in §0f.

> **DBTL0 is a design round, not a wet-lab one (#518).** `ctrl_media` is the standard
> point of the agent-driven MP_plus design, now on record as `round0_manifest.yaml`
> (`act:r0_mp_plus_design` → frozen `ent:ctrl_media_recipe`), a `PRECEDING_ROUND` of
> DBTL1. It has no growth/Nd readout of its own — the DBTL1/2 rows carry those. The
> `analyze-reasoning-trace` skill (post-release, `experimental=True`) reads the reasoning
> across DBTL0/1/2 out of the manifests: `analyze-reasoning-trace` → `reasoning_trace.{json,md}`.

> **Cultivation formats.** Both rounds' main experiments were run in **96-well**
> plates — verified from the delivered data, not from documentation: round-1
> `plate{1,2,3}.tsv` each carry 96 distinct wells (rows A–H × columns 1–12), and
> round-2's raw Biolog exports use A01–H12 with `well_assignment.xlsx` listing 96
> distinct wells across 4 plates. Round 2 additionally ran an **orthogonal 48-well
> shaken-microplate validation** (Figure 7) as a cultivation-format check.
> ✅ **CORRECTED 2026-07-31.** This read "That validation's raw data is not in the
> repository", contradicting §"Recovered artifacts" 290 lines below in this same file,
> which records that the raw workbook `05222026_top5_media_dbtl1.xlsx` was supplied on
> 2026-07-26 and that `gap:r2_48well_raw_data_missing` is CLOSED. The data is present, the
> cleaned CSVs regenerate bytewise, and Figure 7 is rebuilt from it.

(The earlier "4 plates" for round 1 conflated the 4 *replicates* per condition
with plate count; the design is 3 plates. Corrected 2026-07-25.)

### Designs generated vs designs run (2026-10-09)

Round names in brackets are those used by the bench (#1302). "DBTL0" for round 1 comes from the
owner's chat and, since 2026-10-27, from the operator's `dbtl0` folder.

| Round (bench name) | Design(s) generated for it | Generated by | Design run | Same? |
|---|---|---|---|---|
| 0 (—) | MP_plus medium, whose standard point is `ctrl_media` (2026-01-24) | MGA agent, Claude Code, analyst | No plates of its own; `ctrl_media` is the control on every later plate | Yes, as the control |
| 1 (DBTL0) | v10: unblocked MaxPro selection from a Sobol pool, 69 conditions, methanol 15–150 mM (2026-01-30) | MGA's MaxPro design agent, analyst | v10 (288 wells) | **Yes** |
| 2 (DBTL1) | Feb 2026: v11, v12 and an 8-factor v13 MaxPro design (adding Nd and citrate); the automated v14 recommendation (#585); the hand-derived v14 ranges, superseded by the v15 plan. None was run. The v13 agentic run produced analogy alternates, not a design | MGA's MaxPro design agent (v11–v13 designs, automated v14); MGA agent and Claude Code (v13 alternates); analyst (hand-derived v14, v15) | A v10 draft of 2026-01-29: v10's controls, methanol still at 15–500 mM, and biotin and thiamin still in the declared background. Its 69 points equal v9's; no condition shares a factor level with its same-ID round-1 counterpart (`docs/DESIGN_LINEAGE_ERRATA.md`) | **No**; the substitution looks unintended (#1216, `docs/DESIGN_LINEAGE_ERRATA.md`) |
| 3 (DBTL2; ART's files say DBTL3) | v16 (May 2026); ART's 70 recommendations, trained on round-2 AUC_740 | v16 matrix: MGA's MaxPro design agent (per its README; no provenance activity records it). v16 recommendation: Claude Code, analyst. ART: external JBEI tool; the manifest associates the run with ART acting for the analyst, and its index points to a collaborator's workstation | ART's 70 recipes (312 wells), by ID and count per the bench folder | **No** for v16, never plated (#1302); out of the paper (#1282). **ART: by ID and count**; designed per-well levels (`design_assigned.csv`, equal to ART's `recommendations_70.csv` in every design well) and raw reads registered in `data/experimental/dbtl2/` (#1314). The operator's README names the Hamilton Vantage build; no worklist or plating log was delivered (#1422) |

**ART is not part of MGA.** No MGA agent, skill or script imports or calls ART.
- **ART's own scripts:** the run scripts copied into `outputs/round3_recommendations/art_dbtl3/` belong to ART, not MGA.
- **Provenance:** the round-2 manifest records ART's runs as external activities of `agent:art`: `act:r2_art_run` (740 nm) and `act:r2_art_590_run` (590 nm, November 2026). The release carries only the second (#1805).
- **Analyses:** some analyses read ART's outputs.
- **MGA's own ensemble is a separate method,** and so are its Bayesian-optimisation seeds for v16.
- **Attribution:** settled by the owner on 2026-10-14 (#1317); the decision is recorded in the `EnsembleOptimizationAgent` row of `docs/MANUSCRIPT_CONTRIBUTION_MAP.md`.

### Round-2 readouts (in `outputs/`)

- **Adapter + pipeline:** `scripts/build_round2_replicate_statistics.py`
  ingests Biolog + arsenazo data into the round-1 analysis schema.
  Recipes: `just analyze-experimental-round2[-nd|-redox]`.
- **Joint biomass × Nd Pareto (same-well, t2):** on the **adopted** axis — absolute
  OD600 @ t2 from the arsenazo plate's own 600 nm channel, the same well as the Nd read
  (authors, 2026-07-29, §2.5a) — the Monte-Carlo frontier gives **4 deterministic Pareto
  winners, 1 stable** (MPOB_020, frequency 0.871) and 1 borderline (MPOB_008, 0.667).
  See `outputs/round2_mc_pareto_samewell/`.
  ⚠️ **CORRECTED 2026-08-05.** This line previously read *"8 winners (MPOB_008, _019,
  _020, _022, _024, _035, _058, _066). See `outputs/round2_3way_pareto/`."* That is the
  **three-way** frontier (Abs740 × Abs590 × Nd) behind **Table S1, which was RETIRED on
  2026-07-29** and removed from the manuscript: `Abs590` is a Biolog channel and the
  arsenazo plate has no 590 nm read, so every three-way frontier necessarily joins a
  Biolog measurement to arsenazo Nd **across plates**. Its growth axis is therefore
  740 nm by construction, which is why that directory's biomass column is now named
  `Abs740_endpoint` (relabeled from the placeholder `OD600_endpoint`, #306; it holds
  Biolog 740 nm values) (#239). Eight winners and one stable winner are not two readings of the
  same analysis — the retired one is a different, wider frontier.
- **Cross-cluster join (SAME-WELL, on OBSERVED wells; resolved 2026-08-06, #241):** growth
  and Nd are joined **per physical well** (292 wells, 1:1 on Condition_ID/Replicate/Plate/Well)
  — the arsenazo plate's own **600 nm OD600** × that plate's arsenazo **Nd** — and a condition
  is a double winner by the fraction of its **wells in the top growth cluster AND the top Nd
  cluster at the same well**. Strict (all wells joint): **MPOB_020, MPOB_063**. Majority
  (≥ ½ of wells joint): **MPOB_008, MPOB_058, MPOB_068**. Overlap with the same-well
  deterministic Pareto winners (MPOB_020/008/019/024): **MPOB_020, MPOB_008** (2). The Nd axis
  is arsenazo soluble-Nd depletion, not confirmed uptake (PQQ-Nd precipitation can mimic it,
  #287). See `outputs/round2_double_winners/`.
  ✅ **Rewritten 2026-08-06 (#241 owner decision; #301/#302 from review).** The old join used
  the **cross-plate** axis (Biolog 740 nm growth × arsenazo Nd) and reported *"only MPOB_008."*
  A first same-well attempt was **withdrawn** — it clustered synthetic replicates and counted
  growth/Nd top-cluster membership independently by condition, so it never measured same-well
  co-membership (#301). The join now clusters the **observed** per-well values (deterministic
  Ward) and requires the **same well** to be in both top clusters, and compares against the
  **same-well** deterministic Pareto set, not the retired cross-plate `pareto_3way` (#302).
  ⚠️ This does **not** rescue a plate-independent claim: each condition is on one plate, so it
  remains a within-plate co-membership statement (see `repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md`
  §2.1). The join no longer reads any Biolog channel; the separate Odin/Biolog 590-vs-740
  standalone-growth reporting is a different question (#258).
- **Round-1 vs round-2 reproducibility:** Spearman ρ ≈ 0. The modality reading
  (600 nm → 740 nm + raw abs660 → calibrated µM) is **CONTESTED 2026-08-02** —
  round 2 also changed the MEDIA, so neither modality nor biology can be isolated. See `outputs/round1_vs_round2/REPRODUCIBILITY_REPORT.md`.
- **Bayesian optimisation seeds for v16:** 10 BO suggestions; top predicted
  **Abs740** (Biolog 740 nm biomass — the axis the BO was fit on) = 0.268 vs
  round-2 best 0.265 (round-2 close to practical optimum of the 6-factor design).
  Phosphate is dominant (Sobol ST = 0.65). See
  `outputs/round2_recommendations/v16_bo_seeds.md`. *(Predicted on Biolog 740 nm,
  not the same-well 600 nm axis; #306/B6.)*
  ⚠️ **superseded for factor selection** by `v16_revised_recommendation.md`; round-3 does NOT inherit the retracted pairing — see the provenance note in `STATUS.md` §Round-3.

### Round-2 falsifiable findings (added 2026-05-15)

- **Precipitation-risk analysis** (`outputs/round2_precipitation_risk/`):
  Q/Ksp model predicted 7 of 8 Pareto winners as HIGH NdPO₄-precipitation risk.
  ⚠️ **Model REFUTED by empirical abiotic data (see next bullet).**
- **Abiotic-correction diagnostic** (`outputs/round2_abiotic_correction/`):
  An updated round-2 file with paired `abs660_abiotic_t{1,2}` was added on
  2026-05-15. The observed abiotic drift does not match the Q/Ksp ranking
  (r = +0.23, wrong sign). 54 of 62 model-HIGH-risk conditions show
  **stable** abiotic. Conversely, MPOB_058 (model-predicted MEDIUM) shows
  the strongest abiotic chemistry signal. Either precipitation completed
  before t1 (so the t1→t2 drift can't see it) or the model is mis-calibrated.
- **Uncertainty-aware MC Pareto** (`outputs/round2_mc_pareto/`):
  ~~Of the 8 deterministic Pareto winners, only 2 (MPOB_008, MPOB_058) are
  **stable under MC perturbation (freq ≥ 0.8)** of replicate σ. (This
  finding is independent of the chemistry interpretation and still holds.)~~
  **[SUPERSEDED 2026-07-26]** — two errors: at t2 exactly **one** condition
  reaches freq ≥ 0.8, not two (MPOB_008 is 0.677); and the growth axis itself
  was mismatched. See the superseded block under §"2026-05-15 (4th pass)".

**Current best-defended interpretation:** the abiotic data does not let us
declare any condition unambiguously biology or chemistry without cell-pellet
ICP-MS. The original "8 Pareto winners × 2 reps" anchor allocation in v16
remains the most defensible plan. The earlier (now-superseded) reallocation
that nominated MPOB_058 as a 4-rep biology anchor was based on the unrefuted
model and has been reverted in `outputs/round2_recommendations/v16_design_recommendation.md`.

- **Paired biology signal at t2** (`outputs/round2_t2_paired_biology/`):
  with the t1+t2 abiotic data we can compute (biotic - abiotic) at t2
  directly — the cleanest chemistry-vs-biology analysis the round-2 data
  supports. ~~**MPOB_008 is the strongest convergent biology candidate**~~ **[SUPERSEDED 2026-07-26]** — re-running the paired-biology analysis against the current t2 Monte-Carlo frequencies drops MPOB_008 from 2/3 to **1/3** (its MC frequency is 0.677, below the 0.8 threshold; the 0.97 previously quoted was a legacy t3 value). MPOB_058, MPOB_022 and MPOB_019 now tie at 2/3. Independently, MPOB_008 leaves *more* Nd than the control on its own plate (see the within-plate reanalysis). Original text follows for the record:
  (MC-stable + chem-quiet borderline + clear t2 biology signal). MPOB_058
  has a biological signal mixed with a chemical (precipitation) signal. MPOB_022 and MPOB_019 have
  a clean depletion signal + a clean abiotic signal but are MC-fragile. The other 4 winners
  show no biology signal at t2 — their t3 depletion happened after our
  paired-control window and needs t3 ICP-MS to interpret.

**Final v16 anchor allocation** (this is the converged plan; see v16 doc
for the per-condition reps): MPOB_008 = 4 reps (biology anchor),
MPOB_058/_022/_019 = 2 reps each (biology candidates needing replication
or paired ICP-MS), MPOB_024/_035/_020/_066 = 1 rep each (late-uptake
outliers, flag for ICP-MS). Total 14 anchor wells across plates.

### 2026-05-15 (4th pass): **t2 (6 h) adopted as canonical analysis endpoint**

The round-2 analysis stack now defaults to **t2** (6 h) instead of t3 (9 h)
as the endpoint timepoint. Reasoning: ⚠️ **t1 and t2 BOTH carry paired abiotic controls (340/340 non-null each); only t3 lacks one. t2 is chosen because t1's arsenazo calibration is recorded as unequilibrated and biased. Corrected 2026-08-03; this said t2 was the ONLY paired timepoint.** Superseded reasoning: only t2 has a
paired abiotic control in the round-2 data, making it the only timepoint where chemistry-vs-biology
attribution is empirically possible. All analysis scripts accept
`--endpoint-timepoint {t1,t2,t3}`; default is t2; existing t3-format
fallback retained for backward compatibility.

~~**At t2 the 3-way Pareto frontier collapses from 8 conditions to 3:**
MPOB_058, MPOB_008, MPOB_019. MC-stable: MPOB_058 only (freq 0.99).~~
Five conditions previously on the t3 frontier (MPOB_022/_066/_020/_035/_024)
fall off at t2 — their t3 winning status was driven by depletion that
happened between t2 and t3, in a window without paired abiotic data.

> ✅ **[RESOLVED 2026-07-27 — corrected result adopted.]** The wet-lab operator
> confirmed the pairing (*"when analyzing arsenazo assay, please use OD600 values that
> come from the same sample"*), and the corrected analysis is now the record:
> `claim:r2_mc_stability_samewell` asserts **MPOB_020 (0.871) as the sole MC-stable
> condition**, with MPOB_058 at 0.278 and MPOB_008 the robust carry-over at 0.667.
> `act:r2_mc_pareto` is marked SUPERSEDED; `act:r2_mc_pareto_samewell` supersedes it and
> is replay-verified. He also supplied the mechanism: the Biolog Odin does not shake
> while the arsenazo plate was shaken, so the two plates were differently aerated and
> their early growth is not comparable even at matched timepoints. Detail below.
>
> ⚠️ **[SUPERSEDED 2026-07-26 — mismatched growth axis.]** Both the frontier
> membership and the MC-stability number above were computed by pairing the
> **Biolog 740 nm growth plate** with the **arsenazo Nd plate**. Those are two
> different physical plates on two different time bases, and both label their
> columns `t1/t2/t3`: the Biolog adapter samples `[3, 24, last]` h while the
> arsenazo run is `[3, 6, 9]` h. The "t2" endpoint therefore paired **24 h
> biomass with 6 h Nd**.
>
> Recomputed against the arsenazo plate's own 600 nm read (`OD600_net`, same
> wells, same 6 h) — which is what the round-2 README and the experimentalist
> both specify for growth analysis:
>
> | condition | published axis | same-well axis |
> |---|---:|---:|
> | MPOB_058 | 0.922 | **0.278** |
> | MPOB_020 | 0.076 | **0.871** (only stable winner) |
> | MPOB_008 | 0.677 | 0.667 (unchanged) |
>
> ~~Time-aligning the Biolog instead is **not** a valid repair: at 6 h and 9 h
> its between-condition variance is *below* replicate noise (F = 0.70, 0.76),
> i.e. no signal.~~ **[CORRECTED 2026-07-27 — this sub-claim was wrong.]**
> F = 0.70 / 0.76 was not an F statistic: it ignored replicate counts and mixed
> the 16-replicate control in with 4-replicate conditions. Proper one-way ANOVA
> on per-well data shows the Biolog signal is **weak but real** on absolute
> 740 nm (6 h F(68,207) = 1.70, p = 0.0025) and **strong** on the within-well
> increment 6 h − 3 h (F = 16.30, p = 1.4e-54) — the Biolog exports are raw and
> **unblanked**, so absolute absorbance is swamped by media background.
> Time-alignment is therefore a *defensible alternative repair we did not take*.
> The same-well axis is preferred because it is **physically paired** with the
> Nd readout and because the operator instructed that pairing — not because the
> Biolog is empty. The deeper limitation stands unchanged: **round 2 never
> measured growth and Nd together at a timepoint where growth had developed**.
> Full table: `outputs/round2_growth_axis_comparison/condition_effect_anova.tsv`.
>
> **Also corrected 2026-07-27:** the corrected frontier is itself
> **endpoint-dependent**. On the increment definition of growth that the round-2
> data README recommends (`OD600_net_t2 − OD600_net_t1` vs 6 h Nd), MPOB_020
> drops to ≈0.69 and **no condition reaches the 0.8 stability threshold**. What
> survives both definitions is the *ordering* (MPOB_020 > MPOB_008 > MPOB_058)
> and the reversal relative to the retracted Biolog result. Report this as an
> **exploratory 6 h same-well biomass–Nd frontier**, not as a sole-stable-winner
> finding. The claim is recorded as `CONTESTED` in the round-2 manifest.
>
> The quoted freq 0.99 was also stale on its own terms — the published axis
> reproduces at **0.922**. See `outputs/round2_growth_axis_comparison/` and
> `docs/Qs_FOR_EXPERIMENTALISTS.md` §2 (awaiting experimentalist confirmation).

**v16 anchor allocation, post-t2** (replaces the pre-t2 allocations above):
MPOB_058 = 4 reps + ICP-MS, MPOB_008 = 3 reps, MPOB_019 = 2 reps,
MPOB_022 = 1 rep, MPOB_024/_035/_020/_066 = 1 rep each (precipitation+late-
uptake controls, flag for ICP-MS).

> ⚠️ **Superseded 2026-05-19.** This is the 13-well base only.
> `v16_revised_recommendation.md` extends it to **19 wells** by adding
> MPOB_041/_045/_068 as 2-rep kinetic anchors, and changes the factor set.
> See §"Recovered artifacts" below for the deployed Option B specification.

> 🛑 **[ON HOLD 2026-07-26 · scope corrected 2026-07-27.]** MPOB_058's 4-rep +
> ICP-MS share is the largest in this **proposed** allocation and rests on the
> superseded frontier above — it drops to a Pareto frequency of 0.278 once
> growth and Nd come from the same wells. **Do not plate this allocation as
> written.** It should be recomputed once the growth axis is confirmed
> (`docs/Qs_FOR_EXPERIMENTALISTS.md` §2a); §7c of that document flags the same hold.
>
> **Correction — no deployed allocation is inverted.** An earlier framing here
> implied the shipped v16 design gives MPOB_058 four wells to MPOB_020's one, so
> that the correction inverts it. It does not. The deployed
> `data/designs/MP_latinhypercube/plate_designs_v16_maxprooptblock_long/pipetting_protocol_v16.csv`
> has **296 rows, 70 new condition IDs at a uniform 4 replicates each, 16
> controls, and zero anchor-labelled rows**; the remaining plate positions are
> merely *reserved* for post-hoc anchors. The v16 `MPOB_020` / `MPOB_058` labels
> are new MaxPro recipes, not the round-2 anchor recipes. The 4-vs-1 split
> exists only in the proposal in `v16_design_recommendation.md`, and even there
> MPOB_058's share was justified by kinetic/chemistry confirmation as well as MC
> stability. So the correction **reopens the anchor plan; it does not entail
> moving four wells from _058 to _020** — especially since the corrected
> stability result is itself endpoint-dependent (above).

> ⚠️ **That protocol cannot be run as written (#1272, recorded 2026-10-08).**
> - **The defect:** the generator's well assignment gives most runs a well drawn for another
>   plate. Its 296 runs sit on 225 plate-wells, and 61 wells hold two to four runs.
> - **The data-collection template** keys rows by well, so 71 runs are missing from it.
> - **What is correct:** the design matrix, each run's plate and the MaxPro criterion.
> - **What to do:** the v16 generator stays unchanged. If v16 is ever plated, regenerate its
>   layout with the corrected `assign_randomized_wells` in
>   `scripts/TEMPLATE_generate_vXX_maxpro_design_long.py`.

### Round-3 (v16) planning artifacts

> ⛔ **Superseded 2026-10-08 (owner, [#1282](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1282)): v16 is not part of the
> manuscript.** That covers the v16 round-3 design, the v16 historical-agreement result of
> the agentic evaluation (`act:r2_v16_recommendation`) and panel C of Figure S3
> ([#1288](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1288)). The statements below that call the v16 design reportable, or the
> reported MGA round-3 design, are kept as the 2026-08-06 record and no longer hold. The
> rest of the 2026-08-06 scope decision stands: ART is not in the manuscript, and v16 is
> not regenerated now.

> *(2026-10-09)* Two parts of the note above have since changed:
> - **ART is in the paper** (owner, 2026-10-09). So "ART is not in the manuscript" no longer
>   holds; of that sentence, only "v16 is not regenerated now" stands.
> - **The DBTL-summary figure is not in the SI** (manuscript session, relayed by the owner).
>   That is the figure the DBTL-summary script in `scripts/figures/` labels "Supplementary
>   Figure S3", so "panel C of Figure S3" does not concern the SI.

> ⚠️ **Dated 2026-10-08 (#1302): the round-3 decisions below came after the ART-guided round 3
> had run, so they did not govern it.**
> - **What the round did:** it ran in July 2026, with CoCl₂ varied and Nd fixed at a 15 µM
>   spike.
> - **What the decisions say:** fix CoCl₂ and vary Nd (#272, #282).
>
> See `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0e.

> 🧭 **Scope decision, owner 2026-08-06 (#258/#259).** **ART specifically is NOT part of
> this manuscript** — "ART will not be a part of the publication; we will incorporate ART
> into a later round after this manuscript" — so the 740-based **ART** factor selection
> (§"Round-3 ART recommendations" below) is future work, not a paper result. *(Superseded
> 2026-10-09, this whole sentence: the owner put ART in the paper; #1314; reporting settled
> 2026-10-11, #1315.)* **The MGA v16
> round-3 DESIGN, however, IS reportable in the manuscript** *(superseded
> 2026-10-08, #1282: v16 is not in the manuscript)* — it is an MGA output (the
> Sobol + unblocked MaxPro design), distinct from ART; do not treat this whole block as excluded.
> The manuscript's growth axis is **Odin 590 nm** (740 is not migrated — it stays ART's
> own basis, out of the paper *(superseded 2026-10-09: ART is in the paper; decided 2026-10-11,
> #1315: report ART's numbers on their own AUC_740 basis with disclosure, no 590 nm ART reanalysis,
> no cross-wavelength ranking against 590 nm metrics, 590 nm remains standalone round-2 growth axis; the "no 590 nm ART reanalysis" part reversed by the owner, confirmed 2026-11-24, #1785; current state: open item 1 of [the instrument map](docs/INSTRUMENT_ASSAY_MAP.md))*). **Do NOT regenerate v16 now.** **Round-3 factor direction
> (owner, 2026-08-06): FIX CoCl₂, VARY Nd** — i.e. **Option B**. ✅ **Round-3 Nd is read by
> ARSENAZO III, not LanM (owner, 2026-08-06; #272 resolved).** Two consequences, both
> recorded (v16 not regenerated): (1) the Nd range IS limited by the arsenazo window, so the
> design's **0–30 µM Nd span is NARROWED to the arsenazo window ~0.1–10 µM** for the future
> round-3 run (owner, 2026-08-06, **#282 resolved** — narrow to the arsenazo-measurable
> window, not preserve 0–30 µM by dilution). Recorded, not applied: v16 is not regenerated
> (owner #259), so the deployed design still carries 0–30 µM; the round-3 RUN uses ~0.1–10 µM
> *(2026-11-04: this was the plan for a round 3 built on v16, which is not the round 3 that was
> run (#1282); the executed ART-guided round 3 held Nd at
> 15 µM, `docs/EXPERIMENTALIST_QS_RESOLVED.md` §0e and §0f)*;
> (2) the PQQ–Nd interference (Lumpe 2020) is a real confound — complexation/precipitation that
> lowers **soluble** Nd and biases **any** soluble-Nd assay (arsenazo AND LanM), not an
> arsenazo-specific cross-reactivity LanM would dodge — so the original "LanM avoids it"
> rationale for the PQQ-restored-to-variable decision was mistaken. ✅ **DECIDED 2026-08-06
> (owner, #275 resolved): KEEP PQQ variable** — disclose the confound and detect/quantify it
> via the assay-independent paired fractionated ICP-MS mass balance on anchors, not by fixing PQQ.
> ⚠️ **The direction REVERSES the
> 2026-08-05 B3c harvest** ("vary CoCl₂, keep Nd constant" = Option A); the current decision is
> Option B, which the deployed design already takes, so the **deployed Option B design stands as
> the reported MGA round-3 design** *(superseded 2026-10-08, #1282)* (no regeneration; the reported Nd range is 0–30 µM and the
> Nd-range decision (#282) is settled — narrow to the arsenazo window ~0.1–10 µM (recorded, not applied to the unregenerated v16); the PQQ decision (#275) is settled — keep PQQ variable, which the deployed design already is). (The earlier Option-A/Option-B framing
> tension is resolved: the current decision IS Option B, matching the deployed design.)

- **Factor-range proposal:** `outputs/round2_recommendations/v16_design_recommendation.md`
  ⚠️ **Provenance note, added 2026-08-05.** `v16_design_recommendation.md` is
  **superseded for factor selection** by `v16_revised_recommendation.md` (2026-05-19),
  and its own directory carries `RETRACTED_PAIRING.md`. What that marker retracts is
  **joint growth-vs-Nd use only** — it states explicitly that *"growth-only content is
  unaffected"*. Verified 2026-08-05 that round-3 does **not** inherit the retracted
  pairing: the revised recommendation selects factors from **Odin 740/590 kinetics**
  (`max_delta_740`, `AUC_740`, `mu_max_740`, `doubling_time_740`, `mu_max_590`), which
  are growth-only; and the DEPLOYED design
  (`plate_designs_v16_maxprooptblock_long/block_assignments_v16.csv`) allocates a
  **uniform 4 wells to all 70 conditions** — the tiered "MPOB_058 ×4, MPOB_008 ×3,
  MPOB_019 ×2" anchor plan in the superseded doc was never deployed. So no condition
  is over-weighted on the strength of the retracted ordering.
  (inherits v15 ranges, adds Nd³⁺ as a 7th factor, bumps methanol upper).
- **BO point candidates:** `outputs/round2_recommendations/v16_bo_seeds.md`
  (5 new condition recipes recommended as 2-rep anchor wells).
- **Assay alternatives report:** `outputs/round3_recommendations/nd_assay_alternatives_report.md`
  + `nd_assay_alternatives_1pager.md` — recommends lanmodulin (LanM)
  fluorescence as primary HT readout + cell-pellet ICP-MS on the
  anchor subset. ⚠️ **Not adopted:** the owner chose **arsenazo** for round-3 Nd,
  not LanM (2026-08-06, #272) — see §Round-3 for the consequences (#275).
  ⚠️ **Read the frozen round-3 memos per the corrections (#373/#378):** the local-only
  files in `outputs/round3_recommendations/` (`round3_decision_memo.md`, `v16_review.md`,
  `dbtl3_vs_v16_comparison.md`, the assay 1-pager/report) predate two CORRECTED claims —
  their "cell-pellet ICP-MS settles/confirms biology" phrasings are WRONG (only a paired
  fractionated mass balance attributes the loss —
  [§Terminology](docs/INSTRUMENT_ASSAY_MAP.md#terminology)), and their
  "measurement-modality drift, not biology drift" framing is WITHDRAWN as an attribution
  (`claim:r2_modality_drift` is CONTESTED; the cross-round comparison is
  design-confounded). Freeze status varies: the assay report and
  `v16_design_recommendation.md` are pinned manifest entities carrying these corrections;
  the other three are frozen by convention only, pinned by nothing (#387). The superseded
  `outputs/document_reviews/DOC_REVIEW_*` transcripts also carry the withdrawn modality
  framing; they are uncited by any tracked document and deliberately take no note (#378).

### Round-3 ART recommendations (added 2026-06-15)

> *(2026-10-09)* ART is in the paper (owner), so this section no longer describes a track
> outside the manuscript. The ART-guided round that ran these recommendations is in the round
> table above, with what this repository records about what the paper reports. Its data
> availability and provenance are #1314;
> its 740 nm numbers follow the #1315 reporting decision (AUC_740 basis with disclosure) if included.
> *(2026-11-16: superseded; Round 3 is outside this release, see `docs/DEPOSIT_CANDIDATE_20261122.md`.)*
> - *(2026-11-19, #1670: Round 3 and ART move to the follow-up paper.)* Round-3 results, and the outcome of the round's inclusion gate (#1314, #1672), are recorded, once, in `provenance/round3_frozen_outputs/record.json`, `provenance/round3_posthoc_counts/` and `provenance/round3_external_crosscheck/`, with their claims and issues #1422, #1426 and #1427. Those records are left out of the public release, so this file does not repeat their values.
> - *(2026-11-22, #1745: ART's held-out score stays in the release as an external comparison. 2026-11-23, #1679: ART's 70 recommendations are not in the release (#1670), so this section no longer repeats what they were. In the public tree the round-2 manifest builder ships without the records of the four ART files that are not in the release and without the three claims about the recommendations (#1756).)*
> - **Manuscript session notes (2026-10-12)**: 12 unseeded GP draws showed RMSE 0.55–0.57 absorbance·h across draws. *(2026-11-24, #1787: this note also gave the 740 nm ART run's training-fit figures. They are removed here because the 590 nm run replaces that run as ART's reported result.)*

Parallel-track to v16: a 6-factor ART (Automated Recommendation Tool,
[Radivojević et al. 2020](docs/references/papers/Radivojevic_2020_ART_NatComms_s41467-020-18008-4.pdf))
run trained on round 2's AUC_740 (Biolog 740 nm), no Nd-factor. *(Corrected 2026-10-08,
#1302: this said "combined DBTL1+2". The training table is named `dbtl12`, but all its rows are
round-2 conditions; DBTL3 is ART's own label.)* Full
artifact bundle **local-only** at `outputs/round3_recommendations/art_dbtl3/`
(gitignored `outputs/`, per the no-results-in-repo policy; this line
previously said "in-repo" — #388/N3).

- **What the release carries:** for the 590 nm run, its cross-validated metrics and its
  training table (tracked in `provenance/art_590_prediction_errors/inputs/`, so in the public
  tree; the successor deposit candidate adds them as members). For the 740 nm run, nothing
  (owner decisions of 2026-11-24 and 2026-11-25,
  [#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805)): the public tree
  leaves out its two tracked files, the public copy of the Round-2 builder is stripped of
  the run and of its metrics record, and the error supplement no longer has its rows. This
  repository keeps the run's record and files. The SHA-256 of its metrics file stays in
  `frozen_baseline.json`, as for the other ART files that do not ship (#1677).
  The bundle's index, its interpretation memo, the 70 designs (35 exploit α=0.0, 35 explore
  α=0.9), the training-fit metrics file and the model are not in the release (#1670); the
  bundle's index lists each file's role.
- **ART's reported held-out score is the 590 nm run's** (owner decision of 2026-11-24, [#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787)): a separate fit made in November 2026 without design `MPOB_001`. The score, its intervals and the condition-level comparison with the 590 nm benchmark are in [`provenance/art_590_prediction_errors/`](provenance/art_590_prediction_errors/README.md) and are not repeated here. The bundle described in this section is the 740 nm run that produced the round-3 designs; its scores are no longer the reported ones.
- **What ART recommended** is not repeated here (#1679). The round-2 manifest of record
  holds it in the claims `claim:r2_no_gain_over_record` and `claim:r2_art_narrowing`; the
  deposited round-2 copy drops both. The first is a
  statement about predictions, which stays SUPPORTED; how round 3 bears on its registered
  falsification test is recorded in the Round-3 records named at the top of this section
  (#1427, #1670). The near-duplicate scan of the designs (`qc_duplicate_scan.md`) and what the
  operator plated from it (#1302) are in the local bundle and the Round-3 records.
- **Caveat to state in any stakeholder summary:** AUC_740 is a *growth proxy*
  for the downstream REE objective (`claim:r2_auc_proxy_caveat`, SUPPORTED; round 3's arsenazo reads measure depletion, not uptake, `claim:r3_nd_depletion_not_uptake`) — confirm top hits with the true REE assay
  (and verify against the v16 Nd-aware design choices) before scaling.

### Provenance manifests (added 2026-07-24)

Round-level provenance for DBTL1 and DBTL2 — recommendations, design, and
results interpretation — is recorded as validated LinkML instances in
`data/provenance/`. See [`docs/PROVENANCE_MANIFEST.md`](docs/PROVENANCE_MANIFEST.md).

These are **local-only generated artifacts** (gitignored under `data/`, per the
local-only policy): run `just build-provenance-manifest` to produce them, then
`just verify-provenance-manifest` to re-hash every artifact and recompute the
reproducibility assessment. The schema, builder and verifier are tracked.

**Builder structure (2026-08-22, #608):** the former single 6,922-line builder is
decomposed into versioned DBTL0/1/2 owners plus shared runtime, schema-validation,
assembly, model-attribution, and orchestration modules under
`src/microgrowagents/provenance/builder/`. The tracked script is now a thin CLI adapter.
A semantic golden captured before the refactor pins record order and identity, claim
status/evidence, relationships, and replay specifications.

- **Reproducibility is computed, not asserted.** Every activity carries a
  determinism class; nondeterministic steps (LLM interpretation, human
  judgement, wet-lab execution, the ART run) must freeze their outputs under a
  SHA256, which is what lets the deterministic closure reach past them.
  Round 1: 7 of 19 activities replayable. Round 2: 37 of 47
  in the deterministic closure. *(Corrected 2026-08-10, #428: this previously
  said "6 of 13" and "11 of 17" — round 1 shrank when #412 reclassified the
  two vacuously-verified replays as boundary (smaller and true), and round 2
  grew as #101/#396 recorded the missing activities; no gate covers these
  closure counts yet, which #428 records. Updated 2026-08-15: round 2 grew
  24→28 of 33→37 when the four analyses the manifest↔manuscript correspondence
  audit found unregistered — the Det-MD ablation, the held-out ML benchmark,
  the 48-well reproduction (deterministic) and the named-response Sobol
  recompute (seeded) — were added, #552. Updated 2026-08-19: round 1 grew
  4→7 of 14→15 across two audits. #576's audit REFUTED
  gap:r1_pareto_inputs_superseded — the round-1 Pareto frontier regenerates
  bytewise from present inputs once its missing Nd entity
  (act:r1_nd_analysis) is registered and the response-surface replay pins
  the t3 endpoint explicitly (14→15 activities, +2 to the closure).
  Separately, #577's audit found act:r1_v14_recommendation misclassified
  NONDETERMINISTIC_GENERATIVE — it is a deterministic script, verified
  bytewise-reproducible, and its claimed ent:r1_pareto_frontier input was
  unevidenced and removed (+1 to the closure, no activity-count change).
  Updated 2026-08-20: round 1 grew 15→16 (#585) when act:r1_v14_proposed_ranges
  — the hand-derived design that v15 actually revises, previously unregistered
  — was added (HUMAN_JUDGEMENT, boundary; no closure change). ent:r1_v15_ranges
  had named the automated, never-executed ent:r1_v14_recommendations as its
  ancestor instead of this file; both that edge and claim:r1_expand_ranges'
  evidence, which cited the same wrong (CONTRACT-only) automated table for an
  "expand ranges upward" claim, are corrected. Round 1 grew 16→17 (#588) when
  act:r1_nd_optimization — the asezuran-directory Sobol/BO run
  act:r1_v14_recommendation actually consumed — was added (NONDETERMINISTIC_
  COMPUTATIONAL, boundary; no closure change). act:r1_v14_recommendation.used=
  and two derived_from edges had named ent:r1_sobol/ent:r1_bo_suggestions, the
  GROWTH directory's optimization outputs, instead of the asezuran ones its
  own verified replay actually reads; corrected to ent:r1_nd_sobol/
  ent:r1_nd_bo_suggestions. Updated 2026-09-09: round 2 grew 37→40 (#732,
  #733, #737) when three robustness-check activities alongside (not
  replacing) act:r2_nd_within_plate and act:r2_mc_pareto_samewell were
  registered with ReplaySpecs — act:r2_plate_blocked_response_surface
  (DETERMINISTIC), act:r2_mc_pareto_se_corrected and
  act:r2_mc_pareto_paired_bootstrap (both SEEDED_STOCHASTIC) — all three
  bytewise-VERIFIED (+3 to the closure, no activity misclassified). Updated
  2026-09-10: 40→41 (#718) when act:r2_det_md_ablation_chemical_identity
  (DETERMINISTIC, bytewise-VERIFIED on METRICS.json) was registered alongside
  act:r2_det_md_ablation — same pre-registered selection, NH4Cl no longer
  folded into (NH4)2SO4; the archived directory is untouched (+1 to the
  closure). Same day, 41→42 (#717): act:r2_held_out_benchmark_590
  (TOLERANCE_REPRODUCIBLE, ±0.003 R²) registered alongside the archived 740 nm
  act:r2_held_out_benchmark, whose own record was corrected from
  SEEDED_STOCHASTIC/BYTEWISE — which had FAILED every replay — to
  TOLERANCE_REPRODUCIBLE; both now VERIFIED (+1 new, +1 recovered). That
  failure was only partly the 0.002 scikit-learn drift REPLAY_NOTE.md
  documents: #743 found the GaussianProcess arm carried no random_state, so it
  drew restarts from the global numpy RNG and its row (R² 0.4989-0.5616 over 12
  draws, Precision@5 1.00 falling to 0.80 once) was never reproducible. All
  three estimators are seeded now, which pins the modal optimum and reproduces
  the archived row. Updated 2026-09-10: 42→43 (#725) when
  act:r2_design_coverage_delivered (DETERMINISTIC, bytewise-VERIFIED) was
  registered — the design-coverage figure had been rendered from the PLANNED
  v10 matrix while every round-2 analysis uses the as-dispensed coordinates,
  45 of whose 69 conditions fall outside the planned methanol envelope; the
  placed planned asset is untouched and still regenerates byte-identically.
  Updated 2026-09-10 (#754): round 1 shrank 7→6 replayable when
  act:r1_v14_recommendation was reclassified as a boundary activity
  (INPUT_SUPERSEDED: #638 regenerated its input directory on 2026-08-27, after
  the 2026-08-20 bytewise verification, and the February inputs no longer
  exist — smaller and true, as with #412). The three replays that had FAILED
  continuously since registration are resolved: act:r2_sobol_named_response
  (its command wrote to a mktemp dir, so the recorded path was never produced;
  now compares the seeded indices, VERIFIED), act:r2_kinetic_fits (re-recorded
  with the #691 column, every shared value unchanged, VERIFIED), and the v14
  reclassification above. Replay failures 3→0. Updated 2026-09-10 (#720):
  round 2 grew 43→45 when act:r2_response_surface_grid_nested_cv
  (TOLERANCE_REPRODUCIBLE, VERIFIED on its skill table) and the 590 nm kinetic
  fits it consumes, act:r2_kinetic_fits_590 (unregistered since #595; re-recorded
  with the #691 column, every shared value unchanged, VERIFIED), were registered
  alongside the untouched first-version grid — whose in-render R² was the
  smoothing-selection score, not held-out skill (+2 to the closure). Updated
  2026-09-11 (#770): round 1 grew 17→18 when act:r1_nd_surrogate_refit
  (TOLERANCE_REPRODUCIBLE, VERIFIED) was registered beside the frozen
  act:r1_nd_optimization — three kernel families refit on the same inputs, none
  with held-out skill, so the round-1 Nd arm is recorded as not worth a
  surrogate and its all-zero table as a memorising-kernel signature (+1 to the
  closure). Updated 2026-11-24 (#1787): round 2 grew 46→47 when
  act:r2_art_590_run, the 590 nm ART run made outside this repository, was
  registered (NONDETERMINISTIC_COMPUTATIONAL, boundary; no closure change).)*
- **No BLOCKING gaps remain** (as of 2026-07-25). Two were raised and then
  resolved by git-history recovery — see "Recovered artifacts" below. Twelve
  MAJOR gaps stay open, chiefly that no full replay execution predates the
  per-activity verifications, that per-run environments were never captured,
  the two data-distribution gaps #83 tracks, and the round-1 Pareto frontier
  being frozen-but-not-rederivable (`gap:r1_pareto_inputs_superseded`, #412).
  *(Count history, each move caught by the #391 gate: 12 → 11 on 2026-08-10
  when Figure 3's provenance gap closed (#424), back to 12 the same day when
  the r1-Pareto gap opened.)* *(Corrected 2026-08-08: this
  said "Five MAJOR gaps" against a store holding twelve — the drift class
  #391's gate now checks mechanically, in the very sentence PR #392 had cited
  as the corroborating authority.)*
- The refuted precipitation-risk hypothesis and the round-1 plate-label swap are
  both retained as first-class records (`ClaimStatus: REFUTED`, `DataCorrection`)
  rather than deleted.

### Recovered artifacts (2026-07-25)

`outputs/` was untracked on 2026-06-21 (commit `4f161b3`, "no results/data in
repo" policy) and the working-tree copies were subsequently lost: **283 of 285
ever-tracked `outputs/` files were absent from disk**. 201 were restored from
`4f161b3^`; the remaining 82 belong to pre-rename directory schemes
(`outputs/clustering/`, `outputs/experimental_analysis/`) that were already
superseded before that commit.

Recovered artifacts that matter:

- **`outputs/round2_recommendations/`** — `v16_design_recommendation.md` (334 L),
  ⚠️ **superseded for factor selection** by `v16_revised_recommendation.md`; round-3 does NOT inherit the retracted pairing — see the provenance note in `STATUS.md` §Round-3,
  and read its ICP-MS and modality-drift phrasings per the corrections note in §Round-3
  (#373/#378 — its manifest entity carries both corrections).
  `v16_bo_seeds.md` (90 L), and **`v16_revised_recommendation.md` (279 L)**, a
  third document not previously cited anywhere in this file.
- **`outputs/round3_recommendations/nd_assay_alternatives_{report,1pager}.md`**
- **Round-1 `INTERPRETATION_REPORT.md` + `INTERPRETATION_EVIDENCE.md`**, under the
  older `..._results_experimental_analysis/` directory name.
- `outputs/round2_precipitation_risk/PRECIPITATION_RISK_REPORT.md`

⚠️ **The v16 factor set and anchor allocation above are superseded.**
`v16_revised_recommendation.md` (2026-05-19) integrates Odin's 12 previously
unused kinetic columns (AUC, µ_max, doubling time at 740/590 nm) and surfaces
**MPOB_041** as a µ_max winner that the endpoint-only Pareto analysis missed. It
offers three options and **recommends Option B**.

**Option B is the shipped computational design** (generated — NOT wet-lab deployed; round 3
was never plated *(2026-10-08, #1302: v16 was never plated; the ART-guided round 3 ran in
July 2026 without it)*) — and it is the **MGA v16 round-3 design reportable in the
manuscript** *(superseded 2026-10-08, #1282: v16 is not in the manuscript)* (an MGA output, distinct from ART). Owner 2026-08-06 (#259): **do NOT regenerate
v16 now**, and the round-3 factor direction is **Option B — fix CoCl₂, vary Nd** (which this
deployed design already takes), ⚠️ **reversing the 2026-08-05 B3c harvest** (Option A). ✅
**Round-3 Nd assay = arsenazo III (owner 2026-08-06, #272; not LanM),** so (a) the 0–30 µM Nd
range **is NARROWED to the arsenazo window ~0.1–10 µM** (owner, 2026-08-06, #282 resolved —
narrow, not dilute; recorded, not applied to the unregenerated v16) — and (b) the PQQ–Nd interference is a real
confound regardless of assay — complexation/precipitation lowers soluble Nd and biases any
soluble-Nd readout (arsenazo AND LanM), so the "LanM avoids it" rationale for the PQQ-variable
choice was mistaken. ✅ **DECIDED 2026-08-06 (owner, #275 resolved): KEEP PQQ variable** —
disclose the confound and detect/quantify it via an assay-independent paired **fractionated**
ICP-MS mass balance on the anchor wells (input, supernatant, washed pellet, vessel/precipitate —
attributing soluble-Nd loss to precipitation vs cell-associated fractions; pellet Nd is
cell-associated, not necessarily intracellular), rather than fixing PQQ to avoid it. The Nd-range decision (#282) is settled — narrow to the arsenazo window ~0.1–10 µM (recorded, not applied); the reported
range stays 0–30 µM (not applied). See the scope note at the top of this §Round-3 block.
Confirmed against `factors_v16.json` and `validation_report_v16.yaml` (authoritative — Nd
variable 0–0.03 mM, CoCl₂ 75 µM in 296/296 rows) in
`data/designs/MP_latinhypercube/plate_designs_v16_maxprooptblock_long/`:

| Variable (6) | Range |
|---|---|
| Total_Phosphate | 0.5 – 75 mM |
| (NH₄)₂SO₄ | 1 – 100 mM |
| Succinate | 0.4 – 150 mM |
| Methanol | 15 – **360** mM (raised to capture MPOB_041) — ⚠️ ceiling under review, see below |
| PQQ | **80 – 5000 nM** (restored as a variable) |
| Nd³⁺ | **0 – 30 µM** (new; the slot freed by fixing CoCl₂) |

Fixed: CoCl₂ 75 µM (MPOB_058 value), citrate 45.6 µM, PIPES 30 mM pH 6.75.

> ⚠️ **This CoCl₂ line was twice mis-corrected on 2026-08-03 and is now restored.** It was
> marked DISPUTED, then rewritten to list CoCl₂ as a *variable* factor at 0.92–100 µM with
> the claim that the generator "does not match v16 as deployed" (#159). That was wrong on
> three counts, and the table above briefly carried seven rows under a "Variable (6)"
> heading as a result:
>
> - **Nothing is deployed.** The campaign index holds DBTL1 and DBTL2 only and there are no
>   round-3 results on disk. Round 3 has not been plated, so no deployed v16 CoCl₂ exists.
>   *(2026-10-08, #1302; updated 2026-10-12, #1314/#1422: the ART-guided round 3 had in
>   fact run in July 2026, from ART recipes rather than v16; its raw reads are registered
>   under `data/experimental/dbtl2/` (`round3_primary_data_manifest.json`) and its frozen
>   gate and analysis outputs are in `provenance/round3_frozen_outputs/`. No v16 plate
>   exists, so the point stands for v16.)*
> - **The bench's number is round 2's range.** B3b answered *"CoCl₂ (0.92–100 µM)"*; round 2
>   ran **0.917–99.4 µM across 70 distinct values** over its 70 conditions — checkable from
>   our own `condition_design_outputs_merged.csv`, without needing the operator's
>   repository, and matching the `design_concentrations.csv` he sent. In that context
>   *"cocl2 is not fixed, it is chnaged"* is plainly true — of round 2.
> - **A variable CoCl₂ is not Option B.** CoCl₂ varies in Option A (which fixes Nd³⁺ at
>   15 µM and gives up the Nd dose-response) and in Option C (which fixes PQQ at 362 nM).
>   Both were rejected. Treating B3b as a v16 statement silently swaps the adopted design
>   for one we turned down.
>
> The generator, the generated design (75 µM in 296/296 rows) and the manifest all agree on
> Option B. **B3c timeline:** the 2026-08-05 harvest read "vary CoCl₂, keep Nd constant"
> (Option A), but the owner **REVERSED it 2026-08-06** — round 3 should **fix CoCl₂ and vary
> Nd** (Option B), "but the Nd range is very limited due to the arsenazo assay." So the
> current decision matches this deployed Option B design (CoCl₂ fixed 75 µM, Nd variable).
> ✅ **Round-3 Nd assay = arsenazo (owner 2026-08-06, #272; not LanM):** so the 0–30 µM Nd
> span is NARROWED to the arsenazo window ~0.1–10 µM (owner, 2026-08-06, #282 resolved —
> narrow, not dilute; recorded, not applied to the unregenerated v16) — and the PQQ–Nd interference — complexation/
> precipitation that lowers soluble Nd and biases any soluble-Nd assay (arsenazo AND LanM),
> not an arsenazo-specific cross-reactivity. ✅ **DECIDED 2026-08-06 (owner, #275 resolved):
> KEEP PQQ variable** — disclose the confound and detect/quantify it via the assay-independent
> paired fractionated ICP-MS mass balance on anchors, not by fixing PQQ. v16 is **not** regenerated now.

> ⚠️ **The 360 mM methanol ceiling needs revisiting before round 3 is plated.** B4 was
> answered by email on 2026-07-06 — *"the maximum methanol concentration used was 500mM"* —
> and his `design_concentrations.csv` places that in **round 2** (16.2–499.9 mM, matching our
> round 2 exactly). So v16's 360 mM cap excludes a region round 2 already occupied, and
> round 3 would spend its wells on a smaller space than the evidence supports. This is
> time-limited: it stops being actionable once round 3 is plated. Recorded here rather than
> as an open bench gap, because the bench has already answered it — the remaining decision
> is ours (`gap:methanol_ceiling_scope_unknown`, closed 2026-08-03). *(2026-10-08, #1302:
> round 3 ran in July 2026 from ART recipes, without v16, so this applies only if
> v16 is ever plated.)*

**Anchor allocation under Option B: 19 wells** — the 13-well base
(MPOB_058 ×4, MPOB_008 ×3, MPOB_019 ×2, plus the four t3-only references
MPOB_020/_022/_024/_066 ×1 each) **plus MPOB_041, MPOB_045 and MPOB_068 as
2-rep anchors**, so their **arsenazo soluble-Nd depletion** (owner #272; not LanM — arsenazo reads soluble Nd remaining, not uptake, which PQQ-Nd precipitation can mimic; #287) will be measured at their original recipes (round-3, not yet run). *(2026-10-08, #1302: the
ART-guided round 3 ran without these anchors.)*

> Two numbers to be aware of. The **22-well** figure belongs to **Option C**
> ("keep the current design, expand anchors only"), which was *not* chosen —
> the design was regenerated with Option B factors. And the 13-well base above
> is the revised document's count; the per-condition list in the preceding
> section sums to 14. Worth reconciling with the bench team before plating.

### ✅ Figure 7 / 48-well validation — provenance hole CLOSED 2026-07-26

> **[RESOLVED — the block below is retained as history, not as current status.]**
> The raw workbook `05222026_top5_media_dbtl1.xlsx` was supplied on 2026-07-26,
> the cleaned CSVs regenerate bytewise, and the figure is rebuilt from data by
> `scripts/analyze_round2_48well_validation.py`. `gap:r2_48well_raw_data_missing`
> is CLOSED. The instrument is also fully identified from the Gen5 header (BioTek
> Synergy H1, shake double orbital continuous 807 cpm), so the shaken-validation
> description in the manuscript is supported.

#### Original text (superseded)

The orthogonal 48-well validation is the **weakest link in either round's
provenance**. Its only surviving artifact is a supplied composite raster,
`outputs/figure5_split/in/image8.png`, which `scripts/figures/split_figure5_further.py`
crops into `figure7_48well_only.{png,pdf}`. That crop is reproducible; nothing
upstream of it is.

Two claims in `REPRODUCIBILITY.md` were wrong and have been corrected:

- It attributed the source image to
  `scripts/analyze_round2_t2_paired_biology.py --validation-only`. That script has
  **no such flag** and no validation code path at all.
- It cited `data/experimental/round2_validation/48well/` as the data source. That
  directory **does not exist and was never tracked in git**. The Figure 5 row
  likewise cited a nonexistent `data/experimental/round2/Biolog_Odin/`.

**To close this**, obtain the 48-well raw exports from the wet-lab team and
deposit them under `data/experimental/round2_validation/48well/`. Until then the
percent-change values in Figure 7 cannot be recomputed or checked.

### Data sources (round-2)

- `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/`
  — Biolog 740 + 590 nm raw + collaborator rollup. SHA256s logged in
  `data/checksums.txt`.
- `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/`
  — arsenazo III calibrated Nd predictions. SHA256s logged.

### External comparisons (added 2026-06-20)

- **MGA vs OpenScientist:**
  [`docs/COMPARISON_OPENSCIENTIST_VS_MGA.md`](docs/COMPARISON_OPENSCIENTIST_VS_MGA.md)
  — side-by-side architecture + capability review against the LBL
  [OpenScientist](https://github.com/openscientist-io/openscientist) agentic
  AI co-scientist (Reese et al., medRxiv 2026). Identifies five concrete
  adoption candidates (MCP wrapping, multi-provider LLM abstraction, cost
  ledger, knowledge-state JSON, OpenScientist-format public case study)
  and two patterns to consciously skip. Two of the five directly close
  open bbop-skills audit FAILs.

## Ingredient Properties Dataset

This project also manages the **MP Medium Ingredient Properties dataset** with comprehensive citation tracking and validation.

### Current Metrics

- **Total Ingredients:** 158 rows
- **Total Columns:** 68 (47 data + 21 organism context columns)
- **DOI Citations:** **157 unique DOIs** (case-folded, across all 40 DOI-bearing columns —
  the rule adopted 2026-08-04, #179). Superseded: "158 unique".
- **Citation Coverage:** **91.7%** (144/157 DOIs with evidence: 100 PDF, 44 abstract-only).
  Recomputed 2026-08-04 under the adopted rule (#179). Superseded: "90.5% (143/158)".
  - PDFs: 92 (58.2%)
  - Abstracts: 44 (27.8%)
  - Missing: 15 (9.5%)

### Recent Work: DOI Corrections (2026-01-07)

✅ **7 invalid DOIs successfully corrected** (14 instances in CSV)
- Improved coverage from 86.1% → **90.5%** (+4.4%) — both figures under the SUPERSEDED
  counting rule; the correction-loop gain is what this line records, not the current
  coverage, which is 91.7% (144/157) under the rule adopted 2026-08-04 (#179).
- See: `notes/DOI_CORRECTIONS_FINAL_UPDATED.md` for complete details

## Key Files

### Main Data
- **CSV:** `data/raw/mp_medium_ingredient_properties.csv` (68 columns)
- **Schema:** `src/microgrowagents/schema/mp_medium_schema.yaml` (LinkML)

### DOI Corrections & Validation
- **Final Report:** `notes/DOI_CORRECTIONS_FINAL_UPDATED.md` ⭐ **MOST IMPORTANT**
- **Corrections Applied:**
  - Batch 1: `data/results/doi_corrections_applied.json` (4 DOIs → 10 cells)
  - Batch 2: `data/results/additional_corrections_applied.json` (3 DOIs → 4 cells)
- **Correction Definitions:**
  - `data/corrections/doi_corrections_17_invalid.yaml`
  - `data/corrections/additional_corrections_found.yaml`
- **Validation Results:**
  - `data/results/doi_validation_22.json` (validation of 22 invalid DOIs)
  - `data/results/csv_all_dois_results.json` (all CSV DOIs)

### Citation Resources
- **All DOIs:** `data/results/all_doi_links.txt` (158 unique DOIs)
- **Missing Citations:** `data/results/missing_citations_report.txt` (77 missing)
- **Coverage Summary:** `notes/CITATION_COVERAGE_SUMMARY.md`

### Scripts

Located in `scripts/` organized by function:

**DOI Validation:** `scripts/doi_validation/`
- `validate_failed_dois.py` - Validate DOI HTTP resolution
- `validate_new_corrections.py` - Validate correction candidates
- `find_correct_dois.py` - Research correct DOI alternatives

**DOI Corrections:** `scripts/doi_corrections/`
- `apply_doi_corrections.py` - Apply validated corrections
- `apply_additional_corrections.py` - Batch corrections
- `clean_invalid_dois.py` - Remove invalid DOIs

**PDF Downloads:** `scripts/pdf_downloads/`
- `download_all_pdfs_automated.py` - Automated PDF retrieval
- `retry_failed_dois_with_fallbackpdf.py` - Fallback PDF service

**Schema:** `scripts/schema/`
- `add_role_columns.py` - Add organism/role columns
- `migrate_schema.py` - Schema migration utility

**Enrichment:** `scripts/enrichment/`
- `enrich_ingredient_effects.py` - Enrich ingredient data

## Remaining Issues

### 1. Invalid DOIs Still Unresolved (6 total)

**1 Pre-DOI Era Publication** (should be removed/marked):
- Thiamin + Cu/Fe (PMID 9481873) - published 1997, no DOI exists
- File: Mark in CSV as "Not available"

**5 Unable to Locate** (may need institutional access):
- Thiamin autoclave stability (`10.1002/cbdv.201700122`)
- Cobalt upper bound toxicity (`10.1007/s00424-010-0920-y`)
- Iron hydrolysis (`10.1016/S0016-7037(14)00566-3`)
- Dysprosium EDTA chelation (`10.1016/S0304386X23001494`)
- Cobalamin light sensitivity (`10.1073/pnas.0804699108`)

See `notes/DOI_CORRECTIONS_FINAL_UPDATED.md` for details.

### 2. Empty Organism Context Columns

21 organism context columns were added but are not yet populated:
- Pattern: `{Property} Citation Organism`
- Allowed values: scientific names, strain names, taxonomy, or "general"
- File: `data/raw/mp_medium_ingredient_properties.csv` (columns 48-68)

### 3. Missing Citations

77 missing citations identified across 18 ingredients:
- See: `data/results/missing_citations_report.txt`

## File Organization

```
MicroGrowAgents/
├── STATUS.md                        # ← You are here
├── NEXT_TASKS.md                    # Work with no GitHub issue filed
├── docs/                            # Everything else, incl. the gap registers
├── notes/                           # Research & documentation
│   ├── DOI_CORRECTIONS_FINAL_UPDATED.md  # ⭐ Most important
│   ├── CITATION_COVERAGE_SUMMARY.md
│   └── ... (25+ other notes)
├── data/
│   ├── raw/
│   │   └── mp_medium_ingredient_properties.csv
│   ├── corrections/                 # DOI correction definitions (YAML/JSON)
│   └── results/                     # Validation & processing logs
├── scripts/                         # Organized by function
│   ├── doi_validation/
│   ├── doi_corrections/
│   ├── pdf_downloads/
│   ├── enrichment/
│   └── schema/
└── src/microgrowagents/schema/
    └── mp_medium_schema.yaml        # LinkML schema

```

## Next Actions — issues in the GitHub queue

**This section owns exactly one thing: open GitHub issues, prioritised.** Every item below
carries an issue number. Work with **no issue filed** lives in
[`NEXT_TASKS.md`](NEXT_TASKS.md) (exceptions are declared in its header); provenance and
reproducibility gaps live in the generated `docs/BENCH_GAPS.md` and `docs/TECHNICAL_GAPS.md`
and must not be duplicated here.

That boundary is stated because it was not held: this section and `NEXT_TASKS.md` were two
hand-maintained backlogs that did not reference each other, which is the same duplication
that made the provenance-gap list drift from the manifests three times. If an item here is
closed, mark it DONE or delete it; if an item in `NEXT_TASKS.md` gets an issue, move it here.

*Re-prioritised 2026-08-01, refreshed 2026-08-02, **reconciled against the live GitHub queue 2026-10-25** (2 open PRs: [#75](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/75), [#73](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/73); [PR #998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998) and [PR #999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999) merged 2026-10-17; [PR #1494](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1494), [PR #1506](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1506), [PR #1509](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1509), and [PR #1488](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1488) merged through 2026-10-25). Since the 2026-08-02 pass, all of Tier B ([#109](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/109)–[#112](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/112)), Tier E ([#101](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/101), [#92](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/92)), Tier A PRs [#127](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/127)/[#115](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/115)/[#116](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/116)/[#998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998)/[#999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999), Tier D items [#19](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/19)/[#20](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/20)/[#22](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/22), Tier F items [#62](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/62)/[#14](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/14), Tier G item [#12](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/12), and [#1440](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1440)/[#1370](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1370)/[#1207](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1207)/[#1302](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1302)/[#1453](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1453)/[#1493](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1493)–[#1506](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1506)/[#1510](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1510)–[#1513](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1513) have closed on GitHub.*

**The organising question is no longer "what is broken" but "what does submission need".**
Everything below is ranked by that, and the ranking has one non-obvious consequence: the
items that need YOU (C1, C2, C3) sort last by sequence but must start FIRST, because their lead
time is days and nobody else can start them.

> ### ⛔ Hard constraint: nothing here may alter a manuscript result
>
> **No work in this queue may change a number, figure or artifact the manuscript reports.**
> Everything below is either verification, recording, packaging or documentation. Anything
> that would **overwrite or replace** a reported result belongs after submission, in tier G.
>
> *Wording corrected 2026-08-02: this said "recompute", which contradicts D3 — an
> end-to-end reproduction IS a recomputation, and that is the point of it. Isolation stops
> a run from overwriting the thing it checks; it does not stop it being a recomputation.
> The constraint is on REPLACING the reported result, not on computing alongside it.*
>
> This is not a caution, it is a filter, and it changes **how** three items must be done:
>
> - **E1 (#101)** — **register, do not re-run.** The reconstructed commands must be recorded
>   as provenance and the existing outputs frozen under SHA256. Executing them would
>   regenerate `outputs/` and could move a figure-supporting input. The manifest schema
>   already has the right shape for this: boundary activities freeze their outputs rather
>   than carrying a runnable `ReplaySpec`.
> - **D3 (#20)** — reproduce into an **isolated clone with its own output directory**, never
>   into this tree. The point is to learn whether a fresh clone reproduces, and a run that
>   overwrites the thing it is checking against answers nothing.
> - **B1 (#109)** — if the gate, once it actually checks, reports a **mismatch**, that is a
>   finding about a *document*, not a licence to regenerate a *result*. Correct the prose to
>   match the artifact; never the reverse.
>
> **What enforces this:** `just verify-frozen-baseline` pins 42 boundary artifacts against a
> tracked baseline (currently 42 match · 0 drifted).
>
> ✅ **CORRECTED 2026-08-02.** This said it "runs on every check". **It ran nowhere
> automatically** — a standalone recipe, absent from the `just test` aggregate and from CI —
> so the guarantee that nothing alters a reported result rested on someone remembering to
> type it. Found by review of this very block. Now wired into both, at a cost of 1s. The
> lesson is the one #108 taught: a gate nobody runs is a gate that does not exist, and
> asserting otherwise in the document that depends on it is worse than saying nothing. The
> tests are read-only against `outputs/` — verified 2026-08-01, since the #113 test changes
> touched files that reference it. Repo policy is additionally never to clobber `outputs/`:
> archive to a datestamped name instead.
>
> **Already checked clean under this rule:** everything in tier A. PR #117 changes gates,
> test fixtures and CI wiring only; its one substantive test change (MaxPro 50 → 2
> iterations) is an in-memory design generated inside a test that writes nothing, not a
> production design.

---

### Added 2026-10-08: v16 scope and the v10 evaluation plan

*Added without re-prioritising the 2026-08-02 queue around it.*

- **Decision record:** [#1282](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1282), v16 is not part of the manuscript. Its
  follow-ups are listed in the issue.
- **Author checks for the external manuscript task register:**
  [#1284](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1284), the historical concordance of the two interpretation activities;
  ~~[#1286](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1286)~~ (**closed 2026-10-15**; `notes/V10_UPDATES_COMPLETE_2026-01-30.md` annotated with a dated correction explaining that lower MaxPro values are better and raw unnormalized values across 500 mM vs 150 mM bounds are not comparable).
- **After submission (each issue gives its reason):**
  [#1272](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1272), the records that call the generated v16 protocol deployed: two
  golden-pinned, plus a figure title and a report string (the template's well assignment is
  corrected in PR #1303);
  [#1283](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1283), the interpretation skill's hard-coded findings;
  [#1285](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1285), DesignRecommendationAgent's column filter and single-row optimum;
  [#1287](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1287), the v10 generator's hard-coded constraint figure;
  [#1289](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1289), the round-1 builder's OptBlock labels;
  [#1288](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1288), the DBTL-summary figure script's labels and v16 panel
  (moved here from the author checks on 2026-10-09: the figure is not in the SI; pending the
  main-text author check under "Added 2026-10-09");
  [#1315](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1315), the round-2 provenance builder's note strings in round2.py
  (deferred to avoid moving the golden hash pinned by test_provenance_builder_modules.py);
  [#1355](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1355), round 1's bench adding citrate to the metal stock against the
  reviewed design (resolved 2026-10-14 as a bench deviation; the deviation entry on
  `act:r1_wet_lab` waits because `round1.py` is frozen);
  [#1439](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1439), whether ART's model pickle stays in the link-shared frozen archive
  (sharing kept until then, owner, 2026-10-14).
- **Done:** the v10 design-only evaluation, pre-specified in
  `provenance/exploratory/v10_design_evaluation_v1.yaml` (pre-freeze review
  [#1291](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1291)). Its report is
  `docs/exploratory/V10_DESIGN_EVALUATION_20261009.md` (PR #1299). It also checks the constraints
  that #1287 reports as unchecked. Its follow-up,
  [#1305](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1305) (summarize now records its
  checks' observed values and HEAD), is fixed for later runs. No outcome phase follows (see
  "Added 2026-10-09" below).

### Added 2026-10-09: ART in the paper, the DBTL-summary figure and Phase 3

*Added without re-prioritising the 2026-08-02 queue around it.*

- **Owner decision, 2026-10-09: ART is in the paper.** It supersedes the 2026-08-06 decision
  (#258/#259). This repository's hand-maintained records that said otherwise are corrected or
  marked; golden-pinned and generated ones wait for after submission
  ([#1316](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1316)). What this repository records about what the paper reports is in
  §DBTL Campaign Status.
- **Done:** the ART-guided round's registration and provenance work under
  [#1314](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1314), recorded in its
  [completion receipt](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1314#issuecomment-6137891462)
  and merged in [PR #1381](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1381).
  Public deposit remains deferred until submission under
  [#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83#issuecomment-6137889233).
- **Owner decision settled 2026-10-14:**
  [#1317](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1317), the contribution map's attribution of ART's ensemble (see "Designs generated vs designs run").
- **Deposit terms decided 2026-10-14 and 2026-10-25 (owner, [#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)):** recorded in `docs/ZENODO_DEPOSIT.md` ("Terms decisions") and applied in the revised candidate `provenance/deposit/candidate_2026-10-15.json` (`docs/DEPOSIT_CANDIDATE_20261015.md`; both left out of the public release, #1709) and privacy-reviewed checksum manifest `provenance/deposit/round3_primary_data_checksums_only.json` ([#1440](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1440), **closed 2026-10-16**). On 2026-10-25 the owner confirmed that the four operator-delivered round-2 files (`round2_delivered_collection`, `plate_designs_v10_maxprooptblock_long__round2_results_asezuran/`) also require explicit operator terms and attribution before publication, matching the round-3 delivery policy ([#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)).
- **Author decision settled 2026-10-11:**
  [#1315](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1315), how ART's 740 nm numbers are reported alongside the 590 nm growth axis
  (report on their own AUC_740 basis with disclosure; do not refit on 590 nm; no cross-wavelength ranking; 590 nm remains standalone round-2 growth axis. A note of 2026-10-12 relays that the operator would run ART with 590 nm and report back; that is outside the paper's analysis, not a change to this decision, #1422). **Reversed in part (owner; confirmed 2026-11-24, #1785):** the "do not refit on 590 nm" part no longer holds. Current state: open item 1 of [the instrument map](docs/INSTRUMENT_ASSAY_MAP.md).
- **From the manuscript session (relayed by the owner, 2026-10-09):**
  - **The DBTL-summary figure is not in the SI.** So, pending the main-text author check
    below, [#1288](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1288) becomes an after-submission code fix, and
    ~~[#964](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/964)~~ is **CLOSED 2026-10-15** (`feat/figure-s3-sobol-source` deleted on `origin` and verified absent locally).
  - **"Phase 3" is not needed.** That was the proposed outcome test of the round-1
    nutrient-limited and expand-ranges conclusions (`claim:r1_nutrient_limited`,
    `claim:r1_expand_ranges`), which [#1283](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1283) raises. It will not be run.
- **Author checks for the external manuscript task register:**
  - whether any panel of the DBTL-summary figure appears in the main text;
  - where the #502 PQQ rate-vs-endpoint reconciliation now sits, since the caption that
    carried it belongs to that figure (`docs/PQQ_STORY.md`);
  - where the paper quotes factor sensitivity, the subject of #544's decision 4, whose inset
    was in that figure (`docs/SOBOL_NAMED_RESPONSE.md` §6).

### Added 2026-10-16: Queue reconciliation, PR #998/#999 adversarial review & merge, future-release fixes, round-3 dates and fresh-clone reproduction

- **Queue reconciliation (`#1440`):** ~~[#1440](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1440)~~ (**CLOSED 2026-10-16**; revised deposit candidate `provenance/deposit/candidate_2026-10-15.json` (left out of the public release, #1709), privacy-reviewed checksum manifest `provenance/deposit/round3_primary_data_checksums_only.json`, `docs/DEPOSIT_CANDIDATE_20261015.md`, `stage_deposit_candidate_1411.py` / `verify_full_stage_1411.py` updates, and 27 unit tests in `tests/test_deposit_staging_1411.py` verified on `main` in `6d8ac9e` / `beeb7a2`; operator round-3/round-2 redistribution terms remain tracked on [#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411) and [#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83)).
- **Existing code changes ([PR #998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998), [PR #999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999)) — MERGED 2026-10-17:** Refreshed both branches against `main`, conducted adversarial review, addressed all 5 adversarial findings with regression tests, merged into `main`, and deleted the local branches:
  - ~~[PR #998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998)~~ (**MERGED 2026-10-17**, `fix/literature-consumers-and-failure-propagation`): preserves flattened `LiteratureAgent` articles across `SearchLiteratureSkill`, `MediaFormulationAgent`, and `IngredientReportWorkflow` ([#977](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/977)); filters HTTP-200 NCBI body-level `ERROR` payloads out of `CachedSession` on both `esearch.fcgi` and `esummary.fcgi` and removes unused `_fetch_abstracts` round-trips ([#978](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/978), [#980](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/980)); ensures `search_for_kd_values` falls back to Semantic Scholar when abstractless PubMed summaries yield zero `Kd` values; propagates child degraded operations and re-raises `DegradedOperationError` across `BaseSkill.run` and `MediaFormulationAgent` under `MGA_STRICT_FAILURES=1` ([#976](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/976)); preserves partial chemistry sections when `MW` fails but `pKa` succeeds in `IngredientReportWorkflow`; and isolates evidence-validation HTTP transport ([#979](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/979)). Verified manuscript-neutral (`0 DRIFTED` on `verify_frozen_baseline.py`).
  - ~~[PR #999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999)~~ (**MERGED 2026-10-17**, `deps/981-cobra-032-and-inventory`): upgrades `cobra` to `>=0.32.1,<0.33` (`optlang 1.9.1`), removes `diskcache 5.6.3` from `uv.lock` (resolving the remaining moderate Dependabot advisory tracked under [#981](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/981) / [#960](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/960)), synchronizes `mga_third_party_dependencies.tsv` with `pyproject.toml` (including verified `gemsembler` MIT license and EMBL repository URL), guards `GEMsemblerAgent` and `scripts/build_am1_curated_v1.py` against `NaN` FBA objective values under `cobra 0.32.1`, and enforces these contracts in `tests/test_cobra_solver_regression.py`. Verified manuscript-neutral (`0 DRIFTED` on `verify_frozen_baseline.py`).
- **Round-3 (`DBTL3`) execution dates (`#1433`):** `src/microgrowagents/provenance/builder/round3.py` updated from `executed_start="2026-07-12"` / `executed_end="2026-07-16"` to `executed_start="2026-07-10"` / `executed_end="2026-07-14"` (`tests/test_provenance_builder_modules.py::test_round3_builds_valid_manifest`), established from the raw Biolog Odin read window (`2026-07-10T22:21:33Z` to `2026-07-14T22:02:21Z`, 288 cycles over ~95.67 h across all 4 `*_RawReads.csv` files) and the Arsenazo workbook creation timestamp (`2026-07-14T21:04:45Z` in `07142026 DBTL3_Arsenazo_650nm.xlsx` `docProps/core.xml`). Because `build_round3()` is not yet wired into `build_all()`, this fix does not alter `SEMANTIC_GOLDEN` or any manuscript result. Integrating `build_round3()` into `build_all()` and reconciling `round2.py` claim/falsifier text remain deferred to post-submission under [#1433](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1433).
- **Future-release defects safe under manuscript freeze (`#1370`, `#1207`):**
  - ~~[#1370](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1370)~~ (**CLOSED 2026-10-16**): `_session_cost` in `scripts/prereg/run_claude_program.py` now classifies `type=="result"` events with `is_error: true` and `total_cost_usd == 0` when model turns/usage occurred as `None` (uncosted) rather than `$0.00`, with regression tests in `tests/test_claude_launcher.py` and `tests/test_claude_cohort_results.py`, while preserving the sealed `v1` execution account (`provenance/agentic_program_claude_v1_execution_account.json`) and preregistration manifests unchanged.
  - ~~[#1207](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1207)~~ (**CLOSED 2026-10-16**): `scripts/build_am1_curated_v1.py` updated to assign the 8 corrected `META1_` locus tags from RefSeq `GCF_000022685.1` (`NC_012808.1`) / `iRP911_v1.1.xml` (`AM1_CCR`→`META1_0178`, `AM1_EMC_EPI`→`META1_2520`, `AM1_MCD`→`META1_4847`, `AM1_MCH`→`META1_3384`, `AM1_MCL`→`META1_1733`, `AM1_PQQ_BIOSYNTH`→`META1_1752 and META1_1750 and META1_1749 and META1_1748 and META1_1747 and META1_2956`, `AM1_MxaF_MDH`→`META1_4538`, `AM1_ND3tpp`→`META1_1745`), verified in `tests/test_build_am1_curated_v1.py` without regenerating any frozen model artifact.
  - Related annotation/auxotrophy/transporter issues ([#1208](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1208)–[#1213](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1213)) remain deferred to post-submission because they alter live agent outputs or `microgrow.duckdb` content.
- **Fresh-clone acquisition & reproduction (`#20`):** ~~[#20](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/20)~~ (**CLOSED 2026-10-16**; re-verified end-to-end in an isolated `/tmp` clone at `fe1c03f` / `614b4e1`, which lock COBRApy 0.30.0, before [PR #998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998) and [PR #999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999) merged ([#1500](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1500)), across `scripts/setup_collaborator.py --extract-only`, `hash_input_data.py --verify`, `verify_frozen_baseline.py`, `verify_db_tables.py`, `hash_kg_artifacts.py verify`, `check_figure_commands.py`, and all 19 maintained and historical `REPRODUCIBILITY.md` producer commands into isolated `outputs/reproduction/` directories). The dependency changes merged afterwards (COBRApy 0.32.1/optlang 1.9.1 and rapidfuzz, with the #1453 code fix) were rerun against retained earlier-stack outputs on 2026-10-21 UTC ([record](provenance/reproduction/dependency_rerun_2026-10-21.json)): the archived-model FBA scenarios, the consensus-model FBA validation report, the curated-model FBA summary and the 590 nm held-out benchmark reproduce exactly, within the limits the record lists; the ChEBI matcher did not ([#1501](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1501)) until [PR #1506](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1506) restored fuzzywuzzy-equivalent matching with MIT thefuzz (876/876 accepted matches equal).
- **Added 2026-10-25 (`#107`, `#637`, `#680`, `#700`, `#704`, `#1302`, `#1411`, `#1488`, `#1494`, `#1499`, `#1506`, `#1509`–`#1513`):**
  - ~~[PR #1509](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1509)~~ (**MERGED 2026-10-25**): closed [#1302](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1302), [#1510](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1510), and [#1511](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1511), recording the manuscript's round-naming conventions (`DBTL1`, `DBTL2`, `DBTL3` vs `Round 0`–`Round 3`) and cleaning up pre-2026-10-12 round-3 notes; follow-ups ~~[#1513](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1513)~~ and ~~[#1512](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1512)~~ merged and closed 2026-10-25 (`2673188e`, `8a90da56`).
  - ~~[PR #1488](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1488)~~ (**MERGED 2026-10-25**, `8ff354da`): bound Ubuntu 24.04 base runtime members (`libstdc++.so.6.0.33`, `libgcc_s.so.1`) to retained image evidence for [#1457](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1457) and [#1462](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1462).
  - ~~[#1499](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1499)~~ (**CLOSED 2026-10-25**, `5b2c37b3`): switched `scripts/plot_gp_calibration.py` from bare sibling import to package-qualified `scripts.summarize_retained_prediction_errors` through `ROOT` so pytest loads the module under a single name without leaving `scripts/` on `sys.path`.
  - ~~[#704](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/704)~~ (**CLOSED 2026-10-25**, `ed01d5b3`): put complete one-line summary comments immediately above `justfile` recipes so `just --list` displays the summary instead of the trailing line of a multi-line header.
  - ~~[#700](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/700)~~ (**CLOSED 2026-10-25**, `8b37c392`): guarded `MediaPhCalculator._convert_to_mM` and `MediaFormulationAgent._calculate_properties` against non-numeric concentration placeholders (`"N/A"`, `""`, `None`) and removed the broad `except Exception` in `_calculate_properties`.
  - ~~[#680](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/680)~~ (**CLOSED 2026-10-25**, `5b3bdc61`): switched read-only agents and KG helpers (`LanthanideGenesAgent`, `GenomeFunctionAgent`, `AlternateIngredientAgent`, `SQLAgent`, `KGReasoningAgent`, `GraphBuilder`, `QueryPatterns`) from `read_only=False` to `read_only=True` and documented the `INSERT` tables on the three write-capable agents (`GrowthCodonAgent`, `GapMindAgent`, `MediaMatchAgent`).
  - ~~[#637](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/637)~~ (**CLOSED 2026-10-25**): aligned all 6 unpinned LinkML schemas under `src/microgrowagents/schema/` to `license: LicenseRef-LBNL-NonCommercial-2.0` and updated `scripts/check_license_consistency.py` so schemas matching `pyproject.toml` pass directly (leaving only `mp_medium_schema.yaml` in `EXEMPT` while its SHA-256 is frozen in `input_data_manifest.json`).
  - ~~[#107](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/107)~~ (**CLOSED 2026-10-25**): pointed `CODE_OF_CONDUCT.md` to `mailto:mjoachimiak@lbl.gov` and removed the final entry from `docs/known_broken_links.txt`.
  - [#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411): recorded the owner's 2026-10-25 decision in `docs/ZENODO_DEPOSIT.md` and `NEXT_TASKS.md` that the four operator-delivered round-2 files (`round2_delivered_collection`) also require explicit operator terms and attribution before publication.

### Added 2026-11-24: the 590 nm ART analysis and what a public reader can check

- **Owner request, 2026-11-24:**
  [#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787), analyse the new
  590 nm ART results and update the results. It follows the reversal of the "no 590 nm ART
  reanalysis" part of #1315
  ([#1785](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1785)). The owner
  decided the same day that the 590 nm run replaces the 740 nm run as ART's reported
  result. The decision, its conditions and the state are in #1787 and in open item 1 of
  [the instrument map](docs/INSTRUMENT_ASSAY_MAP.md); none is repeated here. The
  successor deposit candidate completes the replacement.
- **Decided by the owner on 2026-11-25**
  ([#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805),
  [#1778](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1778)): this repository
  keeps the 740 nm run and the release drops it; the dated records of the 2026-11-22
  candidate leave the public tree; the error supplement is regenerated without the 740 nm
  ART rows; the author-facing section of the metric-sensitivity report leaves the public
  tree. All four are done in the public tree; the list of records the release view drops
  is `provenance/deposit/round2_release_view_records.json`. What this repository does not
  hold of the 590 nm run is an open gap, `gap:r2_art_590_run_not_held` (#1807). Still open
  with the owner: `outputs/round1_nd_surrogate_refit/` (#1778).
- **Terms from the operator, 2026-11-30**
  ([#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787)): CC BY 4.0 for
  the four delivered Round-2 files, the five Round-1 result tables, the two 590 nm ART
  tables and five of the run's files, now tracked under `provenance/art_590_run/`. In a
  second reply the same day (US Pacific): CC BY 4.0 for the two Round-1 workbooks. The
  owner decided to deposit them with the six plate tables extracted from them, whose
  licence is inferred from the workbooks'
  ([#1846](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1846)). The local change to
  ART, and the run's archive as it is, since it holds a copy of that change, stay out at
  their request; the saved ART model objects may also be left out. The owner decided to
  keep the 740 nm model shared until submission
  ([#1439](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1439)) and to deposit the
  590 nm run's three model objects under CC BY 4.0, without its checkpoints folder
  ([#1852](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1852)). *(2026-12-22: the owner
  took the second decision back; the deposit leaves those three objects out.)* Still open:
  attribution text ([#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)).
  The record is `provenance/deposit/operator_terms_2026-11-30.json`.
- **For the next deposit candidate** (a successor of the 2026-11-22 candidate is expected,
  [#1755](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1755)). Approved by the
  owner on 2026-11-24:
  [#1776](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1776), the deposit copies
  mark files a public reader does not have as tracked in the repository;
  [#1778](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1778) and
  [#1779](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1779), result files and
  curated inputs to add, each with owner points still open in its issue. Also for that
  candidate: [#1777](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1777), the
  verifier fails on the current copies outside the development checkout;
  [#1794](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1794), the verifier hashes an
  unreleased file a reader has regenerated (decided by the owner on 2026-11-24); and
  [#1754](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1754) and #1755, carried
  over from the review of the current candidate.
- **Release readability, found or reported on 2026-11-24:**
  [#1780](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1780) (a generator reads a
  file that is neither tracked nor deposited; the owner ruled on 2026-11-27 that the key
  `auc_740_art`, which two image members of the metric-sensitivity folder print, ships as
  it is),
  [#1783](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1783) (two records still
  name a supplementary table by number),
  [#1784](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1784) (a replay that needs
  the development repository's history).

### A. Land what is already finished

| # | Item | State |
|---|---|---|
| ~~**A1**~~ | [PR #117](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/117) gate enforcement + speed | **MERGED 2026-08-02** as `0be2d6d`. Closed ten issues: #108, #113, #118–#121, #123–#126. |
| ~~**A4**~~ | [#7](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/7) broken GapMind submodule | **CLOSED 2026-08-01 as already fixed.** |
| ~~**A2**~~ | [PR #127](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/127) gap-document corrections | **MERGED 2026-08-02.** |
| ~~**A3**~~ | [#115](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/115), [#116](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/116) dependabot action bumps | **MERGED / CLOSED.** |
| ~~**A5**~~ | [#73](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/73), [#75](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/75) research docs; ~~[PR #998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998)~~ & ~~[PR #999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999)~~ | ~~[#998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998)~~ and ~~[#999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999)~~ **MERGED 2026-10-17** (with adversarial review fixes; local branches deleted). [#73](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/73), [#75](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/75) **KEPT OPEN BY OWNER DECISION (2026-08-04)** as informational research references cited by open post-release issues `#74, #76–#80`. |

### B. Gates that report clean without checking — completed

All four Tier B gate-integrity issues are **CLOSED**:

| # | Item | State |
|---|---|---|
| ~~**B1**~~ | [#109](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/109) Pinned-figure gate silently passes wherever `outputs/` is absent | **CLOSED 2026-08-03.** |
| ~~**B2**~~ | [#111](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/111) Provenance verifier passes when a checksummed artifact disappears | **CLOSED 2026-08-03.** |
| ~~**B3**~~ | [#112](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/112) Generated gap registers have no staleness gate | **CLOSED 2026-08-03.** |
| ~~**B4**~~ | [#110](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/110) pytest cannot catch a NEW broken link | **CLOSED 2026-08-03.** |

### C. Submission blockers that need you — start now, days of lead time

| # | Item | Why it cannot wait for the tiers above |
|---|---|---|
| **C1** | [#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83) Deposit artifacts under a citable DOI | Needs a Zenodo account/token and hours of upload (about 6.5 GB for the current candidate, of 2026-12-23). Closes two MAJOR provenance gaps and is **submission-blocking by deadline**. Staging and verification tooling ([#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411), [#1440](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1440)) are complete on `main`; public deposit is deferred until submission per owner decision (2026-10-12, #1314). |
| **C2** | [#18](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/18) Confirm the `MicroGrowAgents-data` Drive folder is shared | Open on GitHub. External collaborator verification of anonymous Google Drive access remains open under #18; local Drive snapshot and bundle parity verified 2026-10-07. |
| **C3** | [#1520](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1520) Decide whether round-2 and round-3 arsenazo Nd values need a disclosure | The operator said the arsenazo results are "not so reliable" (2026-11-02). Round 2's standard curve is not linear; what was seen in round 3 is recorded in #1520. Only the decision is pre-submission; record changes wait for the post-submission release. |

### D. What a reviewer needs to reproduce this — after C is unblocked

| # | Item | Effort | Note |
|---|---|---|---|
| **D1** | [#21](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/21) Complete the Key Resources Table | ~2–3 h | Open on GitHub. The table is maintained in the external manuscript repository, `repo-research-writer/manuscript/MicroGrowAgents_v8`; [PR #612](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/612) removed `docs/KEY_RESOURCES_TABLE.md` from this repository on 2026-08-26. The final submission-time DOI/accession check remains open and is done there. |
| ~~**D2**~~ | [#19](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/19) Document external tool prerequisites | — | **CLOSED 2026-08-03.** |
| ~~**D3**~~ | [#20](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/20) Verify end-to-end reproduction from a fresh clone | — | **CLOSED 2026-10-16.** Re-verified at `fe1c03f` / `614b4e1` (COBRApy 0.30.0), before [#998](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/998) and [#999](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/999) merged, in an isolated `/tmp` fresh clone across all 29 download items (`download.yaml` + `download_ber_cmm_am1.yaml`), all 5 verification gates (`setup_collaborator.py --extract-only`, `hash_input_data.py --verify`, `verify_frozen_baseline.py`, `verify_db_tables.py`, `hash_kg_artifacts.py verify`), and all 19 `REPRODUCIBILITY.md` producer commands into isolated `outputs/reproduction/` directories without modifying any frozen baseline. The later dependency changes were rerun on 2026-10-21 ([record](provenance/reproduction/dependency_rerun_2026-10-21.json), [#1500](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1500)). |
| ~~**D4**~~ | [#22](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/22) Dockerfile / devcontainer | — | **CLOSED 2026-08-04.** |

### E. Provenance completeness — completed

| # | Item | State |
|---|---|---|
| ~~**E1**~~ | [#101](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/101) Two adapter output dirs have no recorded activity | **CLOSED 2026-08-03.** |
| ~~**E2**~~ | [#92](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/92) Environment capture: collisions, no linking, silent failure | **CLOSED 2026-08-03.** |

### F. Hygiene — real, not urgent

~~[#107](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/107)~~ (**CLOSED 2026-10-25**) ·
[#86](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/86) PR #81 should-fix follow-ups (open) ·
~~[#62](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/62)~~ (**CLOSED**) ·
~~[#14](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/14)~~ (**CLOSED**)

### G. Post-release and phase-scale — not now, deliberately

**This is also where anything that would recompute a reported result goes.** Re-enabling held-back functionality ([#57](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/57)–[#61](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/61)),
the memory / task-manager phases ([#74](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/74), [#76](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/76)–[#80](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/80)),
the tooling wish-list ([#9](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/9)–[#11](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/11), [#13](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/13); ~~[#12](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/12)~~ is **CLOSED**),
and the post-submission scientific/provenance follow-ups ([#1208](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1208)–[#1213](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1213), [#1272](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1272), [#1283](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1283), [#1285](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1285), [#1287](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1287)–[#1289](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1289), [#1315](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1315), [#1316](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1316), [#1355](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1355), [#1433](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1433), [#1439](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1439)).
See `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` for what is held back and why.

**Two items deliberately live in `NEXT_TASKS.md` instead, with no issue filed** — the
GapMind end-to-end integration run and re-implementing `compare_auxotrophy_methods`.
That is an owner decision, recorded here because the release audit says re-enablement
is tracked by #57–#62 and the overlap would otherwise read as the drift this section's
boundary exists to prevent.

---

### Suggested sequence (updated 2026-10-25)

1. ~~**A1–A5, B1–B4, D2–D4, E1–E2, #964, #1286**~~ — **done and closed on GitHub (or kept open by owner decision in the case of informational PRs #73/#75).**
2. ~~**#1440, #1370, #1207, #998, #999, #20, #107, #637, #680, #700, #704, #1302, #1453, #1488, #1493–#1506, #1509–#1513**~~ — **adversarially reviewed, implemented, verified, and merged/closed on GitHub (through 2026-10-25).**
3. **External / submission-time actions remaining:** **C1** ([#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83) / [#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411), Zenodo upload and the operator's attribution wording; *2026-11-16: round-3 terms are no longer needed, because Round 3 is outside this release; 2026-11-30: the operator gave CC BY 4.0 for the round-2 files ([#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787)), so of the terms only the attribution wording remains*), **C2** ([#18](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/18), external Drive sharing check), **C3** ([#1520](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1520), the arsenazo disclosure decision), and **D1** ([#21](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/21), final submission-time DOI/accession pass on the Key Resources Table in `repo-research-writer/manuscript/MicroGrowAgents_v8`).
4. **After submission:** Tier F and Tier G items stay deferred so nothing alters a manuscript-reported result.

**One caution on B, learned from #117.** That PR fixed the gate set and its two review
passes found nine further defects, seven of them in the *corrections* rather than the
original — three successive passes on one six-line guard. Tier B is the same kind of work
on the same kind of code. Budget for a review pass **on the fix**, not just on the finding,
and reproduce each defect before fixing it.

### Deliberately not queued

Two edits to the published Google Doc (the superseded A5 wording and the old plate-effect
sentence) are held back while the collaborator is still commenting on it; republishing now
would clobber in-progress comments. See `repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md` §7,
"PENDING OUTWARD EDITS".

### Completed in this cycle

**2026-07-30/31:** [#94](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/94) provenance test collection ·
[#93](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/93) adapter file in the primary-data manifest (exposed a latent `verify_paths_checksums` re-glob bug) ·
[#85](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/85) permanently-red `check-mention` ·
[#90](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/90) multiplicity control — `od600_t2` named primary, and the confirmatory result is itself reportable: **33 of 69 differ from their own plate's control, only 4 upward**, and 2 of the 8 published Pareto winners are significantly WORSE, so the frontier must not be described as media that grow better.
**2026-08-01:** [#103](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/103)–[#106](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/106) doc-move review findings ·
[#7](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/7) closed as already-fixed.
**2026-08-02:** [#108](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/108), [#113](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/113), [#118](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/118)–[#121](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/121), [#123](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/123)–[#126](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/126) on the #117 merge.

**The #117 cluster is worth one line of record.** `just test` had been failing at `mypy`
before reaching `format`, `check-phrasings` or `check-links` — so the two gates added in
#102 had never run anywhere that gates a merge, and CI ran only `just pytest`. Both were
reported as running when #102 merged; they were not. Fixed by baselining mypy's documented
debt and ordering the aggregate cheapest-first, which caught a ruff error in its own new
script in 0s rather than after a six-minute suite.

**#85's issue text was wrong, and the record is worth keeping.** `github-token` *was*
supplied; the cause was that `PAT_FOR_PR` is not set on this repo, so it resolved to empty.
The three options were **not** equivalent: deleting the workflow stops the red check and the
Dragon-AI agent never runs, whereas the alternatives would have made that agent **live**.
Resolved by deleting the workflow, on the owner's decision.

**Dragon-AI is not used here and the remnants are removed** (2026-07-30), checked rather
than assumed: 100 workflow runs / **0 successes**, no commits by any Dragon-AI account, and
`dragon-ai-agent` was never a collaborator. `ai-config/SKILL.md` now records the decision so
satisfying its checklist does not silently re-add it. `.github/actions/claude-issue-summarize-action/`
is deliberately kept — it is a Claude-Code summariser, independent of Dragon-AI.

## How to Use This Project

### Validate DOIs
```bash
uv run python scripts/doi_validation/validate_failed_dois.py
```

### Apply Corrections
```bash
# Edit data/corrections/doi_corrections_17_invalid.yaml first
uv run python scripts/doi_corrections/apply_doi_corrections.py
```

### Download PDFs
```bash
uv run python scripts/pdf_downloads/download_all_pdfs_automated.py
```

### View Results
- DOI corrections: `data/results/doi_corrections_applied.json`
- Validation: `data/results/doi_validation_22.json`
- Full report: `notes/DOI_CORRECTIONS_FINAL_UPDATED.md`

## References

- **Main CSV:** 68 columns (47 data + 21 organism)
- **LinkML Schema:** Defined in `src/microgrowagents/schema/`
- **Citation Coverage:** 91.7% (144/157 DOIs) — recomputed 2026-08-04 (#179); was 90.5% (143/158).
- **Corrections Applied:** 7 DOIs (14 CSV cells updated)

For detailed history, see files in `notes/` directory.
