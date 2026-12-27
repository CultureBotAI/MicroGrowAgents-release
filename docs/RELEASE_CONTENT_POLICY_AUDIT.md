# Release content policy audit

Audit target: commit `d671882` on 2026-08-20. Tracking issue: #598.

This record contains paths, classifications, sizes, and object identifiers only. It does
not reproduce text from any flagged file.

## Current tracked tree

Three files crossed the drafting boundary. They were copied byte-for-byte into the separate
`repo-research-writer/manuscript/MicroGrowAgents_v8` repository and committed there as
`2e6d284`, then removed from the current MicroGrowAgents tree:

| Path | Classification | Bytes | Git blob |
| --- | --- | ---: | --- |
| `docs/KEY_RESOURCES_TABLE.md` | drafting artifact | 8,351 | `bb36fe9c8ecf664c8f1c78c8916340cd1707a9d2` |
| `docs/MANUSCRIPT_CHANGES_2026-07.md` | drafting instructions | 9,543 | `9b037a5f915c676a8a991bba8c9ad5bd4e2e44d9` |
| `docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md` | drafting instructions | 212,284 | `456d2ffb135dc499e41d13cfd16b71a4f79d9e68` |

The following ambiguous names were reviewed and retained because their content is an
analysis/code audit rather than manuscript drafting:

- `docs/MANUSCRIPT_CONTRIBUTION_MAP.md`
- `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md`
- `notes/PROJECT_UPDATE_2026-07.md`
- `prompts/manuscript-provenance-manifests.md` *(untracked 2026-11-07; see below)*
- `.claude/prompts/REVIEW_PR95.md` *(untracked 2026-11-07; see below)*

## Session prompts out of git (2026-11-07)

