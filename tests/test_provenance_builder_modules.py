"""Module boundaries and semantic golden contracts for builder decomposition (#608)."""

from __future__ import annotations

import copy
import hashlib
import importlib
import importlib.util
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from microgrowagents.analysis.retired_phrasings import RETIRED
from microgrowagents.provenance import builder
from microgrowagents.provenance.builder import round0, round1, round2
from tests.development_history import requires_development_history

# The public clean tree leaves builder/round3.py out (#1670). Look for the file rather than
# catching ImportError, so a real import failure inside round3 still fails this module.
ROUND3_MODULE = "microgrowagents.provenance.builder.round3"
round3: Any = (
    importlib.import_module(ROUND3_MODULE) if importlib.util.find_spec(ROUND3_MODULE) is not None else None
)

requires_round3 = pytest.mark.skipif(
    round3 is None, reason="the Round-3 builder is left out of the public clean tree (#1670)"
)

REPO_ROOT = Path(__file__).resolve().parents[1]

# Captured from #601 immediately before the mechanical split. These fingerprints retain
# record order, IDs, paths, relationships, claim status/evidence, replay commands, and
# all declarative prose. Only live build-state facts are removed by _semantic_content.
#
# round1/round2 re-pinned when merging main's #612 (already-reviewed, already-merged):
# `provenance/gaps/*.yaml` gap records corrected `docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md`
# to its real location, `repo-research-writer/manuscript/MicroGrowAgents_v8/...` -- that
# text is embedded verbatim in round1/round2 claim notes, so the semantic content
# legitimately changed. round0/campaign_index don't reference these gap records and are
# unchanged.
#
# round2 re-pinned again closing gap:od600_is_a_placeholder_name (2026-08-27): the gap
# record is embedded verbatim in round2_manifest.yaml (data/provenance/round2_manifest.yaml:4211,
# and quoted again at :4422), so setting its status to CLOSED and appending the closure's
# tree-wide verification evidence to its remediation text legitimately changes round2's
# semantic content. round0/round1/campaign_index don't embed this gap and are unchanged.
#
# round1/round2 re-pinned again adding gap:kg_edges_production_load_loss (2026-09-02, #435):
# a new gap record, embedded verbatim in both round1_manifest.yaml and round2_manifest.yaml
# (it is round-membership-shared, per provenance/rounds/round{1,2}_gaps.yaml), so both
# manifests' semantic content legitimately changes. round0/campaign_index don't reference
# this gap and are unchanged.
#
# Pinned from CI's own computed value, not a local run's: a local rebuild reproduced
# round1's new digest exactly but NOT round2's, even with an identical git checkout and
# an identical PyYAML version (6.0.3, matching uv.lock) -- ruled out data/provenance/replay_results.json
# (gitignored, local-only) and per-process nondeterminism as causes, and ruled out
# fetch-depth/PYTHONHASHSEED explanations on a second pass -- CI's Python (3.13.15) vs
# this machine's (3.13.8) is a real, confirmed environment difference and the current
# leading suspect, but not yet proven causal. The mechanism is undiagnosed; tracked as
# #676 rather than guessed at here. CI is the reproducible reference (this same golden's
# prior re-pins have matched CI across multiple merges), so its value is authoritative
# regardless of the open question.
#
# Re-pinned AGAIN 2026-09-02: a Codex adversarial review of PR #675 caught an entity/number
# mixup in gap:kg_edges_production_load_loss's text (it cited ent:kg_microbe_0131 for a
# figure that only holds against ent:kg_microbe_0124), embedded verbatim in
# round1/round2_manifest.yaml -- correcting it changes their semantic content again.
# round1's digest matched between a local rebuild and CI again; round2's did not, again --
# confirming this was a stable, reproducible property of round2 specifically, not one-off
# noise, and pinned from CI's own computed value pending the diagnosis below.
#
# #676 ROOT-CAUSED AND FIXED 2026-09-03: diffed CI's actual round2 content (via a throwaway
# diagnostic PR, closed unmerged) against a local build and found exactly one differing
# field. round2's act:r2_det_md_ablation carries a "git_commit" activity parameter whose
# `source` label is "RESULTS.json" on a dev machine that has ever run the Det-MD ablation
# locally (outputs/ablation_det_md/RESULTS.json present, read live per runtime.py's
# _det_md_git_commit) or "pinned fallback (RESULTS.json absent)" on a fresh clone/CI --
# by design (the comment at runtime.py:76-81 explains why: prevents #565's staleness
# class). The underlying commit VALUE was never in question -- confirmed this machine's
# local RESULTS.json's git_commit matches _DET_MD_FALLBACK_COMMIT exactly -- only the
# descriptive label text differed, and _semantic_content didn't know to normalize it the
# way it already normalizes verification_status/known_obstacles. Fixed by normalizing that
# one field (see _semantic_content below); round2's digest is now proven environment-
# invariant by test_round2_digest_is_stable_regardless_of_the_local_det_md_artifact, which
# reproduces both prior digests via a controlled monkeypatch. round0/round1/campaign_index
# are unaffected (they don't reference this activity) and keep their prior values.
#
# round2 re-pinned AGAIN merging main into #591 (2026-09-03): the Nd claim's headline
# evidence now uses the plate-local estimator designated as primary while preserving the
# global pooled result as sensitivity evidence. Combines with both #435 and #676 above,
# so the value is recomputed fresh rather than taken from either branch's pre-merge pin.
# No other round contains that claim.
#
# round2 re-pinned once more on review of #591 (2026-09-07), for two text-only changes
# that carry no new number: the claim summary now quotes MPOB_008 at 0.74 like the two
# conditions beside it rather than mixing 2 and 4 decimal places in one list, and the
# SUPERSEDED claim:r2_mpob008_biology's retained reasoning now NAMES its q = 0.82 as the
# Welch value and points at the primary 0.74. That third, unlabelled estimator sitting in
# the same file was the remaining half of exactly the confusion #591 exists to remove; the
# historical number is unchanged, only labelled, so the reasoning history stays auditable.
#
# round2 re-pinned again fixing #737 (2026-09-09): registered three new robustness-check
# activities (act:r2_plate_blocked_response_surface, act:r2_mc_pareto_se_corrected,
# act:r2_mc_pareto_paired_bootstrap) and their generated entities, alongside -- not
# replacing -- act:r2_nd_within_plate and act:r2_mc_pareto_samewell. New entities/activities
# legitimately change round2's semantic content; no other round references them, so
# round0/round1/campaign_index are unaffected. Pinned from CI's own computed value (this PR's
# own failing run reported it directly), matching the standing practice above of trusting
# CI over a local recompute for round2 specifically. (A local rebuild then reproduced that
# CI value exactly -- the first time round2 has matched since #676's fix -- so the
# environment difference is resolved and a local pin is now trustworthy.)
#
# round2 re-pinned fixing #718 (2026-09-10): act:r2_det_md_ablation_chemical_identity and
# its three entities registered alongside act:r2_det_md_ablation; claim:r2_det_md_recovers_four
# now carries the chemical-identity Jaccard (0.20) and the labelled bucket Jaccard (0.333)
# instead of an unlabelled 0.3333; ent:r2_det_md_results and the archived activity's replay
# obstacles gained #718 notes. No other round references these records.
#
# round2 re-pinned fixing #717/#743 (2026-09-10): act:r2_held_out_benchmark_590 and its two
# entities registered alongside the archived 740 nm run; the archived activity reclassified
# SEEDED_STOCHASTIC/BYTEWISE -> TOLERANCE_REPRODUCIBLE/NUMERIC_TOLERANCE with an explicit
# tolerance and its command pinned to --target/--naive (it had FAILED every replay, partly on
# scikit-learn drift and partly because the GaussianProcess arm was never seeded, #743);
# claim:r2_factors_carry_learnable_signal now carries both channels and the held-out naive
# floor. Includes #745 from that PR's review: both corrected records (this one and #718's
# act:r2_det_md_ablation_chemical_identity) had named the archived artifact they correct in
# used/derived_from, which neither script reads -- dropped, matching how
# act:r2_mc_pareto_samewell already declines to cite the retracted run it supersedes.
# No other round references these records.
#
# round2 re-pinned fixing #725 (2026-09-10): act:r2_design_coverage_delivered and
# ent:r2_design_coverage_delivered registered for the design-coverage figure rendered
# from the as-dispensed round-2 coordinates, alongside the placed planned asset (which
# still regenerates byte-identically). No other round references these records.
# round1 re-pinned fixing #751 (2026-09-10): gap:figure3_generated_from_wrong_design is
# embedded verbatim in round1_manifest.yaml (its affected_activities names
# act:r1_design_generation, and no round-2 activity), and its description carried a sha256
# and a pixel size that the legitimate 2026-09-08 figure regeneration had invalidated --
# the same event behind #748. Correcting the sha and dropping the redundant dimensions
# changes round1's semantic content. round2/round0/campaign_index do not embed this gap.
# round1 AND round2 re-pinned resolving the three continuously-failing replays (#754,
# 2026-09-10). round1: act:r1_v14_recommendation reclassified DETERMINISTIC -> boundary
# (INPUT_SUPERSEDED, its ReplaySpec removed, a nondeterminism record added) and the
# freeze_rationale of ent:r1_nd_sobol / ent:r1_nd_bo_suggestions corrected to describe the
# files as regenerated by #638 on 2026-08-27. round2: ent:r2_sobol_named_canary_indices
# added as the compared artifact of act:r2_sobol_named_response, whose replay command now
# targets the recorded cell; ent:r2_kinetic_fits gained a description and its activity an
# obstacle recording the #691 re-record. round0/campaign_index untouched.
# round1 re-pinned recording the refused regeneration of the round-1 Nd optimization
# outputs (#762, 2026-09-10): the #643-clean producer computed exact zeros and the #176
# guard refused to write them, so ent:r1_nd_sobol / ent:r1_nd_bo_suggestions' rationales
# and act:r1_nd_optimization's verification strategy now say so -- sharpened on review
# (#770) to the measured mechanism: a memorising GP, not a data property. Prose only; no artifact
# changed (the directory was restored byte-for-byte). round0/round2/campaign_index untouched.
# round2 re-pinned registering the corrected pairwise response-surface grid (#720,
# 2026-09-10): act:r2_response_surface_grid_nested_cv with its skill table and two FIGURE
# entities (nested held-out skill beside the tuning score; raw and plate-referenced), plus
# the 590 nm kinetic fits it consumes (ent:r2_kinetic_fits_590 / act:r2_kinetic_fits_590),
# which had been unregistered since #595. The first-version grid directory is untouched
# and stays unregistered. round0/round1/campaign_index untouched.
# round1 AND round2 re-pinned recording the prospective model-call instrument (#727 hook half,
# 2026-09-11): gap:missing_llm_invocation_detail (embedded in both round manifests) gained a
# dated remediation note that a PreToolUse/PostToolUse hook now writes a hashed tool-call log
# per harness session and trace_session.py deposits the transcript with a payload-free
# model-call log. Prose only; the historical Feb-May 2026 position is unchanged; no artifact
# changed. round0/campaign_index untouched.
# round2 re-pinned recording the #742 re-record (2026-09-11): the side-by-side chemical-
# identity Det-MD run gained M2_functional_bucket_contingency and
# n_covered_of_6_functional_bucket (every pre-existing key and value identical first), and
# ent:r2_det_md_chemical_identity_metrics' description says so. The archived manuscript
# directory is untouched. round0/round1/campaign_index untouched.
# round1 re-pinned registering act:r1_nd_surrogate_refit / ent:r1_nd_surrogate_comparison
# beside the frozen act:r1_nd_optimization (#770, 2026-09-11), whose verification strategy
# now records the decision: three kernel families, no held-out skill, the arm is not worth
# a surrogate. The frozen outputs are untouched. Re-pinned the same day (#803) when the
# leave-one-out folds were matched to the reported fit's optimizer restarts, moving the ARD
# arm's recorded LOO R2 from -0.365 to -0.197 (still worse than the mean; decision unchanged).
# round0/round2/campaign_index untouched.
# #772: round2's skill-table description now distinguishes the reported control-included
# fits from the control-excluded diagnostics. Restoring only that description reproduces
# the previous golden exactly; all other manifests retain their hashes.
# #727: schema version 1.9.0 adds prospective LLMActivitySpec registration.
# Rebuilding with only the version restored to 1.8.0 reproduces all four prior
# fingerprints exactly; no historical activity content was changed by this bump.
# #847: native round-1 originals, prompts, model/date and template attribution are
# now distinct. The plate-label invalidation is reconciled with its refutation.
# Shared agent/gap wording removes disproven absence claims; May stays attested.
# The semantic diff was checked by record/field; #849 normalizes empty live replay
# obstacles, preserving every historical constraint and the campaign-index digest.
# #890/#893: only the interpretation-input gap's consequence and remediation now
# distinguish the earlier target from the active Codex target. Restoring those two
# fields reproduces the prior round1 digest; all other manifest digests are unchanged.
# #731/#909: the completed registration adds five LLMActivitySpec records, updates
# only the shared invocation gap's remediation, and corrects two historical notes.
# Removing those exact additions and restoring those three text fields reproduces
# every prior fingerprint; all classifications and the campaign index are unchanged.
# #1195/#1196: distinguish the seven-row August Nd artifact from the six-factor
# refit. Only act:r1_nd_optimization's verification strategy and the refit's
# description change; restoring those fields reproduces the previous digest.
# This descriptive golden is separate from scientific artifact pins, all unchanged.
# #1238 (E1, E4, E5; owner decision 2026-10-07, corrections 2026-10-08, under the
# manuscript-consistency freeze).
# E1: campaign_index re-pinned. cross_round_notes[0] now scopes "no designed condition
# matches" to same-ID comparisons, and cross_round_notes[-1], which said round 2 reused
# the round-1 matrix, now states which matrix each round executed, that row k of each
# matrix is MPOB_k, which archive holds design_matrix_v9.csv (named without a location,
# since no manifest registers that archive yet), and that the round-2 manifest still
# cites the round-1 design files (E2, deferred).
# E4 and E5: round1 re-pinned. act:r1_design_generation's seeds record 42 for the Sobol
# pool, the exchange optimiser and the control placement (four positions on each of
# three plates, 12 wells, which the bench did not use: its controls are at A1-D1), and
# 142 only for the experimental well positions of the generated layout the bench did not
# use (it was labelled the candidate-point draw); its description says the bench did not
# use the pipetting protocol the run writes; act:r1_wet_lab uses ent:r1_design_matrix
# instead of ent:r1_pipetting_protocol.
# The reviewed semantic diff changes only those fields; restoring them reproduces
# 9413c0db and b517e23a. The round0 and round2 digests, frozen_baseline.json and every
# scientific pin are unchanged.
# #1263 and #1264, by the owner's extension of 2026-10-08 in the same re-pin:
# campaign_index's cross_round_notes[3] now says the 2026-02-23 label-swap correction is
# REFUTED (it said pre-2026-02-23 round-1 results must not be cited); round1's
# round.summary no longer says the swap was detected and corrected (#1301); and
# act:r1_wet_lab.used drops ent:r1_stock_solutions. The reviewed semantic diff changes
# only those three fields; restoring them reproduces 8d5b9c68 and 93f48387.
# 2026-12-13 (#2132): cross_round_notes[0] quotes round 1's growth wavelength through
# describe_wavelength(), with its evidence, instead of a definite "600 nm". Only that note
# changes; the base build at 9adc8e62 reproduces fc9178dd… (scripts/adhoc/check_repin_wavelength_wording_20261213.py).
SEMANTIC_GOLDEN = {
    # 2026-12-15 (#2234): the operator's reply of 2026-12-14 states round 1's growth
    # wavelength (600 nm, on the Synergy H4) and the reader of round 2's undyed OD600 read.
    # The first cross-round note quotes round 1's growth wavelength through
    # describe_wavelength(), which gives the attested phrase now that mod:r1_od600 is
    # ATTESTED_BY_PARTICIPANT; the other notes serialize identically
    # (scripts/adhoc/check_repin_operator_reply_20261215.py, base commit 6be2bc59).
    # Re-pinned 2026-12-20 (#2161): the attested phrase of describe_wavelength() names the
    # evidence class and no witness. The first cross-round note is its base text with the
    # phrase replaced, and nothing else changes
    # (scripts/adhoc/check_repin_attested_phrase_20261220.py, base commit 469b93e6).
    "campaign_index.yaml": "9884e47adfaab57224106c6708ab12da49cb0da709af65ec32248ab10445d3c0",
    # #1832 (owner's sign-off of 2026-11-29): the role placeholder agent:wet_lab_operator, a
    # common agent, is merged into agent:expert_naseem, which only the rounds whose activities
    # cite it carry. Round 0 loses the placeholder; Rounds 1 and 2 also change the activities
    # that cited it, one description, the analyst's description and the closed
    # gap:missing_operator_attribution.
    # scripts/adhoc/check_operator_repin_1832.py builds the previous commit (whose build
    # reproduces 028825c3…, 2ac9dd03… and 2ce2a2fe…) and the working tree, and shows that no
    # other field differs; the campaign index is unchanged.
    # #1823 (owner decision of 2026-11-27, applied with the next dated candidate):
    # act:r0_mp_plus_design names the dated model agent instead of the generic placeholder,
    # with one added sentence in its description, and round 0 gains that agent's record.
    # Undoing those edits reproduces the previous digest 36c70b83… (scripts/adhoc/
    # check_repin_1823_1837_1847.py, which also covers rounds 1 and 2); the campaign index
    # is unchanged.
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    # 2026-11-19 (owner decision, freeze exception): the 2026-01-24 KG snapshot moved from
    # data/raw/kg_microbe_core/old/ to historical/; only ent:kg_microbe_0124.path changes.
    # Restoring that one path reproduces the previous digest e16c29c2…; the other three
    # digests are unchanged (scripts/adhoc/check_round1_repin_20261119.py).
    # #1832: see the round0 entry.
    # #1823: act:r1_v13_agentic names the dated model agent instead of the placeholder, with
    # one added sentence, and the shared agent record's interface and description cover all
    # three observed sessions. Undoing those edits reproduces ac49a82d… (see the round0 entry).
    # 2026-12-11 (#2030): gap:missing_instrument_detail, which both rounds carry, gains
    # sentences in front of its description recording the operator's answers on the readers;
    # its status and other fields are unchanged. Taking those sentences off reproduces
    # 58860e42… here and 2eca33ce… for round 2
    # (scripts/adhoc/check_repin_missing_instrument_detail_20261211.py). The semantic digests
    # of the campaign index and round 0 equal their pins at the base commit; the campaign
    # index's reference hashes of the round files change, and its digest leaves them out.
    # 2026-12-12 (#2075): the structured records follow the operator's answers of 2026-12-10
    # and 2026-12-11. In round 1, agent:plate_reader_r1's name, model and description name the
    # BioTek Synergy H4, and mod:r1_nd's wavelength_evidence becomes ATTESTED_BY_PARTICIPANT
    # (mod:r1_od600 keeps INFERRED_NOT_OBSERVED, with a dated note). In round 2,
    # agent:arsenazo_plate_reader's name and description name the Synergy H4 for rounds 1 and
    # 2; mod:r2_nd and mod:r2_arsenazo_od600 attribute their evidence to the bench operator
    # by role (deferred from #2083), mod:r2_nd adding the 2026-12-11 confirmation; and
    # ent:r2_expert_prior_nd_pqq's external_location names the message's sender by role.
    # #2095: round 3's deep-well and arsenazo reads move to their own reader record, so the
    # round-2 agent's description points there; in the unpinned round-3 manifest only the two
    # round-3 modalities' instrument fields change.
    # Review fixes: agent:arsenazo_plate_reader gains its model and a sentence scoping the
    # attestation to the arsenazo reads (#2105, #2106); round 2 declares
    # agent:plate_reader_48well, which mod:r2_validation already named (#2115); the two
    # round-1 bases describe the workbook's wavelengths exactly, and mod:r1_od600's note
    # marks the question as a paraphrase (#2114); round 3 declares its reader agent (#2104).
    # scripts/adhoc/check_repin_instrument_records_20261212.py compares a build of the base
    # commit 2a11e016 (whose digests equal its pins), round 3 included, with the working tree,
    # field by field, and fails on any difference outside those records; the campaign index
    # and round 0 keep their semantic digests (the campaign index's reference hashes of the
    # round files change, and the digest leaves those out).
    # #2112: mod:r1_od600's wavelength basis records the owner's 600 nm statement of
    # 2026-08-05, and its revision note the owner's decision of 2026-12-12 to keep the class
    # until the operator answers; the class itself does not change. Review fixes change
    # more text fields: act:r1_measurement's verification strategy (#2131), mod:r1_nd's
    # revision note (#2141), the two round-1 workbooks' freeze rationales (#2142), and the
    # gap texts of gap:missing_instrument_detail (#2126, #2138, #2144; rounds 1 to 3) and
    # gap:od600_is_a_placeholder_name (#2130, #2141, #2143; rounds 2 and 3, where round 3,
    # which has no pin, must carry round 2's copies; #2136).
    # scripts/adhoc/check_repin_r1_od600_basis_20261212.py compares the semantic content of a
    # build of the base commit 6adc33bd (whose digests equal its pins), round 3 included, with
    # the working tree, and fails on any semantic difference outside those fields. Like the
    # digests, it does not cover entity checksums or the reproducibility block, and it shows
    # content equivalence with the base, not which commit the dump came from (#2135).
    # 2026-12-13 (#2132): act:r1_measurement's description quotes both round-1 wavelengths
    # through describe_wavelength(), whose inferred phrase changed in the same PR (#2143).
    # gap:od600_is_a_placeholder_name's remediation gains a dated correction of its count of
    # inferred wavelengths (#2134; rounds 2 and 3, round 3 carrying round 2's copy).
    # scripts/adhoc/check_repin_wavelength_wording_20261213.py compares a build of the base commit 9adc8e62 (whose digests equal its pins),
    # round 3 included, with the working tree, and fails on any semantic difference outside
    # those fields and the campaign note above, with the same limits as the #2112 check.
    # 2026-12-15 (#2234): the operator's reply of 2026-12-14 states round 1's growth
    # wavelength (600 nm, on the Synergy H4) and the reader of round 2's undyed OD600 read.
    # mod:r1_od600's wavelength_evidence moves to ATTESTED_BY_PARTICIPANT (class, basis,
    # attribution and revision note), by the rule settled under #2112; act:r1_measurement's
    # description follows through describe_wavelength(); agent:plate_reader_r1's description
    # names the statement; gap:missing_instrument_detail (description, remediation) and
    # gap:r1_growth_nd_pairing_unknown (consequence) gain dated updates.
    # scripts/adhoc/check_repin_operator_reply_20261215.py compares a build of the base
    # commit 6be2bc59 (whose digests equal its pins), round 3 included, with the working
    # tree, and fails on any semantic difference outside the listed fields, with the same
    # limits as the #2112 check.
    # Same day, from the review of the pull request (#2239): the agent description cites
    # the answer of 2026-12-11 for the arsenazo reader, and gap:missing_instrument_detail
    # gains act:r2_measurement_nd among its affected activities, with its consequence.
    # Re-pinned 2026-12-15 (#2245): gap:replay_binding_blind_to_imported_modules said a
    # registry edit leaves every replay current. Its description now names the five replays
    # that bind the registry since #2199 and the two whose scripts load it unbound; its
    # affected activities are unchanged (#2249).
    # scripts/adhoc/check_repin_review_followups_20261215.py compares a build of the base
    # commit 8527c3d3 with the working tree: that gap's description is the only semantic
    # change, in round 1 only.
    # Re-pinned 2026-12-15 (#2250): the same gap names both replayed activities whose
    # scripts load the registry unbound (act:r2_round_comparison is added), and its
    # description's last sentences say it is now listed for round 2 as well.
    # scripts/adhoc/check_repin_gap_listed_for_round2_20261215.py requires the head to
    # equal the base 6d7077b1 with those two fields changed and nothing else.
    # Re-pinned 2026-12-15 (#2242): gap:missing_instrument_detail and
    # gap:r1_growth_nd_pairing_unknown state how a wavelength is known as fields as well
    # as prose (wavelength_claims). scripts/adhoc/check_repin_gap_wavelength_claims_20261215.py
    # requires the head to equal the base 7f593f33 with that one key added to each.
    # Re-pinned 2026-12-20 (#2161): act:r1_measurement's description quotes the attested
    # phrase twice, for round 1's growth and arsenazo wavelengths. It is its base text
    # with the phrase replaced, and nothing else changes
    # (scripts/adhoc/check_repin_attested_phrase_20261220.py, base commit 469b93e6).
    # Re-pinned 2026-12-23 (#2337, #2338): gap:kg_edges_production_load_loss, which rounds 1
    # and 2 carry, gains a dated correction at the end of its consequence (the Det-MD
    # baseline's second arm reads a table that the loader fills in part from the partly loaded
    # edges) and the owner's re-confirmed decision at the end of its remediation. Each field is its
    # whole base text followed by the addition, and nothing else changes
    # (scripts/adhoc/check_repin_det_md_gap_20261223.py, base commit c17b49ce). The addition
    # was corrected in the same pull request (#2341: the table's three sources, the 34
    # concentration rows, the attribution run); the same check holds for the final text.
    "round1_manifest.yaml": "198ca77b6a32e9be5ee2e14ccaac3bd5582aba866a07a7c6cf3207b552420e47",
    # #836 adds three retained design inputs and completes the coverage activity's
    # input edges. Other records and round digests were checked unchanged.
    # #841 adds the 590 nm fit table to the metric-report replay's used inputs.
    # The semantic diff changes only that activity's used list.
    # #929 adds the archive-bound coverage activity and marks the mixed-version
    # artifact superseded, retaining its producer at an immutable git revision.
    # The reviewed semantic diff changes only those coverage records and the later
    # matrix's label, which no longer claims it was the executed Round-2 design.
    # #1180/#1182 clarify five text fields in two gap records without changing
    # their statuses or historical text. Restoring only those fields recovers all
    # four prior goldens; the other three digests and scientific pins are unchanged.
    # #1787 (owner decision of 2026-11-24: the 590 nm ART run replaces the 740 nm run as
    # ART's reported result). Adds act:r2_art_590_run and its two tracked files, and
    # rewrites the first sentence of the confidence basis of
    # claim:r2_factors_carry_learnable_signal, which described the earlier ART run.
    # Removing the three records and restoring that sentence reproduces the previous
    # digest b3d2a2bf…; the script that shows it is kept in the development repository.
    # The other three digests are unchanged. The 740 nm run's records are not touched.
    # #1805/#1807/#1811 add gap:r2_art_590_run_not_held (what this repository does not hold
    # of the 590 nm ART run) and reword two texts so that they are true in the development
    # build and in the public build, which holds only the 590 nm ART run: the last sentence
    # of the round summary, and one sentence added to the description of the archived
    # 740 nm benchmark. Removing the gap record and putting the two texts back reproduces
    # the previous digest f78f7af0… (scripts/adhoc/check_round2_repin_1805.py); the other
    # three are unchanged.
    # #1812: the archived 740 nm benchmark lists the table its script read (the training-fit
    # metric record of ART's earlier run, not the cross-validated one), its description says
    # so, and gap:r2_art_590_run_not_held says that its questions were sent on 2026-11-25.
    # Putting the three previous values back reproduces the previous digest 45f4d23d…
    # (scripts/adhoc/check_round2_repin_1812.py); the other three are unchanged.
    # 2026-11-29 (#1787): the person who ran the 590 nm run answered the four questions on
    # 2026-11-28. gap:r2_art_590_run_not_held records the answers as their statements (its
    # description, consequence and remediation), the run's model-fit note gives their
    # statement on model selection inside the partitions, and its nondeterminism description
    # adds their statement on reruns. Putting the previous values back reproduces the
    # previous digest 9c54195d… (scripts/adhoc/check_round2_repin_20261129.py); the other
    # three are unchanged.
    # #1832: see the round0 entry.
    # 2026-11-30 (#1787): the person who ran the 590 nm run released five of its files, now
    # tracked under provenance/art_590_run/, and stated terms. gap:r2_art_590_run_not_held
    # says what is now held and records the reply and what was checked (its description and
    # remediation); act:r2_art_590_run's parameters cite the tracked configuration and
    # decision record, sentences of its description say what those files let this
    # repository check and give its dates as those records do (#1849), and its
    # nondeterminism description says which files are tracked. Putting the previous values
    # back reproduces the previous digest 6f8d18cd…
    # (scripts/adhoc/check_round2_repin_20261130.py); the other three are unchanged.
    # #1846, #1853: in a second reply on 2026-11-30 (US Pacific) the person who ran it named
    # the ART files they cannot release; one clause of the remediation of
    # gap:r2_art_590_run_not_held says so, and the remediation is otherwise unchanged.
    # Putting the previous remediation back reproduces the previous digest 280227f6…
    # (scripts/adhoc/check_round2_repin_1846.py); the other three are unchanged.
    # #1837: agent:art's version text is about the 590 nm run's commit and says ART's public
    # repository did not hold it; its repository address is https://github.com/JBEI/ART; its
    # description says the people each run is associated with are on that run's activity; it
    # no longer names one person it acted for; the earlier ART run's description says its
    # version was not recorded. #1847: five frozen entities for the files under
    # provenance/art_590_run/; act:r2_art_590_run gains the state record among its generated
    # and frozen outputs and the configuration among its inputs, with one clause. Undoing all
    # of it reproduces 891e653e… (scripts/adhoc/check_repin_1823_1837_1847.py).
    # 2026-12-01 (owner's choice that day, #1858): the remediation of
    # gap:r2_embedding_not_distributable records decision 2 of the KG terms review of
    # 2026-11-29 (the v2 embedding is left out of the next dated candidate) and the decision to
    # deposit cleaned copies of the two edge files (#1842), and what now closes the gap.
    # Removing that amendment reproduces bdedf6cf… (scripts/adhoc/check_round2_repin_20261201.py);
    # the other three digests are unchanged.
    # 2026-12-03 (#1828): two record labels and one gap's remediation no longer name figure and
    # table numbers that are out of date. Putting the old wording back reproduces 73044af8…
    # (scripts/adhoc/check_round2_repin_20261203.py); the other three digests are unchanged.
    # 2026-12-08 (#2039, #2041): the descriptions of ent:r2_48well_raw and act:r2_48well_clean
    # say what the operator answered that day: the eight wells used as blanks were left empty,
    # and a condition's three wells share one preculture. Putting the old wording back
    # reproduces 7708c874… (scripts/adhoc/check_round2_repin_20261208.py); the other three
    # digests are unchanged.
    # 2026-12-11 (#2030): see the round1 entry; taking the added sentences off reproduces
    # 2eca33ce….
    # 2026-12-12 (#2075): see the round1 entry; the base build reproduces 15e1c957….
    # 2026-12-12 (#2112): see the round1 entry; only the three gap fields change, and the
    # base build reproduces 20bbba71….
    # 2026-12-13 (#2134, #2158, #2169): see the round1 entry; only the od600 gap's
    # remediation changes (the dated July count without its denominator, and the withdrawn
    # plan quoted as recorded), and the base build reproduces 51c4aa8e….
    # 2026-12-13 (#2198): the five round-2 adapters declare the modality registry in
    # replay.bound_source_files, and the Nd and same-well adapters also declare
    # replay.key_exclusions for their modality sidecars (two ReplaySpec fields added within
    # schema 1.9.0). scripts/adhoc/check_repin_replay_bindings_20261213.py compares a build of
    # the base commit e544cde1 (whose digests equal its pins), round 3 included, with the
    # working tree, and fails on any semantic difference outside those seven fields; the
    # base build reproduces 463e1498…, and the other three digests are unchanged.
    # 2026-12-14 (#2202, review of PR #2199): each of those two key exclusions also pins
    # recorded_sha256, read from the tracked replay-inputs contract. The same check script
    # and the same seven fields; the previous branch pin was 2787c9f7….
    # 2026-12-15 (#2234): the operator's reply of 2026-12-14 states round 1's growth
    # wavelength (600 nm, on the Synergy H4) and the reader of round 2's undyed OD600 read.
    # agent:arsenazo_plate_reader's description names the device of the undyed 600 nm read;
    # gap:missing_instrument_detail (description, remediation) and
    # gap:od600_is_a_placeholder_name (description, consequence, remediation) gain dated
    # updates, and round 3, which has no pin, carries round 2's copies of both gaps
    # (scripts/adhoc/check_repin_operator_reply_20261215.py, base commit 6be2bc59).
    # Same day, from the review of the pull request (#2239): gap:missing_instrument_detail
    # gains act:r2_measurement_nd among its affected activities, with its consequence; the
    # same script checks that the list is the base list plus that one activity.
    # Re-pinned 2026-12-15 (#2250): gap:replay_binding_blind_to_imported_modules is listed
    # for round 2 as well as round 1, since the activities it names are round 2's. The
    # same script requires round 2 to equal the base 6d7077b1 with that one gap record
    # appended, equal to round 1's copy; round 3, which has no pin, is unchanged.
    # Re-pinned 2026-12-15 (#2242): gap:missing_instrument_detail and
    # gap:od600_is_a_placeholder_name gain wavelength_claims; the same script requires
    # round 2, and round 3 (no pin, round 2's copies), to equal the base 7f593f33 with
    # that one key added to each.
    # Re-pinned 2026-12-23 (#2337, #2338): see the round1 entry; round 3, which has no pin
    # and does not carry that gap, is unchanged.
    "round2_manifest.yaml": "c0a41046649143f49ecca098355af8e75cf4cfaebadfe96c66eb96b6dc094155",
}


