# MicroGrowAgents repository guide

This is the canonical, tool-neutral guide for coding agents and contributors. Tool-specific
instruction files may add interface details, but they must not redefine repository policy.
When guidance conflicts, this file wins unless a more deeply scoped `AGENTS.md` exists.

## Safety and repository boundary

MicroGrowAgents is the code, data-analysis, and provenance repository. Manuscript drafting
belongs only in the separate
`repo-research-writer/manuscript/MicroGrowAgents_v8` repository.

Never commit or quote manuscript-facing material here, including draft prose, captions,
cover letters, reviewer replies, document exports, snapshots, or backups. This includes
issue text, pull-request descriptions, and commit messages. Record a code-side defect here;
record author-facing work in the external manuscript repository.

When the manuscript-content policy finds something, report only paths, rule categories, and
aggregate counts. Do not reproduce matched text. Run `just check-manuscript-content` before
staging release-related work and inspect the staged diff explicitly.

Do not commit content specific to a target organism or project other than the
*Methylobacterium extorquens* AM1 case study: no program plans, data requests, storage
records, inputs or results. Such content belongs in that organism's workspace outside this
repository; documentation and tests here use placeholder names. The packaged synthetic
software examples under `src/microgrowagents/projects/examples/` are kept: they carry
organism names only as identity labels and hold no biological content. `just check-manuscript-content`
rejects files under a directory named `organisms`; with `MGA_ORGANISM_WORKSPACE` set to the
external workspace root it also checks for registered organism names. CI runs only the
directory rule, so the boundary still depends on review.

Treat `data/`, `outputs/`, and ignored local artifacts as potentially valuable. Do not
delete, overwrite, regenerate, or normalize them unless the task requires it. Preserve
unrelated user changes and avoid destructive Git commands.

## Required workflow

1. Read this guide and any more specific repository guidance before editing.
2. Inspect the current worktree and keep unrelated changes untouched.
3. For behavior changes, write or update a failing test before implementation.
4. Implement the smallest coherent change and use lazy imports at optional/heavy boundaries.
5. Run focused tests first, then the relevant repository gates.
6. Review the staged diff and verify release artifacts when packaging behavior changes.

Use `uv` for dependency management and execution. Do not manage this project with bare
`pip`; use `uv add`, `uv remove`, `uv lock`, and `uv run`, or an existing `just` recipe.
Prefer worktrees for independent issue branches.

## Authoritative test and quality commands

- `just test` runs the default pytest suite plus the configured source, policy, typing,
  formatting, link, phrasing, assay, and frozen-baseline gates.
- `just test` does **not** run doctests or integration tests.
- `just test-full` adds integration tests, but still not doctests.
- `just doctest` runs doctests explicitly. Doctest examples are not default-gate coverage;
  add pytest coverage for behavior that must block a merge.
- `just pytest` runs pytest without the aggregate quality prerequisites.
- `just mypy-scopes` requires shipped source to stay baseline-free and fails on any new
  error in the separately shrinking test and maintained-script debt ledgers.
- `just format` runs the configured Ruff check.
- `just check-links` checks maintained Markdown links.
- `just check-provenance-current` checks local manifest and generated-gap freshness when the
  required local manifests exist.

Use `just --list` to discover additional project recipes. Do not claim a command covers a
gate without checking its current recipe.

## Code and test expectations

- Prefer functional pytest tests and parametrization where it improves coverage.
- Use real, minimal fixtures. Do not replace meaningful behavior with mocks unless the task
  explicitly calls for isolation that cannot be achieved with a real fixture.
- Never weaken, skip, or delete a failing assertion merely to make a change pass.
- Add type hints and concise docstrings to maintained public code.
- Catch specific expected exceptions at external or user-facing boundaries, preserve the
  original context, and never silently swallow failures or return an empty success fallback.
  If a workflow intentionally continues in degraded mode, use
  `report_degraded_operation()` so agent output and provenance distinguish failure from a
  genuine no-result response. Use `MGA_STRICT_FAILURES=1` to make fallbacks raise during
  diagnosis; see `docs/EXCEPTION_HANDLING.md`.
- Keep modules cohesive. Reuse existing schemas, dataclasses, helpers, and command recipes
  before creating parallel abstractions.
- Use `rg` for repository searches. Prefer `apply_patch` for intentional source edits.

## Documentation and provenance ownership

Mutable project and scientific state does not belong in instruction files.

- `STATUS.md` owns the prioritized issue-backed project state.
- `NEXT_TASKS.md` owns work that has no GitHub issue.
- `docs/BENCH_GAPS.md` and `docs/TECHNICAL_GAPS.md` are generated; never edit them directly.
- `provenance/gaps/` owns gap records; regenerate manifests and gap documents after changes.
- `.claude/skills/sync-project-docs/SKILL.md` defines document ownership and regeneration
  order.
