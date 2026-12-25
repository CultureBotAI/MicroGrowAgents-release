# Recovering the bench's answers — where the primary record lives, and the guard on it

The bench's answers arrive as **inline edits and comments on a Google Doc**, not as files
in this repository. What is version-controlled here is our *transcription* of them
(`docs/EXPERIMENTALIST_QS_RESOLVED.md`), and transcription is lossy: on 2026-08-03 the
operator typed answers inline, we republished the body over them, and one answer — **C5** —
had not been transcribed. It survived only because a snapshot happened to be on one laptop.

This document records the arrangement that keeps that from recurring, and why the primary
record is **deliberately not** in this repo.

## The split: data in Drive, guard in the repo

This repository is a **software system**. The correspondence itself is **research-project
data** and does not belong here — committing snapshots of a collaborator's document would
put project data into a software repo and grow it without bound. So:

- **The durable copy of record lives in Google Drive** — the folder
  `withheld-1602-04-not-public` ("microgrowagents"), a dedicated, **non-pruned**
  folder (Drive's own revision history *is* pruned over time, so the folder must hold
  explicit, dated snapshots, not rely on version history). Each snapshot is the plain-text
  body produced by `just snapshot-gdoc`, whose header carries the capture timestamp, the
  source URL and title, and the body SHA256.
- **A human uploads the snapshots, and the SA verifies them.** The
  `culturebot-data-downloader` service account is a *reader* on the folder; it **cannot**
  upload, because a service account has no My-Drive storage quota and would have to own the
  file (`403: Service Accounts do not have storage quota`). So after each harvest, drag the
  `outputs/gdoc_backups/*HARVEST_SOURCE*` snapshot into the folder, then run
  **`just verify-bench-snapshots`** — the SA downloads each and confirms its SHA256 matches
  the local copy (exit 1 if any is missing or differs). To let the SA upload automatically
  instead, the folder would need to be a **Shared Drive** rather than a My Drive folder.
- **The repository holds only the guard**, not the data: the reconciliation gate below, the
  `ProvenanceGap` that tracks the exposure, and this policy. No answers are stored here
  beyond the transcription that already existed.

> **Setup note:** the Drive folder id is a configuration pointer (like the Drive ids in
> `download.yaml`), not data. The `culturebot-data-downloader` service account needs
> **read** access to the folder (it verifies, it does not upload). Write access would only
> matter under the Shared-Drive option above, where the SA does the upload itself.

## The guard: publishing reconciles first (both channels)

`publish_gdoc` performs a **body-wide delete then insert**, which destroys anything in the
live document not carried into the new body — and the plain-text backup cannot capture
comments. Two channels a collaborator's answer can live in are therefore both guarded
*before* the destructive write:

1. **Comments** — `publish_gdoc` already refuses on unresolved comments
   (`just check-gdoc-comments`).
2. **Inline body text** — the new gate. `scripts/gdoc/reconcile_harvest.py` checks every
   substantive line of the LIVE body and refuses to publish (exit 7) if any is recorded in
   none of: the new body, `docs/EXPERIMENTALIST_QS_RESOLVED.md`,
   `docs/Qs_FOR_EXPERIMENTALISTS.md`, or **our own last-published body**
   (`outputs/gdoc_backups/LAST_PUBLISHED_<docid>.txt`, written after each successful
   publish so our template prose is not mistaken for a collaborator's answer). A line
   counts as reconciled when a run of consecutive words from it appears in one of those (so
   a reworded transcription still matches; a wholly un-harvested answer — the C5 case —
   matches nowhere and is caught). The last-published file is local-only; on a fresh
   machine it is simply absent and the gate over-flags rather than under-flags (safe).

Run it standalone before editing:

```bash
just reconcile-harvest <DOC_ID>                     # check the live body now
just reconcile-harvest <DOC_ID> --new-body body.txt # count kept content as reconciled
```

`publish-gdoc` runs the same check automatically. `--allow-unreconciled` overrides it, for
the case where the flagged lines are genuinely reworded boilerplate rather than a missed
answer — but read the flagged lines first; that override is the exact step that failed for
C5.

## Retired claims inside snapshots stay verbatim (#388)

Harvest-source snapshots are records of **what was actually published to the bench** —
editing one would falsify the record, exactly like editing a frozen artifact. So when a
claim is later retired, the snapshots that carried it keep the old wording forever, and
the correction lives everywhere *else*: the live document gets corrected and
re-published, and the retired-phrasings registry
(`src/microgrowagents/analysis/retired_phrasings.py`) blocks the wording from tracked
prose and from the named local narrative reports.

Known instances (non-exhaustive — sweep before treating this as the inventory): the
phrase corrected by #292/#299 — **"round-3 ICP-MS confirmation"** — survives verbatim in
`outputs/experimentalist_reviews/live_open_requests_snapshot.md`, the
`open_requests_v3.2` / `v3.4` snapshots, and two gdoc harvest sources (in one, the
phrase spans a line break, so a naive single-line grep undercounts). The snapshots'
own B1 question also proposes the paired condition-plus-control design, so it is the
retired *phrase* that survives verbatim; the retired *assertion* (pellet-only ICP-MS
as sufficient attribution) only partially. Several tracked docs also quote the phrase
under the gate's correction markers (e.g. `docs/Qs_FOR_EXPERIMENTALISTS.md`,
`docs/EXPERIMENTALIST_QS_RESOLVED.md`). The published document itself has since been
corrected; read the snapshots per `docs/INSTRUMENT_ASSAY_MAP.md` §Terminology — only
a paired **fractionated ICP-MS mass balance** (input, supernatant, washed pellet,
vessel/precipitate) attributes the loss.

## The routine, end to end

1. `just check-gdoc-comments <DOC_ID>` — harvest any comments.
2. `just snapshot-gdoc <DOC_ID> <out>` — capture the live body (header carries the SHA256).
3. Transcribe new answers into `docs/EXPERIMENTALIST_QS_RESOLVED.md`; reconcile the pending
   list in `docs/Qs_FOR_EXPERIMENTALISTS.md`.
4. **Upload the snapshot to the Drive folder** (durable copy of record), then
   `just verify-bench-snapshots` to confirm the SA sees a byte-identical copy.
5. `just publish-gdoc <DOC_ID> <new-body>` — the reconciliation gate will refuse if step 3
   missed anything.

Tracked as `gap:bench_correspondence_no_recovery_path`.