def _semantic_content(raw: dict) -> dict:
    """Remove facts that legitimately vary by checkout or replay execution."""
    data = copy.deepcopy(raw)
    data.pop("generated_at", None)
    # This entire block is derived from live artifact availability and replay outcomes;
    # its own tests recompute it independently. The golden pins curated lineage only.
    data.pop("reproducibility", None)
    for agent in data.get("agents", []):
        if agent.get("agent_id") == "agent:mga":
            for key in ("description", "version", "git_commit"):
                agent.pop(key, None)
    for entity in data.get("entities", []):
        for key in ("availability", "size_bytes", "sha256"):
            entity.pop(key, None)
    for key in ("derived_from_manifests", "round_manifests"):
        for reference in data.get(key, []):
            reference.pop("sha256", None)
    for activity in data.get("activities", []):
        replay = activity.get("replay") or {}
        replay.pop("verification_status", None)
        replay.pop("runtime_estimate_seconds", None)
        if "known_obstacles" in replay:
            replay["known_obstacles"] = [
                obstacle
                for obstacle in replay["known_obstacles"]
                if not str(obstacle).startswith(
                    ("Replay outcome STALE:", "Replay FAILED:", "Replay ERROR:",
                     "Replay code binding UNVERIFIABLE:")
                )
            ]
            # #849: removing live obstacles must also remove the empty container,
            # otherwise a stale local checkout differs from a fresh clone.
            if not replay["known_obstacles"]:
                replay.pop("known_obstacles")
        # #676: round2's act:r2_det_md_ablation carries a "git_commit" parameter whose
        # `source` label is "RESULTS.json" on a dev machine that has run the Det-MD
        # ablation locally, or "pinned fallback (RESULTS.json absent)" on a fresh
        # clone/CI (runtime.py's _det_md_git_commit) -- a live-vs-frozen build-state
        # fact, same category as the fields already normalized above, but the actual
        # `value` (the commit itself) is unaffected and stays checked.
        for parameter in activity.get("parameters", []):
            if parameter.get("name") == "git_commit" and parameter.get("source") in (
                "RESULTS.json", "pinned fallback (RESULTS.json absent)",
            ):
                parameter["source"] = "RESULTS.json (or pinned fallback, if absent)"
    return data


