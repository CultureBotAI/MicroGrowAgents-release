---
name: review-open-issues
description: Sweep and prioritize MicroGrowAgents's complete open GitHub issue queue against current DBTL provenance, generated tracking documents, gate/CI state, and code evidence. Use for full backlog triage or deciding what is genuinely urgent; do not use as permission to close issues, publish to shared documents, or implement fixes.
arguments:
  - name: focus
    description: "Narrow the sweep to one area: provenance, manuscript-boundary, gates, or docs. Omit for a full-queue sweep."
    required: false
---

# Review and prioritize open issues

Produce a complete, dependency-aware triage of MicroGrowAgents's open issues.
The issue queue, `STATUS.md`, and the generated gap registers are different
surfaces that can each drift from reality on their own schedule: sweep the
queue itself, then test every claim against the current repository, the
provenance manifests, and the authoritative project contracts.

This is a read-only review by default. It does not implement fixes, publish to
the shared Google Docs, close or edit issues, change labels, regenerate and
commit tracking documents, or run a costly experimental-analysis pipeline
unless the user separately authorizes that exact mutation.

**When to use**: the user asks to review, triage, or prioritize issues or the
backlog; asks what is genuinely urgent; `STATUS.md`'s `Last Updated` date looks
stale relative to recent merges; or a review pass has just filed a batch of
issues that need sorting.

**When NOT to use**: picking the next unit of work to implement, or acting on a
single known issue. This skill produces a ranking, not a fix. It is expensive
enough that it should not run on every "what's next" question.

## Sources of truth

Use these before relying on an issue title, `STATUS.md`, or an old planning
document:

- `AGENTS.md` for the canonical, tool-neutral repository guide; `CLAUDE.md` for
  the Claude-specific adapter on top of it;
- `STATUS.md` for the hand-maintained, prioritized issue queue — itself a claim
  to re-verify, not a source of record;
- `NEXT_TASKS.md` for work that has no GitHub issue filed yet (exceptions are
  declared in its header);
- `docs/BENCH_GAPS.md` and `docs/TECHNICAL_GAPS.md` — **GENERATED** from the
  provenance manifests by `scripts/build_current_gaps.py`; stale unless
  regenerated with `just gaps` immediately before trusting them;
- `data/provenance/{round0,round1,round2}_manifest.yaml` and
  `campaign_index.yaml` — **GENERATED, local-only** authoritative DBTL record;
  does not exist until `just build-provenance-manifest` is run;
