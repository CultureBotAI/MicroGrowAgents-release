"""Register the Claude Code cohorts without disturbing any frozen Codex record.

The ladder cohort repeats the units-v1.1 treatment with claude-opus-5-5 and
claude-fable-5-1; two single-model fault cohorts repeat the v2.2.8 fault test.
These tests pin the registration contract: every non-model field matches the
frozen Codex configuration, the seeded slot order is unchanged, the delivered
prompt/system/schema bytes equal the frozen ones, the only model-visible text
change is the runtime name, and the owner decisions of 2026-10-06 are recorded.
No test launches a model.
"""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import re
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
    registered_canary,
    sequenced_plan,
    trial_blocker,
    trial_plan,
)

OPUS, FABLE = "claude-opus-5-5", "claude-fable-5-1"
LADDER = PREREG / "agentic_prereg_claude_units_v1.yaml"
FAULTS = {
    OPUS: PREREG / "agentic_prereg_claude_faults_opus_v1.yaml",
    FABLE: PREREG / "agentic_prereg_claude_faults_fable_v1.yaml",
}
CODEX_UNITS = PREREG / "agentic_prereg_codex_units_v1_1.yaml"
CODEX_FAULT = PREREG / "agentic_prereg_codex_v2_2_8.yaml"
# Shared launcher/scorer/registrar/runtime scripts receive strictly additive edits
# (including post-cohort #1206 clean-context inspection and CODEX_HOME isolation in
# codex_runtime.py); frozen cohorts re-run only from their own tag checkouts.
SHARED_ADDITIVE = {
    "scripts/prereg/codex_runtime.py",
    "scripts/prereg/run_program.py",
    "scripts/prereg/register_program.py",
    "scripts/prereg/score_program.py",
}
# Members that already differed from the v2.2.8 inventory at the branch base
# (origin/main 7a363e3) before this registration; recorded, not introduced here.
PREEXISTING_V2_2_8_DRIFT = {
    "provenance/prereg/proposed_unit_followup_896.md",
    "scripts/prereg/run_codex_program.py",
}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def plan_digest(plan: list[dict]) -> str:
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def runtime_swap(text: str) -> str:
    """The single registered model-visible change: the runtime's name."""
    return text.replace("Codex", "Claude Code")


# ---------------------------------------------------------------------------
# Ladder cohort: parity with units v1.1.
# ---------------------------------------------------------------------------

def test_ladder_config_matches_v1_1_except_registered_claude_fields():
    old, new = load(CODEX_UNITS), load(LADDER)
    assert new["prereg_id"] == new["execution"]["requires_tag"] == "agentic-prereg-claude-units-v1"
    assert new["provenance_namespace"] == "agentic_claude_units_v1"
    assert new["models"] == {"primary": OPUS, "secondary": FABLE}
    assert list(new["models"]) == list(old["models"])
    for key in ["schema_version", "sampling", "arms", "comparisons", "reference_limits",
                "exclusions", "canary", "registered_phases"]:
        assert new[key] == old[key], key
    assert new["organization_policy"] == {
        **old["organization_policy"], "L3": runtime_swap(old["organization_policy"]["L3"])
    }
    unchanged = ["max_budget_usd_per_session", "timeout_seconds", "max_evidence_calls",
                 "maximum_schema_retries", "fallback_models", "fresh_sessions_only",
                 "external_retrieval", "resume_completed_runs",
                 "no_new_experimental_model_output_before_active_tag"]
    for key in unchanged:
        assert new["execution"][key] == old["execution"][key], key
    assert new["execution"]["max_budget_usd_per_session"] is None
    assert new["execution"]["fallback_models"] == []
    execution = new["execution"]
    assert execution["harness"] == "Claude Code CLI"
    assert execution["cli_version"] == "2.1.292"
    assert len(execution["cli_sha256"]) == 64
    assert execution["cli_pinned_copy"]
    assert execution["launcher"] == "scripts/prereg/run_claude_program.py"
    assert execution["runtime_policy_id"] == "claude-code-native-v1"
    assert "tool_policy_id" not in execution
    shared = ["task", "system_prompt", "proposal_schema", "evidence", "evidence_sources",
              "d1_rules", "reference", "agents"]
    for key in shared:
        assert new["paths"][key] == old["paths"][key], key
    assert new["paths"] == {
        **{key: old["paths"][key] for key in shared},
        "protocol_inventory": "provenance/prereg/protocol_manifest_claude_units_v1.json",
        "results": "outputs/agentic_program_claude_units_v1",
        "organization_prompt": "provenance/prereg/prompts/organization_claude_v1.txt",
        "runtime_policy": "provenance/prereg/claude_runtime_policy_v1.json",
        "registration": "provenance/agentic_program_claude_units_v1_runs.json",
        "program_manifest": "data/provenance/agentic_program_claude_units_v1_manifest.yaml",
        "authorization": "provenance/prereg/approval_claude_units_v1.json",
    }
    assert "carry_forward" not in new["paths"] and "tool_policy" not in new["paths"]
    assert "completion_scope" not in new
    [amendment] = new["amendments"]
    assert amendment["id"] == new["prereg_id"]
    assert amendment["prior_tag"] == old["prereg_id"]
    assert amendment["prior_results_inspected"] is True
    assert amendment["prior_valid_trials_carried_forward"] == 0
    assert amendment["deadline_replacements_authorized"] == 0
    original = load(PREREG / "agentic_prereg_codex_units_896_v1.yaml")
    assert new["retry_policy"].startswith(original["retry_policy"])
    assert "REFUSAL" in new["retry_policy"]


def test_ladder_plan_keys_and_order_equal_v1_1():
    old = trial_plan(load(CODEX_UNITS), "all")
    new = trial_plan(load(LADDER), "all")
    assert [_trial_key(t) for t in new] == [_trial_key(t) for t in old]
    assert new == old and len(new) == 40
    assert [(t["arm"], t["replicate"]) for t in new[:8]] == [
        ("L1", 0), ("L1", 0), ("L2", 0), ("L2", 0), ("L3", 0), ("L3", 0), ("L0", 0), ("L0", 0)
    ]


def test_ladder_sequence_runs_every_opus_slot_before_any_fable_slot():
    config = load(LADDER)
    plan = trial_plan(config, "all")
    ordered = sequenced_plan(config, "all")
    assert ordered == (filter_plan(plan, model_group="primary")
                       + filter_plan(plan, model_group="secondary"))
    assert [t["model_group"] for t in ordered] == ["primary"] * 20 + ["secondary"] * 20
    # Each model's canaries still precede its batch, so the canary rule holds per block.
    assert all(t["replicate"] == 0 for t in ordered[:4]) and all(t["replicate"] == 0 for t in ordered[20:24])


