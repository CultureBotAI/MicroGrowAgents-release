#!/usr/bin/env python3
"""Show that the digest changes for #1823, #1837 and #1847 are the stated edits and nothing else.

Purpose: evidence for re-pinning three entries of SEMANTIC_GOLDEN in
tests/test_provenance_builder_modules.py for the next dated deposit candidate.
    #1823: act:r0_mp_plus_design (round 0) and act:r1_v13_agentic (round 1) name the dated
        model agent instead of the generic placeholder, each with one added sentence in its
        description; round 0 gains that agent's record; the shared record's interface and
        description now cover all three sessions the recovery record observes.
    #1837: the round-2 record of agent:art: its version text, repository address and
        description, and it no longer names one person it acted for; the earlier ART run's
        activity (the ART run the release view drops) says that ART's version for that run
        was not recorded.
    #1847: round 2 gains five frozen entities for the files under provenance/art_590_run/;
        act:r2_art_590_run lists the state record among its generated and frozen outputs and
        the configuration among its inputs, with one clause added to its description.
For each manifest the script undoes exactly those edits in a copy of the fresh build and
checks that the digest equals the previously pinned value; the campaign index must be
unchanged. An undo that does not apply exactly, or a restored record whose keys differ from
the previous record's, is a failure, so an unstated change cannot be undone silently.

It runs in the development repository only. In the public tree the Round-2 builder is
already stripped and the builds carry no Git history, so every digest differs there.

Input:  the working tree; the previous values below.
Output: printed digests; exit 1 if any check fails.
Serves: #1823, #1837, #1847. Date: 2026-12-01 (UTC).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from scripts.adhoc import round2_release_view_1805 as release  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest  # noqa: E402

PREVIOUS = {
    "round0_manifest.yaml": "36c70b83a371b736f8ad06d61f66e281e46052b186bda223b1f368a8f82ce121",
    "round1_manifest.yaml": "ac49a82d0d6a265175a3b05678d1f04a05ea140921d086b34d2aa5633cc2c99a",
    "round2_manifest.yaml": "891e653e93427d1f9957ca4599eb6c4df2a75ae725de85bbe0d70fa8c027f893",
}
DATED = "agent:claude_sonnet_4_5_20250929"
PLACEHOLDER = "agent:claude_code"
R0_SENTENCE = (
    " The recovered native sessions of 2026-01-24 record the dated model on the parent "
    "session's delegation and on the child session's recommendations write "
    "(provenance/historical_recovery/2026-09-13.json, events r0_delegate and "
    "r0_recommendations_write), so the step names that model's agent, not the generic "
    "placeholder (#1823)."
)
V13_SENTENCE = (
    " The recovered native session of 2026-02-18 UTC records the dated model on its "
    "delegation and on its recommendations write (provenance/historical_recovery/2026-09-13.json, "
    "events v13_delegate and v13_recommendations_write), so the step names that model's agent, "
    "not the generic placeholder (#1823)."
)
#: the previous record's values, and its keys, which a restored record must have exactly
AGENT_BEFORE = {
    "interface": "Claude Code CLI 2.1.27",
    "description": (
        "Observed in the recovered February 13 native report and evidence writes. "
        "This attribution does not establish the model used by May activities."
    ),
}
AGENT_KEYS = {"agent_id", "agent_type", "name", "provider", "model_id", "interface", "description"}
ART_BEFORE = {
    "version": "not recorded",
    "repository_url": "https://github.com/JBEI/AutomatedRecommendationTool",
    "description": (
        "Bayesian ensemble recommendation engine (Radivojevic et al. 2020). Run on a "
        "collaborator workstation, outside this repository."
    ),
    "acted_on_behalf_of": "agent:analyst",
}
ART_KEYS = {"agent_id", "agent_type", "name", *ART_BEFORE}
#: the earlier ART run's description: ending now, ending before. The run is found as the ART
#: run the release view drops, so this public script does not name it (#1857).
EARLIER_RUN_ENDING = (
    "Executed outside this repository; ART's version for this run was not recorded (#1314).",
    "Executed outside this repository.",
)
#: act:r2_art_590_run's description: ending now, ending before
RUN_590_ENDING = (
    "this well assignment, and the canonical JSON of the configuration gives the fingerprint "
    "the run's state record holds for the configuration it loaded (#1847).",
    "this well assignment.",
)
ART_590_FILES = (
    "ent:r2_art_590_config",
    "ent:r2_art_590_state_record",
    "ent:r2_art_590_excluded_wells",
    "ent:r2_art_590_package_list",
    "ent:r2_art_590_decision_record",
)
STATE_RECORD = "ent:r2_art_590_state_record"
CONFIG = "ent:r2_art_590_config"


def _activity(manifest: dict, activity_id: str) -> dict:
    (found,) = [a for a in manifest["activities"] if a["activity_id"] == activity_id]
    return found


def _undo_step(manifest: dict, activity_id: str, sentence: str, failures: list[str]) -> None:
    activity = _activity(manifest, activity_id)
    associated = activity["was_associated_with"]
    if associated.count(DATED) != 1 or PLACEHOLDER in associated:
        failures.append(f"{activity_id}: not associated with the dated agent alone")
    activity["was_associated_with"] = [PLACEHOLDER if a == DATED else a for a in associated]
    if not activity["description"].endswith(sentence):
        failures.append(f"{activity_id}: the description does not end with the added sentence")
    else:
        activity["description"] = activity["description"][: -len(sentence)]


def _pop_last(values: list[str], expected: str, what: str, failures: list[str]) -> None:
    if values[-1:] != [expected]:
        failures.append(f"{what} does not end with {expected}")
    else:
        values.pop()


def _undo_round2(round2: dict, failures: list[str]) -> None:
    (art,) = [a for a in round2["agents"] if a["agent_id"] == "agent:art"]
    if "acted_on_behalf_of" in art:
        failures.append("agent:art still names one person it acted for")
    art.update(ART_BEFORE)
    if set(art) != ART_KEYS:
        failures.append(f"agent:art has keys the previous record lacked: {set(art) - ART_KEYS}")
    dropped = set(release.dropped_ids())
    earlier = [
        a
        for a in round2["activities"]
        if "agent:art" in a.get("was_associated_with", []) and a["activity_id"] in dropped
    ]
    if len(earlier) != 1:
        failures.append("round 2 does not hold exactly one ART run that the release view drops")
    for activity, (now, before) in (
        *((a, EARLIER_RUN_ENDING) for a in earlier[:1]),
        (_activity(round2, "act:r2_art_590_run"), RUN_590_ENDING),
    ):
        if not activity["description"].endswith(now):
            failures.append(f"{activity['activity_id']}: the description does not end as stated")
        else:
            activity["description"] = activity["description"][: -len(now)] + before
    added = [e for e in round2["entities"] if e["entity_id"] in ART_590_FILES]
    if sorted(e["entity_id"] for e in added) != sorted(ART_590_FILES):
        failures.append("round 2 does not hold exactly the five #1847 entities")
    round2["entities"] = [e for e in round2["entities"] if e["entity_id"] not in ART_590_FILES]
    run = _activity(round2, "act:r2_art_590_run")
    _pop_last(run["used"], CONFIG, "act:r2_art_590_run's inputs", failures)
    _pop_last(run["generated"], STATE_RECORD, "act:r2_art_590_run's outputs", failures)
    frozen = run["nondeterminism"]["frozen_outputs"]
    _pop_last(frozen, STATE_RECORD, "act:r2_art_590_run's frozen outputs", failures)


def main() -> int:
    """Undo the stated edits in copies and compare digests."""
    built = dict(builder.build_all())
    failures: list[str] = []
    if _digest(built["campaign_index.yaml"]) != SEMANTIC_GOLDEN["campaign_index.yaml"]:
        failures.append("the campaign index changed")
    restored = {name: copy.deepcopy(built[name]) for name in PREVIOUS}

    round0 = restored["round0_manifest.yaml"]
    _undo_step(round0, "act:r0_mp_plus_design", R0_SENTENCE, failures)
    dated = [a for a in round0["agents"] if a["agent_id"] == DATED]
    if len(dated) != 1:
        failures.append("round 0 does not hold exactly one dated agent record")
    round0["agents"] = [a for a in round0["agents"] if a["agent_id"] != DATED]

    round1 = restored["round1_manifest.yaml"]
    _undo_step(round1, "act:r1_v13_agentic", V13_SENTENCE, failures)
    (agent,) = [a for a in round1["agents"] if a["agent_id"] == DATED]
    agent.update(AGENT_BEFORE)
    if set(agent) != AGENT_KEYS:
        failures.append(f"the dated agent's keys differ from before: {set(agent) ^ AGENT_KEYS}")

    _undo_round2(restored["round2_manifest.yaml"], failures)

    for name, previous in PREVIOUS.items():
        now, undone = _digest(built[name]), _digest(restored[name])
        print(f"{name}: now {now[:16]}  undone {undone[:16]}  previously {previous[:16]}")
        if undone != previous:
            failures.append(f"{name}: undoing the edits does not reproduce the previous digest")
        if now != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name}: the current digest is not the pinned one")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
