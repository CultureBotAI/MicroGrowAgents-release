# Open-issue triage — 2026-08-28

Produced by the `review-open-issues` skill (`.claude/skills/review-open-issues/SKILL.md`).
This is a point-in-time snapshot, not a tracking document: the queue moves, and every
disposition below is only as current as the commit this file was added in. Re-run the
skill rather than trusting this file once meaningful time has passed — see that skill's
own "Titles are claims and they drift" note.

**Coverage:** 48 open issues, full bodies + comments fetched (no 30-item truncation), all
read. The queue was re-checked immediately before writing this report and had not moved
during the sweep (still 48, same numbers). Every "fixed by PR #N" claim was verified
against actual merge state via `gh pr view` / `git log`, not taken from issue text alone.

⚠️ **CORRECTED 2026-08-28 (adversarial review of PR #644, #645).** The count above was
right but the table wasn't: #636 and #637 (both open, both predating this report) were
missing from it entirely, so "all 48 read" was not actually backed by what got written
down. Both are now added below. #647 and #646 correct two smaller errors caught the same
review: #74's PR count (8, not 6) and a self-contradiction in `DECISIONS_FOR_HUMANS.md`'s
own exclusion list.

This is a read-only review. Nothing was closed, relabeled, or mutated as part of producing
it; see the skill's Mutation boundary section.

## Top 3 next actions

1. **#598 — the sole remaining release blocker.** The prevention gate is live (PR #612),
   but `check_manuscript_content.py --history` still fails with 18 findings (old
   manuscript docs + built-site HTML remain in git history). Zero comments — the owner
   decision it is waiting on (accept as history vs. coordinate a `git filter-repo`) has
   never been made or recorded anywhere. This is also the *only* unmet item in #609's own
   release-tracker checklist (its other 11 children are already closed).
2. **#642 and #643 — both filed 2026-08-28 from PR #641's adversarial review, both still
   open.** #642: `run_dual_analysis_with_audit.py` independently duplicates the exact
   hardcoding bug #641 just fixed in `run_dual_analysis.py`. #643: the regenerated
   round-1 asezuran Sobol table (from #638) ranks its own response column as an
   "ingredient" (ST≈0.9997) — a real defect in a report that is now correct in every
   other respect. Both are small, well-scoped follow-ups to recently-merged work.
3. **#435 — KG rebuild vs. freeze decision.** A rebuild recovers ~961k missing edges; the
   sensitivity analysis (already done, in the issue's own comments) narrows the blast
   radius to ingredient co-occurrence numbers only. Mechanics are already built
   (`just build-db`); this is cheap to execute once an owner decides.

## Dependency-ordered priority table

| # | Title | Status / evidence | Blockers | Execution class | Next acceptance test |
|---|---|---|---|---|---|
| **P0** |||||
| 598 | No-manuscript-content history reconciliation | Prevention gate live (PR #612); `--history` still FAILS (18 findings, verified live). Zero comments — no owner decision recorded. | none (owner decision only) | read-only decision + optional `git filter-repo` coordination | `check_manuscript_content.py --history` passes, or a recorded no-rewrite decision with rationale |
| **P1** |||||
| 609 | Release hardening tracker | 11/12 children closed; only #598 open. Tracker checklist itself is stale (still shows unchecked boxes for closed items). | #598 | read-only | close once #598 closes; update checklist now regardless |
| 642 | `run_dual_analysis_with_audit.py` duplicates #639's bug | New, unaddressed, confirmed via own review evidence (line ~269 + Step 5 default) | none — ready to fix | local fast (delegate to #641's helpers or mirror the fix) | re-run against asezuran/round-2-growth dirs, correct filenames produced |
| 643 | Sobol self-correlation artifact (`max_Nd_uM_absolute` as its own ingredient) | New, unaddressed, confirmed by direct CSV inspection | none | local fast (`_detect_ingredient_columns` fix) | regenerated `sensitivity_sobol_absolute.csv` excludes `max_*` derived columns from the ingredient set |
| 435 | KG rebuild vs. freeze (~961k missing edges in production) | Fully diagnosed (3 investigation comments); sensitivity analysis complete — only co-occurrence numbers at risk | owner go-ahead | requires full local rebuild (`just build-db` + re-run KG-derived analyses) | rebuild done and diffed, or freeze+document with the named unattributed-edge gap |
| 509 | Production sheet_* indexes corrupt | Code fix landed (#443 CLOSED); production itself not yet re-built | owner (production write access) | owner-run `just build-db` or manual index rebuild | index-served vs scan-served counts agree on production |
| 74 | Provenance write-path instrumentation | Mechanical scope (A+B+concurrency) fully done across 8 PRs (#482–#489); only root-cause C (per-agent `record_*` calls) and 2 trivial owner ALTERs remain | none blocking; owner ALTERs are cheap | owner ALTERs: read-only SQL; C: phased judgment work | production ALTERs run; first agent instrumented with `record_tool_call` |
| 544 | Sobol response-naming decisions (740/600 nm × peak/AUC) | Code complete (harness, producer fix, manifest registration all merged); 4 reporting decisions await author sign-off, with recommendations already given inline | none — decisions only | read-only + a figure edit once decided | 4 decisions made; Figure S3 inset matches its stated axis |
| 502 | PQQ endpoint-vs-rate reconciliation sentence | Repo-side fully done (PR #506, #543 — ready-to-paste sentence exists) | none — cross-repo | paste into manuscript (owner) | sentence appears in manuscript Methods/Discussion |
| 498 | Figure 4 provenance recovery exposes suppressed arrows | Recovery verified pixel-exact; corrected render differs only in 2 restored arrow families; generating script confirmed absent from manuscript repo (PR #543 comment) | author decision | author paste or caption | corrected figure placed, or omission consciously caveated |
| 496 | "70% growth improvement" claim unsupported | Root cause reframed and CLOSED via #518 (MP_plus = DBTL0); #496 is explicitly the correct remaining tracker per #518's own closing comment, not a duplicate | none — writing only | cross-repo (manuscript sentence) | phase-decomposed sentence (DBTL0 ~70% vs published MP; DBTL1/2 +23% vs MP_plus) lands |
| 591 | `claim:r2_nd_no_condition_beats_control` cites wrong estimator's q | Root cause fully diagnosed and fix specified; NOT independently re-verified against the current local manifest in this pass (would require a manifest rebuild, out of this review's scope) | none | local manifest edit + rebuild | `q_plate_local_bh = 0.7370` is the quoted evidence value |
| 83 | Zenodo DOI deposit | Repo-side package ready and merged (PR #389, `docs/ZENODO_DEPOSIT.md`); **deposit itself deferred by owner** 2026-08-08 | owner (Zenodo account + 2 licence decisions) | owner action, then clean-machine verify | DOI recorded, `download.yaml` repointed, 2 MAJOR gaps closed |
| 148 / 144 | Bench correspondence not tracked / email answers unharvested | #144: fix prepared end-to-end, deliberately unwound pending explicit go-ahead. #148: specific answers now recorded; systemic email-harvest fix needs an owner choice between two named options | owner one-line decision each | trivial once decided | either commits land, or a named alternative (Drive mirror) is chosen |
| 135 | 20/23 manifest files link-readable by anyone | Access-policy decision only, re-confirmed 2026-08-10, still exactly 20/23 | owner | read-only until decided | a written policy decision, or a permissions sweep |
| 627 | `DesignMaxProOptBlockSkill.execute()` — DataFrame not JSON-serializable | New (2026-08-26), no PR/commit references it — confirmed still open, not fixed elsewhere | none | local fast, clear repro given | repro in issue body returns `success: True` |
| 628 | `RecommendMediaComprehensiveWorkflow.run()` — FK constraint violation | New (2026-08-26), no PR/commit references it — confirmed still open | none | local fast–medium (session_id lifecycle bug) | repro returns without the FK error |
| 218 | CI speed (items 3–4) | Items 1–2 done (PR #476, merged, confirmed by commit); 3–4 (parallel job split, docs-only dep group) explicitly still open per the same comment | none | CI config work, needs a dependency-set design first | lint/link failure reports without waiting on full setup |
| 21 | Key Resources Table gaps | Repo-side draft done (PR #419) + Bakta version filled (PR #515); remaining slots are named `[AUTHORS]`/`[BENCH]` placeholders only | owner (fill slots) | trivial once answered | slots filled, pasted into manuscript |
| 86 | PR #81 review should-fix cluster | 2 of ~10 items fixed (PR #478, confirmed merged); remainder explicitly "deliberately not rushed" — bench-facing calibration-script fixes + gate-brittleness items | none blocking, scoped as deferred | local fast (each item independent) | each sub-item's own stated fix |
| 636 | Outreach agent-card docs reference `LICENSE.txt` (file is `LICENSE`) | Filed from #635's review; predates that fix. Mechanical: two files' `license_link` + prose, plus a filename typo in one of them | none | local fast | both files point at `LICENSE`; typo fixed or intentionally left with a stated reason |
| 637 | LinkML schema files declare `license: MIT/CC0`, inconsistent with project license | Filed from #635's review. 7 schema files across `src/microgrowagents/schema/` carry a stale/inconsistent per-file license field | owner (deliberate-separate-schema-license vs. accumulated-template-default) | read-only until decided | each field has a documented reason to differ, or matches the project license |
| **P2** |||||
| 593 | `MP_latinhypercube` misleading name | Well-scoped, author recommends cheap option (README note) over full rename; no urgency | none | local fast (README add) | README states the Sobol→MaxPro reality |
| 594 / 595 / 596 | Figure regen: scatterplot mirror-triangle, mislabeled title, 3 label fixes | All well-specified, no comments yet. **#596 flags a dependency risk**: it instructs work on branch `fix/48well-mpplus-label`, which no longer exists on `origin` and has no merge commit found anywhere in history — worth checking with whoever created it before assuming the instructions are still actionable | #596: branch-existence unresolved | figure-render only, no pinned baseline touched | regenerated asset + path reported |
| 580 | Session action logs 6/12 retained, gitignored | Records-retention policy decision | owner | read-only decision | policy recorded either way |
| 572 / 571 | CMM sheet export hardening / input_material tab | Both explicitly low-priority in their own bodies | none | small local fixes / owner Q | atomic export; or a yes/no on loading `input_material` |
| 438 | Gmail app password for CI alerts | Trivial 2-minute owner action; failure path already degrades loudly (not masked) | owner | owner-only, ~2 min | nightly email step succeeds |
| 107 | Broken markdown link baseline | 7/8 retired (PR #468, confirmed merged); sole remainder needs a conduct-contact decision | owner (name a contact) | trivial once named | baseline file empties |
| 20 | Fresh-clone reproducibility | Nearly complete: Figs 1/2/3/8 + Table 1 verified (PRs #423/#432/#436, confirmed merged); Fig 4 tracked separately as #498 | #83 (partial, for third-party clone) | mixed | clean-machine full download once #83 lands |
| 18 | Drive sharing for BER-CMM-AM1 | Root cause (shared-drive membership, not folder share) fixed and documented; original 404 cause unreproduced/unexplained | owner (add remaining authors + review account) | owner-only | a currently-404'd collaborator confirms `just download` completes |
| 9, 10, 11, 13, 57–61, 76–80 | MCP server, telemetry, sandboxed-agent, OpenScientist case study, post-release re-enables (GapMind/GrowthCodon/KGReasoning/Reconcile/LiteratureAgent), task-manager & memory roadmap phases | All explicitly deferred/roadmap-staged in their own bodies (post-round-3, post-release, or multi-phase design docs with no urgency signal); none blocks current work | mixed, internal to each roadmap | large, none read-only | each issue's own stated acceptance criteria |

## CLOSE/UPDATE candidates

None of the 48 open issues qualify for closure on the evidence gathered — every one that
looked plausibly stale (#496, #509, #74, #107, #218, #86, #18, #20) turned out to have a
genuinely narrower but still-real residual, confirmed against actual merge state rather
than a PR body's claim. The one **UPDATE** worth doing mechanically: **#609's own
checklist** still shows unchecked boxes for #597, #599–608, all of which are confirmed
closed — updating it to reflect reality (rather than closing the tracker, since #598 is
still open) would make the tracker trustworthy again at a glance.

## Unresolved evidence gaps

- **#591**: fix is fully specified but not independently re-verified against the
  *current* local `data/provenance/round2_manifest.yaml`, since that would require a
  manifest rebuild — out of scope for a read-only pass.
- **#598 `--archives` mode**: `check_manuscript_content.py --archives` needs a built
  wheel/sdist path as an argument; none exists locally, and building one wasn't attempted
  (avoids an unbidden build under the mutation boundary). The `--tracked`/`--staged`/
  `--history` three checks were run; archives remain unverified this pass.
- **#596's branch dependency** (`fix/48well-mpplus-label`) could not be resolved —
  genuinely missing from `origin`, with no merge commit found anywhere in `git log --all`.
  This needs a human who knows whether that work landed under a different branch/commit
  or was lost.
- **Cross-repository ownership**: #496, #502, #498, #544's four decisions, and #21's
  remaining slots are all manuscript-facing writing/decision work that belongs in
  `repo-research-writer/manuscript/MicroGrowAgents_v8/` once decided — the repo-side
  preparation for all of them is already done and merged.

## Costly work that must wait for a decision

In dependency order: (1) #598's history-rewrite decision, unblocking (2) the
archival/Zenodo release generally including #83's actual deposit (owner Zenodo action +
2 licence calls); (3) #435's KG rebuild (a real local rebuild + re-run of KG-derived
analyses) sits behind an owner go-ahead, not a technical blocker; (4) #144's "track the
bench snapshots" is a one-line go-ahead away from landing. None of these were run in this
review.