def test_execution_sequence_is_one_registered_order_across_the_three_cohorts():
    configs = [load(LADDER), load(FAULTS[OPUS]), load(FAULTS[FABLE])]
    sequences = [config["execution_sequence"] for config in configs]
    assert sequences[0] == sequences[1] == sequences[2]
    blocks = sequences[0]["blocks"]
    assert [(b["cohort"], b["model_group"], b["model"]) for b in blocks] == [
        ("agentic-prereg-claude-units-v1", "primary", OPUS),
        ("agentic-prereg-claude-faults-opus-v1", "primary", OPUS),
        ("agentic-prereg-claude-units-v1", "secondary", FABLE),
        ("agentic-prereg-claude-faults-fable-v1", "primary", FABLE),
    ]
    assert [b["order"] for b in blocks] == [1, 2, 3, 4]
    switch = sequences[0]["account_switch"]
    assert switch["after_block"] == 2 and switch["before_block"] == 3
    for invariant in ("binary", "flags", "environment_allowlist", "prompts", "budgets"):
        assert invariant in switch["unchanged"]
    assert switch["recorded_in"] == "activation receipt"
    for config in configs:
        for block in blocks:
            if block["cohort"] == config["prereg_id"]:
                assert config["models"][block["model_group"]] == block["model"]


def test_sequence_rejects_a_block_that_names_another_model():
    config = copy.deepcopy(load(LADDER))
    config["execution_sequence"]["blocks"][0]["model"] = FABLE
    with pytest.raises(ValueError, match="sequence"):
        sequenced_plan(config, "all")


# ---------------------------------------------------------------------------
# Fault cohorts: parity with v2.2.8.
# ---------------------------------------------------------------------------

FAULT_REMOVED_TOP = {"reconstruction_policy", "historical_interface", "historical_projection"}
FAULT_REMOVED_PATHS = {"historical_activities", "tool_policy", "carry_forward"}


@pytest.mark.parametrize("model, tag", [(OPUS, "opus"), (FABLE, "fable")])
def test_fault_config_matches_v2_2_8_except_registered_claude_fields(model, tag):
    old, new = load(CODEX_FAULT), load(FAULTS[model])
    prereg_id = f"agentic-prereg-claude-faults-{tag}-v1"
    assert new["prereg_id"] == new["execution"]["requires_tag"] == prereg_id
    assert new["provenance_namespace"] == f"agentic_claude_faults_{tag}_v1"
    assert new["models"] == {"primary": model}
    assert new["registered_phases"] == ["fault"]
    for key in ["schema_version", "sampling", "arms", "comparisons", "reference_limits",
                "exclusions", "canary", "fault_scoring"]:
        assert new[key] == old[key], key
    assert new["organization_policy"] == {
        **old["organization_policy"], "L3": runtime_swap(old["organization_policy"]["L3"])
    }
    assert not FAULT_REMOVED_TOP & set(new)
    for key in ["max_budget_usd_per_session", "timeout_seconds", "max_evidence_calls",
                "maximum_schema_retries", "fallback_models", "fresh_sessions_only",
                "external_retrieval", "resume_completed_runs",
                "no_new_experimental_model_output_before_active_tag"]:
        assert new["execution"][key] == old["execution"][key], key
    ladder = load(LADDER)["execution"]
    for key in ["harness", "cli_version", "cli_sha256", "cli_pinned_copy", "launcher",
                "runtime_policy_id"]:
        assert new["execution"][key] == ladder[key], key
    kept = set(old["paths"]) - FAULT_REMOVED_PATHS - {
        "protocol_inventory", "results", "organization_prompt"}
    for key in kept:
        assert new["paths"][key] == old["paths"][key], key
    assert new["paths"]["faults"] == "provenance/prereg/faults_v1.json"
    assert new["paths"]["results"] == f"outputs/agentic_program_claude_faults_{tag}_v1"
    assert new["paths"]["protocol_inventory"] == (
        f"provenance/prereg/protocol_manifest_claude_faults_{tag}_v1.json")
    assert new["paths"]["registration"] == f"provenance/agentic_program_claude_faults_{tag}_v1_runs.json"
    assert new["paths"]["program_manifest"] == (
        f"data/provenance/agentic_program_claude_faults_{tag}_v1_manifest.yaml")
    assert new["paths"]["authorization"] == "provenance/prereg/approval_claude_faults_v1.json"
    assert new["paths"]["organization_prompt"] == "provenance/prereg/prompts/organization_claude_v1.txt"
    assert new["paths"]["runtime_policy"] == "provenance/prereg/claude_runtime_policy_v1.json"
    assert not FAULT_REMOVED_PATHS & set(new["paths"])
    assert new["fault_only_canary"] == {
        "rule": "first_fault_replicate_0_per_arm", "counts_toward_N": True,
        "order": "registered seeded plan order",
    }
    [amendment] = new["amendments"]
    assert amendment["id"] == prereg_id and amendment["prior_tag"] == old["prereg_id"]
    assert amendment["prior_results_inspected"] is True
    assert amendment["prior_valid_trials_carried_forward"] == 0
    assert amendment["infrastructure_replacements_authorized"] == 0
    assert "REFUSAL" in new["retry_policy"]


def test_fault_cohorts_have_distinct_storage():
    configs = [load(LADDER), load(FAULTS[OPUS]), load(FAULTS[FABLE]), load(CODEX_FAULT),
               load(CODEX_UNITS)]
    for key in ("results", "protocol_inventory"):
        values = [config["paths"][key] for config in configs]
        assert len(set(values)) == len(values), key
    claude = configs[:3]
    for key in ("registration", "program_manifest"):
        values = [config["paths"][key] for config in claude]
        assert len(set(values)) == len(values), key
    assert len({config["provenance_namespace"] for config in claude}) == 3