def _digest(data: dict) -> str:
    payload = yaml.safe_dump(
        _semantic_content(data), sort_keys=True, allow_unicode=True
    ).encode()
    return hashlib.sha256(payload).hexdigest()


@requires_development_history
def test_decomposed_builder_matches_the_pre_refactor_semantic_golden():
    built = dict(builder.build_all())
    assert {name: _digest(data) for name, data in built.items()} == SEMANTIC_GOLDEN


def test_semantic_digest_ignores_only_live_replay_obstacles():
    """#849: stale replay state must not make the golden differ from a fresh clone."""
    baseline: dict = {"activities": [{"activity_id": "act:example", "replay": {"command": "example"}}]}
    stale = copy.deepcopy(baseline)
    stale["activities"][0]["replay"]["known_obstacles"] = ["Replay outcome STALE: changed code"]
    assert _digest(stale) == _digest(baseline)
    historical = copy.deepcopy(stale)
    historical["activities"][0]["replay"]["known_obstacles"].append("Historical input version unresolved")
    assert _digest(historical) != _digest(baseline)


def test_delivered_coverage_replay_declares_all_file_inputs():
    """The replay must retain the executed wells and every planned-design input."""
    manifest = dict(builder.build_all())["round2_manifest.yaml"]
    entities = {row["entity_id"]: row for row in manifest["entities"]}
    activity = next(
        row for row in manifest["activities"]
        if row["activity_id"] == "act:r2_design_coverage_delivered"
    )
    design = "data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long"
    expected = {
        f"{design}/design_matrix_v10.csv",
        f"{design}/candidate_points_v10.csv",
        f"{design}/block_assignments_v10.csv",
        f"{design}/factors_v10.json",
        "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/"
        "condition_design_outputs_merged.csv",
        "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
        "master_wide_with_nd_predictions.csv",
    }
    inputs = [entities[eid] for eid in activity["used"]]
    assert {row["path"] for row in inputs} == expected
    assert all(row.get("frozen") and row.get("freeze_rationale") for row in inputs)


