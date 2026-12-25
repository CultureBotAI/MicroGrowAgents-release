# Manuscript-related open-issue triage — 2026-08-29

A filtered slice of the full open-issue queue (see `docs/ISSUE_TRIAGE_2026-08-28.md`
for the complete sweep), scoped to issues whose resolution requires a manuscript
text/figure/table edit, or that assess the correctness of something the manuscript
currently states. Like the full triage, this is a point-in-time snapshot, not a
tracking document — re-verify before trusting it once meaningful time has passed.

**Scope method:** every open issue title/body was checked against this criterion; the
10 below matched squarely. Each issue's current state (still OPEN, comment count) was
re-confirmed live on 2026-08-29, after the 2026-08-28 full sweep, with no changes found
in the interim.

**Borderline, deliberately excluded** (see rationale at the end): #593, #20, #144, #148.

## Priority table

| # | Title | Manuscript touchpoint | Status / evidence | Blocker | Next step |
|---|---|---|---|---|---|
| **P0** |||||
| 598 | Reconcile no-manuscript-content policy with tracked history | Repo boundary, not a claim — but blocks archival release of the manuscript-adjacent repo | Prevention gate live (PR #612); `--history` still fails, 18 findings. Zero comments — no owner decision recorded | owner decision only | accept as history, or coordinate `git filter-repo` |
| **P1** |||||
| 496 | "70% growth improvement in two DBTL rounds" — unsupported as stated | Manuscript sentence | Root cause reframed & correctly tracked here (not a duplicate) per #518's closing comment | writing only, cross-repo | phase-decomposed sentence (DBTL0 ~70% vs published MP; DBTL1/2 +23% vs MP_plus) |
| 591 | `claim:r2_nd_no_condition_beats_control` cites the secondary estimator's q, not the primary | Manuscript's headline "no condition beats control" q-value | Root cause fully diagnosed, fix specified; not re-verified against current local manifest (needs rebuild) | none | quote `q_plate_local_bh = 0.7370` instead |
| 544 | Sobol response-naming: 740/600 nm × peak/AUC, 2×2 asymmetric | Figure S3 inset + any "factor sensitivity" claim | Code complete; 4 reporting decisions await author sign-off, recommendations given inline | decisions only | 4 decisions made; figure matches its stated axis |
| 502 | "PQQ least important" claim (its figure, from ART's earlier run, was removed on 2026-11-25, #1813) vs. keeping PQQ variable | Manuscript Methods/Discussion reconciliation sentence | Repo-side fully done, drafted and available for the manuscript session (PR #506, #543) | writing only, cross-repo | sentence lands in manuscript |
| 498 | Figure 4 recovered pixel-exact; published asset suppresses 2 PQQ evidence arrows | Manuscript Figure 4 | Recovery verified pixel-exact | author decision | corrected figure placed, or omission caveated |
| 21 | Key Resources Table incomplete | Manuscript STAR Methods table | Draft done (PR #419, #515); only `[AUTHORS]`/`[BENCH]` placeholders remain | owner fills slots | pasted into manuscript |
| 594 | MaxPro scatterplot-matrix figure: duplicated triangle, resolution | Manuscript figure | Well-specified, no comments | none — ready to fix | regenerated asset |
| 595 | Pairwise response-surface grid: title still says "specific growth rate" | Manuscript figure | Well-specified, no comments | none — ready to fix | corrected in-render title |
| 596 | 48-well validation figure: 3 in-render label fixes | Manuscript figure | Well-specified, **but its instructed branch `fix/48well-mpplus-label` no longer exists on origin** — needs a human who remembers it | branch-existence unresolved | confirm before assuming actionable |

## Bottom line

Nothing here is P0 in the sense of "wrong in the current draft and undiscovered" —
#496/#591/#502 are audit findings with fixes already specified, not open questions.
The actual blocking item is #598 (repo/release hygiene, not manuscript truth).
Everything else is either a cross-repo paste waiting on the manuscript session, an
author sign-off, or a ready-to-run figure regen — #596 is the one with a genuine
unresolved question (a vanished branch) that needs a human, not more analysis.

## Borderline issues, deliberately excluded

- **#593** (`MP_latinhypercube` misleading directory name) — affects reproducibility of
  *how a design was generated*, but nothing manuscript-facing currently cites the
  directory name itself. Author recommends a cheap README note.
- **#20** (fresh-clone reproducibility) — verifies manuscript figures/tables reproduce
  from a clean checkout (Figs 1/2/3/8 + Table 1 already verified; Fig 4 tracked
  separately as #498). More of an infrastructure check than a manuscript-content issue,
  but touches the same figures.
- **#144 / #148** (bench correspondence tracking) — feeds manuscript Methods
  disclosures indirectly (e.g. wavelength/dose attestations already cited in the
  manuscript), but the issues themselves are about *process*, not a specific
  manuscript claim.