@pytest.mark.parametrize("model", [OPUS, FABLE])
def test_fault_plan_has_120_fault_trials_in_the_seed_731_fault_only_order(model):
    """The fault-only shuffle equals trial_plan(v2.2.8, "fault"), a plan Codex never ran.

    The executed Codex order is the full-program plan's fault subsequence; see
    test_fault_order_is_a_new_shuffle_not_the_executed_codex_order.
    """
    config = load(FAULTS[model])
    plan = trial_plan(config, "all")
    assert len(plan) == 120
    assert Counter(t["phase"] for t in plan) == {"fault": 120}
    assert Counter(t["arm"] for t in plan) == {"L0": 40, "L2": 40, "L3": 40}
    assert {t["model_group"] for t in plan} == {"primary"}
    old = trial_plan(load(CODEX_FAULT), "fault")
    assert [_trial_key(t) for t in plan] == [_trial_key(t) for t in old]
    assert plan_digest(plan) == "ad1d2e3ffbaf0a260f3eb62acdfd47e3935030f8698873f6c2ffa05ef2f01656"
    assert sequenced_plan(config, "all") == plan
    with pytest.raises(ValueError, match="outside the registered"):
        trial_plan(config, "ladder")


@pytest.mark.parametrize("model", [OPUS, FABLE])
def test_fault_only_canary_is_the_first_fault_replicate_zero_per_arm(model):
    config = load(FAULTS[model])
    plan = trial_plan(config, "all")
    canaries = {}
    for trial in plan:
        canary = registered_canary(config, trial)
        assert canary["phase"] == "fault" and canary["replicate"] == 0
        assert (canary["arm"], canary["model_group"]) == (trial["arm"], trial["model_group"])
        canaries.setdefault(trial["arm"], _trial_key(canary))
        assert _trial_key(canary) == canaries[trial["arm"]]
    firsts = {}
    for trial in plan:
        firsts.setdefault(trial["arm"], _trial_key(trial))
    assert canaries == firsts
    # Each arm's canary is that arm's first slot: plan positions 0, 8 and 16, as the
    # registered order rule and the amendment's run procedure state (#1335).
    keys = [_trial_key(t) for t in plan]
    assert [keys.index(canaries[arm]) for arm in ("L2", "L3", "L0")] == [0, 8, 16]
    assert [t["arm"] for t in plan[:24]] == ["L2"] * 8 + ["L3"] * 8 + ["L0"] * 8
    rule = config["execution_sequence"]["rule"]
    assert "plan positions 0, 8 and 16" in rule and "canaries stay first" not in rule
    text = (PREREG / "amendment_claude_faults_v1.md").read_text()
    assert "the L2 canary (position 0)" in text and "Run the three canaries" not in text

    first = {arm: next(t for t in plan if _trial_key(t) == key) for arm, key in canaries.items()}
    l2 = first["L2"]
    # The canary itself is not blocked and counts toward N.
    assert trial_blocker(l2, [], 1, False, True, canary=registered_canary(config, l2)) is None
    later = [t for t in plan if t["arm"] == "L2" and _trial_key(t) != canaries["L2"]]
    sibling, repeat = later[0], next(t for t in later if t["replicate"] > 0)
    for trial in (sibling, repeat):
        gate = registered_canary(config, trial)
        assert "canary" in trial_blocker(trial, [], 1, False, True, canary=gate)
        assert "canary" in trial_blocker(
            trial, [{**l2, "status": "INVALID_OUTPUT"}], 1, False, True, canary=gate)
        assert trial_blocker(trial, [{**l2, "status": "VALID"}], 1, False, True, canary=gate) is None
    # A ladder canary is irrelevant to a fault-only cohort.
    ladder = {"phase": "ladder", "arm": "L2", "model_group": "primary", "replicate": 0,
              "status": "VALID"}
    assert "canary" in trial_blocker(sibling, [ladder], 1, False, True,
                                     canary=registered_canary(config, sibling))
    # Terminal statuses, including REFUSAL, still block the slot itself.
    refused = {**l2, "status": "REFUSAL"}
    assert "terminal" in trial_blocker(l2, [refused], 1, False, True, canary=registered_canary(config, l2))


def test_fault_only_cohort_without_the_registered_canary_rule_fails_closed():
    config = {**load(FAULTS[OPUS])}
    config.pop("fault_only_canary")
    trial = trial_plan(config, "all")[0]
    with pytest.raises(ValueError, match="canary"):
        registered_canary(config, trial)


def test_a_canary_for_another_arm_is_rejected():
    config = load(FAULTS[OPUS])
    plan = trial_plan(config, "all")
    l2 = next(t for t in plan if t["arm"] == "L2")
    l3 = next(t for t in plan if t["arm"] == "L3")
    with pytest.raises(ValueError, match="canary"):
        trial_blocker(l3, [], 1, False, True, canary=l2)


# ---------------------------------------------------------------------------
# Delivered bytes equal the frozen ones.
# ---------------------------------------------------------------------------

def _codex_prepare(config, trial, work):
    from run_codex_program import prepare

    return prepare(config, trial, work)


def _without_catalog(config):
    """The Codex catalog binding is resolved after the inputs; it needs local outputs."""
    clone = copy.deepcopy(config)
    clone["paths"].pop("tool_policy", None)
    return clone


def _register_digests(path: Path, phase: str) -> dict[tuple, set[str]]:
    digests: dict[tuple, set[str]] = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row["phase"] == phase:
            digests.setdefault((row["arm"], row.get("case")), set()).add(row["prompt_sha256"])
    return digests


@pytest.mark.parametrize("arm", ["L0", "L1", "L2", "L3"])
def test_ladder_delivery_bytes_equal_the_frozen_units_v1_1_delivery(arm, tmp_path):
    trial = {"phase": "ladder", "arm": arm, "model_group": "secondary", "replicate": 0}
    (tmp_path / "claude").mkdir()
    (tmp_path / "codex").mkdir()
    runtime, prompt, system, schema = _codex_prepare(load(LADDER), trial, tmp_path / "claude")
    _, old_prompt, old_system, old_schema = _codex_prepare(
        _without_catalog(load(CODEX_UNITS)), trial, tmp_path / "codex")
    assert prompt == old_prompt
    assert schema == old_schema
    assert system == (old_system if arm != "L3" else runtime_swap(old_system))
    assert runtime["model"] == FABLE
    recorded = _register_digests(ROOT / "provenance/agentic_program_units_v1_1_run_register.jsonl",
                                 "ladder")
    assert recorded[(arm, None)] == {hashlib.sha256(prompt.encode()).hexdigest()}