- `docs/RELEASE_CONTENT_POLICY_AUDIT.md` records the release-content boundary decision.
- `docs/PROVENANCE_MANIFEST.md` explains the provenance model and verification workflow.
- Session handoffs, session guides and review prompts are not tracked. Write handoffs under
  `tmp/handoffs/`, which is ignored. `.gitignore` holds the patterns, and
  `docs/RELEASE_CONTENT_POLICY_AUDIT.md` lists the files taken out of git and how to restore
  them. The design prompts in `.claude/prompts/` and `provenance/prereg/prompts/` are research
  inputs and stay tracked.

Do not embed test counts, DOI counts, dated correction narratives, current winners,
experimental values, or issue snapshots in agent instructions. Link to their authoritative
source instead.

## Repository map

- `src/microgrowagents/` — installed Python package and CLI.
- `tests/` — pytest suites and test-tier manifests.
- `scripts/` — analysis, provenance, release, and maintenance entry points.
- `provenance/` — tracked provenance inputs and gap records.
- `docs/` — maintained and generated documentation.
- `.claude/skills/` — repository-local Claude workflows; read a matching skill completely.
- `data/` — local inputs and generated provenance artifacts, usually ignored.
- `outputs/` — analysis artifacts and frozen evidence, often local-only.

For current facts, start with `STATUS.md`. For measurement vocabulary and domain
interpretation, use `docs/INSTRUMENT_ASSAY_MAP.md`. For setup and supported workflows, use
`README.md`, `docs/GETTING_STARTED.md`, and the `justfile` rather than recalling commands.

## Claude Code adapter (former CLAUDE.md)

# Claude Code adapter for MicroGrowAgents

Read and follow root [`AGENTS.md`](AGENTS.md) first. It is the canonical repository-wide
guide for safety, workflow, tests, code quality, documentation ownership, and routing. This
file adds only Claude-specific behavior and a compact reminder of the critical boundary.

## Non-negotiable manuscript boundary

This repository contains code, analysis, and provenance—not manuscript drafting. Draft
prose, captions, reviewer replies, cover letters, pasted replacements, Google Docs exports,
and manuscript backups belong only in the separate
`repo-research-writer/manuscript/MicroGrowAgents_v8` repository.

The boundary includes durable collaboration text: do not quote manuscript material in an
issue, pull request, commit message, or terminal summary. If a content-policy gate fails,
report only the path, category, and aggregate count. Route code defects to this repository
and author-facing work to the external manuscript task register.

## Claude workflow

- Read any matching repository-local skill in `.claude/skills/` completely before acting.
- Files in `prompts/` are local handoff prompts, untracked since #1528, not custom slash
  commands. Do not create a command or skill that shadows a native Claude command.
- Follow test-driven development for behavior changes: demonstrate the failing contract,
  implement it, then run focused and relevant aggregate gates.
- Use existing `just` recipes or `uv run`; confirm recipes in the current `justfile` rather
  than relying on remembered command behavior.
- Keep policy and project-state summaries path/category based. Do not paste protected or
  mutable scientific text into agent guidance.

## Testing distinction

The default and integration aggregates are defined in `AGENTS.md` and the `justfile`.
Neither aggregate runs doctests. Use `just doctest` explicitly, and add pytest coverage for
behavior that must block a merge. `just mypy-scopes` keeps shipped source baseline-free while
test and maintained-script debt may only shrink; new errors in any scope must be fixed.

## Repository orientation

- Package and CLI: `src/microgrowagents/`
- Tests: `tests/`
- Analysis and maintenance entry points: `scripts/`
- Tracked provenance inputs: `provenance/`
- Documentation: `docs/`
- Local inputs and artifacts: `data/`, `outputs/`

Start current-state work from [`STATUS.md`](STATUS.md). Use [`NEXT_TASKS.md`](NEXT_TASKS.md)
only for work without a GitHub issue. Follow
[`sync-project-docs`](.claude/skills/sync-project-docs/SKILL.md) before changing tracking
documents or generated gap registers. Provenance policy lives in
[`docs/PROVENANCE_MANIFEST.md`](docs/PROVENANCE_MANIFEST.md), release-boundary decisions in
[`docs/RELEASE_CONTENT_POLICY_AUDIT.md`](docs/RELEASE_CONTENT_POLICY_AUDIT.md), and domain
measurement vocabulary in
[`docs/INSTRUMENT_ASSAY_MAP.md`](docs/INSTRUMENT_ASSAY_MAP.md).