The owner decided that session handoffs, session guides and review prompts do not belong in
git (#1528). This section is the one list of the files taken out and of how to get them back;
other documents point here.

**Untracked files.** Their last tracked versions are at commit `1ab488d6`:

| path | blob at `1ab488d6` |
|---|---|
| `.claude/prompts/REVIEW_BRANCH.md` | `33607328ffac` |
| `.claude/prompts/REVIEW_DOCUMENTS.md` | `119fc141353c` |
| `.claude/prompts/REVIEW_PR88.md` | `772bff956208` |
| `.claude/prompts/REVIEW_PR95.md` | `c58e16ae7868` |
| `.claude/prompts/REVIEW_PR95_PASS3.md` | `9bba430beef4` |
| `.claude/prompts/VALIDATE_EXPERIMENTALIST_REQUESTS.md` | `4d739c4f664a` |
| `.claude/prompts/VALIDATE_FRONTIER_CORRECTION.md` | `85c9a6db8406` |
| `.claude/prompts/VALIDATE_PROVENANCE_GAPS.md` | `c38af44d9bbe` |
| `.claude/prompts/VALIDATE_TECHNICAL_GAP_REMEDIATIONS.md` | `544d2ad19d51` |
| `.claude/prompts/VALIDATE_TECHNICAL_GAP_STANDING.md` | `1d84cee4f238` |
| `notes/MICROGROWAGENTS_IMPLEMENTATION_PROMPT.md` | `b546d473f261` |
| `prompts/backlog-loop-goal.md` | `6cada2689030` |
| `prompts/manuscript-provenance-manifests.md` | `2c9755c0ad70` |
| `provenance/license_audit/20261019/REVIEW_HANDOFF.md` | `ab45cffe7368` |

Nothing is lost: every version stays in history, and pulling the change deletes only copies
that match a tracked version. Git refuses to delete a copy with uncommitted edits.

**To keep or edit copies,** extract them into `tmp/handoffs/`, which is ignored and tracked on
no branch:

```bash
mkdir -p tmp/handoffs/restored-20261107
git archive 1ab488d6 -- prompts '.claude/prompts/REVIEW_*.md' '.claude/prompts/VALIDATE_*.md' notes/MICROGROWAGENTS_IMPLEMENTATION_PROMPT.md provenance/license_audit/20261019/REVIEW_HANDOFF.md | tar -x -C tmp/handoffs/restored-20261107
```

**To run the review runners,** which read the prompts at their old paths, restore them in place:

```bash
git restore --source=1ab488d6 --worktree -- prompts '.claude/prompts/REVIEW_*.md' '.claude/prompts/VALIDATE_*.md' notes/MICROGROWAGENTS_IMPLEMENTATION_PROMPT.md provenance/license_audit/20261019/REVIEW_HANDOFF.md
```

They come back untracked and ignored, and git treats ignored files as disposable. Checking out
any commit from before this change overwrites them without a warning, and switching back
deletes them. Use in-place copies only to read them, and keep edits under `tmp/handoffs/`.

**What depends on them:**
- the four `scripts/review_*_codex.sh` runners need the `VALIDATE_*` prompts. Three of them have
  `just review-*` recipes, `review_frontier_codex.sh` has none, and `/review-gaps`
  (`.claude/commands/review-gaps.md`) calls one;
- the `sync-project-docs` skill names `REVIEW_DOCUMENTS.md`;
- `review-open-issues` names `prompts/backlog-loop-goal.md`.

**History is not rewritten,** in line with the 2026-08-29 decision below. The public release is a
fresh repository built from a clean tree, so these files are left out because they are untracked.
`.gitignore` only stops them being added back: its session-prompt block lists these paths and
common session-handoff names. New handoffs go under `tmp/handoffs/`.

`tests/test_release_consistency_gates.py` fails if any tracked file matches that block. It
matches case-sensitively, as Linux CI does. On macOS (`core.ignorecase=true`) git also
ignores lowercase forms of the unanchored names, so `git add .` skips them there.

The design prompts in `.claude/prompts/` and `provenance/prereg/prompts/` are research inputs
and stay tracked.

## Git history inventory

The path and targeted-text audit found seven historical text/export locations:

- `docs/KEY_RESOURCES_TABLE.md`
- `docs/MANUSCRIPT_CHANGES_2026-07.md`
- `docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md`
- `KEY_RESOURCES_TABLE/index.html`
- `MANUSCRIPT_CHANGES_2026-07/index.html`
- `MANUSCRIPT_REVISIONS_FROM_AUDIT/index.html`
- `search/search_index.json`

The same path audit found 101 historical PDF paths. Their names classify them as generated
analysis figures and reports rather than manuscript snapshots. No historical `.docx`,
`.odt`, `.rtf`, `gdoc_backup`, reviewer-response, or cover-letter path was found.

The audit is mechanical: explicit prohibited paths, document-export extensions, and narrow
drafting markers. It does not claim semantic detection of arbitrary prose.

Historical PDF paths are treated separately from current-tree and archive exports. The 101
historical PDFs above were owner-reviewed as generated analysis figures/reports, so a `.pdf`
suffix alone does not fail the history scan. A PDF under a prohibited drafting path still
fails its path category. Current tracked files and release archives continue to reject every
PDF.

## Disposition and owner decision

The current-tree transfer is complete. On 2026-08-21, the repository owner chose a
coordinated history rewrite. The decision and coordination checklist were recorded as task
N78 in the separate manuscript repository.

~~Public and Zenodo release remains blocked until the push freeze, ref backup, clone/fork
notification, rewrite, deliberate force-push, and fresh-clone verification are complete.
This cleanup pull request records the decision but does not itself force-push rewritten
refs.~~ **[SUPERSEDED 2026-08-29 — see below.]** Original text retained for the record per
this document's own convention of not deleting superseded claims.

⚠️ **SUPERSEDED 2026-08-29.** Re-scoping the rewrite surfaced a fact the 2026-08-21 decision
did not have: `docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md` alone was touched across 49 separate
merged pull requests over several months (corrected 2026-08-30, #652 — a first count of 45
missed PRs whose commits don't carry GitHub's `(#N)` squash-merge suffix), each of which has
a permanent `refs/pull/<N>/head` ref on GitHub. Those refs are server-managed — `git push
--force` and `git filter-repo` cannot rewrite, delete, or otherwise touch them. (A
`refs/pull/<N>/merge` ref exists only for currently-open PRs, not closed/merged ones, so it
is not part of this exposure — corrected 2026-08-30, #652.) A `main`/`gh-pages` rewrite alone
would leave every one of those 49 PR diffs independently browsable once this repository is
public, unaffected by anything done to the branches.

The remaining path — a GitHub Support request to purge cached PR views — was checked against
GitHub's own published policy before relying on it: Support states it will assist with
sensitive-data removal only "in cases where we determine that the risk can't be mitigated by
rotating affected credentials." That criterion targets leaked secrets; draft manuscript prose
is not a rotatable credential, so a request on this basis could reasonably be declined, and
carries no published timeline either way.

**Revised decision, 2026-08-29:** this repository will never be flipped to public. It stays
private permanently, with the current 11 collaborators as the entire audience. At actual
public/Zenodo release time, the clean current tree is pushed to a **new repository with no
prior history** — sidestepping both the branch-history problem and the unfixable PR-ref
problem entirely, since a fresh repository has no PR refs, no historical drafting commits,
and nothing to rewrite. No `git filter-repo` operation was run against this repository; no
force-push occurred; every ref listed in the pre-decision backup (`git bundle`, all 283 refs,
taken 2026-08-29 before this decision was reached) is untouched.

**Names, 2026-12-26 (#2362).** The decision stands: this repository stays private and its
history is never published. Only the names change. This repository is now
`CultureBotAI/MicroGrowAgents-dev`, and the fresh public repository, created as
`CultureBotAI/MicroGrowAgents-release`, takes the name `CultureBotAI/MicroGrowAgents`.

Public release remains blocked on nothing tracked by this document — the fresh-repository
step happens once, at the time of actual release, and is out of scope for this audit until
that time.

## Gate implementation

`scripts/check_manuscript_content.py` supports independent scans of tracked files, staged
index content, Git history, and built wheels/source archives. Its diagnostics contain only
paths and rule categories. Regression tests use synthetic text and real temporary Git and
archive fixtures.

The same script enforces the organism-content boundary in `AGENTS.md` (#1551). Tracked,
staged and archived files under a directory named `organisms` fail with
`organism-program-directory`. When `MGA_ORGANISM_WORKSPACE` (or `--organism-workspace`)
names an external workspace root, the identifier, name, genus and distinctive strain label
of each organism registered there become match terms for tracked and staged paths and text,
reported as `registered-organism-term`. The terms stay outside the repository and are never
printed: a term inside an offending path is replaced in the report, and a malformed record
is identified by position only. An unreadable, malformed or empty workspace is an error
(exit code 2), not a pass. Without the setting the scan does not run and the output says so,
which is the case in CI. Neither rule is applied to Git history or, for the term scan, to
release archives.

Known limits of the term scan (#1553): it does not match an abbreviated genus, a species
epithet on its own, concatenated spellings, a strain label written with an inserted
separator, strain labels shorter than three characters or without both a letter and a
digit, or text in files that contain a NUL byte or are not UTF-8. Genus terms equal to the
AM1 genera or the packaged software examples' genera are dropped, so another species of
those genera is caught only by its full name, identifier or strain label. The directory
rule matches a directory named exactly `organisms`. The gate is a backstop for review, not
a substitute for it.

The PyPI workflow runs only on manual dispatch (#952). Its first step fails the run, with
an error, unless the repository is public and the dispatched ref is a release tag, so a
dispatch here is refused visibly rather than skipped (#971). Tags created before that change
(v1.1.0, v1.1.1 and v1.2.0 have no GitHub release yet) still carry the release-triggered
workflow file; a release cut from one of them runs that old file, which on this private
repository fails at checkout, as the v1.0.0 run did. Where the workflow does run, it fetches
full history and runs the historical scan before building or publishing. It therefore fails closed while the 17 known path/category findings remain
reachable. Text files or archive members larger than the bounded 2 MiB content scanner also
fail closed as `oversize-unscanned-text` rather than being skipped.