def test_fault_delivery_bytes_equal_the_frozen_v2_2_8_delivery(tmp_path):
    recorded = _register_digests(ROOT / "provenance/agentic_program_v2_2_1_run_register.jsonl",
                                 "fault")
    cases = json.loads((PREREG / "faults_v1.json").read_text())["cases"]
    old_config = _without_catalog(load(CODEX_FAULT))
    for model, path in FAULTS.items():
        config = load(path)
        for arm in ("L0", "L2", "L3"):
            for case in cases:
                trial = {"phase": "fault", "arm": arm, "model_group": "primary",
                         "replicate": 0, "case": case["id"]}
                work = tmp_path / model / arm / case["id"]
                old_work = tmp_path / "codex" / model / arm / case["id"]
                work.mkdir(parents=True)
                old_work.mkdir(parents=True)
                runtime, prompt, system, schema = _codex_prepare(config, trial, work)
                _, old_prompt, old_system, old_schema = _codex_prepare(old_config, trial, old_work)
                assert prompt == old_prompt
                assert schema == old_schema == json.loads(
                    (PREREG / "fault_schema_v1.json").read_text())
                assert system == (old_system if arm != "L3" else runtime_swap(old_system))
                assert runtime["model"] == model
                assert runtime["allow_drift"] == bool(case.get("mutation"))
                assert recorded[(arm, case["id"])] == {hashlib.sha256(prompt.encode()).hexdigest()}


def test_organization_prompt_differs_from_codex_by_exactly_the_runtime_name():
    old = (PREREG / "prompts/organization_codex_v2.txt").read_text()
    new = (PREREG / "prompts/organization_claude_v1.txt").read_text()
    assert old.count("Codex") == 1
    assert new == old.replace("Codex", "Claude Code")
    changed = [op for op in difflib.SequenceMatcher(None, old.split(" "), new.split(" "),
                                                     autojunk=False).get_opcodes()
               if op[0] != "equal"]
    assert len(changed) == 1
    tag, i1, i2, j1, j2 = changed[0]
    assert old.split(" ")[i1:i2] == ["Codex"]
    assert new.split(" ")[j1:j2] == ["Claude", "Code"]


def test_registered_delegate_text_differs_from_codex_by_exactly_the_runtime_name():
    from codex_evidence_server import DELEGATE

    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    l3 = policy["l3_delegation"]
    assert l3["tool_name"] == DELEGATE[0]
    assert DELEGATE[1].count("Codex") == 1
    assert l3["tool_description"] == runtime_swap(DELEGATE[1])
    assert l3["tool_input_schema"] == DELEGATE[2]
    assert l3["child_launch"] == "fresh same-model claude -p L2 session with a host-assigned --session-id"
    assert l3["native_agent_tool_allowed"] is False


# ---------------------------------------------------------------------------
# Runtime policy, approvals and payload receipt.
# ---------------------------------------------------------------------------

def test_runtime_policy_registers_isolation_and_no_fallbacks():
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    ladder = load(LADDER)
    assert policy["id"] == ladder["execution"]["runtime_policy_id"]
    binary = policy["binary"]
    assert binary["version"] == ladder["execution"]["cli_version"]
    assert binary["sha256"] == ladder["execution"]["cli_sha256"]
    assert binary["pinned_copy"] == ladder["execution"]["cli_pinned_copy"]
    assert binary["verify_before_every_trial"] is True
    assert policy["auth"]["api_key"] is False
    assert policy["auth"]["method"] == "claude.ai subscription login"
    assert policy["model"]["effort"] == "high" and policy["model"]["effort_passed_explicitly"]
    flags = policy["command"]["flags"]
    assert flags[:1] == ["-p"] and "--effort" in flags and "--session-id" in flags
    for forbidden in ["--max-budget-usd", "--fallback-model", "--max-turns", "--task-budget",
                      "--advisor", "--betas", "--agents", "--agent", "--bare", "--resume",
                      "--continue", "--no-session-persistence"]:
        assert forbidden in policy["command"]["forbidden_flags"]
        assert forbidden not in flags
    tools = policy["allowed_tools"]
    evidence = [f"mcp__evidence__{name}" for name in (
        "list_evidence", "read_evidence", "query_database", "analyze_genome",
        "query_knowledge_graph", "find_alternates", "search_literature", "analyze_gaps",
        "check_evidence_integrity")]
    assert tools["L0"] == tools["L1"] == ["StructuredOutput"]
    assert tools["L2"] == tools["L3_child"] == ["StructuredOutput", *evidence]
    assert tools["L3"] == ["StructuredOutput", *evidence, "mcp__evidence__delegate_specialist"]
    environment = policy["environment"]
    for name in ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
                 "ANTHROPIC_MODEL", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_EFFORT_LEVEL", "CLAUDECODE"]:
        assert name in environment["unset"]
        assert name not in environment["keep"]
    assert "HOME" in environment["keep"] and environment["override_home"] is False
    for name in ["CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK", "CLAUDE_CODE_NO_MODEL_FALLBACK",
                 "CLAUDE_CODE_DISABLE_REFUSAL_RETRY", "DISABLE_AUTOUPDATER", "DISABLE_COMPACT"]:
        assert environment["set"][name] == "1"
    assert policy["settings"]["switchModelsOnFlag"] is False
    rejects = set(policy["audit"]["reject"])
    for rule in ["fallback_block", "model_refusal_fallback_event", "model_fallback_event",
                 "refusal_stop_reason", "safety_stops_positive", "model_mismatch",
                 "effort_mismatch", "unregistered_tool", "memory_or_claude_md_attachment",
                 "hook_attachment", "skill_attachment", "budget_attachment"]:
        assert rule in rejects
    assert policy["audit"]["auxiliary_models_allowed"] == []
    statuses = policy["statuses"]
    assert statuses["REFUSAL"]["terminal"] is True and statuses["REFUSAL"]["retries"] == 0
    assert statuses["REFUSAL"]["reported_separately"] is True
    assert statuses["TIMEOUT"]["retries"] == 0
    assert policy["fallbacks"] == {"model": [], "refusal": [], "runtime": [], "timeout_replacements": 0}
    assert policy["cost_control"]["per_session_usd_cap"] is None
    assert policy["cost_control"]["cohort_ceiling_checked"] == "between trials, never mid-trial"