def test_matched_coverage_keeps_legacy_replay_separate():
    """#929: the corrected source must not silently change the historical replay."""
    manifest = dict(builder.build_all())["round2_manifest.yaml"]
    entities = {row["entity_id"]: row for row in manifest["entities"]}
    activities = {row["activity_id"]: row for row in manifest["activities"]}
    legacy = entities["ent:r2_design_coverage_delivered"]
    assert legacy["superseded"]
    assert legacy["superseded_by"] == "ent:r2_design_coverage_matched_20260129"
    assert "e4fc73ce0651bd583d92080064210fc744e857d4" in activities["act:r2_design_coverage_delivered"]["replay"]["command"]
    corrected = activities["act:r2_design_coverage_matched_20260129"]
    assert {entities[eid]["path"] for eid in corrected["used"]} == {
        "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz",
        "provenance/v10_delivered_source.json",
        "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv",
        "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/master_wide_with_nd_predictions.csv",
    }
    assert "--no-title" in corrected["replay"]["command"]
    assert entities[corrected["generated"][0]]["path"] != legacy["path"]


def test_metric_sensitivity_replay_retains_both_fit_channels():
    """Both per-well tables feed the channel-specific fit coverage report (#841)."""
    manifest = dict(builder.build_all())["round2_manifest.yaml"]
    activity = next(
        row for row in manifest["activities"]
        if row["activity_id"] == "act:r2_metric_sensitivity"
    )
    assert {"ent:r2_kinetic_fits", "ent:r2_kinetic_fits_590"} <= set(activity["used"])


