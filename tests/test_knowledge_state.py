"""Tests for the per-round knowledge-state builder (#12).

OpenScientist's knowledge-state pattern at DBTL-round granularity: each round
emits a machine-readable record of what it established (frozen boundary
outputs), what stayed open (the round's OPEN gaps), and what it hands to the
next round. Complements the per-session provenance manifests — this is the
round-to-round hand-off view, derived from them rather than curated by hand
(a hand-curated state file would drift exactly like the counts #391/#428
gated)."""

import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_knowledge_state import build_round_state  # noqa: E402


def _fixture(tmp_path):
    manifest = {
        "manifest_id": "prov:round1",
        "round_id": "DBTL1",
        "activities": [
            {"activity_id": "act:a", "determinism": "DETERMINISTIC"},
            {"activity_id": "act:b", "determinism": "NONDETERMINISTIC_COMPUTATIONAL",
             "generated_entities": ["ent:frozen1"]},
        ],
        "entities": [
            {"entity_id": "ent:frozen1", "label": "pareto frontier",
             "sha256": "ab" * 32, "path": "outputs/x/pareto.csv"},
            {"entity_id": "ent:loose", "label": "no checksum"},
        ],
    }
    mpath = tmp_path / "round1_manifest.yaml"
    mpath.write_text(yaml.safe_dump(manifest))

    gaps_dir = tmp_path / "gaps"
    gaps_dir.mkdir()
    (gaps_dir / "g_open.yaml").write_text(yaml.safe_dump({
        "gap_id": "gap:open_q", "status": "OPEN", "severity": "MAJOR",
        "description": "unknown calibration",
        "remediation": "measure it in round 2",
    }))
    (gaps_dir / "g_closed.yaml").write_text(yaml.safe_dump({
        "gap_id": "gap:done", "status": "CLOSED", "severity": "MINOR",
        "description": "was resolved",
    }))
    # the real membership files are bare ordered lists (provenance/rounds/)
    (tmp_path / "round1_gaps.yaml").write_text(yaml.safe_dump(
        ["gap:open_q", "gap:done"]))
    return mpath, gaps_dir, tmp_path / "round1_gaps.yaml"


def test_state_carries_established_open_and_deferred(tmp_path):
    mpath, gaps_dir, membership = _fixture(tmp_path)
    state = build_round_state(mpath, gaps_dir, membership, round_number=1)

    assert state["round"] == 1
    assert state["derived_from"]["manifest"] == "prov:round1"

    established = {e["entity_id"] for e in state["established"]}
    assert established == {"ent:frozen1"}, "only checksummed outputs are established facts"

    open_qs = {g["gap_id"] for g in state["open_questions"]}
    assert open_qs == {"gap:open_q"}, "CLOSED gaps are not open questions"

    deferred = {g["gap_id"] for g in state["deferred_to_next_round"]}
    assert deferred == {"gap:open_q"}, "remediation names round 2 -> deferred"

    handoff = state["handoff"]
    assert handoff["to_round"] == 2
    assert handoff["open_gap_ids"] == ["gap:open_q"]


def test_state_is_json_serializable_and_deterministic(tmp_path):
    mpath, gaps_dir, membership = _fixture(tmp_path)
    a = json.dumps(build_round_state(mpath, gaps_dir, membership, 1), sort_keys=True)
    b = json.dumps(build_round_state(mpath, gaps_dir, membership, 1), sort_keys=True)
    assert a == b