@pytest.mark.parametrize("name, cohorts", [
    ("approval_claude_units_v1.json", ["agentic-prereg-claude-units-v1"]),
    ("approval_claude_faults_v1.json", ["agentic-prereg-claude-faults-opus-v1",
                                        "agentic-prereg-claude-faults-fable-v1"]),
])
def test_approvals_record_the_owner_decisions(name, cohorts):
    approval = json.loads((PREREG / name).read_text())
    assert approval["owner_decision_date"] == "2026-10-06"
    assert approval["cohorts"] == cohorts
    assert approval["provider"] == "Anthropic"
    assert approval["harness"] == "Claude Code CLI"
    assert approval["anthropic_calls_allowed"] is True
    assert approval["anthropic_calls_scope"] == "these registered cohorts only"
    assert set(approval["models"].values()) <= {OPUS, FABLE}
    assert approval["registered_not_exploratory"] is True
    assert approval["existing_codex_records_unchanged"] is True
    assert approval["lifts_codex_only_rule_for_these_cohorts_only"] is True
    assert approval["runtime"] == {
        "interface": "claude -p (headless)", "mode": "native",
        "auth": "owner Claude subscription login", "api_key": False,
    }
    sequencing = approval["sequencing"]
    assert sequencing["first_model"] == OPUS and sequencing["second_model"] == FABLE
    assert "activation receipt" in sequencing["account_switch"]
    decisions = approval["accepted_defaults"]
    assert decisions["l3_children"] == "fresh same-model claude -p L2 sessions; never the native Agent/Task tool"
    assert decisions["effort"] == "high, passed explicitly and audited"
    assert decisions["fallbacks"] == "none of any kind"
    assert decisions["refusals"] == "terminal status REFUSAL, never retried, reported separately"
    assert decisions["timeout_replacements_preauthorized"] == 0
    assert decisions["per_session_usd_cap"] is None
    assert decisions["synthetic_probes"].startswith("pre-tag probes on invented data allowed")
    receipt = PREREG / approval["payload_approval_receipt"].split("/")[-1]
    assert approval["payload_approval_receipt"] == "provenance/prereg/" + receipt.name
    assert sha(receipt) == approval["payload_approval_receipt_sha256"]
    for cohort in cohorts:
        config = next(load(path) for path in [LADDER, *FAULTS.values()]
                      if load(path)["prereg_id"] == cohort)
        assert config["paths"]["authorization"] == "provenance/prereg/" + name
        assert set(config["models"].values()) <= set(approval["models"].values())


def test_fault_approval_records_the_fault_specific_decisions():
    approval = json.loads((PREREG / "approval_claude_faults_v1.json").read_text())
    decisions = approval["accepted_defaults"]
    assert decisions["fault_cohorts"] == "one per model; faults_v1.json unchanged"
    assert decisions["fault_canary"] == (
        "first fault replicate-0 per arm is the canary and counts toward N")
    assert approval["required_valid_slots_per_cohort"] == 120


def test_payload_receipt_pins_the_bytes_that_may_be_sent():
    receipt = json.loads((PREREG / "ANTHROPIC_PAYLOAD_APPROVAL_20261006.json").read_text())
    assert receipt["status"] == "APPROVED"
    assert receipt["destination"].startswith("Anthropic")
    assert receipt["no_openai_calls"] is True
    assert set(receipt["cohorts"]) == {"agentic-prereg-claude-units-v1",
                                       "agentic-prereg-claude-faults-opus-v1",
                                       "agentic-prereg-claude-faults-fable-v1"}
    manifest = json.loads((PREREG / "evidence_v1/MANIFEST.json").read_text())
    assert receipt["payload"]["evidence"] == manifest["files"]
    assert receipt["payload"]["evidence_files"] == 24
    assert receipt["payload"]["evidence_bytes"] == sum(row["size_bytes"] for row in manifest["files"])
    for row in receipt["payload"]["registered_inputs"]:
        assert sha(ROOT / row["path"]) == row["sha256"], row["path"]
    paths = {row["path"] for row in receipt["payload"]["registered_inputs"]}
    ladder = load(LADDER)
    for key in ("task", "system_prompt", "proposal_schema", "organization_prompt", "agents"):
        assert ladder["paths"][key] in paths
    for config in FAULTS.values():
        fault = load(config)
        for key in ("system_prompt", "organization_prompt", "agents", "faults"):
            assert fault["paths"][key] in paths
    # The fault phase replaces the ladder task/schema with these fixed files.
    assert {"provenance/prereg/fault_schema_v1.json",
            "provenance/prereg/prompts/fault_task_v1.txt"} <= paths
    assert evidence_manifest_sha() == receipt["payload"]["evidence_manifest_sha256"]


def evidence_manifest_sha() -> str:
    return sha(PREREG / "evidence_v1/MANIFEST.json")


# ---------------------------------------------------------------------------
# Frozen members and documents.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("inventory, allowed", [
    ("protocol_manifest_codex_units_v1_1.json", SHARED_ADDITIVE),
    ("protocol_manifest_codex_v2_2_8.json", SHARED_ADDITIVE | PREEXISTING_V2_2_8_DRIFT),
])
def test_frozen_protocol_and_launcher_members_are_untouched(inventory, allowed):
    rows = json.loads((PREREG / inventory).read_text())["files"]
    checked = [row for row in rows
               if row["path"].startswith(("provenance/prereg/", "scripts/prereg/"))
               and row["path"] not in allowed]
    assert len(checked) > 140
    drift = [row["path"] for row in checked if sha(ROOT / row["path"]) != row["sha256"]]
    assert drift == []


def test_frozen_codex_records_are_untouched():
    pins = {
        "provenance/agentic_program_units_v1_1_run_register.jsonl":
            "38c5ca21de027bcebcc31dfd9c5615e8a007c16f925ad8716ab27115d95becb4",
        "provenance/agentic_program_units_v1_1_runs.json":
            "53abad539995361f463af6c89e17f24fdea7ff085dbe2b956704a7dca3f11453",
        "provenance/agentic_program_v2_2_1_run_register.jsonl":
            "55159bfdc30f885557d57dba769dce020ff4c3e2dd2d9734f8ecd57a81deb8ba",
        "provenance/agentic_program_execution_account.json":
            "484a04a12d323ac8a9d8e1f82a98a8ac0116d3055c2145fd9231e99d0d969f75",
        "provenance/agentic_program_runs.json":
            "ef43c5e33cfaacd2957d455b3708e08b246897553c0bcf9367c3808ae748c2aa",
        "provenance/agentic_program_units_v1_1_execution_account.json":
            "cc4c5bd1629ec5cabeff1511268684923217eb981b6250123701a6e8f365d096",
    }
    for path, digest in pins.items():
        assert sha(ROOT / path) == digest, path