@pytest.fixture(scope="module")
def built_manifests() -> dict[str, dict]:
    """One in-memory build shared by the read-only #1238 record checks below."""
    return dict(builder.build_all())


def _activity(manifest: dict, activity_id: str) -> dict:
    return next(row for row in manifest["activities"] if row["activity_id"] == activity_id)


def test_round1_wavelengths_in_records_carry_their_evidence(built_manifests) -> None:
    """The campaign note and act:r1_measurement quote round 1's wavelengths as declared (#2132).

    Both said round 1 was read at 600 nm as a definite setting. They now render the
    declaration's phrase, so the evidence class travels with the number and a bench
    answer reaches them without an edit here.
    """
    from microgrowagents.provenance.modality import load_registry

    registry = load_registry()
    growth = registry.get("mod:r1_od600").describe_wavelength()
    nd = registry.get("mod:r1_nd").describe_wavelength()
    note = built_manifests["campaign_index.yaml"]["cross_round_notes"][0]
    assert growth in note
    assert "600 nm" not in note.replace(growth, "")
    description = _activity(built_manifests["round1_manifest.yaml"], "act:r1_measurement")[
        "description"
    ]
    assert growth in description and nd in description
    assert "600 nm" not in description.replace(growth, "")


def _revise(records: list[dict], revisions: dict[str, tuple[float, str]]) -> list[dict]:
    """A copy of modality records with some wavelengths revised: id -> (nm, evidence class)."""
    revised = copy.deepcopy(records)
    for record in revised:
        if record["modality_id"] in revisions:
            wavelength_nm, evidence_class = revisions[record["modality_id"]]
            record["wavelength_nm"] = wavelength_nm
            record["wavelength_evidence"]["evidence_class"] = evidence_class
    assert {r["modality_id"] for r in revised} >= set(revisions)
    return revised


def test_round1_description_follows_the_records_of_the_same_build(monkeypatch) -> None:
    """act:r1_measurement and the modality records come from one read (#2159, #2164, #2181).

    The description read a cached registry while the records re-read the YAML, so a
    revised declaration could reach one and not the other within a process. The fake
    returns a different revision of both round-1 wavelengths on every call, so two reads
    in one build cannot agree, and the expected phrases come from the records the build
    emits rather than from a copy of today's wording.
    """
    import itertools

    from microgrowagents.provenance.builder import round1
    from microgrowagents.provenance.builder.round0 import build_round0
    from microgrowagents.provenance.builder.runtime import read_only_hash_cache
    from microgrowagents.provenance.modality import manifest_records, registry_from_records

    calls = itertools.count()

    def revised_records() -> list[dict]:
        n = next(calls)
        return _revise(
            manifest_records(),
            {
                "mod:r1_od600": (610.0 + n, "ATTESTED_BY_PARTICIPANT"),
                "mod:r1_nd": (670.0 + n, "INFERRED_NOT_OBSERVED"),
            },
        )

    monkeypatch.setattr(round1, "_modality_records", revised_records)
    with read_only_hash_cache():
        manifest = round1.build_round1(build_round0())
    emitted = registry_from_records(manifest["measurement_modalities"])
    growth = emitted.get("mod:r1_od600")
    nd = emitted.get("mod:r1_nd")
    assert growth.wavelength_nm is not None and growth.wavelength_nm >= 610.0
    assert nd.wavelength_nm is not None and nd.wavelength_nm >= 670.0
    description = _activity(manifest, "act:r1_measurement")["description"]
    assert f"growth at {growth.describe_wavelength()}" in description
    assert f"arsenazo III Nd at {nd.describe_wavelength()}" in description