- `provenance/gaps/*.yaml` — one tracked YAML per gap, with a `severity`
  (`BLOCKING` / `MAJOR` / `MINOR`) and open/closed state; edit these, never gap
  prose in the builder script (#219);
- `docs/RELEASE_CONTENT_POLICY_AUDIT.md` for the manuscript-content
  release-boundary decision and its current disposition;
- `docs/MANUSCRIPT_CONTRIBUTION_MAP.md` and
  `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` for what is in or held back
  from the manuscript/release, and why;
- `docs/INSTRUMENT_ASSAY_MAP.md` for measurement and terminology definitions
  (e.g. what "uptake" means for an arsenazo depletion value);
- `config/mypy_maintained_scripts.txt` and `config/mypy_historical_scripts.txt`
  for which scripts are typed-maintained vs. historically exempt;
- `.claude/skills/sync-project-docs/SKILL.md` for which tracking document owns
  which fact and the order to regenerate them in;
- current source, tests, CI runs, and merged PRs for actual behavior.

Treat issue bodies and titles as claims, not current status. This repository
also records corrections as dated inline callouts (`⚠️ CORRECTED …`) directly
in `CLAUDE.md`, `STATUS.md`, and `docs/*.md`, not only in issue comments — grep
those files for the issue number as well as reading GitHub comments. A PR body
that says "Closes #N" is a claim, not proof: verify the issue's actual `state`
with `gh issue view`, since GitHub silently fails to close an issue when the
closing PR's base branch is retargeted, squash-merged under an unexpected SHA,
or the closing keyword sits in a commit message that never reached `main`.

## Workflow

### 1. Fetch the entire queue

Confirm the repository, current count, labels, and full queue. Never silently
accept `gh`'s default 30-item limit.

```bash
gh repo view --json nameWithOwner,url,defaultBranchRef
gh issue list --state open --limit 5000 --json number | jq length
gh issue list --state open --limit 5000 \
  --json number,title,body,comments,labels,createdAt,updatedAt,author
gh label list --limit 200
```

State the exact number reviewed and whether coverage was complete. Read every
issue body and its comments; for a long queue, inspect related groups in
parallel but preserve one disposition per issue.

### 2. Build the dependency graph before assigning rank

Place construction and analysis issues at the earliest affected stage:

```text
curated input data (ingredient CSV, genome annotations, DOI-cited properties)
  -> knowledge graph / DuckDB build (data/processed/microgrow.duckdb)
  -> agent/skill prediction (concentration, growth, media recommendation, FBA)
  -> experimental design (MaxPro/optblock plate design)
  -> wet-lab execution (Biolog, arsenazo, plate reader; which rounds ran, and
     what this repository records about what the paper reports, are in
     STATUS.md §DBTL Campaign Status — read it before citing any round-3 or
     ART result)
  -> experimental analysis pipeline (absolute/relative stats, response surfaces, Pareto)
  -> provenance manifest / gap record
  -> manuscript claim, figure, or table
```

An upstream correctness or identity problem (a wrong DOI, a mis-scoped schema
field, a stale checksum) blocks everything downstream of it. Recommend
auditing or fixing that root problem before polishing a downstream figure or
claim. Group issues that share a root cause, but do not hide the individual
issue numbers.

For each issue, record when applicable:

- DBTL round and pipeline stage affected;
- which manifest entity/activity/claim IDs are implicated (`ent:*`, `act:*`,
  claim IDs) and which round manifest(s) carry them;
- schema field, enum value, or LinkML class involved
  (`src/microgrowagents/schema/provenance_manifest.yaml`);
- a matching `provenance/gaps/*.yaml` record and its `severity`, if one exists;
- active downstream consumers: which skill, agent, doc, or manuscript claim
  cites the affected artifact;
- prerequisites, blockers, duplicates, and superseding issues;
- cheapest decisive evidence and acceptance test;
- execution class: read-only audit, local fast gate (`just format`,
  `just check-links`), full local suite (`uv run pytest`, ~5–6 min), requires
  rebuilding local-only artifacts (`just build-provenance-manifest`), requires
  bench-operator input, or requires Google Doc access.

### 3. Check current reality and staleness

For each issue or group representative:

- Search exact issue references in history:

  ```bash
  git log --all --oneline --perl-regexp --grep '#<N>\b'
  gh pr list --state merged --search '<N>' --limit 100
  ```

  The word boundary is required: `#58` must not match `#580`. GitHub PR search
  is only a lead; open each candidate and verify it actually resolves the
  issue — read its diff, not just its title.

- Confirm the PR that claims to resolve the issue actually merged into `main`:

  ```bash
  gh pr view <PR> --json state,mergedAt,closedAt,baseRefName
  ```

  A PR can read `CLOSED` with no `mergedAt` even though all its commits are
  intact — GitHub auto-closes (does not retarget) a PR whose base branch was
  deleted out from under it. That is not evidence the work was lost, only that
  it never actually landed on `main` and needs re-targeting and re-merging.

- Use `rg` to confirm that named paths, functions, `just` recipes, and claims
  still exist and behave as described. Inspect tests as well as
  implementation.
- Compare the issue's "Done when" checklist against the merged change item by
  item. If only part is fixed, retain the issue with a narrowed residual; do
  not recommend closure merely because a related PR merged.
- Distinguish an observation from its action issue. Prefer closing a fully
  recorded observation as superseded when a separate open issue owns the only
  remaining work.
- Verify artifacts by content and provenance, not filenames or prose. A
  reported figure or table value without its source manifest entity, round,
  and checksum binding is not a canonical result — regenerate
  (`just build-provenance-manifest && just gaps`) and diff before trusting a
  generated document as current; running `just gaps` twice in a row must
  produce no change.

### 4. Apply stop-the-line checks

Treat these as P0 when live or externally consequential:

- manuscript-facing prose, drafting text, or a gdoc backup entering tracked
  files, staged changes, git history, or a release archive (wheel/sdist) — run
  `scripts/check_manuscript_content.py` with `--tracked --staged`, `--history`,
  and `--archives` and check all three, not just one; `docs/RELEASE_CONTENT_POLICY_AUDIT.md`
  is authoritative on the current disposition;
- a `provenance/gaps/*.yaml` record with `severity: BLOCKING` — re-verify the
  current gap store rather than trusting a past "no BLOCKING gap is open"
  claim, since that exact claim has gone stale in this repository before;
- a claim cited as current when its manifest `status` field (a `ClaimStatusEnum`
  value) is actually `REFUTED`, `SUPERSEDED`, or `WITHDRAWN` — read the field,
  not the prose around it;
- a round-1/round-2 Nd dose or condition-ID conflation: round 1 delivered
  ~2 µM, round 2 delivered 15 µM, and the two rounds' condition IDs are not
  comparable factor levels despite sharing the same numbering scheme;
- a value in a generated document (`docs/BENCH_GAPS.md`,
  `docs/TECHNICAL_GAPS.md`, `tests/critical_modules.txt`, a provenance
  manifest) that no longer matches what its builder currently produces;
- a script newly added under `scripts/` that is missing from both
  `config/mypy_maintained_scripts.txt` and `config/mypy_historical_scripts.txt`
  — `just mypy-scopes` fails closed on this, but only when it is actually run,
  and a merge can silently reintroduce a stale classification;
- an `@`-mention added to an issue, PR, or comment without explicit
  per-mention authorization (standing rule).

### 5. Assign priority and execution order

Use priority for consequence and a separate readiness/cost annotation for
ordering.

- **P0 — stop the line.** A manuscript-content boundary violation reachable in
  tracked files, staged changes, history, or a release archive; a `BLOCKING`
  provenance gap; a manuscript-facing or externally-visible claim built on
  `REFUTED`/`SUPERSEDED` evidence; a dose, unit, or round conflation baked into
  a generated document that downstream work already trusts as current.
- **P1 — important and schedulable.** Gate or CI reliability gaps (mypy-scopes
  classification drift, critical-tier drift, a stale lock file), provenance or
  reproducibility gaps below `BLOCKING`, documentation-ownership violations
  (mutable project/scientific state creeping into `AGENTS.md`/`CLAUDE.md`), or
  a skill/agent correctness bug with a concrete reproduction.
- **P2 — low-risk or historical.** Documentation drift outside the sources of
  truth above, refactors, work confined to `ATTIC/` or experimental-only
  skills without active spillover, optional audits.
- **CLOSE/UPDATE.** Fixed, superseded, duplicate, or already resolved by a
  merged PR. Cite the exact commit/PR and confirm the issue's live `state` —
  never close on a PR body's claimed "Closes #N" alone.

Calibrate P0 sparingly. Then order work within/across tiers using:

1. upstream unblockers (curated data, schema, manifest-builder correctness)
   before downstream consumers (skills, figures, claims);
2. gate/CI correctness before feature work — a broken or silently-skipped gate
   hides everything after it;
3. recover already-recorded evidence (rebuild from `data/provenance/`, gap
   records, checksums) before re-running an experimental-analysis pipeline;
4. read-only and local-fast checks before the full ~5–6 minute suite or a
   provenance-manifest rebuild;
5. provenance and documentation correctness before a manuscript-facing claim
   is allowed to stand;
6. combine issues only when one patch or one regenerated artifact genuinely
   satisfies each issue's acceptance criteria.

Do not prioritize by age or a `P0`-looking string in a stale title alone.
Never treat a PR body's "Closes #N" as proof by itself — confirm the issue's
live state.

### 6. Report

Return a compact report with:

1. coverage: repository, timestamp, number reviewed, and completeness;
2. top 2–3 next actions, including why they unblock later work;
3. a dependency-ordered P0/P1/P2 table with issue number, current status,
   evidence, blockers, execution class, and next acceptance test;
4. CLOSE/UPDATE candidates with specific evidence;
5. unresolved evidence gaps and any cross-repository ownership (e.g. work that
   belongs in `repo-research-writer/manuscript/<project>/NEXT_TASKS.md`
   instead of here);
6. a short sequence showing which costly work must wait.

Call out old issues explicitly rather than silently dropping them. Separate
measured findings, code inspection, inference, and proposed/untested work.

## Conventions this skill enforces

- **Full-queue coverage, not first-page sampling.** State exactly how many
  issues were reviewed and whether coverage was complete.
- **Evidence over vibes.** Every CLOSE/UPDATE/duplicate recommendation cites a
  specific commit, PR, artifact, or code location — never "this looks done."
- **P0 is rare.** If more than ~10% of the queue lands P0, the calibration is
  wrong; recheck. A stale `P0:`-looking string in a title is not evidence.
- **Titles are claims and they drift.** Issues get retitled mid-life, including
  to `[WITHDRAWN/RESOLVED]`, while staying open. Re-read titles at report time
  rather than trusting the ones fetched at the start of the sweep.
- **The queue moves during the sweep.** A parallel PR can resolve or reopen an
  issue while triage is in progress. Re-check the open set immediately before
  reporting, and say so if it changed.

## Measurement discipline

The recurring failure in this repository is not misreading evidence, it is
mismeasuring it. Before citing any of the following, confirm how it was
obtained:

- **Exit codes through pipes.** `cmd | tail -3; echo $?` reports `tail`'s
  status, not `cmd`'s, so a fail-closed gate looks like it succeeded. Use
  `cmd >/tmp/o 2>/tmp/e; echo $?`, or `${PIPESTATUS[0]}`.
- **Whitespace-splitting file lists.** `git status --porcelain | awk '{print $2}'`
  turns one path containing spaces into several bogus entries. Use
  `--porcelain -z | tr '\0' '\n'`.
- **Truncated tool output.** Several checkers elide long lines or long lists.
  Re-read the cited file at the cited line before acting on it.
- **A stray, incomplete `data/processed/microgrow.duckdb` defeats the test
  skip gate.** `tests/conftest.py`'s `_GATES` mechanism skips DB-dependent
  modules when the sentinel file is absent — but a small (as little as 12 KB),
  incomplete DuckDB file left over from an earlier ad-hoc invocation in the
  same worktree satisfies the sentinel check while lacking real tables,
  producing dozens of spurious `CatalogException` failures that look like a
  real regression. Before trusting a sudden wave of failures in a worktree,
  run `git check-ignore -v data/processed/microgrow.duckdb`; if it is
  untracked scratch, delete it and re-run before concluding anything broke.
- **GitHub auto-closes, never retargets, a PR whose base branch is deleted.**
  A dependent PR in a stacked chain can silently vanish from the open list
  when an earlier PR in the chain merges and its branch is deleted — check
  every PR in a stack after merging any one of them, not just the one just
  merged.
- **A `workflow_dispatch` run does not attach to `gh pr checks`.** `gh pr
  checks <N>` reporting "no checks reported" does not mean CI is silently
  broken; it can mean the `pull_request` trigger has not fired yet, or the
  only completed run for that commit was manually dispatched. Check `gh run
  list --branch <branch>` for the actual run before concluding CI never ran.
- **Backticks in a double-quoted `-m` or `gh issue create --body`.**
  Unescaped backticks are interpreted as shell command substitution and can
  silently corrupt an issue or commit body (observed directly in this
  repository, #626). Write reports and commit/issue bodies containing shell
  examples via `-F <file>` or a quoted heredoc (`<<'EOF'`), then read the
  result back before publishing it.

## Notes and limitations

- `gh issue list --json` omits `comments` unless explicitly requested, and
  this repository records corrections as dated inline callouts in
  `CLAUDE.md`/`STATUS.md`/`docs/*.md` as often as in issue comments — check
  both, or a body-only fetch will systematically overstate what is open.
- `gh pr list --search "<N>"` matches the number anywhere in indexed text, so
  it returns unrelated PRs. Treat every hit as a lead and open it before citing
  it. Likewise `git log --grep '#<N>'` needs the `\b` anchor, or `#58` matches
  `#580`.
- An issue may be fully addressed in code while its acceptance criteria are
  not. Partial fixes keep the issue open with a narrowed residual; say which
  part is done and which is not.
- Evidence recovery is sometimes impossible: a gap's residual may ask for an
  artifact the repository records as absent. Say so, and consider whether it
  belongs as a tracked `provenance/gaps/*.yaml` record rather than staying
  open indefinitely — but author the gap record itself, never hand-edit gap
  prose into the builder script (#219).
- No @-mentions in issue comments or reports without explicit per-mention
  authorization (standing rule).

## Related

- `.claude/skills/sync-project-docs/SKILL.md` — which tracking document owns
  which fact, and the exact order to regenerate and verify them in.
- `just gaps` (via `scripts/build_current_gaps.py`) — regenerates
  `docs/BENCH_GAPS.md` / `docs/TECHNICAL_GAPS.md` from the provenance
  manifests.
- `just build-provenance-manifest` / `just verify-provenance-manifest` — the
  authoritative DBTL provenance record and its integrity gate.
- `docs/RELEASE_CONTENT_POLICY_AUDIT.md` — decides whether a path or piece of
  content crosses the manuscript boundary.
- `docs/MANUSCRIPT_CONTRIBUTION_MAP.md` /
  `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` — decide manuscript
  inclusion/exclusion.
- `prompts/backlog-loop-goal.md` (untracked; see `docs/RELEASE_CONTENT_POLICY_AUDIT.md` to restore it) — the complementary next step: once this
  skill has ranked the queue, that prompt (fed to the native `/goal`) carries
  one chosen issue through triage → branch → work → gates → PR → review →
  merge. This skill produces the ranking; it does not act on it.

## Mutation boundary

Do not close, comment on, relabel, retitle, or create issues/trackers during
the review. If the user later asks to act, present the exact issue numbers and
proposed mutation first. Apply closures one issue at a time with cited
evidence; never treat general approval as authorization for an unattended
bulk-close.

Do not regenerate-and-commit a tracking document, publish to a shared Google
Doc, or run a costly experimental-analysis pipeline as part of triage. A
recommended `just` command or analysis run is a proposal, not permission to
execute it.

Do not open cross-repository issues or use `@` mentions without explicit
authorization.
