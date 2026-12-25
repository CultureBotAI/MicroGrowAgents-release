# Open-issue triage — 2026-08-30

Produced by the `review-open-issues` skill (`.claude/skills/review-open-issues/SKILL.md`).
This is a point-in-time snapshot, not a tracking document: the queue moves, and every
disposition below is only as current as the commit this file was added in. Re-run the
skill rather than trusting this file once meaningful time has passed — see that skill's
own "Titles are claims and they drift" note.

**Coverage:** 51 open issues at sweep time, full sweep, all re-verified against live
`gh`/`git` state (not carried over from the 2026-08-28 sweep except where `updatedAt`
was confirmed unchanged). The queue did not move during the sweep. Six issues identified
as confirmed-resolved were closed immediately after this sweep, with cited evidence —
see "Closed as part of this sweep" below.

This is a read-only review followed by explicit, user-authorized closures. Nothing else
was mutated.

## Top 3 next actions (at sweep time, now actioned)

1. **#609** — all 12 children and its last blocker (#598) confirmed closed. *(Closed.)*
2. **#645, #646, #647** — all three doc-triage fixes confirmed live on `main`. *(Closed.)*
3. **#652, #653** — same pattern, fixed same-day in `docs/RELEASE_CONTENT_POLICY_AUDIT.md`. *(Closed.)*

## Closed as part of this sweep

| # | Title | Evidence | Fixed in |
|---|---|---|---|
| 609 | Review follow-up tracker | All 12 children + #598 individually confirmed CLOSED via `gh issue view` | (tracker, no single fixing commit) |
| 645 | Triage doc coverage claim false | `docs/ISSUE_TRIAGE_2026-08-28.md` now includes #636/#637, confirmed by grep | PR #644, commit `757540b` |
| 646 | DECISIONS_FOR_HUMANS.md self-contradiction | Intro now correctly excludes #593-595, names #596 as the exception | PR #644, commit `757540b` |
| 647 | #74 PR-count undercount | Both docs now say "8 PRs (#482-#489)" | PR #644, commit `757540b` |
| 652 | RELEASE_CONTENT_POLICY_AUDIT.md PR-count/merge-ref inaccuracies | Now says "49 separate", drops the false /merge permanence claim | PR #651, commit `094996c` |
| 653 | RELEASE_CONTENT_POLICY_AUDIT.md deleted-not-struck-through text | Checklist sentences restored with strikethrough | PR #651, commit `094996c` |

## Genuinely open work

| # | Title | Status / evidence | Blocker | Execution class | Next test |
|---|---|---|---|---|---|
| **P1** |||||
| 435 | KG rebuild vs. freeze (~961k missing edges) | Unchanged since 08-28: fully diagnosed, sensitivity analysis narrows blast radius to co-occurrence numbers | owner go-ahead | requires full local rebuild | rebuild diffed, or freeze+document |
| 509 | Production sheet_* indexes corrupt | Unchanged: code fix landed (#443); production not yet rebuilt | owner prod access | owner-run rebuild | index vs scan counts agree |
| 74 | Provenance write-path instrumentation | Unchanged: mechanical scope done across 8 PRs; root-cause C + 2 owner ALTERs remain | owner ALTERs cheap | owner ALTERs; C is phased work | production ALTERs run |
| 544 | Sobol response-naming decisions (740/600 nm × peak/AUC) | Unchanged: code complete, 4 decisions pending, recs given inline | decisions only | read-only + figure edit once decided | 4 decisions made |
| 502 | PQQ endpoint-vs-rate reconciliation sentence | Unchanged: repo-side fully done | writing only, cross-repo | paste into manuscript | sentence lands |
| 498 | Figure 4 suppressed-arrow recovery | Unchanged: verified pixel-exact | author decision | author paste or caption | figure placed or caveated |
| 496 | "70% growth improvement" claim | Unchanged: correctly reframed via #518 | cross-repo | writing only | sentence lands |
| 591 | Wrong-estimator q-value citation | Unchanged: fix specified, not re-verified against current manifest | none | local manifest edit + rebuild | correct q quoted |
| 83 | Zenodo DOI deposit | Unchanged: package ready, deposit deferred by owner | owner Zenodo + licence calls | owner action | DOI recorded |
| 148 / 144 | Bench correspondence tracking | Unchanged: prepared, pending owner go-ahead | owner one-liner | trivial once decided | commits land |
| 135 | Manifest link-access policy | Unchanged: still 20/23 anyone-readable | owner | read-only decision | policy recorded |
| 642 | `run_dual_analysis_with_audit.py` duplicates #639's bug | Still open, unaddressed, confirmed via git log (no fixing commit found) | none | local fast | correct filenames from asezuran/round-2-growth dirs |
| 643 | Sobol table self-correlation artifact | Still open, unaddressed | none | local fast | `_detect_ingredient_columns` excludes `max_*` |
| 636 | Outreach docs reference LICENSE.txt | Still open, unaddressed | none | local fast | mechanical fix |
| 637 | Schema license fields inconsistent | Still open, needs owner decision (deliberate vs. accumulated) | owner decision | read-only until decided | field updated or documented |
| 627 | DesignMaxProOptBlockSkill JSON crash | Still open, confirmed unfixed | none | local fast | repro clears |
| 628 | RecommendMediaComprehensiveWorkflow FK bug | Still open, confirmed unfixed | none | local fast-medium | repro clears |
| 218 | CI speed (items 3-4) | Unchanged: items 1-2 done, 3-4 open | none | CI config work | lint/link without full setup wait |
| 21 | Key Resources Table gaps | Unchanged: only placeholder slots remain | owner fills slots | trivial once answered | pasted into manuscript |
| 86 | PR #81 should-fix cluster | Unchanged: 2/10 done, rest deliberately deferred | none blocking | local fast, each independent | each sub-item's own fix |
| **P2** |||||
| 593-595 | Figure/naming fixes | Unchanged: well-scoped, ready | none (596 branch caveat n/a, 596 itself closed) | figure-render only | regenerated assets |
| 580, 572, 571, 438, 107, 20, 18 | Various small/owner-gated items | Unchanged from 08-28 | mostly owner one-liners | mixed | — |
| 9, 10, 11, 13, 57-61, 76-80 | Roadmap/deferred (MCP, telemetry, post-release re-enables, task-manager phases) | Unchanged: explicitly staged for later in their own bodies | none blocking now | large, none read-only | each issue's own criteria |

## Unresolved evidence gaps

- **#591**: fix specified but not re-verified against the current local manifest (needs a rebuild, out of scope for read-only triage).
- **Cross-repository ownership**: #496, #502, #498, #544's 4 decisions, and #21's remaining slots are all manuscript-facing writing/decision work belonging in `repo-research-writer/manuscript/MicroGrowAgents_v8/` — repo-side prep is done for all.
- **Minor, not filed separately**: `docs/DECISIONS_FOR_HUMANS.md` still lists #596 as an open decision row even though #596 itself closed 2026-08-30 (fixed via PR #649). Worth a follow-up doc pass, not urgent enough to warrant its own issue.

## Costly work that must wait for a decision

In order: (1) #435's KG rebuild (owner go-ahead only, not technically blocked); (2) #83's Zenodo deposit (owner Zenodo account + 2 licence calls); (3) #144's "track the bench snapshots" one-line go-ahead. None were run in this review. #598's original blocking concern (manuscript content reachable in git history before public release) is now fully resolved via a policy decision (private-forever + fresh repo at release time, PR #651) rather than a rebuild — no further costly work needed there.
