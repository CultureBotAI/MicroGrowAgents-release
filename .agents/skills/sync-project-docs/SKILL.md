---
name: sync-project-docs
description: Coordinate the repository's tracking documents — which are generated and must never be hand-edited, which are hand-maintained, what each one owns, and the exact order to regenerate and verify them after any change. Use when updating STATUS.md, NEXT_TASKS.md, the gap registers, the bench questions, or the manuscript audit; when a number or claim changes in more than one place; or when something looks stale and you need to know whether to fix the document or its generator.
arguments:
  - name: scope
    description: "What changed: a gap, a headline figure, a bench answer, an issue status, or a document move. Determines which regeneration path applies."
    required: false
---

# Keeping the tracking documents true

The documents in the table below describe the state of this project. Some are generated and
some are written by hand, and every serious documentation defect in this repository has come
from the same two mistakes: **hand-editing a generated file**, or **letting one fact live in
two places**.

*(This sentence used to give a count. It was wrong — it mixed the row count with the file
count, since one row covers two manifests — and a hardcoded tally beside the table that
defines it is precisely the duplicated fact this skill exists to prevent. Read the table.)*

This skill exists because the second mistake recurred four times in four days, each time in
a different pair of documents, and each time it was caught by an outside review rather than
by us.

## Who owns what