def test_campaign_note_follows_the_round1_manifest_it_is_given(built_manifests) -> None:
    """The campaign index quotes round 1's growth wavelength from that manifest (#2159).

    The records carry no `quantity`, which the manifest schema leaves optional (#2177).
    """
    from microgrowagents.provenance.modality import registry_from_records

    round1 = copy.deepcopy(built_manifests["round1_manifest.yaml"])
    revised = _revise(
        round1["measurement_modalities"], {"mod:r1_od600": (610.0, "ATTESTED_BY_PARTICIPANT")}
    )
    for record in revised:
        record.pop("quantity", None)
    round1["measurement_modalities"] = revised
    growth = registry_from_records(revised).get("mod:r1_od600").describe_wavelength()
    assert growth.startswith("610 nm ")
    index = builder.build_campaign_index(
        built_manifests["round0_manifest.yaml"], round1, built_manifests["round2_manifest.yaml"]
    )
    assert index["cross_round_notes"][0].startswith(
        f"Round 1 measured endpoint OD600, growth at {growth}; "
    )


@pytest.mark.parametrize("missing", ["measurement_modalities", "mod:r1_od600"])
def test_campaign_index_names_a_missing_round1_growth_declaration(
    built_manifests, missing
) -> None:
    """Neither the key nor the record is schema-required; say which is absent (#2191)."""
    round1 = copy.deepcopy(built_manifests["round1_manifest.yaml"])
    if missing == "measurement_modalities":
        del round1["measurement_modalities"]
    else:
        round1["measurement_modalities"] = [
            r for r in round1["measurement_modalities"] if r["modality_id"] != "mod:r1_od600"
        ]
    with pytest.raises(ValueError, match="declares no mod:r1_od600"):
        builder.build_campaign_index(
            built_manifests["round0_manifest.yaml"], round1, built_manifests["round2_manifest.yaml"]
        )


# A tripwire for the retired E1 claim in its common wordings: round 2 reused, repeated,
# re-ran or kept the round-1 design, so that an MPOB_* ID named the same formulation in
# both rounds. The golden pins every byte of the notes; the tripwire keeps the claim out
# of notes written when the golden is next re-pinned. Text is matched after _TYPOGRAPHY
# folds soft hyphens, dashes, curly apostrophes and the no-break space to ASCII. Several
# branches skip objects that are not the design's content (plates, wells, reads, the Nd
# calibration, design files, labels, mappings, hashes, condition IDs) and statements
# about ctrl_media, the one condition both rounds share; the windows and lookaheads below
# hold the exact lists. It is a tripwire, not a parser: it flags some true sentences and
# can miss unusual wordings, which the golden still pins. It stays local to
# the campaign notes: as a repository-wide retired-phrasing rule it would fire on
# ordinary uses of "reuse" and "same design" in docs and scripts, on the approved
# "re-used the condition IDs" wording, and on round-2 builder text deferred to errata
# E2. test_reuse_claim_tripwire pins wordings it must and must not match (#1273, #1275).
_TYPOGRAPHY = str.maketrans(
    {"\N{SOFT HYPHEN}": "", "\N{NO-BREAK SPACE}": " ",
     "\N{LEFT SINGLE QUOTATION MARK}": "'", "\N{RIGHT SINGLE QUOTATION MARK}": "'"}
    | dict.fromkeys(
        "\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{FIGURE DASH}\N{EN DASH}\N{EM DASH}"
        "\N{HORIZONTAL BAR}\N{MINUS SIGN}",
        "-",
    )
)
_ROUND1 = r"(?:round[- ]?(?:1|one)|v10)"
_DESIGN_NOUNS = r"design|matrix|matrices|conditions?|condition set|formulations?"
_DESIGN = r"(?:" + _DESIGN_NOUNS + r")"
# a design noun, or factor levels named as round 1's or the design's
_DESIGN_OR_LEVELS = r"(?:" + _DESIGN_NOUNS + r"|(?:" + _ROUND1 + r"|factor)[\s-]+levels?)"
# up to 30 characters of one clause that pass no label, mapping, hash, calibration or ID
_CLAUSE = r"(?:(?!\b(?:labels?|mappings?|sha256|hash(?:es)?|calibrations?|IDs?)\b)[^.;]){0,30}"
# up to 40 characters that never pass ctrl_media
_NO_CTRL = r"(?:(?!ctrl)[^.]){0,40}"
# the design's content, not a plate, well, read, calibration or design file (after #1245)
_NOT_THE_DESIGN = (
    r"(?![- ]?(?:plate|well|read|reading|sample|timepoint|nd|calibration|standard|assay"
    r"|spike|instrument|measurement|file|director(?:y|ie)|folder|input)s?\b)"
)
_ROUND1_DESIGN = _ROUND1 + r"(?:'s)?(?:[\s-]+v10)?[\s-]+" + _DESIGN + r"\b" + _NOT_THE_DESIGN
REUSE_CLAIM = re.compile(
    "|".join(
        (
            # reuse or re-use, also inside identifiers such as r2_reused_matrix
            r"(?<![a-z])re-?us(?:e|es|ed|ing)(?![a-z])",
            # the same or an identical (round-1, v10) design, condition set or formulation,
            # but not the same condition IDs, labels or order, and not ctrl_media
            r"(?<!under the )\b(?:same|identical)(?:[\s-]+" + _ROUND1 + r")*[\s-]+" + _DESIGN
            + r"\b(?![\s-]+(?:labels?|mappings?|order|IDs?|names?|numbers?)\b|[\s-]+\(?ctrl)",
            # an MPOB_* ID naming the same medium
            r"\bMPOB\w*[^.]{0,60}\b(?:same|identical) (?:media|medium|compositions?)\b",
            # repeated, re-ran, kept, copied or carried over the round-1 or v10 design
            r"\brepeat(?:s|ed|ing)?\b" + _NO_CTRL + r"\b(?:" + _ROUND1 + r"|design|matrix)\b"
            + _NOT_THE_DESIGN,
            r"\b(?:re-?ran|re-?runs?|re-?running|re-?execut(?:e|es|ed|ing)|re-?test(?:s|ed|ing)?"
            r"|kept|keeps|retain(?:s|ed)?|copi(?:ed|es)|cop(?:y|ying)|reproduc(?:e|es|ed|ing)"
            r"|carri(?:ed|es) over|duplicat(?:e|es|ed|ing)|inherit(?:s|ed|ing)?"
            r"|replicat(?:e|es|ed|ing))\b" + _NO_CTRL + r"\b" + _ROUND1_DESIGN,
            # round 2 executed, ran or used the round-1 design
            r"\bround[- ]?(?:2|two)\b[^.]{0,20}\b(?:execut\w*|ran|runs?|used|uses|tested)\b"
            r"[^.]{0,10}\b" + _ROUND1_DESIGN,
            # the design unchanged, unmodified, verbatim, or the same as round 1's
            r"\b" + _DESIGN_OR_LEVELS + r"\b" + _CLAUSE + r"\b(?:unchanged|unmodified|verbatim"
            r"|did not change|(?:identical|the same) (?:to|as) (?:in |that of )?" + _ROUND1 + r")\b",
            r"\b(?:unchanged|unmodified|verbatim)\b" + _CLAUSE + r"\b" + _DESIGN_OR_LEVELS + r"\b",
            # the rounds share one design; the round-1 conditions run again
            r"\bshar(?:e|es|ed|ing)\b[^.]{0,20}\b(?:one|a single|the same|a common) "
            r"(?:design|matrix)\b",
            r"\b" + _ROUND1 + r"(?:'s)?(?:[\s-]+v10)?[\s-]+" + _DESIGN
            + r"\b[^.]{0,20}\b(?:again|a second time)\b",
        )
    ),
    re.IGNORECASE,
)
# The repository's own rules for the same claim (#1244, #1245), applied without their
# allow_if excusal: the first campaign note carries history markers that excuse them in
# check-phrasings.
_DESIGN_REPEAT_RULES = [
    rule for rule in RETIRED if rule.name in ("v10_repeat", "round2_is_a_design_repeat")
]


def _reuse_claims(text: str) -> list[str]:
    """Every REUSE_CLAIM or design-repeat rule match in text, after typographic folding."""
    folded = text.translate(_TYPOGRAPHY)
    repeats = [
        match.group(0)
        for rule in _DESIGN_REPEAT_RULES
        for match in re.finditer(rule.pattern, folded, re.IGNORECASE | re.DOTALL)
    ]
    return REUSE_CLAIM.findall(folded) + repeats


def _the_note(notes: list[str], start: str) -> str:
    """The one campaign note that starts with start, wherever a later change puts it."""
    found = [note for note in notes if note.startswith(start)]
    assert len(found) == 1, (start, len(found))
    return found[0]


