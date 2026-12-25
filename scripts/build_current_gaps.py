"""Generate docs/BENCH_GAPS.md: every open provenance gap, plus the artifact loss ledger.

Two sources, deliberately:

1. **Open gaps** are read from the built DBTL manifests, never retyped. NEXT_TASKS.md
   was hand-maintained and drifted in both directions -- it listed a closed gap as
   open and omitted two open MAJOR ones -- so this file is generated instead.

2. **The loss ledger** is curated here, because it records events the manifests
   cannot: files that were clobbered, overwritten or lost. A manifest pins what an
   artifact *is*; it cannot record that a different artifact used to exist and no
   longer does.

Run ``just gaps`` after ``just build-provenance-manifest``. If the manifests have
not been built the gap section says so rather than silently emitting an empty list.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

MANIFEST_DIR = Path("data/provenance")
# Built manifests are local provenance artifacts and may predate a repository-boundary
# change. Keep generated documentation from resurrecting an obsolete in-repository
# manuscript locator when those manifests are rendered after the source document moved.
RELOCATED_DOCUMENT_PATHS = {
    "docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md": (
        "repo-research-writer/manuscript/MicroGrowAgents_v8/"
        "MANUSCRIPT_REVISIONS_FROM_AUDIT.md"
    ),
}
#: Both registers live under docs/ since 2026-07-31; only STATUS.md and
#: NEXT_TASKS.md remain at the repo root. Paths are relative to the repo root,
#: which is where `just gaps` runs.
OUT_DEFAULT = Path("docs/BENCH_GAPS.md")


def markdown_heading_anchor(gap_id: str) -> str:
    """Return the MkDocs heading ID generated for a provenance gap identifier."""
    return gap_id.removeprefix("gap:")


# --------------------------------------------------------------------------- #
# Curated loss ledger. Add an entry whenever an artifact is overwritten, moved
# aside or lost. `status` is one of:
#   LOST        -- unrecoverable; nothing on disk or in git reproduces it
#   REGENERATED -- was lost, since rebuilt from pinned inputs and verified
#   RECOVERED -- was overwritten, since restored from a verified source
#   ARCHIVED  -- superseded but retained under a datestamped name
#   EXTERNAL    -- referenced but not held in this repository
#   RESOLVED    -- was one of the above; the underlying problem is now fixed
# --------------------------------------------------------------------------- #
LOSSES: list[dict] = [
    {
        "status": "REGENERATED",
        "path": "data/cache/kg_microbe/combined_ingredients.npz",
        "what": "Embedding index the v13 agentic run read — 208,811 embeddings.",
        "when": (
            "Destroyed by the 2026-05-04 in-place cache rebuild; regenerated 2026-07-27."
        ),
        "evidence": (
            "Named in data/designs/MP_plus/MP_plus_v13_agentic/"
            "recommendations_v13_agentic.yaml (record_count: 208811). The directory no "
            "longer exists."
        ),
        "impact": (
            "Was blocking: AnalogyReasoningAgent is manuscript-included and its output "
            "(recommendations_alternates_v13.tsv) could not be reproduced. The current "
            "cache at data/cache/embeddings/ is a DIFFERENT build (208,857 embeddings, "
            "from the v2 embedding) and is not a substitute."
        ),
        "mitigation": (
            "Rebuilt from the pinned 2026-02-01 embedding with the node-type prefixes "
            "recorded in the cache metadata, reproducing **exactly 208,811** nodes out of "
            "1,449,336 scanned — matching record_count in recommendations_v13_agentic.yaml. "
            "Now pinned in kg_artifacts_manifest.json under a versioned path. **Caveat:** "
            "the original was never checksummed, so the exact count match is strong "
            "evidence of equivalence, not proof of byte-identity."
        ),
        "gap": "gap:r1_kg_embedding_version_unpinned",
    },
    {
        "status": "RECOVERED",
        "path": (
            "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis/"
            "INTERPRETATION_{REPORT,EVIDENCE}.md"
        ),
        "what": "Retained round-1 interpretation templates, frozen under SHA256.",
        "when": "Overwritten 2026-07-26 19:57 by a full pytest run.",
        "evidence": (
            "tests/agents/test_experimental_interpretation_agent.py defaulted its output "
            "directory to the live analysis dir. Detected by checksum drift in "
            "test_in_repo_entity_checksums_match_disk[round1]."
        ),
        "impact": (
            "These retained templates are distinct from the original model outputs "
            "recovered from native history under #847. Exact source/input versions "
            "for the templates remain open; replacing them would lose the historical record."
        ),
        "mitigation": (
            "Restored from commit ee4d8a6 — both match their recorded SHA256. The "
            "regenerated copies are retained as *_PYTEST_REGENERATED_20260726_200527.md. "
            "Root cause fixed in commit fa06084; verified across a full suite run."
        ),
        "gap": None,
    },
    {
        "status": "ARCHIVED",
        "path": "outputs/round2_{3way_pareto,mc_pareto}_PRE_GROWTHAXIS_20260726_194530/",
        "what": "Pareto and Monte-Carlo outputs computed on the mismatched growth axis.",
        "when": "Moved aside 2026-07-26 before recomputation.",
        "evidence": (
            "15 files. The baseline rerun was REPORTED to reproduce them byte-for-byte, but "
            "the comparison hashes were never recorded, so that is a historical report and "
            "not independently verifiable now — several counterparts have since been "
            "regenerated. Treat as reported, not evidenced."
        ),
        "impact": (
            "None — retained deliberately so the published numbers stay inspectable "
            "alongside the corrected ones."
        ),
        "mitigation": "Superseded by outputs/round2_mc_pareto_samewell/ and the comparison report.",
        "gap": None,
    },
    # Both entries below added 2026-08-04 from an independent review. Two datestamped
    # archives had sat on disk since 2026-07-27 with no ledger entry, which is exactly
    # what this ledger's own instructions above say to record. Neither is a data loss;
    # the point of recording them is that a reader comparing a published number against
    # the current tree needs to know a supersession happened and what it changed.
    {
        "status": "ARCHIVED",
        "path": "outputs/round2_mc_pareto_samewell_PRE_RELABEL_20260727/",
        "what": "Same-well MC Pareto run whose figures labelled their own axis 740 nm.",
        "when": "Moved aside 2026-07-27, superseded by a relabel and not a recomputation.",
        "evidence": (
            "The directory carries its own WHY_ARCHIVED.md, which states that "
            "mc_pareto_membership.tsv is byte-identical to the current one for all "
            "reported columns — nothing numeric changed. Confirmed 2026-08-04: the TSVs "
            "match; the report and both figures differ."
        ),
        "impact": (
            "None numerically. The defect was a LABEL: mc_pareto_round2.py hardcoded the "
            "biomass axis as the SUPERSEDED wording \"OD600 (740 nm)\" — quoted here "
            "because the archive is what it names — the Biolog wavelength, while this run "
            "reads the arsenazo plate's own 600 nm channel — so every figure here "
            "described its x-axis as a measurement from the other plate, the precise "
            "confusion the same-well analysis exists to remove. Caught by an independent "
            "review, not by a check.\n"
            "Worth reading alongside gap:od600_is_a_placeholder_name, which is the SAME "
            "error with the operands reversed: there, 740 nm values sit under an OD600 "
            "name. A wavelength asserted anywhere other than the modality registry has "
            "now been wrong in both directions."
        ),
        "mitigation": (
            "The script now derives the label from the input path and accepts "
            "--biomass-label. Retained because the manifest records a replay against this "
            "directory's contents; deleting it would make that record unverifiable."
        ),
        "gap": "gap:od600_is_a_placeholder_name",
    },
    {
        "status": "ARCHIVED",
        "path": (
            "outputs/plate_designs_v10_maxprooptblock_long__round2_results_"
            "experimental_analysis_absolute_PRE_NESTED_RENAME_20260804/"
        ),
        "what": "Round-2 growth analysis before its NESTED columns were renamed (#207).",
        "when": "Moved aside 2026-08-04, superseded by a rename and not a recomputation.",
        "evidence": (
            "Verified file by file against the current directory: 128 files BYTE-IDENTICAL, "
            "4 changed, and 0 of those 4 differ anywhere below the header line. The rename "
            "edits the header and copies every data row verbatim, which "
            "test_csv_data_rows_are_byte_identical asserts rather than assumes — a pandas "
            "round-trip can restyle floats, which would turn a cosmetic rename into a "
            "silent data rewrite. Carries its own WHY_ARCHIVED.md."
        ),
        "impact": (
            "None numerically. The directory had been contradicting itself: its own "
            "measurement_modality.yaml declares 740 nm and its top-level columns were "
            "already Abs740_*, but four nested files under optimization/ and "
            "response_surfaces/ still carried the OD600 placeholder, because "
            "postprocess_measurement_data.py globbed top-level *.tsv only — no rglob, no "
            "*.csv — so it never visited them.\n"
            "The FILENAME surface_predictions_od600_absolute.csv still encodes the "
            "placeholder. Deliberately unchanged: analyze_response_surfaces.py builds that "
            "name from the measurement it is given, so it is a producer concern, and "
            "renaming the file would break the paths consumers construct."
        ),
        "mitigation": (
            "Glob widened and CSV headers handled explicitly; `just check-wavelength-labels` "
            "confirms no file under the 740 nm-declared directory carries an OD600 name."
        ),
        "gap": "gap:od600_is_a_placeholder_name",
    },
    {
        "status": "ARCHIVED",
        "path": "outputs/round2_nd_within_plate_PRE_PRIMARY_LABEL_FIX_20260727/",
        "what": "Within-plate Nd contrasts before the PRIMARY significance test was changed.",
        "when": "Moved aside 2026-07-27.",
        "evidence": (
            "Verified 2026-08-04: nd_within_plate_t2.tsv and _t3.tsv are BYTE-IDENTICAL to "
            "the current ones. Only the two reports differ, and no WHY_ARCHIVED.md was "
            "written — the reason had to be reconstructed by diffing them, which is why "
            "this entry records it."
        ),
        "impact": (
            "The headline changed even though the data did not. The archived reports make "
            "the GLOBAL pooled-variance t primary and read \"48 significant, 1 beating "
            "control\"; the current ones make the PLATE-LOCAL pooled variance primary — "
            "because Levene rejects the equal-variance assumption the global test needs — "
            "and read \"0 beating control, 47 significantly worse\". So \"one condition "
            "beats the control on Nd\" and \"none does\" are the same numbers under two "
            "choices of primary test. Any external quotation of the earlier figure is "
            "traceable only through this entry."
        ),
        "mitigation": (
            "Both retained under datestamped names; the current reports name all four "
            "tests in rank order with the demotion stated."
        ),
        "gap": None,
    },
    {
        "status": "ARCHIVED",
        # Glob widened 2026-08-04: this read `data/**/*_INCORRECT_LABELS_2026022*`, which
        # cannot reach outputs/, so
        # outputs/plate_designs_v10_maxprooptblock_long__results_growth_improvement_INCORRECT_LABELS_20260223_121956
        # was silently outside the ledger although it is the same 2026-02-23 event this
        # entry describes. The entry was never wrong about what happened, only about how
        # much of it it covered.
        "path": (
            "outputs/*_SWAPPED_LABELS_20260223_144009/ · "
            "outputs/*_INCORRECT_LABELS_2026022*/ · data/**/*_INCORRECT_LABELS_2026022*"
        ),
        "what": "Outputs and inputs from the 2026-02-23 Methanol/Succinate column swap.",
        "when": "Swap applied and reverted the same day, 2026-02-23.",
        "evidence": (
            "Plate files are byte-identical to their pre-correction archives, so the "
            "revert was clean."
        ),
        "impact": (
            "None from the swap event itself. The two round-1 records ARE mutually "
            "transposed on Methanol/Succinate, and that was a blocking scientific "
            "question until 2026-07-27 — but it is no longer one, and this entry went on "
            "asserting it was until 2026-07-29. The operator resolved it directly: "
            "\"discard pipetting protocol that was suggested by claude. I used the "
            "concentration designs and built my own hamilton vantage files.\" So the "
            "design matrix is authoritative and the generated pipetting protocol is not. "
            "Recorded verbatim in docs/EXPERIMENTALIST_QS_RESOLVED.md.\n"
            "The caveat that survives: this rests on operator attestation plus agreement "
            "with the design matrix, not on an independent Hamilton run log. That is "
            "corroborated testimony — weaker than a machine record, stronger than an open "
            "question — and keeping that distinction visible is what this ledger is for."
        ),
        "mitigation": "Both sides retained under datestamped names.",
        "gap": None,
    },
    {
        "status": "RECOVERED",
        "path": "outputs/round2_recommendations/",
        "what": (
            "The round-2 to round-3 design recommendation set, including "
            "v16_revised_recommendation.md — the authoritative revised recommendation and "
            "the primary source for the v16 anchor allocation. The directory carries a "
            "RETRACTED_PAIRING.md marker: its JOINT growth-vs-Nd reasoning rests on the "
            "retracted cross-plate pairing, while growth-only content is unaffected (#723)."
        ),
        "when": (
            "Absent and believed lost once outputs/ was gitignored; recovered 2026-07-25 "
            "from git history at commit 4f161b3^."
        ),
        "evidence": (
            "The round-2 manifest records both the loss and the recovery source "
            "(4f161b3^, before outputs/ left the tree). Five files are present again."
        ),
        "impact": (
            "Provenance-relevant, which is why it belongs here: the recovery is what "
            "exposed the revised recommendation, and that document is what settled Option "
            "B at 19 wells against the 22 recorded elsewhere. Until 2026-07-29 this entry "
            "was MISSING, so a reader of the ledger saw no trace of a file that had been "
            "lost and restored — while the ledger's own instructions say to add one "
            "whenever an artifact is lost or moved."
        ),
        "mitigation": (
            "Recovered in place and now covered by the frozen-baseline check. The general "
            "exposure — outputs/ gitignored while holding non-regenerable LLM-authored "
            "artifacts — is the real issue, not this instance."
        ),
        "gap": None,
    },
    {
        "status": "RESOLVED",
        "path": (
            "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_"
            "2026-04-25_20_44_08.tsv.gz"
        ),
        "what": "Round-2-era DeepWalk embedding, 5.69 GB.",
        "when": "Symlinked rather than copied until 2026-07-27; now held here.",
        "evidence": "The symlink pointed into a sibling repository, CommunityMech.",
        "impact": (
            "While symlinked the release was not self-contained — the link resolved on one "
            "machine only, and a manuscript-included component depended on it."
        ),
        "mitigation": (
            "Copied in full and the symlink replaced. The copy was verified byte-identical "
            "(sha256 0de03c4d…) against the manifest **before** the swap, and the "
            "CommunityMech original was left untouched — a naive `cp` onto the link would "
            "have written through it and overwritten the source. Pinned in "
            "kg_artifacts_manifest.json."
        ),
        "gap": "gap:r2_kg_embedding_version_unpinned",
    },
]

# --------------------------------------------------------------------------- #
# Audience split. A gap is BENCH if closing it needs something only the people
# who ran the experiments can supply — an instrument header, a run log, a
# permission, a decision about round 3. Everything else is ours to fix, and
# putting it in front of the experimentalists wastes their attention.
#
# Curated here, in ONE place, so the two rendered documents cannot disagree.
# Anything not listed is treated as TECHNICAL, which is the safe default: a
# misfiled technical gap is noise in our own backlog, whereas a misfiled bench
# gap would silently drop a question nobody else can answer.
# --------------------------------------------------------------------------- #
# A gap belongs here ONLY if no amount of our own work can close it. Three entries were
# removed on 2026-07-28 after an independent review pointed out they were misfiled — a
# misfiled bench gap is worse than a misfiled technical one, because it parks work we
# could do behind someone else's inbox and then reads as blocked rather than undone.
#
#   metric_heterogeneity_across_layers — its remediation is "state the metric and elapsed
#     time for every reported growth number, add a sensitivity panel". That is documentation
#     plus a plot over metrics the rollup already carries. No bench answer is involved.
#   r2_external_rollup_pipeline — SPLIT. Obtaining the collaborator's code is theirs;
#     reimplementing the calibration is ours, and the inputs are present (48 row-B standard
#     wells across 4 plates, 4 Nd doses, abs660 retained at every timepoint). See
#     gap:r2_arsenazo_calibration_not_reimplemented.
#   r2_primary_data_no_recovery_path — removed 2026-07-28. Its own remediation is
#     "add the round-2 primary data to the download manifest with checksums, or record
#     where an authoritative copy is held". The data is present locally and frozen, so
#     archiving it and pinning a checksum is ours to do; asking the collaborator where
#     THEIR copy lives is a nice-to-have, not the close condition.
#   r2_status_doc_stale — NO LONGER BENCH (2026-08-06). Its only bench-facing half was the
#     13-vs-14 anchor base count; B2 established that no anchor base was ever plated, so the
#     count is our own arithmetic in a paper proposal, not a bench question. Now fully
#     technical — removed from this set.
BENCH_GAPS: set[str] = {
    "gap:missing_instrument_detail",       # needs an export header from the instrument
    # gap:r2_external_rollup_pipeline was here until 2026-07-31. Removed on closure rather
    # than left inert: it is filtered against OPEN gaps only, so it changed no behaviour, but
    # the comment claimed we need their code and we have since decided we do not.
    # gap:r2_status_doc_stale removed 2026-08-06 (B2 withdrawn; now fully technical).
    # gap:missing_operator_attribution removed 2026-11-29 (CLOSED: owner's sign-off, #1832).
    # gap:r2_expert_priors_uncheckable removed 2026-08-06 (CLOSED: citation found ourselves).
    "gap:r1_wet_lab_conditions",           # shaking speed + inoculum OD: only the bench knows
    # gap:r2_abiotic_controls_precipitate removed 2026-08-06 (CLOSED: C8 answered ~90%).
    # Its sibling gap:r2_nd_loss_not_apportioned was never here: the bench already answered
    # "we dont have a number", so re-asking would repeat the failure #196 was filed for.
    # Added 2026-07-30 alongside the four gap records below. These questions were already
    # in docs/Qs_FOR_EXPERIMENTALISTS.md and the published "Open requests" gdoc; what they
    # lacked was any record here, so they never appeared in either generated document.

    # ANSWERED 2026-08-03 (C5): "yes" - same plate, same wells. Closed 2026-08-04 after two
    # independent reviews flagged it as wrongly open. The wavelength half it used to carry
    # belongs to gap:missing_instrument_detail, which remains bench-owned below.
    "gap:methanol_ceiling_scope_unknown",   # which context the 500 mM email figure referred to
    # ANSWERED 2026-08-03 (D2): "it can be used as both a Nd readout and for growth".
    # Closed 2026-08-04; the residue is ours (intent is not validity), not the bench's.
    # Added 2026-08-03. Ours by origin - we misread a round-2 answer as a round-3 one - but
    # only the bench can settle the round-3 intent, so it belongs on the bench list.
    "gap:r2_v16_cocl2_intent_unknown",      # vary CoCl2 in round 3, at the cost of Nd3+?
}

STATUS_ORDER = {"LOST": 0, "EXTERNAL": 1, "REGENERATED": 2, "RECOVERED": 3,
                "RESOLVED": 4, "ARCHIVED": 5}


KNOWN_STATUSES = {"OPEN", "CLOSED"}


def _rewrite_relocated_document_paths(gap: dict) -> dict:
    """Return *gap* with obsolete document locators rewritten for presentation."""
    rewritten = dict(gap)
    for field in ("description", "consequence", "remediation"):
        value = str(rewritten.get(field, ""))
        for old_path, new_path in RELOCATED_DOCUMENT_PATHS.items():
            value = value.replace(old_path, new_path)
        rewritten[field] = value
    return rewritten


def load_open_gaps(manifest_dir: Path) -> tuple[dict[str, dict], list[str], list[str]]:
    """Collect open gaps keyed by id, plus which rounds each appears in, plus warnings.

    Three things this must not do, each of which it previously did (found by an
    independent Codex audit 2026-07-27):

    1. **Silently keep only one round's record for a shared gap id.** The old
       ``setdefault`` let round 1 win, which hid round 2's consequence for
       ``gap:missing_instrument_detail`` entirely. Per-round consequences are now
       kept and rendered separately when they differ.
    2. **Render from one manifest as though both were read.** A missing manifest is
       now a warning surfaced in the document, not an invisible omission.
    3. **Discard unrecognised statuses.** Anything that is neither OPEN nor CLOSED
       was dropped without trace; it is now warned about, since a typo in a status
       would silently remove a gap from the record.
    """
    gaps: dict[str, dict] = {}
    rounds: dict[str, list[str]] = {}
    per_round_consequence: dict[str, dict[str, str]] = {}
    built: list[str] = []
    warnings: list[str] = []

    for name in ("round0", "round1", "round2"):
        path = manifest_dir / f"{name}_manifest.yaml"
        if not path.exists():
            warnings.append(
                f"`{path}` is missing, so **no {name} gaps are represented below**. "
                "This document is incomplete, not clean."
            )
            continue
        built.append(name)
        entries = yaml.safe_load(path.read_text()).get("gaps", [])
        if not entries:
            warnings.append(
                f"`{path}` was read but declares **zero gaps**, which is more likely a "
                "build problem than a perfect record. Treat with suspicion."
            )
        label = "R1" if name == "round1" else "R2"
        for raw_gap in entries:
            gap = _rewrite_relocated_document_paths(raw_gap)
            status = gap.get("status")
            if status not in KNOWN_STATUSES:
                warnings.append(
                    f"`{gap.get('gap_id', '<no id>')}` in {name} has unrecognised status "
                    f"`{status}` and is NOT shown below."
                )
                continue
            if status != "OPEN":
                continue
            gid = gap["gap_id"]
            # Shared gaps appear in both manifests. setdefault alone let the FIRST
            # round win outright, silently discarding the other round's
            # affected_entities/affected_activities — which is how the shared LLM gap
            # came to omit act:r2_interpretation. Keep the union of the reference
            # lists, and warn if the prose actually differs rather than picking one.
            if gid in gaps:
                prior = gaps[gid]
                for slot in ("affected_entities", "affected_activities"):
                    merged = list(dict.fromkeys((prior.get(slot) or []) + (gap.get(slot) or [])))
                    if merged:
                        prior[slot] = merged
                for slot in ("description", "remediation", "severity"):
                    if str(prior.get(slot, "")) != str(gap.get(slot, "")):
                        warnings.append(
                            f"{gid}: `{slot}` differs between rounds; rendering the first "
                            "one seen. Since #219 a shared gap is ONE file in "
                            "provenance/gaps/, so a divergence means the built manifests "
                            "are stale or mixed — rerun `just build-provenance-manifest`."
                        )
            else:
                gaps[gid] = gap
            rounds.setdefault(gid, []).append(label)
            per_round_consequence.setdefault(gid, {})[label] = str(gap.get("consequence", ""))

    for gid, rs in rounds.items():
        gaps[gid]["_rounds"] = "+".join(rs)
        variants = per_round_consequence.get(gid, {})
        if len({" ".join(v.split()) for v in variants.values()}) > 1:
            gaps[gid]["_per_round"] = variants
    return gaps, built, warnings


def render(gaps: dict[str, dict], built: list[str], warnings: list[str]) -> str:
    """Compose the document."""
    sev_rank = {"BLOCKING": 0, "MAJOR": 1, "MINOR": 2}
    ordered = sorted(
        gaps.values(), key=lambda g: (sev_rank.get(g.get("severity", "MINOR"), 3), g["gap_id"])
    )
    blocking = [g for g in ordered if g.get("severity") == "BLOCKING"]

    lines = [
        "# Bench gaps — what only the experimentalists can close",
        "",
        "**Generated by `scripts/build_current_gaps.py` (`just gaps`). Do not edit by hand.**",
        "",
        "Paired with `docs/TECHNICAL_GAPS.md`, which holds the gaps that are ours to fix.",
        "Renamed from CURRENT_GAPS.md on 2026-07-31: the split is bench-vs-technical, and",
        "\"current\" described neither half.",
        "",
        "**Three things live here**, and the first two are the reason a bench reader opens it:",
        "",
        "1. every open gap as an INDEX, both kinds, so this file is never a subset that looks",
        "   complete;",
        "2. the BENCH gaps in full — reasoning, evidence and consequence;",
        "3. the artifact loss ledger, curated in the generator because it records something a",
        "   manifest cannot: that an artifact *used to exist* and no longer does.",
        "",
        "Open gaps are read from the built DBTL manifests, so they cannot drift from them.",
        "",
    ]

    if warnings:
        lines += ["> ⚠️ **Generator warnings — read before trusting the list below.**", ""]
        lines += [f"> - {w}" for w in warnings]
        lines.append("")

    if not built:
        lines += [
            "> **The provenance manifests are not built**, so the gap section is empty —",
            "> that is not the same as having no gaps. Run `just build-provenance-manifest`",
            "> then `just gaps`.",
            "",
        ]
    else:
        lines += [
            f"Manifests read: {', '.join(built)}. "
            f"**{len(ordered)} open gaps** "
            f"({len(blocking)} blocking).",
            "",
            "## Open provenance gaps — index",
            "",
            "Every open gap, both kinds. **Bench** gaps are written out in full below;"
            " **technical** gaps carry their full text in `docs/TECHNICAL_GAPS.md`, so each gap"
            " has exactly one authoritative copy and the two files cannot drift apart.",
            "",
            "| severity | gap | rounds | kind | full text |",
            "|---|---|---|---|---|",
        ]

        for g in ordered:
            gid = g["gap_id"]
            is_bench = gid in BENCH_GAPS
            where = (f"[below](#{markdown_heading_anchor(gid)})" if is_bench
                     else "`docs/TECHNICAL_GAPS.md`")
            lines.append(
                f"| **{g.get('severity','?')}** | `{gid}` | {g.get('_rounds','')} | "
                f"{'bench' if is_bench else 'technical'} | {where} |"
            )
        lines.append("")
        if not blocking:
            lines += ["No blocking gaps. Every remaining item degrades the record rather than", "invalidating a result.", ""]

        # FULL text for the bench gaps. This file used to render a single `consequence`
        # column truncated to 180 characters — the same defect an independent review had
        # already flagged in docs/TECHNICAL_GAPS.md, where the fix landed and this file was
        # missed. Truncating mid-sentence is worst precisely here: these are the records
        # someone reads to decide what to ask the bench, and the ask lives in the
        # remediation, which the table never showed at all.
        bench_ordered = [g for g in ordered if g["gap_id"] in BENCH_GAPS]
        lines += [
            "## Gaps awaiting the bench — full record",
            "",
            f"{len(bench_ordered)} of {len(ordered)} open gaps need something only the people"
            " who ran the experiment can supply. The questions themselves are relayed in"
            " `docs/Qs_FOR_EXPERIMENTALISTS.md`; the reasoning, evidence and consequence live"
            " here.",
            "",
        ]
        if not bench_ordered:
            lines += ["None currently open.", ""]
        for g in bench_ordered:
            gid = g["gap_id"]
            lines += [f"### {gid.replace('gap:', '')}", "",
                      f"**{g.get('severity','?')}** · rounds {g.get('_rounds','')}", ""]
            per = g.get("_per_round")
            if per:
                for rnd, text in sorted(per.items()):
                    lines += [f"**Why it matters ({rnd}).** {' '.join(str(text).split())}", ""]
            for label, key in (("What it is", "description"),
                               ("Why it matters", "consequence"),
                               ("What closing it takes", "remediation")):
                if key == "consequence" and per:
                    continue
                text = " ".join(str(g.get(key, "")).split())
                if text:
                    lines += [f"**{label}.** {text}", ""]

    lines += [
        "## Artifact loss ledger",
        "",
        "Files and directories that were clobbered, overwritten, moved aside or are not",
        "held here. `LOST` means unrecoverable — nothing on disk or in git reproduces it.",
        "",
    ]
    counts: dict[str, int] = {}
    for e in LOSSES:
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    lines += [
        "  ·  ".join(f"**{k}**: {v}" for k, v in sorted(counts.items(), key=lambda kv: STATUS_ORDER[kv[0]])),
        "",
    ]
    for e in sorted(LOSSES, key=lambda x: STATUS_ORDER[x["status"]]):
        lines += [
            f"### [{e['status']}] `{e['path']}`",
            "",
            f"- **What:** {e['what']}",
            f"- **When:** {e['when']}",
            f"- **How we know:** {e['evidence']}",
            f"- **Impact:** {e['impact']}",
            f"- **Mitigation:** {e['mitigation']}",
        ]
        if e["gap"]:
            lines.append(f"- **Tracked as:** `{e['gap']}`")
        lines.append("")

    lines += [
        "## Related records",
        "",
        "- `docs/Qs_FOR_EXPERIMENTALISTS.md` — open questions only the bench can answer.",
        "- `docs/EXPERIMENTALIST_QS_RESOLVED.md` — what we asked and then answered ourselves.",
        "- `kg_artifacts_manifest.json` — KG snapshots and embeddings (`just verify-kg-artifacts`).",
        "- `input_data_manifest.json` — curated inputs (`just verify-input-data`).",
        "- `docs/PROVENANCE_MANIFEST.md` — how the determinism model works.",
        "",
    ]
    return "\n".join(lines)


def render_technical(
    tech: dict[str, dict], bench: dict[str, dict], built: list[str], warnings: list[str]
) -> str:
    """Render the gaps that are ours to fix — no bench input required."""
    sev_rank = {"BLOCKING": 0, "MAJOR": 1, "MINOR": 2}
    ordered = sorted(
        tech.values(), key=lambda g: (sev_rank.get(g.get("severity", "MINOR"), 3), g["gap_id"])
    )
    lines = [
        "# Technical gaps — ours to fix, no bench input required",
        "",
        "**Generated by `scripts/build_current_gaps.py` (`just gaps`). Do not edit by hand.**",
        "",
        "The other half of the bench-facing register, `docs/BENCH_GAPS.md`, split off so that",
        "the experimentalists' document contains only",
        "questions they can actually answer. A gap is here because closing it needs code,",
        "packaging or bookkeeping from us — not an instrument header, a run log, or a",
        "decision about the next round.",
        "",
        f"**{len(ordered)} technical** · {len(bench)} awaiting the bench "
        f"(see `docs/Qs_FOR_EXPERIMENTALISTS.md`) · {len(ordered) + len(bench)} open in total.",
        "",
    ]
    if warnings:
        lines += ["> ⚠️ **Generator warnings.**", ""] + [f"> - {w}" for w in warnings] + [""]
    if not built:
        lines += ["> **Manifests not built** — this list is empty for that reason, not", "> because there is nothing to fix.", ""]
        return "\n".join(lines)

    # An index, then the FULL text. This file used to be a table that truncated
    # remediations at 200 characters, which an independent review pointed out made it
    # useless as the actionable backlog it claims to be: every multi-step remediation
    # was cut off mid-sentence, so the only complete copy lived in the manifests.
    # Truncating the answer to "what do I do about this" is the one thing this file
    # must not do.
    lines += ["| severity | gap | jump to |", "|---|---|---|"]
    for g in ordered:
        gid = g["gap_id"]
        anchor = markdown_heading_anchor(gid)
        lines.append(f"| **{g.get('severity','?')}** | `{gid}` | [details](#{anchor}) |")
    lines += ["", "## What closing each one takes", ""]
    for g in ordered:
        gid = g["gap_id"]
        lines += [f"### {gid.replace('gap:', '')}", "",
                  f"**{g.get('severity','?')}**", ""]
        for label, key in (("What it is", "description"),
                           ("Why it matters", "consequence"),
                           ("What closing it takes", "remediation")):
            text = " ".join(str(g.get(key, "")).split())
            if text:
                lines += [f"**{label}.** {text}", ""]
    lines += [
        "",
        "## Awaiting the bench (not actionable here)",
        "",
        "Listed so this file is a complete partition of the open set, not a subset that",
        "looks complete.",
        "",
    ]
    for gid in sorted(bench):
        lines.append(f"- `{gid}`")
    lines += ["", "Full record including the artifact loss ledger: `docs/BENCH_GAPS.md`.", ""]
    return "\n".join(lines)


def _render_both(
    manifest_dir: Path, output: Path
) -> tuple[list[tuple[Path, str]], list[str], list[str], dict[str, dict]]:
    """Render both documents in memory. Writing is the caller's decision.

    Split out so `--check` and the normal run render through the SAME code path. If the
    checker rendered differently from the writer it could disagree with the thing it is
    meant to verify, which is worse than no checker.
    """
    gaps, built, warnings = load_open_gaps(manifest_dir)
    # Technical view: everything the bench cannot help with. Rendered from the same
    # load so it can never disagree with the full record.
    tech = {k: v for k, v in gaps.items() if k not in BENCH_GAPS}
    bench = {k: v for k, v in gaps.items() if k in BENCH_GAPS}
    return (
        [
            (output, render(gaps, built, warnings)),
            (output.parent / "TECHNICAL_GAPS.md", render_technical(tech, bench, built, warnings)),
        ],
        built,
        warnings,
        gaps,
    )


def check(manifest_dir: Path, output: Path) -> int:
    """Compare the tracked documents against a fresh render, WITHOUT writing (#214).

    Read-only by design. A checker that repairs what it inspects cannot fail twice, and
    would turn "you forgot to regenerate" into "the file changed under you". It also has
    to compare BOTH documents: covering half the subject reads exactly like covering all
    of it.
    """
    rendered, built, _warnings, _gaps = _render_both(manifest_dir, output)

    # Say what is actually wrong. Without manifests the render is an empty register, so
    # every comparison "fails" and the output blames the DOCUMENTS -- "expected: 0 open in
    # total" -- for a missing prerequisite. That is a confidently wrong diagnosis, which is
    # worse than no diagnosis: it sends the reader to regenerate files that are fine.
    if not built:
        print(f"  ⚠️  CANNOT CHECK — no manifests under {manifest_dir}. This is NOT drift.")
        print("     The documents cannot be verified without the register they render.")
        print("     Run `just build-provenance-manifest`, then re-run this check.")
        return 1

    drifted = []
    for path, expected in rendered:
        actual = path.read_text() if path.exists() else None
        if actual != expected:
            drifted.append((path, actual, expected))

    if not drifted:
        print(f"  {len(rendered)} generated document(s) match the builder.")
        return 0

    print(f"  ✗ {len(drifted)} generated document(s) DO NOT match the builder:\n")
    for path, actual, expected in drifted:
        if actual is None:
            print(f"    {path} — MISSING; run `just gaps`")
            continue
        a, e = actual.splitlines(), expected.splitlines()
        first = next(
            (i for i, (x, y) in enumerate(zip(a, e)) if x != y),
            min(len(a), len(e)),
        )
        print(f"    {path} — first difference at line {first + 1}")
        print(f"        on disk : {(a[first] if first < len(a) else '<end of file>')[:96]}")
        print(f"        expected: {(e[first] if first < len(e) else '<end of file>')[:96]}")
    print(
        "\n  These files are GENERATED and say so. Either the builder changed without a\n"
        "  regenerate, or someone edited them by hand. Fix the source and run `just gaps`;\n"
        "  do not edit the documents."
    )
    return 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--manifest-dir", type=Path, default=MANIFEST_DIR)
    p.add_argument("--output", type=Path, default=OUT_DEFAULT)
    p.add_argument(
        "--check",
        action="store_true",
        help="compare the tracked documents against a fresh render and exit 1 on drift; writes nothing",
    )
    args = p.parse_args()

    if args.check:
        return check(args.manifest_dir, args.output)

    rendered, built, warnings, gaps = _render_both(args.manifest_dir, args.output)
    for path, text in rendered:
        path.write_text(text)
    lost = sum(1 for e in LOSSES if e["status"] == "LOST")
    print(f"  {len(gaps)} open gaps from {len(built)} manifest(s); {len(LOSSES)} ledger entries ({lost} LOST)")
    for w in warnings:
        print(f"  WARNING: {' '.join(w.split())[:110]}")
    print(f"  -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
