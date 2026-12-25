"""#1823: the two reasoning steps whose sessions the recovery record observes name the model.

The recovered native sessions of 2026-01-24 (the MP_plus design) and 2026-02-18 UTC (the v13
agentic run) each carry the dated model in two events
(`provenance/historical_recovery/2026-09-13.json`). The owner decided on 2026-11-27 that this
observation attributes both steps, to be applied with the next dated candidate. The steps are
associated with the dated model agent instead of the generic placeholder, which no step of
Rounds 0 and 1 uses any more; it stays defined as a common agent.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from microgrowagents.analysis import reasoning_trace as rt
from microgrowagents.provenance import builder

REPO = Path(__file__).resolve().parents[1]
RECOVERY = REPO / "provenance/historical_recovery/2026-09-13.json"
VERSIONS = REPO / "provenance/historical_recovery/cli_versions_2026-12-01.json"
DATED = "agent:claude_sonnet_4_5_20250929"
MODEL = "claude-sonnet-4-5-20250929"
PLACEHOLDER = "agent:claude_code"
#: manifest -> (step, the receipt's events that record the model for it)
STEPS = {
    "round0_manifest.yaml": ("act:r0_mp_plus_design", ("r0_delegate", "r0_recommendations_write")),
    "round1_manifest.yaml": ("act:r1_v13_agentic", ("v13_delegate", "v13_recommendations_write")),
}


@pytest.fixture(scope="module")
def built() -> dict:
    return dict(builder.build_all())


def _activity(manifest: dict, activity_id: str) -> dict:
    (found,) = [a for a in manifest["activities"] if a["activity_id"] == activity_id]
    return found


@pytest.mark.parametrize("manifest", sorted(STEPS))
def test_the_recovered_steps_name_the_dated_model(built: dict, manifest: str) -> None:
    step, _ = STEPS[manifest]
    data = built[manifest]
    activity = _activity(data, step)
    assert DATED in activity["was_associated_with"]
    assert PLACEHOLDER not in activity["was_associated_with"]
    assert "#1823" in activity["description"]
    agents = {a["agent_id"]: a for a in data["agents"]}
    assert agents[DATED]["agent_type"] == "LANGUAGE_MODEL"
    assert agents[DATED]["model_id"] == MODEL
    # the generic placeholder stays defined, modelless, as a common agent of every round
    # (test_reasoning_trace requires it); only Round 2's steps still use it
    assert agents[PLACEHOLDER]["model_id"] in rt.UNRECORDED_MODEL_VALUES


@pytest.mark.parametrize("manifest", sorted(STEPS))
def test_no_step_of_rounds_0_and_1_uses_the_placeholder_any_more(
    built: dict, manifest: str
) -> None:
    users = [
        a["activity_id"]
        for a in built[manifest]["activities"]
        if PLACEHOLDER in a.get("was_associated_with", [])
    ]
    assert users == [], users
    still = [
        a["activity_id"]
        for a in built["round2_manifest.yaml"]["activities"]
        if PLACEHOLDER in a.get("was_associated_with", [])
    ]
    assert still, "Round 2's steps that keep the placeholder are a separate question"


@pytest.mark.parametrize("manifest", sorted(STEPS))
def test_each_step_cites_receipt_events_that_record_the_model(built: dict, manifest: str) -> None:
    step, events = STEPS[manifest]
    description = _activity(built[manifest], step)["description"]
    receipt = json.loads(RECOVERY.read_text())
    assert "provenance/historical_recovery/2026-09-13.json" in description
    for event in events:
        assert event in description, event
        assert receipt["events"][event]["model"] == MODEL, event


def test_the_dated_agent_record_says_which_sessions_observe_it(built: dict) -> None:
    records = [
        {a["agent_id"]: a for a in built[manifest]["agents"]}[DATED]
        for manifest in ("round0_manifest.yaml", "round1_manifest.yaml")
    ]
    assert records[0] == records[1]
    record = records[0]
    for session in ("January 24", "February 13", "February 18"):
        assert session in record["description"], session
    assert "does not establish the model used by May activities" in record["description"]
    assert "provenance/historical_recovery/cli_versions_2026-12-01.json" in record["description"]


def test_the_interface_names_the_versions_the_native_records_carry(built: dict) -> None:
    """The versions come from a tracked record tied to the receipt's own record hashes."""
    versions = json.loads(VERSIONS.read_text(encoding="utf-8"))
    receipt_bytes = RECOVERY.read_bytes()
    assert versions["receipt"] == {
        "path": "provenance/historical_recovery/2026-09-13.json",
        "sha256": hashlib.sha256(receipt_bytes).hexdigest(),
    }
    receipt_events = json.loads(receipt_bytes)["events"]
    model_events = {key for key, event in receipt_events.items() if event.get("model")}
    assert set(versions["events"]) == model_events
    for key, event in versions["events"].items():
        for field in ("source", "timestamp_utc", "record_sha256", "model"):
            assert event[field] == receipt_events[key][field], (key, field)

    def version(prefix: str) -> str:
        (found,) = {e["version"] for k, e in versions["events"].items() if k.startswith(prefix)}
        return found

    # one record serves sessions run with two CLI versions, so it names each date's
    agent = {a["agent_id"]: a for a in built["round0_manifest.yaml"]["agents"]}[DATED]
    assert version("r1_") == version("v13_")
    assert agent["interface"] == (
        f"Claude Code CLI: {version('r0_')} on January 24, {version('r1_')} on February 13 and 18"
    )


@pytest.mark.parametrize("manifest", sorted(STEPS))
def test_both_steps_count_as_model_attributed(built: dict, manifest: str) -> None:
    step, _ = STEPS[manifest]
    (found,) = [s for s in rt.extract_generative_steps(built[manifest]) if s.activity_id == step]
    assert found.agent_model_id == MODEL
