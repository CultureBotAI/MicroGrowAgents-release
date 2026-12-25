"""Versioned retrospective model-attribution records for historical rounds."""

from __future__ import annotations

MODEL_ATTRIBUTION_VERSION = "2026-09-13"

# These participant attestations remain separate from machine observations.
# Native January/February transcripts recovered on 2026-09-13 directly identify
# the dated Sonnet model for specific activities (docs/HISTORICAL_ACTIVITY_RECOVERY.md).
# Use recorded agent/model fields for those cases, not this retrospective slot.
# May native assistant/tool transcripts have not been located in accessible searched
# sources, including ignored files; that is not a claim of permanent loss.
INFERRED_MODEL_FEB_2026 = {
    "model_id": "claude-sonnet-4-5",
    "evidence_class": "ATTESTED_BY_PARTICIPANT",
    "confidence": "HIGH",
    "attested_by": "agent:analyst (project lead, 2026-07-28)",
    "basis": (
        "Stated by the project lead on 2026-07-28: the default before the switch to "
        "Opus was claude-sonnet-4-5. This began as an INFERENCE from continuity and was "
        "upgraded to an attestation when the lead confirmed it. CORROBORATED "
        "INDEPENDENTLY: six session manifests under .claude/provenance/sessions/ record "
        "claude-sonnet-4-5, the last dated 2026-01-20, about four weeks before the v13 "
        "agentic run. Recollection and machine record agree, which is why this is HIGH "
        "rather than the MEDIUM the inference alone carried."
    ),
    "consistency_check": (
        "AGREES. The attested value matches the recorded value in six dated session "
        "manifests immediately preceding this window."
    ),
    "falsifier": (
        "A Claude Code transcript, session manifest or billing record from February "
        "2026 naming a different model. The recovered February interpretation and "
        "v13 records instead corroborate the attestation with claude-sonnet-4-5-20250929."
    ),
}

INFERRED_MODEL_MAY_2026 = {
    "model_id": "claude-opus-4-8[1m]",
    "base_model_id": "claude-opus-4-8",
    "evidence_class": "ATTESTED_BY_PARTICIPANT",
    "confidence": "HIGH",
    "attested_by": "agent:analyst (project lead, 2026-07-28)",
    "basis": (
        "Stated by the project lead on 2026-07-28: claude-opus-4-8 with the 1M-token "
        "context variant. This field previously carried NO id at all - the honest "
        "position while the only inputs were a four-month bracket, since naming one "
        "would have been invention. An attestation from someone who was there is "
        "different evidence, so the id is now recorded. CORROBORATED: Claude Code "
        "transcript history for June 2026 shows claude-opus-4-8 predominating, 729 of "
        "roughly 780 transcripts that month, so the attested May value is the model "
        "that demonstrably dominated the immediately following month. Confidence is "
        "MEDIUM rather than HIGH because it rests on recollection of a default four "
        "months before it was stated, corroborated only by an adjacent window rather "
        "than by any May record. RAISED TO HIGH 2026-07-28 on the attestor's own "
        "confidence: the person who ran these steps states the value without "
        "qualification, and their certainty about their own tooling is better evidence "
        "than a third party's reasoning about recall distance. Recorded plainly because "
        "the upgrade rests on the attestor's confidence rather than on new corroboration "
        "- the documentary position is unchanged, so a reader weighing this should know "
        "which of the two moved."
    ),
    "bounded_below_by": "claude-sonnet-4-5",
    "bounded_above_by": "claude-opus-4-7",
    "consistency_check": (
        "AGREES, with one wrinkle worth stating rather than smoothing over: the "
        "earliest June transcript in the July audit (2026-06-24) is claude-opus-4-7, "
        "not 4-8. That is not a contradiction - both models appear in June, and 4-8 "
        "predominates by roughly 14:1 - but the bracket's upper bound is therefore 4-7 "
        "by date while the attested value is 4-8. Recorded so a reader meets the "
        "wrinkle here rather than discovering it and doubting the record."
    ),
    "falsifier": (
        "Any transcript, manifest or billing record from May 2026, or Anthropic's "
        "published default-model history for Max subscriptions over that window."
    ),
}