| document | owns | generated? |
|---|---|---|
| `STATUS.md` | **Open GitHub issues, prioritised.** The near-term queue. Not the whole queue — say so. | hand |
| `NEXT_TASKS.md` | **Work with no GitHub issue filed (exceptions are declared in its header).** If it gets an issue, it moves to STATUS.md. | hand |
| `docs/BENCH_GAPS.md` | Index of every open gap + the **bench** gaps in full + the artifact loss ledger | **GENERATED** |
| `docs/TECHNICAL_GAPS.md` | The **technical** gaps in full — ours to fix | **GENERATED** |
| `docs/Qs_FOR_EXPERIMENTALISTS.md` | Pending bench questions, keyed to the PUBLISHED doc's A/B/C/D IDs | hand (mirror) |
| `docs/EXPERIMENTALIST_QS_RESOLVED.md` | Answers received, **verbatim**, plus "What each settles" analysis and the §0e round-name map across schemes (#1512) | hand |
| `docs/MANUSCRIPT_CONTRIBUTION_MAP.md` | **Which agents/skills appear in the manuscript and Figure 1** — trace-based. `STATUS.md` calls it the authoritative source of truth for inclusion. | hand |
| `docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md` | What is held back from the release and why; §8 is the tracker. Release counts (43 skills / 24 agents; full registry 59 / 29). | hand |
| `docs/PROVENANCE_MANIFEST.md` | Narrative over the DBTL manifests | hand |
| `docs/AGENTIC_PREREG_v1.md` | Prospective evaluation workflow; executable rules and evidence inventories are under `provenance/prereg/` | hand |
| `REPRODUCIBILITY.md` | **Per display item: what regenerates it, from what input, and whether it reproduces.** Added 2026-09-10 (#748) — it had never been in this table, so `test_production_default_set_covers_every_hand_maintained_document` could not notice that no phrasing, figure, gap or closure check scanned it. That is where #748's stale sha anchor sat. | hand |
| `data/provenance/round{1,2}_manifest.yaml` | The authoritative record | **GENERATED** |
| `provenance/retracted_outputs.yaml` | Which `outputs/` directories carry a retraction marker, the scope of each, and what supersedes it (#723). `outputs/` is gitignored, so this is the only copy a clone can see. | hand (`just check-advertised-outputs` verifies it against the disk where `outputs/` is present) |
| `data/provenance/harness_traces/<session>/` | Per-session harness traces (#727): tool-call log written live by the hook, transcript + model-call log deposited by `just trace-session`. Local-only, never committed; format in `docs/HARNESS_TRACES.md`. | **GENERATED** (hook / recipe) |
| `docs/architecture/agent_inventory.{json,md}` | What each class under `agents/` is: role, release status, model-call check, campaign use (#726) | **GENERATED** (`just agent-inventory`; `agent_roles.yaml` beside it is the hand-curated override file) |

Only `STATUS.md` and `NEXT_TASKS.md` live at the repo root. Everything else is under `docs/`.

Repository instruction ownership is separate from the tracking table: root `AGENTS.md` is
the canonical tool-neutral guide, `CLAUDE.md` is a short Claude-specific adapter, and both
tracked Copilot instruction symlinks resolve to the root guide. Mutable project/scientific
state must not be copied into any of those instruction files.

The two remaining `MANUSCRIPT_*.md` files are HAND-MAINTAINED analysis/functionality
audits. Drafting artifacts and author-facing tasks live only in the separate
`repo-research-writer/manuscript/MicroGrowAgents_v8` repository (#598); they are not owned
or scanned as source-repository documents.

*Method note, because the obvious check is wrong.* Searching for a `write_text` near the
path literal gives a FALSE NEGATIVE: `docs/BENCH_GAPS.md` is generated, but its path is
bound to `OUT_DEFAULT` ~520 lines above the `args.output.write_text(...)` that uses it.
Test any such check against a known-generated file before trusting a negative.

## The rule that prevents the recurring defect

**A fact lives in exactly one place.** Everywhere else points at it.

When that is impossible — the bench questions genuinely exist as a published Google Doc, a
local mirror, and a generated gap record — then name which copy is AUTHORITATIVE, and write
the sync direction into the file itself. For the bench questions the published doc wins, and
`docs/Qs_FOR_EXPERIMENTALISTS.md` says so at the top.

## Never hand-edit a generated file

`docs/BENCH_GAPS.md` and `docs/TECHNICAL_GAPS.md` come from `scripts/build_current_gaps.py`,
which reads the two manifests, which come from `scripts/build_provenance_manifest.py`.

A wrong statement in either markdown file is **a bug in the builder**. Fix it there and
regenerate. Editing the markdown produces a change that the next `just gaps` silently
destroys, and the wrong text returns.

## Regeneration order — it matters

    just build-provenance-manifest      # manifests from the builder
    just gaps                           # BENCH_GAPS.md + TECHNICAL_GAPS.md from the manifests
    just replay-status                  # read-only: which receipts are VERIFIED or stale
    just verify-provenance-replay       # RUNS every replay in place; prefer --only <act> for the stale ones
    just validate-provenance-manifest   # LinkML
    just verify-provenance-manifest     # drift, references, pins, self-consistency
    just audit-closed-gaps              # closed gaps cite real things
    just verify-frozen-baseline         # tracked frozen artifacts; frozen_baseline.json owns the inventory
    just check-phrasings                # retired wordings AND pinned figures

`just verify-provenance-replay` is not a status check. It backs up each step's write
targets, runs the step and restores them, in `data/` and `outputs/`. Use `just replay-status`
to see the stamps, and replay only what is stale. A step refuses to start without free space
for its copies. If a step's targets are not restored (a failed restore, an interrupt, a kill),
a file under `data/provenance/replay_not_restored/` names the backup that holds the pre-replay
files; while it exists no replay starts and `just build-provenance-manifest` refuses with exit 3 (#2253).

Running `just gaps` without rebuilding the manifests first regenerates the markdown from
**stale** manifests. If you changed `scripts/build_provenance_manifest.py`, you must rebuild — the
predecessor-pin check will fail if you do not, which is it working.

**Also rebuild after any `git checkout` that crosses a change to where tracked documents
live.** `data/provenance/` is local-only and gitignored, so the manifests on disk keep
whatever paths they were last built under, and `just gaps` faithfully copies those paths
into the registers. Checking out across the 2026-07-31 doc move made `just gaps` emit
`docs/Qs_FOR_EXPERIMENTALISTS.md` and `STATUS.md` into a tree that had neither — a dirty
working copy that looks like a content regression and is only a stale local artifact.
Rebuild first, then believe the diff.

## When a headline figure changes

This is the case that has gone wrong most often. A number is recomputed, the nearest
document is updated, and three or four other copies are not.

1. Find every copy: `grep -rn "<the old number>" --include=*.md --include=*.py`.
2. Check the manifest builder too — the gap text is a copy, and it has been missed twice.
3. Check the **published Google Doc**, which no grep will reach. `just snapshot-gdoc <id> <out>` first.
4. Add the figure to `src/microgrowagents/analysis/pinned_figures.py` so the next drift is caught.
5. Re-run `just check-phrasings`.

That gate is a backstop for wordings someone has already thought of, **not a guarantee** —
it missed a live drift because the phrasing there matched none of its patterns. Every miss
should add a pattern.

## Publishing to the collaborator's Google Docs

Two live documents: bench questions (`$MGA_REQUESTS_DOC_ID`) and
technical gaps (`$MGA_GAPS_DOC_ID`). Their identifiers are set per machine, not stored in
the repository (#1602).

**Both were rebuilt LEAN on 2026-08-03 and the rule changed.** They used to mirror their
markdown sources, narrative and revision history included, and had grown to 16.6 k and
41.3 k characters. They are now **open items only** — 5.4 k and 4.6 k. The full record
stays in `docs/Qs_FOR_EXPERIMENTALISTS.md` + `docs/EXPERIMENTALIST_QS_RESOLVED.md` and in
`docs/TECHNICAL_GAPS.md` / `docs/BENCH_GAPS.md`.

So the sync rule is no longer "mirror the markdown". It is: **the gdoc carries what the
reader still has to act on; the repository carries why.** When an item closes, remove it
from the gdoc and record the answer in the markdown — do not leave it in place struck
through.

**`publish_gdoc` does not touch the TITLE**, and both titles carried stale version numbers
until this rebuild. Update it separately with a Drive `files().update`, or a reader trusts
a version string the body has moved past.

`publish_gdoc` does `deleteContentRange` over the whole body then `insertText`, and
`snapshot_gdoc` captures **body text only — no comments**. So a republish orphans any
comment and the snapshot cannot restore it. Before publishing, check all three channels a
collaborator's input can live in: comments (including deleted), suggested edits, and
`lastModifyingUser`. Then build the new body by editing the LIVE snapshot, not by
regenerating from a local file, so their content survives by construction.

`publish_gdoc` does not touch the document TITLE. A version number there goes stale silently
and needs a separate Drive `files().update`.

**The backup trap:** `outputs/gdoc_backups/` holds two kinds of file under one naming
pattern — snapshots (with an `<!-- SNAPSHOT -->` header) and pre-publish backups (raw body,
recording the state BEFORE that publish). The newest-looking file is not the live text.
Re-snapshot before diffing.

## What the gates do and do not cover

- `check-phrasings` — retired wordings, and pinned figures against their source artifacts.
- `verify-provenance-manifest` — checksum drift, unresolved references, predecessor pins
  that do not recompute, and records whose prose contradicts their own fields.
- **Not covered:** a claim that is internally consistent and simply wrong about the world.
  That is what the open-ended review is for: `.claude/prompts/REVIEW_DOCUMENTS.md` (untracked; see `docs/RELEASE_CONTENT_POLICY_AUDIT.md` to restore it) piped to `codex exec --sandbox read-only`. Four passes found 5, 8, 6 and 3 defects, each
  concentrated in text written to correct the previous pass.

## Before saying a document is up to date

Regenerate and diff rather than assume. `just gaps` twice in a row must produce no change;
if the second run alters the file, something upstream is stale or nondeterministic.