@pytest.mark.parametrize(
    ("text", "flagged"),
    [
        # the retired note and common rewordings of it
        ("Round 2 reused the round-1 v10 design matrix unchanged, so condition identifiers "
         "MPOB_* denote the same formulations in both rounds.", True),
        ("The round-1 design was re\N{SOFT HYPHEN}used in round 2.", True),
        ("Round 2 used the same round\N{NO-BREAK SPACE}1 design.", True),
        ("Round 2 used the round-1 design.", True),
        ("ent:r2_reused_round1_matrix is the round-2 design.", True),
        ("Round 2 used the same round\N{NON-BREAKING HYPHEN}1 design.", True),
        ("Round 2 kept round 1\N{RIGHT SINGLE QUOTATION MARK}s design.", True),
        ("Round 2 kept round 1\N{LEFT SINGLE QUOTATION MARK}s design.", True),
        ("Round 2's conditions were unchanged from round 1.", True),
        ("Round 2 tested the round-1 conditions again.", True),
        ("MPOB_017 in round 2 is the same medium as MPOB_017 in round 1.", True),
        ("Both rounds executed the v10 design.", True),
        # true statements a campaign note may make
        ("ctrl_media alone is replicated identically and is the one cross-round comparison "
         "these data support.", False),
        ("ctrl_media appears in both rounds with an identical composition of the six design "
         "factors.", False),
        ("Round 2 did not repeat the round-1 Nd readout: its Nd values are calibrated uM from "
         "a 15 uM dose, while round 1's are uncalibrated relative absorbance.", False),
        ("Round 1 read OD600 and Nd from the same wells, grown under the same conditions.", False),
        ("The replay command is unchanged; the design file is pinned by its sha256.", False),
        ("Round 2 kept ctrl_media at the round-1 formulation.", False),
        ("Round 2 repeated ctrl_media at the round-1 formulation.", False),
        ("Round 1 ran the same condition (ctrl_media) in wells A1-D1 of every plate.", False),
        ("Within round 1, the condition mappings and the design matrix's hashes are unchanged "
         "since 2026-02-23.", False),
        ("The round-1 condition-to-well mappings are unchanged by the refuted label swap.", False),
        ("Both round-1 result sets carry the same condition mappings.", False),
        ("A repeated check of the round-1 plate files refuted the 2026-02-23 label swap.", False),
        ("The round-1 condition-to-well mapping is unchanged by the refuted label swap.", False),
        ("Round 2 uses the same condition IDs as round 1 at different factor levels.", False),
        ("The round-2 design matrix sha256 is unchanged since delivery.", False),
    ],
)
def test_reuse_claim_tripwire(text: str, flagged: bool) -> None:
    """#1275: the E1 tripwire catches the retired claim's common wordings, including the
    repository's own design-repeat rules, and passes true statements. The examples are
    representative, not exhaustive. Among them (#1279, #1280, #1281), the round-2 branch,
    the "under the" exclusion, the clause bound, both ctrl_media exclusions, plural
    mappings and hashes, and the soft-hyphen, no-break-space and quote folds each have an
    example that fails without them."""
    assert {rule.name for rule in _DESIGN_REPEAT_RULES} == {
        "v10_repeat", "round2_is_a_design_repeat",
    }
    assert bool(_reuse_claims(text)) is flagged


@pytest.mark.parametrize(
    "dash",
    ["\N{HYPHEN}", "\N{NON-BREAKING HYPHEN}", "\N{FIGURE DASH}", "\N{EN DASH}",
     "\N{EM DASH}", "\N{HORIZONTAL BAR}", "\N{MINUS SIGN}"],
)
def test_reuse_claim_folds_every_dash(dash: str) -> None:
    """#1280: without its fold in _TYPOGRAPHY, no branch catches this reuse wording."""
    assert _reuse_claims(f"The round-1 design was re{dash}used in round 2.")


def test_campaign_notes_state_which_matrix_each_round_executed(
    built_manifests: dict[str, dict],
) -> None:
    """#1238 E1: round 2 executed the 2026-01-29 matrix, not the round-1 v10 matrix.

    The last cross-round note said round 2 reused the round-1 matrix unchanged, so that an
    MPOB_* ID named the same formulation in both rounds. No same-ID pair shares even one
    factor level, and across IDs four pairs share the five non-methanol levels, so the
    first note's "no match" holds for same-ID comparisons only (errata E1 and E8).

    #1262: no note may make the reuse claim in its common wordings, not only the old
    sentence. Neither matrix file carries condition IDs (row k is MPOB_k in each round),
    the note names the archive that holds design_matrix_v9.csv, and it says that the
    round-2 manifest still cites the round-1 design files (errata E2, deferred) instead of
    contradicting that manifest silently. #1270: the archive is named without a location,
    since no manifest registers it. #1273 and #1275: the tripwire covers the claim's
    common wordings and the repository's design-repeat rules, the note's key facts are
    asserted, and notes are found by content, so a later note can go anywhere in the list.
    """
    notes = built_manifests["campaign_index.yaml"]["cross_round_notes"]
    first = _the_note(notes, "Round 1 measured endpoint OD600")
    last = _the_note(notes, "Round 1 executed the v10 matrix generated 2026-01-30")
    assert [_reuse_claims(note) for note in notes] == [[]] * len(notes)
    assert "generated 2026-01-30 (methanol bound 150 mM; ent:r1_design_matrix)" in last
    assert "Round 2 executed the 2026-01-29 matrix (methanol bound 500 mM" in last
    assert "45 of its 69 conditions are above 150 mM" in last
    assert "ent:r1_design_matrix" in last
    assert (
        "which is the design_matrix_v10.csv member of ent:r2_delivered_design_archive and is "
        "byte-identical to design_matrix_v9.csv" in last
    )
    assert "MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz" in last
    assert "repository root" not in last
    assert "use the condition IDs" not in last
    assert "Neither matrix file carries condition IDs" in last
    assert "in each round, row k is condition MPOB_k" in last
    assert "the same MPOB_* ID names a different formulation in each round" in last
    assert "still cites the round-1 design files" in last
    assert "errata E2 in docs/DESIGN_LINEAGE_ERRATA.md, deferred to the post-submission release" in last
    assert "Raw values are NOT comparable across rounds." in first
    assert "zero designed conditions match round 1" not in first
    assert (
        "no designed condition matches its same-ID round-1 counterpart on even one of six "
        "factors" in first
    )
    assert "across IDs, four share all five non-methanol levels with a round-1 condition" in first


def test_round1_design_seeds_name_what_each_seed_drives(
    built_manifests: dict[str, dict],
) -> None:
    """#1238 E4: 42 seeds the Sobol pool, the exchange optimiser and the control wells.

    142 (SEED + 100) seeds only assign_randomized_wells: the experimental well positions
    of the generated layout, which the bench did not use. The record had labelled 142 as
    the candidate-point draw.

    #1262: the records are pinned as an ordered list. Seed 42 chooses four ctrl_media
    positions that the generated layout uses on each of its three plates (12 wells), and
    the 142 entry is named for the experimental wells so that it cannot be read as
    covering those controls. Neither layout was executed: the bench's ctrl_media wells
    are A1-D1 on each plate, so the control note says so as the 142 note does.

    #1273: the 142 note may not name the controls in either spelling, and each note's key
    facts are asserted, so a later round-1 re-pin is less likely to carry an unreviewed
    change; the golden, with its field-level semantic diff, stays the full
    check. The control note must end with the bench's wells, and seed values must be ints
    (#1275).
    """
    activity = _activity(built_manifests["round1_manifest.yaml"], "act:r1_design_generation")
    seeds = activity["replay"]["random_seeds"]
    assert [(seed["name"], seed["value"], seed["scope"]) for seed in seeds] == [
        ("sobol_candidate_pool", 42, "scipy.stats.qmc.Sobol(scramble=True)"),
        ("exchange_optimiser", 42, "numpy.random.seed"),
        ("control_well_placement", 42, "numpy.random.seed"),
        ("experimental_well_positions", 142, "numpy.random.seed"),
    ]
    assert all(type(seed["value"]) is int for seed in seeds)
    sobol, optimiser, controls, layout = seeds
    assert "generate_sobol" in sobol["note"]
    assert "2,048 points, 1,402 after the MP-medium constraint filter" in sobol["note"]
    assert "SEED + 100" not in sobol["note"]
    assert "The same SEED, set before the 69-point initial design" in optimiser["note"]
    assert "400 candidates for each design point" in optimiser["note"]
    assert "continues that global stream" in optimiser["note"]
    assert "The same SEED, set again in generate_control_samples" in controls["note"]
    assert (
        "four ctrl_media well positions, which the generated layout uses on each of its three "
        "plates: 12 wells in all (ent:r1_control_mapping)" in controls["note"]
    )
    assert "the four ctrl_media wells" not in controls["note"]
    assert controls["note"].endswith(
        "The bench did not use these positions: its ctrl_media wells are A1-D1 on each plate "
        "(plate{1,2,3}.tsv)."
    )
    assert "SEED + 100, set in assign_randomized_wells" in layout["note"]
    assert "Seeds only the experimental well positions of the generated layout" in layout["note"]
    assert "the bench did not use" in layout["note"]
    assert "from the concentration design" in layout["note"]
    assert not re.search(r"control|ctrl", layout["note"], re.IGNORECASE)


