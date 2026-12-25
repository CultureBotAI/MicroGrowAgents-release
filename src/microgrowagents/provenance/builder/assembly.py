"""Schema-validated assembly shared by every DBTL round builder."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from .contracts import MANIFEST_VERSION, SCHEMA_VERSION, validate_manifest
from microgrowagents.provenance.manifest import summarize_reproducibility
from microgrowagents.provenance.replay_code import (
    command_code_sha256,
    verify_code_binding,
    verify_exclusion_binding,
    verify_source_binding,
)
from microgrowagents.provenance.llm_activity import attach_llm_activity_specs
from .runtime import (
    CAMPAIGN,
    REPO_ROOT,
    _REPLAY,
    environments,
)


def _command_code_sha256(command: str) -> str | None:
    """Use the same portable script binding as the replay writer (#1266)."""
    return command_code_sha256(command, REPO_ROOT)


def stamp_replay_outcomes(manifest: dict[str, Any]) -> None:
    """Write demonstrated replay outcomes into each activity's ReplaySpec.

    An outcome counts only if it was produced by the CURRENT command AND by the
    current code behind that command.

    The command check alone is not enough, and that gap was exploited in practice:
    the 15/15 VERIFIED claim of 2026-07-26 was stamped from a sidecar written at
    19:27 while scripts/build_round2_replicate_statistics.py - one of the scripts it
    certified - was modified at 19:46. The command string had not changed, so the
    stale verdict was carried forward and reported as demonstrated
    (gap:r2_unverified_replay, reopened 2026-07-27).

    Outcomes recorded before code hashing existed carry no ``code_sha256``. Those are
    treated as UNVERIFIABLE rather than trusted: a missing hash cannot show the code
    is unchanged, and silently accepting it would reproduce the original failure.

    A spec that declares ``bound_source_files`` also needs the outcome's digest of those
    files to match them now (#2198). The modality registry is not a command script, so
    without this an edit to it left a round-2 sidecar receipt looking current. Outcomes
    recorded before the declaration carry no such digest and are UNVERIFIABLE. The check
    also runs when only the outcome lists bound files or carries a digest, so removing
    the declaration is a changed list and STALE, not a way to skip the check (#2203,
    #2224).

    An outcome is valid only while the spec declares exactly the key exclusions it ran
    under: same outputs, keys and pins (#2201, #2215). Any change makes it STALE.
    """
    for activity in manifest.get("activities", []):
        spec = activity.get("replay")
        if not spec:
            continue
        outcome = _REPLAY.get(activity["activity_id"])
        if not outcome or outcome.get("command") != spec.get("command"):
            continue
        entity_paths = {
            entity["entity_id"]: entity["path"]
            for entity in manifest.get("entities", [])
            if isinstance(entity.get("path"), str)
            and entity.get("entity_id") in spec.get("expected_outputs", [])
        }
        binding = verify_code_binding(str(spec.get("command", "")), REPO_ROOT, outcome, entity_paths)
        if binding.status == "MATCH" and (spec.get("bound_source_files")
                                          or outcome.get("bound_source_files")
                                          or outcome.get("bound_sources_sha256")):
            binding = verify_source_binding(spec.get("bound_source_files") or [], REPO_ROOT,
                                            outcome)
        if binding.status == "MATCH":
            binding = verify_exclusion_binding(spec.get("key_exclusions") or [], outcome)
        if binding.status != "MATCH":
            spec["verification_status"] = "NOT_ATTEMPTED"
            prefix = ("Replay outcome STALE:" if binding.status == "STALE"
                      else "Replay code binding UNVERIFIABLE:")
            spec.setdefault("known_obstacles", []).append(f"{prefix} {binding.reason}.")
            continue
        spec["verification_status"] = {
            "VERIFIED": "VERIFIED", "FAILED": "FAILED", "ERROR": "FAILED",
        }.get(str(outcome.get("status", "")), "NOT_ATTEMPTED")
        if outcome.get("duration_s"):
            spec["runtime_estimate_seconds"] = outcome["duration_s"]
        if outcome.get("status") != "VERIFIED" and outcome.get("message"):
            spec.setdefault("known_obstacles", []).append(
                f"Replay {outcome['status']}: {outcome['message'][:400]}"
            )


def assemble(
    *,
    manifest_id: str,
    round_id: str,
    round_meta: dict,
    agents: list[dict],
    entities: list[dict],
    activities: list[dict],
    modalities: list[dict],
    corrections: list[dict],
    claims: list[dict],
    gaps: list[dict],
    derived_from: Optional[list[dict]],
    statement: str,
) -> dict[str, Any]:
    """Assemble a manifest and attach its computed reproducibility summary."""
    manifest: dict[str, Any] = {
        "manifest_id": manifest_id,
        "schema_version": SCHEMA_VERSION,
        "manifest_version": MANIFEST_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generated_by": "agent:manifest_builder",
        "round_id": round_id,
        "campaign": CAMPAIGN,
        "round": round_meta,
    }
    if derived_from:
        manifest["derived_from_manifests"] = derived_from
    manifest.update(
        {
            "agents": agents,
            "environments": environments(),
            "entities": entities,
            "activities": activities,
            "measurement_modalities": modalities,
        }
    )
    if corrections:
        manifest["corrections"] = corrections
    manifest["claims"] = claims

    attach_llm_activity_specs(manifest, REPO_ROOT / "provenance/agentic_program_runs.json")
    stamp_replay_outcomes(manifest)
    summary = summarize_reproducibility(manifest)
    summary["reproducibility_statement"] = _finish_statement(statement, summary, gaps)
    manifest["reproducibility"] = summary
    manifest["gaps"] = gaps
    return validate_manifest(manifest, target_class="ProvenanceManifest")


# Sentences that were hand-written into a reproducibility_statement, asserted something
# the manifest itself computes, and went stale. Each maps to a generator that recomputes
# the claim at assembly time. Keeping the prose hand-written is fine; keeping the NUMBERS
# hand-written is how a manifest came to report verified replays in one field and "no
# replay has yet been executed" in the next.
_STALE_SENTENCES = (
    "No replay has yet been executed and compared (gap:r1_unverified_replay).",
    "No replay has yet been executed and compared.",
)


def _finish_statement(statement: str, summary: dict[str, Any], gaps: list[dict]) -> str:
    """Replace hand-written claims in the statement with computed ones.

    An independent review found both round statements contradicting the computed fields
    beside them: reporting verified replays and then stating none had been run, calling a
    closed gap BLOCKING, and describing recovered outputs as absent. The verifier
    deliberately skipped this field, so nothing caught it.

    Rather than ask a human to keep prose in step with numbers, the quantitative sentence
    is now generated. Prose that is genuinely narrative - which steps are boundary steps,
    and why - stays hand-written, because that does not go stale on its own.
    """
    text = statement.strip()
    for stale in _STALE_SENTENCES:
        text = text.replace(stale, "").strip()

    verified = summary.get("replay_verified_count", 0)
    not_attempted = summary.get("replay_not_attempted_count", 0)
    # FAILED is in the denominator AND named explicitly (#414/H1): before this,
    # a FAILED replay vanished from both counts and the generated statement
    # read "3 of 3 VERIFIED" in the same manifest stamping 3 FAILED.
    failed = summary.get("replay_failed_count", 0)
    total = verified + not_attempted + failed
    if total:
        if not_attempted == 0 and failed == 0:
            text += (
                f" Replay has been executed and compared: {verified} of {total} recorded "
                "replay specifications VERIFIED against current code. Outcomes are bound to "
                "a SHA256 of the scripts each command invokes, so editing a replayed script "
                "invalidates its stamp rather than silently carrying it forward."
            )
        else:
            parts = [f"{verified} of {total} recorded replay specifications VERIFIED"]
            if failed:
                parts.append(
                    f"{failed} FAILED (the recorded command does not reproduce the "
                    "recorded artifact — see issue #412)"
                )
            if not_attempted:
                parts.append(f"{not_attempted} NOT_ATTEMPTED")
            text += (
                " Replay status: " + "; ".join(parts) + ". Run "
                "`just verify-provenance-replay` to re-stamp."
            )

    blocking = sorted(
        g["gap_id"] for g in gaps
        if g.get("status") == "OPEN" and g.get("severity") == "BLOCKING"
    )
    if blocking:
        text += f" Open BLOCKING gaps: {', '.join(blocking)}."
    else:
        n_open = sum(1 for g in gaps if g.get("status") == "OPEN")
        text += f" No open BLOCKING gaps ({n_open} open at lower severity)."
    return text