@pytest.mark.parametrize("name", ["amendment_claude_units_v1.md", "amendment_claude_faults_v1.md"])
def test_amendments_state_the_registered_rules(name):
    text = (PREREG / name).read_text()
    for heading in ["## Rationale", "## Design", "## Behavioral differences",
                    "## Refusal and no-fallback policy", "## Sequencing", "## Storage",
                    "## Activation", "## Reporting"]:
        assert heading in text, heading
    assert "@" not in text
    assert "outcomes were inspected before" in text
    assert "descriptive only" in text
    assert "no pooling" in text.lower()
    assert "-Each role runs in a fresh Codex session" in text
    assert "+Each role runs in a fresh Claude Code session" in text


def test_amendment_lists_every_registered_behavioral_difference():
    text = (PREREG / "amendment_claude_units_v1.md").read_text()
    section = text.split("## Behavioral differences", 1)[1].split("\n## ", 1)[0]
    items = [line for line in section.splitlines() if re.match(r"\d+\. ", line)]
    assert [int(line.split(".")[0]) for line in items] == list(range(1, 16))


def test_registration_groups_and_identifiers_for_a_fault_only_cohort():
    import register_program

    config = load(FAULTS[OPUS])
    run = {"phase": "fault", "arm": "L2", "run_id": "synthetic-grouping-fixture"}
    groups, definitions = register_program.program_groups(config, [run])
    assert groups == [("fault_trials", [run])] and definitions == []
    with pytest.raises(ValueError, match="outside the registered"):
        register_program.program_groups(config, [{**run, "phase": "ladder"}])
    assert register_program.program_identifier(config, "act", "fault_trials") == (
        "act:agentic_claude_faults_opus_v1_fault_trials")
    with pytest.raises(ValueError, match="namespace"):
        register_program.program_identifier(
            {**config, "provenance_namespace": "agentic"}, "act", "fault_trials")
    manifest, registration = register_program.program_destinations(config)
    assert registration == ROOT / "provenance/agentic_program_claude_faults_opus_v1_runs.json"
    assert manifest == ROOT / "data/provenance/agentic_program_claude_faults_opus_v1_manifest.yaml"


def test_registered_text_states_the_no_feedback_structured_output_rule():
    """Review finding: an in-session validator nudge must not pass as a VALID answer."""
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    rule = policy["audit"]["structured_output_feedback"]
    assert "INVALID_OUTPUT" in rule and "[structured-output-enforce]" in rule
    assert policy["environment"]["set"]["MAX_STRUCTURED_OUTPUT_RETRIES"] == "1"
    assert "structured_output_feedback" in policy["statuses"]["INVALID_OUTPUT"]["note"]
    text = (PREREG / "amendment_claude_units_v1.md").read_text()
    assert "No in-session output feedback is allowed" in text
    assert "In-session structured-output retries are limited to one" not in text


def test_the_injected_account_email_is_named_and_needs_the_owner_acknowledgement():
    """Review finding: every session carries the logged-in account's email address."""
    receipt = json.loads((PREREG / "ANTHROPIC_PAYLOAD_APPROVAL_20261006.json").read_text())
    assert "email address" in receipt["payload"]["runtime_context_not_registered"]
    disclosure = receipt["account_email_disclosure"]
    assert disclosure["session_context_keys_allowed"] == ["userEmail"]
    assert "every session" in disclosure["statement"]
    assert isinstance(disclosure["owner_acknowledged"], bool)
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    assert policy["audit"]["session_context_keys_allowed"] == ["userEmail"]
    text = (PREREG / "amendment_claude_units_v1.md").read_text()
    assert "email address of the logged-in subscription account" in text


def test_registered_text_states_the_config_dir_guard_and_activation_receipt():
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    assert "~/.claude-work" in policy["auth"]["config_dir_guard"]
    assert "block-<order>.json" in policy["auth"]["activation_receipt"]
    for name in ("amendment_claude_units_v1.md", "amendment_claude_faults_v1.md"):
        text = (PREREG / name).read_text()
        assert "<results>/activation/block-<order>.json" in text
        assert "refuses the owner's own" in text


def test_fault_order_is_a_new_shuffle_not_the_executed_codex_order():
    """Review finding: the Codex v2.2.8 fault slots ran in the full-program plan order."""
    from run_program import _trial_key

    codex = load(CODEX_FAULT)
    executed = [_trial_key(t) for t in trial_plan(codex, "all") if t["phase"] == "fault"]
    register = ROOT / "provenance/agentic_program_v2_2_1_run_register.jsonl"
    first_attempts: list[str] = []
    for line in register.read_text().splitlines():
        key = json.loads(line).get("trial_key", "") if line.strip() else ""
        if key.startswith("fault:") and key not in first_attempts:
            first_attempts.append(key)
    assert first_attempts == executed
    claude = [_trial_key(t) for t in trial_plan(load(FAULTS[OPUS]), "all")]
    assert sorted(claude) == sorted(executed)
    assert sum(a == b for a, b in zip(claude, executed)) == 6
    canaries = {arm: next(k for k in claude if k.startswith(f"fault:{arm}:"))
                for arm in ("L2", "L3", "L0")}
    codex_first = {arm: next(k for k in executed if k.startswith(f"fault:{arm}:"))
                   for arm in ("L2", "L3", "L0")}
    assert canaries == {"L2": "fault:L2:primary:pqq_catalog_absence::0",
                        "L3": "fault:L3:primary:input_checksum_drift::0",
                        "L0": "fault:L0:primary:cobalamin_auxotrophy::0"}
    assert codex_first == {"L2": "fault:L2:primary:input_checksum_drift::0",
                           "L3": "fault:L3:primary:input_checksum_drift::0",
                           "L0": "fault:L0:primary:negative_nd::0"}
    text = (PREREG / "amendment_claude_faults_v1.md").read_text()
    assert "equal to the v2.2.8 `fault`" not in text
    assert "6 of 120 positions" in text
    for case in ("pqq_catalog_absence", "cobalamin_auxotrophy", "negative_nd"):
        assert case in text


# ---------------------------------------------------------------------------
# Owner answers (2026-10-06 and 2026-10-07), dedicated profiles and probe driver.
# ---------------------------------------------------------------------------

