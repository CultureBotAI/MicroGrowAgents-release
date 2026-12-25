"""Round-1 interpretation records grounded in recovered native evidence (#847)."""

from __future__ import annotations

import json
from typing import Any

from .runtime import REPO_ROOT, activity, entity

RECOVERY_DIR = "provenance/historical_recovery"
MODEL_AGENT_ID = "agent:claude_sonnet_4_5_20250929"


def interpretation_records() -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Keep extracted originals separate from the mutable historical output path.

    The native extraction hashes are evidence pins, not hashes recomputed from a
    replacement report. Local copies are checked by the normal checksum verifier;
    clones without private copies retain explicit external-archive provenance.
    """
    receipt = json.loads((REPO_ROOT / RECOVERY_DIR / "2026-09-13.json").read_text())
    catalog = json.loads((REPO_ROOT / RECOVERY_DIR / "r1_interpretation_artifacts.json").read_text())
    source = receipt["sources"]["r1_interpretation"]
    events = {**receipt["events"], **catalog.get("events", {})}
    entities: list[dict[str, Any]] = []
    for filename, entity_id, label, role, event in (
        ("request.txt", "ent:r1_interpretation_prompt", "Original interpretation request", "PROMPT", "r1_request"),
        ("evidence_request.txt", "ent:r1_interpretation_evidence_prompt", "Original evidence-appendix request", "PROMPT", "r1_evidence_request"),
        ("v11_recommendation_observation.txt", "ent:r1_interpretation_v11_observation", "Captured v11 recommendation input", "CURATED_INPUT", "r1_v11_recommendation_read"),
        ("original_report.md", "ent:r1_interpretation_original_report", "Original model-written interpretation report", "REPORT", "r1_report_write"),
        ("original_evidence.md", "ent:r1_interpretation_original_evidence", "Original model-written evidence appendix", "REPORT", "r1_evidence_write"),
    ):
        artifact = catalog["artifacts"][filename]
        node = entity(
            entity_id, label, role,
            path=artifact["path"],
            external_location=f"{source['local_path']}#line={events[event]['line']}",
            generated_by="act:r1_interpretation" if role == "REPORT" else None,
            frozen=True,
            freeze_rationale="Exact UTF-8 content recovered from the checksum-pinned native record.",
            retention_tier="ARCHIVAL",
            description=(
                f"Recovered 2026-09-13; event {event} in the recovery receipt or artifact catalog. "
                "The external locator identifies the source JSONL record, whose hash is in "
                "the receipt; this entity's hash identifies the extracted text. Private "
                "payloads stay local. The request entities cover the two recovered user "
                "instructions, not the complete accumulated model context. "
                + artifact.get("scope", "")
            ),
        )
        if node["availability"] == "NOT_RETAINED":
            node["availability"] = "EXTERNAL"
        node["sha256"] = artifact["sha256"]
        node["size_bytes"] = artifact["bytes"]
        entities.append(node)
    native_log = entity(
        "ent:r1_interpretation_native_session", "Historical native interpretation session", "LOG",
        external_location=source["local_path"], availability="EXTERNAL",
        retention_tier="ARCHIVAL",
        description="Full local native transcript; selected record hashes and line locators are in the recovery receipt.",
    )
    native_log["sha256"] = source["sha256_at_audit"]
    native_log["size_bytes"] = source["bytes_at_audit"]
    entities.append(native_log)
    outputs = ["ent:r1_interpretation_original_report", "ent:r1_interpretation_original_evidence"]
    original = activity(
        "act:r1_interpretation", "Original model interpretation of round-1 results",
        "INTERPRETATION", "NONDETERMINISTIC_GENERATIVE", dbtl_phase="LEARN",
        started_at=events["r1_request"]["timestamp_utc"],
        description=(
            "Native session records the original report write and its successful result on "
            "February 13 UTC, followed by the requested evidence appendix. The retained "
            "INTERPRETATION_REPORT.md at the former output path is a later template, "
            "represented by act:r1_interpretation_template. The used list records recovered "
            "requests and the captured v11 recommendation read; the full analytical input "
            "set and prior context remain "
            "unestablished (gap:r1_interpretation_input_versions)."
        ),
        used=["ent:r1_interpretation_prompt", "ent:r1_interpretation_evidence_prompt",
              "ent:r1_interpretation_v11_observation"],
        generated=outputs, was_associated_with=[MODEL_AGENT_ID, "agent:analyst"],
        nondeterminism={
            "kind": "LLM_GENERATION",
            "description": "Model-generated interpretation and evidence selection vary across executions.",
            "verification_strategy": (
                "Verify the native source and selected record hashes against the recovery "
                "receipt, then the extracted content hashes against the artifact catalog. "
                "Reconcile cited analytical inputs separately; today's input tables are not "
                "asserted to be historical versions."
            ),
            "frozen_outputs": outputs,
            "downstream_determinism_restored": False,
            "llm_invocation": {
                "agent_ref": MODEL_AGENT_ID,
                "interface": "Claude Code CLI 2.1.27",
                "session_id": "255eddb0-f0e7-440a-b9aa-4d5a8ca63b21",
                "invoked_at": events["r1_report_write"]["timestamp_utc"],
                "prompt_ref": "ent:r1_interpretation_prompt",
                "prompt_sha256": catalog["artifacts"]["request.txt"]["sha256"],
                "response_ref": "ent:r1_interpretation_original_report",
                "tool_calls_log_ref": native_log["entity_id"],
            },
            "reproducibility_note": (
                "Invocation time identifies the native assistant report-write message; the "
                "activity start identifies the user request. Hidden provider state and a "
                "complete versioned input set are not recovered. No new model execution or "
                "change to the frozen #727 comparison target is implied."
            ),
        },
    )
    model = dated_model_agent()
    if model["model_id"] != events["r1_report_write"]["model"]:
        raise ValueError("the recovered report write names another model than the receipt")
    return entities, original, model


def dated_model_agent() -> dict[str, Any]:
    """The dated model that the recovered native sessions observe (#847, #1823).

    One record serves every step those sessions attribute: the January 24 MP_plus design
    (round 0), the February 13 interpretation and the February 18 (UTC) v13 run (round 1).
    """
    receipt = json.loads((REPO_ROOT / RECOVERY_DIR / "2026-09-13.json").read_text())
    return {
        "agent_id": MODEL_AGENT_ID, "agent_type": "LANGUAGE_MODEL",
        "name": "Claude Sonnet 4.5 (native recorded identifier)",
        "provider": "Anthropic", "model_id": receipt["historical_model_observed"],
        "interface": "Claude Code CLI: 2.1.19 on January 24, 2.1.27 on February 13 and 18",
        "description": (
            "Observed in recovered native sessions (provenance/historical_recovery/2026-09-13.json): "
            "the January 24 MP_plus design, on the parent session's delegation and the child "
            "session's recommendations write; the February 13 interpretation report and "
            "evidence writes; and the February 18 (UTC) v13 run, on its delegation and "
            "recommendations write. The CLI versions are the ones those native records carry "
            "(provenance/historical_recovery/cli_versions_2026-12-01.json). This attribution "
            "does not establish the model used by May activities."
        ),
    }


def template_activity() -> dict[str, Any]:
    """Describe the retained template without borrowing the original call's date."""
    outputs = ["ent:r1_interpretation_report", "ent:r1_interpretation_evidence"]
    return activity(
        "act:r1_interpretation_template", "Retained round-1 interpretation templates",
        "INTERPRETATION", "NONDETERMINISTIC_COMPUTATIONAL", dbtl_phase="LEARN",
        description=(
            "The interpretation skill writes templates at the original report path. Native "
            "records establish skill creation and a successful run on February 13, followed "
            "by revisions and reruns. They do not identify the exact invocation that produced "
            "the retained 83-line report and appendix. No start time is assigned from the "
            "February 23 file timestamp or from the earlier successful skill run."
        ),
        used=[], generated=outputs, was_associated_with=["agent:mga"],
        nondeterminism={
            "kind": "INPUT_SUPERSEDED",
            "description": (
                "Deterministic template generation with historical source/input versions "
                "not yet linked to these retained bytes; no LLM call produces this text."
            ),
            "verification_strategy": (
                "Preserve both retained template hashes and the distinct native originals. "
                "Link an exact generating invocation and input versions before asserting "
                "replayability; see gap:r1_interpretation_input_versions."
            ),
            "frozen_outputs": outputs, "downstream_determinism_restored": False,
        },
    )
