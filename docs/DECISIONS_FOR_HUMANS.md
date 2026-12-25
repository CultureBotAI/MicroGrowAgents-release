# Decisions for humans

Distilled from `docs/ISSUE_TRIAGE_2026-08-28.md`. This file collects only the open
issues that are **blocked purely on a human/owner decision** — the repo-side
preparation is already done and merged for nearly all of them. It excludes issues
that are ready-to-implement dev work with no decision pending (e.g. #642, #643, #627,
#628, #593–595), which stay in the full triage doc instead. **#596 is the one exception
in that range** — its P2 row below is included on purpose, because it needs a human who
remembers a since-deleted branch, not a decision in the normal sense.

Like the triage doc it is drawn from, this is a snapshot, not a tracking document: once
a decision below is made, update or remove its row rather than letting it go stale here.
Re-run `/review-open-issues` to check whether this list is still accurate before relying
on it after any meaningful time has passed. *(Refreshed 2026-10-09 (#1320): every
listed issue's state was checked, and each closed one is struck with its closing date (UTC); the right-hand notes of struck rows are as they stood before closing.)*

⚠️ **CORRECTED 2026-08-28 (adversarial review of PR #644).** This intro previously listed
"#593–596" as excluded, contradicting the #596 row further down (#646). #74's PR count
below was also wrong (#647), and #637 was missing entirely (#645, inherited from the
same gap in the parent triage doc).

## P0 — blocking release

| # | Decision needed | What's already prepared |
|---|---|---|
| ~~598~~ | ~~Accept the 18 pre-existing manuscript-content findings still in git history as-is, or coordinate a `git filter-repo` history rewrite to remove them.~~ *Closed 2026-08-30.* | The prevention gate (blocks *new* violations) is already live via PR #612. Zero comments on the issue — this decision has never been recorded. |

## P1 — schedulable, decision-gated

| # | Decision needed | What's already prepared |
|---|---|---|
| ~~435~~ | ~~Rebuild the knowledge graph now (recovers ~961k missing edges) or keep the current frozen build and document the gap.~~ *Closed 2026-09-03.* | Fully diagnosed; sensitivity analysis already shows the blast radius is limited to ingredient co-occurrence numbers. `just build-db` is ready to run. |
| ~~509~~ | ~~Authorize a production rebuild of the corrupted `sheet_*` indexes.~~ *Closed 2026-09-08.* | Code fix already landed and closed as #443. |
| 74 | Run 2 trivial `ALTER` statements in production; separately decide the pace/ownership of the remaining root-cause instrumentation (item C). | Mechanical scope (A + B + concurrency handling) fully done across 8 merged PRs (#482–#489). |
| ~~637~~ | ~~Decide whether 7 LinkML schema files' `license: MIT/CC0` fields are a deliberate, documented choice (schemas licensed more permissively than the code) or an accumulated template default that should match the project license.~~ *Decided and closed 2026-10-25 (`LicenseRef-LBNL-NonCommercial-2.0` applied to the 6 unpinned schemas; `mp_medium_schema.yaml` remains exempt only while pinned in `input_data_manifest.json`).* | Neither option requires new code — just a decision and either a one-line doc note or a field update. |
| ~~544~~ | ~~Sign off on 4 named Sobol response-reporting decisions (which timepoint/response each figure and headline number should cite).~~ *Decided; #544 closed 2026-09-07 (`docs/SOBOL_NAMED_RESPONSE.md` §6). The DBTL-summary figure that held decision 4's inset is not in the SI (2026-10-09).* | Harness, producer fix, and manifest registration are all merged; recommendations are already given inline in the issue for each of the 4. |
| ~~502~~ | ~~Paste the already-drafted PQQ endpoint-vs-rate reconciliation sentence into the manuscript.~~ *Done; #502 closed 2026-09-07. The records identify the caption it went into as the DBTL-summary figure's (`docs/PQQ_STORY.md`; `docs/SOBOL_NAMED_RESPONSE.md` §6, item 4; #964), and that figure is not in the SI (2026-10-09).* | Sentence is fully drafted and ready (PR #506, #543). Cross-repo (manuscript). |
| ~~498~~ | ~~Decide whether to place the corrected Figure 4 (2 restored arrow families) or caveat the omission instead.~~ *Decided; #498 closed 2026-09-08.* | Recovery independently verified pixel-exact. |
| ~~496~~ | ~~Land the phase-decomposed "70% growth" sentence (DBTL0 ~70% vs published MP; DBTL1/2 +23% vs MP_plus) in the manuscript.~~ *Done; #496 closed 2026-09-07.* | Root cause and correct framing already established via #518. Cross-repo (manuscript). |
| 83 | Create/use a Zenodo account and make 2 named licensing decisions, then execute the deposit. *2026-10-09: ART is in the paper, so the deposit question now includes the ART bundle and the ART-guided round's measurements (#1314).* | Repo-side deposit package fully merged (PR #389, `docs/ZENODO_DEPOSIT.md`). Deliberately deferred by the owner since 2026-08-08. |
| 148 | Choose between two named alternatives for systematically harvesting bench-collaborator email answers (vs. ad hoc recording). | Specific answers already captured; this is about the general mechanism going forward. |
| 144 | Say "track the bench snapshots" (or don't) — a one-line go-ahead. | Fix prepared end-to-end and deliberately left unlanded pending exactly this phrase. |
| ~~135~~ | ~~Decide the access policy for the 20/23 manifest files currently link-readable by anyone.~~ *Closed 2026-09-08.* | Re-confirmed current state 2026-08-10; nothing has changed since. |
| 21 | Fill in the remaining `[AUTHORS]`/`[BENCH]` placeholder values in the Key Resources Table. *2026-10-12 (#1314): ART row details identified for KRT: version not recorded, `jbei/art` container with no tag/digest, mounted source checkout, TPOT 0.12.2, Python 3.12.13, numpy 1.26.4, pandas 2.3.2. Note: modifying `round2.py` text is deferred under the freeze rule (pinned by SEMANTIC_GOLDEN).* | Draft complete otherwise (PR #419, #515). Cross-repo (manuscript). |

## P2 — lower urgency

| # | Decision needed | What's already prepared |
|---|---|---|
| 580 | Decide the retention policy for session action logs (currently 6/12 retained, gitignored). | — |
| 571 | Yes/no on loading the `input_material` tab in the CMM sheet export. | — |
| 438 | Set up a Gmail app password for CI failure-alert emails (~2 minutes). | Failure path already degrades loudly without it — not currently masking anything. |
| ~~107~~ | ~~Name a contact for the project's conduct-reporting line.~~ *Decided and closed 2026-10-25 (`CODE_OF_CONDUCT.md` pointed to `mailto:mjoachimiak@lbl.gov`; `docs/known_broken_links.txt` emptied).* | 7/8 other broken-link findings already retired (PR #468). |
| 18 | Add the remaining collaborator(s)/review account to the correct Drive shared-drive membership (not just a folder share — that was the root cause). | Root cause diagnosed and documented; one collaborator's 404 is still unreproduced. |
| ~~596~~ | ~~Confirm whether the work described for branch `fix/48well-mpplus-label` landed somewhere else or was lost — the branch no longer exists on `origin` and no merge commit for it was found anywhere in history.~~ *Closed 2026-08-30.* | Needs a person who remembers this branch; not resolvable from repo evidence alone. |

## Not a decision — flag only

- ~~**#609** — its own release-tracker checklist still shows unchecked boxes for 11 issues
  that are actually already closed (#597, #599–608). Not a decision, just needs the
  checkboxes refreshed to match reality.~~ *Closed 2026-08-31.*