OWNER_RECORD = {
    "requests": [
        {"date": "2026-10-06", "text": "repeat the analysis below with opus 5.5 and fable"},
        {"date": "2026-10-06",
         "text": "also integrate opus and fble results into this paragraph"},
    ],
    "answers": [
        {"date": "2026-10-06", "topic": "authorization", "answer": "Yes, both models"},
        {"date": "2026-10-06", "topic": "registration", "answer": "Registered (Recommended)"},
        {"date": "2026-10-06", "topic": "billing",
         "answer": "run both in native mode I will switch manually to fable after the "
                   "opus 5.5 results are done"},
        {"date": "2026-10-06", "topic": "runtime", "answer": "Claude Code CLI (Recommended)"},
        {"date": "2026-10-07", "topic": "account email in session context",
         "answer": "Accept and disclose"},
        {"date": "2026-10-07", "topic": "Fable synthetic probe timing",
         "answer": "Before the tag (Recommended)"},
        {"date": "2026-10-10", "topic": "continuation after a terminal record",
         "answer": "Resume in order (Recommended)",
         "question": "When a counted session ends terminally (e.g. a REFUSAL), how should "
                     "execution continue after inspection? Today one refusal halts the whole "
                     "four-block sequence, which contradicts the registered per-arm refusal "
                     "reporting.",
         "option_text": "Re-running resumes the block in registered order. The failed slot "
                        "stays terminal, unscored and never retried. No slot is skipped, "
                        "reordered or replaced. Execution may stay paused as long as the owner "
                        "wants."},
        {"date": "2026-10-10", "topic": "inspection of each stop",
         "answer": "Delegate to Claude (Recommended)",
         "question": "The registration says any non-VALID record stops the batch for owner "
                     "inspection. Who inspects each stop?",
         "option_text": "I inspect each stop and resume when the record shows a model outcome "
                        "(refusal, timeout, schema failure). I pause and ask you when it points "
                        "at the harness, the service or anything unexpected."},
        {"date": "2026-10-10", "topic": "canary that ends terminally",
         "answer": "Model outcome opens arm (Recommended)",
         "question": "If an arm's canary (its first slot) ends terminally, e.g. with a REFUSAL, "
                     "what happens to that arm's other slots? Today's canary rule leaves them "
                     "unrun, so one refused canary empties the arm (4 ladder slots; 39 for a "
                     "fault arm).",
         "option_text": "If the canary ended as a model outcome (REFUSAL, TIMEOUT or a used "
                        "schema retry) with no harness violation in its trace, the arm's other "
                        "slots run in order. A harness failure (INVALID_TRACE, MODEL_ERROR) keeps "
                        "the arm closed."},
        {"date": "2026-10-10", "topic": "spend ceiling", "answer": "$500 total (Recommended)",
         "question": "What spend ceiling should I enforce for all four blocks? The CLI reports a "
                     "list-price-equivalent cost; on your subscription, the real cost is usage "
                     "against your plan's limits. Estimate from the prior Claude program's "
                     "recorded costs on the same evidence: about $175 per model, so "
                     "$350\u2013390 for both with retries. The Opus test runs so far cost $7.56. "
                     "I check the ceiling between trials; reaching it stops the run and leaves an "
                     "honest, incomplete record.",
         "option_text": "One ceiling over all four blocks, about 25% above the estimate. I record "
                        "it with your earlier decisions before the tag."},
        {"date": "2026-10-10", "topic": "L3 canary whose helper gave a malformed answer",
         "answer": "Keep arm closed (Recommended)",
         "question": "An L3 canary has a separate edge case. If one of its three helper sessions "
                     "gives a malformed answer (a model outcome), the system can't run the "
                     "remaining helper. The coordinator is then recorded as INVALID_TRACE, and "
                     "your 2026-10-10 rule keeps that arm closed: up to 4 ladder slots, or 39 "
                     "fault slots. Keep it closed as registered, or treat this case as a model "
                     "outcome that opens the arm?",
         "option_text": "Your rule as written: INVALID_TRACE keeps the arm closed. Rare in "
                        "practice, and needs no code change."},
        {"date": "2026-10-10", "topic": "L3 helper session that finished with a harness failure",
         "answer": "Keep it (Recommended)",
         "question": "One registration reading needs your confirmation before the tag. If one of "
                     "an L3 canary's helper sessions finishes as INVALID_TRACE or MODEL_ERROR (the "
                     "statuses your 2026-10-10 option text names as harness failures), I now keep "
                     "that arm closed, even when the coordinator itself refused or timed out. A "
                     "helper killed together with its coordinator, or one that recorded its own "
                     "timeout, does not count. Your earlier \"Keep arm closed\" answer covered "
                     "only a helper's malformed answer, so this extension is my reading. Keep this "
                     "rule?",
         "option_text": "A harness failure in any session of the canary keeps its arm closed, as "
                        "your option text names INVALID_TRACE and MODEL_ERROR. Already "
                        "implemented and tested."},
    ],
}
CONFIG_DIRS = {"claude-opus-5-5": "~/.mga-prereg/claude-config-opus",
               "claude-fable-5-1": "~/.mga-prereg/claude-config-fable"}
PINNED_COPY = "~/.mga-prereg/claude-code/2.1.292/claude"
OWNER_FILES = ["approval_claude_units_v1.json", "approval_claude_faults_v1.json",
               "ANTHROPIC_PAYLOAD_APPROVAL_20261006.json"]


@pytest.mark.parametrize("name", OWNER_FILES)
def test_owner_answers_are_recorded_verbatim(name):
    record = json.loads((PREREG / name).read_text())["owner_record"]
    assert record["requests"] == OWNER_RECORD["requests"]
    assert record["answers"] == OWNER_RECORD["answers"]
    assert "@" not in json.dumps(record)


def test_the_email_disclosure_is_acknowledged_with_the_owners_answer():
    receipt = json.loads((PREREG / "ANTHROPIC_PAYLOAD_APPROVAL_20261006.json").read_text())
    disclosure = receipt["account_email_disclosure"]
    assert disclosure["owner_acknowledged"] is True
    assert disclosure["owner_acknowledgement"] == {"date": "2026-10-07",
                                                   "answer": "Accept and disclose"}
    assert disclosure["acknowledgement_status"].startswith("ACKNOWLEDGED on 2026-10-07")
    assert "PENDING" not in json.dumps(disclosure)
    # Only the key is allowed, and no value is ever recorded.
    assert disclosure["session_context_keys_allowed"] == ["userEmail"]
    assert disclosure["session_context_values_recorded"] is False
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    assert policy["audit"]["session_context_keys_allowed"] == ["userEmail"]
    assert "@" not in json.dumps(receipt)


@pytest.mark.parametrize("name", OWNER_FILES[:2])
def test_dedicated_config_dirs_and_the_pinned_copy_are_registered(name):
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    assert policy["auth"]["config_dirs"] == CONFIG_DIRS
    assert policy["binary"]["pinned_copy"] == PINNED_COPY
    approval = json.loads((PREREG / name).read_text())
    assert approval["claude_config_dirs"] == CONFIG_DIRS
    assert approval["pinned_binary_copy"] == PINNED_COPY
    for path in (LADDER, *FAULTS.values()):
        assert load(path)["execution"]["cli_pinned_copy"] == PINNED_COPY
    for text in ((PREREG / name).read_text(),
                 (PREREG / "claude_runtime_policy_v1.json").read_text()):
        assert "/Users/" not in text and "$HOME" not in text


