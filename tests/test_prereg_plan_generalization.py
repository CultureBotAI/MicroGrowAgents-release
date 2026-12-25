"""Additive plan generalization for separately registered follow-up cohorts.

A fault-only scope, a fault-only canary rule and a registered model-group execution
sequence let new cohorts reuse the shared launcher plan. Every existing
configuration must plan, gate and register exactly as before; the golden digests
below were computed at origin/main 7a363e3, before these edits (regression guard
for the frozen units-v1.1 and v2.2.8 accounts).
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "provenance/prereg"
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from run_program import (  # noqa: E402
    _trial_key,
    filter_plan,
    model_sequence,
    registered_canary,
    registered_phases,
    sequenced_plan,
    trial_blocker,
    trial_plan,
)

CODEX_UNITS = PREREG / "agentic_prereg_codex_units_v1_1.yaml"
CODEX_FAULT = PREREG / "agentic_prereg_codex_v2_2_8.yaml"

GOLDEN_PLANS = [
    ("agentic_prereg_codex_v2_2_8.yaml", "all", 210,
     "41aeb2dc3c5f7cfe31b09ae7b2650b6f8c520be38b95c199ffd6b4c509814f64"),
    ("agentic_prereg_codex_v2_2_8.yaml", "ladder", 40,
     "24cf7ee0f7a3eb46e8418a6097e1b24a73b0698959a24a2459d5f1d8589cf5c7"),
    ("agentic_prereg_codex_v2_2_8.yaml", "fault", 120,
     "ad1d2e3ffbaf0a260f3eb62acdfd47e3935030f8698873f6c2ffa05ef2f01656"),
    ("agentic_prereg_codex_v2_2_8.yaml", "historical", 50,
     "3fad826f08736dfa829b9dfa99d6639c177b5ea022f441e461ac3707eb1f9ca5"),
    ("agentic_prereg_codex_units_v1_1.yaml", "all", 40,
     "24cf7ee0f7a3eb46e8418a6097e1b24a73b0698959a24a2459d5f1d8589cf5c7"),
    ("agentic_prereg_codex_units_v1_1.yaml", "ladder", 40,
     "24cf7ee0f7a3eb46e8418a6097e1b24a73b0698959a24a2459d5f1d8589cf5c7"),
    ("agentic_prereg_codex_units_896_v1.yaml", "all", 40,
     "24cf7ee0f7a3eb46e8418a6097e1b24a73b0698959a24a2459d5f1d8589cf5c7"),
    ("agentic_prereg_v1.yaml", "all", 210,
     "f6f599d12b49c7c0ebfa6d815db72751d39ee31e1a6d127214d623480c130ece"),
]
EXISTING = ["agentic_prereg_codex_v2_2_8.yaml", "agentic_prereg_codex_units_v1_1.yaml",
            "agentic_prereg_codex_units_896_v1.yaml", "agentic_prereg_v1.yaml"]


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def plan_digest(plan: list[dict]) -> str:
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def fault_only(config: dict | None = None) -> dict:
    """A synthetic fault-only scope over the unchanged v2.2.8 fixture."""
    config = copy.deepcopy(config or load(CODEX_FAULT))
    config["registered_phases"] = ["fault"]
    config["fault_only_canary"] = {"rule": "first_fault_replicate_0_per_arm",
                                   "counts_toward_N": True}
    return config


@pytest.mark.parametrize("name, phase, count, digest", GOLDEN_PLANS)
def test_existing_trial_plans_are_byte_identical(name, phase, count, digest):
    config = load(PREREG / name)
    plan = trial_plan(config, phase)
    assert len(plan) == count
    assert plan_digest(plan) == digest
    assert model_sequence(config) is None
    assert sequenced_plan(config, phase) == plan


@pytest.mark.parametrize("name", EXISTING)
def test_existing_configs_keep_the_default_canary_rule(name):
    config = load(PREREG / name)
    for trial in trial_plan(config, "all"):
        assert registered_canary(config, trial) is None


def test_default_fault_gate_still_requires_the_ladder_canary():
    config = load(CODEX_FAULT)
    fault = next(t for t in trial_plan(config, "fault") if t["arm"] == "L2" and t["replicate"] == 0)
    ladder = {"phase": "ladder", "arm": "L2", "model_group": "primary", "replicate": 0}
    assert "canary" in trial_blocker(fault, [], 1, False)
    assert "canary" in trial_blocker({**fault, "replicate": 1}, [{**fault, "status": "VALID"}], 1, False)
    assert trial_blocker(fault, [{**ladder, "status": "VALID"}], 1, False) is None
    assert trial_blocker(fault, [{**ladder, "status": "VALID"}], 1, False, canary=None) is None


def test_fault_only_scope_plans_exactly_the_unchanged_fault_slots():
    config = fault_only()
    assert registered_phases(config) == ("fault",)
    plan = trial_plan(config, "all")
    assert Counter(t["phase"] for t in plan) == {"fault": 120}
    assert plan == trial_plan(config, "fault") == trial_plan(load(CODEX_FAULT), "fault")
    for phase in ("ladder", "historical"):
        with pytest.raises(ValueError, match="outside the registered"):
            trial_plan(config, phase)


@pytest.mark.parametrize("phases", [[], ["historical"], ["fault", "ladder"], ["fault", "fault"],
                                  ["ladder", "historical"], "fault", None])
def test_other_partial_scopes_are_still_rejected(phases):
    with pytest.raises(ValueError, match="registered_phases"):
        registered_phases({**load(CODEX_FAULT), "registered_phases": phases})


def test_fault_only_canary_is_the_first_fault_replicate_zero_per_arm():
    config = fault_only()
    plan = trial_plan(config, "all")
    firsts: dict[str, dict] = {}
    for trial in plan:
        firsts.setdefault(trial["arm"], trial)
    for trial in plan:
        assert registered_canary(config, trial) == firsts[trial["arm"]]
    assert all(row["replicate"] == 0 for row in firsts.values())
    canary = firsts["L2"]
    gate = registered_canary(config, canary)
    assert trial_blocker(canary, [], 1, False, canary=gate) is None
    others = [t for t in plan if t["arm"] == "L2" and t != canary]
    for trial in (others[0], next(t for t in others if t["replicate"] > 0)):
        assert "canary" in trial_blocker(trial, [], 1, False, canary=gate)
        assert "canary" in trial_blocker(trial, [{**canary, "status": "BLOCKED_SERVICE"}], 1,
                                         False, canary=gate)
        assert trial_blocker(trial, [{**canary, "status": "VALID"}], 1, False, canary=gate) is None
    assert "terminal" in trial_blocker(canary, [{**canary, "status": "TIMEOUT"}], 1, False,
                                       canary=gate)
    assert "retry" in trial_blocker(canary, [{**canary, "status": "INVALID_OUTPUT"}] * 2, 1,
                                    False, canary=gate)


def test_fault_only_scope_without_the_registered_rule_fails_closed():
    config = fault_only()
    config.pop("fault_only_canary")
    with pytest.raises(ValueError, match="canary"):
        registered_canary(config, trial_plan(config, "all")[0])
    config["fault_only_canary"] = {"rule": "first_fault_replicate_0_per_arm",
                                   "counts_toward_N": False}
    with pytest.raises(ValueError, match="canary"):
        registered_canary(config, trial_plan(config, "all")[0])


def test_a_canary_for_another_slot_family_is_rejected():
    plan = trial_plan(fault_only(), "all")
    l2 = next(t for t in plan if t["arm"] == "L2")
    l3 = next(t for t in plan if t["arm"] == "L3")
    with pytest.raises(ValueError, match="canary"):
        trial_blocker(l3, [], 1, False, True, canary=l2)


def test_filter_plan_preserves_the_seeded_order():
    plan = trial_plan(load(CODEX_UNITS), "all")
    assert filter_plan(plan) == plan
    assert filter_plan(plan, model_group="primary") == [
        t for t in plan if t["model_group"] == "primary"]
    assert filter_plan(plan, arm="L3", model_group="secondary") == [
        t for t in plan if t["arm"] == "L3" and t["model_group"] == "secondary"]


def test_registered_sequence_runs_whole_model_blocks_in_seeded_order():
    config = copy.deepcopy(load(CODEX_UNITS))
    config["execution_sequence"] = {"blocks": [
        {"cohort": config["prereg_id"], "model_group": "secondary", "model": "gpt-5.6-sol"},
        {"cohort": "another-cohort", "model_group": "primary", "model": "unrelated"},
        {"cohort": config["prereg_id"], "model_group": "primary", "model": "gpt-6-astra"},
    ]}
    plan = trial_plan(config, "all")
    assert model_sequence(config) == ("secondary", "primary")
    assert sequenced_plan(config, "all") == (filter_plan(plan, model_group="secondary")
                                             + filter_plan(plan, model_group="primary"))
    assert {_trial_key(t) for t in sequenced_plan(config, "all")} == {_trial_key(t) for t in plan}


@pytest.mark.parametrize("mutate", [
    lambda blocks: blocks.pop(),
    lambda blocks: blocks.append(dict(blocks[0])),
    lambda blocks: blocks[0].update(model="gpt-6-astra"),
])
def test_a_sequence_that_does_not_name_each_group_once_is_rejected(mutate):
    config = copy.deepcopy(load(CODEX_UNITS))
    blocks = [
        {"cohort": config["prereg_id"], "model_group": "secondary", "model": "gpt-5.6-sol"},
        {"cohort": config["prereg_id"], "model_group": "primary", "model": "gpt-6-astra"},
    ]
    mutate(blocks)
    config["execution_sequence"] = {"blocks": blocks}
    with pytest.raises(ValueError, match="sequence"):
        sequenced_plan(config, "all")


def test_registration_groups_for_existing_configs_are_unchanged():
    import register_program

    full = load(CODEX_FAULT)
    groups, definitions = register_program.program_groups(full, [])
    keys = [key for key, _ in groups]
    assert keys[:5] == ["ladder_L0", "ladder_L1", "ladder_L2", "ladder_L3", "fault_trials"]
    assert keys[5:] == [row["key"] for row in definitions] and len(definitions) == 5
    ladder = load(CODEX_UNITS)
    assert [key for key, _ in register_program.program_groups(ladder, [])[0]] == [
        "ladder_L0", "ladder_L1", "ladder_L2", "ladder_L3"]
    assert register_program.program_identifier(full, "act", "x") == "act:agentic_x"
    assert register_program.program_identifier(ladder, "ent", "y") == "ent:agentic_units_896_v1_1_y"
    with pytest.raises(ValueError, match="namespace"):
        register_program.program_identifier({**ladder, "provenance_namespace": "agentic"}, "act", "x")


def test_fault_only_registration_has_only_fault_groups_and_a_distinct_namespace():
    import register_program

    config = {**fault_only(), "provenance_namespace": "synthetic_fault_only"}
    run = {"phase": "fault", "arm": "L2", "run_id": "synthetic-grouping-fixture"}
    groups, definitions = register_program.program_groups(config, [run])
    assert groups == [("fault_trials", [run])] and definitions == []
    with pytest.raises(ValueError, match="outside the registered"):
        register_program.program_groups(config, [{**run, "phase": "ladder"}])
    assert register_program.program_identifier(config, "act", "f") == "act:synthetic_fault_only_f"
    with pytest.raises(ValueError, match="namespace"):
        register_program.program_identifier(fault_only(), "act", "f")
