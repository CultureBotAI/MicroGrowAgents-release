# Prospective agentic evaluation protocol

**Current interface: Codex only.** The owner cancelled Claude continuation. The
commands below document the preserved original cohort. Use the
[current execution state](AGENTIC_EXECUTION_NOTES.md#current-execution-state) for
the active configuration, immutable tag and continuation rules. The
[historical recovery audit](HISTORICAL_ACTIVITY_RECOVERY.md) records the recovered
inputs and remaining fidelity limitations. No frozen registration is changed here.

This is the technical execution record for [#727](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/727),
[#728](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/728), and
[#729](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/729), coordinated by
[#731](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/731).
Preparing a protocol does not complete any of those evaluations.

The original executable specification is
[agentic_prereg_v1.yaml](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.3/provenance/prereg/agentic_prereg_v1.yaml).
The preserved cohort used the immutable tag `agentic-prereg-v1.3`.
Its launcher compares the inventory, member hashes, and tagged Git blobs before
each batch. Any later change to the experimental logic needs an explicit amendment;
the original tag must never move. Historical outcomes were already known while
developing this protocol; this freezes prospective comparisons, not a blinded
analysis of previously unseen experimental data.

The original `agentic-prereg-v1` tag remains immutable. Before any experimental
model response, [#825](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/825)
identified that aggregate run counts and an unchecked completion label were
insufficient registration gates. Amendment `agentic-prereg-v1.1` requires exact
coverage of the registered trials and pins each scored snapshot to its source
register and report-file checksums. It changes completion validation; the tasks,
models, sampling plan, evidence, and scientific decision rules remain the same.

After partial execution, [#833](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/833)
identified an L3 completion-audit defect. Amendment `agentic-prereg-v1.2` checks
actual completion and joined child results instead of rejecting the optional
background scheduling flag. Its [amendment record](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.2/provenance/prereg/amendment_v1_2.md)
describes the timing, exact carry-forward inventory, and re-certification limits.
Original records and both earlier tags remain unchanged. This audit correction
does not alter models, prompts, sampling, budgets, retries, or scientific scoring.

The later [#845](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/845) correction
also recognizes a completed specialist's rendered native notification attachment.
Amendment `agentic-prereg-v1.3` pins every earlier attempt with its original commit
and narrowly allowlists the affected receipt false negative. Its
[amendment record](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.3/provenance/prereg/amendment_v1_3.md) specifies the delivery
checks and unchanged treatment requirements. Actual omissions and extra specialists
remain excluded; this correction does not rerun or rewrite any attempt.

## What is frozen

- [E](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/evidence_v1/MANIFEST.json): exported MediaDive records,
  curated knowledge, all AM1 Bakta CDS product strings and multiplicities,
  ingredient properties and roles, CMM tables, and precomputed MGA embedding
  neighbors. The separate [source record](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/evidence_sources_v1.json)
  pins the original inputs and identifies two excluded outcome-bearing lines.
  Supplied CMM exports include rows with placeholder `example.org` source URLs;
  their scientific claims remain unverified by this export process.
- [D1 rules](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/d1_rules_v1.yaml): candidate universe, fixed
  ingredients, annotation patterns, citation-support fields, ranking, unit
  conversions, and the treatment of missing or constant ranges. D0 calls the
  existing Det-MD ranker on the exported MediaDive rows.
- [Evaluator reference](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/reference_v1.json): historical factor
  identity and envelopes, Sobol active sets, delivered winner recipes, and the
  operational base used for unvaried coordinates. This file is never given to an arm.
- [Response-surface sensitivity](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/response_surface_reference_v1.json):
  normalized drop-factor R² contributions from a full quadratic fit, with the
  control retained, and leave-one-out diagnostics. It is a sensitivity reading,
  not a Sobol estimate. Absolute 740 and baseline-subtracted 590 responses remain
  distinct. The primary Sobol reference does not change the assay's reporting preference.
- [Historical task register](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/historical_activities_v1.json):
  two recovered prompts and three proposed reconstructions, input hashes, and
  known input substitutions. The three reconstructed prompts require author
  acceptance before execution. Their results cannot recover the missing historical traces.
- [Fault cases](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/agentic-prereg-v1.1/provenance/prereg/faults_v1.json), prompts, response schemas,
  role definitions, model IDs, run counts, budgets, scoring code, and decision rules.

Historical comparison keys stay outside the model-facing response schemas.
Models emit a generic inventory of decisions and requested artifacts; fixed code
projects those decisions onto private comparison keys. Missing decisions remain
missing. Prompted parameters and deterministic interpretation templates are not
evidence of a freely chosen model decision.

The v16 reference preserves both the recorded anchor total and the sum implied by
the allocation rows. Neither is silently repaired. The rule-derived winner set
and the issue-named set are both scored. Untested compounds and unmappable units
are unscorable, not false positives or zeros. NaCl and glucose are reported
separately because their claimed biological exclusion grounds were not documented
in the recovered evidence; calcium and citrate have explicit scored grounds.

## What the controlled tools establish

L1 receives the full evidence export in context. L2 and the proposed L3 use a
closed MCP interface over exactly that inventory. It exposes bounded table,
annotation, citation, and embedding lookups; it cannot execute arbitrary SQL,
read other host files, or retrieve new external evidence. This is an evaluation
adapter, not a repaired production LiteratureAgent or GapMind implementation.
GapMind unavailability is explicit. Historical v13 reruns query the pinned
regenerated MGA embedding index; historical interpretation reruns can invoke the
existing interpretation skill on their registered inputs.

The proposed L3 uses three new specialist roles and the same shared evidence-call
budget as L2. This is a prospective organization, not a recovered historical
agent configuration. It requires author acceptance before execution. Positive
results would apply to this controlled configuration; they would not establish
historical causality or end-to-end reliability of every MGA component.

Claude Code runs with explicit restricted tools, explicit settings and MCP
configuration, fresh sessions, disabled automatic memory, and no configured
fallback model. The registration permits no model substitution, but omitting
`--fallback-model` does not prevent the CLI's distinct refusal-fallback path;
[#829](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/829) records observed
substitutions. Such runs are invalid even when their output passes the schema.
The [CLI reference](https://code.claude.com/docs/en/cli-reference) and
[memory controls](https://code.claude.com/docs/en/memory) document these controls.
The actual transcript is checked for model identity and unauthorized tools.
Evidence and delegate calls must join to both pre-call and completion hook
records by tool-use ID and input hash. L3 must include all three child transcripts.

## Execution and verification

Use `uv run`; the existing environment and `uv.lock` supply dependencies.

Run the commands below from a checkout matching the active tag. The inventory
includes all shipped source, so ordinary maintenance on `main` can correctly
trigger the drift guard even when the experiment itself has not changed. Keep a
dedicated checkout with
`git worktree add --detach ../mga-agentic-v1.3 agentic-prereg-v1.3`.

Before moving an ongoing evaluation, wait for its batch to stop and copy the complete
retained `outputs/agentic_program_v1/` corpus and every referenced harness trace
under `data/provenance/harness_traces/` to the same relative paths in that
checkout. Preserve the original register and artifact bytes. The v1.3
carry-forward inventory requires all its pinned earlier attempts, including
failures; a fresh empty register cannot continue this cohort. Do not use
cross-checkout symlinks: the artifact audit rejects paths outside its own root.
The unbilled plan below verifies the copied register, artifacts and frozen
inventory before further calls. Keep one launcher writing the cohort register.

Use the registered Claude Code version even if the account's default executable
has updated. A private launcher directory can select the retained version through
`PATH` without changing the account default; keep the CLI version guard intact.

```bash
# Read-only inventory checks and an unbilled plan:
uv run python scripts/prereg/freeze_evidence.py --check
uv run python scripts/prereg/run_program.py --phase all

# After the immutable tag exists, run one primary L1 instrumentation canary:
uv run python scripts/prereg/run_program.py --phase ladder --arm L1 --model-group primary --limit 1 --run

# Continue eligible registered trials; each arm's first valid run is its canary:
uv run python scripts/prereg/run_program.py --phase ladder --run
uv run python scripts/prereg/run_program.py --phase fault --run
uv run python scripts/prereg/run_program.py --phase historical --run

# Choose a new report directory for each scored snapshot:
uv run python scripts/prereg/score_program.py --output outputs/agentic_program_v1/report_v1

# Only a complete account can be registered:
uv run python scripts/prereg/register_program.py --report outputs/agentic_program_v1/report_v1
```

Reconstruction acceptance is an explicit launcher flag documented by `--help`;
it must reflect the author's actual answer. A blocked account or unavailable model
is not an experimental response. All attempts retain their streams, prompts,
settings, model and tool logs, output artifacts, and hashes. No failed response is
replaced with a locally authored answer. A single schema retry uses the identical
prompt, without feedback; other experimental failures require an amendment or
trace repair. The batch stops after a failed attempt.

The scorer produces per-run metrics, model-specific arm tables, per-decision
historical concordance, stability, and source-specific fault classifications.
Missing trials remain `INCOMPLETE`; unsupported conversions remain `UNSCORABLE`.
Non-dominance is descriptive and does not establish statistical equivalence.
Cross-model disagreement and endpoint sensitivity are retained. Fault responses
with missing or conflicting assessments require inspection; a clean control is
not counted as a detected fault. D1 is not exposed to injected textual observations
and receives no credit for detecting them.

The registration reuses the existing LinkML provenance schema. Prospective
historical accounts attach `LLMActivitySpec` to the original generative activities;
`DECISION_CONCORDANCE` recomputes their deposited decision comparisons without
calling a model or changing the deterministic closure. A separate program manifest
registers the prospective groups, their artifacts, and replayable controls.
See [HARNESS_TRACES.md](HARNESS_TRACES.md) for trace ownership.

Every scored snapshot includes a checksum inventory. Registration rejects a
modified report, a changed source register, a different protocol commit, or
incomplete trial coverage. New attempts require a new scored snapshot.

The bench experiment in [#730](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/730)
requires its own complete registered design and physical execution. The
[precision and slot preparation](BENCH_POWER_PREPARATION.md) is one input to that
design; software results do not execute the bench experiment. Current authorization
and execution state are recorded in
[STATUS.md](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/STATUS.md).