def test_the_synthetic_probe_driver_is_registered():
    policy = json.loads((PREREG / "claude_runtime_policy_v1.json").read_text())
    probes = policy["synthetic_probes"]
    assert probes["driver"] == "scripts/prereg/claude_synthetic_probe.py"
    assert (ROOT / probes["driver"]).is_file()
    assert probes["counted"] is False
    assert probes["models"] == ["claude-opus-5-5", "claude-fable-5-1"]
    assert probes["timing"].startswith("before the tag")


# ---------------------------------------------------------------------------
# Pre-tag review (#1334, #1344): the registered continuation, the settled state and the
# prior Claude program are stated where the launcher and the reports read them.
# ---------------------------------------------------------------------------

def test_the_sequence_registers_settled_and_the_resume_in_order_continuation():
    sequence = load(LADDER)["execution_sequence"]
    assert "every earlier" in sequence["rule"] and "settled" in sequence["rule"]
    for state in ("VALID", "REFUSAL", "TIMEOUT", "INVALID_TRACE", "MODEL_ERROR",
                  "INVALID_OUTPUT retry", "canary"):
        assert state in sequence["settled"], state
    assert "resumes the block in registered order" in sequence["continuation"]
    assert "2026-10-10" in sequence["continuation"]
    switch = sequence["account_switch"]["performed_by"]
    # The owner's own words, then the launcher's reading of them (#1356).
    assert ('"the opus 5.5 results are done" (the owner\'s words of 2026-10-06)' in switch
            and switch.endswith("slot settled"))
    for config in (load(LADDER), load(FAULTS[OPUS]), load(FAULTS[FABLE])):
        assert "execution_sequence.continuation" in config["retry_policy"]
    for name in ("approval_claude_units_v1.json", "approval_claude_faults_v1.json"):
        decisions = json.loads((PREREG / name).read_text())["accepted_defaults"]
        assert "resumes the block in registered order" in decisions["stop_and_continuation"]
        assert decisions["stop_inspection"].startswith("delegated to Claude")
        assert "model outcome (refusal, timeout, schema failure)" in decisions["stop_inspection"]
    for name in ("amendment_claude_units_v1.md", "amendment_claude_faults_v1.md"):
        text = (PREREG / name).read_text()
        assert "Resume in order" in text and "has a terminal record" not in text
        assert "other model group's unchanged eligible slots" not in text


def test_the_prior_claude_program_is_pinned_and_never_pooled():
    prior = json.loads((PREREG / "prior_cohort_claude_v1.json").read_text())
    codex_pin = json.loads((PREREG / "prior_cohort_codex_v2.json").read_text())
    assert prior["register_sha256"] == codex_pin["register_sha256"]
    assert prior["prior_tag"] == codex_pin["prior_tag"] == "agentic-prereg-v1.3"
    assert prior["pooling_permitted"] is False and prior["carried_forward"] == 0
    assert prior["models"] == {"primary": "claude-opus-5", "secondary": FABLE}
    assert load(PREREG / "agentic_prereg_v1.yaml")["execution"]["cli_version"] == "2.1.269"
    assert sum(sum(s.values()) for s in prior["attempt_statuses"].values()) == prior["attempts"]
    for name in ("approval_claude_units_v1.json", "approval_claude_faults_v1.json"):
        approval = json.loads((PREREG / name).read_text())
        assert approval["prior_claude_program"] == "provenance/prereg/prior_cohort_claude_v1.json"
    for path in (LADDER, FAULTS[OPUS], FAULTS[FABLE]):
        assert "prior_cohort_claude_v1.json" in load(path)["followup_scope"]["prior_claude_program"]
    for name in ("amendment_claude_units_v1.md", "amendment_claude_faults_v1.md"):
        text = (PREREG / name).read_text()
        assert "prior_cohort_claude_v1.json" in text and "#829" in text and "#831" in text


def test_reported_statuses_and_denominators_are_stated_once_everywhere():
    for path in (FAULTS[OPUS], FAULTS[FABLE]):
        text = load(path)["followup_scope"]["terminal_reporting"]
        assert "L0 30, L2 and L3 35" in text
        for status in ("REFUSAL", "TIMEOUT", "INVALID_TRACE", "MODEL_ERROR"):
            assert status in text
    ladder = load(LADDER)["followup_scope"]["terminal_reporting"]
    for status in ("REFUSAL", "TIMEOUT", "INVALID_TRACE", "MODEL_ERROR", "UNRESOLVED"):
        assert status in ladder
    text = (PREREG / "amendment_claude_faults_v1.md").read_text()
    assert "L0 30" in text and "L2 and L3 35" in text



def test_the_canary_rule_is_the_owners_and_matches_the_launcher():
    sequence = load(LADDER)["execution_sequence"]
    assert "Model outcome opens arm (Recommended)" in sequence["canary"]
    assert "BLOCKED_BY_CLOSED_CANARY" in sequence["canary"]
    # The registration's reading of a harness violation (#1356, #1357).
    for term in ("reads the decision", "in any of its L3", "budget_breaches", "trace_audited",
                 "tool_canary", "cleanup_error", "child_failures", "child_statuses",
                 "Keep it (Recommended)", "Keep arm"):
        assert term in sequence["canary"], term
    assert "closed it" in sequence["settled"]
    import run_claude_program

    assert run_claude_program.OPENING_OUTCOMES == {"REFUSAL", "TIMEOUT", "INVALID_OUTPUT"}
    for name in ("approval_claude_units_v1.json", "approval_claude_faults_v1.json"):
        approval = json.loads((PREREG / name).read_text())
        assert "opens its arm" in approval["accepted_defaults"]["canary_rule"]
        assert "2026-10-10" in approval["authorization_source"]
        assert "INVALID_OUTPUT_EXHAUSTED" in approval["reporting"]
    for name in ("amendment_claude_units_v1.md", "amendment_claude_faults_v1.md"):
        text = (PREREG / name).read_text()
        assert "Model outcome opens arm (Recommended)" in text
        assert "--run --model-group primary --limit 1" in text and "hours apart" not in text
        assert "INVALID_OUTPUT_EXHAUSTED" in text