def test_round1_wet_lab_uses_the_concentration_design(
    built_manifests: dict[str, dict],
) -> None:
    """#1238 E5: the operator built the Hamilton Vantage files from the design matrix.

    The generated pipetting protocol was discarded (answer 4-bis in
    docs/EXPERIMENTALIST_QS_RESOLVED.md), so the wet-lab activity cites the design, and
    the design-generation activity no longer calls that protocol the bench's (#1262).

    #1264 (owner's decision of 2026-10-08): the used list no longer cites
    ent:r1_stock_solutions, because the bench used the protocol's high and low stocks,
    not the generator's per-level recipes. The description must end with the bench
    statement (#1273).
    """
    round1 = built_manifests["round1_manifest.yaml"]
    used = _activity(round1, "act:r1_wet_lab")["used"]
    assert used == ["ent:r1_design_matrix"]
    description = _activity(round1, "act:r1_design_generation")["description"]
    assert "bench pipetting protocol" not in description
    assert "The same run also writes a pipetting protocol (pipetting_protocol_v10.csv)" in description
    assert description.endswith(
        "The bench did not use that protocol: the operator built Hamilton Vantage files from "
        "the concentration design (answer 4-bis, docs/EXPERIMENTALIST_QS_RESOLVED.md)."
    )


def test_refuted_label_swap_is_not_stated_as_valid(
    built_manifests: dict[str, dict],
) -> None:
    """#1263: no record states the refuted 2026-02-23 label swap as valid.

    The campaign note said round-1 results from before 2026-02-23 must not be cited, and
    the round-1 summary said a swap was detected and corrected (#1301). Both now say the
    swap was reverted or refuted, and the claim they rested on is REFUTED in the same
    build. Key facts are asserted for the reason given under E4 (#1273).
    """
    notes = built_manifests["campaign_index.yaml"]["cross_round_notes"]
    note = _the_note(notes, "The 2026-02-23 round-1 label-swap correction is REFUTED")
    assert "(corr:r1_plate_label_swap, claim:r1_pre_correction_invalid)" in note
    assert "a generated pipetting protocol that the bench never used" in note
    assert "each current plate file is byte-identical to its 2026-02-23 archive" in note
    assert "round-1 results generated before that date are not invalidated by it" in note
    assert note.endswith(
        "That establishes plate identity, not the versions of every later analysis output "
        "(#1263)."
    )
    assert not [text for text in notes if re.search(r"must not be cited|rest on swapped", text)]
    round1 = built_manifests["round1_manifest.yaml"]
    summary = round1["round"]["summary"]
    assert "detected and corrected" not in summary
    assert "A condition-label swap applied on 2026-02-23 was reverted the same day" in summary
    assert "is REFUTED (corr:r1_plate_label_swap, #1263)" in summary
    claim = next(
        row for row in round1["claims"] if row["claim_id"] == "claim:r1_pre_correction_invalid"
    )
    assert claim["status"] == "REFUTED"


def test_round2_digest_is_stable_regardless_of_the_local_det_md_artifact(monkeypatch):
    """#676: round2's semantic digest differed between a dev machine that has ever run
    the Det-MD ablation locally (outputs/ablation_det_md/RESULTS.json present) and a
    fresh clone/CI (absent) -- root-caused by diffing CI's actual manifest content
    against a local build. The underlying git_commit VALUE is identical either way
    (runtime.py's _det_md_git_commit reads it live when present, else falls back to a
    pinned literal that already matches) -- only the descriptive `source` LABEL
    ("RESULTS.json" vs "pinned fallback (RESULTS.json absent)") differs, and that label
    leaked into the digest unnormalized. Confirms _semantic_content now treats it the
    same way it already treats other build-state facts (verification_status,
    known_obstacles): present in the manifest, excluded from what the golden checks.
    """
    import microgrowagents.provenance.builder.round2 as round2_module

    real_commit, real_source = round2_module._det_md_git_commit()

    monkeypatch.setattr(
        round2_module, "_det_md_git_commit",
        lambda: (real_commit, "pinned fallback (RESULTS.json absent)"),
    )
    built_without_artifact = dict(builder.build_all())

    monkeypatch.setattr(
        round2_module, "_det_md_git_commit",
        lambda: (real_commit, "RESULTS.json"),
    )
    built_with_artifact = dict(builder.build_all())

    assert (
        _digest(built_without_artifact["round2_manifest.yaml"])
        == _digest(built_with_artifact["round2_manifest.yaml"])
    )


def test_each_round_has_a_versioned_owner():
    assert round0.ROUND_DEFINITION_VERSION == "1.0.0"
    assert round1.ROUND_DEFINITION_VERSION == "1.0.0"
    assert round2.ROUND_DEFINITION_VERSION == "1.0.0"
    assert builder.build_round0.__module__.endswith("builder.round0")
    assert builder.build_round1.__module__.endswith("builder.round1")
    assert builder.build_round2.__module__.endswith("builder.round2")


@requires_round3
def test_round3_has_a_versioned_owner():
    assert round3.ROUND_DEFINITION_VERSION == "1.0.0"
    assert builder.build_round3.__module__.endswith("builder.round3")


def test_builder_imports_without_the_round3_module_and_refuses_to_build_round3():
    """#1670: the public clean tree leaves builder/round3.py out; the package must still import."""
    import subprocess
    import sys

    code = (
        "import sys\n"
        "sys.modules['microgrowagents.provenance.builder.round3'] = None\n"
        "from microgrowagents.provenance import builder\n"
        "assert callable(builder.build_round0)\n"
        "try:\n"
        "    builder.build_round3()\n"
        "except RuntimeError as error:\n"
        "    assert '#1670' in str(error)\n"
        "else:\n"
        "    raise SystemExit('build_round3 did not refuse')\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


@requires_round3
def test_round3_builds_valid_manifest():
    manifest = builder.build_round3()
    assert manifest["manifest_id"] == "microgrow:dbtl3_provenance_manifest"
    assert manifest["round_id"] == "DBTL3"
    assert manifest["round"]["executed_start"] == "2026-07-10"
    assert manifest["round"]["executed_end"] == "2026-07-14"
    assert len(manifest["entities"]) > 0
    assert len(manifest["activities"]) > 0


def _dangling_instruments(manifests: dict[str, dict]) -> list[tuple[str, str, str]]:
    """Modalities whose instrument names an agent that no manifest in the set declares."""
    declared = {agent["agent_id"] for m in manifests.values() for agent in m.get("agents") or []}
    return sorted(
        (name, mod["modality_id"], mod["instrument"])
        for name, m in manifests.items()
        for mod in m.get("measurement_modalities") or []
        if mod.get("instrument") and mod["instrument"] not in declared
    )


def test_every_released_modality_instrument_resolves(built_manifests):
    """#2104: a modality's instrument must be an agent that a built manifest declares."""
    assert _dangling_instruments(built_manifests) == []


@requires_round3
def test_every_round3_modality_instrument_resolves(built_manifests):
    """#2104: round 3's reader record moved to its own agent (#2095), which must be declared."""
    manifests = dict(built_manifests)
    manifests["round3_manifest.yaml"] = builder.build_round3(manifests["round2_manifest.yaml"])
    assert _dangling_instruments(manifests) == []


def test_round2_arsenazo_reader_agent_carries_its_attested_model(built_manifests):
    """#2106: the model named by the operator belongs in the structured field, not only the name."""
    agents = {a["agent_id"]: a for a in built_manifests["round2_manifest.yaml"]["agents"]}
    assert agents["agent:arsenazo_plate_reader"].get("model") == "BioTek Synergy H4"


def test_cli_wrapper_is_thin_and_contains_no_round_records():
    wrapper = REPO_ROOT / "scripts/build_provenance_manifest.py"
    text = wrapper.read_text()
    assert len(text.splitlines()) < 100
    assert "def build_round" not in text
    assert '"activity_id"' not in text
    assert '"claim_id"' not in text


def test_schema_validation_is_a_module_boundary():
    with pytest.raises(ValueError, match="ProvenanceManifest boundary validation"):
        builder.validate_manifest(
            {"manifest_id": "incomplete"}, target_class="ProvenanceManifest"
        )
